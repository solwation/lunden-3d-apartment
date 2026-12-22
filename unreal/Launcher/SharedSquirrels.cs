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
// #2947: shared nuts. The room confirms takes and puts. A feed comes from the leader: the web leader, or a Windows player
// alone near the squirrels (the silent solo leader), whose baked squirrel takes the nut from its hand (squirrel_feed.py:
// `shared sq f slot born animal`, the room's 'f' { s, b, to, an }; its committed 'F' completes the request).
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

    sealed record Request(int Id, string Action, int Slot, int Born, string Wire, long At);
    int serial;
    string own = "", result = "";
    Request? request;
    bool sent;
    (int Slot, int Born)? held;
    string? fed;

    internal void Reset()
    {
        on = lead = yieldNow = false;
        own = result = "";
        request = null;
        held = null;
        fed = null;
        Array.Clear(poses);
        Array.Clear(ground);
        Array.Clear(drops);
        Array.Clear(floors);
        Array.Clear(taken);
        lastSnap = yieldUntil = long.MinValue / 2;
    }

    // One nut in hand at most. Keep the last receipt for the game across snapshot rewrites.
    internal bool Offer(string[] f)
    {
        if (f.Length == 3 && f[2] is "1" or "0")
        {
            wanted = f[2] == "1";
            return true;
        }
        if (!(f.Length == 5 && f[2] == "t" || f.Length == 11 && f[2] == "p" || f.Length == 6 && f[2] == "f") ||
            !int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out int s) || s >= MaxNuts ||
            !int.TryParse(f[4], NumberStyles.None, CultureInfo.InvariantCulture, out int b) || b > 1_000_000_000 ||
            own.Length == 0 || Pending) return false;
        int n = serial >= 1_000_000_000 ? 1 : serial + 1;
        string wire;
        if (f[2] == "t")
        {
            var nut = drops[s] ?? (Following ? ground[s] : null);
            if (held != null || nut?.Row == null || nut.Born != b) return false;
            wire = JsonSerializer.Serialize(new { t = "sq", k = "t", s, b, n });
        }
        else if (f[2] == "f")
        {
            // the room takes a feed only from its leader, for a nut the feeder holds
            if (!lead || !on || held != (s, b) ||
                !int.TryParse(f[5], NumberStyles.None, CultureInfo.InvariantCulture, out int an) || an >= Animals.Length) return false;
            wire = JsonSerializer.Serialize(new { t = "sq", k = "f", s, b, to = own, an, n });
        }
        else
        {
            if (held != (s, b)) return false;
            var v = new double[6];
            for (int j = 0; j < v.Length; j++)
                if (!double.TryParse(f[5 + j], NumberStyles.Float, CultureInfo.InvariantCulture, out v[j]) ||
                    !double.IsFinite(v[j]) || Math.Abs(v[j]) > (j < 3 ? 500000 : 3600)) return false;
            var p = ThingSpace.WebPlace(v[0], v[1], v[2]);
            var q = ThingSpace.WebTurn(v[3], v[4], v[5]);
            wire = JsonSerializer.Serialize(new { t = "sq", k = "p", s, b, n, p, q, x = p[0], z = p[2] });
        }
        serial = n;
        request = new(n, f[2], s, b, wire, Clock());
        result = "pending";
        sent = false;
        fed = null;
        return true;
    }

    bool Pending => result == "pending" && request != null && Clock() - request.At < 6000;

    void Reply(JsonElement m, bool accepted)
    {
        if (!sent || request is not { } r || result != "pending" ||
            !Identity(m, out int s, out int b) || (s, b) != (r.Slot, r.Born) ||
            !m.TryGetProperty("n", out var n) || !Integer(n, r.Id, r.Id, out _)) return;
        Complete(r, m, accepted);
    }

    void Complete(Request r, JsonElement m, bool accepted)
    {
        result = accepted ? "ok" : "no";
        if (!accepted) return;
        if (r.Action == "t")
        {
            held = (r.Slot, r.Born);
            ChangeNut("g", m);
        }
        else held = null;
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
        if (!sent && Pending)
        {
            sent = true;
            return request!.Wire;
        }
        return null;
    }

    internal void Receive(string kind, JsonElement m)
    {
        if (kind == "w")
        {
            Reset();
            if (m.TryGetProperty("i", out var i) && i.ValueKind == JsonValueKind.String) own = i.GetString()!;
            if (m.TryGetProperty("nutDrops", out var welcome)) ReadDrops(welcome);
            return;
        }
        if (kind != "sq" || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        switch (k.GetString())
        {
            case "ok": case "no":
                Reply(m, k.GetString() == "ok");
                break;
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
        JsonElement? receipt = null;
        foreach (var item in d.EnumerateArray())
        {
            if (!Identity(item, out int slot, out int born) || next[slot] != null ||
                !item.TryGetProperty("kd", out var k) || !Integer(k, 0, 1, out int kind) ||
                !item.TryGetProperty("p", out var p) || !Point(p, 3, 5000, out var place) ||
                !item.TryGetProperty("q", out var q) || !Point(q, 4, 1.01, out var turn) ||
                Math.Abs(Math.Sqrt(turn.Sum(x => x * x)) - 1) > .01 ||
                !item.TryGetProperty("held", out var held) || held.ValueKind is not (JsonValueKind.String or JsonValueKind.Null)) return;
            if (limits[slot] >= born) continue;
            // SquirrelSync also accepts the room's authoritative D if the direct receipt was lost.
            if (sent && result == "pending" && request is { } r && (slot, born) == (r.Slot, r.Born) &&
                (r.Action == "t" ? held.GetString() == own :
                    held.ValueKind == JsonValueKind.Null && item.TryGetProperty("last", out var last) && last.ValueKind == JsonValueKind.Object &&
                    last.TryGetProperty("i", out var who) && who.ValueKind == JsonValueKind.String && who.GetString() == own &&
                    last.TryGetProperty("n", out var id) && Integer(id, r.Id, r.Id, out _)))
                receipt = item;
            string pose = string.Join('\t', ThingSpace.UnrealPose(place, turn).Select(N));
            next[slot] = new(born, held.ValueKind == JsonValueKind.String ? null :
                FormattableString.Invariant($"sq-nut\t{slot}\t{born}\t{kind}\t{pose}"));
        }
        drops = next;
        if (receipt is { } confirmed) Complete(request!, confirmed, true);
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
        if (action == "F")
        {
            floors[slot] = Math.Max(floors[slot] ?? -1, born);
            if (held == (slot, born) && m.TryGetProperty("i", out var i) && i.ValueKind == JsonValueKind.String &&
                i.GetString() == own && m.TryGetProperty("an", out var an) && Integer(an, 0, Animals.Length - 1, out int animal))
            {
                held = null;
                fed = FormattableString.Invariant($"sq-fed\t{slot}\t{born}\t{animal}");
                if (result == "pending") result = request is { Action: "f" } r && (r.Slot, r.Born) == (slot, born) ? "ok" : "no";
            }
        }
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
        if (request is { } r)
        {
            string status = result == "pending" && !Pending ? "timeout" : result;
            yield return FormattableString.Invariant($"sq-reply\t{r.Id}\t{r.Action}\t{r.Slot}\t{r.Born}\t{status}");
        }
        if (held is { } h) yield return FormattableString.Invariant($"sq-held\t{h.Slot}\t{h.Born}");
        if (fed != null) yield return fed;
        if (follow)
            for (int i = 0; i < poses.Length; i++)
                if (poses[i] is { HasNut: true } p)
                    yield return FormattableString.Invariant($"sq-carry\t{i}\t{(States[p.State] == "eat" ? "paws" : "mouth")}");
        for (int i = 0; i < MaxNuts; i++)
            if ((drops[i] ?? (follow ? ground[i] : null))?.Row is { } row) yield return row;
    }
}
