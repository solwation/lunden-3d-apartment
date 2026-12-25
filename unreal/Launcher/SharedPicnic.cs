using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;

namespace Lunden.Launcher;

// #2700: the roof picnic shared through the room (#1864: cloudflare/picnic.js RoomPicnic, src/picnicwire.js,
// src/picnicclient.js PicnicClient). The room owns the fixed site: two wine glasses and the bottle (pose, ml, used, who
// holds them), six cheese and six charcuterie portions and two seats. The welcome carries its public snapshot
// ({ v: 1, r, food, objects, seats }); every change is a discrete request { t: 'pc', k, key, n, r, i?, p?, q? } answered
// { t: 'pc', n, ok, why?, s } and announced { t: 'pc', s }. `key` is this launcher's private picnic key (the web's tab
// key in sessionStorage): a reconnect within the lease resumes what it held after a `get`; `n` rises per request.
// Like PicnicClient, one request waits at a time and is sent again after 1.8 s without an answer; nothing but `get`
// goes before the room has answered the welcome's `get` (ready).
// #2355: while the room shows something held by nobody (a player who left keeps it for the lease), a `get` goes every
// half lease, as PicnicClient.update's orphanGet, so the room frees it when the lease ends; its answer changes nothing here.
// The game sends `shared pk k [i] [x y z yaw]` (take / put / sip / pour / bite / sit i; stand; put with the base point in
// Unreal centimetres and the yaw in degrees) and reads:
//   pk ready r food0 food1                                   (ready 0 / 1; nothing before the welcome's snapshot)
//   pko i x y z pitch yaw roll ml used held mine             (the two glasses and the bottle, Unreal cm and degrees)
//   pks i held mine                                          (the two seats)
//   seq pkok k  /  seq pkno k why                            (the answer to our own request, as events)
internal sealed class SharedPicnic
{
    const long ResendMs = 1800;          // PicnicClient.update
    const long LeaseMs = 120000;         // ROOF_PICNIC.shared.leaseMs (#2355: the orphan sweep every half of it)
    const double Portions = 6;           // ROOF_PICNIC.portions
    static readonly double[] MaxMl = [112.5, 112.5, 750]; // DRINKS.pour.glass.wine.to × DRINKS.ml.glass; ROOF_PICNIC.shared.bottleMl
    static readonly string[] Kinds = ["take", "put", "sip", "pour", "bite", "sit", "stand"];
    internal readonly string Key = Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant();

    sealed record Thing(double[] P, double[] Q, double Ml, bool Used, string Who, bool Held);
    sealed record State(long R, int[] Food, Thing[] Objects, (string Who, bool Held)[] Seats);
    State? state;
    bool ready;
    long n;
    sealed record Pending(string Json, string Kind, long N) { internal long At = long.MinValue; }
    Pending? pending;
    long orphanGet = long.MinValue;
    internal Func<long> Clock = () => Environment.TickCount64; // (a test sets its own)

    internal void Reset() { state = null; ready = false; pending = null; orphanGet = long.MinValue; }

    static State? Parse(JsonElement s)
    {
        try
        {
            if (s.ValueKind != JsonValueKind.Object || s.GetProperty("v").GetInt32() != 1) return null;
            long r = s.GetProperty("r").GetInt64();
            int[] food = s.GetProperty("food").EnumerateArray().Select(f => f.GetInt32()).ToArray();
            if (r < 0 || food.Length != 2 || food.Any(f => f < 0 || f > Portions)) return null;
            var objects = s.GetProperty("objects").EnumerateArray().Select(o => new Thing(
                o.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray(), o.GetProperty("q").EnumerateArray().Select(v => v.GetDouble()).ToArray(),
                o.GetProperty("ml").GetDouble(), o.GetProperty("used").GetBoolean(), o.GetProperty("who").GetString() ?? "",
                o.TryGetProperty("held", out var h) && h.ValueKind == JsonValueKind.True)).ToArray();
            var seats = s.GetProperty("seats").EnumerateArray().Select(x => (x.GetProperty("who").GetString() ?? "",
                x.TryGetProperty("held", out var h) && h.ValueKind == JsonValueKind.True)).ToArray();
            if (objects.Length != 3 || seats.Length != 2) return null;
            for (int i = 0; i < 3; i++)
            {
                var o = objects[i];
                if (o.P.Length != 3 || o.Q.Length != 4 || o.P.Concat(o.Q).Any(v => !double.IsFinite(v)) || !double.IsFinite(o.Ml) || o.Ml < 0
                    || o.Ml > MaxMl[i] + 1e-6 || o.Who.Length > 32) return null;
            }
            return new(r, food, objects, seats);
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { return null; }
    }

    /// <summary>The welcome's snapshot (then our `get`, which resumes what this key held) and every `pc` message.</summary>
    internal void Receive(string kind, JsonElement m, Action<string, string[]> add)
    {
        if (kind == "w")
        {
            Reset();
            if (!m.TryGetProperty("picnic", out var p) || Parse(p) is not { } s) return; // (an older room: no picnic)
            state = s;
            Ask("get", JsonSerializer.Serialize(new { t = "pc", k = "get", key = Key, n = ++n }));
            return;
        }
        if (kind != "pc" || state == null) return;
        if (m.TryGetProperty("s", out var snap) && Parse(snap) is { } next && next.R >= state.R) state = next;
        if (pending == null || !m.TryGetProperty("n", out var nv) || nv.ValueKind != JsonValueKind.Number || nv.GetInt64() != pending.N) return;
        bool ok = m.TryGetProperty("ok", out var o) && o.ValueKind == JsonValueKind.True;
        string k = pending.Kind;
        pending = null;
        if (k == "get") { ready = ok; return; }
        if (k == "sweep") return; // #2355: the orphan sweep (its snapshot came above)
        string why = m.TryGetProperty("why", out var w) && w.ValueKind == JsonValueKind.String
            ? new string(w.GetString()!.Where(c => !char.IsControl(c)).Take(80).ToArray()) : "Picknicken har ändrats – försök igen";
        if (ok) add("pkok", [k]); else add("pkno", [k, why]);
    }

    void Ask(string kind, string json) => pending = new(json, kind, n);

    static bool Number(string s, out double v) =>
        double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out v) && double.IsFinite(v) && Math.Abs(v) < 1e7;

    /// <summary>`shared pk k [i] [x y z yaw]` from the game (PicnicClient.request); false while waiting or not ready.</summary>
    internal bool Offer(string[] f, Action<string, string[]> add)
    {
        if (f.Length < 3 || !Kinds.Contains(f[2])) return false;
        string k = f[2];
        if (state == null || !ready || pending != null) { add("pkno", [k, "Picknicken väntar på rummet"]); return false; }
        int i = -1;
        if (k != "stand" && (f.Length < 4 || !int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out i)
            || i > (k is "bite" or "sit" or "pour" or "sip" ? 1 : 2))) return false;
        var body = new Dictionary<string, object> { ["t"] = "pc", ["k"] = k, ["key"] = Key, ["n"] = ++n, ["r"] = state.R };
        if (k != "stand") body["i"] = i;
        if (k == "put")
        {
            if (f.Length != 8 || !Number(f[4], out double x) || !Number(f[5], out double y) || !Number(f[6], out double z) || !Number(f[7], out double yaw))
            { n--; return false; }
            body["p"] = ThingSpace.WebPlace(x, y, z);
            body["q"] = ThingSpace.WebTurn(0, yaw, 0);
        }
        else if (f.Length != (k == "stand" ? 3 : 4)) { n--; return false; }
        Ask(k, JsonSerializer.Serialize(body));
        return true;
    }

    /// <summary>The waiting request, when it is due (first time, or again after ResendMs without an answer).</summary>
    internal string? Next()
    {
        long now = Clock();
        if (pending == null)
        {
            // #2355: PicnicClient.update's orphanGet: something held with nobody behind it, at most every half lease
            if (!ready || state == null || !state.Objects.Any(o => o.Held && o.Who.Length == 0) && !state.Seats.Any(x => x.Held && x.Who.Length == 0)
                || orphanGet != long.MinValue && now - orphanGet <= LeaseMs / 2) return null;
            orphanGet = now;
            Ask("sweep", JsonSerializer.Serialize(new { t = "pc", k = "get", key = Key, n = ++n, r = state.R }));
        }
        if (pending is not { } due || due.At != long.MinValue && now - due.At < ResendMs) return null;
        due.At = now;
        return due.Json;
    }

    static string N(double v) => (Math.Round(v, 3) + 0.0).ToString("0.###", CultureInfo.InvariantCulture);

    internal IEnumerable<string> Rows(string own)
    {
        if (state == null) yield break;
        bool Mine(string who) => who.Length > 0 && (who == own || own.Length > 16 && who == own[..16]);
        yield return string.Join('\t', "pk", ready ? "1" : "0", state.R.ToString(CultureInfo.InvariantCulture),
            state.Food[0].ToString(CultureInfo.InvariantCulture), state.Food[1].ToString(CultureInfo.InvariantCulture));
        for (int i = 0; i < 3; i++)
        {
            var o = state.Objects[i];
            yield return string.Join('\t', [ "pko", i.ToString(CultureInfo.InvariantCulture), .. ThingSpace.UnrealPose(o.P, o.Q).Select(N), N(o.Ml),
                o.Used ? "1" : "0", o.Held ? "1" : "0", o.Held && Mine(o.Who) ? "1" : "0" ]);
        }
        for (int i = 0; i < 2; i++)
            yield return string.Join('\t', "pks", i.ToString(CultureInfo.InvariantCulture), state.Seats[i].Held ? "1" : "0",
                state.Seats[i].Held && Mine(state.Seats[i].Who) ? "1" : "0");
    }
}
