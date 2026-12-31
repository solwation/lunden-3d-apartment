using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #3473: src/scootertuning.js, cloudflare/scooters.js. The room says which e-scooters are tuned and for how long; the launcher keeps
// the time, so the game's row (scooter_ride.py ReadTuned) only names the scooters that are tuned now. The game offers
// `shared sk scooter-N` when it tunes or rides one. The list outlives a broken connection: only the next welcome replaces it.
internal sealed class SharedScooters(Func<long>? clock = null)
{
    internal const int Max = 40, KeepMs = 30 * 60_000; // config.js SCOOTER_TUNING max, ms
    const string Name = "scooter-"; // export-scooters.js: the scooter's index in the web's list
    readonly Func<long> now = clock ?? (() => Environment.TickCount64);
    readonly SortedDictionary<int, long> until = [];

    /// <summary>`sk`, the tuned scooters and an end mark: every name has a tab on both sides. Null when none is tuned.</summary>
    internal string? Row
    {
        get
        {
            foreach (int i in until.Where(e => e.Value <= now()).Select(e => e.Key).ToArray()) until.Remove(i);
            return until.Count == 0 ? null : string.Join('\t', ["sk", .. until.Keys.Select(i => Name + i.ToString(CultureInfo.InvariantCulture)), "."]);
        }
    }

    internal static string? Offer(string[] f) =>
        f.Length == 3 && f[2].StartsWith(Name, StringComparison.Ordinal) &&
        int.TryParse(f[2][Name.Length..], NumberStyles.None, CultureInfo.InvariantCulture, out int i) && i < Max
            ? JsonSerializer.Serialize(new { t = "sk", i }) : null;

    internal void Welcome(JsonElement m)
    {
        until.Clear();
        if (!m.TryGetProperty("scooters", out var list) || list.ValueKind != JsonValueKind.Array) return;
        foreach (var row in list.EnumerateArray().Take(Max))
            if (row.ValueKind == JsonValueKind.Array && row.GetArrayLength() == 2) Set(row[0], row[1]);
    }

    internal void Receive(JsonElement m)
    {
        if (m.TryGetProperty("i", out var i) && m.TryGetProperty("ms", out var ms)) Set(i, ms);
    }

    void Set(JsonElement index, JsonElement left)
    {
        if (index.ValueKind == JsonValueKind.Number && index.TryGetInt32(out int i) && i is >= 0 and < Max &&
            left.ValueKind == JsonValueKind.Number && left.TryGetInt64(out long ms) && ms > 0)
            until[i] = now() + Math.Min(ms, KeepMs);
    }
}
