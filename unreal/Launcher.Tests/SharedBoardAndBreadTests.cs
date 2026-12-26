using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2341: bread slices lying loose (a breadSlice whose place is `world`, the web's E on the worktop) and hot-dog buns on the
// cutting board's spots (`on` board#…) between the room's kitchen and the game's BP_LundenSandwich / BP_LundenSausages:
// `sl` rows ending `x y z yaw` (w 2) and `bn` rows with w 8 (SharedLife.OfferSlices / OfferSausages).
public sealed partial class PlayerBridgeTests
{
    const string BoardAndBreadKitchen = """
        {"t":"li","k":"a","f":1,"z":1,"r":[
        [{"id":"board#1","type":"board","place":{"at":"slot","store":"boardRack","slot":0}},0],
        [{"id":"breadBag#4","type":"breadBag","amount":7,"pkg":"open","place":{"at":"slot","store":"pantry","slot":0}},0],
        [{"id":"bunBag#1","type":"bunBag","amount":2,"pkg":"open","place":{"at":"slot","store":"pantry","slot":1}},0],
        [{"id":"breadSlice#5","type":"breadSlice","amount":0.75,"prep":"spread","parts":[{"type":"butter","amount":8}],"place":{"at":"world","pos":[2.34,0.93,4.5],"yaw":0.5}},0],
        [{"id":"hotdogBun#1","type":"hotdogBun","place":{"at":"on","parent":"board#1","slot":3}},0],
        [{"id":"hotdogBun#2","type":"hotdogBun","amount":0.5,"place":{"at":"on","parent":"board#1","slot":3}},0]]}
        """;

    [Fact]
    public void BoardAndBreadLooseSlicesAndBunsOnTheBoardBecomeRowsAndRecords()
    {
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        Hear(room, BoardAndBreadKitchen.Replace("\n", ""));
        // the buttered slice lying loose where the web put it down (Unreal cm, the web's yaw turned the other way); the bun on
        // the board's spot 3 (a second one on the same spot is not shown: the game lays one per spot)
        var rows = SliceRows(room);
        long rev = long.Parse(rows[0].Split('\t')[1], CultureInfo.InvariantCulture);
        Assert.Equal(["sl\t0\t2\t0\t0\t3\t1\t0\t0\t0\t0\t234\t450\t93\t-29"], rows[1..]);
        Assert.Equal(["bn\t8\t0\t0\t3\t0\t0\t0\t0"], BunRows(room));
        long bunRev = SausageRev(SausageRows(room));

        // nothing changed: the game's report of the loose slice (its x,y,z,yaw) sends nothing
        Assert.True(room.Offer($"shared\tsl\t{rev}\t7\t0,2,0,0,3,1,0,0,0,0,234,450,93,-29"));
        Assert.True(room.Offer($"shared\tsg\t{bunRev}\t-1\t0\t2\t1\tb,8,0,0,3,0,0,0,0"));
        clock += 500;
        Assert.Null(room.Next());

        // the game takes the loose slice and the bun off the board into the hand (one at a time: the slice first)
        Assert.True(room.Offer($"shared\tsl\t{rev}\t7\t1,0,0,0,3,1,0,0,0,0,0,0,0,0"));
        clock += 500;
        var batch = Batch(room);
        var slice = Rec(batch, "breadSlice#5");
        Assert.Equal("""{"at":"hand"}""", slice.GetProperty("place").GetRawText());
        Assert.Equal("butter", Parts(slice));
        Hear(room, $$"""{"t":"li","by":"win1","n":1,"s":[[{{slice.GetRawText()}},"win1"]],"x":[]}""");
        Assert.Contains("sl\t1\t0\t0\t0\t3\t1\t0\t0\t0\t0", SliceRows(room));
        // the slice laid loose again (the wire allows it; the game lays it with E once the hand does, #2341's list)
        rev = long.Parse(SliceRows(room)[0].Split('\t')[1], CultureInfo.InvariantCulture);
        Assert.True(room.Offer($"shared\tsl\t{rev}\t7\t0,2,0,0,3,1,0,0,0,0,250,460,93,-90"));
        clock += 500;
        batch = Batch(room);
        slice = Rec(batch, "breadSlice#5");
        Assert.Equal("""{"at":"world","pos":[2.5,0.93,4.6],"yaw":1.571}""", slice.GetProperty("place").GetRawText());
        Hear(room, $$"""{"t":"li","by":"win1","n":2,"s":[[{{slice.GetRawText()}},0]],"x":[]}""");

        Assert.True(room.Offer($"shared\tsg\t{bunRev}\t-1\t0\t2\t1\tb,1,0,0,0,0,0,0,0"));
        clock += 500;
        batch = Batch(room);
        var bun = Rec(batch, "hotdogBun#1");
        Assert.Equal("""{"at":"hand"}""", bun.GetProperty("place").GetRawText());
        Assert.DoesNotContain(batch.GetProperty("s").EnumerateArray(), e => e.GetProperty("id").GetString() == "hotdogBun#2");
        Assert.False(batch.TryGetProperty("x", out _)); // (the second bun on spot 3 was never shown: not eaten)
        Hear(room, $$"""{"t":"li","by":"win1","n":3,"s":[[{{bun.GetRawText()}},"win1"]],"x":[]}""");
        // now the second bun on spot 3 is the game's to show
        Assert.Equal(["bn\t1\t0\t0\t0\t0\t0\t0\t0", "bn\t8\t0\t2\t3\t0\t0\t0\t0"], BunRows(room));

        // the board in another player's hand: what lies on it is out of sight
        Hear(room, """{"t":"li","by":"web1","n":9,"s":[[{"id":"board#1","type":"board","place":{"at":"hand"},"home":{"at":"slot","store":"boardRack","slot":0}},"web1"]],"x":[]}""");
        Assert.Equal(["bn\t1\t0\t0\t0\t0\t0\t0\t0"], BunRows(room));

        // what the game cannot have: a loose slice without its place or outside the site, two buns on one board spot, a
        // spot past the board's nine
        rev = long.Parse(SliceRows(room)[0].Split('\t')[1], CultureInfo.InvariantCulture);
        foreach (string bad in new[] { "0,2,0,0,4,0,0,0,0,0", "0,2,0,0,4,0,0,0,0,0,900000,0,0,0", "0,2,0,0,4,0,0,0,0,0,1,2,3" })
            Assert.False(room.Offer($"shared\tsl\t{rev}\t7\t{bad}"));
        bunRev = SausageRev(SausageRows(room));
        foreach (string bad in new[] { "b,8,0,0,3,0,0,0,0\tb,8,0,0,3,0,0,0,0", "b,8,0,0,9,0,0,0,0" })
            Assert.False(room.Offer($"shared\tsg\t{bunRev}\t-1\t0\t2\t1\t{bad}"));
    }

    [Fact]
    public async Task BoardAndBreadTravelBetweenTheWebAndWindowsThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(90));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-board-bread-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player lays a buttered slice on the worktop and a bun on the board's spot 2
            await using var web = await LifeWebPlayer.Join(port, "Webb", ct);
            await web.Do(new { create = new object[] { "breadSlice", new { at = "world", pos = new[] { 2.34, 0.93, 4.5 }, yaw = 0.5 },
                new { id = "breadSlice#1", prep = "spread", parts = new object[] { new { type = "butter", amount = 8 } } } } });
            await web.Do(new { create = new object[] { "hotdogBun", new { at = "on", parent = "board#1", slot = 2 }, new { id = "hotdogBun#1" } } });
            await web.Place("hotdogBun#1", p => p.GetProperty("at").GetString() == "on", ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            async Task<string[]> Game(Func<string[], bool> ready, Func<string[], string>? command = null)
            {
                long next = 0;
                string[] rows = [];
                while (true)
                {
                    ct.ThrowIfCancellationRequested();
                    if (command != null && rows.Length > 0 && Environment.TickCount64 >= next) { await Sync(bridge, command(rows)); next = Environment.TickCount64 + 2000; }
                    rows = (await Sync(bridge, Frame(), "Shared")).Split('\n')
                        .Where(r => r.StartsWith("sl", StringComparison.Ordinal) || r.StartsWith("sg-rev\t", StringComparison.Ordinal) || r.StartsWith("bn\t", StringComparison.Ordinal)).ToArray();
                    if (rows.Length > 0 && ready(rows)) return rows;
                    await Task.Delay(80, ct);
                }
            }
            static string Rev(string[] rows, string head) => rows.First(r => r.StartsWith(head + "\t", StringComparison.Ordinal)).Split('\t')[1];

            // both reach Windows: the slice lying loose, the bun on the board's spot 2
            const string Loose = "sl\t0\t2\t0\t0\t4\t1\t0\t0\t0\t0\t234\t450\t93\t-29";
            await Game(r => r.Contains(Loose) && r.Contains("bn\t8\t0\t0\t2\t0\t0\t0\t0"));

            // Windows takes the loose slice and bites it: out of the web player's sight (somebody else holds it)
            await Game(r => r.Contains("sl\t1\t0\t0\t0\t3\t1\t0\t0\t0\t0"),
                r => string.Join('\t', ["shared", "sl", Rev(r, "sl-rev"), "12", "1,0,0,0,3,1,0,0,0,0,0,0,0,0"]));
            await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("breadSlice#1", out _), ct);

            // Windows takes the bun off the board: the web sees it leave the board
            await Game(r => r.Contains("bn\t1\t0\t0\t0\t0\t0\t0\t0"),
                r => string.Join('\t', ["shared", "sg", Rev(r, "sg-rev"), "6\t0\t4\t0", "b,1,0,0,0,0,0,0,0"]));
            await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("hotdogBun#1", out _), ct);

            // the web player lays a plain slice of its own on the worktop: Windows shows it beside what it holds
            await web.Do(new { create = new object[] { "breadSlice", new { at = "world", pos = new[] { 2.5, 0.93, 4.0 }, yaw = 0 }, new { id = "breadSlice#2" } } });
            await Game(r => r.Contains("sl\t0\t2\t0\t0\t4\t0\t0\t0\t0\t0\t250\t400\t93\t0") && r.Contains("sl\t1\t0\t0\t0\t3\t1\t0\t0\t0\t0"));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
