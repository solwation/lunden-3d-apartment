using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using System.Threading.Channels;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2707: swimming and diving players seen both ways over the local Worker (cloudflare/dev.mjs). Nothing new travels: the web
// tells a swimmer by its feet under the river's surface and a diver by `c` there (src/ghosts.js, main.js `swim`); the
// launcher carries the feet and the crouch flag as it does on land. The web player comes from the web's own rules
// (tools/unreal-engine/tests/swim-web-client.mjs): its feet on the drawn bed, `c` while diving, and the same probe on the game.
public sealed partial class PlayerBridgeTests
{
    sealed class SwimWebPlayer : IAsyncDisposable
    {
        readonly Process node;
        readonly Channel<JsonElement> lines = Channel.CreateUnbounded<JsonElement>();
        readonly Task reader;

        SwimWebPlayer(Process node)
        {
            this.node = node;
            reader = Task.Run(async () => {
                while (await node.StandardOutput.ReadLineAsync() is { } line)
                    if (line.StartsWith('{')) { using var doc = JsonDocument.Parse(line); await lines.Writer.WriteAsync(doc.RootElement.Clone()); }
                lines.Writer.Complete();
            });
        }

        internal string Id = "";

        internal static async Task<SwimWebPlayer> Join(int port, CancellationToken ct)
        {
            var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                StandardOutputEncoding = new UTF8Encoding(false), StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string a in new[] { "tools/unreal-engine/tests/swim-web-client.mjs", $"ws://127.0.0.1:{port}/players", "Simmare" })
                start.ArgumentList.Add(a);
            var player = new SwimWebPlayer(Process.Start(start)!);
            player.Id = (await player.Next(e => e.TryGetProperty("welcome", out _), ct)).GetProperty("welcome").GetString()!;
            return player;
        }

        internal async Task<JsonElement> Next(Func<JsonElement, bool> accept, CancellationToken ct)
        {
            while (true) { var e = await lines.Reader.ReadAsync(ct); if (accept(e)) return e; }
        }

        internal async Task Do(object command) { await node.StandardInput.WriteLineAsync(JsonSerializer.Serialize(command)); await node.StandardInput.FlushAsync(); }

        public async ValueTask DisposeAsync()
        {
            try { await Do(new { leave = 1 }); } catch (IOException) { }
            if (!node.WaitForExit(3000)) node.Kill();
            await reader.WaitAsync(TimeSpan.FromSeconds(3)).ContinueWith(_ => { });
            node.Dispose();
        }
    }

    [Fact]
    public async Task SwimmersAndDiversAreSeenBothWaysThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-swim-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            await using var web = await SwimWebPlayer.Join(port, ct);
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string frame = "";
            async Task<double[]> Spot(string phase)
            {
                await web.Do(new { spot = phase });
                var s = await web.Next(e => e.TryGetProperty("spot", out var p) && p.GetString() == phase, ct);
                return s.GetProperty("unreal").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            }
            async Task Game(string phase, bool dive = false)
            {
                var at = await Spot(phase);
                Volatile.Write(ref frame, Frame(name: "Unreal", x: at[0], y: at[1], z: at[2], yaw: 0, crouched: dive));
            }
            // the game writes its frame as BPC_LundenNetwork does (5 Hz); the room's rows come back in peers.csv
            string[] rows = [];
            var game = Task.Run(async () => {
                while (!ct.IsCancellationRequested) {
                    string f = Volatile.Read(ref frame);
                    if (f.Length > 0) Volatile.Write(ref rows, (await Sync(Volatile.Read(ref bridge), f)).Split('\n'));
                    await Task.Delay(200, ct);
                }
            }, ct);
            string ownId = "";
            async Task<string[]> WebRow(Func<string[], bool> accept)
            {
                while (true) {
                    ct.ThrowIfCancellationRequested();
                    var row = Volatile.Read(ref rows).Select(r => r.Split('\t')).FirstOrDefault(f => f.Length == 12 && f[0] == web.Id);
                    if (row != null && accept(row)) return row;
                    await Task.Delay(50, ct);
                }
            }
            async Task<JsonElement> Seen(Func<JsonElement, bool> accept) =>
                await web.Next(e => e.TryGetProperty("seen", out var i) && (ownId == "" || i.GetString() == ownId) && accept(e), ct);
            double Z(string[] f) => double.Parse(f[5], CultureInfo.InvariantCulture);

            // the web player on the bank, in the water, diving, up again and ashore on the far side: the game's row each time
            await Game("bank");
            await web.Do(new { go = "bank" });
            var bank = await WebRow(_ => true);
            await web.Do(new { go = "swim" });
            var swim = await WebRow(f => Z(f) < Z(bank) - 200 && f[8] == "0");
            await web.Do(new { go = "dive" });
            var dive = await WebRow(f => f[8] == "1");
            await web.Do(new { go = "surface" });
            await WebRow(f => f[8] == "0" && Z(f) < Z(bank) - 200);
            await web.Do(new { go = "ashore" });
            var ashore = await WebRow(f => Z(f) > Z(swim) + 200);
            log.Add($"web as the game reads it: bank {Z(bank):F0}, swim {Z(swim):F0}, dive {Z(dive):F0} crouch {dive[8]}, ashore {Z(ashore):F0} cm");

            // the game player through the same path: the web's own probe on its rows (#2896: its rows from the bank are still
            // queued; a new Game("bank") would throw them away, and a player who stands still sends no more)
            var seen = await Seen(e => !e.GetProperty("swim").GetBoolean());
            ownId = seen.GetProperty("seen").GetString()!;
            await Game("swim");
            await Seen(e => e.GetProperty("swim").GetBoolean() && !e.GetProperty("dive").GetBoolean());
            await Game("dive", dive: true);
            await Seen(e => e.GetProperty("dive").GetBoolean());
            await Game("surface");
            await Seen(e => e.GetProperty("swim").GetBoolean() && !e.GetProperty("dive").GetBoolean());
            await Game("ashore");
            await Seen(e => !e.GetProperty("swim").GetBoolean());
            log.Add($"the game as the web sees it: dry, swimming, diving, swimming, dry ({ownId})");

            // a reconnect while diving: the launcher opens again, the web sees the (new) player diving at once
            await Game("dive", dive: true);
            await Seen(e => e.GetProperty("dive").GetBoolean());
            await Volatile.Read(ref bridge).DisposeAsync();
            Volatile.Write(ref bridge, PlayerBridge.Open(dir.FullName, endpoint));
            string before = ownId;
            ownId = "";
            var again = await web.Next(e => e.TryGetProperty("seen", out var i) && i.GetString() != before && e.GetProperty("dive").GetBoolean(), ct);
            ownId = again.GetProperty("seen").GetString()!;
            await Game("ashore");
            await Seen(e => !e.GetProperty("swim").GetBoolean());
            log.Add($"after the reconnect: diving again as {ownId}, then dry");

            // within the room's budget (6 messages a second from one player)
            await web.Do(new { rate = 1 });
            var rate = await web.Next(e => e.TryGetProperty("rate", out _), ct);
            foreach (var p in rate.GetProperty("rate").EnumerateObject())
            {
                log.Add($"most states a second from {p.Name}: {p.Value.GetInt32()}");
                Assert.InRange(p.Value.GetInt32(), 1, 6);
            }
            deadline.Cancel();
            try { await game; } catch (OperationCanceledException) { }
            await Volatile.Read(ref bridge).DisposeAsync();
        }
        finally
        {
            File.WriteAllLines(Path.Combine(Root(), "unreal/Launcher.Tests/bin/swim-live.log"), log);
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }
}
