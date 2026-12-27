using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2715: shared Nerf between the game and a web player over the local Worker (cloudflare/dev.mjs): the weapon `h` both ways, a
// dart that hits (the room's `hit` with its award to the shooter, `hurt` and a life off the target), a miss, the other's dart
// drawn, and a reconnect after away that keeps the lives. The web player comes from the web's fight rules
// (tools/unreal-engine/tests/nerf-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    [Fact]
    public void NerfShotsUseTheWebWire()
    {
        var armed = PresenceFrame.Read(HeldFrame("nerf"))!;
        using (var m = JsonDocument.Parse(armed.Message))
        {
            Assert.Equal("nerf", m.RootElement.GetProperty("h").GetString());
            Assert.False(m.RootElement.TryGetProperty("hi", out _)); // a weapon is `h`, never a held category
        }
        Assert.True(armed.ChangedFrom(PresenceFrame.Read(HeldFrame(""))));
        Assert.Null(PresenceFrame.Read(HeldFrame("Nerf")));
        using (var row = JsonDocument.Parse("""{"t":"s","i":"A","p":[1,0,1],"r":0,"h":"nerf","hi":"cup"}"""))
            Assert.Equal("nerf", new RoomPeer().Update(row.RootElement).Held);
        using (var row = JsonDocument.Parse("""{"t":"s","i":"A","p":[1,0,1],"r":0,"h":"jetpack"}"""))
            Assert.Equal("", new RoomPeer().Update(row.RootElement).Held); // (not a COMBAT.weapons key; #3233: the suit's web is one)

        // the game's offer in Unreal cm and axes -> combat.js's rounded launch in web metres
        string? json = NerfShot.Offer("shared\ta\tnerf\t-450.4\t725.26\t260\t0.6\t0\t0.8\t30\tB7".Split('\t'));
        using (var m = JsonDocument.Parse(json!))
        {
            var r = m.RootElement;
            Assert.Equal("a", r.GetProperty("t").GetString());
            Assert.Equal("nerf", r.GetProperty("w").GetString());
            Assert.Equal(new[] { -4.5, 2.6, 7.25 }, r.GetProperty("o").EnumerateArray().Select(v => v.GetDouble()));
            Assert.Equal(new[] { 0.6, 0.8, 0.0 }, r.GetProperty("d").EnumerateArray().Select(v => v.GetDouble()));
            Assert.Equal(30, r.GetProperty("s").GetDouble());
            Assert.Equal("B7", r.GetProperty("to").GetString());
        }
        using (var m = JsonDocument.Parse(NerfShot.Offer("shared\ta\tnerf\t0\t0\t100\t1\t0\t0\t30\t".Split('\t'))!))
            Assert.False(m.RootElement.TryGetProperty("to", out _)); // a miss
        foreach (string bad in new[] { "shared\ta\tjetpack\t0\t0\t0\t1\t0\t0\t30\t", "shared\ta\tnerf\t0\t0\t0\t0\t0\t0\t30\t",
                     "shared\ta\tnerf\t0\t0\t0\t1\t0\t0\t90\t", "shared\ta\tnerf\t0\t0\t0\t1\t0\t0\t30" })
            Assert.Null(NerfShot.Offer(bad.Split('\t')));

        using (var m = JsonDocument.Parse("""{"t":"a","i":"W","w":"nerf","o":[-4.5,1.4,1.5],"d":[0,0,1],"s":30}"""))
            Assert.Equal(new[] { "-450", "150", "140", "0", "1", "0", "30" }, NerfShot.Remote(m.RootElement));
        using (var m = JsonDocument.Parse("""{"t":"a","i":"W","w":"jetpack","o":[0,0,0],"d":[0,0,1]}"""))
            Assert.Null(NerfShot.Remote(m.RootElement));
        using (var m = JsonDocument.Parse("""{"t":"hit","to":"W","w":"nerf","l":9,"dead":false,"award":{"i":"G","seq":1,"distance":5.9,"points":5}}"""))
            Assert.Equal(new[] { "W", "9", "0", "5", "0" }, NerfShot.Hit(m.RootElement, 10));
        using (var m = JsonDocument.Parse("""{"t":"hit","to":"W","w":"nerf","l":10,"dead":true,"head":true}"""))
            Assert.Equal(new[] { "W", "10", "1", "0", "1" }, NerfShot.Hit(m.RootElement, 10));
    }

    static string[]? Board(string[] rows) => rows.FirstOrDefault(r => r.StartsWith("tg\t", StringComparison.Ordinal))?.Split('\t');

    [Fact]
    public void TargetHitsRequireTheCurrentBoardAndOnlyTheRoomChoosesSpots()
    {
        var room = new SharedRoom();
        void Receive(string kind, string json)
        {
            using var message = JsonDocument.Parse(json);
            room.Receive(kind, message.RootElement, i => i);
        }
        Assert.False(room.Offer("shared\ttg\t40\t0"));
        Receive("w", """{"target":{"x":-22,"z":64,"rot":0.5,"v":3,"points":2}}""");
        string[] Read() => Board(room.Snapshot("me").Split('\n'))!;
        Assert.Equal(new[] { "tg", "1", "3", "-22", "64", "0.5", "2", "1" }, Read());
        foreach (string fields in new[] { "10", "0\t3", "7\t3", "50\t3", "10\t2", "10\t4", "10\t3\t0\t0" })
            Assert.False(room.Offer("shared\ttg\t" + fields));
        for (int n = 1; n <= 2; n++) {
            Assert.True(room.Offer("shared\ttg\t12\t3"));
            using var cmd = JsonDocument.Parse(room.Next()!.Json);
            Assert.Equal(n, cmd.RootElement.GetProperty("n").GetInt32());
            Assert.Equal(3, cmd.RootElement.GetProperty("v").GetInt32());
            Assert.Equal(12, cmd.RootElement.GetProperty("pts").GetInt32());
            Assert.False(cmd.RootElement.TryGetProperty("x", out _));
        }
        Receive("tg", """{"x":-22,"z":64,"rot":0.5,"v":3,"points":14}""");
        Receive("tg", """{"x":-22,"z":64,"rot":0.5,"v":2,"points":10}""");
        Receive("tg", """{"x":-21,"z":64,"rot":0.5,"v":4,"points":0}""");
        Receive("tg", """{"x":-22,"z":64,"rot":4,"v":4,"points":0}""");
        Receive("tg", """{"x":-22,"z":64,"rot":0.5,"v":4,"points":50}""");
        Assert.Equal(new[] { "tg", "1", "3", "-22", "64", "0.5", "14", "0" }, Read());
        Receive("w", """{"target":{"x":12.45,"z":25.7,"rot":1.57,"v":0,"points":0}}""");
        Assert.Equal(new[] { "tg", "2", "0", "12.45", "25.7", "1.57", "0", "1" }, Read());
        room.Reset();
        Assert.Null(Board(room.Snapshot("me").Split('\n')));
    }

    static string? SharedRow(string[] rows, string kind, string first) =>
        rows.LastOrDefault(r => r.Split('\t') is { Length: > 3 } f && f[1] == kind && f[2] == first);

    [Fact]
    public async Task NerfRoundWithAWebPlayerThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(150));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(Inv));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-nerf-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var web = await RideWebPlayer.Join(port, "Skytt", ct, "tools/unreal-engine/tests/nerf-web-client.mjs");
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string frame = HeldFrame("");
            string[] rows = [], shared = [];
            var game = Task.Run(async () => {
                while (!ct.IsCancellationRequested) {
                    var b = Volatile.Read(ref bridge);
                    Volatile.Write(ref rows, (await Sync(b, Volatile.Read(ref frame))).Split('\n'));
                    Volatile.Write(ref shared, (await Sync(b, Volatile.Read(ref frame), "Shared")).Split('\n'));
                    await Task.Delay(150, ct);
                }
            }, ct);
            void Game(string held) => Volatile.Write(ref frame, HeldFrame(held));
            async Task<string[]> Wait(Func<string[], string[], bool> ready, string what)
            {
                while (!ready(Volatile.Read(ref rows), Volatile.Read(ref shared))) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(what + "\n" + string.Join('\n', Volatile.Read(ref shared)));
                    await Task.Delay(50, ct);
                }
                return Volatile.Read(ref shared);
            }
            int Life(string[] s) => s.Length > 0 && s[0].Split('\t') is { Length: 6 } h ? int.Parse(h[2], Inv) : -1;
            string ownId = "";

            // both arm: the web sees our `h`, we see its blaster (i row) and, both armed, its life on the name tag (b row)
            Game("nerf");
            var seen = await web.Next(e => e.TryGetProperty("seen", out _) && e.GetProperty("h").GetString() == "nerf", ct);
            ownId = seen.GetProperty("seen").GetString()!;
            await web.Do(new { arm = true });
            await Wait((r, _) => HeldRow(r, web.Id) == "nerf" && r.Any(x => x == $"b\t{web.Id}\t❤ 10\t0 p"), "the web blaster and its life");
            await Wait((_, s) => Life(s) == 10, "our lives");
            log.Add($"armed both ways: the web sees h=nerf from {ownId}; the game's i row for {web.Id} is nerf, its tag shows ❤ 10");

            // our dart hits the web player: the web draws it and loses a life, we get the room's hit with its award
            string muzzle = "-450\t725\t260";
            string at = "0\t-1\t0"; // (Unreal -y = web -z: toward the web player at z 1.5 from ours at 7.25)
            await Sync(Volatile.Read(ref bridge), $"shared\ta\tnerf\t{muzzle}\t{at}\t30\t{web.Id}");
            var drawn = await web.Next(e => e.TryGetProperty("a", out var a) && a.GetProperty("i").GetString() == ownId, ct);
            var hurt = await web.Next(e => e.TryGetProperty("hurt", out _), ct);
            Assert.Equal(9, hurt.GetProperty("hurt").GetProperty("l").GetInt32());
            Assert.Equal(ownId, hurt.GetProperty("hurt").GetProperty("by").GetString());
            var ours = await Wait((_, s) => SharedRow(s, "hit", web.Id) != null, "our hit");
            var hit = SharedRow(ours, "hit", web.Id)!.Split('\t');
            int expected = PvpPoints(Math.Sqrt(1.2 * 1.2 + 5.75 * 5.75));
            Assert.Equal(new[] { "9", "0", expected.ToString(Inv), "0" }, hit[3..]);
            await Wait((r, _) => r.Any(x => x == $"b\t{web.Id}\t❤ 9\t0 p"), "the web player's tag shows 9");
            log.Add($"our hit: the web drew it ({drawn.GetProperty("a").GetProperty("o")}), hurt by {ownId} to 9; our row: {string.Join(' ', hit[1..])} (pvpHitPoints {expected})");

            // a miss: drawn, no life lost
            await Task.Delay(500, ct);
            await Sync(Volatile.Read(ref bridge), $"shared\ta\tnerf\t{muzzle}\t1\t0\t0\t30\t");
            await web.Next(e => e.TryGetProperty("a", out var a) && a.GetProperty("i").GetString() == ownId && a.GetProperty("d")[0].GetDouble() == 1, ct);
            log.Add("a miss: drawn by the web player, no hurt");

            // the web dart hits us: we get its dart (a row in Unreal cm) and the hurt, our life 9
            await Task.Delay(500, ct);
            await web.Do(new { fire = new { at = new[] { -4.5, 2.4, 7.25 }, to = ownId } });
            var after = await Wait((_, s) => SharedRow(s, "a", web.Id) != null && Life(s) == 9 && s.Any(x => x.Split('\t') is { Length: 7 } f && f[1] == "hurt" && f[5] == web.Id), "the web dart and our hurt by it");
            var dart = SharedRow(after, "a", web.Id)!.Split('\t');
            Assert.Equal(new[] { "-450", "150", "140" }, dart[3..6]);
            Assert.Equal("30", dart[9]);
            var webHit = await web.Next(e => e.TryGetProperty("hit", out _), ct);
            Assert.Equal(webHit.GetProperty("hit").GetProperty("expected").GetInt32(), webHit.GetProperty("hit").GetProperty("points").GetInt32());
            log.Add($"the web's hit: our a row {string.Join(' ', dart[2..])}, our life 9; the web's award {webHit.GetProperty("hit").GetProperty("points")} = pvpHitPoints");

            // #3242: our 40 points and the web's 10 cause one move, with a single position and turn for both.
            Assert.Equal("0", Board(after)![2]);
            await Sync(Volatile.Read(ref bridge), "shared\ttg\t40\t0");
            var first = await web.Next(e => e.TryGetProperty("target", out _), ct);
            Assert.Equal(40, first.GetProperty("target").GetProperty("points").GetInt32());
            await Wait((_, s) => Board(s)?[6] == "40", "40 shared board points");
            await web.Do(new { board = 10 });
            var moved = (await web.Next(e => e.TryGetProperty("target", out _), ct)).GetProperty("target");
            Assert.Equal(1, moved.GetProperty("v").GetInt32());
            var board = Board(await Wait((_, s) => Board(s)?[2] == "1", "shared board move"))!;
            Assert.Equal(new[] { "0", "0" }, board[6..]);
            foreach (var (key, index) in new[] { ("x", 3), ("z", 4), ("rot", 5) })
                Assert.Equal(moved.GetProperty(key).GetDouble(), double.Parse(board[index], Inv), 12);
            log.Add("shared board after 40 + 10: " + string.Join(' ', board));

            // away and back (the same launcher: its away token): our lives stay 9, the web sees us armed again
            Volatile.Write(ref frame, "away");
            await Task.Delay(1500, ct);
            Game("nerf");
            await Wait((_, s) => Life(s) == 9 && s[0].Split('\t')[1].Length > 0, "our lives after the return");
            var back = await web.Next(e => e.TryGetProperty("seen", out var i) && i.GetString() == ownId && e.GetProperty("h").GetString() == "nerf"
                && e.TryGetProperty("l", out var l) && l.ValueKind == JsonValueKind.Number && l.GetInt32() == 9, ct);
            await Wait((r, _) => HeldRow(r, web.Id) == "nerf" && r.Any(x => x == $"b\t{web.Id}\t❤ 9\t0 p"), "the web blaster after the return");
            var welcome = Board(await Wait((_, s) => Board(s)?[7] == "1", "quiet target welcome"))!;
            Assert.NotEqual(board[1], welcome[1]);
            Assert.Equal(board[2..7], welcome[2..7]);
            log.Add($"away and back: the same id {back.GetProperty("seen")} with 9 lives, armed; the web player still 9 and armed");

            // unarmed again: the web sees no weapon and our tag hides its life
            Game("");
            await web.Next(e => e.TryGetProperty("seen", out var i) && i.GetString() == ownId && e.GetProperty("h").GetString() == "", ct);
            await Wait((r, _) => r.Any(x => x == $"b\t{web.Id}\t\t0 p"), "no life on the tag unarmed");
            log.Add("unarmed: h '' for the web, no life on the web player's tag");
            Assert.InRange(Volatile.Read(ref bridge).BusiestSecond, 1, 6);
            log.Add($"busiest second: {Volatile.Read(ref bridge).BusiestSecond} messages (room limit 6)");

            await web.DisposeAsync();
            deadline.Cancel();
            try { await game; } catch (OperationCanceledException) { }
            await Volatile.Read(ref bridge).DisposeAsync();
        }
        finally
        {
            File.WriteAllLines(Path.Combine(Root(), "unreal/Launcher.Tests/bin/nerf-live.log"), log);
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }

    // src/config.js pvpHitPoints (SCORE.each.pvpHits 5, PVP_SCORE 5 m, 2 m a point, at most 15 more): the room's award rule
    internal static int PvpPoints(double distance) => 5 + Math.Min(15, (int)Math.Floor(Math.Max(0, distance - 5) / 2));
}
