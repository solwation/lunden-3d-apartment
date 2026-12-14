using System.Text.Json;

namespace Lunden.Launcher;

// A v2 stamp is a civil-calendar serial. Treat it as UTC for calendar arithmetic,
// while receivedAt is actual UTC. Neither is the Windows visitor's local date.
internal readonly record struct RoomClock(long Revision, long Stamp, long ReceivedAt, int Paused, int Spool)
{
    const long MaxRevision = 9_007_199_254_740_991; // JavaScript safe integer
    const long MaxStampDistance = 11L * 366 * 86_400_000; // Worker's ten-year range plus Lund's civil offset

    internal static RoomClock? Read(JsonElement message, long receivedAt)
    {
        if (!Integer(message, "v", out long version) || version != 2 ||
            !Integer(message, "q", out long revision) || revision is < 0 or > MaxRevision ||
            !Integer(message, "stamp", out long stamp) || stamp < receivedAt - MaxStampDistance || stamp > receivedAt + MaxStampDistance ||
            !Integer(message, "p", out long paused) || paused is < 0 or > 1 ||
            !Integer(message, "s", out long spool) || spool is < -1 or > 1)
            return null;
        return new RoomClock(revision, stamp, receivedAt, (int)paused, (int)spool);
    }

    static bool Integer(JsonElement message, string field, out long value)
    {
        value = 0;
        return message.ValueKind == JsonValueKind.Object && message.TryGetProperty(field, out var item) &&
            item.ValueKind == JsonValueKind.Number && item.TryGetInt64(out value);
    }

    /// <summary>#2837: the reading at `now` (src/worldtime.js timelineAt: DAY.spool 1.5 h a second).</summary>
    internal long At(long now) => Stamp + Math.Max(0, now - ReceivedAt) * (Spool != 0 ? Spool * 5400 : Paused != 0 ? 0 : 1);

    /// <summary>#2837: the web's src/timesync.js request for `hour` on the room's present date; the room answers everybody.</summary>
    internal string Set(int hour, long now)
    {
        const long day = 86_400_000;
        long stamp = At(now);
        stamp = stamp - ((stamp % day) + day) % day + hour * 3_600_000L;
        return JsonSerializer.Serialize(new { t = "tm", v = 2, k = "set", q = Revision, stamp, p = Paused, s = Spool });
    }

    internal string Packet() => FormattableString.Invariant($"1\t{Revision}\t{Stamp}\t{ReceivedAt}\t{Paused}\t{Spool}");
}
