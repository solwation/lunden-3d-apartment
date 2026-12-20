using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// Authoritative room view and transient positive Windows floor-crumb deltas (#2900).
internal sealed class SharedMess
{
    readonly record struct Place(int Kind, int Level, double X, double Y, double Z);
    readonly record struct Spot(double Amount, double Rotation, string? Surface, string? Room);
    readonly record struct Addition(double Amount, double Rotation, string? Room);
    readonly Dictionary<Place, Spot> spots = new();
    readonly Dictionary<Place, Addition> additions = new();
    const int MaxOps = 24;
    const int SendIntervalMs = 500;
    const double MergeDistance = 0.16;
    string session = "";
    long? lastSent;

    internal void Reset()
    {
        session = "";
        lastSent = null;
        spots.Clear();
        additions.Clear();
    }

    internal void Receive(JsonElement message)
    {
        if (!message.TryGetProperty("s", out var rows) || rows.ValueKind != JsonValueKind.Array) return;
        bool snapshot = message.TryGetProperty("k", out var key);
        if (snapshot)
        {
            if (Text(key) != "a") return;
            spots.Clear();
            if (session.Length == 0) session = Guid.NewGuid().ToString("N");
        }
        if (session.Length == 0) return;

        foreach (var row in rows.EnumerateArray())
        {
            if (row.ValueKind != JsonValueKind.Array || row.GetArrayLength() != 9) continue;
            int kind = Text(row[0]) switch { "crumb" => 0, "dust" => 1, _ => -1 };
            if (kind < 0 ||
                !Number(row[1], 0, 1, out double level) || level is not (0 or 1) ||
                !Number(row[2], -1600, 600, out double x) ||
                !Number(row[3], -60, 120, out double y) ||
                !Number(row[4], -1600, 600, out double z) ||
                !Number(row[7], 0, 1, out double amount) ||
                !Number(row[8], -double.MaxValue, double.MaxValue, out double rotation))
                continue;
            // The room already rounds positions to millimetres. Use its same position key.
            Place place = new(kind, (int)level, x, y, z);
            if (amount == 0) spots.Remove(place);
            else
                spots[place] = new(amount, rotation, Text(row[5]), Text(row[6]));
        }
    }

    internal bool Offer(string[] fields)
    {
        // The local file queue can outlive a socket. Only the current snapshot can authorize a new bite.
        if (fields.Length != 8 || session.Length == 0 || fields[2] != session || fields[3] is not ("0" or "1") ||
            !Meters(fields[4], -1600, 600, out var x) ||
            !Meters(fields[5], -1600, 600, out var z) ||
            !Meters(fields[6], -60, 120, out var y) ||
            !double.TryParse(fields[7], NumberStyles.Float, CultureInfo.InvariantCulture, out var amount) ||
            !double.IsFinite(amount) || (amount = Millimetres(amount)) <= 0.001 || amount > 1)
            return false;

        Place place = new(0, fields[3] == "0" ? 0 : 1, x, y, z);
        Place key = place;
        double near = MergeDistance * MergeDistance;
        // Match a confirmed floor spot or an unsent local bite at the same place.
        foreach (Place candidate in spots.Where(p => p.Value.Surface == "floor").Select(p => p.Key).Concat(additions.Keys))
        {
            if (candidate.Kind != 0 || candidate.Level != place.Level || Math.Abs(candidate.Y - y) >= 0.03) continue;
            double distance = (candidate.X - x) * (candidate.X - x) + (candidate.Z - z) * (candidate.Z - z);
            if (distance >= near) continue;
            near = distance;
            key = candidate;
        }
        if (additions.TryGetValue(key, out var current))
            additions[key] = current with { Amount = Math.Min(1, current.Amount + amount) };
        else
        {
            if (additions.Count >= MaxOps) return false;
            additions[key] = spots.TryGetValue(key, out var spot)
                ? new(amount, spot.Rotation, spot.Room)
                : new(amount, Random.Shared.NextDouble() * 2 * Math.PI, null);
        }
        return true;
    }

    internal string? Next(long now)
    {
        if (additions.Count == 0 || lastSent is long sent && now - sent < SendIntervalMs) return null;
        var rows = additions.Select(pair => new object?[]
        {
            "crumb", pair.Key.Level, pair.Key.X, pair.Key.Y, pair.Key.Z, "floor", pair.Value.Room,
            Millimetres(pair.Value.Amount), Millimetres(pair.Value.Rotation)
        }).ToArray();
        // Completion is uncertain if the socket closes during send. Never resend a positive delta.
        additions.Clear();
        lastSent = now;
        return JsonSerializer.Serialize(new { t = "lm", o = rows });
    }

    static double Millimetres(double n) => Math.Floor(n * 1000 + 0.5) / 1000;

    static bool Meters(string field, double min, double max, out double meters)
    {
        meters = 0;
        if (!double.TryParse(field, NumberStyles.Float, CultureInfo.InvariantCulture, out var cm) ||
            !double.IsFinite(cm) || cm / 100 < min || cm / 100 > max) return false;
        meters = Millimetres(cm / 100);
        return true;
    }

    internal IEnumerable<string> Rows()
    {
        if (session.Length == 0) yield break;
        // An authoritative empty room still selects the shared view.
        yield return $"mess-ready\t1\t{session}";
        foreach (var (p, spot) in spots)
        {
            double yaw = -Math.IEEERemainder(spot.Rotation, 2 * Math.PI) * 180 / Math.PI;
            int elevated = spot.Surface is "worktop" or "table" ? 1 : 0;
            yield return FormattableString.Invariant(
                $"mess\t{p.Kind}\t{p.X * 100:0.###}\t{p.Z * 100:0.###}\t{p.Y * 100:0.###}\t{yaw + 0.0:0.###}\t{spot.Amount:0.###}\t{elevated}");
        }
    }

    static string? Text(JsonElement value) => value.ValueKind == JsonValueKind.String ? value.GetString() : null;

    static bool Number(JsonElement value, double min, double max, out double number)
    {
        number = 0;
        return value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out number) && number >= min && number <= max;
    }
}
