using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2688: the home TVs' shared state (#2257: cloudflare/cinema.js RoomCinema, one per TV_MEDIA screen lounge / bedroom1 /
// bedroom3; src/tvmedia.js TVMedia and src/cinemaplayer.js CinemaPlayer.shareTv). The room owns each screen: { q, owner,
// name, video, playing, position, at, tv: { on, ch } } goes to everybody the room counts as in front of that TV (its own
// presence check, src/config.js tvViewer on the player's presence), as soon as a player's presence comes in: a late join
// or a reconnect gets the screen at once. Only the controlling player may change it; an ordinary on/off or channel is a
// short claim, `tv`, release (shareTv). The game sends `shared tv screen k q [on ch | v | p]` (claim, release, get, tv,
// select v, play, pause p, seek p, stop) and reads one row per screen it has heard about:
//   hometv screen q owner on ch video playing position name
// owner 0 nobody / 1 us / 2 somebody else; on -1 while the room has no ordinary picture for the screen (no `tv` yet),
// else 0 / 1 with ch the room's channel; position in seconds now (CinemaPlayer.position). A refusal of our command is the
// event `seq tvno screen why`. The BIO (no `screen`) is SharedCinema's (#2678) and the computers' screens stay out.
internal sealed partial class SharedHomeTv
{
    const double MaxPosition = 604800; // PLAYROOM.cinemaSync.maxPosition
    const int ChannelLimit = 64;       // TV_MEDIA.channelLimit
    internal static readonly string[] Screens = ["lounge", "bedroom1", "bedroom3"]; // TV_MEDIA.screens
    static readonly HashSet<string> Kinds = ["claim", "release", "get", "tv", "select", "play", "pause", "seek", "stop"];
    static readonly HashSet<string> Reasons = ["owned", "owner", "stale", "away", "empty"];

    [GeneratedRegex("^[A-Za-z0-9_-]{11}$")]
    private static partial Regex Video();

    sealed record State(long Q, string? Owner, string Name, string Video, bool Playing, double Position, double At, double ServerNow,
        long Received, int On, int Channel);
    readonly Dictionary<string, State> states = [];

    internal void Reset() => states.Clear();

    static string N(double v) => (Math.Round(v, 3) + 0.0).ToString("0.###", CultureInfo.InvariantCulture);

    /// <summary>`shared tv screen k q [on ch | v | p]` from the game, as the room's { t: 'cinema', screen, k, q, … } (cleanCinema).</summary>
    internal static string? Offer(string[] f)
    {
        if (f.Length < 5 || !Screens.Contains(f[2]) || !Kinds.Contains(f[3])
            || !long.TryParse(f[4], NumberStyles.None, CultureInfo.InvariantCulture, out long q)) return null;
        string screen = f[2];
        switch (f[3])
        {
            case "claim" or "release" or "get" when f.Length == 5:
                return JsonSerializer.Serialize(new { t = "cinema", k = f[3], screen });
            case "play" or "stop" when f.Length == 5:
                return JsonSerializer.Serialize(new { t = "cinema", k = f[3], q, screen });
            case "tv" when f.Length == 7 && f[5] is "0" or "1"
                && int.TryParse(f[6], NumberStyles.None, CultureInfo.InvariantCulture, out int ch) && ch < ChannelLimit:
                return JsonSerializer.Serialize(new { t = "cinema", k = "tv", q, screen, on = f[5] == "1", ch });
            case "select" when f.Length == 6 && Video().IsMatch(f[5]):
                return JsonSerializer.Serialize(new { t = "cinema", k = "select", q, screen, v = f[5] });
            case "pause" or "seek" when f.Length == 6 && double.TryParse(f[5], NumberStyles.Float, CultureInfo.InvariantCulture, out double p)
                && double.IsFinite(p) && p >= 0 && p <= MaxPosition:
                return JsonSerializer.Serialize(new { t = "cinema", k = f[3], q, screen, p = Math.Round(p, 3) });
            default: return null;
        }
    }

    /// <summary>The welcome (a new connection forgets every screen) and every `cinema` message for a home TV.</summary>
    internal void Receive(string kind, JsonElement m, Action<string, string[]> add)
    {
        if (kind == "w") { Reset(); return; }
        if (kind != "cinema" || !m.TryGetProperty("screen", out var sc) || sc.ValueKind != JsonValueKind.String
            || !Screens.Contains(sc.GetString()) || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        string screen = sc.GetString()!;
        if (k.GetString() == "no")
        {
            if (m.TryGetProperty("why", out var why) && why.ValueKind == JsonValueKind.String && Reasons.Contains(why.GetString()!))
                add("tvno", [screen, why.GetString()!]);
            return;
        }
        if (k.GetString() != "state" || !m.TryGetProperty("s", out var s) || s.ValueKind != JsonValueKind.Object) return;
        try
        {
            long q = s.GetProperty("q").GetInt64();
            string video = s.GetProperty("video").GetString()!;
            double position = s.GetProperty("position").GetDouble(), at = s.GetProperty("at").GetDouble(), now = m.GetProperty("now").GetDouble();
            if (q < 0 || video.Length != 0 && !Video().IsMatch(video) || !double.IsFinite(position) || !double.IsFinite(at) || !double.IsFinite(now)) return;
            if (states.TryGetValue(screen, out var old) && q < old.Q) return; // (an older state arriving late, as CinemaPlayer.receive)
            int on = -1, channel = 0;
            if (s.TryGetProperty("tv", out var tv) && tv.ValueKind == JsonValueKind.Object)
            {
                int c = tv.GetProperty("ch").GetInt32();
                if (c < 0 || c >= ChannelLimit) return;
                on = tv.GetProperty("on").GetBoolean() ? 1 : 0;
                channel = c;
            }
            var owner = s.GetProperty("owner");
            string name = s.TryGetProperty("name", out var n) && n.ValueKind == JsonValueKind.String
                ? new string(n.GetString()!.Where(c => !char.IsControl(c)).Take(20).ToArray()) : "";
            states[screen] = new(q, owner.ValueKind == JsonValueKind.String ? owner.GetString() : null, name, video,
                s.GetProperty("playing").GetBoolean(), position, at, now, Environment.TickCount64, on, channel);
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { }
    }

    internal bool Owns(string screen, string own) => states.TryGetValue(screen, out var s) && Owner(s.Owner, own) == 1;
    static int Owner(string? owner, string own) => owner == null ? 0 : owner == own || own.Length > 16 && owner == own[..16] ? 1 : 2;

    /// <summary>One row per home TV the room has told us about (none before it counts us in front of that TV).</summary>
    internal IEnumerable<string> Rows(string own)
    {
        foreach (string screen in Screens)
        {
            if (!states.TryGetValue(screen, out var s)) continue;
            int owner = Owner(s.Owner, own);
            double position = s.Position;
            if (s.Playing) position += Math.Max(0, (s.ServerNow - s.At) / 1000) + (Environment.TickCount64 - s.Received) / 1000.0;
            position = Math.Min(MaxPosition, position);
            yield return string.Join('\t', "hometv", screen, s.Q.ToString(CultureInfo.InvariantCulture), owner.ToString(CultureInfo.InvariantCulture),
                s.On.ToString(CultureInfo.InvariantCulture), s.Channel.ToString(CultureInfo.InvariantCulture), s.Video, s.Playing ? "1" : "0",
                N(Math.Round(position, 1)), PresencePacket.EncodeName(s.Name));
        }
    }
}
