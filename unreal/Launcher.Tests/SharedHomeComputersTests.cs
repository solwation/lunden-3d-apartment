using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3024: the home computers (Speldatorn pc-home in its own room, Laptopen laptop-home in Tilly's room) shared between the
// Windows game and a web player built from the web's own code (pc-web-client.mjs), over the local Worker (cloudflare/dev.mjs).
public sealed partial class PlayerBridgeTests
{
    const string WebFilm = "aqz-KE-bpKQ", GameFilm = "YE7VzlLtp-4"; // #3221: two YouTube ids (the room checks only their form)

    [Fact]
    public async Task TheGameAndWebPlayersShareTheHomeComputersThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(180));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-home-pc-");
        var log = new List<string>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // both stand in the gaming room upstairs (COMPUTER_MEDIA pc-home bounds [2.75, 5.57, 7.8, 12.52], floor 3.25 m)
            await using var web = await TvWebPlayer.Join(port, "Webb", [4.2, 3.25, 10.5], ct, "tools/unreal-engine/tests/pc-web-client.mjs");
            await web.State("pc-home", _ => true, ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string frame = Frame(x: 420, y: 1050, z: 325);
            async Task<string[]> Rows() => (await Sync(bridge, frame, "Shared")).Split('\n');
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { await Rows(); await Task.Delay(150, ct); } }, ct);
            async Task<string[]> Pc(string screen, Func<string[], bool> ready)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 10000; ; await Task.Delay(60, ct))
                {
                    var all = (await Rows()).Where(r => r.StartsWith($"pc\t{screen}\t", StringComparison.Ordinal)).ToArray();
                    if (all.Length == 1) { last = all[0].Split('\t'); if (last.Length == 10 && ready(last)) { log.Add(all[0]); return last; } }
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"no {screen} row: {string.Join('|', last)}");
                }
            }
            async Task Game(string screen, string kind, string q, params string[] args) =>
                await Sync(bridge, string.Join('\t', ["shared", "pc", screen, kind, q, .. args]));
            string gameId = "";

            foreach (string screen in new[] { "pc-home", "laptop-home" })
            {
                if (screen == "laptop-home")
                {   // both move into Tilly's room ([0.18, 2.75, 7.8, 12.52]) beside the vanity
                    frame = Frame(x: 150, y: 1100, z: 325);
                    await web.Do(new { at = new[] { 1.6, 3.25, 11.2 } });
                    await web.State(screen, _ => true, ct);
                }
                // 1. off, nobody; the game's E switches it on for the web too
                var row = await Pc(screen, _ => true);
                Assert.Equal(["0", "0", "menu"], row[3..6]);
                if (gameId == "") gameId = (await Rows())[0].Split('\t')[1];
                await Game(screen, "power", row[2], "1");
                await web.State(screen, e => e.GetProperty("power").ValueKind == JsonValueKind.True, ct);
                row = await Pc(screen, r => r[4] == "1");
                // 2. the web takes it and plays Klossar: the game sees who and the web's picture
                await web.Do(new { claim = screen });
                row = await Pc(screen, r => r[3] == "2" && r[6] == "Webb");
                await web.State(screen, e => e.GetProperty("owns").GetBoolean(), ct);
                await web.Do(new { app = new object[] { screen, "blocks" } });
                row = await Pc(screen, r => r[5] == "blocks");
                await web.Do(new { start = screen });
                await web.Do(new { play = new object[] { screen, "hard" } });
                var pictures = await Until(() => Sync(bridge, frame, "Shared"), r => r.Any(x => x.StartsWith($"pcscr\t{screen}\t", StringComparison.Ordinal)
                    && x.Split('\t')[3].Any(c => c != '0')), ct);
                log.Add(pictures.First(x => x.StartsWith($"pcscr\t{screen}\t", StringComparison.Ordinal)));
                // #3221: the web picks a film on YouTube: the game's row has the app, the film and its play state
                await web.Do(new { select = new object[] { screen, WebFilm } });
                row = await Pc(screen, r => r[5] == "youtube" && r[7] == WebFilm && r[8] == "1");
                // 3. the web lets go; the game takes it, and the web sees the game's picture
                await web.Do(new { close = screen });
                row = await Pc(screen, r => r[3] == "0");
                await Game(screen, "claim", row[2]);
                row = await Pc(screen, r => r[3] == "1");
                await web.State(screen, e => e.GetProperty("owner").GetString() == gameId, ct);
                await Game(screen, "app", row[2], "blocks"); // (#3221: back from the web's film to Klossar)
                row = await Pc(screen, r => r[5] == "blocks" && r[7] == "");
                await Sync(bridge, $"shared\tscr\t{screen}\tblocks\t" + GameCells + "\t2\t1\t4\t5\t0\t120\t2\t1\tr");
                var shown = await web.Next(e => e.TryGetProperty("scr", out _) && e.GetProperty("scr").GetString() == screen, ct);
                Assert.Equal(GameFrame, shown.GetProperty("f").GetString());
                log.Add($"web {screen} " + shown.GetProperty("f").GetString());
                // #3221: the game picks a film in control and pauses it: the web's player has it
                await Game(screen, "select", row[2], GameFilm);
                await web.State(screen, e => e.GetProperty("video").GetString() == GameFilm && e.GetProperty("app").GetString() == "youtube", ct);
                row = await Pc(screen, r => r[7] == GameFilm);
                await Game(screen, "pause", row[2], "3");
                await web.State(screen, e => e.GetProperty("video").GetString() == GameFilm && e.GetProperty("playing").ValueKind == JsonValueKind.False, ct);
                row = await Pc(screen, r => r[8] == "0" && r[9] == "3");
                // 4. the game lets go and switches it off: the web's is off
                await Game(screen, "release", row[2]);
                row = await Pc(screen, r => r[3] == "0");
                await Game(screen, "power", row[2], "0");
                await web.State(screen, e => e.GetProperty("power").ValueKind == JsonValueKind.False, ct);
                Assert.Equal("0", (await Pc(screen, r => r[4] == "0"))[4]);
            }
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_PC_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
