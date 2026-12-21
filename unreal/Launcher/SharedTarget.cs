using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #3242: src/targetmove.js TargetSync. The game's PlaceTarget uses web metres and radians.
// Only the room can choose a destination. Keep the latest state for game polls, including a late join.
internal sealed class SharedTarget
{
    // src/config.js TARGET home and moveSpots, the positions with known ground heights in BP_LundenNerf.
    static readonly HashSet<(double X, double Z)> Spots =
    [
        (12.45, 25.7),
        (-40, 64), (-34, 64), (-22, 64), (-16, 64), (-10, 64), (-4, 64), (2, 64), (8, 64), (14, 64),
        (-40, 70), (-34, 70), (-22, 70), (-4, 70), (2, 70), (8, 70), (14, 70),
        (-40, 76), (-34, 76), (-28, 76), (2, 76), (8, 76), (14, 76),
        (-40, 82), (-28, 82), (2, 82), (8, 82), (14, 82),
        (-34, 88), (-28, 88), (2, 88), (8, 88), (14, 88),
        (-34, 94), (-28, 94), (-22, 94), (-4, 94), (2, 94), (8, 94), (14, 94),
        (-34, 100), (-28, 100), (-22, 100), (-16, 100), (-10, 100), (-4, 100), (2, 100), (8, 100), (14, 100),
        (-34, 106), (-28, 106), (-16, 106)
    ];

    long revision = -1, sequence;
    internal string? Row { get; private set; }

    internal void Reset() { revision = -1; Row = null; }

    internal string? Offer(string[] f)
    {
        // cloudflare/target.js cleanTarget: one ring times a range multiplier, with the version the dart hit.
        if (revision < 0 || f.Length != 4 ||
            !int.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out int pts) ||
            pts is not (1 or 2 or 3 or 4 or 6 or 8 or 10 or 12 or 16 or 18 or 20 or 24 or 30 or 32 or 40) ||
            !long.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out long v) || v != revision) return null;
        return JsonSerializer.Serialize(new { t = "tg", pts, v, n = ++sequence });
    }

    internal void Receive(JsonElement m, long welcomes, bool welcome)
    {
        static double Number(JsonElement obj, string key) => obj.TryGetProperty(key, out var p) &&
            p.ValueKind == JsonValueKind.Number && p.TryGetDouble(out double n) ? n : double.NaN;

        if (m.ValueKind != JsonValueKind.Object) return;
        double x = Number(m, "x"), z = Number(m, "z"), rot = Number(m, "rot");
        if (!Spots.Contains((x, z)) || !double.IsFinite(rot) || Math.Abs(rot) > Math.PI ||
            !m.TryGetProperty("points", out var score) || score.ValueKind != JsonValueKind.Number ||
            !score.TryGetInt32(out int points) || points is < 0 or >= 50 ||
            !m.TryGetProperty("v", out var version) || version.ValueKind != JsonValueKind.Number ||
            !version.TryGetInt64(out long v) || v is < 0 or > 9007199254740991 || v < revision) return;
        // Hits below the threshold change the score at the same revision. A welcome resets revision first.
        revision = v;
        Row = FormattableString.Invariant($"tg\t{welcomes}\t{v}\t{x}\t{z}\t{rot}\t{points}\t{(welcome ? 1 : 0)}");
    }
}
