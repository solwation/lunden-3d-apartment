using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// #2965: the caught fish of Höje å (#1752/#1753: src/riverfishsync.js RiverFishSync, room cloudflare/riverfish.js RoomRiverFish,
// messages { t: 'rf', k }). The room keeps, in memory only, which fish were caught: fish `f` is gone until room time `u` and
// then comes back as its next life `b`. The Windows game plays a baked loop of every fish's first life (#2664), so it only
// takes the gone list: a fish caught by anybody is out of the river until it comes back (as the same baked fish).
//   - the game says whether its player is near the river (`shared rf 1|0`, RIVER_FISH.sync.enter/leave with hysteresis, decided
//     by the game); near and connected the launcher tells the room 'on' (again after a new welcome), otherwise 'off';
//   - a fish the Windows player caught (`shared rf c <id>`) is asked for as 'c' { f, b } in the life the room last named. The
//     room believes it only when the player stands within RIVER_FISH.sync.reach m of where the WEB's fish is, which the baked
//     loop need not match; the game hides its own catch anyway (as the web does solo), and an accepted one is gone for the
//     web players too;
//   - the room's 'L' (clock offset, gone list) and 'g' (one more catch) become one row:
//       rfg + Count x (seconds until the fish is back, 0 when it is in the river)
//   - #3343: the room's answer to a catch ('ok' / 'no' { f, b }) becomes `rf-verdict <seq> <fish> <1|0>`. A 'no' is a slip (0)
//     only while the room lists that fish as caught (somebody else had it first, the harpoon's "Fisken slet sig från
//     harpunen"); a 'no' for the reach check, which the baked loop need not pass, is believed (1), as the game always did.
// Separate shark state and catch receipt. The game still needs to draw the shark and request a catch.
internal sealed class SharedRiverFish
{
    internal const int Count = 18; // RIVER_FISH.count
    readonly (int Born, long Until)[] gone = new (int, long)[Count];
    readonly Queue<int> catches = new();
    bool wanted, on;
    long offset; // room ms - local ms (src/riverfishsync.js `offset`)
    internal Func<long> Clock = () => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(); // (tests)

    internal const int BodySeconds = 3600, BonesSeconds = 86400;
    sealed record Shark(long Window, long At, string Pose);
    Shark? shark;
    int? seed;
    bool testSchedule;
    string? cast;
    int sequence;
    long sentAt;
    string answer = "-";
    int verdictSeq, verdictFish;
    bool verdictOk;

    void LeaveRiver()
    {
        on = false;
        catches.Clear();
        seed = null;
        shark = null;
        cast = null;
        answer = "-";
    }

    internal void Reset()
    {
        LeaveRiver();
        Array.Clear(gone);
        offset = 0;
    }

    /// <summary>`shared rf 1|0` (near the river or not) or `shared rf c <id>` (our catch).</summary>
    internal bool Offer(string[] f)
    {
        if (f.Length == 3 && f[2] is "1" or "0") { wanted = f[2] == "1"; return true; }
        if (f.Length == 7 && f[2] == "sc" && on && wanted && seed != null && Status != "pending")
        {
            var v = new double[4];
            for (int j = 0; j < v.Length; j++)
                if (!double.TryParse(f[j + 3], NumberStyles.Float, CultureInfo.InvariantCulture, out v[j]) ||
                    !double.IsFinite(v[j]) || Math.Abs(v[j]) >= 1e6) return false;
            var p = ThingSpace.WebPlace(v[0], v[1], v[2]);
            double r = -(v[3] % 360) * Math.PI / 180;
            cast = JsonSerializer.Serialize(new { t = "rf", k = "sc", p, r });
            sequence = sequence == int.MaxValue ? 1 : sequence + 1;
            answer = "pending";
            return true;
        }
        if (f.Length == 4 && f[2] == "c" && int.TryParse(f[3], NumberStyles.None, CultureInfo.InvariantCulture, out int id) && id < Count)
        {
            if (on && catches.Count < 4) catches.Enqueue(id);
            return true;
        }
        return false;
    }

    /// <summary>The room's next river-fish message from us, if one is due.</summary>
    internal string? Next()
    {
        if (on && !wanted) { LeaveRiver(); return """{"t":"rf","k":"off"}"""; }
        if (wanted && !on) { on = true; return """{"t":"rf","k":"on"}"""; }
        if (on && cast is { } wire)
        {
            cast = null;
            sentAt = Clock();
            return wire;
        }
        if (on && catches.TryDequeue(out int id)) return JsonSerializer.Serialize(new { t = "rf", k = "c", f = id, b = Born(id) });
        return null;
    }

    long RoomMs => Clock() + offset;
    int Born(int id) => gone[id].Born;

    static bool Entry(JsonElement f, JsonElement b, JsonElement u, out int id, out int born, out long until)
    {
        id = born = 0; until = 0;
        return f.ValueKind == JsonValueKind.Number && f.TryGetInt32(out id) && id >= 0 && id < Count
            && b.ValueKind == JsonValueKind.Number && b.TryGetInt32(out born) && born >= 0 && born <= 1_000_000
            && u.ValueKind == JsonValueKind.Number && u.TryGetInt64(out until);
    }

    // The room silently rate-limits catches and sends no id with sok/sno. Allow just one pending cast.
    string Status => answer == "pending" && cast == null && Clock() - sentAt >= 3000 ? "timeout" : answer;

    static Shark? ReadShark(JsonElement m)
    {
        if (!m.TryGetProperty("sh", out var sh) || sh.ValueKind != JsonValueKind.Object ||
            !sh.TryGetProperty("w", out var w) || w.ValueKind != JsonValueKind.Number || !w.TryGetInt64(out long window) ||
            !sh.TryGetProperty("at", out var at) || at.ValueKind != JsonValueKind.Number || !at.TryGetInt64(out long time) ||
            time is < -100_000_000_000_000 or > 100_000_000_000_000 ||
            !sh.TryGetProperty("p", out var p) || p.ValueKind != JsonValueKind.Array || p.GetArrayLength() != 3 ||
            !sh.TryGetProperty("r", out var r) || r.ValueKind != JsonValueKind.Number || !r.TryGetDouble(out double turn) ||
            !double.IsFinite(turn) || Math.Abs(turn) > 10) return null;
        var v = new double[3];
        for (int i = 0; i < 3; i++)
            if (p[i].ValueKind != JsonValueKind.Number || !p[i].TryGetDouble(out v[i]) ||
                !double.IsFinite(v[i]) || Math.Abs(v[i]) > 1e4) return null;
        return new(window, time, FormattableString.Invariant($"{v[0]*100:0.##}\t{v[2]*100:0.##}\t{v[1]*100:0.##}\t{-turn*180/Math.PI:0.##}"));
    }

    internal void Receive(string kind, JsonElement m)
    {
        if (kind == "w") { Reset(); return; }
        if (kind != "rf" || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        switch (k.GetString())
        {
            case "ok" or "no" when m.TryGetProperty("f", out var vf) && vf.ValueKind == JsonValueKind.Number
                && vf.TryGetInt32(out int answered) && answered >= 0 && answered < Count:
                verdictSeq = verdictSeq == int.MaxValue ? 1 : verdictSeq + 1;
                verdictFish = answered;
                verdictOk = k.GetString() == "ok" || gone[answered].Until <= RoomMs;
                break;
            case "S" when on:
                if (ReadShark(m) is { } caught) shark = caught;
                break;
            case "sok" or "sno" when cast == null && Status == "pending":
                answer = k.GetString() == "sok" ? "ok" : "no";
                break;
            // #3284: the writer can send 'on' before the reader handles the welcome, which resets on.
            // L confirms that subscription. A duplicate 'on' would not get a second list from the room.
            case "L" when on || wanted:
                on = true;
                shark = ReadShark(m);
                seed = m.TryGetProperty("s", out var s) && s.ValueKind == JsonValueKind.Number && s.TryGetInt32(out int value) ? value : null;
                testSchedule = m.TryGetProperty("sk", out var sk) && sk.ValueKind == JsonValueKind.Number && sk.TryGetInt32(out int test) && test == 1;
                if (m.TryGetProperty("now", out var now) && now.ValueKind == JsonValueKind.Number && now.TryGetInt64(out long roomNow))
                    offset = roomNow - Clock();
                Array.Clear(gone);
                if (m.TryGetProperty("g", out var list) && list.ValueKind == JsonValueKind.Array)
                    foreach (var e in list.EnumerateArray())
                        if (e.ValueKind == JsonValueKind.Array && e.GetArrayLength() == 3 && Entry(e[0], e[1], e[2], out int id, out int born, out long until))
                            gone[id] = (born, until);
                break;
            case "g" when m.TryGetProperty("f", out var f) && m.TryGetProperty("b", out var b) && m.TryGetProperty("u", out var u)
                && Entry(f, b, u, out int fish, out int life, out long back):
                gone[fish] = (life, back);
                break;
        }
    }

    internal bool On => on;

    /// <summary>Seconds until fish `id` is back in the river (0: it is there).</summary>
    internal double Left(int id) => Math.Max(0, (gone[id].Until - RoomMs) / 1000.0);

    internal IEnumerable<string> Rows()
    {
        var cells = new List<string>(Count + 1) { "rfg" };
        for (int i = 0; i < Count; i++) cells.Add(Math.Round(Left(i), 1).ToString("0.#", CultureInfo.InvariantCulture));
        yield return string.Join('\t', cells);
        if (verdictSeq > 0) yield return FormattableString.Invariant($"rf-verdict\t{verdictSeq}\t{verdictFish}\t{(verdictOk ? 1 : 0)}");
        if (seed is not { } roomSeed) yield break;
        long ms = RoomMs;
        yield return FormattableString.Invariant($"rf-shark\t{roomSeed}\t{(testSchedule ? 1 : 0)}\t{ms}\t{sequence}\t{Status}");
        if (shark is { } rec && ms < rec.At + (BodySeconds + BonesSeconds) * 1000L)
        {
            string phase = ms < rec.At + BodySeconds * 1000L ? "body" : "bones";
            yield return FormattableString.Invariant($"rf-landed\t{rec.Window}\t{rec.At}\t{phase}\t{rec.Pose}");
        }
    }
}
