using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3078: a round with two players over the local Worker (cloudflare/dev.mjs): the Windows game sprays with the cans from the
// electrical cabinet (tests/test_spray.py, BP_LundenSpray -> BP_LundenGraffiti.AddSpot), and the `shared gf` packets it wrote
// (tools/unreal-engine/tests/spray-3078-packets.json, recorded by that PIE run) go through the launcher's SharedGraffiti to the
// room; a web player on the web's own GraffitiSync (graffiti-web-client.mjs) gets every spot near the cabinet in the cans'
// colours. With LUNDEN_SPRAY_WEB_OUT set the web player's store (wire records) is written there for the real page's picture
// (tools/unreal-engine/tests/spray-web.cjs).
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public async Task SprayCansPaintFromTheGameReachesAWebPlayer()
    {
        var packets = JsonSerializer.Deserialize<string[]>(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/tests/spray-3078-packets.json")))!;
        int expected = packets.Sum(p => (p.Split('\t').Length - 2) / 8);
        Assert.True(expected >= 10, $"the PIE run's packets hold {expected} spots");
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-spray-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player stands on Sankt Lars väg in front of the cabinet (web metres: ELCABINET x 19.45, z 66)
            await using var web = await TvWebPlayer.Join(port, "Webb", [21, -3, 66], ct, "tools/unreal-engine/tests/graffiti-web-client.mjs");
            var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            bool playing = true;
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Sync(bridge, Frame(x: 2160, y: 6600, z: -210)); await Task.Delay(100, ct); } }, ct);
            await Task.Delay(1500, ct); // (the room's snapshot first: SharedGraffiti sends nothing before it)
            foreach (string packet in packets) await Paint(bridge, packet);
            static int Spots(JsonElement e) => e.TryGetProperty("spots", out var s) ? s.GetArrayLength() : -1;
            var seen = await web.Next(e => Spots(e) >= expected - 2, ct);
            // the launcher skips a spot within SPRAY.gap of the last of the same can (Graffiti.add): the game already did
            var spots = seen.GetProperty("spots").EnumerateArray().ToArray();
            Assert.InRange(spots.Length, expected - 2, expected);
            foreach (var s in spots)
            {
                double x = s[0].GetDouble(), y = s[1].GetDouble(), z = s[2].GetDouble();
                Assert.InRange(x, 19.0, 23.5); Assert.InRange(z, 63.5, 68.5); Assert.InRange(y, -4.0, -1.5); // on the pavement by the cabinet
                Assert.InRange(s[6].GetInt32(), 0, 1); // the red and the blue can
                Assert.InRange(s[7].GetInt32(), 15, 40); // cm: (SPRAY.size + grow x 1-3 m) x 0.85-1.15
            }
            Assert.Contains(spots, s => s[6].GetInt32() == 0);
            Assert.Contains(spots, s => s[6].GetInt32() == 1);
            string? output = Environment.GetEnvironmentVariable("LUNDEN_SPRAY_WEB_OUT");
            if (!string.IsNullOrEmpty(output)) File.WriteAllText(output, seen.GetProperty("spots").GetRawText());
            Volatile.Write(ref playing, false);
            await bridge.DisposeAsync();
        }
        finally
        {
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill(true);
            try { dir.Delete(true); } catch (IOException) { }
        }
    }
}
