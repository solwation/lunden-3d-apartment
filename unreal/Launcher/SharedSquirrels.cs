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
// Nuts, feeding and the lure are not ported (#2947): the room's 'n', 'D', 't', 'p', 'F' are ignored.
internal sealed class SharedSquirrels
{
    // src/config.js SQUIRRELS.animals: each look's scale and speed (SharedSquirrelsTests checks them against the web's config)
    internal static readonly (double Scale, double Speed)[] Animals =
        [(1.25, 1), (1, 1.15), (.92, 1.3), (1.08, 1.1), (.95, 1.05), (1.05, 1), (1.1, 1.1), (1, 1.15), (.98, 1.2), (1.02, 1.05)];
    internal const double FollowSeconds = 3; // SQUIRRELS.sync.follow
    const double Haunch = .065; // src/squirrels.js HAUNCH (m)
    internal const long YieldMs = 3000, MaxYieldMs = 60_000;
    // src/squirrelsync.js STATES (the wire's state index)
    internal static readonly string[] States = ["perch", "leap", "down", "up", "forage", "search", "fetch", "eat", "toTree", "flee", "approach", "take"];
    internal const int Idle = 0, Run = 1, Climb = 3, Eat = 4; // export-squirrels.js SQUIRREL_CLIPS: idle, run, flick, climb, eat

    sealed record Pose(double X, double Y, double Z, double Yaw, double Pitch, double Rise, double Run, int State, double Vx, double Vz, long At);

    readonly Pose?[] poses = new Pose?[Animals.Length];
    bool wanted, on, lead, yieldNow;
    long lastSnap = long.MinValue / 2, yieldUntil = long.MinValue / 2, lastYield = long.MinValue / 2, backoff = YieldMs;
    internal Func<long> Clock = () => Environment.TickCount64; // (tests)

    internal void Reset()
    {
        on = lead = yieldNow = false;
        Array.Clear(poses);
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
        if (kind == "w") { Reset(); return; }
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
        }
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
            if (v[7] < 0 || v[7] >= States.Length || v[7] != Math.Floor(v[7])) return;
            double vx = 0, vz = 0;
            if (poses[at] is { } prev && Math.Sqrt((v[0] - prev.X) * (v[0] - prev.X) + (v[2] - prev.Z) * (v[2] - prev.Z)) < 12)
            {
                double dt = Math.Clamp((now - prev.At) / 1000.0, .2, 1.5);
                vx = Math.Clamp((v[0] - prev.X) / dt, -8, 8); vz = Math.Clamp((v[2] - prev.Z) / dt, -8, 8);
            }
            fresh[at] = new(v[0], v[1], v[2], v[3], v[4], v[5], v[6], (int)v[7], vx, vz, now);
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
        var cells = new List<string> { "sq", Following ? "1" : "0", lead ? "1" : "0", on ? "1" : "0" };
        for (int a = 0; a < poses.Length; a++)
        {
            if (poses[a] is not { } p) { cells.AddRange(Enumerable.Repeat("-", 7)); continue; }
            // dead reckoning as SquirrelSync.tick: the place the glide heads for is the last pose carried on for at most 0.6 s
            double age = Math.Min(.6, (now - p.At) / 1000.0);
            var pose = Unreal(a, p.X + p.Vx * age, p.Y, p.Z + p.Vz * age, p.Yaw, p.Pitch, p.Rise, p.Run, p.State);
            cells.AddRange(pose.Select(N));
        }
        yield return string.Join('\t', cells);
    }
}
