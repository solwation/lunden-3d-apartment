using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2965: the river's caught fish shared with the web (src/riverfishsync.js, room cloudflare/riverfish.js).
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void SharedRiverFishMatchesTheWebCount()
    {
        using var web = JsonDocument.Parse(Node("""
            import { RIVER_FISH as C } from './src/config.js';
            console.log(JSON.stringify({ count: C.count }));
            """));
        Assert.Equal(SharedRiverFish.Count, web.RootElement.GetProperty("count").GetInt32());
    }

    [Fact]
    public void SharedRiverFishTakesTheGoneListAndAsksForCatches()
    {
        long now = 1_000_000;
        var room = new SharedRoom();
        room.RiverFish.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Row() => room.Snapshot("me").Split('\n').Single(r => r.StartsWith("rfg\t", StringComparison.Ordinal)).Split('\t');
        Assert.False(room.Offer("shared\trf\tc\t18"));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Equal(1 + SharedRiverFish.Count, Row().Length);
        Assert.All(Row()[1..], c => Assert.Equal("0", c));
        // a catch while not near: nothing is asked
        Assert.True(room.Offer("shared\trf\tc\t2"));
        Assert.Null(room.Next());
        // near: 'on'; the room's clock runs 5 s ahead of ours; fish 4 is gone for 100 s more
        Assert.True(room.Offer("shared\trf\t1"));
        Assert.Equal("""{"t":"rf","k":"on"}""", room.Next()!.Json);
        Assert.Null(room.Next());
        Receive("""{"t":"rf","k":"L","now":1005000,"s":1754,"g":[[4,2,1105000],[99,1,5],"x"]}""");
        Assert.Equal("100", Row()[5]);
        // somebody catches fish 7: back as life 1 in 300.5 s
        Receive("""{"t":"rf","k":"g","f":7,"b":1,"u":1305500}""");
        Assert.Equal("300.5", Row()[8]);
        now += 50_000;
        Assert.Equal("50", Row()[5]);
        // our catch of fish 4 is asked in the life the room named
        Assert.True(room.Offer("shared\trf\tc\t4"));
        Assert.Equal("""{"t":"rf","k":"c","f":4,"b":2}""", room.Next()!.Json);
        Assert.True(room.Offer("shared\trf\tc\t3"));
        Assert.Equal("""{"t":"rf","k":"c","f":3,"b":0}""", room.Next()!.Json);
        now += 51_000;
        Assert.Equal("0", Row()[5]);
        // away from the river: 'off'; a new welcome forgets the list and says 'on' again when near
        Assert.True(room.Offer("shared\trf\t0"));
        Assert.Equal("""{"t":"rf","k":"off"}""", room.Next()!.Json);
        Assert.True(room.Offer("shared\trf\t1"));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Equal("""{"t":"rf","k":"on"}""", room.Next()!.Json);
        Assert.All(Row()[1..], c => Assert.Equal("0", c));
    }

    // A web player (tools/unreal-engine/tests/river-fish-web-client.mjs: the web's own RiverFishSync) and the Windows launcher in
    // one private local Worker (cloudflare/dev.mjs on a loopback port): a web catch is gone in the Windows row, a Windows catch
    // (standing where the web's fish swims) is gone for the web player, and the gone list comes back after a reconnection.
    [Fact]
    public async Task RiverCatchesGoBothWaysThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-riverfish-");
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        Process? web = null;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var seen = new List<string>();
            var clock = Stopwatch.StartNew();
            var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardInput = true,
                StandardOutputEncoding = new System.Text.UTF8Encoding(false), StandardInputEncoding = new System.Text.UTF8Encoding(false) };
            info.ArgumentList.Add("tools/unreal-engine/tests/river-fish-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString());
            web = Process.Start(info)!;
            var inbox = new System.Collections.Concurrent.ConcurrentQueue<JsonElement>();
            web.OutputDataReceived += (_, e) => {
                if (string.IsNullOrEmpty(e.Data)) return;
                lock (seen) seen.Add($"{clock.ElapsedMilliseconds}ms {e.Data}");
                using var doc = JsonDocument.Parse(e.Data); inbox.Enqueue(doc.RootElement.Clone());
            };
            web.BeginOutputReadLine();
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string frame = Frame();
            string last = "";
            string[]? Rf()
            {
                try {
                    using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                    last = string.Join(" | ", rows.Where(r => r.StartsWith("rfg\t")));
                    return rows.FirstOrDefault(r => r.StartsWith("rfg\t", StringComparison.Ordinal))?.Split('\t');
                } catch (FileNotFoundException) { return null; }
            }
            string Fail() { lock (seen) return $"{clock.ElapsedMilliseconds}ms Last rows: {last}; web: {string.Join(" ", seen)}"; }
            async Task<string[]> Row(Func<string[], bool> ready, string? command = null)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(Fail());
                    if (command != null) await Sync(bridge, command);
                    command = null;
                    await Sync(bridge, frame);
                    if (Rf() is { } row && ready(row)) return row;
                    await Task.Delay(60, CancellationToken.None);
                }
            }
            async Task<JsonElement> Heard(Func<JsonElement, bool> want)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(Fail());
                    while (inbox.TryDequeue(out var m)) if (want(m)) return m;
                    await Sync(bridge, frame);
                    await Task.Delay(40, CancellationToken.None);
                }
            }
            static bool Ev(JsonElement m, string ev) => m.GetProperty("ev").GetString() == ev;
            static double Left(string[] r, int id) => double.Parse(r[1 + id], CultureInfo.InvariantCulture);

            // 1. Both by the river; the web player stands at fish 3 and catches it: gone in the Windows row for 300-600 s.
            await Heard(m => Ev(m, "welcome"));
            web.StandardInput.WriteLine("near 1");
            await Heard(m => Ev(m, "L"));
            await Row(r => r.Length == 19, "shared\trf\t1");
            web.StandardInput.WriteLine("at 3");
            await Task.Delay(300, ct);
            web.StandardInput.WriteLine("catch 3");
            Assert.True((await Heard(m => Ev(m, "caught"))).GetProperty("ok").GetBoolean(), Fail());
            var row = await Row(r => Left(r, 3) > 0);
            Assert.InRange(Left(row, 3), 290, 600);
            // 2. The Windows player stands where the web's fish 5 swims and catches it: the web player hears it gone.
            web.StandardInput.WriteLine("where 5");
            var where = await Heard(m => Ev(m, "where") && m.GetProperty("f").GetInt32() == 5);
            var p = where.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            frame = Frame(x: p[0] * 100, y: p[2] * 100, z: p[1] * 100 + 50);
            await Sync(bridge, frame);
            await Task.Delay(400, ct);
            await Sync(bridge, "shared\trf\tc\t5");
            var g = await Heard(m => Ev(m, "g") && m.GetProperty("f").GetInt32() == 5);
            Assert.Equal(1, g.GetProperty("b").GetInt32());
            row = await Row(r => Left(r, 5) > 0);
            Assert.InRange(Left(row, 3), 280, 600);
            // 3. A network interruption: the Windows player reconnects and reads the gone list again.
            await Sync(bridge, "away");
            await Until(() => Sync(bridge, "away", "Shared"), r => !r.Any(s => s.StartsWith("rfg\t")), ct);
            await Sync(bridge, frame);
            row = await Row(r => Left(r, 3) > 0 && Left(r, 5) > 0, "shared\trf\t1");
            Assert.Equal(0, Left(row, 4));
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
        }
        finally
        {
            if (web is { HasExited: false }) web.Kill(entireProcessTree: true);
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
