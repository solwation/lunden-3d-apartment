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

// #2690: the clubhouse DJ booth shared between the Windows game (through the launcher's SharedDj) and the web's
// PlayroomMusic / djstate.js, over the local Worker (cloudflare/dev.mjs) with web players built from the web's own code
// (tools/unreal-engine/tests/dj-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void DjCommandsAreTheRoomsOwn()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tdj\tplay", "shared\tdj\tplay\t2", "shared\tdj\ttrack\t0\t24", "shared\tdj\ttrack\t0\t1.5",
            "shared\tdj\tgain\t1\t1.2", "shared\tdj\tcross\t-0.1", "shared\tdj\tcross\tNaN", "shared\tdj\tvolume\t11", "shared\tdj\tshuffle\t1",
            "shared\tdj\tdance", "shared\tdj\tstop\t0" })
            Assert.False(room.Offer(input));
        foreach (string input in new[] { "shared\tdj\tplay\t1", "shared\tdj\ttrack\t0\t23", "shared\tdj\tgain\t1\t0.4", "shared\tdj\tcross\t0.7",
            "shared\tdj\tvolume\t7", "shared\tdj\tshuffle", "shared\tdj\tstop" })
            Assert.True(room.Offer(input));
        string[] expected = ["""{"t":"mus","k":"d","c":"play","s":1}""", """{"t":"mus","k":"d","c":"track","s":0,"v":23}""",
            """{"t":"mus","k":"d","c":"gain","s":1,"v":0.4}""", """{"t":"mus","k":"d","c":"cross","v":0.7}""",
            """{"t":"mus","k":"d","c":"volume","v":7}""", """{"t":"mus","k":"d","c":"shuffle"}""", """{"t":"mus","k":"d","c":"stop"}"""];
        foreach (string json in expected)
            using (var d = JsonDocument.Parse(room.Next()!.Json)) Assert.Equal(json, d.RootElement.GetRawText());
    }

    [Fact]
    public void DjRowFollowsTheRoomsStates()
    {
        var room = new SharedRoom();
        string Row() => room.Snapshot("me").Split('\n').Single(r => r.StartsWith("dj\t", StringComparison.Ordinal));
        void Say(string json) { using var m = JsonDocument.Parse(json); room.Receive(m.RootElement.GetProperty("t").GetString()!, m.RootElement, id => id); }
        Assert.DoesNotContain(room.Snapshot("me").Split('\n'), r => r.StartsWith("dj\t", StringComparison.Ordinal));
        Say("""{"t":"w","i":"me","ps":[]}""");
        Assert.Equal("dj\t1\t1\t0\t1\t0\t0\t0\t0\t1\t1\t0\t5\t0", Row()); // the room's fresh booth (freshDJ)
        // two decks, B paused at 6.5 s, A stopped; positions are elapsed already
        Say("""{"t":"mus","st":"paused","ix":5,"pos":0,"dj":{"ix":[0,5],"on":[false,false],"pos":[0,6500],"at":[0,4500],"gain":[0.4,1],"cross":0.7,"volume":7,"shuffle":true}}""");
        Assert.Equal("dj\t2\t1\t0\t5\t0\t0\t0\t6500\t0.4\t1\t0.7\t7\t1", Row());
        Say("""{"t":"mus","st":"playing","ix":5,"pos":0,"dj":{"ix":[0,5],"on":[false,true],"pos":[0,6500],"at":[0,4500],"gain":[0.4,1],"cross":0.7,"volume":7,"shuffle":true}}""");
        Thread.Sleep(120);
        var f = Row().Split('\t');
        Assert.InRange(double.Parse(f[8], CultureInfo.InvariantCulture), 6600, 7500); // a playing deck runs on from the state's arrival
        // an invalid state changes nothing; the web's music menu (one transport) shows on deck A
        Say("""{"t":"mus","st":"playing","ix":5,"pos":0,"dj":{"ix":[0,99],"on":[false,true],"pos":[0,0],"at":[0,0],"gain":[1,1],"cross":0,"volume":5,"shuffle":false}}""");
        Assert.StartsWith("dj\t3\t1\t0\t5\t", Row());
        Say("""{"t":"mus","st":"paused","ix":3,"pos":12000}""");
        Assert.Equal("dj\t4\t0\t3\t1\t0\t0\t12000\t0\t1\t1\t0\t-1\t0", Row());
        Say("""{"t":"mus","k":"d","c":"play","s":0}"""); // (a command, not a state)
        Assert.StartsWith("dj\t4\t", Row());
        Say("""{"t":"w","i":"me","ps":[]}"""); // a reconnect: fresh until the room says otherwise
        Assert.Equal("dj\t5\t1\t0\t1\t0\t0\t0\t0\t1\t1\t0\t5\t0", Row());
    }

    [Fact]
    public void TheMusicMenusCrossfadeMovesBetweenTheDecks()
    {
        using var contract = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/dj-contract.json")));
        Assert.Equal(contract.RootElement.GetProperty("crossfadeMs").GetDouble(), SharedDj.Crossfade);
        var room = new SharedRoom();
        string[] Row() => room.Snapshot("me").Split('\n').Single(r => r.StartsWith("dj\t", StringComparison.Ordinal)).Split('\t');
        void Say(string json) { using var m = JsonDocument.Parse(json); room.Receive(m.RootElement.GetProperty("t").GetString()!, m.RootElement, id => id); }
        double D(string v) => double.Parse(v, CultureInfo.InvariantCulture);
        Say("""{"t":"mus","st":"playing","ix":3,"pos":20000}""");
        Assert.Equal(["0", "3", "1", "1", "0"], Row()[2..7]);
        // half way: both play, the crossfader in the middle, moving with the time and a new rev for each step
        Say("""{"t":"mus","st":"playing","ix":3,"pos":23000,"mx":{"to":7,"el":3000}}""");
        var a = Row();
        Thread.Sleep(350);
        var b = Row();
        Assert.Equal(["0", "3", "7", "1", "1"], a[2..7]);
        Assert.InRange(D(a[11]), 0.5, 0.53);
        Assert.InRange(D(b[11]) - D(a[11]), 0.055, 0.12);
        Assert.InRange(D(b[8]), 3300, 3900);
        Assert.NotEqual(a[1], b[1]);
        Assert.StartsWith("2.", b[1]);
        // paused in it: both stand still
        Say("""{"t":"mus","st":"paused","ix":3,"pos":24000,"mx":{"to":7,"el":4500}}""");
        a = Row();
        Thread.Sleep(150);
        Assert.Equal(a, Row());
        Assert.Equal(["0", "3", "7", "0", "0", "24000", "4500", "1", "1", "0.75"], a[2..12]);
        // over: only the new one, and it stays on its deck when the room has settled the mix (no second start)
        Say("""{"t":"mus","st":"playing","ix":3,"pos":26500,"mx":{"to":7,"el":6500}}""");
        Assert.Equal(["0", "3", "7", "0", "1"], Row()[2..7]);
        Assert.Equal("1", Row()[11]);
        Say("""{"t":"mus","st":"playing","ix":7,"pos":7000}""");
        Assert.Equal(["0", "3", "7", "0", "1"], Row()[2..7]);
        Assert.Equal("1", Row()[11]);
        // the next one fades back to deck A
        Say("""{"t":"mus","st":"playing","ix":7,"pos":9000,"mx":{"to":8,"el":1500}}""");
        Assert.Equal(["0", "8", "7", "1", "1"], Row()[2..7]);
        Assert.InRange(D(Row()[11]), 0.7, 0.75);
        // a crossfade of a track that is not there changes nothing; a cut starts on deck A again
        string before = string.Join('\t', Row()[2..5]);
        Say("""{"t":"mus","st":"playing","ix":7,"pos":9000,"mx":{"to":99,"el":1500}}""");
        Assert.Equal(before, string.Join('\t', Row()[2..5]));
        Say("""{"t":"mus","st":"playing","ix":2,"pos":0}""");
        Assert.Equal(["0", "2", "1", "1", "0"], Row()[2..7]);
        Assert.Equal("0", Row()[11]);
    }

    sealed class DjWebPlayer : IAsyncDisposable
    {
        readonly Process node;
        readonly Channel<JsonElement> lines = Channel.CreateUnbounded<JsonElement>();
        readonly Task reader;
        internal readonly List<JsonElement> Seen = [];

        DjWebPlayer(Process node)
        {
            this.node = node;
            reader = Task.Run(async () => {
                while (await node.StandardOutput.ReadLineAsync() is { } line)
                    if (line.StartsWith('{')) { using var doc = JsonDocument.Parse(line); await lines.Writer.WriteAsync(doc.RootElement.Clone()); }
                lines.Writer.Complete();
            });
        }

        internal static async Task<DjWebPlayer> Join(int port, string name, double[] at, CancellationToken ct)
        {
            var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                StandardOutputEncoding = new UTF8Encoding(false), StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string a in new[] { "tools/unreal-engine/tests/dj-web-client.mjs", $"ws://127.0.0.1:{port}/players", name }) start.ArgumentList.Add(a);
            var player = new DjWebPlayer(Process.Start(start)!);
            await player.Next(e => e.TryGetProperty("welcome", out _), ct);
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

        /// <summary>The next room music state whose booth (`dj`) `accept` likes.</summary>
        internal async Task<JsonElement> State(Func<JsonElement, bool> accept, CancellationToken ct) =>
            (await Next(e => e.TryGetProperty("dj", out var d) && d.ValueKind == JsonValueKind.Object && accept(d), ct)).GetProperty("dj");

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
    public async Task TheGameAndWebPlayersShareTheDjBoothThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-dj-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // both on the booth's podium in BILJARD (PLAYROOM.dj.podium; the room's inPlayroom presence)
            await using var web = await DjWebPlayer.Join(port, "Webb", [-1498.2, 0.2, -1504.9], ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string frame = Frame(x: -149790, y: -150480, z: 20);
            async Task<string[]> Rows() => (await Sync(bridge, frame, "Shared")).Split('\n');
            bool playing = true;
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Rows(); await Task.Delay(150, ct); } }, ct);
            async Task<string[]> Booth(Func<string[], bool> ready)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 10000; ; await Task.Delay(60, ct))
                {
                    var all = (await Rows()).Where(r => r.StartsWith("dj\t", StringComparison.Ordinal)).ToArray();
                    Assert.True(all.Length <= 1, $"one booth row: {string.Join(" | ", all)}");
                    if (all.Length == 1) { last = all[0].Split('\t'); if (last.Length == 14 && ready(last)) { log.Add(all[0]); return last; } }
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"no booth row: {string.Join('|', last)}");
                }
            }
            // the game's booth: one command until the room's state shows it (BP_LundenDj waits the same way), then the room's
            // 0.4 s between one connection's commands (PLAYERS.music.every: a faster one is answered with the state only)
            async Task Game(Func<string[], bool> done, params string[] args)
            {
                await Sync(bridge, string.Join('\t', ["shared", "dj", .. args]));
                await Booth(done);
                await Task.Delay(400, ct);
            }
            double D(string v) => double.Parse(v, CultureInfo.InvariantCulture);
            int MusStates(int from) => web.Seen.Skip(from).Count(e => e.TryGetProperty("dj", out _));

            // 1. entering: the room's fresh booth (nothing plays yet, so the room says nothing)
            var row = await Booth(_ => true);
            Assert.Equal(["1", "0", "1", "0", "0"], row[2..7]);
            // 2. the web player starts deck A: the game's deck A plays at the same time position
            await web.Do(new { dj = new { c = "play", s = 0 } });
            await web.State(d => d.GetProperty("on")[0].GetBoolean(), ct);
            row = await Booth(r => r[5] == "1");
            Assert.Equal("0", row[3]);
            // 3. the game loads track 5 on deck B, starts it and mixes: every command is one room state on the web
            int before = web.Seen.Count;
            await Game(r => r[4] == "5", "track", "1", "5");
            await Game(r => r[6] == "1", "play", "1");
            await Game(r => r[9] == "0.4", "gain", "0", "0.4");
            await Game(r => r[11] == "0.7", "cross", "0.7");
            var seen = await web.State(d => d.GetProperty("cross").GetDouble() == 0.7, ct);
            Assert.Equal(4, MusStates(before)); // no duplicate and nothing lost
            Assert.Equal(5, seen.GetProperty("ix")[1].GetInt32());
            Assert.True(seen.GetProperty("on")[1].GetBoolean());
            Assert.Equal(0.4, seen.GetProperty("gain")[0].GetDouble());
            // the web's crossfader step reaches the game
            await web.Do(new { step = new object[] { "cross", 0, 1 } });
            row = await Booth(r => r[11] == "0.8");
            Assert.Equal(["0", "5", "1", "1"], row[3..7]);
            Assert.Equal("0.4", row[9]);
            // 4. the same time position on both: the web's deck positions (from its state) against the game's row, now
            await Task.Delay(1200, ct);
            await web.Do(new { step = new object[] { "gain", 1, -1 } }); // (a fresh web state to compare with)
            seen = await web.State(d => d.GetProperty("gain")[1].GetDouble() == 0.9, ct);
            long webAt = Environment.TickCount64;
            row = await Booth(r => r[10] == "0.9");
            long gameAt = Environment.TickCount64;
            for (int s = 0; s < 2; s++)
                Assert.Equal(seen.GetProperty("pos")[s].GetDouble() + (gameAt - webAt), D(row[7 + s]), 400.0);
            Assert.InRange(D(row[7]), 2500, 12000);
            // 5. a reconnect: the game drops out (no frames for MissingGameMs) while the web pauses deck A and turns the
            // master up; the game comes back with a new connection and the room's booth as it stands, and controls it
            string welcomes = (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal));
            Volatile.Write(ref playing, false);
            await Dropped(bridge, ct);
            await web.Do(new { dj = new { c = "play", s = 0 } });
            await web.State(d => !d.GetProperty("on")[0].GetBoolean(), ct);
            await Task.Delay(450, ct);
            await web.Do(new { dj = new { c = "volume", v = 7 } });
            seen = await web.State(d => d.GetProperty("volume").GetInt32() == 7, ct);
            Volatile.Write(ref playing, true);
            row = await Booth(r => r[13] == "0" && r[12] == "7" && r[5] == "0");
            Assert.NotEqual(welcomes, (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal)));
            Assert.Equal(seen.GetProperty("pos")[0].GetDouble(), D(row[7]), 1.0); // deck A paused where the web paused it
            Assert.Equal(["0", "5", "0", "1"], row[3..7]);
            before = web.Seen.Count;
            await Game(r => r[5] == "1", "play", "0");
            seen = await web.State(d => d.GetProperty("on")[0].GetBoolean(), ct);
            row = await Booth(r => r[5] == "1");
            Assert.Equal(1, MusStates(before));
            // 6. a late joiner gets the booth as it stands
            await using var late = await DjWebPlayer.Join(port, "Sen", [-1497.5, 0.2, -1503], ct);
            var joined = await late.State(_ => true, ct);
            Assert.Equal(seen.GetProperty("ix").GetRawText(), joined.GetProperty("ix").GetRawText());
            Assert.Equal(7, joined.GetProperty("volume").GetInt32());
            Assert.Equal(0.8, joined.GetProperty("cross").GetDouble(), 1e-9); // (the web's own step: 0.7 + 0.1)
            // 7. the game stops the music for everybody
            before = web.Seen.Count;
            await Game(r => r[5] == "0" && r[6] == "0", "stop");
            await web.State(d => !d.GetProperty("on")[0].GetBoolean() && !d.GetProperty("on")[1].GetBoolean(), ct);
            await late.State(d => !d.GetProperty("on")[1].GetBoolean(), ct);
            row = await Booth(r => r[5] == "0" && r[6] == "0");
            Assert.Equal(["0", "0"], row[7..9]);
            Assert.Equal(1, MusStates(before));
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_DJ_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
