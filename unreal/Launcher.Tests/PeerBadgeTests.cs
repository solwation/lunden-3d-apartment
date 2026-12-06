using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2720: the other player's name tag carries the web's public score and, only in an armed-vs-armed encounter, the
// room's life value (src/ghostbadge.js, src/ghosts.js refreshBadge).
public sealed class PeerBadgeTests
{
    static RoomPeer Peer(string json)
    {
        using var row = JsonDocument.Parse(json);
        return new RoomPeer().Update(row.RootElement);
    }

    [Fact]
    public void FormatsLikeTheWebBadge()
    {
        Assert.Equal("0 p", PeerBadge.ScoreLine(0));
        Assert.Equal("12 p", PeerBadge.ScoreLine(12));
        Assert.Equal("1 234 567 p", PeerBadge.ScoreLine(1_234_567)); // toLocaleString('sv-SE')
        Assert.Equal("❤ 10", PeerBadge.LifeLine(10, true, true));
        Assert.Equal("❤ 0", PeerBadge.LifeLine(0, true, true));
        Assert.Equal("", PeerBadge.LifeLine(null, true, true)); // an older room sends no life value
        Assert.Equal("", PeerBadge.LifeLine(10, false, true)); // the observer is unarmed
        Assert.Equal("", PeerBadge.LifeLine(10, true, false)); // the other player is unarmed
        Assert.False(PeerBadge.LocalArmed); // Windows has no weapons before G18

        // badgeScore: finite, floored, clamped; anything else counts as zero. badgeLives: a non-negative integer or none.
        Assert.Equal(12, Peer("""{"p":[0,0,0],"r":0,"score":12.7}""").Score);
        Assert.Equal(0, Peer("""{"p":[0,0,0],"r":0,"score":-4}""").Score);
        Assert.Equal(0, Peer("""{"p":[0,0,0],"r":0,"score":"9"}""").Score);
        Assert.Equal(0, Peer("""{"p":[0,0,0],"r":0}""").Score);
        Assert.Equal(PeerBadge.ScoreMax, Peer("""{"p":[0,0,0],"r":0,"score":1e12}""").Score);
        Assert.Null(Peer("""{"p":[0,0,0],"r":0,"l":2.5}""").Lives);
        Assert.Null(Peer("""{"p":[0,0,0],"r":0,"l":-1}""").Lives);
        Assert.Null(Peer("""{"p":[0,0,0],"r":0,"l":"10"}""").Lives);
        Assert.Equal(3, Peer("""{"p":[0,0,0],"r":0,"l":3}""").Lives);
    }

    [Fact]
    public void WireStatesGiveTheWebTagsForAnUnarmedAndAnArmedObserver()
    {
        // The room's own relayed states from tools/unreal-engine/wire/players.json.
        var plain = Peer("""{"t":"s","i":"A","p":[2,0,3],"r":-1,"score":0,"h":"","l":10}""");
        Assert.Equal("\t0 p", plain.Badge());
        Assert.Equal("\t0 p", plain.Badge(localArmed: true));

        var armed = Peer("""{"t":"s","i":"A","p":[1,0,1],"r":0,"score":12,"h":"nerf","c":true,"l":10}""");
        Assert.True(armed.Armed);
        Assert.Equal("\t12 p", armed.Badge()); // the Windows player is never armed
        Assert.Equal("❤ 10\t12 p", armed.Badge(localArmed: true)); // an armed web player sees the life row

        var away = armed.Update(JsonDocument.Parse("""{"t":"s","i":"A","p":[3,0,4],"r":1,"score":5,"l":10,"aw":1}""").RootElement);
        Assert.True(away.Away);
        Assert.False(away.Armed); // the room keeps an away player unarmed
        Assert.Equal("\t5 p", away.Badge(localArmed: true));

        var older = Peer("""{"t":"s","i":"A","p":[1,0,1],"r":0,"score":3,"h":"nerf"}""");
        Assert.Null(older.Lives);
        Assert.Equal("\t3 p", older.Badge(localArmed: true)); // no life field: no life row, no assumed maximum

        // A join or name-only message carries no state: the last score and life stay.
        var named = armed.Update(JsonDocument.Parse("""{"t":"j","i":"A","n":"Åsa","l":10}""").RootElement);
        Assert.Equal((12L, (int?)10, true, "Åsa"), (named.Score, named.Lives, named.Armed, named.Name));
    }

    [Fact]
    public void OwnPresenceSendsNoScoreLifeOrWeapon()
    {
        var frame = PresenceFrame.Read("1\nKlara\n120310101175u1\n-450\n725\n120\n0\n0\n0\n0\n0")!;
        using var message = JsonDocument.Parse(frame.Message);
        foreach (string key in new[] { "score", "l", "h" })
            Assert.False(message.RootElement.TryGetProperty(key, out _), key);
    }

    [Fact]
    public async Task TwoSyntheticRolesKeepTheirTagsThroughUpdatesAndReconnection()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        using var listener = new HttpListener();
        listener.Prefixes.Add($"http://127.0.0.1:{port}/");
        listener.Start();
        var root = Directory.CreateTempSubdirectory("lunden-peer-badge-");
        try
        {
            await using var bridge = PlayerBridge.Open(root.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            const string game = "1\nKlara\n\n1\n2\n3\n0\n0\n0\n0\n0";
            int seq = 0;
            async Task Game() => await File.WriteAllTextAsync(Path.Combine(bridge.DirectoryPath, $"game-{++seq}.csv"),
                PresencePacket.Write(game), Encoding.Unicode, ct);
            string Packet()
            {
                try
                {
                    using var stream = File.Open(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    return PresencePacket.Read(stream) ?? "";
                }
                catch (FileNotFoundException) { return ""; }
            }
            async Task<string[]> Tags(Func<string[], bool> accept)
            {
                while (true)
                {
                    var rows = Packet().Split('\n').Where(r => r.StartsWith("b\t", StringComparison.Ordinal)).OrderBy(r => r).ToArray();
                    if (accept(rows)) return rows;
                    await Game();
                    await Task.Delay(100, ct);
                }
            }
            async Task<WebSocket> Accept()
            {
                await Game();
                var connection = await listener.GetContextAsync().WaitAsync(ct);
                return (await connection.AcceptWebSocketAsync(null)).WebSocket;
            }

            var socket = await Accept();
            async Task Send(WebSocket ws, string text) => await ws.SendAsync(Encoding.UTF8.GetBytes(text).AsMemory(), WebSocketMessageType.Text, true, ct);
            // Åsa is armed with lives; Bo's row is an older room's welcome without score or life.
            await Send(socket, """{"t":"w","i":"self","l":10,"ps":[{"i":"asa","n":"Åsa","p":[1,0,1],"r":0,"score":12,"h":"nerf","l":10},{"i":"bo","n":"Bo","p":[2,0,1],"r":0}]}""");
            Assert.Equal(new[] { "b\tasa\t\t12 p", "b\tbo\t\t0 p" }, await Tags(r => r.Length == 2));
            await Send(socket, """{"t":"s","i":"asa","p":[1,0,1],"r":0,"score":1234,"h":"nerf","l":7}""");
            await Send(socket, """{"t":"s","i":"bo","p":[2,0,1],"r":0,"score":3,"l":4,"aw":1}""");
            // Wait for both updates: they can arrive in separate peer packets (flaky CI run 47676093178).
            Assert.Equal(new[] { "b\tasa\t\t1 234 p", "b\tbo\t\t3 p" }, await Tags(r => r.Length == 2 && r[0].EndsWith("234 p") && r[1].EndsWith("\t3 p")));
            Assert.Equal("1", Packet().Split('\n').Single(r => r.StartsWith("bo\tBo\t", StringComparison.Ordinal)).Split('\t')[9]); // away

            // The room drops the socket. The launcher clears the old tags and takes the fresh welcome's values.
            await socket.CloseOutputAsync(WebSocketCloseStatus.NormalClosure, "", ct);
            socket.Dispose();
            socket = await Accept();
            await Tags(r => r.Length == 0);
            await Send(socket, """{"t":"w","i":"self","l":10,"ps":[{"i":"asa","n":"Åsa","p":[1,0,1],"r":0,"score":20,"l":10},{"i":"bo","n":"Bo","p":[2,0,1],"r":0,"score":3}]}""");
            Assert.Equal(new[] { "b\tasa\t\t20 p", "b\tbo\t\t3 p" }, await Tags(r => r.Length == 2 && r[0].EndsWith("20 p")));
            socket.Abort();
            socket.Dispose();
        }
        finally
        {
            listener.Stop();
            try { root.Delete(recursive: true); } catch (IOException) { }
        }
    }
}
