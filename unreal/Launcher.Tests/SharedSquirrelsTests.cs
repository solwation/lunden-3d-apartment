using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2946: the Windows game follows the web's shared squirrels (src/squirrelsync.js, room cloudflare/squirrels.js).
public sealed partial class PlayerBridgeTests
{
    static string Node(string script)
    {
        var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true, StandardOutputEncoding = new System.Text.UTF8Encoding(false) };
        info.ArgumentList.Add("--input-type=module"); info.ArgumentList.Add("-e"); info.ArgumentList.Add(script);
        using var p = Process.Start(info)!;
        string text = p.StandardOutput.ReadToEnd();
        p.WaitForExit();
        Assert.Equal(0, p.ExitCode);
        return text;
    }

    [Fact]
    public void SharedSquirrelsMatchTheWebConfigAndPose()
    {
        using var web = JsonDocument.Parse(Node("""
            import { SQUIRRELS as C, NUT_DROPS as D } from './src/config.js'; import { STATES } from './src/squirrelsync.js';
            console.log(JSON.stringify({ animals: C.animals.map((a) => [a.scale, a.speed ?? 1]), follow: C.sync.follow, states: STATES, nuts: C.maxNuts, drops: D.max }));
            """));
        var root = web.RootElement;
        Assert.Equal(root.GetProperty("animals").EnumerateArray().Select(a => (a[0].GetDouble(), a[1].GetDouble())), SharedSquirrels.Animals);
        Assert.Equal(SharedSquirrels.MaxNuts, root.GetProperty("nuts").GetInt32());
        Assert.Equal(SharedSquirrels.MaxDrops, root.GetProperty("drops").GetInt32());
        Assert.Equal(SharedSquirrels.FollowSeconds, root.GetProperty("follow").GetDouble());
        Assert.Equal(root.GetProperty("states").EnumerateArray().Select(s => s.GetString()), SharedSquirrels.States);
        // export-squirrels.js poseOf / clipOf for the same brains (the export's own functions are private: the same formulas
        // through coordinates.mjs, so the actor's yaw is webRotationYToUnrealYaw - 90 as squirrels.py turns it)
        using var poses = JsonDocument.Parse(Node("""
            import { webToUnreal, webRotationYToUnrealYaw } from './tools/unreal-engine/coordinates.mjs';
            import { SQUIRRELS as C } from './src/config.js';
            const cases = [[0, 12.5, 3, -40, 0.5, 1.2, 0, 0, 'up'], [2, -3, 0.2, 7, -2.8, 0, 0.6, 1.4, 'flee'], [9, 1, 0, 1, 3, 0.1, 0, 0, 'eat']];
            console.log(JSON.stringify(cases.map(([i, x, y, z, yaw, pitch, rise, run, state]) => {
              const back = 0.065 * C.animals[i].scale, cp = Math.cos(pitch), sp = Math.sin(pitch);
              const cm = webToUnreal([x - Math.sin(yaw) * cp * back, y - sp * back, z - Math.cos(yaw) * cp * back]);
              return { c: [i, x, y, z, yaw, pitch, rise, run, state], cm, yaw: webRotationYToUnrealYaw(yaw) - 90, roll: -(pitch + rise * 1.05) * 180 / Math.PI };
            })));
            """));
        int[] clips = [SharedSquirrels.Climb, SharedSquirrels.Run, SharedSquirrels.Eat];
        int k = 0;
        foreach (var row in poses.RootElement.EnumerateArray())
        {
            var c = row.GetProperty("c");
            var u = SharedSquirrels.Unreal(c[0].GetInt32(), c[1].GetDouble(), c[2].GetDouble(), c[3].GetDouble(), c[4].GetDouble(), c[5].GetDouble(),
                c[6].GetDouble(), c[7].GetDouble(), Array.IndexOf(SharedSquirrels.States, c[8].GetString()));
            var cm = row.GetProperty("cm").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            for (int i = 0; i < 3; i++) Assert.InRange(Math.Abs(u[i] - cm[i]), 0, .01);
            Assert.InRange(Math.Abs(Math.IEEERemainder(u[3] - row.GetProperty("yaw").GetDouble(), 360)), 0, .01);
            Assert.InRange(Math.Abs(u[4] - row.GetProperty("roll").GetDouble()), 0, .01);
            Assert.Equal(clips[k++], (int)u[5]);
        }
        Assert.Equal(1.4 * 1.3, SharedSquirrels.Unreal(2, 0, 0, 0, 0, 0, 0, 1.4, 9)[6], 6); // a run at the look's speed
        Assert.Equal(.6, SharedSquirrels.Unreal(0, 0, 0, 0, 0, 0, 0, .1, 4)[6], 6);
    }

    [Fact]
    public void SharedSquirrelsFollowYieldAndForget()
    {
        long now = 1000;
        var room = new SharedRoom();
        room.Squirrels.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Row() => room.Snapshot("me").Split('\n').Single(r => r.StartsWith("sq\t", StringComparison.Ordinal)).Split('\t');
        Assert.False(room.Offer("shared\tsq\tmaybe"));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Null(room.Next());
        Assert.Equal(4 + 70, Row().Length);
        Assert.Equal(new[] { "sq", "0", "0", "0" }, Row()[..4]);
        // near: 'on'; the room makes us a follower and sends its last snapshot
        Assert.True(room.Offer("shared\tsq\t1"));
        Assert.Equal("""{"t":"sq","k":"on"}""", room.Next()!.Json);
        Assert.Null(room.Next());
        Receive("""{"t":"sq","k":"L","lead":false}""");
        string Snap(double x) => "{\"t\":\"sq\",\"k\":\"s\",\"a\":[[" + x.ToString(CultureInfo.InvariantCulture) +
            ",3,-40,0.5,1.2,0,0,3,0],null,null,null,null,null,null,null,null,[1,0,1,3,0.1,0,0,7,1]]}";
        Receive(Snap(12.5));
        var row = Row();
        Assert.Equal(new[] { "sq", "1", "0", "1" }, row[..4]);
        var first = SharedSquirrels.Unreal(0, 12.5, 3, -40, .5, 1.2, 0, 0, 3);
        Assert.Equal(first.Select(v => (Math.Round(v, 2) + 0.0).ToString("0.##", CultureInfo.InvariantCulture)), row[4..11]);
        Assert.All(row[11..18], c => Assert.Equal("-", c)); // never in a snapshot
        Assert.Equal(SharedSquirrels.Eat.ToString(CultureInfo.InvariantCulture), row[4 + 9 * 7 + 5]);
        // the next snapshot 0.5 s later 1 m east: 2 m/s, carried on for at most 0.6 s
        now += 500; Receive(Snap(13.5));
        now += 2000;
        double x = double.Parse(Row()[4], CultureInfo.InvariantCulture);
        Assert.InRange(x - SharedSquirrels.Unreal(0, 13.5 + 2 * .6, 3, -40, .5, 1.2, 0, 0, 3)[0], -.02, .02);
        now += 1100; // over SQUIRRELS.sync.follow without a snapshot: the baked day again (the last poses stay)
        Assert.Equal("0", Row()[1]);
        Receive(Snap(14));
        Assert.Equal("1", Row()[1]);
        // told to lead with somebody else near: the row asks the game for its squirrels (lead 2, #3350); a game that
        // reports nothing within ReportMs yields ('off'), then 'on' again after YieldMs
        Receive("""{"t":"sq","k":"L","lead":true,"n":1}""");
        Assert.Equal("""{"t":"sq","k":"n","v":[]}""", room.Next()!.Json);
        Assert.Equal(new[] { "sq", "0", "2", "1" }, Row()[..4]);
        now += SharedSquirrels.ReportMs; Assert.Null(room.Next());
        now += 1; Assert.Equal("""{"t":"sq","k":"off"}""", room.Next()!.Json);
        Assert.Equal(new[] { "sq", "0", "0", "0" }, Row()[..4]);
        Receive("""{"t":"sq","k":"L","off":true}""");
        Receive(Snap(15)); // (not on: a stray snapshot is not adopted)
        Assert.Equal("0", Row()[1]);
        now += SharedSquirrels.YieldMs - 1; Assert.Null(room.Next());
        now += 1; Assert.Equal("""{"t":"sq","k":"on"}""", room.Next()!.Json);
        // led again soon after: the wait doubles; alone (n 0) it stays the silent solo leader
        Receive("""{"t":"sq","k":"L","lead":true,"n":1}""");
        Assert.Equal("""{"t":"sq","k":"n","v":[]}""", room.Next()!.Json);
        now += SharedSquirrels.ReportMs + 1; Assert.Equal("""{"t":"sq","k":"off"}""", room.Next()!.Json);
        now += SharedSquirrels.YieldMs; Assert.Null(room.Next());
        now += SharedSquirrels.YieldMs; Assert.Equal("""{"t":"sq","k":"on"}""", room.Next()!.Json);
        Receive("""{"t":"sq","k":"L","lead":true,"n":0}""");
        Assert.Null(room.Next());
        Assert.Equal(new[] { "sq", "0", "1", "1" }, Row()[..4]);
        // far away: 'off'; a new welcome forgets the room's state and, near again, says 'on' on the new connection
        Assert.True(room.Offer("shared\tsq\t0"));
        Assert.Equal("""{"t":"sq","k":"off"}""", room.Next()!.Json);
        Assert.True(room.Offer("shared\tsq\t1"));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Equal("""{"t":"sq","k":"on"}""", room.Next()!.Json);
        Assert.All(Row()[4..], c => Assert.Equal("-", c));
    }

    // #3350: the game's report of its own squirrels as the web's encodeAnimal: back through Unreal it is the same pose
    static string Report(params (int Animal, double[] Cells)[] rows)
    {
        var cells = Enumerable.Repeat("", SharedSquirrels.Animals.Length * SharedSquirrels.ReportCells).ToArray();
        foreach (var (a, c) in rows)
            for (int j = 0; j < c.Length; j++) cells[a * SharedSquirrels.ReportCells + j] = c[j].ToString(CultureInfo.InvariantCulture);
        return "shared\tsq\ts\t" + string.Join('\t', cells);
    }

    [Fact]
    public void SharedSquirrelsWindowsLeaderSendsItsOwnSquirrels()
    {
        // (x y z yaw roll clip rate ground nearM): a climb nose up, a run over the ground, eating sitting up, sitting up
        // on the ground, still on a perch, a head-first descent
        double[][] poses = [[1000, -2000, 350, 30, -70, 3, 1, 0, 5], [-300, 450, 12, -120, 0, 1, 1.5, 1, 9],
            [50, 60, 4, 170, -40, 4, 1, 1, 2], [70, 80, 3, 10, -55, 0, 1, 1, 30], [900, 900, 650, 45, -8, 0, 1, 0, 60],
            [100, 100, 300, 200, 75, 3, 1, 0, 1]];
        for (int a = 0; a < poses.Length; a++)
        {
            var w = SharedSquirrels.Web(a, poses[a]);
            var back = SharedSquirrels.Unreal(a, w[0], w[1], w[2], w[3], w[4], w[5], w[6], (int)w[7]);
            for (int i = 0; i < 3; i++) Assert.InRange(Math.Abs(back[i] - poses[a][i]), 0, .01);
            Assert.InRange(Math.Abs(Math.IEEERemainder(back[3] - poses[a][3], 360)), 0, .01);
            Assert.InRange(Math.Abs(back[4] - poses[a][4]), 0, .01);
            Assert.Equal(poses[a][5], back[5]);
            Assert.InRange(Math.Abs(back[6] - poses[a][6]), 0, .1 * SharedSquirrels.Animals[a].Speed);
        }
        string[] states = ["up", "forage", "eat", "search", "perch", "down"];
        Assert.Equal(states, poses.Select((r, a) => SharedSquirrels.States[(int)SharedSquirrels.Web(a, r)[7]]));
        Assert.Equal("perch", SharedSquirrels.States[(int)SharedSquirrels.Web(0, [0, 0, 900, 0, 0, -1, 1, 0, 3])[7]]); // in the drey

        long now = 1000;
        var room = new SharedRoom();
        room.Squirrels.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Row() => room.Snapshot("me").Split('\n').Single(r => r.StartsWith("sq\t", StringComparison.Ordinal)).Split('\t');
        Receive("""{"t":"w","i":"me"}""");
        Assert.True(room.Offer("shared\tsq\t1"));
        Assert.Equal("""{"t":"sq","k":"on"}""", room.Next()!.Json);
        Receive("""{"t":"sq","k":"L","lead":true,"n":0}""");
        string report = Report((0, poses[0]), (2, poses[2]), (7, [1, 2, 3, 0, 0, 0, 1, 1, 400]));
        Assert.False(room.Offer(report)); // alone: the silent solo leader is not asked
        Receive("""{"t":"sq","k":"L","lead":true,"n":1}""");
        Assert.Equal(new[] { "sq", "0", "2", "1" }, Row()[..4]);
        Assert.Equal("""{"t":"sq","k":"n","v":[]}""", room.Next()!.Json); // no nuts of our own lying out
        Assert.Null(room.Next()); // nothing reported yet
        Assert.True(room.Offer(report));
        using (var snap = JsonDocument.Parse(room.Next()!.Json))
        {
            var a = snap.RootElement.GetProperty("a");
            Assert.Equal(SharedSquirrels.Animals.Length, a.GetArrayLength());
            Assert.Equal(JsonValueKind.Null, a[7].ValueKind); // beyond SQUIRRELS.drawDist of every player
            Assert.Equal(JsonValueKind.Null, a[1].ValueKind); // not reported
            var web = SharedSquirrels.Web(2, poses[2]);
            Assert.Equal(Math.Round(web[0], 2), a[2][0].GetDouble());
            Assert.Equal(7, a[2][7].GetInt32()); // eat
            Assert.Equal(3, a[0][7].GetInt32()); // up
        }
        now += SharedSquirrels.EveryMs - 1; Assert.Null(room.Next());
        now += 1; Assert.StartsWith("""{"t":"sq","k":"s",""", room.Next()!.Json);
        // ten squirrels near: the nearest first, no more than SQUIRRELS.sync.bytes
        Assert.True(room.Offer(Report(Enumerable.Range(0, 10).Select(a => (a, new double[] { -12345.67 + a, 23456.78, 1234.56, 123.4, -45.6, 1, 1.7, 1, 10 - a })).ToArray())));
        now += SharedSquirrels.EveryMs;
        string full = room.Next()!.Json;
        Assert.InRange(full.Length, 1, 480);
        using (var snap = JsonDocument.Parse(full))
        {
            var a = snap.RootElement.GetProperty("a");
            int shown = Enumerable.Range(0, 10).Count(i => a[i].ValueKind != JsonValueKind.Null);
            Assert.InRange(shown, 1, 10);
            Assert.All(Enumerable.Range(0, 10), i => Assert.Equal(i >= 10 - shown, a[i].ValueKind != JsonValueKind.Null));
        }
        // the game stops reporting: after ReportMs it yields to the others as before
        now += SharedSquirrels.ReportMs + 1;
        Assert.Equal("""{"t":"sq","k":"off"}""", room.Next()!.Json);
    }

    // #3350: the player's own nuts (SquirrelNutField.cs, the web's NutField) without the room and as the leader
    [Fact]
    public void SharedSquirrelsOwnNutFieldWithoutTheRoomAndAsLeader()
    {
        using (var web = JsonDocument.Parse(Node("""
            import { SQUIRRELS as C } from './src/config.js';
            console.log(JSON.stringify([C.life, C.respawn, C.heap, C.heapRadius, C.nutNearPlayer, C.nutBias, C.spread, C.maxNuts]));
            """)))
        {
            var c = web.RootElement;
            Assert.Equal([SquirrelNutField.LifeMin, SquirrelNutField.LifeMax], c[0].EnumerateArray().Select(v => v.GetDouble()));
            Assert.Equal([SquirrelNutField.RespawnMin, SquirrelNutField.RespawnMax], c[1].EnumerateArray().Select(v => v.GetDouble()));
            Assert.Equal(SquirrelNutField.Heap, c[2].GetDouble());
            Assert.Equal([SquirrelNutField.HeapMin, SquirrelNutField.HeapMax], c[3].EnumerateArray().Select(v => v.GetDouble() * 100));
            Assert.Equal(SquirrelNutField.NearCm, c[4].GetDouble() * 100);
            Assert.Equal(SquirrelNutField.Bias, c[5].GetDouble());
            Assert.Equal(SquirrelNutField.SpreadCm, c[6].GetDouble() * 100);
            Assert.Equal(SquirrelNutField.Slots, c[7].GetInt32());
        }
        long now = 1000;
        var room = new SharedRoom();
        room.Squirrels.Clock = () => now;
        room.Squirrels.Field.Random = () => .99; // (no heap, the last place, hazelnuts, long lives)
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Rows() => room.Snapshot("me").Split('\n').Where(r => r.StartsWith("sq-", StringComparison.Ordinal)).ToArray();
        Receive("""{"t":"w","i":"me"}""");
        // the game's places: one path spot (slot 0), then two places round the trees; the player near the second
        Assert.True(room.Offer("shared\tsq\tnf\t1\t1\t100\t200\t10\t5000\t6000\t20\t-7000\t8000\t30"));
        Assert.True(room.Offer("shared\tsq\t0\t-7000\t8000"));
        Assert.Empty(Rows()); // (each slot waits 1 + 0.5 i s first)
        now += 1000;
        Assert.Equal(["sq-nut\t0\t1\t1\t100\t200"], Rows());
        now += 500;
        Assert.Contains("sq-nut\t1\t1\t1\t-7000\t8000", Rows());
        // not in the squirrels' room: the take, the put and the feed are answered here
        Assert.True(room.Offer("shared\tsq\tt\t0\t1"));
        Assert.Null(room.Next());
        Assert.Contains("sq-held\t0\t1", Rows());
        Assert.Contains(Rows(), r => r.StartsWith("sq-reply\t") && r.EndsWith("\tt\t0\t1\tok"));
        Assert.DoesNotContain(Rows(), r => r.StartsWith("sq-nut\t0\t"));
        Assert.True(room.Offer("shared\tsq\tp\t0\t1\t110\t210\t12.5\t0\t45\t68.75"));
        Assert.Contains("sq-nut\t0\t1\t1\t110\t210\t12.5\t0\t45\t68.75", Rows());
        Assert.True(room.Offer("shared\tsq\tt\t0\t1"));
        Assert.True(room.Offer("shared\tsq\tf\t0\t1\t3"));
        Assert.Contains("sq-fed\t0\t1\t3", Rows());
        Assert.DoesNotContain(Rows(), r => r.StartsWith("sq-held") || r.StartsWith("sq-nut\t0\t"));
        now += 12_001; // a new nut after `respawn` s, with a new born
        Assert.Contains("sq-nut\t0\t2\t1\t100\t200", Rows());
        // as the leader for somebody: the field goes to the followers ('n'), the room's word keeps it in step
        Assert.True(room.Offer("shared\tsq\t1\t-7000\t8000"));
        Assert.Equal("""{"t":"sq","k":"on"}""", room.Next()!.Json);
        Receive("""{"t":"sq","k":"L","lead":true,"n":1}""");
        using (var n = JsonDocument.Parse(room.Next()!.Json))
        {
            Assert.Equal("n", n.RootElement.GetProperty("k").GetString());
            var v = n.RootElement.GetProperty("v").EnumerateArray().Select(x => x.GetInt32()).ToArray();
            Assert.Equal([0 + 64, 100, 200, 2], v[..4]);
            Assert.Contains(1 + 64, v);
        }
        Receive("""{"t":"sq","k":"t","s":1,"b":1,"i":"web"}"""); // a web follower took slot 1
        Assert.DoesNotContain(Rows(), r => r.StartsWith("sq-nut\t1\t"));
        now += SharedSquirrels.NutEveryMs;
        using (var n = JsonDocument.Parse(room.Next()!.Json))
            Assert.DoesNotContain(1 + 64, n.RootElement.GetProperty("v").EnumerateArray().Select(x => x.GetInt32()));
        Receive("""{"t":"sq","k":"x","s":1,"b":1}"""); // its holder left: gone, a new one later
        Assert.DoesNotContain(Rows(), r => r.StartsWith("sq-nut\t1\t"));
        // in the room as its leader our own take goes through the room with the nut's place (web metres)
        Assert.True(room.Offer("shared\tsq\tt\t0\t2"));
        int sequence;
        using (var t = JsonDocument.Parse(room.Next()!.Json))
        {
            sequence = t.RootElement.GetProperty("n").GetInt32();
            Assert.Equal("t", t.RootElement.GetProperty("k").GetString());
            Assert.Equal([1, 1, .1, 2], t.RootElement.GetProperty("h").EnumerateArray().Select(x => x.GetDouble()));
        }
        Receive("""{"t":"sq","k":"ok","s":0,"b":2,"n":""" + sequence + "}");
        Assert.Contains("sq-held\t0\t2", Rows());
        Assert.DoesNotContain(Rows(), r => r.StartsWith("sq-nut\t0\t"));
        // out of season: the field is empty
        Assert.True(room.Offer("shared\tsq\tnf\t0\t1\t100\t200\t10\t5000\t6000\t20"));
        now += 60_000;
        Assert.DoesNotContain(Rows(), r => r.StartsWith("sq-nut"));
    }

    [Fact]
    public void SharedSquirrelsKeepRoomDropsSeparateFromTheLeadersGroundNuts()
    {
        long now = 1000;
        var room = new SharedRoom();
        room.Squirrels.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Nuts() => room.Snapshot("me").Split('\n').Where(r => r.StartsWith("sq-nut\t")).ToArray();
        const string drop = "sq-nut\t1\t2\t0\t-300\t700\t12.5\t0\t-90\t0";
        const string ground = "sq-nut\t19\t8\t1\t123\t-456";
        const string list = """{"t":"sq","k":"n","v":[1,1,1,2,2,2,2,3,83,123,-456,8]}""";
        Receive("""{"t":"w","i":"me","nutDrops":{"k":"D","v":2,"d":[{"s":1,"b":2,"kd":0,"p":[-3,0.125,7],"q":[0,0.70711,0,0.70711],"held":null}],"g":[[2,3]]}}""");
        Assert.Equal([drop], Nuts());
        room.Offer("shared\tsq\t1");
        Assert.NotNull(room.Next());
        Receive("""{"t":"sq","k":"L","lead":false}""");
        Receive("""{"t":"sq","k":"s","a":[[0,0,0,0,0,0,0,9,1],null,null,null,null,null,null,null,null,null]}""");
        Assert.Contains("sq-carry\t0\tmouth", room.Snapshot("me"));
        Receive(list);
        Assert.Equal([drop, ground], Nuts()); // neither the drop nor a consumed nut is overwritten
        Receive("""{"t":"sq","k":"n","v":[4,0,0,3,84,0,0,1]}"""); // slot 20
        Receive("""{"t":"sq","k":"D","v":2,"d":[{"s":1,"b":2,"kd":0,"p":[0,0,0],"q":[0,0,0,0],"held":null}],"g":[[19,8]]}""");
        Receive("""{"t":"sq","k":"g","s":19,"b":7}""");
        Assert.Equal([drop, ground], Nuts()); // malformed snapshots are atomic, stale take ignored
        Receive("""{"t":"sq","k":"g","s":19,"b":8}""");
        Receive(list);
        Assert.Equal([drop], Nuts());
        Receive("""{"t":"sq","k":"p","s":19,"b":8,"kd":1,"x":1.25,"z":-3.5}""");
        Assert.Contains("sq-nut\t19\t8\t1\t125\t-350", Nuts());
        Receive("""{"t":"sq","k":"F","s":19,"b":8,"an":2,"i":"web"}""");
        Receive(list);
        Assert.Equal([drop], Nuts());
        Receive("""{"t":"sq","k":"n","v":[83,123,-456,9]}""");
        Assert.Equal(2, Nuts().Length);
        now += 3100;
        Assert.Equal([drop], Nuts());
        Assert.DoesNotContain("sq-carry", room.Snapshot("me"));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Empty(Nuts());
    }

    [Fact]
    public void SharedSquirrelsWaitForTheRoomBeforeGivingOrLosingANut()
    {
        long now = 0;
        var sq = new SharedSquirrels { Clock = () => now };
        void Receive(string json)
        {
            using var doc = JsonDocument.Parse(json);
            sq.Receive(doc.RootElement.GetProperty("t").GetString()!, doc.RootElement);
        }
        bool Offer(string command) => sq.Offer(("shared sq " + command).Split(' '));
        Receive("""{"t":"w","i":"me","nutDrops":{"v":2,"d":[{"s":1,"b":2,"kd":0,"p":[-3,0.125,7],"q":[0,0,0,1],"held":null}],"g":[]}}""");
        Assert.False(Offer("t 1 1"));
        Assert.False(Offer("p 1 2 -300 700 10 0 0 0"));
        Assert.True(Offer("t 1 2"));
        Assert.NotNull(sq.Next());
        Assert.Null(sq.Next());
        Assert.False(Offer("t 1 2"));
        Receive("""{"t":"sq","k":"ok","s":1,"b":3,"n":1}""");
        Assert.Contains("sq-reply\t1\tt\t1\t2\tpending", sq.Rows());
        now += 6001;
        Assert.Contains("sq-reply\t1\tt\t1\t2\ttimeout", sq.Rows());
        Assert.True(Offer("t 1 2"));
        Assert.NotNull(sq.Next());
        Receive("""{"t":"sq","k":"ok","s":1,"b":2,"n":1}""");
        Assert.DoesNotContain("sq-held\t1\t2", sq.Rows());
        Receive("""{"t":"sq","k":"ok","s":1,"b":2,"n":2}""");
        Assert.Contains("sq-held\t1\t2", sq.Rows());
        Assert.False(Offer("p 1 2 -300 NaN 10 0 0 0"));
        Assert.True(Offer("p 1 2 -300 700 10 0 0 0"));
        Assert.NotNull(sq.Next());
        Receive("""{"t":"sq","k":"no","s":1,"b":2,"n":3}""");
        Assert.Contains("sq-held\t1\t2", sq.Rows());
        Receive("""{"t":"sq","k":"F","s":1,"b":2,"i":"me","an":3}""");
        Assert.Contains("sq-fed\t1\t2\t3", sq.Rows());
        Assert.DoesNotContain("sq-held\t1\t2", sq.Rows());
        Receive("""{"t":"w","i":"again"}""");
        Assert.Single(sq.Rows());
    }

    // #2947: alone near the squirrels the Windows player leads silently; its baked squirrel takes the nut from its hand and
    // the launcher tells the room as the web's solo SquirrelSync.feed does ('f' to itself); the room's 'F' completes it.
    [Fact]
    public void SharedSquirrelsSoloLeaderFeedsItsOwnHeldNut()
    {
        long now = 0;
        var sq = new SharedSquirrels { Clock = () => now };
        void Receive(string json)
        {
            using var doc = JsonDocument.Parse(json);
            sq.Receive(doc.RootElement.GetProperty("t").GetString()!, doc.RootElement);
        }
        bool Offer(string command) => sq.Offer(("shared sq " + command).Split(' '));
        Receive("""{"t":"w","i":"me","nutDrops":{"v":2,"d":[{"s":1,"b":2,"kd":0,"p":[-3,0.125,7],"q":[0,0,0,1],"held":null}],"g":[]}}""");
        Assert.True(Offer("1"));
        Assert.Equal("""{"t":"sq","k":"on"}""", sq.Next());
        Assert.True(Offer("t 1 2"));
        Assert.NotNull(sq.Next());
        Receive("""{"t":"sq","k":"ok","s":1,"b":2,"n":1}""");
        Assert.Contains("sq-held\t1\t2", sq.Rows());
        Assert.False(Offer("f 1 2 3")); // not the leader (yet)
        Receive("""{"t":"sq","k":"L","lead":true,"n":0}""");
        Assert.False(Offer("f 1 3 3")); // not the nut in the hand
        Assert.False(Offer("f 1 2 10")); // no such squirrel
        Assert.True(Offer("f 1 2 3"));
        Assert.Equal("""{"t":"sq","k":"f","s":1,"b":2,"to":"me","an":3,"n":2}""", sq.Next());
        Assert.Contains("sq-reply\t2\tf\t1\t2\tpending", sq.Rows());
        Receive("""{"t":"sq","k":"F","an":3,"i":"me","s":1,"b":2}""");
        Assert.Contains("sq-reply\t2\tf\t1\t2\tok", sq.Rows());
        Assert.Contains("sq-fed\t1\t2\t3", sq.Rows());
        Assert.DoesNotContain("sq-held\t1\t2", sq.Rows());
        Assert.False(Offer("f 1 2 3")); // nothing in the hand any more
    }

    [Fact]
    public void SharedSquirrelsCanRecoverReceiptsFromCompleteRoomSnapshots()
    {
        var sq = new SharedSquirrels();
        void Drops(string owner, int n, string tail = "")
        {
            using var doc = JsonDocument.Parse($$$"""{"k":"D","v":2,"d":[{"s":0,"b":1,"kd":1,"p":[0,0,0],"q":[0,0,0,1],"held":{{{owner}}},"last":{"i":"me","n":{{{n}}}}}{{{tail}}}],"g":[]}""");
            sq.Receive("sq", doc.RootElement);
        }
        using var welcome = JsonDocument.Parse("""{"i":"me"}""");
        sq.Receive("w", welcome.RootElement);
        Drops("null", 0);
        Assert.True(sq.Offer("shared sq t 0 1".Split(' ')));
        Assert.NotNull(sq.Next());
        Drops("\"me\"", 0, ",null");
        Assert.DoesNotContain("sq-held\t0\t1", sq.Rows());
        Drops("\"me\"", 0);
        Assert.Contains("sq-held\t0\t1", sq.Rows());
        Assert.True(sq.Offer("shared sq p 0 1 0 0 0 0 0 0".Split(' ')));
        Assert.NotNull(sq.Next());
        Drops("null", 1);
        Assert.Contains("sq-held\t0\t1", sq.Rows());
        Drops("null", 2);
        Assert.Contains("sq-reply\t2\tp\t0\t1\tok", sq.Rows());
        Assert.DoesNotContain("sq-held\t0\t1", sq.Rows());
    }

    // A web leader (tools/unreal-engine/tests/squirrel-web-client.mjs: the web's own SquirrelSync) and the Windows launcher in
    // one private local Worker (cloudflare/dev.mjs on a loopback port): the Windows player joins late and follows; first
    // near and alone it leads silently, yields to a web player who comes later and follows them; and after a reconnection.
    [Fact]
    public async Task WindowsFollowsTheWebSquirrelLeaderThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-squirrels-");
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        var webs = new List<Process>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var seen = new List<string>();
            var clock = Stopwatch.StartNew();
            (Process, System.Collections.Concurrent.ConcurrentQueue<JsonElement>) Web()
            {
                var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardInput = true,
                    StandardOutputEncoding = new System.Text.UTF8Encoding(false), StandardInputEncoding = new System.Text.UTF8Encoding(false) };
                info.ArgumentList.Add("tools/unreal-engine/tests/squirrel-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString());
                var p = Process.Start(info)!;
                webs.Add(p);
                var inbox = new System.Collections.Concurrent.ConcurrentQueue<JsonElement>();
                p.OutputDataReceived += (_, e) => {
                    if (string.IsNullOrEmpty(e.Data)) return;
                    lock (seen) seen.Add($"{clock.ElapsedMilliseconds}ms {e.Data}");
                    using var doc = JsonDocument.Parse(e.Data); inbox.Enqueue(doc.RootElement.Clone());
                };
                p.BeginOutputReadLine();
                return (p, inbox);
            }
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string last = "";
            string[] nuts = [];
            string[]? Sq()
            {
                try {
                    using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                    nuts = rows.Where(r => r.StartsWith("sq-")).ToArray();
                    last = string.Join(" | ", rows.Where(r => r.StartsWith("sq") || r.StartsWith("1\t")));
                    return rows.FirstOrDefault(r => r.StartsWith("sq\t", StringComparison.Ordinal))?.Split('\t');
                } catch (FileNotFoundException) { return null; }
            }
            string Fail() { lock (seen) return $"{clock.ElapsedMilliseconds}ms Last rows: {last}; web: {string.Join(" ", seen)}"; }
            async Task<string[]> Row(Func<string[], bool> ready, string? command = null)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(Fail());
                    await Sync(bridge, command ?? Frame());
                    command = null;
                    if (Sq() is { } row && ready(row)) return row;
                    await Task.Delay(60, CancellationToken.None);
                }
            }
            string? reporting = null; // #3350: the game's report of its squirrels, sent every other frame while set
            int beat = 0;
            async Task<JsonElement> Heard(System.Collections.Concurrent.ConcurrentQueue<JsonElement> inbox, Func<JsonElement, bool> want)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(Fail());
                    while (inbox.TryDequeue(out var m)) if (want(m)) return m;
                    await Sync(bridge, reporting != null && beat++ % 2 == 0 ? reporting : Frame());
                    await Task.Delay(40, CancellationToken.None);
                }
            }
            static bool Ev(JsonElement m, string ev) => m.GetProperty("ev").GetString() == ev;
            static bool Leads(JsonElement m, int n) => Ev(m, "L") && m.GetProperty("lead").GetBoolean() && m.GetProperty("n").GetInt32() == n;
            string Cell(double v) => (Math.Round(v, 2) + 0.0).ToString("0.##", CultureInfo.InvariantCulture);
            bool Shows(string[] r, int animal, double[] pose) =>
                r[1] == "1" && r[4 + 7 * animal + 5] == Cell(pose[5]) && Math.Abs(double.Parse(r[4 + 7 * animal + 2], CultureInfo.InvariantCulture) - pose[2]) < .5
                && Math.Abs(double.Parse(r[4 + 7 * animal], CultureInfo.InvariantCulture) - pose[0]) < 2;

            // 1. A web player near the squirrels leads alone; one squirrel climbs a trunk (state up, nose up).
            var (web, inbox) = Web();
            await Heard(inbox, m => Ev(m, "welcome"));
            web.StandardInput.WriteLine("pose 3 20 4.5 -30 1 1.3 0 0 up");
            web.StandardInput.WriteLine("near 1");
            await Heard(inbox, m => Leads(m, 0));
            // 2. The Windows player connects late and comes near: it follows, the web player now leads for somebody.
            var climbing = SharedSquirrels.Unreal(3, 20, 4.5, -30, 1, 1.3, 0, 0, 3);
            await Row(r => r[3] == "1", "shared\tsq\t1");
            await Heard(inbox, m => Leads(m, 1));
            var row = await Row(r => Shows(r, 3, climbing));
            Assert.Equal("0", row[2]);
            // ... and the squirrel runs off along the ground (the leader's next snapshots)
            web.StandardInput.WriteLine("pose 3 22 0 -30 1.5 0 0 1.2 flee");
            await Row(r => Shows(r, 3, SharedSquirrels.Unreal(3, 22, 0, -30, 1.5, 0, 0, 1.2, 9)) && Math.Abs(double.Parse(r[4 + 21 + 6], CultureInfo.InvariantCulture) - 1.2 * 1.1) < .01);
            // 3. Away from the squirrels: off, the baked day again; the web player leads alone.
            await Sync(bridge, "shared\tsq\t0");
            await Row(r => r[1] == "0" && r[3] == "0");
            await Heard(inbox, m => Leads(m, 0));
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
            // 4. Near and alone the Windows player leads silently (its baked day); a web player comes later and follows:
            // #3350: the Windows player leads it with the squirrels its game reports, and the web player adopts them (the
            // round trip: the web's pose shows in Unreal as the game reported it). When the game stops reporting, the
            // Windows player yields, the web player leads and the Windows player follows it after the yield's wait.
            await Row(r => r[2] == "1" && r[3] == "1", "shared\tsq\t1");
            (web, inbox) = Web();
            await Heard(inbox, m => Ev(m, "welcome"));
            web.StandardInput.WriteLine("pose 5 -12 0.3 40 -0.4 0 0.5 0 search");
            web.StandardInput.WriteLine("near 1");
            await Heard(inbox, m => Ev(m, "L") && !m.GetProperty("lead").GetBoolean());
            double[] climb = [1000, -2000, 350, 30, -70, 3, 1, 0, 5], eat = [-150, 720, 6, 170, -40, 4, 1, 1, 2];
            // (#3350: and its own nuts: one path spot by the web player, sent to the follower as the leader's 'n')
            await Sync(bridge, "shared\tsq\tnf\t1\t1\t-450\t725\t0");
            reporting = Report((1, climb), (4, eat));
            var lying = (await Heard(inbox, m => Ev(m, "n") && m.GetProperty("v").GetArrayLength() >= 4)).GetProperty("v");
            Assert.Equal([-450, 725], new[] { lying[1].GetInt32(), lying[2].GetInt32() });
            Assert.Equal(0, lying[0].GetInt32() & 63);
            await Sync(bridge, "shared\tsq\tnf\t0\t1\t-450\t725\t0"); // (out of season again: the rest of the test has the web's nuts)
            var adopted = (await Heard(inbox, m => Ev(m, "s") && m.GetProperty("a")[1].ValueKind == JsonValueKind.Array)).GetProperty("a");
            Assert.Equal(JsonValueKind.Null, adopted[0].ValueKind);
            foreach (var (animal, pose) in new[] { (1, climb), (4, eat) })
            {
                var q = adopted[animal].EnumerateArray().Select(v => v.GetDouble()).ToArray();
                var shown = SharedSquirrels.Unreal(animal, q[0], q[1], q[2], q[3], q[4], q[5], q[6], (int)q[7]);
                for (int i = 0; i < 3; i++) Assert.InRange(Math.Abs(shown[i] - pose[i]), 0, 1.5);
                Assert.InRange(Math.Abs(Math.IEEERemainder(shown[3] - pose[3], 360)), 0, 1);
                Assert.InRange(Math.Abs(shown[4] - pose[4]), 0, 1);
                Assert.Equal(pose[5], shown[5]);
            }
            reporting = null;
            await Heard(inbox, m => Leads(m, 0));
            var sitting = SharedSquirrels.Unreal(5, -12, .3, 40, -.4, 0, .5, 0, 5);
            await Heard(inbox, m => Leads(m, 1));
            row = await Row(r => Shows(r, 5, sitting));
            Assert.Equal(Cell(sitting[4]), row[4 + 35 + 4]); // sitting up: the nose-up roll
            // The web's NutField, the room's take and the persistent drop, with its precise height.
            const string dropped = "sq-nut\t2\t7\t1\t-400\t750\t12.3\t0\t0\t0";
            web.StandardInput.WriteLine("nut");
            await Row(r => r[1] == "1" && nuts.Contains("sq-nut\t2\t7\t1\t-425\t700"));
            web.StandardInput.WriteLine("take");
            Assert.True((await Heard(inbox, m => Ev(m, "take"))).GetProperty("ok").GetBoolean());
            await Row(r => r[1] == "1" && nuts.Length == 0);
            web.StandardInput.WriteLine("put");
            Assert.True((await Heard(inbox, m => Ev(m, "put"))).GetProperty("ok").GetBoolean());
            await Row(_ => nuts.Contains(dropped));
            // The launcher takes the web drop, then returns it at the same pose for the reconnect check.
            await Row(_ => nuts.Contains("sq-held\t2\t7") && !nuts.Contains(dropped), "shared\tsq\tt\t2\t7");
            await Row(_ => nuts.Contains("sq-reply\t2\tp\t2\t7\tok") && nuts.Contains(dropped),
                "shared\tsq\tp\t2\t7\t-400\t750\t12.3\t0\t0\t0");
            // 5. The Windows player reconnects: a new welcome, 'on' again, and the room's last snapshot at once.
            await Sync(bridge, "away");
            await Until(() => Sync(bridge, "away", "Shared"), r => !r.Any(s => s.StartsWith("sq\t")), ct);
            await Row(r => Shows(r, 5, sitting) && nuts.Contains(dropped));
            web.StandardInput.WriteLine("take");
            Assert.True((await Heard(inbox, m => Ev(m, "take"))).GetProperty("ok").GetBoolean());
            await Row(r => r[1] == "1" && nuts.Length == 0);
            web.StandardInput.WriteLine("feed");
            Assert.Equal(3, (await Heard(inbox, m => Ev(m, "fed"))).GetProperty("an").GetInt32());
            await Row(_ => nuts.SequenceEqual(["sq-carry\t3\tpaws"]));
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
            // 6. The leader is gone: within SQUIRRELS.sync.follow s the Windows player plays its baked day again.
            await Row(r => r[1] == "0");
        }
        finally
        {
            foreach (var p in webs) if (!p.HasExited) p.Kill(entireProcessTree: true);
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
