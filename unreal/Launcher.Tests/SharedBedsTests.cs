using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2652: the rumpled beds are the web's LifeParts `beds` part (src/bedcare.js x.beds, src/lifeshare.js, room cloudflare/life.js).
public sealed partial class PlayerBridgeTests
{
    const string Double = "f-bed-1-4.35-2.55-0-0:bed:0", Upper = "f-bunk-1-0.7-1.52-0-0:bed:1",
        Daybed = "f-daybed-1-0.66-11.078700000000001-0-0:bed:0";

    [Fact]
    public void SharedBedsUseTheWebPartProtocol()
    {
        var room = new SharedRoom();
        Assert.False(room.Offer("shared\tlx\tbeds\tbad\u0001id"));
        Assert.True(room.Offer($"shared\tlx\tbeds\t{Double}\t{Upper}"));
        string json = room.Next()!.Json;
        Assert.StartsWith("""{"t":"lx","k":"beds","d":""", json);
        using (var part = JsonDocument.Parse(json))
            Assert.Equal(new[] { Double, Upper }, JsonSerializer.Deserialize<string[]>(part.RootElement.GetProperty("d").GetString()!));

        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string? Row(string tag) => room.Snapshot("me").Split('\n').FirstOrDefault(r => r.StartsWith(tag + "\t", StringComparison.Ordinal));
        Receive("""{"t":"w","i":"me"}""");
        Receive($$"""{"t":"lx","k":"a","p":[["beds",{{JsonSerializer.Serialize(JsonSerializer.Serialize(new[] { Daybed }))}}]]}""");
        Assert.Equal($"bed\t1\t1\t1\t{Daybed}", Row("bed"));
        Assert.Equal("wat\t1\t1\t0", Row("wat")); // the watering part keeps its own row and word
        Receive("""{"t":"lx","k":"beds","d":"[]","by":"web"}""");
        Assert.Equal("bed\t1\t2\t1", Row("bed"));
        Assert.Equal("wat\t1\t1\t0", Row("wat"));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Null(Row("bed"));
        Receive("""{"t":"lx","k":"a","p":[]}""");
        Assert.Equal("bed\t2\t3\t0", Row("bed")); // a room without a word: the game tells it its own
    }

    // A web player (watering-web-client.mjs with the `beds` part: the web's own LifeParts) and the Windows launcher in one
    // private local Worker (cloudflare/dev.mjs on a loopback port, never production): a late connection both ways.
    [Fact]
    public async Task WebAndWindowsShareTheBedsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-beds-");
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        var webs = new List<Process>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var seen = new List<string>();
            (Process, System.Collections.Concurrent.ConcurrentQueue<JsonElement>) Web()
            {
                var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardInput = true };
                info.ArgumentList.Add("tools/unreal-engine/tests/watering-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString());
                info.ArgumentList.Add("beds");
                var p = Process.Start(info)!;
                webs.Add(p);
                var inbox = new System.Collections.Concurrent.ConcurrentQueue<JsonElement>();
                p.OutputDataReceived += (_, e) => {
                    if (string.IsNullOrEmpty(e.Data)) return;
                    lock (seen) seen.Add(e.Data);
                    using var doc = JsonDocument.Parse(e.Data); inbox.Enqueue(doc.RootElement.Clone());
                };
                p.BeginOutputReadLine();
                return (p, inbox);
            }
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string last = "";
            string[]? Rows()
            {
                try {
                    using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                    last = string.Join(" | ", rows);
                    return rows;
                } catch (FileNotFoundException) { return null; }
            }
            async Task<string[]> Bed(Func<string[], bool> ready)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException("Last Shared rows: " + last + "; web: " + string.Join(" ", seen));
                    await Sync(bridge, Frame());
                    if (Rows()?.FirstOrDefault(r => r.StartsWith("bed\t", StringComparison.Ordinal)) is { } row && ready(row.Split('\t'))) return row.Split('\t');
                    await Task.Delay(60, CancellationToken.None);
                }
            }
            async Task<JsonElement> Heard(System.Collections.Concurrent.ConcurrentQueue<JsonElement> inbox, Func<JsonElement, bool> want)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException("Web heard: " + string.Join(" ", seen) + "; rows: " + last);
                    while (inbox.TryDequeue(out var m)) if (want(m)) return m;
                    await Sync(bridge, Frame());
                    await Task.Delay(40, CancellationToken.None);
                }
            }
            static bool Ev(JsonElement m, string ev) => m.GetProperty("ev").GetString() == ev;
            static string[] Ids(JsonElement m) => m.GetProperty("ids").EnumerateArray().Select(v => v.GetString()!).ToArray();

            // 1. The web player lies down in the daybed (rumples it) in an empty room.
            var (web, inbox) = Web();
            await Heard(inbox, m => Ev(m, "welcome"));
            web.StandardInput.WriteLine("add " + Daybed);
            await Heard(inbox, m => Ev(m, "sent") && Ids(m).Length == 1);
            // 2. The Windows player connects late: the room's word comes as the `bed` row.
            var row = await Bed(r => r[3] == "1" && r.Length == 5);
            Assert.Equal(Daybed, row[4]);
            // 3. The Windows player makes the daybed and rumples the double bed and the upper berth.
            await Sync(bridge, $"shared\tlx\tbeds\t{Double}\t{Upper}");
            var load = await Heard(inbox, m => Ev(m, "load") && Ids(m).Length == 2);
            Assert.Equal(new[] { Double, Upper }.Order(), Ids(load).Order());
            // 4. The web player reconnects: the welcome has the Windows player's word; then makes the double bed.
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
            (web, inbox) = Web();
            load = await Heard(inbox, m => Ev(m, "load"));
            Assert.Equal(new[] { Double, Upper }.Order(), Ids(load).Order());
            web.StandardInput.WriteLine("remove " + Double);
            row = await Bed(r => r.Length == 5 && r[4] == Upper);
            Assert.Equal("1", row[3]);
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
        }
        finally
        {
            foreach (var p in webs) if (!p.HasExited) p.Kill(entireProcessTree: true);
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
