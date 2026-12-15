using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2992: the shared spray paint between the Windows game (through the launcher's SharedGraffiti) and the web's own
// src/graffitisync.js GraffitiSync (tools/unreal-engine/tests/graffiti-web-client.mjs) over the local Worker (cloudflare/dev.mjs).
public sealed partial class PlayerBridgeTests
{
    static async Task Paint(PlayerBridge bridge, string body)
    {
        string input = Path.Combine(bridge.DirectoryPath, $"game-{Interlocked.Increment(ref nextPacket)}.csv");
        await File.WriteAllTextAsync(input, PresencePacket.Write(body), Encoding.Unicode);
    }

    static string[] Painted(PlayerBridge bridge)
    {
        try
        {
            using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "graffiti.csv"), FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);
            return (PresencePacket.Read(stream) ?? "").Split('\n');
        }
        catch (Exception e) when (e is FileNotFoundException or DirectoryNotFoundException or IOException) { return []; }
    }

    [Fact]
    public void GraffitiKeepsTheWebsRecordLimitsAndAxes()
    {
        var dir = Directory.CreateTempSubdirectory("lunden-graffiti-");
        try
        {
            string file = Path.Combine(dir.FullName, "graffiti.json");
            double now = 1_765_800_000;
            var g = new SharedGraffiti(file) { Now = () => now };
            // Unreal (x, y, z) cm and a normal in Unreal axes -> the web's (x, z, y) metres, rounded as spotWire
            Assert.True(g.Offer(["shared", "gf", "1234.567", "-250", "80.4", "0", "-1", "0", "2", "23"]));
            Assert.Equal("gf\t1\n1235\t-250\t80\t0\t-1\t0\t2\t23", g.Packet());
            // malformed: not a unit normal, an unknown can, a short group, too many groups
            Assert.False(g.Offer(["shared", "gf", "0", "0", "0", "0", "0", "0", "1", "20"]));
            Assert.False(g.Offer(["shared", "gf", "0", "0", "0", "0", "0", "1", "6", "20"]));
            Assert.False(g.Offer(["shared", "gf", "0", "0", "0", "0", "0", "1", "1"]));
            Assert.False(g.Offer(["shared", "gf", .. Enumerable.Repeat(new[] { "0", "0", "0", "0", "0", "1", "1", "20" }, 33).SelectMany(x => x)]));
            // the same can within SPRAY.gap of the last spot is skipped (Graffiti.add)
            Assert.True(g.Offer(["shared", "gf", "1236", "-250", "80.4", "0", "-1", "0", "2", "23"]));
            Assert.Equal(1, g.Count);
            g.Flush();
            using (var doc = JsonDocument.Parse(File.ReadAllText(file)))
            {
                Assert.Equal(1, doc.RootElement.GetProperty("v").GetInt32());
                Assert.Equal("[12.35,0.8,-2.5,0,0,-1,2,23,1765800000]", doc.RootElement.GetProperty("s")[0].GetRawText());
            }
            // a new launcher reads the same store; after SPRAY.hours the spot is gone, from the game and from the store
            var again = new SharedGraffiti(file) { Now = () => now + 71 * 3600 };
            Assert.Equal(1, again.Count);
            var later = new SharedGraffiti(file) { Now = () => now + 72 * 3600 };
            Assert.Equal(0, later.Count);
            Assert.Equal("gf\t0", later.Packet());
            // the cap: at most SPRAY.max, the oldest go
            var full = new SharedGraffiti() { Now = () => now };
            using var many = JsonDocument.Parse("{\"t\":\"gf\",\"w\":1,\"s\":[" + string.Join(',', Enumerable.Range(0, 1300)
                .Select(i => FormattableString.Invariant($"[{i},0,0,0,1,0,1,20,{now - 2000 + i}]"))) + "]}");
            full.Receive("gf", many.RootElement);
            Assert.Equal(SharedGraffiti.Max, full.Count);
            Assert.StartsWith("gf\t1200\n10000\t", full.Packet());
        }
        finally { dir.Delete(true); }
    }

    [Fact]
    public void GraffitiSendsOnlyWhatTheRoomLacksAfterItsSnapshot()
    {
        double now = 1_765_800_000;
        long clock = 0;
        var g = new SharedGraffiti() { Now = () => now, Clock = () => clock };
        Assert.True(g.Offer(["shared", "gf", "100", "200", "300", "1", "0", "0", "0", "20", "500", "200", "300", "1", "0", "0", "1", "20"]));
        Assert.Null(g.Next()); // (no snapshot of this connection yet)
        g.Receive("w", default);
        using (var snap = JsonDocument.Parse("{\"t\":\"gf\",\"w\":1,\"s\":[[1,3,2,1,0,0,0,20,1765800000],[9,9,9,0,1,0,3,30,1765799000]]}"))
            g.Receive("gf", snap.RootElement);
        Assert.Equal(3, g.Count);
        string block = g.Next()!; // only the spot the room lacks
        Assert.Equal("{\"t\":\"gf\",\"s\":[[5,3,2,1,0,0,1,20,1765800000]]}", block);
        Assert.Null(g.Next());
        // the room lost its memory: everything again, but not sooner than SPRAY.share.every
        using (var ask = JsonDocument.Parse("{\"t\":\"gf\",\"k\":\"ask\"}")) g.Receive("gf", ask.RootElement);
        Assert.Null(g.Next());
        clock += 1200;
        using var sent = JsonDocument.Parse(g.Next()!);
        Assert.Equal(3, sent.RootElement.GetProperty("s").GetArrayLength());
        // a reconnect: nothing before the new snapshot
        g.Reset();
        clock += 5000;
        Assert.True(g.Offer(["shared", "gf", "700", "200", "300", "1", "0", "0", "2", "20"]));
        Assert.Null(g.Next());
    }

    [Fact]
    public async Task GraffitiGoesBothWaysAndLastsAReconnectAndARestart()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-graffiti-");
        const string Script = "tools/unreal-engine/tests/graffiti-web-client.mjs";
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            await using var web = await TvWebPlayer.Join(port, "Webb", [12, 0, -3], ct, Script);
            // 1. the web paints before the Windows game comes: two spots on a wall facing +x (web metres)
            await web.Do(new { paint = new object[] { 12.5, 1.2, -3.4, 1, 0, 0, 0 } });
            await web.Do(new { paint = new object[] { 12.5, 1.4, -3.6, 1, 0, 0, 3 } });
            static bool Has(JsonElement e, int n) => e.TryGetProperty("spots", out var s) && s.GetArrayLength() == n;
            await web.Next(e => Has(e, 2) && e.GetProperty("sent").GetInt32() == 2, ct);

            var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            bool playing = true;
            string Body() => Frame(x: 1200, y: -300, z: 20);
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Sync(Volatile.Read(ref bridge), Body()); await Task.Delay(100, ct); } }, ct);
            async Task<string[]> Until(Func<string[], bool> ready, string what)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 15000; ; await Task.Delay(100, ct))
                {
                    last = Painted(Volatile.Read(ref bridge));
                    if (ready(last)) return last;
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"{what}: {string.Join(" | ", last)}");
                }
            }
            // the game draws the web's spots in Unreal cm and axes (x, z, y)
            var rows = await Until(r => r.Length == 3 && r[0] == "gf\t2", "the web's spots in the game");
            Assert.Contains("1250\t-340\t120\t1\t0\t0\t0\t20", rows);
            Assert.Contains("1250\t-360\t140\t1\t0\t0\t3\t20", rows);

            // 2. the game paints a spot: the web player gets it from the room
            await Paint(bridge, "shared\tgf\t1180\t-410\t95\t-1\t0\t0\t4\t26");
            var seen = await web.Next(e => Has(e, 3), ct);
            Assert.Contains(seen.GetProperty("spots").EnumerateArray(), s => s.GetRawText().StartsWith("[11.8,0.95,-4.1,-1,0,0,4,26,", StringComparison.Ordinal));
            await Until(r => r.Length > 0 && r[0] == "gf\t3", "the game's own spot");

            // 3. the game drops out and comes back: nothing is sent twice, nothing is lost
            Volatile.Write(ref playing, false);
            await Dropped(bridge, ct);
            Volatile.Write(ref playing, true);
            await web.Do(new { paint = new object[] { 12.6, 1.0, -3.0, 1, 0, 0, 5 } });
            await Until(r => r.Length > 0 && r[0] == "gf\t4", "the web's spot after the reconnect");
            await Task.Delay(2500, ct);
            web.Seen.Clear();
            await web.Do(new { at = new[] { 12, 0, -3 } });
            var after = await web.Next(e => e.TryGetProperty("dupes", out _), ct);
            Assert.Equal(0, after.GetProperty("dupes").GetInt32());
            Assert.Equal(1, after.GetProperty("relayed").GetInt32()); // (only the game's one spot ever came relayed)
            Assert.Equal(4, after.GetProperty("spots").GetArrayLength());

            // 4. a new launcher (a restart of the game) keeps the paint from its store, before and after it joins
            Volatile.Write(ref playing, false);
            await Task.Delay(300, ct);
            await bridge.DisposeAsync();
            Assert.Contains("[11.8,0.95,-4.1,-1,0,0,4,26,", File.ReadAllText(Path.Combine(dir.FullName, "graffiti.json")));
            Volatile.Write(ref bridge, PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players")));
            Volatile.Write(ref playing, true);
            await Until(r => r.Length > 0 && r[0] == "gf\t4", "the paint after a restart");
            // a second web player who comes later gets all four from the room (nothing is lost, nothing doubled)
            await using var late = await TvWebPlayer.Join(port, "Sen", [10, 0, -2], ct, Script);
            var all = await late.Next(e => Has(e, 4), ct);
            Assert.Equal(4, all.GetProperty("got").GetInt32());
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
