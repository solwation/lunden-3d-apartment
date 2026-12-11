using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text.Json;
using System.Threading.Channels;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2681: the shared courtyard boule between the Windows game (through the launcher's SharedBoule) and the web.
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void BouleCommandsAreTheRoomsOwn()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tbl\tx\t0", "shared\tbl\tt\t0", "shared\tbl\tt\t-1\t1\t2", "shared\tbl\tt\t0\tNaN\t2",
            "shared\tbl\tc\t0\t1\t2", "shared\tbl\tt\t0\t1e9\t2" })
            Assert.False(room.Offer(input));
        Assert.True(room.Offer("shared\tbl\tt\t4\t-3480\t2670"));
        Assert.True(room.Offer("shared\tbl\tm\t5"));
        using (var t = JsonDocument.Parse(room.Next()!.Json)) Assert.Equal("""{"t":"bl","k":"t","q":4,"aim":[-34.8,26.7]}""", t.RootElement.GetRawText());
        using (var m = JsonDocument.Parse(room.Next()!.Json)) Assert.Equal("""{"t":"bl","k":"m","q":5}""", m.RootElement.GetRawText());
    }

    [Fact]
    public void BouleRowsMatchTheGameFixture()
    {
        // tools/unreal-engine/wire/boule-shared.json: the real room's messages and the rows test_boule_shared.py feeds the game
        string file = Path.Combine(Root(), "tools/unreal-engine/wire/boule-shared.json");
        var node = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(file))!;
        var room = new SharedRoom();
        var rows = new List<string[]>();
        foreach (var message in node["messages"]!.AsArray())
        {
            using var m = JsonDocument.Parse(message!.ToJsonString());
            room.Receive(m.RootElement.GetProperty("t").GetString()!, m.RootElement, id => id);
            rows.Add(room.Snapshot("self").Split('\n').Where(r => r.StartsWith("boule", StringComparison.Ordinal)).ToArray());
        }
        var made = new System.Text.Json.Nodes.JsonArray(rows.Select(r => (System.Text.Json.Nodes.JsonNode)new System.Text.Json.Nodes.JsonArray(
            r.Select(x => (System.Text.Json.Nodes.JsonNode)System.Text.Json.Nodes.JsonValue.Create(x)!).ToArray())).ToArray());
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_FIXTURE") == "1")
        {
            node["rows"] = made;
            File.WriteAllText(file, node.ToJsonString(new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }) + "\n");
        }
        Assert.Equal(node["rows"]!.ToJsonString(), made.ToJsonString());
        Assert.Single(rows[0]);
        Assert.Equal(2, rows[1].Length); // the state and the running throw
        Assert.StartsWith("boulea\t2\t1\t", rows[1][1]);
    }

    [Fact]
    public async Task BouleThrowsLandWhereTheWebLandsThem()
    {
        // the same flight as src/boulesync.js playBoule for the room's seed: the jack, a boule among others, a clamped aim
        var cases = new object[] {
            new { aim = new[] { -34.8, 26.7 }, seed = 1u, from = new[] { -34.8, 1.2, 20.7 } },
            new { aim = new[] { -34.5, 25.9 }, seed = 3_000_000_123u, from = new[] { -34.6, 1.17, 20.9 },
                  balls = new[] { new[] { 0, -34.7, 26.1 }, new[] { 1, -34.9, 25.6 } } },
            new { aim = new[] { -40.0, 40.0 }, seed = 77u, from = new[] { -34.8, 1.2, 20.7 } } };
        var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true };
        info.ArgumentList.Add("tools/unreal-engine/tests/boule-landing.mjs");
        using var node = Process.Start(info)!;
        await node.StandardInput.WriteAsync(JsonSerializer.Serialize(cases));
        node.StandardInput.Close();
        string text = await node.StandardOutput.ReadToEndAsync(), errors = await node.StandardError.ReadToEndAsync();
        await node.WaitForExitAsync();
        Assert.True(node.ExitCode == 0, errors);
        using var doc = JsonDocument.Parse(text);
        var input = JsonSerializer.SerializeToElement(cases);
        int i = 0;
        foreach (var web in doc.RootElement.EnumerateArray())
        {
            var c = input[i++];
            double[] aim = c.GetProperty("aim").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            double[] from = c.GetProperty("from").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            var flight = SharedBoule.Throw(web.GetProperty("start"), aim, c.GetProperty("seed").GetUInt32(), from)!.Value;
            Assert.Equal(web.GetProperty("index").GetInt32(), flight.Index);
            var land = web.GetProperty("land").EnumerateArray().Select(v => v.GetDouble() * 100).ToArray();
            Assert.InRange(Math.Abs(flight.To[0] - land[0]), 0, .01);
            Assert.InRange(Math.Abs(flight.To[1] - land[1]), 0, .01);
            Assert.InRange(Math.Abs(flight.Flight - web.GetProperty("flight").GetDouble()), 0, 1e-9);
        }
    }

    [Fact]
    public async Task BouleIsSharedWithTheWebSpectatorsAndAReconnectingGame()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(150));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString());
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-boule-");
        Process? web = null;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            // the web player: the web's own BouleClient on the real rules and physics
            var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true };
            info.ArgumentList.Add("tools/unreal-engine/tests/boule-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString()); info.ArgumentList.Add("Webb");
            web = Process.Start(info)!;
            var lines = Channel.CreateUnbounded<JsonElement>();
            _ = Task.Run(async () => { while (await web.StandardOutput.ReadLineAsync() is { } l) { using var d = JsonDocument.Parse(l); await lines.Writer.WriteAsync(d.RootElement.Clone()); } });
            var seenQ = new List<long>();
            JsonElement last = default;
            async Task<JsonElement> Web(Func<JsonElement, bool> accept)
            {
                while (true)
                {
                    var m = await lines.Reader.ReadAsync(ct);
                    if (m.TryGetProperty("q", out var q) && m.TryGetProperty("rules", out _)) { if (seenQ.Count == 0 || seenQ[^1] != q.GetInt64()) seenQ.Add(q.GetInt64()); last = m; }
                    if (accept(m)) return m;
                }
            }
            async Task Tell(object command) { await web.StandardInput.WriteLineAsync(JsonSerializer.Serialize(command)); await web.StandardInput.FlushAsync(); }
            await Web(m => m.TryGetProperty("welcome", out _));
            string Frame0() => Frame(x: -3480, y: 2070, z: 3); // in the throwing circle
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            try
            {
                async Task<string[]> Shared(Func<string[], bool> ready)
                {
                    while (true) {
                        await Sync(bridge, Frame0());
                        try {
                            using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                                FileAccess.Read, FileShare.Read | FileShare.Delete);
                            string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                            if (ready(rows)) return rows;
                        } catch (FileNotFoundException) { }
                        await Task.Delay(60, ct);
                    }
                }
                async Task Wait(int ms) { for (long end = Environment.TickCount64 + ms; Environment.TickCount64 < end;) { await Sync(bridge, Frame0()); await Task.Delay(80, ct); } }
                static string[]? Row(string[] rows, string tag) => rows.FirstOrDefault(r => r.StartsWith(tag + "\t", StringComparison.Ordinal))?.Split('\t');
                static long Q(string[] row) => long.Parse(row[1], CultureInfo.InvariantCulture);
                // the game's row as the web's rules: phase turn left scores mene
                static string Game(string[] b) => $"{new[] { "jack", "ball", "done", "over" }[int.Parse(b[2])]} {b[3]} {b[6]},{b[7]} {b[8]},{b[9]} {b[5]}";
                static string WebRules(JsonElement m) { var r = m.GetProperty("rules"); return $"{r.GetProperty("phase").GetString()} {r.GetProperty("turn").GetInt32()} " +
                    $"{string.Join(',', r.GetProperty("left").EnumerateArray())} {string.Join(',', r.GetProperty("scores").EnumerateArray())} {r.GetProperty("mene").GetInt32()}"; }
                string own = (await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0))[0].Split('\t')[1];
                var first = Row(await Shared(rows => Row(rows, "boule") != null), "boule")!;
                long q = Q(first);
                Assert.Equal("jack 0 3,3 0,0 1", Game(first));
                bool sawAction = false;
                async Task<string[]> GameAt(long want) {
                    var rows = await Shared(rows => Row(rows, "boule") is { } b && Q(b) == want);
                    sawAction |= Row(rows, "boulea") is { } a && Q(a) == want;
                    return Row(rows, "boule")!;
                }
                // throws alternate by the room's turn: Lag 1 from the game, Lag 2 from the web, until the round is scored
                var aims = new[] { (-34.8, 26.6), (-34.75, 26.2), (-34.9, 26.4), (-34.6, 26.7), (-35.0, 26.0), (-34.7, 26.5), (-34.85, 26.3), (-34.8, 26.8), (-34.65, 26.1) };
                int n = 0, gameThrows = 0, webThrows = 0;
                string phase = "jack";
                while (phase is "jack" or "ball")
                {
                    Assert.True(n < 20, "the round did not end");
                    var (ax, az) = aims[n++ % aims.Length];
                    int turn = int.Parse(Row(await Shared(r => Row(r, "boule") != null), "boule")![3]);
                    if (phase == "jack" || turn == 0) { await Sync(bridge, FormattableString.Invariant($"shared\tbl\tt\t{q}\t{ax * 100}\t{az * 100}")); gameThrows++; }
                    else { await Tell(new { @throw = new[] { ax, az } }); webThrows++; }
                    var seen = await Web(m => m.TryGetProperty("rules", out _) && m.GetProperty("q").GetInt64() == q + 1);
                    var row = await GameAt(q + 1);
                    Assert.Equal(WebRules(seen), Game(row));
                    q++; phase = seen.GetProperty("rules").GetProperty("phase").GetString()!;
                    await Wait(Row(await Shared(_ => true), "boulea") is { } a && Q(a) == q ? (int)long.Parse(a[^1], CultureInfo.InvariantCulture) + 300 : 600);
                    await Tell(new { update = 1 });
                }
                Assert.True(sawAction, "the game never saw a running throw (boulea)");
                Assert.True(gameThrows >= 2 && webThrows >= 1, $"both sides threw: game {gameThrows}, web {webThrows}");
                var scored = await GameAt(q);
                Assert.Equal("done", WebRules(last).Split(' ')[0]);
                Assert.NotEqual("0,0", Game(scored).Split(' ')[3]);
                // the web collects; both see round 2 with the score
                await Tell(new { cmd = "c" });
                await Web(m => m.TryGetProperty("rules", out _) && m.GetProperty("q").GetInt64() == q + 1);
                var round2 = await GameAt(++q);
                Assert.Equal(WebRules(last), Game(round2));
                Assert.EndsWith(" 2", Game(round2));
                string score = Game(round2).Split(' ')[3];
                // a late spectator gets the same round in its welcome
                using (var late = new ClientWebSocket())
                {
                    late.Options.SetRequestHeader("Origin", "https://solwation.github.io");
                    await late.ConnectAsync(new Uri(endpoint + "?n=Sen"), ct);
                    var welcome = await WaitFor(late, m => m.GetProperty("t").GetString() == "w", ct);
                    var e = welcome.GetProperty("boule").GetProperty("e");
                    Assert.Equal(q, e.GetProperty("q").GetInt64());
                    Assert.Equal(score, string.Join(',', e.GetProperty("rules").GetProperty("scores").EnumerateArray()));
                    Assert.Equal(2, e.GetProperty("rules").GetProperty("mene").GetInt32());
                }
                // round 2: the round's winner throws the jack (mid round), then the game drops off and comes back
                await Wait(500);
                if (round2[3] == "0") await Sync(bridge, FormattableString.Invariant($"shared\tbl\tt\t{q}\t-3480\t2660"));
                else await Tell(new { @throw = new[] { -34.8, 26.6 } });
                await Web(m => m.TryGetProperty("rules", out _) && m.GetProperty("q").GetInt64() == q + 1);
                var mid = await GameAt(++q);
                await Wait(4000);
                string before = Game(mid);
                await bridge.DisposeAsync();
                bridge = PlayerBridge.Open(dir.FullName, endpoint);
                var back = await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0 && h[1] != own && Row(rows, "boule") != null);
                var again = Row(back, "boule")!;
                Assert.Equal(q, Q(again));
                Assert.Equal(before, Game(again));
                Assert.Equal(WebRules(last), Game(again));
                // the old throw sent again after the reconnect is stale: no second result
                await Sync(bridge, FormattableString.Invariant($"shared\tbl\tt\t{q - 1}\t-3480\t2660"));
                await Shared(rows => rows.Any(r => r.EndsWith("\tblw\tstale", StringComparison.Ordinal)));
                await Wait(800);
                Assert.Equal(q, Q(Row(await Shared(_ => true), "boule")!));
                Assert.Equal(Enumerable.Range((int)seenQ[0], seenQ.Count).Select(v => (long)v), seenQ); // every result once, in order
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
