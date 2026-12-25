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

// #2350: the four billiard cues (src/main.js thingShare `d<i>`, #1982) between a web player and the Windows game, through
// the real room (cloudflare/dev.mjs on loopback). The game's commands and rows are those of python/billiard_cues.py.
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public async Task WebAndWindowsShareTheBilliardCuesThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(40));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-cues-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            var web = new ClientWebSocket();
            web.Options.SetRequestHeader("Origin", "https://solwation.github.io");
            await web.ConnectAsync(new Uri(endpoint + "?n=Webb"), ct);
            async Task Send(string json) =>
                await web.SendAsync(Encoding.UTF8.GetBytes(json).AsMemory(), WebSocketMessageType.Text, true, ct);
            await WaitFor(web, m => m.GetProperty("t").GetString() == "w", ct);
            // The web player stands at the cue rack in BILJARD (billiard-contract.json cueRack, web metres).
            await Send("""{"p":[-1497.6,0,-1502.7],"r":0}""");
            var heard = new System.Collections.Concurrent.ConcurrentQueue<JsonElement>();
            var pump = Task.Run(async () => {
                try { while (web.State == WebSocketState.Open) heard.Enqueue(await WaitFor(web, m => m.GetProperty("t").GetString() == "th", ct)); }
                catch (Exception e) when (e is WebSocketException or OperationCanceledException or ObjectDisposedException or InvalidOperationException or JsonException) { }
            });
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            string seen = "";
            string[]? Read()
            {
                try {
                    using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                    seen = string.Join(" | ", rows);
                    return rows[0].Split('\t')[1].Length > 0 ? rows : null;
                } catch (FileNotFoundException) { return null; }
            }
            const int RepeatMs = 1500; // (a request the room drops as too soon is repeated, as in SharedThingsTests)
            // The game's side: repeat `command` until the Shared rows satisfy `ready`.
            async Task<string[]?> Game(string id, Func<string[], bool> ready, string? command = null)
            {
                long next = 0;
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException("Last Shared rows: " + seen);
                    if (command != null && Environment.TickCount64 >= next) { await Sync(bridge, command); next = Environment.TickCount64 + RepeatMs; }
                    else await Sync(bridge, Frame());
                    var row = Read()?.Select(r => r.Split('\t')).FirstOrDefault(r => r[0] == "th" && r[1] == id);
                    if (row != null && ready(row)) return row;
                    await Task.Delay(60, CancellationToken.None);
                }
            }
            // The web's side: repeat `again` until the web hears a matching `th` of the cue.
            async Task<JsonElement> Web(string id, Func<JsonElement, bool> more, Func<Task> again)
            {
                long next = 0;
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException($"The web never heard of {id}; game rows: {seen}");
                    if (Environment.TickCount64 >= next) { await again(); next = Environment.TickCount64 + RepeatMs; }
                    else await Sync(bridge, Frame());
                    while (heard.TryDequeue(out var m))
                        if (m.GetProperty("i").GetString() == id && more(m)) return m;
                    await Task.Delay(30, CancellationToken.None);
                }
            }
            Func<Task> FromWeb(string json) => () => Send(json);
            Func<Task> FromGame(string command) => () => Sync(bridge, command);
            bool Is(JsonElement m, string mode) => m.GetProperty("m").GetString() == mode;

            // 1. The web player takes a cue: gone from the Windows rack.
            await Web("d0", m => Is(m, "held"), FromWeb("""{"t":"th","i":"d0","k":"take","n":1}"""));
            await Game("d0", r => r is [_, _, _, "held", "0", "0"]);
            // 2. Windows takes the next one; taking the web's is refused.
            await Web("d1", m => Is(m, "held"), FromGame("shared\tth\td1\ttake"));
            await Game("d1", r => r is [_, _, _, "held", "1", "0"]);
            await Game("d0", r => r is [_, _, _, "held", "0", "1"], "shared\tth\td0\ttake");
            // 3. The web player puts its cue in slot 3 (the web's `data`): the row carries the slot.
            await Web("d0", m => Is(m, "world"), FromWeb(
                """{"t":"th","i":"d0","k":"put","n":2,"p":[-1497.105,0.58,-1502.63],"q":[0,0,0,1],"d":"3"}"""));
            var slot = await Game("d0", r => r is [_, _, _, "world", "0", "0", ..] && r.Length == 13);
            Assert.Equal("3", PresencePacket.DecodeName(slot![12]));
            // 4. Windows stands its cue on the floor beside itself (python/billiard_cues.py LayCue); the web gets the place.
            var laid = await Web("d1", m => Is(m, "world"), FromGame(UnrealPut("d1", [-430, 760, 0, 0, 72, 0])));
            Assert.Equal(new[] { -4.3, 0.0, 7.6 }, laid.GetProperty("p").EnumerateArray().Select(v => v.GetDouble()));
            await Web("d1", m => Is(m, "held"), FromGame("shared\tth\td1\ttake"));
            // 5. Windows returns its cue; the web hears it home.
            await Web("d1", m => Is(m, "home"), FromGame("shared\tth\td1\thome"));
            web.Abort();
            await pump;
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
