using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using System.Text.RegularExpressions;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2341: the bread slices and sandwiches (ITEMS.breadSlice, toppings as `parts`) between the room's kitchen and the game's
// BP_LundenSandwich: `sl-rev` / `sl` rows and the game's `shared sl` report (SharedLife.OfferSlices).
public sealed partial class PlayerBridgeTests
{
    static string[] SliceRows(SharedRoom room, string own = "win1") =>
        room.Snapshot(own).Split('\n').Where(r => r.StartsWith("sl", StringComparison.Ordinal)).ToArray();

    static JsonElement Batch(SharedRoom room)
    {
        var next = room.Next();
        Assert.NotNull(next);
        using var doc = JsonDocument.Parse(next!.Json);
        return doc.RootElement.Clone();
    }

    static JsonElement Rec(JsonElement batch, string id) =>
        batch.GetProperty("s").EnumerateArray().Single(e => e.GetProperty("id").GetString() == id);

    static string Parts(JsonElement e) =>
        e.TryGetProperty("parts", out var p) ? string.Join(',', p.EnumerateArray().Select(x => x.GetProperty("type").GetString())) : "";

    const string Kitchen = """
        {"t":"li","k":"a","f":1,"z":1,"r":[
        [{"id":"board#1","type":"board","place":{"at":"slot","store":"boardRack","slot":0}},0],
        [{"id":"breadBag#4","type":"breadBag","amount":7,"pkg":"open","place":{"at":"slot","store":"pantry","slot":0}},0],
        [{"id":"plate#1","type":"plate","place":{"at":"slot","store":"plates","slot":0}},0],
        [{"id":"plate#2","type":"plate","place":{"at":"world","pos":[3,0.93,4],"yaw":0},"home":{"at":"slot","store":"plates","slot":1}},0],
        [{"id":"breadSlice#1","type":"breadSlice","place":{"at":"on","parent":"board#1","slot":1},"prep":"assembled","parts":[{"type":"butter","amount":8},{"type":"cheeseSlice","amount":12}]},0],
        [{"id":"breadSlice#2","type":"breadSlice","amount":0.5,"toasted":true,"place":{"at":"on","parent":"plate#2","slot":0}},0],
        [{"id":"breadSlice#3","type":"breadSlice","place":{"at":"hand"}},"web1"],
        [{"id":"breadSlice#4","type":"breadSlice","place":{"at":"on","parent":"tray#9","slot":0}},0]]}
        """;

    [Fact]
    public void SlicesBecomeRowsAndTheGamesReportBecomesRecords()
    {
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        Assert.Empty(SliceRows(room)); // (no kitchen yet)
        Assert.False(room.Offer("shared\tsl\t1\t12"));
        Hear(room, Kitchen.Replace("\n", ""));
        // on the board (spot 1, butter and cheese) and on the plate whose home is plates:1 (half eaten, toasted); the one
        // another player holds and the one on something the game does not know are not the game's to show (one lying loose
        // is: SharedBoardAndBreadTests)
        var rows = SliceRows(room);
        Assert.Matches(@"^sl-rev\t[0-9]+\t7$", rows[0]);
        long rev = long.Parse(rows[0].Split('\t')[1], CultureInfo.InvariantCulture);
        Assert.Equal(["sl\t0\t0\t1\t0\t4\t1\t1\t0\t0\t0", "sl\t0\t1\t0\t1\t2\t0\t0\t0\t0\t1"], rows[1..]);
        Assert.Equal(rows, SliceRows(room)); // (unchanged: the same rev)

        // the game takes a slice out of the bag onto the board's spot 0 and lays a cucumber slice on the cheese sandwich
        Assert.True(room.Offer($"shared\tsl\t{rev}\t6\t0,0,1,0,4,1,1,1,0,0\t0,1,0,1,2,0,0,0,0,1\t0,0,0,0,4,0,0,0,0,0"));
        clock += 500;
        var batch = Batch(room);
        Assert.False(batch.TryGetProperty("x", out _));
        var cheese = Rec(batch, "breadSlice#1");
        Assert.Equal("butter,cheeseSlice,cucumberSlice", Parts(cheese));
        Assert.Equal(10, cheese.GetProperty("parts")[2].GetProperty("amount").GetDouble());
        Assert.Equal("assembled", cheese.GetProperty("prep").GetString());
        var made = batch.GetProperty("s").EnumerateArray().Single(e => e.GetProperty("id").GetString()!.StartsWith("breadSlice#", StringComparison.Ordinal)
            && e.GetProperty("id").GetString() is not ("breadSlice#1" or "breadSlice#2"));
        string fresh = made.GetProperty("id").GetString()!;
        Assert.Matches("^breadSlice#[0-9]{9,12}$", fresh);
        Assert.Equal("""{"at":"on","parent":"board#1","slot":0}""", made.GetProperty("place").GetRawText());
        Assert.False(made.TryGetProperty("amount", out _)); // (a whole slice: the default amount is left out)
        Assert.False(made.TryGetProperty("parts", out _));
        var bag = Rec(batch, "breadBag#4");
        Assert.Equal(6, bag.GetProperty("amount").GetDouble());
        Assert.Equal("open", bag.GetProperty("pkg").GetString());
        Assert.False(batch.GetProperty("s").EnumerateArray().Any(e => e.GetProperty("id").GetString() == "breadSlice#2")); // (unchanged)
        // what we sent counts as the room's: the game is not told to rebuild what it already shows
        Assert.Equal(rev, long.Parse(SliceRows(room)[0].Split('\t')[1], CultureInfo.InvariantCulture));
        Assert.Equal("6", SliceRows(room)[0].Split('\t')[2]);
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":1,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray().Select(e => $"[{e.GetRawText()},0]")) + "],\"x\":[]}");
        Assert.Equal(rev, long.Parse(SliceRows(room)[0].Split('\t')[1], CultureInfo.InvariantCulture));

        // into the hand and a bite: the same slice (its look and place both changed), held by us, three quarters left
        Assert.True(room.Offer($"shared\tsl\t{rev}\t6\t0,0,1,0,4,1,1,1,0,0\t0,1,0,1,2,0,0,0,0,1\t1,0,0,0,3,0,0,0,0,0"));
        clock += 500;
        batch = Batch(room);
        var held = Rec(batch, fresh);
        Assert.Equal("""{"at":"hand"}""", held.GetProperty("place").GetRawText());
        Assert.Equal(0.75, held.GetProperty("amount").GetDouble());
        Hear(room, $$"""{"t":"li","by":"win1","n":2,"s":[[{{held.GetRawText()}},"win1"]],"x":[]}""");
        Assert.Contains("sl\t1\t0\t0\t0\t3\t0\t0\t0\t0\t0", SliceRows(room));

        // the web player moves the cheese sandwich to the plate at home in the cupboard (plates:0): a new rev, the rows say so
        Hear(room, """{"t":"li","by":"web1","n":9,"s":[[{"id":"breadSlice#1","type":"breadSlice","place":{"at":"on","parent":"plate#1","slot":2},"prep":"assembled","parts":[{"type":"butter","amount":8},{"type":"cheeseSlice","amount":12},{"type":"cucumberSlice","amount":10}]},0]],"x":[]}""");
        rows = SliceRows(room);
        long rev2 = long.Parse(rows[0].Split('\t')[1], CultureInfo.InvariantCulture);
        Assert.True(rev2 > rev);
        Assert.Contains("sl\t0\t1\t2\t0\t4\t1\t1\t1\t0\t0", rows);

        // the game eats the toasted half up: gone as `x`; a report against an older rev still finds its slices
        Assert.True(room.Offer($"shared\tsl\t{rev2}\t6\t0,1,2,0,4,1,1,1,0,0\t1,0,0,0,3,0,0,0,0,0"));
        clock += 500;
        batch = Batch(room);
        Assert.Equal("[\"breadSlice#2\"]", batch.GetProperty("x").GetRawText());
        Assert.Equal(0, batch.GetProperty("s").GetArrayLength());

        // refused (somebody else holds it): the room's word, and a new rev for the game to rebuild from
        Hear(room, """{"t":"li","no":"held","n":3,"s":[[{"id":"breadSlice#2","type":"breadSlice","amount":0.5,"toasted":true,"place":{"at":"hand"}},"web1"]],"x":[]}""");
        Assert.DoesNotContain(SliceRows(room), r => r.EndsWith("\t2\t0\t0\t0\t0\t1", StringComparison.Ordinal));

        // what the game cannot have: two in the hand, a spot past the board's nine, two on one spot, a seventh layer
        foreach (string bad in new[] { "1,0,0,0,4,0,0,0,0,0\t1,0,0,0,4,0,0,0,0,0", "0,0,9,0,4,0,0,0,0,0", "0,0,1,0,4,0,0,0,0,0\t0,0,1,0,3,0,0,0,0,0",
                     "0,0,1,0,4,1,3,3,0,0", "0,1,0,3,4,0,0,0,0,0", "0,0,1,0,0,0,0,0,0,0" })
            Assert.False(room.Offer($"shared\tsl\t{rev2}\t6\t{bad}"));
        // the hand takes the bread bag as the game takes a slice out of it: one record of the bag, its place and its count
        rows = SliceRows(room);
        long rev3 = long.Parse(rows[0].Split('\t')[1], CultureInfo.InvariantCulture);
        Assert.True(room.Offer("shared\tth\tz1\ttake"));
        Assert.True(room.Offer($"shared\tsl\t{rev3}\t5\t{string.Join('\t', rows[1..].Select(r => string.Join(',', r.Split('\t')[1..])))}"));
        clock += 500;
        batch = Batch(room);
        var taken = batch.GetProperty("s").EnumerateArray().Where(e => e.GetProperty("id").GetString() == "breadBag#4").ToArray();
        Assert.Single(taken);
        Assert.Equal("""{"at":"hand"}""", taken[0].GetProperty("place").GetRawText());
        Assert.Equal(5, taken[0].GetProperty("amount").GetDouble());
        Assert.Equal("pantry", taken[0].GetProperty("home").GetProperty("store").GetString());
        // a new connection forgets the kitchen until its welcome
        Hear(room, """{"t":"w","i":"win2"}""");
        Assert.Empty(SliceRows(room, "win2"));
    }

    [Fact]
    public void SliceConstantsMatchTheWeb()
    {
        string config = File.ReadAllText(Path.Combine(Root(), "src/config.js"));
        Assert.Matches(@"breadSlice: \{[^\n]*amount: 1, size: 's', model: 'breadSlice', bites: " + SharedLife.SliceBites + ",", config);
        Assert.Contains($"breadBag: {SharedLife.BagFull} }}", config); // LIFE_FOOD.amounts
        Assert.Contains("butter: { g: 8,", config);
        Assert.Matches(@"cheeseSlice: \{[^\n]*amount: 12,", config);
        Assert.Matches(@"cucumberSlice: \{[^\n]*amount: 10,", config);
        Assert.Contains("export const EGG = { count: 6, crack: .65, seconds: " + SharedLife.EggSeconds + ",", config);
        for (int i = 0; i < SharedLife.Plates; i++) Assert.Contains($"['plate', 'plates', {i}]", config);
        Assert.Contains("sandwich: { max: 6 }", config);
        // the board's nine spots and the plate's six (sandwich-contract.json, as the game builds them)
        using var contract = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/sandwich-contract.json")));
        Assert.Equal(SharedLife.BoardSpots, contract.RootElement.GetProperty("board").GetProperty("spots").GetArrayLength());
        Assert.Equal(SharedLife.PlateSpots, contract.RootElement.GetProperty("plate").GetProperty("spots").GetArrayLength());
        string toaster = File.ReadAllText(Path.Combine(Root(), "src/toaster.js"));
        Assert.Contains("slots: [{ size: 's', accepts: ['breadSlice'] }, { size: 's', accepts: ['breadSlice'] }]", toaster);
    }

    [Fact]
    public async Task SlicesTravelBetweenTheWebAndWindowsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-slices-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player's cheese sandwich on the board's spot 1
            await using var web = await LifeWebPlayer.Join(port, "Webb", ct);
            await web.Do(new { create = new object[] { "breadSlice", new { at = "on", parent = "board#1", slot = 1 },
                new { id = "breadSlice#1", prep = "assembled", parts = new object[] { new { type = "butter", amount = 8 }, new { type = "cheeseSlice", amount = 12 } } } } });
            await web.Place("breadSlice#1", p => p.GetProperty("at").GetString() == "on", ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            async Task<string[]> Game(Func<string[], bool> ready, Func<string[], string>? command = null)
            {
                long next = 0;
                string[] rows = [];
                while (true)
                {
                    ct.ThrowIfCancellationRequested();
                    if (command != null && rows.Length > 0 && Environment.TickCount64 >= next) { await Sync(bridge, command(rows)); next = Environment.TickCount64 + 2000; }
                    rows = (await Sync(bridge, Frame(), "Shared")).Split('\n').Where(r => r.StartsWith("sl", StringComparison.Ordinal)).ToArray();
                    if (rows.Length > 0 && ready(rows)) return rows;
                    await Task.Delay(80, ct);
                }
            }
            static string Rev(string[] rows) => rows.First(r => r.StartsWith("sl-rev\t", StringComparison.Ordinal)).Split('\t')[1];
            string Report(string[] rows, string bag, params string[] slices) => string.Join('\t', ["shared", "sl", Rev(rows), bag, .. slices]);
            const string Cheese = "0,0,1,0,4,1,1,0,0,0";

            // the web's sandwich reaches Windows
            var rows = await Game(r => r.Contains("sl\t0\t0\t1\t0\t4\t1\t1\t0\t0\t0"));
            Assert.Equal("12", rows[0].Split('\t')[2]);

            // Windows takes a slice out of the bag, lays it on the plate at home in the cupboard and puts a cucumber slice and a fried egg on it
            await Game(r => r.Contains("sl\t0\t1\t0\t0\t4\t0\t0\t1\t1\t0"), r => Report(r, "11", Cheese, "0,1,0,0,4,0,0,1,1,0"));
            static bool Mine(JsonElement e) => e.GetProperty("type").GetString() == "breadSlice" && e.GetProperty("id").GetString() != "breadSlice#1";
            var seen = await web.Next(e => e.TryGetProperty("items", out var items) && items.EnumerateObject().Any(p => Mine(p.Value)
                && p.Value.GetProperty("place").GetRawText() == """{"at":"on","parent":"plate#1","slot":0}""" && Parts(p.Value) == "cucumberSlice,friedEgg"), ct);
            string fresh = seen.GetProperty("items").EnumerateObject().First(p => Mine(p.Value)).Name;
            // the fried egg carries its own flat machine, as cooking.js addTopping (the room takes it since #3325)
            var egg = seen.GetProperty("items").GetProperty(fresh).GetProperty("parts")[1];
            Assert.Equal("""{"cook":8,"cooked":true}""", egg.GetProperty("machine").GetRawText());
            if (!(web.Items.TryGetProperty("breadBag#1", out var bag) && bag.TryGetProperty("amount", out var left) && left.GetDouble() == 11))
                bag = (await web.Next(e => e.TryGetProperty("items", out var all) && all.TryGetProperty("breadBag#1", out var b) && b.TryGetProperty("amount", out var a) && a.GetDouble() == 11, ct))
                    .GetProperty("items").GetProperty("breadBag#1");
            Assert.Equal("open", bag.GetProperty("pkg").GetString());

            // Windows takes it in the hand and bites: out of the web player's sight (somebody else holds it)
            await Game(r => r.Contains("sl\t1\t0\t0\t0\t3\t0\t0\t1\t1\t0"), r => Report(r, "11", Cheese, "1,0,0,0,3,0,0,1,1,0"));
            await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty(fresh, out _), ct);

            // the web player adds a cucumber slice to the cheese sandwich: Windows shows it
            await web.Do(new { set = new object[] { "breadSlice#1", new { parts = new object[] { new { type = "butter", amount = 8 },
                new { type = "cheeseSlice", amount = 12 }, new { type = "cucumberSlice", amount = 10 } } } } });
            rows = await Game(r => r.Contains("sl\t0\t0\t1\t0\t4\t1\t1\t1\t0\t0"));

            // Windows puts the bitten slice in the toaster and eats the cheese sandwich up
            await Game(r => r.Contains("sl\t2\t0\t0\t0\t3\t0\t0\t1\t1\t0") && !r.Any(x => x.StartsWith("sl\t0\t0\t1\t", StringComparison.Ordinal)),
                r => Report(r, "11", "2,0,0,0,3,0,0,1,1,0"));
            var done = await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("breadSlice#1", out _)
                && items.TryGetProperty(fresh, out var s) && s.GetProperty("place").GetRawText() == """{"at":"slot","store":"toaster","slot":0}""", ct);
            Assert.Equal(0.75, done.GetProperty("items").GetProperty(fresh).GetProperty("amount").GetDouble());
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
