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

// #2704: riders on bicycles and e-scooters seen both ways over the local Worker (cloudflare/dev.mjs). The web shares only the
// vehicle's heading on the rider's presence (main.js `bk` / `sc`, src/ghosts.js setBike / bikeAt); the vehicles stay local to
// each client, so a ride reserves no seat and two players can ride the same parked bike. The web player comes from the web's
// own rules (tools/unreal-engine/tests/ride-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    static string RideFrame(string ride, double x = -450, string cat = "") => Frame(x: x) + "\n" + cat + "\n" + ride;

    static string? RideRow(string[] rows, string id) =>
        rows.FirstOrDefault(r => r.StartsWith("v\t" + id + "\t", StringComparison.Ordinal))?[(3 + id.Length)..];

    [Fact]
    public void RideUsesTheWebFields()
    {
        var plain = PresenceFrame.Read(Frame())!;
        Assert.Equal(plain.Message, PresenceFrame.Read(RideFrame(""))!.Message); // the thirteenth row is optional and may be empty
        var bike = PresenceFrame.Read(RideFrame("b,0"))!;
        using (var m = JsonDocument.Parse(bike.Message))
        {
            // Unreal yaw 0 faces +x (east): the web's camera-yaw convention gives -pi/2, as main.js does for a bike facing +x
            Assert.Equal(Math.Round(Math.Atan2(-Math.Cos(0), Math.Sin(0)), 3), m.RootElement.GetProperty("bk").GetDouble(), 3);
            Assert.False(m.RootElement.TryGetProperty("sc", out _));
        }
        var scooter = PresenceFrame.Read(RideFrame("s,90", cat: "3,1,0"))!;
        using (var m = JsonDocument.Parse(scooter.Message))
        {
            // Unreal yaw 90 faces +y (south, the web's +z): a scooter model turned rotation.y = -pi/2
            Assert.Equal(Math.Round(Math.Atan2(-Math.Cos(-Math.PI / 2), Math.Sin(-Math.PI / 2)), 3), m.RootElement.GetProperty("sc").GetDouble(), 3);
            Assert.False(m.RootElement.TryGetProperty("bk", out _));
            Assert.Equal(3, m.RootElement.GetProperty("cat")[0].GetInt32());
        }
        Assert.True(bike.ChangedFrom(plain)); // getting on is sent even when standing still
        Assert.True(plain.ChangedFrom(bike));
        Assert.True(scooter.ChangedFrom(PresenceFrame.Read(RideFrame("b,90", cat: "3,1,0"))));
        Assert.True(PresenceFrame.Read(RideFrame("b,5"))!.ChangedFrom(bike));
        Assert.False(PresenceFrame.Read(RideFrame("b,0.5"))!.ChangedFrom(bike));
        // #3486: on the ground after riding into a wall, the head to the south (Unreal yaw 90; the web's heading (cos, -sin) is -pi/2)
        var down = PresenceFrame.Read(RideFrame("c,90"))!;
        using (var m = JsonDocument.Parse(down.Message))
        {
            Assert.Equal(-Math.PI / 2, m.RootElement.GetProperty("cr").GetDouble(), 3);
            Assert.False(m.RootElement.TryGetProperty("bk", out _));
            Assert.False(m.RootElement.TryGetProperty("sc", out _));
        }
        Assert.True(down.ChangedFrom(PresenceFrame.Read(RideFrame("b,90"))));
        foreach (string bad in new[] { "b", "b,", "x,0", "b,NaN", "b,1e9", "s;0", "B,0" })
            Assert.Null(PresenceFrame.Read(RideFrame(bad)));

        foreach (var (json, expected) in new[] {
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"bk":-1.5708}""", "1\t0"),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"sc":3.14159}""", "2\t" + Math.IEEERemainder(-90 - 3.14159 * 180 / Math.PI, 360).ToString("G15", CultureInfo.InvariantCulture)),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"bk":0,"sc":1}""", "1\t-90"), // ghosts.js: `sc` only without `bk`
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cr":-1.5708}""", "3\t90"), // #3486
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cr":null}""", PeerRide.None),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0}""", PeerRide.None),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"bk":"1"}""", PeerRide.None),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"bk":null,"sc":200}""", PeerRide.None) })
        {
            using var row = JsonDocument.Parse(json);
            string ride = new RoomPeer().Update(row.RootElement).Ride;
            string[] got = ride.Split('\t'), want = expected.Split('\t');
            Assert.Equal(want[0], got[0]);
            Assert.Equal(double.Parse(want[1], CultureInfo.InvariantCulture), double.Parse(got[1], CultureInfo.InvariantCulture), 2);
        }
    }

    sealed class RideWebPlayer : IAsyncDisposable
    {
        readonly Process node;
        readonly Channel<JsonElement> lines = Channel.CreateUnbounded<JsonElement>();
        readonly Task reader;
        internal string Id = "";

        RideWebPlayer(Process node)
        {
            this.node = node;
            reader = Task.Run(async () => {
                while (await node.StandardOutput.ReadLineAsync() is { } line)
                    if (line.StartsWith('{')) { using var doc = JsonDocument.Parse(line); await lines.Writer.WriteAsync(doc.RootElement.Clone()); }
                lines.Writer.Complete();
            });
        }

        internal static async Task<RideWebPlayer> Join(int port, string name, CancellationToken ct,
            string script = "tools/unreal-engine/tests/ride-web-client.mjs")
        {
            var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                StandardOutputEncoding = new UTF8Encoding(false), StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string a in new[] { script, $"ws://127.0.0.1:{port}/players", name })
                start.ArgumentList.Add(a);
            var player = new RideWebPlayer(Process.Start(start)!);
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
    public async Task RidersAreSeenBothWaysThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-ride-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var web = await RideWebPlayer.Join(port, "Cyklist", ct);
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string frame = RideFrame("");
            // the game writes its frame as BPC_LundenNetwork does (5 Hz, a little apart while riding); the rows come back in peers.csv
            string[] rows = [];
            double x = -450;
            var game = Task.Run(async () => {
                while (!ct.IsCancellationRequested) {
                    string f = Volatile.Read(ref frame);
                    Volatile.Write(ref rows, (await Sync(Volatile.Read(ref bridge), f)).Split('\n'));
                    await Task.Delay(200, ct);
                }
            }, ct);
            void Game(string ride) { x += 30; Volatile.Write(ref frame, RideFrame(ride, x)); } // (riding: the feet move on)
            async Task<string> WebRide(RideWebPlayer who, Func<string, bool> accept)
            {
                while (true) {
                    ct.ThrowIfCancellationRequested();
                    string? row = RideRow(Volatile.Read(ref rows), who.Id);
                    if (row != null && accept(row)) return row;
                    await Task.Delay(50, ct);
                }
            }
            string ownId = "";
            async Task<JsonElement> Seen(RideWebPlayer who, Func<JsonElement, bool> accept) =>
                await who.Next(e => e.TryGetProperty("seen", out var i) && (ownId == "" || i.GetString() == ownId) && accept(e), ct);
            string Kind(JsonElement e) => e.GetProperty("kind").ValueKind == JsonValueKind.Null ? "" : e.GetProperty("kind").GetString()!;
            double Yaw(string row) => double.Parse(row.Split('\t')[1], CultureInfo.InvariantCulture);

            // the web player gets on a bicycle facing south (rotation.y -pi/2), turns it east, swaps to a scooter, gets off
            await WebRide(web, r => r == PeerRide.None);
            await web.Do(new { ride = "bike", yaw = -Math.PI / 2 });
            var southRow = await WebRide(web, r => r.StartsWith("1\t"));
            Assert.InRange(Yaw(southRow), 89.4, 90.6); // (the room keeps two decimals of a radian: within 0.6 degrees)
            await web.Do(new { ride = "bike", yaw = 0.0 });
            await WebRide(web, r => r.StartsWith("1\t") && Math.Abs(Yaw(r)) < 0.5);
            await web.Do(new { ride = "scooter", yaw = Math.PI });
            var scooterRow = await WebRide(web, r => r.StartsWith("2\t"));
            Assert.InRange(Math.Abs(Yaw(scooterRow)), 179.4, 180.0);
            await web.Do(new { ride = (string?)null });
            await WebRide(web, r => r == PeerRide.None);
            log.Add($"web as the game reads it: bike south {southRow}, bike east, scooter west {scooterRow}, off {PeerRide.None}");

            // the game player through the same path, read by the web's own Ghost.push rule
            Game("");
            var seen = await Seen(web, e => Kind(e) == "");
            ownId = seen.GetProperty("seen").GetString()!;
            Game("b,90");
            var bikeSeen = await Seen(web, e => Kind(e) == "bike");
            Assert.Equal(Math.Atan2(-Math.Cos(-Math.PI / 2), Math.Sin(-Math.PI / 2)), bikeSeen.GetProperty("heading").GetDouble(), 2);
            Game("s,0");
            var scooterSeen = await Seen(web, e => Kind(e) == "scooter");
            Assert.Equal(-Math.PI / 2, scooterSeen.GetProperty("heading").GetDouble(), 2);
            Game("");
            await Seen(web, e => Kind(e) == "");
            log.Add($"the game as the web sees it: on a bike ({bikeSeen.GetProperty("heading")}), on a scooter ({scooterSeen.GetProperty("heading")}), off ({ownId})");

            // the same seat twice: both players take the bike at the same place and heading. The web reserves no seat, so both
            // ride and each sees the other on it (a second web player joins to see both).
            await using var other = await RideWebPlayer.Join(port, "Granne", ct);
            Game("b,0");
            await web.Do(new { ride = "bike", yaw = 0.0 });
            await WebRide(web, r => r.StartsWith("1\t"));
            var both = new HashSet<string>();
            while (both.Count < 2) {
                var e = await other.Next(e => e.TryGetProperty("seen", out _) && Kind(e) == "bike", ct);
                both.Add(e.GetProperty("seen").GetString()!);
            }
            Assert.Contains(ownId, both);
            Assert.Contains(web.Id, both);
            log.Add("seat race: both on the same bike at once, seen as riders by a third player (no reservation, as on the web)");

            // a reconnect while riding: the launcher opens again and the web sees the new player on the bike at once
            await Volatile.Read(ref bridge).DisposeAsync();
            Volatile.Write(ref bridge, PlayerBridge.Open(dir.FullName, endpoint));
            string before = ownId;
            ownId = "";
            var again = await web.Next(e => e.TryGetProperty("seen", out var i) && i.GetString() != before && Kind(e) == "bike", ct);
            ownId = again.GetProperty("seen").GetString()!;
            await WebRide(web, r => r.StartsWith("1\t")); // and the new connection's peers.csv shows the web rider again
            log.Add($"after the reconnect: on the bike again as {ownId}, and the web rider back in peers.csv");

            // within the room's budget (6 messages a second from one player) and no repeated states within 2 s
            await web.Do(new { rate = 1 });
            var rate = await web.Next(e => e.TryGetProperty("rate", out _), ct);
            foreach (var p in rate.GetProperty("rate").EnumerateObject())
            {
                log.Add($"most states a second from {p.Name}: {p.Value.GetInt32()}");
                Assert.InRange(p.Value.GetInt32(), 1, 6);
            }
            var dupes = (await web.Next(e => e.TryGetProperty("dupes", out _), ct)).GetProperty("dupes");
            foreach (string player in new[] { before, ownId })
            {
                int n = dupes.TryGetProperty(player, out var d) ? d.GetInt32() : 0;
                log.Add($"identical states within 2 s from the game ({player}): {n}");
                Assert.Equal(0, n);
            }

            // the web rider disconnects: its figure and its "v" row leave peers.csv
            string gone = web.Id;
            await web.DisposeAsync();
            await Until(() => Task.FromResult(string.Join('\n', Volatile.Read(ref rows))), r => RideRow(r, gone) == null && !r.Any(l => l.StartsWith(gone + "\t", StringComparison.Ordinal)), ct);
            log.Add("the web rider left: no figure and no ride row");
            deadline.Cancel();
            try { await game; } catch (OperationCanceledException) { }
            await Volatile.Read(ref bridge).DisposeAsync();
        }
        finally
        {
            File.WriteAllLines(Path.Combine(Root(), "unreal/Launcher.Tests/bin/ride-live.log"), log);
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }
}
