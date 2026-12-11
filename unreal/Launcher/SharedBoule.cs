using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #2681: the room's shared courtyard boule (cloudflare/roomboule.js, src/boulesync.js, src/bouleclient.js) for the game.
// The room is authoritative: it plays every command with its own seed and sends the result to everybody ({ t: 'bl', v,
// e: { q, rules, objects }, seats, action? }, also in the welcome as `boule`). The game sends only commands
// (`shared bl k q [x y]`: k t throw / c collect / m new round / r new game / g fetch, the aim in Unreal cm) and draws:
// `boule q phase turn jackTeam round left0 left1 score0 score1 invalidJack roundPoints` + 7 x (active x y) in Unreal cm,
// and while a throw is still running `boulea q index fromX fromY fromZ toX toY vx vy flight arc elapsedMs ms`, the throw's
// flight from the room's seed (src/boulesync.js playBoule), so the game's own physics can roll it out before it takes
// the room's end state. A refusal (`why`) is the event `blw why`.
internal sealed class SharedBoule
{
    const int Version = 1; // BOULE.sync.version
    // src/config.js BOULE, COURTYARD.boule (metres; SharedBouleTests checks them against the real web throw)
    const double X0 = -36.4, X1 = -33.2, Z0 = 20, Z1 = 28.8, Edge = .08, BallR = .0375, JackR = .015, Surface = .03,
        MinLand = .4, Roll = .5, Friction = 1.6, Scatter = .025, Flight = .45, FlightPerM = .07, Arc = .25, MaxCoord = 1000;
    internal static readonly double CircleX = (X0 + X1) / 2, CircleZ = Z0 + .7;
    static readonly string[] Phases = ["jack", "ball", "done", "over"];
    static readonly HashSet<string> Commands = ["t", "c", "m", "r", "g"];
    static readonly HashSet<string> Reasons = ["away", "turn", "busy", "stale", "fast", "over", "phase", "simulation", "command"];

    string? state, action;
    bool capable;

    internal void Reset() { state = action = null; capable = false; }

    static string N(double v) => Math.Round(v, 3).ToString("0.###", CultureInfo.InvariantCulture);

    /// <summary>`shared bl k q [x y]` from the game, as the room's { t: 'bl', k, q, aim? } (src/boulesync.js cleanBoule).</summary>
    internal string? Offer(string[] f)
    {
        if (f.Length < 4 || !Commands.Contains(f[2]) || !long.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out long q)) return null;
        if (f[2] != "t") return f.Length == 4 ? JsonSerializer.Serialize(new { t = "bl", k = f[2], q }) : null;
        if (f.Length != 6 || !double.TryParse(f[4], NumberStyles.Float, CultureInfo.InvariantCulture, out double x)
            || !double.TryParse(f[5], NumberStyles.Float, CultureInfo.InvariantCulture, out double y)) return null;
        double[] aim = [Math.Round(x / 100, 4) + 0.0, Math.Round(y / 100, 4) + 0.0];
        if (!aim.All(v => double.IsFinite(v) && Math.Abs(v) < MaxCoord)) return null;
        return JsonSerializer.Serialize(new { t = "bl", k = "t", q, aim });
    }

    /// <summary>The welcome's `boule` and every `bl`; refusals go out through `add` as events.</summary>
    internal void Receive(string kind, JsonElement m, Action<string, string[]> add)
    {
        if (kind == "w")
        {
            Reset();
            if (m.TryGetProperty("boule", out var snap) && snap.ValueKind == JsonValueKind.Object) Read(snap, null);
            return;
        }
        if (kind != "bl") return;
        string? why = m.TryGetProperty("why", out var w) && w.ValueKind == JsonValueKind.String ? w.GetString() : null;
        Read(m, why);
        if (why != null && Reasons.Contains(why)) add("blw", [why]);
    }

    void Read(JsonElement m, string? why)
    {
        if (!m.TryGetProperty("v", out var v) || v.ValueKind != JsonValueKind.Number || v.GetInt32() != Version) return;
        if (!m.TryGetProperty("e", out var e) || e.ValueKind != JsonValueKind.Object || !e.TryGetProperty("q", out var qe)
            || !qe.TryGetInt64(out long q) || q < 0) return;
        string? row = StateRow(q, e);
        if (row == null) return;
        capable = true;
        state = row;
        action = m.TryGetProperty("action", out var a) && a.ValueKind == JsonValueKind.Object ? ActionRow(q, a) : null;
    }

    static string? StateRow(long q, JsonElement e)
    {
        try
        {
            var r = e.GetProperty("rules");
            int phase = Array.IndexOf(Phases, r.GetProperty("phase").GetString());
            if (phase < 0) return null;
            int[] Ints(string key) => r.GetProperty(key).EnumerateArray().Select(x => x.GetInt32()).ToArray();
            int[] left = Ints("left"), scores = Ints("scores");
            if (left.Length != 2 || scores.Length != 2) return null;
            string message = r.TryGetProperty("message", out var msg) && msg.ValueKind == JsonValueKind.String ? msg.GetString()! : "";
            int points = r.TryGetProperty("last", out var last) && last.ValueKind == JsonValueKind.Object && last.TryGetProperty("points", out var p)
                && p.ValueKind == JsonValueKind.Number ? p.GetInt32() : 0;
            var objects = e.GetProperty("objects").EnumerateArray().ToArray();
            if (objects.Length != 7) return null;
            var cells = new List<string> { "boule", q.ToString(CultureInfo.InvariantCulture), phase.ToString(CultureInfo.InvariantCulture),
                r.GetProperty("turn").GetInt32().ToString(CultureInfo.InvariantCulture), r.GetProperty("jackTeam").GetInt32().ToString(CultureInfo.InvariantCulture),
                r.GetProperty("mene").GetInt32().ToString(CultureInfo.InvariantCulture), left[0].ToString(CultureInfo.InvariantCulture),
                left[1].ToString(CultureInfo.InvariantCulture), scores[0].ToString(CultureInfo.InvariantCulture), scores[1].ToString(CultureInfo.InvariantCulture),
                message.StartsWith("Lillen hamnade fel", StringComparison.Ordinal) ? "1" : "0", points.ToString(CultureInfo.InvariantCulture) };
            foreach (var o in objects)
            {
                double x = o.GetProperty("x").GetDouble(), z = o.GetProperty("z").GetDouble();
                if (!double.IsFinite(x) || !double.IsFinite(z)) return null;
                cells.AddRange([o.GetProperty("active").GetBoolean() ? "1" : "0", N(x * 100), N(z * 100)]);
            }
            return string.Join('\t', cells);
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { return null; }
    }

    /// <summary>src/boulesync.js playBoule's flight for a throw (the room's seed and launch point), in Unreal cm.</summary>
    internal static (int Index, double[] From, double[] To, double[] Velocity, double Flight, double Arc)? Throw(JsonElement start, double[] aim, uint seed, double[] from)
    {
        var rules = start.GetProperty("rules");
        string phase = rules.GetProperty("phase").GetString()!;
        if (phase is not ("jack" or "ball") || rules.TryGetProperty("over", out var over) && over.GetBoolean()) return null;
        int turn = rules.GetProperty("turn").GetInt32();
        var objects = start.GetProperty("objects").EnumerateArray().ToArray();
        int index = phase == "jack" ? 0 : Array.FindIndex(objects, o => o.GetProperty("id").GetInt32() > 0 && o.GetProperty("team").GetInt32() == turn
            && (phase == "jack" || !o.GetProperty("active").GetBoolean()));
        if (index < 0) return null;
        double r = index == 0 ? JackR : BallR;
        double tx = Math.Min(X1 - Edge - r, Math.Max(X0 + Edge + r, aim[0])), tz = Math.Min(Z1 - Edge - r, Math.Max(Z0 + Edge + r, aim[1]));
        double dx = tx - CircleX, dz = tz - CircleZ, dist = Math.Sqrt(dx * dx + dz * dz);
        if (dist < 1e-3) { dx = 0; dz = 1; } else { dx /= dist; dz /= dist; }
        double Random() { seed = unchecked(seed * 1664525u + 1013904223u); return seed / 4294967296.0; }
        double G() { double a = Random(), b = Random(); return Math.Sqrt(-2 * Math.Log(1 - a * .999)) * Math.Cos(2 * Math.PI * b); }
        double land = Math.Max(MinLand, dist - Roll), v = Math.Sqrt(2 * Friction * Math.Max(0, dist - land));
        double lx = CircleX + dx * land + G() * Scatter * dist, lz = CircleZ + dz * land + G() * Scatter * dist;
        return (index, [from[0] * 100, from[2] * 100, from[1] * 100], [lx * 100, lz * 100, (Surface + r) * 100],
            [dx * v * 100, dz * v * 100], Flight + FlightPerM * dist, Arc * dist * 100);
    }

    static string? ActionRow(long q, JsonElement a)
    {
        try
        {
            var cmd = a.GetProperty("cmd");
            if (cmd.GetProperty("k").GetString() != "t") return null;
            double[] aim = cmd.GetProperty("aim").EnumerateArray().Select(x => x.GetDouble()).ToArray();
            double[] from = a.GetProperty("from").EnumerateArray().Select(x => x.GetDouble()).ToArray();
            if (aim.Length != 2 || from.Length != 3) return null;
            var t = Throw(a.GetProperty("start"), aim, a.GetProperty("seed").GetUInt32(), from);
            if (t is not { } x) return null;
            long elapsed = a.TryGetProperty("elapsed", out var el) && el.ValueKind == JsonValueKind.Number ? el.GetInt64() : 0;
            return string.Join('\t', new[] { "boulea", q.ToString(CultureInfo.InvariantCulture), x.Index.ToString(CultureInfo.InvariantCulture) }
                .Concat(x.From.Select(N)).Concat(x.To.Take(2).Select(N)).Concat(x.Velocity.Select(N))
                .Concat([N(x.Flight), N(x.Arc), elapsed.ToString(CultureInfo.InvariantCulture), a.GetProperty("ms").GetInt64().ToString(CultureInfo.InvariantCulture)]));
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { return null; }
    }

    /// <summary>The rows for the game's shared table (none before the room has said anything about boule).</summary>
    internal IEnumerable<string> Rows()
    {
        if (!capable || state == null) yield break;
        yield return state;
        if (action != null) yield return action;
    }
}
