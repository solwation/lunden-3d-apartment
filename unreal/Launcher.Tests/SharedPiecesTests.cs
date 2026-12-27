using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3156: the cheese and cucumber slices (ITEMS.cheeseSlice / cucumberSlice instances) between the room's kitchen and the
// game's BP_LundenSandwich: `tp-rev` / `tp` rows and the game's `shared tp` report (SharedLife.OfferPieces).
public sealed partial class PlayerBridgeTests
{
    static string[] PieceRows(SharedRoom room, string own = "win1") =>
        room.Snapshot(own).Split('\n').Where(r => r.StartsWith("tp", StringComparison.Ordinal)).ToArray();

    static long PieceRev(string[] rows) => long.Parse(rows[0].Split('\t')[1], CultureInfo.InvariantCulture);

    const string PieceKitchen = """
        {"t":"li","k":"a","f":1,"z":1,"r":[
        [{"id":"board#1","type":"board","place":{"at":"slot","store":"boardRack","slot":0}},0],
        [{"id":"plate#1","type":"plate","place":{"at":"slot","store":"plates","slot":0}},0],
        [{"id":"plate#2","type":"plate","place":{"at":"world","pos":[3,0.93,4],"yaw":0},"home":{"at":"slot","store":"plates","slot":1}},0],
        [{"id":"breadSlice#1","type":"breadSlice","place":{"at":"on","parent":"board#1","slot":1}},0],
        [{"id":"cheeseSlice#1","type":"cheeseSlice","amount":7,"place":{"at":"on","parent":"board#1","slot":2}},0],
        [{"id":"cheeseSlice#2","type":"cheeseSlice","place":{"at":"hand"}},"web1"],
        [{"id":"cucumberSlice#1","type":"cucumberSlice","place":{"at":"on","parent":"plate#2","slot":1}},0],
        [{"id":"cucumberSlice#2","type":"cucumberSlice","place":{"at":"world","pos":[2.34,0.93,4.5],"yaw":0.5}},0],
        [{"id":"cucumberSlice#3","type":"cucumberSlice","place":{"at":"on","parent":"tray#9","slot":0}},0]]}
        """;

    [Fact]
    public void PiecesBecomeRowsAndTheGamesReportBecomesRecords()
    {
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        Assert.Empty(PieceRows(room)); // (no kitchen yet)
        Assert.False(room.Offer("shared\ttp\t1"));
        Hear(room, PieceKitchen.Replace("\n", ""));
        // the cheese slice on the board's spot 2, the cucumber slice on the plate whose home is plates:1 and the one lying
        // loose (Unreal cm, the web's yaw turned the other way); the one another player holds and the one on something the
        // game does not know are not the game's to show
        var rows = PieceRows(room);
        Assert.Matches(@"^tp-rev\t[0-9]+$", rows[0]);
        long rev = PieceRev(rows);
        Assert.Equal(["tp\t1\t0\t2\t0\t0\t0\t0\t0", "tp\t2\t1\t1\t1\t0\t0\t0\t0", "tp\t2\t2\t0\t0\t234\t450\t93\t-29"], rows[1..]);
        Assert.Equal(rows, PieceRows(room)); // (unchanged: the same rev)

        // nothing changed: the game's report sends nothing
        Assert.True(room.Offer($"shared\ttp\t{rev}\t1,0,2,0,0,0,0,0\t2,1,1,1,0,0,0,0\t2,2,0,0,234,450,93,-29"));
        clock += 500;
        Assert.Null(room.Next());

        // the game takes the cheese slice into the hand and cuts a new cucumber slice onto the board's spot 3
        Assert.True(room.Offer($"shared\ttp\t{rev}\t1,3,0,0,0,0,0,0\t2,1,1,1,0,0,0,0\t2,2,0,0,234,450,93,-29\t2,0,3,0,0,0,0,0"));
        clock += 500;
        var batch = Batch(room);
        Assert.False(batch.TryGetProperty("x", out _));
        var cheese = Rec(batch, "cheeseSlice#1");
        Assert.Equal("""{"at":"hand"}""", cheese.GetProperty("place").GetRawText());
        Assert.Equal(7, cheese.GetProperty("amount").GetDouble()); // (the room's amount kept)
        var made = batch.GetProperty("s").EnumerateArray().Single(e => e.GetProperty("type").GetString() == "cucumberSlice");
        string fresh = made.GetProperty("id").GetString()!;
        Assert.Matches("^cucumberSlice#[0-9]{9,12}$", fresh);
        Assert.Equal("""{"at":"on","parent":"board#1","slot":3}""", made.GetProperty("place").GetRawText());
        Assert.False(made.TryGetProperty("amount", out _)); // (a whole slice: the default amount is left out)
        Hear(room, "{\"t\":\"li\",\"by\":\"win1\",\"n\":1,\"s\":[" + string.Join(',', batch.GetProperty("s").EnumerateArray()
            .Select(e => $"[{e.GetRawText()},{(e.GetProperty("id").GetString() == "cheeseSlice#1" ? "\"win1\"" : "0")}]")) + "],\"x\":[]}");
        rows = PieceRows(room);
        Assert.Contains("tp\t1\t3\t0\t0\t0\t0\t0\t0", rows);
        Assert.Contains("tp\t2\t0\t3\t0\t0\t0\t0\t0", rows);

        // the cheese slice goes onto the bread (gone from the pieces: `x`); the board pushes the new cucumber slice onto the
        // plate of row 1 (cooking.js pushSlices)
        rev = PieceRev(rows);
        Assert.True(room.Offer($"shared\ttp\t{rev}\t2,1,1,1,0,0,0,0\t2,2,0,0,234,450,93,-29\t2,1,2,1,0,0,0,0"));
        clock += 500;
        batch = Batch(room);
        Assert.Equal(["cheeseSlice#1"], batch.GetProperty("x").EnumerateArray().Select(x => x.GetString()!).ToArray());
        Assert.Equal("""{"at":"on","parent":"plate#2","slot":2}""", Rec(batch, fresh).GetProperty("place").GetRawText());

        // what the game cannot have: an unknown kind, two on one spot, two in the hand, a spot past the plate's six, loose
        // outside the site, too few fields
        foreach (string bad in new[] { "3,0,1,0,0,0,0,0", "1,0,4,0,0,0,0,0\t2,0,4,0,0,0,0,0", "1,3,0,0,0,0,0,0\t2,3,0,0,0,0,0,0",
                     "1,1,6,0,0,0,0,0", "1,2,0,0,900000,0,0,0", "1,0,4,0" })
            Assert.False(room.Offer($"shared\ttp\t{rev}\t{bad}"));
    }

    [Fact]
    public async Task PiecesTravelBetweenTheWebAndWindowsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-pieces-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player slices cheese onto the board's spot 1 and lays a cucumber slice on the worktop
            await using var web = await LifeWebPlayer.Join(port, "Webb", ct);
            await web.Do(new { create = new object[] { "cheeseSlice", new { at = "on", parent = "board#1", slot = 1 }, new { id = "cheeseSlice#1" } } });
            await web.Do(new { create = new object[] { "cucumberSlice", new { at = "world", pos = new[] { 2.34, 0.93, 4.5 }, yaw = 0.5 }, new { id = "cucumberSlice#1" } } });
            await web.Told("cucumberSlice#1", p => p.GetProperty("at").GetString() == "world", ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            async Task<string[]> Game(Func<string[], bool> ready, Func<string[], string>? command = null)
            {
                long next = 0;
                string[] rows = [];
                while (true)
                {
                    ct.ThrowIfCancellationRequested();
                    if (command != null && rows.Length > 0 && Environment.TickCount64 >= next) { await Sync(bridge, command(rows)); next = Environment.TickCount64 + 2000; }
                    rows = (await Sync(bridge, Frame(), "Shared")).Split('\n').Where(r => r.StartsWith("tp", StringComparison.Ordinal)).ToArray();
                    if (rows.Length > 0 && ready(rows)) return rows;
                    await Task.Delay(80, ct);
                }
            }
            static string Rev(string[] rows) => rows.First(r => r.StartsWith("tp-rev\t", StringComparison.Ordinal)).Split('\t')[1];

            // both reach Windows
            const string Cheese = "tp\t1\t0\t1\t0\t0\t0\t0\t0", Cucumber = "tp\t2\t2\t0\t0\t234\t450\t93\t-29";
            await Game(r => r.Contains(Cheese) && r.Contains(Cucumber));

            // Windows pushes the cheese slice onto the first plate (row 0, spot 0): the web sees it there
            await Game(r => r.Contains("tp\t1\t1\t0\t0\t0\t0\t0\t0"),
                r => string.Join('\t', ["shared", "tp", Rev(r), "1,1,0,0,0,0,0,0", "2,2,0,0,234,450,93,-29"]));
            await web.Place("cheeseSlice#1", p => p.GetProperty("at").GetString() == "on" && p.GetProperty("parent").GetString() == "plate#1"
                && p.GetProperty("slot").GetInt32() == 0, ct);

            // Windows puts the cucumber slice onto a slice of bread (it leaves the pieces): the web sees it gone
            await Game(r => !r.Any(x => x.StartsWith("tp\t2\t", StringComparison.Ordinal)),
                r => string.Join('\t', ["shared", "tp", Rev(r), "1,1,0,0,0,0,0,0"]));
            await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("cucumberSlice#1", out _), ct);

            // the web player takes the cheese slice into its hand: out of Windows' sight
            await web.Do(new { move = new object[] { "cheeseSlice#1", new { at = "hand" } } });
            await Game(r => r.Length == 1);
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
