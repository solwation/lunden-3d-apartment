using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2713: the flashlight in another player's hand, both ways over the local Worker (cloudflare/dev.mjs). The web shares only
// what is held, `hi` (src/heldcategory.js); the web player comes from the web's own rules
// (tools/unreal-engine/tests/flashlight-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    static string HeldFrame(string held, double x = -450) => Frame(x: x) + "\n\n\n\n" + held; // (rows 12-14 empty: no cat, ride or rod)

    static string? HeldRow(string[] rows, string id) =>
        rows.FirstOrDefault(r => r.StartsWith("i\t" + id + "\t", StringComparison.Ordinal) || r == "i\t" + id)?[(3 + id.Length)..];

    [Fact]
    public void HeldUsesTheWebField()
    {
        var plain = PresenceFrame.Read(Frame())!;
        Assert.Equal(plain.Message, PresenceFrame.Read(HeldFrame(""))!.Message); // the fifteenth row is optional and may be empty
        var lamp = PresenceFrame.Read(HeldFrame("flashlight"))!;
        using (var m = JsonDocument.Parse(lamp.Message))
            Assert.Equal("flashlight", m.RootElement.GetProperty("hi").GetString());
        var off = PresenceFrame.Read(HeldFrame("flashlightoff"))!; // #3052
        using (var m = JsonDocument.Parse(off.Message))
            Assert.Equal("flashlightoff", m.RootElement.GetProperty("hi").GetString());
        Assert.True(off.ChangedFrom(lamp)); // the click is sent even when standing still
        Assert.True(lamp.ChangedFrom(plain)); // taking it out is sent even when standing still
        Assert.True(plain.ChangedFrom(lamp)); // and putting it away
        foreach (string bad in new[] { "Flashlight", "torch", "flashlight ", "x" })
            Assert.Null(PresenceFrame.Read(HeldFrame(bad)));

        foreach (var (json, expected) in new[] {
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"hi":"flashlight"}""", "flashlight"),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"hi":"flashlightoff"}""", "flashlightoff"), // #3052: held but switched off
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"hi":"cup"}""", "cup"),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0}""", ""), // Ghost.push: an empty hand when the state has none
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"hi":"lamp"}""", ""),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"hi":1}""", "") })
        {
            using var row = JsonDocument.Parse(json);
            Assert.Equal(expected, new RoomPeer(Held: "flashlight").Update(row.RootElement).Held);
        }
    }

    [Fact]
    public async Task FlashlightsAreSeenBothWaysThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-lamp-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            const string script = "tools/unreal-engine/tests/flashlight-web-client.mjs";
            var web = await RideWebPlayer.Join(port, "Lampa", ct, script);
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string frame = HeldFrame("");
            string[] rows = [];
            var game = Task.Run(async () => {
                while (!ct.IsCancellationRequested) {
                    Volatile.Write(ref rows, (await Sync(Volatile.Read(ref bridge), Volatile.Read(ref frame))).Split('\n'));
                    await Task.Delay(200, ct);
                }
            }, ct);
            void Game(string held) => Volatile.Write(ref frame, HeldFrame(held));
            async Task<string> WebHeld(string id, string want)
            {
                while (true) {
                    ct.ThrowIfCancellationRequested();
                    if (HeldRow(Volatile.Read(ref rows), id) is { } row && row == want) return row;
                    await Task.Delay(50, ct);
                }
            }
            string ownId = "";
            async Task<JsonElement> Seen(RideWebPlayer who, string hi) =>
                await who.Next(e => e.TryGetProperty("seen", out var i) && (ownId == "" || i.GetString() == ownId) && e.GetProperty("hi").GetString() == hi, ct);

            // the web player: empty hand, the lamp in the hand, pocketed (an empty hand on the wire), in the hand again, put back
            await WebHeld(web.Id, "");
            foreach (var (hold, want) in new[] { ("flashlight", "flashlight"), ("flashlightoff", "flashlightoff"), ("flashlight", "flashlight"), ("pocket", ""), ("flashlight", "flashlight"), ((string?)null, "") })
            {
                await web.Do(new { hold });
                await WebHeld(web.Id, want);
            }
            log.Add("the web player as the game reads it (i rows): '' -> flashlight -> flashlightoff -> flashlight -> '' (pocket) -> flashlight -> '' (put back)");

            // the game player, read by the web's own Ghost.push rule
            var first = await Seen(web, "");
            ownId = first.GetProperty("seen").GetString()!;
            foreach (string held in new[] { "flashlight", "flashlightoff", "flashlight", "", "flashlight" })
            {
                Game(held);
                await Seen(web, held);
            }
            log.Add($"the game as the web sees it ({ownId}): flashlight -> flashlightoff -> flashlight -> '' (pocket) -> flashlight");

            // a reconnect with the lamp in the hand: the web sees the new player holding it at once, and the game sees the web lamp
            await web.Do(new { hold = "flashlight" });
            await WebHeld(web.Id, "flashlight");
            await Volatile.Read(ref bridge).DisposeAsync();
            Volatile.Write(ref bridge, PlayerBridge.Open(dir.FullName, endpoint));
            string before = ownId;
            var again = await web.Next(e => e.TryGetProperty("seen", out var i) && i.GetString() != before && e.GetProperty("hi").GetString() == "flashlight", ct);
            ownId = again.GetProperty("seen").GetString()!;
            await WebHeld(web.Id, "flashlight");
            log.Add($"after the reconnect: holding the lamp again as {ownId}, and the web lamp back in the i rows");

            // the web player leaves: its figure and its i row go
            string gone = web.Id;
            await web.DisposeAsync();
            await Until(() => Task.FromResult(string.Join('\n', Volatile.Read(ref rows))), r => HeldRow(r, gone) == null, ct);
            log.Add("the web player left: no i row");
            deadline.Cancel();
            try { await game; } catch (OperationCanceledException) { }
            await Volatile.Read(ref bridge).DisposeAsync();
        }
        finally
        {
            File.WriteAllLines(Path.Combine(Root(), "unreal/Launcher.Tests/bin/flashlight-live.log"), log);
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }
}
