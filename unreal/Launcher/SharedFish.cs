using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2698 / #3038: caught fish shared through the room's drop journal (#1855: cloudflare/sharedfish.js RoomSharedFish,
// src/shareddropwire.js, src/sharedfishclient.js SharedFish). A caught fish has the web's drop id (32 hex digits); a fish
// put down becomes a room row { id, r, mode world / held / gone, d { sp, cm, ck, by, b }, p, q, who, until } that every
// player sees and may take. Requests are { t: 'df', k: put / take / resume / consume, id, n, r, key, next?, d?, p?, q? },
// answered { t: 'df', v: 1, n, ok, row?, why?, retry? } and announced { t: 'df', v: 1, row }; the welcome carries
// `sharedFish` { v: 1, rows }. `key` is the private claim of the drop: the web keeps it in keep.js, this launcher in memory
// in its user data (`keyFile`, shared-fish-keys.json: id -> key, shared, refused), so a catch held in the room is resumed after
// a reconnect and after a new launcher, as keep.js's `sd` does for the web.
//
// The game does not speak the protocol; it reports what its kept catches are and the launcher asks the room for the
// difference, one request at a time (SharedFish.request), like the web's wrapped take / placeAt / consume:
//   shared df s n  { id held foreign sp cm ck by b x y z pitch yaw roll } × n   (Unreal cm and degrees; foreign: a
//                                                                              room fish the game shows, not its own)
// a catch lying (not held) with no row is put; held, a lying row is taken; held by a dropped connection, resumed; a
// shared catch the game no longer has is consumed (eaten, or gone from the hand). The game reads:
//   df ready                                   (1: the room has the journal and the game's catches are known)
//   dfo id mode mine sp cm ck by b x y z pitch yaw roll   (every live row: world / held, mine 0 / 1)
//   dfx id                                     (a catch the game shows that is no longer its: taken by somebody else,
//                                               eaten, expired or refused; the game lets it go)
//   seq dfno k why                             (a refusal of ours, the room's words)
internal sealed class SharedFish(string? keyFile = null)
{
    const long ResendMs = 1800;          // SHARED_FISH.answerMs is 6 s; the web asks again only on a new action
    const long GapMs = 300;              // SHARED_FISH.everyMs 250 per connection, with jitter
    const int Fields = 14;
    static readonly Regex Hex = new("^[a-f0-9]{32}$", RegexOptions.CultureInvariant);
    // FISHING.species (keys) with their caught length range and FISHING.cook.burn / bites: src/shareddropwire.js cleanDropFish
    static readonly Dictionary<string, (int Min, int Max)> Species = new(StringComparer.Ordinal)
    {
        ["mört"] = (12, 30), ["abborre"] = (14, 36), ["braxen"] = (28, 55), ["gädda"] = (45, 95), ["öring"] = (28, 60), ["ål"] = (45, 85),
    };
    internal const double Burn = 42;
    internal const int Bites = 4;

    internal sealed record Fish(string Sp, int Cm, double Ck, string By, int B);
    internal sealed record Row(string Id, long R, string Mode, Fish D, double[] P, double[] Q, string Who);
    internal sealed record Local(string Id, bool Held, bool Foreign, Fish D, double[] Pose);
    sealed class Claim { internal string Key = ""; internal bool Shared; internal bool PutRefused; internal bool TakeRefused; }
    const int MaxClaims = 64;
    bool loaded;
    sealed record Pending(long N, string Kind, string Id, string Json, string NextKey) { internal long At = long.MinValue; }

    readonly Dictionary<string, Row> rows = new(StringComparer.Ordinal);
    readonly Dictionary<string, Claim> claims = new(StringComparer.Ordinal); // (kept across reconnects, as keep.js's `sd`)
    readonly HashSet<string> dropped = new(StringComparer.Ordinal);
    Local[]? local;
    bool supported;
    long n, sent = long.MinValue / 2;
    Pending? pending;
    string own = "";

    internal static string NewId() => Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant();

    internal void Reset() { rows.Clear(); supported = false; pending = null; dropped.Clear(); }

    sealed record Saved(string Key, bool Shared, bool Refused);

    void Load()
    {
        if (loaded) return;
        loaded = true;
        if (keyFile == null) return;
        try
        {
            var saved = JsonSerializer.Deserialize<Dictionary<string, Saved>>(File.ReadAllText(keyFile));
            foreach (var (id, c) in saved ?? [])
                if (Hex.IsMatch(id) && Hex.IsMatch(c.Key) && claims.Count < MaxClaims)
                    claims[id] = new() { Key = c.Key, Shared = c.Shared, PutRefused = c.Refused };
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException or NotSupportedException) { }
    }

    void Save()
    {
        if (keyFile == null) return;
        // (the newest first when there are too many: a claim of a long-gone fish is dropped)
        var keep = claims.Where(c => c.Value.Key.Length > 0).TakeLast(MaxClaims)
            .ToDictionary(c => c.Key, c => new Saved(c.Value.Key, c.Value.Shared, c.Value.PutRefused));
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(keyFile))!);
            string tmp = keyFile + ".tmp";
            File.WriteAllText(tmp, JsonSerializer.Serialize(keep));
            File.Move(tmp, keyFile, true);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
    }

    bool Mine(string who) => who.Length > 0 && own.Length > 0 && (who == own || own.Length > 16 && who == own[..16]);

    static double[]? Numbers(JsonElement list, int length)
    {
        if (list.ValueKind != JsonValueKind.Array || list.GetArrayLength() != length) return null;
        var v = list.EnumerateArray().Select(x => x.ValueKind == JsonValueKind.Number ? x.GetDouble() : double.NaN).ToArray();
        return v.All(double.IsFinite) ? v : null;
    }

    static Fish? Clean(string sp, int cm, double ck, string by, int b) =>
        Species.TryGetValue(sp, out var range) && cm >= range.Min && cm <= range.Max && double.IsFinite(ck) && ck >= 0 && ck <= Burn
        && by is "grill" or "pan" && b >= 0 && b < Bites ? new(sp, cm, Math.Round(ck, 2), by, b) : null;

    static Row? Parse(JsonElement r)
    {
        try
        {
            string id = r.GetProperty("id").GetString() ?? "", mode = r.GetProperty("mode").GetString() ?? "";
            var d = r.GetProperty("d");
            var fish = Clean(d.GetProperty("sp").GetString() ?? "", d.GetProperty("cm").GetInt32(), d.GetProperty("ck").GetDouble(),
                d.GetProperty("by").GetString() ?? "", d.GetProperty("b").GetInt32());
            double[]? p = Numbers(r.GetProperty("p"), 3), q = Numbers(r.GetProperty("q"), 4);
            string who = r.TryGetProperty("who", out var w) && w.ValueKind == JsonValueKind.String ? w.GetString()! : "";
            if (!Hex.IsMatch(id) || mode is not ("world" or "held" or "gone") || fish == null || p == null || q == null || who.Length > 80) return null;
            return new(id, r.GetProperty("r").GetInt64(), mode, fish, p, q, who);
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { return null; }
    }

    void Remember(Row row)
    {
        if (rows.TryGetValue(row.Id, out var old) && row.R < old.R) return; // (SharedFish.receive: only a newer revision)
        if (rows.Count >= 256 && !rows.ContainsKey(row.Id)) return;
        rows[row.Id] = row;
    }

    /// <summary>The welcome's `sharedFish` and every `df` message.</summary>
    internal void Receive(string kind, JsonElement m, Action<string, string[]> add)
    {
        Load();
        if (kind == "w")
        {
            Reset();
            own = m.TryGetProperty("i", out var i) && i.ValueKind == JsonValueKind.String ? i.GetString()! : "";
            if (!m.TryGetProperty("sharedFish", out var s) || s.ValueKind != JsonValueKind.Object || !s.TryGetProperty("v", out var v)
                || v.ValueKind != JsonValueKind.Number || v.GetInt32() != 1) return; // (an older room: no journal)
            supported = true;
            if (s.TryGetProperty("rows", out var list) && list.ValueKind == JsonValueKind.Array)
                foreach (var r in list.EnumerateArray()) if (Parse(r) is { } row) Remember(row);
            return;
        }
        if (kind != "df" || !supported || !m.TryGetProperty("v", out var version) || version.ValueKind != JsonValueKind.Number || version.GetInt32() != 1) return;
        Row? got = m.TryGetProperty("row", out var rv) ? Parse(rv) : null;
        if (got != null) Remember(got);
        if (pending == null || !m.TryGetProperty("n", out var nv) || nv.ValueKind != JsonValueKind.Number || nv.GetInt64() != pending.N) return;
        var p = pending;
        pending = null;
        bool ok = m.TryGetProperty("ok", out var o) && o.ValueKind == JsonValueKind.True;
        bool retry = m.TryGetProperty("retry", out var rt) && rt.ValueKind == JsonValueKind.True;
        string why = m.TryGetProperty("why", out var w) && w.ValueKind == JsonValueKind.String
            ? new string(w.GetString()!.Where(c => !char.IsControl(c)).Take(80).ToArray()) : "";
        var claim = claims.GetValueOrDefault(p.Id);
        if (ok && got != null)
        {
            if (claim != null)
            {
                claim.Key = p.NextKey; claim.Shared = p.Kind != "consume"; claim.TakeRefused = false;
                if (p.Kind == "consume") claims.Remove(p.Id);
                Save();
            }
            return;
        }
        if (retry) return; // (asked again on the next round: the room was busy or could not save)
        if (claim != null)
        {
            if (p.Kind == "put" && got == null) claim.PutRefused = true; // (never shared: the game keeps it as its own)
            else if (p.Kind == "take") { claim.TakeRefused = true; dropped.Add(p.Id); }
            else if (p.Kind != "put") dropped.Add(p.Id);
            else claim.PutRefused = true;
            Save();
        }
        if (why.Length > 0) add("dfno", [p.Kind, why]);
    }

    static bool Number(string s, out double v) =>
        double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out v) && double.IsFinite(v) && Math.Abs(v) < 1e7;

    /// <summary>`shared df s n …` from the game: its kept catches now.</summary>
    internal bool Offer(string[] f)
    {
        Load();
        if (f.Length < 4 || f[2] != "s" || !int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out int count)
            || count > 16 || f.Length != 4 + count * Fields) return false;
        var list = new Local[count];
        for (int i = 0; i < count; i++)
        {
            var g = f.AsSpan(4 + i * Fields, Fields);
            var pose = new double[6];
            for (int k = 0; k < 6; k++) if (!Number(g[8 + k], out pose[k])) return false;
            if (!Hex.IsMatch(g[0]) || g[1] is not ("0" or "1") || g[2] is not ("0" or "1")
                || !int.TryParse(g[4], NumberStyles.None, CultureInfo.InvariantCulture, out int cm) || !Number(g[5], out double ck)
                || !int.TryParse(g[7], NumberStyles.None, CultureInfo.InvariantCulture, out int b)
                || Clean(g[3], cm, Math.Min(ck, Burn), g[6], Math.Min(b, Bites - 1)) is not { } fish) return false;
            list[i] = new(g[0], g[1] == "1", g[2] == "1", fish, pose);
        }
        local = list;
        return true;
    }

    string Ask(string kind, string id, Dictionary<string, object> body, string nextKey)
    {
        body["t"] = "df"; body["k"] = kind; body["id"] = id; body["n"] = ++n;
        string json = JsonSerializer.Serialize(body);
        pending = new(n, kind, id, json, nextKey);
        return json;
    }

    /// <summary>The waiting request again when it is due, or the next difference between the game's catches and the room.</summary>
    internal string? Next()
    {
        long now = Environment.TickCount64;
        if (pending != null)
        {
            if (pending.At != long.MinValue && now - pending.At < ResendMs) return null;
            pending.At = sent = now;
            return pending.Json;
        }
        if (!supported || local == null || own.Length == 0 || now - sent < GapMs) return null;
        string? json = Plan();
        if (json == null) return null;
        pending!.At = sent = now;
        return json;
    }

    string? Plan()
    {
        foreach (var c in local!)
        {
            if (dropped.Contains(c.Id)) continue;
            rows.TryGetValue(c.Id, out var r);
            if (r?.Mode == "gone") r = null;
            var claim = claims.GetValueOrDefault(c.Id);
            if (c.Held)
            {
                if (r?.Mode == "world" && claim?.TakeRefused != true)
                {
                    claim ??= claims[c.Id] = new();
                    string next = NewId();
                    return Ask("take", c.Id, new() { ["r"] = r.R, ["key"] = claim.Key.Length > 0 ? claim.Key : NewId(), ["next"] = next }, next);
                }
                if (r?.Mode == "held" && r.Who.Length == 0 && claim is { Key.Length: > 0 })
                {
                    string next = NewId();
                    return Ask("resume", c.Id, new() { ["r"] = r.R, ["key"] = claim.Key, ["next"] = next }, next);
                }
                continue;
            }
            if (c.Foreign) continue; // (lying where its row says; only a take makes it ours)
            if (r == null && (claim == null || !claim.Shared && !claim.PutRefused))
            {
                claim ??= claims[c.Id] = new();
                string key = NewId();
                return Ask("put", c.Id, Put(c, 0, key), key);
            }
            if (r?.Mode == "held" && claim is { Key.Length: > 0 })
            {
                if (Mine(r.Who)) return Ask("put", c.Id, Put(c, r.R, claim.Key), claim.Key);
                if (r.Who.Length == 0)
                {
                    string next = NewId();
                    return Ask("resume", c.Id, new() { ["r"] = r.R, ["key"] = claim.Key, ["next"] = next }, next);
                }
            }
        }
        // a shared catch the game no longer has: eaten, or gone from the hand (SharedFish.consume / remove)
        foreach (var (id, claim) in claims)
        {
            if (!claim.Shared || claim.Key.Length == 0 || local!.Any(c => c.Id == id) || !rows.TryGetValue(id, out var r) || r.Mode == "gone"
                || !Mine(r.Who)) continue;
            return Ask("consume", id, new() { ["r"] = r.R, ["key"] = claim.Key }, claim.Key);
        }
        return null;
    }

    static Dictionary<string, object> Put(Local c, long r, string key)
    {
        double[] p = ThingSpace.WebPlace(c.Pose[0], c.Pose[1], c.Pose[2]);
        double[] q = ThingSpace.WebTurn(c.Pose[3], c.Pose[4], c.Pose[5]);
        double norm = Math.Sqrt(q.Sum(v => v * v));
        return new()
        {
            ["r"] = r, ["key"] = key,
            ["d"] = new { sp = c.D.Sp, cm = c.D.Cm, ck = c.D.Ck, by = c.D.By, b = c.D.B },
            ["p"] = p, ["q"] = q.Select(v => Math.Round(v / norm, 5) + 0.0).ToArray(),
        };
    }

    static string N(double v) => (Math.Round(v, 3) + 0.0).ToString("0.###", CultureInfo.InvariantCulture);

    internal IEnumerable<string> Rows()
    {
        if (!supported) yield break;
        yield return "df\t" + (local != null ? "1" : "0");
        foreach (var r in rows.Values)
        {
            if (r.Mode == "gone") continue;
            yield return string.Join('\t', [ "dfo", r.Id, r.Mode, Mine(r.Who) ? "1" : "0", r.D.Sp, r.D.Cm.ToString(CultureInfo.InvariantCulture),
                N(r.D.Ck), r.D.By, r.D.B.ToString(CultureInfo.InvariantCulture), .. ThingSpace.UnrealPose(r.P, r.Q).Select(N) ]);
        }
        if (local == null) yield break;
        foreach (var c in local)
        {
            rows.TryGetValue(c.Id, out var r);
            var claim = claims.GetValueOrDefault(c.Id);
            bool gone = r == null || r.Mode == "gone";
            bool others = r != null && r.Mode != "gone" && r.Who.Length > 0 && !Mine(r.Who);
            bool drop = dropped.Contains(c.Id)
                || c.Foreign && (gone || r!.Mode == "held" && !Mine(r.Who))
                || !c.Foreign && claim?.Shared == true && (gone || others);
            if (drop) yield return "dfx\t" + c.Id;
        }
    }
}
