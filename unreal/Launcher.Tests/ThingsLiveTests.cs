using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2773 (part of #2616), opt-in: one private local room (cloudflare/dev.mjs on loopback, never production) shared by three
// clients at once: a real browser on the real game page (tools/unreal-engine/tests/things-live-web.cjs under
// tools/browsertest.sh, "Åsa"), the launcher (this PlayerBridge) and the Windows game in PIE (test_things_live.py, "Klara"),
// started by the operator with this bridge's -LundenPlayersBridge once bridge.txt names it.
// Run with Windows dotnet when the game is on Windows (#3092), so both read and write the bridge on Windows.
//   LUNDEN_TEST_THINGS_LIVE_DIR  a dedicated directory on a Windows drive
//   CHROME_PATH                 path to a full Chrome executable on Windows
//   LUNDEN_TEST_THINGS_LIVE_OUT  where the browser's pictures and the round's log go (optional)
// The web player takes the remote (e0) and puts it on the hall floor; the Windows player takes it there with a real E and puts it
// on the living-room floor with a real E; both reconnect (the page reloads, the launcher goes away and back); both see the same things
// away from home and the remote at the same place.
public sealed partial class PlayerBridgeTests
{
    static ProcessStartInfo ThingsBrowserStartInfo(string repository)
    {
        var windows = OperatingSystem.IsWindows();
        var info = new ProcessStartInfo(windows ? "node" : Path.Combine(repository, "tools", "browsertest.sh"))
        {
            WorkingDirectory = repository, UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true, RedirectStandardError = true, StandardOutputEncoding = new UTF8Encoding(false)
        };
        if (!windows) info.ArgumentList.Add("node");
        return info;
    }

    [Fact]
    public async Task ThingsLiveBrowserStartsWindowsNode()
    {
        if (!OperatingSystem.IsWindows()) return;
        var info = ThingsBrowserStartInfo(Root());
        info.ArgumentList.Add("-p");
        info.ArgumentList.Add("process.platform");
        using var node = Process.Start(info)!;
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        try
        {
            Assert.Equal("win32", await node.StandardOutput.ReadLineAsync(deadline.Token));
            await node.WaitForExitAsync(deadline.Token);
            Assert.Equal(0, node.ExitCode);
        }
        finally { if (!node.HasExited) node.Kill(); }
    }

    [Fact]
    public async Task WindowsGameAndBrowserShareTheRemoteLive()
    {
        string? root = Environment.GetEnvironmentVariable("LUNDEN_TEST_THINGS_LIVE_DIR");
        if (root == null) return;
        if (OperatingSystem.IsWindows())
            Assert.True(File.Exists(Environment.GetEnvironmentVariable("CHROME_PATH")),
                "Set CHROME_PATH to a full Windows Chrome executable before running the live test.");
        string outDir = Environment.GetEnvironmentVariable("LUNDEN_TEST_THINGS_LIVE_OUT") ?? Path.Combine(root, "out");
        Directory.CreateDirectory(outDir);
        using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(25));
        var ct = deadline.Token;
        var log = new List<string>();
        void Note(string line) { lock (log) log.Add(line); Console.WriteLine(line); }
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        Process? web = null;
        string? liveDir = null;
        foreach (string old in new[] { "bridge.txt", "things-live.json", "live-step.json" })
            File.Delete(Path.Combine(root, old));
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            await using var bridge = PlayerBridge.Open(root, endpoint);
            string dir = liveDir = bridge.DirectoryPath;
            File.WriteAllText(Path.Combine(root, "bridge.txt"), Path.GetRelativePath(root, dir));
            Note($"worker 127.0.0.1:{port}; bridge {Path.GetRelativePath(root, dir)}");

            JsonElement Game()
            {
                for (int i = 0; ; i++)
                    try { using var d = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "things-live.json"))); return d.RootElement.Clone(); }
                    catch (Exception e) when (i < 20 && e is IOException or JsonException) { Thread.Sleep(50); }
            }
            async Task<JsonElement> GameUntil(Func<JsonElement, bool> ok, string what, int seconds = 240)
            {
                var end = DateTime.UtcNow.AddSeconds(seconds);
                while (true) {
                    if (File.Exists(Path.Combine(dir, "things-live.json"))) {
                        var g = Game();
                        if (ok(g)) { Note($"game {what}: {g.GetRawText()}"); return g; }
                        if (DateTime.UtcNow > end) {
                            string peers = Path.Combine(dir, "peers.csv");
                            Note("peers.csv: " + (File.Exists(peers) ? File.ReadAllText(peers).Replace("\n", " | ") : "none"));
                            throw new TimeoutException($"game {what}: {g.GetRawText()}");
                        }
                    } else if (DateTime.UtcNow > end) throw new TimeoutException($"game {what}: no things-live.json");
                    await Task.Delay(200, ct);
                }
            }
            void Step(string stage)
            {
                string file = Path.Combine(dir, "live-step.json");
                for (int i = 0; ; i++)
                    try { File.WriteAllText(file + ".tmp", JsonSerializer.Serialize(new { stage })); File.Move(file + ".tmp", file, true); break; }
                    catch (Exception e) when (i < 50 && e is IOException or UnauthorizedAccessException) { Thread.Sleep(100); } // (the game may be reading it)
                Note("step " + stage);
            }
            static double[] At(JsonElement e0) => e0.GetProperty("at").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            static double[] Web(JsonElement w) => w.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            // Unreal cm (x, y, z up) = the web's metres (x, z, y) x 100 (ThingSpace)
            static double Apart(double[] ue, double[] web) => Math.Sqrt(Math.Pow(ue[0] / 100 - web[0], 2) + Math.Pow(ue[1] / 100 - web[2], 2) + Math.Pow(ue[2] / 100 - web[1], 2));
            static string[] Names(JsonElement e, string key) => e.GetProperty(key).EnumerateArray().Select(v => v.GetString()!).ToArray();

            // 1. The Windows game in the room (the operator starts PIE with this bridge), the things live
            var g0 = await GameUntil(g => g.GetProperty("live").GetBoolean(), "ready", 900);
            Assert.Equal("home", g0.GetProperty("e0").GetProperty("room").GetString() is "" ? "home" : g0.GetProperty("e0").GetProperty("room").GetString());

            // 2. A real browser joins the same room
            var info = ThingsBrowserStartInfo(Root());
            foreach (string arg in new[] { "tools/unreal-engine/tests/things-live-web.cjs", port.ToString(CultureInfo.InvariantCulture), outDir })
                info.ArgumentList.Add(arg);
            web = Process.Start(info)!;
            web.ErrorDataReceived += (_, e) => { if (!string.IsNullOrEmpty(e.Data)) Note("web! " + e.Data); };
            web.BeginErrorReadLine();
            async Task<JsonElement> WebLine()
            {
                while (true) {
                    string? line = await web.StandardOutput.ReadLineAsync(ct) ?? throw new InvalidOperationException("the browser fixture ended");
                    if (!line.StartsWith('{')) { Note("web: " + line); continue; }
                    Note("web " + line);
                    using var d = JsonDocument.Parse(line);
                    var m = d.RootElement.Clone();
                    if (m.TryGetProperty("error", out var err)) throw new InvalidOperationException("browser: " + err.GetString());
                    return m;
                }
            }
            int sent = 0;
            async Task<JsonElement> WebDo(object cmd)
            {
                // (a file: tools/browsertest.sh's systemd scope gives the browser fixture no stdin)
                var fields = JsonSerializer.SerializeToNode(cmd)!.AsObject();
                fields["n"] = ++sent;
                string file = Path.Combine(outDir, "web-cmd.json");
                File.WriteAllText(file + ".tmp", fields.ToJsonString());
                File.Move(file + ".tmp", file, true);
                return await WebLine();
            }
            var ready = (await WebLine()).GetProperty("ready");
            Assert.True(ready.GetProperty("live").GetBoolean());
            Assert.Equal("home", ready.GetProperty("room").GetString());
            string webId = ready.GetProperty("me").GetString()!;

            // 3. The web player takes the remote: gone at the Windows game
            var w = await WebDo(new { cmd = "take" });
            Assert.True(w.GetProperty("inHand").GetBoolean());
            await GameUntil(g => g.GetProperty("e0").GetProperty("heldByOther").GetBoolean() && !g.GetProperty("e0").GetProperty("visible").GetBoolean(),
                "the web holds the remote", 30);
            // 4. ... and puts it on the hall floor: it lies there at the Windows game
            w = await WebDo(new { cmd = "put", at = new[] { 4.2, 0.0, 9.9 }, yaw = 0.5 });
            Assert.Equal("world", w.GetProperty("room").GetString());
            var webPut = Web(w);
            var g1 = await GameUntil(g => g.GetProperty("e0").GetProperty("visible").GetBoolean() && g.GetProperty("e0").GetProperty("room").GetString() == "world"
                && Apart(At(g.GetProperty("e0")), webPut) < 0.03, "the remote lies where the web put it", 30);
            Note($"web put {string.Join(',', webPut)} ~ game {string.Join(',', At(g1.GetProperty("e0")))}: {Apart(At(g1.GetProperty("e0")), webPut):0.000} m");
            Step("shot:unreal-sees-web-put");
            await GameUntil(g => g.GetProperty("stage").GetString() == "shot:unreal-sees-web-put-done", "picture 1", 60);
            await WebDo(new { cmd = "shot", name = "web-put-on-floor" });

            // 5. The Windows player takes it there with a real E: gone at the web
            Step("take");
            await GameUntil(g => g.GetProperty("stage").GetString() == "take-done" && g.GetProperty("e0").GetProperty("inHand").GetBoolean(), "the game took it", 60);
            w = await WebDo(new { cmd = "info" });
            Assert.True(w.GetProperty("other").GetBoolean() && !w.GetProperty("visible").GetBoolean() && w.GetProperty("room").GetString() == "held");
            // 6. ... and puts it on the living-room floor with a real E: it lies there at the web
            Step("put");
            var g2 = await GameUntil(g => g.GetProperty("stage").GetString() == "put-done" && !g.GetProperty("e0").GetProperty("inHand").GetBoolean()
                && g.GetProperty("e0").GetProperty("room").GetString() == "world", "the game put it on the floor", 60);
            var table = At(g2.GetProperty("e0"));
            w = await WebDo(new { cmd = "info" });
            Assert.True(w.GetProperty("visible").GetBoolean() && w.GetProperty("local").GetString() == "world" && Apart(table, Web(w)) < 0.03,
                $"web {w.GetRawText()} vs game {string.Join(',', table)}");
            Note($"game put {string.Join(',', table)} ~ web {string.Join(',', Web(w))}: {Apart(table, Web(w)):0.000} m");
            Step("shot:unreal-put-on-floor");
            await GameUntil(g => g.GetProperty("stage").GetString() == "shot:unreal-put-on-floor-done", "picture 2", 60);
            await WebDo(new { cmd = "shot", name = "web-sees-unreal-put" });

            // 7. Both reconnect: the page reloads (a new connection and welcome), the launcher goes away and back
            w = await WebDo(new { cmd = "reconnect" });
            Assert.NotEqual(webId, w.GetProperty("me").GetString());
            Step("away");
            var g3 = await GameUntil(g => g.GetProperty("stage").GetString() == "away-done" && g.GetProperty("live").GetBoolean(), "the game is back", 180);
            await Task.Delay(1500, ct);
            w = await WebDo(new { cmd = "info" });
            g3 = Game();
            Note($"after reconnecting: web {w.GetProperty("nonHome").GetInt32()} away from home ({string.Join(',', Names(w, "notHome"))}), " +
                 $"game {g3.GetProperty("nonHome").GetInt32()} ({string.Join(',', Names(g3, "notHome"))})");
            Assert.Equal(Names(w, "notHome"), Names(g3, "notHome"));
            Assert.Equal(1, w.GetProperty("nonHome").GetInt32());
            Assert.Equal("world", w.GetProperty("room").GetString());
            Assert.Equal("world", g3.GetProperty("e0").GetProperty("room").GetString());
            double after = Apart(At(g3.GetProperty("e0")), Web(w));
            double moved = Math.Sqrt(At(g3.GetProperty("e0")).Zip(table, (x, y) => (x - y) * (x - y)).Sum()); // cm
            Assert.True(after < 0.03 && moved < 3,
                $"after: game {string.Join(',', At(g3.GetProperty("e0")))} web {string.Join(',', Web(w))}");
            Note($"after reconnecting: the remote at game {string.Join(',', At(g3.GetProperty("e0")))} ~ web {string.Join(',', Web(w))}: {after:0.000} m");
            Step("shot:unreal-after-reconnect");
            await GameUntil(g => g.GetProperty("stage").GetString() == "shot:unreal-after-reconnect-done", "picture 3", 60);
            await WebDo(new { cmd = "shot", name = "web-after-reconnect" });
            Note($"busiest second: {bridge.BusiestSecond} messages (room limit 6)");
            Assert.InRange(bridge.BusiestSecond, 0, 6);
            Step("done");
            await GameUntil(g => g.GetProperty("stage").GetString() == "done", "the game finished", 60);
            await WebDo(new { cmd = "quit" }).ContinueWith(_ => { }, ct);
            await web.WaitForExitAsync(ct);
            Note("THINGS_LIVE_OK");
        }
        finally
        {
            File.WriteAllLines(Path.Combine(outDir, "things-live.log"), log);
            if (liveDir != null) // (the Windows leg ends too, also after a failure here)
                try { File.WriteAllText(Path.Combine(liveDir, "live-step.json"), "{\"stage\":\"done\"}"); } catch (IOException) { }
            if (web is { HasExited: false }) web.Kill(entireProcessTree: true);
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
        }
    }
}
