using System.Collections.Concurrent;
using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2646: the day's chores shared between the players (#1976: src/choresync.js, room cloudflare/chores.js, main.js ghosts.onChores).
public sealed partial class PlayerBridgeTests
{
    const string ChoreKey = "0123456789abcdef", ChoreDayValue = "2026-12-07";

    [Fact]
    public void SharedChoresUseTheWebProtocol()
    {
        var room = new SharedRoom();
        foreach (string bad in new[] { "shared\tch\thi\tNOTHEX0123456789", "shared\tch\thi\t0123", "shared\tch\tg\t" + ChoreKey + "\t7-12-2026\tmakeBed\tbed",
            "shared\tch\tg\t" + ChoreKey + "\t2026-12-07\t1makeBed\tbed", "shared\tch\tg\t" + ChoreKey + "\t2026-12-07\tmakeBed", "shared\tch\tx\t" + ChoreKey })
            Assert.False(room.Offer(bad));
        Assert.True(room.Offer("shared\tch\thi\t" + ChoreKey));
        Assert.Equal("""{"t":"ch","k":"hi","u":"0123456789abcdef"}""", room.Next()!.Json);
        Assert.True(room.Offer($"shared\tch\tg\t{ChoreKey}\t{ChoreDayValue}\tmakeBed\trest"));
        Assert.True(room.Offer($"shared\tch\tg\t{ChoreKey}\t{ChoreDayValue}\tmakeBed\tbed"));
        Assert.Equal("""{"t":"ch","k":"g","u":"0123456789abcdef","d":"2026-12-07","i":"makeBed","g":"rest"}""", room.Next()!.Json);
        Assert.Null(room.Next()); // the room drops a goal within 0.8 x CHORE_SYNC.every of the last one
        Thread.Sleep(300);
        Assert.Contains("\"g\":\"bed\"", room.Next()!.Json);

        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Rows() => room.Snapshot("me").Split('\n').Where(r => r.StartsWith("ch\t", StringComparison.Ordinal) || r.StartsWith("cg\t", StringComparison.Ordinal)).ToArray();
        Assert.DoesNotContain(room.Snapshot("").Split('\n'), r => r.StartsWith("ch\t", StringComparison.Ordinal));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Equal(new[] { "ch\t1" }, Rows());
        Receive("""{"t":"ch","k":"L","rows":[["2026-12-07","makeBed","rest",1,""],["2026-12-07","makeBed","bed",0,"Åsa \"A\""],["bad","makeBed","x",0,""],["2026-12-06","washDish","wash",0,"Bo"]]}""");
        Assert.Equal(new[] { "ch\t1", "cg\t1\t2026-12-07\tmakeBed\trest\t1\t", "cg\t2\t2026-12-07\tmakeBed\tbed\t0\tÅsa %22A%22",
            "cg\t3\t2026-12-06\twashDish\twash\t0\tBo" }, Rows());
        // a goal the room already told of is noted once (a repeated event, or our own goal coming back as somebody else's)
        Receive("""{"t":"ch","k":"g","d":"2026-12-07","i":"makeBed","g":"bed","n":"Åsa"}""");
        Receive("""{"t":"ch","k":"g","d":"2026-12-07","i":"makeBed","g":"rest","n":"Bo"}""");
        Assert.Equal(4, Rows().Length);
        Assert.Equal("cg\t1\t2026-12-07\tmakeBed\trest\t1\t", Rows()[1]);
        Receive("""{"t":"ch","k":"g","d":"2026-12-07","i":"washDish","g":"wash","n":"Bo"}""");
        Assert.Equal("cg\t4\t2026-12-07\twashDish\twash\t0\tBo", Rows()[^1]);
        // a new welcome: a new room state, nothing told yet
        Receive("""{"t":"w","i":"me"}""");
        Assert.Equal(new[] { "ch\t2" }, Rows());
    }

    // A web player (chores-web-client.mjs: the web's own choresync.js, TasksManager.completeGoal and main.js ghosts.onChores) and
    // the Windows launcher in one private local Worker (cloudflare/dev.mjs on a loopback port, never production) do "Bädda efter
    // vilan" together. The test plays the Windows game's side of the wire (build_tasks.py's StepShared); test_chores.py checks the
    // game's own rules on the same rows.
    [Fact]
    public async Task WebAndWindowsShareTheChoresThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(90));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dirs = new List<DirectoryInfo>();
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        Process? web = null;
        string day = DateTime.Now.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var seen = new List<string>();
            var inbox = new ConcurrentQueue<JsonElement>();
            var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardInput = true, StandardOutputEncoding = new UTF8Encoding(false),
                StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string arg in new[] { "tools/unreal-engine/tests/chores-web-client.mjs", endpoint.ToString(), "Åsa", "new", day, "makeBed" })
                info.ArgumentList.Add(arg);
            web = Process.Start(info)!;
            web.OutputDataReceived += (_, e) => {
                if (string.IsNullOrEmpty(e.Data)) return;
                lock (seen) seen.Add(e.Data);
                using var doc = JsonDocument.Parse(e.Data); inbox.Enqueue(doc.RootElement.Clone());
            };
            web.BeginOutputReadLine();

            PlayerBridge? bridge = null;
            string last = "";
            PlayerBridge Open()
            {
                var dir = Directory.CreateTempSubdirectory("lunden-chores-");
                dirs.Add(dir);
                return PlayerBridge.Open(dir.FullName, endpoint);
            }
            string[]? Rows()
            {
                try {
                    using var stream = new FileStream(Path.Combine(bridge!.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                    last = string.Join(" | ", rows);
                    return rows;
                } catch (FileNotFoundException) { return null; } catch (IOException) { return null; }
            }
            string[] Goals(string[] rows) => rows.Where(r => r.StartsWith("cg\t", StringComparison.Ordinal)).ToArray();
            async Task<string[]> Windows(Func<string[], bool> ready)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException("Last Shared rows: " + last + "; web: " + string.Join(" ", seen));
                    await Sync(bridge!, Frame());
                    if (Rows() is { } rows && ready(rows)) return rows;
                    await Task.Delay(60, CancellationToken.None);
                }
            }
            async Task<JsonElement> Heard(Func<JsonElement, bool> want)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException("Web heard: " + string.Join(" ", seen) + "; rows: " + last);
                    while (inbox.TryDequeue(out var m)) if (want(m)) return m;
                    if (bridge != null) await Sync(bridge, Frame());
                    await Task.Delay(40, CancellationToken.None);
                }
            }
            async Task Quiet(int ms)
            {
                for (var end = Environment.TickCount64 + ms; Environment.TickCount64 < end;) { await Sync(bridge!, Frame()); await Task.Delay(60, ct); }
            }
            static bool Ev(JsonElement m, string ev) => m.GetProperty("ev").GetString() == ev;
            static JsonElement Bed(JsonElement state) => state.GetProperty("tasks").GetProperty("makeBed");
            static string[] Strings(JsonElement list) => list.EnumerateArray().Select(v => v.GetString()!).ToArray();
            // The game's side: a new `ch` value is a new connection: who we are, then today's own goals again.
            async Task Hello(params string[] own)
            {
                await Sync(bridge!, "shared\tch\thi\t" + ChoreKey);
                foreach (string g in own) await Sync(bridge!, $"shared\tch\tg\t{ChoreKey}\t{day}\tmakeBed\t{g}");
            }

            // 1. Both are in the room with "Bädda efter vilan"; the room has no goals yet.
            await Heard(m => Ev(m, "welcome"));
            bridge = Open();
            var rows = await Windows(r => r.Contains("ch\t1"));
            await Hello();
            // 2. The web player lies down (makeBed.rest, own): it counts for the Windows player's chore, credited to Åsa.
            web.StandardInput.WriteLine("goal makeBed rest");
            rows = await Windows(r => Goals(r).Length == 1);
            Assert.Equal($"cg\t1\t{day}\tmakeBed\trest\t0\tÅsa", Goals(rows)[0]);
            // 3. The Windows player makes the bed (makeBed.bed): the web player's chore is finished and paid once (rest was theirs).
            await Sync(bridge, $"shared\tch\tg\t{ChoreKey}\t{day}\tmakeBed\tbed");
            var paid = await Heard(m => Ev(m, "paid"));
            Assert.Equal(15, paid.GetProperty("points").GetInt32());
            var state = Bed(await Heard(m => Ev(m, "state")));
            Assert.Equal(new[] { "bed", "rest" }, Strings(state.GetProperty("goals")));
            Assert.Equal(new[] { "rest" }, Strings(state.GetProperty("own")));
            Assert.Equal(new[] { "Klara" }, Strings(state.GetProperty("helpers")));
            Assert.True(state.GetProperty("done").GetBoolean());
            Assert.Equal(1, state.GetProperty("count").GetInt32());
            // 4. Repeated events: the Windows bed goal again and the web rest goal again reach nobody and pay nothing.
            await Quiet(400);
            await Sync(bridge, $"shared\tch\tg\t{ChoreKey}\t{day}\tmakeBed\tbed");
            web.StandardInput.WriteLine("again makeBed rest");
            await Heard(m => Ev(m, "sent") && m.GetProperty("m").GetProperty("k").GetString() == "g");
            await Quiet(1500);
            Assert.DoesNotContain(inbox, m => Ev(m, "heard") || Ev(m, "paid"));
            Assert.Single(Goals(Rows()!));
            // 5. The web player's connection drops and comes back: the room's list says the rest was theirs, the bed Klara's;
            //    nothing changes and nothing is paid again.
            web.StandardInput.WriteLine("reconnect");
            var list = await Heard(m => Ev(m, "heard") && m.GetProperty("m").GetProperty("k").GetString() == "L");
            var listed = list.GetProperty("m").GetProperty("rows").EnumerateArray()
                .Select(r => $"{r[1].GetString()}.{r[2].GetString()}:{r[3].GetInt32()}:{r[4].GetString()}").Order().ToArray();
            Assert.Equal(new[] { "makeBed.bed:0:Klara", "makeBed.rest:1:" }, listed);
            state = Bed(await Heard(m => Ev(m, "state")));
            Assert.Equal(1, state.GetProperty("count").GetInt32());
            Assert.DoesNotContain(inbox, m => Ev(m, "paid"));
            // 6. The Windows player reconnects (a new launcher connection): the game says who it is and re-sends its own goal;
            //    the room's list marks the bed as ours and the rest as Åsa's.
            await bridge.DisposeAsync();
            bridge = Open();
            rows = await Windows(r => r.Contains("ch\t1"));
            await Hello("bed");
            rows = await Windows(r => Goals(r).Length == 2);
            Assert.Equal(new[] { $"{day}\tmakeBed\tbed\t1\t", $"{day}\tmakeBed\trest\t0\tÅsa" },
                Goals(rows).Select(r => string.Join('\t', r.Split('\t')[2..])).Order().ToArray());
            await Quiet(800);
            Assert.DoesNotContain(inbox, m => Ev(m, "paid")); // (the re-sent goal is not news for the web player)
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
            await bridge.DisposeAsync();
        }
        finally
        {
            if (web is { HasExited: false }) web.Kill(entireProcessTree: true);
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            foreach (var dir in dirs) try { dir.Delete(true); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
        }
    }

    // #2646, opt-in (LUNDEN_TEST_UE_EDITOR = the installed UnrealEditor-Cmd.exe and LUNDEN_TEST_CHORES_LIVE=1): the real Windows
    // game in PIE (test_chores_live.py, L_Lunden, synthetic profile "Klara") and a web player (chores-web-client.mjs, "Åsa") do
    // "Bädda efter vilan" together through the launcher's PlayerBridge and a private local Worker (never production).
    [Fact]
    public async Task WindowsGameAndWebShareTheChoresLive()
    {
        string? engine = Environment.GetEnvironmentVariable("LUNDEN_TEST_UE_EDITOR");
        if (engine == null || Environment.GetEnvironmentVariable("LUNDEN_TEST_CHORES_LIVE") != "1") return;
        using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(16));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-chores-live-");
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        Process? web = null;
        var seen = new List<string>();
        bool verified = false;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            using var editor = new LiveNetworkEditor(engine, Root(), dir.FullName, bridge, "test_chores_live");
            string Stage() { try { using var d = JsonDocument.Parse(File.ReadAllText(Path.Combine(bridge.DirectoryPath, "chores-live.json")));
                return d.RootElement.GetProperty("stage").GetString()!; } catch (Exception e) when (e is IOException or JsonException) { return ""; } }
            JsonElement Game() { using var d = JsonDocument.Parse(File.ReadAllText(Path.Combine(bridge.DirectoryPath, "chores-live.json"))); return d.RootElement.Clone(); }
            async Task<JsonElement> GameAt(string stage)
            {
                while (Stage() != stage) await Task.Delay(200, ct);
                var g = Game();
                Console.WriteLine($"game {stage}: {g.GetRawText()}");
                return g;
            }
            void Step(string stage)
            {
                string file = Path.Combine(bridge.DirectoryPath, "live-step.json");
                File.WriteAllText(file + ".tmp", JsonSerializer.Serialize(new { stage }));
                File.Move(file + ".tmp", file, true);
            }
            var inbox = new ConcurrentQueue<JsonElement>();
            async Task<JsonElement> Heard(Func<JsonElement, bool> want)
            {
                while (true) {
                    while (inbox.TryDequeue(out var m)) if (want(m)) return m;
                    await Task.Delay(50, ct);
                }
            }
            static bool Ev(JsonElement m, string ev) => m.GetProperty("ev").GetString() == ev;

            var ready = await GameAt("ready");
            string day = ready.GetProperty("day").GetString()!;
            var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardInput = true, StandardOutputEncoding = new UTF8Encoding(false),
                StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string arg in new[] { "tools/unreal-engine/tests/chores-web-client.mjs", endpoint.ToString(), "Åsa", "new", day, "makeBed" })
                info.ArgumentList.Add(arg);
            web = Process.Start(info)!;
            web.OutputDataReceived += (_, e) => {
                if (string.IsNullOrEmpty(e.Data)) return;
                lock (seen) seen.Add(e.Data);
                Console.WriteLine("web " + e.Data);
                using var doc = JsonDocument.Parse(e.Data); inbox.Enqueue(doc.RootElement.Clone());
            };
            web.BeginOutputReadLine();
            await Heard(m => Ev(m, "welcome"));
            // The Windows player rests in the bed (a real E): the rest counts for the web player's chore, credited to Klara.
            Step("rest");
            await GameAt("rest");
            var heard = await Heard(m => Ev(m, "heard") && m.GetProperty("m").GetProperty("k").GetString() == "g");
            Assert.Equal("rest", heard.GetProperty("m").GetProperty("g").GetString());
            Assert.Equal("Klara", heard.GetProperty("m").GetProperty("n").GetString());
            // The web player makes the bed: both are paid once, each for their own goal.
            web.StandardInput.WriteLine("goal makeBed bed");
            Assert.Equal(15, (await Heard(m => Ev(m, "paid"))).GetProperty("points").GetInt32());
            Step("bed");
            var paid = await GameAt("paid");
            Assert.Equal(1, paid.GetProperty("record").GetProperty("counts").GetProperty("makeBed").GetInt32());
            // Repeated events: the game's E on the rumpled bed (checked by the game), the web's bed goal again.
            await GameAt("dup");
            web.StandardInput.WriteLine("again makeBed bed");
            await Task.Delay(1500, ct);
            // Both reconnect: the web socket drops and comes back; the game restarts.
            web.StandardInput.WriteLine("reconnect");
            var list = await Heard(m => Ev(m, "heard") && m.GetProperty("m").GetProperty("k").GetString() == "L");
            var listed = list.GetProperty("m").GetProperty("rows").EnumerateArray()
                .Select(r => $"{r[1].GetString()}.{r[2].GetString()}:{r[3].GetInt32()}:{r[4].GetString()}").Order().ToArray();
            Assert.Equal(new[] { "makeBed.bed:1:", "makeBed.rest:0:Klara" }, listed);
            Step("restart");
            var restarted = await GameAt("restarted");
            Assert.Equal(paid.GetProperty("record").GetRawText(), restarted.GetProperty("record").GetRawText());
            await Task.Delay(1000, ct);
            lock (seen) Assert.Single(seen, l => l.Contains("\"ev\":\"paid\"", StringComparison.Ordinal));
            Step("done");
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
            await editor.Verify(ct);
            verified = true;
        }
        finally
        {
            if (web is { HasExited: false }) web.Kill(entireProcessTree: true);
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            if (verified) await DeleteFixtureDirectory(dir);
            else Console.Error.WriteLine("Private Unreal failure report retained at " + dir.FullName + "; web: " + string.Join(" ", seen));
        }
    }
}
