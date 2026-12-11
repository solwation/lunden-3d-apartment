using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2695: Meteoriter's onlooker picture and the computer games' shared top lists, against the web's own code
// (tools/unreal-engine/tests/meteors-wire.mjs runs src/screenshare.js; cloudflare/games.js answers the lists).
public sealed partial class PlayerBridgeTests
{
    static JsonElement MeteorCases()
    {
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("tools/unreal-engine/tests/meteors-wire.mjs");
        using var node = Process.Start(start)!;
        string json = node.StandardOutput.ReadToEnd();
        node.WaitForExit();
        Assert.Equal(0, node.ExitCode);
        return JsonDocument.Parse(json).RootElement.Clone();
    }

    [Fact]
    public void MeteoriterPicturesAreTheWebsEncoding()
    {
        foreach (var c in MeteorCases().EnumerateArray())
        {
            string why = c.GetProperty("why").GetString()!, f = c.GetProperty("f").GetString()!;
            string[] offer = c.GetProperty("offer").EnumerateArray().Select(x => x.GetString()!).ToArray();
            // the game's state becomes the web's very frame text (the vector form, or the grid when the rocks do not fit)
            Assert.Equal(f, SharedComputers.EncodeMeteors(offer));
            // the web's frame comes back as the decoded picture decodeMeteors gives
            string[] row = SharedComputers.DecodeMeteors(f)!.Split('\t');
            var d = c.GetProperty("decoded");
            Assert.Equal(d.GetProperty("score").GetInt64().ToString(CultureInfo.InvariantCulture), row[0]);
            Assert.Equal(d.GetProperty("wave").GetInt64().ToString(CultureInfo.InvariantCulture), row[1]);
            Assert.Equal(d.GetProperty("lives").GetInt32().ToString(CultureInfo.InvariantCulture), row[2]);
            Assert.Equal(d.GetProperty("running").GetBoolean() ? "r" : d.GetProperty("over").GetBoolean() ? "o" : "i", row[3]);
            var ship = d.GetProperty("ship");
            Assert.Equal(ship.GetProperty("alive").GetBoolean() ? "1" : "0", row[4]);
            Assert.Equal(ship.GetProperty("safeUntil").GetDouble() > 0 ? "1" : "0", row[5]);
            Assert.Equal(d.GetProperty("input").GetProperty("thrust").GetBoolean() ? "1" : "0", row[6]);
            Assert.Equal((d.GetProperty("ms").GetInt32() / 60).ToString(CultureInfo.InvariantCulture), row[7]);
            static double R(string s) => double.Parse(s, CultureInfo.InvariantCulture);
            void Near(double want, double got) => Assert.True(Math.Abs(want - got) < 1e-3, $"{why}: {want} vs {got}");
            Near(ship.GetProperty("x").GetDouble(), R(row[8]));
            Near(ship.GetProperty("y").GetDouble(), R(row[9]));
            Near(ship.GetProperty("a").GetDouble(), R(row[10]));
            var bullets = row[11].Length == 0 ? [] : row[11].Split(';');
            Assert.Equal(d.GetProperty("bullets").GetArrayLength(), bullets.Length);
            foreach (var (b, i) in d.GetProperty("bullets").EnumerateArray().Select((b, i) => (b, i)))
            {
                var xy = bullets[i].Split(',');
                Near(b.GetProperty("x").GetDouble(), R(xy[0]));
                Near(b.GetProperty("y").GetDouble(), R(xy[1]));
            }
            var rocks = row[12].Length == 0 ? [] : row[12].Split(';');
            Assert.True(d.GetProperty("rocks").GetArrayLength() == rocks.Length, why);
            foreach (var (r, i) in d.GetProperty("rocks").EnumerateArray().Select((r, i) => (r, i)))
            {
                var v = rocks[i].Split(',');
                Near(r.GetProperty("x").GetDouble(), R(v[0]));
                Near(r.GetProperty("y").GetDouble(), R(v[1]));
                Near(r.GetProperty("spin").GetDouble(), R(v[2]));
                Assert.Equal(r.GetProperty("size").GetInt32().ToString(CultureInfo.InvariantCulture), v[3]);
            }
        }
        // the strict checks: a bad mode, too many lives, an unknown size, a trailing line, too many bullets
        Assert.Null(SharedComputers.EncodeMeteors(["shared", "scr", "pc-lime", "meteors", "0", "1", "3", "x", "1", "0", "0", "0", "1", "1", "0", "", ""]));
        Assert.Null(SharedComputers.EncodeMeteors(["shared", "scr", "pc-lime", "meteors", "0", "1", "4", "r", "1", "0", "0", "0", "1", "1", "0", "", ""]));
        Assert.Null(SharedComputers.EncodeMeteors(["shared", "scr", "pc-lime", "meteors", "0", "1", "3", "r", "1", "0", "0", "0", "1", "1", "0", "", "1,1,0,3"]));
        Assert.Null(SharedComputers.DecodeMeteors("0,1,3,r|BAAAA||v\n"));
        Assert.Null(SharedComputers.DecodeMeteors("0,1,3,r|BAAAA|AAAAAAAAAAAAAAAAAAAAAAAA|v"));
        Assert.Null(SharedComputers.DecodeMeteors("0,1,4,r|BAAAA||v"));
        Assert.NotNull(SharedComputers.DecodeMeteors("0,1,3,r|BAAAA||v"));
    }

    [Fact]
    public void MeteoriterPicturesGoOutAndComeBackPerApp()
    {
        var cases = MeteorCases().EnumerateArray().ToArray();
        string[] offer = cases[2].GetProperty("offer").EnumerateArray().Select(x => x.GetString()!).ToArray();
        string f = cases[2].GetProperty("f").GetString()!;
        var room = new SharedRoom();
        using (var w = JsonDocument.Parse("""{"t":"w","i":"self"}""")) room.Receive("w", w.RootElement, id => id);
        void State(string owner, string app, int q)
        {
            using var m = JsonDocument.Parse($$"""{"t":"cinema","screen":"pc-lime","k":"state","s":{"q":{{q}},"owner":{{owner}},"name":"Klara","video":"","playing":false,"position":0,"at":1,"app":"{{app}}","power":true},"now":2}""");
            room.Receive("cinema", m.RootElement, id => id);
        }
        Assert.True(room.Offer(string.Join('\t', offer)));
        State("\"self\"", "blocks", 3);
        Assert.Null(room.Next("self", _ => true)); // (a Meteoriter picture is not sent while the computer runs Klossar)
        State("\"self\"", "meteors", 4);
        var sent = JsonDocument.Parse(room.Next("self", _ => true)!.Json).RootElement;
        Assert.Equal("meteors", sent.GetProperty("app").GetString());
        Assert.Equal(f, sent.GetProperty("f").GetString());
        // another controller's Meteoriter: a `pcmet` row, never a Klossar one; an older number or a Klossar frame is not taken
        State("\"webb1\"", "meteors", 5);
        void Frame(string app, long n, string text)
        {
            using var m = JsonDocument.Parse(JsonSerializer.Serialize(new { t = "scr", screen = "pc-lime", app, n, f = text, i = "webb1" }));
            room.Receive("scr", m.RootElement, id => id);
        }
        Frame("meteors", 20, f);
        string[] Rows() => room.Snapshot("self").Split('\n').Where(r => r.StartsWith("pcmet\t", StringComparison.Ordinal) || r.StartsWith("pcscr\t", StringComparison.Ordinal)).ToArray();
        Assert.Equal(["pcmet\tpc-lime\t20\t" + SharedComputers.DecodeMeteors(f)], Rows());
        Frame("meteors", 19, cases[3].GetProperty("f").GetString()!);
        Assert.Equal("20", Rows().Single().Split('\t')[2]);
        Frame("blocks", 21, GameFrame);
        Assert.Empty(Rows()); // (the newest frame is Klossar's, not the computer's app: nothing to show)
        State("\"webb1\"", "blocks", 6);
        Assert.Equal(["pcscr\tpc-lime\t21\t" + SharedComputers.Decode(GameFrame)], Rows());
    }

    [Fact]
    public void ScreenRowsMatchTheGameFixture()
    {
        // tools/unreal-engine/wire/screens-shared.json: the rows test_lime_screens.py feeds the game: another controller's
        // Meteoriter pictures (the web's frames of meteors-wire.mjs as this launcher decodes them) and a shared top list
        string file = Path.Combine(Root(), "tools/unreal-engine/wire/screens-shared.json");
        var cases = MeteorCases().EnumerateArray().ToArray();
        var games = new SharedGames(new Uri("ws://127.0.0.1:9/players"), Path.Combine(Path.GetTempPath(), "lunden-fixture-key-unused.txt"));
        games.Accept("meteoriter", """[{"key":"k1","name":"Webb","score":720},{"key":"k2","name":"Klara","score":500}]""", "k2");
        var made = new System.Text.Json.Nodes.JsonObject
        {
            ["why"] = "#2695: rows for test_lime_screens.py; written by SharedScreensTests (LUNDEN_WRITE_FIXTURE=1)",
            ["pcmet"] = new System.Text.Json.Nodes.JsonArray(cases.Select((c, i) => (System.Text.Json.Nodes.JsonNode)System.Text.Json.Nodes.JsonValue.Create(
                $"pcmet\tpc-lime\t{3000 + i}\t" + SharedComputers.DecodeMeteors(c.GetProperty("f").GetString()!))!).ToArray()),
            ["why_each"] = new System.Text.Json.Nodes.JsonArray(cases.Select(c => (System.Text.Json.Nodes.JsonNode)System.Text.Json.Nodes.JsonValue.Create(c.GetProperty("why").GetString()!)!).ToArray()),
            ["gtop"] = games.Rows().Single(),
        };
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_FIXTURE") == "1")
            File.WriteAllText(file, made.ToJsonString(new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }) + "\n");
        Assert.Equal(System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(file))!.ToJsonString(), made.ToJsonString());
    }

    [Fact]
    public void TopListsAreTheWorkersRowsWithOurOwnMarked()
    {
        string dir = Directory.CreateTempSubdirectory("lunden-games-").FullName;
        try
        {
            var games = new SharedGames(new Uri("ws://127.0.0.1:9/players"), Path.Combine(dir, "key.txt"));
            string id = games.Id("Klara"), other = games.Id("Olle");
            Assert.Matches("^[0-9a-f]{32}$", id);
            Assert.NotEqual(id, other);
            Assert.Equal(id, new SharedGames(new Uri("ws://127.0.0.1:9/players"), Path.Combine(dir, "key.txt")).Id("Klara")); // (kept)
            // the web's rowKey of an id
            Assert.Equal("10216ef8c5c485c2", SharedGames.RowKey("abcdef"));
            string mine = SharedGames.RowKey(id);
            games.Accept("klossar", $$"""[{"key":"x1","name":"Webb","score":900,"updated":1},{"key":"{{mine}}","name":"Klara\u0007","score":300,"updated":2}]""", mine);
            Assert.Equal(["gtop\tklossar\t1\t2\tWebb\t900\t0\tKlara\t300\t1"], games.Rows());
            games.Accept("meteoriter", "not json");
            Assert.Single(games.Rows()); // (a failed list has no row: the game keeps its own rounds)
            games.Accept("klossar", null);
            Assert.Empty(games.Rows());
            // what the game may ask: a known board, a whole round in bounds; the list at most every cacheMs
            foreach (string bad in new[] { "shared\tgame\tget\tormstriden\tKlara", "shared\tgame\tput\tklossar\tKlara\t0\t5000\t1",
                "shared\tgame\tput\tklossar\tKlara\t10\t5000", "shared\tgame\tput\tmeteoriter\t\t10\t5000\t1", "shared\tgame\tget\tklossar" })
                Assert.False(games.Offer(bad.Split('\t'), "Klara", ""), bad);
            Assert.True(games.Offer("shared\tgame\tget\tklossar\tKlara".Split('\t'), "Klara", ""));
            Assert.False(games.Offer("shared\tgame\tget\tklossar\tKlara".Split('\t'), "Klara", ""));
            Assert.True(games.Offer("shared\tgame\tput\tklossar\tKlara\t120\t60000\t2".Split('\t'), "Klara", ""));
        }
        finally { Directory.Delete(dir, true); }
    }

    [Fact]
    public async Task OnlookersRecordsAndReconnectsThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(240));
        var ct = deadline.Token;
        using var reservation = new System.Net.Sockets.TcpListener(System.Net.IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((System.Net.IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-screens-");
        var log = new List<string>();
        var cases = MeteorCases().EnumerateArray().ToArray();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            await using var web = await TvWebPlayer.Join(port, "Webb", [-1495.5, 0, -1501.8], ct, "tools/unreal-engine/tests/pc-web-client.mjs", games: true);
            await web.State("pc-lime", _ => true, ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string frame = Frame(x: -149500, y: -150200, z: 0);
            async Task<string[]> Rows() => (await Sync(bridge, frame, "Shared")).Split('\n');
            bool playing = true;
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Rows(); await Task.Delay(150, ct); } }, ct);
            async Task<string[]> Pc(Func<string[], bool> ready)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 10000; ; await Task.Delay(60, ct))
                {
                    var all = (await Rows()).Where(r => r.StartsWith("pc\tpc-lime\t", StringComparison.Ordinal)).ToArray();
                    if (all.Length == 1) { last = all[0].Split('\t'); if (ready(last)) { log.Add(all[0]); return last; } }
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"no Lime row: {string.Join('|', last)}");
                }
            }
            async Task Game(params string[] f) => await Sync(bridge, string.Join('\t', ["shared", .. f]));
            async Task<string> Picture(string kind, Func<string[], bool> ready)
            {
                var rows = await Until(() => Sync(bridge, frame, "Shared"), r => r.Any(x => x.StartsWith(kind + "\tpc-lime\t", StringComparison.Ordinal) && ready(x.Split('\t'))), ct);
                Assert.True(rows.Count(x => x.StartsWith("pcmet\t", StringComparison.Ordinal) || x.StartsWith("pcscr\t", StringComparison.Ordinal)) == 1, "one picture per computer");
                string row = rows.Single(x => x.StartsWith(kind + "\t", StringComparison.Ordinal));
                log.Add(row.Length > 160 ? row[..160] + "…" : row);
                return row;
            }

            // 1. the web player switches Lime on, takes it and plays Meteoriter: the game watches the web's own frames
            var row = await Pc(_ => true);
            string gameId = (await Rows())[0].Split('\t')[1];
            await web.Do(new { power = new object[] { "pc-lime", true } });
            await web.State("pc-lime", e => e.GetProperty("power").ValueKind == JsonValueKind.True, ct);
            await web.Do(new { claim = "pc-lime" });
            await web.State("pc-lime", e => e.GetProperty("owns").GetBoolean(), ct);
            await web.Do(new { app = new object[] { "pc-lime", "meteors" } });
            row = await Pc(r => r[3] == "2" && r[5] == "meteors");
            await web.Do(new { meteors = "pc-lime" });
            string met = await Picture("pcmet", _ => true);
            long n = long.Parse(met.Split('\t')[2], CultureInfo.InvariantCulture);
            bool Sent(JsonElement e) => e.TryGetProperty("sent", out _) && e.GetProperty("n").GetInt64() == n;
            var source = web.Seen.Any(Sent) ? web.Seen.Last(Sent) : await web.Next(Sent, ct);
            Assert.Equal("meteors", source.GetProperty("app").GetString());
            Assert.Equal(SharedComputers.DecodeMeteors(source.GetProperty("f").GetString()!), string.Join('\t', met.Split('\t')[3..]));
            // ... the picture moves on (newer numbers only)
            string later = await Picture("pcmet", r => long.Parse(r[2], CultureInfo.InvariantCulture) > n + 2);
            // 2. the web switches its computer to Klossar: the Meteoriter picture is gone, Klossar's comes
            await web.Do(new { app = new object[] { "pc-lime", "blocks" } });
            row = await Pc(r => r[5] == "blocks");
            await web.Do(new { start = "pc-lime" });
            await web.Do(new { play = new object[] { "pc-lime", "hard" } });
            await Picture("pcscr", r => r[3].Any(c => c != '0'));
            // 3. player switch: the web leaves, the game takes Lime and plays Meteoriter; the web watches the game's frames
            await web.Do(new { close = "pc-lime" });
            row = await Pc(r => r[3] == "0");
            await Game("pc", "pc-lime", "claim", row[2]);
            row = await Pc(r => r[3] == "1");
            await Game("pc", "pc-lime", "app", row[2], "meteors");
            row = await Pc(r => r[5] == "meteors");
            await web.State("pc-lime", e => e.GetProperty("owner").GetString() == gameId && e.GetProperty("app").GetString() == "meteors", ct);
            int webSeenBefore = web.Seen.Count;
            foreach (var c in cases.Skip(1).Take(6))
            {
                await Sync(bridge, string.Join('\t', c.GetProperty("offer").EnumerateArray().Select(x => x.GetString()!)));
                await Task.Delay(300, ct);
            }
            var shown = await web.Next(e => e.TryGetProperty("scr", out _) && e.GetProperty("app").GetString() == "meteors"
                && e.GetProperty("f").GetString() == cases[6].GetProperty("f").GetString(), ct);
            Assert.Equal(gameId, shown.GetProperty("from").GetString());
            Assert.Equal(cases[6].GetProperty("decoded").GetProperty("score").GetInt64(), shown.GetProperty("frame").GetProperty("score").GetInt64());
            log.Add("web " + shown.GetProperty("f").GetString());
            var got = web.Seen.Skip(webSeenBefore).Where(e => e.TryGetProperty("scr", out _)).Select(e => e.GetProperty("n").GetInt64()).ToArray();
            Assert.Equal(got.Length, got.Distinct().Count()); // (no frame twice)
            // ... and the game's Klossar after it chooses Klossar
            await Game("pc", "pc-lime", "app", row[2], "blocks");
            row = await Pc(r => r[5] == "blocks");
            await Sync(bridge, "shared\tscr\tpc-lime\tblocks\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr");
            await web.Next(e => e.TryGetProperty("scr", out _) && e.GetProperty("app").GetString() == "blocks" && e.GetProperty("f").GetString() == GameFrame, ct);
            await Game("pc", "pc-lime", "release", row[2]);
            row = await Pc(r => r[3] == "0");
            // 4. shared records: the game's finished rounds reach the web's top list; the web's reach the game's
            await Game("game", "put", "klossar", "Klara", "340", "95000", "3");
            var klossar = await Until(() => Sync(bridge, frame, "Shared"), r => r.Any(x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal)), ct);
            string top = klossar.Single(x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal));
            Assert.Equal(["1", "Klara", "340", "1"], top.Split('\t')[3..7]); // (one row, ours)
            log.Add(top);
            await web.Do(new { top = "klossar" });
            var seenTop = await web.Next(e => e.TryGetProperty("top", out var t) && t.GetString() == "klossar", ct);
            Assert.True(seenTop.GetProperty("global").GetBoolean());
            Assert.Contains(seenTop.GetProperty("rows").EnumerateArray(), r => r.GetProperty("name").GetString() == "Klara" && r.GetProperty("score").GetInt32() == 340);
            await web.Do(new { submit = new object[] { "meteoriter", new { score = 720, ms = 120000, wave = 2 } } });
            await web.Next(e => e.TryGetProperty("top", out var t) && t.GetString() == "meteoriter", ct);
            await Game("game", "put", "meteoriter", "Klara", "500", "90000", "2");
            var mrows = await Until(() => Sync(bridge, frame, "Shared"), r => r.Any(x => x.StartsWith("gtop\tmeteoriter\t", StringComparison.Ordinal)), ct);
            string mtop = mrows.Single(x => x.StartsWith("gtop\tmeteoriter\t", StringComparison.Ordinal));
            Assert.Equal(["2", "Webb", "720", "0", "Klara", "500", "1"], mtop.Split('\t')[3..10]);
            log.Add(mtop);
            // ... the same round again does not add a row (one best row per player), and an ask inside cacheMs is not sent
            await Game("game", "put", "meteoriter", "Klara", "500", "90000", "2");
            await Game("game", "get", "meteoriter", "Klara");
            await Task.Delay(1500, ct);
            mtop = (await Rows()).Single(x => x.StartsWith("gtop\tmeteoriter\t", StringComparison.Ordinal));
            Assert.Equal("2", mtop.Split('\t')[3]);
            // 5. reconnect: the game drops out while the web takes Lime for Meteoriter, then comes back and watches at once
            string welcomes = (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal));
            Volatile.Write(ref playing, false);
            await Task.Delay(3600, ct);
            await web.Do(new { claim = "pc-lime" });
            await web.State("pc-lime", e => e.GetProperty("owns").GetBoolean(), ct);
            await web.Do(new { app = new object[] { "pc-lime", "meteors" } });
            await web.State("pc-lime", e => e.GetProperty("app").GetString() == "meteors", ct);
            await web.Do(new { meteors = "pc-lime" });
            Volatile.Write(ref playing, true);
            row = await Pc(r => r[3] == "2" && r[5] == "meteors");
            Assert.Equal(gameId, (await Rows())[0].Split('\t')[1]);
            Assert.NotEqual(welcomes, (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal))); // (a new connection)
            await Picture("pcmet", _ => true);
            Assert.Contains(await Rows(), x => x.StartsWith("gtop\tmeteoriter\t", StringComparison.Ordinal)); // (the lists stay)
            // 6. the game never went over the room's 6 messages a second
            log.Add("busiest second " + bridge.BusiestSecond);
            Assert.InRange(bridge.BusiestSecond, 1, 6);
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_SCREENS_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
