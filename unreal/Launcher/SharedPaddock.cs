using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #2962: the web's shared pony paddock (#1644: src/paddock.js onNet/netTick/snapshot, room cloudflare/paddock.js RoomPaddock,
// messages { t: 'pk', k }). The room decides presence itself from the player's feet (within PADDOCK_SYNC.enter m of the
// paddock's centre, beyond `leave` m out again) and picks ONE leader among the players present (the earliest to arrive);
// the leader sends a snapshot of both ponies ({ k: 's', p: [[x, z, yaw, state, gone] x 2], h: [hay] }, about once a
// second while others are present), the others glide to it. A pat from a follower ({ k: 'pet', i }) is forwarded to the
// leader with the patter's feet ({ k: 'pet', i, x, z }).
// The room has no 'off' for the paddock: a Windows player near it can be the leader and cannot step back. So the Windows
// game leads with its own ponies (the baked day on the shared clock, #2660, with its local curiosity and pats):
//   - the game reports each pony while the row says it leads for somebody: `shared pd s <i> <x> <y> <yaw> <state> <hay>`
//     (Unreal cm, the actor's yaw in degrees, src/paddock.js PONY_STATES index, the hay box's amount); Next sends the
//     snapshot every EveryMs once both ponies have been reported within ReportMs;
//   - a pat given by the Windows player (`shared pd pet <i>`) goes to the room while it does not lead (the leader's pony
//     stops; a leader's own pats are in its snapshots anyway);
//   - a follower adopts each 's' and writes one row:
//       pd follow lead others seq + 2 x (x y yaw gait state) + 2 x hay + pet i x y
//     follow 1 while a snapshot came within StaleMs (src/paddock.js NET.stale; else the game plays its baked day again),
//     seq the number of snapshots adopted (a new one starts the game's glide), per pony the snapshot's place in Unreal cm,
//     the actor's yaw, the gait index of paddock_ponies.py GAITS and the PONY_STATES index, or `-` before the first
//     snapshot; the leader's hay amounts or `-`; and a pat the room forwarded to us as leader (its number, pony and the
//     patter's feet in Unreal cm) for PetShowMs, else `0 -1 0 0`.
// Not carried: the grass mask (`pkg`, the room's `need`): Unreal has no grazed grass yet (#2951); `gone` is always 0 (the web
// no longer takes a pony away).
internal sealed class SharedPaddock
{
    internal const int Ponies = 2; // PADDOCK.pony.animals
    internal const long StaleMs = 3500, EveryMs = 1000, ReportMs = 3000, PetShowMs = 2000;
    internal static readonly string[] States = ["idle", "graze", "walk", "watch", "pet", "feed"]; // src/paddock.js PONY_STATES
    // paddock_ponies.py GAITS (idle, walk, graze, pet) per state: src/paddock.js write's clip (watch has no clip: idle)
    internal static readonly int[] Gaits = [0, 2, 1, 0, 3, 2];
    internal const int Fields = 5 + Ponies * 5 + Ponies + 4;

    sealed record Pose(double X, double Z, double Yaw, int State);
    readonly Pose?[] poses = new Pose?[Ponies];
    double[]? hay;
    readonly (double X, double Z, double Yaw, int State, double Hay, long At)?[] own = new (double, double, double, int, double, long)?[Ponies];
    readonly Queue<int> pets = new();
    bool lead;
    int others;
    long lastSnap = long.MinValue / 2, lastSent = long.MinValue / 2, snaps, petSeq;
    (int I, double X, double Z, long At)? petIn;
    internal Func<long> Clock = () => Environment.TickCount64; // (tests)

    internal void Reset()
    {
        lead = false; others = 0;
        Array.Clear(poses); hay = null;
        lastSnap = lastSent = long.MinValue / 2;
        pets.Clear(); petIn = null;
    }

    static bool Num(string s, out double v) =>
        double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out v) && double.IsFinite(v) && Math.Abs(v) < 1e7;

    /// <summary>`shared pd s i x y yaw state hay` (a pony of the game's own paddock) or `shared pd pet i`. Nothing is queued
    /// for a report: Next sends the snapshot when it is due.</summary>
    internal bool Offer(string[] f)
    {
        if (f.Length == 4 && f[2] == "pet" && int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out int p) && p < Ponies)
        {
            if (!lead && pets.Count < 4) pets.Enqueue(p);
            return true;
        }
        if (f.Length != 9 || f[2] != "s" || !int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out int i) || i >= Ponies
            || !Num(f[4], out double x) || !Num(f[5], out double y) || !Num(f[6], out double yaw)
            || !int.TryParse(f[7], NumberStyles.None, CultureInfo.InvariantCulture, out int state) || state >= States.Length
            || !Num(f[8], out double amount)) return false;
        // Unreal cm and the actor's yaw (= -web yaw in degrees, export-paddock-ponies.js) to the web's metres and radians
        own[i] = (x / 100, y / 100, Math.IEEERemainder(-yaw, 360) * Math.PI / 180, state, Math.Clamp(amount, 0, 1), Clock());
        return true;
    }

    static double R2(double v) => Math.Round(v * 100) / 100 + 0.0;

    /// <summary>The room's next paddock message from us, if one is due.</summary>
    internal string? Next()
    {
        long now = Clock();
        if (!lead && pets.TryDequeue(out int pat)) return JsonSerializer.Serialize(new { t = "pk", k = "pet", i = pat });
        if (!lead || others <= 0 || now - lastSent < EveryMs) return null;
        if (own.Any(o => o is not { } p || now - p.At > ReportMs)) return null;
        lastSent = now;
        var p = own.Select(o => new object[] { R2(o!.Value.X), R2(o.Value.Z), R2(o.Value.Yaw), o.Value.State, 0 }).ToArray();
        return JsonSerializer.Serialize(new { t = "pk", k = "s", p, h = own.Select(o => R2(o!.Value.Hay)).ToArray() });
    }

    internal void Receive(string kind, JsonElement m)
    {
        if (kind == "w") { Reset(); return; }
        if (kind != "pk" || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        long now = Clock();
        switch (k.GetString())
        {
            case "L":
                if (m.TryGetProperty("off", out var o) && o.ValueKind == JsonValueKind.True) { lead = false; others = 0; break; }
                if (!lead) { lead = true; lastSent = long.MinValue / 2; pets.Clear(); }
                others = m.TryGetProperty("n", out var n) && n.ValueKind == JsonValueKind.Number && n.TryGetInt32(out int c) ? Math.Max(0, c) : 0;
                if (m.TryGetProperty("need", out var need) && need.ValueKind == JsonValueKind.True) lastSent = long.MinValue / 2; // somebody arrived: at once
                break;
            case "s" when !lead && m.TryGetProperty("p", out var list) && list.ValueKind == JsonValueKind.Array && list.GetArrayLength() == Ponies:
                Adopt(list, m, now);
                break;
            case "pet" when lead && Integer(m, "i") is int i && i < Ponies && Number(m, "x") is double x && Number(m, "z") is double z:
                petIn = (i, x, z, now);
                petSeq++;
                break;
        }
    }

    static int? Integer(JsonElement m, string key) =>
        m.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.Number && v.TryGetInt32(out int i) && i >= 0 ? i : null;
    static double? Number(JsonElement m, string key) =>
        m.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.Number && v.TryGetDouble(out double d) && double.IsFinite(d) && Math.Abs(d) <= 5000 ? d : null;

    // src/paddock.js onNet 's' (the room has already cleaned it: cloudflare/paddock.js cleanPaddock)
    void Adopt(JsonElement list, JsonElement m, long now)
    {
        var fresh = new Pose[Ponies];
        int a = 0;
        foreach (var q in list.EnumerateArray())
        {
            if (q.ValueKind != JsonValueKind.Array || q.GetArrayLength() != 5) return;
            var v = new double[5];
            int c = 0;
            foreach (var item in q.EnumerateArray())
                if (item.ValueKind != JsonValueKind.Number || !item.TryGetDouble(out v[c]) || !double.IsFinite(v[c++]) || Math.Abs(v[c - 1]) > 5000) return;
            if (v[3] < 0 || v[3] >= States.Length || v[3] != Math.Floor(v[3])) return;
            fresh[a++] = new(v[0], v[1], v[2], (int)v[3]);
        }
        Array.Copy(fresh, poses, Ponies);
        if (m.TryGetProperty("h", out var h) && h.ValueKind == JsonValueKind.Array && h.GetArrayLength() >= Ponies)
            hay = h.EnumerateArray().Take(Ponies).Select(e => e.ValueKind == JsonValueKind.Number && e.TryGetDouble(out double d) && double.IsFinite(d)
                ? Math.Clamp(d, 0, 1) : 1).ToArray();
        lastSnap = now;
        snaps++;
    }

    internal bool Following => !lead && Clock() - lastSnap < StaleMs;
    internal bool Leading => lead;

    static string N(double v) => (Math.Round(v, 2) + 0.0).ToString("0.##", CultureInfo.InvariantCulture);
    static string I(long v) => v.ToString(CultureInfo.InvariantCulture);

    /// <summary>A snapshot pony in Unreal: cm on the ground plane and the actor's yaw (export-paddock-ponies.js
    /// webRotationYToUnrealYaw - 90 as paddock_ponies.py turns it).</summary>
    internal static double[] Unreal(double x, double z, double yaw) => [x * 100, z * 100, Math.IEEERemainder(-yaw * 180 / Math.PI, 360)];

    internal IEnumerable<string> Rows()
    {
        long now = Clock();
        var cells = new List<string> { "pd", Following ? "1" : "0", lead ? "1" : "0", I(others), I(snaps) };
        foreach (var p in poses)
        {
            if (p == null) { cells.AddRange(Enumerable.Repeat("-", 5)); continue; }
            cells.AddRange(Unreal(p.X, p.Z, p.Yaw).Select(N));
            cells.Add(I(Gaits[p.State])); cells.Add(I(p.State));
        }
        for (int i = 0; i < Ponies; i++) cells.Add(hay is { } amounts ? N(amounts[i]) : "-");
        if (petIn is { } pet && now - pet.At < PetShowMs) { cells.Add(I(petSeq)); cells.Add(I(pet.I)); cells.Add(N(pet.X * 100)); cells.Add(N(pet.Z * 100)); }
        else cells.AddRange(["0", "-1", "0", "0"]);
        yield return string.Join('\t', cells);
    }
}
