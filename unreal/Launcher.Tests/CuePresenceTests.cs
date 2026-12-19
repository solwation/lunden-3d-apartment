using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3002: another player's billiard cue while they aim at the table, both ways over the local Worker (cloudflare/dev.mjs). The
// web shares it as `cq` [dx, dz, w] (src/billiards.js cueState, players.js cleanCue); the web player comes from the web's own
// rules (tools/unreal-engine/tests/cue-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    static string CueFrame(string cue) => Frame() + "\n\n\n\ncue\n" + cue; // (rows 12-14 empty, the cue in the hand, row 16 the cue)

    static string? CueRow(string[] rows, string id) =>
        rows.FirstOrDefault(r => r.StartsWith("cq\t" + id + "\t", StringComparison.Ordinal))?[(4 + id.Length)..];

    [Fact]
    public void CueUsesTheWebField()
    {
        var plain = PresenceFrame.Read(Frame())!;
        var idle = PresenceFrame.Read(CueFrame(""))!; // the sixteenth row is optional and may be empty
        using (var m = JsonDocument.Parse(idle.Message))
            Assert.False(m.RootElement.TryGetProperty("cq", out _));
        var aim = PresenceFrame.Read(CueFrame("0.6,-0.8,0"))!;
        using (var m = JsonDocument.Parse(aim.Message))
        {
            Assert.Equal("cue", m.RootElement.GetProperty("hi").GetString());
            Assert.Equal([0.6, -0.8, 0.0], m.RootElement.GetProperty("cq").EnumerateArray().Select(v => v.GetDouble()));
        }
        var charge = PresenceFrame.Read(CueFrame("0.60001,-0.79999,0.456"))!;
        using (var m = JsonDocument.Parse(charge.Message))
            Assert.Equal([0.6, -0.8, 0.46], m.RootElement.GetProperty("cq").EnumerateArray().Select(v => v.GetDouble()));
        Assert.True(aim.ChangedFrom(idle)); // aiming is sent even when standing still
        Assert.True(charge.ChangedFrom(aim)); // and the charge
        Assert.True(idle.ChangedFrom(charge)); // and the cue put away (struck or looked away)
        Assert.False(plain.ChangedFrom(PresenceFrame.Read(Frame())!));
        foreach (string bad in new[] { "0.6,-0.8", "0.1,0.1,0", "0.6,-0.8,1.5", "0.6,-0.8,-0.1", "x,y,z", "0.6,-0.8,0,1" })
            Assert.Null(PresenceFrame.Read(CueFrame(bad)));

        foreach (var (json, expected) in new[] {
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cq":[0.6,-0.8,0.25]}""", "1\t0.6\t-0.8\t0.25"),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cq":[1,0,0]}""", "1\t1\t0\t0"),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0}""", PeerCue.None), // Ghost.push: no cue when the state has none
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cq":[0.1,0.1,0]}""", PeerCue.None),
            ("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cq":"x"}""", PeerCue.None) })
        {
            using var row = JsonDocument.Parse(json);
            Assert.Equal(expected, new RoomPeer(Cue: "1\t1\t0\t0").Update(row.RootElement).Cue);
        }
    }

    [Fact]
    public async Task CuesAreSeenBothWaysThroughTheLocalWorker()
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
        var dir = Directory.CreateTempSubdirectory("lunden-cue-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var web = await RideWebPlayer.Join(port, "Biljard", ct, "tools/unreal-engine/tests/cue-web-client.mjs");
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string frame = CueFrame("");
            string[] rows = [];
            var game = Task.Run(async () => {
                while (!ct.IsCancellationRequested) {
                    Volatile.Write(ref rows, (await Sync(bridge, Volatile.Read(ref frame))).Split('\n'));
                    await Task.Delay(200, ct);
                }
            }, ct);
            async Task WebCue(string id, string want)
            {
                while (true) {
                    ct.ThrowIfCancellationRequested();
                    if (CueRow(Volatile.Read(ref rows), id) is { } row && row == want) return;
                    await Task.Delay(50, ct);
                }
            }
            static string Cue(JsonElement e) => e.GetProperty("cue").ValueKind == JsonValueKind.Null ? "" :
                string.Join(',', e.GetProperty("cue").EnumerateArray().Select(v => v.GetDouble().ToString(CultureInfo.InvariantCulture)));
            string ownId = "";
            async Task Seen(string want) =>
                await web.Next(e => e.TryGetProperty("seen", out var i) && (ownId == "" || i.GetString() == ownId) && Cue(e) == want, ct);

            // the web player aims, charges and stops: the game's cq rows follow
            await WebCue(web.Id, PeerCue.None);
            foreach (var (cue, want) in new (double[]?, string)[] { ([0.6, -0.8, 0], "1\t0.6\t-0.8\t0"), ([0.6, -0.8, 0.5], "1\t0.6\t-0.8\t0.5"), (null, PeerCue.None) })
            {
                await web.Do(new { cue });
                await WebCue(web.Id, want);
            }
            log.Add("the web player as the game reads it (cq rows): none -> 0.6,-0.8,0 -> 0.6,-0.8,0.5 -> none");

            // the game aims, charges and stops: the web's Ghost.push reads `cue`
            var first = await web.Next(e => e.TryGetProperty("seen", out _) && Cue(e) == "", ct);
            ownId = first.GetProperty("seen").GetString()!;
            foreach (string cue in new[] { "-1,0,0", "-1,0,0.73", "" })
            {
                Volatile.Write(ref frame, CueFrame(cue));
                await Seen(cue);
            }
            log.Add($"the game as the web sees it ({ownId}): -1,0,0 -> -1,0,0.73 -> none");

            // the web player leaves: its cq row goes
            string gone = web.Id;
            await web.DisposeAsync();
            await Until(() => Task.FromResult(string.Join('\n', Volatile.Read(ref rows))), r => CueRow(r, gone) == null, ct);
            log.Add("the web player left: no cq row");
            deadline.Cancel();
            try { await game; } catch (OperationCanceledException) { }
            await bridge.DisposeAsync();
        }
        finally
        {
            File.WriteAllLines(Path.Combine(Root(), "unreal/Launcher.Tests/bin/cue-live.log"), log);
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }
}
