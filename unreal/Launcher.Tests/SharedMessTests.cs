using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class SharedMessTests
{
    [Fact]
    public void CompleteRoomSnapshotAndAbsoluteDeltasReplaceTheView()
    {
        var room = new SharedRoom();
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string[] Spots(string player = "windows") =>
            room.Snapshot(player).Split('\n').Where(row => row.StartsWith("mess\t")).ToArray();
        const string ready = "mess-ready\t1";
        const string welcome = """{"t":"w","i":"windows"}""";
        Receive(welcome);
        Receive("""{"t":"lm","s":[["dust",0,4.125,0,6.609,"floor","kitchen",1,0]]}""");
        Assert.Empty(Spots());
        Assert.DoesNotContain(ready, room.Snapshot("windows"));

        Receive("""
            {"t":"lm","k":"a","s":[["dust",0,4.125,0,6.609,"floor","kitchen",0.35,0],
                                   ["crumb",1,4.2,0.895,6.609,"worktop","kitchen",0.5,1.571],
                                   ["smear",0,0,1,1,"table",null,1,0],
                                   ["crumb",0,"not a coordinate",0,0,"floor",null,1,0]]}
            """);
        Assert.Contains(ready, room.Snapshot("windows"));
        Assert.Equal(["mess\t1\t412.5\t660.9\t0\t0\t0.35\t0", "mess\t0\t420\t660.9\t89.5\t-90.012\t0.5\t1"], Spots());
        Assert.Empty(Spots(""));
        Assert.DoesNotContain(ready, room.Snapshot(""));

        const string delta = """
            {"t":"lm","s":[["dust",0,4.125,0,6.609,"floor",null,0,0],
                           ["crumb",1,4.2,0.895,6.609,"worktop","kitchen",0.75,1.571]]}
            """;
        Receive(delta);
        Receive(delta);
        Assert.Equal(["mess\t0\t420\t660.9\t89.5\t-90.012\t0.75\t1"], Spots());
        Assert.Null(room.Next());

        Receive(welcome);
        Assert.Empty(Spots());
        Assert.DoesNotContain(ready, room.Snapshot("windows"));
        Receive("""{"t":"lm","k":"a","s":[],"e":1}""");
        Assert.Empty(Spots());
        Assert.Contains(ready, room.Snapshot("windows"));
        Assert.Null(room.Next());
    }

    [Fact]
    public void WindowsAddsOnlyPositiveFloorDeltasAndDiscardsAnOldConnectionsWork()
    {
        var room = new SharedRoom();
        long now = 1000;
        room.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string Token() => room.Snapshot("windows").Split('\n')
            .Single(row => row.StartsWith("mess-ready\t", StringComparison.Ordinal)).Split('\t')[2];
        string Bite(string token, string x = "301.67", string amount = "0.25") =>
            $"shared\tlm\t{token}\t0\t{x}\t370.02\t0\t{amount}";
        const string welcome = """{"t":"w","i":"windows"}""";
        const string snapshot = """
            {"t":"lm","k":"a","s":[["crumb",0,3,0,3.7,"floor","kitchen",0.125,1],["dust",0,4,0,3,"floor",null,0.5,0]]}
            """;
        Receive(welcome);
        Assert.False(room.Offer(Bite("stale")));
        Receive(snapshot);
        string first = Token();
        Assert.False(room.Offer(Bite(first, amount: "-0.25")));
        Assert.False(room.Offer(Bite(first, amount: "NaN")));
        Assert.False(room.Offer(Bite(first, x: "Infinity")));
        Assert.False(room.Offer(Bite(first, x: "61000")));
        Assert.True(room.Offer(Bite(first)));
        Assert.True(room.Offer(Bite(first, x: "306", amount: "0.125")));
        Assert.Contains("mess\t0\t300\t370\t0\t-57.296\t0.125\t0", room.Snapshot("windows"));

        using var wire = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json);
        Assert.Equal("lm", wire.RootElement.GetProperty("t").GetString());
        var row = Assert.Single(wire.RootElement.GetProperty("o").EnumerateArray());
        Assert.Equal("""["crumb",0,3,0,3.7,"floor","kitchen",0.375,1]""", row.GetRawText());
        Assert.Null(room.Next());

        Receive("""{"t":"lm","s":[["crumb",0,3,0,3.7,"floor","kitchen",0.7,1]]}""");
        Assert.Contains("mess\t0\t300\t370\t0\t-57.296\t0.7\t0", room.Snapshot("windows"));
        Assert.Contains("mess\t1\t400\t300\t0\t0\t0.5\t0", room.Snapshot("windows"));
        Assert.True(room.Offer(Bite(first, x: "350")));
        now += 499;
        Assert.Null(room.Next());
        now += 1;
        Assert.NotNull(room.Next());
        Assert.True(room.Offer(Bite(first, x: "360")));

        Receive(welcome);
        Receive("""{"t":"lm","k":"a","s":[]}""");
        Assert.NotEqual(first, Token());
        Assert.False(room.Offer(Bite(first)));
        now += 1500;
        Assert.Null(room.Next()); // neither the uncertain send nor the unsent third bite
        Assert.True(room.Offer(Bite(Token(), x: "350.06", amount: "1")));
        using var next = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json);
        var added = Assert.Single(next.RootElement.GetProperty("o").EnumerateArray());
        Assert.Equal(3.501, added[2].GetDouble());
        Assert.Equal(1, added[7].GetDouble());
        Assert.DoesNotContain("mess\t0", room.Snapshot("windows"));
    }
}
