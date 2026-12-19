using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2962: the Windows game shares the web's pony paddock (src/paddock.js #1644, room cloudflare/paddock.js RoomPaddock).
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void SharedPaddockMatchesTheWebStatesAndAxes()
    {
        using var web = JsonDocument.Parse(Node("""
            import { readFileSync } from 'node:fs';
            import { PADDOCK_SYNC } from './cloudflare/paddock.js';
            import { webToUnreal, webRotationYToUnrealYaw } from './tools/unreal-engine/coordinates.mjs';
            const source = readFileSync('src/paddock.js', 'utf8');
            const states = JSON.parse(source.match(/export const PONY_STATES = (\[[^\]]*\])/)[1].replaceAll("'", '"'));
            const stale = Number(source.match(/stale: (\d+)/)[1]);
            const cases = [[-190.5, 265.25, 2.5], [-200, 280, -1.2], [0, 0, 3.1]];
            console.log(JSON.stringify({ ponies: PADDOCK_SYNC.ponies, states, stale, every: PADDOCK_SYNC.petEvery,
              poses: cases.map(([x, z, yaw]) => ({ c: [x, z, yaw], cm: webToUnreal([x, 0, z]), yaw: webRotationYToUnrealYaw(yaw) - 90 })) }));
            """));
        var root = web.RootElement;
        Assert.Equal(SharedPaddock.Ponies, root.GetProperty("ponies").GetInt32());
        Assert.Equal(root.GetProperty("states").EnumerateArray().Select(s => s.GetString()), SharedPaddock.States);
        Assert.Equal(SharedPaddock.StaleMs, root.GetProperty("stale").GetInt64());
        Assert.Equal(SharedPaddock.States.Length, SharedPaddock.Gaits.Length);
        foreach (var row in root.GetProperty("poses").EnumerateArray())
        {
            var c = row.GetProperty("c").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            var u = SharedPaddock.Unreal(c[0], c[1], c[2]);
            var cm = row.GetProperty("cm").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            Assert.InRange(Math.Abs(u[0] - cm[0]), 0, .01);
            Assert.InRange(Math.Abs(u[1] - cm[1]), 0, .01);
            Assert.InRange(Math.Abs(Math.IEEERemainder(u[2] - row.GetProperty("yaw").GetDouble(), 360)), 0, .01);
        }
    }

    [Fact]
    public void SharedPaddockFollowsLeadsAndPats()
    {
        long now = 1000;
        var room = new SharedRoom();
        room.Paddock.Clock = () => now;
        void Receive(string text)
        {
            using var message = JsonDocument.Parse(text);
            room.Receive(message.RootElement.GetProperty("t").GetString()!, message.RootElement, id => id);
        }
        string[] Row() => room.Snapshot("me").Split('\n').Single(r => r.StartsWith("pd\t", StringComparison.Ordinal)).Split('\t');
        Assert.False(room.Offer("shared\tpd\tpet\t2"));
        Assert.False(room.Offer("shared\tpd\ts\t0\t1\t2\t3\t9\t1"));
        Receive("""{"t":"w","i":"me"}""");
        Assert.Null(room.Next());
        Assert.Equal(SharedPaddock.Fields, Row().Length);
        Assert.Equal(new[] { "pd", "0", "0", "0", "0" }, Row()[..5]);
        Assert.All(Row()[5..17], c => Assert.Equal("-", c));
        // a follower: the leader's snapshot (Zoey walking, Princess at the hay) in Unreal cm and the actor's yaw
        Receive("""{"t":"pk","k":"s","p":[[-190.5,265.25,2.5,2,0],[-200,280,-1.2,5,0]],"h":[0.75,0.5]}""");
        var row = Row();
        Assert.Equal(new[] { "pd", "1", "0", "0", "1" }, row[..5]);
        var zoey = SharedPaddock.Unreal(-190.5, 265.25, 2.5);
        Assert.Equal(new[] { zoey[0], zoey[1], zoey[2] }.Select(v => (Math.Round(v, 2) + 0.0).ToString("0.##", CultureInfo.InvariantCulture)), row[5..8]);
        Assert.Equal(new[] { "1", "2" }, row[8..10]); // walk: the walk gait
        Assert.Equal(new[] { "2", "5" }, row[13..15]); // feed: the graze gait
        Assert.Equal(new[] { "0.75", "0.5" }, row[15..17]);
        Assert.Equal(new[] { "0", "-1", "0", "0" }, row[17..]);
        // a pat from the Windows player goes to the room (the leader's pony stops)
        Assert.True(room.Offer("shared\tpd\tpet\t1"));
        Assert.Equal("""{"t":"pk","k":"pet","i":1}""", room.Next()!.Json);
        Assert.Null(room.Next());
        // the leader's snapshots stop: the baked day again after NET.stale
        now += SharedPaddock.StaleMs;
        Assert.Equal("0", Row()[1]);
        // the room makes us the leader alone: nothing is sent; then somebody arrives (need): our ponies, every second
        Receive("""{"t":"pk","k":"L","n":0}""");
        Assert.Equal(new[] { "pd", "0", "1", "0" }, Row()[..4]);
        Assert.True(room.Offer("shared\tpd\ts\t0\t-19050\t26525\t-143.24\t2\t0.756"));
        Assert.True(room.Offer("shared\tpd\ts\t1\t-20000\t28000\t68.75\t4\t1"));
        Assert.Null(room.Next());
        Receive("""{"t":"pk","k":"L","n":1,"need":true}""");
        Assert.Equal("1", Row()[3]);
        using (var snap = JsonDocument.Parse(room.Next()!.Json))
        {
            var p = snap.RootElement.GetProperty("p");
            Assert.Equal(-190.5, p[0][0].GetDouble()); Assert.Equal(265.25, p[0][1].GetDouble());
            Assert.Equal(2.5, p[0][2].GetDouble(), 2); Assert.Equal(2, p[0][3].GetInt32()); Assert.Equal(0, p[0][4].GetInt32());
            Assert.Equal(-1.2, p[1][2].GetDouble(), 2); Assert.Equal(4, p[1][3].GetInt32());
            Assert.Equal(new[] { .76, 1 }, snap.RootElement.GetProperty("h").EnumerateArray().Select(v => v.GetDouble()));
        }
        Assert.Null(room.Next()); // (once a second)
        Assert.True(room.Offer("shared\tpd\tpet\t0")); // the leader's own pat is in its snapshot, not sent
        now += SharedPaddock.EveryMs;
        Assert.Contains("\"k\":\"s\"", room.Next()!.Json);
        // a stale report (the game stopped reporting): nothing
        now += SharedPaddock.ReportMs + 1;
        Assert.Null(room.Next());
        // a web follower's pat comes to us: shown for PetShowMs with a rising number
        Receive("""{"t":"pk","k":"pet","i":1,"x":-195.5,"z":270}""");
        Assert.Equal(new[] { "1", "1", "-19550", "27000" }, Row()[17..]);
        Receive("""{"t":"pk","k":"pet","i":0,"x":-195.5,"z":270}""");
        Assert.Equal(new[] { "2", "0" }, Row()[17..19]);
        now += SharedPaddock.PetShowMs;
        Assert.Equal(new[] { "0", "-1", "0", "0" }, Row()[17..]);
        // no longer leading; a snapshot while leading is not adopted, a new welcome forgets everything
        Receive("""{"t":"pk","k":"s","p":[[1,1,0,0,0],[2,2,0,0,0]]}""");
        Assert.Equal("1", Row()[4]);
        Receive("""{"t":"pk","k":"L","off":true}""");
        Assert.Equal(new[] { "pd", "0", "0", "0" }, Row()[..4]);
        Receive("""{"t":"w","i":"me"}""");
        Assert.All(Row()[5..17], c => Assert.Equal("-", c));
    }

    // A web player (tools/unreal-engine/tests/paddock-web-client.mjs: src/paddock.js's network part) and the Windows launcher
    // in one private local Worker (cloudflare/dev.mjs on a loopback port): the Windows player arrives later and follows the
    // web leader's ponies, its pat reaches the leader; after a reconnection it follows again; the web player leaves and comes
    // back, so the Windows player leads with its own ponies and gets the web follower's pat.
    [Fact]
    public async Task WindowsSharesTheWebPaddockThroughTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-paddock-");
        var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
        var webs = new List<Process>();
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var seen = new List<string>();
            var clock = Stopwatch.StartNew();
            (Process, System.Collections.Concurrent.ConcurrentQueue<JsonElement>) Web()
            {
                var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardInput = true,
                    StandardOutputEncoding = new System.Text.UTF8Encoding(false), StandardInputEncoding = new System.Text.UTF8Encoding(false) };
                info.ArgumentList.Add("tools/unreal-engine/tests/paddock-web-client.mjs"); info.ArgumentList.Add(endpoint.ToString());
                var p = Process.Start(info)!;
                webs.Add(p);
                var inbox = new System.Collections.Concurrent.ConcurrentQueue<JsonElement>();
                p.OutputDataReceived += (_, e) => {
                    if (string.IsNullOrEmpty(e.Data)) return;
                    lock (seen) seen.Add($"{clock.ElapsedMilliseconds}ms {e.Data}");
                    using var doc = JsonDocument.Parse(e.Data); inbox.Enqueue(doc.RootElement.Clone());
                };
                p.BeginOutputReadLine();
                return (p, inbox);
            }
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            // the Windows player's feet: at the paddock (src/paddockgeo.js centre, Unreal cm) or far away
            string near = Frame(x: -19361, y: 27084 + 2500, z: 0), far = Frame(x: -19361 + 40000, y: 27084, z: 0);
            string frame = far;
            string last = "";
            string[]? Pd()
            {
                try {
                    using var stream = new FileStream(Path.Combine(bridge.DirectoryPath, "peers.csv"), FileMode.Open,
                        FileAccess.Read, FileShare.Read | FileShare.Delete);
                    string[] rows = (PresencePacket.Read(stream, "Shared") ?? "").Split('\n');
                    last = string.Join(" | ", rows.Where(r => r.StartsWith("pd\t")));
                    return rows.FirstOrDefault(r => r.StartsWith("pd\t", StringComparison.Ordinal))?.Split('\t');
                } catch (FileNotFoundException) { return null; }
            }
            string Fail() { lock (seen) return $"{clock.ElapsedMilliseconds}ms Last rows: {last}; web: {string.Join(" ", seen)}"; }
            async Task<string[]> Row(Func<string[], bool> ready, string? command = null)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(Fail());
                    await Sync(bridge, command ?? frame);
                    command = null;
                    if (Pd() is { } row && ready(row)) return row;
                    await Task.Delay(60, CancellationToken.None);
                }
            }
            async Task<JsonElement> Heard(System.Collections.Concurrent.ConcurrentQueue<JsonElement> inbox, Func<JsonElement, bool> want, Func<string>? command = null)
            {
                while (true) {
                    if (ct.IsCancellationRequested) throw new TimeoutException(Fail());
                    while (inbox.TryDequeue(out var m)) if (want(m)) return m;
                    if (command != null) await Sync(bridge, command());
                    await Sync(bridge, frame);
                    await Task.Delay(40, CancellationToken.None);
                }
            }
            static bool Ev(JsonElement m, string ev) => m.GetProperty("ev").GetString() == ev;
            static bool Leads(JsonElement m, int n) => Ev(m, "L") && m.GetProperty("lead").GetBoolean() && m.GetProperty("n").GetInt32() == n;
            bool Shows(string[] r, int pony, double x, double z, double yaw, int state)
            {
                var u = SharedPaddock.Unreal(x, z, yaw);
                return r[1] == "1" && r[5 + 5 * pony + 4] == state.ToString(CultureInfo.InvariantCulture)
                    && Math.Abs(double.Parse(r[5 + 5 * pony], CultureInfo.InvariantCulture) - u[0]) < 1
                    && Math.Abs(double.Parse(r[5 + 5 * pony + 1], CultureInfo.InvariantCulture) - u[1]) < 1;
            }

            // 1. A web player at the paddock leads alone (Zoey grazing).
            var (web, inbox) = Web();
            await Heard(inbox, m => Ev(m, "welcome"));
            web.StandardInput.WriteLine("pose 0 -190.5 265.25 2.5 graze");
            web.StandardInput.WriteLine("near 1");
            await Heard(inbox, m => Leads(m, 0));
            frame = near;
            // 2. The Windows player arrives later (its feet within PADDOCK_SYNC.enter): it follows the web's ponies.
            await Heard(inbox, m => Leads(m, 1));
            var row = await Row(r => Shows(r, 0, -190.5, 265.25, 2.5, 1));
            Assert.Equal("0", row[2]);
            Assert.Equal(new[] { "0.8", "0.5" }, row[15..17]);
            web.StandardInput.WriteLine("pose 0 -188 266 1.5 walk");
            await Row(r => Shows(r, 0, -188, 266, 1.5, 2) && r[8] == "1");
            // ... and a Windows pat reaches the leader with the Windows player's feet
            var pat = await Heard(inbox, m => Ev(m, "pet"), () => "shared\tpd\tpet\t1");
            Assert.Equal(1, pat.GetProperty("i").GetInt32());
            Assert.InRange(pat.GetProperty("x").GetDouble(), -193.7, -193.5);
            Assert.InRange(pat.GetProperty("z").GetDouble(), 295.7, 295.95);
            // 3. A network interruption: the Windows player reconnects and follows again from the room's next snapshot.
            await Sync(bridge, "away");
            await Until(() => Sync(bridge, "away", "Shared"), r => !r.Any(s => s.StartsWith("pd\t")), ct);
            web.StandardInput.WriteLine("pose 1 -200 280 -1.2 feed");
            await Row(r => Shows(r, 1, -200, 280, -1.2, 5) && r[13] == "2");
            // 4. The web player walks away: the Windows player leads alone, its baked day plays again.
            web.StandardInput.WriteLine("near 0");
            await Row(r => r[1] == "0" && r[2] == "1" && r[3] == "0");
            // 5. The web player comes back: the Windows player leads for it and sends its own ponies, the web player's pat
            // comes to the Windows game.
            web.StandardInput.WriteLine("near 1");
            await Heard(inbox, m => Ev(m, "L") && !m.GetProperty("lead").GetBoolean() || Ev(m, "s"));
            int reports = 0;
            string Report() => (reports++ % 2) switch {
                0 => "shared\tpd\ts\t0\t-19050\t26525\t-143.24\t2\t0.75",
                _ => "shared\tpd\ts\t1\t-20000\t28000\t68.75\t4\t1" };
            var snap = await Heard(inbox, m => Ev(m, "s") && m.GetProperty("p")[1][3].GetInt32() == 4, Report);
            Assert.Equal(-190.5, snap.GetProperty("p")[0][0].GetDouble());
            Assert.Equal(2.5, snap.GetProperty("p")[0][2].GetDouble(), 2);
            Assert.Equal(new[] { .75, 1 }, snap.GetProperty("h").EnumerateArray().Select(v => v.GetDouble()));
            web.StandardInput.WriteLine("pet 0");
            row = await Row(r => r[17] != "0");
            Assert.Equal("0", row[18]);
            Assert.InRange(double.Parse(row[19], CultureInfo.InvariantCulture), -19362, -19360);
            web.StandardInput.WriteLine("quit");
            await web.WaitForExitAsync(ct);
            // 6. The web player is gone: the Windows player leads alone.
            await Row(r => r[2] == "1" && r[3] == "0");
        }
        finally
        {
            foreach (var p in webs) if (!p.HasExited) p.Kill(entireProcessTree: true);
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
