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
// The shark ('S', 'sc', 'sh') is not ported.
internal sealed class SharedRiverFish
{
    internal const int Count = 18; // RIVER_FISH.count
    readonly (int Born, long Until)[] gone = new (int, long)[Count];
    readonly Queue<int> catches = new();
    bool wanted, on;
    long offset; // room ms - local ms (src/riverfishsync.js `offset`)
    internal Func<long> Clock = () => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(); // (tests)

    internal void Reset()
    {
        on = false;
        Array.Clear(gone);
        catches.Clear();
        offset = 0;
    }

    /// <summary>`shared rf 1|0` (near the river or not) or `shared rf c <id>` (our catch).</summary>
    internal bool Offer(string[] f)
    {
        if (f.Length == 3 && f[2] is "1" or "0") { wanted = f[2] == "1"; return true; }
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
        if (on && !wanted) { on = false; catches.Clear(); return """{"t":"rf","k":"off"}"""; }
        if (wanted && !on) { on = true; return """{"t":"rf","k":"on"}"""; }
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

    internal void Receive(string kind, JsonElement m)
    {
        if (kind == "w") { Reset(); return; }
        if (kind != "rf" || !m.TryGetProperty("k", out var k) || k.ValueKind != JsonValueKind.String) return;
        switch (k.GetString())
        {
            case "L":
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
    }
}
