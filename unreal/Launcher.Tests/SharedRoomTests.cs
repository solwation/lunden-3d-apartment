using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void SharedPacketsAdmitOnlySupportedCommandsAndForgetHistoryOnDisconnect()
    {
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tdr\tq1\t1", "shared\tdr\tw01\t0", "shared\tdr\tL3\t2",
            "shared\tk\tletters", "shared\tother\tignored", "shared\tfall\t1\tNaN\t4", "shared\tcrash\t0", "shared\tcrash\t1\t1", "shared\tm\t " })
            Assert.False(room.Offer(input));
        Assert.Null(room.Next());
        Assert.True(room.Offer("shared\tm\t" + PresencePacket.EncodeName("å\\n   fUcK  fuchsia")));
        var msg = room.Next()!;
        using var payload = JsonDocument.Parse(msg.Json);
        Assert.Equal("å\\n *** fuchsia", payload.RootElement.GetProperty("m").GetString());
        Assert.Equal(2, payload.RootElement.EnumerateObject().Count());
        Assert.True(room.Offer("shared\tm\tHej")); Assert.True(room.Offer("shared\tm\tHej"));
        Assert.False(room.Offer("shared\tm\tHej"));
        Assert.Contains("\tmx", room.Snapshot("self"));
        room.Local("Gäst", "Hej");
        room.Reset();
        Assert.Null(room.Next());
        Assert.DoesNotContain("Hej", room.Snapshot(""));
    }

    [Fact]
    public async Task PublicAvatarPosesMatchWebAfterRoomNormalization()
    {
        var fixture = Path.Combine(Root(), "tools/unreal-engine/wire/shared-avatar-poses.json");
        using var data = JsonDocument.Parse(File.ReadAllText(fixture));
        var rows = new List<string>();
        foreach (var row in data.RootElement.GetProperty("poses").EnumerateArray())
        {
            var feet = row.GetProperty("feet");
            var pawn = Frame(appearance: row.GetProperty("appearance").GetString()!, x: feet[0].GetDouble(),
                y: feet[1].GetDouble(), z: feet[2].GetDouble(), yaw: row.GetProperty("yaw").GetDouble(),
                pitch: row.GetProperty("pitch").GetDouble(), crouched: row.GetProperty("crouch").GetBoolean(),
                pose: row.GetProperty("pose").GetInt32(), headYaw: row.GetProperty("headYaw").GetDouble());
            rows.Add(PresenceFrame.Read(pawn)!.Message);
        }
        var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), CreateNoWindow = true,
            UseShellExecute = false, RedirectStandardInput = true, RedirectStandardError = true };
        info.ArgumentList.Add("tools/unreal-engine/tests/shared-avatar-poses.mjs");
        using var node = Process.Start(info)!;
        await node.StandardInput.WriteAsync(JsonSerializer.Serialize(rows));
        node.StandardInput.Close();
        string errors = await node.StandardError.ReadToEndAsync();
        await node.WaitForExitAsync();
        Assert.True(node.ExitCode == 0, errors);
    }

    [Fact]
    public void GreetingsCarryOnlyAPhraseIndexAndNumberTheEmbraces()
    {
        // #2672: cloudflare/players.js cleanGreet { t: 'g', to, k < PLAYERS.greetPhrases }; 14 is HUG.phrase and (#2995)
        // 15 KISS.phrase, both numbered with q for the room's replay guard
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tg\t\t1", "shared\tg\tabc\t16", "shared\tg\tabc\t-1",
            "shared\tg\tabc\tx", "shared\tg\t" + new string('a', 17) + "\t1", "shared\tg\tabc" })
            Assert.False(room.Offer(input));
        Assert.True(room.Offer("shared\tg\tabc\t3"));
        using (var sent = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("""{"t":"g","to":"abc","k":3}""", sent.RootElement.GetRawText());
        Assert.True(room.Offer("shared\tg\tabc\t14")); Assert.True(room.Offer("shared\tg\tabc\t14"));
        using (var hug = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("""{"t":"g","to":"abc","k":14,"q":1}""", hug.RootElement.GetRawText());
        using (var again = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal(2, again.RootElement.GetProperty("q").GetInt32());
        Assert.True(room.Offer("shared\tg\tabc\t15"));
        using (var kiss = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("""{"t":"g","to":"abc","k":15,"q":3}""", kiss.RootElement.GetRawText());
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive("g", message.RootElement, id => id);
        }
        Receive("""{"t":"g","i":"p1","to":"self","k":2}""");
        Receive("""{"t":"g","i":"p1","to":"self","k":14,"id":"p1:5","at":5}""");
        Receive("""{"t":"g","i":"p1","to":"self","k":99}""");
        Receive("""{"t":"g","i":"p1","k":1}""");
        Receive("""{"t":"g","i":"p1","to":"self","k":15,"id":"p1:6","at":6}""");
        var rows = room.Snapshot("self").Split('\n').Where(r => r.Contains("\tg\t")).ToArray();
        Assert.Single(rows);
        Assert.EndsWith("\tg\tp1\tself\t2", rows[0]);
        // the accepted hug's and kiss's receipts: the embracer, the embraced, id
        var hugs = room.Snapshot("self").Split('\n').Where(r => r.Contains("\thug\t")).ToArray();
        Assert.Single(hugs);
        Assert.EndsWith("\thug\tp1\tself\tp1:5", hugs[0]);
        var kisses = room.Snapshot("self").Split('\n').Where(r => r.Contains("\tkiss\t")).ToArray();
        Assert.Single(kisses);
        Assert.EndsWith("\tkiss\tp1\tself\tp1:6", kisses[0]);
    }

    [Fact]
    public void ConversationsCarryOnlyFixedLineIds()
    {
        // #2672: src/conversationwire.js cleanConversation and src/conversation.js receive
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tcv\tabc\tsing", "shared\tcv\tabc\treply", "shared\tcv\t\tjoke",
            "shared\tcv\tabc\treply-joke", "shared\tcv\tabc\treply\t" + new string('r', 81) })
            Assert.False(room.Offer(input));
        Assert.True(room.Offer("shared\tcv\tabc\tjoke"));
        Assert.True(room.Offer("shared\tcv\tabc\treply\tabc:4"));
        using (var joke = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("""{"t":"cv","v":1,"to":"abc","q":1,"k":"joke"}""", joke.RootElement.GetRawText());
        using (var reply = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("""{"t":"cv","v":1,"to":"abc","q":2,"k":"reply","r":"abc:4"}""", reply.RootElement.GetRawText());
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        Receive("""{"t":"w","i":"self","conversation":{"v":1}}""");
        Assert.Contains("\nconv\t1", room.Snapshot("self"));
        Receive("""{"t":"cv","v":1,"i":"p1","to":"self","id":"p1:3","k":"flirt","ttl":20000}""");
        Receive("""{"t":"cv","v":1,"i":"self","to":"p1","id":"self:1","k":"reply-flirt","r":"p1:3"}""");
        Receive("""{"t":"cv","v":1,"i":"p1","to":"self","id":"p1:4","k":"say anything"}""");
        Receive("""{"t":"cv","v":2,"i":"p1","to":"self","id":"p1:5","k":"joke"}""");
        Receive("""{"t":"cv","v":1,"why":"context","r":"p1:3"}""");
        var rows = room.Snapshot("self").Split('\n').Where(r => r.Contains("\tcv")).ToArray();
        Assert.Equal(3, rows.Length);
        Assert.EndsWith("\tcv\tp1\tself\tp1:3\tflirt\t20000\t", rows[0]);
        Assert.EndsWith("\tcv\tself\tp1\tself:1\treply-flirt\t0\tp1:3", rows[1]);
        Assert.EndsWith("\tcvx\tp1:3", rows[2]);
        room.Reset();
        Assert.Contains("\nconv\t0", room.Snapshot("self"));
    }

    [Fact]
    public async Task GreetingsHugsAndConversationsTravelBothWaysThroughTheLocalWorker()
    {
        // #2672: the launcher greets a web player and a web player greets the launcher's game, over the real room
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString());
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-greet-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            using var web = new ClientWebSocket();
            web.Options.SetRequestHeader("Origin", "https://solwation.github.io");
            await web.ConnectAsync(new Uri(endpoint + "?n=Webb"), ct);
            async Task Send(string json) =>
                await web.SendAsync(Encoding.UTF8.GetBytes(json).AsMemory(), WebSocketMessageType.Text, true, ct);
            Task<JsonElement> Receive(string tag) => WaitFor(web, m => m.GetProperty("t").GetString() == tag, ct);
            string webId = (await Receive("w")).GetProperty("i").GetString()!;
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            async Task<string[]> Shared(Func<string[], bool> ready)
            {
                while (true) {
                    await Sync(bridge, Frame());
                    try {
                        using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                            FileAccess.Read, FileShare.Read | FileShare.Delete);
                        string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                        if (ready(rows)) return rows;
                    } catch (FileNotFoundException) { }
                    await Task.Delay(60, ct);
                }
            }
            string ownId = (await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0))[0].Split('\t')[1];
            await Sync(bridge, $"shared\tg\t{webId}\t2");
            var greeted = await Receive("g");
            Assert.Equal(ownId, greeted.GetProperty("i").GetString());
            Assert.Equal(webId, greeted.GetProperty("to").GetString());
            Assert.Equal(2, greeted.GetProperty("k").GetInt32());
            await Send($$"""{"t":"g","to":"{{ownId}}","k":1}""");
            await Shared(rows => rows.Any(s => s.EndsWith($"\tg\t{webId}\t{ownId}\t1", StringComparison.Ordinal)));
            // a hug and a conversation need both players near each other (HUG.serverRange, CONVERSATION.serverRange): the web
            // client stands half a metre from where the room has the game's player
            async Task Wait(int ms) // (the game keeps writing its frame: a silent game turns away and cannot be hugged)
            {
                for (long end = Environment.TickCount64 + ms; Environment.TickCount64 < end;) { await Sync(bridge, Frame()); await Task.Delay(80, ct); }
            }
            var seen = await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == ownId
                && m.TryGetProperty("p", out _), ct);
            var p = seen.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            await Send(FormattableString.Invariant($$"""{"t":"s","p":[{{p[0] + .5}},{{p[1]}},{{p[2]}}],"r":0}"""));
            await Wait(2500); // (and PLAYERS.greetEvery after the game's greeting above: one greeting a while)
            await Sync(bridge, $"shared\tg\t{webId}\t14");
            var hug = await Receive("g");
            Assert.Equal(14, hug.GetProperty("k").GetInt32());
            string receipt = hug.GetProperty("id").GetString()!;
            await Shared(rows => rows.Any(s => s.EndsWith($"\thug\t{ownId}\t{webId}\t{receipt}", StringComparison.Ordinal)));
            Assert.Contains(await Shared(rows => rows.Contains("conv\t1")), row => row == "conv\t1");
            await Sync(bridge, $"shared\tcv\t{webId}\tjoke");
            var joke = await Receive("cv");
            Assert.Equal("joke", joke.GetProperty("k").GetString());
            string said = joke.GetProperty("id").GetString()!;
            await Shared(rows => rows.Any(s => s.EndsWith($"\tcv\t{ownId}\t{webId}\t{said}\tjoke\t20000\t", StringComparison.Ordinal)));
            await Send($$"""{"t":"cv","v":1,"to":"{{ownId}}","q":1,"k":"reply","r":"{{said}}"}""");
            await Shared(rows => rows.Any(s => s.EndsWith($"\tcv\t{webId}\t{ownId}\t{webId}:1\treply-joke\t0\t{said}", StringComparison.Ordinal)));
            await Wait(2700); // HUG.duration: one embrace at a time per player
            await Send($$"""{"t":"g","to":"{{ownId}}","k":14,"q":1}""");
            await Shared(rows => rows.Any(s => s.Contains($"\thug\t{webId}\t{ownId}\t{webId}:", StringComparison.Ordinal)));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }

    [Fact]
    public async Task KissesTravelBothWaysThroughTheLocalWorker()
    {
        // #2995: the game's Olof kisses a web Sarah and is kissed back over the real room (cloudflare/players.js: only a
        // complementary Sarah/Olof pair within KISS.serverRange, nobody armed; the accepted kiss echoes with its receipt)
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString());
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-kiss-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            using var web = new ClientWebSocket();
            web.Options.SetRequestHeader("Origin", "https://solwation.github.io");
            await web.ConnectAsync(new Uri(endpoint + "?n=Sarah"), ct);
            async Task Send(string json) =>
                await web.SendAsync(Encoding.UTF8.GetBytes(json).AsMemory(), WebSocketMessageType.Text, true, ct);
            string webId = (await WaitFor(web, m => m.GetProperty("t").GetString() == "w", ct)).GetProperty("i").GetString()!;
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            async Task<string[]> Shared(Func<string[], bool> ready)
            {
                while (true) {
                    await Sync(bridge, Frame("Olof"));
                    try {
                        using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                            FileAccess.Read, FileShare.Read | FileShare.Delete);
                        string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                        if (ready(rows)) return rows;
                    } catch (FileNotFoundException) { }
                    await Task.Delay(60, ct);
                }
            }
            async Task Wait(int ms)
            {
                for (long end = Environment.TickCount64 + ms; Environment.TickCount64 < end;) { await Sync(bridge, Frame("Olof")); await Task.Delay(80, ct); }
            }
            string ownId = (await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0))[0].Split('\t')[1];
            var seen = await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == ownId
                && m.TryGetProperty("p", out _), ct);
            var p = seen.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            await Send(FormattableString.Invariant($$"""{"t":"s","p":[{{p[0] + .5}},{{p[1]}},{{p[2]}}],"r":0}"""));
            await Wait(500);
            await Sync(bridge, $"shared\tg\t{webId}\t15");
            var kiss = await WaitFor(web, m => m.GetProperty("t").GetString() == "g" && m.TryGetProperty("id", out _), ct);
            Assert.Equal(15, kiss.GetProperty("k").GetInt32());
            Assert.Equal(ownId, kiss.GetProperty("i").GetString());
            string receipt = kiss.GetProperty("id").GetString()!;
            await Shared(rows => rows.Any(s => s.EndsWith($"\tkiss\t{ownId}\t{webId}\t{receipt}", StringComparison.Ordinal)));
            await Wait(2300); // KISS.duration: one embrace at a time per player
            await Send($$"""{"t":"g","to":"{{ownId}}","k":15,"q":1}""");
            await Shared(rows => rows.Any(s => s.Contains($"\tkiss\t{webId}\t{ownId}\t{webId}:", StringComparison.Ordinal)));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }

    [Fact]
    public void ReactionPacketsKeepToTheKinds()
    {
        // #2996: only REACT.kinds' indices travel (no text); a row reaches the game only for a kind it knows
        var room = new SharedRoom();
        Assert.False(room.Offer("shared\trx\t3"));
        Assert.False(room.Offer("shared\trx\t-1"));
        Assert.False(room.Offer("shared\trx\tgråt"));
        Assert.True(room.Offer("shared\trx\t2"));
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        Receive("""{"t":"rx","i":"p-sarah","k":5}""");
        Receive("""{"t":"rx","i":"p-sarah","k":"1"}""");
        Assert.DoesNotContain("\trx\t", room.Snapshot("local"));
        Receive("""{"t":"rx","i":"p-sarah","k":1}""");
        Assert.Contains("\trx\tp-sarah\t1", room.Snapshot("local"));
    }

    [Fact]
    public async Task ReactionsTravelBothWaysThroughTheLocalWorker()
    {
        // #2996: a BIO reaction from the game reaches a web player nearby and a web player's reaches the game, over the
        // real room (cloudflare/players.js: only from a sender in the BIO, to the players within PLAYERS.soundRange)
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString());
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-react-");
        // the BIO (PLAYROOM at -1500, -1500 m; the BIO is its west part): web (-1506, 0, -1502) m is Unreal (-150600, -150200, 0) cm
        string Bio() => Frame("Olof", x: -150600, y: -150200, z: 0);
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            using var web = new ClientWebSocket();
            web.Options.SetRequestHeader("Origin", "https://solwation.github.io");
            await web.ConnectAsync(new Uri(endpoint + "?n=Sarah"), ct);
            async Task Send(string json) =>
                await web.SendAsync(Encoding.UTF8.GetBytes(json).AsMemory(), WebSocketMessageType.Text, true, ct);
            string webId = (await WaitFor(web, m => m.GetProperty("t").GetString() == "w", ct)).GetProperty("i").GetString()!;
            await Send("""{"t":"s","p":[-1505,0,-1502],"r":0}""");
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            async Task<string[]> Shared(Func<string[], bool> ready)
            {
                while (true) {
                    await Sync(bridge, Bio());
                    try {
                        using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                            FileAccess.Read, FileShare.Read | FileShare.Delete);
                        string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                        if (ready(rows)) return rows;
                    } catch (FileNotFoundException) { }
                    await Task.Delay(60, ct);
                }
            }
            string ownId = (await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0))[0].Split('\t')[1];
            await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == ownId && m.TryGetProperty("p", out _), ct);
            await Sync(bridge, "shared\trx\t1");
            var laugh = await WaitFor(web, m => m.GetProperty("t").GetString() == "rx", ct);
            Assert.Equal(ownId, laugh.GetProperty("i").GetString());
            Assert.Equal(1, laugh.GetProperty("k").GetInt32());
            await Send("""{"t":"rx","k":2}""");
            await Shared(rows => rows.Any(s => s.EndsWith($"\trx\t{webId}\t2", StringComparison.Ordinal)));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }

    [Fact]
    public void ToastLinesUseIndicesAndMarkRepliesWithoutEchoing()
    {
        long now = 0;
        var room = new SharedRoom { Clock = () => now };
        foreach (string fields in new[] { "0", "0\t", "5\t0", "-1\t1", "Skål!\t0", "1\t2", "1\t0\tx" })
            Assert.False(room.Offer("shared\ttoast\t" + fields));
        Assert.True(room.Offer("shared\ttoast\t0\t0"));
        using var first = JsonDocument.Parse(room.Next()!.Json);
        Assert.False(first.RootElement.TryGetProperty("b", out _));
        now = 1999;
        Assert.False(room.Offer("shared\ttoast\t4\t1"));
        now = 2000;
        Assert.True(room.Offer("shared\ttoast\t4\t1"));
        using var reply = JsonDocument.Parse(room.Next()!.Json);
        Assert.True(reply.RootElement.GetProperty("b").GetBoolean());
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive("c", message.RootElement, id => id);
        }
        Receive("""{"i":"p","k":8}""");
        Receive("""{"i":"p","k":"1"}""");
        Receive("""{"i":"p","k":1,"b":false}""");
        Assert.DoesNotContain("\ttoast\t", room.Snapshot("me"));
        Receive("""{"i":"p","k":7}""");
        Assert.Contains("\ttoast\tp\t0\t0", room.Snapshot("me"));
        room.Reset();
        Assert.DoesNotContain("\ttoast\t", room.Snapshot("me"));
        Assert.Null(room.Next());
    }

    [Fact]
    public void BellAndMouthSoundsShareOneRateLimit()
    {
        long now = 0;
        var room = new SharedRoom { Clock = () => now };
        Assert.False(room.Offer("shared\tsnd\tklunk"));
        Assert.True(room.Offer("shared\tsnd\tsip"));
        now = 499;
        Assert.False(room.Offer("shared\tsnd\tbell"));
        now = 500;
        Assert.True(room.Offer("shared\tsnd\tbell"));
        Assert.False(room.Offer("shared\tsnd\tbite"));
        now = 1000;
        Assert.True(room.Offer("shared\tsnd\tbite"));
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        Receive("""{"t":"snd","i":"p-sarah","k":"klunk"}""");
        Receive("""{"t":"snd","i":"p-sarah","k":1}""");
        Assert.DoesNotContain("\tsnd\t", room.Snapshot("local"));
        Receive("""{"t":"snd","i":"p-sarah","k":"bell"}""");
        Assert.Contains("\tsnd\tp-sarah\tbell", room.Snapshot("local"));
        Receive("""{"t":"snd","i":"p-sarah","k":"bite"}""");
        Assert.Contains("\tsnd\tp-sarah\tbite", room.Snapshot("local"));
    }

    [Fact]
    public async Task MouthSoundsTravelBothWaysThroughTheLocalWorker()
    {
        // #3224: our sip reaches a web player nearby as { t: 'snd', i, k } and a web player's bite reaches the game as a
        // `snd` row, over the real room (cloudflare/players.js: to the players within PLAYERS.soundRange)
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString());
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-mouth-");
        // the kitchen, next to the web player: web (2, 0, 3) m is Unreal (200, 300, 0) cm
        string Here() => Frame("Olof", x: 200, y: 300, z: 0);
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            using var web = new ClientWebSocket();
            web.Options.SetRequestHeader("Origin", "https://solwation.github.io");
            await web.ConnectAsync(new Uri(endpoint + "?n=Sarah"), ct);
            async Task Send(string json) =>
                await web.SendAsync(Encoding.UTF8.GetBytes(json).AsMemory(), WebSocketMessageType.Text, true, ct);
            string webId = (await WaitFor(web, m => m.GetProperty("t").GetString() == "w", ct)).GetProperty("i").GetString()!;
            await Send("""{"t":"s","p":[3,0,3],"r":0}""");
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            async Task<string[]> Shared(Func<string[], bool> ready)
            {
                while (true) {
                    await Sync(bridge, Here());
                    try {
                        using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                            FileAccess.Read, FileShare.Read | FileShare.Delete);
                        string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                        if (ready(rows)) return rows;
                    } catch (FileNotFoundException) { }
                    await Task.Delay(60, ct);
                }
            }
            string ownId = (await Shared(rows => rows[0].Split('\t') is { Length: > 1 } h && h[1].Length > 0))[0].Split('\t')[1];
            await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == ownId && m.TryGetProperty("p", out _), ct);
            await Sync(bridge, "shared\tsnd\tsip");
            var sip = await WaitFor(web, m => m.GetProperty("t").GetString() == "snd", ct);
            Assert.Equal(ownId, sip.GetProperty("i").GetString());
            Assert.Equal("sip", sip.GetProperty("k").GetString());
            await Send("""{"t":"snd","k":"bite"}""");
            await Shared(rows => rows.Any(s => s.EndsWith($"\tsnd\t{webId}\tbite", StringComparison.Ordinal)));

            // #3238: the two players are one metre apart. A reply is marked so the game need not answer it.
            await Sync(bridge, "shared\ttoast\t2\t0");
            var toast = await WaitFor(web, m => m.GetProperty("t").GetString() == "c", ct);
            Assert.Equal(ownId, toast.GetProperty("i").GetString());
            Assert.Equal(2, toast.GetProperty("k").GetInt32());
            Assert.False(toast.TryGetProperty("b", out _));
            await Send("""{"t":"c","k":4,"b":true}""");
            await Shared(rows => rows.Any(s => s.EndsWith($"\ttoast\t{webId}\t4\t1", StringComparison.Ordinal)));

            // #3045: the same connection can now ring a bicycle bell in either direction.
            await Task.Delay(550, ct);
            await Sync(bridge, "shared\tsnd\tbell");
            var bell = await WaitFor(web, m => m.GetProperty("t").GetString() == "snd", ct);
            Assert.Equal(ownId, bell.GetProperty("i").GetString());
            Assert.Equal("bell", bell.GetProperty("k").GetString());
            await Send("""{"t":"snd","k":"bell"}""");
            await Shared(rows => rows.Any(s => s.EndsWith($"\tsnd\t{webId}\tbell", StringComparison.Ordinal)));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }

    [Fact]
    public void AnotherPlayersDoorAndThingGiveTheirFigureOneReach()
    {
        var room = new SharedRoom();
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            var data = message.RootElement;
            room.Receive(data.GetProperty("t").GetString()!, data, id => id);
        }
        Receive("""{"t":"w","i":"me"}""");
        Receive("""{"t":"dr","i":"w3","o":1,"at":1,"by":"me"}""");
        Assert.Null(room.Reaching("me")); // our own swing reaches for nobody
        Receive("""{"t":"dr","i":"w4","o":1,"at":2,"by":"anna"}""");
        Assert.EndsWith("\tdoor\tw4\t0\t0\t0", room.Reaching("anna"));
        string first = room.Reaching("anna")!;
        Receive("""{"t":"dr","i":"w4","o":1,"at":3,"by":"anna"}""");
        Assert.Equal(first, room.Reaching("anna")); // no change, no new reach
        Receive("""{"t":"th","i":"m0","m":"held","at":4,"by":"anna"}""");
        Assert.EndsWith("\tthing\tm0\t0\t0\t0", room.Reaching("anna")); // taken from its home
        Receive("""{"t":"th","i":"m0","m":"world","at":5,"by":"anna","p":[1,0.5,2],"q":[0,0,0,1]}""");
        Assert.EndsWith("\tat\t\t100\t200\t50", room.Reaching("anna"));
        Receive("""{"t":"th","i":"m0","m":"held","at":6,"by":"bo"}""");
        Assert.EndsWith("\tat\t\t100\t200\t50", room.Reaching("bo")); // where it lay
        room.Reset();
        Assert.Null(room.Reaching("anna"));
    }

    [Fact]
    public void TypingSnapshotDropsFlagsOnMessageLeaveAndDisconnect()
    {
        var room = new SharedRoom();
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            var data = message.RootElement;
            room.Receive(data.GetProperty("t").GetString()!, data, id => id);
        }
        Receive("""{"t":"k","i":"Gäst","on":true}""");
        Assert.Contains("\ntyping\tGäst", room.Snapshot("local"));
        Assert.True(room.Typing("Gäst")); // #2348: the per-player "ty" row
        Receive("""{"t":"m","i":"Gäst","m":"Hej","n":"Gäst"}""");
        Assert.DoesNotContain("\ntyping\t", room.Snapshot("local"));
        Receive("""{"t":"k","i":"Gäst","on":true}""");
        Receive("""{"t":"x","i":"Gäst"}""");
        Assert.False(room.Typing("Gäst"));
        Assert.DoesNotContain("\ntyping\t", room.Snapshot("local"));
        Receive("""{"t":"k","i":"Gäst","on":true}""");
        room.Reset();
        Assert.DoesNotContain("\ntyping\t", room.Snapshot(""));
    }

    [Fact]
    public async Task SharedChatDoorsAndFallUseTheSameLocalWorkerConnection()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString());
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-shared-");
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
            Task<JsonElement> Receive(ClientWebSocket ws, string tag) => WaitFor(ws, m => m.GetProperty("t").GetString() == tag, ct);
            using var web = await Open("Webb");
            var welcome = await Receive(web, "w");
            int lives = welcome.GetProperty("c").GetProperty("lives").GetInt32();
            string webId = welcome.GetProperty("i").GetString()!;
            await Send(web, """{"t":"dr","i":"w1","o":1}""");
            await Receive(web, "dr");
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            async Task<string[]> Shared(Func<string[], bool> ready)
            {
                while (true) {
                    await Sync(bridge, Frame());
                    try {
                        using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                            FileAccess.Read, FileShare.Read | FileShare.Delete);
                        string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                        if (ready(rows)) return rows;
                    } catch (FileNotFoundException) { }
                    await Task.Delay(60, ct);
                }
            }
            string[] initial = await Shared(rows => rows[0].EndsWith("\tw1", StringComparison.Ordinal));
            Assert.Equal(lives.ToString(), initial[0].Split('\t')[2]);
            await Sync(bridge, "shared\tk\t1");
            Assert.True((await Receive(web, "k")).GetProperty("on").GetBoolean());
            await Sync(bridge, "shared\tm\tHej FUCK");
            Assert.Equal("Hej ***", (await Receive(web, "m")).GetProperty("m").GetString());
            await Send(web, """{"t":"m","m":"Hallå från webben"}""");
            await Shared(rows => rows.Any(s => s.Contains($"\tm\t{webId}\tWebb\tHallå från webben")));
            await Sync(bridge, "shared\tdr\tw1\t0");
            var shut = await Receive(web, "dr");
            Assert.Equal("w1", shut.GetProperty("i").GetString());
            Assert.Equal(0, shut.GetProperty("o").GetInt32());
            await Sync(bridge, "shared\tdr\tq0\t1");
            await Receive(web, "dr");
            using var later = await Open("Sen");
            var doors = (await Receive(later, "w")).GetProperty("doors");
            Assert.Contains(doors.EnumerateArray(), row => row[0].GetString() == "q0" && row[1].GetInt32() == 1);
            await Sync(bridge, "shared\tfall\t1\t4\t4");
            await Shared(rows => rows[0].Split('\t')[2] == (lives / 2).ToString() && rows.Any(s => s.EndsWith($"\tfall\t1\t{lives / 2}\t0")));
            await Sync(bridge, "shared\tfall\t2\t7\t7");
            await Shared(rows => rows[0].Split('\t')[2] == lives.ToString() && rows.Any(s => s.EndsWith("\tfall\t2\t0\t1")));
            // #3486: ridden into a wall: one life
            await Sync(bridge, "shared\tcrash\t3");
            await Shared(rows => rows[0].Split('\t')[2] == (lives - 1).ToString() && rows.Any(s => s.EndsWith($"\tfall\t3\t{lives - 1}\t0")));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
