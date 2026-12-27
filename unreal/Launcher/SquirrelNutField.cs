using System.Globalization;

namespace Lunden.Launcher;

// #3350: the Windows player's own squirrel nuts (src/squirrelbrain.js NutField, pickNutSpot; squirrels.js setActive), kept by
// the launcher beside the room's (SharedSquirrels.cs), so BP_LundenSharedNuts draws, takes, puts and feeds them through the
// same rows. The game gives the places once (`shared sq nf active preferred x y z ...`, export-squirrels.js nutSpots: the
// #1831 path pairs first, one per slot, then pickNutSpot's places round the trees, Unreal cm) and its player's feet with the
// near flag (`shared sq 1|0 x y`, the field's `anchors`). Twenty slots: an empty slot waits (1 + 0.5 i s at the start,
// `respawn` s after a nut went), then a nut appears: on its path spot (preferred), or in a heap beside one already out
// (`heap`, `heapRadius`), or at a place of the list, mostly (`nutBias`) one within `nutNearPlayer` of the player; acorn
// 55 %, hazelnut otherwise; it lies `life` s unless somebody holds it. Out of season (snow) the field is empty. A slot the
// room's drops hold (`D`) is not the field's. Deviations: a heap nut is not checked against the nut rule (the place beside
// its neighbour is trusted; the game traces the ground); the bias reads only this player, not the others.
internal sealed class SquirrelNutField
{
    // src/config.js SQUIRRELS (SharedSquirrelsTests checks them against the web's config)
    internal const double LifeMin = 360, LifeMax = 900, RespawnMin = 4, RespawnMax = 12, Heap = .45, HeapMin = 15, HeapMax = 60;
    internal const double NearCm = 6500, Bias = .75, SpreadCm = 1100;
    internal const int Slots = SharedSquirrels.MaxNuts;

    internal sealed class Slot
    {
        internal bool Alive, Held, Other; // Held: in this player's hand; Other: another player holds it (the room said 't')
        internal int Born, Kind;
        internal double X, Y, Z;
        internal double[]? Pose; // a nut put down here: x y z pitch yaw roll (cm, degrees)
        internal long Until, Wait;
    }

    internal readonly Slot[] All = Enumerable.Range(0, Slots).Select(_ => new Slot()).ToArray();
    double[][] preferred = [], spots = [];
    bool active, started;
    (double X, double Y)? anchor;
    internal Func<double> Random = System.Random.Shared.NextDouble; // (tests)
    internal int Version { get; private set; } // changes whenever a visible nut changes

    internal bool Ready => active && spots.Length + preferred.Length > 0;

    /// <summary>`shared sq nf active preferred x y z ...` (f[0..2] = shared sq nf).</summary>
    internal bool Offer(string[] f, long now)
    {
        if (f.Length < 5 || f[3] is not ("1" or "0") || !int.TryParse(f[4], NumberStyles.None, CultureInfo.InvariantCulture, out int pre) ||
            (f.Length - 5) % 3 != 0 || pre > (f.Length - 5) / 3 || (f.Length - 5) / 3 > 10_000) return false;
        var points = new double[(f.Length - 5) / 3][];
        for (int i = 0; i < points.Length; i++)
        {
            var p = new double[3];
            for (int j = 0; j < 3; j++)
                if (!double.TryParse(f[5 + 3 * i + j], NumberStyles.Float, CultureInfo.InvariantCulture, out p[j]) || !double.IsFinite(p[j]) ||
                    Math.Abs(p[j]) > 500_000) return false;
            points[i] = p;
        }
        preferred = points[..Math.Min(pre, Slots)];
        spots = points[pre..];
        SetActive(f[3] == "1", now);
        return true;
    }

    internal void Anchor(double x, double y) => anchor = (x, y);

    double Between(double a, double b) => a + (b - a) * Random();

    /// <summary>squirrelbrain.js setActive: everything gone, nothing counts down; back in season the first come after a while.
    /// A nut in this player's hand stays in the hand.</summary>
    void SetActive(bool on, long now)
    {
        if (on == active && started) return;
        active = on;
        started = true;
        for (int i = 0; i < Slots; i++)
        {
            var s = All[i];
            if (s.Held) continue;
            s.Alive = s.Other = false;
            s.Pose = null;
            s.Wait = now + (long)((1 + i * .5) * 1000);
        }
        Version++;
    }

    /// <summary>squirrelbrain.js NutField.update over the slots the room's drops leave free (`blocked`), with born numbers
    /// above the room's floor for the slot.</summary>
    internal void Update(long now, Func<int, bool> blocked, Func<int, int?> floor)
    {
        if (!Ready) return;
        for (int i = 0; i < Slots; i++)
        {
            var s = All[i];
            if (blocked(i)) continue;
            if (s.Alive)
            {
                if (!s.Held && !s.Other && now >= s.Until) Remove(i, now);
                continue;
            }
            if (s.Held || now < s.Wait) continue;
            if (Spot(i) is not { } at) { s.Wait = now + 5000; continue; }
            s.Alive = true; s.Other = false; s.Pose = null;
            (s.X, s.Y, s.Z) = (at[0], at[1], at[2]);
            s.Kind = Random() < .55 ? 0 : 1;
            s.Born = Math.Max(s.Born, (floor(i) ?? -1)) + 1;
            s.Until = now + (long)(Between(LifeMin, LifeMax) * 1000);
            Version++;
        }
    }

    /// <summary>NutField.spot: the slot's path spot, a heap beside a nut already out, else pickNutSpot's place (near the
    /// player mostly).</summary>
    double[]? Spot(int index)
    {
        if (index < preferred.Length) return preferred[index];
        if (Random() < Heap)
        {
            var out_ = All.Where(q => q.Alive && !q.Held && !q.Other && q.Pose == null).ToArray();
            if (out_.Length > 0)
            {
                var q = out_[(int)(Random() * out_.Length) % out_.Length];
                double a = Random() * Math.PI * 2, d = Between(HeapMin, HeapMax);
                return [q.X + Math.Cos(a) * d, q.Y + Math.Sin(a) * d, q.Z];
            }
        }
        if (spots.Length == 0) return null;
        var pool = spots;
        if (anchor is { } p && Random() < Bias)
        {
            var near = spots.Where(s => Math.Sqrt((s[0] - p.X) * (s[0] - p.X) + (s[1] - p.Y) * (s[1] - p.Y)) <= NearCm + SpreadCm).ToArray();
            if (near.Length > 0) pool = near;
        }
        return pool[(int)(Random() * pool.Length) % pool.Length];
    }

    /// <summary>Gone (eaten, fed, expired, taken away): a new one after `respawn` s.</summary>
    internal void Remove(int i, long now)
    {
        var s = All[i];
        s.Alive = s.Held = s.Other = false;
        s.Pose = null;
        s.Wait = now + (long)(Between(RespawnMin, RespawnMax) * 1000);
        Version++;
    }

    /// <summary>Another player holds this nut (the room's 't' to the leader, or a new lead's claims).</summary>
    internal void Other(int i, int born, int kind)
    {
        var s = All[i];
        (s.Alive, s.Other, s.Held, s.Born, s.Kind, s.Pose) = (true, true, false, born, kind, null);
        Version++;
    }

    internal Slot? Lying(int i, int born) => All[i] is { Alive: true, Held: false, Other: false } s && s.Born == born ? s : null;

    /// <summary>A nut put down (by this player from its hand, or another's legacy put): lying again for a whole life.</summary>
    internal void Put(int i, int born, int kind, double x, double y, double z, double[]? pose, long now)
    {
        var s = All[i];
        s.Alive = true; s.Held = s.Other = false;
        (s.Born, s.Kind, s.X, s.Y, s.Z, s.Pose) = (born, kind, x, y, z, pose);
        s.Until = now + (long)(Between(LifeMin, LifeMax) * 1000);
        Version++;
    }

    static string N(double v) => (Math.Round(v, 2) + 0.0).ToString("0.##", CultureInfo.InvariantCulture);

    /// <summary>The game's row for a visible nut: `sq-nut slot born kind x y` (the game traces the ground) or, put down
    /// here, the whole pose.</summary>
    internal string? Row(int i)
    {
        var s = All[i];
        if (!s.Alive || s.Held || s.Other) return null;
        return s.Pose is { } p
            ? $"sq-nut\t{i}\t{s.Born}\t{s.Kind}\t{string.Join('\t', p.Select(N))}"
            : $"sq-nut\t{i}\t{s.Born}\t{s.Kind}\t{N(s.X)}\t{N(s.Y)}";
    }

    /// <summary>squirrelsync.js encodeNuts: the nuts lying out (slot + 64 kind, web x cm, web z cm, born).</summary>
    internal List<int> Encode()
    {
        var v = new List<int>();
        for (int i = 0; i < Slots; i++)
            if (All[i] is { Alive: true, Held: false, Other: false } s)
                v.AddRange([i + 64 * s.Kind, (int)Math.Round(s.X), (int)Math.Round(s.Y), s.Born]);
        return v;
    }
}
