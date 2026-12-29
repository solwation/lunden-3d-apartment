using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3356: Klossar, shared screens and scores against the local Worker.
public sealed partial class PlayerBridgeTests
{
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
            games.Accept("klossar", "not json");
            Assert.Empty(games.Rows()); // a failed list has no row: the game keeps its own rounds
            games.Accept("klossar", null);
            Assert.Empty(games.Rows());
            // what the game may ask: a known board, a whole round in bounds; the list at most every cacheMs
            foreach (string bad in new[] { "shared\tgame\tget\tormstriden\tKlara", "shared\tgame\tput\tklossar\tKlara\t0\t5000\t1",
                "shared\tgame\tput\tklossar\tKlara\t10\t5000", "shared\tgame\tput\tmeteoriter\tKlara\t10\t5000\t1", "shared\tgame\tget\tklossar" })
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
                Assert.True(rows.Count(x => x.StartsWith("pcscr\t", StringComparison.Ordinal)) == 1, "one picture per computer");
                string row = rows.Single(x => x.StartsWith(kind + "\t", StringComparison.Ordinal));
                log.Add(row.Length > 160 ? row[..160] + "…" : row);
                return row;
            }

            // 1. the web player switches Lime on, takes it and plays Klossar: the game watches the web's own frames
            var row = await Pc(_ => true);
            string gameId = (await Rows())[0].Split('\t')[1];
            await web.Do(new { power = new object[] { "pc-lime", true } });
            await web.State("pc-lime", e => e.GetProperty("power").ValueKind == JsonValueKind.True, ct);
            await web.Do(new { claim = "pc-lime" });
            await web.State("pc-lime", e => e.GetProperty("owns").GetBoolean(), ct);
            await web.Do(new { app = new object[] { "pc-lime", "blocks" } });
            row = await Pc(r => r[5] == "blocks");
            await web.Do(new { start = "pc-lime" });
            await web.Do(new { play = new object[] { "pc-lime", "hard" } });
            await Picture("pcscr", r => r[3].Any(c => c != '0'));
            // 2. player switch: the web leaves, the game takes Lime and plays Klossar; the web watches the game's frames
            await web.Do(new { close = "pc-lime" });
            row = await Pc(r => r[3] == "0");
            await Game("pc", "pc-lime", "claim", row[2]);
            row = await Pc(r => r[3] == "1");
            await Game("pc", "pc-lime", "app", row[2], "blocks");
            row = await Pc(r => r[5] == "blocks");
            await Sync(bridge, "shared\tscr\tpc-lime\tblocks\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr");
            await web.Next(e => e.TryGetProperty("scr", out _) && e.GetProperty("app").GetString() == "blocks" && e.GetProperty("f").GetString() == GameFrame, ct);
            await Game("pc", "pc-lime", "release", row[2]);
            row = await Pc(r => r[3] == "0");
            // 3. shared records: the game's finished rounds reach the web's top list; the web's reach the game's
            await Game("game", "put", "klossar", "Klara", "340", "95000", "3");
            var klossar = await Until(() => Sync(bridge, frame, "Shared"), r => r.Any(x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal)), ct);
            string top = klossar.Single(x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal));
            Assert.Equal(["1", "Klara", "340", "1"], top.Split('\t')[3..7]); // (one row, ours)
            log.Add(top);
            await web.Do(new { top = "klossar" });
            var seenTop = await web.Next(e => e.TryGetProperty("top", out var t) && t.GetString() == "klossar", ct);
            Assert.True(seenTop.GetProperty("global").GetBoolean());
            Assert.Contains(seenTop.GetProperty("rows").EnumerateArray(), r => r.GetProperty("name").GetString() == "Klara" && r.GetProperty("score").GetInt32() == 340);
            await web.Do(new { submit = new object[] { "klossar", new { score = 720, ms = 120000, lines = 2 } } });
            await web.Next(e => e.TryGetProperty("top", out var t) && t.GetString() == "klossar", ct);
            await Game("game", "put", "klossar", "Klara", "500", "90000", "2");
            var mrows = await Until(() => Sync(bridge, frame, "Shared"), r => r.Any(x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal) && x.Contains("Webb", StringComparison.Ordinal)), ct);
            string mtop = mrows.Single(x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal));
            Assert.Equal(["2", "Webb", "720", "0", "Klara", "500", "1"], mtop.Split('\t')[3..10]);
            log.Add(mtop);
            // ... the same round again does not add a row (one best row per player), and an ask inside cacheMs is not sent
            await Game("game", "put", "klossar", "Klara", "500", "90000", "2");
            await Game("game", "get", "klossar", "Klara");
            await Task.Delay(1500, ct);
            mtop = (await Rows()).Single(x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal));
            Assert.Equal("2", mtop.Split('\t')[3]);
            // 4. reconnect: the game drops out while the web takes Lime for Klossar, then comes back and watches at once
            string welcomes = (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal));
            Volatile.Write(ref playing, false);
            await Dropped(bridge, ct);
            await web.Do(new { claim = "pc-lime" });
            await web.State("pc-lime", e => e.GetProperty("owns").GetBoolean(), ct);
            await web.Do(new { app = new object[] { "pc-lime", "blocks" } });
            await web.State("pc-lime", e => e.GetProperty("app").GetString() == "blocks", ct);
            await web.Do(new { start = "pc-lime" });
            Volatile.Write(ref playing, true);
            row = await Pc(r => r[3] == "2" && r[5] == "blocks");
            Assert.Equal(gameId, (await Rows())[0].Split('\t')[1]);
            Assert.NotEqual(welcomes, (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal))); // (a new connection)
            await Picture("pcscr", _ => true);
            Assert.Contains(await Rows(), x => x.StartsWith("gtop\tklossar\t", StringComparison.Ordinal)); // (the lists stay)
            // 5. the game never went over the room's 6 messages a second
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
