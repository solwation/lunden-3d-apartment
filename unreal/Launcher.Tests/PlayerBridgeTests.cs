using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed partial class PlayerBridgeTests
{
    // Both the stock launcher CI checkout and a local checkout contain these same wire fixtures.
    static string Root()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "tools/unreal-engine/wire/players.json"))) return dir.FullName;
        throw new FileNotFoundException("The repository wire fixtures are required.");
    }

    static string Frame(string name = "Klara", string appearance = "120310101175u1",
        double x = -450, double y = 725, double z = 120, double yaw = 0, double pitch = 0,
        bool crouched = false, int pose = 0, double headYaw = 0) =>
        FormattableString.Invariant($"1\n{name}\n{appearance}\n{x}\n{y}\n{z}\n{yaw}\n{pitch}\n{(crouched ? 1 : 0)}\n{pose}\n{headYaw}");

    [Fact]
    public void BothDirectionsUseTheSharedRoomCoordinates()
    {
        using var fixtures = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/wire/players.json")));
        foreach (var row in fixtures.RootElement.GetProperty("coordinates").GetProperty("cases").EnumerateArray())
        {
            var web = row.GetProperty("web");
            var ue = row.GetProperty("unreal");
            var peer = new RoomPeer().Update(web);
            var feet = ue.GetProperty("feetCm").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            Assert.Equal(feet, peer.Position!);
            Assert.InRange(Math.Abs(peer.Yaw - ue.GetProperty("yawDeg").GetDouble()), 0, .01);
            double pitch = ue.TryGetProperty("pitchDeg", out var a) ? a.GetDouble() : 0;
            double headYaw = ue.TryGetProperty("headYawDeg", out var b) ? b.GetDouble() : 0;
            Assert.InRange(Math.Abs(pitch - peer.Pitch), 0, .01);
            Assert.InRange(Math.Abs(headYaw - peer.HeadYaw), 0, .01);
            var local = Frame(x: feet[0], y: feet[1], z: feet[2], yaw: peer.Yaw, pitch: pitch,
                pose: headYaw == 0 ? 0 : 1, headYaw: headYaw);
            var state = PresenceFrame.Read(local)!;
            using var payload = JsonDocument.Parse(state.Message);
            var m = payload.RootElement;
            Assert.Equal(web.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()), state.Position);
            Assert.InRange(Math.Abs(web.GetProperty("r").GetDouble() - state.Yaw), 0, .001);
            if (web.TryGetProperty("look", out var look))
                for (int i = 0; i < 2; i++) Assert.InRange(Math.Abs(look[i].GetDouble() - m.GetProperty("look")[i].GetDouble()), 0, .001);
            Assert.InRange(Encoding.UTF8.GetByteCount(state.Message), 1, 256);
        }
        var first = PresenceFrame.Read(Frame())!;
        Assert.False(PresenceFrame.Read(Frame(x: -449))!.ChangedFrom(first));
        Assert.True(PresenceFrame.Read(Frame(x: -447))!.ChangedFrom(first));
        Assert.Null(PresenceFrame.Read(Frame(x: double.NaN)));
        Assert.Null(PresenceFrame.Read(Frame(name: "not\na\nname")));
    }

    [Fact]
    public void ListenerReceivesValidJsonThroughTheStockStringTableEscapes()
    {
        const string name = "Åsa ' \" " + @"literal\n" + " and a tab\t";
        var source = JsonSerializer.SerializeToElement(new { t = "j", i = "1234abcd", n = name, unrelated = "omitted" });
        string payload = PlayerRoom.EventPayload(source);
        string text = PresencePacket.Write("1\tself", "1\tj\t1234abcd\t" + payload);
        using var table = new MemoryStream(Encoding.UTF8.GetBytes(text));
        var row = PresencePacket.Read(table, "Events")!.Split('\t');
        Assert.Equal(4, row.Length);
        using var result = JsonDocument.Parse(row[3]);
        Assert.Equal(name, result.RootElement.GetProperty("n").GetString());
        Assert.False(result.RootElement.TryGetProperty("unrelated", out _));
    }

    static int nextPacket;
    static string JetpackFrame(string mode) => Frame() + "\n\n\n\n\n\n" + mode;

    [Fact]
    public void JetpackChangesAtRestAndClearsWhenMissing()
    {
        var old = PresenceFrame.Read(Frame())!;
        var worn = PresenceFrame.Read(JetpackFrame("1"))!;
        var flying = PresenceFrame.Read(JetpackFrame("2"))!;
        Assert.True(worn.ChangedFrom(old));
        Assert.True(flying.ChangedFrom(worn));
        Assert.True(old.ChangedFrom(flying));
        Assert.False(flying.ChangedFrom(PresenceFrame.Read(JetpackFrame("2"))));
        foreach (string off in new[] { "", "0" })
            Assert.Equal(old.Message, PresenceFrame.Read(JetpackFrame(off))!.Message);
        foreach (string bad in new[] { "-1", "3", "true", "1\n2" })
            Assert.Null(PresenceFrame.Read(JetpackFrame(bad)));
        foreach (string value in new[] { "", ",\"jp\":null", ",\"jp\":3", ",\"jp\":\"2\"" })
        {
            using var state = JsonDocument.Parse("{\"p\":[0,0,0],\"r\":0" + value + "}");
            Assert.Equal(0, new RoomPeer(Jetpack: 2).Update(state.RootElement).Jetpack);
        }
    }

    [Fact]
    public void SuitChangesAtRestAndAcceptsOnlyTheWebBoolean()
    {
        var old = PresenceFrame.Read(Frame())!;
        var worn = PresenceFrame.Read(JetpackFrame("") + "\n1")!;
        Assert.True(worn.ChangedFrom(old));
        Assert.True(old.ChangedFrom(worn));
        Assert.False(worn.ChangedFrom(worn));
        Assert.Equal(old.Message, PresenceFrame.Read(JetpackFrame("") + "\n0")!.Message);
        foreach (string bad in new[] { "true", "2", "1\n3", "1\n\n\n\n\n" })
            Assert.Null(PresenceFrame.Read(JetpackFrame("") + "\n" + bad));
        foreach (string value in new[] { "", ",\"sp\":false", ",\"sp\":1", ",\"sp\":\"true\"" })
        {
            using var state = JsonDocument.Parse("{\"p\":[0,0,0],\"r\":0" + value + "}");
            Assert.False(new RoomPeer(Suit: true).Update(state.RootElement).Suit);
        }
    }

    static string DanceFrame(string dance) => JetpackFrame("") + "\n\n" + dance;

    [Fact]
    public void DanceChangesAtRestAndEndsWhenMissing()
    {
        var old = PresenceFrame.Read(Frame())!;
        var floss = PresenceFrame.Read(DanceFrame("1"))!;
        Assert.True(floss.ChangedFrom(old));
        Assert.True(PresenceFrame.Read(DanceFrame("2"))!.ChangedFrom(floss));
        Assert.True(old.ChangedFrom(floss));
        Assert.Contains("\"dn\":1", floss.Message);
        foreach (string off in new[] { "", "0" })
            Assert.Equal(old.Message, PresenceFrame.Read(DanceFrame(off))!.Message);
        foreach (string bad in new[] { "-1", "3", "true", "1\n2" })
            Assert.Null(PresenceFrame.Read(DanceFrame(bad)));
        foreach (var (value, dance) in new[] { ("", 0), (",\"dn\":null", 0), (",\"dn\":3", 0), (",\"dn\":\"2\"", 0), (",\"dn\":2", 2) })
        {
            using var state = JsonDocument.Parse("{\"p\":[0,0,0],\"r\":0" + value + "}");
            Assert.Equal(dance, new RoomPeer(Dance: 1).Update(state.RootElement).Dance);
        }
    }

    static string GymFrame(string gym) => DanceFrame("") + "\n" + gym;

    [Fact]
    public void GymUsesTheWebPoseAndClearsWhenMissing()
    {
        var old = PresenceFrame.Read(Frame())!;
        Assert.Equal(old.Message, PresenceFrame.Read(GymFrame(""))!.Message);
        Assert.Equal(old.Message, PresenceFrame.Read(DanceFrame(""))!.Message);
        var start = PresenceFrame.Read(GymFrame("1,0"))!;
        Assert.True(start.ChangedFrom(old));
        Assert.False(PresenceFrame.Read(GymFrame("1,0.004"))!.ChangedFrom(start));
        Assert.True(PresenceFrame.Read(GymFrame("1,0.005"))!.ChangedFrom(start));
        Assert.True(PresenceFrame.Read(GymFrame("2,0"))!.ChangedFrom(start));
        Assert.True(old.ChangedFrom(start));
        foreach (string bad in new[] { "0,0", "9,1", "1.5,0", "2,-0.01", "3,1.01", "3,NaN", "4,Infinity", "5", "6,0,0", "7,0\n\n\n" })
            Assert.Null(PresenceFrame.Read(GymFrame(bad)));

        // Compare both directions with the web's actual rounding, including halfway values.
        using var web = JsonDocument.Parse(Node("""
            import { gymPoseWire } from './src/gymposewire.js';
            console.log(JSON.stringify([0, .005, .125, .145, .55, .996, .333, 1].map((phase, i) =>
                ({ gx: [i + 1, phase], want: gymPoseWire([i + 1, phase]), p: [0,0,0], r: 0 }))));
            """));
        foreach (var row in web.RootElement.EnumerateArray())
        {
            var gx = row.GetProperty("gx");
            var want = row.GetProperty("want");
            int kind = gx[0].GetInt32();
            var local = PresenceFrame.Read(Frame(headYaw: 20) + new string('\n', 9) + kind + "," + gx[1].GetRawText())!;
            using var state = JsonDocument.Parse(local.Message);
            var wire = state.RootElement;
            Assert.Equal(want.GetRawText(), wire.GetProperty("gx").GetRawText());
            Assert.Equal(new PeerGym(kind, want[1].GetDouble()), new RoomPeer().Update(row).Gym);
            if (kind is 5 or 7)
            {
                Assert.Equal(2, wire.GetProperty("pose").GetInt32());
                Assert.False(wire.TryGetProperty("look", out _));
            }
            else
            {
                Assert.False(wire.TryGetProperty("pose", out _));
                Assert.Equal(-.349, wire.GetProperty("look")[0].GetDouble());
            }
        }
        foreach (string gx in new[] { "null", "false", "[]", "[1,2]", "[0,0]", "[2.5,0.1]", "[4,0,0]", "[8,\"1\"]" })
        {
            using var row = JsonDocument.Parse($$"""{"p":[0,0,0],"r":0,"gx":{{gx}}}""");
            Assert.Equal(default(PeerGym), new RoomPeer(Gym: start.Gym).Update(row.RootElement).Gym);
        }
    }

    static string PumpFrame(string pump, string gym = "") => GymFrame(gym) + "\n" + pump;

    static string AirFrame(string air) => PumpFrame("") + "\n" + air;

    [Fact]
    public void AirModeChangesAtRestAndAcceptsOnlyTheWebModes()
    {
        var old = PresenceFrame.Read(Frame())!;
        var climbing = PresenceFrame.Read(AirFrame("3"))!;
        Assert.True(climbing.ChangedFrom(old));
        Assert.True(PresenceFrame.Read(AirFrame("2"))!.ChangedFrom(climbing));
        Assert.True(old.ChangedFrom(climbing));
        Assert.False(climbing.ChangedFrom(climbing));
        Assert.Contains("\"am\":3", climbing.Message);
        foreach (string none in new[] { "", "0" })
            Assert.Equal(old.Message, PresenceFrame.Read(AirFrame(none))!.Message);
        foreach (string bad in new[] { "4", "-1", "1.5", "x", "1\n" })
            Assert.Null(PresenceFrame.Read(AirFrame(bad)));
        var flying = PresenceFrame.Read(PumpFrame("0.5", "6,0.25") + "\n1")!; // with the rows before it in use
        using (var state = JsonDocument.Parse(flying.Message))
        {
            Assert.Equal(1, state.RootElement.GetProperty("am").GetInt32());
            Assert.Equal("0.5", state.RootElement.GetProperty("bp").GetRawText());
        }
        foreach (var (value, expected) in new[] { ("", 0), (",\"am\":0", 0), (",\"am\":4", 0), (",\"am\":\"3\"", 0), (",\"am\":2.5", 0), (",\"am\":1", 1), (",\"am\":3", 3) })
        {
            using var state = JsonDocument.Parse("{\"p\":[0,0,0],\"r\":0" + value + "}");
            Assert.Equal(expected, new RoomPeer(Air: 2).Update(state.RootElement).Air);
        }
    }

    [Fact]
    public void PumpUsesTheWebWireAndClearsWhenMissingOrMalformed()
    {
        var old = PresenceFrame.Read(Frame())!;
        foreach (string none in new[] { "", "0", "-0", "-0.2", "0.004", "NaN", "Infinity", "-Infinity", "1e400", "abc", "0,5", "true", " " })
        {
            var cleared = PresenceFrame.Read(PumpFrame(none));
            Assert.NotNull(cleared); // a cosmetic: a malformed value clears it, the frame stays valid
            Assert.Equal(old.Message, cleared!.Message);
            Assert.Equal(0, cleared.Pump);
        }
        Assert.Equal(old.Message, PresenceFrame.Read(GymFrame(""))!.Message); // a frame from before the pump
        Assert.Null(PresenceFrame.Read(PumpFrame("0.5") + "\n\n")); // no twenty-third row
        Assert.Null(PresenceFrame.Read(PumpFrame("0.5", "9,0"))); // row 20 is still checked
        var both = PresenceFrame.Read(PumpFrame("0.5", "6,0.25"))!;
        using (var state = JsonDocument.Parse(both.Message))
        {
            Assert.Equal("[6,0.25]", state.RootElement.GetProperty("gx").GetRawText());
            Assert.Equal("0.5", state.RootElement.GetProperty("bp").GetRawText());
        }
        // The web sends a new pump value like a new score: a message of its own, but not movement (PlayerRoom.Sync).
        var pumped = PresenceFrame.Read(PumpFrame("0.37"))!;
        Assert.False(pumped.ChangedFrom(old));
        Assert.NotEqual(old.Message, pumped.Message);

        // Both directions against the web's own pumpWire, including halfway values and clamping.
        using var web = JsonDocument.Parse(Node("""
            import { pumpWire } from './src/gympump.js';
            console.log(JSON.stringify([0, .005, .125, .145, .555, .996, 1, 1.5, 7, -0.2, -0.004, .37, '0.5', null, true, [0.5]].map(bp =>
                ({ bp, want: pumpWire(bp), p: [0,0,0], r: 0 }))));
            """));
        foreach (var row in web.RootElement.EnumerateArray())
        {
            var bp = row.GetProperty("bp");
            double want = row.GetProperty("want").GetDouble();
            Assert.Equal(want, new RoomPeer(Pump: 0.9).Update(row).Pump);
            if (bp.ValueKind != JsonValueKind.Number) continue;
            var local = PresenceFrame.Read(PumpFrame(bp.GetRawText()))!;
            Assert.Equal(want, local.Pump);
            using var state = JsonDocument.Parse(local.Message);
            Assert.Equal(want > 0, state.RootElement.TryGetProperty("bp", out var sent));
            if (want > 0) Assert.Equal(row.GetProperty("want").GetRawText(), sent.GetRawText());
        }
        using (var missing = JsonDocument.Parse("""{"p":[0,0,0],"r":0}"""))
            Assert.Equal(0, new RoomPeer(Pump: 0.9).Update(missing.RootElement).Pump);
        using (var nameOnly = JsonDocument.Parse("""{"n":"Klara"}""")) // no position: the figure keeps its last state
            Assert.Equal(0.9, new RoomPeer(Pump: 0.9).Update(nameOnly.RootElement).Pump);
        Assert.Equal("0.13", PeerPump.Text(0.13));
        Assert.Equal("1", PeerPump.Text(1));
        Assert.Equal("0", PeerPump.Text(0));
    }

    // #2720: name-tag rows ("b\t…") and #2656's carried-cat rows ("k\t…") follow the header and figure rows.
    static int Figures(string[] rows) => rows.Count(r => !r.StartsWith("b\t", StringComparison.Ordinal) && !r.StartsWith("k\t", StringComparison.Ordinal) &&
        !r.StartsWith("v\t", StringComparison.Ordinal) && !r.StartsWith("fl\t", StringComparison.Ordinal) && !r.StartsWith("i\t", StringComparison.Ordinal) &&
        !r.StartsWith("cq\t", StringComparison.Ordinal) && !r.StartsWith("jp\t", StringComparison.Ordinal) && !r.StartsWith("sp\t", StringComparison.Ordinal) && !r.StartsWith("dn\t", StringComparison.Ordinal) && !r.StartsWith("gx\t", StringComparison.Ordinal) && !r.StartsWith("bp\t", StringComparison.Ordinal) && !r.StartsWith("am\t", StringComparison.Ordinal) && !r.StartsWith("ty\t", StringComparison.Ordinal) && !r.StartsWith("rc\t", StringComparison.Ordinal) && !r.StartsWith("lv\t", StringComparison.Ordinal)); // (#2704: ridden-vehicle rows, #2698 fishing rows, #2713 held rows, #3002 cue, #3232 jetpack, #3233 suit, #3026 dance, #3011 gym and pump, #2348 typing and lives rows)

    /// <summary>The game has stopped sending frames: waits until the launcher has left the room (MissingGameMs after the last
    /// frame it read). A fixed wait failed when a loaded machine read that frame late: the web's next change then came over
    /// the old connection, and there was no new one.</summary>
    static async Task Dropped(PlayerBridge bridge, CancellationToken ct)
    {
        for (long until = Environment.TickCount64 + 15000; ; await Task.Delay(50, ct))
        {
            string history = bridge.RoomHistory;
            if (history.LastIndexOf(" closed ", StringComparison.Ordinal) > history.LastIndexOf(" connect ", StringComparison.Ordinal)) return;
            Assert.True(Environment.TickCount64 < until, $"the launcher did not leave the room: {history}");
        }
    }

    static async Task<string> Sync(PlayerBridge bridge, string body, string key = "Packet")
    {
        string input = Path.Combine(bridge.DirectoryPath, $"game-{Interlocked.Increment(ref nextPacket)}.csv");
        string output = Path.Combine(bridge.DirectoryPath, "peers.csv");
        try {
            await File.WriteAllTextAsync(input, PresencePacket.Write(body), Encoding.Unicode);
            using var stream = new FileStream(output, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);
            return PresencePacket.Read(stream, key) ?? "";
        } catch (FileNotFoundException) { return ""; }
        catch (DirectoryNotFoundException) { return ""; } // (#2896: a game loop that meets a bridge just closing goes on with the next one)
    }

    [Fact]
    public void ReadsNativeEditorAndShippingStringTables()
    {
        string name = "Åsa, O'Neil %25 " + (char)92 + "n";
        Assert.Equal(name, PresencePacket.DecodeName(PresencePacket.EncodeName(name)));
        string packet = Frame(name: PresencePacket.EncodeName(name));
        string csv = PresencePacket.Write(packet);
        foreach (Encoding encoding in new[] { Encoding.UTF8, Encoding.Unicode }) {
            foreach (string file in new[] { csv, csv.Replace("Key,SourceString", "Key,SourceString,DevNotes").TrimEnd() + ",\"\"\n" }) {
                using var stream = new MemoryStream(encoding.GetPreamble().Concat(encoding.GetBytes(file)).ToArray());
                Assert.Equal(packet, PresencePacket.Read(stream));
                Assert.Equal(name, PresenceFrame.Read(packet)!.Name);
            }
        }
    }

    static async Task<string[]> Until(Func<Task<string>> sample, Func<string[], bool> accept, CancellationToken ct)
    {
        while (true)
        {
            ct.ThrowIfCancellationRequested();
            var rows = (await sample()).Split('\n');
            if (accept(rows)) return rows;
            await Task.Delay(80, ct);
        }
    }

    static async Task<JsonElement> WaitFor(ClientWebSocket ws, Func<JsonElement, bool> accept, CancellationToken ct)
    {
        var buffer = new byte[4096];
        using var packet = new MemoryStream();
        while (true)
        {
            var result = await ws.ReceiveAsync(buffer.AsMemory(), ct);
            Assert.Equal(WebSocketMessageType.Text, result.MessageType);
            packet.Write(buffer, 0, result.Count);
            if (!result.EndOfMessage) continue;
            string text = Encoding.UTF8.GetString(packet.ToArray());
            packet.SetLength(0);
            if (text == "q") continue;
            using var doc = JsonDocument.Parse(text);
            if (accept(doc.RootElement)) return doc.RootElement.Clone();
        }
    }

    static string ReadClock(PlayerBridge bridge)
    {
        try {
            using var stream = File.Open(Path.Combine(bridge.DirectoryPath, "world-time.csv"), FileMode.Open,
                FileAccess.Read, FileShare.Read | FileShare.Delete);
            return PresencePacket.Read(stream) ?? "";
        } catch (FileNotFoundException) { return ""; }
    }

    static async Task<string[]> WaitForClock(PlayerBridge bridge, long revision, CancellationToken ct,
        Func<string[], bool>? accept = null)
    {
        while (true)
        {
            ct.ThrowIfCancellationRequested();
            var fields = ReadClock(bridge).Split('\t');
            if (fields.Length == 6 && fields[1] == revision.ToString(CultureInfo.InvariantCulture) &&
                (accept == null || accept(fields))) return fields;
            await Task.Delay(50, ct);
        }
    }

    static async Task<JsonElement> SetRoomClock(ClientWebSocket web, long q, long stamp, int paused, CancellationToken ct)
    {
        var request = JsonSerializer.SerializeToUtf8Bytes(new { t = "tm", v = 2, k = "set", q, stamp, p = paused, s = 0 });
        JsonElement response;
        while (true)
        {
            await web.SendAsync(request.AsMemory(), WebSocketMessageType.Text, true, ct);
            response = await WaitFor(web, e => e.GetProperty("t").GetString() == "tm", ct);
            // #2896: the room compares wall-clock times (WORLD_TIME.every), and the clock of a WSL machine steps back by
            // seconds now and then: ask again until that time has passed.
            if (!response.TryGetProperty("why", out var refused) || refused.GetString() != "fast") break;
            await Task.Delay(300, ct);
        }
        Assert.False(response.TryGetProperty("why", out var why), why.ValueKind == JsonValueKind.String ? why.GetString() : null);
        Assert.Equal(q + 1, response.GetProperty("q").GetInt64());
        return response;
    }

    static async Task DeleteFixtureDirectory(DirectoryInfo directory)
    {
        // On Windows the editor and crash reporter can still be releasing the log handle immediately
        // after the automation process exits. Retry only this run's private, randomly named directory.
        for (int attempt = 0; ; attempt++)
        {
            try { Directory.Delete(directory.FullName, recursive: true); return; }
            catch (DirectoryNotFoundException) { return; }
            catch (IOException) when (attempt < 40) { await Task.Delay(250); }
        }
    }

    [Fact]
    public async Task LauncherAndWebPeerExchangeMovementAndResumeOneIdentityOnLocalWorker()
    {
        string? engine = Environment.GetEnvironmentVariable("LUNDEN_TEST_UE_EDITOR");
        bool browsers = engine != null || Environment.GetEnvironmentVariable("LUNDEN_TEST_BROWSER_PEERS") == "1";
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(engine != null ? 300 : browsers ? 120 : 25));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node")
        {
            WorkingDirectory = Root(),
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true
        };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        start.ArgumentList.Add("cloudflare/dev.mjs");
        start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-players-");
        bool verified = false;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            await using (var bridge = PlayerBridge.Open(dir.FullName, endpoint))
            {
                Assert.False(File.Exists(Path.Combine(bridge.DirectoryPath, "peers.csv")));
                using var web = new ClientWebSocket();
                web.Options.SetRequestHeader("Origin", "https://solwation.github.io");
                await web.ConnectAsync(new Uri(endpoint + "?n=" + Uri.EscapeDataString(@"Webb\n")), ct);
                var welcome = await WaitFor(web, e => e.GetProperty("t").GetString() == "w", ct);
                Assert.Empty(welcome.GetProperty("ps").EnumerateArray());
                string webId = welcome.GetProperty("i").GetString()!;
                var rows = await Until(() => Sync(bridge, Frame()), r => r[0].Length > 2, ct);
                string nativeId = rows[0][2..];
                // The browser is online before it has sent its first movement sample.
                await Until(() => Sync(bridge, Frame(), "Visitors"), r => r[0] == "2", ct);
                var other = await WaitFor(web, e => e.GetProperty("t").GetString() == "s" && e.GetProperty("i").GetString() == nativeId, ct);
                Assert.Equal(new[] { -4.5, 1.2, 7.25 }, other.GetProperty("p").EnumerateArray().Select(n => n.GetDouble()));
                Assert.Equal("120310101175", other.GetProperty("av").GetString());
                Assert.Equal("u1d1", other.GetProperty("ax").GetString());
                await web.SendAsync(Encoding.UTF8.GetBytes("""{"p":[1,0.45,1],"r":3.14,"pose":1,"look":[0.4,-0.3],"av":"1203101"}""").AsMemory(), WebSocketMessageType.Text, true, ct);
                rows = await Until(() => Sync(bridge, Frame()), r => Figures(r) == 2, ct);
                var peer = rows[1].Split('\t');
                Assert.Equal(new[] { webId, @"Webb%5Cn", "1203101", "100", "100", "45" }, peer[..6]);
                Assert.Equal("1", peer[10]);
                using (var stream = File.Open(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete)) {
                    var eventRows = PresencePacket.Read(stream, "Events")!.Split('\n').Select(row => row.Split('\t')).ToArray();
                    Assert.All(eventRows, row => Assert.Equal(4, row.Length));
                    Assert.Contains(eventRows, row => row[1] == "w" && row[2] == nativeId);
                    var movement = eventRows.Last(row => row[1] == "s" && row[2] == webId);
                    using var payload = JsonDocument.Parse(movement[3]);
                    Assert.Equal("1203101", payload.RootElement.GetProperty("av").GetString());
                }
                Assert.InRange(double.Parse(peer[11], CultureInfo.InvariantCulture), -22.93, -22.90);
                // #3417: change only the appearance. Check the real Worker and
                // the row passed to the Unreal receiver in the opposite direction.
                foreach (var sample in AvatarCases())
                {
                    string code = (string)sample[0], ext = (string)sample[1];
                    string av = new(code.TakeWhile(char.IsAsciiDigit).ToArray());
                    var state = JsonSerializer.SerializeToUtf8Bytes(new { p = new[] {1, 0.45, 1}, r = 3.14, av, ax = ext });
                    await web.SendAsync(state.AsMemory(), WebSocketMessageType.Text, true, ct);
                    await Until(() => Sync(bridge, Frame(appearance: code)),
                        r => r.Any(line => line.StartsWith(webId + "\t") && line.Split('\t')[2] == av + ext), ct);
                    await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == nativeId &&
                        m.TryGetProperty("av", out var a) && a.GetString() == av && m.GetProperty("ax").GetString() == ext, ct);
                }
                // #3232: both peers change only the pack, then return to the previous frame format.
                foreach (int mode in new[] { 1, 2, 0 })
                {
                    string jet = mode == 0 ? Frame() : JetpackFrame(mode.ToString(CultureInfo.InvariantCulture));
                    string state = mode == 0 ? """{"p":[1,0.45,1],"r":3.14}""" :
                        $$"""{"p":[1,0.45,1],"r":3.14,"jp":{{mode}}}""";
                    await web.SendAsync(Encoding.UTF8.GetBytes(state).AsMemory(), WebSocketMessageType.Text, true, ct);
                    await Until(() => Sync(bridge, jet), r => r.Contains($"jp\t{webId}\t{mode}"), ct);
                    await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == nativeId &&
                        (m.TryGetProperty("jp", out var jp) ? jp.GetInt32() == mode : mode == 0), ct);
                }
                // #3233: an older state without sp must also take the suit off.
                foreach (bool worn in new[] { true, false })
                {
                    string frame = worn ? JetpackFrame("") + "\n1" : Frame();
                    string state = worn ? """{"p":[1,0.45,1],"r":3.14,"sp":true}""" : """{"p":[1,0.45,1],"r":3.14}""";
                    await web.SendAsync(Encoding.UTF8.GetBytes(state).AsMemory(), WebSocketMessageType.Text, true, ct);
                    await Until(() => Sync(bridge, frame), r => r.Contains($"sp\t{webId}\t{(worn ? 1 : 0)}"), ct);
                    await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == nativeId &&
                        (m.TryGetProperty("sp", out var sp) ? worn && sp.ValueKind == JsonValueKind.True : !worn), ct);
                }
                // #3026: both peers dance, change dance and stop.
                foreach (int dance in new[] { 1, 2, 0 })
                {
                    string frame = dance == 0 ? Frame() : DanceFrame(dance.ToString(CultureInfo.InvariantCulture));
                    string state = dance == 0 ? """{"p":[1,0.45,1],"r":3.14}""" : $$"""{"p":[1,0.45,1],"r":3.14,"dn":{{dance}}}""";
                    await web.SendAsync(Encoding.UTF8.GetBytes(state).AsMemory(), WebSocketMessageType.Text, true, ct);
                    await Until(() => Sync(bridge, frame), r => r.Contains($"dn\t{webId}\t{dance}"), ct);
                    await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == nativeId &&
                        (m.TryGetProperty("dn", out var dn) ? dn.GetInt32() == dance : dance == 0), ct);
                }
                // #3011: only gym effort changes, then both players go back to legacy frames.
                foreach (var (phase, expected) in new[] { ("0", "0"), ("0.125", "0.13"), ("", "") })
                {
                    string frame = phase == "" ? Frame() : GymFrame("6," + phase);
                    string state = phase == "" ? """{"p":[1,0.45,1],"r":3.14}""" :
                        $$"""{"p":[1,0.45,1],"r":3.14,"gx":[4,{{phase}}]}""";
                    await web.SendAsync(Encoding.UTF8.GetBytes(state).AsMemory(), WebSocketMessageType.Text, true, ct);
                    string pair = phase == "" ? "0\t0" : "4\t" + expected;
                    await Until(() => Sync(bridge, frame), r => r.Contains($"gx\t{webId}\t{pair}"), ct);
                    await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == nativeId &&
                        (m.TryGetProperty("gx", out var gx) ? gx.GetRawText() == $"[6,{expected}]" : phase == ""), ct);
                }
                // #3011: only the arm pump changes (the web relays bp beside the score), then both go back to legacy frames.
                foreach (var (pump, expected) in new[] { ("0.5", "0.5"), ("0.125", "0.13"), ("", "0") })
                {
                    string frame = pump == "" ? Frame() : PumpFrame(pump);
                    string state = pump == "" ? """{"p":[1,0.45,1],"r":3.14}""" : $$"""{"p":[1,0.45,1],"r":3.14,"bp":{{pump}}}""";
                    await web.SendAsync(Encoding.UTF8.GetBytes(state).AsMemory(), WebSocketMessageType.Text, true, ct);
                    await Until(() => Sync(bridge, frame), r => r.Contains($"bp\t{webId}\t{expected}"), ct);
                    await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == nativeId &&
                        (m.TryGetProperty("bp", out var bp) ? bp.GetRawText() == expected : pump == ""), ct);
                }
                // #3233: both peers climb, swing, fly and land, then go back to legacy frames.
                foreach (int air in new[] { 3, 2, 1, 0 })
                {
                    string frame = air == 0 ? Frame() : AirFrame(air.ToString(CultureInfo.InvariantCulture));
                    string state = air == 0 ? """{"p":[1,0.45,1],"r":3.14}""" : $$"""{"p":[1,0.45,1],"r":3.14,"am":{{air}}}""";
                    await web.SendAsync(Encoding.UTF8.GetBytes(state).AsMemory(), WebSocketMessageType.Text, true, ct);
                    await Until(() => Sync(bridge, frame), r => r.Contains($"am\t{webId}\t{air}"), ct);
                    await WaitFor(web, m => m.GetProperty("t").GetString() == "s" && m.GetProperty("i").GetString() == nativeId &&
                        (m.TryGetProperty("am", out var am) ? am.GetInt32() == air : air == 0), ct);
                }
                // The published browser welcome and tm messages stay the real room v2 contract.
                var initialClock = welcome.GetProperty("tm");
                Assert.Equal(2, initialClock.GetProperty("v").GetInt32());
                long initialRevision = initialClock.GetProperty("q").GetInt64();
                await WaitForClock(bridge, initialRevision, ct);
                var midnight = new DateTimeOffset(DateTime.UtcNow.Date.AddDays(1), TimeSpan.Zero);
                long beforeMidnight = midnight.ToUnixTimeMilliseconds() - 150;
                var stopped = await SetRoomClock(web, initialRevision, beforeMidnight, 1, ct);
                Assert.Equal(beforeMidnight, stopped.GetProperty("stamp").GetInt64());
                long pausedRevision = initialRevision + 1;
                var paused = await WaitForClock(bridge, pausedRevision, ct);
                Assert.Equal(new[] { "1", pausedRevision.ToString(CultureInfo.InvariantCulture), beforeMidnight.ToString(CultureInfo.InvariantCulture) }, paused[..3]);
                Assert.Equal(new[] { "1", "0" }, paused[4..]);
                await Sync(bridge, "away");
                await WaitFor(web, e => e.TryGetProperty("aw", out var value) && value.GetInt32() == 1, ct);
                await Until(() => Sync(bridge, "away", "Visitors"), r => r[0] == "0", ct);
                Assert.Equal(string.Join('\t', paused), ReadClock(bridge));
                await Until(() => Sync(bridge, Frame()), r => r[0] == "1\t" + nativeId, ct);
                var pausedWelcome = await WaitForClock(bridge, pausedRevision, ct, f => f[3] != paused[3]);
                Assert.Equal(paused[..3], pausedWelcome[..3]);
                Assert.Equal(paused[4..], pausedWelcome[4..]);
                paused = pausedWelcome;
                await WaitFor(web, e => e.GetProperty("t").GetString() == "s" && e.GetProperty("i").GetString() == nativeId &&
                    (!e.TryGetProperty("aw", out var away) || away.GetInt32() == 0), ct);
                await Sync(bridge, "away");
                await WaitFor(web, e => e.TryGetProperty("aw", out var away) && away.GetInt32() == 1, ct);
                await Until(() => Sync(bridge, "away", "Visitors"), r => r[0] == "0", ct);
                await Task.Delay(260, ct); // Worker's published time-control interval
                var resumed = await SetRoomClock(web, pausedRevision, beforeMidnight, 0, ct);
                Assert.Equal(0, resumed.GetProperty("p").GetInt32());
                // Reconnect after the running timeline has crossed midnight: ask the room, whose wall clock can step (#2896).
                var ask = JsonSerializer.SerializeToUtf8Bytes(new { t = "tm", v = 2, k = "get", q = pausedRevision + 1 });
                do {
                    await Task.Delay(300, ct);
                    await web.SendAsync(ask.AsMemory(), WebSocketMessageType.Text, true, ct);
                } while ((await WaitFor(web, e => e.GetProperty("t").GetString() == "tm", ct)).GetProperty("stamp").GetInt64() < midnight.ToUnixTimeMilliseconds());
                Assert.Equal(string.Join('\t', paused), ReadClock(bridge));
                rows = await Until(() => Sync(bridge, Frame(x: 210)), r => r[0] == "1\t" + nativeId && Figures(r) == 2, ct);
                Assert.Equal(nativeId, rows[0][2..]);
                var running = await WaitForClock(bridge, pausedRevision + 1, ct);
                Assert.True(long.Parse(running[2], CultureInfo.InvariantCulture) >= midnight.ToUnixTimeMilliseconds());
                Assert.Equal(new[] { "0", "0" }, running[4..]);
                await WaitFor(web, e => e.GetProperty("t").GetString() == "s" && e.GetProperty("i").GetString() == nativeId &&
                    e.GetProperty("p")[0].GetDouble() == 2.1, ct);
                // #2837: the game asks for noon; the room takes it and every client gets the same date's 12 o'clock.
                long date = long.Parse(running[2], CultureInfo.InvariantCulture) / 86_400_000;
                await Sync(bridge, "shared\ttm\t24"); // (no such hour: nothing is asked)
                await Sync(bridge, "shared\ttm\t12");
                var noon = await WaitFor(web, e => e.GetProperty("t").GetString() == "tm" && e.GetProperty("q").GetInt64() > pausedRevision + 1, ct);
                Assert.Equal(nativeId, noon.GetProperty("i").GetString());
                Assert.InRange(noon.GetProperty("stamp").GetInt64() - date * 86_400_000, 12 * 3_600_000, 12 * 3_600_000 + 5_000);
                await WaitForClock(bridge, pausedRevision + 2, ct);
                await web.CloseAsync(WebSocketCloseStatus.NormalClosure, "", ct);
                await Until(() => Sync(bridge, Frame(x: 210)), r => Figures(r) == 1, ct);
                await Until(() => Sync(bridge, Frame(x: 210), "Visitors"), r => r[0] == "1", ct);
            }
            if (browsers) {
                await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
                using var editor = engine == null ? null : new LiveNetworkEditor(engine, Root(), dir.FullName, bridge);
                if (editor != null) await editor.Ready(bridge.DirectoryPath, ct);
                var test = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardError = true };
                test.ArgumentList.Add("tools/unreal-engine/tests/network-browser-peers.cjs");
                test.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
                test.ArgumentList.Add(bridge.DirectoryPath);
                if (editor != null) test.ArgumentList.Add("pie");
                using var browserTest = Process.Start(test)!;
                var stdout = browserTest.StandardOutput.ReadToEndAsync(ct);
                var stderr = browserTest.StandardError.ReadToEndAsync(ct);
                try {
                    await browserTest.WaitForExitAsync(ct);
                    await Task.WhenAll(stdout, stderr);
                    Assert.True(browserTest.ExitCode == 0, $"Browser fixture exited {browserTest.ExitCode}: {await stderr}");
                    Console.WriteLine((await stdout).TrimEnd());
                    if (editor != null) await editor.Verify(ct);
                } finally {
                    if (!browserTest.HasExited) browserTest.Kill(entireProcessTree: true);
                    await browserTest.WaitForExitAsync();
                }
            }
            verified = true;
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            if (verified) await DeleteFixtureDirectory(dir);
            else if (engine != null) Console.Error.WriteLine("Private Unreal failure report retained at " + dir.FullName);
            else {
                // Cleanup must not replace a failed behavior assertion with a file-sharing exception.
                try { await DeleteFixtureDirectory(dir); }
                catch (IOException) { Console.Error.WriteLine("Temporary test files retained at " + dir.FullName); }
            }
        }
    }
}
