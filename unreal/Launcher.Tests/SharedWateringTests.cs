using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2650: the watered plants are the web's LifeParts `watering` part (src/lifeshare.js, room cloudflare/life.js).
public sealed partial class PlayerBridgeTests
{
    const string Palm = "furniture:f-palm-0-0.47-11.96-0-0", Zamia = "furniture:f-zzplant-0-0.37-11.4-0-0",
        Yucca = "thing:yuccapalmen:sekretären", Sill = "sill:3:1";

    [Fact]
    public void SharedWateringUsesTheWebPartProtocol()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tlx\tmilk\tx", "shared\tlx\twatering\t", "shared\tlx\twatering\tbad\u0001id",
            "shared\tlx\twatering\t" + string.Join('\t', Enumerable.Range(0, 201).Select(i => "sill:" + i)) })
            Assert.False(room.Offer(input));
        Assert.True(room.Offer($"shared\tlx\twatering\t{Zamia}\t{Yucca}"));
        string json = room.Next()!.Json;
        Assert.StartsWith("""{"t":"lx","k":"watering","d":""", json); // the room's PART_PREFIX
        using (var part = JsonDocument.Parse(json))
        {
            string d = part.RootElement.GetProperty("d").GetString()!;
            Assert.Matches("^[\\x20-\\x7e]+$", d); // cleanPartText: printable ASCII only
            Assert.Equal(new[] { Zamia, Yucca }, JsonSerializer.Deserialize<string[]>(d));
        }
        Assert.True(room.Offer("shared\tlx\twatering"));
        Assert.Null(room.Next()); // LIFE_SYNC.partEvery: the room drops a part sent too soon after the last one
        Thread.Sleep(650);
        using (var none = JsonDocument.Parse(room.Next()!.Json)) Assert.Equal("[]", none.RootElement.GetProperty("d").GetString());

        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string? Row() => room.Snapshot("me").Split('\n').FirstOrDefault(r => r.StartsWith("wat\t", StringComparison.Ordinal));
        Receive("""{"t":"w","i":"me"}""");
        Receive("""{"t":"lx","k":"watering","d":"[\"early\"]","by":"x"}"""); // before the room's parts: not yet live
        Assert.Null(Row());
        Receive("""{"t":"lx","k":"a","p":[["beds","[]"]]}""");
        Assert.Equal("wat\t1\t1\t0", Row()); // the room has no word: the game tells it its own
        Receive($$"""{"t":"lx","k":"watering","d":{{JsonSerializer.Serialize(JsonSerializer.Serialize(new[] { Palm, Sill, Palm }))}},"by":"web"}""");
        Assert.Equal($"wat\t1\t2\t1\t{Palm}\t{Sill}", Row());
        Receive("""{"t":"lx","k":"watering","d":"not json","by":"web"}""");
        Receive("""{"t":"lx","k":"milk","d":"{}","by":"web"}""");
        Assert.Equal($"wat\t1\t2\t1\t{Palm}\t{Sill}", Row());
        Receive("""{"t":"w","i":"me"}""");
        Assert.Null(Row());
        Receive($$"""{"t":"lx","k":"a","p":[["watering",{{JsonSerializer.Serialize(JsonSerializer.Serialize(new[] { Yucca }))}}]]}""");
        Assert.Equal($"wat\t2\t3\t1\t{Yucca}", Row());
    }

    // A web player (tools/unreal-engine/tests/watering-web-client.mjs: the web's own LifeParts) and the Windows launcher in
    // one private local Worker (cloudflare/dev.mjs on a loopback port): normal watering both ways, a late connection
    // and reconnection on each side.
    [Fact]
    public async Task WebAndWindowsShareTheWateredPlantsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-watering-");
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        var webs = new List<Process>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var seen = new List<string>();
            var clock = Stopwatch.StartNew();
            (Process, System.Collections.Concurrent.ConcurrentQueue<JsonElement>) Web()
            {
                var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardInput = true,
                    // Node writes and reads UTF-8 on pipes; .NET otherwise uses the console code page on Windows (CP437/850).
                    StandardOutputEncoding = new System.Text.UTF8Encoding(false), StandardInputEncoding = new System.Text.UTF8Encoding(false) };
                info.ArgumentList.Add("tools/unreal-engine/tests/watering-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString());
                var p = Process.Start(info)!;
                webs.Add(p);
                var inbox = new System.Collections.Concurrent.ConcurrentQueue<JsonElement>();
                p.OutputDataReceived += (_, e) => {
                    if (string.IsNullOrEmpty(e.Data)) return;
                    lock (seen) seen.Add($"{clock.ElapsedMilliseconds}ms {e.Data}");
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
            // The game's side: frames (or a command once) until the `wat` row satisfies `ready`.
            async Task<string[]> Wat(Func<string[], bool> ready, string? command = null)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException($"{clock.ElapsedMilliseconds}ms Last Shared rows: " + last + "; web: " + string.Join(" ", seen));
                    await Sync(bridge, command ?? Frame());
                    command = null;
                    if (Rows()?.FirstOrDefault(r => r.StartsWith("wat\t", StringComparison.Ordinal)) is { } row && ready(row.Split('\t'))) return row.Split('\t');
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

            // 1. The web player joins an empty room, waters the zamioculcas and a window-board pot (no Windows planting).
            var (web, inbox) = Web();
            await Heard(inbox, m => Ev(m, "welcome"));
            web.StandardInput.WriteLine("water " + Zamia); web.StandardInput.WriteLine("water " + Sill);
            await Heard(inbox, m => Ev(m, "sent") && Ids(m).Length == 2);
            // 2. The Windows player connects late: the room's word comes as the `wat` row.
            // (the web's first word, "[]" for its empty room, may come first: the next is a later revision)
            var row = await Wat(r => r[3] == "1" && r.Length == 6);
            Assert.Equal(new[] { Zamia, Sill }.Order(), row[4..].Order());
            string welcomes = row[1];
            // 3. The Windows player waters the palm and the secretary's yucca (non-ASCII id), keeping the window pot.
            string[] ours = [Zamia, Palm, Yucca, Sill];
            await Sync(bridge, "shared\tlx\twatering\t" + string.Join('\t', ours));
            var load = await Heard(inbox, m => Ev(m, "load") && Ids(m).Length == 4);
            Assert.Equal(ours.Order(), Ids(load).Order());
            // 4. The web player reconnects: the room's welcome has the Windows player's word.
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
            (web, inbox) = Web();
            load = await Heard(inbox, m => Ev(m, "load"));
            Assert.Equal(ours.Order(), Ids(load).Order());
            // 5. ... waters nothing new but the room keeps the list; the Windows player goes away and comes back (reconnects):
            // a new room state (welcomes) with the same word.
            await Sync(bridge, "away");
            await Until(() => Sync(bridge, "away", "Shared"), r => !r.Any(s => s.StartsWith("wat\t")), ct);
            row = await Wat(r => r[1] != welcomes && r[3] == "1");
            Assert.Equal(ours.Order(), row[4..].Order());
            // 6. After both reconnections a Windows change still reaches the web player, and the room keeps it.
            // (The web cannot tell a list with a non-ASCII id itself, src/lifeshare.js LifeParts.update; the launcher escapes.)
            string[] more = [.. ours, "thing:blomkrukan:byrån"];
            await Sync(bridge, "shared\tlx\twatering\t" + string.Join('\t', more));
            load = await Heard(inbox, m => Ev(m, "load") && Ids(m).Length == 5);
            Assert.Equal(more.Order(), Ids(load).Order());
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
