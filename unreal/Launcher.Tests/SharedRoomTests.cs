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
            "shared\tk\tletters", "shared\tother\tignored", "shared\tfall\t1\tNaN\t4", "shared\tm\t " })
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
    public void GreetingsCarryOnlyAPhraseIndexAndSkipTheEmbraces()
    {
        // #2672: cloudflare/players.js cleanGreet { t: 'g', to, k < PLAYERS.greetPhrases }; 14/15 are HUG/KISS.phrase
        var room = new SharedRoom();
        foreach (string input in new[] { "shared\tg\t\t1", "shared\tg\tabc\t16", "shared\tg\tabc\t-1", "shared\tg\tabc\t14",
            "shared\tg\tabc\t15", "shared\tg\tabc\tx", "shared\tg\t" + new string('a', 17) + "\t1", "shared\tg\tabc" })
            Assert.False(room.Offer(input));
        Assert.True(room.Offer("shared\tg\tabc\t3"));
        using (var sent = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("""{"t":"g","to":"abc","k":3}""", sent.RootElement.GetRawText());
        void Receive(string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive("g", message.RootElement, id => id);
        }
        Receive("""{"t":"g","i":"p1","to":"self","k":2}""");
        Receive("""{"t":"g","i":"p1","to":"self","k":14,"id":"p1:5","at":5}""");
        Receive("""{"t":"g","i":"p1","to":"self","k":99}""");
        Receive("""{"t":"g","i":"p1","k":1}""");
        var rows = room.Snapshot("self").Split('\n').Where(r => r.Contains("\tg\t")).ToArray();
        Assert.Single(rows);
        Assert.EndsWith("\tg\tp1\tself\t2", rows[0]);
    }

    [Fact]
    public async Task GreetingsTravelBothWaysThroughTheLocalWorker()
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
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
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
        Receive("""{"t":"m","i":"Gäst","m":"Hej","n":"Gäst"}""");
        Assert.DoesNotContain("\ntyping\t", room.Snapshot("local"));
        Receive("""{"t":"k","i":"Gäst","on":true}""");
        Receive("""{"t":"x","i":"Gäst"}""");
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
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
