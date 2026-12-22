using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// The fixed waste bins and tied bags in the web's item room. Only the room can confirm a new bag or move.
// The browser seeds empty rooms with the full kitchen. Local Windows bags keep their own IDs and save data.
internal sealed class SharedWaste
{
    static readonly (string Type, string Store, int Capacity)[] Definitions =
        [("binFood", "binsFood", 8), ("binPack", "binsPack", 12), ("bin", "sinkBins", 12)];

    sealed record Bin(string Id, bool NoBag, double Amount, string? Version);
    sealed record Bag(string Contents, string? Holder, string? Pose, string? Version = null);
    sealed record MoveRequest(string Id, int Tag, long Number, long Until);
    MoveRequest? moving;
    string? reply;
    static readonly string[] Sorts = ["food", "package", "rest"];
    static readonly Regex BagId = new(@"\ArubbishBag#[0-9]{1,12}\z"); // items.js mint and lifesync.js lifeId
    readonly Dictionary<string, Bag> bags = new();
    sealed record Request(long Number, long Until);
    readonly Dictionary<int, Bin> bins = new();
    readonly Dictionary<string, Request> pending = new();
    bool paging, ready;
    long sequence;
    const int RequestTimeoutMs = 4000;

    internal void Reset()
    {
        bins.Clear();
        bags.Clear();
        pending.Clear();
        moving = null;
        reply = null;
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

    // #2898: shared wm tag id version take | put X Y Z yaw | drop sort. One hand operation at a time.
    // Send only the destination. An ordinary item batch could recreate a discarded bag.
    internal string? Move(string[] f, string self)
    {
        if (!ready || self.Length == 0 || f.Length < 6 || !int.TryParse(f[2], NumberStyles.None,
            CultureInfo.InvariantCulture, out int tag) || tag <= 0 || !bags.TryGetValue(f[3], out var bag) ||
            bag.Version == null || f[4] != bag.Version) return null;
        long now = Environment.TickCount64;
        if (moving != null && moving.Until > now) return null;

        object destination;
        if (f[5] == "take" && f.Length == 6 && bag.Holder == null) destination = new { at = "hand" };
        else if (bag.Holder != self) return null;
        else if (f[5] == "drop" && f.Length == 7 && f[6] is "0" or "1" or "2")
            destination = new { at = "bin", sort = Sorts[f[6][0] - '0'] };
        else if (f[5] == "put" && f.Length == 10)
        {
            double[] v = new double[4];
            for (int i = 0; i < v.Length; i++)
                if (!double.TryParse(f[i + 6], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) ||
                    !double.IsFinite(v[i])) return null;
            if (v[0] is < -160000 or > 60000 || v[1] is < -160000 or > 60000 || v[2] is < -6000 or > 12000) return null;
            destination = new { at = "world", pos = new[] { v[0] / 100, v[2] / 100, v[1] / 100 },
                yaw = -Math.IEEERemainder(v[3], 360) * Math.PI / 180 };
        }
        else return null;
        moving = new(f[3], tag, ++sequence, now + RequestTimeoutMs);
        reply = null;
        return JsonSerializer.Serialize(new { t = "li", n = sequence, mb = new object[] { f[3], bag.Version, destination } });
    }

    internal void Receive(JsonElement message, string self)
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
        if (Text(message, "mb") is { } moved)
        {
            string? refused = Text(message, "no");
            if (moving is { } request && request.Id == moved && Number(message, "n") == request.Number &&
                (refused != null || Text(message, "by") == self))
            {
                string result = refused switch { null => "ok", "stale" or "held" or "full" or "bad" or "slow" or "save" => refused, _ => "no" };
                reply = FormattableString.Invariant($"waste-reply\t{request.Tag}\t{result}");
                moving = null;
            }
            else if (refused != null) return;
        }
        else if (Text(message, "no") is not null)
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
        bags.Remove(id);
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
            if (BagId.IsMatch(id))
            {
                if (ReadBag(item, row[1]) is { } bag) bags[id] = bag with { Version = version };
                else bags.Remove(id); // e.g. moved from the floor into storage
                continue;
            }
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

    // src/waste.js tieBag moves the bin's volume and its separate item counts into the bag.
    // A carton can count once but occupy two units. Vacuum dust has no part at all.
    static Bag? ReadBag(JsonElement item, JsonElement holder)
    {
        if (Text(item, "type") != "rubbishBag") return null;
        static int Kind(string? key) => key switch { "food" => 0, "package" => 1, "rest" => 2, _ => -1 };
        int sort = Kind(Text(Field(item, "machine", JsonValueKind.Object), "sort"));
        if (sort < 0 || Number(item, "amount") is not double amount || amount <= 0 || amount > Definitions[sort].Capacity)
            return null;
        var counts = new double[Definitions.Length];
        if (item.TryGetProperty("parts", out var parts))
        {
            if (parts.ValueKind != JsonValueKind.Array || parts.GetArrayLength() > 16) return null;
            foreach (var part in parts.EnumerateArray())
            {
                int k = Kind(Text(part, "type"));
                if (k < 0 || Number(part, "amount") is not double count || count < 0 ||
                    (counts[k] += count) > Definitions[sort].Capacity) return null;
            }
        }
        string contents = FormattableString.Invariant(
            $"{sort}\t{amount:0.######}\t{counts[0]:0.######}\t{counts[1]:0.######}\t{counts[2]:0.######}");
        var place = Field(item, "place", JsonValueKind.Object);
        if (Text(place, "at") == "hand")
            return holder.ValueKind == JsonValueKind.String && holder.GetString() is { Length: > 0 and <= 80 } owner
                ? new Bag(contents, owner, null) : null;

        var pos = Field(place, "pos", JsonValueKind.Array);
        if (Text(place, "at") != "world" || holder.ValueKind != JsonValueKind.Number || !holder.TryGetInt32(out int held) ||
            held != 0 || pos.ValueKind != JsonValueKind.Array || pos.GetArrayLength() != 3 ||
            Number(place, "yaw") is not double yaw) return null;
        // THING_SYNC bounds, then the same axis swap and yaw sign as SharedMess.
        static bool Axis(JsonElement v, double min, double max, out double n)
        {
            n = 0;
            return v.ValueKind == JsonValueKind.Number && v.TryGetDouble(out n) && n >= min && n <= max;
        }
        if (!Axis(pos[0], -1600, 600, out var x) || !Axis(pos[1], -60, 120, out var y) ||
            !Axis(pos[2], -1600, 600, out var z)) return null;
        double degrees = -Math.IEEERemainder(yaw, 2 * Math.PI) * 180 / Math.PI;
        return new Bag(contents, null, FormattableString.Invariant(
            $"{x * 100:0.###}\t{z * 100:0.###}\t{y * 100:0.###}\t{degrees + 0.0:0.###}"));
    }

    internal IEnumerable<string> Rows(string own)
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
        if (moving is { } move)
        {
            string status = Environment.TickCount64 < move.Until ? "pending" : "timeout";
            yield return FormattableString.Invariant($"waste-reply\t{move.Tag}\t{status}");
        }
        else if (reply != null) yield return reply;
        foreach (var (id, bag) in bags)
        {
            if (bag.Version != null && (bag.Holder == null || bag.Holder == own))
                yield return $"waste-move\t{id}\t{bag.Version}";
            string location = bag.Holder == null ? $"world\t{bag.Pose}" : bag.Holder == own ? "mine" : "other";
            yield return $"waste-bag\t{id}\t{bag.Contents}\t{location}";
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
