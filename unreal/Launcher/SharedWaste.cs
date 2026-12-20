using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// The fixed waste bins in the web's item room. The only outgoing operation is a versioned new bag.
// The browser seeds empty rooms with the full kitchen. Local Windows bags keep their own IDs and save data.
internal sealed class SharedWaste
{
    static readonly (string Type, string Store, int Capacity)[] Definitions =
        [("binFood", "binsFood", 8), ("binPack", "binsPack", 12), ("bin", "sinkBins", 12)];

    sealed record Bin(string Id, bool NoBag, double Amount, string? Version);
    sealed record Request(long Number, long Until);
    readonly Dictionary<int, Bin> bins = new();
    readonly Dictionary<string, Request> pending = new();
    bool paging, ready;
    long sequence;
    const int RequestTimeoutMs = 4000;

    internal void Reset()
    {
        bins.Clear();
        pending.Clear();
        paging = ready = false;
    }

    internal string? Offer(string[] fields)
    {
        if (!ready || fields.Length != 4 ||
            !int.TryParse(fields[2], NumberStyles.None, CultureInfo.InvariantCulture, out int sort) ||
            !bins.TryGetValue(sort, out var bin) || bin.Version is not { } version || fields[3] != version)
            return null;
        long now = Environment.TickCount64;
        if (pending.TryGetValue(bin.Id, out var request) && request.Until > now) return null;
        pending[bin.Id] = new(++sequence, now + RequestTimeoutMs);
        return JsonSerializer.Serialize(new { t = "li", n = sequence, nb = new[] { bin.Id, version } });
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
            ReadRows(message, "r");
            if (Number(message, "z") == 1)
            {
                paging = false;
                ready = true;
            }
            return;
        }

        if (!ready) return;
        if (Text(message, "no") is not null)
        {
            if (Text(message, "nb") is not { } id || !pending.TryGetValue(id, out var request) ||
                Field(message, "n", JsonValueKind.Number) is not { ValueKind: JsonValueKind.Number } number ||
                !number.TryGetInt64(out long n) || n != request.Number)
                return;
            pending.Remove(id);
        }
        var removed = Field(message, "x", JsonValueKind.Array);
        if (removed.ValueKind == JsonValueKind.Array)
            foreach (var id in removed.EnumerateArray().Where(v => v.ValueKind == JsonValueKind.String))
                Forget(id.GetString()!);
        ReadRows(message, "s");
    }

    void Forget(string id)
    {
        foreach (var (sort, bin) in bins)
            if (bin.Id == id)
            {
                bins.Remove(sort);
                pending.Remove(id);
                return;
            }
    }

    void ReadRows(JsonElement message, string field)
    {
        var rows = Field(message, field, JsonValueKind.Array);
        var versions = Field(message, "bv", JsonValueKind.Object);
        if (rows.ValueKind != JsonValueKind.Array) return;
        foreach (var row in rows.EnumerateArray())
        {
            if (row.ValueKind != JsonValueKind.Array || row.GetArrayLength() != 2) continue;
            var item = row[0];
            string? id = Text(item, "id");
            if (string.IsNullOrEmpty(id)) continue;
            string? version = Text(versions, id);
            if (!Guid.TryParseExact(version, "D", out _)) version = null;
            var bin = ReadBin(item, row[1], id, version);
            if (bin is { } known)
            {
                if (bins.TryGetValue(known.Sort, out var previous) && previous != known.Bin) pending.Remove(previous.Id);
                bins[known.Sort] = known.Bin;
            }
            else Forget(id);
        }
    }

    static (int Sort, Bin Bin)? ReadBin(JsonElement item, JsonElement holder, string id, string? version)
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
        var parts = Field(item, "parts", JsonValueKind.Array);
        bool empty = amount == 0 && (parts.ValueKind != JsonValueKind.Array || parts.GetArrayLength() == 0);
        return (sort, new Bin(id, noBag, amount.Value, noBag && empty ? version : null));
    }

    internal IEnumerable<string> Rows()
    {
        if (!ready) yield break;
        // A complete empty room is authoritative. A disconnect or incomplete welcome is not.
        yield return "waste-ready\t1";
        foreach (var (sort, bin) in bins)
        {
            yield return FormattableString.Invariant($"waste\t{sort}\t{(bin.NoBag ? 1 : 0)}\t{bin.Amount:0.######}");
            if (bin.Version != null)
                yield return FormattableString.Invariant($"waste-newbag\t{sort}\t{bin.Version}");
        }
    }

    static JsonElement Field(JsonElement obj, string key, JsonValueKind kind) =>
        obj.ValueKind == JsonValueKind.Object && obj.TryGetProperty(key, out var value) && value.ValueKind == kind ? value : default;

    static string? Text(JsonElement obj, string key) =>
        Field(obj, key, JsonValueKind.String) is { ValueKind: JsonValueKind.String } value ? value.GetString() : null;

    static double? Number(JsonElement obj, string key) =>
        Field(obj, key, JsonValueKind.Number) is { ValueKind: JsonValueKind.Number } value &&
        value.TryGetDouble(out double number) && double.IsFinite(number) ? number : null;
}
