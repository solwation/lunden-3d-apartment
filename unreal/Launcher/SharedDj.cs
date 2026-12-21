using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #2690: the clubhouse DJ booth's two decks shared through the room (#1624/#1664: cloudflare/players.js musCmd, src/djstate.js).
// The room keeps the booth's music for the players inside the playroom (its own presence check, inPlayroom) and sends them
// { t: 'mus', st, ix, pos, mx?, dj? } when one enters and after every change; dj = { ix, on, pos, at, gain, cross, volume,
// shuffle } with each deck's elapsed position already taken (snapshotDJ), so no clock sync is needed. A command is
// { t: 'mus', k: 'd', c, s?, v? } (cleanDJ); a too-fast or unchanged one is answered with the state again. The game sends
// `shared dj c [s] [v]` (play s, track s v, gain s v, cross v, volume v, shuffle, stop) and reads one row:
//   dj rev mode ix0 ix1 on0 on1 pos0 pos1 gain0 gain1 cross volume shuffle
// rev counts the room's states (a new one is applied, a repeat is not); mode 1 the booth's two decks, 0 the room's single
// transport of the web's music menu, shown on deck A as the room turns it into decks (musCmd) with volume -1 (the room
// keeps no master volume then); positions in ms now. After a welcome the row is the room's fresh booth (freshDJ) until a
// state comes: the room sends nothing to a player entering while its music is off.
// #3026: the menu's crossfade `mx` { to, el } (musState, PlayroomMusic.begin) is the booth's own equal-power crossfader moved
// over MUSIC.crossfade from the running track's deck to the new one's; meanwhile rev is `<rev>.<step>`, a new row ten times a
// second. The new track keeps its deck afterwards (deckSide), so the room's next state does not start it again.
internal sealed class SharedDj
{
    internal const double Crossfade = 6000; // MUSIC.crossfade, ms (dj-contract.json crossfadeMs)
    internal const int Tracks = 24; // PLAYROOM_TRACKS.length (tools/unreal-engine/dj-contract.json)
    internal const int Steps = 10;  // SONOS.steps
    internal const int Start = 5;   // SONOS.start: freshDJ's volume
    static readonly HashSet<string> Commands = ["play", "track", "cross", "gain", "volume", "shuffle", "stop"];

    sealed record State(int Mode, int[] Ix, bool[] On, double[] Pos, double[] Gain, double Cross, int Volume, bool Shuffle, long Received, int Side = 0, double Mix = -1);
    State? state;
    long rev;

    internal void Reset() { state = null; }

    static string N(double v) => (Math.Round(v, 3) + 0.0).ToString("0.###", CultureInfo.InvariantCulture);

    /// <summary>`shared dj c [s] [v]` from the game, as the room's { t: 'mus', k: 'd', c, s?, v? } (cleanDJ's bounds).</summary>
    internal static string? Offer(string[] f)
    {
        if (f.Length < 3 || !Commands.Contains(f[2])) return null;
        string c = f[2];
        bool side = c is "play" or "track" or "gain", value = c is "track" or "cross" or "gain" or "volume";
        if (f.Length != 3 + (side ? 1 : 0) + (value ? 1 : 0)) return null;
        int s = 0;
        if (side && (!int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out s) || s > 1)) return null;
        double v = 0;
        if (value)
        {
            string text = f[side ? 4 : 3];
            if (!double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out v) || !double.IsFinite(v) || v < 0) return null;
            double max = c == "track" ? Tracks - 1 : c == "volume" ? Steps : 1;
            if (v > max || c is "track" or "volume" && v != Math.Floor(v)) return null;
        }
        return (side, value) switch
        {
            (true, true) when c is "track" => JsonSerializer.Serialize(new { t = "mus", k = "d", c, s, v = (int)v }),
            (true, true) => JsonSerializer.Serialize(new { t = "mus", k = "d", c, s, v = Math.Round(v, 3) }),
            (true, false) => JsonSerializer.Serialize(new { t = "mus", k = "d", c, s }),
            (false, true) when c is "volume" => JsonSerializer.Serialize(new { t = "mus", k = "d", c, v = (int)v }),
            (false, true) => JsonSerializer.Serialize(new { t = "mus", k = "d", c, v = Math.Round(v, 3) }),
            _ => JsonSerializer.Serialize(new { t = "mus", k = "d", c }),
        };
    }

    /// <summary>The welcome (the room's fresh booth until it says otherwise) and every `mus` state.</summary>
    internal void Receive(string kind, JsonElement m)
    {
        if (kind == "w") { rev++; state = new(1, [0, 1], [false, false], [0, 0], [1, 1], 0, Start, false, Environment.TickCount64); return; }
        if (kind != "mus" || m.TryGetProperty("k", out _)) return;
        try
        {
            if (m.TryGetProperty("dj", out var d) && d.ValueKind == JsonValueKind.Object)
            {
                int[] ix = [.. d.GetProperty("ix").EnumerateArray().Select(x => x.GetInt32())];
                bool[] on = [.. d.GetProperty("on").EnumerateArray().Select(x => x.GetBoolean())];
                double[] pos = [.. d.GetProperty("pos").EnumerateArray().Select(x => x.GetDouble())];
                double[] gain = [.. d.GetProperty("gain").EnumerateArray().Select(x => x.GetDouble())];
                double cross = d.GetProperty("cross").GetDouble();
                int volume = d.GetProperty("volume").GetInt32();
                // (validDJ)
                if (ix.Length != 2 || on.Length != 2 || pos.Length != 2 || gain.Length != 2 || ix.Any(x => x < 0 || x >= Tracks)
                    || pos.Any(p => !double.IsFinite(p) || p < 0) || gain.Any(g => !double.IsFinite(g) || g < 0 || g > 1)
                    || !double.IsFinite(cross) || cross < 0 || cross > 1 || volume < 0 || volume > Steps) return;
                rev++;
                state = new(1, ix, on, pos, gain, cross, volume, d.GetProperty("shuffle").GetBoolean(), Environment.TickCount64);
                return;
            }
            string st = m.GetProperty("st").GetString()!;
            int one = m.GetProperty("ix").GetInt32();
            double at = m.GetProperty("pos").GetDouble();
            if (st is not ("off" or "playing" or "paused") || one < 0 || one >= Tracks || !double.IsFinite(at) || at < 0) return;
            int to = -1;
            double el = -1;
            if (m.TryGetProperty("mx", out var mx) && mx.ValueKind == JsonValueKind.Object)
            {
                to = mx.GetProperty("to").GetInt32();
                el = mx.GetProperty("el").GetDouble();
                if (to < 0 || to >= Tracks || !double.IsFinite(el) || el < 0) return;
            }
            bool plays = st == "playing", fading = to >= 0 && st != "off";
            // the deck that already plays this track (the last crossfade's new one) keeps it
            int side = 0, other = 1;
            if (state is { Mode: 0 } last && st != "off")
            {
                int heard = last.Mix >= 0 ? 1 - last.Side : last.Side;
                if (last.Ix[heard] == one) { side = heard; other = last.Ix[1 - heard]; }
            }
            if (fading) other = to;
            rev++;
            state = new(0, side == 0 ? [one, other] : [other, one], side == 0 ? [plays, plays && fading] : [plays && fading, plays],
                side == 0 ? [st == "off" ? 0 : at, fading ? el : 0] : [fading ? el : 0, at], [1, 1], side, -1, false, Environment.TickCount64, side, fading ? el : -1);
        }
        catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException or FormatException) { }
    }

    /// <summary>The booth's row (none before the welcome).</summary>
    internal IEnumerable<string> Rows()
    {
        if (state is not { } s) yield break;
        double since = Environment.TickCount64 - s.Received;
        string P(int i) => N(Math.Round(s.Pos[i] + (s.On[i] ? since : 0)));
        string at = rev.ToString(CultureInfo.InvariantCulture);
        double cross = s.Cross;
        bool[] on = s.On;
        if (s.Mix >= 0)
        {
            bool playing = s.On[s.Side];
            double k = Math.Min(1, (s.Mix + (playing ? since : 0)) / Crossfade);
            cross = s.Side == 0 ? k : 1 - k;
            at += "." + ((int)(k * 60)).ToString(CultureInfo.InvariantCulture);
            if (playing && k >= 1) on = s.Side == 0 ? [false, true] : [true, false]; // (endMix: the old track stops)
        }
        yield return string.Join('\t', "dj", at, s.Mode.ToString(CultureInfo.InvariantCulture),
            s.Ix[0].ToString(CultureInfo.InvariantCulture), s.Ix[1].ToString(CultureInfo.InvariantCulture), on[0] ? "1" : "0", on[1] ? "1" : "0",
            P(0), P(1), N(s.Gain[0]), N(s.Gain[1]), N(cross), s.Volume.ToString(CultureInfo.InvariantCulture), s.Shuffle ? "1" : "0");
    }
}
