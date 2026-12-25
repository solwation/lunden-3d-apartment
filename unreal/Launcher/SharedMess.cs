using System.Globalization;
using System.Text.Json;

namespace Lunden.Launcher;

// Authoritative room view and transient Windows floor-mess deltas (#2900).
internal sealed class SharedMess
{
    readonly record struct Place(int Kind, int Level, double X, double Y, double Z);
    readonly record struct Spot(double Amount, double Rotation, string? Surface, string? Room, int Handle);
    readonly record struct Addition(double Amount, double Rotation, string Surface, string? Room);
    sealed record VacuumRequest(string LocalId, int Number, int Limit, object?[][] Rows);
    readonly Dictionary<Place, Spot> spots = new();
    readonly Dictionary<Place, Addition> additions = new();
    readonly Dictionary<Place, Addition> removals = new(); // #2900: what the cloth wiped here, not yet sent (src/cloth.js wipe)
    const int MaxOps = 24;
    const int SendIntervalMs = 500;
    const double MergeDistance = 0.16;
    static readonly int[] Max = [48, 32]; // src/config.js LIFE_SYNC.messMax: crumb, dust
    string session = "";
    long? lastSent;
    bool vacuum;
    int nextHandle, nextRequest;
    VacuumRequest? queuedVacuum, sentVacuum;
    (string Id, int Removed)? receipt;

    internal void Reset()
    {
        session = "";
        lastSent = null;
        spots.Clear();
        additions.Clear();
        removals.Clear();
        vacuum = false;
        nextHandle = nextRequest = 0;
        queuedVacuum = sentVacuum = null;
        receipt = null;
    }

    internal void Receive(JsonElement message)
    {
        if (!message.TryGetProperty("s", out var rows) || rows.ValueKind != JsonValueKind.Array) return;
        bool snapshot = message.TryGetProperty("k", out var key);
        if (snapshot)
        {
            if (Text(key) != "a") return;
            spots.Clear();
            if (session.Length == 0) session = Guid.NewGuid().ToString("N");
            vacuum = message.TryGetProperty("vacuum", out var capability) &&
                Number(capability, 1, 1, out _);
        }
        if (session.Length == 0) return;

        foreach (var row in rows.EnumerateArray())
        {
            if (row.ValueKind != JsonValueKind.Array || row.GetArrayLength() != 9) continue;
            int kind = Text(row[0]) switch { "crumb" => 0, "dust" => 1, _ => -1 };
            if (kind < 0 ||
                !Number(row[1], 0, 1, out double level) || level is not (0 or 1) ||
                !Number(row[2], -1600, 600, out double x) ||
                !Number(row[3], -60, 120, out double y) ||
                !Number(row[4], -1600, 600, out double z) ||
                !Number(row[7], 0, 1, out double amount) ||
                !Number(row[8], -double.MaxValue, double.MaxValue, out double rotation))
                continue;
            // The room already rounds positions to millimetres. Use its same position key.
            Place place = new(kind, (int)level, x, y, z);
            if (amount == 0) spots.Remove(place);
            else
                spots[place] = new(amount, rotation, Text(row[5]), Text(row[6]),
                    spots.TryGetValue(place, out var old) ? old.Handle : ++nextHandle);
        }
        if (sentVacuum is { } sent && message.TryGetProperty("ack", out var ack) &&
            ack.ValueKind == JsonValueKind.Array && ack.GetArrayLength() == 2 &&
            ack[0].ValueKind == JsonValueKind.Number && ack[0].TryGetInt32(out int request) && request == sent.Number &&
            ack[1].ValueKind == JsonValueKind.Number && ack[1].TryGetInt32(out int removed) &&
            removed >= 0 && removed <= sent.Limit)
        {
            receipt = (sent.LocalId, removed);
            sentVacuum = null;
        }
    }

    internal bool NeedsVacuumResync(string token, string id)
    {
        if (!vacuum || token != session || id.Length > 36 || !Guid.TryParse(id, out _) ||
            receipt?.Id == id)
            return false;
        // A missing local file has no queued request. Do not interrupt a newer request.
        var request = sentVacuum ?? queuedVacuum;
        return request == null || request.LocalId == id;
    }

    internal bool OfferVacuum(string[] fields)
    {
        if (!vacuum || fields.Length is < 6 or > (5 + MaxOps) || fields[2] != session ||
            fields[3].Length > 36 || !Guid.TryParse(fields[3], out _) ||
            !int.TryParse(fields[4], NumberStyles.None, CultureInfo.InvariantCulture, out int limit) ||
            limit is < 1 or > MaxOps * 1000 || queuedVacuum != null || sentVacuum != null ||
            receipt?.Id == fields[3])
            return false;

        int maxRemoval = limit;
        var selectable = spots.Where(p => p.Value.Surface == "floor").ToDictionary(p => p.Value.Handle);
        var rows = new List<object?[]>();
        for (int i = 5; i < fields.Length && limit > 0; i++)
        {
            if (!int.TryParse(fields[i], NumberStyles.None, CultureInfo.InvariantCulture, out int handle)) return false;
            if (!selectable.Remove(handle, out var pair)) continue;
            var (p, spot) = pair;
            int taken = Math.Min(limit, (int)Math.Round(spot.Amount * 1000));
            limit -= taken;
            rows.Add([p.Kind == 0 ? "crumb" : "dust", p.Level, p.X, p.Y, p.Z, "floor", spot.Room, -taken / 1000.0, spot.Rotation]);
        }
        if (rows.Count == 0) receipt = (fields[3], 0);
        else queuedVacuum = new(fields[3], ++nextRequest, maxRemoval - limit, rows.ToArray());
        return true;
    }

    // `shared lm token level x z y amount [surface room]`: crumbs eaten or cut here (the floor without the last two fields).
    internal bool Offer(string[] fields)
    {
        string surface = fields.Length == 10 ? fields[8] : "floor";
        if (fields.Length is not (8 or 10) || surface is not ("floor" or "worktop" or "table") ||
            !Delta(fields, out var place, out var amount)) return false;
        return Add(place, amount, surface, fields.Length == 10 ? Name(fields[9]) : null);
    }

    // `shared ld token level x z y amount perRoom room`: the game's dust (only the room's first client sends it). As
    // src/mess.js dust: a room that already has `perRoom` spots on the level grows one of them by half the amount.
    internal bool OfferDust(string[] fields)
    {
        if (fields.Length != 10 || !Delta(fields, out var place, out var amount) ||
            !int.TryParse(fields[8], NumberStyles.None, CultureInfo.InvariantCulture, out int perRoom) || perRoom is < 1 or > 32 ||
            Name(fields[9]) is not { } room) return false;
        place = place with { Kind = 1 };
        var here = spots.Where(p => p.Value.Room == room).Select(p => p.Key)
            .Concat(additions.Where(p => p.Value.Room == room).Select(p => p.Key))
            .Where(p => p.Kind == 1 && p.Level == place.Level).Distinct().ToArray();
        if (here.Length < perRoom) return Add(place, amount, "floor", room);
        return Add(here[Random.Shared.Next(here.Length)], Millimetres(amount * 0.5), "floor", room);
    }

    // The fields a crumb and a dust delta share. The local file queue can outlive a socket: only the current snapshot can
    // authorize a new one.
    bool Delta(string[] fields, out Place place, out double amount)
    {
        place = default;
        amount = 0;
        if (session.Length == 0 || fields[2] != session || fields[3] is not ("0" or "1") ||
            !Meters(fields[4], -1600, 600, out var x) ||
            !Meters(fields[5], -1600, 600, out var z) ||
            !Meters(fields[6], -60, 120, out var y) ||
            !double.TryParse(fields[7], NumberStyles.Float, CultureInfo.InvariantCulture, out amount) ||
            !double.IsFinite(amount) || (amount = Millimetres(amount)) <= 0.001 || amount > 1)
            return false;
        place = new(0, fields[3] == "0" ? 0 : 1, x, y, z);
        return true;
    }

    // src/mess.js add: a spot of the kind near the place (confirmed or unsent) grows; a full kind grows the nearest one.
    bool Add(Place place, double amount, string surface, string? room)
    {
        var kind = spots.Keys.Union(additions.Keys).Where(p => p.Kind == place.Kind).ToArray();
        double Distance(Place p) => (p.X - place.X) * (p.X - place.X) + (p.Z - place.Z) * (p.Z - place.Z);
        Place? near = kind.Where(p => p.Level == place.Level && Math.Abs(p.Y - place.Y) < 0.03)
            .OrderBy(Distance).Select(p => (Place?)p).FirstOrDefault();
        Place key = near is { } n && Distance(n) < MergeDistance * MergeDistance ? n
            : kind.Length >= Max[place.Kind] ? near ?? kind[0] : place;
        if (additions.TryGetValue(key, out var current))
            additions[key] = current with { Amount = Math.Min(1, current.Amount + amount) };
        else
        {
            if (additions.Count >= MaxOps) return false;
            additions[key] = spots.TryGetValue(key, out var spot)
                ? new(amount, spot.Rotation, spot.Surface ?? surface, spot.Room)
                : new(amount, Random.Shared.NextDouble() * 2 * Math.PI, surface, room);
        }
        return true;
    }

    // `shared lw token level x z y radius`: the dishcloth wiped a top here (#2900, src/cloth.js wipe -> Mess.take). As the
    // game's solo TakeAt with Tops: every confirmed worktop or table spot of the level within `radius` cm horizontally and
    // 30 cm in height goes from the view at once, and the room hears its whole amount taken (the web's MessShare: a
    // negative delta, no receipt). A growth of a wiped spot that was not sent yet is dropped with it.
    internal bool OfferWipe(string[] fields)
    {
        if (fields.Length != 8 || session.Length == 0 || fields[2] != session || fields[3] is not ("0" or "1") ||
            !Meters(fields[4], -1600, 600, out var x) || !Meters(fields[5], -1600, 600, out var z) ||
            !Meters(fields[6], -60, 120, out var y) ||
            !double.TryParse(fields[7], NumberStyles.Float, CultureInfo.InvariantCulture, out double radius) ||
            !double.IsFinite(radius) || radius is <= 0 or > 100) return false;
        int level = fields[3] == "0" ? 0 : 1;
        double reach = radius / 100;
        var wiped = spots.Where(p => p.Key.Level == level && p.Value.Surface is "worktop" or "table" &&
                Math.Abs(p.Key.Y - y) < 0.3 && (p.Key.X - x) * (p.Key.X - x) + (p.Key.Z - z) * (p.Key.Z - z) <= reach * reach)
            .Take(MaxOps - removals.Count).ToArray();
        foreach (var (place, spot) in wiped)
        {
            spots.Remove(place);
            additions.Remove(place);
            removals[place] = new(Math.Min(1, spot.Amount + (removals.TryGetValue(place, out var old) ? old.Amount : 0)),
                spot.Rotation, spot.Surface!, spot.Room);
        }
        return true;
    }

    // src/lifesync.js cleanMessRow: a room is at most 24 printable ASCII characters.
    static string? Name(string room) => room.Length is > 0 and <= 24 && room.All(c => c is >= ' ' and <= '~') ? room : null;

    internal string? Next(long now)
    {
        if (lastSent is long sent && now - sent < SendIntervalMs) return null;
        if (queuedVacuum is { } request)
        {
            // Completion is uncertain if the socket closes during send. Never resend.
            sentVacuum = request;
            queuedVacuum = null;
            lastSent = now;
            return JsonSerializer.Serialize(new { t = "lm", o = request.Rows, n = request.Number });
        }
        if (additions.Count == 0 && removals.Count == 0) return null;
        var batch = additions.Select(pair => (pair.Key, pair.Value, Sign: 1))
            .Concat(removals.Select(pair => (pair.Key, pair.Value, Sign: -1))).Take(MaxOps).ToArray();
        var rows = batch.Select(op => new object?[]
        {
            op.Key.Kind == 0 ? "crumb" : "dust", op.Key.Level, op.Key.X, op.Key.Y, op.Key.Z, op.Value.Surface, op.Value.Room,
            op.Sign * Millimetres(op.Value.Amount), Millimetres(op.Value.Rotation)
        }).ToArray();
        // Completion is uncertain if the socket closes during send. Never resend a delta.
        foreach (var op in batch) (op.Sign > 0 ? additions : removals).Remove(op.Key);
        lastSent = now;
        return JsonSerializer.Serialize(new { t = "lm", o = rows });
    }

    static double Millimetres(double n) => Math.Floor(n * 1000 + 0.5) / 1000;

    static bool Meters(string field, double min, double max, out double meters)
    {
        meters = 0;
        if (!double.TryParse(field, NumberStyles.Float, CultureInfo.InvariantCulture, out var cm) ||
            !double.IsFinite(cm) || cm / 100 < min || cm / 100 > max) return false;
        meters = Millimetres(cm / 100);
        return true;
    }

    internal IEnumerable<string> Rows(bool first = false)
    {
        if (session.Length == 0) yield break;
        // An authoritative empty room still selects the shared view.
        yield return $"mess-ready\t1\t{session}";
        // The web's ghosts.first: this connection makes what only one player should make (the dust).
        if (first) yield return "mess-first\t1";
        if (receipt is { } result) yield return FormattableString.Invariant($"mess-receipt\t{result.Id}\t{result.Removed}");
        foreach (var (p, spot) in spots)
        {
            double yaw = -Math.IEEERemainder(spot.Rotation, 2 * Math.PI) * 180 / Math.PI;
            int elevated = spot.Surface is "worktop" or "table" ? 1 : 0;
            yield return FormattableString.Invariant(
                $"mess\t{p.Kind}\t{p.X * 100:0.###}\t{p.Z * 100:0.###}\t{p.Y * 100:0.###}\t{yaw + 0.0:0.###}\t{spot.Amount:0.###}\t{elevated}");
            if (vacuum && spot.Surface == "floor")
                yield return FormattableString.Invariant($"mess-floor\t{p.X * 100:0.###}\t{p.Z * 100:0.###}\t{p.Y * 100:0.###}\t{spot.Amount:0.###}\t{spot.Handle}");
        }
    }

    static string? Text(JsonElement value) => value.ValueKind == JsonValueKind.String ? value.GetString() : null;

    static bool Number(JsonElement value, double min, double max, out double number)
    {
        number = 0;
        return value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out number) && number >= min && number <= max;
    }
}
