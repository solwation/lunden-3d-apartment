using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using System.Threading.Channels;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2678: the BIO's shared film between the Windows game (through the launcher's SharedCinema) and the web's CinemaPlayer.
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void CinemaCommandsAreTheRoomsOwn()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tci\tx\t0", "shared\tci\tselect\t0", "shared\tci\tselect\t0\tnot a video", "shared\tci\tpause\t-1\t3",
            "shared\tci\tpause\t1\tNaN", "shared\tci\tseek\t1\t999999999", "shared\tci\tplay\t1\t2" })
            Assert.False(room.Offer(input));
        foreach (string input in new[] { "shared\tci\tclaim\t0", "shared\tci\tselect\t4\tIAVdGTQxxR4", "shared\tci\tpause\t5\t12.3456", "shared\tci\trelease\t0" })
            Assert.True(room.Offer(input));
        string[] expected = ["""{"t":"cinema","k":"claim"}""", """{"t":"cinema","k":"select","q":4,"v":"IAVdGTQxxR4"}""",
            """{"t":"cinema","k":"pause","q":5,"p":12.346}""", """{"t":"cinema","k":"release"}"""];
        foreach (string json in expected)
            using (var d = JsonDocument.Parse(room.Next()!.Json)) Assert.Equal(json, d.RootElement.GetRawText());
    }

    [Fact]
    public void CinemaRowsMatchTheGameFixture()
    {
        // tools/unreal-engine/wire/cinema-shared.json: the real RoomCinema's messages (cinema-wire.mjs) and the rows
        // test_cinema_shared.py feeds the game, after each message
        string file = Path.Combine(Root(), "tools/unreal-engine/wire/cinema-shared.json");
        var node = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(file))!;
        var room = new SharedRoom();
        var rows = new List<string[]>();
        foreach (var message in node["messages"]!.AsArray())
        {
            using var m = JsonDocument.Parse(message!.ToJsonString());
            room.Receive(m.RootElement.GetProperty("t").GetString()!, m.RootElement, id => id);
            string own = m.RootElement.GetProperty("t").GetString() == "w" ? m.RootElement.GetProperty("i").GetString()! : rows.Count > 0 ? Own : "self";
            if (m.RootElement.GetProperty("t").GetString() == "w") Own = own;
            rows.Add(room.Snapshot(Own).Split('\n').Where(r => r.StartsWith("cinema\t", StringComparison.Ordinal) || r.Contains("\tcin\t", StringComparison.Ordinal)).ToArray());
        }
        var made = new System.Text.Json.Nodes.JsonArray(rows.Select(r => (System.Text.Json.Nodes.JsonNode)new System.Text.Json.Nodes.JsonArray(
            r.Select(x => (System.Text.Json.Nodes.JsonNode)System.Text.Json.Nodes.JsonValue.Create(x)!).ToArray())).ToArray());
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_FIXTURE") == "1")
        {
            node["rows"] = made;
            File.WriteAllText(file, node.ToJsonString(new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }) + "\n");
        }
        Assert.Equal(node["rows"]!.ToJsonString(), made.ToJsonString());
        Assert.Empty(rows[0]);                                           // the welcome alone says nothing about the BIO
        Assert.Equal("cinema\t0\t0\t\t0\t0\t", rows[1][0]);           // entering: nobody, no film
        Assert.Equal("cinema\t3\t2\tIAVdGTQxxR4\t0\t42.5\tWebb", rows[4][0]);
        Assert.Equal("cinema\t5\t1\tIAVdGTQxxR4\t0\t42.5\tKlara", rows[6][0]);
        Assert.Contains(rows[12], r => r.EndsWith("\tcin\towner", StringComparison.Ordinal));
        Assert.Empty(rows[14]);                                          // a new welcome forgets the old state …
        Assert.StartsWith("cinema\t10\t2\tAAAAAAAAAAA\t1\t", rows[15][0]); // … until the room tells it again
    }
    string Own = "self";

    [Fact]
    public async Task CinemaIsSharedWithTheWebAndALateOrReconnectingGame()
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
        var dir = Directory.CreateTempSubdirectory("lunden-cinema-room-");
        Process? web = null;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            // the web player: the web's own CinemaPlayer (src/cinemaplayer.js) on the room socket
            var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
                // #3010: Node writes UTF-8; without this Windows decodes the web's Swedish status with the console code page
                StandardOutputEncoding = new UTF8Encoding(false), StandardInputEncoding = new UTF8Encoding(false) };
            info.ArgumentList.Add("tools/unreal-engine/tests/cinema-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString()); info.ArgumentList.Add("Webb");
            web = Process.Start(info)!;
            var lines = Channel.CreateUnbounded<JsonElement>();
            _ = Task.Run(async () => { while (await web.StandardOutput.ReadLineAsync() is { } l) { using var d = JsonDocument.Parse(l); await lines.Writer.WriteAsync(d.RootElement.Clone()); } });
            var seenQ = new List<long>();
            async Task<JsonElement> Web(Func<JsonElement, bool> accept)
            {
                while (true)
                {
                    var m = await lines.Reader.ReadAsync(ct);
                    if (m.TryGetProperty("k", out var k) && k.GetString() == "state" && m.GetProperty("q").ValueKind == JsonValueKind.Number)
                        seenQ.Add(m.GetProperty("q").GetInt64());
                    if (accept(m)) return m;
                }
            }
            async Task Tell(object command) { await web.StandardInput.WriteLineAsync(JsonSerializer.Serialize(command)); await web.StandardInput.FlushAsync(); }
            string webId = (await Web(m => m.TryGetProperty("welcome", out _))).GetProperty("welcome").GetString()!;
            await Web(m => m.TryGetProperty("q", out var q) && q.ValueKind == JsonValueKind.Number); // the BIO's state on entering
            // the game stands in the clubhouse hall (PLAYROOM.x, z + 2.3 m; feet height as the game sends it)
            string Hall() => Frame(name: "Klara", x: -150000, y: -149770, z: 95);
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            try
            {
                async Task<string[]> Shared(Func<string[], bool> ready)
                {
                    while (true)
                    {
                        string[] rows = (await Sync(bridge, Hall(), "Shared")).Split('\n');
                        if (ready(rows)) return rows;
                        await Task.Delay(60, ct);
                    }
                }
                async Task Say(string command) { await Sync(bridge, command); await Task.Delay(30, ct); }
                static string[]? Film(string[] rows) => rows.FirstOrDefault(r => r.StartsWith("cinema\t", StringComparison.Ordinal))?.Split('\t');
                static long Q(string[] row) => long.Parse(row[1], CultureInfo.InvariantCulture);
                static double At(string[] row) => double.Parse(row[5], CultureInfo.InvariantCulture);
                string own = (await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0))[0].Split('\t')[1];
                var first = Film(await Shared(rows => Film(rows) != null))!;
                Assert.Equal(("0", ""), (first[2], first[3]));

                // 1. the web chooses a film in its dialog and closes it: the game sees it playing, nobody in control
                await Tell(new { open = 1 });
                await Web(m => m.TryGetProperty("owns", out var o) && o.GetBoolean());
                await Tell(new { choose = "IAVdGTQxxR4" });
                var released = await Web(m => m.TryGetProperty("video", out var v) && v.GetString() == "IAVdGTQxxR4" && m.GetProperty("owner").ValueKind == JsonValueKind.Null);
                var chosen = Film(await Shared(rows => Film(rows) is { } f && Q(f) == released.GetProperty("q").GetInt64()))!;
                Assert.Equal(("0", "IAVdGTQxxR4", "1"), (chosen[2], chosen[3], chosen[4]));

                // 2. the game takes control and pauses: the web shows who controls, and the paused position
                await Say("shared\tci\tclaim\t0");
                var claimed = Film(await Shared(rows => Film(rows) is { } f && f[2] == "1"))!;
                var webSees = await Web(m => m.TryGetProperty("owner", out var o) && o.GetString() == own);
                Assert.Equal("Klara styr Bion. Du tittar på samma film.", webSees.GetProperty("status").GetString());
                await Task.Delay(1200, ct);
                double pausedAt = At(Film(await Shared(_ => true))!);
                await Say(FormattableString.Invariant($"shared\tci\tpause\t{Q(claimed)}\t{pausedAt}"));
                var paused = await Web(m => m.TryGetProperty("playing", out var pl) && pl.ValueKind == JsonValueKind.False);
                Assert.InRange(paused.GetProperty("position").GetDouble(), pausedAt - .2, pausedAt + .2);
                var gamePaused = Film(await Shared(rows => Film(rows) is { } f && f[4] == "0"))!;
                await Task.Delay(700, ct);
                Assert.Equal(At(gamePaused), At(Film(await Shared(_ => true))!)); // a paused film stands still

                // 3. the game chooses another film and lets go; the web takes control and plays it on
                await Say(FormattableString.Invariant($"shared\tci\tselect\t{Q(gamePaused)}\tSKz0j9EK_sQ"));
                await Shared(rows => Film(rows) is { } f && f[3] == "SKz0j9EK_sQ");
                await Say("shared\tci\trelease\t0");
                await Web(m => m.TryGetProperty("video", out var v) && v.GetString() == "SKz0j9EK_sQ" && m.GetProperty("owner").ValueKind == JsonValueKind.Null);
                await Tell(new { open = 1 });
                await Web(m => m.TryGetProperty("owns", out var o) && o.GetBoolean());
                var webOwns = Film(await Shared(rows => Film(rows) is { } f && f[2] == "2"))!;
                Assert.Equal("Webb", PresencePacket.DecodeName(webOwns[6]));
                // the game is refused while the web controls (src/cinemaplayer.js 'owner')
                await Say(FormattableString.Invariant($"shared\tci\tpause\t{Q(webOwns)}\t1"));
                await Shared(rows => rows.Any(r => r.EndsWith("\tcin\towner", StringComparison.Ordinal)));
                await Tell(new { cmd = "pause" });
                await Web(m => m.TryGetProperty("playing", out var pl) && pl.ValueKind == JsonValueKind.False && m.GetProperty("video").GetString() == "SKz0j9EK_sQ");
                var webPaused = Film(await Shared(rows => Film(rows) is { } f && f[3] == "SKz0j9EK_sQ" && f[4] == "0"))!;

                // 4. a late joiner gets the current film as soon as it stands in the clubhouse
                using (var late = new ClientWebSocket())
                {
                    late.Options.SetRequestHeader("Origin", "https://solwation.github.io");
                    await late.ConnectAsync(new Uri(endpoint + "?n=Sen"), ct);
                    await WaitFor(late, m => m.GetProperty("t").GetString() == "w", ct);
                    await late.SendAsync(System.Text.Encoding.UTF8.GetBytes("""{"t":"s","p":[-1500,0,-1497.7],"r":0}"""), WebSocketMessageType.Text, true, ct);
                    var lateState = await WaitFor(late, m => m.GetProperty("t").GetString() == "cinema" && !m.TryGetProperty("screen", out _), ct);
                    var s = lateState.GetProperty("s");
                    Assert.Equal((Q(webPaused), "SKz0j9EK_sQ", false, webId), (s.GetProperty("q").GetInt64(), s.GetProperty("video").GetString(),
                        s.GetProperty("playing").GetBoolean(), s.GetProperty("owner").GetString()));
                }

                // 5. the game drops off and comes back: the same film, paused at the same place, the web still in control
                await bridge.DisposeAsync();
                bridge = PlayerBridge.Open(dir.FullName, endpoint);
                var back = Film(await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0 && h[1] != own && Film(rows) != null))!;
                Assert.Equal((webPaused[1], webPaused[2], webPaused[3], webPaused[4], webPaused[5]), (back[1], back[2], back[3], back[4], back[5]));
                // the web plays on and releases; the reconnected game follows
                await Tell(new { cmd = "play" });
                await Tell(new { close = 1 });
                var free = await Web(m => m.TryGetProperty("playing", out var pl) && pl.ValueKind == JsonValueKind.True && m.GetProperty("owner").ValueKind == JsonValueKind.Null);
                var follows = Film(await Shared(rows => Film(rows) is { } f && Q(f) == free.GetProperty("q").GetInt64()))!;
                Assert.Equal(("0", "SKz0j9EK_sQ", "1"), (follows[2], follows[3], follows[4]));
                // the old pause sent again after the reconnect is refused, not applied twice
                await Say(FormattableString.Invariant($"shared\tci\tpause\t{Q(gamePaused)}\t1"));
                await Shared(rows => rows.Any(r => r.EndsWith("\tcin\towner", StringComparison.Ordinal)));
                await Task.Delay(600, ct);
                Assert.Equal(Q(follows), Q(Film(await Shared(_ => true))!));
                // every change once and in order: the web saw each revision, none skipped (a refusal repeats the current one)
                var revisions = seenQ.Distinct().ToList();
                Assert.Equal(Enumerable.Range((int)revisions[0], revisions.Count).Select(v => (long)v), revisions);
                Assert.True(seenQ.Zip(seenQ.Skip(1)).All(p => p.Second >= p.First), "a revision went backwards");
            }
            finally { await bridge.DisposeAsync(); }
        }
        finally
        {
            if (web is { HasExited: false }) web.Kill();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
