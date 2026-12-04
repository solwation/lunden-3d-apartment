using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class RoomNoticesTests
{
    [Fact]
    public void GraceBatchAndCapMatchTheWebNotice()
    {
        var notices = new RoomNotices();
        notices.Left("På återbesök", false, 0);
        notices.Joined("På återbesök", 44_900);
        Assert.Null(notices.Read(46_000));

        notices.Left("Bo", false, 50_000);
        Assert.Null(notices.Read(94_999));
        Assert.Null(notices.Read(95_000));
        Assert.Equal("Bo lämnade spelet", notices.Read(96_500));
        Assert.Null(notices.Read(100_000));

        foreach (string name in new[] { "Åsa", "Bo", "Cia", "", "Ed" })
            notices.Joined(name, 100_001);
        notices.Left("", true, 100_001);
        Assert.Null(notices.Read(101_500));
        Assert.Equal("Åsa, Bo, Cia och 2 till kom in i spelet", notices.Read(101_501));
        Assert.Equal("Anonym lämnade spelet", notices.Read(105_001));
        Assert.Null(notices.Read(108_501));
    }

    [Fact]
    public void ResetClearsVisibleNoticesAndPendingDepartures()
    {
        var notices = new RoomNotices();
        notices.Joined("Bo", 0);
        notices.Left("Cia", false, 10);
        Assert.Equal("Bo kom in i spelet", notices.Read(1_500));
        notices.Reset();
        Assert.Null(notices.Read(1_501));
        Assert.Null(notices.Read(45_010));
        Assert.Null(notices.Read(46_510));
    }

    [Fact]
    public async Task PlayerBridgePublishesOnlyPostWelcomePublicDisplayNames()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        var ct = deadline.Token;
        var prefix = new TcpListener(IPAddress.Loopback, 0);
        prefix.Start();
        int port = ((IPEndPoint)prefix.LocalEndpoint).Port;
        prefix.Stop();
        using var listener = new HttpListener();
        string url = $"http://127.0.0.1:{port}/";
        listener.Prefixes.Add(url);
        listener.Start();
        var root = Directory.CreateTempSubdirectory("lunden-room-notice-");
        try
        {
            await using var bridge = PlayerBridge.Open(root.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            const string game = "1\nEgen spelare\n\n1\n2\n3\n0\n0\n0\n0\n0";
            int seq = 0;
            async Task Game(string value)
            {
                string path = Path.Combine(bridge.DirectoryPath, $"game-{++seq}.csv");
                await File.WriteAllTextAsync(path, PresencePacket.Write(value), Encoding.Unicode, ct);
            }

            string? Read(string file, string key = "Packet")
            {
                try
                {
                    using var stream = File.Open(Path.Combine(bridge.DirectoryPath, file), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    return PresencePacket.Read(stream, key);
                }
                catch (FileNotFoundException) { return null; }
            }

            await Game(game);
            var connection = await listener.GetContextAsync().WaitAsync(ct);
            Assert.Equal("/players", connection.Request.Url?.AbsolutePath);
            using var socket = (await connection.AcceptWebSocketAsync(null)).WebSocket;
            async Task Send(string text) => await socket.SendAsync(Encoding.UTF8.GetBytes(text).AsMemory(),
                WebSocketMessageType.Text, true, ct);
            async Task Until(Func<bool> accept)
            {
                while (!accept())
                {
                    await Game(game);
                    await Task.Delay(100, ct);
                }
            }

            await Send("""{"t":"j","i":"before","n":"Före snapshot"}""");
            await Send("""{"t":"w","i":"local","ps":[{"i":"old","n":"Redan inne"}]}""");
            await Send("""{"t":"j","i":"local","n":"Egen spelare"}""");
            await Send("""{"t":"x","i":"local","aw":1}""");
            await Send("""{"t":"s","i":"quiet","n":"Bara position","p":[5,1,1],"r":0}""");
            await Until(() => Read("peers.csv", "Visitors") == "3");
            await Task.Delay(1_600, ct);
            Assert.Null(Read("room-notices.csv"));

            var arrival = JsonSerializer.Serialize(new
            {
                t = "j", i = "opaque-peer-id", n = @"Åsa ""Prov"" \ %22", av = "42",
                hidden = "PRIVATE_PAYLOAD_SENTINEL"
            });
            await Send(arrival);
            await Send(arrival);
            string expected = PresencePacket.EncodeName(@"Åsa ""Prov"" \ %22 kom in i spelet");
            await Until(() => Read("room-notices.csv") == expected);
            Assert.Equal(@"Åsa ""Prov"" \ %22 kom in i spelet", PresencePacket.DecodeName(Read("room-notices.csv")!));

            await Send("""{"t":"x","i":"unknown","aw":1}""");
            await Send("""{"t":"x","i":"opaque-peer-id","aw":1,"private":"PRIVATE_PAYLOAD_SENTINEL"}""");
            expected = PresencePacket.EncodeName(@"Åsa ""Prov"" \ %22 lämnade spelet");
            await Until(() => Read("room-notices.csv") == expected);
            Assert.Equal(@"Åsa ""Prov"" \ %22 lämnade spelet", PresencePacket.DecodeName(Read("room-notices.csv")!));

            await Game("away");
            while (Read("room-notices.csv") != null) await Task.Delay(100, ct);
            Assert.Null(Read("room-notices.csv"));
        }
        finally
        {
            Directory.Delete(root.FullName, recursive: true);
        }
    }
}
