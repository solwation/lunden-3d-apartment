using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// #2992: the web's shared spray paint (#1707 src/graffiti.js, #1724 src/graffitisync.js, cloudflare/graffiti.js) for the
// Windows game. Gossip, as the web: the room keeps the union of its players' spots in memory only, and every client keeps the
// union it has seen in its own store, here `storeFile` (graffiti.json in the launcher's user data) in the web's localStorage
// record { v: 1, s: [wire spot …] } (src/graffitiwire.js writeSpots), so the paint lasts across a new game and a new launcher
// for SPRAY.hours from when it was painted. A wire spot is [x, y, z, nx, ny, nz, colour index, size cm, t (s since epoch)] in
// web metres; its identity is position, colour and second (wireKey).
//   room -> us: { t: 'gf', w: 1, s } after the welcome (what the room holds: we then send only what it lacks), { t: 'gf', s }
//               somebody else's new spots, { t: 'gf', k: 'ask' } the room lost its memory: send everything again.
//   us -> room: { t: 'gf', s } at most SPRAY.share.block spots, newest first, at most every SPRAY.share.every s, and nothing
//               before the room's first snapshot of this connection (GraffitiSync.tick).
// The game paints through `shared gf { x y z nx ny nz c cm } × n` (Unreal cm, a unit normal in Unreal axes, colour index into
// SPRAY.cans, the spot's diameter in cm; n ≤ 32) and reads every spot from its own table file (GraffitiPacket, PlayerBridge
// graffiti.csv): `gf count` and then one `x y z nx ny nz c cm` row per spot (Unreal cm and axes), oldest first. Removal is the
// web's: a spot older than SPRAY.hours is dropped, and beyond SPRAY.max the oldest go first (the web has no eraser).
internal sealed class SharedGraffiti(string? storeFile = null)
{
    // src/config.js SPRAY (kept equal by hand, as cloudflare/graffiti.js GRAFFITI_SYNC is with the client)
    internal const int Max = 1200, Cans = 6, Block = 120;
    internal const double Hours = 72, Gap = 0.035;
    const long EveryMs = 1200, SaveEveryMs = 2000, PruneEveryMs = 20_000;
    const int MaxBytes = 8192; // GRAFFITI_SYNC.maxBytes: the room drops a longer message
    const int Fields = 8, MostPerPacket = 32;
    static readonly CultureInfo C = CultureInfo.InvariantCulture;

    readonly List<double[]> spots = []; // wire spots, oldest first
    readonly HashSet<string> keys = new(StringComparer.Ordinal);
    readonly HashSet<string> known = new(StringComparer.Ordinal); // what the room of this connection has (GraffitiSync.known)
    bool loaded, joined, dirty, unsaved;
    long wait = long.MinValue / 2, savedAt = long.MinValue / 2, prunedAt = long.MinValue / 2;
    string? packet;
    internal Func<long> Clock = () => Environment.TickCount64; // (tests)
    internal Func<double> Now = () => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 1000.0; // s since epoch (tests)
    internal int Sent { get; private set; }
    internal int Got { get; private set; }

    internal static string Key(double[] a) => string.Join(',', N(a[0]), N(a[1]), N(a[2]), N(a[6]), N(a[8]));
    static string N(double v) => (v + 0.0).ToString("R", C); // (JS's own number text for these rounded values)
    static double R2(double v) => JsRound(v * 100) / 100 + 0.0;
    static double JsRound(double v) => Math.Floor(v + 0.5) + 0.0; // (Math.round: halves up)

    /// <summary>src/graffitiwire.js readSpots for one spot: a finite nine-number record, a known colour, not expired and at
    /// most a day ahead; the size clamped as fromWire does and every value rounded as the web stores it.</summary>
    internal static double[]? Clean(JsonElement a, double now)
    {
        if (a.ValueKind != JsonValueKind.Array || a.GetArrayLength() != 9) return null;
        var v = new double[9];
        int i = 0;
        foreach (var x in a.EnumerateArray())
            if (x.ValueKind != JsonValueKind.Number || !x.TryGetDouble(out v[i]) || !double.IsFinite(v[i++])) return null;
        if (now - v[8] >= Hours * 3600 || v[8] - now > 24 * 3600) return null;
        if (v[6] != Math.Floor(v[6]) || v[6] < 0 || v[6] >= Cans) return null;
        double size = Math.Min(1, Math.Max(0.02, v[7] / 100));
        return [R2(v[0]), R2(v[1]), R2(v[2]), R2(v[3]), R2(v[4]), R2(v[5]), v[6], JsRound(size * 100), JsRound(v[8])];
    }

    void Load()
    {
        if (loaded) return;
        loaded = true;
        if (storeFile == null || !File.Exists(storeFile)) return;
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(storeFile));
            var rec = doc.RootElement;
            if (rec.ValueKind != JsonValueKind.Object || !rec.TryGetProperty("v", out var v) || v.ValueKind != JsonValueKind.Number || v.GetInt32() != 1
                || !rec.TryGetProperty("s", out var s) || s.ValueKind != JsonValueKind.Array) return;
            Merge(s, false);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException or FormatException or InvalidOperationException) { }
    }

    /// <summary>src/graffitiwire.js mergeSpots: the new spots join in time order, expired, malformed and known ones skipped, at
    /// most Max (the oldest go). Returns how many were new.</summary>
    int Merge(JsonElement list, bool fromRoom)
    {
        double now = Now();
        int added = 0;
        foreach (var a in list.EnumerateArray())
        {
            if (Clean(a, now) is not { } w) continue;
            string k = Key(w);
            if (fromRoom) known.Add(k);
            if (!keys.Add(k)) continue;
            spots.Add(w);
            added++;
        }
        if (added == 0) return 0;
        spots.Sort((x, y) => x[8].CompareTo(y[8]));
        Cap();
        packet = null; unsaved = true;
        return added;
    }

    void Cap()
    {
        if (spots.Count <= Max) return;
        foreach (var old in spots.Take(spots.Count - Max)) keys.Remove(Key(old));
        spots.RemoveRange(0, spots.Count - Max);
    }

    /// <summary>The welcome (a new connection: wait for the room's snapshot) and every `gf` message (GraffitiSync.receive).</summary>
    internal void Receive(string kind, JsonElement m)
    {
        Load();
        if (kind == "w") { joined = false; known.Clear(); return; }
        if (kind != "gf") return;
        if (m.TryGetProperty("k", out var k) && k.ValueKind == JsonValueKind.String && k.GetString() == "ask")
        {
            if (joined) { known.Clear(); dirty = true; }
            return;
        }
        if (!m.TryGetProperty("s", out var s) || s.ValueKind != JsonValueKind.Array) return;
        if (m.TryGetProperty("w", out var w) && w.ValueKind == JsonValueKind.Number) { joined = true; known.Clear(); dirty = true; }
        Got += Merge(s, true);
    }

    /// <summary>A disconnect: nothing is sent until the next connection's snapshot; the paint itself stays.</summary>
    internal void Reset() { joined = false; known.Clear(); }

    static bool Number(string s, double limit, out double v) =>
        double.TryParse(s, NumberStyles.Float, C, out v) && double.IsFinite(v) && Math.Abs(v) <= limit;

    /// <summary>`shared gf { x y z nx ny nz c cm } × n` from the game: our own new spots, stamped now (Graffiti.add).</summary>
    internal bool Offer(string[] f)
    {
        Load();
        int n = (f.Length - 2) / Fields;
        if (f.Length < 2 + Fields || (f.Length - 2) % Fields != 0 || n > MostPerPacket) return false;
        var fresh = new List<double[]>();
        double t = JsRound(Now());
        for (int i = 0; i < n; i++)
        {
            var g = f.AsSpan(2 + i * Fields, Fields);
            var v = new double[Fields];
            for (int j = 0; j < Fields; j++) if (!Number(g[j], j < 3 ? 500_000 : j < 6 ? 1.01 : 100, out v[j])) return false;
            double len = Math.Sqrt(v[3] * v[3] + v[4] * v[4] + v[5] * v[5]);
            if (len < 0.9 || len > 1.1 || v[6] != Math.Floor(v[6]) || v[6] < 0 || v[6] >= Cans || v[7] < 2) return false;
            // Unreal (x, y, z) cm = web (x, z, y) m × 100
            fresh.Add([R2(v[0] / 100), R2(v[2] / 100), R2(v[1] / 100), R2(v[3] / len), R2(v[5] / len), R2(v[4] / len), v[6],
                JsRound(v[7]), t]);
        }
        foreach (var w in fresh)
        {
            var last = spots.Count > 0 ? spots[^1] : null; // (Graffiti.add: holding still does not pile spots)
            if (last != null && last[6] == w[6] && Math.Sqrt(Math.Pow(last[0] - w[0], 2) + Math.Pow(last[1] - w[1], 2) + Math.Pow(last[2] - w[2], 2)) < Gap) continue;
            if (!keys.Add(Key(w))) continue;
            spots.Add(w);
            Cap();
            packet = null; unsaved = dirty = true;
        }
        return true;
    }

    /// <summary>The next block the room does not have yet (GraffitiSync.block / tick), or null.</summary>
    internal string? Next()
    {
        Load();
        long clock = Clock();
        if (!joined || !dirty || clock < wait) return null;
        var block = new List<double[]>();
        int length = 16;
        for (int i = spots.Count - 1; i >= 0 && block.Count < Block; i--)
        {
            string k = Key(spots[i]);
            if (known.Contains(k)) continue;
            int size = JsonSerializer.Serialize(spots[i]).Length + 1;
            if (length + size > MaxBytes) break;
            length += size;
            block.Add(spots[i]);
            known.Add(k);
        }
        if (block.Count == 0) { dirty = false; return null; }
        wait = clock + EveryMs;
        Sent += block.Count;
        return JsonSerializer.Serialize(new { t = "gf", s = block });
    }

    /// <summary>The game's table text (`gf count`, then a row per spot in Unreal cm), after the web's expiry; the store is
    /// written at most every SPRAY.saveEvery s. Called by the bridge's file loop.</summary>
    internal string Packet()
    {
        Load();
        long clock = Clock();
        if (clock - prunedAt >= PruneEveryMs)
        {
            prunedAt = clock;
            double old = Now() - Hours * 3600;
            int gone = spots.TakeWhile(s => s[8] <= old).Count();
            if (gone > 0)
            {
                foreach (var s in spots.Take(gone)) keys.Remove(Key(s));
                spots.RemoveRange(0, gone);
                packet = null; unsaved = true;
            }
        }
        if (unsaved && clock - savedAt >= SaveEveryMs) Flush();
        if (packet != null) return packet;
        var text = new StringBuilder("gf\t").Append(spots.Count.ToString(C));
        static string U(double v) => (Math.Round(v, 2) + 0.0).ToString("0.##", C);
        foreach (var s in spots)
            text.Append('\n').AppendJoin('\t', U(s[0] * 100), U(s[2] * 100), U(s[1] * 100), U(s[3]), U(s[5]), U(s[4]),
                ((int)s[6]).ToString(C), ((int)s[7]).ToString(C));
        return packet = text.ToString();
    }

    /// <summary>Write the store now (the web's pagehide save, and the throttled save while painting).</summary>
    internal void Flush()
    {
        savedAt = Clock();
        if (!unsaved || storeFile == null) return;
        unsaved = false;
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(storeFile))!);
            string tmp = storeFile + ".tmp";
            File.WriteAllText(tmp, JsonSerializer.Serialize(new { v = 1, s = spots }));
            File.Move(tmp, storeFile, true);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { unsaved = true; }
    }

    internal int Count { get { Load(); return spots.Count; } }
}
