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

// #2682: the clubhouse billiard table shared between the Windows game (through the launcher) and the web, over the local
// Worker (cloudflare/dev.mjs) with web players built from the web's own table code (tools/unreal-engine/tests/billiard-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void PoolRequestsAndTableRowsFollowTheRoomProtocol()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tpool\ts\t3\t0\t0\t1", "shared\tpool\ts\t3\tNaN\t1\t1", "shared\tpool\ts\t-1\t1\t0\t1",
            "shared\tpool\ts\t3\t1\t0\t2", "shared\tpool\tx\t3", "shared\tpool\tm", "shared\tpool\ts\t3\t1\t0" })
            Assert.False(room.Offer(input));
        Assert.True(room.Offer("shared\tpool\ts\t3\t0.70712345\t-0.7071\t0.876"));
        Assert.False(room.Offer("shared\tpool\ts\t3\t0.7071\t-0.7071\t0.88")); // the same stroke while the first still waits
        using (var stroke = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("""{"t":"pool","k":"s","q":3,"d":[0.7071,-0.7071],"w":0.88}""", stroke.RootElement.GetRawText());
        Assert.False(room.Offer("shared\tpool\ts\t3\t1\t0\t0.5")); // ... and after it left
        Assert.True(room.Offer("shared\tpool\tm\t4"));
        Assert.Null(room.Next()); // (the room's PLAYERS.pool.every)
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive("pool", message.RootElement, id => id);
        }
        string spots = string.Join(',', Enumerable.Range(0, 32).Select(i => i == 0 ? "-672" : "0"));
        Receive("""{"t":"pool"}"""); // (no k: ignored)
        Receive($$"""{"t":"pool","k":"S","i":"p1","d":[0.6,0.8],"w":0.5,"ms":3000,"e":{"q":4,"m":"eight","t":1,"g":[1,2],"o":0,"w":-1,"r":65532,"a":65533,"p":[{{spots}}],"s":"Spelare 2 fortsätter"},"st":["self","p1"]}""");
        string row = room.Snapshot("self").Split('\n').Single(r => r.StartsWith("pool\t", StringComparison.Ordinal));
        Assert.Equal($"pool\t0.1\tS\tp1\t0.6\t0.8\t0.5\t4\t1\t1\t1\t2\t0\t-1\t0011111111111111\t1011111111111111\t{spots}\tSpelare 2 fortsätter\tself\tp1", row);
        Receive("""{"t":"pool","k":"S","e":{"q":5,"m":"eight","t":1,"g":[1,2],"o":0,"w":-1,"r":1,"a":1,"p":[1],"s":""}}"""); // malformed: kept out
        Assert.Contains("\tS\tp1\t", room.Snapshot("self"));
        Thread.Sleep(500);
        Assert.Contains("\"k\":\"m\"", room.Next()!.Json);
        Receive("""{"t":"pool","k":"no","why":"turn"}""");
        Assert.True(room.Offer("shared\tpool\ts\t3\t1\t0\t0.5")); // a refused stroke may be asked again
        Receive("""{"t":"pool","k":"no","why":"whatever"}""");
        Assert.EndsWith("\npoolno\t0.2\tturn", room.Snapshot("self"));
        room.Reset();
        Assert.DoesNotContain("pool", room.Snapshot("self"));
    }

    [Fact]
    public void PoolRowsMatchTheBilliardContractTheGameReads()
    {
        // tools/unreal-engine/billiard-contract.json `shared`: the rows the game (python/billiard_shared.py) is tested with,
        // made from the web's own freshTable / simulateStroke
        using var contract = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/billiard-contract.json")));
        var shared = contract.RootElement.GetProperty("shared");
        var room = new SharedRoom();
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Pool() => room.Snapshot("self").Split('\n').Where(r => r.StartsWith("pool", StringComparison.Ordinal)).ToArray();
        Receive("""{"t":"w","i":"self"}""");
        Receive($$"""{"t":"pool","k":"T","e":{{shared.GetProperty("start").GetRawText()}},"st":[null,null]}""");
        Assert.Equal([shared.GetProperty("rows").GetProperty("table").GetString()!], Pool());
        var stroke = shared.GetProperty("stroke");
        Receive($$"""{"t":"pool","k":"S","i":"{{stroke.GetProperty("by").GetString()}}","d":{{stroke.GetProperty("d").GetRawText()}},"w":{{stroke.GetProperty("w").GetRawText()}},"ms":{{stroke.GetProperty("ms").GetRawText()}},"e":{{shared.GetProperty("end").GetRawText()}},"st":["peer-1",null]}""");
        Assert.Equal([shared.GetProperty("rows").GetProperty("stroke").GetString()!], Pool());
        Receive("""{"t":"pool","k":"no","why":"turn"}""");
        Assert.Equal(shared.GetProperty("rows").GetProperty("refusal").GetString(), Pool()[1]);
    }

    sealed class WebPlayer : IAsyncDisposable
    {
        readonly Process node;
        readonly Channel<JsonElement> lines = Channel.CreateUnbounded<JsonElement>();
        readonly Task reader;
        internal readonly List<JsonElement> Seen = [];
        internal string Id = "";
        internal JsonElement Last;

        WebPlayer(Process node)
        {
            this.node = node;
            reader = Task.Run(async () => {
                while (await node.StandardOutput.ReadLineAsync() is { } line)
                    if (line.StartsWith('{')) { using var doc = JsonDocument.Parse(line); await lines.Writer.WriteAsync(doc.RootElement.Clone()); }
                lines.Writer.Complete();
            });
        }

        internal static async Task<WebPlayer> Join(int port, string name, double x, double z, CancellationToken ct)
        {
            var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                // #3010: Node writes UTF-8; without this Windows decodes the web's Swedish status with the console code page
                StandardOutputEncoding = new UTF8Encoding(false), StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string a in new[] { "tools/unreal-engine/tests/billiard-web-client.mjs", port.ToString(CultureInfo.InvariantCulture), name,
                x.ToString(CultureInfo.InvariantCulture), z.ToString(CultureInfo.InvariantCulture) }) start.ArgumentList.Add(a);
            var player = new WebPlayer(Process.Start(start)!);
            player.Id = (await player.Next(e => e.GetProperty("ev").GetString() == "welcome", ct)).GetProperty("id").GetString()!;
            return player;
        }

        internal async Task<JsonElement> Next(Func<JsonElement, bool> accept, CancellationToken ct)
        {
            while (true)
            {
                var e = await lines.Reader.ReadAsync(ct);
                Seen.Add(e);
                if (e.TryGetProperty("q", out _)) Last = e;
                if (accept(e)) return e;
            }
        }

        internal Task<JsonElement> Table(Func<JsonElement, bool> accept, CancellationToken ct) =>
            Next(e => e.GetProperty("ev").GetString() is "T" or "S" && accept(e), ct);

        internal async Task Do(object command) { await node.StandardInput.WriteLineAsync(JsonSerializer.Serialize(command)); await node.StandardInput.FlushAsync(); }

        internal async Task<(double[] D, double W)?> Plan(string goal, CancellationToken ct)
        {
            await Do(new { @do = "plan", goal });
            var plan = await Next(e => e.GetProperty("ev").GetString() == "plan", ct);
            if (plan.GetProperty("d").ValueKind == JsonValueKind.Null) return null;
            return (plan.GetProperty("d").EnumerateArray().Select(v => v.GetDouble()).ToArray(), plan.GetProperty("w").GetDouble());
        }

        public async ValueTask DisposeAsync()
        {
            try { await Do(new { @do = "quit" }); } catch (IOException) { }
            if (!node.WaitForExit(3000)) node.Kill();
            await reader.WaitAsync(TimeSpan.FromSeconds(3)).ContinueWith(_ => { });
            node.Dispose();
        }
    }

    // The game's `pool` row against a web player's adopted table (src/billiardsync.js snapshot, rules and billiardScore).
    static void SameTable(string[] row, JsonElement web, string why)
    {
        var e = web.GetProperty("snap");
        static string Bits(int mask) => new(Enumerable.Range(0, 16).Select(i => (mask >> i & 1) == 1 ? '1' : '0').ToArray());
        string[] want = [e.GetProperty("q").GetInt64().ToString(CultureInfo.InvariantCulture), e.GetProperty("m").GetString() == "eight" ? "1" : "0",
            e.GetProperty("t").GetInt32().ToString(CultureInfo.InvariantCulture), e.GetProperty("g")[0].GetInt32().ToString(CultureInfo.InvariantCulture),
            e.GetProperty("g")[1].GetInt32().ToString(CultureInfo.InvariantCulture), e.GetProperty("o").GetInt32().ToString(CultureInfo.InvariantCulture),
            e.GetProperty("w").GetInt32().ToString(CultureInfo.InvariantCulture), Bits(e.GetProperty("r").GetInt32()), Bits(e.GetProperty("a").GetInt32()),
            string.Join(',', e.GetProperty("p").EnumerateArray().Select(v => v.GetInt32().ToString(CultureInfo.InvariantCulture))),
            PresencePacket.EncodeName(e.GetProperty("s").GetString()!)];
        Assert.True(want.SequenceEqual(row[7..18]), $"{why}: game {string.Join('|', row[7..18])} web {string.Join('|', want)}");
    }

    [Fact]
    public async Task TheGameAndWebPlayersShareAWholeBilliardMatchThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(240));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-billiards-");
        List<JsonElement>? webSeen = null;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            // web players stand beside the table (PLAYROOM + billiards: web -1500, -1501.83); the game's player 1.3 m south of it
            await using var web = await WebPlayer.Join(port, "Webb", -1501, -1500.6, ct);
            webSeen = web.Seen;
            var table = await web.Table(_ => true, ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string game = Frame(x: -150000, y: -150050, z: 0);
            async Task<string[]> Rows() => (await Sync(bridge, game, "Shared")).Split('\n');
            // the game writes its frame several times a second while it runs (a silent game drops out after MissingGameMs)
            bool playing = true;
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Rows(); await Task.Delay(150, ct); } }, ct);
            async Task<string[]> GameTable(Func<string[], bool> ready)
            {
                while (true)
                {
                    var row = (await Rows()).FirstOrDefault(r => r.StartsWith("pool\t", StringComparison.Ordinal))?.Split('\t');
                    if (row is { Length: 20 } && ready(row)) return row;
                    await Task.Delay(60, ct);
                }
            }
            async Task Pump(int ms) { for (long end = Environment.TickCount64 + ms; Environment.TickCount64 < end;) { await Rows(); await Task.Delay(80, ct); } }
            long Q(JsonElement e) => e.GetProperty("q").GetInt64();
            var row = await GameTable(r => r[7] == Q(table).ToString(CultureInfo.InvariantCulture));
            SameTable(row, table, "joined");
            string gameId = (await Rows())[0].Split('\t')[1];
            int strokes = 0;
            async Task<JsonElement> GameStroke(string goal)
            {
                var plan = await web.Plan(goal, ct) ?? throw new InvalidOperationException("no stroke for " + goal);
                string q = Q(web.Last).ToString(CultureInfo.InvariantCulture);
                string stroke = FormattableString.Invariant($"shared\tpool\ts\t{q}\t{plan.D[0]}\t{plan.D[1]}\t{plan.W}");
                await Sync(bridge, stroke); await Sync(bridge, stroke); // (a doubled request is still one stroke)
                var wait = web.Table(e => e.GetProperty("ev").GetString() == "S", ct);
                for (long until = Environment.TickCount64 + 8000; !wait.IsCompleted;)
                {
                    var rows = await Rows();
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"no stroke {stroke}: {string.Join(" | ", rows)}");
                    await Task.Delay(80, ct);
                }
                var s = await wait;
                strokes++;
                return s;
            }
            async Task<JsonElement> WebStroke(string goal)
            {
                var plan = await web.Plan(goal, ct) ?? await web.Plan("nohit", ct) ?? throw new InvalidOperationException("no stroke");
                await web.Do(new { @do = "stroke", d = plan.D, w = plan.W });
                var s = await web.Table(e => e.GetProperty("ev").GetString() == "S", ct);
                strokes++;
                return s;
            }
            async Task Settled(JsonElement s, string why)
            {
                Assert.True(s.GetProperty("drift").GetDouble() < 1, $"{why}: the web's own run missed the room by {s.GetProperty("drift")} mm");
                var r = await GameTable(r => r[7] == Q(s).ToString(CultureInfo.InvariantCulture));
                Assert.Equal(s.GetProperty("ev").GetString(), r[2]);
                SameTable(r, s, why);
                await Pump(s.GetProperty("ms").GetInt32() + 400); // the room is busy while the balls roll (table.busy)
            }

            // 1. the game switches the board to 8-ball for everybody
            await Sync(bridge, $"shared\tpool\tm\t{Q(table)}");
            table = await web.Table(e => e.GetProperty("mode").GetString() == "eight", ct);
            row = await GameTable(r => r[8] == "1");
            SameTable(row, table, "8-ball");
            // 2. the game opens and pockets a ball: it holds seat 1, its groups are chosen and it keeps the turn
            var s1 = await GameStroke("sink");
            Assert.Equal(gameId, s1.GetProperty("by").GetString());
            await Settled(s1, "game's stroke");
            Assert.Equal(gameId, s1.GetProperty("seats")[0].GetString());
            Assert.Equal(1, s1.GetProperty("total").GetInt32());
            // 3. the game misses on purpose: a foul, the turn goes to the web player
            var s2 = await GameStroke("nohit");
            await Settled(s2, "game's foul");
            Assert.Equal(1, s2.GetProperty("turn").GetInt32());
            // 4. the web player pockets a ball: seat 2 and the score move on the game's side too
            var s3 = await WebStroke("sink");
            Assert.Equal(web.Id, s3.GetProperty("by").GetString());
            await Settled(s3, "web's stroke");
            string welcomes = (await GameTable(_ => true))[1].Split('.')[0];
            row = await GameTable(r => r[7] == Q(s3).ToString(CultureInfo.InvariantCulture));
            Assert.Equal([gameId, web.Id], row[18..20]);
            // 5. a late joiner gets the table as it stands and may only watch
            await using var late = await WebPlayer.Join(port, "Sen", -1499, -1500.6, ct);
            var seen = await late.Table(_ => true, ct);
            Assert.Equal(web.Last.GetProperty("snap").GetRawText(), seen.GetProperty("snap").GetRawText());
            await late.Do(new { @do = "stroke", d = new[] { 1, 0 }, w = 0.5 });
            Assert.Equal("turn", (await late.Next(e => e.GetProperty("ev").GetString() == "no", ct)).GetProperty("why").GetString());
            // 6. the game drops out mid-score (no frames for MissingGameMs) while the web player plays on, then comes back
            Volatile.Write(ref playing, false);
            await Task.Delay(3600, ct);
            int scoreBefore = web.Last.GetProperty("total").GetInt32();
            if (web.Last.GetProperty("turn").GetInt32() == 1)
            {
                var away = await WebStroke("sink");
                Assert.Equal(Q(away), Q(await late.Table(e => Q(e) == Q(away), ct)));
                await Task.Delay(away.GetProperty("ms").GetInt32() + 400, ct);
            }
            Volatile.Write(ref playing, true);
            row = await GameTable(r => r[7] == Q(web.Last).ToString(CultureInfo.InvariantCulture) && r[1].Split('.')[0] != welcomes);
            // (a new connection: a new welcome stamp; the room knows the game again by its away token, so its id and seat stay)
            Assert.Equal(gameId, (await Rows())[0].Split('\t')[1]);
            Assert.Equal("T", row[2]);
            SameTable(row, web.Last, "after the reconnect");
            Assert.True(web.Last.GetProperty("total").GetInt32() > scoreBefore, "the score moved on while the game was away");
            // 7. the match ends: whoever has the turn pockets the 8 too early (the game when it can) and the other seat wins
            JsonElement end = default;
            for (int tries = 0; ; tries++)
            {
                bool gameTurn = web.Last.GetProperty("turn").GetInt32() == 0;
                if (gameTurn && await web.Plan("eight", ct) is not null) { end = await GameStroke("eight"); break; }
                if (!gameTurn && tries >= 2 && await web.Plan("eight", ct) is not null) { end = await WebStroke("eight"); break; }
                Assert.True(tries < 6, "no stroke ends the match");
                var pass = gameTurn ? await GameStroke("nohit") : await WebStroke("nohit");
                await Settled(pass, "a pass");
            }
            int loser = end.GetProperty("by").GetString() == gameId ? 0 : 1;
            await Settled(end, "the 8");
            Assert.True(end.GetProperty("over").GetBoolean());
            Assert.Equal(1 - loser, end.GetProperty("winner").GetInt32());
            Assert.True((await late.Table(e => Q(e) == Q(end), ct)).GetProperty("over").GetBoolean());
            Assert.Contains($"Spelare {loser + 1} sänkte åttan för tidigt, Spelare {2 - loser} vinner", end.GetProperty("message").GetString());
            // 8. a stroke on the finished table is refused; the game racks a new round for everybody
            await Sync(bridge, $"shared\tpool\ts\t{Q(end)}\t1\t0\t0.5");
            Assert.Contains(await Until(() => Sync(bridge, game, "Shared"), r => r.Any(x => x.StartsWith("poolno\t", StringComparison.Ordinal)), ct), x => x.EndsWith("\tover", StringComparison.Ordinal));
            await Pump(600);
            await Sync(bridge, $"shared\tpool\tr\t{Q(end)}");
            var fresh = await web.Table(e => Q(e) == Q(end) + 1, ct);
            Assert.Equal(65535, fresh.GetProperty("snap").GetProperty("a").GetInt32());
            SameTable(await GameTable(r => r[7] == Q(fresh).ToString(CultureInfo.InvariantCulture)), fresh, "new round");
            Assert.Equal(Q(fresh), Q(await late.Table(e => Q(e) == Q(fresh), ct)));
            // no stroke twice: one S per accepted stroke, each a new table
            var all = web.Seen.Where(e => e.GetProperty("ev").GetString() == "S").ToArray();
            Assert.Equal(strokes, all.Length);
            Assert.Equal(all.Length, all.Select(Q).Distinct().Count());
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_BILLIARDS_MATCH_LOG");
            if (!string.IsNullOrEmpty(save) && webSeen != null)
                await File.WriteAllTextAsync(save, JsonSerializer.Serialize(webSeen.Where(e => e.GetProperty("ev").GetString() is "S" or "T" or "no")
                    .Select(e => new { ev = e.GetProperty("ev").GetString(), q = e.GetProperty("q").GetInt64(),
                        by = e.TryGetProperty("by", out var b) ? b.ToString() : "", message = e.GetProperty("message").GetString(),
                        turn = e.GetProperty("turn").GetInt32(), total = e.GetProperty("total").GetInt32(),
                        drift = e.TryGetProperty("drift", out var d) && d.ValueKind == JsonValueKind.Number ? Math.Round(d.GetDouble(), 3) : (double?)null }),
                    new JsonSerializerOptions { WriteIndented = true }));
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
