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

// #2688: the home TVs shared between the Windows game (through the launcher's SharedHomeTv) and the web's TVMedia /
// CinemaPlayer, over the local Worker (cloudflare/dev.mjs) with web players built from the web's own code
// (tools/unreal-engine/tests/tv-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void HomeTvCommandsAreTheRoomsOwn()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\ttv\tkitchen\tclaim\t0", "shared\ttv\tlounge\tx\t0", "shared\ttv\tlounge\ttv\t3\t1",
            "shared\ttv\tlounge\ttv\t3\t2\t1", "shared\ttv\tlounge\ttv\t3\t1\t64", "shared\ttv\tlounge\ttv\t-3\t1\t1",
            "shared\ttv\tlounge\tselect\t1\tnot a video", "shared\ttv\tlounge\tpause\t1\tNaN", "shared\ttv\tlounge\tplay\t1\t2",
            "shared\ttv\tcinema-screen\tget\t0" })
            Assert.False(room.Offer(input));
        foreach (string input in new[] { "shared\ttv\tlounge\tclaim\t0", "shared\ttv\tbedroom1\ttv\t4\t1\t6", "shared\ttv\tbedroom3\tselect\t5\tIAVdGTQxxR4",
            "shared\ttv\tlounge\tpause\t6\t12.3456", "shared\ttv\tlounge\trelease\t7" })
            Assert.True(room.Offer(input));
        string[] expected = ["""{"t":"cinema","k":"claim","screen":"lounge"}""", """{"t":"cinema","k":"tv","q":4,"screen":"bedroom1","on":true,"ch":6}""",
            """{"t":"cinema","k":"select","q":5,"screen":"bedroom3","v":"IAVdGTQxxR4"}""",
            """{"t":"cinema","k":"pause","q":6,"screen":"lounge","p":12.346}""", """{"t":"cinema","k":"release","screen":"lounge"}"""];
        foreach (string json in expected)
            using (var d = JsonDocument.Parse(room.Next()!.Json)) Assert.Equal(json, d.RootElement.GetRawText());
    }

    // #3022: the room drops what exceeds its messages per second without a word, so a release is sent again while the room's
    // state still says that we control the screen: a home TV, the BIO and a computer.
    [Theory]
    [InlineData("shared\ttv\tlounge\t{0}\t0", "\"screen\":\"lounge\",", "")]
    [InlineData("shared\tci\t{0}\t0", "", "")]
    [InlineData("shared\tpc\tpc-lime\t{0}\t0", "\"screen\":\"pc-lime\",", ",\"power\":true,\"app\":\"menu\"")]
    public void ADroppedReleaseIsSentAgainUntilTheRoomLetsGo(string packet, string screen, string extra)
    {
        long clock = 10_000;
        var room = new SharedRoom { Clock = () => clock };
        void State(long q, string? owner)
        {
            using var m = JsonDocument.Parse("{\"t\":\"cinema\"," + screen + "\"k\":\"state\",\"now\":1,\"s\":{\"q\":" + q + ",\"owner\":"
                + (owner == null ? "null" : $"\"{owner}\"") + ",\"name\":\"\",\"video\":\"\",\"playing\":false,\"position\":0,\"at\":1" + extra + "}}");
            room.Receive("cinema", m.RootElement, id => id);
        }
        string? Kind() => room.Next("me") is { } c ? JsonDocument.Parse(c.Json).RootElement.GetProperty("k").GetString() : null;
        void Say(string kind) { Assert.True(room.Offer(string.Format(CultureInfo.InvariantCulture, packet, kind))); Assert.Equal(kind, Kind()); }

        Say("claim"); State(1, "me");
        Say("release");
        clock += 900; Assert.Null(Kind());              // not within the room's one-second window
        clock += 200; Assert.Null(room.Next());         // (a round that sends the player's presence)
        Assert.Equal("release", Kind());                // still ours: the first one was dropped
        Assert.Null(Kind());
        clock += 1100; Assert.Equal("release", Kind()); // and so was the second
        State(2, null);
        clock += 1100; Assert.Null(Kind());             // the room has let go
        clock += 5000; Assert.Null(Kind());

        Say("claim"); State(3, "me"); Say("release"); Say("claim");
        clock += 5000; Assert.Null(Kind());             // taken again: the old release is not repeated
        Say("release"); State(4, "other");
        clock += 5000; Assert.Null(Kind());             // somebody else's now
    }

    [Fact]
    public void HomeTvRowsMatchTheGameFixture()
    {
        // tools/unreal-engine/wire/hometv-shared.json: the real RoomCinema's messages for the living-room TV (hometv-wire.mjs)
        // and the rows test_home_tv_shared.py feeds the game, after each message
        string file = Path.Combine(Root(), "tools/unreal-engine/wire/hometv-shared.json");
        var node = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(file))!;
        var room = new SharedRoom();
        var rows = new List<string[]>();
        string own = "self";
        foreach (var message in node["messages"]!.AsArray())
        {
            using var m = JsonDocument.Parse(message!.ToJsonString());
            string kind = m.RootElement.GetProperty("t").GetString()!;
            room.Receive(kind, m.RootElement, id => id);
            if (kind == "w") own = m.RootElement.GetProperty("i").GetString()!;
            rows.Add(room.Snapshot(own).Split('\n').Where(r => r.StartsWith("hometv\t", StringComparison.Ordinal) || r.Contains("\ttvno\t", StringComparison.Ordinal))
                .Select(r => r.Contains("\ttvno\t", StringComparison.Ordinal) ? "N" + r[r.IndexOf('\t', StringComparison.Ordinal)..] : r).ToArray());
        }
        var made = new System.Text.Json.Nodes.JsonArray(rows.Select(r => (System.Text.Json.Nodes.JsonNode)new System.Text.Json.Nodes.JsonArray(
            r.Select(x => (System.Text.Json.Nodes.JsonNode)System.Text.Json.Nodes.JsonValue.Create(x)!).ToArray())).ToArray());
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_FIXTURE") == "1")
        {
            node["rows"] = made;
            File.WriteAllText(file, node.ToJsonString(new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }) + "\n");
        }
        Assert.Equal(node["rows"]!.ToJsonString(), made.ToJsonString());
        static string Tv(string[] r) => r.Single(x => x.StartsWith("hometv\t", StringComparison.Ordinal));
        Assert.Empty(rows[0]);                                                        // the welcome alone says nothing
        Assert.Equal("hometv\tlounge\t0\t0\t-1\t0\t\t0\t0\t", Tv(rows[1]));           // entering: nobody, no picture yet
        Assert.Equal("hometv\tlounge\t3\t0\t1\t4\t\t0\t0\t", Tv(rows[4]));            // the web's remote: on, programme 4, let go
        Assert.Equal("hometv\tlounge\t5\t1\t1\t5\t\t0\t0\tKlara", Tv(rows[6]));       // the game in control, programme 5
        Assert.Contains(rows[9], r => r.EndsWith("\ttvno\tlounge\towned", StringComparison.Ordinal)); // refused while the web controls
        Assert.Equal("hometv\tlounge\t9\t2\t1\t5\tIAVdGTQxxR4\t0\t42.5\tWebb", Tv(rows[12])); // the film paused at 42.5 s
        Assert.Empty(rows[16]); // a new welcome forgets the screen (and the old refusal)
        Assert.Equal("hometv\tlounge\t12\t0\t1\t5\t\t0\t0\t", Tv(rows[17]));          // ... until the room tells it again
        Assert.Equal("hometv\tlounge\t15\t0\t0\t5\t\t0\t0\t", Tv(rows[20]));          // switched off by the web
    }

    sealed class TvWebPlayer : IAsyncDisposable
    {
        readonly Process node;
        readonly Channel<JsonElement> lines = Channel.CreateUnbounded<JsonElement>();
        readonly Task reader;
        internal readonly List<JsonElement> Seen = [];
        internal string Id = "";

        TvWebPlayer(Process node)
        {
            this.node = node;
            reader = Task.Run(async () => {
                while (await node.StandardOutput.ReadLineAsync() is { } line)
                    if (line.StartsWith('{')) { using var doc = JsonDocument.Parse(line); await lines.Writer.WriteAsync(doc.RootElement.Clone()); }
                lines.Writer.Complete();
            });
        }

        internal static async Task<TvWebPlayer> Join(int port, string name, double[] at, CancellationToken ct, string script = "tools/unreal-engine/tests/tv-web-client.mjs", bool games = false)
        {
            var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                StandardOutputEncoding = new UTF8Encoding(false), StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string a in new[] { script, $"ws://127.0.0.1:{port}/players", name }) start.ArgumentList.Add(a); // (#2691: also pc-web-client.mjs)
            if (games) start.ArgumentList.Add($"http://127.0.0.1:{port}"); // (#2695: GameBoards' Worker)
            var player = new TvWebPlayer(Process.Start(start)!);
            player.Id = (await player.Next(e => e.TryGetProperty("welcome", out _), ct)).GetProperty("welcome").GetString()!;
            await player.Do(new { at });
            return player;
        }

        internal async Task<JsonElement> Next(Func<JsonElement, bool> accept, CancellationToken ct)
        {
            while (true)
            {
                var e = await lines.Reader.ReadAsync(ct);
                Seen.Add(e);
                if (accept(e)) return e;
            }
        }

        /// <summary>The next state of `screen` that `accept` likes.</summary>
        internal Task<JsonElement> State(string screen, Func<JsonElement, bool> accept, CancellationToken ct) =>
            Next(e => e.TryGetProperty("k", out var k) && k.GetString() == "state" && e.GetProperty("screen").GetString() == screen && accept(e), ct);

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
    public async Task TheGameAndWebPlayersShareTheHomeTvsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-hometv-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player and the game stand in the living room (TV_MEDIA lounge: x 0.18-5.57, z 7.8-12.52, level 0)
            await using var web = await TvWebPlayer.Join(port, "Webb", [3, 0, 10], ct);
            await web.State("lounge", _ => true, ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string lounge = Frame(x: 300, y: 1050, z: 0), bedroom = Frame(x: 420, y: 250, z: 325);
            string frame = lounge;
            async Task<string[]> Rows() => (await Sync(bridge, Volatile.Read(ref frame), "Shared")).Split('\n');
            bool playing = true;
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Rows(); await Task.Delay(150, ct); } }, ct);
            async Task<string[]> GameTv(string screen, Func<string[], bool> ready)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 10000; ; await Task.Delay(60, ct))
                {
                    var all = (await Rows()).Where(r => r.StartsWith($"hometv\t{screen}\t", StringComparison.Ordinal)).ToArray();
                    Assert.True(all.Length <= 1, $"one row per screen: {string.Join(" | ", all)}");
                    if (all.Length == 1) { last = all[0].Split('\t'); if (last.Length == 10 && ready(last)) { log.Add(all[0]); return last; } }
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"no {screen} row: {string.Join('|', last)}");
                }
            }
            async Task Game(string screen, string kind, string q, params string[] args) =>
                await Sync(bridge, string.Join('\t', ["shared", "tv", screen, kind, q, .. args]));
            // the game's ordinary switch, as BP_LundenLoungeTV.Share: a short claim, `tv`, release
            async Task<string[]> GameSwitch(string screen, bool on, int ch)
            {
                var row = await GameTv(screen, _ => true);
                Assert.Equal("0", row[3]);
                await Game(screen, "claim", row[2]);
                row = await GameTv(screen, r => r[3] == "1");
                await Game(screen, "tv", row[2], on ? "1" : "0", ch.ToString(CultureInfo.InvariantCulture));
                await GameTv(screen, r => r[4] == (on ? "1" : "0") && r[5] == ch.ToString(CultureInfo.InvariantCulture));
                await Game(screen, "release", row[2]);
                return await GameTv(screen, r => r[3] == "0" && r[4] == (on ? "1" : "0"));
            }
            long Q(JsonElement e) => e.GetProperty("q").GetInt64();

            // 1. entering: the room's TV state, nobody controls and no ordinary picture yet
            var row = await GameTv("lounge", _ => true);
            Assert.Equal(["0", "-1"], row[3..5]);
            string gameId = (await Rows())[0].Split('\t')[1];
            // 2. the web's remote switches the TV on: the game shows the same programme
            await web.Do(new { toggle = "lounge" });
            var seen = await web.State("lounge", e => e.GetProperty("owner").ValueKind == JsonValueKind.Null && e.GetProperty("isOpen").GetBoolean(), ct);
            row = await GameTv("lounge", r => r[4] == "1" && r[3] == "0");
            Assert.Equal(seen.GetProperty("channel").GetInt32().ToString(CultureInfo.InvariantCulture), row[5]);
            // 3. the game changes the programme: once, on every screen; nobody keeps control
            int before = web.Seen.Count;
            int next = (int.Parse(row[5], CultureInfo.InvariantCulture) + 2) % 7;
            row = await GameSwitch("lounge", true, next);
            seen = await web.State("lounge", e => e.GetProperty("owner").ValueKind == JsonValueKind.Null && e.GetProperty("channel").GetInt32() == next, ct);
            Assert.True(seen.GetProperty("isOpen").GetBoolean());
            var changes = web.Seen.Skip(before).Where(e => e.TryGetProperty("k", out _)).ToArray();
            Assert.Equal(3, changes.Length); // claim, tv, release: each one room state, no duplicate
            Assert.Equal(3, changes.Select(Q).Distinct().Count());
            Assert.Equal(gameId, changes[0].GetProperty("owner").GetString());
            // 4. the game switches it off: the web's TV goes dark
            row = await GameSwitch("lounge", false, next);
            await web.State("lounge", e => !e.GetProperty("isOpen").GetBoolean() && e.GetProperty("owner").ValueKind == JsonValueKind.Null, ct);
            // 5. control changes hands: the web opens the film chooser and keeps control; the game's claim is refused
            await web.Do(new { open = "lounge" });
            row = await GameTv("lounge", r => r[3] == "2");
            Assert.Equal("Webb", row[9]);
            await Game("lounge", "claim", row[2]);
            var refusal = await Until(() => Sync(bridge, Volatile.Read(ref frame), "Shared"), r => r.Any(x => x.EndsWith("\ttvno\tlounge\towned", StringComparison.Ordinal)), ct);
            log.Add(refusal.First(x => x.Contains("\ttvno\t", StringComparison.Ordinal)));
            // the controller's own remote works at once (shareTv: no extra claim)
            await web.Do(new { toggle = "lounge" });
            row = await GameTv("lounge", r => r[4] == "1" && r[3] == "2");
            await web.Do(new { close = "lounge" });
            row = await GameTv("lounge", r => r[3] == "0");
            await Game("lounge", "claim", row[2]);
            row = await GameTv("lounge", r => r[3] == "1");
            await web.State("lounge", e => e.GetProperty("owner").GetString() == gameId, ct);
            await web.Do(new { toggle = "lounge" }); // refused on the web: somebody else controls
            Assert.Equal("Någon annan styr TV:n just nu.", (await web.Next(e => e.TryGetProperty("notice", out var n) && n.ValueKind == JsonValueKind.String, ct)).GetProperty("notice").GetString());
            await Game("lounge", "release", row[2]);
            row = await GameTv("lounge", r => r[3] == "0");
            Assert.Equal("1", row[4]); // (the refused web switch changed nothing)
            // 6. an approved film: the game follows the room's time position, also when paused (#3019: after step 5's claim,
            // tv and release, a new second of the room's per-connection limit)
            await Task.Delay(1100, ct);
            await web.Do(new { open = "lounge" });
            await GameTv("lounge", r => r[3] == "2");
            await web.Do(new { choose = new[] { "lounge", "IAVdGTQxxR4" } });
            row = await GameTv("lounge", r => r[6] == "IAVdGTQxxR4" && r[7] == "1");
            await Task.Delay(1500, ct);
            row = await GameTv("lounge", r => r[7] == "1");
            Assert.InRange(double.Parse(row[8], CultureInfo.InvariantCulture), 1.0, 4.0);
            await web.Do(new { open = "lounge" }); // (choosing closed the chooser and let control go; the pause button needs it again)
            await GameTv("lounge", r => r[3] == "2");
            await web.Do(new { cmd = new[] { "lounge", "pause" } });
            seen = await web.State("lounge", e => e.GetProperty("playing").ValueKind == JsonValueKind.False && e.GetProperty("video").GetString() == "IAVdGTQxxR4", ct);
            row = await GameTv("lounge", r => r[7] == "0");
            Assert.Equal(seen.GetProperty("position").GetDouble(), double.Parse(row[8], CultureInfo.InvariantCulture), 1);
            await web.Do(new { close = "lounge" });
            await GameTv("lounge", r => r[3] == "0");
            // 7. a late joiner gets the TV as it stands: the paused film and the ordinary picture under it
            await using var late = await TvWebPlayer.Join(port, "Sen", [2, 0, 11], ct);
            var joined = await late.State("lounge", _ => true, ct);
            Assert.Equal(seen.GetProperty("video").GetString(), joined.GetProperty("video").GetString());
            Assert.Equal(seen.GetProperty("position").GetDouble(), joined.GetProperty("position").GetDouble(), 1);
            Assert.True(joined.GetProperty("isOpen").GetBoolean());
            // 8. Sovrum 1: the room counts the game in front of that TV once it stands there; the living room is not touched.
            // #3019: the web player has just sent claim, pause and release for the living room; the room takes at most
            // PLAYERS.perSecond (6) messages a second from one connection and drops the rest silently, so the bedroom's
            // claim, tv and release (with the position and the 1 s state) start a new second, and the switch waits for
            // the web player's own bedroom state (shareTv stays local without it)
            await Task.Delay(1100, ct);
            Volatile.Write(ref frame, bedroom);
            await web.Do(new { at = new[] { 4.2, 3.25, 2.5 } });
            await web.State("bedroom1", _ => true, ct);
            row = await GameTv("bedroom1", _ => true);
            await web.Do(new { toggle = "bedroom1" });
            row = await GameTv("bedroom1", r => r[4] == "1" && r[3] == "0");
            int bedroomChannel = int.Parse(row[5], CultureInfo.InvariantCulture);
            Assert.Equal("IAVdGTQxxR4", (await GameTv("lounge", _ => true))[6]); // (the living room's row stays as the room last told it)
            // 9. the game drops out (no frames for MissingGameMs) while the web changes the bedroom TV, then comes back
            string welcomes = (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal));
            Volatile.Write(ref playing, false);
            await Dropped(bridge, ct);
            await web.Do(new { channel = "bedroom1" });
            var away = await web.State("bedroom1", e => e.GetProperty("owner").ValueKind == JsonValueKind.Null && e.GetProperty("channel").GetInt32() != bedroomChannel, ct);
            Volatile.Write(ref playing, true);
            row = await GameTv("bedroom1", r => r[5] == away.GetProperty("channel").GetInt32().ToString(CultureInfo.InvariantCulture));
            Assert.NotEqual(welcomes, (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal))); // a new connection
            Assert.Equal(gameId, (await Rows())[0].Split('\t')[1]); // (the room knows the game again by its away token)
            Assert.Equal(["0", "1"], row[3..5]);
            // 10. #3016: the game's film chooser in Sovrum 1 (tv_chooser.py): opening claims, a picked film is `select`ed in
            // control, closing lets go; the web player in front of that TV gets the film playing, and nobody keeps control
            await Task.Delay(1100, ct);
            await Game("bedroom1", "claim", row[2]);
            row = await GameTv("bedroom1", r => r[3] == "1");
            await Game("bedroom1", "select", row[2], "IAVdGTQxxR4");
            row = await GameTv("bedroom1", r => r[6] == "IAVdGTQxxR4" && r[3] == "1");
            await Game("bedroom1", "release", row[2]);
            row = await GameTv("bedroom1", r => r[3] == "0");
            Assert.Equal(["IAVdGTQxxR4", "1"], row[6..8]);
            var picked = await web.State("bedroom1", e => e.GetProperty("video").GetString() == "IAVdGTQxxR4"
                && e.GetProperty("owner").ValueKind == JsonValueKind.Null, ct);
            Assert.True(picked.GetProperty("playing").GetBoolean());
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_HOMETV_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
