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
    // #2341: the bread slices and sandwiches (ITEMS.breadSlice instances, their toppings `parts`) the game's BP_LundenSandwich
    // shows on the cutting board, the three plates, in the hand or in the toaster; the plates by their stock place
    // (LIFE_TOOLS.stock ['plate', 'plates', 0 … 2], the export's furn_life_plates_<i>)
    const string Slice = "breadSlice", Plate = "plate";
    internal const int Plates = 3, BoardSpots = 9, PlateSpots = 6, ToasterSlots = 2; // ITEMS.board / plate carrier slots, the toaster's
    internal const int SliceBites = 4; // ITEMS.breadSlice.bites: its amount 1 is eaten in quarters
    internal const double BagFull = 12; // LIFE_FOOD.amounts.breadBag (a record leaves out the default amount)
    internal const double EggSeconds = 8; // EGG.seconds: a fried egg the game lays on a slice is cooked this long
    // a part the game adds (src/cooking.js spread / addTopping): LIFE.butter.g, ITEMS cheeseSlice / cucumberSlice amounts, a
    // fried egg with its own flat `machine` {cook, cooked} as cooking.js addTopping gives a cooked topping (the room takes a
    // part's flat machine since #3325, src/lifesync.js cleanPart; the game reports no egg's cooking, so EGG.seconds)
    static readonly (string Type, Func<JsonObject> Make)[] Parts =
    [
        ("butter", () => new() { ["type"] = "butter", ["amount"] = 8 }),
        ("cheeseSlice", () => new() { ["type"] = "cheeseSlice", ["amount"] = 12 }),
        ("cucumberSlice", () => new() { ["type"] = "cucumberSlice", ["amount"] = 10 }),
        ("friedEgg", () => new() { ["type"] = "friedEgg", ["amount"] = 1, ["machine"] = new JsonObject { ["cook"] = EggSeconds, ["cooked"] = true } }),
    ];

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
        views.Clear(); outbox.Clear(); inflight.Clear(); retries.Clear(); sausageViews.Clear(); frozenViews.Clear(); pieceViews.Clear();
        page = null;
        live = false;
    }

    static string? Text(JsonNode? node, string key) =>
        node is JsonObject o && o.TryGetPropertyValue(key, out var v) && v is JsonValue j && j.TryGetValue(out string? s) ? s : null;
    static double? Number(JsonNode? node, string key) =>
        node is JsonObject o && o.TryGetPropertyValue(key, out var v) && v is JsonValue j
            && (j.TryGetValue(out double d) || j.TryGetValue(out int i) && (d = i) == i) && double.IsFinite(d) ? d : null; // (int: made here)

    static string? HomeKey(JsonObject e)
    {
        var home = e["home"] as JsonObject ?? (Text(e["place"], "at") == "slot" ? e["place"] as JsonObject : null);
        return home != null && Text(home, "at") == "slot" && Text(home, "store") is { } store && Number(home, "slot") is double slot
            ? FormattableString.Invariant($"{store}:{slot}") : null;
    }

    static bool Mapped(string? type) => Array.FindIndex(Items, i => i.Type == type) >= 0 || type is Slice or Plate or Sausage or Bun
        || Array.IndexOf(PieceTypes, type) > 0
        || FrozenKind(type) >= 0 || Array.FindIndex(FrozenBoxes, f => f.Box == type) >= 0;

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
        // #2341: the room's word now. #3329: a batch refused for another reason than "somebody holds it" (`slow`: it came too
        // soon after the one before; a failed save) goes once more, twice at most in a row, as lifeshare.js does; until then
        // what we sent still counts as the room's. Anything newer from the game in the outbox goes instead.
        string no = refused ? Field(m, "no").GetString()! : "";
        if (refused || Mine(by, me))
            foreach (var id in RowIds(m))
            {
                int tries = refused && no != "held" ? retries.GetValueOrDefault(id) + 1 : 0;
                if (tries is > 0 and <= 2 && inflight.TryGetValue(id, out var sent)) { retries[id] = tries; outbox.TryAdd(id, sent.E); }
                else retries.Remove(id);
                inflight.Remove(id);
            }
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
        me = own;
        foreach (string row in SliceRows(own)) yield return row;
        foreach (string row in PieceRows(own)) yield return row; // #3156: the cheese and cucumber slices
        foreach (string row in SausageRows(own)) yield return row; // #2341: the grill sausages
        foreach (string row in FrozenRows(own)) yield return row; // #2341: the frozen pizzas and pirogs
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
        if (!live || wanted.Count == 0 && outbox.Count == 0) return null;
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
        // #2341: the game's slices (OfferSlices), sent as they are now; what was eaten up goes as `x`
        var x = new JsonArray();
        long sentAt = Environment.TickCount64;
        foreach (var (id, e) in outbox.ToArray())
        {
            if (s.Count + x.Count >= 30) break; // LIFE_SYNC.ops (the rest next time)
            outbox.Remove(id);
            int same = s.ToList().FindIndex(r => Text(r, "id") == id);
            if (e == null) { if (kitchen.ContainsKey(id)) x.Add(id); }
            else if (same >= 0) // (the bag taken or put by the hand too: one record, the hand's place and our count)
            {
                var both = (JsonObject)e.DeepClone();
                both["place"] = s[same]!["place"]!.DeepClone();
                if (s[same]!["home"] is { } home) both["home"] = home.DeepClone(); else both.Remove("home");
                s[same] = both;
            }
            else s.Add(e.DeepClone());
            inflight[id] = (e, sentAt);
        }
        if (s.Count == 0 && x.Count == 0) return null;
        var batch = new JsonObject { ["t"] = "li", ["n"] = ++sequence, ["s"] = s };
        if (x.Count > 0) batch["x"] = x;
        return batch.ToJsonString();
    }

    // --- #2341: the bread slices and sandwiches ---------------------------------------------------------------------------
    // The game knows no ids: it tells the slices it has as places and looks (`shared sl <rev> <bag> h,w,s,p,n,b,c,u,e,t …`)
    // and shows the room's as `sl-rev <rev> <bag>` and `sl h w s p n b c u e t` rows. h: 0 lying on a carrier (w 0 the board,
    // spot s; w 1 the plate of row p, spot s; w 2 lying loose, its row then ending `x y z yaw`: Unreal cm and degrees, the
    // report's entry `,x,y,z,yaw`), 1 in our hand, 2 in the toaster; n bites left of SliceBites, b butter, c cheese
    // slices, u cucumber slices, e fried eggs, t toasted. `rev` grows whenever what the game should show is no longer what
    // it has (somebody else's change, a refusal, a welcome); the game rebuilds its slices from the rows then. Its report
    // names the rev it has, so the launcher knows which instance each of its slices was (views) and turns the difference
    // into records: a slice with the same place and look is unchanged, then the same place (a topping, a bite), the same
    // look (moved), any other (both); one left over is new (an id of our own range, as lifeshare.js mint), one gone was
    // eaten up (`x`). Until the room has answered, what we sent counts as the room's (outbox, inflight).
    internal readonly record struct SliceState(int H, int W, int S, int P, int N, int B, int C, int U, int E, int T,
        int X = 0, int Y = 0, int Z = 0, int Yaw = 0)
    {
        internal bool SamePlace(SliceState o) => H == o.H && (H != 0 || W == o.W && (W == 2
            ? X == o.X && Y == o.Y && Z == o.Z && Yaw == o.Yaw : S == o.S && (W == 0 || P == o.P)));
        internal bool SameLook(SliceState o) => N == o.N && B == o.B && C == o.C && U == o.U && E == o.E && T == o.T;
        internal string Row => FormattableString.Invariant($"sl\t{H}\t{W}\t{S}\t{P}\t{N}\t{B}\t{C}\t{U}\t{E}\t{T}")
            + (H == 0 && W == 2 ? FormattableString.Invariant($"\t{X}\t{Y}\t{Z}\t{Yaw}") : "");
    }
    sealed record View(double Bag, List<(string Id, SliceState S)> Slices)
    {
        internal string Sig => FormattableString.Invariant($"{Bag:0.###}|") + string.Join('|', Slices.Select(v => v.S.Row).Order(StringComparer.Ordinal));
    }
    readonly Dictionary<long, View> views = new(); // rev -> what the game was told (or told us) it shows
    readonly Dictionary<string, JsonObject?> outbox = new(StringComparer.Ordinal); // id -> the record to send (null: eaten)
    readonly Dictionary<string, (JsonObject? E, long At)> inflight = new(StringComparer.Ordinal); // sent, not answered yet
    readonly Dictionary<string, int> retries = new(StringComparer.Ordinal); // #3329: id -> refusals in a row (lifeshare.js `tries`)
    long sliceRev; // (never restarts, as `revision`)
    string me = "";
    readonly long tag = Random.Shared.Next(100000, 1000000) * 1000L; // our own range of new ids (lifeshare.js `tag`)
    long serial;

    static IEnumerable<string> RowIds(JsonElement m)
    {
        if (m.TryGetProperty("s", out var s) && s.ValueKind == JsonValueKind.Array)
            foreach (var row in s.EnumerateArray())
                if (row.ValueKind == JsonValueKind.Array && row.GetArrayLength() > 0 && row[0].ValueKind == JsonValueKind.Object
                    && row[0].TryGetProperty("id", out var id) && id.ValueKind == JsonValueKind.String) yield return id.GetString()!;
        if (m.TryGetProperty("x", out var x) && x.ValueKind == JsonValueKind.Array)
            foreach (var id in x.EnumerateArray()) if (id.ValueKind == JsonValueKind.String) yield return id.GetString()!;
    }

    /// <summary>The kitchen as the room will have it once what we sent is taken: (record, holder) by id.</summary>
    Dictionary<string, Record> Effective(string own)
    {
        long now = Environment.TickCount64;
        foreach (var (id, f) in inflight.ToArray()) if (now - f.At > 10000) inflight.Remove(id); // (never answered: the room's word)
        var all = new Dictionary<string, Record>(kitchen, StringComparer.Ordinal);
        foreach (var source in new[] { inflight.ToDictionary(p => p.Key, p => p.Value.E), outbox })
            foreach (var (id, e) in source)
                if (e == null) all.Remove(id);
                else all[id] = new(e, Text(e["place"], "at") == "hand" ? own : null);
        return all;
    }

    static string? FirstHomed(Dictionary<string, Record> all, string type, string home) =>
        all.Where(p => Text(p.Value.E, "type") == type && HomeKey(p.Value.E) == home).Select(p => p.Key).Order(StringComparer.Ordinal).FirstOrDefault();

    string? BoardId(Dictionary<string, Record> all) => Pick("z0") != null && chosen.TryGetValue("z0", out var id) && all.ContainsKey(id) ? id : null;
    static string?[] PlateIds(Dictionary<string, Record> all) =>
        Enumerable.Range(0, Plates).Select(i => FirstHomed(all, Plate, FormattableString.Invariant($"plates:{i}"))).ToArray();

    static int Count(JsonObject e, string type) =>
        e["parts"] is JsonArray parts ? parts.Count(x => Text(x, "type") == type) : 0;

    View RoomView(string own)
    {
        var all = Effective(own);
        string? board = BoardId(all);
        var plates = PlateIds(all);
        bool Seen(string? carrier) => carrier != null && all.TryGetValue(carrier, out var c)
            && (Text(c.E["place"], "at") != "hand" || Mine(c.Holder ?? "", own)); // (on what somebody else holds: out of sight)
        var list = new List<(string, SliceState)>();
        bool hand = false, toaster = false;
        foreach (var (id, r) in all.Where(p => Text(p.Value.E, "type") == Slice).OrderBy(p => p.Key, StringComparer.Ordinal))
        {
            if (list.Count >= 1 + 8) break; // BP_LundenSandwich: the slice worked on and eight spares
            var place = r.E["place"] as JsonObject;
            string at = Text(place, "at") ?? "";
            int h = 0, w = 0, spot = 0, p = 0, x = 0, y = 0, z = 0, yaw = 0;
            if (at == "hand") { if (hand || !Mine(r.Holder ?? "", own)) continue; hand = true; h = 1; }
            else if (at == "slot" && Text(place, "store") == "toaster") { if (toaster) continue; toaster = true; h = 2; }
            else if (at == "on" && Number(place, "slot") is double k && k >= 0 && k == Math.Floor(k))
            {
                string? parent = Text(place, "parent");
                int plate = Array.IndexOf(plates, parent);
                if (parent != null && parent == board && k < BoardSpots && Seen(board)) spot = (int)k;
                else if (plate >= 0 && k < PlateSpots && Seen(parent)) { w = 1; spot = (int)k; p = plate; }
                else continue;
            }
            else if (at == "world" && Loose(place, out x, out y, out z, out yaw)) w = 2; // (lying loose, as the web put it down)
            else continue; // (in a pocket, on something else: not where the game can show a slice)
            double amount = Number(r.E, "amount") ?? 1;
            int n = Math.Clamp((int)Math.Round(amount * SliceBites), 0, SliceBites);
            if (n == 0) continue;
            int Of(string type) => Math.Min(Count(r.E, type), 6); // (LIFE.sandwich.max)
            list.Add((id, new(h, w, spot, p, n, Math.Min(1, Of("butter")), Of("cheeseSlice"), Of("cucumberSlice"), Of("friedEgg"),
                r.E["toasted"] is JsonValue t && t.TryGetValue(out bool yes) && yes ? 1 : 0, x, y, z, yaw)));
        }
        double bag = Pick("z1") is { } b && chosen.TryGetValue("z1", out var bagId) && all.TryGetValue(bagId, out var bagNow)
            ? Number(bagNow.E, "amount") ?? BagFull : -1;
        return new(bag, list);
    }

    IEnumerable<string> SliceRows(string own)
    {
        if (!live) yield break;
        var view = RoomView(own);
        if (!views.TryGetValue(sliceRev, out var had) || had.Sig != view.Sig)
        {
            views[++sliceRev] = view;
            foreach (long old in views.Keys.Where(r => r < sliceRev - 16).ToArray()) views.Remove(old);
        }
        yield return FormattableString.Invariant($"sl-rev\t{sliceRev}\t{views[sliceRev].Bag:0.###}");
        foreach (var (_, s) in views[sliceRev].Slices) yield return s.Row;
    }

    static bool Parse(string text, out SliceState s)
    {
        s = default;
        var v = text.Split(',');
        if (v.Length is not (10 or 14)) return false; // (the game's BP_LundenSandwich always adds x,y,z,yaw)
        var n = new int[14];
        for (int k = 0; k < 10; k++)
            if (!int.TryParse(v[k], NumberStyles.None, CultureInfo.InvariantCulture, out n[k]) || n[k] > 9) return false;
        for (int k = 10; k < v.Length; k++)
            if (!int.TryParse(v[k], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out n[k]) || Math.Abs(n[k]) > 200000) return false;
        s = new(n[0], n[1], n[2], n[3], n[4], n[5], n[6], n[7], n[8], n[9], n[10], n[11], n[12], (int)Math.Round(Math.IEEERemainder(n[13], 360)));
        bool place = s.H switch
        {
            1 or 2 => true,
            0 => s.W switch
            {
                0 => s.S < BoardSpots,
                1 => s.S < PlateSpots && s.P < Plates,
                2 => v.Length == 14 && s.X / 100.0 >= Bounds[0].Min && s.X / 100.0 <= Bounds[0].Max && s.Z / 100.0 >= Bounds[1].Min
                    && s.Z / 100.0 <= Bounds[1].Max && s.Y / 100.0 >= Bounds[2].Min && s.Y / 100.0 <= Bounds[2].Max,
                _ => false,
            },
            _ => false,
        };
        if (s.H != 0 || s.W != 2) s = s with { X = 0, Y = 0, Z = 0, Yaw = 0 };
        if (s.H != 0) s = s with { W = 0, S = 0, P = 0 };
        else if (s.W == 2) s = s with { S = 0, P = 0 };
        else if (s.W == 0) s = s with { P = 0 };
        return place && s.N is >= 1 and <= SliceBites && s.B <= 1 && s.T <= 1 && s.B + s.C + s.U + s.E <= 6;
    }

    /// <summary>The game's `shared sl <rev> <bag> <slice>…`: what differs from what it was shown becomes records (Next).</summary>
    internal bool OfferSlices(string[] f, string own)
    {
        me = own;
        if (!live || f.Length < 4 || f.Length > 4 + 9) return false;
        if (!long.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out long seen)
            || !double.TryParse(f[3], NumberStyles.Float, CultureInfo.InvariantCulture, out double bag) || !double.IsFinite(bag) || bag < -1 || bag > 1000) return false;
        var game = new List<SliceState>();
        foreach (string text in f.Skip(4)) { if (!Parse(text, out var s)) return false; game.Add(s); }
        if (game.Count(s => s.H == 1) > 1 || game.Count(s => s.H == 2) > 1
            || game.Where(s => s.H == 0 && s.W != 2).GroupBy(s => (s.W, s.S, s.P)).Any(g => g.Count() > 1)) return false;
        if (!views.TryGetValue(seen, out var was) && !views.TryGetValue(sliceRev, out was)) return false;
        var all = Effective(own);
        string? board = BoardId(all);
        var plates = PlateIds(all);
        var left = was.Slices.ToList(); // (one gone meanwhile by somebody else's doing stays gone: never made again)
        var shown = new List<(string, SliceState)>();
        var rest = new List<SliceState>();
        foreach (var s in game)
        {
            int k = left.FindIndex(v => v.S == s);
            if (k >= 0) { shown.Add((left[k].Id, s)); left.RemoveAt(k); } else rest.Add(s);
        }
        foreach (Func<SliceState, SliceState, bool> alike in new Func<SliceState, SliceState, bool>[] { (a, b) => a.SamePlace(b), (a, b) => a.SameLook(b), (_, _) => true })
            foreach (var s in rest.ToArray())
            {
                int k = left.FindIndex(v => alike(v.S, s));
                if (k < 0) continue;
                if (all.TryGetValue(left[k].Id, out var now) && SliceRecord(now.E, left[k].Id, s, board, plates, all) is { } e)
                { outbox[left[k].Id] = e; shown.Add((left[k].Id, s)); }
                left.RemoveAt(k); rest.Remove(s);
            }
        foreach (var s in rest)
        {
            string id;
            do id = FormattableString.Invariant($"{Slice}#{tag + ++serial}"); while (all.ContainsKey(id));
            if (SliceRecord(null, id, s, board, plates, all) is not { } e) continue;
            outbox[id] = e; all[id] = new(e, null); shown.Add((id, s));
        }
        foreach (var (id, _) in left) if (all.ContainsKey(id)) outbox[id] = null; // eaten up here
        // the bread bag: one slice less per slice taken out (src/cooking.js dispense: opened, empty when none is left)
        if (bag >= 0 && was.Bag >= 0 && Math.Abs(bag - was.Bag) > 1e-6 && chosen.TryGetValue("z1", out var bagId)
            && all.TryGetValue(bagId, out var b) && (Text(b.E["place"], "at") != "hand" || Mine(b.Holder ?? "", own)))
        {
            var e = (JsonObject)b.E.DeepClone();
            if (Math.Abs(bag - BagFull) < 1e-6) e.Remove("amount"); else e["amount"] = Math.Round(bag, 6);
            if (bag <= 0) e["pkg"] = "empty";
            else if (bag < was.Bag && Text(e, "pkg") is null or "closed") e["pkg"] = "open";
            outbox[bagId] = e;
        }
        if (seen == sliceRev) views[sliceRev] = new(bag, shown); // (what the game shows now: its own report)
        return true;
    }

    /// <summary>Slice `id` as `s` says: its place, bites, toppings (the room's parts kept as far as they agree) and toast.</summary>
    static JsonObject? SliceRecord(JsonObject? was, string id, SliceState s, string? board, string?[] plates, Dictionary<string, Record> all)
    {
        var e = was?.DeepClone() as JsonObject ?? new JsonObject { ["id"] = id, ["type"] = Slice };
        JsonObject place;
        if (s.H == 1) place = new() { ["at"] = "hand" };
        else if (s.H == 2)
        {
            if (was?["place"] is JsonObject p && Text(p, "at") == "slot" && Text(p, "store") == "toaster") place = (JsonObject)p.DeepClone();
            else
            {
                var taken = all.Where(q => q.Key != id).Select(q => q.Value.E["place"] as JsonObject)
                    .Where(q => Text(q, "at") == "slot" && Text(q, "store") == "toaster").Select(q => Number(q, "slot")).ToHashSet();
                int k = Enumerable.Range(0, ToasterSlots).FirstOrDefault(i => !taken.Contains(i), -1);
                if (k < 0) return null;
                place = new() { ["at"] = "slot", ["store"] = "toaster", ["slot"] = k };
            }
        }
        else if (s.W == 2) place = World(s.X, s.Y, s.Z, s.Yaw); // (lying loose where the game laid it)
        else if ((s.W == 0 ? board : plates[s.P]) is { } parent) place = new() { ["at"] = "on", ["parent"] = parent, ["slot"] = s.S };
        else return null; // (the room has no such carrier: the game's own)
        e["place"] = place;
        if (s.N == SliceBites) e.Remove("amount"); else e["amount"] = (double)s.N / SliceBites;
        if (s.T == 1) e["toasted"] = true; else e.Remove("toasted");
        var parts = e["parts"] is JsonArray had ? had.Select(x => x?.DeepClone()).OfType<JsonObject>().ToList() : [];
        foreach (var (type, make) in Parts)
        {
            int want = type switch { "butter" => s.B, "cheeseSlice" => s.C, "cucumberSlice" => s.U, _ => s.E };
            while (parts.Count(x => Text(x, "type") == type) > want) parts.RemoveAt(parts.FindLastIndex(x => Text(x, "type") == type));
            while (parts.Count(x => Text(x, "type") == type) < want)
                if (type == "butter") parts.Insert(0, make()); else parts.Add(make()); // (butter under the toppings, cooking.js spread)
        }
        if (parts.Count > 0) e["parts"] = new JsonArray(parts.ToArray<JsonNode?>()); else e.Remove("parts");
        if (parts.Any(x => Text(x, "type") != "butter")) e["prep"] = "assembled";
        else if (parts.Count > 0) e["prep"] = "spread";
        else e.Remove("prep");
        return e;
    }

    // --- #3156: the cheese and cucumber slices -----------------------------------------------------------------------------
    // The web's `cheeseSlice` / `cucumberSlice` instances (src/cooking.js slice / cut lay them on the board's free result
    // spots or beside the block on the worktop; pushSlices moves them onto a plate; addTopping moves one into a slice of
    // bread's parts). BP_LundenSandwich has eight of them without ids (its Q* arrays). It tells them as kinds and places
    // (`shared tp <rev> k,w,s,p,x,y,z,yaw …`) and shows the room's as `tp-rev <rev>` and `tp k w s p x y z yaw` rows: k 1
    // cheese, 2 cucumber; w 0 on the board's spot s, 1 on the plate of row p (spot s), 2 lying loose at x y z (Unreal cm of
    // the surface under it) turned yaw degrees, 3 in our hand. As for the slices: a new rev rebuilds the game's, its report
    // names the rev it has, the same kind and place is unchanged, the same kind moved, one left over is new (an id of our
    // own range) and one missing went onto a slice of bread or was eaten (`x`; the bread's report adds the part).
    internal static readonly string?[] PieceTypes = [null, "cheeseSlice", "cucumberSlice"]; // (by kind)
    internal const int PieceCount = 8; // BP_LundenSandwich PIECES
    internal readonly record struct PieceState(int K, int W, int S, int P, int X = 0, int Y = 0, int Z = 0, int Yaw = 0)
    {
        internal string Row => FormattableString.Invariant($"tp\t{K}\t{W}\t{S}\t{P}\t{X}\t{Y}\t{Z}\t{Yaw}");
    }
    sealed record PieceView(List<(string Id, PieceState S)> Pieces)
    {
        internal string Sig => string.Join('|', Pieces.Select(v => v.S.Row).Order(StringComparer.Ordinal));
    }
    readonly Dictionary<long, PieceView> pieceViews = new();
    long pieceRev;

    PieceView PieceRoomView(string own)
    {
        var all = Effective(own);
        string? board = BoardId(all);
        var plates = PlateIds(all);
        bool Seen(string? carrier) => carrier != null && all.TryGetValue(carrier, out var c)
            && (Text(c.E["place"], "at") != "hand" || Mine(c.Holder ?? "", own));
        var list = new List<(string, PieceState)>();
        bool hand = false;
        foreach (var (id, r) in all.Where(p => Array.IndexOf(PieceTypes, Text(p.Value.E, "type")) > 0).OrderBy(p => p.Key, StringComparer.Ordinal))
        {
            if (list.Count >= PieceCount) break;
            int kind = Array.IndexOf(PieceTypes, Text(r.E, "type"));
            var place = r.E["place"] as JsonObject;
            string at = Text(place, "at") ?? "";
            int w, spot = 0, p = 0, x = 0, y = 0, z = 0, yaw = 0;
            if (at == "hand") { if (hand || !Mine(r.Holder ?? "", own)) continue; hand = true; w = 3; }
            else if (at == "on" && Number(place, "slot") is double k && k >= 0 && k == Math.Floor(k))
            {
                string? parent = Text(place, "parent");
                int plate = Array.IndexOf(plates, parent);
                if (parent != null && parent == board && k < BoardSpots && Seen(board)) { w = 0; spot = (int)k; }
                else if (plate >= 0 && k < PlateSpots && Seen(parent)) { w = 1; spot = (int)k; p = plate; }
                else continue;
            }
            else if (at == "world" && Loose(place, out x, out y, out z, out yaw)) w = 2;
            else continue; // (in a pocket, on something else: not where the game can show it)
            list.Add((id, new(kind, w, spot, p, x, y, z, yaw)));
        }
        return new(list);
    }

    IEnumerable<string> PieceRows(string own)
    {
        if (!live) yield break;
        var view = PieceRoomView(own);
        if (!pieceViews.TryGetValue(pieceRev, out var had) || had.Sig != view.Sig)
        {
            pieceViews[++pieceRev] = view;
            foreach (long old in pieceViews.Keys.Where(r => r < pieceRev - 16).ToArray()) pieceViews.Remove(old);
        }
        yield return FormattableString.Invariant($"tp-rev\t{pieceRev}");
        foreach (var (_, s) in pieceViews[pieceRev].Pieces) yield return s.Row;
    }

    static bool ParsePiece(string text, out PieceState s)
    {
        s = default;
        var v = text.Split(',');
        if (v.Length != 8) return false;
        var n = new int[8];
        for (int k = 0; k < 4; k++)
            if (!int.TryParse(v[k], NumberStyles.None, CultureInfo.InvariantCulture, out n[k]) || n[k] > 9) return false;
        for (int k = 4; k < 8; k++)
            if (!int.TryParse(v[k], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out n[k]) || Math.Abs(n[k]) > 200000) return false;
        s = new(n[0], n[1], n[2], n[3], n[4], n[5], n[6], (int)Math.Round(Math.IEEERemainder(n[7], 360)));
        bool place = s.W switch
        {
            0 => s.S < BoardSpots,
            1 => s.S < PlateSpots && s.P < Plates,
            2 => s.X / 100.0 >= Bounds[0].Min && s.X / 100.0 <= Bounds[0].Max && s.Z / 100.0 >= Bounds[1].Min
                && s.Z / 100.0 <= Bounds[1].Max && s.Y / 100.0 >= Bounds[2].Min && s.Y / 100.0 <= Bounds[2].Max,
            3 => true,
            _ => false,
        };
        if (s.W != 2) s = s with { X = 0, Y = 0, Z = 0, Yaw = 0 };
        if (s.W is 2 or 3) s = s with { S = 0, P = 0 };
        else if (s.W == 0) s = s with { P = 0 };
        return place && s.K is 1 or 2;
    }

    /// <summary>The game's `shared tp <rev> <piece>…`: what differs from what it was shown becomes records (Next).</summary>
    internal bool OfferPieces(string[] f, string own)
    {
        me = own;
        if (!live || f.Length < 3 || f.Length > 3 + PieceCount) return false;
        if (!long.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out long seen)) return false;
        var game = new List<PieceState>();
        foreach (string text in f.Skip(3)) { if (!ParsePiece(text, out var s)) return false; game.Add(s); }
        if (game.Count(s => s.W == 3) > 1 || game.Where(s => s.W is 0 or 1).GroupBy(s => (s.W, s.S, s.P)).Any(g => g.Count() > 1)) return false;
        if (!pieceViews.TryGetValue(seen, out var was) && !pieceViews.TryGetValue(pieceRev, out was)) return false;
        var all = Effective(own);
        string? board = BoardId(all);
        var plates = PlateIds(all);
        var left = was.Pieces.ToList();
        var shown = new List<(string, PieceState)>();
        var rest = new List<PieceState>();
        foreach (var s in game)
        {
            int k = left.FindIndex(v => v.S == s);
            if (k >= 0) { shown.Add((left[k].Id, s)); left.RemoveAt(k); } else rest.Add(s);
        }
        foreach (var s in rest.ToArray()) // (the same kind somewhere else: moved)
        {
            int k = left.FindIndex(v => v.S.K == s.K);
            if (k < 0) continue;
            if (all.TryGetValue(left[k].Id, out var now) && PieceRecord(now.E, left[k].Id, s, board, plates) is { } e)
            { outbox[left[k].Id] = e; shown.Add((left[k].Id, s)); }
            left.RemoveAt(k); rest.Remove(s);
        }
        foreach (var s in rest)
        {
            string id;
            do id = FormattableString.Invariant($"{PieceTypes[s.K]}#{tag + ++serial}"); while (all.ContainsKey(id));
            if (PieceRecord(null, id, s, board, plates) is not { } e) continue;
            outbox[id] = e; all[id] = new(e, null); shown.Add((id, s));
        }
        foreach (var (id, _) in left) if (all.ContainsKey(id)) outbox[id] = null; // onto a slice of bread (or eaten) here
        if (seen == pieceRev) pieceViews[pieceRev] = new(shown);
        return true;
    }

    /// <summary>Piece `id` as `s` says: its place (a new one is a whole slice: ITEMS' default amount, left out).</summary>
    static JsonObject? PieceRecord(JsonObject? was, string id, PieceState s, string? board, string?[] plates)
    {
        var e = was?.DeepClone() as JsonObject ?? new JsonObject { ["id"] = id, ["type"] = PieceTypes[s.K] };
        JsonObject place;
        if (s.W == 3) place = new() { ["at"] = "hand" };
        else if (s.W == 2) place = World(s.X, s.Y, s.Z, s.Yaw);
        else if ((s.W == 0 ? board : plates[s.P]) is { } parent) place = new() { ["at"] = "on", ["parent"] = parent, ["slot"] = s.S };
        else return null; // (the room has no such carrier: the game's own)
        e["place"] = place;
        return e;
    }

    // --- #2341: the grill sausages, the sausage pack's and the bun bag's counts ------------------------------------------
    // The game's BP_LundenSausages has SAUSAGE.pack sausages without ids. It tells the ones out of the pack as places, cooking
    // and bites (`shared sg <rev> <pack> <open> <buns> <open> w,c,n,g,s,p,x,y,z,yaw …`) and shows the room's from `sg-rev <rev>
    // <pack> <open> <buns> <open>` and `sg w c n g s p x y z yaw` rows, rebuilt whenever the rev is new (as the slices). w: 1 in
    // our hand, 2 on a kettle's grate (g 1 the courtyard's grillGrate, 2 the patio's kettleGrate; spot s), 3 in the frying pan,
    // 4 on the plate of row p, 5 on the oven tray (ovenRack spot s), 6 in the air fryer's basket (fryerBasket spot s), 7 lying
    // loose at x y z (Unreal cm) turned yaw degrees; c its cooking (machine.cook) in tenths of a second; n the bites taken of
    // ITEMS.sausage.bites. The pack and the bag are counts with an `open` flag (-1: the room has none, the game keeps its own).
    // A sausage in a bun is the bun's part on the web (cooking.js addTopping): it leaves the room as `x`, as one eaten up, and
    // the bun's entry says it has one.
    // The hot-dog buns (ITEMS.hotdogBun instances) ride the same rev: `bn w c n p x y z yaw` rows and `b,w,c,n,p,x,y,z,yaw`
    // entries after the sausages in the report. w: 1 in our hand, 4 on the plate of row p, 7 lying loose at x y z turned yaw,
    // 8 on the cutting board's spot p (`z0`'s instance, ITEMS.board's carrier spots);
    // c the grilled sausage in it (its cooking in tenths of a second, 0 none: the bun's `parts`, whose own flat machine.cook
    // the launcher sends and reads; a part without one, an older record, is grilled for SAUSAGE.seconds), n the bites taken
    // of ITEMS.hotdogBun.bites.
    internal readonly record struct SausageState(int W, int C, int N, int G, int S, int P, int X, int Y, int Z, int Yaw)
    {
        internal bool SamePlace(SausageState o) => W == o.W && G == o.G && S == o.S && P == o.P && X == o.X && Y == o.Y && Z == o.Z && Yaw == o.Yaw;
        internal bool SameLook(SausageState o) => C == o.C && N == o.N;
        internal string Row => FormattableString.Invariant($"sg\t{W}\t{C}\t{N}\t{G}\t{S}\t{P}\t{X}\t{Y}\t{Z}\t{Yaw}");
    }
    internal readonly record struct BunState(int W, int C, int N, int P, int X, int Y, int Z, int Yaw)
    {
        internal bool SamePlace(BunState o) => W == o.W && P == o.P && X == o.X && Y == o.Y && Z == o.Z && Yaw == o.Yaw;
        internal bool SameLook(BunState o) => C == o.C && N == o.N;
        internal string Row => FormattableString.Invariant($"bn\t{W}\t{C}\t{N}\t{P}\t{X}\t{Y}\t{Z}\t{Yaw}");
    }
    sealed record SausageView(double Pack, int PackOpen, double Buns, int BunsOpen, List<(string Id, SausageState S)> Sausages,
        List<(string Id, BunState B)> Loaves)
    {
        internal string Sig => FormattableString.Invariant($"{Pack:0.###}|{PackOpen}|{Buns:0.###}|{BunsOpen}|")
            + string.Join('|', Sausages.Select(v => v.S.Row).Order(StringComparer.Ordinal))
            + "#" + string.Join('|', Loaves.Select(v => v.B.Row).Order(StringComparer.Ordinal));
    }
    const string Sausage = "sausage", Bun = "hotdogBun";
    internal const int BunBites = 4; // ITEMS.hotdogBun.bites
    internal const int SausageCount = 6; // SAUSAGE.pack: the game's sausages
    internal const int SausageBites = 3; // ITEMS.sausage.bites
    internal const double PackFull = 6, BunsFull = 4; // SAUSAGE.pack / SAUSAGE.buns (a record leaves out the default amount)
    internal const double SausageSeconds = 12, SausageTop = 36 + 12; // SAUSAGE.seconds, burnAt + seconds (sausages.js update's cap)
    internal const int GrateSpots = 4, VesselSpots = 2; // SAUSAGE.slots; cookstores.js ovenRack / fryerBasket spots
    static readonly string[] Grates = ["grillGrate", "kettleGrate"]; // src/main.js new Sausages: the courtyard's, the patio's
    readonly Dictionary<long, SausageView> sausageViews = new();
    long sausageRev;

    static (double Amount, int Open) Package(Dictionary<string, Record> all, string? id, double full) =>
        id != null && all.TryGetValue(id, out var r) ? (Number(r.E, "amount") ?? full, Text(r.E, "pkg") is null or "closed" ? 0 : 1) : (-1, 0);

    string? Chosen(string wire, Dictionary<string, Record> all) => Pick(wire) != null && chosen.TryGetValue(wire, out var id) && all.ContainsKey(id) ? id : null;

    /// <summary>A web `world` place as Unreal cm (x, y = web z, z = web y) and degrees (a web yaw turns the other way).</summary>
    static bool Loose(JsonObject? place, out int x, out int y, out int z, out int yaw)
    {
        x = y = z = yaw = 0;
        if (place?["pos"] is not JsonArray pos || pos.Count != 3 || Number(place, "yaw") is not double turn) return false;
        var v = pos.Select(n => n is JsonValue j && j.TryGetValue(out double d) && double.IsFinite(d) ? d : double.NaN).ToArray();
        if (v.Any(double.IsNaN)) return false;
        x = (int)Math.Round(v[0] * 100); y = (int)Math.Round(v[2] * 100); z = (int)Math.Round(v[1] * 100);
        yaw = (int)Math.Round(-Math.IEEERemainder(turn, 2 * Math.PI) * 180 / Math.PI);
        return true;
    }

    SausageView SausageRoomView(string own)
    {
        var all = Effective(own);
        var plates = PlateIds(all);
        string? board = BoardId(all);
        bool Seen(string? carrier) => carrier != null && all.TryGetValue(carrier, out var c)
            && (Text(c.E["place"], "at") != "hand" || Mine(c.Holder ?? "", own));
        var list = new List<(string, SausageState)>();
        foreach (var (id, r) in all.Where(p => Text(p.Value.E, "type") == Sausage).OrderBy(p => p.Key, StringComparer.Ordinal))
        {
            if (list.Count >= SausageCount) break;
            var place = r.E["place"] as JsonObject;
            string at = Text(place, "at") ?? "", store = Text(place, "store") ?? "";
            double slot = Number(place, "slot") ?? -1;
            bool whole = slot >= 0 && slot == Math.Floor(slot);
            int w = 0, g = 0, s = 0, p = 0, x = 0, y = 0, z = 0, yaw = 0;
            if (at == "hand") { if (!Mine(r.Holder ?? "", own) || list.Any(v => v.Item2.W == 1)) continue; w = 1; }
            else if (at == "slot" && Array.IndexOf(Grates, store) is int k and >= 0 && whole && slot < GrateSpots) { w = 2; g = k + 1; s = (int)slot; }
            else if (at == "slot" && store == "fryingPan") w = 3;
            else if (at == "on" && Array.IndexOf(plates, Text(place, "parent")) is int plate and >= 0 && Seen(Text(place, "parent"))) { w = 4; p = plate; }
            else if (at == "slot" && store is "ovenRack" or "fryerBasket" && whole && slot < VesselSpots) { w = store == "ovenRack" ? 5 : 6; s = (int)slot; }
            else if (at == "world" && Loose(place, out x, out y, out z, out yaw)) w = 7;
            else continue; // (in another player's hand, on something else: not where the game can show a sausage)
            if (list.Any(v => v.Item2.W == w && w is 2 or 3 or 5 or 6 && v.Item2.G == g && v.Item2.S == s)) continue;
            double amount = Number(r.E, "amount") ?? 1;
            if (amount <= 1e-6) continue;
            int n = Math.Clamp((int)Math.Round((1 - amount) * SausageBites), 0, SausageBites - 1);
            int c = (int)Math.Clamp(Math.Round((Number(r.E["machine"], "cook") ?? 0) * 10), 0, SausageTop * 10);
            list.Add((id, new(w, c, n, g, s, p, x, y, z, yaw)));
        }
        var loaves = new List<(string, BunState)>();
        foreach (var (id, r) in all.Where(p => Text(p.Value.E, "type") == Bun).OrderBy(p => p.Key, StringComparer.Ordinal))
        {
            if (loaves.Count >= (int)BunsFull) break;
            var place = r.E["place"] as JsonObject;
            string at = Text(place, "at") ?? "";
            int w, p = 0, x = 0, y = 0, z = 0, yaw = 0;
            if (at == "hand") { if (!Mine(r.Holder ?? "", own) || loaves.Any(v => v.Item2.W == 1)) continue; w = 1; }
            else if (at == "on" && Array.IndexOf(plates, Text(place, "parent")) is int plate and >= 0 && Seen(Text(place, "parent")))
            { if (loaves.Any(v => v.Item2.W == 4 && v.Item2.P == plate)) continue; w = 4; p = plate; } // (the game lays one in a plate's middle)
            else if (at == "on" && board != null && Text(place, "parent") == board && Seen(board) && Number(place, "slot") is double k
                && k >= 0 && k < BoardSpots && k == Math.Floor(k))
            { if (loaves.Any(v => v.Item2.W == 8 && v.Item2.P == (int)k)) continue; w = 8; p = (int)k; } // (#2341: on its board spot)
            else if (at == "world" && Loose(place, out x, out y, out z, out yaw)) w = 7;
            else continue; // (on something else, in another player's hand: not where the game can show a bun)
            double amount = Number(r.E, "amount") ?? 1;
            if (amount <= 1e-6) continue;
            int n = Math.Clamp((int)Math.Round((1 - amount) * BunBites), 0, BunBites - 1);
            var inside = r.E["parts"] is JsonArray parts ? parts.FirstOrDefault(q => Text(q, "type") == Sausage) : null;
            int c = inside == null ? 0 : (int)Math.Clamp(Math.Round((Number(inside["machine"], "cook") ?? SausageSeconds) * 10), 1, SausageTop * 10);
            loaves.Add((id, new(w, c, n, p, x, y, z, yaw)));
        }
        var (pack, packOpen) = Package(all, Chosen("z3", all), PackFull);
        var (buns, bunsOpen) = Package(all, Chosen("z2", all), BunsFull);
        return new(pack, packOpen, buns, bunsOpen, list, loaves);
    }

    IEnumerable<string> SausageRows(string own)
    {
        if (!live) yield break;
        var view = SausageRoomView(own);
        if (!sausageViews.TryGetValue(sausageRev, out var had) || had.Sig != view.Sig)
        {
            sausageViews[++sausageRev] = view;
            foreach (long old in sausageViews.Keys.Where(r => r < sausageRev - 16).ToArray()) sausageViews.Remove(old);
        }
        var v = sausageViews[sausageRev];
        yield return FormattableString.Invariant($"sg-rev\t{sausageRev}\t{v.Pack:0.###}\t{v.PackOpen}\t{v.Buns:0.###}\t{v.BunsOpen}");
        foreach (var (_, s) in v.Sausages) yield return s.Row;
        foreach (var (_, b) in v.Loaves) yield return b.Row;
    }

    static bool ParseBun(string text, out BunState b)
    {
        b = default;
        var v = text.Split(',');
        if (v.Length != 8) return false;
        var n = new int[8];
        for (int k = 0; k < 8; k++)
            if (!int.TryParse(v[k], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out n[k]) || Math.Abs(n[k]) > 200000) return false;
        b = new(n[0], n[1], n[2], n[3], n[4], n[5], n[6], n[7]);
        bool place = b.W switch
        {
            1 => true,
            4 => b.P is >= 0 and < Plates,
            8 => b.P is >= 0 and < BoardSpots,
            7 => b.X / 100.0 >= Bounds[0].Min && b.X / 100.0 <= Bounds[0].Max && b.Z / 100.0 >= Bounds[1].Min && b.Z / 100.0 <= Bounds[1].Max
                && b.Y / 100.0 >= Bounds[2].Min && b.Y / 100.0 <= Bounds[2].Max,
            _ => false,
        };
        b = b with
        {
            P = b.W is 4 or 8 ? b.P : 0, X = b.W == 7 ? b.X : 0, Y = b.W == 7 ? b.Y : 0, Z = b.W == 7 ? b.Z : 0,
            Yaw = b.W == 7 ? (int)Math.Round(Math.IEEERemainder(b.Yaw, 360)) : 0,
        };
        return place && b.C >= 0 && b.C <= SausageTop * 10 && b.N is >= 0 and < BunBites;
    }

    static bool ParseSausage(string text, out SausageState s)
    {
        s = default;
        var v = text.Split(',');
        if (v.Length != 10) return false;
        var n = new int[10];
        for (int k = 0; k < 10; k++)
            if (!int.TryParse(v[k], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out n[k]) || Math.Abs(n[k]) > 200000) return false;
        s = new(n[0], n[1], n[2], n[3], n[4], n[5], n[6], n[7], n[8], n[9]);
        bool place = s.W switch
        {
            1 or 3 => true,
            2 => s.G is 1 or 2 && s.S is >= 0 and < GrateSpots,
            4 => s.P is >= 0 and < Plates,
            5 or 6 => s.S is >= 0 and < VesselSpots,
            7 => s.X / 100.0 >= Bounds[0].Min && s.X / 100.0 <= Bounds[0].Max && s.Z / 100.0 >= Bounds[1].Min && s.Z / 100.0 <= Bounds[1].Max
                && s.Y / 100.0 >= Bounds[2].Min && s.Y / 100.0 <= Bounds[2].Max,
            _ => false,
        };
        s = s with
        {
            G = s.W == 2 ? s.G : 0, S = s.W is 2 or 5 or 6 ? s.S : 0, P = s.W == 4 ? s.P : 0,
            X = s.W == 7 ? s.X : 0, Y = s.W == 7 ? s.Y : 0, Z = s.W == 7 ? s.Z : 0, Yaw = s.W == 7 ? (int)Math.Round(Math.IEEERemainder(s.Yaw, 360)) : 0,
        };
        return place && s.C >= 0 && s.C <= SausageTop * 10 && s.N is >= 0 and < SausageBites;
    }

    /// <summary>The game's `shared sg <rev> <pack> <open> <buns> <open> <sausage>…`: what differs from what it was shown
    /// becomes records (Next), as OfferSlices.</summary>
    internal bool OfferSausages(string[] f, string own)
    {
        me = own;
        if (!live || f.Length < 7 || f.Length > 7 + SausageCount + (int)BunsFull) return false;
        if (!long.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out long seen)) return false;
        var counts = new double[4];
        for (int k = 0; k < 4; k++)
            if (!double.TryParse(f[3 + k], NumberStyles.Float, CultureInfo.InvariantCulture, out counts[k]) || !double.IsFinite(counts[k]) || counts[k] < -1 || counts[k] > 100) return false;
        if (counts[1] is not (0 or 1) || counts[3] is not (0 or 1)) return false;
        var game = new List<SausageState>();
        var loaves = new List<BunState>();
        foreach (string text in f.Skip(7))
            if (text.StartsWith("b,", StringComparison.Ordinal)) { if (!ParseBun(text[2..], out var b)) return false; loaves.Add(b); }
            else if (loaves.Count > 0 || !ParseSausage(text, out var s)) return false; // (the buns come last)
            else game.Add(s);
        if (game.Count(s => s.W == 1) > 1 || game.Count(s => s.W == 3) > 1 || loaves.Count > (int)BunsFull || loaves.Count(b => b.W == 1) > 1
            || game.Where(s => s.W is 2 or 5 or 6).GroupBy(s => (s.W, s.G, s.S)).Any(g => g.Count() > 1)
            || loaves.Where(b => b.W == 8).GroupBy(b => b.P).Any(g => g.Count() > 1)) return false;
        if (!sausageViews.TryGetValue(seen, out var was) && !sausageViews.TryGetValue(sausageRev, out was)) return false;
        var all = Effective(own);
        var plates = PlateIds(all);
        string? board = BoardId(all);
        var left = was.Sausages.ToList(); // (one gone meanwhile by somebody else's doing stays gone: never made again)
        var shown = new List<(string, SausageState)>();
        var rest = new List<SausageState>();
        foreach (var s in game)
        {
            int k = left.FindIndex(v => v.S == s);
            if (k >= 0) { shown.Add((left[k].Id, s)); left.RemoveAt(k); } else rest.Add(s);
        }
        // as many raw, whole ones as the pack gave out are new (the one in the hand first), not one of ours moved
        int given = counts[0] >= 0 && was.Pack >= 0 ? (int)Math.Max(0, Math.Round(was.Pack - counts[0])) : 0;
        var dispensed = rest.Where(s => s.C == 0 && s.N == 0).OrderBy(s => s.W == 1 ? 0 : 1).Take(given).ToList();
        foreach (var s in dispensed) rest.Remove(s);
        foreach (Func<SausageState, SausageState, bool> alike in new Func<SausageState, SausageState, bool>[] { (a, b) => a.SamePlace(b), (a, b) => a.SameLook(b), (_, _) => true })
            foreach (var s in rest.ToArray())
            {
                int k = left.FindIndex(v => alike(v.S, s));
                if (k < 0) continue;
                if (all.TryGetValue(left[k].Id, out var now) && SausageRecord(now.E, left[k].Id, s, plates) is { } e)
                { outbox[left[k].Id] = e; shown.Add((left[k].Id, s)); }
                left.RemoveAt(k); rest.Remove(s);
            }
        foreach (var s in dispensed.Concat(rest)) // (out of the pack: a new one, as cooking.js dispense)
        {
            string id;
            do id = FormattableString.Invariant($"{Sausage}#{tag + ++serial}"); while (all.ContainsKey(id));
            if (SausageRecord(null, id, s, plates) is not { } e) continue;
            outbox[id] = e; all[id] = new(e, null); shown.Add((id, s));
        }
        foreach (var (id, _) in left) if (all.ContainsKey(id)) outbox[id] = null; // eaten up here, or into a bun
        // the buns as the sausages: as many plain, whole ones as the bag gave out are new; one missing was eaten up
        var bunsLeft = was.Loaves.ToList();
        var bunsShown = new List<(string, BunState)>();
        var bunsRest = new List<BunState>();
        foreach (var b in loaves)
        {
            int k = bunsLeft.FindIndex(v => v.B == b);
            if (k >= 0) { bunsShown.Add((bunsLeft[k].Id, b)); bunsLeft.RemoveAt(k); } else bunsRest.Add(b);
        }
        int bagGave = counts[2] >= 0 && was.Buns >= 0 ? (int)Math.Max(0, Math.Round(was.Buns - counts[2])) : 0;
        var bagged = bunsRest.Where(b => b.C == 0 && b.N == 0).OrderBy(b => b.W == 1 ? 0 : 1).Take(bagGave).ToList();
        foreach (var b in bagged) bunsRest.Remove(b);
        foreach (Func<BunState, BunState, bool> alike in new Func<BunState, BunState, bool>[] { (a, b) => a.SamePlace(b), (a, b) => a.SameLook(b), (_, _) => true })
            foreach (var b in bunsRest.ToArray())
            {
                int k = bunsLeft.FindIndex(v => alike(v.B, b));
                if (k < 0) continue;
                if (all.TryGetValue(bunsLeft[k].Id, out var now) && BunRecord(now.E, bunsLeft[k].Id, b, plates, board) is { } e)
                { outbox[bunsLeft[k].Id] = e; bunsShown.Add((bunsLeft[k].Id, b)); }
                bunsLeft.RemoveAt(k); bunsRest.Remove(b);
            }
        foreach (var b in bagged.Concat(bunsRest)) // (out of the bag: a new one, as cooking.js dispense)
        {
            string id;
            do id = FormattableString.Invariant($"{Bun}#{tag + ++serial}"); while (all.ContainsKey(id));
            if (BunRecord(null, id, b, plates, board) is not { } e) continue;
            outbox[id] = e; all[id] = new(e, null); bunsShown.Add((id, b));
        }
        foreach (var (id, _) in bunsLeft) if (all.ContainsKey(id)) outbox[id] = null; // eaten up here
        // the pack and the bag: their counts and opened (src/cooking.js dispense: empty when none is left; src/life.js open, and
        // close: the game closes an opened one again, the record then leaves pkg out as ITEMS' default 'closed')
        foreach (var (wire, count, open, wasCount, wasOpen, full) in new[] {
            ("z3", counts[0], counts[1], was.Pack, was.PackOpen, PackFull), ("z2", counts[2], counts[3], was.Buns, was.BunsOpen, BunsFull) })
        {
            if (count < 0 || wasCount < 0 || Math.Abs(count - wasCount) < 1e-6 && (int)open == wasOpen) continue;
            if (Chosen(wire, all) is not { } id || !all.TryGetValue(id, out var b) || Text(b.E["place"], "at") == "hand" && !Mine(b.Holder ?? "", own)) continue;
            var e = outbox.TryGetValue(id, out var queued) && queued != null ? queued : (JsonObject)b.E.DeepClone();
            if (Math.Abs(count - full) < 1e-6) e.Remove("amount"); else e["amount"] = Math.Round(count, 6);
            if (count <= 0) e["pkg"] = "empty";
            else if ((open == 1 || count < wasCount) && Text(e, "pkg") is null or "closed") e["pkg"] = "open";
            else if (open == 0 && wasOpen == 1 && Text(e, "pkg") == "open") e.Remove("pkg");
            outbox[id] = e;
        }
        if (seen == sausageRev) sausageViews[sausageRev] = new(counts[0], (int)counts[1], counts[2], (int)counts[3], shown, bunsShown);
        return true;
    }

    /// <summary>Sausage `id` as `s` says: its place, bites and cooking (the room's other machine fields kept).</summary>
    static JsonObject? SausageRecord(JsonObject? was, string id, SausageState s, string?[] plates)
    {
        var e = was?.DeepClone() as JsonObject ?? new JsonObject { ["id"] = id, ["type"] = Sausage };
        JsonObject place;
        switch (s.W)
        {
            case 1: place = new() { ["at"] = "hand" }; break;
            case 2: place = new() { ["at"] = "slot", ["store"] = Grates[s.G - 1], ["slot"] = s.S }; break;
            case 3: place = new() { ["at"] = "slot", ["store"] = "fryingPan", ["slot"] = 0 }; break;
            case 4:
                if (plates[s.P] is not { } parent) return null; // (the room has no such plate: the game's own)
                double slot = Text(was?["place"], "at") == "on" && Text(was?["place"], "parent") == parent ? Number(was?["place"], "slot") ?? 0 : 0;
                place = new() { ["at"] = "on", ["parent"] = parent, ["slot"] = slot }; // (src/life.js putOn: the middle, anchors[0])
                break;
            case 5 or 6: place = new() { ["at"] = "slot", ["store"] = s.W == 5 ? "ovenRack" : "fryerBasket", ["slot"] = s.S }; break;
            default: place = World(s.X, s.Y, s.Z, s.Yaw); break;
        }
        e["place"] = place;
        if (s.N == 0) e.Remove("amount"); else e["amount"] = Math.Round(1 - (double)s.N / SausageBites, 6);
        var machine = e["machine"] as JsonObject ?? new JsonObject(); // (the room's own fields, such as the microwave's heat, kept)
        if (s.C > 0 || machine.ContainsKey("cook"))
        {
            double cook = s.C / 10.0;
            if (Number(machine, "cook") is not double had || Math.Abs(had - cook) >= 0.05) machine["cook"] = cook;
            machine["cooked"] = (Number(machine, "cook") ?? 0) >= SausageSeconds;
        }
        if (machine.Count == 0) e.Remove("machine");
        else if (machine.Parent == null) e["machine"] = machine;
        return e;
    }

    static JsonObject World(int x, int y, int z, int yaw) =>
        new() { ["at"] = "world", ["pos"] = new JsonArray(x / 100.0, z / 100.0, y / 100.0), ["yaw"] = Math.Round(-yaw * Math.PI / 180, 3) + 0.0 };

    /// <summary>Bun `id` as `b` says: its place, bites and the sausage in it (a sausage part the room has is kept as it is; one
    /// the game put in is a whole sausage with its own flat `machine` {cook, cooked} from the game's cooking, as cooking.js
    /// addTopping gives it; the room takes a part's flat machine since #3325, src/lifesync.js cleanPart).</summary>
    static JsonObject? BunRecord(JsonObject? was, string id, BunState b, string?[] plates, string? board)
    {
        var e = was?.DeepClone() as JsonObject ?? new JsonObject { ["id"] = id, ["type"] = Bun };
        JsonObject place;
        switch (b.W)
        {
            case 1: place = new() { ["at"] = "hand" }; break;
            case 4:
                if (plates[b.P] is not { } parent) return null; // (the room has no such plate: the game's own)
                double slot = Text(was?["place"], "at") == "on" && Text(was?["place"], "parent") == parent ? Number(was?["place"], "slot") ?? 0 : 0;
                place = new() { ["at"] = "on", ["parent"] = parent, ["slot"] = slot };
                break;
            case 8:
                if (board == null) return null; // (the room has no board: the game's own)
                place = new() { ["at"] = "on", ["parent"] = board, ["slot"] = b.P };
                break;
            default: place = World(b.X, b.Y, b.Z, b.Yaw); break;
        }
        e["place"] = place;
        if (b.N == 0) e.Remove("amount"); else e["amount"] = Math.Round(1 - (double)b.N / BunBites, 6);
        var parts = e["parts"] is JsonArray had ? had.Select(x => x?.DeepClone()).OfType<JsonObject>().ToList() : [];
        if (b.C == 0) parts.RemoveAll(x => Text(x, "type") == Sausage);
        else if (!parts.Any(x => Text(x, "type") == Sausage))
            parts.Add(new JsonObject { ["type"] = Sausage, ["amount"] = 1,
                ["machine"] = new JsonObject { ["cook"] = b.C / 10.0, ["cooked"] = b.C / 10.0 >= SausageSeconds } });
        if (parts.Count > 0) { e["parts"] = new JsonArray(parts.ToArray<JsonNode?>()); e["prep"] = "assembled"; }
        else { e.Remove("parts"); e.Remove("prep"); }
        return e;
    }

    // --- #2341: the frozen meals (Billys pan pizzas, Gorby's pirogs, ice cream cones) and their boxes' counts ---------------
    // The game's BP_LundenFrozenMeals has FROZEN_MEALS.billys.count pizzas, FROZEN_MEALS.gorbys.count pirogs and
    // ICECREAM_CONES.count cones without ids. It tells the ones out of their boxes as places and looks (`shared fm <rev>
    // <billys> <gorbys> <cones> k,w,o,h,n,p,x,y,z,yaw …`) and shows the room's from `fm-rev <rev> <billys> <gorbys> <cones>`
    // and `fm k w o h n p x y z yaw` rows, rebuilt whenever the rev is new (as the sausages). k: 0 a pizza (ITEMS.billys), 1 a
    // pirog (ITEMS.pirog), 2 / 3 / 4 a vanilla / strawberry / chocolate cone (the game's cones take the flavours in turn,
    // export-frozen-meals.js CONE_TYPES, two of each); w: 1 in our hand, 4 on the plate of row p, 7 lying loose at x y z
    // (Unreal cm) turned yaw degrees; o 1 unwrapped (pkg open, src/life.js open `unwrap`: the cone's paper); h its heat
    // (machine.heat, src/microwave.js heatOne) in steps of FrozenHeatStep, always 0 for a cone (eaten cold, no heat on the
    // web); n the bites taken. The boxes are counts (-1: the room has none, the game keeps its own); the game opens a box by
    // taking from it (Unreal: a box outside the freezer is open), so a count that drops opens the room's box. The ice cream
    // box gives any flavour (the web asks which): a count that drops makes that many new wrapped cones of the flavours the
    // game took out.
    internal readonly record struct FrozenState(int K, int W, int O, int H, int N, int P, int X, int Y, int Z, int Yaw)
    {
        internal bool SamePlace(FrozenState o) => K == o.K && W == o.W && P == o.P && X == o.X && Y == o.Y && Z == o.Z && Yaw == o.Yaw;
        internal bool SameLook(FrozenState o) => K == o.K && O == o.O && H == o.H && N == o.N;
        internal string Row => FormattableString.Invariant($"fm\t{K}\t{W}\t{O}\t{H}\t{N}\t{P}\t{X}\t{Y}\t{Z}\t{Yaw}");
    }
    sealed record FrozenView(double[] Boxes, List<(string Id, FrozenState S)> Pieces)
    {
        internal string Sig => string.Join('|', Boxes.Select(b => b.ToString("0.###", CultureInfo.InvariantCulture)))
            + "#" + string.Join('|', Pieces.Select(v => v.S.Row).Order(StringComparer.Ordinal));
    }
    // the boxes: ITEMS type, its home (LIFE_FOOD.stock: the freezer's drawers), FROZEN_MEALS.<kind>.count / ICECREAM_CONES.count
    internal static readonly (string Box, string Home, int Count)[] FrozenBoxes =
    [
        ("billysBox", "freezerDrawer4:0", 3),
        ("gorbysBox", "freezerDrawer4:1", 4),
        ("iceCreamBox", "freezerDrawer3:0", 6),
    ];
    // the wire's k: ITEMS type, its box (a FrozenBoxes row), the game's pieces of it, ITEMS bites, heated in the microwave
    internal static readonly (string Type, int Box, int Count, int Bites, bool Heats)[] Frozen =
    [
        ("billys", 0, 3, 4, true),
        ("pirog", 1, 4, 3, true),
        ("iceCreamConeVanilla", 2, 2, 4, false),
        ("iceCreamConeStrawberry", 2, 2, 4, false),
        ("iceCreamConeChocolate", 2, 2, 4, false),
    ];
    internal const int FrozenHeatStep = 5; // heat units per step on the wire (MICROWAVE.heat warm 25, hot 75, burn 110 are steps)
    internal const double FrozenWarm = 25, FrozenHot = 75, FrozenBurn = 110, FrozenTop = 110 + 30; // MICROWAVE.heat; heatOne's cap
    readonly Dictionary<long, FrozenView> frozenViews = new();
    long frozenRev;

    static int FrozenKind(string? type) => Array.FindIndex(Frozen, f => f.Type == type);
    static int HeatSteps(double heat) => (int)(Math.Floor(Math.Clamp(heat, 0, FrozenTop) / FrozenHeatStep) * FrozenHeatStep);

    FrozenView FrozenRoomView(string own)
    {
        var all = Effective(own);
        var plates = PlateIds(all);
        bool Seen(string? carrier) => carrier != null && all.TryGetValue(carrier, out var c)
            && (Text(c.E["place"], "at") != "hand" || Mine(c.Holder ?? "", own));
        var list = new List<(string, FrozenState)>();
        foreach (var (id, r) in all.Where(p => FrozenKind(Text(p.Value.E, "type")) >= 0).OrderBy(p => p.Key, StringComparer.Ordinal))
        {
            int k = FrozenKind(Text(r.E, "type"));
            if (list.Count(v => v.Item2.K == k) >= Frozen[k].Count) continue;
            var place = r.E["place"] as JsonObject;
            string at = Text(place, "at") ?? "";
            int w, p = 0, x = 0, y = 0, z = 0, yaw = 0;
            if (at == "hand") { if (!Mine(r.Holder ?? "", own) || list.Any(v => v.Item2.W == 1)) continue; w = 1; }
            else if (at == "on" && Array.IndexOf(plates, Text(place, "parent")) is int plate and >= 0 && Seen(Text(place, "parent"))) { w = 4; p = plate; }
            else if (at == "world" && Loose(place, out x, out y, out z, out yaw)) w = 7;
            else continue; // (in another player's hand, in a store, on something else: not where the game can show a piece)
            double amount = Number(r.E, "amount") ?? 1;
            if (amount <= 1e-6) continue;
            int n = Math.Clamp((int)Math.Round((1 - amount) * Frozen[k].Bites), 0, Frozen[k].Bites - 1);
            int o = Text(r.E, "pkg") is "open" or "empty" ? 1 : 0;
            int h = Frozen[k].Heats ? HeatSteps(Number(r.E["machine"], "heat") ?? 0) : 0;
            list.Add((id, new(k, w, o, h, n, p, x, y, z, yaw)));
        }
        // the hand's first in each kind (the game gives the row to the piece it holds)
        list = list.OrderBy(v => v.Item2.K).ThenBy(v => v.Item2.W == 1 ? 0 : 1).ToList();
        var boxes = new double[FrozenBoxes.Length];
        for (int b = 0; b < FrozenBoxes.Length; b++)
        {
            string? box = FirstHomed(all, FrozenBoxes[b].Box, FrozenBoxes[b].Home);
            // (no more in the box than the game has pieces left for: a restocked box beside pieces still out shows the rest)
            boxes[b] = box == null ? -1 : Math.Min(Math.Max(0, Math.Floor(Number(all[box].E, "amount") ?? FrozenBoxes[b].Count)),
                FrozenBoxes[b].Count - list.Count(v => Frozen[v.Item2.K].Box == b));
        }
        return new(boxes, list);
    }

    IEnumerable<string> FrozenRows(string own)
    {
        if (!live) yield break;
        var view = FrozenRoomView(own);
        if (!frozenViews.TryGetValue(frozenRev, out var had) || had.Sig != view.Sig)
        {
            frozenViews[++frozenRev] = view;
            foreach (long old in frozenViews.Keys.Where(r => r < frozenRev - 16).ToArray()) frozenViews.Remove(old);
        }
        var v = frozenViews[frozenRev];
        yield return FormattableString.Invariant($"fm-rev\t{frozenRev}\t") + string.Join('\t', v.Boxes.Select(b => b.ToString("0", CultureInfo.InvariantCulture)));
        foreach (var (_, s) in v.Pieces) yield return s.Row;
    }

    static bool ParseFrozen(string text, out FrozenState s)
    {
        s = default;
        var v = text.Split(',');
        if (v.Length != 10) return false;
        var n = new int[10];
        for (int k = 0; k < 10; k++)
            if (!int.TryParse(v[k], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out n[k]) || Math.Abs(n[k]) > 200000) return false;
        s = new(n[0], n[1], n[2], n[3], n[4], n[5], n[6], n[7], n[8], n[9]);
        if (s.K < 0 || s.K >= Frozen.Length) return false;
        bool place = s.W switch
        {
            1 => true,
            4 => s.P is >= 0 and < Plates,
            7 => s.X / 100.0 >= Bounds[0].Min && s.X / 100.0 <= Bounds[0].Max && s.Z / 100.0 >= Bounds[1].Min && s.Z / 100.0 <= Bounds[1].Max
                && s.Y / 100.0 >= Bounds[2].Min && s.Y / 100.0 <= Bounds[2].Max,
            _ => false,
        };
        s = s with
        {
            P = s.W == 4 ? s.P : 0, X = s.W == 7 ? s.X : 0, Y = s.W == 7 ? s.Y : 0, Z = s.W == 7 ? s.Z : 0,
            Yaw = s.W == 7 ? (int)Math.Round(Math.IEEERemainder(s.Yaw, 360)) : 0,
        };
        return place && s.O is (0 or 1) && s.H >= 0 && s.H <= (Frozen[s.K].Heats ? FrozenTop : 0) && s.N >= 0 && s.N < Frozen[s.K].Bites;
    }

    /// <summary>The game's `shared fm <rev> <billys> <gorbys> <cones> <piece>…`: what differs from what it was shown becomes
    /// records (Next), as OfferSausages.</summary>
    internal bool OfferFrozen(string[] f, string own)
    {
        me = own;
        int most = Frozen.Sum(k => k.Count), heads = 3 + FrozenBoxes.Length;
        if (!live || f.Length < heads || f.Length > heads + most) return false;
        if (!long.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out long seen)) return false;
        var counts = new double[FrozenBoxes.Length];
        for (int b = 0; b < FrozenBoxes.Length; b++)
            if (!double.TryParse(f[3 + b], NumberStyles.Float, CultureInfo.InvariantCulture, out counts[b]) || !double.IsFinite(counts[b])
                || counts[b] < -1 || counts[b] > FrozenBoxes[b].Count || counts[b] != Math.Floor(counts[b])) return false;
        var game = new List<FrozenState>();
        foreach (string text in f.Skip(heads)) { if (!ParseFrozen(text, out var s)) return false; game.Add(s); }
        if (game.Count(s => s.W == 1) > 1 || Enumerable.Range(0, Frozen.Length).Any(k => game.Count(s => s.K == k) > Frozen[k].Count)) return false;
        if (!frozenViews.TryGetValue(seen, out var was) && !frozenViews.TryGetValue(frozenRev, out was)) return false;
        var all = Effective(own);
        var plates = PlateIds(all);
        var left = was.Pieces.ToList(); // (one gone meanwhile by somebody else's doing stays gone: never made again)
        var shown = new List<(string, FrozenState)>();
        var rest = new List<FrozenState>();
        foreach (var s in game)
        {
            int k = left.FindIndex(v => v.S == s);
            if (k >= 0) { shown.Add((left[k].Id, s)); left.RemoveAt(k); } else rest.Add(s);
        }
        // as many wrapped, cold, whole ones as a box gave out are new (the one in the hand first), not one of ours moved
        var dispensed = new List<FrozenState>();
        for (int b = 0; b < FrozenBoxes.Length; b++)
        {
            int given = counts[b] >= 0 && was.Boxes[b] >= 0 ? (int)Math.Max(0, Math.Round(was.Boxes[b] - counts[b])) : 0;
            dispensed.AddRange(rest.Where(s => Frozen[s.K].Box == b && s.O == 0 && s.H == 0 && s.N == 0).OrderBy(s => s.W == 1 ? 0 : 1).Take(given));
        }
        foreach (var s in dispensed) rest.Remove(s);
        foreach (Func<FrozenState, FrozenState, bool> alike in new Func<FrozenState, FrozenState, bool>[] {
                     (a, b) => a.SamePlace(b), (a, b) => a.SameLook(b), (a, b) => a.K == b.K })
            foreach (var s in rest.ToArray())
            {
                int k = left.FindIndex(v => alike(v.S, s));
                if (k < 0) continue;
                if (all.TryGetValue(left[k].Id, out var now) && FrozenRecord(now.E, left[k].Id, s, plates) is { } e)
                { outbox[left[k].Id] = e; shown.Add((left[k].Id, s)); }
                left.RemoveAt(k); rest.Remove(s);
            }
        foreach (var s in dispensed.Concat(rest)) // (out of a box: a new one, as cooking.js dispense)
        {
            string id;
            do id = FormattableString.Invariant($"{Frozen[s.K].Type}#{tag + ++serial}"); while (all.ContainsKey(id));
            if (FrozenRecord(null, id, s, plates) is not { } e) continue;
            outbox[id] = e; all[id] = new(e, null); shown.Add((id, s));
        }
        foreach (var (id, _) in left) if (all.ContainsKey(id)) outbox[id] = null; // eaten up here
        // the boxes: their counts (src/cooking.js dispense: one less, empty when none is left; opened when one was taken)
        for (int k = 0; k < FrozenBoxes.Length; k++)
        {
            if (counts[k] < 0 || was.Boxes[k] < 0 || Math.Abs(counts[k] - was.Boxes[k]) < 1e-6) continue;
            if (FirstHomed(all, FrozenBoxes[k].Box, FrozenBoxes[k].Home) is not { } id || !all.TryGetValue(id, out var b)
                || Text(b.E["place"], "at") == "hand" && !Mine(b.Holder ?? "", own)) continue;
            var e = outbox.TryGetValue(id, out var queued) && queued != null ? queued : (JsonObject)b.E.DeepClone();
            if (Math.Abs(counts[k] - FrozenBoxes[k].Count) < 1e-6) e.Remove("amount"); else e["amount"] = counts[k];
            if (counts[k] <= 0) e["pkg"] = "empty";
            else if (counts[k] < was.Boxes[k] && Text(e, "pkg") is null or "closed") e["pkg"] = "open";
            outbox[id] = e;
        }
        if (seen == frozenRev) frozenViews[frozenRev] = new(counts, shown);
        return true;
    }

    /// <summary>Piece `id` as `s` says: its place, wrapping, bites and heat (the room's other machine fields, such as the plate
    /// it was taken from, kept; warm / hot / burnt / cooked follow the heat as src/microwave.js heatOne sets them).</summary>
    static JsonObject? FrozenRecord(JsonObject? was, string id, FrozenState s, string?[] plates)
    {
        var e = was?.DeepClone() as JsonObject ?? new JsonObject { ["id"] = id, ["type"] = Frozen[s.K].Type };
        JsonObject place;
        switch (s.W)
        {
            case 1: place = new() { ["at"] = "hand" }; break;
            case 4:
                if (plates[s.P] is not { } parent) return null; // (the room has no such plate: the game's own)
                double slot = Text(was?["place"], "at") == "on" && Text(was?["place"], "parent") == parent ? Number(was?["place"], "slot") ?? 0 : 0;
                place = new() { ["at"] = "on", ["parent"] = parent, ["slot"] = slot }; // (src/life.js putOn: the middle, anchors[0])
                break;
            default: place = World(s.X, s.Y, s.Z, s.Yaw); break;
        }
        e["place"] = place;
        if (s.O == 1) { if (Text(e, "pkg") is not ("open" or "empty")) e["pkg"] = "open"; }
        else e.Remove("pkg"); // (ITEMS: pkg 'closed' is the default a record leaves out)
        if (s.N == 0) e.Remove("amount"); else e["amount"] = Math.Round(1 - (double)s.N / Frozen[s.K].Bites, 6);
        var machine = e["machine"] as JsonObject ?? new JsonObject();
        if (Frozen[s.K].Heats && (s.H > 0 || machine.ContainsKey("heat")))
        {
            if (HeatSteps(Number(machine, "heat") ?? 0) != s.H) machine["heat"] = s.H;
            double heat = Number(machine, "heat") ?? 0;
            foreach (var (key, at) in new[] { ("warm", FrozenWarm), ("hot", FrozenHot), ("burnt", FrozenBurn), ("cooked", FrozenWarm) })
                if (heat >= at) machine[key] = true; else machine.Remove(key);
        }
        if (machine.Count == 0) e.Remove("machine");
        else if (machine.Parent == null) e["machine"] = machine;
        return e;
    }
}
