using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #2946: the web's shared squirrels (#1686/#1780: src/squirrelsync.js SquirrelSync, room cloudflare/squirrels.js, messages
// { t: 'sq', k }). The room picks ONE leader among the players near the squirrels (the earliest to arrive) and relays its
// animal poses ('s', every SQUIRRELS.sync.every s: 10 entries, 9 numbers each or null) to the others, who glide to them.
// The Windows game plays a baked day (#2663) and does not simulate the brains, so it only follows:
//   - the game says whether its player is near a squirrel (`shared sq 1|0`, SQUIRRELS.sync.enter/leave with hysteresis,
//     decided by the game); near and connected the launcher tells the room 'on', otherwise 'off' (also again after a new
//     welcome: the room forgets the connection's flag);
//   - told it leads with somebody else present ('L' lead, n > 0), it yields: 'off' (the room makes the next earliest player
//     the leader) and 'on' again after YieldMs, so it comes back as the newest player and follows. A Windows leader would
//     send nothing and leave web followers without poses. Alone (n 0) it stays the silent solo leader, as a web solo visitor.
//   - a follower adopts each 's' as SquirrelSync.adopt does (the velocity from the last pose, capped, for the glide's dead
//     reckoning, max 0.6 s) and writes one row:
//       sq follow lead on + 10 x (x y z yaw roll clip rate)
//     follow 1 while a snapshot came within SQUIRRELS.sync.follow s (else the game plays its baked day again), and per
//     animal the pose squirrels.js `pose` would show in Unreal cm and degrees (the haunch, the actor's yaw, the nose-up roll,
//     the clip index of export-squirrels.js SQUIRREL_CLIPS and its rate), or seven `-` for an animal never in a snapshot.
// #2947: separate read-only rows for the leader's nuts and the room's persistent drops. No local take, put or feed.
internal sealed class SharedSquirrels
{
    // src/config.js SQUIRRELS.animals: each look's scale and speed (SharedSquirrelsTests checks them against the web's config)
    internal static readonly (double Scale, double Speed)[] Animals =
        [(1.25, 1), (1, 1.15), (.92, 1.3), (1.08, 1.1), (.95, 1.05), (1.05, 1), (1.1, 1.1), (1, 1.15), (.98, 1.2), (1.02, 1.05)];
    internal const double FollowSeconds = 3; // SQUIRRELS.sync.follow
    internal const int MaxNuts = 20, MaxDrops = 18; // SQUIRRELS.maxNuts, NUT_DROPS.max
    const double Haunch = .065; // src/squirrels.js HAUNCH (m)
    internal const long YieldMs = 3000, MaxYieldMs = 60_000;
    // src/squirrelsync.js STATES (the wire's state index)
    internal static readonly string[] States = ["perch", "leap", "down", "up", "forage", "search", "fetch", "eat", "toTree", "flee", "approach", "take"];
    internal const int Idle = 0, Run = 1, Climb = 3, Eat = 4; // export-squirrels.js SQUIRREL_CLIPS: idle, run, flick, climb, eat

    sealed record Pose(double X, double Y, double Z, double Yaw, double Pitch, double Rise, double Run, int State, bool HasNut, double Vx, double Vz, long At);

    readonly Pose?[] poses = new Pose?[Animals.Length];
    // A held drop still occupies a slot but has no visible row. Store the converted cells once per change.
    sealed record Nut(int Born, string? Row);
    Nut?[] ground = new Nut?[MaxNuts], drops = new Nut?[MaxNuts];
    readonly int?[] floors = new int?[MaxNuts], taken = new int?[MaxNuts];
    bool wanted, on, lead, yieldNow;
    long lastSnap = long.MinValue / 2, yieldUntil = long.MinValue / 2, lastYield = long.MinValue / 2, backoff = YieldMs;
    internal Func<long> Clock = () => Environment.TickCount64; // (tests)

    internal void Reset()
    {
        on = lead = yieldNow = false;
        Array.Clear(poses);
        Array.Clear(ground);
        Array.Clear(drops);
        Array.Clear(floors);
        Array.Clear(taken);
        lastSnap = yieldUntil = long.MinValue / 2;
    }

    /// <summary>`shared sq 1|0`: whether the game's player is near the squirrels. Nothing is queued: Next tells the room.</summary>
    internal bool Offer(string[] f)
    {
        if (f.Length != 3 || f[2] is not ("1" or "0")) return false;
        wanted = f[2] == "1";
        return true;
    }

    /// <summary>The room's next squirrel message from us, if one is due.</summary>
    internal string? Next()
    {
        long now = Clock();
        if (on && (!wanted || yieldNow))
        {
            on = lead = false;
            Array.Clear(ground);
            Array.Clear(taken);
            if (yieldNow)
            {
                // two Windows players alone would hand the lead back and forth: each yield soon after the last waits longer
                backoff = now - lastYield < 30_000 ? Math.Min(MaxYieldMs, backoff * 2) : YieldMs;
                lastYield = now;
                yieldUntil = now + backoff;
                yieldNow = false;
            }
            return """{"t":"sq","k":"off"}""";
        }
        if (wanted && !on && now >= yieldUntil)
        {
            on = true;
            return """{"t":"sq","k":"on"}""";
        }
        return null;
    }

    internal void Receive(string kind, JsonElement m)
    {
        if (kind == "w")
        {
            Reset();
            if (m.TryGetProperty("nutDrops", out var welcome)) ReadDrops(welcome);
            return;
        }
        if (kind != "sq" || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        switch (k.GetString())
        {
            case "L":
                bool off = m.TryGetProperty("off", out var o) && o.ValueKind == JsonValueKind.True;
                lead = !off && m.TryGetProperty("lead", out var l) && l.ValueKind == JsonValueKind.True;
                if (lead && on && m.TryGetProperty("n", out var n) && n.ValueKind == JsonValueKind.Number && n.TryGetInt32(out int others) && others > 0)
                    yieldNow = true;
                break;
            case "s" when !lead && on && m.TryGetProperty("a", out var a) && a.ValueKind == JsonValueKind.Array && a.GetArrayLength() == Animals.Length:
                Adopt(a);
                break;
            case "n" when !lead && on:
                ReadGround(m);
                break;
            case "D":
                ReadDrops(m);
                break;
            case "g" when on && !lead:
            case "F":
            case "p" when on && !lead:
                ChangeNut(k.GetString()!, m);
                break;
        }
    }

    static bool Integer(JsonElement v, int lo, int hi, out int n)
    {
        n = 0;
        return v.ValueKind == JsonValueKind.Number && v.TryGetInt32(out n) && n >= lo && n <= hi;
    }

    static bool Point(JsonElement v, int size, double limit, out double[] values)
    {
        values = new double[size];
        if (v.ValueKind != JsonValueKind.Array || v.GetArrayLength() != size) return false;
        int i = 0;
        foreach (var e in v.EnumerateArray())
        {
            if (e.ValueKind != JsonValueKind.Number || !e.TryGetDouble(out double x) || !double.IsFinite(x) || Math.Abs(x) > limit) return false;
            values[i++] = x;
        }
        return true;
    }

    static bool Identity(JsonElement m, out int slot, out int born)
    {
        slot = born = 0;
        return m.ValueKind == JsonValueKind.Object && m.TryGetProperty("s", out var s) && Integer(s, 0, MaxNuts - 1, out slot)
            && m.TryGetProperty("b", out var b) && Integer(b, 0, 1_000_000_000, out born);
    }

    static Nut Ground(int slot, int born, int kind, double x, double y) =>
        new(born, FormattableString.Invariant($"sq-nut\t{slot}\t{born}\t{kind}\t{N(x)}\t{N(y)}"));

    // encodeNuts: complete list of ordinary nuts. The relay can forward a stale leader list unchanged.
    void ReadGround(JsonElement m)
    {
        if (!m.TryGetProperty("v", out var v) || v.ValueKind != JsonValueKind.Array ||
            v.GetArrayLength() % 4 != 0 || v.GetArrayLength() > MaxNuts * 4) return;
        var next = new Nut?[MaxNuts];
        for (int i = 0; i < v.GetArrayLength(); i += 4)
        {
            if (!Integer(v[i], 0, 127, out int packed) || (packed & 63) >= MaxNuts ||
                !Integer(v[i + 1], -500000, 500000, out int x) || !Integer(v[i + 2], -500000, 500000, out int y) ||
                !Integer(v[i + 3], 0, 1_000_000_000, out int born)) return;
            int slot = packed & 63;
            if (drops[slot] == null && taken[slot] != born && !(floors[slot] >= born))
                next[slot] = Ground(slot, born, packed >> 6, x, y);
        }
        ground = next;
    }

    // RoomSquirrels.dropSnapshot is global, including on welcome and outside the follower range.
    // Validate the entire snapshot before replacing any slots or advancing a generation floor.
    void ReadDrops(JsonElement m)
    {
        if (m.ValueKind != JsonValueKind.Object || !m.TryGetProperty("v", out var v) || !Integer(v, 2, 2, out _) ||
            !m.TryGetProperty("d", out var d) || d.ValueKind != JsonValueKind.Array || d.GetArrayLength() > MaxDrops ||
            !m.TryGetProperty("g", out var g) || g.ValueKind != JsonValueKind.Array || g.GetArrayLength() > MaxNuts) return;
        var next = new Nut?[MaxNuts];
        var limits = (int?[])floors.Clone();
        foreach (var pair in g.EnumerateArray())
        {
            if (pair.ValueKind != JsonValueKind.Array || pair.GetArrayLength() != 2 ||
                !Integer(pair[0], 0, MaxNuts - 1, out int slot) || !Integer(pair[1], 0, 1_000_000_000, out int born)) return;
            limits[slot] = Math.Max(limits[slot] ?? -1, born);
        }
        foreach (var item in d.EnumerateArray())
        {
            if (!Identity(item, out int slot, out int born) || next[slot] != null ||
                !item.TryGetProperty("kd", out var k) || !Integer(k, 0, 1, out int kind) ||
                !item.TryGetProperty("p", out var p) || !Point(p, 3, 5000, out var place) ||
                !item.TryGetProperty("q", out var q) || !Point(q, 4, 1.01, out var turn) ||
                Math.Abs(Math.Sqrt(turn.Sum(x => x * x)) - 1) > .01 ||
                !item.TryGetProperty("held", out var held) || held.ValueKind is not (JsonValueKind.String or JsonValueKind.Null)) return;
            if (limits[slot] >= born) continue;
            string pose = string.Join('\t', ThingSpace.UnrealPose(place, turn).Select(N));
            next[slot] = new(born, held.ValueKind == JsonValueKind.String ? null :
                FormattableString.Invariant($"sq-nut\t{slot}\t{born}\t{kind}\t{pose}"));
        }
        drops = next;
        for (int i = 0; i < MaxNuts; i++)
        {
            floors[i] = limits[i];
            if (drops[i] != null || ground[i]?.Born <= floors[i]) ground[i] = null;
        }
    }

    void ChangeNut(string action, JsonElement m)
    {
        if (!Identity(m, out int slot, out int born)) return;
        if (action == "p")
        {
            // A 3D put comes after the authoritative D. Legacy puts have only web x,z in metres.
            if (m.TryGetProperty("p", out _) || drops[slot] != null || floors[slot] >= born || ground[slot]?.Born > born ||
                !m.TryGetProperty("kd", out var k) || !Integer(k, 0, 1, out int kind) ||
                !m.TryGetProperty("x", out var x) || x.ValueKind != JsonValueKind.Number || !x.TryGetDouble(out double wx) || Math.Abs(wx) > 5000 ||
                !m.TryGetProperty("z", out var z) || z.ValueKind != JsonValueKind.Number || !z.TryGetDouble(out double wz) || Math.Abs(wz) > 5000) return;
            taken[slot] = null;
            ground[slot] = Ground(slot, born, kind, wx * 100, wz * 100);
            return;
        }
        if (action == "F") floors[slot] = Math.Max(floors[slot] ?? -1, born);
        else taken[slot] = born;
        if (ground[slot]?.Born == born) ground[slot] = null;
        if (drops[slot]?.Born == born) drops[slot] = action == "F" ? null : new(born, null);
    }

    // src/squirrelsync.js adopt: null keeps the animal's last pose; the velocity comes from the last pose (capped at 8 m/s,
    // its time span held to 0.2-1.5 s) unless the animal jumped 12 m or more.
    void Adopt(JsonElement list)
    {
        long now = Clock();
        var fresh = new Pose?[Animals.Length];
        int i = 0;
        foreach (var q in list.EnumerateArray())
        {
            int at = i++;
            if (q.ValueKind == JsonValueKind.Null) continue;
            if (q.ValueKind != JsonValueKind.Array || q.GetArrayLength() != 9) return;
            var v = new double[9];
            int c = 0;
            foreach (var item in q.EnumerateArray())
                if (item.ValueKind != JsonValueKind.Number || !item.TryGetDouble(out v[c]) || !double.IsFinite(v[c++]) || Math.Abs(v[c - 1]) > 5000) return;
            if (v[7] < 0 || v[7] >= States.Length || v[7] != Math.Floor(v[7]) || v[8] is not (0 or 1)) return;
            double vx = 0, vz = 0;
            if (poses[at] is { } prev && Math.Sqrt((v[0] - prev.X) * (v[0] - prev.X) + (v[2] - prev.Z) * (v[2] - prev.Z)) < 12)
            {
                double dt = Math.Clamp((now - prev.At) / 1000.0, .2, 1.5);
                vx = Math.Clamp((v[0] - prev.X) / dt, -8, 8); vz = Math.Clamp((v[2] - prev.Z) / dt, -8, 8);
            }
            fresh[at] = new(v[0], v[1], v[2], v[3], v[4], v[5], v[6], (int)v[7], v[8] == 1, vx, vz, now);
        }
        for (int a = 0; a < fresh.Length; a++) if (fresh[a] != null) poses[a] = fresh[a];
        lastSnap = now;
    }

    internal bool Following => !lead && on && Clock() - lastSnap < FollowSeconds * 1000;

    static string N(double v) => (Math.Round(v, 2) + 0.0).ToString("0.##", CultureInfo.InvariantCulture);

    /// <summary>squirrels.js pose for a follower's animal, in Unreal cm and degrees (export-squirrels.js poseOf / clipOf,
    /// squirrels.py's actor yaw = Unreal yaw - 90 = -rotation.y).</summary>
    internal static double[] Unreal(int animal, double x, double y, double z, double yaw, double pitch, double rise, double run, int state)
    {
        var (scale, speed) = Animals[animal];
        double back = Haunch * scale, cp = Math.Cos(pitch), sp = Math.Sin(pitch);
        double px = x - Math.Sin(yaw) * cp * back, py = y - sp * back, pz = z - Math.Cos(yaw) * cp * back;
        string s = States[state];
        bool climbing = s is "up" or "down" && Math.Abs(pitch) > .9; // (squirrels.js isClimbing; 'limb' comes as 'up')
        int clip = s is "eat" or "take" ? Eat : climbing ? Climb : run > .05 ? Run : Idle;
        double rate = clip == Run ? Math.Max(.6, run * speed) : 1;
        double deg = Math.IEEERemainder(-yaw * 180 / Math.PI, 360);
        return [px * 100, pz * 100, py * 100, deg, -(pitch + rise * 1.05) * 180 / Math.PI, clip, rate];
    }

    internal IEnumerable<string> Rows()
    {
        long now = Clock();
        bool follow = Following;
        var cells = new List<string> { "sq", follow ? "1" : "0", lead ? "1" : "0", on ? "1" : "0" };
        for (int a = 0; a < poses.Length; a++)
        {
            if (poses[a] is not { } p) { cells.AddRange(Enumerable.Repeat("-", 7)); continue; }
            // dead reckoning as SquirrelSync.tick: the place the glide heads for is the last pose carried on for at most 0.6 s
            double age = Math.Min(.6, (now - p.At) / 1000.0);
            var pose = Unreal(a, p.X + p.Vx * age, p.Y, p.Z + p.Vz * age, p.Yaw, p.Pitch, p.Rise, p.Run, p.State);
            cells.AddRange(pose.Select(N));
        }
        yield return string.Join('\t', cells);
        if (follow)
            for (int i = 0; i < poses.Length; i++)
                if (poses[i] is { HasNut: true } p)
                    yield return FormattableString.Invariant($"sq-carry\t{i}\t{(States[p.State] == "eat" ? "paws" : "mouth")}");
        for (int i = 0; i < MaxNuts; i++)
            if ((drops[i] ?? (follow ? ground[i] : null))?.Row is { } row) yield return row;
    }
}
