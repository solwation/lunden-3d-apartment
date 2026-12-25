using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2355: a caught fish and a shark fin in another player's hand, both ways over the local Worker (cloudflare/dev.mjs). The web
// sends them as `hi` 'fish' / 'sharkfin' (src/heldcategory.js isCaughtFish / isSharkFin); the game sends its hand's category
// in the fifteenth row (held_kinds.py: river_fishing_kept_<n> 'fish', river_fishing_fin_<n> 'sharkfin').
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void FishAndFinUseTheWebField()
    {
        var plain = PresenceFrame.Read(Frame())!;
        var fish = PresenceFrame.Read(HeldFrame("fish"))!;
        var fin = PresenceFrame.Read(HeldFrame("sharkfin"))!;
        foreach (var (frame, key) in new[] { (fish, "fish"), (fin, "sharkfin") })
            using (var m = JsonDocument.Parse(frame.Message))
            {
                Assert.Equal(key, m.RootElement.GetProperty("hi").GetString());
                Assert.False(m.RootElement.TryGetProperty("h", out _)); // not a weapon
            }
        Assert.True(fish.ChangedFrom(plain));
        Assert.True(fin.ChangedFrom(fish)); // a fin after a fish is sent even when standing still
        Assert.True(plain.ChangedFrom(fin));
        foreach (string bad in new[] { "Fish", "shark", "shark_fin", "sharkfin " })
            Assert.Null(PresenceFrame.Read(HeldFrame(bad)));
        foreach (var (json, expected) in new[] {
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"hi":"fish"}""", "fish"),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"hi":"sharkfin"}""", "sharkfin"),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0}""", "") })
        {
            using var row = JsonDocument.Parse(json);
            Assert.Equal(expected, new RoomPeer(Held: "fish").Update(row.RootElement).Held);
        }
    }

    [Fact]
    public async Task FishAndFinsAreSeenBothWaysThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-fish-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var web = await RideWebPlayer.Join(port, "Fiskare", ct, "tools/unreal-engine/tests/flashlight-web-client.mjs");
            var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string frame = HeldFrame("");
            string[] rows = [];
            var game = Task.Run(async () => {
                while (!ct.IsCancellationRequested) {
                    Volatile.Write(ref rows, (await Sync(bridge, Volatile.Read(ref frame))).Split('\n'));
                    await Task.Delay(200, ct);
                }
            }, ct);
            async Task WebHeld(string id, string want)
            {
                while (HeldRow(Volatile.Read(ref rows), id) != want) { ct.ThrowIfCancellationRequested(); await Task.Delay(50, ct); }
            }
            // the web player: a fish, a fin, pocketed (an empty hand), the fish again, put down
            await WebHeld(web.Id, "");
            foreach (var (hold, want) in new[] { ("fish", "fish"), ("sharkfin", "sharkfin"), ("pocket", ""), ("fish", "fish"), ((string?)null, "") })
            {
                await web.Do(new { hold });
                await WebHeld(web.Id, want);
            }
            log.Add("the web player as the game reads it (i rows): '' -> fish -> sharkfin -> '' (pocket) -> fish -> '' (put down)");

            // the game player, read by the web's own Ghost.push rule
            var first = await web.Next(e => e.TryGetProperty("seen", out _) && e.GetProperty("hi").GetString() == "", ct);
            string ownId = first.GetProperty("seen").GetString()!;
            foreach (string held in new[] { "fish", "sharkfin", "", "sharkfin" })
            {
                Volatile.Write(ref frame, HeldFrame(held));
                await web.Next(e => e.TryGetProperty("seen", out var i) && i.GetString() == ownId && e.GetProperty("hi").GetString() == held, ct);
            }
            log.Add($"the game as the web sees it ({ownId}): fish -> sharkfin -> '' -> sharkfin");
            await web.DisposeAsync();
            deadline.Cancel();
            try { await game; } catch (OperationCanceledException) { }
            await bridge.DisposeAsync();
        }
        finally
        {
            File.WriteAllLines(Path.Combine(Root(), "unreal/Launcher.Tests/bin/fish-held-live.log"), log);
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }
}
