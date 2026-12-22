using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading.Channels;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2684: the shared campus football between the Windows game (through the launcher's SharedFootball) and the web.
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void FootballCommandsAreTheRoomsOwn()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tft\tshoot\t0", "shared\tft\ttake\t2", "shared\tft\ttake\t0\t1", "shared\tft\tkick\t0",
            "shared\tft\tkick\t0\t0\t0\t1\t0", "shared\tft\tkick\t0\t0\t-1\t2\t0", "shared\tft\tkick\t0\t0\t-1\t1\t1.5", "shared\tft\tkick\t0\tNaN\t1\t1\t0" })
            Assert.False(room.Offer(input), input);
        Assert.True(room.Offer("shared\tft\ttake\t1"));
        Assert.True(room.Offer("shared\tft\tkick\t1\t0\t-2\t1\t0.25"));
        Assert.True(room.Offer("shared\tft\tdrop\t0"));
        string[] sent = [room.Next()!.Json, room.Next()!.Json, room.Next()!.Json];
        Assert.Equal("""{"t":"ft","k":"take","b":1,"n":1}""", sent[0]);
        Assert.Equal("""{"t":"ft","k":"kick","b":1,"n":2,"d":[0,-1],"w":1,"l":0.25}""", sent[1]);
        Assert.Equal("""{"t":"ft","k":"drop","b":0,"n":3}""", sent[2]);
    }

    static string[] FootballRows(SharedRoom room) =>
        room.Snapshot("self").Split('\n').Where(r => r.StartsWith("football\t", StringComparison.Ordinal))
            .Select(r => { var f = r.Split('\t'); f[2] = "0"; return string.Join('\t', f); }).ToArray();

    [Fact]
    public void FootballRowsMatchTheGameFixture()
    {
        // tools/unreal-engine/wire/football-shared.json: the real room's messages and the rows test_football_shared.py feeds the game
        string file = Path.Combine(Root(), "tools/unreal-engine/wire/football-shared.json");
        var node = JsonNode.Parse(File.ReadAllText(file))!;
        var room = new SharedRoom();
        var rows = new List<string>();
        foreach (var message in node["messages"]!.AsArray())
        {
            using var m = JsonDocument.Parse(message!.ToJsonString());
            string kind = m.RootElement.TryGetProperty("t", out var t) ? t.GetString()! : "";
            room.Receive(kind, m.RootElement, id => id);
            if (kind != "s") rows.AddRange(FootballRows(room));
        }
        var made = new JsonArray(rows.Select(r => (JsonNode)JsonValue.Create(r)!).ToArray());
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_FIXTURE") == "1")
        {
            node["rows"] = made;
            File.WriteAllText(file, node.ToJsonString(new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }) + "\n");
        }
        Assert.Equal(node["rows"]!.ToJsonString(), made.ToJsonString());
        Assert.Equal(4, rows.Count);
        // the held ball sits at webb's feet as src/footballphysics.js footballFeet put it in the room's own snapshot
        var held = node["messages"]![2]!["s"]!["balls"]![1]!["p"]!.AsArray().Select(v => v!.GetValue<double>() * 100).ToArray();
        string[] f = rows[1].Split('\t');
        Assert.Equal("2", f[5 + 8 + 6]);
        Assert.InRange(Math.Abs(double.Parse(f[5 + 8], CultureInfo.InvariantCulture) - held[0]), 0, .01);
        Assert.InRange(Math.Abs(double.Parse(f[5 + 9], CultureInfo.InvariantCulture) - held[1]), 0, .01);
        Assert.Equal(("0", "1"), (rows[3].Split('\t')[3], rows[3].Split('\t')[4]));
    }

    [Fact]
    public void FootballCreditsFollowOnlyTheCurrentMatchAndKeepFormerScorers()
    {
        var fixture = JsonNode.Parse(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/wire/football-shared.json")))!;
        var messages = fixture["messages"]!.AsArray();
        var room = new SharedRoom();
        void Receive(string kind, JsonNode message) => room.Receive(kind, JsonSerializer.SerializeToElement(message), id => id);
        string? Credits(string own) => room.Snapshot(own).Split('\n').SingleOrDefault(r => r.StartsWith("football-credits\t", StringComparison.Ordinal));
        Receive("w", messages[0]!);
        Assert.Equal("football-credits\tfixtureepoch01\tself", Credits("self"));
        var goal = messages.Last()!;
        Receive("ft", goal);
        Receive("ft", messages[2]!); // delayed snapshot from before the goal
        string expected = "football-credits\tfixtureepoch01\tself\twebb\t1";
        Assert.Equal(expected, Credits("self"));
        foreach (string bad in new[] { """[["a",1],["a",2]]""", """[["bad\tid",1]]""", """[["a",1000001]]""",
            """[["a",-1]]""", """[["a",0.5]]""", """[["a","1"]]""", "null", "[1]" })
        {
            var broken = goal.DeepClone();
            broken["s"]!["credits"] = JsonNode.Parse(bad);
            Receive("ft", broken);
            Assert.Equal(expected, Credits("self"));
        }
        var fresh = messages[0]!.DeepClone();
        fresh["football"]!["s"]!["epoch"] = "next";
        Receive("ft", fresh["football"]!);
        Assert.Equal(expected, Credits("self"));
        Receive("w", fresh);
        Assert.Equal("football-credits\tnext\tback", Credits("back"));
        Assert.Null(Credits(""));
        room.Reset();
        Assert.Null(Credits("back"));
    }

    [Fact]
    public async Task FootballIsSharedWithTheWebLateJoinersAndAReconnectingGame()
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
        var dir = Directory.CreateTempSubdirectory("lunden-football-");
        Process? web = null;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true };
            info.ArgumentList.Add("tools/unreal-engine/tests/football-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString()); info.ArgumentList.Add("Webb");
            web = Process.Start(info)!;
            var lines = Channel.CreateUnbounded<JsonElement>();
            _ = Task.Run(async () => { while (await web.StandardOutput.ReadLineAsync() is { } l) { using var d = JsonDocument.Parse(l); await lines.Writer.WriteAsync(d.RootElement.Clone()); } });
            var scores = new List<string>();
            JsonElement last = default;
            async Task<JsonElement> Web(Func<JsonElement, bool> accept)
            {
                while (true)
                {
                    var m = await lines.Reader.ReadAsync(ct);
                    if (m.TryGetProperty("score", out var s)) { last = m; string text = string.Join(',', s.EnumerateArray()); if (scores.Count == 0 || scores[^1] != text) scores.Add(text); }
                    if (accept(m)) return m;
                }
            }
            async Task Tell(object command) { await web.StandardInput.WriteLineAsync(JsonSerializer.Serialize(command)); await web.StandardInput.FlushAsync(); }
            string webId = (await Web(m => m.TryGetProperty("welcome", out _))).GetProperty("welcome").GetString()!;
            await Web(m => m.TryGetProperty("score", out _));
            // the pitch (src/config.js FOOTBALL): centre (-262, -21), 24 m long along z; the game faces -z (Unreal yaw -90)
            double gx = -26350, gy = -2100 + 65;
            string Frame0() => Frame(x: gx, y: gy, z: 290, yaw: -90);
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            try
            {
                string[]? credits = null;
                async Task<string[]> Row(Func<string[], bool> ready, CancellationToken stop = default)
                {
                    while (true) {
                        stop.ThrowIfCancellationRequested();
                        await Sync(bridge, Frame0());
                        try {
                            using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                                FileAccess.Read, FileShare.Read | FileShare.Delete);
                            string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                            string[]? row = rows.FirstOrDefault(r => r.StartsWith("football\t", StringComparison.Ordinal))?.Split('\t');
                            if (row != null && ready(row))
                            {
                                credits = rows.Single(r => r.StartsWith("football-credits\t", StringComparison.Ordinal)).Split('\t');
                                Assert.Equal(rows[0].Split('\t')[1], credits[2]);
                                return row;
                            }
                        } catch (FileNotFoundException) { }
                        await Task.Delay(60, ct);
                    }
                }
                async Task Wait(int ms) { for (long end = Environment.TickCount64 + ms; Environment.TickCount64 < end;) { await Sync(bridge, Frame0()); await Task.Delay(80, ct); } }
                static string Score(string[] r) => r[3] + "," + r[4];
                static int Owner(string[] r, int b) => int.Parse(r[5 + 8 * b + 6], CultureInfo.InvariantCulture);
                var first = await Row(_ => true);
                Assert.Equal("0,0", Score(first));
                string epoch = first[1].Split(':')[0];

                // both platforms take a ball: the game the first, the web the second
                await Sync(bridge, "shared\tft\ttake\t0");
                await Tell(new { at = new[] { -260.5, -21.65 }, r = Math.PI }); // (facing +z: the ball at the feet is at v 0)
                await Wait(300);
                await Tell(new { take = 1 });
                var owners = await Web(m => m.TryGetProperty("owners", out var o) && o[0].ValueKind == JsonValueKind.String && o[1].ValueKind == JsonValueKind.String);
                string gameId = owners.GetProperty("owners")[0].GetString()!;
                Assert.Equal(webId, owners.GetProperty("owners")[1].GetString());
                var both = await Row(r => Owner(r, 0) == 1 && Owner(r, 1) == 2);
                // the web's ball at the web player's feet in the game's row (src/footballphysics.js footballFeet: -21.65 + 0.65)
                Assert.InRange(double.Parse(both[5 + 8], CultureInfo.InvariantCulture), 149, 151);
                Assert.InRange(double.Parse(both[5 + 9], CultureInfo.InvariantCulture), -1, 1);

                // the game dribbles to the near goal and shoots: one goal for the first side, seen on both platforms
                for (double y = gy - 120; y >= -2100 - 1040; y -= 120) { gy = y; gx = Math.Min(-26250, gx + 25); await Wait(200); } // (off the post line: u -0.5 m)
                gy = -2100 - 1040; await Wait(250);
                await Sync(bridge, "shared\tft\tkick\t0\t0\t-1\t1\t0");
                await Wait(1000); // (the game's own ball is in the net by now: it asks the room, as src/football.js does)
                await Sync(bridge, "shared\tft\tq\t0");
                var seen = new List<string>();
                using (var limit = CancellationTokenSource.CreateLinkedTokenSource(ct))
                {
                    limit.CancelAfter(8000);
                    try { await Row(r => { seen.Add(string.Join(' ', r.Skip(3))); return Score(r) == "1,0"; }, limit.Token); }
                    catch (OperationCanceledException) when (!ct.IsCancellationRequested) { }
                }
                Assert.True(seen.Count > 0 && seen[^1].StartsWith("1 0", StringComparison.Ordinal), string.Join("\n", seen.Distinct().Take(12)));
                await Web(m => m.TryGetProperty("score", out var s) && string.Join(',', s.EnumerateArray()) == "1,0");
                Assert.Equal(gameId, last.GetProperty("credits")[0][0].GetString());
                Assert.Equal(new[] { "football-credits", epoch, gameId, gameId, "1" }, credits);
                await Wait(2500); // (the ball rests in the net and comes home; the room advances on every presence frame)
                await Sync(bridge, "shared\tft\tkick\t0\t0\t-1\t1\t0"); // the same kick again: the ball is no longer ours
                await Wait(600);
                Assert.Equal("1,0", Score(await Row(_ => true)));

                // the web dribbles its ball to the far goal and scores
                for (double v = .5; v <= 9.0; v += 1.1) { await Tell(new { at = new[] { -261.5, -21 + v }, r = Math.PI }); await Wait(200); }
                await Tell(new { kick = 1, d = new[] { 0, 1 }, w = 1 });
                await Wait(1000);
                await Tell(new { ask = 1 });
                await Row(r => Score(r) == "1,1");
                await Web(m => m.TryGetProperty("score", out var s) && string.Join(',', s.EnumerateArray()) == "1,1");

                Assert.Equal(new[] { "football-credits", epoch, gameId, gameId, "1", webId, "1" }, credits);

                // a late joiner gets the same match in its welcome
                using (var late = new ClientWebSocket())
                {
                    late.Options.SetRequestHeader("Origin", "https://solwation.github.io");
                    await late.ConnectAsync(new Uri(endpoint + "?n=Sen"), ct);
                    var welcome = await WaitFor(late, m => m.GetProperty("t").GetString() == "w", ct);
                    var s = welcome.GetProperty("football").GetProperty("s");
                    Assert.Equal(epoch, s.GetProperty("epoch").GetString());
                    Assert.Equal("1,1", string.Join(',', s.GetProperty("score").EnumerateArray()));
                    Assert.Equal(2, s.GetProperty("credits").GetArrayLength());
                }

                // the game drops off after the goals and comes back: the same match, the goals counted once
                await bridge.DisposeAsync();
                await Task.Delay(500, ct);
                bridge = PlayerBridge.Open(dir.FullName, endpoint);
                var back = await Row(r => r[1].StartsWith(epoch + ":", StringComparison.Ordinal));
                Assert.Equal("1,1", Score(back));
                Assert.Equal(new[] { gameId, "1", webId, "1" }, credits![3..]);
                await Wait(1500);
                Assert.Equal("1,1", Score(await Row(_ => true)));
                Assert.Equal(new[] { "0,0", "1,0", "1,1" }, scores); // (each goal applied once, in order)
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
