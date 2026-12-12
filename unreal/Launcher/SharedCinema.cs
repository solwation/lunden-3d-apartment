using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2678: the BIO's shared film (cloudflare/cinema.js RoomCinema, src/cinemaplayer.js CinemaPlayer) for the game. The room
// is authoritative: one state per players room { q, owner, name, video, playing, position, at } sent to everybody inside
// the clubhouse (`{ t: 'cinema', k: 'state', s, now }`, also as soon as a player's presence enters it: a late join or a
// reconnect gets the current film at once) and a refusal of our own command (`{ t: 'cinema', k: 'no', why }`). Only the
// controlling player may change it; control is claimed and released. The game sends `shared ci k q [v | p]` (claim,
// release, get, select v, play, pause p, seek p, stop) and reads one row:
//   cinema q owner video playing position name
// owner 0 nobody / 1 us / 2 somebody else, position in seconds now (the room's position moved on by the time it has
// played since, as CinemaPlayer.position does). A refusal is the event `seq cin why`. The home TVs and computers
// (`screen`) are other screens (#2354) and stay out.
internal sealed partial class SharedCinema
{
    const double MaxPosition = 604800; // PLAYROOM.cinemaSync.maxPosition
    static readonly HashSet<string> Kinds = ["claim", "release", "get", "select", "play", "pause", "stop", "seek"];
    static readonly HashSet<string> Reasons = ["off", "owned", "owner", "stale", "away", "empty"];

    [GeneratedRegex("^[A-Za-z0-9_-]{11}$")]
    private static partial Regex Video();

    sealed record State(long Q, string? Owner, string Name, string Video, bool Playing, double Position, double At, double ServerNow, long Received);
    State? state;

    internal void Reset() => state = null;

    static string N(double v) => (Math.Round(v, 3) + 0.0).ToString("0.###", CultureInfo.InvariantCulture);

    /// <summary>`shared ci k q [v | p]` from the game, as the room's { t: 'cinema', k, q, v?, p? } (cloudflare/cinema.js cleanCinema).</summary>
    internal static string? Offer(string[] f)
    {
        if (f.Length < 4 || !Kinds.Contains(f[2]) || !long.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out long q)) return null;
        switch (f[2])
        {
            case "claim" or "release" or "get" when f.Length == 4:
                return JsonSerializer.Serialize(new { t = "cinema", k = f[2] });
            case "play" or "stop" when f.Length == 4:
                return JsonSerializer.Serialize(new { t = "cinema", k = f[2], q });
            case "select" when f.Length == 5 && Video().IsMatch(f[4]):
                return JsonSerializer.Serialize(new { t = "cinema", k = "select", q, v = f[4] });
            case "pause" or "seek" when f.Length == 5 && double.TryParse(f[4], NumberStyles.Float, CultureInfo.InvariantCulture, out double p)
                && double.IsFinite(p) && p >= 0 && p <= MaxPosition:
                return JsonSerializer.Serialize(new { t = "cinema", k = f[2], q, p = Math.Round(p, 3) });
            default: return null;
        }
    }

    /// <summary>Every `cinema` message for the BIO (not a `screen`'s); a refusal goes out through `add` as an event.</summary>
    internal void Receive(string kind, JsonElement m, Action<string, string[]> add)
    {
        if (kind == "w") { Reset(); return; }
        if (kind != "cinema" || m.TryGetProperty("screen", out _) || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        if (k.GetString() == "no")
        {
            if (m.TryGetProperty("why", out var why) && why.ValueKind == JsonValueKind.String && Reasons.Contains(why.GetString()!))
                add("cin", [why.GetString()!]);
            return;
        }
        if (k.GetString() != "state" || !m.TryGetProperty("s", out var s) || s.ValueKind != JsonValueKind.Object) return;
        try
        {
            long q = s.GetProperty("q").GetInt64();
            string video = s.GetProperty("video").GetString()!;
            double position = s.GetProperty("position").GetDouble(), at = s.GetProperty("at").GetDouble(), now = m.GetProperty("now").GetDouble();
            if (q < 0 || video.Length != 0 && !Video().IsMatch(video) || !double.IsFinite(position) || !double.IsFinite(at) || !double.IsFinite(now)) return;
            if (state != null && q < state.Q) return; // (an older state arriving late, as CinemaPlayer.receive)
            var owner = s.GetProperty("owner");
            string name = s.TryGetProperty("name", out var n) && n.ValueKind == JsonValueKind.String
                ? new string(n.GetString()!.Where(c => !char.IsControl(c)).Take(20).ToArray()) : "";
            state = new(q, owner.ValueKind == JsonValueKind.String ? owner.GetString() : null, name, video,
                s.GetProperty("playing").GetBoolean(), position, at, now, Environment.TickCount64);
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { }
    }

    internal bool Owns(string own) => state is { } s && Owner(s.Owner, own) == 1;
    static int Owner(string? owner, string own) => owner == null ? 0 : owner == own || own.Length > 16 && owner == own[..16] ? 1 : 2;

    /// <summary>The row for the game's shared table (none before the room has told us the BIO's state).</summary>
    internal IEnumerable<string> Rows(string own)
    {
        if (state is not { } s) yield break;
        int owner = Owner(s.Owner, own);
        double position = s.Position;
        if (s.Playing) position += Math.Max(0, (s.ServerNow - s.At) / 1000) + (Environment.TickCount64 - s.Received) / 1000.0;
        position = Math.Min(MaxPosition, position);
        yield return string.Join('\t', "cinema", s.Q.ToString(CultureInfo.InvariantCulture), owner.ToString(CultureInfo.InvariantCulture),
            s.Video, s.Playing ? "1" : "0", N(Math.Round(position, 1)), PresencePacket.EncodeName(s.Name));
    }
}
