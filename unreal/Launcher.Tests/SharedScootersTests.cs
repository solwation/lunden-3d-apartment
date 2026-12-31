using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3473: the tuned e-scooters between the web's room (cloudflare/scooters.js) and the game's row (scooter_ride.py).
public sealed class SharedScootersTests
{
    static JsonElement Json(string text) => JsonDocument.Parse(text).RootElement;

    [Theory]
    [InlineData("shared\tsk\tscooter-0", """{"t":"sk","i":0}""")]
    [InlineData("shared\tsk\tscooter-21", """{"t":"sk","i":21}""")]
    [InlineData("shared\tsk\tscooter-40", null)]
    [InlineData("shared\tsk\tscooter--1", null)]
    [InlineData("shared\tsk\t3", null)]
    [InlineData("shared\tsk\tscooter-3\t1", null)]
    public void OnlyAKnownScooterIsOffered(string packet, string? message) => Assert.Equal(message, SharedScooters.Offer(packet.Split('\t')));

    [Fact]
    public void ATuningEndsByItselfAndARideStartsItAgain()
    {
        long now = 1000;
        var scooters = new SharedScooters(() => now);
        Assert.Null(scooters.Row);
        scooters.Welcome(Json("""{"scooters":[[11,60000],[1,600000],[2,0],[99,5],["3",5],[4]]}"""));
        Assert.Equal("sk\tscooter-1\tscooter-11\t.", scooters.Row);
        now += 60_000;
        Assert.Equal("sk\tscooter-1\t.", scooters.Row);
        scooters.Receive(Json("""{"i":1,"ms":1800000}"""));
        now += 1_799_999;
        Assert.Equal("sk\tscooter-1\t.", scooters.Row);
        now++;
        Assert.Null(scooters.Row);
    }

    [Fact]
    public void TheRoomsRowsCarryThemAlsoWhileTheConnectionIsAway()
    {
        var room = new SharedRoom();
        room.Receive("w", Json("""{"scooters":[[3,60000]]}"""), i => i);
        room.Receive("sk", Json("""{"i":5,"ms":60000}"""), i => i);
        room.Reset();
        Assert.Contains("sk\tscooter-3\tscooter-5\t.", room.Snapshot("").Split('\n'));
        room.Receive("w", Json("{}"), i => i);
        Assert.DoesNotContain(room.Snapshot("me").Split('\n'), r => r.StartsWith("sk", StringComparison.Ordinal));
    }
}
