using System.Text.Json;

namespace Lunden.Launcher;

// Read-only Windows view of the browser kitchen's authoritative crumb and dust spots (#2900).
internal sealed class SharedMess
{
    readonly record struct Place(int Kind, int Level, double X, double Y, double Z);
    readonly record struct Spot(double Amount, double Rotation, int Elevated);
    readonly Dictionary<Place, Spot> spots = new();
    bool ready;

    internal void Reset()
    {
        ready = false;
        spots.Clear();
    }

    internal void Receive(JsonElement message)
    {
        if (!message.TryGetProperty("s", out var rows) || rows.ValueKind != JsonValueKind.Array) return;
        bool snapshot = message.TryGetProperty("k", out var key);
        if (snapshot)
        {
            if (Text(key) != "a") return;
            spots.Clear();
            ready = true;
        }
        if (!ready) return;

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
                spots[place] = new(amount, rotation, Text(row[5]) is "worktop" or "table" ? 1 : 0);
        }
    }

    internal IEnumerable<string> Rows()
    {
        if (!ready) yield break;
        // An authoritative empty room still selects the shared view.
        yield return "mess-ready\t1";
        foreach (var (p, spot) in spots)
        {
            double yaw = -Math.IEEERemainder(spot.Rotation, 2 * Math.PI) * 180 / Math.PI;
            yield return FormattableString.Invariant(
                $"mess\t{p.Kind}\t{p.X * 100:0.###}\t{p.Z * 100:0.###}\t{p.Y * 100:0.###}\t{yaw + 0.0:0.###}\t{spot.Amount:0.###}\t{spot.Elevated}");
        }
    }

    static string? Text(JsonElement value) => value.ValueKind == JsonValueKind.String ? value.GetString() : null;

    static bool Number(JsonElement value, double min, double max, out double number)
    {
        number = 0;
        return value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out number) && number >= min && number <= max;
    }
}
