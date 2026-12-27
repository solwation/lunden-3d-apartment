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
//   - #3350: told it leads with somebody else present ('L' lead, n > 0), it leads them with its own squirrels: the row's
//     lead cell is 2, the game reports every squirrel as it plays here (`shared sq s` + 10 x (x y z yaw roll clip rate
//     ground nearM), Unreal cm and degrees, clip -1 hidden in the drey or snow, ground 1 on the ground, nearM the nearest
//     player's distance in m; an empty cell for a squirrel not reported) and Next sends the web's 's' snapshot every
//     EveryMs (Web: squirrelsync.js encodeAnimal from the pose squirrels.js would show, snapshotAnimals' drawDist and
//     byte limit, nearest first), and once an empty 'n' (no nuts lying out: Unreal has no NutField of its own).
//     A game that reports nothing within ReportMs yields as before: 'off' (the room makes the next earliest player the
//     leader) and 'on' again after YieldMs, so it comes back as the newest player and follows.
//     Alone (n 0) it stays the silent solo leader, as a web solo visitor.
//   - a follower adopts each 's' as SquirrelSync.adopt does (the velocity from the last pose, capped, for the glide's dead
//     reckoning, max 0.6 s) and writes one row:
//       sq follow lead on + 10 x (x y z yaw roll clip rate)
//     follow 1 while a snapshot came within SQUIRRELS.sync.follow s (else the game plays its baked day again), and per
//     animal the pose squirrels.js `pose` would show in Unreal cm and degrees (the haunch, the actor's yaw, the nose-up roll,
//     the clip index of export-squirrels.js SQUIRREL_CLIPS and its rate), or seven `-` for an animal never in a snapshot.
// #3350: the player's own nuts (SquirrelNutField.cs, the web's NutField) while no web leader is followed: drawn by the same
// rows; a take, put or feed of one is the launcher's own when the player is not in the squirrels' room (not 'on'), and goes
// through the room as the web's leader does when it is (the take with the nut's place `h`, so the room knows the nut).
// Leading for others, Next sends the field's nuts lying out ('n', SquirrelSync.tick: when they changed, at most every
// NutEveryMs); the room's 't' / 'x' / 'p' / 'F' to the leader keep the field in step (somebody else holds it, its holder
// left, put down, fed), and a new lead's claims (`c`) are nuts other players hold.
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
    internal const long EveryMs = 500, ReportMs = 3000, NutEveryMs = 400; // (NutEveryMs: SQUIRRELS.sync.nutEvery) // SQUIRRELS.sync.every; #3350: a leader's game must report within this
    internal const int ReportCells = 9; // x y z yaw roll clip rate ground nearM
    const double DrawDist = 150; // SQUIRRELS.drawDist (m): snapshotAnimals leaves out an animal nobody is this near
    const int Bytes = 480; // SQUIRRELS.sync.bytes
    // src/squirrelsync.js STATES (the wire's state index)
    internal static readonly string[] States = ["perch", "leap", "down", "up", "forage", "search", "fetch", "eat", "toTree", "flee", "approach", "take"];
    internal const int Idle = 0, Run = 1, Climb = 3, Eat = 4; // export-squirrels.js SQUIRREL_CLIPS: idle, run, flick, climb, eat

    sealed record Pose(double X, double Y, double Z, double Yaw, double Pitch, double Rise, double Run, int State, bool HasNut, double Vx, double Vz, long At);

    readonly Pose?[] poses = new Pose?[Animals.Length];
    // A held drop still occupies a slot but has no visible row. Store the converted cells once per change.
    sealed record Nut(int Born, string? Row);
    Nut?[] ground = new Nut?[MaxNuts], drops = new Nut?[MaxNuts];
    readonly int?[] floors = new int?[MaxNuts], taken = new int?[MaxNuts];
    bool wanted, on, lead, yieldNow, nutsSent;
    int others;
    readonly double[]?[] reports = new double[]?[Animals.Length];
    long reportAt = long.MinValue / 2, leadAt = long.MinValue / 2, lastSent = long.MinValue / 2, nutSentAt = long.MinValue / 2;
    internal readonly SquirrelNutField Field = new(); // #3350: kept across welcomes (the game sends the places once)
    int nutVersion = -1;
    bool heldLocal; // the nut in the hand is the field's, taken without the room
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
        on = lead = yieldNow = nutsSent = heldLocal = false;
        for (int i = 0; i < MaxNuts; i++) if (Field.All[i].Held || Field.All[i].Other) Field.Remove(i, Clock());
        others = 0;
        Array.Clear(reports);
        reportAt = leadAt = lastSent = long.MinValue / 2;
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
        if ((f.Length == 3 || f.Length == 5) && f[2] is "1" or "0")
        {
            // (#3350: with the player's feet, the own nuts' bias)
            if (f.Length == 5)
            {
                if (!double.TryParse(f[3], NumberStyles.Float, CultureInfo.InvariantCulture, out double x) || !double.IsFinite(x) ||
                    !double.TryParse(f[4], NumberStyles.Float, CultureInfo.InvariantCulture, out double y) || !double.IsFinite(y)) return false;
                Field.Anchor(x, y);
            }
            wanted = f[2] == "1";
            return true;
        }
        if (f[2] == "nf") return Field.Offer(f, Clock()); // #3350
        if (f.Length == 3 + Animals.Length * ReportCells && f[2] == "s") return Report(f);
        if (!(f.Length == 5 && f[2] == "t" || f.Length == 11 && f[2] == "p" || f.Length == 6 && f[2] == "f") ||
            !int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out int s) || s >= MaxNuts ||
            !int.TryParse(f[4], NumberStyles.None, CultureInfo.InvariantCulture, out int b) || b > 1_000_000_000 ||
            own.Length == 0 || Pending) return false;
        int n = serial >= 1_000_000_000 ? 1 : serial + 1;
        string wire;
        if (f[2] == "t")
        {
            var nut = drops[s] ?? (Following ? ground[s] : null);
            if (held != null) return false;
            if (nut?.Row == null && !Following && drops[s] == null && Field.Lying(s, b) is { } mine)
            {
                // #3350: one of the player's own nuts: its own outside the squirrels' room, else the room's as the web's leader
                if (!(on && lead)) return Local(n, "t", s, b, () => { held = (s, b); heldLocal = true; mine.Held = true; });
                wire = JsonSerializer.Serialize(new { t = "sq", k = "t", s, b, n, h = new[] { mine.Kind, mine.X / 100, mine.Z / 100, mine.Y / 100 } });
            }
            else
            {
                if (nut?.Row == null || nut.Born != b) return false;
                wire = JsonSerializer.Serialize(new { t = "sq", k = "t", s, b, n });
            }
        }
        else if (f[2] == "f" && heldLocal && held == (s, b))
        {
            if (!int.TryParse(f[5], NumberStyles.None, CultureInfo.InvariantCulture, out int an) || an >= Animals.Length) return false;
            return Local(n, "f", s, b, () => // #3350: the player's own nut, no room to ask
            {
                held = null; heldLocal = false;
                fed = FormattableString.Invariant($"sq-fed\t{s}\t{b}\t{an}");
                Field.Remove(s, Clock());
            });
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
            if (heldLocal) // #3350: the player's own nut lies where it was put, for a whole life
                return Local(n, "p", s, b, () =>
                {
                    held = null; heldLocal = false;
                    Field.Put(s, b, Field.All[s].Kind, v[0], v[1], v[2], v, Clock());
                });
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

    /// <summary>#3350: a take, put or feed of the player's own nut, answered here at once (`sq-reply ... ok`).</summary>
    bool Local(int n, string action, int s, int b, Action apply)
    {
        serial = n;
        request = new(n, action, s, b, "", Clock());
        result = "ok";
        sent = true;
        fed = null;
        apply();
        return true;
    }

    /// <summary>#3350: the game's own squirrels as it plays them (`shared sq s` + 10 x ReportCells); an empty first cell: not
    /// reported. Taken only while the row asks for it (leading for somebody).</summary>
    bool Report(string[] f)
    {
        if (!LeadsOthers) return false;
        var next = new double[]?[Animals.Length];
        for (int a = 0; a < Animals.Length; a++)
        {
            int at = 3 + a * ReportCells;
            if (f[at].Length == 0) continue;
            var v = new double[ReportCells];
            for (int j = 0; j < ReportCells; j++)
                if (!double.TryParse(f[at + j], NumberStyles.Float, CultureInfo.InvariantCulture, out v[j]) || !double.IsFinite(v[j]) ||
                    Math.Abs(v[j]) > (j < 3 ? 500000 : 1e6)) return false;
            if (v[5] < -1 || v[5] > Eat || v[5] != Math.Floor(v[5])) return false;
            next[a] = v;
        }
        Array.Copy(next, reports, next.Length);
        reportAt = Clock();
        return true;
    }

    /// <summary>Leading the room's squirrels with somebody else near (the row's lead 2: the game reports).</summary>
    bool LeadsOthers => lead && on && others > 0;

    /// <summary>#3350: squirrelsync.js encodeAnimal for a reported pose: the inverse of Unreal (the brain's point HAUNCH ahead
    /// of the haunch along the body, the web's yaw, pitch and rise from the nose-up roll, run from the clip's rate) and the
    /// state squirrels.js pose would draw that clip from: eat; up / down on a trunk (nose up / down); a run along a limb
    /// 'up', on the ground 'forage'; still on a perch 'perch', on the ground sitting up 'search', else 'forage'; in the
    /// drey 'perch' (the web's 'nest' goes over the wire as 'perch').</summary>
    internal static double[] Web(int animal, double[] r)
    {
        var (scale, speed) = Animals[animal];
        double roll = -r[4] * Math.PI / 180, yaw = Math.IEEERemainder(-r[3] * Math.PI / 180, 2 * Math.PI);
        int clip = (int)r[5];
        bool ground = r[7] >= .5;
        double pitch = roll, rise = 0, run = 0;
        string state;
        if (clip == Climb) state = roll >= 0 ? "up" : "down";
        else if (clip == Run)
        {
            run = Math.Round(Math.Max(.1, r[6] / speed), 1);
            state = ground ? "forage" : "up";
            if (ground) pitch = 0;
        }
        else if (clip == Eat || clip >= 0 && ground)
        {
            rise = Math.Round(Math.Clamp(roll / 1.05, 0, 1), 1); // (the wire carries rise to 0.1: the rest goes in the pitch)
            pitch = roll - rise * 1.05;
            state = clip == Eat ? "eat" : rise > .5 ? "search" : "forage";
        }
        else state = "perch";
        double back = Haunch * scale, cp = Math.Cos(pitch), sp = Math.Sin(pitch);
        double x = r[0] / 100, y = r[2] / 100, z = r[1] / 100;
        return [x + Math.Sin(yaw) * cp * back, y + sp * back, z + Math.Cos(yaw) * cp * back, yaw, pitch, rise, run, Array.IndexOf(States, state), 0];
    }

    static string R(double v, int places) => (Math.Round(v, places) + 0.0).ToString(CultureInfo.InvariantCulture);

    /// <summary>squirrelsync.js snapshotAnimals over the reports: nearest first, none beyond DrawDist, within Bytes.</summary>
    internal string? Snapshot()
    {
        var cells = new string?[Animals.Length];
        int n = 0;
        foreach (int a in Enumerable.Range(0, Animals.Length).Where(a => reports[a] is { } r && r[8] <= DrawDist).OrderBy(a => reports[a]![8]))
        {
            var w = Web(a, reports[a]!);
            cells[a] = "[" + string.Join(',', w.Select((v, i) => i < 5 ? R(v, 2) : i < 7 ? R(v, 1) : R(v, 0))) + "]";
            if (Wire(cells).Length > Bytes) { cells[a] = null; break; }
            n++;
        }
        return n > 0 ? Wire(cells) : null;
        static string Wire(string?[] c) => "{\"t\":\"sq\",\"k\":\"s\",\"a\":[" + string.Join(',', c.Select(x => x ?? "null")) + "]}";
    }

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
            if (Field.Lying(r.Slot, r.Born) is { } mine) mine.Held = true; // #3350: the room let us take our own nut
        }
        else
        {
            held = null;
            if (Field.All[r.Slot] is { Held: true } mine && mine.Born == r.Born) Field.Remove(r.Slot, Clock()); // (put: a room drop now)
        }
    }

    /// <summary>The room's next squirrel message from us, if one is due.</summary>
    internal string? Next()
    {
        long now = Clock();
        if (!Following) Field.Update(now, i => drops[i] != null, i => floors[i]); // #3350
        if (on && (!wanted || yieldNow))
        {
            on = lead = false;
            others = 0;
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
        if (LeadsOthers)
        {
            // #3350: our squirrels for the others, while the game reports them; a game that does not yields as before
            if (now - Math.Max(reportAt, leadAt) > ReportMs)
            {
                yieldNow = true;
                return Next();
            }
            if (!nutsSent || Field.Version != nutVersion && now - nutSentAt >= NutEveryMs)
            {
                // #3350: our own nuts lying out (none out of season or before the game gave the places)
                nutsSent = true;
                nutVersion = Field.Version;
                nutSentAt = now;
                var v = Field.Encode();
                for (int i = v.Count - 4; i >= 0; i -= 4) if (drops[v[i] & 63] != null) v.RemoveRange(i, 4);
                return JsonSerializer.Serialize(new { t = "sq", k = "n", v });
            }
            if (now - lastSent >= EveryMs && now - reportAt <= ReportMs && Snapshot() is { } snapshot)
            {
                lastSent = now;
                return snapshot;
            }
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
                bool was = LeadsOthers;
                lead = !off && m.TryGetProperty("lead", out var l) && l.ValueKind == JsonValueKind.True;
                others = lead && m.TryGetProperty("n", out var n) && n.ValueKind == JsonValueKind.Number && n.TryGetInt32(out int count) ? Math.Max(0, count) : 0;
                if (lead && m.TryGetProperty("c", out var claims) && claims.ValueKind == JsonValueKind.Array)
                    foreach (var c in claims.EnumerateArray()) // #3350: nuts other players hold now
                        if (c.ValueKind == JsonValueKind.Array && c.GetArrayLength() == 4 && Integer(c[0], 0, MaxNuts - 1, out int cs) &&
                            Integer(c[1], 0, 1_000_000_000, out int cb) && Integer(c[3], 0, 1, out int ck) && held != (cs, cb))
                            Field.Other(cs, cb, ck);
                if (LeadsOthers && !was)
                {
                    // #3350: from now on the game has ReportMs to report its squirrels; the followers' nuts once
                    leadAt = Clock();
                    nutsSent = false;
                    Array.Clear(reports);
                }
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
            case "t" when lead && Identity(m, out int ts, out int tb) && Field.Lying(ts, tb) is { } other: // #3350: somebody else has it
                Field.Other(ts, tb, other.Kind);
                break;
            case "x" when lead && Identity(m, out int xs, out int xb) && Field.All[xs].Born == xb && Field.All[xs].Other: // its holder left
                Field.Remove(xs, Clock());
                break;
            case "p" when lead && Identity(m, out int ps, out int pb) && Field.All[ps].Born == pb && Field.All[ps].Other: // put down again
                if (m.TryGetProperty("p", out _)) Field.Remove(ps, Clock()); // (a room drop now: it holds the slot)
                else if (m.TryGetProperty("x", out var px) && px.TryGetDouble(out double wx) && m.TryGetProperty("z", out var pz) &&
                         pz.TryGetDouble(out double wz) && m.TryGetProperty("kd", out var pk) && Integer(pk, 0, 1, out int pkind))
                    Field.Put(ps, pb, pkind, wx * 100, wz * 100, Field.All[ps].Z, null, Clock());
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
        if (action == "F" && Field.All[slot].Born == born && (Field.All[slot].Alive || Field.All[slot].Held)) Field.Remove(slot, Clock()); // #3350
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
        // (#3350: lead 2 while leading for somebody: the game reports its squirrels)
        var cells = new List<string> { "sq", follow ? "1" : "0", LeadsOthers ? "2" : lead ? "1" : "0", on ? "1" : "0" };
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
        if (!follow) Field.Update(now, i => drops[i] != null, i => floors[i]); // #3350
        for (int i = 0; i < MaxNuts; i++)
            if (((drops[i] ?? (follow ? ground[i] : null))?.Row ?? (!follow && drops[i] == null ? Field.Row(i) : null)) is { } row) yield return row;
    }
}
