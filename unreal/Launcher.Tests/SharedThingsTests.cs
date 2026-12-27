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

// #2616: shared things (src/thingsync.js) between the room and the Windows game.
public sealed partial class PlayerBridgeTests
{
    // FRotationMatrix's axes of a rotator in degrees.
    static double[][] RotatorAxes(double pitch, double yaw, double roll)
    {
        double r = Math.PI / 180, sp = Math.Sin(pitch * r), cp = Math.Cos(pitch * r), sy = Math.Sin(yaw * r), cy = Math.Cos(yaw * r),
            sr = Math.Sin(roll * r), cr = Math.Cos(roll * r);
        return [[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]];
    }

    static string UnrealPut(string id, double[] pose) =>
        $"shared\tth\t{id}\tput\t" + string.Join('\t', pose.Select(v => v.ToString("R", CultureInfo.InvariantCulture)));

    [Fact]
    public void ThingPosesMatchTheExportAxesBothWays()
    {
        using var data = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/wire/things.json")));
        foreach (var row in data.RootElement.GetProperty("cases").EnumerateArray())
        {
            double[] p = row.GetProperty("web").GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            double[] q = row.GetProperty("web").GetProperty("q").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            var ue = row.GetProperty("unreal");
            double[] pose = ThingSpace.UnrealPose(p, q);
            var location = ue.GetProperty("location").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            for (int k = 0; k < 3; k++) Assert.InRange(pose[k] - location[k], -0.01, 0.01);
            var axes = RotatorAxes(pose[3], pose[4], pose[5]);
            foreach (var (name, k) in new[] { ("x", 0), ("y", 1), ("z", 2) })
            {
                var want = ue.GetProperty("axes").GetProperty(name).EnumerateArray().Select(v => v.GetDouble()).ToArray();
                for (int c = 0; c < 3; c++) Assert.InRange(axes[k][c] - want[c], -0.002, 0.002);
            }
            // and back: the same place and the same turn (q and -q are one turn)
            Assert.Equal(p, ThingSpace.WebPlace(pose[0], pose[1], pose[2]));
            double[] back = ThingSpace.WebTurn(pose[3], pose[4], pose[5]);
            double dot = back.Zip(q, (a, b) => a * b).Sum();
            Assert.InRange(Math.Abs(dot), 0.999, 1.001);
        }
    }

    [Fact]
    public void SharedThingCommandsAndRoomStatesUseTheWebProtocol()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tth\te0\tgrab", "shared\tth\tE0\ttake", "shared\tth\te01\ttake", "shared\tth\te0\tput\t1\t2\t3",
            "shared\tth\te0\tput\t1\t2\t3\t0\tNaN\t0", "shared\tth\te0\ttake\textra" })
            Assert.False(room.Offer(input));
        Assert.True(room.Offer("shared\tth\to0\ttake"));
        using (var take = JsonDocument.Parse(room.Next()!.Json))
        {
            Assert.Equal("""{"t":"th","i":"o0","k":"take","n":1}""", take.RootElement.GetRawText());
        }
        Assert.True(room.Offer(UnrealPut("e0", [398, 1072, 48.4, 0, -18, 0])));
        Assert.Null(room.Next()); // the room's thing rate: one request per gap
        Thread.Sleep(450);
        using (var put = JsonDocument.Parse(room.Next()!.Json))
        {
            var m = put.RootElement;
            Assert.Equal(2, m.GetProperty("n").GetInt32());
            Assert.Equal(new[] { 3.98, 0.484, 10.72 }, m.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()));
            Assert.Equal(new[] { 0, 0.156, 0, 0.988 }, m.GetProperty("q").EnumerateArray().Select(v => v.GetDouble()));
        }
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Things(string own) => room.Snapshot(own).Split('\n').Where(r => r.StartsWith("th\t", StringComparison.Ordinal)).ToArray();
        Receive("""{"t":"w","i":"me","things":[["e0","world","web",[3.98,0.484,10.72],[0,0.1564,0,0.9877]],["o0","held","me"],["zz","held","x"]]}""");
        Assert.Contains("\nthings\t1", room.Snapshot("me"));
        var rows = Things("me");
        Assert.Equal(2, rows.Length);
        Assert.StartsWith("th\te0\t1\tworld\t0\t0\t398\t1072\t48.4\t0\t", rows[0]);
        double[] turn = rows[0].Split('\t')[10..].Select(v => double.Parse(v, CultureInfo.InvariantCulture)).ToArray();
        Assert.InRange(turn[0], -18.01, -17.99);
        Assert.Equal(0, turn[1]);
        Assert.Equal("th\to0\t2\theld\t1\t0", rows[1]);
        Receive("""{"t":"th","i":"e0","m":"held","at":50,"by":"web"}""");
        Receive("""{"t":"th","i":"e0","m":"home","at":40,"by":"me"}"""); // older than what we know
        Assert.Equal("th\te0\t3\theld\t0\t0", Things("me")[0]);
        Receive("""{"t":"th","i":"e0","m":"held","at":50,"by":"web","no":"held","n":3}"""); // our take refused
        Assert.Equal("th\te0\t4\theld\t0\t1", Things("me")[0]);
        Receive("""{"t":"th","i":"e0","m":"home","at":60,"by":"web"}""");
        Assert.Equal("th\te0\t5\thome\t0\t0", Things("me")[0]);
        room.Reset();
        Assert.Empty(Things(""));
    }

    [Fact]
    public void CoffeeDataIsBoundedAndOnlyTravelsWithPlacedCoffeeTools()
    {
        var room = new SharedRoom();
        string Put(string id, string data) => UnrealPut(id, new double[6]) + "\t" + PresencePacket.EncodeName(data);
        foreach (string id in new[] { "u24", "j1", "e0" }) Assert.False(room.Offer(Put(id, "{}")));
        foreach (string data in new[] { "", "å", "\n", new string('x', 201) }) Assert.False(room.Offer(Put("u0", data)));
        string content = new string('x', 197) + "%22";
        Assert.True(room.Offer(Put("u23", content)));
        using var put = JsonDocument.Parse(room.Next()!.Json);
        Assert.Equal(content, put.RootElement.GetProperty("d").GetString());
        void Receive(string mode, string data)
        {
            using var m = JsonDocument.Parse(JsonSerializer.Serialize(new { i = "u0", m = mode, by = "web",
                p = new[] { 1, 0, 1 }, q = new[] { 0, 0, 0, 1 }, d = data }));
            room.Receive("th", m.RootElement, i => i);
        }
        string[] Row() => room.Snapshot("me").Split('\n').Single(r => r.StartsWith("th\t")).Split('\t');
        Receive("world", content);
        Assert.Equal(content, PresencePacket.DecodeName(Row()[12]));
        Receive("world", "x\nth\tfake");
        Assert.Equal(12, Row().Length);
        Receive("held", content);
        Assert.Equal(6, Row().Length);
    }

    [Fact]
    public void PopcornBitesTravelOnlyWithAPlacedTub()
    {
        var room = new SharedRoom();
        string Put(string id, string data) => UnrealPut(id, new double[6]) + "\t" + PresencePacket.EncodeName(data);
        foreach (string data in new[] { "{\"b\":7}", "{\"b\":10}", "{}", "{\"b\":x}" }) Assert.False(room.Offer(Put("m0", data)));
        Assert.False(room.Offer(Put("e0", "{\"b\":4}")));
        Assert.True(room.Offer(Put("m3", "{\"b\":4}")));
        using var put = JsonDocument.Parse(room.Next()!.Json);
        Assert.Equal("{\"b\":4}", put.RootElement.GetProperty("d").GetString());
        using var m = JsonDocument.Parse("""{"i":"m1","m":"world","by":"web","p":[1,0,1],"q":[0,0,0,1],"d":"{\"b\":2}"}""");
        room.Receive("th", m.RootElement, i => i);
        string[] row = room.Snapshot("me").Split('\n').Single(r => r.StartsWith("th\t")).Split('\t');
        Assert.Equal("{%22b%22:2}", row[12]);
    }

    [Fact]
    public void ChickenStateTravelsOnlyWithTheChicken()
    {
        var room = new SharedRoom();
        string Put(string id, string data) => UnrealPut(id, new double[6]) + "\t" + PresencePacket.EncodeName(data);
        // #2341: src/chicken.js shareData; Unreal's numbers come as FString::SanitizeFloat writes them ("1.0")
        foreach (string data in new[] { "{\"c\":1.5,\"k\":0.3,\"g\":16,\"l\":2}", "{\"c\":1.5,\"k\":0.3,\"g\":5,\"l\":4}",
            "{\"c\":1.5,\"k\":0.3,\"g\":5}", "{\"c\":-1,\"k\":0,\"g\":0,\"l\":3}", "{\"k\":0,\"c\":1,\"g\":0,\"l\":3}" })
            Assert.False(room.Offer(Put("i0", data)));
        Assert.False(room.Offer(Put("m0", "{\"c\":1.0,\"k\":0.0,\"g\":0,\"l\":3}")));
        Assert.True(room.Offer(Put("i0", "{\"c\":1.0,\"k\":0.0,\"g\":15,\"l\":0}")));
        using var put = JsonDocument.Parse(room.Next()!.Json);
        Assert.Equal("{\"c\":1.0,\"k\":0.0,\"g\":15,\"l\":0}", put.RootElement.GetProperty("d").GetString());
        using var m = JsonDocument.Parse("""{"i":"i0","m":"world","by":"web","p":[1,0,1],"q":[0,0,0,1],"d":"{\"c\":0.125,\"k\":0,\"g\":5,\"l\":2}"}""");
        room.Receive("th", m.RootElement, i => i);
        string[] row = room.Snapshot("me").Split('\n').Single(r => r.StartsWith("th\t")).Split('\t');
        Assert.Equal("{%22c%22:0.125,%22k%22:0,%22g%22:5,%22l%22:2}", row[12]);
    }

    [Fact]
    public void FruitBitesTravelOnlyWithTheFruit()
    {
        var room = new SharedRoom();
        string Put(string id, string data) => UnrealPut(id, new double[6]) + "\t" + PresencePacket.EncodeName(data);
        // #2774: main.js fruitShare `q<i>`, src/fruit.js shareData: {b} bites, e eaten up, s (web only) where they were taken
        foreach (var (id, data) in new[] { ("q0", "{\"b\":5}"), ("q0", "{\"e\":1}"), ("q0", "{\"b\":2,\"e\":2}"), ("q0", "{\"b\":x}"),
            ("q16", "{\"b\":1}"), ("m0", "{\"b\":1,\"e\":1}"), ("q1", "{\"b\":2,\"s\":\"x\"}"),
            ("q1", "{\"b\":2,\"s\":[[" + string.Join(',', Enumerable.Repeat("0.001", 64)) + "]]}") })
            Assert.False(room.Offer(Put(id, data)));
        foreach (var (id, data) in new[] { ("q6", "{\"b\":2}"), ("q4", "{\"b\":3,\"e\":1}"), ("q0", "{\"b\":4}") })
        {
            var one = new SharedRoom(); // (one put each: the launcher spaces a connection's thing messages)
            Assert.True(one.Offer(Put(id, data)));
            using var put = JsonDocument.Parse(one.Next()!.Json);
            Assert.Equal(id, put.RootElement.GetProperty("i").GetString());
            Assert.Equal(data, put.RootElement.GetProperty("d").GetString());
        }
        // a web player's apple, two bites taken where they looked from
        using var m = JsonDocument.Parse("""{"i":"q2","m":"world","by":"web","p":[1,0,1],"q":[0,0,0,1],"d":"{\"b\":2,\"s\":[[0.012,0.034,-0.02],[-0.03,0.04,0.001]]}"}""");
        room.Receive("th", m.RootElement, i => i);
        string[] row = room.Snapshot("me").Split('\n').Single(r => r.StartsWith("th\tq2\t")).Split('\t');
        Assert.Equal("{%22b%22:2,%22s%22:[[0.012,0.034,-0.02],[-0.03,0.04,0.001]]}", row[12]);
    }

    [Fact]
    public void GlassDrinkTravelsOnlyWithTheLooseThings()
    {
        var room = new SharedRoom();
        string Put(string id, string data) => UnrealPut(id, new double[6]) + "\t" + PresencePacket.EncodeName(data);
        // #2341: main.js glassShare, src/thingcontents.js drinkData: opaque JSON, only on the `t<i>` things (0 … 159)
        const string wine = """{"a":{"wine":0.45},"u":1}""";
        foreach (var (id, data) in new[] { ("o0", wine), ("i0", wine), ("t160", wine), ("t3", "wine"), ("t3", "{}"), ("t3", "{\"a\":\"ö\"}") })
            Assert.False(room.Offer(Put(id, data)));
        Assert.True(room.Offer(Put("t3", wine)));
        using var put = JsonDocument.Parse(room.Next()!.Json);
        Assert.Equal("t3", put.RootElement.GetProperty("i").GetString());
        Assert.Equal(wine, put.RootElement.GetProperty("d").GetString());
        Assert.True(room.Offer(UnrealPut("t50", new double[6]))); // a bottle carries nothing
        using var m = JsonDocument.Parse("""{"i":"t14","m":"world","by":"web","p":[1,0,1],"q":[0,0,0,1],"d":"{\"a\":{\"beer\":0.3,\"whisky\":0.1}}"}""");
        room.Receive("th", m.RootElement, i => i);
        string[] row = room.Snapshot("me").Split('\n').Single(r => r.StartsWith("th\tt14\t")).Split('\t');
        Assert.Equal("{%22a%22:{%22beer%22:0.3,%22whisky%22:0.1}}", row[12]);
    }

    [Fact]
    public void FriesTravelOnlyWithTheBagAndItsServings()
    {
        var room = new SharedRoom();
        string Put(string id, string data) => UnrealPut(id, new double[6]) + "\t" + PresencePacket.EncodeName(data);
        // #2341: main.js register 'g0' ({l}: portions left) and `y<i>` ({n, c}: fries left, cooking in eighths of golden)
        foreach (var (id, data) in new[] { ("g0", "{\"l\":7}"), ("g0", "{\"n\":4,\"c\":0}"), ("y0", "{\"l\":3}"), ("y0", "{\"n\":5,\"c\":1}"),
            ("y0", "{\"c\":1,\"n\":4}"), ("y0", "{\"n\":4,\"c\":7}"), ("y24", "{\"n\":4,\"c\":1}"), ("m0", "{\"n\":4,\"c\":1}"), ("i0", "{\"l\":3}") })
            Assert.False(room.Offer(Put(id, data)));
        foreach (var (id, data) in new[] { ("g0", "{\"l\":5}"), ("y8", "{\"n\":3,\"c\":1.125}"), ("y0", "{\"n\":4,\"c\":0.0}") })
        {
            var one = new SharedRoom(); // (one put each: the launcher spaces a connection's thing messages)
            Assert.True(one.Offer(Put(id, data)));
            using var put = JsonDocument.Parse(one.Next()!.Json);
            Assert.Equal(id, put.RootElement.GetProperty("i").GetString());
            Assert.Equal(data, put.RootElement.GetProperty("d").GetString());
        }
        using var m = JsonDocument.Parse("""{"i":"y12","m":"world","by":"web","p":[1,0,1],"q":[0,0,0,1],"d":"{\"n\":2,\"c\":1.5}"}""");
        room.Receive("th", m.RootElement, i => i);
        string[] row = room.Snapshot("me").Split('\n').Single(r => r.StartsWith("th\ty12\t")).Split('\t');
        Assert.Equal("{%22n%22:2,%22c%22:1.5}", row[12]);
    }

    [Fact]
    public void FishFingersTravelWithTheirBitesAndGoHomeEaten()
    {
        var room = new SharedRoom();
        string Put(string id, string data) => UnrealPut(id, new double[6]) + "\t" + PresencePacket.EncodeName(data);
        // #2341: main.js fishShare `x<i>` ({b, c}: bites below FISH.bites, cooking in eighths of FISH.fry.seconds, at most 4)
        foreach (var (id, data) in new[] { ("x0", "{\"b\":3,\"c\":0}"), ("x0", "{\"c\":1,\"b\":0}"), ("x0", "{\"b\":0,\"c\":5}"),
            ("x40", "{\"b\":0,\"c\":1}"), ("y0", "{\"b\":0,\"c\":1}"), ("g0", "{\"b\":0,\"c\":1}"), ("x0", "{\"n\":3,\"c\":1}") })
            Assert.False(room.Offer(Put(id, data)));
        Assert.False(room.Offer("shared\tth\tx0\thome\teaten"));
        foreach (var (id, data) in new[] { ("x0", "{\"b\":1,\"c\":0.5}"), ("x39", "{\"b\":2,\"c\":3.625}"), ("x7", "{\"b\":0,\"c\":1.0}") })
        {
            var one = new SharedRoom(); // (one put each: the launcher spaces a connection's thing messages)
            Assert.True(one.Offer(Put(id, data)));
            using var put = JsonDocument.Parse(one.Next()!.Json);
            Assert.Equal(id, put.RootElement.GetProperty("i").GetString());
            Assert.Equal(data, put.RootElement.GetProperty("d").GetString());
        }
        // eaten in Windows: home with the web's `x`: 1, so the others do not count it back into their carton
        var eaten = new SharedRoom();
        Assert.True(eaten.Offer("shared\tth\tx2\thome\tused"));
        using (var home = JsonDocument.Parse(eaten.Next()!.Json))
        {
            Assert.Equal("home", home.RootElement.GetProperty("k").GetString());
            Assert.Equal(1, home.RootElement.GetProperty("x").GetInt32());
        }
        var plain = new SharedRoom();
        Assert.True(plain.Offer("shared\tth\tx2\thome"));
        using (var home = JsonDocument.Parse(plain.Next()!.Json))
            Assert.False(home.RootElement.TryGetProperty("x", out _));
        // the room's word: a web finger lying with its bites, then eaten by its holder (`x`: 1) or put back (none)
        using var lies = JsonDocument.Parse("""{"i":"x3","m":"world","by":"web","at":1,"p":[1,0,1],"q":[0,0,0,1],"d":"{\"b\":2,\"c\":1.125}"}""");
        room.Receive("th", lies.RootElement, i => i);
        string[] Row(string id) => room.Snapshot("me").Split('\n').Single(r => r.StartsWith($"th\t{id}\t", StringComparison.Ordinal)).Split('\t');
        Assert.Equal("{%22b%22:2,%22c%22:1.125}", Row("x3")[12]);
        using var gone = JsonDocument.Parse("""{"i":"x3","m":"home","by":"web","at":2,"x":1}""");
        room.Receive("th", gone.RootElement, i => i);
        Assert.Equal(["th", "x3", Row("x3")[2], "home", "0", "0", "used"], Row("x3"));
        using var back = JsonDocument.Parse("""{"i":"x4","m":"home","by":"web","at":3}""");
        room.Receive("th", back.RootElement, i => i);
        Assert.Equal(6, Row("x4").Length);
    }

    [Fact]
    public async Task WebAndWindowsTakeTheSameThingThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(40));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-things-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            async Task<ClientWebSocket> Open(string name)
            {
                var ws = new ClientWebSocket();
                ws.Options.SetRequestHeader("Origin", "https://solwation.github.io");
                await ws.ConnectAsync(new Uri(endpoint + "?n=" + name), ct);
                return ws;
            }
            async Task Send(ClientWebSocket ws, string json) =>
                await ws.SendAsync(Encoding.UTF8.GetBytes(json).AsMemory(), WebSocketMessageType.Text, true, ct);
            // The web player stands where the Windows player does (the room checks reach from the sender's place).
            var web = await Open("Webb");
            string webId = (await WaitFor(web, m => m.GetProperty("t").GetString() == "w", ct)).GetProperty("i").GetString()!;
            await Send(web, """{"p":[-4.5,1.2,7.25],"r":0}""");
            var inbox = new System.Collections.Concurrent.ConcurrentQueue<JsonElement>();
            var pump = Task.Run(async () => {
                var buffer = new byte[8192];
                using var packet = new MemoryStream();
                try {
                    while (web.State == WebSocketState.Open) {
                        var r = await web.ReceiveAsync(buffer.AsMemory(), ct);
                        if (r.MessageType == WebSocketMessageType.Close) return;
                        packet.Write(buffer, 0, r.Count);
                        if (!r.EndOfMessage) continue;
                        string text = Encoding.UTF8.GetString(packet.ToArray());
                        packet.SetLength(0);
                        if (text.StartsWith('{')) { using var doc = JsonDocument.Parse(text); inbox.Enqueue(doc.RootElement.Clone()); }
                    }
                } catch (Exception e) when (e is WebSocketException or OperationCanceledException or ObjectDisposedException) { }
            });
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            // Under WSL the local Worker's clock can step back, and the room then drops a request as too soon after the last
            // one (cloudflare/things.js, THING_SYNC.every), unanswered. So each request is repeated until its answer is seen.
            const int RepeatMs = 1500;
            string seen = "";
            var heard = new List<string>();
            string[]? Read()
            {
                try {
                    using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                    seen = string.Join(" | ", rows);
                    return rows[0].Split('\t')[1].Length > 0 ? rows : null;
                } catch (FileNotFoundException) { return null; }
            }
            string[] ThingRows(string[] rows) => rows.Where(r => r.StartsWith("th\t", StringComparison.Ordinal)).ToArray();
            // The game's side: repeat `command` (if any) until the Shared rows satisfy `ready`, with presence frames between.
            async Task<string[]> Things(Func<string[], bool> ready, string? command = null)
            {
                long next = 0;
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException("Last Shared rows: " + seen);
                    if (command != null && Environment.TickCount64 >= next) { await Sync(bridge, command); next = Environment.TickCount64 + RepeatMs; }
                    else await Sync(bridge, Frame());
                    if (Read() is { } rows && ready(ThingRows(rows))) return rows;
                    await Task.Delay(60, CancellationToken.None);
                }
            }
            // The web's side: repeat `again` (a web or a game request) until the web hears a matching `th`.
            async Task<JsonElement> Thing(string id, Func<JsonElement, bool> more, Func<Task> again)
            {
                long next = 0;
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException("The web heard: " + string.Join(" ", heard));
                    if (Environment.TickCount64 >= next) { await again(); next = Environment.TickCount64 + RepeatMs; }
                    else await Sync(bridge, Frame());
                    while (inbox.TryDequeue(out var m))
                        if (m.GetProperty("t").GetString() == "th") {
                            heard.Add(m.GetRawText());
                            if (m.GetProperty("i").GetString() == id && more(m)) return m;
                        }
                    await Task.Delay(30, CancellationToken.None);
                }
            }
            Func<Task> FromWeb(string json) => () => Send(web, json);
            Func<Task> FromGame(string command) => () => Sync(bridge, command);
            string Own(string[] rows) => rows[0].Split('\t')[1];
            string[] Row(string[] things, string id) => things.Select(r => r.Split('\t')).FirstOrDefault(r => r[1] == id) ?? [];
            string nativeId = Own(await Things(_ => true));

            // 1. The web player takes the remote: the Windows game sees it held by somebody else.
            await Thing("e0", m => m.GetProperty("m").GetString() == "held", FromWeb("""{"t":"th","i":"e0","k":"take","n":1}"""));
            await Things(t => Row(t, "e0") is [_, _, _, "held", "0", "0"]);
            // 2. ... and puts it on the floor beside the Windows player: the game gets the place in centimetres.
            await Thing("e0", m => m.GetProperty("m").GetString() == "world",
                FromWeb("""{"t":"th","i":"e0","k":"put","n":2,"p":[-4.2,0.02,7.5],"q":[0.3,0.5,-0.2,0.78]}"""));
            var lying = Row(ThingRows(await Things(t => Row(t, "e0") is [_, _, _, "world", "0", "0", ..])), "e0");
            Assert.Equal(new[] { "-420", "750", "2" }, lying[6..9]);
            // 3. The Windows player takes it from there: the web sees the Windows player holding it.
            await Thing("e0", m => m.GetProperty("m").GetString() == "held" && m.GetProperty("by").GetString() == nativeId,
                FromGame("shared\tth\te0\ttake"));
            await Things(t => Row(t, "e0") is [_, _, _, "held", "1", "0"]);
            // 4. A take of a thing the web player holds is refused, and the game hears whose it is.
            await Thing("o0", m => m.GetProperty("m").GetString() == "held", FromWeb("""{"t":"th","i":"o0","k":"take","n":3}"""));
            await Things(t => Row(t, "o0") is [_, _, _, "held", "0", "1"], "shared\tth\to0\ttake");
            // 5. The Windows player puts the remote on the table: the web gets the same place and turn.
            double[] table = [-430, 760, 75, 0, 72, 0];
            var put = await Thing("e0", m => m.GetProperty("m").GetString() == "world", FromGame(UnrealPut("e0", table)));
            Assert.Equal(nativeId, put.GetProperty("by").GetString());
            Assert.Equal(new[] { -4.3, 0.75, 7.6 }, put.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()));
            var q = put.GetProperty("q").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            Assert.Equal(ThingSpace.WebTurn(0, 72, 0), q);
            await Things(t => Row(t, "e0") is [_, _, _, "world", "1", "0", ..]);
            // #2775: cupData({ coffee: .6, milk: .1 }, true, .8, 'blue-stripes') and the jug's fill.
            const string cup = """{"a":{"milk":0.1,"coffee":0.6},"u":1,"h":1,"g":"blue-stripes"}""";
            const string jug = """{"f":0.7}""";
            await Thing("u0", m => m.GetProperty("m").GetString() == "world", FromWeb(JsonSerializer.Serialize(new {
                t = "th", i = "u0", k = "put", n = 4, p = new[] { -4.2, 0.75, 7.5 }, q = new[] { 0, 0, 0, 1 }, d = cup })));
            var coffee = await Things(t => Row(t, "u0").Length == 13);
            Assert.Equal(cup, PresencePacket.DecodeName(Row(ThingRows(coffee), "u0")[12]));
            await Thing("u0", m => m.GetProperty("m").GetString() == "held" && m.GetProperty("by").GetString() == nativeId,
                FromGame("shared\tth\tu0\ttake"));
            var jugPut = await Thing("j0", m => m.GetProperty("m").GetString() == "world",
                FromGame(UnrealPut("j0", table) + "\t" + PresencePacket.EncodeName(jug)));
            Assert.Equal(jug, jugPut.GetProperty("d").GetString());
            // #2341: the chicken with a leg broken off, put down in Windows, and the web's bird as the web writes it
            const string bird = """{"c":1.5,"k":0.3,"g":5,"l":2}""";
            var birdPut = await Thing("i0", m => m.GetProperty("m").GetString() == "world",
                FromGame(UnrealPut("i0", table) + "\t" + PresencePacket.EncodeName(bird)));
            Assert.Equal(bird, birdPut.GetProperty("d").GetString());
            const string webBird = """{"c":3,"k":1,"g":15,"l":0}""";
            await Thing("i0", m => m.GetProperty("m").GetString() == "world" && m.TryGetProperty("d", out var d) && d.GetString() == webBird,
                FromWeb(JsonSerializer.Serialize(new { t = "th", i = "i0", k = "put", n = 5, p = new[] { -4.2, 0.75, 7.5 }, q = new[] { 0, 0, 0, 1 }, d = webBird })));
            var chicken = await Things(t => Row(t, "i0").Length == 13 && Row(t, "i0")[4] == "0");
            Assert.Equal(webBird, PresencePacket.DecodeName(Row(ThingRows(chicken), "i0")[12]));
            // #2341: a wine glass half full put down in Windows, and the web's whisky glass as the web writes it
            const string glass = """{"a":{"wine":0.45},"u":1}""";
            var glassPut = await Thing("t0", m => m.GetProperty("m").GetString() == "world",
                FromGame(UnrealPut("t0", table) + "\t" + PresencePacket.EncodeName(glass)));
            Assert.Equal(glass, glassPut.GetProperty("d").GetString());
            const string webGlass = """{"a":{"whisky":0.2},"u":1}""";
            await Thing("t2", m => m.GetProperty("m").GetString() == "world" && m.TryGetProperty("d", out var d) && d.GetString() == webGlass,
                FromWeb(JsonSerializer.Serialize(new { t = "th", i = "t2", k = "put", n = 6, p = new[] { -4.2, 0.75, 7.5 }, q = new[] { 0, 0, 0, 1 }, d = webGlass })));
            var glasses = await Things(t => Row(t, "t2").Length == 13);
            Assert.Equal(webGlass, PresencePacket.DecodeName(Row(ThingRows(glasses), "t2")[12]));
            // #2341: the bag of fries with one portion poured, put down in Windows, and the web's serving as the web writes it
            const string bag = """{"l":5}""";
            var bagPut = await Thing("g0", m => m.GetProperty("m").GetString() == "world",
                FromGame(UnrealPut("g0", table) + "\t" + PresencePacket.EncodeName(bag)));
            Assert.Equal(bag, bagPut.GetProperty("d").GetString());
            const string webFries = """{"n":3,"c":1.125}""";
            await Thing("y0", m => m.GetProperty("m").GetString() == "world" && m.TryGetProperty("d", out var d) && d.GetString() == webFries,
                FromWeb(JsonSerializer.Serialize(new { t = "th", i = "y0", k = "put", n = 7, p = new[] { -4.2, 0.75, 7.5 }, q = new[] { 0, 0, 0, 1 }, d = webFries })));
            var served = await Things(t => Row(t, "y0").Length == 13);
            Assert.Equal(webFries, PresencePacket.DecodeName(Row(ThingRows(served), "y0")[12]));
            // #2341: a fish finger out of the Windows pack (x0) on the table with a bite, the web's own (x1) as the web writes it,
            // then each eaten: the room tells the other `x`: 1 (not back in the carton)
            await Thing("x0", m => m.GetProperty("m").GetString() == "held" && m.GetProperty("by").GetString() == nativeId,
                FromGame("shared\tth\tx0\ttake"));
            const string finger = """{"b":1,"c":0.5}""";
            var fingerPut = await Thing("x0", m => m.GetProperty("m").GetString() == "world",
                FromGame(UnrealPut("x0", table) + "\t" + PresencePacket.EncodeName(finger)));
            Assert.Equal(finger, fingerPut.GetProperty("d").GetString());
            const string webFinger = """{"b":2,"c":1.125}""";
            await Thing("x1", m => m.GetProperty("m").GetString() == "world" && m.TryGetProperty("d", out var d) && d.GetString() == webFinger,
                FromWeb(JsonSerializer.Serialize(new { t = "th", i = "x1", k = "put", n = 8, p = new[] { -4.2, 0.75, 7.5 }, q = new[] { 0, 0, 0, 1 }, d = webFinger })));
            var fingers = await Things(t => Row(t, "x1").Length == 13);
            Assert.Equal(webFinger, PresencePacket.DecodeName(Row(ThingRows(fingers), "x1")[12]));
            await Thing("x1", m => m.GetProperty("m").GetString() == "held", FromWeb("""{"t":"th","i":"x1","k":"take","n":9}"""));
            await Thing("x1", m => m.GetProperty("m").GetString() == "home" && m.TryGetProperty("x", out var x) && x.GetInt32() == 1,
                FromWeb("""{"t":"th","i":"x1","k":"home","n":10,"x":1}"""));
            await Things(t => Row(t, "x1") is [_, _, _, "home", "0", "0", "used"]);
            await Thing("x0", m => m.GetProperty("m").GetString() == "held", FromGame("shared\tth\tx0\ttake"));
            await Thing("x0", m => m.GetProperty("m").GetString() == "home" && m.TryGetProperty("x", out var x) && x.GetInt32() == 1,
                FromGame("shared\tth\tx0\thome\tused"));
            // #3343: the weapons (main.js #1975 groups): the web's harpoon laid on the floor, the Windows rifle (world.things' t61)
            // and a spray can taken and put on the table
            await Thing("h0", m => m.GetProperty("m").GetString() == "world",
                FromWeb("""{"t":"th","i":"h0","k":"put","n":11,"p":[-4.2,0.02,7.5],"q":[0,0,0,1]}"""));
            await Things(t => Row(t, "h0") is [_, _, _, "world", "0", "0", ..]);
            foreach (string id in new[] { "t61", "c3" })
            {
                await Thing(id, m => m.GetProperty("m").GetString() == "held" && m.GetProperty("by").GetString() == nativeId,
                    FromGame($"shared\tth\t{id}\ttake"));
                var weapon = await Thing(id, m => m.GetProperty("m").GetString() == "world", FromGame(UnrealPut(id, table)));
                Assert.Equal(new[] { -4.3, 0.75, 7.6 }, weapon.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()));
            }
            // #3352: the secretary's toy car (world.things' t18) taken by the web, put on the table; its owl (t47) taken by Windows
            await Thing("t18", m => m.GetProperty("m").GetString() == "held", FromWeb("""{"t":"th","i":"t18","k":"take","n":12}"""));
            await Things(t => Row(t, "t18") is [_, _, _, "held", "0", "0"]);
            await Thing("t18", m => m.GetProperty("m").GetString() == "world",
                FromWeb("""{"t":"th","i":"t18","k":"put","n":13,"p":[-4.2,0.76,7.5],"q":[0,0,0,1]}"""));
            await Things(t => Row(t, "t18") is [_, _, _, "world", "0", "0", ..]);
            await Thing("t47", m => m.GetProperty("m").GetString() == "held" && m.GetProperty("by").GetString() == nativeId,
                FromGame("shared\tth\tt47\ttake"));
            await Thing("t47", m => m.GetProperty("m").GetString() == "home", FromGame("shared\tth\tt47\thome"));
            // 6. Both reconnect: the room keeps where the remote lies and who holds the ball, and both see the same.
            await web.CloseOutputAsync(WebSocketCloseStatus.NormalClosure, "", ct);
            await pump;
            web.Dispose();
            await Task.Delay(200, ct);
            var again = await Open("Webb");
            var welcome = await WaitFor(again, m => m.GetProperty("t").GetString() == "w", ct);
            var list = welcome.GetProperty("things").EnumerateArray().ToArray();
            var remote = list.Single(r => r[0].GetString() == "e0");
            Assert.Equal("world", remote[1].GetString());
            Assert.Equal(new[] { -4.3, 0.75, 7.6 }, remote[3].EnumerateArray().Select(v => v.GetDouble()));
            Assert.DoesNotContain(list, r => r[0].GetString() == "o0"); // the web player left: what they held went home
            await Things(t => Row(t, "o0") is [_, _, _, "home", "0", "0"]);
            await Sync(bridge, "away");
            await Until(() => Sync(bridge, "away", "Shared"), r => !r.Any(s => s.StartsWith("th\t")), ct);
            var back = await Things(t => Row(t, "e0") is [_, _, _, "world", ..] && Row(t, "o0").Length == 0);
            Assert.Equal(jug, PresencePacket.DecodeName(Row(ThingRows(back), "j0")[12]));
            var after = Row(ThingRows(back), "e0");
            double[] pose = after[6..12].Select(v => double.Parse(v, CultureInfo.InvariantCulture)).ToArray();
            for (int k = 0; k < 6; k++) Assert.InRange(pose[k] - table[k], -0.15, 0.15);
            again.Dispose();
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
