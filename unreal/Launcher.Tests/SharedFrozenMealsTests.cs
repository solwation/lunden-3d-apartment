using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2341: the frozen meals (ITEMS.billys / ITEMS.pirog: unwrapped as pkg open, the microwave's heat as machine.heat, bites as
// amount) and the Billys and Gorby's boxes' counts between the room's kitchen and the game's BP_LundenFrozenMeals:
// `fm-rev` / `fm` rows and the game's `shared fm` report (SharedLife.OfferFrozen).
public sealed partial class PlayerBridgeTests
{
    static string[] FrozenRows(SharedRoom room, string own = "win1") =>
        room.Snapshot(own).Split('\n').Where(r => r.StartsWith("fm", StringComparison.Ordinal)).ToArray();

    static long FrozenRev(string[] rows) => long.Parse(rows[0].Split('\t')[1], CultureInfo.InvariantCulture);

    const string FrozenKitchen = """
        {"t":"li","k":"a","f":1,"z":1,"r":[
        [{"id":"billysBox#1","type":"billysBox","amount":1,"pkg":"open","place":{"at":"slot","store":"freezerDrawer4","slot":0}},0],
        [{"id":"gorbysBox#1","type":"gorbysBox","amount":3,"pkg":"open","place":{"at":"slot","store":"freezerDrawer4","slot":1}},0],
        [{"id":"plate#1","type":"plate","place":{"at":"slot","store":"plates","slot":0}},0],
        [{"id":"billys#1","type":"billys","pkg":"open","place":{"at":"on","parent":"plate#1","slot":0},"machine":{"heat":27.3,"warm":true,"cooked":true}},0],
        [{"id":"billys#2","type":"billys","place":{"at":"hand"}},"web1"],
        [{"id":"pirog#1","type":"pirog","place":{"at":"world","pos":[2,0.93,4],"yaw":0}},0],
        [{"id":"pirog#2","type":"pirog","place":{"at":"slot","store":"fridge","slot":3}},0]]}
        """;

    [Fact]
    public void FrozenMealsBecomeRowsAndTheGamesReportBecomesRecords()
    {
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        Assert.Empty(FrozenRows(room)); // (no kitchen yet)
        Assert.False(room.Offer("shared\tfm\t1\t3\t4"));
        Hear(room, FrozenKitchen.Replace("\n", ""));
        // the warm pizza on the plate at home in the cupboard, the wrapped pirog lying on the floor; the pizza another player
        // holds and the pirog in the fridge are not the game's to show. One pizza left in its box, three pirogs in theirs.
        var rows = FrozenRows(room);
        Assert.Matches(@"^fm-rev\t[0-9]+\t1\t3$", rows[0]);
        long rev = FrozenRev(rows);
        Assert.Equal(["fm\t0\t4\t1\t25\t0\t0\t0\t0\t0\t0", "fm\t1\t7\t0\t0\t0\t0\t200\t400\t93\t0"], rows[1..]);
        Assert.Equal(rows, FrozenRows(room)); // (unchanged: the same rev)

        // the game heats the pizza on, bites it and takes a pirog out of its box into the hand
        Assert.True(room.Offer($"shared\tfm\t{rev}\t1\t2\t0,4,1,75,1,0,0,0,0,0\t1,7,0,0,0,0,200,400,93,0\t1,1,0,0,0,0,0,0,0,0"));
        clock += 500;
        var batch = Batch(room);
        var pizza = Rec(batch, "billys#1");
        var machine = pizza.GetProperty("machine");
        Assert.Equal(75, machine.GetProperty("heat").GetDouble());
        Assert.True(machine.GetProperty("hot").GetBoolean() && machine.GetProperty("warm").GetBoolean() && machine.GetProperty("cooked").GetBoolean());
        Assert.False(machine.TryGetProperty("burnt", out _));
        Assert.Equal(0.75, pizza.GetProperty("amount").GetDouble());
        Assert.Equal("open", pizza.GetProperty("pkg").GetString());
        Assert.Equal("""{"at":"on","parent":"plate#1","slot":0}""", pizza.GetProperty("place").GetRawText());
        var made = batch.GetProperty("s").EnumerateArray().Single(e => e.GetProperty("type").GetString() == "pirog");
        string fresh = made.GetProperty("id").GetString()!;
        Assert.Matches("^pirog#[0-9]{9,12}$", fresh);
        Assert.Equal("""{"at":"hand"}""", made.GetProperty("place").GetRawText());
        Assert.False(made.TryGetProperty("pkg", out _)); // (wrapped: the default closed)
        Assert.False(made.TryGetProperty("machine", out _));
        var box = Rec(batch, "gorbysBox#1");
        Assert.Equal(2, box.GetProperty("amount").GetDouble());
        Assert.DoesNotContain(batch.GetProperty("s").EnumerateArray(), e => e.GetProperty("id").GetString() is "pirog#1" or "billysBox#1"); // (unchanged)
        // what we sent counts as the room's: the game is not told to rebuild what it already shows
        Assert.Equal(rev, FrozenRev(FrozenRows(room)));
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":1,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray()
            .Select(e => $"[{e.GetRawText()},{(e.GetProperty("place").GetProperty("at").GetString() == "hand" ? "\"win1\"" : "0")}]")) + "],\"x\":[]}");
        Assert.Equal(rev, FrozenRev(FrozenRows(room)));

        // the game eats the pizza up and unwraps the pirog in the hand; the last pizza is taken out and laid on the floor
        Assert.True(room.Offer($"shared\tfm\t{rev}\t0\t2\t0,7,0,0,0,0,250,410,93,90\t1,7,0,0,0,0,200,400,93,0\t1,1,1,0,0,0,0,0,0,0"));
        clock += 500;
        batch = Batch(room);
        Assert.Equal("[\"billys#1\"]", batch.GetProperty("x").GetRawText());
        Assert.Equal("open", Rec(batch, fresh).GetProperty("pkg").GetString());
        var lying = batch.GetProperty("s").EnumerateArray().Single(e => e.GetProperty("type").GetString() == "billys");
        Assert.Equal("""{"at":"world","pos":[2.5,0.93,4.1],"yaw":-1.571}""", lying.GetProperty("place").GetRawText());
        Assert.Equal("empty", Rec(batch, "billysBox#1").GetProperty("pkg").GetString());
        Assert.Equal(0, Rec(batch, "billysBox#1").GetProperty("amount").GetDouble());

        // the web player warms the pirog on the floor to burnt: a new rev, the rows say so
        Hear(room, """{"t":"li","by":"web1","n":9,"s":[[{"id":"pirog#1","type":"pirog","pkg":"open","place":{"at":"world","pos":[2,0.93,4],"yaw":0},"machine":{"heat":112.4,"warm":true,"hot":true,"burnt":true,"cooked":true}},0]],"x":[]}""");
        rows = FrozenRows(room);
        long rev2 = FrozenRev(rows);
        Assert.True(rev2 > rev);
        Assert.Contains("fm\t1\t7\t1\t110\t0\t0\t200\t400\t93\t0", rows);

        // what the game cannot have: two in the hand, a cone, a grate, a fourth plate, wrapped as 2, heat past the cap, four bites
        // of a pirog, a place far outside the site, four pizzas out, a box count past its size, half a piece in a box
        foreach (string bad in new[] { "0,1,0,0,0,0,0,0,0,0\t1,1,0,0,0,0,0,0,0,0", "2,1,0,0,0,0,0,0,0,0", "0,2,0,0,0,0,0,0,0,0", "0,4,0,0,0,3,0,0,0,0",
                     "0,1,2,0,0,0,0,0,0,0", "0,1,1,145,0,0,0,0,0,0", "1,1,1,30,3,0,0,0,0,0", "0,7,0,0,0,0,900000,0,0,0",
                     string.Join('\t', Enumerable.Repeat("0,7,0,0,0,0,0,0,0,0", 4)) })
            Assert.False(room.Offer($"shared\tfm\t{rev2}\t0\t2\t{bad}"));
        Assert.False(room.Offer($"shared\tfm\t{rev2}\t4\t2"));
        Assert.False(room.Offer($"shared\tfm\t{rev2}\t0.5\t2"));
        // a new connection forgets the kitchen until its welcome
        Hear(room, """{"t":"w","i":"win2"}""");
        Assert.Empty(FrozenRows(room, "win2"));
    }

    [Fact]
    public void FrozenMealConstantsMatchTheWeb()
    {
        string config = File.ReadAllText(Path.Combine(Root(), "src/config.js"));
        foreach (var (type, box, home, count, bites) in SharedLife.Frozen)
        {
            string kind = type == "billys" ? "billys" : "gorbys";
            Assert.Contains($"  {kind}: {{ count: {count}, box:", config);
            Assert.Matches($@"\n  {box}: \{{[^\n]* amount: FROZEN_MEALS\.{kind}\.count, size: 'm', pkg: 'closed', model: '{box}', dispense: '{type}',", config);
            Assert.Matches($@"\n  {type}: \{{[^\n]* amount: 1, size: 's', pkg: 'closed', model: '{type}', bites: {bites}, needsCooking: true, heat: \{{ \.\.\.MICROWAVE\.heat \}},", config);
            var (store, slot) = (home.Split(':')[0], home.Split(':')[1]);
            Assert.Contains($"['{box}', '{store}', {slot}]", config);
        }
        Assert.Contains($"heat: {{ warm: {SharedLife.FrozenWarm}, hot: {SharedLife.FrozenHot}, burn: {SharedLife.FrozenBurn} }} }};", config);
        string microwave = File.ReadAllText(Path.Combine(Root(), "src/microwave.js"));
        Assert.Contains("const heat = Math.min(h.burn + 30, was + dt * M.clock);", microwave);
        Assert.Equal(SharedLife.FrozenTop, SharedLife.FrozenBurn + 30);
        Assert.Contains("if (I.def(it).unwrap && heat >= h.warm) fields.cooked = true;", microwave);
    }

    [Fact]
    public async Task FrozenMealsTravelBetweenTheWebAndWindowsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-frozen-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player's unwrapped pizza, warmed in the microwave, on the plate at home in the cupboard (one out of its box)
            await using var web = await LifeWebPlayer.Join(port, "Webb", ct);
            await web.Do(new { set = new object[] { "billysBox#1", new { amount = 2, pkg = "open" } } });
            await web.Do(new { create = new object[] { "billys", new { at = "on", parent = "plate#1", slot = 0 },
                new { id = "billys#1", pkg = "open", machine = new { heat = 31.5, warm = true, cooked = true } } } });
            await web.Place("billys#1", p => p.GetProperty("at").GetString() == "on", ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            async Task<string[]> Game(Func<string[], bool> ready, Func<string[], string>? command = null)
            {
                long next = 0;
                string[] rows = [];
                while (true)
                {
                    ct.ThrowIfCancellationRequested();
                    if (command != null && rows.Length > 0 && Environment.TickCount64 >= next) { await Sync(bridge, command(rows)); next = Environment.TickCount64 + 2000; }
                    rows = (await Sync(bridge, Frame(), "Shared")).Split('\n').Where(r => r.StartsWith("fm", StringComparison.Ordinal)).ToArray();
                    if (rows.Length > 0 && ready(rows)) return rows;
                    await Task.Delay(80, ct);
                }
            }
            static string Rev(string[] rows) => rows.First(r => r.StartsWith("fm-rev\t", StringComparison.Ordinal)).Split('\t')[1];
            string Report(string[] rows, string boxes, params string[] things) => string.Join('\t', ["shared", "fm", Rev(rows), boxes, .. things]);

            // the web's pizza and the boxes' counts reach Windows
            await Game(r => r.Contains("fm\t0\t4\t1\t30\t0\t0\t0\t0\t0\t0") && r[0].EndsWith("\t2\t4", StringComparison.Ordinal));

            // Windows takes a pirog out of the Gorby's box into the hand and heats the pizza on to hot
            await Game(r => r.Contains("fm\t0\t4\t1\t75\t0\t0\t0\t0\t0\t0") && r.Contains("fm\t1\t1\t0\t0\t0\t0\t0\t0\t0\t0") && r[0].EndsWith("\t2\t3", StringComparison.Ordinal),
                r => Report(r, "2\t3", "0,4,1,75,0,0,0,0,0,0", "1,1,0,0,0,0,0,0,0,0"));
            // (the pirog in Windows' hand is out of the web's sight: lifeshare.js hidden, until it is put down)
            var seen = (await web.Next(e => e.TryGetProperty("items", out var items) && items.GetProperty("gorbysBox#1").TryGetProperty("amount", out var n)
                && n.GetDouble() == 3 && items.GetProperty("billys#1").GetProperty("machine").TryGetProperty("hot", out _), ct)).GetProperty("items");
            Assert.Equal(75, seen.GetProperty("billys#1").GetProperty("machine").GetProperty("heat").GetDouble());
            var gorbys = seen.GetProperty("gorbysBox#1");
            Assert.Equal(3, gorbys.GetProperty("amount").GetDouble());
            Assert.Equal("open", gorbys.GetProperty("pkg").GetString());

            // the web player takes a bite of the pizza and lays it on the floor
            await web.Do(new { set = new object[] { "billys#1", new { amount = 0.75 } } });
            await web.Do(new { move = new object[] { "billys#1", new { at = "world", pos = new[] { 2.0, 0.93, 4.0 }, yaw = 0 } } });
            await Game(r => r.Contains("fm\t0\t7\t1\t75\t1\t0\t200\t400\t93\t0"));

            // Windows eats the pizza up and lays the pirog, unwrapped, on the floor: the pizza is gone on the web, the pirog lies there
            await Game(r => !r.Any(x => x.StartsWith("fm\t0\t", StringComparison.Ordinal)) && r.Contains("fm\t1\t7\t1\t0\t0\t0\t250\t410\t93\t90"),
                r => Report(r, "2\t3", "1,7,1,0,0,0,250,410,93,90"));
            var done = (await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("billys#1", out _)
                && items.EnumerateObject().Any(p => p.Value.GetProperty("type").GetString() == "pirog"), ct)).GetProperty("items");
            var pirog = done.EnumerateObject().Single(p => p.Value.GetProperty("type").GetString() == "pirog").Value;
            Assert.Equal("""{"at":"world","pos":[2.5,0.93,4.1],"yaw":-1.571}""", pirog.GetProperty("place").GetRawText());
            Assert.Equal("open", pirog.GetProperty("pkg").GetString());
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
