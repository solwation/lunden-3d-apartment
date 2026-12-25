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

    [Fact]
    public void VacuumOnlySendsConfirmedFloorHandlesAndAcceptsItsOwnBoundedReceipt()
    {
        var room = new SharedRoom();
        long now = 1000;
        room.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string[] Rows(string kind) => room.Snapshot("windows").Split('\n')
            .Where(row => row.StartsWith(kind + "\t", StringComparison.Ordinal)).ToArray();
        string Token() => Assert.Single(Rows("mess-ready")).Split('\t')[2];
        string Handle(int index) => Rows("mess-floor")[index].Split('\t')[5];
        string Offer(string token, string id, string limit, params string[] handles) =>
            $"shared\tmv\t{token}\t{id}\t{limit}\t" + string.Join('\t', handles);

        const string welcome = """{"t":"w","i":"windows"}""";
        const string spots = """
            ["crumb",0,3,0,3.7,"floor","kitchen",0.125,1],["dust",0,4,0,3,"floor",null,0.5,0],
            ["crumb",0,3,0.9,3.7,"table","kitchen",0.25,1]
            """;
        const string firstId = "11111111-2222-3333-4444-555555555555";
        const string secondId = "21111111-2222-3333-4444-555555555555";
        Receive(welcome);
        Receive("{\"t\":\"lm\",\"k\":\"a\",\"s\":[" + spots + "]}");
        Assert.Empty(Rows("mess-floor")); // A legacy Worker cannot accept the new action.
        Assert.False(room.Offer(Offer(Token(), firstId, "150", "1")));
        Receive(welcome);
        Receive("{\"t\":\"lm\",\"k\":\"a\",\"vacuum\":1,\"s\":[" + spots + "]}");
        Assert.Equal(2, Rows("mess-floor").Length);
        var token = Token();
        Assert.True(room.Offer(Offer(token, firstId, "150", Handle(0), Handle(0), Handle(1))));
        Assert.False(room.Offer(Offer(token, secondId, "150", Handle(1))));
        using var wire = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json);
        Assert.Equal(1, wire.RootElement.GetProperty("n").GetInt32());
        Assert.Equal(new[] { -0.125, -0.025 }, wire.RootElement.GetProperty("o").EnumerateArray().Select(row => row[7].GetDouble()));
        now += 1000;
        Assert.Null(room.Next()); // An uncertain send is never resent.
        Receive("""{"t":"lm","s":[],"ack":[2,125]}""");
        Receive("""{"t":"lm","s":[],"ack":[1,151]}""");
        Assert.Empty(Rows("mess-receipt"));
        Assert.True(room.NeedsVacuumResync(token, firstId)); // the send is uncertain
        Assert.False(room.NeedsVacuumResync(token, secondId));
        Assert.False(room.NeedsVacuumResync("stale", firstId));
        Receive("""{"t":"lm","s":[["crumb",0,3,0,3.7,"floor",null,0,0]],"ack":[1,125]}""");
        Assert.Equal($"mess-receipt\t{firstId}\t125", Assert.Single(Rows("mess-receipt")));
        Assert.False(room.NeedsVacuumResync(token, firstId)); // a matching receipt arrived
        Assert.False(room.Offer(Offer(token, firstId, "150", Handle(0))));
        Assert.True(room.Offer(Offer(token, secondId, "150", Handle(0))));
        Assert.NotNull(room.Next());
        Receive(welcome);
        Receive("{\"t\":\"lm\",\"k\":\"a\",\"vacuum\":1,\"s\":[" + spots + "]}");
        Receive("""{"t":"lm","s":[],"ack":[2,125]}""");
        Assert.Empty(Rows("mess-receipt"));
        Assert.False(room.Offer(Offer(token, secondId, "150", Handle(0))));
        Assert.False(room.NeedsVacuumResync(token, secondId)); // stale local file
        Assert.True(room.NeedsVacuumResync(Token(), secondId)); // lost before bridge read
        Assert.Null(room.Next());
    }

    [Fact]
    public void WindowsSharesTopCrumbsAndItsDustAsTheWebMergesThem()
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
        string[] Sent()
        {
            now += 500;
            using var wire = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json);
            return wire.RootElement.GetProperty("o").EnumerateArray().Select(row => row.GetRawText()).ToArray();
        }

        const string snapshot = """
            {"t":"lm","k":"a","s":[["crumb",0,2,0.9,3,"worktop","kitchen",0.2,1],["dust",0,1,0,1,"floor","hall",0.35,2],
                                   ["dust",1,1,2.8,1,"floor","hall",0.35,0]]}
            """;
        Receive("""{"t":"w","i":"windows"}""");
        Receive(snapshot);
        string token = Token();
        string Crumb(string x, string y, string surface, string name) => $"shared\tlm\t{token}\t0\t{x}\t300\t{y}\t0.2\t{surface}\t{name}";
        string Dust(string x, string perRoom, string name) => $"shared\tld\t{token}\t0\t{x}\t100\t0\t0.35\t{perRoom}\t{name}";

        Assert.False(room.Offer(Crumb("210", "90", "bed", "kitchen")));
        Assert.False(room.Offer(Dust("300", "0", "hall")));
        Assert.False(room.Offer(Dust("300", "3", "")));
        // Grows the room's worktop spot (within the merge distance); a table and a new worktop spot keep their surface.
        Assert.True(room.Offer(Crumb("210", "90", "worktop", "kitchen")));
        Assert.True(room.Offer(Crumb("400", "74", "table", "living")));
        Assert.True(room.Offer(Crumb("260", "90", "worktop", "kitchen")));
        var rows = Sent();
        Assert.Equal("""["crumb",0,2,0.9,3,"worktop","kitchen",0.2,1]""", rows[0]);
        Assert.StartsWith("""["crumb",0,4,0.74,3,"table","living",0.2,""", rows[1]);
        Assert.StartsWith("""["crumb",0,2.6,0.9,3,"worktop","kitchen",0.2,""", rows[2]);

        // Below the room's limit: a new floor spot at the candidate; a candidate beside a spot grows it.
        Assert.True(room.Offer(Dust("300", "3", "hall")));
        var added = Assert.Single(Sent());
        Assert.StartsWith("""["dust",0,3,0,1,"floor","hall",0.35,""", added);
        Assert.True(room.Offer(Dust("105", "3", "hall")));
        Assert.Equal("""["dust",0,1,0,1,"floor","hall",0.35,2]""", Assert.Single(Sent()));
        // At the limit (on this level) one of the room's own spots grows by half the amount.
        Assert.True(room.Offer(Dust("500", "1", "hall")));
        Assert.Equal("""["dust",0,1,0,1,"floor","hall",0.175,2]""", Assert.Single(Sent()));
        // Dust never merges with a crumb.
        Assert.True(room.Offer($"shared\tld\t{token}\t0\t200\t300\t90\t0.35\t3\tkitchen"));
        Assert.StartsWith("""["dust",0,2,0.9,3,"floor","kitchen",0.35,""", Assert.Single(Sent()));
    }

    [Fact]
    public void TheClothWipesConfirmedTopSpotsInReachAndTheRoomHearsThemTaken()
    {
        var room = new SharedRoom();
        long now = 1000;
        room.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }

        string[] Spots() => room.Snapshot("windows").Split('\n').Where(row => row.StartsWith("mess\t")).ToArray();
        string Token() => room.Snapshot("windows").Split('\n')
            .Single(row => row.StartsWith("mess-ready\t", StringComparison.Ordinal)).Split('\t')[2];
        string Wipe(string token, string x = "200", string y = "90", string radius = "20", string level = "0") =>
            $"shared\tlw\t{token}\t{level}\t{x}\t300\t{y}\t{radius}";

        Receive("""{"t":"w","i":"windows"}""");
        Assert.False(room.Offer(Wipe("stale")));
        Receive("""
            {"t":"lm","k":"a","s":[["crumb",0,2,0.9,3,"worktop","kitchen",0.5,1],["crumb",0,2.1,0.9,3.1,"worktop","kitchen",0.25,2],
                                   ["crumb",0,2.5,0.9,3,"worktop","kitchen",0.2,0],["dust",0,2,0,3,"floor","kitchen",0.35,0],
                                   ["crumb",1,2,3.7,3,"table","living",0.4,0],["crumb",0,2,0.55,3,"table","kitchen",0.3,0]]}
            """);
        string token = Token();
        Assert.False(room.Offer(Wipe(token, radius: "0")));
        Assert.False(room.Offer(Wipe(token, radius: "NaN")));
        Assert.False(room.Offer(Wipe(token, radius: "150")));
        Assert.False(room.Offer(Wipe(token, level: "2")));
        Assert.False(room.Offer(Wipe(token) + "\textra"));
        // A bite grows the first worktop spot before the wipe: that unsent growth goes with the spot.
        Assert.True(room.Offer($"shared\tlm\t{token}\t0\t205\t300\t90\t0.25\tworktop\tkitchen"));
        Assert.True(room.Offer(Wipe(token)));
        // Gone at once from the view: the two worktop spots within 20 cm. Left: the far worktop spot, the floor's dust under the
        // worktop, the upper floor's table and the table 35 cm lower (each within reach horizontally).
        Assert.Equal(4, Spots().Length);
        Assert.DoesNotContain(Spots(), row => row.StartsWith("mess\t0\t200\t300\t90\t", StringComparison.Ordinal));
        Assert.DoesNotContain(Spots(), row => row.StartsWith("mess\t0\t210\t310\t90\t", StringComparison.Ordinal));
        Assert.True(room.Offer(Wipe(token))); // nothing more in reach: nothing to send
        using var wire = JsonDocument.Parse(Assert.IsType<SharedRoom.Command>(room.Next()).Json);
        Assert.False(wire.RootElement.TryGetProperty("n", out _)); // as the web's MessShare: no receipt asked
        Assert.Equal(new[] { """["crumb",0,2,0.9,3,"worktop","kitchen",-0.5,1]""", """["crumb",0,2.1,0.9,3.1,"worktop","kitchen",-0.25,2]""" },
            wire.RootElement.GetProperty("o").EnumerateArray().Select(row => row.GetRawText()).ToArray());
        now += 500;
        Assert.Null(room.Next()); // an uncertain send is never resent

        // The room's word for the wiped spots (amount 0) and a web player's wipe of the table spot (src/cloth.js) both clear it.
        Receive("""{"t":"lm","s":[["crumb",0,2,0.9,3,"floor",null,0,0],["crumb",0,2,0.55,3,"floor",null,0,0]]}""");
        Assert.Equal(3, Spots().Length);
        Assert.DoesNotContain(Spots(), row => row.EndsWith("\t0.3\t1", StringComparison.Ordinal));

        // A new connection forgets an unsent wipe.
        Assert.True(room.Offer(Wipe(token, x: "250")));
        Receive("""{"t":"w","i":"windows"}""");
        Receive("""{"t":"lm","k":"a","s":[]}""");
        now += 500;
        Assert.Null(room.Next());
        Assert.False(room.Offer(Wipe(token)));
    }

    [Fact]
    public void OnlyTheSmallestPresentConnectionIsFirstAndTheGameIsTold()
    {
        static KeyValuePair<string, RoomPeer> Peer(string id, bool away = false) => new(id, new RoomPeer() with { Away = away });
        Assert.True(PlayerRoom.First("b", []));
        Assert.True(PlayerRoom.First("b", [Peer("c"), Peer("a", away: true)]));
        Assert.False(PlayerRoom.First("b", [Peer("c"), Peer("a")]));
        Assert.True(PlayerRoom.First("B", [Peer("a")])); // ordinal, as JavaScript compares strings
        Assert.False(PlayerRoom.First("", []));

        var room = new SharedRoom();
        using var welcome = JsonDocument.Parse("""{"t":"w","i":"windows"}""");
        using var snapshot = JsonDocument.Parse("""{"t":"lm","k":"a","s":[]}""");
        room.Receive("w", welcome.RootElement, id => id);
        room.Receive("lm", snapshot.RootElement, id => id);
        Assert.Contains("\nmess-first\t1", room.Snapshot("windows", first: true));
        Assert.DoesNotContain("mess-first", room.Snapshot("windows"));
    }
}
