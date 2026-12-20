using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class SharedMessTests
{
    [Fact]
    public void CompleteRoomSnapshotAndAbsoluteDeltasReplaceTheReadOnlyView()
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
}
