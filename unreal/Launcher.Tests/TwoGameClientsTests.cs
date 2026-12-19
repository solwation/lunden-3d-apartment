using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2998: two real game clients greet, talk and hug through one room. Each is its own editor process running PIE on L_Lunden
// (tests/test_social_live.py, roles a and b) with its own launcher PlayerBridge, all against one loopback cloudflare/dev.mjs.
// The two scripts pace each other through marker files in a shared folder; nothing but the room carries the social packets.
// Opt-in: LUNDEN_TEST_UE_EDITOR (the Windows UnrealEditor-Cmd.exe) and LUNDEN_TEST_SOCIAL_LIVE=1; two editors run at once.
// LUNDEN_TEST_SOCIAL_LIVE_OUT keeps the pictures and both sides' result.json in that (fresh or empty) folder.
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public async Task TwoGameClientsGreetTalkAndHugThroughTheLocalWorker()
    {
        string? engine = Environment.GetEnvironmentVariable("LUNDEN_TEST_UE_EDITOR");
        if (engine == null || Environment.GetEnvironmentVariable("LUNDEN_TEST_SOCIAL_LIVE") != "1") return;
        using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(25));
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
        var dir = Directory.CreateTempSubdirectory("lunden-social-live-");
        string shared = Environment.GetEnvironmentVariable("LUNDEN_TEST_SOCIAL_LIVE_OUT") ?? Path.Combine(dir.FullName, "shared");
        Directory.CreateDirectory(shared);
        Assert.Empty(Directory.EnumerateFileSystemEntries(shared));
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        bool verified = false;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            string userA = Directory.CreateDirectory(Path.Combine(dir.FullName, "a")).FullName;
            string userB = Directory.CreateDirectory(Path.Combine(dir.FullName, "b")).FullName;
            await using var bridgeA = PlayerBridge.Open(userA, endpoint);
            await using var bridgeB = PlayerBridge.Open(userB, endpoint);
            Dictionary<string, string> Role(string role) => new() { ["LUNDEN_SOCIAL_ROLE"] = role, ["LUNDEN_SOCIAL_LIVE_DIR"] = shared };
            using var editorA = new LiveNetworkEditor(engine, Root(), userA, bridgeA, "test_social_live", Role("a"));
            // The second editor starts once the first plays: two editors loading L_Lunden at once ran out of commit memory.
            var playing = Path.Combine(shared, "a-playing");
            while (!File.Exists(playing) && !File.Exists(Path.Combine(shared, "a-failed"))) await Task.Delay(500, ct);
            using var editorB = new LiveNetworkEditor(engine, Root(), userB, bridgeB, "test_social_live", Role("b"));
            await Task.WhenAll(editorA.Verify(ct), editorB.Verify(ct));
            foreach (string role in new[] { "a", "b" }) {
                using var result = JsonDocument.Parse(await File.ReadAllTextAsync(Path.Combine(shared, role + "-result.json"), ct));
                var checks = result.RootElement.GetProperty("checks").EnumerateObject().ToArray();
                Console.WriteLine($"{role}: {string.Join(", ", checks.Select(c => c.Name + "=" + c.Value.GetProperty("ok").GetBoolean()))}");
                Assert.NotEmpty(checks);
                Assert.All(checks, c => Assert.True(c.Value.GetProperty("ok").GetBoolean(), $"{role} {c.Name}: {c.Value.GetProperty("detail")}"));
                Assert.True(result.RootElement.GetProperty("done").GetBoolean(), role + " did not reach the end");
            }
            verified = true;
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            if (verified) await DeleteFixtureDirectory(dir);
            else Console.Error.WriteLine("Private Unreal failure reports retained at " + dir.FullName);
        }
    }
}
