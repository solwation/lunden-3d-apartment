using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace Lunden.Launcher;

// #2341: the web's life items (src/items.js instances such as `board#3`, shared through src/lifeshare.js `li` batches and
// cloudflare/life.js) that the Windows hand carries as ordinary carry items. The export names those carry items by the
// stock place they start in (`furn_life_<store>_<slot>`), so a room instance is ours to show when its home is that place.
// The game sees them as shared things with fixed `z<i>` ids (tools/unreal-engine/python/shared_thing_ids.py LIFE): the same
// `th` rows and `shared th` commands as src/thingsync.js things, which this class turns into `li` records and back.
//   - The room's record of the instance decides: in a hand (`held`, ours or another player's), lying (`world`), at its
//     home slot (`home`), anywhere else (another slot, on a carrier) out of our sight (`held` by nobody we know).
//   - Our take / put / home becomes one `li` batch with that instance's whole record and only its place changed, so its
//     contents (how much is left, what lies on it) stay the room's. A batch waits for the room's kitchen: what the game
//     carries in when it joins is told once the welcome's last page is here.
//   - The room seeds its kitchen from the first browser (lifeshare.js welcome); an instance the room does not have stays
//     the game's own, as in an empty room.
internal sealed class SharedLife
{
    // wire id, ITEMS type, the stock place (src/config.js LIFE_FOOD.stock / LIFE_TOOLS.stock) the export names the item by
    internal static readonly (string Wire, string Type, string Store, int Slot)[] Items =
    [
        ("z0", "board", "boardRack", 0),       // furn_life_boardRack_0, the cutting board
        ("z1", "breadBag", "pantry", 0),       // furn_life_pantry_0, the bread bag
        ("z2", "bunBag", "pantry", 1),         // furn_life_pantry_1, the hot-dog buns
        ("z3", "sausagePack", "fridge", 11),   // furn_life_fridge_11, the sausage pack
    ];
    internal static bool Owns(string wire) => Array.FindIndex(Items, i => i.Wire == wire) >= 0;

    sealed record Record(JsonObject E, string? Holder);
    sealed record State(string Mode, string By, double[]? Pose, long Rev, bool Refused, string Sig);
    readonly Dictionary<string, Record> kitchen = new(StringComparer.Ordinal); // only the mapped types
    Dictionary<string, Record>? page;
    readonly Dictionary<string, string> chosen = new(StringComparer.Ordinal); // wire -> instance id
    readonly Dictionary<string, State> states = new(StringComparer.Ordinal);
    readonly Dictionary<string, JsonObject> wanted = new(StringComparer.Ordinal); // wire -> the place the game wants
    readonly List<string> order = [];
    bool live;
    long sequence, revision; // (revision never restarts: the game keeps the highest it has seen per thing until a welcome)
    // THING_SYNC x / y / z: the room drops a batch with a place outside them
    static readonly (double Min, double Max)[] Bounds = [(-1600, 600), (-60, 120), (-1600, 600)];

    internal bool Live => live;

    internal void Reset()
    {
        kitchen.Clear(); chosen.Clear(); states.Clear(); wanted.Clear(); order.Clear();
        page = null;
        live = false;
    }

    static string? Text(JsonNode? node, string key) =>
        node is JsonObject o && o.TryGetPropertyValue(key, out var v) && v is JsonValue j && j.TryGetValue(out string? s) ? s : null;
    static double? Number(JsonNode? node, string key) =>
        node is JsonObject o && o.TryGetPropertyValue(key, out var v) && v is JsonValue j && j.TryGetValue(out double d) && double.IsFinite(d) ? d : null;

    static string? HomeKey(JsonObject e)
    {
        var home = e["home"] as JsonObject ?? (Text(e["place"], "at") == "slot" ? e["place"] as JsonObject : null);
        return home != null && Text(home, "at") == "slot" && Text(home, "store") is { } store && Number(home, "slot") is double slot
            ? FormattableString.Invariant($"{store}:{slot}") : null;
    }

    static bool Mapped(string? type) => Array.FindIndex(Items, i => i.Type == type) >= 0;

    void Read(JsonElement rows, Dictionary<string, Record> into, ISet<string> touched)
    {
        if (rows.ValueKind != JsonValueKind.Array) return;
        foreach (var row in rows.EnumerateArray().Take(700)) // LIFE_SYNC.max
        {
            if (row.ValueKind != JsonValueKind.Array || row.GetArrayLength() < 2 || row[0].ValueKind != JsonValueKind.Object) continue;
            if (JsonNode.Parse(row[0].GetRawText()) is not JsonObject e || Text(e, "id") is not { Length: > 0 and <= 40 } id) continue;
            touched.Add(id);
            if (!Mapped(Text(e, "type")) || e["place"] is not JsonObject) { into.Remove(id); continue; }
            string? holder = row[1].ValueKind == JsonValueKind.String ? new string(row[1].GetString()!.Where(c => !char.IsControl(c)).Take(16).ToArray()) : null;
            into[id] = new(e, holder);
        }
    }

    /// <summary>A `li` message from the room (the whole kitchen in pages, a broadcast or our refused batch).</summary>
    internal void Receive(JsonElement m)
    {
        static JsonElement Field(JsonElement o, string key) => o.TryGetProperty(key, out var v) ? v : default;
        if (Field(m, "k") is { ValueKind: JsonValueKind.String } k && k.GetString() == "a")
        {
            if (Field(m, "f").ValueKind == JsonValueKind.Number) page = new(StringComparer.Ordinal);
            if (page == null) return;
            Read(Field(m, "r"), page, new HashSet<string>());
            if (Field(m, "z").ValueKind != JsonValueKind.Number) return;
            kitchen.Clear();
            foreach (var (id, r) in page) kitchen[id] = r;
            page = null;
            live = true;
            chosen.Clear();
            foreach (var item in Items) Update(item.Wire, "", false);
            return;
        }
        if (!live) return;
        // the room's own changes (a player left) say nothing (`by` ''); our refused batch says `no` and gives the room's word
        bool refused = Field(m, "no").ValueKind == JsonValueKind.String;
        string by = refused ? "" : Field(m, "by") is { ValueKind: JsonValueKind.String } b ? new string(b.GetString()!.Where(c => !char.IsControl(c)).Take(16).ToArray()) : "";
        var touched = new HashSet<string>(StringComparer.Ordinal);
        if (Field(m, "x") is { ValueKind: JsonValueKind.Array } gone)
            foreach (var id in gone.EnumerateArray().Where(v => v.ValueKind == JsonValueKind.String))
                if (kitchen.Remove(id.GetString()!)) touched.Add(id.GetString()!);
        Read(Field(m, "s"), kitchen, touched);
        foreach (var item in Items)
            if (chosen.TryGetValue(item.Wire, out var was) && touched.Contains(was) || !chosen.ContainsKey(item.Wire))
                Update(item.Wire, by, refused && chosen.TryGetValue(item.Wire, out var id) && touched.Contains(id));
    }

    /// <summary>The room instance shown as `wire`: the one we showed before while it is still there, else the first by id
    /// whose home is the item's stock place (a restocked bag is a new instance with the same home).</summary>
    Record? Pick(string wire)
    {
        var item = Items.First(i => i.Wire == wire);
        if (chosen.TryGetValue(wire, out var id) && kitchen.TryGetValue(id, out var known) && Text(known.E, "type") == item.Type) return known;
        string home = FormattableString.Invariant($"{item.Store}:{item.Slot}");
        foreach (var (key, r) in kitchen.OrderBy(p => p.Key, StringComparer.Ordinal))
            if (Text(r.E, "type") == item.Type && HomeKey(r.E) == home) { chosen[wire] = key; return r; }
        chosen.Remove(wire);
        return null;
    }

    void Update(string wire, string by, bool refused)
    {
        var item = Items.First(i => i.Wire == wire);
        var r = Pick(wire);
        if (r == null) { states.Remove(wire); return; } // (not the room's: the game keeps its own)
        var place = (JsonObject)r.E["place"]!;
        string at = Text(place, "at") ?? "";
        string mode; double[]? pose = null;
        if (at == "hand") { mode = "held"; by = r.Holder ?? ""; }
        else if (at == "world" && place["pos"] is JsonArray pos && pos.Count == 3 && Number(place, "yaw") is double yaw)
        {
            var v = pos.Select(n => n is JsonValue j && j.TryGetValue(out double d) && double.IsFinite(d) ? d : double.NaN).ToArray();
            if (v.Any(double.IsNaN)) return;
            mode = "world";
            // web metres (x, y up, z) -> Unreal cm (x, y = web z, z = web y); a web yaw turns the other way (ThingSpace's mirror)
            pose = [v[0] * 100 + 0.0, v[2] * 100 + 0.0, v[1] * 100 + 0.0, 0, -Math.IEEERemainder(yaw, 2 * Math.PI) * 180 / Math.PI + 0.0, 0];
        }
        else if (at == "slot" && Text(place, "store") == item.Store && Number(place, "slot") == item.Slot) mode = "home";
        else { mode = "held"; by = ""; } // another slot or on a carrier: not where Windows can show it
        string sig = mode + "|" + by + "|" + (pose == null ? "" : string.Join(',', pose.Select(n => n.ToString("0.###", CultureInfo.InvariantCulture))));
        if (!refused && states.TryGetValue(wire, out var old) && old.Sig == sig) return;
        states[wire] = new(mode, by, pose, ++revision, refused, sig);
    }

    static bool Mine(string by, string own) => own.Length > 0 && by.Length > 0 && (by == own || own.Length > 16 && by == own[..16]);

    /// <summary>`th z<i> rev mode mine refused [x y z pitch yaw roll]` for each item the room has, as SharedRoom's thing rows.</summary>
    internal IEnumerable<string> Rows(string own)
    {
        foreach (var item in Items)
        {
            if (!states.TryGetValue(item.Wire, out var s)) continue;
            string row = FormattableString.Invariant($"th\t{item.Wire}\t{s.Rev}\t{s.Mode}\t{(Mine(s.By, own) ? 1 : 0)}\t{(s.Refused ? 1 : 0)}");
            if (s.Pose != null) row += "\t" + string.Join('\t', s.Pose.Select(n => n.ToString("0.###", CultureInfo.InvariantCulture)));
            yield return row;
        }
    }

    /// <summary>The game's `shared th z<i> take | home | put x y z pitch yaw roll` (Unreal cm and degrees): kept until it
    /// can go (Next). False for anything else.</summary>
    internal bool Offer(string[] f)
    {
        if (f.Length < 4 || !Owns(f[2])) return false;
        JsonObject place;
        if (f.Length == 4 && f[3] == "take") place = new() { ["at"] = "hand" };
        else if (f.Length == 4 && f[3] == "home") place = new() { ["at"] = "home" }; // (resolved against the record in Next)
        else if (f.Length is 10 or 11 && f[3] == "put")
        {
            var v = new double[6];
            for (int k = 0; k < 6; k++)
                if (!double.TryParse(f[4 + k], NumberStyles.Float, CultureInfo.InvariantCulture, out v[k]) || !double.IsFinite(v[k])) return false;
            double[] web = [Math.Round(v[0] / 100, 3) + 0.0, Math.Round(v[2] / 100, 3) + 0.0, Math.Round(v[1] / 100, 3) + 0.0];
            for (int k = 0; k < 3; k++) if (web[k] < Bounds[k].Min || web[k] > Bounds[k].Max) return false;
            double yaw = Math.Round(-Math.IEEERemainder(v[4], 360) * Math.PI / 180, 3) + 0.0;
            place = new() { ["at"] = "world", ["pos"] = new JsonArray(web[0], web[1], web[2]), ["yaw"] = yaw };
        }
        else return false;
        wanted[f[2]] = place;
        order.Remove(f[2]);
        order.Add(f[2]);
        return true;
    }

    /// <summary>One `li` batch of the game's wanted places (each item's whole record, its place changed), or null.</summary>
    internal string? Next(string own = "")
    {
        if (!live || wanted.Count == 0) return null;
        var s = new JsonArray();
        foreach (string wire in order.ToArray())
        {
            var place = wanted[wire];
            wanted.Remove(wire); order.Remove(wire);
            if (Pick(wire) is not { } r) continue; // (the room has no such instance: ours alone)
            var item = Items.First(i => i.Wire == wire);
            var e = (JsonObject)r.E.DeepClone();
            var now = (JsonObject)e["place"]!;
            var home = e["home"] as JsonObject ?? (Text(now, "at") == "slot" ? (JsonObject)now.DeepClone()
                : new JsonObject { ["at"] = "slot", ["store"] = item.Store, ["slot"] = item.Slot });
            if (Text(place, "at") == "home") { e["place"] = home.DeepClone(); e.Remove("home"); } // (items.js record: a home that is the place is left out)
            else { e["place"] = place.DeepClone(); e["home"] = home.DeepClone(); }
            if (JsonNode.DeepEquals(e["place"], now) && (Text(now, "at") != "hand" || Mine(r.Holder ?? "", own))) continue; // (already so)
            s.Add(e);
        }
        if (s.Count == 0) return null;
        return new JsonObject { ["t"] = "li", ["n"] = ++sequence, ["s"] = s }.ToJsonString();
    }
}
