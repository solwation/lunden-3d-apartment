using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// #3122: every list of the web's picker as finished words, for the game's Topplistor: what src/boards.js render() and src/leaderboard.js
// fill() show. tools/unreal-engine/boards-contract.json (boards-contract.mjs) has the lists, so a new one on the web comes with the launcher.
internal sealed record BoardLists(int Rows, BoardLists.List[] Lists, Dictionary<string, string> Medals, BoardLists.Phrases Words)
{
    internal sealed record List(string Id, string Kind, string Title, string Unit);
    internal sealed record Phrases(string First, string None, string Empty, string Level);

    /// <summary>One row of GET /scores or of a list in GET /boards, checked.</summary>
    internal readonly record struct Entry(string Name, long Value, string Look, string Key, double Updated, string Medal)
    {
        internal string Label => Name.Length == 0 ? "Anonym" : Name;
    }

    internal static readonly BoardLists Web = Load();
    static readonly NumberFormatInfo Swedish = new() { NumberGroupSeparator = "\u00a0" }; // sv-SE toLocaleString

    static BoardLists Load()
    {
        using var source = typeof(BoardLists).Assembly.GetManifestResourceStream("Lunden.boards-contract.json")!;
        return JsonSerializer.Deserialize<BoardLists>(source, new JsonSerializerOptions(JsonSerializerDefaults.Web))!;
    }

    internal static Entry[] Read(JsonElement rows, string number, int most = 10)
    {
        if (rows.ValueKind != JsonValueKind.Array || rows.GetArrayLength() > most) throw new InvalidDataException("Invalid board list.");
        static string Text(JsonElement row, string key) => row.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString()! : "";
        return [.. rows.EnumerateArray().Select(row =>
        {
            if (row.ValueKind != JsonValueKind.Object || !row.TryGetProperty("name", out var name) || name.ValueKind != JsonValueKind.String ||
                !row.TryGetProperty(number, out var value) || value.ValueKind != JsonValueKind.Number || !value.TryGetInt64(out long count) || count < 0)
                throw new InvalidDataException("Invalid board row.");
            string label = string.Concat(name.GetString()!.Take(20).Select(ch => char.IsControl(ch) || ch is '\u2028' or '\u2029' ? ' ' : ch)).Trim();
            double updated = row.TryGetProperty("updated", out var at) && at.ValueKind == JsonValueKind.Number ? at.GetDouble() : 0;
            return new Entry(label, count, BoardsBridge.Portrait(Text(row, "avatar")), Text(row, "key"), updated, Text(row, "medal"));
        })];
    }

    /// <summary>src/rowkey.js: the public key of the row of a player id.</summary>
    internal static string RowKey(string id) => Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("lunden-row:" + id)).AsSpan(0, 8));

    static string Time(double ms, string format) => ms is > 0 and < 8.64e15
        ? DateTimeOffset.FromUnixTimeMilliseconds((long)ms).ToLocalTime().ToString(format, CultureInfo.InvariantCulture) : "";

    string Value(List list, Entry row) => list.Kind switch
    {
        "score" => row.Value.ToString(CultureInfo.InvariantCulture),
        "first" => Time(row.Value, "yyyy-MM-dd HH:mm"),
        "medals-top" when Medals.TryGetValue(row.Medal, out var medal) => $"{medal} {Words.Level} {row.Value.ToString(CultureInfo.InvariantCulture)}",
        _ => $"{row.Value.ToString("N0", Swedish)} {list.Unit}".Trim()
    };

    /// <summary>The string table's rows: Boards ("id\ttitle\thint" a line, in the picker's order) and Board.&lt;id&gt;, a line for each row:
    /// "1. name\tday\tvalue\tlook\tmine", or only words for an empty list. `scores` null: they could not be read.</summary>
    internal string Table(Entry[]? scores, Func<string, Entry[]> boards, string id, string name)
    {
        string mine = id.Length == 0 ? "" : RowKey(id), account = AccountBridge.AccountKey(name);
        bool Mine(Entry row) => account.Length > 0 ? AccountBridge.AccountKey(row.Name) == account : mine.Length > 0 && row.Key == mine;
        var table = new StringBuilder(PresencePacket.Row("Boards", string.Join('\n', Lists.Select(l => $"{l.Id}\t{l.Title}\t{(l.Kind == "first" ? Words.First : "")}"))));
        foreach (var list in Lists)
        {
            bool total = list.Kind == "score";
            var rows = total ? scores : boards(list.Id);
            string text = rows == null ? "Listan kunde inte hämtas." : rows.Length == 0 ? total ? Words.None : Words.Empty
                : string.Join('\n', rows.Take(Rows).Select((row, i) => string.Join('\t', $"{i + 1}. {row.Label}", total ? Time(row.Updated, "yyyy-MM-dd") : "",
                    Value(list, row), row.Look, Mine(row) ? "1" : "")));
            table.Append(PresencePacket.Row("Board." + list.Id, text));
        }
        return table.ToString();
    }
}
