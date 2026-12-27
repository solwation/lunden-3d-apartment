using System.Globalization;
using System.Net;
using System.Net.WebSockets;
using System.Text;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3239: Santa follows the room's shared clock (src/santaconfig.js santaState on src/worldtime.js), so a player who joins a room
// on Christmas Eve evening gets the same visit as the one already there. Two launchers join one room 1.5 s apart; the room's
// welcome anchors each one's world-time packet, and both read the same civil time, in Santa's sleeping hours. With
// LUNDEN_SANTA_LATE_JOIN set to a directory the late player's packet is written there as late-join.csv (the bridge's
// world-time.csv), for tools/unreal-engine/tests/test_santa_motion.py to start a game from it (docs/verification/3239).
public sealed class SantaLateJoinTests
{
    static readonly long Eve = new DateTimeOffset(2026, 12, 24, 18, 0, 0, TimeSpan.Zero).ToUnixTimeMilliseconds();

    static async Task<(IHost, Uri)> Open(Func<WebSocket, Task> handle)
    {
        var host = new HostBuilder().ConfigureWebHost(web => web.UseKestrel(opts => opts.Listen(IPAddress.Loopback, 0))
            .Configure(app => {
                app.UseWebSockets();
                app.Run(async ctx => {
                    if (!ctx.WebSockets.IsWebSocketRequest) { ctx.Response.StatusCode = 400; return; }
                    using var socket = await ctx.WebSockets.AcceptWebSocketAsync();
                    try { await handle(socket); } catch (WebSocketException) { }
                });
            })).Build();
        await host.StartAsync();
        var http = host.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>()!.Addresses.Single();
        return (host, new UriBuilder(http) { Scheme = "ws", Path = "/players" }.Uri);
    }

    static PresenceFrame Frame(int cm) => PresenceFrame.Read($"1\nKlara\n1203101\n{cm}\n0\n0\n0\n0\n0\n0\n0")!;

    static RoomClock Parse(string packet)
    {
        var f = packet.Split('\t').Select(v => long.Parse(v, CultureInfo.InvariantCulture)).ToArray();
        Assert.Equal(6, f.Length);
        Assert.Equal(1, f[0]);
        return new RoomClock(f[1], f[2], f[3], (int)f[4], (int)f[5]);
    }

    /// <summary>src/santaconfig.js santaState: 'sitting' 15–16, 'sleeping' 16–21 on 24 December, else 'away'.</summary>
    static string SantaState(long civil)
    {
        var t = DateTimeOffset.FromUnixTimeMilliseconds(civil);
        double hour = t.Hour + t.Minute / 60.0 + t.Second / 3600.0;
        if (t.Month != 12 || t.Day != 24) return "away";
        return hour >= 15 && hour < 16 ? "sitting" : hour >= 16 && hour < 21 ? "sleeping" : "away";
    }

    [Fact]
    public async Task ALateJoinerSeesTheSameChristmasEve()
    {
        var started = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        int joins = 0;
        var (server, endpoint) = await Open(async socket => {
            int n = Interlocked.Increment(ref joins);
            // the room's running clock now (the Worker's welcome carries `tm`, v2: its revision, civil stamp, pause and spool)
            long stamp = Eve + (DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - started);
            string welcome = $$$"""{"t":"w","i":"self-{{{n}}}","ps":[],"tm":{"t":"tm","v":2,"q":4,"stamp":{{{stamp}}},"p":0,"s":0}}""";
            await socket.SendAsync(Encoding.UTF8.GetBytes(welcome).AsMemory(), WebSocketMessageType.Text, true, CancellationToken.None);
            var buffer = new byte[1024];
            while (socket.State == WebSocketState.Open) {
                var received = await socket.ReceiveAsync(buffer.AsMemory(), CancellationToken.None);
                if (received.MessageType == WebSocketMessageType.Close) break;
            }
        });
        using var host = server;
        var dir = Directory.CreateTempSubdirectory();
        try {
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
            var ct = deadline.Token;
            await using var first = new PlayerRoom(endpoint, Path.Combine(dir.FullName, "cap-first"));
            while (first.ClockPacket() == null) { first.Sync(Frame(0)); await Task.Delay(30, ct); }
            await Task.Delay(1500, ct);
            await using var late = new PlayerRoom(endpoint, Path.Combine(dir.FullName, "cap-late"));
            while (late.ClockPacket() == null) { late.Sync(Frame(10)); await Task.Delay(30, ct); }
            string packet = late.ClockPacket()!;
            RoomClock a = Parse(first.ClockPacket()!), b = Parse(packet);
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            Assert.Equal(a.Revision, b.Revision);
            Assert.True(b.ReceivedAt - a.ReceivedAt >= 1400, $"the late player joined {b.ReceivedAt - a.ReceivedAt} ms later");
            Assert.InRange(Math.Abs(a.At(now) - b.At(now)), 0, 250); // (each welcome's own send and receive time)
            Assert.Equal("sleeping", SantaState(a.At(now)));
            Assert.Equal("sleeping", SantaState(b.At(now)));
            if (Environment.GetEnvironmentVariable("LUNDEN_SANTA_LATE_JOIN") is { Length: > 0 } outDir) {
                Directory.CreateDirectory(outDir);
                string payload = packet.Replace("\t", "\\t");
                File.WriteAllText(Path.Combine(outDir, "late-join.csv"), $"Key,SourceString\n\"Packet\",\"{payload}\"\n", new UTF8Encoding(true));
            }
        } finally { await host.StopAsync(); dir.Delete(true); }
    }
}
