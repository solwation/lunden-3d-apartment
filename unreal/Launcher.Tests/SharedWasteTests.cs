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

    [Fact]
    public void NewBagWaitsForAuthoritativeRowsAndRechecksTheVersionAfterReconnect()
    {
        var room = new SharedRoom();
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string Snapshot() => room.Snapshot("windows");
        const string welcome = """{"t":"w","i":"windows"}""";
        const string first = "11d0a715-81a5-43d1-80a3-b7d7a026d481";
        const string later = "55227f88-14b8-433e-947c-52e76b342844";
        void Open(string version)
        {
            Receive(welcome);
            Receive($$"""
                {"t":"li","k":"a","f":1,"r":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"machine":{"nobag":1} },0]],"bv":{"binPack#1":"{{version}}"} }
                """);
            Assert.False(room.Offer($"shared	wb	1	{version}"));
            Receive("""{"t":"li","k":"a","z":1,"r":[]}""");
        }

        Open(first);
        Assert.Contains($"waste-newbag	1	{first}", Snapshot());
        Assert.True(room.Offer($"shared	wb	1	{first}"));
        using var request = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json);
        var root = request.RootElement;
        int n = root.GetProperty("n").GetInt32();
        Assert.Equal("li", root.GetProperty("t").GetString());
        Assert.Equal("binPack#1", root.GetProperty("nb")[0].GetString());
        Assert.Equal(first, root.GetProperty("nb")[1].GetString());
        Assert.False(room.Offer($"shared	wb	1	{first}"));
        Assert.Null(room.Next());
        Assert.Contains("waste	1	1	0", Snapshot());

        Receive($$"""{"t":"li","no":"stale","n":{{n + 1}},"nb":"binPack#1","x":["binPack#1"]}""");
        Assert.Contains($"waste-newbag	1	{first}", Snapshot());
        Receive($$"""
            {"t":"li","no":"stale","n":{{n}},"nb":"binPack#1","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"amount":4},0]]}
            """);
        Assert.Contains("waste	1	0	4", Snapshot());
        Assert.False(room.Offer($"shared	wb	1	{first}"));

        Open(later);
        const string changed = "09ec246e-1fb7-4471-ad92-b1cfc57eccde";
        Receive($$"""
            {"t":"li","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0},"machine":{"nobag":1} },0]],"bv":{"binPack#1":"{{changed}}"} }
            """);
        Assert.Contains("waste	1	1	0", Snapshot());
        Assert.False(room.Offer($"shared	wb	1	{later}"));
        Assert.False(room.Offer($"shared	wb	1	{first}"));
        Assert.True(room.Offer($"shared	wb	1	{changed}"));
        Receive("""
            {"t":"li","k":"d","s":[[{"id":"binPack#1","type":"binPack","place":{"at":"slot","store":"binsPack","slot":0}},0]]}
            """);
        Assert.Contains("waste	1	0	0", Snapshot());
        Assert.DoesNotContain("waste-newbag", Snapshot());
        Assert.False(room.Offer($"shared	wb	1	{changed}"));
    }
}
