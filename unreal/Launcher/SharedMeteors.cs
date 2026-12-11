using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2695: Meteoriter's picture for the onlookers, as src/screenshare.js encodeMeteors / decodeMeteors write and read it.
// The game offers its rendered state in METEORS units (lime_meteors.py):
//   shared scr screen meteors score wave lives mode alive safe thrust phase x y a bullets rocks
// (mode r / o / i; alive, safe (still blinking) and thrust 0 / 1; phase floor(ms / 60) % 4; bullets `x,y;…`, rocks
// `x,y,spin,size;…`). The relayed frame of another controller comes back to the game decoded the same strict way:
//   pcmet screen n score wave lives mode alive safe thrust phase x y a bullets rocks
// with the quantised positions decodeMeteors gives (a rock grid frame: the cells' centres, spin 0).
internal sealed partial class SharedComputers
{
    // METEORS
    const double FieldWidth = 32, FieldHeight = 20;
    const int MaxLives = 3, MaxBullets = 5;
    static readonly double[] Sizes = [1.5, .85, .45];
    const string Digits = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    const int GridCols = 30, GridRows = 18;
    const double Tau = 2 * Math.PI;

    static int JsRound(double v) => (int)Math.Floor(v + .5); // (Math.round: halves up)
    static int Quant(double v, double range) => Math.Max(0, Math.Min(255, JsRound(v * 255 / range)));

    static string Body(double x, double y, double angle = 0, int size = 0)
    {
        int turn = ((JsRound(angle * 64 / Tau) % 64) + 64) % 64;
        int word = (Quant(x, FieldWidth) << 16) | (Quant(y, FieldHeight) << 8) | (turn << 2) | size;
        return string.Concat(new[] { 18, 12, 6, 0 }.Select(shift => Digits[(word >> shift) & 63]));
    }

    static (double X, double Y, double Spin, int Size) ReadBody(string text)
    {
        int word = 0;
        foreach (char c in text) word = (word << 6) | Digits.IndexOf(c, StringComparison.Ordinal);
        return ((word >>> 16) * FieldWidth / 255, ((word >>> 8) & 255) * FieldHeight / 255, ((word >>> 2) & 63) * Tau / 64, word & 3);
    }

    static bool Real(string s, double lo, double hi, out double v) =>
        double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out v) && double.IsFinite(v) && v >= lo && v <= hi;

    static List<double[]>? List(string text, int width, int most)
    {
        var items = new List<double[]>();
        if (text.Length == 0) return items;
        foreach (string item in text.Split(';'))
        {
            string[] n = item.Split(',');
            if (n.Length != width || items.Count == most) return null;
            var v = new double[width];
            for (int i = 0; i < width; i++) if (!Real(n[i], -1e4, 1e4, out v[i])) return null;
            items.Add(v);
        }
        return items;
    }

    /// <summary>encodeMeteors of the game's offered state, or null when a field is out of bounds.</summary>
    internal static string? EncodeMeteors(string[] f)
    {
        if (f.Length != 17 || !long.TryParse(f[4], NumberStyles.None, CultureInfo.InvariantCulture, out long score) || score > 9_999_999_999
            || !Int(f[5], 0, 1_000_000, out int wave) || !Int(f[6], 0, MaxLives, out int lives) || f[7] is not ("r" or "o" or "i")
            || f[8] is not ("0" or "1") || f[9] is not ("0" or "1") || f[10] is not ("0" or "1") || !Int(f[11], 0, 3, out int phase)
            || !Real(f[12], -1e4, 1e4, out double x) || !Real(f[13], -1e4, 1e4, out double y) || !Real(f[14], -1e6, 1e6, out double a)
            || List(f[15], 2, MaxBullets) is not { } bullets || List(f[16], 4, 256) is not { } rocks
            || rocks.Any(r => r[3] is not (0 or 1 or 2))) return null;
        int flags = (f[8] == "1" ? 1 : 0) | (f[9] == "1" ? 2 : 0) | (f[10] == "1" ? 4 : 0) | (phase << 3);
        string header = string.Create(CultureInfo.InvariantCulture, $"{score},{wave},{lives},{f[7]}|{Digits[flags]}{Body(x, y, a)}|")
            + string.Concat(bullets.Select(b => Body(b[0], b[1]))) + "|";
        if (header.Length + 1 + rocks.Count * 4 <= MaxFrame)
            return header + "v" + string.Concat(rocks.Select(r => Body(r[0], r[1], r[2], (int)r[3])));
        var cells = new int[GridCols * GridRows];
        foreach (var r in rocks)
        {
            int col = Math.Min(GridCols - 1, (int)Math.Floor(r[0] / FieldWidth * GridCols)), row = Math.Min(GridRows - 1, (int)Math.Floor(r[1] / FieldHeight * GridRows));
            int at = row * GridCols + col;
            if (at >= 0) cells[at] = Math.Max(cells[at], Sizes.Length - (int)r[3]);
        }
        var grid = new StringBuilder();
        for (int i = 0; i < cells.Length; i += 3) grid.Append(Digits[(cells[i] << 4) | (cells[i + 1] << 2) | cells[i + 2]]);
        return header + "g" + grid;
    }

    static string N(double v) => v.ToString("0.####", CultureInfo.InvariantCulture);

    /// <summary>decodeMeteors: the frame as the game's row fields (score … rocks), or null if anything is out of bounds.</summary>
    internal static string? DecodeMeteors(string f)
    {
        if (f.Length > MaxFrame) return null;
        var m = MeteorsText().Match(f);
        if (!m.Success) return null;
        string score = m.Groups[1].Value, wave = m.Groups[2].Value, ship = m.Groups[5].Value, shots = m.Groups[6].Value, field = m.Groups[8].Value;
        if (!long.TryParse(score, NumberStyles.None, CultureInfo.InvariantCulture, out long sc) || sc > 9_007_199_254_740_991
            || !long.TryParse(wave, NumberStyles.None, CultureInfo.InvariantCulture, out long wv) || wv > 9_007_199_254_740_991
            || int.Parse(m.Groups[3].Value, CultureInfo.InvariantCulture) > MaxLives || shots.Length % 4 != 0 || shots.Length > MaxBullets * 4) return null;
        int flags = Digits.IndexOf(ship[0], StringComparison.Ordinal);
        var s = ReadBody(ship[1..]);
        if (flags >= 32 || s.Size != 0) return null;
        var bullets = new List<string>();
        for (int i = 0; i < shots.Length; i += 4)
        {
            var b = ReadBody(shots.Substring(i, 4));
            if (b.Spin != 0 || b.Size != 0) return null;
            bullets.Add(N(b.X) + "," + N(b.Y));
        }
        var rocks = new List<string>();
        if (m.Groups[7].Value == "v")
        {
            if (field.Length % 4 != 0) return null;
            for (int i = 0; i < field.Length; i += 4)
            {
                var r = ReadBody(field.Substring(i, 4));
                if (r.Size >= Sizes.Length) return null;
                rocks.Add($"{N(r.X)},{N(r.Y)},{N(r.Spin)},{r.Size}");
            }
        }
        else
        {
            if (field.Length != GridRows * GridCols / 3) return null;
            for (int i = 0; i < GridRows * GridCols; i++)
            {
                int cell = (Digits.IndexOf(field[i / 3], StringComparison.Ordinal) >> (4 - 2 * (i % 3))) & 3;
                if (cell == 0) continue;
                rocks.Add($"{N((i % GridCols + .5) * FieldWidth / GridCols)},{N((i / GridCols + .5) * FieldHeight / GridRows)},0,{Sizes.Length - cell}");
            }
        }
        return string.Join('\t', sc.ToString(CultureInfo.InvariantCulture), wv.ToString(CultureInfo.InvariantCulture), m.Groups[3].Value,
            m.Groups[4].Value, (flags & 1).ToString(CultureInfo.InvariantCulture), ((flags >> 1) & 1).ToString(CultureInfo.InvariantCulture),
            ((flags >> 2) & 1).ToString(CultureInfo.InvariantCulture), (flags >> 3).ToString(CultureInfo.InvariantCulture),
            N(s.X), N(s.Y), N(s.Spin), string.Join(';', bullets), string.Join(';', rocks));
    }

    [GeneratedRegex(@"^(\d{1,16}),(\d{1,16}),(\d),([rio])\|([A-Za-z0-9_-]{5})\|([A-Za-z0-9_-]*)\|([vg])([A-Za-z0-9_-]*)\z")]
    private static partial Regex MeteorsText();
}
