using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class SharedWasteTests
{
    [Fact]
    public void MirrorsOnlyFixedBinsAfterTheCompleteWebInventoryWithoutEcho()
    {
        var room = new SharedRoom();
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string[] Rows() => room.Snapshot("windows").Split('\n').Where(row => row.StartsWith("waste\t")).ToArray();
        bool Ready(string player = "windows") => room.Snapshot(player).Split('\n').Contains("waste-ready\t1");
        const string welcome = """{"t":"w","i":"windows"}""";
        Receive(welcome);
        Receive("""
            {"t":"li","k":"a","f":1,"r":[[{"id":"binPack#1","type":"binPack","amount":2,"place":{"at":"slot","store":"binsPack","slot":0},"parts":[{"type":"package","amount":1}]},0]]}
            """);
        Assert.Empty(Rows());
        Assert.False(Ready());
        Receive("""
            {"t":"li","k":"a","z":1,"r":[[{"id":"binFood#1","type":"binFood","amount":2.5,"place":{"at":"slot","store":"binsFood","slot":0},"parts":[{"type":"food","amount":2.5}]},0],[{"id":"plate#3","type":"plate","amount":1},0],[{"id":"bin#2","type":"bin","amount":4,"place":{"at":"slot","store":"other","slot":0}},0]]}
            """);
        Assert.Equal(["waste\t0\t0\t2.5", "waste\t1\t0\t2"], Rows().OrderBy(row => row.Split('\t')[1]));
        Assert.True(Ready());
        Assert.False(Ready(""));
        Assert.Null(room.Next());
        Assert.False(room.Offer("shared\tli\tbinPack#1"));

        const string tied = """
            {"t":"li","k":"d","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"machine":{"nobag":1}},0],[{"id":"trashPack#7","type":"trashPack","amount":2},1]]}
            """;
        Receive(tied);
        Receive(tied);
        Assert.Contains("waste\t1\t1\t0", Rows());
        Assert.Contains("waste\t0\t0\t2.5", Rows());
        Assert.Null(room.Next());
        Receive("""{"t":"li","k":"d","x":["plate#3","binPack#1"]}""");
        Assert.Equal(["waste\t0\t0\t2.5"], Rows());

        Receive(welcome);
        Assert.False(Ready());
        Receive("""{"t":"li","k":"a","f":1,"z":1,"r":[]}""");
        Assert.Empty(Rows());
        Assert.True(Ready());
        Assert.Null(room.Next()); // only a browser seeds an empty room
        Receive("""
            {"t":"li","k":"d","s":[[{"id":"bin#1","type":"bin","place":{"at":"slot","store":"sinkBins","slot":0}},0]]}
            """);
        Assert.Equal(["waste\t2\t0\t0"], Rows());
        Receive("""
            {"t":"li","k":"d","s":[[{"id":"bin#1","type":"bin","place":{"at":"slot","store":"other","slot":0}},0]]}
            """);
        Assert.Empty(Rows());
        Assert.Null(room.Next());
    }

    [Fact]
    public void TiedBagsFollowRoomIdsAndHoldersOnlyAfterTheLastPage()
    {
        var room = new SharedRoom();
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive("li", message.RootElement, id => id);
        }

        string[] Bags(string own = "windows") =>
            room.Snapshot(own).Split('\n').Where(row => row.StartsWith("waste-bag\t")).ToArray();
        Receive("""
            {"f":1,"k":"a","r":[
              [{"id":"rubbishBag#7","type":"rubbishBag","place":{"at":"hand"},"amount":2,"parts":[{"type":"package","amount":1}],"machine":{"sort":"package"}},"windows"],
              [{"id":"rubbishBag#8","type":"rubbishBag","place":{"at":"hand"},"amount":1,"machine":{"sort":"rest"}},"web"]]}
            """);
        Assert.Empty(Bags());
        Receive("""
            {"z":1,"k":"a","r":[
              [{"id":"rubbishBag#9","type":"rubbishBag","place":{"at":"world","pos":[2,0.12,-4],"yaw":1},"amount":3,"parts":[{"type":"food","amount":3}],"machine":{"sort":"food"}},0],
              [{"id":"rubbishBag#1\nwaste-ready\t1","type":"rubbishBag","place":{"at":"hand"},"amount":1,"machine":{"sort":"rest"}},"windows"],
              [{"id":"rubbishBag#5","type":"rubbishBag","place":{"at":"hand"},"amount":1,"machine":{"sort":"rest"}},0],
              [{"id":"rubbishBag#6","type":"rubbishBag","place":{"at":"hand"},"amount":9,"machine":{"sort":"food"}},"windows"]]}
            """);
        Assert.Empty(Bags(""));
        Assert.Equal(["waste-bag\trubbishBag#7\t1\t2\t0\t1\t0\tmine",
                      "waste-bag\trubbishBag#8\t2\t1\t0\t0\t0\tother",
                      "waste-bag\trubbishBag#9\t0\t3\t3\t0\t0\tworld\t200\t-400\t12\t-57.296"], Bags().Order());
        const string patch = """
            {"x":["rubbishBag#7"],"s":[
              [{"id":"rubbishBag#8","type":"rubbishBag","place":{"at":"slot","store":"kitchen","slot":0},"amount":1,"machine":{"sort":"rest"}},0],
              [{"id":"rubbishBag#9","type":"rubbishBag","place":{"at":"world","pos":[2,121,-4],"yaw":1},"amount":3,"machine":{"sort":"food"}},0]]}
            """;
        Receive(patch);
        Receive(patch);
        Assert.Empty(Bags());
        Assert.Null(room.Next());
    }

    [Fact]
    public void BagMovesWaitForTheMatchingReceiptAndVersion()
    {
        var room = new SharedRoom();
        void Receive(string kind, string json) => room.Receive(kind, JsonSerializer.Deserialize<JsonElement>(json), id => id);
        Receive("w", """{"i":"own"}""");
        const string version = "12345678-0000-4000-8000-0123456789ab";
        Receive("li", $$$"""
            {"k":"a","f":1,"z":1,"r":[[{"id":"rubbishBag#7","type":"rubbishBag","place":{"at":"world","pos":[2,0,4],"yaw":0},
            "amount":1,"machine":{"sort":"rest"}},0]],"bv":{"rubbishBag#7":"{{{version}}}"} }
            """);
        string command = $"shared\twm\t3\trubbishBag#7\t{version}\ttake";
        Assert.False(room.Offer(command.Replace(version, Guid.NewGuid().ToString())));
        Assert.False(room.Offer(command.Replace("take", "drop\t2")));
        Assert.True(room.Offer(command));
        Assert.False(room.Offer(command));
        using var request = JsonDocument.Parse(room.Next()!.Json);
        Assert.Equal("hand", request.RootElement.GetProperty("mb")[2].GetProperty("at").GetString());
        Receive("li", """{"mb":"rubbishBag#7","n":1,"by":"other"}""");
        Receive("li", """{"mb":"rubbishBag#7","n":2,"no":"held"}""");
        Assert.Contains("waste-reply\t3\tpending", room.Snapshot("own"));
        Receive("li", """{"mb":"rubbishBag#7","n":1,"no":"stale","x":["rubbishBag#7"]}""");
        Assert.Contains("waste-reply\t3\tstale", room.Snapshot("own"));
        Assert.False(room.Offer(command));
        room.Reset();
        Assert.DoesNotContain("waste-reply", room.Snapshot("own"));
    }

    [Fact]
    public void NewBagWaitsForAuthoritativeRowsAndRechecksTheVersionAfterReconnect()
    {
        var room = new SharedRoom();
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string Snapshot() => room.Snapshot("windows");
        const string welcome = """{"t":"w","i":"windows"}""";
        const string first = "11d0a715-81a5-43d1-80a3-b7d7a026d481";
        const string later = "55227f88-14b8-433e-947c-52e76b342844";
        void Open(string version)
        {
            Receive(welcome);
            Receive($$"""
                {"t":"li","k":"a","f":1,"r":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"machine":{"nobag":1} },0]],"bv":{"binPack#1":"{{version}}"} }
                """);
            Assert.False(room.Offer($"shared	wb	1	{version}"));
            Receive("""{"t":"li","k":"a","z":1,"r":[]}""");
        }

        Open(first);
        Assert.Contains($"waste-newbag	1	{first}", Snapshot());
        Assert.True(room.Offer($"shared	wb	1	{first}"));
        using var request = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json);
        var root = request.RootElement;
        int n = root.GetProperty("n").GetInt32();
        Assert.Equal("li", root.GetProperty("t").GetString());
        Assert.Equal("binPack#1", root.GetProperty("nb")[0].GetString());
        Assert.Equal(first, root.GetProperty("nb")[1].GetString());
        Assert.False(room.Offer($"shared	wb	1	{first}"));
        Assert.Null(room.Next());
        Assert.Contains("waste	1	1	0", Snapshot());

        Receive($$"""{"t":"li","no":"stale","n":{{n + 1}},"nb":"binPack#1","x":["binPack#1"]}""");
        Assert.Contains($"waste-newbag	1	{first}", Snapshot());
        Receive($$"""
            {"t":"li","no":"stale","n":{{n}},"nb":"binPack#1","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"amount":4},0]]}
            """);
        Assert.Contains("waste	1	0	4", Snapshot());
        Assert.False(room.Offer($"shared	wb	1	{first}"));

        Open(later);
        const string changed = "09ec246e-1fb7-4471-ad92-b1cfc57eccde";
        Receive($$"""
            {"t":"li","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"machine":{"nobag":1} },0]],"bv":{"binPack#1":"{{changed}}"} }
            """);
        Assert.Contains("waste	1	1	0", Snapshot());
        Assert.False(room.Offer($"shared	wb	1	{later}"));
        Assert.False(room.Offer($"shared	wb	1	{first}"));
        Assert.True(room.Offer($"shared	wb	1	{changed}"));
        Receive("""
            {"t":"li","k":"d","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0}},0]]}
            """);
        Assert.Contains("waste\t1\t0\t0", Snapshot());
        Assert.DoesNotContain("waste-newbag", Snapshot());
        Assert.False(room.Offer($"shared\twb\t1\t{changed}"));
    }

    [Fact]
    public void BinSortTieAndTaggedNewBagUseVersionsAndReceipts()
    {
        long now = 10_000;
        var room = new SharedRoom { Clock = () => now };
        void Receive(string kind, string json) => room.Receive(kind, JsonSerializer.Deserialize<JsonElement>(json), id => id);
        Receive("w", """{"i":"windows"}""");
        const string v1 = "11111111-1111-4111-8111-111111111111";
        const string v2 = "22222222-2222-4222-8222-222222222222";
        const string v3 = "33333333-3333-4333-8333-333333333333";
        const string vBag = "44444444-4444-4444-8444-444444444444";
        const string v4 = "55555555-5555-4555-8555-555555555555";
        Receive("li", $$$"""
            {"k":"a","f":1,"z":1,"r":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0}},0]],"bv":{"binPack#1":"{{{v1}}}"}}
            """);
        Assert.Contains($"waste-bin\t1\t{v1}", room.Snapshot("windows"));
        Assert.DoesNotContain("waste-newbag", room.Snapshot("windows"));
        // Cannot tie an empty bin or sort with a stale version.
        Assert.False(room.Offer($"shared\twt\t1\t1\t{v1}"));
        Assert.False(room.Offer($"shared\tws\t1\t1\t{v2}\t1"));

        // Sort package (kind 1) into package bin (sort 1).
        Assert.True(room.Offer($"shared\tws\t1\t1\t{v1}\t1"));
        Assert.False(room.Offer($"shared\tws\t2\t1\t{v1}\t1"));
        using (var req = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json))
        {
            Assert.Equal("binPack#1", req.RootElement.GetProperty("sb")[0].GetString());
            Assert.Equal(v1, req.RootElement.GetProperty("sb")[1].GetString());
            Assert.Equal("package", req.RootElement.GetProperty("sb")[2].GetString());
        }
        Receive("li", $$$"""
            {"sb":"binPack#1","n":1,"by":"windows","s":[[{"id":"binPack#1","type":"binPack","amount":2,"parts":[{"type":"package","amount":1}],"place":{"at":"slot","store":"binsPack","slot":0}},0]],"bv":{"binPack#1":"{{{v2}}}"}}
            """);
        Assert.Contains("waste-reply\t1\tok", room.Snapshot("windows"));
        Assert.Contains("waste\t1\t0\t2", room.Snapshot("windows"));
        Assert.Contains($"waste-bin\t1\t{v2}", room.Snapshot("windows"));

        // Tie the non-empty bin -> minted bag appears as mine and bin becomes bagless with waste-newbag.
        now += 500;
        Assert.True(room.Offer($"shared\twt\t2\t1\t{v2}"));
        using (var req = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json))
        {
            Assert.Equal("binPack#1", req.RootElement.GetProperty("tb")[0].GetString());
            Assert.Equal(v2, req.RootElement.GetProperty("tb")[1].GetString());
        }
        Receive("li", $$$"""
            {"tb":"binPack#1","n":2,"by":"windows","s":[
              [{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"machine":{"nobag":1}},0],
              [{"id":"rubbishBag#500000001","type":"rubbishBag","place":{"at":"hand"},"amount":2,"parts":[{"type":"package","amount":1}],"machine":{"sort":"package"}},"windows"]
            ],"bv":{"binPack#1":"{{{v3}}}","rubbishBag#500000001":"{{{vBag}}}"}}
            """);
        Assert.Contains("waste-reply\t2\tok", room.Snapshot("windows"));
        Assert.Contains("waste\t1\t1\t0", room.Snapshot("windows"));
        Assert.Contains($"waste-newbag\t1\t{v3}", room.Snapshot("windows"));
        Assert.DoesNotContain("waste-bin\t1\t", room.Snapshot("windows"));
        Assert.Contains("waste-bag\trubbishBag#500000001\t1\t2\t0\t1\t0\tmine", room.Snapshot("windows"));
        Assert.Contains($"waste-move\trubbishBag#500000001\t{vBag}", room.Snapshot("windows"));

        // Tagged new bag (5-field shared wb) produces waste-reply ok and restores waste-bin.
        now += 500;
        Assert.True(room.Offer($"shared\twb\t3\t1\t{v3}"));
        using (var req = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json))
        {
            Assert.Equal("binPack#1", req.RootElement.GetProperty("nb")[0].GetString());
            Assert.Equal(v3, req.RootElement.GetProperty("nb")[1].GetString());
        }
        Receive("li", $$$"""
            {"nb":"binPack#1","n":3,"by":"windows","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0}},0]],"bv":{"binPack#1":"{{{v4}}}"}}
            """);
        Assert.Contains("waste-reply\t3\tok", room.Snapshot("windows"));
        Assert.Contains("waste\t1\t0\t0", room.Snapshot("windows"));
        Assert.Contains($"waste-bin\t1\t{v4}", room.Snapshot("windows"));
        Assert.DoesNotContain("waste-newbag", room.Snapshot("windows"));
    }
}

public sealed partial class PlayerBridgeTests
{
    [Fact]
    public async Task SharedWasteBagsFollowWebTakePlaceReconnectAndRemovalOnLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs");
        start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-waste-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            using var web = new ClientWebSocket();
            web.Options.SetRequestHeader("Origin", "https://solwation.github.io");
            await web.ConnectAsync(new Uri(endpoint + "?n=Webb"), ct);
            await WaitFor(web, m => m.GetProperty("t").GetString() == "li" && m.TryGetProperty("z", out _), ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            const string bag = "waste-bag\trubbishBag#12345678\t1\t2\t0\t1\t0\t";
            async Task Expect(string? location) =>
                await Until(() => Sync(bridge, Frame(), "Shared"), rows => rows.Contains("waste-ready\t1") &&
                    (location == null ? !rows.Any(s => s.StartsWith("waste-bag\t")) : rows.Contains(bag + location)), ct);

            long lastWebUtc = 0, lastWebTick = 0, lastBridgeUtc = 0, lastBridgeTick = 0;
            async Task WaitPace(bool onBridge)
            {
                long prevUtc = onBridge ? lastBridgeUtc : lastWebUtc;
                long prevTick = onBridge ? lastBridgeTick : lastWebTick;
                if (prevTick == 0) return;
                while (DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - prevUtc < 500 ||
                       Environment.TickCount64 - prevTick < 500)
                    await Task.Delay(80, ct);
            }
            void MarkSent(bool onBridge)
            {
                if (onBridge) { lastBridgeUtc = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(); lastBridgeTick = Environment.TickCount64; }
                else { lastWebUtc = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(); lastWebTick = Environment.TickCount64; }
            }

            // Web life messages, including the carton's original volume (2) and item count (1).
            async Task Change(int n, object? place)
            {
                await WaitPace(onBridge: false); // LIFE_SYNC.every
                const string id = "rubbishBag#12345678";
                var item = new { id, type = "rubbishBag", amount = 2, parts = new[] { new { type = "package", amount = 1 } },
                    machine = new { sort = "package" }, place };
                byte[] json = place == null ? JsonSerializer.SerializeToUtf8Bytes(new { t = "li", n, x = new[] { id } }) :
                    JsonSerializer.SerializeToUtf8Bytes(new { t = "li", n, s = new[] { item } });
                await web.SendAsync(json.AsMemory(), WebSocketMessageType.Text, true, ct);
                var ack = await WaitFor(web, m => m.GetProperty("t").GetString() == "li" && m.GetProperty("n").GetInt32() == n, ct);
                MarkSent(onBridge: false);
                Assert.False(ack.TryGetProperty("no", out _));
            }

            await Expect(null);
            await Change(1, new { at = "world", pos = new[] { 2, 0.03, 4 }, yaw = 0 });
            await Expect("world\t200\t400\t3\t0");
            await Change(2, new { at = "hand" });
            await Expect("other");
            await Change(3, new { at = "world", pos = new[] { -3, 0.12, 2 }, yaw = -1 });
            const string placed = "world\t-300\t200\t12\t57.296";
            await Expect(placed);
            await Until(() => Sync(bridge, "away", "Shared"), rows => !rows.Contains("waste-ready\t1"), ct);
            await Expect(placed);
            // The game can move a room bag without resending its contents or inventing a new id.
            async Task Move(int tag, string action, string status = "ok")
            {
                const string prefix = "waste-move\trubbishBag#12345678\t";
                var rows = await Until(() => Sync(bridge, Frame(), "Shared"), r => r.Any(x => x.StartsWith(prefix)), ct);
                string version = rows.Single(x => x.StartsWith(prefix))[prefix.Length..];
                await WaitPace(onBridge: true);
                await Sync(bridge, $"shared\twm\t{tag}\trubbishBag#12345678\t{version}\t{action}");
                await Until(() => Sync(bridge, Frame(), "Shared"), r => r.Contains($"waste-reply\t{tag}\t{status}"), ct);
                MarkSent(onBridge: true);
            }
            await Move(1, "take");
            await Expect("mine");
            await Move(2, "put\t200\t400\t3\t0");
            await Expect("world\t200\t400\t3\t0");
            await Move(3, "take");
            await Move(4, "drop\t0", "bad");
            await Expect("mine");
            await Move(5, "drop\t1");
            await Expect(null);
            var gone = await WaitFor(web, m => m.GetProperty("t").GetString() == "li" && m.TryGetProperty("mb", out _) &&
                m.GetProperty("x").GetArrayLength() > 0, ct);
            Assert.Equal("rubbishBag#12345678", gone.GetProperty("x")[0].GetString());
            await Change(6, new { at = "world", pos = new[] { 2, 0.03, 4 }, yaw = 0 });
            await Expect("world\t200\t400\t3\t0");
            await Change(7, null);
            await Expect(null);

            // Seed a fixed package bin from the web, then sort -> tie -> drop -> new bag from the launcher.
            await WaitPace(onBridge: false);
            var seedBin = new { id = "binPack#1", type = "binPack", place = new { at = "slot", store = "binsPack", slot = 0 } };
            await web.SendAsync(JsonSerializer.SerializeToUtf8Bytes(new { t = "li", n = 8, s = new[] { seedBin } }).AsMemory(),
                WebSocketMessageType.Text, true, ct);
            var seedAck = await WaitFor(web, m => m.GetProperty("t").GetString() == "li" && m.GetProperty("n").GetInt32() == 8, ct);
            MarkSent(onBridge: false);
            Assert.False(seedAck.TryGetProperty("no", out _));

            async Task<string> BinVersion(string prefix)
            {
                var rows = await Until(() => Sync(bridge, Frame(), "Shared"), r => r.Any(x => x.StartsWith(prefix)), ct);
                return rows.Single(x => x.StartsWith(prefix))[prefix.Length..];
            }

            string bv1 = await BinVersion("waste-bin\t1\t");
            // Wrong waste kind refused by room (strict sorting).
            await WaitPace(onBridge: true);
            await Sync(bridge, $"shared\tws\t10\t1\t{bv1}\t0");
            await Until(() => Sync(bridge, Frame(), "Shared"), r => r.Contains("waste-reply\t10\tbad"), ct);
            MarkSent(onBridge: true);

            // Sort package into package bin (volume 2).
            await WaitPace(onBridge: true);
            await Sync(bridge, $"shared\tws\t11\t1\t{bv1}\t1");
            await Until(() => Sync(bridge, Frame(), "Shared"),
                r => r.Contains("waste-reply\t11\tok") && r.Contains("waste\t1\t0\t2"), ct);
            MarkSent(onBridge: true);
            var webSorted = await WaitFor(web, m => m.GetProperty("t").GetString() == "li" &&
                m.TryGetProperty("sb", out var sb) && sb.GetString() == "binPack#1", ct);
            Assert.Equal(2, webSorted.GetProperty("s")[0][0].GetProperty("amount").GetDouble());

            // Tie the bin from Windows -> bag appears as mine, bin becomes nobag, web gets both rows.
            string bv2 = await BinVersion("waste-bin\t1\t");
            Assert.NotEqual(bv1, bv2);
            await WaitPace(onBridge: true);
            await Sync(bridge, $"shared\twt\t12\t1\t{bv2}");
            var tiedRows = await Until(() => Sync(bridge, Frame(), "Shared"),
                r => r.Contains("waste-reply\t12\tok") && r.Contains("waste\t1\t1\t0") &&
                     r.Any(x => x.StartsWith("waste-bag\trubbishBag#") && x.EndsWith("\t1\t2\t0\t1\t0\tmine")), ct);
            MarkSent(onBridge: true);
            string bagRow = tiedRows.Single(x => x.StartsWith("waste-bag\trubbishBag#"));
            string tiedBagId = bagRow.Split('\t')[1];
            string bagVer = tiedRows.Single(x => x.StartsWith($"waste-move\t{tiedBagId}\t"))[$"waste-move\t{tiedBagId}\t".Length..];
            var webTied = await WaitFor(web, m => m.GetProperty("t").GetString() == "li" &&
                m.TryGetProperty("tb", out var tb) && tb.GetString() == "binPack#1", ct);
            Assert.Equal(2, webTied.GetProperty("s").GetArrayLength());

            // Drop the tied bag in the package drop-off container.
            await WaitPace(onBridge: true);
            await Sync(bridge, $"shared\twm\t13\t{tiedBagId}\t{bagVer}\tdrop\t1");
            await Until(() => Sync(bridge, Frame(), "Shared"),
                r => r.Contains("waste-reply\t13\tok") && !r.Any(x => x.StartsWith("waste-bag\t")), ct);
            MarkSent(onBridge: true);

            // Insert a new bag with tagged shared wb.
            string nbVer = await BinVersion("waste-newbag\t1\t");
            await WaitPace(onBridge: true);
            await Sync(bridge, $"shared\twb\t14\t1\t{nbVer}");
            await Until(() => Sync(bridge, Frame(), "Shared"),
                r => r.Contains("waste-reply\t14\tok") && r.Contains("waste\t1\t0\t0") &&
                     r.Any(x => x.StartsWith("waste-bin\t1\t")), ct);
            MarkSent(onBridge: true);
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
