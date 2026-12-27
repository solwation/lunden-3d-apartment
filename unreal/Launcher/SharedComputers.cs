using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2691: the computers' shared screens (#1577 src/computerhub.js ComputerHub, one cloudflare/cinema.js RoomCinema per
// COMPUTER_MEDIA station) and the onlookers' picture of a single-player game (#2241 src/screenshare.js, src/screenwire.js).
// Like the home TVs (SharedHomeTv.cs) the room owns each computer: { q, owner, name, power, app, … } goes to everybody it
// counts in that computer's room (computerViewer on the player's presence), at once on entering or after a reconnect. Only
// the controlling player changes the app; power is anybody's in reach while nobody else controls (RoomCinema.handle).
// The game sends `shared pc screen k q [on | app]` (claim, release, get, power 0|1, app name) and reads one row per
// computer the room has told it about, plus a refusal of its own command as an event:
//   pc screen q owner power app name video playing position   (owner 0 nobody / 1 us / 2 somebody else; power 0 / 1)
// #3221: the YouTube app's film as the home TVs' (SharedHomeTv.cs): `shared pc screen select q v`, `play`, `pause p`,
// `seek p` and `stop` from the controller; the row's video ('' none), playing 0 / 1 and the position in seconds now
// (CinemaPlayer.position). The room makes a selected film the computer's app (RoomCinema.handle: select -> app youtube).
//   seq pcno screen why
// The controller's Klossar picture: the game offers `shared scr screen blocks cells piece turn x y next score lines level mode`
// (cells: rows × cols digits, 0 empty or 1 + the piece's index in src/blocks.js SHAPES order; piece / next -1 for none;
// mode r running, o over, i idle); this file writes the web's encodeBlocks text and sends the newest one at most
// SCREEN_SHARE.hz a second (unchanged every keyMs), numbered like ComputerHub.frameSeq. A relayed frame of the screen's
// current owner (and app) comes back decoded the same strict way as decodeBlocks, as ScreenFeed keeps it:
//   pcscr screen n cells piece turn x y next score lines level mode      (only while fresh: SCREEN_SHARE.staleMs)
// #2695: Meteoriter's picture the same way both ways (SharedMeteors.cs: `shared scr screen meteors …` and `pcmet` rows).
internal sealed partial class SharedComputers
{
    // COMPUTER_MEDIA.stations: id, the floor it stands on (y) and its room `bounds` [x0, x1, z0, z1] (computerViewer).
    internal sealed record Station(string Id, double Floor, double X0, double X1, double Z0, double Z1);
    internal static readonly Station[] Stations = [
        new("pc-home", 3.25, 2.75, 5.57, 7.8, 12.52), new("laptop-home", 3.25, .18, 2.75, 7.8, 12.52),
        new("pc-lime", 0, -1496.94, -1491, -1505.2, -1498.46), new("pc-cyan", 0, -1496.94, -1491, -1505.2, -1498.46),
        new("pc-rose", 0, -1496.94, -1491, -1505.2, -1498.46), new("pc-amber", 0, -1496.94, -1491, -1505.2, -1498.46),
        new("pc-olof", 3.25, .18, 2.75, 7.8, 12.52)];
    const double FloorTolerance = .7;                                   // COMPUTER_MEDIA.floorTolerance
    static readonly string[] Apps = ["menu", "youtube", "snake", "blocks", "meteors", "nes"]; // cloudflare/cinema.js APPS
    static readonly HashSet<string> Kinds = ["claim", "release", "get", "power", "app", "select", "play", "pause", "seek", "stop"];
    const double MaxPosition = 604800; // PLAYROOM.cinemaSync.maxPosition
    static readonly HashSet<string> Reasons = ["off", "owned", "owner", "stale", "away", "empty"];
    // SCREEN_SHARE
    const int Hz = 4, KeyMs = 2000, StaleMs = 4000, MaxFrame = 300;
    const long OfferMs = 2500; // a picture the game stopped offering (it left the game) is not sent on as a key frame
    // BLOCKS and src/blocks.js SHAPES / BOX (the turns as the export's orientations and BlocksGame.rotate)
    const int Cols = 10, Height = 20;
    const string Types = "IOTSZJL";
    static readonly int[][] Shapes = [[0, 1, 1, 1, 2, 1, 3, 1], [1, 0, 2, 0, 1, 1, 2, 1], [1, 0, 0, 1, 1, 1, 2, 1],
        [1, 0, 2, 0, 0, 1, 1, 1], [0, 0, 1, 0, 1, 1, 2, 1], [0, 0, 0, 1, 1, 1, 2, 1], [2, 0, 0, 1, 1, 1, 2, 1]];
    static readonly int[] Box = [4, 4, 3, 3, 3, 3, 3];

    internal static bool IsStation(string id) => Stations.Any(s => s.Id == id);

    sealed record State(long Q, string? Owner, string Name, bool Power, string App, string Video = "", bool Playing = false,
        double Position = 0, double At = 0, double ServerNow = 0, long Received = 0);

    [GeneratedRegex("^[A-Za-z0-9_-]{11}$")] private static partial Regex Video();
    readonly Dictionary<string, State> states = [];
    sealed record Feed(string From, string App, long N, long At, string Row);
    readonly Dictionary<string, Feed> feeds = [];
    sealed record Outgoing(string F, long Offered, string App = "blocks");
    readonly Dictionary<string, Outgoing> offered = [];
    readonly Dictionary<string, (string F, long At)> sent = [];
    long frameSeq = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 250; // ComputerHub.frameSeq (a reconnect never falls behind)

    internal void Reset() { states.Clear(); feeds.Clear(); offered.Clear(); sent.Clear(); }

    /// <summary>The cells of piece `type` after `turn` quarter turns, as BlocksGame.rotate(1) gives them.</summary>
    static int[] Cells(int type, int turn)
    {
        int[] c = (int[])Shapes[type].Clone();
        if (type == 1) return c; // (O never turns)
        for (int t = 0; t < turn; t++)
            for (int i = 0; i < 8; i += 2) (c[i], c[i + 1]) = (Box[type] - 1 - c[i + 1], c[i]);
        return c;
    }

    /// <summary>`shared pc screen k q [on | app]` from the game, as the room's { t: 'cinema', screen, k, q, … } (cleanCinema).</summary>
    internal static string? Offer(string[] f)
    {
        if (f.Length < 5 || !IsStation(f[2]) || !Kinds.Contains(f[3])
            || !long.TryParse(f[4], NumberStyles.None, CultureInfo.InvariantCulture, out long q)) return null;
        string screen = f[2];
        return f[3] switch
        {
            "claim" or "release" or "get" when f.Length == 5 => JsonSerializer.Serialize(new { t = "cinema", k = f[3], screen }),
            "power" when f.Length == 6 && f[5] is "0" or "1" => JsonSerializer.Serialize(new { t = "cinema", k = "power", q, screen, on = f[5] == "1" }),
            "app" when f.Length == 6 && Apps.Contains(f[5]) => JsonSerializer.Serialize(new { t = "cinema", k = "app", q, screen, app = f[5] }),
            // #3221: the YouTube app's film (cleanCinema; SharedHomeTv.Offer)
            "play" or "stop" when f.Length == 5 => JsonSerializer.Serialize(new { t = "cinema", k = f[3], q, screen }),
            "select" when f.Length == 6 && Video().IsMatch(f[5]) => JsonSerializer.Serialize(new { t = "cinema", k = "select", q, screen, v = f[5] }),
            "pause" or "seek" when f.Length == 6 && double.TryParse(f[5], NumberStyles.Float, CultureInfo.InvariantCulture, out double p)
                && double.IsFinite(p) && p >= 0 && p <= MaxPosition
                => JsonSerializer.Serialize(new { t = "cinema", k = f[3], q, screen, p = Math.Round(p, 3) }),
            _ => null,
        };
    }

    static bool Int(string s, int lo, int hi, out int v) =>
        int.TryParse(s, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out v) && v >= lo && v <= hi && s == v.ToString(CultureInfo.InvariantCulture);

    /// <summary>`shared scr screen blocks …` from the game: the web's encodeBlocks text, kept as the screen's newest picture.</summary>
    internal bool OfferFrame(string[] f)
    {
        if (f.Length > 3 && f[3] == "meteors") // #2695
        {
            if (!IsStation(f[2]) || EncodeMeteors(f) is not { } m) return false;
            offered[f[2]] = new(m, Environment.TickCount64, "meteors");
            return true;
        }
        if (f.Length != 14 || !IsStation(f[2]) || f[3] != "blocks" || f[4].Length != Cols * Height || f[4].Any(c => c is < '0' or > '7')
            || !Int(f[5], -1, 6, out int piece) || !Int(f[6], 0, 3, out int turn) || !Int(f[7], -3, Cols, out int x) || !Int(f[8], -4, Height, out int y)
            || !Int(f[9], -1, 6, out int next) || !Int(f[10], 0, 999_999_999, out int score) || !Int(f[11], 0, 9_999_999, out int lines)
            || !Int(f[12], 0, 999, out int level) || f[13] is not ("r" or "o" or "i")) return false;
        var text = new StringBuilder();
        int empty = 0;
        foreach (char c in f[4])
        {
            if (c == '0') { empty++; continue; }
            if (empty > 0) { text.Append(empty.ToString(CultureInfo.InvariantCulture)); empty = 0; }
            text.Append(Types[c - '1']);
        }
        if (empty > 0) text.Append(empty.ToString(CultureInfo.InvariantCulture));
        text.Append('|');
        if (piece >= 0)
        {
            text.Append(Types[piece]);
            foreach (int v in Cells(piece, turn)) text.Append(v.ToString(CultureInfo.InvariantCulture));
            text.Append(CultureInfo.InvariantCulture, $",{x},{y}");
        }
        text.Append('|').Append(next >= 0 ? Types[next].ToString() : "").Append(CultureInfo.InvariantCulture, $"|{score},{lines},{level}|{f[13]}");
        if (text.Length > MaxFrame) return false;
        offered[f[2]] = new(text.ToString(), Environment.TickCount64);
        return true;
    }

    /// <summary>The newest picture that is due (ComputerHub.shareFrame / frameDue) while we control that computer and it runs
    /// the picture's game (Klossar, or #2695 Meteoriter); nothing while nobody else stands in that computer's room (the web's
    /// `watchers`).</summary>
    internal string? NextFrame(string own, Func<Station, bool> watched)
    {
        long now = Environment.TickCount64;
        foreach (var (screen, o) in offered)
        {
            if (now - o.Offered > OfferMs || states.GetValueOrDefault(screen) is not { Power: true } s || s.App != o.App || Owner(s, own) != 1) continue;
            if (sent.TryGetValue(screen, out var last) && (now - last.At < 1000 / Hz || o.F == last.F && now - last.At < KeyMs)) continue;
            if (!watched(Stations.First(x => x.Id == screen))) { sent.Remove(screen); continue; }
            sent[screen] = (o.F, now);
            return JsonSerializer.Serialize(new { t = "scr", screen, app = o.App, n = ++frameSeq, f = o.F });
        }
        return null;
    }

    /// <summary>computerViewer for a peer at Unreal centimetres (RoomPeer.Position).</summary>
    internal static bool Viewer(Station s, double[] p) =>
        Math.Abs(p[2] / 100 - s.Floor) <= FloorTolerance && p[0] / 100 >= s.X0 && p[0] / 100 <= s.X1 && p[1] / 100 >= s.Z0 && p[1] / 100 <= s.Z1;

    /// <summary>decodeBlocks: the frame as the game's row fields (cells … mode), or null if anything is out of bounds.</summary>
    internal static string? Decode(string f)
    {
        if (f.Length > MaxFrame) return null;
        string[] part = f.Split('|');
        if (part.Length != 5 || !BoardText().IsMatch(part[0])) return null;
        var cells = new StringBuilder(Cols * Height);
        foreach (Match token in Token().Matches(part[0]))
        {
            string t = token.Value;
            if (char.IsLetter(t[0])) cells.Append((char)('1' + Types.IndexOf(t[0], StringComparison.Ordinal)));
            else
            {
                if (t[0] == '0' || !int.TryParse(t, NumberStyles.None, CultureInfo.InvariantCulture, out int n) || n > Cols * Height || cells.Length + n > Cols * Height) return null;
                cells.Append('0', n);
            }
            if (cells.Length > Cols * Height) return null;
        }
        if (cells.Length != Cols * Height) return null;
        string piece = "-1\t0\t0\t0";
        if (part[1].Length > 0)
        {
            var m = PieceText().Match(part[1]);
            if (!m.Success || !Int(m.Groups[3].Value, -3, Cols, out int x) || !Int(m.Groups[4].Value, -4, Height, out int y)) return null;
            int type = Types.IndexOf(m.Groups[1].Value[0], StringComparison.Ordinal);
            var given = Enumerable.Range(0, 4).Select(i => (m.Groups[2].Value[2 * i] - '0', m.Groups[2].Value[2 * i + 1] - '0')).ToHashSet();
            int turn = Enumerable.Range(0, 4).FirstOrDefault(t => { int[] c = Cells(type, t); return Enumerable.Range(0, 4).All(i => given.Contains((c[2 * i], c[2 * i + 1]))); }, -1);
            if (turn < 0) return null; // (not one of the piece's own turns)
            piece = string.Join('\t', type.ToString(CultureInfo.InvariantCulture), turn.ToString(CultureInfo.InvariantCulture),
                x.ToString(CultureInfo.InvariantCulture), y.ToString(CultureInfo.InvariantCulture));
        }
        if (part[2].Length > 1 || part[2].Length == 1 && !Types.Contains(part[2][0], StringComparison.Ordinal)) return null;
        var nums = Numbers().Match(part[3]);
        if (!nums.Success || part[4] is not ("r" or "o" or "i")) return null;
        string next = part[2].Length == 0 ? "-1" : Types.IndexOf(part[2][0], StringComparison.Ordinal).ToString(CultureInfo.InvariantCulture);
        return string.Join('\t', cells.ToString(), piece, next, long.Parse(nums.Groups[1].Value, CultureInfo.InvariantCulture).ToString(CultureInfo.InvariantCulture),
            long.Parse(nums.Groups[2].Value, CultureInfo.InvariantCulture).ToString(CultureInfo.InvariantCulture),
            long.Parse(nums.Groups[3].Value, CultureInfo.InvariantCulture).ToString(CultureInfo.InvariantCulture), part[4]);
    }

    [GeneratedRegex("^[0-9IOTSZJL]*$")] private static partial Regex BoardText();
    [GeneratedRegex(@"\d+|[A-Z]")] private static partial Regex Token();
    [GeneratedRegex(@"^([IOTSZJL])([0-3]{8}),(-?\d{1,2}),(-?\d{1,2})$")] private static partial Regex PieceText();
    [GeneratedRegex(@"^(\d{1,9}),(\d{1,7}),(\d{1,3})$")] private static partial Regex Numbers();
    [GeneratedRegex(@"^[\w-]{1,64}$")] private static partial Regex Sender();

    /// <summary>The welcome (a new connection forgets every computer), each computer's `cinema` message and each relayed `scr`.</summary>
    internal void Receive(string kind, JsonElement m, Action<string, string[]> add)
    {
        if (kind == "w") { Reset(); return; }
        if (kind == "scr") { ReceiveFrame(m); return; }
        if (kind != "cinema" || !m.TryGetProperty("screen", out var sc) || sc.ValueKind != JsonValueKind.String
            || !IsStation(sc.GetString()!) || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        string screen = sc.GetString()!;
        if (k.GetString() == "no")
        {
            if (m.TryGetProperty("why", out var why) && why.ValueKind == JsonValueKind.String && Reasons.Contains(why.GetString()!))
                add("pcno", [screen, why.GetString()!]);
            return;
        }
        if (k.GetString() != "state" || !m.TryGetProperty("s", out var s) || s.ValueKind != JsonValueKind.Object) return;
        try
        {
            long q = s.GetProperty("q").GetInt64();
            if (q < 0 || states.TryGetValue(screen, out var old) && q < old.Q) return; // (an older state arriving late)
            string app = s.TryGetProperty("app", out var a) && a.ValueKind == JsonValueKind.String ? a.GetString()! : "menu";
            if (!Apps.Contains(app)) return;
            bool power = s.TryGetProperty("power", out var p) && p.ValueKind == JsonValueKind.True;
            var owner = s.GetProperty("owner");
            string name = s.TryGetProperty("name", out var n) && n.ValueKind == JsonValueKind.String
                ? new string(n.GetString()!.Where(c => !char.IsControl(c)).Take(20).ToArray()) : "";
            // #3221: the film (CinemaPlayer.receive's checks); a state without one is the start page or a game
            string video = s.TryGetProperty("video", out var v) && v.ValueKind == JsonValueKind.String ? v.GetString()! : "";
            if (video.Length != 0 && !Video().IsMatch(video)) return;
            bool playing = s.TryGetProperty("playing", out var pl) && pl.ValueKind == JsonValueKind.True;
            double position = s.TryGetProperty("position", out var ps) && ps.ValueKind == JsonValueKind.Number ? ps.GetDouble() : 0;
            double at = s.TryGetProperty("at", out var av) && av.ValueKind == JsonValueKind.Number ? av.GetDouble() : 0;
            double now = m.TryGetProperty("now", out var nw) && nw.ValueKind == JsonValueKind.Number ? nw.GetDouble() : at;
            if (!double.IsFinite(position) || !double.IsFinite(at) || !double.IsFinite(now)) return;
            states[screen] = new(q, owner.ValueKind == JsonValueKind.String ? owner.GetString() : null, name, power, app, video, playing,
                position, at, now, Environment.TickCount64);
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { }
    }

    // cleanScreenRelay and ScreenFeed.accept: a known computer and shared app, the sender's rising numbers only.
    void ReceiveFrame(JsonElement m)
    {
        if (!m.TryGetProperty("screen", out var sc) || sc.ValueKind != JsonValueKind.String || !IsStation(sc.GetString()!)
            || !m.TryGetProperty("app", out var a) || a.ValueKind != JsonValueKind.String || a.GetString() is not ("blocks" or "meteors")
            || !m.TryGetProperty("n", out var nv) || nv.ValueKind != JsonValueKind.Number || !nv.TryGetInt64(out long n) || n < 0
            || !m.TryGetProperty("f", out var fv) || fv.ValueKind != JsonValueKind.String
            || !m.TryGetProperty("i", out var iv) || iv.ValueKind != JsonValueKind.String || !Sender().IsMatch(iv.GetString()!)) return;
        string screen = sc.GetString()!, from = iv.GetString()!, f = fv.GetString()!, app = a.GetString()!;
        if (f.Any(c => c is < '\x20' or > '\x7e')) return;
        if (feeds.TryGetValue(screen, out var old) && old.From == from && old.App == app && n <= old.N) return;
        if ((app == "blocks" ? Decode(f) : DecodeMeteors(f)) is not { } row) return;
        feeds[screen] = new(from, app, n, Environment.TickCount64, row);
    }

    internal bool Owns(string screen, string own) => states.TryGetValue(screen, out var s) && Owner(s, own) == 1;
    static int Owner(State s, string own) => s.Owner == null ? 0 : s.Owner == own || own.Length > 16 && s.Owner == own[..16] ? 1 : 2;

    /// <summary>One row per computer the room has told us about, and the current owner's fresh picture of it.</summary>
    internal IEnumerable<string> Rows(string own)
    {
        long now = Environment.TickCount64;
        foreach (var station in Stations)
        {
            if (!states.TryGetValue(station.Id, out var s)) continue;
            int owner = Owner(s, own);
            double position = s.Position;
            if (s.Playing) position += Math.Max(0, (s.ServerNow - s.At) / 1000) + (now - s.Received) / 1000.0;
            position = Math.Min(MaxPosition, position);
            yield return string.Join('\t', "pc", station.Id, s.Q.ToString(CultureInfo.InvariantCulture), owner.ToString(CultureInfo.InvariantCulture),
                s.Power ? "1" : "0", s.App, PresencePacket.EncodeName(s.Name), s.Video, s.Playing ? "1" : "0",
                (Math.Round(position, 1) + 0.0).ToString("0.#", CultureInfo.InvariantCulture));
            // ScreenFeed.current: only the owner's picture of its current app, while fresh, and never our own
            if (owner == 2 && s.Power && feeds.TryGetValue(station.Id, out var feed) && feed.From == s.Owner && feed.App == s.App
                && now - feed.At <= StaleMs)
                yield return string.Join('\t', feed.App == "meteors" ? "pcmet" : "pcscr", station.Id, feed.N.ToString(CultureInfo.InvariantCulture), feed.Row);
        }
    }
}
