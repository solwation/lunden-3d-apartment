using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class SharedWasteTests
{
    [Fact]
    public void MirrorsOnlyFixedBinsAfterTheCompleteWebInventoryWithoutEcho()
    {
        var room = new SharedRoom();
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string[] Rows() => room.Snapshot("windows").Split('\n').Where(row => row.StartsWith("waste\t")).ToArray();
        bool Ready(string player = "windows") => room.Snapshot(player).Split('\n').Contains("waste-ready\t1");
        const string welcome = """{"t":"w","i":"windows"}""";
        Receive(welcome);
        Receive("""
            {"t":"li","k":"a","f":1,"r":[[{"id":"binPack#1","type":"binPack","amount":2,"place":{"at":"slot","store":"binsPack","slot":0},"parts":[{"type":"package","amount":1}]},0]]}
            """);
        Assert.Empty(Rows());
        Assert.False(Ready());
        Receive("""
            {"t":"li","k":"a","z":1,"r":[[{"id":"binFood#1","type":"binFood","amount":2.5,"place":{"at":"slot","store":"binsFood","slot":0},"parts":[{"type":"food","amount":2.5}]},0],[{"id":"plate#3","type":"plate","amount":1},0],[{"id":"bin#2","type":"bin","amount":4,"place":{"at":"slot","store":"other","slot":0}},0]]}
            """);
        Assert.Equal(["waste\t0\t0\t2.5", "waste\t1\t0\t2"], Rows().OrderBy(row => row.Split('\t')[1]));
        Assert.True(Ready());
        Assert.False(Ready(""));
        Assert.Null(room.Next());
        Assert.False(room.Offer("shared\tli\tbinPack#1"));

        const string tied = """
            {"t":"li","k":"d","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"machine":{"nobag":1}},0],[{"id":"trashPack#7","type":"trashPack","amount":2},1]]}
            """;
        Receive(tied);
        Receive(tied);
        Assert.Contains("waste\t1\t1\t0", Rows());
        Assert.Contains("waste\t0\t0\t2.5", Rows());
        Assert.Null(room.Next());
        Receive("""{"t":"li","k":"d","x":["plate#3","binPack#1"]}""");
        Assert.Equal(["waste\t0\t0\t2.5"], Rows());

        Receive(welcome);
        Assert.False(Ready());
        Receive("""{"t":"li","k":"a","f":1,"z":1,"r":[]}""");
        Assert.Empty(Rows());
        Assert.True(Ready());
        Assert.Null(room.Next()); // only a browser seeds an empty room
        Receive("""
            {"t":"li","k":"d","s":[[{"id":"bin#1","type":"bin","place":{"at":"slot","store":"sinkBins","slot":0}},0]]}
            """);
        Assert.Equal(["waste\t2\t0\t0"], Rows());
        Receive("""
            {"t":"li","k":"d","s":[[{"id":"bin#1","type":"bin","place":{"at":"slot","store":"other","slot":0}},0]]}
            """);
        Assert.Empty(Rows());
        Assert.Null(room.Next());
    }
}
