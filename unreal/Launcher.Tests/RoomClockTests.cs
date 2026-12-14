using System.Text.Json;
using Lunden.Launcher;
using Xunit;

// #2837: the game asks for an hour; the launcher asks the room in src/timesync.js's words, on the room's present date.
public class RoomClockTests
{
    const long Day = 86_400_000;

    static (long Stamp, int Paused, int Spool) Asked(RoomClock clock, int hour, long now)
    {
        var m = JsonDocument.Parse(clock.Set(hour, now)).RootElement;
        Assert.Equal(("tm", 2, "set", clock.Revision), (m.GetProperty("t").GetString(), m.GetProperty("v").GetInt32(),
            m.GetProperty("k").GetString(), m.GetProperty("q").GetInt64()));
        return (m.GetProperty("stamp").GetInt64(), m.GetProperty("p").GetInt32(), m.GetProperty("s").GetInt32());
    }

    [Fact]
    public void AnHourKeepsTheRoomsDateAndItsPace()
    {
        long received = 20_000 * Day, stamp = 20_100 * Day + 23 * 3_600_000 + 50 * 60_000;
        var running = new RoomClock(7, stamp, received, 0, 0);
        Assert.Equal((20_100 * Day + 12 * 3_600_000, 0, 0), Asked(running, 12, received + 1000));
        Assert.Equal((20_100 * Day, 0, 0), Asked(running, 0, received + 1000));
        // twenty minutes later the room has passed midnight: the hour falls on the new date
        Assert.Equal((20_101 * Day, 0, 0), Asked(running, 0, received + 20 * 60_000));
        // a paused clock stays where it was, however long ago that was
        Assert.Equal((20_100 * Day, 1, 0), Asked(running with { Paused = 1 }, 0, received + 20 * 60_000));
        // spooling moves 1.5 hours a second (src/config.js DAY.spool), backwards too
        Assert.Equal(stamp + 5_400_000, (running with { Spool = 1 }).At(received + 1000));
        Assert.Equal(stamp - 5_400_000, (running with { Spool = -1 }).At(received + 1000));
        // dates before 1970 keep their own day
        Assert.Equal(-Day + 12 * 3_600_000, Asked(new RoomClock(1, -1, received, 1, 0), 12, received).Stamp);
    }
}
