using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3079: the fight with the other weapons (src/combat.js fire / remote / hit; cloudflare/players.js COMBAT.weapons) between the
// game and a web player over the local Worker (cloudflare/dev.mjs): for the wand, the saber, the bow, the ball, the rifle and (#3233) the suit's web the
// weapon travels as `h` both ways, our shot with `to` reaches the web player (drawn, a life off) and comes back to us as the
// room's `hit` with the weapon, and the web player's shot with that weapon reaches us as an `a` row with the weapon and a hurt.
public sealed partial class PlayerBridgeTests
{
    // the game's frame 4 m from the web player's feet (Unreal y 400 = web z 4.0), within the saber's reach + the room's slack
    static string WeaponFrame(string held) => Frame(y: 400) + "\n\n\n\n" + held;

    [Fact]
    public void WeaponShotsUseTheWebWire()
    {
        foreach (string w in new[] { "wand", "saber", "bow", "ball", "rifle", "web" })
        {
            var armed = PresenceFrame.Read(WeaponFrame(w))!;
            using (var m = JsonDocument.Parse(armed.Message))
            {
                Assert.Equal(w, m.RootElement.GetProperty("h").GetString());
                Assert.False(m.RootElement.TryGetProperty("hi", out _));
            }
            using (var row = JsonDocument.Parse($$"""{"t":"s","i":"A","p":[1,0,1],"r":0,"h":"{{w}}"}"""))
                Assert.Equal(w, new RoomPeer().Update(row.RootElement).Held);
            using (var m = JsonDocument.Parse(NerfShot.Offer($"shared\ta\t{w}\t-450\t400\t260\t0\t-1\t0\t0\tB7".Split('\t'))!))
            {
                var r = m.RootElement;
                Assert.Equal(w, r.GetProperty("w").GetString());
                Assert.False(r.TryGetProperty("s", out _)); // (s 0: a straight weapon sends none)
                Assert.Equal("B7", r.GetProperty("to").GetString());
            }
            using (var m = JsonDocument.Parse($$"""{"t":"a","i":"W","w":"{{w}}","o":[-4.5,1.4,1.5],"d":[0,0,1],"s":8}"""))
                Assert.Equal(new[] { "-450", "150", "140", "0", "1", "0", "8", w }, NerfShot.Remote(m.RootElement));
            using (var m = JsonDocument.Parse($$$"""{"t":"hit","to":"W","w":"{{{w}}}","l":9,"dead":false,"award":{"i":"G","seq":1,"distance":3,"points":5}}"""))
                Assert.Equal(new[] { "W", "9", "0", "5", "0", w }, NerfShot.Hit(m.RootElement, 10));
        }
    }

    [Fact]
    public async Task WeaponRoundWithAWebPlayerThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(180));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(Inv));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-weapons-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var web = await RideWebPlayer.Join(port, "Riddare", ct, "tools/unreal-engine/tests/nerf-web-client.mjs");
            var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string frame = WeaponFrame("");
            string[] rows = [], shared = [];
            var game = Task.Run(async () => {
                while (!ct.IsCancellationRequested) {
                    var b = Volatile.Read(ref bridge);
                    Volatile.Write(ref rows, (await Sync(b, Volatile.Read(ref frame))).Split('\n'));
                    Volatile.Write(ref shared, (await Sync(b, Volatile.Read(ref frame), "Shared")).Split('\n'));
                    await Task.Delay(150, ct);
                }
            }, ct);
            async Task<string[]> Wait(Func<string[], string[], bool> ready, string what)
            {
                while (!ready(Volatile.Read(ref rows), Volatile.Read(ref shared))) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(what + "\n" + string.Join('\n', Volatile.Read(ref shared)));
                    await Task.Delay(50, ct);
                }
                return Volatile.Read(ref shared);
            }
            int Life(string[] s) => s.Length > 0 && s[0].Split('\t') is { Length: 6 } h ? int.Parse(h[2], Inv) : -1;
            static string[]? Row(string[] s, string kind, string first, string w) =>
                s.Select(r => r.Split('\t')).LastOrDefault(f => f.Length > 3 && f[1] == kind && f[2] == first && f[^1] == w);
            int Hurts(string[] s) => s.Count(r => r.Split('\t') is { Length: 7 } f && f[1] == "hurt" && f[5] == web.Id);

            await web.Do(new { feet = new[] { -4.5, 0, 1.5 } });
            string ownId = "";
            int ours = 10, theirs = 10;
            var speed = new Dictionary<string, string> { ["bow"] = "42", ["ball"] = "8" };
            foreach (string w in new[] { "wand", "saber", "bow", "ball", "rifle", "web" })
            {
                // both arm with w: the web sees our `h`, we see its weapon (i row) and its life on the tag
                Volatile.Write(ref frame, WeaponFrame(w));
                await web.Do(new { arm = w });
                var seen = await web.Next(e => e.TryGetProperty("seen", out _) && e.GetProperty("h").GetString() == w, ct);
                ownId = seen.GetProperty("seen").GetString()!;
                await Wait((r, _) => HeldRow(r, web.Id) == w && r.Any(x => x == $"b\t{web.Id}\t❤ {theirs}\t0 p"), $"the web's {w} and its life");

                // our shot hits: the web draws it with the weapon and loses a life; our hit row carries the weapon
                await Task.Delay(1100, ct); // (past the room's `every` for the shooter's last hit)
                string s = speed.GetValueOrDefault(w, "0");
                await Sync(Volatile.Read(ref bridge), $"shared\ta\t{w}\t-450\t400\t260\t0\t-1\t0\t{s}\t{web.Id}");
                var drawn = await web.Next(e => e.TryGetProperty("a", out var a) && a.GetProperty("i").GetString() == ownId && a.GetProperty("w").GetString() == w, ct);
                var hurt = await web.Next(e => e.TryGetProperty("hurt", out _), ct);
                theirs--;
                Assert.Equal(w, hurt.GetProperty("hurt").GetProperty("w").GetString());
                Assert.Equal(theirs, hurt.GetProperty("hurt").GetProperty("l").GetInt32());
                var after = await Wait((_, sh) => Row(sh, "hit", web.Id, w) != null, $"our {w} hit");
                var hit = Row(after, "hit", web.Id, w)!;
                Assert.Equal(new[] { theirs.ToString(Inv), "0", PvpPoints(Math.Sqrt(1.2 * 1.2 + 2.5 * 2.5)).ToString(Inv), "0", w }, hit[3..]);

                // the web's shot with w hits us: an `a` row with the weapon, a hurt and a life off
                int hurtsBefore = Hurts(Volatile.Read(ref shared));
                await Task.Delay(1100, ct);
                await web.Do(new { fire = new { at = new[] { -4.5, 2.2, 4.0 }, to = ownId, w } });
                ours--;
                var back = await Wait((_, sh) => Row(sh, "a", web.Id, w) != null && Life(sh) == ours && Hurts(sh) > hurtsBefore, $"the web's {w} and our hurt");
                var dart = Row(back, "a", web.Id, w)!;
                Assert.Equal(11, dart.Length);
                var webHit = await web.Next(e => e.TryGetProperty("hit", out var h) && h.GetProperty("w").GetString() == w, ct);
                log.Add($"{w}: ours drawn by the web from {drawn.GetProperty("a").GetProperty("o")}, its life {theirs}, our row hit {string.Join(' ', hit[2..])}; "
                    + $"its shot our row a {string.Join(' ', dart[2..])}, our life {ours}, its award {webHit.GetProperty("hit").GetProperty("points")}");
            }

            // unarmed: the web sees no weapon and our tag hides its life
            Volatile.Write(ref frame, WeaponFrame(""));
            await web.Next(e => e.TryGetProperty("seen", out var i) && i.GetString() == ownId && e.GetProperty("h").GetString() == "", ct);
            await Wait((r, _) => r.Any(x => x == $"b\t{web.Id}\t\t0 p"), "no life on the tag unarmed");
            log.Add($"unarmed: h '' for the web; busiest second {Volatile.Read(ref bridge).BusiestSecond} messages (room limit 6)");
            Assert.InRange(Volatile.Read(ref bridge).BusiestSecond, 1, 6);

            await web.DisposeAsync();
            deadline.Cancel();
            try { await game; } catch (OperationCanceledException) { }
            await Volatile.Read(ref bridge).DisposeAsync();
        }
        finally
        {
            File.WriteAllLines(Path.Combine(Root(), "unreal/Launcher.Tests/bin/weapons-live.log"), log);
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }
}
