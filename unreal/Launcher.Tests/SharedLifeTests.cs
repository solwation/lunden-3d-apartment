using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading.Channels;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2341: the web's life items (src/lifeshare.js `li`) that the Windows hand carries, as `th z<i>` things for the game.
public sealed partial class PlayerBridgeTests
{
    static void Hear(SharedRoom room, string json)
    {
        using var doc = JsonDocument.Parse(json);
        room.Receive(doc.RootElement.GetProperty("t").GetString()!, doc.RootElement, id => id);
    }

    static string[] LifeRow(SharedRoom room, string wire, string own = "win1") =>
        room.Snapshot(own).Split('\n').SingleOrDefault(r => r.StartsWith($"th\t{wire}\t", StringComparison.Ordinal))?.Split('\t') ?? [];

    [Fact]
    public void LifeItemsBecomeThingRowsAndTheGamesMovesBecomeLiBatches()
    {
        var room = new SharedRoom();
        long clock = 0;
        room.Clock = () => clock;
        Hear(room, """{"t":"w","i":"win1"}""");
        // carried in before the kitchen is here: kept, sent with the room's record once it is
        Assert.True(room.Offer("shared\tth\tz1\ttake"));
        Assert.Null(room.Next());
        Hear(room, """{"t":"li","k":"a","f":1,"r":[[{"id":"board#1","type":"board","place":{"at":"slot","store":"boardRack","slot":0}},0],[{"id":"plate#1","type":"plate","place":{"at":"slot","store":"plates","slot":0}},0]]}""");
        Assert.Empty(LifeRow(room, "z0")); // (the kitchen comes in pages: nothing until the last)
        Hear(room, """{"t":"li","k":"a","z":1,"r":[[{"id":"breadBag#4","type":"breadBag","amount":7,"pkg":"open","place":{"at":"world","pos":[2.5,0.915,4.25],"yaw":1.5708},"home":{"at":"slot","store":"pantry","slot":0}},0],[{"id":"sausagePack#2","type":"sausagePack","place":{"at":"hand"},"home":{"at":"slot","store":"fridge","slot":11}},"web1"],[{"id":"bunBag#9","type":"bunBag","place":{"at":"on","parent":"board#1","slot":0},"home":{"at":"slot","store":"pantry","slot":1}},0]]}""");
        Assert.Equal(["th", "z0", "1", "home", "0", "0"], LifeRow(room, "z0"));
        var bag = LifeRow(room, "z1");
        Assert.Equal(["world", "0", "0", "250", "425", "91.5", "0", "-90", "0"], bag[3..]);
        Assert.Equal(["held", "0", "0"], LifeRow(room, "z2")[3..]); // (on the board: out of Windows' sight)
        Assert.Equal(["held", "0", "0"], LifeRow(room, "z3")[3..]); // (in the web player's hand)

        // the carried-in take goes out first, with the whole record and its home
        string? first = room.Next()?.Json;
        Assert.NotNull(first);
        using (var take = JsonDocument.Parse(first!))
        {
            var e = take.RootElement.GetProperty("s")[0];
            Assert.Equal("breadBag#4", e.GetProperty("id").GetString());
            Assert.Equal("hand", e.GetProperty("place").GetProperty("at").GetString());
            Assert.Equal(7, e.GetProperty("amount").GetDouble());
            Assert.Equal("open", e.GetProperty("pkg").GetString());
            Assert.Equal("pantry", e.GetProperty("home").GetProperty("store").GetString());
        }
        // the room's echo: ours now
        Hear(room, """{"t":"li","by":"win1","n":1,"s":[[{"id":"breadBag#4","type":"breadBag","amount":7,"pkg":"open","place":{"at":"hand"},"home":{"at":"slot","store":"pantry","slot":0}},"win1"]],"x":[]}""");
        Assert.Equal(["held", "1", "0"], LifeRow(room, "z1")[3..]);

        // put down the board: Unreal cm and degrees -> web metres and yaw, paced as the other `li` commands
        Assert.True(room.Offer("shared\tth\tz0\ttake"));
        Assert.Null(room.Next()); // (LIFE_SYNC.every)
        clock += 500;
        using (var take = JsonDocument.Parse(room.Next()!.Json))
            Assert.Equal("hand", take.RootElement.GetProperty("s")[0].GetProperty("place").GetProperty("at").GetString());
        Assert.True(room.Offer("shared\tth\tz0\tput\t200\t400\t91.5\t0\t90\t0"));
        clock += 500;
        using (var put = JsonDocument.Parse(room.Next()!.Json))
        {
            var e = put.RootElement.GetProperty("s")[0];
            Assert.Equal("board#1", e.GetProperty("id").GetString());
            Assert.Equal("[2,0.915,4]", e.GetProperty("place").GetProperty("pos").GetRawText());
            Assert.Equal(-1.571, e.GetProperty("place").GetProperty("yaw").GetDouble());
            Assert.Equal("boardRack", e.GetProperty("home").GetProperty("store").GetString());
        }
        // refused (somebody else was first): the room's word, flagged, so the game puts it back where the room has it
        Hear(room, """{"t":"li","no":"held","n":3,"s":[[{"id":"board#1","type":"board","place":{"at":"hand"},"home":{"at":"slot","store":"boardRack","slot":0}},"web1"]],"x":[]}""");
        Assert.Equal(["held", "0", "1"], LifeRow(room, "z0")[3..]);
        // the web player puts it down; then home again: no `home` field when it is the place (items.js record)
        Hear(room, """{"t":"li","by":"web1","n":7,"s":[[{"id":"board#1","type":"board","place":{"at":"world","pos":[1,0.9,2],"yaw":0},"home":{"at":"slot","store":"boardRack","slot":0}},0]],"x":[]}""");
        Assert.Equal(["world", "0", "0", "100", "200", "90", "0", "0", "0"], LifeRow(room, "z0")[3..]);
        Assert.True(room.Offer("shared\tth\tz0\thome"));
        clock += 500;
        using (var home = JsonDocument.Parse(room.Next()!.Json))
        {
            var e = home.RootElement.GetProperty("s")[0];
            Assert.Equal("""{"at":"slot","store":"boardRack","slot":0}""", e.GetProperty("place").GetRawText());
            Assert.False(e.TryGetProperty("home", out _));
        }
        // nothing to say for what is already so, or for what the room does not have; outside THING_SYNC: refused
        Assert.True(room.Offer("shared\tth\tz1\ttake"));
        clock += 500;
        Assert.Null(room.Next());
        Assert.False(room.Offer("shared\tth\tz0\tput\t200\t400\t20000\t0\t0\t0"));
        Assert.False(room.Offer("shared\tth\tz9\ttake"));
        // gone from the room (eaten up, thrown away): the row goes; a restocked bag with the same home takes its place
        Hear(room, """{"t":"li","by":"web1","n":8,"s":[],"x":["breadBag#4"]}""");
        Assert.Empty(LifeRow(room, "z1"));
        Hear(room, """{"t":"li","by":"web1","n":9,"s":[[{"id":"breadBag#5","type":"breadBag","place":{"at":"slot","store":"pantry","slot":0}},0]],"x":[]}""");
        Assert.Equal(["home", "0", "0"], LifeRow(room, "z1")[3..]);
        // a new connection forgets the kitchen until its welcome
        Hear(room, """{"t":"w","i":"win2"}""");
        Assert.Empty(LifeRow(room, "z0", "win2"));
        Assert.Empty(LifeRow(room, "z1", "win2"));
    }

    [Fact]
    public void LifeWireIdsMatchTheGamesCarryItems()
    {
        // tools/unreal-engine/python/shared_thing_ids.py LIFE: export id -> wire id, one line each
        string ids = File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/python/shared_thing_ids.py"));
        var game = Regex.Matches(ids, "\"furn_life_([A-Za-z0-9]+)_([0-9]+)\": \"(z[0-9]+)\"")
            .Select(m => (m.Groups[3].Value, m.Groups[1].Value, int.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture))).ToArray();
        Assert.Equal(SharedLife.Items.Select(i => (i.Wire, i.Store, i.Slot)), game);
        // and each is a stock place of its type on the web (src/config.js LIFE_FOOD / LIFE_TOOLS stock)
        string config = File.ReadAllText(Path.Combine(Root(), "src/config.js"));
        foreach (var (_, type, store, slot) in SharedLife.Items)
            Assert.Contains($"['{type}', '{store}', {slot}]", config);
    }

    sealed class LifeWebPlayer : IAsyncDisposable
    {
        readonly Process node;
        readonly Channel<JsonElement> lines = Channel.CreateUnbounded<JsonElement>();
        readonly Task reader;
        internal string Id = "";
        internal JsonElement Items;

        LifeWebPlayer(Process node)
        {
            this.node = node;
            reader = Task.Run(async () => {
                while (await node.StandardOutput.ReadLineAsync() is { } line)
                    if (line.StartsWith('{')) { using var doc = JsonDocument.Parse(line); await lines.Writer.WriteAsync(doc.RootElement.Clone()); }
                lines.Writer.Complete();
            });
        }

        internal static async Task<LifeWebPlayer> Join(int port, string name, CancellationToken ct)
        {
            var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                StandardOutputEncoding = new UTF8Encoding(false), StandardInputEncoding = new UTF8Encoding(false) };
            foreach (string a in new[] { "tools/unreal-engine/tests/life-web-client.mjs", $"ws://127.0.0.1:{port}/players", name }) start.ArgumentList.Add(a);
            var player = new LifeWebPlayer(Process.Start(start)!);
            player.Id = (await player.Next(e => e.TryGetProperty("welcome", out _), ct)).GetProperty("welcome").GetString()!;
            await player.Next(e => e.TryGetProperty("live", out _), ct);
            return player;
        }

        internal async Task<JsonElement> Next(Func<JsonElement, bool> accept, CancellationToken ct)
        {
            while (true)
            {
                var e = await lines.Reader.ReadAsync(ct);
                if (e.TryGetProperty("items", out var items)) Items = items;
                if (accept(e)) return e;
            }
        }

        /// <summary>Until this web player's own Items hold `id` with a place `accept` likes.</summary>
        internal Task<JsonElement> Place(string id, Func<JsonElement, bool> accept, CancellationToken ct) =>
            Next(e => e.TryGetProperty("items", out var items) && items.TryGetProperty(id, out var it) && accept(it.GetProperty("place")), ct);

        /// <summary>#3329: as Place, and the room has all of this web player's changes (life-web-client.mjs `synced`): what it
        /// just made is the room's before another player touches what it lies on.</summary>
        internal Task<JsonElement> Told(string id, Func<JsonElement, bool> accept, CancellationToken ct) =>
            Next(e => e.TryGetProperty("synced", out var synced) && synced.GetBoolean() && e.TryGetProperty("items", out var items)
                && items.TryGetProperty(id, out var it) && accept(it.GetProperty("place")), ct);

        internal async Task Do(object command) { await node.StandardInput.WriteLineAsync(JsonSerializer.Serialize(command)); await node.StandardInput.FlushAsync(); }

        public async ValueTask DisposeAsync()
        {
            try { await Do(new { leave = 1 }); } catch (IOException) { }
            if (!node.WaitForExit(3000)) node.Kill();
            await reader.WaitAsync(TimeSpan.FromSeconds(3)).ContinueWith(_ => { });
            node.Dispose();
        }
    }

    [Fact]
    public async Task TheBoardAndBreadTravelBetweenTheWebAndWindowsThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-life-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // the web player seeds the empty room with its kitchen (lifeshare.js welcome), a bread slice lying on the board
            await using var web = await LifeWebPlayer.Join(port, "Webb", ct);
            await web.Do(new { create = new object[] { "breadSlice", new { at = "on", parent = "board#1", slot = 1 }, new { id = "breadSlice#1" } } });
            // (#3329: in the room, not only here: else the game may take the board first and the slice is lost with it)
            await web.Told("breadSlice#1", p => p.GetProperty("at").GetString() == "on", ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            async Task<string[]> Game(Func<string[], bool> ready, string? command = null)
            {
                // the game's side: `command` once (repeated now and then: a batch may meet the room's pace), frames between
                long next = 0;
                while (true)
                {
                    ct.ThrowIfCancellationRequested();
                    if (command != null && Environment.TickCount64 >= next) { await Sync(bridge, command); next = Environment.TickCount64 + 2000; }
                    var rows = (await Sync(bridge, Frame(), "Shared")).Split('\n');
                    if (ready(rows)) return rows;
                    await Task.Delay(80, ct);
                }
            }
            static string[] Row(string[] rows, string wire) =>
                rows.FirstOrDefault(r => r.StartsWith($"th\t{wire}\t", StringComparison.Ordinal))?.Split('\t') ?? [];
            // the room's kitchen reaches Windows: the board and the bread bag at home
            await Game(r => Row(r, "z0") is [_, _, _, "home", ..] && Row(r, "z1") is [_, _, _, "home", ..]);

            // Windows takes the board and lays it on the table: the web player sees it in another hand, then lying there,
            // the slice still on it
            await Game(r => Row(r, "z0") is [_, _, _, "held", "1", ..], "shared\tth\tz0\ttake");
            // (lifeshare.js: what somebody else holds is not in the web's kitchen at all, nor what lies on it)
            await web.Next(e => e.TryGetProperty("items", out var items) && !items.TryGetProperty("board#1", out _) && !items.TryGetProperty("breadSlice#1", out _), ct);
            await Game(r => Row(r, "z0") is [_, _, _, "world", "1", ..], "shared\tth\tz0\tput\t250\t425\t91.5\t0\t90\t0");
            var lying = await web.Place("board#1", p => p.GetProperty("at").GetString() == "world", ct);
            Assert.Equal("[2.5,0.915,4.25]", lying.GetProperty("items").GetProperty("board#1").GetProperty("place").GetProperty("pos").GetRawText());
            Assert.Equal(-1.571, lying.GetProperty("items").GetProperty("board#1").GetProperty("place").GetProperty("yaw").GetDouble());
            static bool OnBoard(JsonElement p) => p.GetProperty("at").GetString() == "on" && p.GetProperty("parent").GetString() == "board#1";
            if (!(web.Items.TryGetProperty("breadSlice#1", out var slice) && OnBoard(slice.GetProperty("place"))))
                await web.Place("breadSlice#1", OnBoard, ct);

            // the web player takes the bread bag and puts it on the worktop: Windows hides it while held, then lays it there
            await web.Do(new { move = new object[] { "breadBag#1", new { at = "hand" } } });
            await Game(r => Row(r, "z1") is [_, _, _, "held", "0", ..]);
            await Task.Delay(600, ct); // (LIFE_SYNC.every between the web player's batches)
            await web.Do(new { move = new object[] { "breadBag#1", new { at = "world", pos = new[] { 3.1, 0.92, 4.4 }, yaw = 0.5 } } });
            var bag = Row(await Game(r => Row(r, "z1") is [_, _, _, "world", "0", ..]), "z1");
            Assert.Equal(["310", "440", "92", "0", "-28.648", "0"], bag[6..]);

            // Windows sends the board home: back in its rack for the web player too
            await Game(r => Row(r, "z0") is [_, _, _, "home", "1", ..], "shared\tth\tz0\thome");
            await web.Place("board#1", p => p.GetProperty("at").GetString() == "slot" && p.GetProperty("store").GetString() == "boardRack", ct);
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
