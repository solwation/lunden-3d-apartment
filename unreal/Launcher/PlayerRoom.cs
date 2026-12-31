using System.Globalization;
using System.Net.WebSockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// The local game sends feet in centimetres and control rotation in degrees. Only public presence fields go on /players.
// #2656: a twelfth row (empty, or "breed,coat,kitten" as 0/1) is the carried cat's look, the web's `cat` (src/ghostcat.js
// heldCatState); a game from before #2656 sends eleven rows.
// #2704: a thirteenth row (empty, or "b,<deg>" / "s,<deg>") is the ridden bicycle's or e-scooter's heading (Unreal yaw), the
// web's `bk` / `sc` (main.js state); a game from before #2704 sends eleven or twelve rows.
// #2698: a fourteenth row (empty, "r" while holding the fishing rod, or "r,x,y,z,bite" with the float on the water in
// Unreal cm) is the web's `hi: 'rod'` and `fb` [x, y, z, 0|1] (src/fishing.js wire); a game from before #2698 sends fewer.
// #2713: a fifteenth row (empty, or a held-thing category such as "flashlight") is the web's `hi` (src/heldcategory.js) for
// what is not the rod; a game from before #2713 sends fewer rows.
// #3002: a sixteenth row (empty, or "dx,dz,w") is the billiard cue while aiming at the table, the web's `cq` (src/billiards.js
// cueState: the table-local direction and the charge); a game from before #3002 sends fewer rows.
// #3232: optional row 17 is the jetpack (0 absent, 1 worn, 2 thrusting), the web's jp.
// #3233: optional row 18 is the suit (1 worn, 0 absent), the web's boolean sp.
// #3026: optional row 19 is the dance (1 floss, 2 Gangnam Style, 0 none), the web's dn.
// #3011: optional row 20 is the outdoor gym pose ("kind,phase" or empty), the web's gx.
// #3011: optional row 21 is the arm pump (0-1, or empty), the web's bp (src/gympump.js pumpWire: malformed clears it).
// #3233: optional row 22 is the air pose (1 flying, 2 swinging, 3 climbing, 0 or empty on the ground), the web's am.
internal sealed record PresenceFrame(string Name, string Message, string Look, string Posture, double[] Position, double Yaw, double Pitch, double HeadYaw, string Cat = "", string Ride = "", string Fishing = "", string Held = "", string Cue = "", int Jetpack = 0, bool Suit = false, int Dance = 0, PeerGym Gym = default, double Pump = 0, int Air = 0)
{
    internal bool ChangedFrom(PresenceFrame? previous)
    {
        if (previous == null || Name != previous.Name || Look != previous.Look || Posture != previous.Posture || Cat != previous.Cat
            || Fishing != previous.Fishing || Held != previous.Held || Cue != previous.Cue || Jetpack != previous.Jetpack || Suit != previous.Suit || Dance != previous.Dance || Gym != previous.Gym || Air != previous.Air)
            return true;
        if (Ride != previous.Ride && (Ride.Length == 0 || previous.Ride.Length == 0 || Ride[0] != previous.Ride[0] ||
            PeerRide.Turn(PeerRide.Heading(Ride), PeerRide.Heading(previous.Ride)) > 0.03))
            return true;
        double distanceSquared = Position.Zip(previous.Position, (a, b) => (a - b) * (a - b)).Sum();
        static double Turn(double a, double b) => Math.Abs(Math.IEEERemainder(a - b, 2 * Math.PI));
        return distanceSquared > 0.02 * 0.02 || Turn(Yaw, previous.Yaw) > 0.03
            || Turn(Pitch, previous.Pitch) > 0.03 || Turn(HeadYaw, previous.HeadYaw) > 0.03;
    }

    internal static PresenceFrame? Read(string body)
    {
        string[] f = body.Split('\n');
        if (f.Length is < 11 or > 22 || f[0] != "1" || f[9] is not ("0" or "1" or "2")) return null;
        int[]? cat = f.Length >= 12 ? HeldCat.Read(f[11]) : null;
        if (f.Length >= 12 && f[11].Length != 0 && cat == null) return null;
        string ride = f.Length >= 13 ? f[12] : "";
        string fishing = f.Length >= 14 ? f[13] : "";
        string held = f.Length >= 15 ? f[14] : "";
        string cueText = f.Length >= 16 ? f[15] : "";
        int jetpack = f.Length < 17 ? 0 : f[16] switch { "" or "0" => 0, "1" => 1, "2" => 2, _ => -1 };
        string suit = f.Length >= 18 ? f[17] : "";
        int dance = f.Length < 19 ? 0 : f[18] switch { "" or "0" => 0, "1" => 1, "2" => 2, _ => -1 };
        int air = f.Length < 22 ? 0 : f[21] switch { "" or "0" => 0, "1" => 1, "2" => 2, "3" => 3, _ => -1 };
        if (jetpack < 0 || dance < 0 || air < 0 || suit is not ("" or "0" or "1")) return null;
        PeerGym gym = default;
        if (f.Length >= 20 && f[19].Length > 0 && !PeerGym.Read(f[19], out gym)) return null;
        double pump = f.Length < 21 ? 0 : PeerPump.Read(f[20]);
        double[]? cue = cueText.Length == 0 ? null : PeerCue.Read(cueText);
        if (cueText.Length != 0 && cue == null) return null;
        if (held.Length != 0 && !PeerHeld.Categories.Contains(held) && !PeerHeld.Weapons.Contains(held)) return null;
        double[]? floatAt = null;
        if (fishing.Length != 0 && !PeerFloat.Read(fishing, out floatAt)) return null;
        double? rideYaw = ride.Length == 0 ? null : PeerRide.Read(ride);
        if (ride.Length != 0 && rideYaw == null) return null;
        string name = PresencePacket.DecodeName(f[1]).Trim(), look = f[2];
        if (name.Length > 20 || name.Any(char.IsControl) || look.Length > 100 ||
            look.Any(c => !char.IsAsciiLetterOrDigit(c)) || f[8] is not ("0" or "1")) return null;
        var v = new double[6];
        for (int i = 0; i < v.Length; i++)
            if (!double.TryParse(f[i == 5 ? 10 : i + 3], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) ||
                !double.IsFinite(v[i]) || Math.Abs(v[i]) > 1e7) return null;
        static double R(double x) => Math.Round(x, 3);
        double[] position = [R(v[0] / 100), R(v[2] / 100), R(v[1] / 100)];
        double yaw = R(Math.IEEERemainder(-90 - v[3], 360) * Math.PI / 180);
        double pitch = R(v[4] * Math.PI / 180);
        // remote-pose.js restState: the gym uses the apparatus heading and an independent gaze.
        // Old viewers see a lying pose for sit-ups and the bench press, standing for the rest.
        int pose = gym.Kind == 0 ? int.Parse(f[9], CultureInfo.InvariantCulture) : gym.Kind is 5 or 7 ? 2 : 0;
        bool crouched = gym.Kind == 0 && f[8] == "1";
        double headYaw = pose == 1 || (gym.Kind != 0 && pose != 2) ? R(-v[5] * Math.PI / 180) : 0;
        var state = new Dictionary<string, object>
        {
            ["p"] = position,
            ["r"] = yaw,
        };
        if (pose != 2) state["look"] = new[] { headYaw, pitch };
        if (crouched) state["c"] = true;
        if (pose != 0) state["pose"] = pose;
        if (gym.Kind != 0) state["gx"] = new[] { gym.Kind, gym.Phase };
        if (pump > 0) state["bp"] = pump; // ghosts.js: `...(p.bp ? { bp: p.bp } : {})`
        if (cat != null) state["cat"] = new object[] { cat[0], cat[1], cat[2] == 1 };
        // #2704: main.js `bk` (a bicycle) or `sc` (an e-scooter): the heading in the camera-yaw convention of `r`
        // #3486: `cr` (thrown off by a wall): the heading the body lies along, feet to head, in the riders' convention (cos, -sin)
        if (rideYaw is double heading)
            state[ride[0] switch { 'b' => "bk", 's' => "sc", _ => "cr" }] = R(Math.IEEERemainder((ride[0] == 'c' ? 0 : -90) - heading, 360) * Math.PI / 180);
        // #2698: src/heldcategory.js 'rod' and the float (fishing.js wire: metres, two decimals, bite 0 / 1)
        if (fishing.Length != 0) state["hi"] = "rod";
        else if (PeerHeld.Weapons.Contains(held)) state["h"] = held; // #2715, #3079: main.js `h`, the weapon: no `hi` beside it
        else if (held.Length != 0) state["hi"] = held; // #2713: main.js `hi`
        if (suit == "1") state["sp"] = true;
        if (jetpack != 0) state["jp"] = jetpack;
        if (dance != 0) state["dn"] = dance;
        if (air != 0) state["am"] = air; // #3233: main.js `am`
        if (cue != null) state["cq"] = cue; // #3002: main.js `cq` (players.js cleanCue keeps two decimals)
        if (floatAt != null) state["fb"] = new object[] { Math.Round(floatAt[0] / 100, 2) + 0.0, Math.Round(floatAt[2] / 100, 2) + 0.0, Math.Round(floatAt[1] / 100, 2) + 0.0, (int)floatAt[3] };
        int digits = look.TakeWhile(char.IsAsciiDigit).Count();
        if (digits > 0)
        {
            state["av"] = look[..digits];
            string extension = AvatarWire.Extension(look, digits);
            if (extension.Length != 0) state["ax"] = extension;
        }
        string json = JsonSerializer.Serialize(state);
        // Preserve movement even when the extra dimensions would push a
        // previously valid packet over the room limit.
        if (digits > 0 && Encoding.UTF8.GetByteCount(json) > 256)
        {
            if (digits == look.Length) state.Remove("ax");
            else state["ax"] = look[digits..];
            json = JsonSerializer.Serialize(state);
        }
        return Encoding.UTF8.GetByteCount(json) <= 256 ? new(name, json, look, (crouched ? "1" : "0") + pose, position, yaw, pitch, headYaw, cat == null ? "" : string.Join(',', cat), ride, fishing, held, cueText, jetpack, suit == "1", dance, gym, pump, air) : null;
    }
}

// #2656: the carried cat's look on the wire, src/ghostcat.js heldCatState: [breed, coat, kitten], the web's BREEDS and
// coat indices. The room (cloudflare/players.js) keeps only valid looks; the game shows "k" rows of breed, coat, 0/1.
internal static class HeldCat
{
    internal const string None = "-1\t-1\t0";

    internal static int[]? Read(string text)
    {
        string[] p = text.Split(',');
        if (p.Length != 3 || p[2] is not ("0" or "1")) return null;
        return int.TryParse(p[0], NumberStyles.None, CultureInfo.InvariantCulture, out int breed) && breed <= 99 &&
               int.TryParse(p[1], NumberStyles.None, CultureInfo.InvariantCulture, out int coat) && coat <= 99
            ? [breed, coat, p[2] == "1" ? 1 : 0] : null;
    }

    internal static string Row(JsonElement row) =>
        row.TryGetProperty("cat", out var c) && c.ValueKind == JsonValueKind.Array && c.GetArrayLength() == 3 &&
        c[0].ValueKind == JsonValueKind.Number && c[0].TryGetInt32(out int breed) && breed is >= 0 and <= 99 &&
        c[1].ValueKind == JsonValueKind.Number && c[1].TryGetInt32(out int coat) && coat is >= 0 and <= 99 &&
        c[2].ValueKind is JsonValueKind.True or JsonValueKind.False
            ? $"{breed}\t{coat}\t{(c[2].ValueKind == JsonValueKind.True ? 1 : 0)}" : None;
}

// #2713: what another player holds, the web's `hi` (src/heldcategory.js HELD_CATEGORIES, cleanHeldCategory; the room keeps
// only these keys, cloudflare/players.js cleanState). Every state carries it, so a state without it means an empty hand, as in
// src/ghosts.js Ghost.push. The game gets one "i" row per shown figure (id, the key or empty) and shows the flashlight.
internal static class PeerHeld
{
    internal static readonly HashSet<string> Categories = new(StringComparer.Ordinal) {
        "cup", "plate", "food", "bottle", "book", "paper", "tool", "plant", "cue", "box", "nut", "binoculars", "spray", "gift", "bag",
        "rod", "fish", "sharkfin", "mussel", "chicken", "drumstick", "fries", "popcorn", "fishfinger", "banana", "orange", "pear",
        "pan", "flashlight", "remote", "harpoon", "plush", "flashlightoff" }; // (#3052: the flashlight held but switched off)

    // #2715: a weapon travels as `h` (cloudflare/players.js COMBAT.weapons); the game shows a blaster for "nerf"
    internal const string Nerf = "nerf";
    // #3079: the weapons the game holds and shows (COMBAT.weapons); #3233: and 'web', the Spider-Man suit's empty-handed web
    internal static readonly HashSet<string> Weapons = new(StringComparer.Ordinal) { "saber", Nerf, "wand", "rifle", "ball", "bow", "web" };

    internal static string Row(JsonElement row) =>
        row.TryGetProperty("h", out var w) && w.ValueKind == JsonValueKind.String && w.GetString() is { } weapon && Weapons.Contains(weapon) ? weapon :
        row.TryGetProperty("hi", out var f) && f.ValueKind == JsonValueKind.String && f.GetString() is { } key && Categories.Contains(key) ? key : "";
}

// #2698: another player's fishing (src/fishing.js updateRemote): `fb` [x, y, z, bite] while their float is on the water and
// `hi: 'rod'` while they hold the rod. The game gets one "fl" row per shown figure: float 0 / 1, x y z (Unreal cm), bite 0 / 1,
// rod 0 / 1.
internal static class PeerFloat
{
    internal const string None = "0\t0\t0\t0\t0\t0";

    // The game's row: "r" or "r,x,y,z,bite" (Unreal cm, bite 0 / 1).
    internal static bool Read(string text, out double[]? at)
    {
        at = null;
        if (text == "r") return true;
        string[] f = text.Split(',');
        if (f.Length != 5 || f[0] != "r" || f[4] is not ("0" or "1")) return false;
        var v = new double[4];
        for (int i = 0; i < 3; i++)
            if (!double.TryParse(f[i + 1], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) || !double.IsFinite(v[i]) || Math.Abs(v[i]) > 500000) return false;
        v[3] = f[4] == "1" ? 1 : 0;
        at = v;
        return true;
    }

    // players.js cleanFloat: four finite numbers, the last 0 / 1; hi through cleanHeldCategory.
    internal static string Row(JsonElement row)
    {
        bool rod = row.TryGetProperty("hi", out var hi) && hi.ValueKind == JsonValueKind.String && hi.GetString() == "rod";
        if (!row.TryGetProperty("fb", out var fb) || fb.ValueKind != JsonValueKind.Array || fb.GetArrayLength() != 4
            || fb.EnumerateArray().Any(x => x.ValueKind != JsonValueKind.Number || !double.IsFinite(x.GetDouble())) || fb[3].GetDouble() is not (0 or 1))
            return rod ? "0\t0\t0\t0\t0\t1" : None;
        static string N(double v) => (Math.Round(v, 1) + 0.0).ToString("0.#", CultureInfo.InvariantCulture);
        return string.Join('\t', "1", N(fb[0].GetDouble() * 100), N(fb[2].GetDouble() * 100), N(fb[1].GetDouble() * 100),
            fb[3].GetDouble() == 1 ? "1" : "0", rod ? "1" : "0");
    }
}

// #3011: src/gymposewire.js. Compare the quantized pair so sub-hundredth changes that round
// to the same phase do not generate movement updates. Kind zero is the local clear marker only.
internal readonly record struct PeerGym(int Kind, double Phase)
{
    static PeerGym Clean(double kind, double phase) =>
        kind is >= 1 and <= 8 && kind == Math.Truncate(kind) && phase is >= 0 and <= 1
            ? new((int)kind, Math.Round(phase * 100, MidpointRounding.AwayFromZero) / 100 + 0.0) : default;

    internal static bool Read(string text, out PeerGym gym)
    {
        gym = default;
        string[] fields = text.Split(',');
        if (fields.Length != 2 || !int.TryParse(fields[0], NumberStyles.None, CultureInfo.InvariantCulture, out int kind)
            || !double.TryParse(fields[1], NumberStyles.Float, CultureInfo.InvariantCulture, out double phase)) return false;
        gym = Clean(kind, phase);
        return gym.Kind != 0;
    }

    internal static PeerGym FromState(JsonElement state) =>
        state.TryGetProperty("gx", out var gx) && gx.ValueKind == JsonValueKind.Array && gx.GetArrayLength() == 2 &&
        gx[0].ValueKind == JsonValueKind.Number && gx[1].ValueKind == JsonValueKind.Number
            ? Clean(gx[0].GetDouble(), gx[1].GetDouble()) : default;
}

// #3011: src/gympump.js pumpWire, the arm pump on the wire: hundredths in [0, 1]; missing, non-finite or malformed is 0.
// The game sends it at most four times a minute (pumpSampler); a change alone is sent without counting as movement.
internal static class PeerPump
{
    internal static double Clean(double value) =>
        double.IsFinite(value) ? Math.Round(Math.Clamp(value, 0, 1) * 100, MidpointRounding.AwayFromZero) / 100 + 0.0 : 0;

    internal static double Read(string text) =>
        double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out double value) ? Clean(value) : 0;

    internal static double FromState(JsonElement state) =>
        state.TryGetProperty("bp", out var bp) && bp.ValueKind == JsonValueKind.Number ? Clean(bp.GetDouble()) : 0;

    internal static string Text(double pump) => pump.ToString("0.##", CultureInfo.InvariantCulture);
}

// #3002: another player's billiard cue while they aim at the table (src/billiards.js cueState, players.js cleanCue): `cq`
// [dx, dz, w], the table-local direction (about unit length) and the charge 0..1 (0 = only aiming). The game gets one "cq" row
// per shown figure: shown 0 / 1, dx, dz, w; BP_LundenBilliards draws the cue (billiards.js updateRemoteCues).
internal static class PeerCue
{
    internal const string None = "0\t0\t0\t0";

    static string N(double v) => (Math.Round(v, 2) + 0.0).ToString("0.##", CultureInfo.InvariantCulture);

    static double[]? Clean(double dx, double dz, double w) =>
        double.IsFinite(dx) && double.IsFinite(dz) && double.IsFinite(w) && Math.Abs(dx) <= 1.01 && Math.Abs(dz) <= 1.01 &&
        Math.Abs(Math.Sqrt(dx * dx + dz * dz) - 1) < 0.1 && w is >= 0 and <= 1
            ? [Math.Round(dx, 2) + 0.0, Math.Round(dz, 2) + 0.0, Math.Round(w, 2) + 0.0] : null;

    // The game's row: "dx,dz,w" (the table-local direction and the charge)
    internal static double[]? Read(string text)
    {
        string[] f = text.Split(',');
        if (f.Length != 3) return null;
        var v = new double[3];
        for (int i = 0; i < 3; i++)
            if (!double.TryParse(f[i], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i])) return null;
        return Clean(v[0], v[1], v[2]);
    }

    internal static string Row(JsonElement row)
    {
        if (!row.TryGetProperty("cq", out var cq) || cq.ValueKind != JsonValueKind.Array || cq.GetArrayLength() != 3 ||
            cq.EnumerateArray().Any(x => x.ValueKind != JsonValueKind.Number) ||
            Clean(cq[0].GetDouble(), cq[1].GetDouble(), cq[2].GetDouble()) is not { } v) return None;
        return string.Join('\t', "1", N(v[0]), N(v[1]), N(v[2]));
    }
}

// #2704: the vehicle under another player (src/ghosts.js setBike / bikeAt): the web's `bk` (the bicycle's heading while
// riding, #1286) or `sc` (the e-scooter's, #2235; the room drops it when `bk` is present), in the camera-yaw convention of
// `r`. The vehicles themselves stay local to each client, as on the web: no seat is reserved and a parked bike is not moved.
// The game gets one "v" row per shown figure: kind (0 none, 1 bicycle, 2 e-scooter) and the heading as an Unreal yaw.
// #3486: kind 3 (the web's `cr`, #3474): thrown off by a wall and on the ground, with the heading from the feet to the head.
internal static class PeerRide
{
    internal const string None = "0\t0";

    internal static double Turn(double a, double b) => Math.Abs(Math.IEEERemainder(a - b, 360)) * Math.PI / 180;
    internal static double Heading(string ride) => PeerRide.Read(ride) ?? 0;

    // The game's row: "b,<deg>", "s,<deg>" or "c,<deg>" (Unreal yaw in degrees, finite).
    internal static double? Read(string text)
    {
        if (text.Length < 3 || text[0] is not ('b' or 's' or 'c') || text[1] != ',') return null;
        return double.TryParse(text[2..], NumberStyles.Float, CultureInfo.InvariantCulture, out double deg) &&
               double.IsFinite(deg) && Math.Abs(deg) <= 1e5 ? deg : null;
    }

    // ghosts.js push: `sc` counts only without `bk`; a heading is a finite number within 100 rad (the room's fin(m.bk, 100)).
    internal static string Row(JsonElement row)
    {
        static double? Wire(JsonElement row, string key) =>
            row.TryGetProperty(key, out var f) && f.ValueKind == JsonValueKind.Number && f.TryGetDouble(out double v) &&
            double.IsFinite(v) && Math.Abs(v) <= 100 ? v : null;
        if (Wire(row, "cr") is double lie)
            return "3\t" + (Math.IEEERemainder(-lie * 180 / Math.PI, 360) + 0.0).ToString("G15", CultureInfo.InvariantCulture);
        double? bike = Wire(row, "bk"), scooter = bike == null ? Wire(row, "sc") : null;
        if ((bike ?? scooter) is not double r) return None;
        double yaw = Math.IEEERemainder(-90 - r * 180 / Math.PI, 360);
        return (bike != null ? "1" : "2") + "\t" + yaw.ToString("G15", CultureInfo.InvariantCulture);
    }
}

// The other player's name tag (src/ghostbadge.js, src/ghosts.js refreshBadge): the public score always, the room's
// life value only in the existing armed-vs-armed encounter (#1025). A missing or invalid life value shows no life row;
// remote health is never inferred from a default maximum.
internal static class PeerBadge
{
    internal const long ScoreMax = 10_000_000; // src/config.js GHOSTS.scoreMax
    // #2715, #3079: the Windows player is armed while a weapon is in the hand (its frame's held row, PeerHeld.Weapons); unarmed it sees
    // no other player's life, exactly like an unarmed web player.
    internal const bool LocalArmed = false;

    internal static long Score(JsonElement row) =>
        row.TryGetProperty("score", out var f) && f.ValueKind == JsonValueKind.Number && f.TryGetDouble(out double v) && double.IsFinite(v)
            ? (long)Math.Min(ScoreMax, Math.Max(0, Math.Floor(v))) : 0;

    internal static int? Lives(JsonElement row) =>
        row.TryGetProperty("l", out var f) && f.ValueKind == JsonValueKind.Number && f.TryGetDouble(out double v) &&
        v >= 0 && v <= int.MaxValue && v == Math.Floor(v) ? (int)v : null;

    // toLocaleString('sv-SE'): a no-break space between thousands.
    static string Swedish(long n) => n.ToString("#,0", CultureInfo.InvariantCulture).Replace(',', '\u00A0');
    internal static string ScoreLine(long score) => Swedish(score) + " p";
    internal static string LifeLine(int? lives, bool localArmed, bool remoteArmed) =>
        localArmed && remoteArmed && lives is int n ? "\u2764 " + Swedish(n) : "";
}

// #2348: what onlookers need to see another player flinch and be knocked out (src/ghosts.js noteLives, src/avatarknock.js):
// the room's lives (-1 when the state carries none) and the nearest armed player to the figure within AVATAR_KNOCK.range
// (Ghosts.shooterFor: the other shown figures with a weapon, and ourselves while we hold one), as Unreal x, y in cm.
internal static class PeerLives
{
    internal const double RangeCm = 60 * 100; // src/config.js AVATAR_KNOCK.range (m)

    // `ours`: our place when the room said our shot hit `id` a moment ago (SharedRoom.Struck), the room's real shooter
    internal static double[]? Shooter(string id, double[] at, IEnumerable<KeyValuePair<string, RoomPeer>> others, double[]? own,
        double[]? ours = null)
    {
        if (ours != null) return ours;
        double[]? best = null;
        double nearest = RangeCm;
        void Offer(double[] p)
        {
            double d = Math.Sqrt((p[0] - at[0]) * (p[0] - at[0]) + (p[1] - at[1]) * (p[1] - at[1]));
            if (d < nearest) { nearest = d; best = p; }
        }
        foreach (var (other, p) in others)
            if (other != id && p.Armed && !p.Away && p.Position is { } where) Offer(where);
        if (own != null) Offer(own);
        return best;
    }

    // "lives \t x \t y": the shooter's fields are empty when there is none
    internal static string Row(int? lives, double[]? shooter) =>
        (lives ?? -1).ToString(CultureInfo.InvariantCulture) + "\t" + (shooter == null ? "\t" :
            shooter[0].ToString("0.#", CultureInfo.InvariantCulture) + "\t" + shooter[1].ToString("0.#", CultureInfo.InvariantCulture));
}

internal sealed record RoomPeer(string Name = "", string Appearance = "", double[]? Position = null,
    double Yaw = 0, double Pitch = 0, bool Crouched = false, bool Away = false, int Pose = 0, double HeadYaw = 0,
    long Score = 0, int? Lives = null, bool Armed = false, string Cat = HeldCat.None, string Ride = PeerRide.None, string Float = PeerFloat.None, string Held = "", string Cue = PeerCue.None, int Jetpack = 0, bool Suit = false, int Dance = 0, PeerGym Gym = default, double Pump = 0, int Air = 0)
{
    internal string Badge(bool localArmed = PeerBadge.LocalArmed) =>
        PeerBadge.LifeLine(Lives, localArmed, Armed) + "\t" + PeerBadge.ScoreLine(Score);

    internal RoomPeer Update(JsonElement row)
    {
        string Text(string key, string fallback) => row.TryGetProperty(key, out var f) && f.ValueKind == JsonValueKind.String
            ? new string((f.GetString() ?? "").Where(c => !char.IsControl(c)).Take(120).ToArray()) : fallback;
        string name = Text("n", Name);
        bool away = row.TryGetProperty("aw", out var aw) && aw.ValueKind == JsonValueKind.Number && aw.TryGetInt32(out int a) && a == 1;
        if (!row.TryGetProperty("p", out var pos) || pos.ValueKind != JsonValueKind.Array || pos.GetArrayLength() != 3 ||
            !row.TryGetProperty("r", out var rot) || !rot.TryGetDouble(out double r)) return this with { Name = name, Away = away };
        double[] p = pos.EnumerateArray().Select(k => k.GetDouble()).ToArray();
        bool hasLook = row.TryGetProperty("look", out var look) && look.ValueKind == JsonValueKind.Array && look.GetArrayLength() == 2;
        double pitch = hasLook ? look[1].GetDouble() * 180 / Math.PI : 0;
        double headYaw = hasLook ? -look[0].GetDouble() * 180 / Math.PI : 0;
        string appearance = row.TryGetProperty("av", out _) ? Text("av", "") + Text("ax", "") : Appearance;
        // Like the web's Ghost.push, every state carries its own score (0 when absent), life and weapon.
        bool armed = row.TryGetProperty("h", out var h) && h.ValueKind == JsonValueKind.String && h.GetString() is { Length: > 0 };
        int jetpack = row.TryGetProperty("jp", out var jp) && jp.ValueKind == JsonValueKind.Number &&
            jp.TryGetInt32(out int mode) && mode is 1 or 2 ? mode : 0;
        int dance = row.TryGetProperty("dn", out var dn) && dn.ValueKind == JsonValueKind.Number &&
            dn.TryGetInt32(out int kind) && kind is 1 or 2 ? kind : 0;
        int air = row.TryGetProperty("am", out var am) && am.ValueKind == JsonValueKind.Number &&
            am.TryGetInt32(out int pose3) && pose3 is 1 or 2 or 3 ? pose3 : 0; // #3233: src/ghosts.js airMode
        return new(name, appearance, [p[0] * 100, p[2] * 100, p[1] * 100], Math.IEEERemainder(-90 - r * 180 / Math.PI, 360), pitch,
            row.TryGetProperty("c", out var c) && c.ValueKind == JsonValueKind.True, away,
            row.TryGetProperty("pose", out var s) && s.ValueKind == JsonValueKind.Number && s.TryGetInt32(out int pose) ? pose : 0, headYaw,
            PeerBadge.Score(row), PeerBadge.Lives(row), armed, HeldCat.Row(row), PeerRide.Row(row), PeerFloat.Row(row), PeerHeld.Row(row), PeerCue.Row(row), jetpack,
            row.TryGetProperty("sp", out var sp) && sp.ValueKind == JsonValueKind.True, dance, PeerGym.FromState(row), PeerPump.FromState(row), air);
    }
}

// One game process, one opaque away token, one socket and one writer. A complete local snapshot makes repeated game ticks idempotent.
internal sealed class PlayerRoom(Uri endpoint, string capFile) : IAsyncDisposable
{
    readonly object gate = new();
    readonly Dictionary<string, RoomPeer> peers = [];
    readonly Queue<string> events = new();
    long eventNumber;
    // #2698: the drop journal's keys for our caught fish, kept in the launcher's user data (as keep.js keeps them)
    // #2992: and the shared spray paint's store (graffiti.json, the web's localStorage record) beside it
    readonly SharedRoom shared = new(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(capFile))!, "shared-fish-keys.json"),
        Path.Combine(Path.GetDirectoryName(Path.GetFullPath(capFile))!, "graffiti.json"));
    // #2695: the computer games' shared top lists (/games, SharedGames.cs), next to the room
    readonly SharedGames games = new(endpoint, Path.Combine(Path.GetDirectoryName(Path.GetFullPath(capFile))!, "game-boards-key.txt"));
    readonly RoomNotices notices = new();
    RoomClock? clock;

    internal string? NoticePacket()
    {
        lock (gate)
        {
            string? notice = ownId.Length != 0 && Active() != null ? notices.Read(Environment.TickCount64) : null;
            return notice == null ? null : PresencePacket.EncodeName(notice);
        }
    }

    internal string? ClockPacket() { lock (gate) return clock?.Packet(); }
    // #2992: every spray spot the game draws, connected or not (PlayerBridge graffiti.csv)
    internal string GraffitiPacket() { lock (gate) return shared.Graffiti.Packet(); }
    internal void OfferShared(string packet)
    {
        lock (gate)
        {
            if (ownId.Length == 0 || Active() is not { } now) return;
            if (packet.StartsWith("shared\tgame\t", StringComparison.Ordinal)) { games.Offer(packet.Split('\t'), now.Name, now.Look); return; } // #2695
            if (packet.Split('\t') is ["shared", "tm", var asked] && int.TryParse(asked, NumberStyles.None, CultureInfo.InvariantCulture, out int hour))
            { // #2837: the game sets the room's clock
                if (hour < 24 && clock is { } present && shared.Send(present.Set(hour, DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()))) changed = Environment.TickCount64;
                return;
            }
            if (packet.Split('\t') is ["shared", "mv-sync", var token, var request])
            {
                if (shared.NeedsVacuumResync(token, request))
                {
                    Interlocked.Increment(ref generation);
                    changed = Environment.TickCount64;
                    ClearPeers();
                }
                return;
            }
            if (shared.Offer(packet)) changed = Environment.TickCount64;
        }
    }
    // src/ghosts.js `first`: the smallest connection id in the room among those not away (ordinal, as JavaScript compares).
    internal static bool First(string own, IEnumerable<KeyValuePair<string, RoomPeer>> others) =>
        own.Length > 0 && !others.Any(p => !p.Value.Away && string.CompareOrdinal(p.Key, own) < 0);

    internal string Table(PresenceFrame? next)
    {
        lock (gate) {
            string snapshot = next == null ? "1\t" : Sync(next);
            // A welcome acknowledges the local player. Count active room members before they
            // send a position, while leaving away avatars out of the online total.
            int visitors = next == null || ownId.Length == 0 ? 0 : 1 + peers.Values.Count(peer => !peer.Away);
            string rows = shared.Snapshot(ownId, First(ownId, peers));
            if (ownId.Length > 0) foreach (string top in games.Rows()) rows += "\n" + top; // #2695
            return PresencePacket.Write(snapshot, Events(), rows, visitors);
        }
    }
    internal string Events() { lock (gate) return string.Join('\n', events); }

    // #2695: the messages of the last second (PLAYERS.perSecond = 6 a connection), and the most seen in any second
    const int PerSecond = 6;
    readonly Queue<long> sends = new();
    int busiest;
    internal int BusiestSecond { get { lock (gate) return busiest; } }
    // #3089: the last connection steps (tick ms), so a test that waits for a reconnect can say what happened instead
    readonly System.Collections.Concurrent.ConcurrentQueue<string> history = new();
    void Note(string what)
    {
        if (awayToken != null) what = what.Replace(awayToken, "[redacted]");
        history.Enqueue($"{Environment.TickCount64} {what}");
        while (history.Count > 32) history.TryDequeue(out _);
    }
    internal string History => string.Join(" | ", history);
    void Sent(long now)
    {
        lock (gate)
        {
            while (sends.TryPeek(out long at) && now - at >= 1000) sends.Dequeue();
            sends.Enqueue(now);
            busiest = Math.Max(busiest, sends.Count);
        }
    }
    bool Room(long now)
    {
        lock (gate)
        {
            while (sends.TryPeek(out long at) && now - at >= 1000) sends.Dequeue();
            return sends.Count < PerSecond;
        }
    }

    readonly CancellationTokenSource stop = new();
    readonly AwayReturn restart = new(Path.GetDirectoryName(Path.GetFullPath(capFile))!, endpoint);
    string? awayToken;
    (string name, long stamp)? confirmedAway;
    static readonly int[] RetrySeconds = [2, 5, 15, 30, 60, 300];
    PresenceFrame? frame;
    Task? pump;
    const int MissingGameMs = 3000;
    const int StillnessMs = 120000;
    long touched, changed, generation;
    string ownId = "";
    string cappedMonth = LoadCap(capFile);
    static string LoadCap(string file) { try { return File.ReadAllText(file).Trim(); } catch (IOException) { return ""; } catch (UnauthorizedAccessException) { return ""; } }
    static string Month => DateTime.UtcNow.ToString("yyyy-MM", CultureInfo.InvariantCulture);

    internal string Sync(PresenceFrame next)
    {
        lock (gate)
        {
            long now = Environment.TickCount64;
            if (frame != null && now - touched >= MissingGameMs) { generation++; Note($"game back after {now - touched} ms: g{generation}"); }
            if (now - touched >= MissingGameMs || next.ChangedFrom(frame)) {
                changed = now;
                frame = next;
            }
            // #3011: ghosts.js sends a new pump value like a score change: without resetting the stillness time
            else if (next.Pump != frame!.Pump) frame = next;
            touched = now;
            pump ??= Task.Run(Run);
            var result = new StringBuilder("1\t").Append(ownId);
            foreach (var (id, p) in peers)
            {
                if (p.Position is not { } xyz) continue;
                result.Append('\n').Append(id).Append('\t').Append(PresencePacket.EncodeName(p.Name)).Append('\t').Append(p.Appearance);
                foreach (double n in xyz.Append(p.Yaw).Append(p.Pitch))
                    result.Append('\t').Append(n.ToString("G15", CultureInfo.InvariantCulture));
                result.Append('\t').Append(p.Crouched ? '1' : '0').Append('\t').Append(p.Away ? '1' : '0').Append('\t').Append(p.Pose).Append('\t').Append(p.HeadYaw.ToString("G15", CultureInfo.InvariantCulture));
            }
            // #2720: one name-tag row per shown figure after all figure rows. Four fields, so a game from before
            // #2720 (which reads only twelve-field rows) skips it and keeps its name-only tag.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nb\t").Append(id).Append('\t').Append(p.Badge(PeerHeld.Weapons.Contains(next.Held)));
            // #2656: one carried-cat row per shown figure, five fields ("k", id, breed, coat, kitten; -1 for none), which a
            // game from before #2656 skips.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nk\t").Append(id).Append('\t').Append(p.Cat);
            // #2704: one ridden-vehicle row per shown figure, four fields ("v", id, kind, Unreal yaw), which a game from
            // before #2704 skips.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nv\t").Append(id).Append('\t').Append(p.Ride);
            // #2698: one fishing row per shown figure, eight fields ("fl", id, float, x, y, z, bite, rod), which a game from
            // before #2698 skips.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nfl\t").Append(id).Append('\t').Append(p.Float);
            // #2713: one held-thing row per shown figure, three fields ("i", id, the web's `hi` key or empty), which a game
            // from before #2713 skips.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\ni\t").Append(id).Append('\t').Append(p.Held);
            // #2348: one typing row per shown figure, three fields ("ty", id, 1 while their "skriver…" is on), which a game
            // from before #2348 skips.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nty\t").Append(id).Append('\t').Append(shared.Typing(id) ? '1' : '0');
            // #2348: a shown figure's reach while it is new, eight fields ("rc", id, sequence, kind, key, x, y, z).
            foreach (var (id, p) in peers)
                if (p.Position != null && shared.Reaching(id) is { } reach) result.Append("\nrc\t").Append(id).Append('\t').Append(reach);
            // #3002: one billiard-cue row per shown figure, six fields ("cq", id, shown, dx, dz, w), which a game from before
            // #3002 skips.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\ncq\t").Append(id).Append('\t').Append(p.Cue);
            // #3232: mode zero clears a previously visible pack. Older games ignore this three-field row.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\njp\t").Append(id).Append('\t').Append(p.Jetpack);
            // #3233: missing sp on the next state clears a previously worn suit.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nsp\t").Append(id).Append('\t').Append(p.Suit ? '1' : '0');
            // #3026: missing dn on the next state ends the dance.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\ndn\t").Append(id).Append('\t').Append(p.Dance);
            // #3011: all shown peers, including a zero pair when a state no longer carries gx.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\ngx\t").Append(id).Append('\t').Append(p.Gym.Kind).Append('\t')
                    .Append(p.Gym.Phase.ToString("0.##", CultureInfo.InvariantCulture));
            // #3011: the arm pump of every shown peer ("bp", id, 0-1 in hundredths), 0 when a state no longer carries bp.
            // Older games ignore this three-field row.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nbp\t").Append(id).Append('\t').Append(PeerPump.Text(p.Pump));
            // #3233: the air pose of every shown peer ("am", id, 0-3), 0 when a state no longer carries am. Older games ignore it.
            foreach (var (id, p) in peers)
                if (p.Position != null) result.Append("\nam\t").Append(id).Append('\t').Append(p.Air);
            // #2348: the lives and the nearest armed player of every shown figure ("lv", id, lives or -1, x, y), so the game
            // sees a hit (the lives drop) and a knockout (they rise with a teleport); ourselves when the room just said our
            // shot hit it. Older games ignore this five-field row.
            double[] here = [next.Position[0] * 100, next.Position[2] * 100];
            double[]? own = PeerHeld.Weapons.Contains(next.Held) ? here : null;
            foreach (var (id, p) in peers)
                if (p.Position is { } at) result.Append("\nlv\t").Append(id).Append('\t')
                    .Append(PeerLives.Row(p.Lives, PeerLives.Shooter(id, at, peers, own, shared.Struck(id) ? here : null)));
            return result.ToString();
        }
    }

    internal void Away()
    {
        lock (gate)
        {
            if (frame != null) generation++;
            frame = null;
            ClearPeers();
        }
    }
    PresenceFrame? Active() { lock (gate) return Environment.TickCount64 - touched < MissingGameMs && Environment.TickCount64 - changed < StillnessMs ? frame : null; }
    void ClearPeers() { lock (gate) { peers.Clear(); events.Clear(); shared.Reset(); notices.Reset(); ownId = ""; } }

    internal static string EventPayload(JsonElement message)
    {
        // Only the co-presence fields are exposed. The room's welcome contains other gameplay
        // state as well; the local roster already represents its initial players.
        var exposed = new Dictionary<string, JsonElement>();
        foreach (var property in message.EnumerateObject())
            if (property.Name is "t" or "i" or "n" or "p" or "r" or "look" or "av" or "ax" or "c" or "pose" or "aw")
                exposed[property.Name] = property.Value;
        return JsonSerializer.Serialize(exposed)
            .Replace(@"\\", @"\u005C").Replace(@"\n", @"\u000A").Replace(@"\r", @"\u000D").Replace(@"\t", @"\u0009");
    }

    void Received(string text, long connectionGeneration)
    {
        // Other game features share this socket and some have their own text framing.
        if (!text.StartsWith('{')) return;
        using var data = JsonDocument.Parse(text);
        var m = data.RootElement;
        if (m.ValueKind != JsonValueKind.Object || !m.TryGetProperty("t", out var tag) || tag.ValueKind != JsonValueKind.String) return;
        string kind = tag.GetString()!;
        lock (gate)
        {
            if (frame == null || generation != connectionGeneration) { if (kind == "w") Note($"welcome for g{connectionGeneration} ignored (now g{generation})"); return; }
            if (kind == "w" && (!m.TryGetProperty("i", out var own) || own.ValueKind != JsonValueKind.String ||
                own.GetString() is not { Length: > 0 and <= 80 } idValue || idValue.Any(char.IsControl))) return;
            if (kind == "w")
            {
                // A fresh welcome reanchors even the same revision after time spent away.
                if (!m.TryGetProperty("tm", out var anchor))
                    clock = null; // Legacy rooms have no authority for the Windows clock.
                else if (RoomClock.Read(anchor, DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()) is { } welcomeClock)
                    clock = welcomeClock;
            }
            else if (kind == "tm" && ownId.Length != 0 && !m.TryGetProperty("why", out _) &&
                     RoomClock.Read(m, DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()) is { } sample &&
                     (clock == null || sample.Revision > clock.Value.Revision))
                clock = sample;
            shared.Receive(kind, m, i => peers.TryGetValue(i, out var peer) ? peer.Name : "");
            if (!m.TryGetProperty("i", out var key) || key.ValueKind != JsonValueKind.String) return;
            string id = key.GetString()!;
            if (id.Length > 80 || id.Any(char.IsControl)) return;
            void Upsert(string k, JsonElement row)
            {
                if (k.Length is 0 or > 80 || k.Any(char.IsControl) || k == ownId || (!peers.ContainsKey(k) && peers.Count >= 30)) return;
                peers[k] = (peers.GetValueOrDefault(k) ?? new RoomPeer()).Update(row);
            }
            if (kind is not ("w" or "j" or "s" or "x")) return;
            if (kind == "w") events.Clear();
            if (events.Count == 64) events.Dequeue();
            string json = EventPayload(m);
            events.Enqueue($"{++eventNumber}\t{kind}\t{id}\t{json}");
            switch (kind)
            {
                case "w":
                    peers.Clear(); notices.Reset(); ownId = id; Note($"welcome {id} g{connectionGeneration}");
                    if (m.TryGetProperty("ps", out var list) && list.ValueKind == JsonValueKind.Array)
                        foreach (var row in list.EnumerateArray())
                            if (row.TryGetProperty("i", out var i) && i.ValueKind == JsonValueKind.String) Upsert(i.GetString()!, row);
                    break;
                case "s":
                    Upsert(id, m);
                    break;
                case "j":
                    bool known = peers.ContainsKey(id);
                    Upsert(id, m);
                    if (!known && ownId.Length != 0 && id != ownId && peers.TryGetValue(id, out var arrival))
                        notices.Joined(arrival.Name, Environment.TickCount64);
                    break;
                case "x":
                    if (peers.Remove(id, out var departure) && ownId.Length != 0 && id != ownId)
                    {
                        bool confirmed = m.TryGetProperty("aw", out var aw) && aw.ValueKind == JsonValueKind.Number &&
                                         aw.TryGetInt32(out int away) && away == 1;
                        notices.Left(departure.Name, confirmed, Environment.TickCount64);
                    }
                    break;
            }
        }
    }

    async Task<int> ReadSocket(ClientWebSocket ws, long connectionGeneration, CancellationToken ct)
    {
        var buffer = new byte[4096];
        using var packet = new MemoryStream();
        bool skipMessage = false;
        while (!ct.IsCancellationRequested)
        {
            var r = await ws.ReceiveAsync(new ArraySegment<byte>(buffer), ct);
            if (r.MessageType == WebSocketMessageType.Close) return (int?)r.CloseStatus ?? 1000;
            if (r.MessageType != WebSocketMessageType.Text || packet.Length + r.Count > 128 * 1024) skipMessage = true;
            if (!skipMessage) packet.Write(buffer, 0, r.Count);
            if (!r.EndOfMessage) continue;
            if (!skipMessage) Received(Encoding.UTF8.GetString(packet.GetBuffer(), 0, (int)packet.Length), connectionGeneration);
            skipMessage = false;
            packet.SetLength(0);
        }
        return 1000;
    }

    async Task<int> Connect(PresenceFrame first, long startingGeneration, CancellationToken ct)
    {
        using var ws = new ClientWebSocket();
        using var session = CancellationTokenSource.CreateLinkedTokenSource(ct);
        session.CancelAfter(TimeSpan.FromSeconds(10));
        confirmedAway = null;
        awayToken ??= restart.Take(first.Name, DateTimeOffset.UtcNow.ToUnixTimeMilliseconds())
            ?? Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(12));
        var uri = new UriBuilder(endpoint) { Query = "n=" + Uri.EscapeDataString(first.Name) + "&a=" + awayToken };
        await ws.ConnectAsync(uri.Uri, session.Token);
        session.CancelAfter(Timeout.Infinite);
        Task<int> receiver = ReadSocket(ws, startingGeneration, session.Token);
        try
        {
            string? last = null;
            long lastWrite = 0;
            bool needsRepeat = false;
            while (!receiver.IsCompleted)
            {
                var current = Active();
                if (current == null || Interlocked.Read(ref generation) != startingGeneration || current.Name != first.Name)
                {
                    Note(current == null ? "game missing: away close" : $"g{Interlocked.Read(ref generation)} replaces g{startingGeneration}: close");
                    using var closing = CancellationTokenSource.CreateLinkedTokenSource(ct);
                    closing.CancelAfter(TimeSpan.FromSeconds(2));
                    int code = current?.Name == first.Name || current == null ? 4100 : 1000;
                    long stamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                    await ws.CloseOutputAsync((WebSocketCloseStatus)code, "", closing.Token);
                    int reply = await receiver.WaitAsync(closing.Token);
                    if (code == 4100 && reply == 4100 && last != null) confirmedAway = (first.Name, stamp);
                    return reply;
                }
                long now = Environment.TickCount64;
                bool fresh = current.Message != last;
                bool repeat = !fresh && needsRepeat && now - lastWrite >= 3000;
                string? outgoing = fresh || repeat ? current.Message : now - lastWrite >= 10000 ? "p" : null;
                if (outgoing != null)
                {
                    Sent(now);
                    await ws.SendAsync(Encoding.UTF8.GetBytes(outgoing).AsMemory(), WebSocketMessageType.Text, true, session.Token);
                    needsRepeat = fresh;
                    last = current.Message; lastWrite = now;
                }
                SharedRoom.Command? action;
                // #2691: a computer's game picture only in a round without a presence message (PLAYERS.perSecond), and only
                // while somebody else stands in that computer's room
                // #2695: never more than PLAYERS.perSecond messages in any second (the room drops the rest silently)
                lock (gate) action = generation == startingGeneration && Room(Environment.TickCount64) ? shared.Next(outgoing == null ? ownId : null,
                    station => peers.Values.Any(p => !p.Away && p.Position is { } at && SharedComputers.Viewer(station, at))) : null;
                if (action != null) {
                    Sent(Environment.TickCount64);
                    await ws.SendAsync(Encoding.UTF8.GetBytes(action.Json).AsMemory(), WebSocketMessageType.Text, true, session.Token);
                    if (action.LocalChat is { } line)
                        lock (gate) if (generation == startingGeneration && ownId.Length != 0) shared.Local(current.Name, line);
                }
                await Task.WhenAny(receiver, Task.Delay(210, ct));
                ct.ThrowIfCancellationRequested();
            }
            return await receiver;
        }
        finally
        {
            session.Cancel(); ws.Abort();
            try { await receiver; } catch (Exception e) when (e is WebSocketException or OperationCanceledException) { }
            ClearPeers();
        }
    }

    async Task Run()
    {
        int attempts = 0;
        var ct = stop.Token;
        try
        {
            while (!ct.IsCancellationRequested)
            {
                long version = Interlocked.Read(ref generation);
                var current = Active();
                if (current == null || cappedMonth == Month) { await Task.Delay(200, ct); continue; }
                int code = 0; long opened = Environment.TickCount64;
                Note($"connect g{version}");
                try { code = await Connect(current, version, ct); }
                catch (Exception e) when (e is WebSocketException or OperationCanceledException or IOException or JsonException or InvalidOperationException or FormatException)
                { ClearPeers(); Note($"{e.GetType().Name}: {e.Message}"); }
                if (ct.IsCancellationRequested) break;
                if (code == 4001)
                {
                    cappedMonth = Month;
                    try { File.WriteAllText(capFile, cappedMonth); } catch (IOException) { } catch (UnauthorizedAccessException) { }
                    continue;
                }
                if (code == 4100 || Environment.TickCount64 - opened > 30000) attempts = 0;
                int delay = code switch { 4100 => 0, 4003 => 600, 4029 => 60, _ => RetrySeconds[Math.Min(attempts++, RetrySeconds.Length - 1)] };
                Note($"closed {code} after {Environment.TickCount64 - opened} ms, next in {delay} s");
                await Task.Delay(TimeSpan.FromSeconds(delay), ct);
            }
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { }
        catch (Exception e) { Note($"pump stopped: {e.GetType().Name}: {e.Message}"); throw; } // (never reconnects again)
    }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        if (pump != null) await pump;
        if (confirmedAway is { } away && awayToken != null)
            restart.Save(away.name, awayToken, away.stamp, DateTimeOffset.UtcNow.ToUnixTimeMilliseconds());
        await games.DisposeAsync();
        lock (gate) shared.Graffiti.Flush(); // #2992 (as the web's pagehide save)
        stop.Dispose();
    }
}
