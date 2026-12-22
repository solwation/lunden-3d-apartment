using System.Diagnostics;
using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #2684: the room's campus football (cloudflare/football.js RoomFootball, src/footballwire.js, src/football.js). The room
// owns the match: it moves the balls, counts the goals and keeps the score; a client only sends `take`, `drop`, `kick` and `q`
// for one of the two balls (`{ t: 'ft', k, b, n, d?, w?, l? }`, `n` rising) and predicts from the last snapshot
// (`{ t: 'ft', p: 1, s }`, also the welcome's `football`). The game sends `shared ft k b [dx dz w loft]` (the direction in
// the web's x/z) and reads one row:
//   football key ageMs score0 score1 + 2 x (u v du dv h climb owner resetIn)
// in the pitch's frame in cm (tools/unreal-engine/football-contract.json): key = epoch:v:at (a new key is a new room
// state), ageMs = how old the state is now, owner 0 free / 1 ours / 2 another player's (then u v are that player's feet
// now, from their last presence, as src/footballphysics.js footballFeet), resetIn = seconds until the ball goes home.
internal sealed class SharedFootball
{
    // src/config.js FOOTBALL (SharedFootballTests checks them against the room's own snapshots)
    const double AtX = -262, AtZ = -21, Yaw = 0, FootAhead = .65, Width = 16, Length = 24, Runoff = 2, Goal = 1.3;
    static readonly HashSet<string> Kinds = ["take", "drop", "kick", "q"]; // (q: "where is the match now", src/football.js confirmAt)

    // #2876: keep cumulative credits separate from the 21-field match row read by existing games.
    // The profile owns the history of previous socket ids in this epoch (src/footballcredit.js).
    string? credits;
    JsonElement? state;
    long received;
    long sequence;
    readonly Dictionary<string, (double X, double Z, double R)> players = [];

    internal void Reset() { state = null; credits = null; players.Clear(); }

    static string N(double v) => (Math.Round(v, 3) + 0.0).ToString("0.###", CultureInfo.InvariantCulture);

    /// <summary>`shared ft k b [dx dz w loft]` from the game, as the room's { t: 'ft', k, b, n, d?, w?, l? }.</summary>
    internal string? Offer(string[] f)
    {
        if (f.Length < 4 || !Kinds.Contains(f[2]) || f[3] is not ("0" or "1")) return null;
        int ball = f[3] == "1" ? 1 : 0;
        if (f[2] != "kick") return f.Length == 4 ? JsonSerializer.Serialize(new { t = "ft", k = f[2], b = ball, n = ++sequence }) : null;
        if (f.Length != 8 || f[6] is not ("0" or "1")) return null;
        double[] v = new double[3];
        foreach (var (text, i) in new[] { (f[4], 0), (f[5], 1), (f[7], 2) })
            if (!double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) || !double.IsFinite(v[i])) return null;
        double length = Math.Sqrt(v[0] * v[0] + v[1] * v[1]);
        if (length < 1e-6 || v[2] < 0 || v[2] > 1) return null;
        double[] d = [Math.Round(v[0] / length, 6) + 0.0, Math.Round(v[1] / length, 6) + 0.0];
        return JsonSerializer.Serialize(new { t = "ft", k = "kick", b = ball, n = ++sequence, d, w = f[6] == "1" ? 1 : 0, l = Math.Round(v[2], 3) });
    }

    /// <summary>The welcome's `football`, every `ft` snapshot, and the players' presence (for the feet of a dribbler).</summary>
    internal void Receive(string kind, JsonElement m)
    {
        switch (kind)
        {
            case "w":
                Reset();
                if (m.TryGetProperty("ps", out var list) && list.ValueKind == JsonValueKind.Array)
                    foreach (var row in list.EnumerateArray()) Remember(row);
                if (m.TryGetProperty("football", out var football) && football.ValueKind == JsonValueKind.Object) Read(football);
                break;
            case "ft": Read(m); break;
            case "j" or "s": Remember(m); break;
            case "x" when m.TryGetProperty("i", out var gone) && gone.ValueKind == JsonValueKind.String: players.Remove(gone.GetString()!); break;
        }
    }

    void Remember(JsonElement row)
    {
        if (!row.TryGetProperty("i", out var i) || i.ValueKind != JsonValueKind.String) return;
        if (!row.TryGetProperty("p", out var p) || p.ValueKind != JsonValueKind.Array || p.GetArrayLength() != 3) return;
        if (!row.TryGetProperty("r", out var r) || r.ValueKind != JsonValueKind.Number) return;
        double[] xyz = p.EnumerateArray().Select(v => v.ValueKind == JsonValueKind.Number ? v.GetDouble() : double.NaN).ToArray();
        if (!xyz.All(double.IsFinite)) return;
        if (players.Count >= 64 && !players.ContainsKey(i.GetString()!)) return;
        players[i.GetString()!] = (xyz[0], xyz[2], r.GetDouble());
    }

    static bool ValidId(string? id, int max) => id is { Length: > 0 } && id.Length <= max &&
        id.All(c => char.IsAsciiLetterOrDigit(c) || c is '_' or '-');

    // src/footballwire.js cleanFootballSnapshot, FOOTBALL.creditPlayers and maxGoals.
    static string? Credits(JsonElement rows)
    {
        if (rows.ValueKind != JsonValueKind.Array || rows.GetArrayLength() > 48) return null;
        var seen = new HashSet<string>();
        var fields = new System.Text.StringBuilder();
        foreach (var row in rows.EnumerateArray())
        {
            if (row.ValueKind != JsonValueKind.Array || row.GetArrayLength() != 2 ||
                row[0].ValueKind != JsonValueKind.String || row[0].GetString() is not { } id ||
                !ValidId(id, 8) || !seen.Add(id) || row[1].ValueKind != JsonValueKind.Number ||
                !row[1].TryGetInt32(out int count) || count is < 0 or > 1_000_000) return null;
            fields.Append('\t').Append(id).Append('\t').Append(count.ToString(CultureInfo.InvariantCulture));
        }
        return fields.ToString();
    }

    void Read(JsonElement m)
    {
        if (!m.TryGetProperty("p", out var p) || p.ValueKind != JsonValueKind.Number || !p.TryGetInt32(out int protocol) || protocol != 1) return;
        if (!m.TryGetProperty("s", out var s) || s.ValueKind != JsonValueKind.Object) return;
        try
        {
            string epoch = s.GetProperty("epoch").GetString()!;
            long v = s.GetProperty("v").GetInt64();
            if (!ValidId(epoch, 24) || v is < 0 or > int.MaxValue) return;
            if (state is { } old && (old.GetProperty("epoch").GetString() != epoch || old.GetProperty("v").GetInt64() > v)) return;
            string? next = null;
            if (s.TryGetProperty("credits", out var rows) && (next = Credits(rows)) == null) return;
            if (s.GetProperty("balls").GetArrayLength() != 2 || s.GetProperty("score").GetArrayLength() != 2) return;
            state = s.Clone();
            credits = next;
            received = Stopwatch.GetTimestamp();
        }
        catch (Exception e) when (e is KeyNotFoundException or InvalidOperationException or FormatException) { }
    }

    /// <summary>src/footballphysics.js footballLocal / footballFeet (yaw 0 at the campus pitch, but kept general).</summary>
    internal static (double U, double V) Feet(double x, double z, double r)
    {
        double c = Math.Cos(Yaw), s = Math.Sin(Yaw), dx = x - AtX, dz = z - AtZ, a = r - Yaw;
        return (dx * c - dz * s - Math.Sin(a) * FootAhead, dx * s + dz * c - Math.Cos(a) * FootAhead);
    }

    internal IEnumerable<string> Rows(string own)
    {
        if (state is not { } s) yield break;
        string? row = null;
        try
        {
            long at = s.GetProperty("at").GetInt64();
            double age = Stopwatch.GetElapsedTime(received).TotalMilliseconds;
            var score = s.GetProperty("score").EnumerateArray().Select(x => x.GetInt64()).ToArray();
            var cells = new List<string> { "football", $"{s.GetProperty("epoch").GetString()}:{s.GetProperty("v").GetInt64()}:{at}",
                N(age), score[0].ToString(CultureInfo.InvariantCulture), score[1].ToString(CultureInfo.InvariantCulture) };
            foreach (var b in s.GetProperty("balls").EnumerateArray())
            {
                double[] pos = b.GetProperty("p").EnumerateArray().Select(x => x.GetDouble()).ToArray();
                double[] vel = b.GetProperty("vel").EnumerateArray().Select(x => x.GetDouble()).ToArray();
                double h = b.TryGetProperty("h", out var hh) && hh.ValueKind == JsonValueKind.Number ? hh.GetDouble() : 0;
                double vy = b.TryGetProperty("vy", out var yy) && yy.ValueKind == JsonValueKind.Number ? yy.GetDouble() : 0;
                string? owner = b.GetProperty("owner").ValueKind == JsonValueKind.String ? b.GetProperty("owner").GetString() : null;
                int who = owner == null ? 0 : owner == own ? 1 : 2;
                if (who == 2 && players.TryGetValue(owner!, out var a))
                {
                    var (u, v) = Feet(a.X, a.Z, a.R);
                    if (Math.Abs(u) <= Width / 2 + Runoff && Math.Abs(v) <= Length / 2 + Runoff + Goal) pos = [u, v];
                }
                long reset = b.GetProperty("reset").GetInt64();
                cells.AddRange([N(pos[0] * 100), N(pos[1] * 100), N(vel[0] * 100), N(vel[1] * 100), N(h * 100), N(vy * 100),
                    who.ToString(CultureInfo.InvariantCulture), N(reset > 0 ? Math.Max(1, reset - at) / 1000.0 : 0)]);
            }
            row = string.Join('\t', cells);
        }
        catch (Exception e) when (e is KeyNotFoundException or InvalidOperationException or FormatException) { }
        if (row == null) yield break;
        yield return row;
        if (credits != null && ValidId(own, 8))
            yield return $"football-credits\t{s.GetProperty("epoch").GetString()}\t{own}{credits}";
    }
}
