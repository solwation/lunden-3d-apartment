using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2698 / #3038: caught fish in the room's drop journal, between the Windows game (through the launcher's SharedFish) and
// the web's SharedFish (src/sharedfishclient.js) on real CaughtFish objects, over the local Worker (cloudflare/dev.mjs)
// (tools/unreal-engine/tests/fish-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    const string FishId = "0123456789abcdef0123456789abcdef";

    static string Catches(params (string Id, bool Held, bool Foreign, string Sp, int Cm, double Ck, int B, double X, double Y, double Z, double Yaw)[] c) =>
        string.Join('\t', ["shared", "df", "s", c.Length.ToString(CultureInfo.InvariantCulture),
            .. c.SelectMany(f => new[] { f.Id, f.Held ? "1" : "0", f.Foreign ? "1" : "0", f.Sp, f.Cm.ToString(CultureInfo.InvariantCulture),
                f.Ck.ToString(CultureInfo.InvariantCulture), f.Ck > 0 ? "pan" : "grill", f.B.ToString(CultureInfo.InvariantCulture),
                f.X.ToString(CultureInfo.InvariantCulture), f.Y.ToString(CultureInfo.InvariantCulture), f.Z.ToString(CultureInfo.InvariantCulture),
                "0", f.Yaw.ToString(CultureInfo.InvariantCulture), "0" })]);

    sealed class Closing(Func<ValueTask> close) : IAsyncDisposable { public ValueTask DisposeAsync() => close(); }

    [Fact]
    public void TheFishingRowIsTheWebsHeldRodAndFloat()
    {
        string Fishing(string row) => Frame(x: 2350, y: 10900, z: -549) + "\n\n\n" + row;
        Assert.DoesNotContain("\"fb\"", PresenceFrame.Read(Fishing(""))!.Message);
        Assert.Contains("\"hi\":\"rod\"", PresenceFrame.Read(Fishing("r"))!.Message);
        var cast = PresenceFrame.Read(Fishing("r,2400.4,11500,-560.26,1"))!;
        Assert.Contains("\"hi\":\"rod\",\"fb\":[24,-5.6,115,1]", cast.Message);
        Assert.True(cast.ChangedFrom(PresenceFrame.Read(Fishing("r,2400.4,11500,-560.26,0"))));
        foreach (string bad in new[] { "x", "r,1,2,3", "r,1,2,3,2", "r,NaN,2,3,0", "r,1,2,3e9,0" })
            Assert.Null(PresenceFrame.Read(Fishing(bad)));
        using var web = JsonDocument.Parse("""{"p":[1,2,3],"r":0,"hi":"rod","fb":[24,-5.6,115.25,1]}""");
        Assert.Equal("1\t2400\t11525\t-560\t1\t1", PeerFloat.Row(web.RootElement));
        using var holding = JsonDocument.Parse("""{"p":[1,2,3],"r":0,"hi":"rod"}""");
        Assert.Equal("0\t0\t0\t0\t0\t1", PeerFloat.Row(holding.RootElement));
        using var none = JsonDocument.Parse("""{"p":[1,2,3],"r":0,"fb":[1,2,3,5]}""");
        Assert.Equal(PeerFloat.None, PeerFloat.Row(none.RootElement));
    }

    [Fact]
    public async Task FloatsBiteAndLinesGoBothWaysAndAfterAReconnect()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(100) + TimeSpan.FromMilliseconds(int.TryParse(Environment.GetEnvironmentVariable("LUNDEN_FLOAT_HOLD_MS"), out int hold) ? hold : 0));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        // (LUNDEN_FLOAT_PORT / LUNDEN_FLOAT_HOLD_MS: a fixed port, and a pause with the game's float on the water and the web's
        // too, for the web and Unreal pictures: capture-peer-float-web.cjs)
        if (int.TryParse(Environment.GetEnvironmentVariable("LUNDEN_FLOAT_PORT"), out int fixedPort)) port = fixedPort;
        int.TryParse(Environment.GetEnvironmentVariable("LUNDEN_FLOAT_HOLD_MS"), out int holdMs);
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-float-");
        var log = new List<string>();
        int step = 0;
        TvWebPlayer? seenBy = null;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            await using var web = await TvWebPlayer.Join(port, "Webb", [34, -6.3, 117.1], ct, "tools/unreal-engine/tests/fish-web-client.mjs");
            seenBy = web;
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string fishing = "";
            bool playing = true;
            string Body() => Frame(x: 3103, y: 11709, z: -634) + "\n\n\n" + Volatile.Read(ref fishing);
            async Task<string[]> Rows() => (await Sync(bridge, Body())).Split('\n');
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Rows(); await Task.Delay(100, ct); } }, ct);
            async Task<string[]> Until(Func<string[], bool> ready, string what)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 15000; ; await Task.Delay(80, ct))
                {
                    last = (await Rows()).Where(r => r.StartsWith("fl\t", StringComparison.Ordinal)).ToArray();
                    if (ready(last)) return last;
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"{what}: {string.Join(" | ", last)}");
                }
            }
            string game = (await web.Next(e => e.TryGetProperty("seen", out _), ct)).GetProperty("seen").GetString()!;
            bool Sees(JsonElement e, Func<JsonElement, bool> what) => e.TryGetProperty("seen", out var s) && s.GetString() == game && what(e);
            static double[]? Fb(JsonElement e) => e.GetProperty("fb").ValueKind == JsonValueKind.Array ? e.GetProperty("fb").EnumerateArray().Select(v => v.GetDouble()).ToArray() : null;
            // 1. the game takes the rod, casts, gets a bite and reels in: the web player sees hi 'rod' and the float (fishing.js updateRemote)
            Volatile.Write(ref fishing, "r");
            step = 1; await web.Next(e => Sees(e, s => s.GetProperty("hi").ValueKind == JsonValueKind.String && s.GetProperty("hi").GetString() == "rod" && Fb(s) == null), ct);
            Volatile.Write(ref fishing, "r,3102.73,12144.38,-699.31,0");
            var seen = await web.Next(e => Sees(e, s => Fb(s) is [31.03, -6.99, 121.44, 0]), ct);
            log.Add("web sees the game's float " + seen.GetRawText());
            Volatile.Write(ref fishing, "r,3102.73,12144.38,-699.31,1");
            step = 2; await web.Next(e => Sees(e, s => Fb(s) is [31.03, -6.99, 121.44, 1]), ct);
            Volatile.Write(ref fishing, "r");
            step = 3; await web.Next(e => Sees(e, s => Fb(s) == null), ct);
            // 2. the web player fishes: the game gets the "fl" row (float, Unreal cm, bite, rod)
            string me = web.Id;
            await web.Do(new { rod = true });
            step = 4; await Until(r => r.Contains($"fl\t{me}\t0\t0\t0\t0\t0\t1"), "the web's rod");
            await web.Do(new { @float = new[] { 34.03, -6.99, 121.44, 0 } });
            var rows = await Until(r => r.Contains($"fl\t{me}\t1\t3403\t12144\t-699\t0\t1"), "the web's float");
            log.Add("game sees the web's float " + string.Join(" | ", rows));
            await web.Do(new { @float = new[] { 34.03, -6.99, 121.44, 1 } });
            step = 5; await Until(r => r.Contains($"fl\t{me}\t1\t3403\t12144\t-699\t1\t1"), "the web's bite");
            if (holdMs > 0)
            {
                Volatile.Write(ref fishing, "r,3102.73,12144.38,-699.31,0");
                await web.Do(new { @float = new[] { 34.03, -6.99, 121.44, 0 } });
                log.Add("holding for the pictures");
                await Task.Delay(holdMs, ct);
            }
            // 3. the game drops out with its float on the water and comes back: the web sees it again
            Volatile.Write(ref fishing, "r,3102.73,12144.38,-699.31,0");
            step = 6; await web.Next(e => Sees(e, s => Fb(s) is [31.03, -6.99, 121.44, 0]), ct);
            async Task<string[]> Shared() => (await Sync(bridge, Body(), "Shared")).Split('\n');
            string welcomes = (await Shared()).FirstOrDefault(r => r.StartsWith("things\t", StringComparison.Ordinal)) ?? "";
            Volatile.Write(ref playing, false);
            await Task.Delay(3600, ct);
            Volatile.Write(ref playing, true);
            for (long until = Environment.TickCount64 + 15000; (await Shared()).FirstOrDefault(r => r.StartsWith("things\t", StringComparison.Ordinal)) is not { } now || now == welcomes; await Task.Delay(100, ct))
                Assert.True(Environment.TickCount64 < until, $"no new connection: {bridge.RoomHistory}");
            step = 6; var back = await web.Next(e => e.TryGetProperty("seen", out _) && Fb(e) is [31.03, -6.99, 121.44, 0], ct);
            string again = back.GetProperty("seen").GetString()!;
            log.Add($"after the reconnect the game is {again} (was {game}): " + back.GetRawText());
            step = 7; await Until(r => r.Contains($"fl\t{me}\t1\t3403\t12144\t-699\t1\t1"), "the web's float after the reconnect");
            // 4. the budget: at most 6 states a second from the game, no identical state twice within 2 s
            await Task.Delay(2500, ct);
            await web.Do(new { rate = 1 });
            var rate = await web.Next(e => e.TryGetProperty("rate", out _), ct);
            var dupes = await web.Next(e => e.TryGetProperty("dupes", out _), ct);
            log.Add("rate " + rate.GetRawText() + " " + dupes.GetRawText());
            foreach (string id in new[] { game, again })
            {
                if (rate.GetProperty("rate").TryGetProperty(id, out var most)) Assert.InRange(most.GetInt32(), 1, 6);
                Assert.False(dupes.GetProperty("dupes").TryGetProperty(id, out _), "duplicate states from " + id);
            }
        }
        catch (Exception) when (seenBy != null)
        {
            log.Add($"failed at step {step}; the web saw last: " + string.Join(" | ", seenBy.Seen.TakeLast(4).Select(e => e.GetRawText())));
            throw;
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_FLOAT_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }

    [Fact]
    public void CatchesAreTheDropJournalsOwn()
    {
        var room = new SharedRoom();
        string lying = Catches((FishId, false, false, "abborre", 23, 0, 0, 23220, 6440, -535, 90));
        Assert.True(room.Offer(lying));
        Assert.Null(room.Next()); // (nothing before the welcome's journal)
        foreach (string bad in new[] { Catches(("not-hex", false, false, "abborre", 23, 0, 0, 0, 0, 0, 0)),
                     Catches((FishId, false, false, "haj", 23, 0, 0, 0, 0, 0, 0)), Catches((FishId, false, false, "abborre", 99, 0, 0, 0, 0, 0, 0)),
                     "shared\tdf\ts\t1\t" + FishId })
            Assert.False(room.Offer(bad), bad);
        using (var w = JsonDocument.Parse("""{"t":"w","i":"self","sharedFish":{"v":1,"rows":[]}}"""))
            room.Receive("w", w.RootElement, id => id);
        using var put = JsonDocument.Parse(room.Next()!.Json);
        var m = put.RootElement;
        Assert.Equal("put", m.GetProperty("k").GetString());
        Assert.Equal(FishId, m.GetProperty("id").GetString());
        Assert.Equal(0, m.GetProperty("r").GetInt64());
        Assert.Matches("^[a-f0-9]{32}$", m.GetProperty("key").GetString()!);
        Assert.Equal("""{"sp":"abborre","cm":23,"ck":0,"by":"grill","b":0}""", m.GetProperty("d").GetRawText());
        Assert.Equal(ThingSpace.WebPlace(23220, 6440, -535), m.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray());
        Assert.Null(room.Next()); // (one request at a time, sent again only after 1.8 s)
        string key = m.GetProperty("key").GetString()!;
        long n = m.GetProperty("n").GetInt64();
        using (var ok = JsonDocument.Parse($$$"""{"t":"df","v":1,"n":{{{n}}},"ok":true,"row":{"id":"{{{FishId}}}","r":1,"mode":"world","d":{"sp":"abborre","cm":23,"ck":0,"by":"grill","b":0},"p":[232.2,-5.35,64.4],"q":[0,0.707,0,0.707],"who":"self","until":1}}"""))
            room.Receive("df", ok.RootElement, id => id);
        var rows = room.Snapshot("self").Split('\n');
        Assert.Contains(rows, r => r.StartsWith($"dfo\t{FishId}\tworld\t1\tabborre\t23\t0\tgrill\t0\t23220\t6440\t-535\t", StringComparison.Ordinal));
        Assert.DoesNotContain(rows, r => r.StartsWith("dfx", StringComparison.Ordinal));
        // somebody else takes it: the game lets it go
        using (var taken = JsonDocument.Parse($$$"""{"t":"df","v":1,"row":{"id":"{{{FishId}}}","r":2,"mode":"held","d":{"sp":"abborre","cm":23,"ck":0,"by":"grill","b":0},"p":[232.2,-5.35,64.4],"q":[0,0.707,0,0.707],"who":"web","until":1}}"""))
            room.Receive("df", taken.RootElement, id => id);
        Assert.Contains("dfx\t" + FishId, room.Snapshot("self").Split('\n'));
        Assert.True(room.Offer("shared\tdf\ts\t0"));
        Assert.Null(room.Next()); // (not ours to consume)
        _ = key;
    }

    [Fact]
    public async Task CatchesGoThroughTheDropJournalBothWaysAndAfterAReconnect()
    {
        int.TryParse(Environment.GetEnvironmentVariable("LUNDEN_FISH_HOLD_MS"), out int holdMs);
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(180) + TimeSpan.FromMilliseconds(holdMs));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        // (LUNDEN_FISH_PORT / LUNDEN_FISH_HOLD_MS: a fixed port, and a pause with the game's fish lying in the room, for the
        // web picture of docs/verification/2698)
        if (int.TryParse(Environment.GetEnvironmentVariable("LUNDEN_FISH_PORT"), out int fixedPort)) port = fixedPort;
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-fish-");
        var log = new List<string>();
        const string Client = "tools/unreal-engine/tests/fish-web-client.mjs";
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // both on the north bank of Höje å under the road bridge by the rod (FISHING.home 23.8, 109.4); the game's feet in Unreal cm
            double[] webAt = [23.2, -5.49, 108.6];
            await using var web = await TvWebPlayer.Join(port, "Webb", webAt, ct, Client);
            await web.Next(e => e.TryGetProperty("ready", out var r) && r.GetBoolean(), ct);
            var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            await using var closeBridge = new Closing(() => bridge.DisposeAsync());
            string frame = Frame(x: 2350, y: 10900, z: -549);
            string catches = "shared\tdf\ts\t0";
            bool playing = true;
            int sentPackets = 0;
            async Task<string[]> Rows() => (await Sync(bridge, Volatile.Read(ref frame), "Shared")).Split('\n');
            var frames = Task.Run(async () =>
            {
                while (!ct.IsCancellationRequested)
                {
                    if (Volatile.Read(ref playing)) { await Rows(); await Sync(bridge, Volatile.Read(ref catches)); Interlocked.Increment(ref sentPackets); }
                    await Task.Delay(150, ct);
                }
            }, ct);
            async Task<string[]> Until(Func<string[], bool> ready, string what)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 20000; ; await Task.Delay(80, ct))
                {
                    last = (await Rows()).Where(r => r.StartsWith("df", StringComparison.Ordinal) || r.Contains("\tdfno\t", StringComparison.Ordinal)).ToArray();
                    if (ready(last)) return last;
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"{what}: {string.Join(" | ", last)}");
                }
            }
            static string[]? Row(string[] rows, string id) => rows.FirstOrDefault(r => r.StartsWith($"dfo\t{id}\t", StringComparison.Ordinal))?.Split('\t');
            JsonElement? WebRow(JsonElement e, string id) =>
                e.TryGetProperty("rows", out var rows) ? rows.EnumerateArray().Where(r => r.GetProperty("id").GetString() == id).Select(r => (JsonElement?)r).FirstOrDefault() : null;

            await Until(r => r.Contains("df\t1"), "the journal");
            // 1. a catch laid on the bank in the game is a room row the web player sees (and shows: SharedFish.update)
            Volatile.Write(ref catches, Catches((FishId, false, false, "abborre", 23, 0, 0, 2400, 10960, -547, 90)));
            var rows = await Until(r => Row(r, FishId) is ["dfo", _, "world", "1", ..], "the game's put");
            var seen = await web.Next(e => WebRow(e, FishId) is { } r && r.GetProperty("mode").GetString() == "world"
                && e.GetProperty("fish").EnumerateArray().Any(f => f.GetProperty("id").GetString() == FishId && f.GetProperty("foreign").GetBoolean()), ct);
            var wr = WebRow(seen, FishId)!.Value;
            log.Add("web sees " + wr.GetRawText());
            Assert.Equal("""{"sp":"abborre","cm":23,"ck":0,"by":"grill","b":0}""", wr.GetProperty("d").GetRawText());
            Assert.Equal(ThingSpace.WebPlace(2400, 10960, -547), wr.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray());
            if (holdMs > 0) await Task.Delay(holdMs, ct);
            // 2. the web player takes it (an owner switch): the game is told to let it go
            await web.Do(new { take = FishId });
            rows = await Until(r => r.Contains("dfx\t" + FishId) && Row(r, FishId) is ["dfo", _, "held", "0", ..], "the web's take");
            Volatile.Write(ref catches, "shared\tdf\ts\t0");
            // 3. the web lays it down again; the game shows it as the room's and takes it back
            await Task.Delay(400, ct);
            await web.Do(new { put = new[] { 23.7, -5.49, 109.3, 1.0 } });
            rows = await Until(r => Row(r, FishId) is ["dfo", _, "world", "0", ..], "the web's put");
            var at = Row(rows, FishId)!;
            Volatile.Write(ref catches, Catches((FishId, true, true, "abborre", 23, 0, 0,
                double.Parse(at[9], CultureInfo.InvariantCulture), double.Parse(at[10], CultureInfo.InvariantCulture), double.Parse(at[11], CultureInfo.InvariantCulture), 0)));
            rows = await Until(r => Row(r, FishId) is ["dfo", _, "held", "1", ..] && !r.Contains("dfx\t" + FishId), "the game's take");
            await web.Next(e => WebRow(e, FishId) is { } r && r.GetProperty("mode").GetString() == "held"
                && !e.GetProperty("fish").EnumerateArray().Any(f => f.GetProperty("id").GetString() == FishId), ct);
            // 4. the game drops out holding it; after the reconnect it holds it again (resume with its key)
            string welcomes = (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal));
            Volatile.Write(ref playing, false);
            await web.Next(e => WebRow(e, FishId) is { } r && r.GetProperty("who").GetString() == "", ct);
            Volatile.Write(ref playing, true);
            for (long until = Environment.TickCount64 + 15000; (await Rows()).FirstOrDefault(r => r.StartsWith("things\t", StringComparison.Ordinal)) is not { } now || now == welcomes; await Task.Delay(100, ct))
                Assert.True(Environment.TickCount64 < until, $"no new connection: {bridge.RoomHistory}");
            rows = await Until(r => Row(r, FishId) is ["dfo", _, "held", "1", ..], "held again after the reconnect");
            log.AddRange(rows);
            // 4b. a new launcher (the same user data): the key from shared-fish-keys.json resumes it again
            Volatile.Write(ref playing, false);
            await Task.Delay(300, ct);
            await bridge.DisposeAsync();
            Assert.Contains(FishId, await File.ReadAllTextAsync(Path.Combine(dir.FullName, "shared-fish-keys.json"), ct));
            await web.Next(e => WebRow(e, FishId) is { } r && r.GetProperty("who").GetString() == "", ct);
            bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            Volatile.Write(ref playing, true);
            rows = await Until(r => Row(r, FishId) is ["dfo", _, "held", "1", ..], "held again after a new launcher");
            log.Add("after a new launcher: " + string.Join(" | ", rows));
            // 5. eaten up in the game: consumed, gone for the web player too
            Volatile.Write(ref catches, "shared\tdf\ts\t0");
            await Until(r => Row(r, FishId) == null, "the consume");
            var gone = await web.Next(e => WebRow(e, FishId) is { } r && r.GetProperty("mode").GetString() == "gone", ct);
            log.Add("web after the meal " + WebRow(gone, FishId)!.Value.GetRawText());
            // never a refusal (no duplicate request, none too fast for SHARED_FISH.everyMs)
            Assert.DoesNotContain(web.Seen, e => e.TryGetProperty("said", out var s) && s.ValueKind == JsonValueKind.String && s.GetString()!.Contains("Vänta"));
            Assert.DoesNotContain((await Rows()), r => r.Contains("\tdfno\t", StringComparison.Ordinal));
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_FISH_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
