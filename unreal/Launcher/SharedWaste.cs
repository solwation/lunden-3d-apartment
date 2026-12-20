using System.Text.Json;

namespace Lunden.Launcher;

// The fixed waste bins in the web's item room (src/lifeshare.js). Windows receives these records only.
// The browser seeds empty rooms with the full kitchen. Local Windows bags keep their own IDs and save data.
internal sealed class SharedWaste
{
    static readonly (string Type, string Store, int Capacity)[] Definitions =
        [("binFood", "binsFood", 8), ("binPack", "binsPack", 12), ("bin", "sinkBins", 12)];

    sealed record Bin(string Id, bool NoBag, double Amount);
    readonly Dictionary<int, Bin> bins = new();
    bool paging, ready;

    internal void Reset()
    {
        bins.Clear();
        paging = ready = false;
    }

    internal void Receive(JsonElement message)
    {
        if (Text(message, "k") == "a")
        {
            if (Number(message, "f") == 1)
            {
                Reset();
                paging = true;
            }
            if (!paging) return;
            ReadRows(Field(message, "r", JsonValueKind.Array));
            if (Number(message, "z") == 1)
            {
                paging = false;
                ready = true;
            }
            return;
        }

        if (!ready || Field(message, "no", JsonValueKind.String).ValueKind == JsonValueKind.String) return;
        var removed = Field(message, "x", JsonValueKind.Array);
        if (removed.ValueKind == JsonValueKind.Array)
            foreach (var id in removed.EnumerateArray().Where(v => v.ValueKind == JsonValueKind.String))
                Forget(id.GetString()!);
        ReadRows(Field(message, "s", JsonValueKind.Array));
    }

    void Forget(string id)
    {
        foreach (var (sort, bin) in bins)
            if (bin.Id == id)
            {
                bins.Remove(sort);
                return;
            }
    }

    void ReadRows(JsonElement rows)
    {
        if (rows.ValueKind != JsonValueKind.Array) return;
        foreach (var row in rows.EnumerateArray())
        {
            if (row.ValueKind != JsonValueKind.Array || row.GetArrayLength() != 2) continue;
            var item = row[0];
            string? id = Text(item, "id");
            if (string.IsNullOrEmpty(id)) continue;
            var bin = ReadBin(item, row[1], id);
            if (bin is { } known) bins[known.Sort] = known.Bin;
            else Forget(id);
        }
    }

    static (int Sort, Bin Bin)? ReadBin(JsonElement item, JsonElement holder, string id)
    {
        if (holder.ValueKind != JsonValueKind.Number || !holder.TryGetInt32(out int held) || held != 0) return null;
        string? type = Text(item, "type");
        int sort = Array.FindIndex(Definitions, d => d.Type == type);
        if (sort < 0) return null;
        var place = Field(item, "place", JsonValueKind.Object);
        if (Text(place, "at") != "slot" || Text(place, "store") != Definitions[sort].Store ||
            Number(place, "slot") != 0) return null;
        // items.js omits the configured default amount when serializing a bin.
        double? amount = item.TryGetProperty("amount", out _) ? Number(item, "amount") : 0;
        if (amount is null || amount < 0 || amount > Definitions[sort].Capacity) return null;
        var machine = Field(item, "machine", JsonValueKind.Object);
        bool noBag = Number(machine, "nobag") == 1 || Field(machine, "nobag", JsonValueKind.True).ValueKind == JsonValueKind.True;
        return (sort, new Bin(id, noBag, amount.Value));
    }

    internal IEnumerable<string> Rows()
    {
        if (!ready) yield break;
        // A complete empty room is authoritative. A disconnect or incomplete welcome is not.
        yield return "waste-ready\t1";
        foreach (var (sort, bin) in bins)
            yield return FormattableString.Invariant($"waste\t{sort}\t{(bin.NoBag ? 1 : 0)}\t{bin.Amount:0.######}");
    }

    static JsonElement Field(JsonElement obj, string key, JsonValueKind kind) =>
        obj.ValueKind == JsonValueKind.Object && obj.TryGetProperty(key, out var value) && value.ValueKind == kind ? value : default;

    static string? Text(JsonElement obj, string key) =>
        Field(obj, key, JsonValueKind.String) is { ValueKind: JsonValueKind.String } value ? value.GetString() : null;

    static double? Number(JsonElement obj, string key) =>
        Field(obj, key, JsonValueKind.Number) is { ValueKind: JsonValueKind.Number } value &&
        value.TryGetDouble(out double number) && double.IsFinite(number) ? number : null;
}
