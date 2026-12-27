using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2691: the computers shared between the Windows game (through the launcher's SharedComputers) and the web's ComputerHub /
// CinemaPlayer and #2241 screen share, over the local Worker (cloudflare/dev.mjs) with a web player built from the web's own
// code (tools/unreal-engine/tests/pc-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    // a Klossar picture as the game offers it: T T T on the bottom row, a T in its second turn at (4, 5), I next
    static readonly string GameCells = new string('0', 190) + "333" + new string('0', 7);
    const string GameFrame = "190TTT7|T21101112,4,5|I|120,2,1|r"; // src/screenshare.js encodeBlocks of the same game

    [Fact]
    public void ComputerCommandsAreTheRoomsOwn()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tpc\tlounge\tclaim\t0", "shared\tpc\tpc-lime\tx\t0", "shared\tpc\tpc-lime\tpower\t3",
            "shared\tpc\tpc-lime\tpower\t3\t2", "shared\tpc\tpc-lime\tapp\t3\tdoom", "shared\tpc\tpc-lime\tapp\t-3\tblocks",
            "shared\tpc\tpc-lime\tclaim\t1\t2", "shared\tscr\tpc-lime\tmeteors\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr",
            "shared\tscr\tpc-lime\tblocks\t" + GameCells[1..] + "\t2\t1\t4\t5\t0\t120\t2\t1\tr",
            "shared\tscr\tpc-lime\tblocks\t" + GameCells + "\t7\t1\t4\t5\t0\t120\t2\t1\tr",
            "shared\tscr\tpc-lime\tblocks\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tx",
            "shared\tpc\tpc-lime\tselect\t3\tnot-a-film", "shared\tpc\tpc-lime\tpause\t3\t-1", "shared\tpc\tpc-lime\tseek\t3\t999999999",
            "shared\tpc\tpc-lime\tplay\t3\t1" })  // #3221: the film commands' own checks
            Assert.False(room.Offer(input), input);
        foreach (string input in new[] { "shared\tpc\tpc-lime\tclaim\t0", "shared\tpc\tpc-cyan\tpower\t4\t1", "shared\tpc\tpc-lime\tapp\t5\tblocks",
            "shared\tpc\tpc-home\trelease\t7", "shared\tpc\tpc-olof\tselect\t8\taqz-KE-bpKQ", "shared\tpc\tpc-olof\tpause\t9\t12.5" })
            Assert.True(room.Offer(input), input);
        string[] expected = ["""{"t":"cinema","k":"claim","screen":"pc-lime"}""", """{"t":"cinema","k":"power","q":4,"screen":"pc-cyan","on":true}""",
            """{"t":"cinema","k":"app","q":5,"screen":"pc-lime","app":"blocks"}""", """{"t":"cinema","k":"release","screen":"pc-home"}""",
            """{"t":"cinema","k":"select","q":8,"screen":"pc-olof","v":"aqz-KE-bpKQ"}""", """{"t":"cinema","k":"pause","q":9,"screen":"pc-olof","p":12.5}"""];
        foreach (string json in expected)
            using (var d = JsonDocument.Parse(room.Next()!.Json)) Assert.Equal(json, d.RootElement.GetRawText());
    }

    [Fact]
    public void KlossarPicturesAreTheWebsEncoding()
    {
        // the game's picture goes out as encodeBlocks text, only while we control the computer running Klossar
        var room = new SharedRoom();
        using (var w = JsonDocument.Parse("""{"t":"w","i":"self"}""")) room.Receive("w", w.RootElement, id => id);
        Assert.True(room.Offer("shared\tscr\tpc-lime\tblocks\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr"));
        Assert.Null(room.Next("self", _ => true)); // (no room state yet)
        void State(string owner, string app, int q)
        {
            using var m = JsonDocument.Parse($$"""{"t":"cinema","screen":"pc-lime","k":"state","s":{"q":{{q}},"owner":{{owner}},"name":"Klara","video":"","playing":false,"position":0,"at":1,"app":"{{app}}","power":true},"now":2}""");
            room.Receive("cinema", m.RootElement, id => id);
        }
        State("\"self\"", "blocks", 3);
        Assert.Null(room.Next("self", _ => false)); // nobody else in the computer's room
        var sent = JsonDocument.Parse(room.Next("self", _ => true)!.Json).RootElement;
        Assert.Equal(GameFrame, sent.GetProperty("f").GetString());
        Assert.Equal("blocks", sent.GetProperty("app").GetString());
        Assert.Null(room.Next("self", _ => true)); // (at most SCREEN_SHARE.hz a second, the same picture every keyMs)
        State("\"webb1\"", "blocks", 4);
        Assert.True(room.Offer("shared\tscr\tpc-lime\tblocks\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr"));
        Thread.Sleep(300);
        Assert.Null(room.Next("self", _ => true)); // (not ours any more)
        // the owner's relayed picture comes back as the game's fields; an older number, or a bad frame does not (the room relays only the owner's)
        void Frame(string from, long n, string f)
        {
            using var m = JsonDocument.Parse(JsonSerializer.Serialize(new { t = "scr", screen = "pc-lime", app = "blocks", n, f, i = from }));
            room.Receive("scr", m.RootElement, id => id);
        }
        Assert.Equal(GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr", SharedComputers.Decode(GameFrame));
        Frame("webb1", 10, GameFrame);
        string Picture() => room.Snapshot("self").Split('\n').SingleOrDefault(r => r.StartsWith("pcscr\t", StringComparison.Ordinal)) ?? "";
        Assert.Equal("pcscr\tpc-lime\t10\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr", Picture());
        Frame("webb1", 9, "200||O|0,0,1|i");
        Frame("webb1", 12, "200|T00000000,1,1|O|0,0,1|i"); // (not one of T's turns)
        Frame("webb1", 13, "199|||0,0,1|i");
        Assert.Equal("pcscr\tpc-lime\t10\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr", Picture());
        Frame("webb1", 14, "200|||0,0,1|o");
        Assert.Equal("pcscr\tpc-lime\t14\t" + new string('0', 200) + "\t-1\t0\t0\t0\t-1\t0\t0\t1\to", Picture());
        State("null", "blocks", 5);
        Assert.Equal("", Picture()); // (nobody controls: no picture)
    }

    [Fact]
    public void ComputerRowsMatchTheGameFixture()
    {
        // tools/unreal-engine/wire/computers-shared.json: the real RoomCinema's messages for Lime and its relay of the web's
        // Klossar picture (pc-wire.mjs), and the rows test_computers_shared.py feeds the game, after each message
        string file = Path.Combine(Root(), "tools/unreal-engine/wire/computers-shared.json");
        var node = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(file))!;
        var room = new SharedRoom();
        var rows = new List<string[]>();
        string own = "self";
        static bool Ours(string r) => r.StartsWith("pc\t", StringComparison.Ordinal) || r.StartsWith("pcscr\t", StringComparison.Ordinal)
            || r.Contains("\tpcno\t", StringComparison.Ordinal);
        foreach (var message in node["messages"]!.AsArray())
        {
            using var m = JsonDocument.Parse(message!.ToJsonString());
            string kind = m.RootElement.GetProperty("t").GetString()!;
            room.Receive(kind, m.RootElement, id => id);
            if (kind == "w") own = m.RootElement.GetProperty("i").GetString()!;
            rows.Add(room.Snapshot(own).Split('\n').Where(Ours)
                .Select(r => r.Contains("\tpcno\t", StringComparison.Ordinal) ? "N" + r[r.IndexOf('\t', StringComparison.Ordinal)..] : r).ToArray());
        }
        var made = new System.Text.Json.Nodes.JsonArray(rows.Select(r => (System.Text.Json.Nodes.JsonNode)new System.Text.Json.Nodes.JsonArray(
            r.Select(x => (System.Text.Json.Nodes.JsonNode)System.Text.Json.Nodes.JsonValue.Create(x)!).ToArray())).ToArray());
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_FIXTURE") == "1")
        {
            node["rows"] = made;
            File.WriteAllText(file, node.ToJsonString(new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }) + "\n");
        }
        Assert.Equal(node["rows"]!.ToJsonString(), made.ToJsonString());
        static string Pc(string[] r) => r.Single(x => x.StartsWith("pc\t", StringComparison.Ordinal));
        Assert.Empty(rows[0]);                                                     // the welcome alone says nothing
        Assert.Equal("pc\tpc-lime\t0\t0\t0\tmenu\t\t\t0\t0", Pc(rows[1]));               // entering: off, nobody
        Assert.Equal("pc\tpc-lime\t1\t0\t1\tmenu\t\t\t0\t0", Pc(rows[2]));               // switched on: the start page
        Assert.Equal("pc\tpc-lime\t3\t2\t1\tblocks\tWebb\t\t0\t0", Pc(rows[4]));         // the web plays Klossar
        Assert.Single(rows[5], x => x.StartsWith("pcscr\tpc-lime\t1001\t", StringComparison.Ordinal)); // its picture
        Assert.Single(rows[6], x => x.StartsWith("pcscr\tpc-lime\t1002\t", StringComparison.Ordinal)); // the newest only
        Assert.Contains(rows[7], r => r.EndsWith("\tpcno\tpc-lime\towned", StringComparison.Ordinal)); // refused while the web controls
        Assert.DoesNotContain(rows[9], x => x.StartsWith("pcscr\t", StringComparison.Ordinal)); // nobody controls: no picture
        Assert.Equal("pc\tpc-lime\t5\t1\t1\tblocks\tKlara\t\t0\t0", Pc(rows[10]));       // the game in control
        Assert.Equal("menu", Pc(rows[11]).Split('\t')[5]);
        Assert.Empty(rows[14]);                                                    // a new welcome forgets the computer
        Assert.Equal("pc\tpc-lime\t8\t0\t1\tblocks\t\t\t0\t0", Pc(rows[15]));            // ... until the room tells it again
        Assert.Equal("pc\tpc-lime\t9\t0\t0\tmenu\t\t\t0\t0", Pc(rows[16]));              // switched off by the web
        // #3221: the game's film: YouTube with the video, playing from 0, then paused at 0:04 (the position moves on only
        // while playing, so the paused row is exact); released, the film stays
        string[] film = Pc(rows[19]).Split('\t');
        Assert.Equal(["youtube", "Klara", "aqz-KE-bpKQ", "1"], film[5..9]);
        Assert.Equal("pc\tpc-lime\t13\t1\t1\tyoutube\tKlara\taqz-KE-bpKQ\t0\t4", Pc(rows[20]));
        Assert.Equal("pc\tpc-lime\t14\t0\t1\tyoutube\t\taqz-KE-bpKQ\t0\t4", Pc(rows[21]));
    }

    [Fact]
    public async Task TheGameAndWebPlayersShareTheComputersThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(180));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-pc-");
        var log = new List<string>();
        const string Client = "tools/unreal-engine/tests/pc-web-client.mjs";
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player and the game stand in the clubhouse's computer corner, within reach of Lime and Turkos
            double[] webAt = [-1495.5, 0, -1501.8];
            await using var web = await TvWebPlayer.Join(port, "Webb", webAt, ct, Client);
            await web.State("pc-lime", _ => true, ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string frame = Frame(x: -149500, y: -150200, z: 0);
            async Task<string[]> Rows() => (await Sync(bridge, frame, "Shared")).Split('\n');
            bool playing = true;
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Rows(); await Task.Delay(150, ct); } }, ct);
            async Task<string[]> Pc(string screen, Func<string[], bool> ready)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 10000; ; await Task.Delay(60, ct))
                {
                    var all = (await Rows()).Where(r => r.StartsWith($"pc\t{screen}\t", StringComparison.Ordinal)).ToArray();
                    Assert.True(all.Length <= 1, $"one row per computer: {string.Join(" | ", all)}");
                    if (all.Length == 1) { last = all[0].Split('\t'); if (last.Length == 10 && ready(last)) { log.Add(all[0]); return last; } }
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"no {screen} row: {string.Join('|', last)}");
                }
            }
            async Task Game(string screen, string kind, string q, params string[] args) =>
                await Sync(bridge, string.Join('\t', ["shared", "pc", screen, kind, q, .. args]));
            long lastEvent = 0; // (each refusal must be a new event)
            bool NewRefusal(string x, string screen, string why) => x.EndsWith($"\tpcno\t{screen}\t{why}", StringComparison.Ordinal)
                && long.Parse(x[..x.IndexOf('\t', StringComparison.Ordinal)], CultureInfo.InvariantCulture) > lastEvent;
            async Task<string> Refused(string screen, string why)
            {
                var rows = await Until(() => Sync(bridge, frame, "Shared"), r => r.Any(x => NewRefusal(x, screen, why)), ct);
                string row = rows.First(x => NewRefusal(x, screen, why));
                lastEvent = long.Parse(row[..row.IndexOf('\t', StringComparison.Ordinal)], CultureInfo.InvariantCulture);
                log.Add(row);
                return row;
            }

            // 1. entering: the room's computer, switched off, nobody controls, the start page
            var row = await Pc("pc-lime", _ => true);
            Assert.Equal(["0", "0", "menu"], row[3..6]);
            string gameId = (await Rows())[0].Split('\t')[1];
            // 2. the game's E switches it on: the web's computer is on too, once
            int before = web.Seen.Count;
            await Game("pc-lime", "power", row[2], "1");
            var seen = await web.State("pc-lime", e => e.GetProperty("power").ValueKind == JsonValueKind.True, ct);
            row = await Pc("pc-lime", r => r[4] == "1");
            Assert.Single(web.Seen.Skip(before), e => e.TryGetProperty("k", out _) && e.GetProperty("screen").GetString() == "pc-lime");
            // 3. the web takes control and starts Klossar: the game sees who controls and the web's own picture
            await web.Do(new { claim = "pc-lime" });
            row = await Pc("pc-lime", r => r[3] == "2");
            Assert.Equal("Webb", row[6]);
            await web.State("pc-lime", e => e.GetProperty("owns").GetBoolean(), ct);
            await web.Do(new { app = new object[] { "pc-lime", "blocks" } });
            row = await Pc("pc-lime", r => r[5] == "blocks");
            await web.Do(new { start = "pc-lime" });
            await web.Do(new { play = new object[] { "pc-lime", "hard" } });
            var pictures = await Until(() => Sync(bridge, frame, "Shared"), r => r.Count(x => x.StartsWith("pcscr\tpc-lime\t", StringComparison.Ordinal)) == 1
                && r.Single(x => x.StartsWith("pcscr\t", StringComparison.Ordinal)).Split('\t')[3].Any(c => c != '0'), ct);
            string picture = pictures.Single(x => x.StartsWith("pcscr\t", StringComparison.Ordinal));
            log.Add(picture);
            var p = picture.Split('\t');
            bool Sent(JsonElement e) => e.TryGetProperty("sent", out _) && e.GetProperty("n").GetInt64() == long.Parse(p[2], CultureInfo.InvariantCulture);
            var source = web.Seen.Any(Sent) ? web.Seen.Last(Sent) : await web.Next(Sent, ct);
            Assert.Equal(SharedComputers.Decode(source.GetProperty("f").GetString()!), string.Join('\t', p[3..])); // (the web's very frame)
            Assert.Equal(13, p.Length);
            // ... and its control is the web's alone: the game's claim, power and app are refused for this computer
            await Game("pc-lime", "claim", row[2]);
            await Refused("pc-lime", "owned");
            await Game("pc-lime", "power", row[2], "0");
            await Refused("pc-lime", "owned");
            await Game("pc-lime", "app", row[2], "menu");
            await Refused("pc-lime", "owner");
            // 4. the web leaves the computer (the panel closes): nobody controls, no picture
            await web.Do(new { close = "pc-lime" });
            row = await Pc("pc-lime", r => r[3] == "0");
            Assert.DoesNotContain(await Rows(), x => x.StartsWith("pcscr\t", StringComparison.Ordinal));
            // 5. the game takes control and plays: the web sees the game's picture as the game drew it; its claim is refused
            await Game("pc-lime", "claim", row[2]);
            row = await Pc("pc-lime", r => r[3] == "1");
            await web.State("pc-lime", e => e.GetProperty("owner").GetString() == gameId, ct);
            await Sync(bridge, "shared\tscr\tpc-lime\tblocks\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr");
            var shown = await web.Next(e => e.TryGetProperty("scr", out _), ct);
            Assert.Equal(GameFrame, shown.GetProperty("f").GetString());
            Assert.Equal(gameId, shown.GetProperty("from").GetString());
            var decoded = shown.GetProperty("frame");
            Assert.Equal("T", decoded.GetProperty("piece").GetProperty("type").GetString());
            Assert.Equal(120, decoded.GetProperty("score").GetInt32());
            log.Add("web " + shown.GetProperty("f").GetString());
            await Task.Delay(1000, ct);
            await web.Do(new { claim = "pc-lime" });
            Assert.Equal("Någon annan styr skärmen just nu.", (await web.Next(e => e.TryGetProperty("why", out var w) && w.GetString() == "owned", ct)).GetProperty("notice").GetString());
            Assert.Single(web.Seen, e => e.TryGetProperty("scr", out _)); // (the same picture: no duplicate before keyMs)
            // 6. per screen: the web controls Turkos at the same time; the game cannot change it
            await web.Do(new { power = new object[] { "pc-cyan", true } });
            await web.State("pc-cyan", e => e.GetProperty("power").ValueKind == JsonValueKind.True, ct);
            await web.Do(new { claim = "pc-cyan" });
            var cyan = await Pc("pc-cyan", r => r[3] == "2" && r[4] == "1");
            await Game("pc-cyan", "claim", cyan[2]);
            await Refused("pc-cyan", "owned");
            await Game("pc-cyan", "app", cyan[2], "blocks");
            await Refused("pc-cyan", "owner");
            Assert.Equal("1", (await Pc("pc-lime", _ => true))[3]); // (Lime stays the game's)
            // 7. the game's app choice reaches the web: the start page, then Klossar again
            row = await Pc("pc-lime", _ => true);
            await Game("pc-lime", "app", row[2], "menu");
            await web.State("pc-lime", e => e.GetProperty("app").GetString() == "menu", ct);
            row = await Pc("pc-lime", r => r[5] == "menu");
            await Game("pc-lime", "app", row[2], "blocks");
            await web.State("pc-lime", e => e.GetProperty("app").GetString() == "blocks", ct);
            row = await Pc("pc-lime", r => r[5] == "blocks");
            await Game("pc-lime", "release", row[2]);
            row = await Pc("pc-lime", r => r[3] == "0");
            // 8. the game drops out while the web switches Lime off, then comes back: the room's computer at once
            string welcomes = (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal));
            Volatile.Write(ref playing, false);
            await Dropped(bridge, ct);
            await web.Do(new { power = new object[] { "pc-lime", false } });
            await web.State("pc-lime", e => e.GetProperty("power").ValueKind == JsonValueKind.False, ct);
            Volatile.Write(ref playing, true);
            row = await Pc("pc-lime", r => r[4] == "0");
            Assert.NotEqual(welcomes, (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal))); // a new connection
            Assert.Equal(gameId, (await Rows())[0].Split('\t')[1]);
            Assert.Equal(["0", "0", "menu"], row[3..6]);
            Assert.Equal(["2", "1"], (await Pc("pc-cyan", _ => true))[3..5]); // (Turkos as the web left it)
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_PC_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
