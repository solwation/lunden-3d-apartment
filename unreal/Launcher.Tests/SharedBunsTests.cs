using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2341: the hot-dog buns (ITEMS.hotdogBun instances, a sausage in one is its `parts` entry) between the room's kitchen and the
// game's BP_LundenSausages: `bn` rows on the sausages' rev and `b,…` entries in the game's `shared sg` report
// (SharedLife.OfferSausages).
public sealed partial class PlayerBridgeTests
{
    static string[] BunRows(SharedRoom room, string own = "win1") =>
        room.Snapshot(own).Split('\n').Where(r => r.StartsWith("bn\t", StringComparison.Ordinal)).ToArray();

    const string BunKitchen = """
        {"t":"li","k":"a","f":1,"z":1,"r":[
        [{"id":"bunBag#1","type":"bunBag","amount":2,"pkg":"open","place":{"at":"slot","store":"pantry","slot":1}},0],
        [{"id":"plate#1","type":"plate","place":{"at":"slot","store":"plates","slot":0}},0],
        [{"id":"sausage#1","type":"sausage","place":{"at":"slot","store":"grillGrate","slot":2},"machine":{"cook":13,"cooked":true}},0],
        [{"id":"hotdogBun#1","type":"hotdogBun","prep":"assembled","parts":[{"type":"sausage","amount":1,"machine":{"cook":14,"cooked":true}}],"place":{"at":"on","parent":"plate#1","slot":0}},0],
        [{"id":"hotdogBun#2","type":"hotdogBun","amount":0.75,"place":{"at":"world","pos":[2,0.93,4],"yaw":0}},0],
        [{"id":"hotdogBun#3","type":"hotdogBun","place":{"at":"hand"}},"web1"]]}
        """;

    [Fact]
    public void BunsBecomeRowsAndTheGamesReportBecomesRecords()
    {
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        Hear(room, BunKitchen.Replace("\n", ""));
        // the hot dog on the plate at home in the cupboard, the bitten bun lying on the floor; the one another player holds is
        // not the game's to show. The room has no sausage pack: the game keeps its own.
        var rows = SausageRows(room);
        Assert.Matches(@"^sg-rev\t[0-9]+\t-1\t0\t2\t1$", rows[0]);
        long rev = SausageRev(rows);
        Assert.Equal(["bn\t4\t140\t0\t0\t0\t0\t0\t0", "bn\t7\t0\t1\t0\t200\t400\t93\t0"], BunRows(room));

        // the game puts the grilled sausage into the bun on the floor and takes a new bun out of the bag into the hand
        Assert.True(room.Offer($"shared\tsg\t{rev}\t-1\t0\t1\t1\tb,4,140,0,0,0,0,0,0\tb,7,130,1,0,200,400,93,0\tb,1,0,0,0,0,0,0,0"));
        clock += 500;
        var batch = Batch(room);
        Assert.Equal("[\"sausage#1\"]", batch.GetProperty("x").GetRawText()); // (on the web the sausage is the bun's part now)
        var dog = Rec(batch, "hotdogBun#2");
        // (the part's own flat machine with the game's cooking, as cooking.js addTopping; lifesync.js cleanPart since #3325)
        Assert.Equal("""[{"type":"sausage","amount":1,"machine":{"cook":13,"cooked":true}}]""", dog.GetProperty("parts").GetRawText());
        Assert.Equal("assembled", dog.GetProperty("prep").GetString());
        Assert.Equal(0.75, dog.GetProperty("amount").GetDouble());
        Assert.Equal("""{"at":"world","pos":[2,0.93,4],"yaw":0}""", dog.GetProperty("place").GetRawText());
        var made = batch.GetProperty("s").EnumerateArray().Single(e => e.GetProperty("type").GetString() == "hotdogBun"
            && e.GetProperty("id").GetString() is not ("hotdogBun#1" or "hotdogBun#2"));
        string fresh = made.GetProperty("id").GetString()!;
        Assert.Matches("^hotdogBun#[0-9]{9,12}$", fresh);
        Assert.Equal("""{"at":"hand"}""", made.GetProperty("place").GetRawText());
        Assert.False(made.TryGetProperty("parts", out _));
        Assert.False(made.TryGetProperty("amount", out _));
        Assert.Equal(1, Rec(batch, "bunBag#1").GetProperty("amount").GetDouble());
        Assert.DoesNotContain(batch.GetProperty("s").EnumerateArray(), e => e.GetProperty("id").GetString() == "hotdogBun#1"); // (unchanged)
        // what we sent counts as the room's, the sausage in the bun with its cooking: the game is not told to rebuild
        rows = SausageRows(room);
        Assert.Equal(rev, SausageRev(rows));
        Assert.Equal(["bn\t4\t140\t0\t0\t0\t0\t0\t0", "bn\t7\t130\t1\t0\t200\t400\t93\t0", "bn\t1\t0\t0\t0\t0\t0\t0\t0"], BunRows(room));
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":1,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray()
            .Select(e => $"[{e.GetRawText()},{(e.GetProperty("place").GetProperty("at").GetString() == "hand" ? "\"win1\"" : "0")}]")) + "],\"x\":[\"sausage#1\"]}");
        Assert.Equal(rev, SausageRev(SausageRows(room))); // (the room's word is what we sent)

        // the game eats the hot dog on the plate up and takes another bite of the one on the floor
        Assert.True(room.Offer($"shared\tsg\t{rev}\t-1\t0\t1\t1\tb,7,130,2,0,200,400,93,0\tb,1,0,0,0,0,0,0,0"));
        clock += 500;
        batch = Batch(room);
        Assert.Equal("[\"hotdogBun#1\"]", batch.GetProperty("x").GetRawText());
        Assert.Equal(0.5, Rec(batch, "hotdogBun#2").GetProperty("amount").GetDouble());
        Assert.Equal("""[{"type":"sausage","amount":1,"machine":{"cook":13,"cooked":true}}]""", Rec(batch, "hotdogBun#2").GetProperty("parts").GetRawText()); // (kept)
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":2,\"s\":[[" + Rec(batch, "hotdogBun#2").GetRawText() + ",0]],\"x\":[\"hotdogBun#1\"]}");
        Assert.Contains("bn\t7\t130\t2\t0\t200\t400\t93\t0", BunRows(room));
        // a sausage part without cooking (an older record) is grilled
        Hear(room, """{"t":"li","by":"web1","n":3,"s":[[{"id":"hotdogBun#2","type":"hotdogBun","amount":0.5,"prep":"assembled","parts":[{"type":"sausage","amount":1}],"place":{"at":"world","pos":[2,0.93,4],"yaw":0}},0]],"x":[]}""");
        Assert.Contains("bn\t7\t120\t2\t0\t200\t400\t93\t0", BunRows(room));
        rev = SausageRev(SausageRows(room));

        // the web player puts its bun in its hand down on the plate: a new rev, the rows say so
        Hear(room, """{"t":"li","by":"web1","n":9,"s":[[{"id":"hotdogBun#3","type":"hotdogBun","place":{"at":"on","parent":"plate#1","slot":0}},0]],"x":[]}""");
        rows = SausageRows(room);
        long rev2 = SausageRev(rows);
        Assert.True(rev2 > rev);
        Assert.Contains("bn\t4\t0\t0\t0\t0\t0\t0\t0", BunRows(room));

        // what the game cannot have: two buns in the hand, a bun on a grate, a fourth plate, four bites taken, a bun before a
        // sausage, a place far outside the site, five buns
        foreach (string bad in new[] { "b,1,0,0,0,0,0,0,0\tb,1,0,0,0,0,0,0,0", "b,2,0,0,0,0,0,0,0", "b,4,0,0,3,0,0,0,0", "b,1,0,4,0,0,0,0,0",
                     "b,1,0,0,0,0,0,0,0\t1,0,0,0,0,0,0,0,0,0", "b,7,0,0,0,900000,0,0,0", "b,1,0,0,0", "b,1,481,0,0,0,0,0,0",
                     string.Join('\t', Enumerable.Repeat("b,7,0,0,0,0,0,0,0", 5)) })
            Assert.False(room.Offer($"shared\tsg\t{rev2}\t-1\t0\t1\t1\t{bad}"));
    }

    [Fact]
    public void BunConstantsMatchTheWeb()
    {
        string config = File.ReadAllText(Path.Combine(Root(), "src/config.js"));
        Assert.Contains("hotdogBun: { name: 'korvbrödet', noun: 'korvbröd', tags: ['food', 'base', 'bun'], unit: 'count', amount: 1, size: 's', model: 'hotdogBun', bites: " + SharedLife.BunBites + " },", config);
        string cooking = File.ReadAllText(Path.Combine(Root(), "src/cooking.js"));
        Assert.Contains("if (top.type === 'friedEgg' || top.type === 'sausage') part.machine = { cook: top.machine.cook, cooked: true };", cooking);
        Assert.Contains("I.set(bread, { parts: [...bread.parts, part], prep: 'assembled' });", cooking);
    }

    [Fact]
    public async Task BunsAndHotDogsTravelBetweenTheWebAndWindowsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-buns-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player's grilled sausage on the courtyard's grate and an empty bun on the plate at home in the cupboard
            await using var web = await LifeWebPlayer.Join(port, "Webb", ct);
            await web.Do(new { create = new object[] { "sausage", new { at = "slot", store = "grillGrate", slot = 1 },
                new { id = "sausage#1", machine = new { cook = 13, cooked = true } } } });
            await web.Do(new { create = new object[] { "hotdogBun", new { at = "on", parent = "plate#1", slot = 0 }, new { id = "hotdogBun#1" } } });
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
                    rows = (await Sync(bridge, Frame(), "Shared")).Split('\n').Where(r => r.StartsWith("sg", StringComparison.Ordinal) || r.StartsWith("bn\t", StringComparison.Ordinal)).ToArray();
                    if (rows.Length > 0 && ready(rows)) return rows;
                    await Task.Delay(80, ct);
                }
            }
            static string Rev(string[] rows) => rows.First(r => r.StartsWith("sg-rev\t", StringComparison.Ordinal)).Split('\t')[1];
            string Report(string[] rows, params string[] things) => string.Join('\t', ["shared", "sg", Rev(rows), "6\t0\t4\t0", .. things]);

            // the web's sausage and bun reach Windows
            await Game(r => r.Contains("sg\t2\t130\t0\t1\t1\t0\t0\t0\t0\t0") && r.Contains("bn\t4\t0\t0\t0\t0\t0\t0\t0"));

            // Windows puts the grilled sausage into the bun: on the web the sausage is the bun's part, as cooking.js addTopping
            await Game(r => r.Contains("bn\t4\t130\t0\t0\t0\t0\t0\t0") && !r.Any(x => x.StartsWith("sg\t", StringComparison.Ordinal)),
                r => Report(r, "b,4,130,0,0,0,0,0,0"));
            var dog = (await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("sausage#1", out _)
                && items.TryGetProperty("hotdogBun#1", out var b) && b.TryGetProperty("parts", out _), ct)).GetProperty("items").GetProperty("hotdogBun#1");
            Assert.Equal("sausage", dog.GetProperty("parts")[0].GetProperty("type").GetString());
            Assert.Equal(13, dog.GetProperty("parts")[0].GetProperty("machine").GetProperty("cook").GetDouble()); // (the game's cooking, #3325)
            Assert.True(dog.GetProperty("parts")[0].GetProperty("machine").GetProperty("cooked").GetBoolean());
            Assert.Equal("assembled", dog.GetProperty("prep").GetString());

            // the web player takes a bite and lays the hot dog on the floor; its own hot dog (a sausage it put in a bun) lies there too
            await web.Do(new { set = new object[] { "hotdogBun#1", new { amount = 0.75 } } });
            await web.Do(new { move = new object[] { "hotdogBun#1", new { at = "world", pos = new[] { 2.0, 0.93, 4.0 }, yaw = 0 } } });
            await web.Do(new { create = new object[] { "hotdogBun", new { at = "world", pos = new[] { 2.5, 0.93, 4.0 }, yaw = 0 },
                new { id = "hotdogBun#2", prep = "assembled", parts = new object[] { new { type = "sausage", amount = 1 } } } } });
            await Game(r => r.Contains("bn\t7\t130\t1\t0\t200\t400\t93\t0") && r.Contains("bn\t7\t120\t0\t0\t250\t400\t93\t0"));

            // Windows eats the first hot dog up: gone on the web too
            await Game(r => r.Count(x => x.StartsWith("bn\t", StringComparison.Ordinal)) == 1, r => Report(r, "b,7,120,0,0,250,400,93,0"));
            var done = await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("hotdogBun#1", out _), ct);
            Assert.True(done.GetProperty("items").TryGetProperty("hotdogBun#2", out _));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
