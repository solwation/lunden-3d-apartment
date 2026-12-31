using System.Globalization;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// Transient commands and results for the current /players connection. PlayerRoom owns the lock and socket.
// The game writes through its existing numbered string-table files. Only the listed commands can leave it.
internal sealed class SharedRoom(string? fishKeys = null, string? graffitiFile = null)
{
    internal sealed record Command(string Json, string? LocalChat = null, bool Thing = false, bool Part = false, bool Chore = false, bool Pool = false,
        string? Screen = null, string? Kind = null, bool Life = false);
    readonly Queue<Command> outgoing = new();
    readonly Queue<(long At, string Row)> events = new();
    readonly Dictionary<string, (string Name, long Until)> typing = new();
    double chatTokens = 3;
    long refilled = Environment.TickCount64;
    readonly SortedSet<string> doors = new(StringComparer.Ordinal);
    long sequence, doorRevision;
    // #2616: src/thingsync.js's room state of every shared thing heard of since the welcome; Rev rises on each change.
    // #2341 Used: sent home because its holder used it up (the room's `x`: 1, told once with that change).
    internal sealed record Thing(string Mode, string By, double At, double[]? Place, double[]? Turn, long Rev, bool Refused, string? Data, bool Used = false);
    readonly Dictionary<string, Thing> things = new(StringComparer.Ordinal);
    long thingRequest, thingRevision, welcomes;
    static readonly Regex ThingId = new(@"^[a-z](0|[1-9][0-9]{0,2})$", RegexOptions.CultureInvariant);
    int life = -1, maxLife = -1;
    // #2650: src/lifeshare.js LifeParts' `watering` part, the room's last word on which plants are watered (the web's
    // src/watering.js ids). Null: the room has no word yet. `partsLive` after the room's `lx a` (it follows the welcome).
    // #2652: the `beds` part the same way (src/bedcare.js x.beds: the rumpled care units' ids), one `bed` row.
    // Part name -> the room's word (null: none yet) and its revision; the row tag the game reads.
    static readonly (string Part, string Row)[] Parts = [("watering", "wat"), ("beds", "bed")];
    readonly Dictionary<string, (string[]? Word, long Revision)> parts = Parts.ToDictionary(p => p.Part, _ => ((string[]?)null, 0L));
    bool partsLive;
    long partsWelcomes;
    static readonly Regex PlantId = new(@"^[^\u0000-\u001f\u007f\t]{1,120}$", RegexOptions.CultureInvariant);
    const int MaxPlants = 200, PartBytes = 3000; // LIFE_SYNC.part; the room takes a part message up to part + 80 characters
    // #2646: src/choresync.js, the day's chores shared between the players (#1976). The room's goals heard since the welcome
    // (its `L` list after our `hi`, then each `g`), keyed `day|chore|goal`: Mine when the room says the goal was ours, the
    // first helper's name otherwise, and a revision that rises on each change. CHORE_SYNC: 3 days x 200 goals; the web's
    // client reads at most 600 rows of a list.
    internal sealed record Chore(bool Mine, string Name, long Rev);
    readonly Dictionary<string, Chore> chores = new(StringComparer.Ordinal);
    long choreRevision;
    const int MaxChores = 600, ChoreName = 24; // CHORE_SYNC.name
    static readonly Regex ChoreDay = new(@"^\d{4}-\d{2}-\d{2}$", RegexOptions.CultureInvariant),
        ChoreId = new(@"^[a-zA-Z][a-zA-Z0-9]{0,31}$", RegexOptions.CultureInvariant),
        HelperKey = new(@"^[0-9a-f]{16,32}$", RegexOptions.CultureInvariant);
    static readonly JsonSerializerOptions Wire = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    static readonly Regex Invisible = new(@"[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u202a-\u202e\u2028\u2029\u2060-\u206f\ufeff\ufff9-\ufffb]|\s+", RegexOptions.CultureInvariant);
    // Whole words as in src/chatfilter.js. The room independently filters every received line.
    static readonly Regex Rough = new(@"(?<![\p{L}\p{N}])(?:fitta|fittan|fittor|kuk|kuken|kukar|hora|horan|horor|horunge|slyna|neger|negern|negrer|fuck|fucking|fucker|motherfucker|cunt|bitch|nigger|nigga)(?![\p{L}\p{N}])", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    // #2672: a greeting (#673, cloudflare/players.js cleanGreet): { t: 'g', to, k }, k a phrase index below
    // PLAYERS.greetPhrases. HUG.phrase asks the room for a hug ({ t: 'g', to, k: 14, q }, q rising: the room's replay
    // guard, src/ghosts.js kissSeq); the room echoes an accepted one to everybody with a receipt (id, at). KISS.phrase is
    // the Sarah/Olof kiss (#2995), numbered the same way; the room alone decides whether the pair may kiss.
    const int GreetPhrases = 16, HugPhrase = 14, KissPhrase = 15;
    // #3238: TOAST_LINES has five entries. The room allows spare indices below eight, which main.js
    // displays as the first line. Only the game knows whether a glass is held and can answer an initial toast.
    const int ToastLines = 5, ToastPhrases = 8, ToastEveryMs = 2000;
    long toastSentAt = -ToastEveryMs;
    const int Reactions = 3; // #2996: PLAYERS.reactions (0 cry, 1 laugh, 2 scream), an index into REACT.kinds, never text
    // #3224, #3045: src/ghosts.js sound. The bicycle bell and mouth events share a single limit.
    // The room passes them to players within PLAYERS.soundRange. Only sip and bite animate the mouth.
    static readonly string[] SoundKinds = ["bell", "sip", "bite"];
    const long SoundEveryMs = 500; // SOUNDS.every
    long soundSentAt = long.MinValue / 2;
    static bool GreetTarget(string id) => id.Length is > 0 and <= 16 && !id.Any(char.IsControl);
    long embraceSeq;
    // #2672: src/conversation.js, fixed conversation lines by id (src/conversationwire.js cleanConversation): the game asks
    // `cv to kind` or `cv to reply ref`; the launcher numbers the requests (q, the room's replay guard per connection).
    // The welcome's `conversation.v` says whether the room has conversations (CONVERSATION.version).
    const int ConversationVersion = 1;
    static readonly string[] ConversationKinds = ["flirt", "smalltalk", "joke", "bye"];
    static readonly HashSet<string> ConversationLines = [.. ConversationKinds, .. ConversationKinds.Select(k => "reply-" + k)];
    long conversationSeq;
    int conversationCapability;
    readonly SharedMess mess = new(); // #2900
    string roomId = "";
    readonly SharedWaste waste = new(); // #2898: the web room's three fixed bins and tied bags
    readonly SharedLife kitchen = new(); // #2341: the web's life items the Windows hand carries (the board, bread, sausages)
    readonly SharedBoule boule = new(); // #2681: the courtyard boule (SharedBoule.cs)
    readonly SharedTarget target = new(); // #3242
    readonly SharedScooters scooters = new(); // #3473: the tuned e-scooters
    readonly SharedFootball football = new(); // #2684: the campus football (SharedFootball.cs)
    readonly SharedHomeTv homeTv = new(); // #2688: the home TVs' channel, film and control (SharedHomeTv.cs)
    readonly SharedCinema cinema = new(); // #2678: the BIO's shared film (SharedCinema.cs)
    readonly SharedComputers computers = new(); // #2691: the computers' power, app, control and game picture (SharedComputers.cs)
    readonly SharedPicnic picnic = new(); // #2700: the roof picnic's glasses, bottle, food and seats (SharedPicnic.cs)
    readonly SharedDj dj = new(); // #2690: the clubhouse DJ booth's two decks (SharedDj.cs)
    readonly SharedFish fish = new(fishKeys); // #2698: caught fish in the room's drop journal (SharedFish.cs)
    internal readonly SharedGraffiti Graffiti = new(graffitiFile); // #2992: the shared spray paint (SharedGraffiti.cs)
    internal readonly SharedSquirrels Squirrels = new(); // #2946: following the web's shared squirrels (SharedSquirrels.cs)
    internal readonly SharedPaddock Paddock = new(); // #2962: the web's shared pony paddock (SharedPaddock.cs)
    internal readonly SharedRiverFish RiverFish = new(); // #2965: the river's caught fish (SharedRiverFish.cs)
    // #2682: the clubhouse billiard table (#1355, src/billiardsync.js, cloudflare/players.js poolMsg). The room owns the game;
    // the game asks `pool k q [dx dz w]` and reads the room's last table message (`T` a table, `S` a stroke with its end
    // snapshot) and its last refusal of ours as `pool` / `poolno` rows, stamped `welcomes.revision` so a new connection or
    // a newer message is a new stamp.
    internal sealed record PoolTable(string Kind, string By, double[]? Direction, double Power, string[] Seats, long Q, int Mode,
        int Turn, int[] Groups, bool Over, int Winner, int Remaining, int Active, int[] Spots, string Message);
    PoolTable? pool;
    string? poolRefusal;
    long poolRevision, poolAsked = -1; // (the table state of our last stroke request: the same one again is a duplicate)
    static readonly string[] PoolModes = ["free", "eight"];
    static readonly HashSet<string> PoolRefusals = ["stale", "busy", "turn", "away", "fast", "over"];

    static bool Door(string id)
    {
        if (id.Length is < 2 or > 4 || (id.Length > 2 && id[1] == '0')) return false;
        int max = id[0] switch { 'w' or 'A' or 'B' or 'C' => 40, 'L' => 4, 'g' => 200, 'q' => 1, _ => 0 };
        return int.TryParse(id.AsSpan(1), NumberStyles.None, CultureInfo.InvariantCulture, out int n) && n < max;
    }

    static string Clean(string value)
    {
        var text = string.Join(' ', Invisible.Replace(value, " ").Split(' ', StringSplitOptions.RemoveEmptyEntries));
        return Rough.Replace(string.Concat(text.EnumerateRunes().Take(140)).Trim(), "***");
    }

    /// <summary>A ready message from the launcher itself, after those already waiting.</summary>
    internal bool Send(string json) { if (outgoing.Count >= 32) return false; outgoing.Enqueue(new(json)); return true; }

    // #2775: src/thingsync.js cleanData for THING_SYNC.max.u cups and the jug. As in the room the
    // contents are opaque. The game validates the drink, pattern and fill when applying them.
    static bool CoffeeData(string id, string data) =>
        (id == "j0" || id[0] == 'u' && int.TryParse(id.AsSpan(1), out int slot) && slot < 24) &&
        data.Length is > 0 and <= 200 && data.All(c => c is >= ' ' and <= '~');

    // #2350: main.js register `d<i>`: a billiard cue put in another rack slot carries the slot's number.
    static bool CueSlot(string id, string data) => id[0] == 'd' && data.Length == 1 && data[0] is >= '0' and <= '3';

    // #2352: main.js register `m<i>`: a popcorn tub carries the bites it has left (src/popcorn.js).
    static bool PopcornBites(string id, string data) => id[0] == 'm' && data.Length == 7 && data.StartsWith("{\"b\":", StringComparison.Ordinal) &&
        data[5] is >= '0' and <= '6' && data[6] == '}';

    // #2341: main.js register `i0`: the whole chicken carries its cooking (eighths of CHICKEN.cookSeconds), how dark it fried
    // on, which limbs are gone (a bit each) and how much of its body is left (src/chicken.js shareData).
    static readonly Regex ChickenShare = new(@"^\{""c"":[0-9]{1,3}(\.[0-9]{1,6})?,""k"":[01](\.[0-9]{1,6})?,""g"":(1[0-5]|[0-9]),""l"":[0-3]\}$",
        RegexOptions.CultureInvariant);
    static bool ChickenData(string id, string data) => id == "i0" && ChickenShare.IsMatch(data);

    // #2341: main.js register `t<i>`: a living room glass carries its drink (src/thingcontents.js drinkData). As the cups'
    // contents it is opaque here: the game reads only the drinks it knows. Bottles and the other `t` things carry nothing.
    static bool GlassDrink(string id, string data) =>
        id[0] == 't' && int.TryParse(id.AsSpan(1), out int slot) && slot is >= 0 and < 160 && data.Length is > 2 and <= 200 &&
        data[0] == '{' && data[^1] == '}' && data.All(c => c is >= ' ' and <= '~');

    // #2341: main.js register `g0`: the bag of fries carries the portions left while it is not full (FRIES.portions);
    // `y<i>`: a serving (FriesBunch) carries its fries left (FRIES.bunch) and their cooking in eighths of FRIES.golden
    // (Unreal writes a whole number as "1.0").
    static readonly Regex FriesServing = new(@"^\{""n"":[0-4],""c"":[0-6](\.[0-9]{1,6})?\}$", RegexOptions.CultureInvariant);
    static bool FriesData(string id, string data) =>
        id == "g0" ? data.Length == 7 && data.StartsWith("{\"l\":", StringComparison.Ordinal) && data[5] is >= '0' and <= '6' && data[6] == '}'
        : id[0] == 'y' && int.TryParse(id.AsSpan(1), out int slot) && slot < 24 && FriesServing.IsMatch(data);

    // #2341: main.js fishShare `x<i>` (THING_SYNC.max.x 40): a fish finger out of the carton carries its bites (below FISH.bites)
    // and its cooking in eighths of FISH.fry.seconds (at most 4; Unreal writes a whole number as "1.0").
    static readonly Regex FishFinger = new(@"^\{""b"":[0-2],""c"":[0-4](\.[0-9]{1,6})?\}$", RegexOptions.CultureInvariant);
    static bool FishData(string id, string data) =>
        id[0] == 'x' && int.TryParse(id.AsSpan(1), out int slot) && slot < 40 && FishFinger.IsMatch(data);

    // #2774: main.js fruitShare `q<i>` (THING_SYNC.max.q 16): a piece of fruit carries its bites (FRUIT.bites, at most 4),
    // eaten up or not and, from the web, where the bites were taken (src/fruit.js shareData, at most 200 characters).
    static readonly Regex FruitBites = new(@"^\{""b"":[0-4](,""e"":1)?(,""s"":\[[-0-9.,e\[\]]*\])?\}$", RegexOptions.CultureInvariant);
    static bool FruitData(string id, string data) =>
        id[0] == 'q' && int.TryParse(id.AsSpan(1), out int slot) && slot < 16 && data.Length <= 200 && FruitBites.IsMatch(data);

    internal bool NeedsVacuumResync(string token, string id) => mess.NeedsVacuumResync(token, id);

    internal bool Offer(string packet)
    {
        string[] f = packet.Split('\t');
        if (f.Length < 3 || f[0] != "shared") return false;
        if (f[1] == "mv") return mess.OfferVacuum(f); // #2900
        if (outgoing.Count >= 32) return false;
        Command command;
        switch (f[1])
        {
            case "m" when f.Length == 3:
                string text = Clean(PresencePacket.DecodeName(f[2]));
                if (text.Length == 0) return false;
                string json = JsonSerializer.Serialize(new { t = "m", m = text }, Wire);
                while (json.Length > 250) {
                    text = text[..(text.Length - (char.IsLowSurrogate(text[^1]) ? 2 : 1))];
                    json = JsonSerializer.Serialize(new { t = "m", m = text }, Wire);
                }
                long now = Environment.TickCount64;
                chatTokens = Math.Min(3, chatTokens + (now - refilled) / 1000.0);
                refilled = now;
                if (chatTokens < 1) { Add("mx"); return false; }
                chatTokens--;
                command = new(json, text);
                break;
            case "k" when f.Length == 3 && f[2] is "1" or "0":
                command = new(JsonSerializer.Serialize(new { t = "k", on = f[2] == "1" })); break;
            case "g" when f.Length == 4 && GreetTarget(f[2]) && int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out int phrase)
                && phrase < GreetPhrases:
                command = new(phrase is HugPhrase or KissPhrase ? JsonSerializer.Serialize(new { t = "g", to = f[2], k = phrase, q = ++embraceSeq })
                    : JsonSerializer.Serialize(new { t = "g", to = f[2], k = phrase })); break;
            case "toast" when f.Length == 4 && f[3] is "0" or "1" &&
                int.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out int line) && line < ToastLines:
                long toastAt = Clock();
                if (toastAt - toastSentAt < ToastEveryMs) return false;
                toastSentAt = toastAt;
                command = new(f[3] == "1" ? JsonSerializer.Serialize(new { t = "c", k = line, b = true })
                    : JsonSerializer.Serialize(new { t = "c", k = line }));
                break;
            // #2996: our BIO reaction (src/ghosts.js react: { t: 'rx', k }); the room checks the BIO and the pace
            case "rx" when f.Length == 3 && int.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out int react) && react < Reactions:
                command = new(JsonSerializer.Serialize(new { t = "rx", k = react })); break;
            case "snd" when f.Length == 3 && SoundKinds.Contains(f[2]):
                long soundAt = Clock();
                if (soundAt - soundSentAt < SoundEveryMs) return false;
                soundSentAt = soundAt;
                command = new(JsonSerializer.Serialize(new { t = "snd", k = f[2] })); break;
            case "cv" when (f.Length == 4 && ConversationKinds.Contains(f[3]) || f.Length == 5 && f[3] == "reply" && f[4].Length is > 0 and <= 80
                && !f[4].Any(char.IsControl)) && GreetTarget(f[2]):
                command = new(f.Length == 5 ? JsonSerializer.Serialize(new { t = "cv", v = ConversationVersion, to = f[2], q = ++conversationSeq, k = "reply", r = f[4] }, Wire)
                    : JsonSerializer.Serialize(new { t = "cv", v = ConversationVersion, to = f[2], q = ++conversationSeq, k = f[3] }, Wire)); break;
            case "lm": return mess.Offer(f); // #2900
            case "ld": return mess.OfferDust(f); // #2900
            case "lw": return mess.OfferWipe(f); // #2900: the dishcloth's wipe
            case "wm" when waste.Move(f, roomId) is { } move: command = new(move, Life: true); break;
            case "wt" when waste.Tie(f, roomId) is { } tie: command = new(tie, Life: true); break; // #2898
            case "ws" when waste.Sort(f, roomId) is { } sort: command = new(sort, Life: true); break; // #2898
            case "wb" when waste.Offer(f, roomId) is { } bag: command = new(bag, Life: true); break; // #2898
            case "bl" when boule.Offer(f) is { } play: // #2681
                command = new(play); break;
            case "ft" when football.Offer(f) is { } kick: command = new(kick); break; // #2684
            case "tv" when SharedHomeTv.Offer(f) is { } tv: command = Screen(f[2], f[3], tv); break; // #2688
            case "ci" when SharedCinema.Offer(f) is { } film: command = Screen("", f[2], film); break; // #2678
            case "pc" when SharedComputers.Offer(f) is { } pc: command = Screen(f[2], f[3], pc); break; // #2691
            case "scr": return computers.OfferFrame(f); // #2691: kept as the newest picture, sent by Next when due
            case "pk": return picnic.Offer(f, Add); // #2700: one waiting request, sent (and sent again) by Next
            case "df": return fish.Offer(f); // #2698: the game's kept catches; Next asks the room for the difference
            case "gf": return Graffiti.Offer(f); // #2992: our new spray spots; Next sends the room what it lacks
            case "sq": return Squirrels.Offer(f); // #2946: near the squirrels or not; Next tells the room 'on' / 'off'
            case "pd": return Paddock.Offer(f); // #2962: our ponies as leader, or a pat; Next sends them when due
            case "rf": return RiverFish.Offer(f); // #2965: near the river or not, or our catch; Next tells the room
            case "sk" when SharedScooters.Offer(f) is { } ridden: command = new(ridden); break; // #3473
            case "tg" when target.Offer(f) is { } hitTarget: command = new(hitTarget); break;
            case "a" when NerfShot.Offer(f) is { } shot: command = new(shot); break; // #2715, #3079: a shot of any weapon, hit or miss
            case "dj" when SharedDj.Offer(f) is { } deck: command = new(deck); break; // #2690
            case "dr" when f.Length == 4 && Door(f[2]) && f[3] is "1" or "0":
                command = new(JsonSerializer.Serialize(new { t = "dr", i = f[2], o = f[3] == "1" ? 1 : 0 })); break;
            case "fall" when f.Length == 5 && int.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out int id) && id > 0
                && double.TryParse(f[3], NumberStyles.Float, CultureInfo.InvariantCulture, out double drop) && double.IsFinite(drop) && drop >= 0
                && double.TryParse(f[4], NumberStyles.Float, CultureInfo.InvariantCulture, out double gap) && double.IsFinite(gap) && gap >= 0:
                command = new(JsonSerializer.Serialize(new { t = "fall", id, drop, gap })); break;
            case "crash" when f.Length == 3 && int.TryParse(f[2], NumberStyles.None, CultureInfo.InvariantCulture, out int crash) && crash > 0:
                command = new(JsonSerializer.Serialize(new { t = "fall", id = crash, crash = true })); break; // #3486: ridden into a wall
            // #2341: `home used`: sent home because it was used up (eaten): the room tells the others `x`: 1 (src/thingsync.js)
            // #2341: a life item (SharedLife.Items): kept until the room's kitchen is here, sent by Next as an `li` batch
            case "th" when f[2].StartsWith('z'): return kitchen.Offer(f); // (the whole `z` group: no thingShare group of the web)
            case "sl": return kitchen.OfferSlices(f, roomId); // #2341: the game's bread slices and sandwiches (SharedLife)
            case "tp": return kitchen.OfferPieces(f, roomId); // #3156: the game's cheese and cucumber slices (SharedLife)
            case "sg": return kitchen.OfferSausages(f, roomId); // #2341: the game's grill sausages, the pack's and the bun bag's counts
            case "fm": return kitchen.OfferFrozen(f, roomId); // #2341: the game's frozen pizzas and pirogs, their boxes' counts
            case "th" when (f.Length == 4 && f[3] is "take" or "home" || f.Length == 5 && f[3] == "home" && f[4] == "used"
                || f.Length is 10 or 11 && f[3] == "put") && ThingId.IsMatch(f[2]):
                if (f.Length == 5) { command = new(JsonSerializer.Serialize(new { t = "th", i = f[2], k = "home", n = ++thingRequest, x = 1 }), Thing: true); break; }
                if (f[3] != "put") { command = new(JsonSerializer.Serialize(new { t = "th", i = f[2], k = f[3], n = ++thingRequest }), Thing: true); break; }
                var v = new double[6];
                for (int k = 0; k < 6; k++)
                    if (!double.TryParse(f[4 + k], NumberStyles.Float, CultureInfo.InvariantCulture, out v[k]) || !double.IsFinite(v[k]) || Math.Abs(v[k]) > 1e7) return false;
                var place = ThingSpace.WebPlace(v[0], v[1], v[2]);
                var turn = ThingSpace.WebTurn(v[3], v[4], v[5]);
                string? data = f.Length == 11 ? PresencePacket.DecodeName(f[10]) : null;
                if (data != null && !CoffeeData(f[2], data) && !PopcornBites(f[2], data) && !ChickenData(f[2], data) && !GlassDrink(f[2], data)
                    && !FriesData(f[2], data) && !FishData(f[2], data) && !FruitData(f[2], data)) return false;
                string put = data == null
                    ? JsonSerializer.Serialize(new { t = "th", i = f[2], k = "put", n = ++thingRequest, p = place, q = turn })
                    : JsonSerializer.Serialize(new { t = "th", i = f[2], k = "put", n = ++thingRequest, p = place, q = turn, d = data }, Wire);
                if (put.Length > 512) return false; // PLAYERS.maxBytes, including JSON escaping
                command = new(put, Thing: true);
                break;
            case "lx" when parts.ContainsKey(f[2]) && f.Length - 3 <= MaxPlants && f[3..].All(id => PlantId.IsMatch(id)):
                // The list is sent as JSON text inside the message, ASCII only (the room's rule): non-ASCII ids are \u escapes.
                string d = JsonSerializer.Serialize(f[3..].Distinct(StringComparer.Ordinal).ToArray());
                string part = JsonSerializer.Serialize(new { t = "lx", k = f[2], d }, Wire);
                if (d.Length > PartBytes || part.Length > PartBytes + 80) return false;
                command = new(part, Part: true);
                break;
            // #2646: src/choresync.js cleanChore: `hi` (who we are, after the welcome) and `g` (we completed goal g of chore i
            // on our day d). The helper key is the game's, kept with the player's own tasks record.
            case "ch" when f.Length == 4 && f[2] == "hi" && HelperKey.IsMatch(f[3]):
                command = new(JsonSerializer.Serialize(new { t = "ch", k = "hi", u = f[3] })); break;
            case "ch" when f.Length == 7 && f[2] == "g" && HelperKey.IsMatch(f[3]) && ChoreDay.IsMatch(f[4]) && ChoreId.IsMatch(f[5]) && ChoreId.IsMatch(f[6]):
                command = new(JsonSerializer.Serialize(new { t = "ch", k = "g", u = f[3], d = f[4], i = f[5], g = f[6] }), Chore: true); break;
            // #2682: src/billiards.js netSend: { t: 'pool', k, q, d?, w? }; the room cleans d and w (cleanDirection, cleanPower)
            case "pool" when f.Length == 4 && f[2] is "m" or "r" && long.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out long q) && q <= int.MaxValue:
                command = new(JsonSerializer.Serialize(new { t = "pool", k = f[2], q }), Pool: true); break;
            case "pool" when f.Length == 7 && f[2] == "s" && long.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out long sq) && sq <= int.MaxValue:
                var stroke = new double[3];
                for (int k = 0; k < 3; k++)
                    if (!double.TryParse(f[4 + k], NumberStyles.Float, CultureInfo.InvariantCulture, out stroke[k]) || !double.IsFinite(stroke[k]) || Math.Abs(stroke[k]) > 1e3) return false;
                if (Math.Abs(stroke[0]) + Math.Abs(stroke[1]) < 1e-6 || stroke[2] is < 0 or > 1) return false;
                // (a second request for the same table state is the same stroke, unless the room refused the first)
                if (sq == poolAsked || outgoing.Any(c => c.Pool)) return false;
                poolAsked = sq;
                command = new(JsonSerializer.Serialize(new { t = "pool", k = "s", q = sq, d = new[] { Math.Round(stroke[0], 4), Math.Round(stroke[1], 4) },
                    w = Math.Round(stroke[2], 2) }), Pool: true); break;
            default: return false;
        }
        outgoing.Enqueue(command);
        return true;
    }

    // The room drops (unanswered) a connection's thing request that comes within 0.8 x THING_SYNC.every of its last one;
    // network jitter can bunch two sends, so thing requests leave at least ThingGapMs apart.
    const long ThingGapMs = 400;
    long thingSent = long.MinValue / 2;
    // The room refuses ('slow') a connection's life request within 0.6 x LIFE_SYNC.every (300 ms) of its last one.
    const long LifeGapMs = 400;
    long lifeSent = long.MinValue / 2;
    // The room drops a part message within 0.6 x LIFE_SYNC.partEvery of the connection's last one (cloudflare/life.js part).
    const long PartGapMs = 600;
    long partSent = long.MinValue / 2;
    // The room drops a connection's chore goal within 0.8 x CHORE_SYNC.every of its last one (cloudflare/chores.js).
    const long ChoreGapMs = 250;
    long choreSent = long.MinValue / 2;
    // The room refuses ('fast') a connection's table request within 0.8 x PLAYERS.pool.every of its last one.
    const long PoolGapMs = 450;
    long poolSent = long.MinValue / 2;
    // #3022: the room silently drops what exceeds PLAYERS.perSecond, so a release of a shared screen (a TV, a computer, "" the
    // BIO) is sent again once that one-second window has passed, as src/cinemaplayer.js retryRelease, while the room's
    // state still says that we control the screen. Taking the control again cancels it.
    const long ReleaseRetryMs = 1000;
    readonly Dictionary<string, (string Json, long Sent)> releases = [];
    internal Func<long> Clock = () => Environment.TickCount64; // (tests)

    static Command Screen(string id, string kind, string json) => new(json, Screen: id, Kind: kind);

    Command? Released(string own)
    {
        foreach (var (id, release) in releases.ToArray())
        {
            if (Clock() - release.Sent < ReleaseRetryMs) continue;
            releases.Remove(id);
            if (!(id.Length == 0 ? cinema.Owns(own) : homeTv.Owns(id, own) || computers.Owns(id, own))) continue;
            releases[id] = (release.Json, Clock());
            return new(release.Json);
        }
        return null;
    }

    /// <summary>The next command that may leave now; with `own` (the socket's slot is free this round) and `watched` (somebody
    /// else stands in a computer's room) otherwise a due game picture (#2691).</summary>
    internal Command? Next(string? own = null, Func<SharedComputers.Station, bool>? watched = null)
    {
        if (picnic.Next() is { } meal) return new(meal); // #2700
        if (fish.Next() is { } drop) return new(drop); // #2698
        if (Graffiti.Next() is { } paint) return new(paint); // #2992
        if (Squirrels.Next() is { } squirrels) return new(squirrels); // #2946
        if (Paddock.Next() is { } paddock) return new(paddock); // #2962
        if (RiverFish.Next() is { } river) return new(river); // #2965
        if (mess.Next(Clock()) is { } crumb) return new(crumb); // #2900
        // #2341: the life items' wanted places, paced with the other `li` commands (LIFE_SYNC.every)
        if (Clock() - lifeSent >= LifeGapMs && kitchen.Next(roomId) is { } batch) { lifeSent = Clock(); return new(batch, Life: true); }
        if (own is { Length: > 0 } && (outgoing.Count == 0 || Blocked(outgoing.Peek())) && Released(own) is { } again) return again; // #3022
        if (own is { Length: > 0 } && watched != null && (outgoing.Count == 0 || Blocked(outgoing.Peek()))
            && computers.NextFrame(own, watched) is { } frame) return new(frame);
        if (!outgoing.TryPeek(out var command) || Blocked(command)) return null;
        outgoing.Dequeue();
        if (command is { Screen: { } screen, Kind: "release" }) releases[screen] = (command.Json, Clock());
        else if (command is { Screen: { } taken, Kind: "claim" }) releases.Remove(taken);
        if (command.Thing) thingSent = Environment.TickCount64;
        if (command.Life) lifeSent = Clock();
        if (command.Part) partSent = Environment.TickCount64;
        if (command.Chore) choreSent = Environment.TickCount64;
        if (command.Pool) poolSent = Environment.TickCount64;
        return command;
    }

    bool Blocked(Command command) => command.Thing && Environment.TickCount64 - thingSent < ThingGapMs
        || command.Life && Clock() - lifeSent < LifeGapMs
        || command.Part && Environment.TickCount64 - partSent < PartGapMs
        || command.Chore && Environment.TickCount64 - choreSent < ChoreGapMs
        || command.Pool && Environment.TickCount64 - poolSent < PoolGapMs;

    internal void Reset()
    {
        outgoing.Clear(); releases.Clear(); events.Clear(); doors.Clear(); typing.Clear(); reaches.Clear(); struck.Clear(); things.Clear(); life = maxLife = -1; doorRevision++;
        foreach (var (name, _) in Parts) parts[name] = (null, parts[name].Revision);
        partsLive = false;
        roomId = "";
        waste.Reset();
        kitchen.Reset();
        mess.Reset();
        chores.Clear();
        chatTokens = 3; refilled = Environment.TickCount64;
        conversationSeq = embraceSeq = 0; conversationCapability = 0;
        boule.Reset(); football.Reset(); homeTv.Reset(); cinema.Reset(); computers.Reset(); picnic.Reset(); dj.Reset(); fish.Reset(); Graffiti.Reset(); Squirrels.Reset(); Paddock.Reset(); RiverFish.Reset();
        target.Reset();
        pool = null; poolRefusal = null; poolAsked = -1;
    }

    void Add(string kind, params string[] data)
    {
        if (events.Count == 64) events.Dequeue();
        events.Enqueue((Environment.TickCount64, string.Join('\t', [(++sequence).ToString(CultureInfo.InvariantCulture), kind, ..data.Select(PresencePacket.EncodeName)])));
    }
    internal void Local(string name, string text) => Add("m", "", name, text);

    // #2348: src/chat.js "skriver…" still on for this player (their figure takes out a phone, peer_phone.py)
    // #2348: the room's word that our shot hit `id` ({ t: 'hit', to }) names us as its shooter for a while, so the
    // figure's "lv" flinch and knockout go away from us rather than from the nearest armed player (PeerLives.Shooter).
    // The room publishes the lowered lives just before the hit, and a knockout's teleport comes once the target has
    // respawned, a round trip later.
    internal const long StruckMs = 2000; // *guess*: covers the target's respawn round trip with margin
    readonly Dictionary<string, long> struck = new();
    internal bool Struck(string id) => struck.TryGetValue(id, out long at) && Environment.TickCount64 - at < StruckMs;

    internal bool Typing(string id) => typing.TryGetValue(id, out var t) && t.Until > Environment.TickCount64;

    // #2348: src/ghosts.js startReach: another player opened or shut a door (doorsync.js onRemote) or took or put down
    // a thing (thingshare.js onOther). Their figure's newest reach, sent for a short while: sequence, kind (door, at,
    // thing), key (the door's or thing's wire id) and the Unreal point (peer_reach.py).
    internal const long ReachMs = 1000;
    readonly Dictionary<string, (long At, string Row)> reaches = new();
    long reachSequence;
    bool Mine(string by) => roomId.Length > 0 && (by == roomId || roomId.Length > 16 && by == roomId[..16]);
    void Reach(string by, string kind, string key, double[]? place = null)
    {
        if (by.Length == 0 || Mine(by)) return;
        string at = place == null ? "0\t0\t0" : string.Join('\t', place.Take(3).Select(n => n.ToString("0.###", CultureInfo.InvariantCulture)));
        reaches[by] = (Environment.TickCount64, $"{++reachSequence}\t{kind}\t{key}\t{at}");
    }
    internal string? Reaching(string id) =>
        reaches.TryGetValue(id.Length > 16 ? id[..16] : id, out var r) && Environment.TickCount64 - r.At < ReachMs ? r.Row : null;

    internal string Snapshot(string own, bool first = false)
    {
        while (events.TryPeek(out var oldest) && Environment.TickCount64 - oldest.At >= 60_000) events.Dequeue();
        long now = Environment.TickCount64;
        foreach (var id in typing.Where(pair => pair.Value.Until <= now).Select(pair => pair.Key).ToArray())
            typing.Remove(id);
        var rows = new List<string> { $"1\t{own}\t{life}\t{maxLife}\t{doorRevision}\t{string.Join(',', doors)}" };
        if (typing.Count > 0)
            rows.Add("typing\t" + PresencePacket.EncodeName(string.Join(", ", typing.Values.Select(v => v.Name))));
        rows.AddRange(events.Select(e => e.Row));
        // #2616: one row per thing, `th id rev mode mine refused [x y z pitch yaw roll]` in Unreal centimetres and degrees.
        // Older games read rows that do not start with a number as nothing. `things n` counts the welcomes: a new n is a
        // new room state, in which a thing without a row is at home.
        if (own.Length > 0) rows.Add($"things\t{welcomes}");
        // #2672: `conv v`, the room's conversation version from its welcome (0: none; the menu then says why)
        if (own.Length > 0) rows.Add($"conv\t{conversationCapability}");
        if (own.Length > 0) rows.AddRange(waste.Rows(own)); // #2898
        if (own.Length > 0) rows.AddRange(kitchen.Rows(own)); // #2341: `th z<i>` rows of the life items, as the things below
        if (own.Length > 0) rows.AddRange(mess.Rows(first)); // #2900
        if (own.Length > 0) rows.AddRange(boule.Rows()); // #2681
        if (own.Length > 0) rows.AddRange(football.Rows(own)); // #2684
        if (own.Length > 0) rows.AddRange(homeTv.Rows(own)); // #2688
        if (own.Length > 0) rows.AddRange(cinema.Rows(own)); // #2678
        if (own.Length > 0) rows.AddRange(computers.Rows(own)); // #2691
        if (own.Length > 0) rows.AddRange(picnic.Rows(own)); // #2700
        if (own.Length > 0) rows.AddRange(dj.Rows()); // #2690
        if (own.Length > 0) rows.AddRange(fish.Rows()); // #2698
        if (own.Length > 0) rows.AddRange(Squirrels.Rows()); // #2946
        if (own.Length > 0) rows.AddRange(Paddock.Rows()); // #2962
        if (own.Length > 0) rows.AddRange(RiverFish.Rows()); // #2965
        foreach (var (id, s) in things)
        {
            bool mine = own.Length > 0 && (s.By == own || own.Length > 16 && s.By == own[..16]);
            string row = $"th\t{id}\t{s.Rev}\t{s.Mode}\t{(mine ? 1 : 0)}\t{(s.Refused ? 1 : 0)}";
            if (s.Mode == "world" && s.Place != null && s.Turn != null)
                row += "\t" + string.Join('\t', ThingSpace.UnrealPose(s.Place, s.Turn).Select(n => n.ToString("0.###", CultureInfo.InvariantCulture)));
            if (s.Data != null) row += "\t" + PresencePacket.EncodeName(s.Data);
            else if (s.Mode == "home" && s.Used) row += "\tused"; // #2341: eaten by its holder, not back in their carton
            rows.Add(row);
        }
        // #2650: `wat welcomes rev has [id …]` once the room's parts have come: a new `welcomes` is a new room state
        // (has 0: the room has no word yet, so the game tells it its own); a higher rev is somebody else's new word.
        // #2652: `bed welcomes rev has [id …]` for the beds part in the same way.
        if (own.Length > 0 && partsLive)
            foreach (var (name, tag) in Parts)
                rows.Add(string.Join('\t', [tag, partsWelcomes.ToString(CultureInfo.InvariantCulture),
                    parts[name].Revision.ToString(CultureInfo.InvariantCulture), parts[name].Word == null ? "0" : "1", .. parts[name].Word ?? []]));
        // #2646: `ch welcomes` (a new value: a new connection, so the game says who it is and re-sends today's own goals) and
        // one `cg rev day chore goal mine name` row per goal the room told of since that welcome.
        if (own.Length > 0)
        {
            rows.Add($"ch\t{welcomes}");
            foreach (var (key, c) in chores)
                rows.Add(string.Join('\t', ["cg", c.Rev.ToString(CultureInfo.InvariantCulture), .. key.Split('|'), c.Mine ? "1" : "0",
                    PresencePacket.EncodeName(c.Name)]));
        }
        // #2682: `pool stamp k by dx dz w q mode turn g0 g1 over winner remaining active spots message seat0 seat1`: the room's
        // last table message since the welcome (mode 0 free 1 eight; remaining/active sixteen 0/1 characters by ball id;
        // spots 32 comma-separated whole millimetres x,z per ball), and `poolno stamp why` for its last refusal of ours.
        if (own.Length > 0 && pool is { } t)
        {
            static string N(double v) => v.ToString("0.####", CultureInfo.InvariantCulture);
            static string Bits(int mask) => new(Enumerable.Range(0, 16).Select(id => (mask >> id & 1) == 1 ? '1' : '0').ToArray());
            rows.Add(string.Join('\t', ["pool", $"{welcomes}.{poolRevision}", t.Kind, t.By, N(t.Direction?[0] ?? 0), N(t.Direction?[1] ?? 0),
                N(t.Power), t.Q.ToString(CultureInfo.InvariantCulture), t.Mode.ToString(CultureInfo.InvariantCulture),
                t.Turn.ToString(CultureInfo.InvariantCulture), t.Groups[0].ToString(CultureInfo.InvariantCulture),
                t.Groups[1].ToString(CultureInfo.InvariantCulture), t.Over ? "1" : "0", t.Winner.ToString(CultureInfo.InvariantCulture),
                Bits(t.Remaining), Bits(t.Active), string.Join(',', t.Spots.Select(v => v.ToString(CultureInfo.InvariantCulture))),
                PresencePacket.EncodeName(t.Message), t.Seats[0], t.Seats[1]]));
        }
        if (own.Length > 0 && target.Row is { } board) rows.Add(board);
        if (scooters.Row is { } tuned) rows.Add(tuned); // (also while the connection is away)
        if (own.Length > 0 && poolRefusal != null) rows.Add($"poolno\t{welcomes}.{poolRevision}\t{poolRefusal}");
        return string.Join('\n', rows);
    }

    // src/billiardsync.js validSnapshot and src/billiards.js onNet: a table ('T'), a stroke ('S') or a refusal of ours ('no').
    void ReceivePool(JsonElement m)
    {
        if (!m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        string kind = k.GetString()!;
        if (kind == "no")
        {
            if (m.TryGetProperty("why", out var why) && why.ValueKind == JsonValueKind.String && PoolRefusals.Contains(why.GetString()!))
            { poolRefusal = why.GetString(); poolRevision++; poolAsked = -1; }
            return;
        }
        if (kind is not ("T" or "S") || !m.TryGetProperty("e", out var e) || Snapshot(e) is not { } snap) return;
        string Seat(int n) => m.TryGetProperty("st", out var st) && st.ValueKind == JsonValueKind.Array && st.GetArrayLength() == 2
            && st[n].ValueKind == JsonValueKind.String && st[n].GetString() is { Length: > 0 and <= 16 } id && !id.Any(char.IsControl) ? id : "";
        double[]? d = null; double w = 1; string by = "";
        if (kind == "S")
        {
            d = Numbers(m.TryGetProperty("d", out var dir) ? dir : default, 2);
            if (d == null || d.Any(v => Math.Abs(v) > 1.01)) return;
            if (m.TryGetProperty("w", out var power) && power.ValueKind == JsonValueKind.Number && power.TryGetDouble(out double pw) && double.IsFinite(pw)) w = Math.Clamp(pw, 0, 1);
            by = m.TryGetProperty("i", out var i) && i.ValueKind == JsonValueKind.String ? new string(i.GetString()!.Where(c => !char.IsControl(c)).Take(16).ToArray()) : "";
        }
        pool = snap with { Kind = kind, By = by, Direction = d, Power = w, Seats = [Seat(0), Seat(1)] };
        poolRevision++;
    }

    static PoolTable? Snapshot(JsonElement s)
    {
        static int? Int(JsonElement o, string key) => o.TryGetProperty(key, out var p) && p.ValueKind == JsonValueKind.Number && p.TryGetInt32(out int n) ? n : null;
        if (s.ValueKind != JsonValueKind.Object || !s.TryGetProperty("q", out var qv) || qv.ValueKind != JsonValueKind.Number || !qv.TryGetInt64(out long q) || q < 0) return null;
        int mode = s.TryGetProperty("m", out var m) && m.ValueKind == JsonValueKind.String ? Array.IndexOf(PoolModes, m.GetString()) : -1;
        if (mode < 0 || Int(s, "t") is not (0 or 1) || Int(s, "o") is not (0 or 1) || Int(s, "w") is not (-1 or 0 or 1)
            || Int(s, "r") is not int r || r is < 0 or >= 1 << 16 || Int(s, "a") is not int a || a is < 0 or >= 1 << 16) return null;
        if (!s.TryGetProperty("g", out var g) || g.ValueKind != JsonValueKind.Array || g.GetArrayLength() != 2) return null;
        var groups = g.EnumerateArray().Select(v => v.ValueKind == JsonValueKind.Number && v.TryGetInt32(out int n) && n is >= 0 and <= 2 ? n : -1).ToArray();
        if (groups.Contains(-1) || !s.TryGetProperty("p", out var p) || p.ValueKind != JsonValueKind.Array || p.GetArrayLength() != 32) return null;
        var spots = p.EnumerateArray().Select(v => v.ValueKind == JsonValueKind.Number && v.TryGetInt32(out int n) && Math.Abs(n) < 5000 ? n : int.MinValue).ToArray();
        if (spots.Contains(int.MinValue) || !s.TryGetProperty("s", out var text) || text.ValueKind != JsonValueKind.String || text.GetString()!.Length >= 120) return null;
        return new("T", "", null, 1, ["", ""], q, mode, Int(s, "t")!.Value, groups, Int(s, "o") == 1, Int(s, "w")!.Value, r, a, spots,
            new string(text.GetString()!.Where(c => !char.IsControl(c)).ToArray()));
    }

    // src/choresync.js cleanGoal and main.js ghosts.onChores: the room's list after our `hi`, or another player's goal.
    void ReceiveChore(JsonElement m)
    {
        if (!m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        static string Text(JsonElement v) => v.ValueKind == JsonValueKind.String ? v.GetString()! : "";
        void Note(JsonElement d, JsonElement i, JsonElement g, bool mine, JsonElement name)
        {
            string day = Text(d), chore = Text(i), goal = Text(g);
            if (!ChoreDay.IsMatch(day) || !ChoreId.IsMatch(chore) || !ChoreId.IsMatch(goal)) return;
            string who = new string(Text(name).Where(c => !char.IsControl(c)).Take(ChoreName).ToArray());
            string key = $"{day}|{chore}|{goal}";
            if (chores.TryGetValue(key, out var known))
            {
                if (known.Mine || !mine) return; // (already told: a goal is noted once; only "it was ours" adds anything)
                chores[key] = new(true, "", ++choreRevision);
                return;
            }
            if (chores.Count >= MaxChores) return;
            chores[key] = new(mine, mine ? "" : who, ++choreRevision);
        }
        if (k.GetString() == "L" && m.TryGetProperty("rows", out var rows) && rows.ValueKind == JsonValueKind.Array)
        {
            foreach (var r in rows.EnumerateArray().Take(MaxChores))
                if (r.ValueKind == JsonValueKind.Array && r.GetArrayLength() >= 3)
                    Note(r[0], r[1], r[2], r.GetArrayLength() >= 4 && r[3].ValueKind == JsonValueKind.Number && r[3].TryGetInt32(out int mine) && mine == 1,
                        r.GetArrayLength() >= 5 ? r[4] : default);
        }
        else if (k.GetString() == "g")
            Note(m.TryGetProperty("d", out var d) ? d : default, m.TryGetProperty("i", out var i) ? i : default,
                m.TryGetProperty("g", out var g) ? g : default, false, m.TryGetProperty("n", out var n) ? n : default);
    }

    // src/lifeshare.js LifeParts.receive: `lx a` lists what the room has after the welcome; `lx <part>` is another's word.
    void ReceivePart(JsonElement m)
    {
        if (!m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        if (k.GetString() == "a")
        {
            var words = Parts.ToDictionary(p => p.Part, _ => (string[]?)null);
            if (m.TryGetProperty("p", out var list) && list.ValueKind == JsonValueKind.Array)
                foreach (var row in list.EnumerateArray())
                    if (row.ValueKind == JsonValueKind.Array && row.GetArrayLength() == 2 && row[0].ValueKind == JsonValueKind.String &&
                        words.ContainsKey(row[0].GetString()!) && row[1].ValueKind == JsonValueKind.String)
                        words[row[0].GetString()!] = Plants(row[1].GetString()!) ?? words[row[0].GetString()!];
            partsLive = true;
            partsWelcomes++;
            foreach (var (name, word) in words) parts[name] = (word, parts[name].Revision + 1);
        }
        else if (partsLive && parts.ContainsKey(k.GetString()!) && m.TryGetProperty("d", out var d) && d.ValueKind == JsonValueKind.String &&
                 Plants(d.GetString()!) is { } ids)
        {
            parts[k.GetString()!] = (ids, parts[k.GetString()!].Revision + 1);
        }
    }

    // The part's JSON text: a list of ids (src/watering.js / src/bedcare.js save); what is no id is dropped, as the web's load does.
    static string[]? Plants(string d)
    {
        try
        {
            using var list = JsonDocument.Parse(d);
            if (list.RootElement.ValueKind != JsonValueKind.Array) return null;
            return list.RootElement.EnumerateArray().Where(v => v.ValueKind == JsonValueKind.String).Select(v => v.GetString()!)
                .Where(id => PlantId.IsMatch(id)).Distinct(StringComparer.Ordinal).Take(MaxPlants).ToArray();
        }
        catch (JsonException) { return null; }
    }

    internal void Receive(string kind, JsonElement m, Func<string, string> peerName)
    {
        static int? Number(JsonElement obj, string key) => obj.TryGetProperty(key, out var p) && p.ValueKind == JsonValueKind.Number && p.TryGetInt32(out int n) ? n : null;
        static string Text(JsonElement obj, string key, int limit) => obj.TryGetProperty(key, out var p) && p.ValueKind == JsonValueKind.String
            ? new string(p.GetString()!.Where(c => !char.IsControl(c)).Take(limit).ToArray()) : "";
        string id = Text(m, "i", 80);
        switch (kind)
        {
            case "w":
                Reset();
                roomId = id;
                welcomes++;
                scooters.Welcome(m);
                if (m.TryGetProperty("target", out var board)) target.Receive(board, welcomes, true);
                conversationCapability = m.TryGetProperty("conversation", out var talk) && talk.ValueKind == JsonValueKind.Object
                    ? Number(talk, "v") ?? 0 : 0;
                if (m.TryGetProperty("c", out var config) && config.ValueKind == JsonValueKind.Object)
                    maxLife = Number(config, "lives") ?? -1;
                life = Number(m, "l") ?? -1;
                if (m.TryGetProperty("doors", out var list) && list.ValueKind == JsonValueKind.Array)
                    foreach (var row in list.EnumerateArray())
                        if (row.ValueKind == JsonValueKind.Array && row.GetArrayLength() == 2 && row[0].ValueKind == JsonValueKind.String &&
                            row[1].ValueKind == JsonValueKind.Number && row[1].TryGetInt32(out int o) && o == 1 && Door(row[0].GetString()!))
                            doors.Add(row[0].GetString()!);
                if (m.TryGetProperty("things", out var held) && held.ValueKind == JsonValueKind.Array)
                    foreach (var row in held.EnumerateArray().Take(400))
                        if (row.ValueKind == JsonValueKind.Array && row.GetArrayLength() >= 3)
                            Remember(row[0], row[1], row[2], 0, row.GetArrayLength() >= 5 ? row[3] : default, row.GetArrayLength() >= 5 ? row[4] : default,
                                row.GetArrayLength() >= 6 ? row[5] : default, false);
                break;
            case "th":
                ReceiveThing(m);
                break;
            case "li":
                waste.Receive(m, roomId);
                kitchen.Receive(m); // #2341
                break;
            case "lm":
                mess.Receive(m);
                break;
            case "lx":
                ReceivePart(m);
                break;
            case "ch":
                ReceiveChore(m);
                break;
            case "pool":
                ReceivePool(m);
                break;
            case "dr" when Door(id) && Number(m, "o") is 0 or 1:
                bool changed = Number(m, "o") == 1 ? doors.Add(id) : doors.Remove(id);
                if (changed) Reach(Text(m, "by", 16), "door", id);
                doorRevision++;
                break;
            case "x": typing.Remove(id); break;
            case "m" when id.Length > 0:
                typing.Remove(id);
                string text = Clean(Text(m, "m", 512));
                if (text.Length > 0) Add("m", id, Text(m, "n", 20), text);
                break;
            case "mx": Add("mx"); break;
            case "c" when id.Length > 0 && Number(m, "k") is int line && line is >= 0 and < ToastPhrases:
                if (m.TryGetProperty("b", out var back) && back.ValueKind != JsonValueKind.True) break;
                Add("toast", id, (line < ToastLines ? line : 0).ToString(CultureInfo.InvariantCulture),
                    back.ValueKind == JsonValueKind.True ? "1" : "0");
                break;
            // #2996: another player's BIO reaction (src/ghosts.js { t: 'rx' }: startReact, onReact's line)
            case "rx" when id.Length is > 0 and <= 80 && Number(m, "k") is int rk && rk >= 0 && rk < Reactions:
                Add("rx", id, rk.ToString(CultureInfo.InvariantCulture)); break;
            case "snd" when id.Length is > 0 and <= 80 && m.TryGetProperty("k", out var sk) && sk.ValueKind == JsonValueKind.String
                && SoundKinds.Contains(sk.GetString()):
                Add("snd", id, sk.GetString()!); break;
            // #2672: another player's plain greeting (src/ghosts.js: their figure waves, onGreet says the line). An accepted
            // embrace carries a receipt (id, at) and stays out until the game shows hugs.
            case "g" when id.Length > 0 && !m.TryGetProperty("id", out _) && Number(m, "k") is int k && k >= 0 && k < GreetPhrases
                && Text(m, "to", 17) is { } to && GreetTarget(to):
                Add("g", id, to, k.ToString(CultureInfo.InvariantCulture)); break;
            // #2672: the room's accepted hug (src/ghosts.js startHug): its receipt id, the hugger and the hugged; #2995 the
            // accepted kiss (startKiss) the same way as `kiss`
            case "g" when id.Length > 0 && Number(m, "k") is HugPhrase or KissPhrase && Text(m, "id", 81) is { Length: > 0 and <= 80 } receipt
                && m.TryGetProperty("at", out var at) && at.ValueKind == JsonValueKind.Number && Text(m, "to", 17) is { } hugged && GreetTarget(hugged):
                Add(Number(m, "k") == KissPhrase ? "kiss" : "hug", id, hugged, receipt); break;
            // #2672: a conversation line (src/conversation.js receive): `cv from to id kind ttl ref`, or `cvx ref` when the room
            // says the line we answered is no longer there (why: 'context')
            case "cv" when Number(m, "v") == ConversationVersion && Text(m, "why", 16) == "context":
                Add("cvx", Text(m, "r", 81)); break;
            case "cv" when Number(m, "v") == ConversationVersion && Text(m, "k", 24) is { } line && ConversationLines.Contains(line)
                && id.Length is > 0 and <= 16 && Text(m, "to", 17) is { } heard && GreetTarget(heard) && Text(m, "id", 81) is { Length: > 0 and <= 80 } said:
                int ttl = Number(m, "ttl") is int t && t > 0 ? t : 0;
                Add("cv", id, heard, said, line, ttl.ToString(CultureInfo.InvariantCulture), Text(m, "r", 81)); break;
            case "k" when id.Length > 0 && m.TryGetProperty("on", out var on) && on.ValueKind is JsonValueKind.True or JsonValueKind.False:
                string name = peerName(id);
                if (on.GetBoolean()) typing[id] = (name.Length > 0 ? name : "Anonym", Environment.TickCount64 + 15_000); // CHAT.typingStale
                else typing.Remove(id);
                Add("k", id, name, on.GetBoolean() ? "1" : "0"); break;
            // #2715: another armed player's Nerf dart (src/combat.js remote), and the room's word that our dart hit
            // (#3079: any weapon's shot and hit; the weapon is one more field after a Nerf row's)
            case "sk": scooters.Receive(m); break; // #3473
            case "tg": target.Receive(m, welcomes, false); break;
            case "a" when NerfShot.Remote(m) is { } dart && id.Length > 0:
                Add("a", [id, .. dart]); break;
            case "hit" when NerfShot.Hit(m, maxLife) is { } hit:
                struck[hit[0]] = Environment.TickCount64;
                Add("hit", hit); break;
            case "life" when Number(m, "l") is int l && l >= 0 && l <= maxLife:
                life = l; break;
            case "fall": case "hurt":
                if (Number(m, "l") is int left && left >= 0 && left <= maxLife && m.TryGetProperty("dead", out var dead)
                    && dead.ValueKind is JsonValueKind.True or JsonValueKind.False) {
                    life = dead.GetBoolean() ? maxLife : left;
                    string[] row = [(Number(m, "id") ?? 0).ToString(CultureInfo.InvariantCulture),
                        left.ToString(CultureInfo.InvariantCulture), dead.GetBoolean() ? "1" : "0"];
                    // #2348: a hurt names the shooter and a head hit (cloudflare/players.js { t: 'hurt', by, head }), for our
                    // own flinch (src/avatarhit.js flinchSelf); an older room's hurt without them gives "" and "0"
                    if (kind == "hurt")
                    {
                        string shooter = Text(m, "by", 17);
                        row = [.. row, shooter.Length <= 16 ? shooter : "",
                            m.TryGetProperty("head", out var head) && head.ValueKind == JsonValueKind.True ? "1" : "0"];
                    }
                    Add(kind, row);
                }
                break;
        }
        if (kind is "w" or "bl") boule.Receive(kind, m, Add); // #2681 (after the welcome's Reset)
        football.Receive(kind, m); // #2684
        if (kind is "w" or "cinema") homeTv.Receive(kind, m, Add); // #2688 (after the welcome's Reset)
        if (kind is "w" or "cinema") cinema.Receive(kind, m, Add); // #2678 (after the welcome's Reset)
        if (kind is "w" or "cinema" or "scr") computers.Receive(kind, m, Add); // #2691
        if (kind is "w" or "pc") picnic.Receive(kind, m, Add); // #2700 (after the welcome's Reset)
        if (kind is "w" or "mus") dj.Receive(kind, m); // #2690 (after the welcome's Reset)
        if (kind is "w" or "df") fish.Receive(kind, m, Add); // #2698 (after the welcome's Reset)
        if (kind is "w" or "gf") Graffiti.Receive(kind, m); // #2992
        if (kind is "w" or "sq") Squirrels.Receive(kind, m); // #2946 (after the welcome's Reset)
        if (kind is "w" or "pk") Paddock.Receive(kind, m); // #2962 (after the welcome's Reset)
        if (kind is "w" or "rf") RiverFish.Receive(kind, m); // #2965 (after the welcome's Reset)
    }

    // src/thingsync.js cleanThingState: a broadcast, or our refused request with the room's state.
    void ReceiveThing(JsonElement m)
    {
        bool refused = m.TryGetProperty("no", out var no) && no.ValueKind == JsonValueKind.String;
        double at = m.TryGetProperty("at", out var a) && a.ValueKind == JsonValueKind.Number && a.TryGetDouble(out double t) && double.IsFinite(t) ? t : 0;
        string thing = m.TryGetProperty("i", out var i) && i.ValueKind == JsonValueKind.String ? i.GetString()! : "";
        var old = things.GetValueOrDefault(thing);
        Remember(i, m.TryGetProperty("m", out var mode) ? mode : default,
            m.TryGetProperty("by", out var by) ? by : default, at, m.TryGetProperty("p", out var p) ? p : default,
            m.TryGetProperty("q", out var q) ? q : default,
            m.TryGetProperty("d", out var data) ? data : default, refused,
            m.TryGetProperty("x", out var x) && x.ValueKind == JsonValueKind.Number && x.TryGetInt32(out int used) && used == 1);
        // #2348: where they reached: the new place of a thing put down, else where it lay, else its home (the game knows)
        if (refused || !things.TryGetValue(thing, out var now) || now.Rev == old?.Rev || now.Mode == "home") return;
        var lay = now.Mode == "world" ? now : old?.Mode == "world" ? old : null;
        if (lay?.Place != null && lay.Turn != null) Reach(now.By, "at", "", ThingSpace.UnrealPose(lay.Place, lay.Turn));
        else Reach(now.By, "thing", thing);
    }

    void Remember(JsonElement idValue, JsonElement modeValue, JsonElement byValue, double at, JsonElement place, JsonElement turn, JsonElement contents, bool refused,
        bool used = false)
    {
        if (idValue.ValueKind != JsonValueKind.String || modeValue.ValueKind != JsonValueKind.String) return;
        string id = idValue.GetString()!, mode = modeValue.GetString()!;
        if (!ThingId.IsMatch(id) || mode is not ("held" or "world" or "home")) return;
        string by = byValue.ValueKind == JsonValueKind.String ? new string(byValue.GetString()!.Where(c => !char.IsControl(c)).Take(16).ToArray()) : "";
        double[]? p = null, q = null;
        if (mode == "world")
        {
            p = Numbers(place, 3); q = Numbers(turn, 4);
            if (p == null || q == null) return;
        }
        if (!refused && things.TryGetValue(id, out var known) && at < known.At) return; // stale, as ThingLedger.receive
        if (things.Count >= 400 && !things.ContainsKey(id)) return;
        string? data = mode == "world" && contents.ValueKind == JsonValueKind.String ? contents.GetString() : null;
        things[id] = new(mode, by, at, p, q, ++thingRevision, refused, data != null && (CoffeeData(id, data) || CueSlot(id, data) || PopcornBites(id, data) || ChickenData(id, data) || GlassDrink(id, data) || FriesData(id, data) || FishData(id, data) || FruitData(id, data)) ? data : null,
            mode == "home" && used);
    }

    static double[]? Numbers(JsonElement list, int length)
    {
        if (list.ValueKind != JsonValueKind.Array || list.GetArrayLength() != length) return null;
        var values = new double[length];
        int k = 0;
        foreach (var item in list.EnumerateArray())
            if (item.ValueKind != JsonValueKind.Number || !item.TryGetDouble(out values[k]) || !double.IsFinite(values[k++])) return null;
        return values;
    }
}

// #2715: the web's shared Nerf darts (src/combat.js fire / remote / hit, cloudflare/players.js cleanShot and shot). The game
// offers `shared a nerf ox oy oz dx dy dz s to` in Unreal cm and axes (to: the id its dart met, or empty); the room gets
// { t: 'a', w: 'nerf', o, d, s, to? } in web metres, rounded as combat.js rounds the launch. Another armed player's dart
// comes back as an event row `seq a id ox oy oz dx dy dz s` (Unreal cm and axes), the room's accepted hit as
// `seq hit to l dead points head` (dead and head 1 / 0; points from the room's award, 0 from an older room).
// #3079: the same for the other weapons the game holds (PeerHeld.Weapons: saber, wand, rifle, ball, bow): `shared a w ...`
// with s 0 for those that do not fly on an arc (no `s` on the wire); their rows carry the weapon as one more field
// (`seq a id ox oy oz dx dy dz s w`, `seq hit to l dead points head w`), so a game from before #3079 skips them.
internal static class NerfShot
{
    static readonly CultureInfo C = CultureInfo.InvariantCulture;

    internal static string? Offer(string[] f)
    {
        if (f.Length != 11 || !PeerHeld.Weapons.Contains(f[2]) || f[10].Length > 16 || f[10].Any(char.IsControl)) return null;
        var v = new double[7];
        for (int i = 0; i < 7; i++)
            if (!double.TryParse(f[3 + i], NumberStyles.Float, C, out v[i]) || !double.IsFinite(v[i]) || Math.Abs(v[i]) > 1e7) return null;
        double[] o = [Math.Round(v[0] / 100, 2) + 0.0, Math.Round(v[2] / 100, 2) + 0.0, Math.Round(v[1] / 100, 2) + 0.0];
        double[] d = [Math.Round(v[3], 3) + 0.0, Math.Round(v[5], 3) + 0.0, Math.Round(v[4], 3) + 0.0];
        double len = Math.Sqrt(d.Sum(x => x * x));
        if (len < 0.9 || len > 1.1 || o.Any(x => Math.Abs(x) > 5000) || v[6] < 0 || v[6] > 60) return null;
        double speed = Math.Round(v[6], 2);
        var shot = new Dictionary<string, object> { ["t"] = "a", ["w"] = f[2], ["o"] = o, ["d"] = d };
        if (speed > 0) shot["s"] = speed;
        if (f[10].Length > 0) shot["to"] = f[10];
        return JsonSerializer.Serialize(shot);
    }

    static double[]? Triple(JsonElement m, string key, double limit)
    {
        if (!m.TryGetProperty(key, out var a) || a.ValueKind != JsonValueKind.Array || a.GetArrayLength() != 3) return null;
        var v = new double[3];
        for (int i = 0; i < 3; i++)
            if (a[i].ValueKind != JsonValueKind.Number || !a[i].TryGetDouble(out v[i]) || !double.IsFinite(v[i]) || Math.Abs(v[i]) > limit) return null;
        return v;
    }

    static string N(double x) => x.ToString("G9", C);

    static string? Weapon(JsonElement m) =>
        m.TryGetProperty("w", out var w) && w.ValueKind == JsonValueKind.String && w.GetString() is { } key && PeerHeld.Weapons.Contains(key) ? key : null;

    internal static string[]? Remote(JsonElement m)
    {
        if (Weapon(m) is not { } w) return null;
        if (Triple(m, "o", 5000) is not { } o || Triple(m, "d", 1.01) is not { } d) return null;
        double s = m.TryGetProperty("s", out var sp) && sp.ValueKind == JsonValueKind.Number && sp.TryGetDouble(out double sv) && double.IsFinite(sv) && sv >= 0 && sv <= 60 ? sv : 0;
        string[] row = [N(o[0] * 100), N(o[2] * 100), N(o[1] * 100), N(d[0]), N(d[2]), N(d[1]), N(s)];
        return w == PeerHeld.Nerf ? row : [.. row, w];
    }

    internal static string[]? Hit(JsonElement m, int maxLife)
    {
        if (Weapon(m) is not { } w) return null;
        if (!m.TryGetProperty("to", out var to) || to.ValueKind != JsonValueKind.String || to.GetString() is not { Length: > 0 and <= 16 } id
            || id.Any(char.IsControl)) return null;
        if (!m.TryGetProperty("l", out var l) || l.ValueKind != JsonValueKind.Number || !l.TryGetInt32(out int left) || left < 0
            || maxLife >= 0 && left > maxLife) return null;
        bool dead = m.TryGetProperty("dead", out var dd) && dd.ValueKind == JsonValueKind.True;
        bool head = m.TryGetProperty("head", out var hh) && hh.ValueKind == JsonValueKind.True;
        int points = m.TryGetProperty("award", out var a) && a.ValueKind == JsonValueKind.Object && a.TryGetProperty("points", out var pt)
            && pt.ValueKind == JsonValueKind.Number && pt.TryGetInt32(out int pv) && pv is > 0 and <= 1000 ? pv : 0;
        string[] row = [id, left.ToString(C), dead ? "1" : "0", points.ToString(C), head ? "1" : "0"];
        return w == PeerHeld.Nerf ? row : [.. row, w];
    }
}
