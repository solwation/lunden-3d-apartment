using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2341: the grill sausages (ITEMS.sausage: cooking as machine.cook, bites as amount) and the sausage pack's and the bun
// bag's counts between the room's kitchen and the game's BP_LundenSausages: `sg-rev` / `sg` rows and the game's `shared sg`
// report (SharedLife.OfferSausages).
public sealed partial class PlayerBridgeTests
{
    static string[] SausageRows(SharedRoom room, string own = "win1") =>
        room.Snapshot(own).Split('\n').Where(r => r.StartsWith("sg", StringComparison.Ordinal)).ToArray();

    static long SausageRev(string[] rows) => long.Parse(rows[0].Split('\t')[1], CultureInfo.InvariantCulture);

    const string SausageKitchen = """
        {"t":"li","k":"a","f":1,"z":1,"r":[
        [{"id":"sausagePack#1","type":"sausagePack","amount":4,"pkg":"open","place":{"at":"slot","store":"fridge","slot":11}},0],
        [{"id":"bunBag#1","type":"bunBag","place":{"at":"slot","store":"pantry","slot":1}},0],
        [{"id":"plate#1","type":"plate","place":{"at":"slot","store":"plates","slot":0}},0],
        [{"id":"sausage#1","type":"sausage","place":{"at":"slot","store":"grillGrate","slot":2},"machine":{"cook":13.04,"cooked":true}},0],
        [{"id":"sausage#2","type":"sausage","amount":0.666667,"place":{"at":"on","parent":"plate#1","slot":0},"machine":{"cook":12,"cooked":true,"heat":40}},0],
        [{"id":"sausage#3","type":"sausage","place":{"at":"hand"}},"web1"],
        [{"id":"sausage#4","type":"sausage","place":{"at":"world","pos":[2,0.93,4],"yaw":0}},0],
        [{"id":"sausage#5","type":"sausage","place":{"at":"slot","store":"fryingPan","slot":0},"machine":{"cook":5}},0]]}
        """;

    [Fact]
    public void SausagesBecomeRowsAndTheGamesReportBecomesRecords()
    {
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        Assert.Empty(SausageRows(room)); // (no kitchen yet)
        Assert.False(room.Offer("shared\tsg\t1\t6\t0\t4\t0"));
        Hear(room, SausageKitchen.Replace("\n", ""));
        // on the courtyard's grate (spot 2, grilled), on the plate at home in the cupboard (a bite taken), lying on the floor and
        // in the frying pan; the one another player holds is not the game's to show. The pack has four left and is open.
        var rows = SausageRows(room);
        Assert.Matches(@"^sg-rev\t[0-9]+\t4\t1\t4\t0$", rows[0]);
        long rev = SausageRev(rows);
        Assert.Equal(["sg\t2\t130\t0\t1\t2\t0\t0\t0\t0\t0", "sg\t4\t120\t1\t0\t0\t0\t0\t0\t0\t0", "sg\t7\t0\t0\t0\t0\t0\t200\t400\t93\t0",
            "sg\t3\t50\t0\t0\t0\t0\t0\t0\t0\t0"], rows[1..]);
        Assert.Equal(rows, SausageRows(room)); // (unchanged: the same rev)

        // the game grills the first on, bites the one on the plate again, eats the one on the floor up and takes a new one out
        // of the pack into the hand
        Assert.True(room.Offer($"shared\tsg\t{rev}\t3\t1\t4\t0\t2,150,0,1,2,0,0,0,0,0\t4,120,2,0,0,0,0,0,0,0\t3,50,0,0,0,0,0,0,0,0\t1,0,0,0,0,0,0,0,0,0"));
        clock += 500;
        var batch = Batch(room);
        Assert.Equal("[\"sausage#4\"]", batch.GetProperty("x").GetRawText());
        var grilled = Rec(batch, "sausage#1");
        Assert.Equal(15, grilled.GetProperty("machine").GetProperty("cook").GetDouble());
        Assert.True(grilled.GetProperty("machine").GetProperty("cooked").GetBoolean());
        var bitten = Rec(batch, "sausage#2");
        Assert.Equal(0.333333, bitten.GetProperty("amount").GetDouble());
        Assert.Equal(40, bitten.GetProperty("machine").GetProperty("heat").GetDouble()); // (the microwave's heat stays the room's)
        Assert.Equal("""{"at":"on","parent":"plate#1","slot":0}""", bitten.GetProperty("place").GetRawText());
        var made = batch.GetProperty("s").EnumerateArray().Single(e => e.GetProperty("id").GetString()!.StartsWith("sausage#", StringComparison.Ordinal)
            && e.GetProperty("id").GetString() is not ("sausage#1" or "sausage#2" or "sausage#5"));
        string fresh = made.GetProperty("id").GetString()!;
        Assert.Matches("^sausage#[0-9]{9,12}$", fresh);
        Assert.Equal("""{"at":"hand"}""", made.GetProperty("place").GetRawText());
        Assert.False(made.TryGetProperty("amount", out _));
        Assert.False(made.TryGetProperty("machine", out _)); // (raw: nothing cooked yet)
        var pack = Rec(batch, "sausagePack#1");
        Assert.Equal(3, pack.GetProperty("amount").GetDouble());
        Assert.Equal("open", pack.GetProperty("pkg").GetString());
        Assert.DoesNotContain(batch.GetProperty("s").EnumerateArray(), e => e.GetProperty("id").GetString() == "sausage#5"); // (unchanged)
        // what we sent counts as the room's: the game is not told to rebuild what it already shows
        Assert.Equal(rev, SausageRev(SausageRows(room)));
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":1,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray()
            .Select(e => $"[{e.GetRawText()},{(e.GetProperty("place").GetProperty("at").GetString() == "hand" ? "\"win1\"" : "0")}]")) + "],\"x\":[\"sausage#4\"]}");
        Assert.Equal(rev, SausageRev(SausageRows(room)));

        // the new one is laid on the floor, turned a quarter; the bun bag is opened and a bun taken out
        Assert.True(room.Offer($"shared\tsg\t{rev}\t3\t1\t3\t1\t2,150,0,1,2,0,0,0,0,0\t4,120,2,0,0,0,0,0,0,0\t3,50,0,0,0,0,0,0,0,0\t7,0,0,0,0,0,250,410,93,90"));
        clock += 500;
        batch = Batch(room);
        var lying = Rec(batch, fresh);
        Assert.Equal("""{"at":"world","pos":[2.5,0.93,4.1],"yaw":-1.571}""", lying.GetProperty("place").GetRawText());
        var buns = Rec(batch, "bunBag#1");
        Assert.Equal(3, buns.GetProperty("amount").GetDouble());
        Assert.Equal("open", buns.GetProperty("pkg").GetString());
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":2,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray().Select(e => $"[{e.GetRawText()},0]")) + "],\"x\":[]}");
        Assert.Contains("sg\t7\t0\t0\t0\t0\t0\t250\t410\t93\t90", SausageRows(room));

        // the game closes the pack again (src/life.js close): the record leaves pkg out ('closed', ITEMS' default)
        string lying4 = "2,150,0,1,2,0,0,0,0,0\t4,120,2,0,0,0,0,0,0,0\t3,50,0,0,0,0,0,0,0,0\t7,0,0,0,0,0,250,410,93,90";
        Assert.True(room.Offer($"shared\tsg\t{rev}\t3\t0\t3\t1\t{lying4}"));
        clock += 500;
        batch = Batch(room);
        var shut = Rec(batch, "sausagePack#1");
        Assert.False(shut.TryGetProperty("pkg", out _));
        Assert.Equal(3, shut.GetProperty("amount").GetDouble());
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":3,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray().Select(e => $"[{e.GetRawText()},0]")) + "],\"x\":[]}");
        Assert.Matches(@"^sg-rev\t[0-9]+\t3\t0\t3\t1$", SausageRows(room)[0]);
        // and opens it once more: open again
        Assert.True(room.Offer($"shared\tsg\t{rev}\t3\t1\t3\t1\t{lying4}"));
        clock += 500;
        batch = Batch(room);
        Assert.Equal("open", Rec(batch, "sausagePack#1").GetProperty("pkg").GetString());
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":4,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray().Select(e => $"[{e.GetRawText()},0]")) + "],\"x\":[]}");

        // the web player moves the one in the pan onto the patio kettle's grate: a new rev, the rows say so
        Hear(room, """{"t":"li","by":"web1","n":9,"s":[[{"id":"sausage#5","type":"sausage","place":{"at":"slot","store":"kettleGrate","slot":0},"machine":{"cook":5}},0]],"x":[]}""");
        rows = SausageRows(room);
        long rev2 = SausageRev(rows);
        Assert.True(rev2 > rev);
        Assert.Contains("sg\t2\t50\t0\t2\t0\t0\t0\t0\t0\t0", rows);
        Assert.DoesNotContain("sg\t3\t50\t0\t0\t0\t0\t0\t0\t0\t0", rows);

        // what the game cannot have: two in the hand, a fifth grate spot, a third grill, two on one spot, three bites taken, no
        // place, a fourth plate, a place far outside the site, a count past 100, an open flag of 2
        foreach (string bad in new[] { "1,0,0,0,0,0,0,0,0,0\t1,0,0,0,0,0,0,0,0,0", "2,0,0,1,4,0,0,0,0,0", "2,0,0,3,0,0,0,0,0,0",
                     "2,0,0,1,1,0,0,0,0,0\t2,10,0,1,1,0,0,0,0,0", "1,0,3,0,0,0,0,0,0,0", "0,0,0,0,0,0,0,0,0,0", "4,0,0,0,0,3,0,0,0,0",
                     "7,0,0,0,0,0,900000,0,0,0", "1,481,0,0,0,0,0,0,0,0" })
            Assert.False(room.Offer($"shared\tsg\t{rev2}\t3\t1\t3\t1\t{bad}"));
        Assert.False(room.Offer($"shared\tsg\t{rev2}\t300\t1\t3\t1"));
        Assert.False(room.Offer($"shared\tsg\t{rev2}\t3\t2\t3\t1"));

        // the game eats everything up: each gone as `x`; the empty pack says so
        Assert.True(room.Offer($"shared\tsg\t{rev2}\t0\t1\t3\t1"));
        clock += 500;
        batch = Batch(room);
        Assert.Equal(new[] { "sausage#1", "sausage#2", "sausage#5", fresh }.Order(StringComparer.Ordinal), batch.GetProperty("x").EnumerateArray().Select(v => v.GetString()!).Order(StringComparer.Ordinal).ToArray());
        Assert.Equal("empty", Rec(batch, "sausagePack#1").GetProperty("pkg").GetString());
        Assert.Equal(0, Rec(batch, "sausagePack#1").GetProperty("amount").GetDouble());
        // a new connection forgets the kitchen until its welcome
        Hear(room, """{"t":"w","i":"win2"}""");
        Assert.Empty(SausageRows(room, "win2"));
    }

    [Fact]
    public void ABatchRefusedAsTooSoonGoesOnceMoreAsTheWebDoes()
    {
        // #3329: the room refuses a batch that comes too soon after the one before (`slow`) or cannot be saved; lifeshare.js sends
        // it again, twice at most in a row, and so does the launcher. Until then the game is not told to put back what it ate.
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        Hear(room, SausageKitchen.Replace("\n", ""));
        long rev = SausageRev(SausageRows(room));
        const string Kept = "2,130,0,1,2,0,0,0,0,0\t4,120,1,0,0,0,0,0,0,0\t3,50,0,0,0,0,0,0,0,0";
        Assert.True(room.Offer($"shared\tsg\t{rev}\t4\t1\t4\t0\t{Kept}")); // (the one on the floor eaten up)
        const string Floor = """[{"id":"sausage#4","type":"sausage","place":{"at":"world","pos":[2,0.93,4],"yaw":0}},0]""";
        for (int n = 1; n <= 3; n++)
        {
            clock += 500;
            var batch = Batch(room);
            Assert.Equal("[\"sausage#4\"]", batch.GetProperty("x").GetRawText());
            Hear(room, $$"""{"t":"li","no":"slow","n":{{batch.GetProperty("n").GetInt64()}},"s":[{{Floor}}],"x":[]}""");
            if (n < 3) Assert.DoesNotContain("sg\t7\t0\t0\t0\t0\t0\t200\t400\t93\t0", SausageRows(room)); // (still eaten here)
        }
        // refused a third time in a row: the room's word stands, and the game is told
        clock += 500;
        Assert.Null(room.Next());
        Assert.Contains("sg\t7\t0\t0\t0\t0\t0\t200\t400\t93\t0", SausageRows(room));
        Assert.True(SausageRev(SausageRows(room)) > rev);

        // accepted at the second try: no more batches
        rev = SausageRev(SausageRows(room));
        Assert.True(room.Offer($"shared\tsg\t{rev}\t4\t1\t4\t0\t{Kept}"));
        clock += 500;
        Hear(room, $$"""{"t":"li","no":"slow","n":{{Batch(room).GetProperty("n").GetInt64()}},"s":[{{Floor}}],"x":[]}""");
        clock += 500;
        var again = Batch(room);
        Assert.Equal("[\"sausage#4\"]", again.GetProperty("x").GetRawText());
        Hear(room, $$"""{"t":"li","by":"win1","n":{{again.GetProperty("n").GetInt64()}},"s":[],"x":["sausage#4"]}""");
        clock += 500;
        Assert.Null(room.Next());
        Assert.DoesNotContain(SausageRows(room), r => r.StartsWith("sg\t7\t", StringComparison.Ordinal));
    }

    [Fact]
    public void SausageConstantsMatchTheWeb()
    {
        string config = File.ReadAllText(Path.Combine(Root(), "src/config.js"));
        Assert.Contains($"export const SAUSAGE = {{ pack: {SharedLife.PackFull}, buns: {SharedLife.BunsFull}, len: 0.13, r: 0.012, seconds: {SharedLife.SausageSeconds}, burnAt: {SharedLife.SausageTop - SharedLife.SausageSeconds}, slots: [-0.2, -0.165, 0.165, 0.2],", config);
        Assert.Equal(SharedLife.GrateSpots, 4);
        Assert.Matches(@"sausage: \{[^\n]*amount: 1, size: 's', model: 'sausage', bites: " + SharedLife.SausageBites + ",", config);
        Assert.Equal(SharedLife.SausageCount, (int)SharedLife.PackFull);
        Assert.Contains("['sausagePack', 'fridge', 11], ['bunBag', 'pantry', 1]", config);
        string main = File.ReadAllText(Path.Combine(Root(), "src/main.js"));
        Assert.Contains("new Sausages(life, [{ grill, id: 'grillGrate' }, ...(patioKettle ? [{ grill: patioKettle, id: 'kettleGrate' }] : [])]", main);
        string stores = File.ReadAllText(Path.Combine(Root(), "src/cookstores.js"));
        Assert.Contains("this.add({ id: 'fryerBasket',", stores);
        Assert.Contains("spots: [-0.055, 0.055].map(", stores);
        Assert.Contains("this.add({ id: 'ovenRack',", stores);
        Assert.Contains("spots: [-0.09, 0.09].map(", stores);
        Assert.Contains("I.addStore({ id: 'fryingPan', name: 'stekpannan', slots: [{ size: 's' }]", File.ReadAllText(Path.Combine(Root(), "src/eggs.js")));
    }

    [Fact]
    public async Task SausagesTravelBetweenTheWebAndWindowsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-sausages-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player's sausage grilling on the courtyard's grate, spot 1
            await using var web = await LifeWebPlayer.Join(port, "Webb", ct);
            await web.Do(new { create = new object[] { "sausage", new { at = "slot", store = "grillGrate", slot = 1 },
                new { id = "sausage#1", machine = new { cook = 13, cooked = true } } } });
            await web.Place("sausage#1", p => p.GetProperty("at").GetString() == "slot", ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            async Task<string[]> Game(Func<string[], bool> ready, Func<string[], string>? command = null)
            {
                long next = 0;
                string[] rows = [];
                while (true)
                {
                    ct.ThrowIfCancellationRequested();
                    if (command != null && rows.Length > 0 && Environment.TickCount64 >= next) { await Sync(bridge, command(rows)); next = Environment.TickCount64 + 2000; }
                    rows = (await Sync(bridge, Frame(), "Shared")).Split('\n').Where(r => r.StartsWith("sg", StringComparison.Ordinal)).ToArray();
                    if (rows.Length > 0 && ready(rows)) return rows;
                    await Task.Delay(80, ct);
                }
            }
            static string Rev(string[] rows) => rows.First(r => r.StartsWith("sg-rev\t", StringComparison.Ordinal)).Split('\t')[1];
            string Report(string[] rows, string counts, params string[] sausages) => string.Join('\t', ["shared", "sg", Rev(rows), counts, .. sausages]);
            const string Grilling = "2,130,0,1,1,0,0,0,0,0";

            // the web's sausage reaches Windows; the pack is full and closed
            var rows = await Game(r => r.Contains("sg\t2\t130\t0\t1\t1\t0\t0\t0\t0\t0"));
            Assert.EndsWith("\t6\t0\t4\t0", rows[0]);

            // Windows opens the pack, takes a sausage out and lays it in the frying pan
            await Game(r => r.Contains("sg\t3\t0\t0\t0\t0\t0\t0\t0\t0\t0"), r => Report(r, "5\t1\t4\t0", Grilling, "3,0,0,0,0,0,0,0,0,0"));
            static bool Ours(JsonElement e) => e.GetProperty("type").GetString() == "sausage" && e.GetProperty("id").GetString() != "sausage#1";
            var seen = await web.Next(e => e.TryGetProperty("items", out var items) && items.EnumerateObject().Any(p => Ours(p.Value)
                && p.Value.GetProperty("place").GetRawText() == """{"at":"slot","store":"fryingPan","slot":0}"""), ct);
            string fresh = seen.GetProperty("items").EnumerateObject().First(p => Ours(p.Value)).Name;
            if (!(web.Items.TryGetProperty("sausagePack#1", out var pack) && pack.TryGetProperty("amount", out var left) && left.GetDouble() == 5))
                pack = (await web.Next(e => e.TryGetProperty("items", out var all) && all.TryGetProperty("sausagePack#1", out var b) && b.TryGetProperty("amount", out var a) && a.GetDouble() == 5, ct))
                    .GetProperty("items").GetProperty("sausagePack#1");
            Assert.Equal("open", pack.GetProperty("pkg").GetString());

            // #2341: Windows closes the pack again (src/life.js close): the web's record is closed (pkg left out), then opened
            await Game(r => r[0].EndsWith("\t5\t0\t4\t0", StringComparison.Ordinal), r => Report(r, "5\t0\t4\t0", Grilling, "3,0,0,0,0,0,0,0,0,0"));
            await web.Next(e => e.TryGetProperty("items", out var all) && all.TryGetProperty("sausagePack#1", out var b)
                && !b.TryGetProperty("pkg", out _) && b.GetProperty("amount").GetDouble() == 5, ct);
            await Game(r => r[0].EndsWith("\t5\t1\t4\t0", StringComparison.Ordinal), r => Report(r, "5\t1\t4\t0", Grilling, "3,0,0,0,0,0,0,0,0,0"));
            await web.Next(e => e.TryGetProperty("items", out var all) && all.TryGetProperty("sausagePack#1", out var b)
                && b.TryGetProperty("pkg", out var k) && k.GetString() == "open", ct);

            // it fries on Windows: the web sees its cooking
            await Game(r => r.Contains("sg\t3\t125\t0\t0\t0\t0\t0\t0\t0\t0"), r => Report(r, "5\t1\t4\t0", Grilling, "3,125,0,0,0,0,0,0,0,0"));
            var fried = await web.Next(e => e.TryGetProperty("items", out var items) && items.TryGetProperty(fresh, out var s)
                && s.TryGetProperty("machine", out var m) && m.TryGetProperty("cook", out var c) && c.GetDouble() == 12.5, ct);
            Assert.True(fried.GetProperty("items").GetProperty(fresh).GetProperty("machine").GetProperty("cooked").GetBoolean());

            // the web player lays it on the plate at home in the cupboard: Windows shows it there
            await web.Do(new { move = new object[] { fresh, new { at = "on", parent = "plate#1", slot = 0 } } });
            rows = await Game(r => r.Contains("sg\t4\t125\t0\t0\t0\t0\t0\t0\t0\t0"));

            // Windows eats the web's grilled sausage up and takes a bite of the one on the plate
            await Game(r => r.Contains("sg\t4\t125\t1\t0\t0\t0\t0\t0\t0\t0") && !r.Any(x => x.StartsWith("sg\t2\t", StringComparison.Ordinal)),
                r => Report(r, "5\t1\t4\t0", "4,125,1,0,0,0,0,0,0,0"));
            var done = await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("sausage#1", out _)
                && items.TryGetProperty(fresh, out var s) && s.TryGetProperty("amount", out _), ct);
            Assert.Equal(0.666667, done.GetProperty("items").GetProperty(fresh).GetProperty("amount").GetDouble());
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
