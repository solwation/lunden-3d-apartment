using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2700: the roof picnic shared between the Windows game (through the launcher's SharedPicnic) and the web's PicnicClient,
// over the local Worker (cloudflare/dev.mjs) with web players built from the web's own picnicclient.js
// (tools/unreal-engine/tests/picnic-web-client.mjs).
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public void PicnicRequestsAreTheRoomsOwn()
    {
        var room = new SharedRoom();
        // nothing before the welcome's snapshot and the answer to our `get`
        Assert.False(room.Offer("shared\tpk\ttake\t0"));
        using (var w = JsonDocument.Parse("""{"t":"w","i":"self","picnic":{"v":1,"r":4,"food":[6,5],"objects":[{"p":[-155,13.1,114.8],"q":[0,0,0,1],"ml":112.5,"used":false,"who":"","held":false},{"p":[-155.9,13.1,114.9],"q":[0,0,0,1],"ml":112.5,"used":false,"who":"","held":false},{"p":[-156.2,13.1,115.1],"q":[0,0,0,1],"ml":750,"used":false,"who":"","held":false}],"seats":[{"who":"","held":false},{"who":"","held":false}]}}"""))
            room.Receive("w", w.RootElement, id => id);
        using var get = JsonDocument.Parse(room.Next()!.Json);
        Assert.Equal("get", get.RootElement.GetProperty("k").GetString());
        string key = get.RootElement.GetProperty("key").GetString()!;
        Assert.Matches("^[a-f0-9]{32}$", key);
        Assert.Null(room.Next()); // (sent again only after 1.8 s)
        Assert.Contains("pk\t0\t4\t6\t5", room.Snapshot("self").Split('\n'));
        using (var ok = JsonDocument.Parse($$"""{"t":"pc","n":{{get.RootElement.GetProperty("n").GetInt64()}},"ok":true}"""))
            room.Receive("pc", ok.RootElement, id => id);
        Assert.Contains("pk\t1\t4\t6\t5", room.Snapshot("self").Split('\n'));
        foreach (string bad in new[] { "shared\tpk\teat\t0", "shared\tpk\tbite\t2", "shared\tpk\tput\t0\t1\t2", "shared\tpk\tput\t0\t1\t2\tNaN\t0" })
            Assert.False(room.Offer(bad), bad);
        Assert.True(room.Offer("shared\tpk\tput\t0\t-15500\t11480\t1314.4\t90"));
        Assert.False(room.Offer("shared\tpk\tbite\t0")); // (one request at a time, as PicnicClient.pending)
        using var put = JsonDocument.Parse(room.Next()!.Json);
        Assert.Equal("""{"t":"pc","k":"put","key":"KEY","n":2,"r":4,"i":0,"p":[-155,13.144,114.8],"q":[0,-0.707,0,0.707]}""",
            put.RootElement.GetRawText().Replace(key, "KEY"));
        Assert.Contains(room.Snapshot("self").Split('\n'), r => r.EndsWith("\tpkno\tbite\tPicknicken väntar på rummet", StringComparison.Ordinal));
    }

    [Fact]
    public void APicnicThingNobodyHoldsIsSweptEveryHalfLease()
    {
        // #2355: PicnicClient.update's orphanGet: something held by a player who left (held, no `who`) sends a `get` every
        // half lease, so the room frees it once the lease is over; the answer keeps us ready and says nothing.
        long now = 1_000_000;
        var picnic = new SharedPicnic { Clock = () => now };
        var rows = new List<string>();
        void Add(string kind, string[] f) => rows.Add(kind + "\t" + string.Join('\t', f));
        string Snap(string who, bool held) => $$"""{"v":1,"r":7,"food":[6,6],"objects":[{"p":[-155,13.1,114.8],"q":[0,0,0,1],"ml":112.5,"used":false,"who":"{{who}}","held":{{(held ? "true" : "false")}}},{"p":[-155.9,13.1,114.9],"q":[0,0,0,1],"ml":112.5,"used":false,"who":"","held":false},{"p":[-156.2,13.1,115.1],"q":[0,0,0,1],"ml":750,"used":false,"who":"","held":false}],"seats":[{"who":"","held":false},{"who":"","held":false}]}""";
        long Answer(string json, string state)
        {
            using var sent = JsonDocument.Parse(json);
            long n = sent.RootElement.GetProperty("n").GetInt64();
            using var ok = JsonDocument.Parse($$"""{"t":"pc","n":{{n}},"ok":true,"s":{{state}}}""");
            picnic.Receive("pc", ok.RootElement, Add);
            return n;
        }
        using (var w = JsonDocument.Parse($$"""{"t":"w","i":"self","picnic":{{Snap("", true)}}}"""))
            picnic.Receive("w", w.RootElement, Add);
        Answer(picnic.Next()!, Snap("", true)); // (the welcome's get: ready)
        string? sweep = picnic.Next();
        Assert.NotNull(sweep); // at once, as the web's first orphanGet
        using (var doc = JsonDocument.Parse(sweep!))
        {
            Assert.Equal("get", doc.RootElement.GetProperty("k").GetString());
            Assert.Equal(7, doc.RootElement.GetProperty("r").GetInt64());
        }
        Answer(sweep!, Snap("", true));
        Assert.Contains(picnic.Rows("self"), r => r.StartsWith("pk\t1\t", StringComparison.Ordinal)); // still ready
        Assert.Empty(rows); // (no pkok / pkno for the sweep)
        now += 59_000;
        Assert.Null(picnic.Next()); // not before half the lease
        now += 2_000;
        string? again = picnic.Next();
        Assert.NotNull(again);
        Answer(again!, Snap("", false)); // the room freed it
        now += 61_000;
        Assert.Null(picnic.Next()); // nothing orphaned any more
        using (var held = JsonDocument.Parse($$"""{"t":"pc","s":{{Snap("other", true)}}}"""))
            picnic.Receive("pc", held.RootElement, Add);
        now += 61_000;
        Assert.Null(picnic.Next()); // held by somebody still here: no sweep
    }

    [Fact]
    public async Task TheGameLaysThePicnicAndTheWebReadsItAfterAReconnect()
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
        var dir = Directory.CreateTempSubdirectory("lunden-picnic-");
        var log = new List<string>();
        const string Client = "tools/unreal-engine/tests/picnic-web-client.mjs";
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            // both on the roof of Karpvägen 6–8 by the picnic (ROOF_PICNIC.at, roofY)
            double[] webAt = [-155.2, 13.104, 115.6];
            await using var web = await TvWebPlayer.Join(port, "Webb", webAt, ct, Client);
            await web.Next(e => e.TryGetProperty("ready", out var r) && r.GetBoolean(), ct);
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            string frame = Frame(x: -15560, y: 11540, z: 1310.4);
            bool playing = true;
            async Task<string[]> Rows() => (await Sync(bridge, Volatile.Read(ref frame), "Shared")).Split('\n');
            var frames = Task.Run(async () => { while (!ct.IsCancellationRequested) { if (Volatile.Read(ref playing)) await Rows(); await Task.Delay(150, ct); } }, ct);
            async Task<string[]> Until(Func<string[], bool> ready, string what)
            {
                string[] last = [];
                for (long until = Environment.TickCount64 + 10000; ; await Task.Delay(60, ct))
                {
                    last = (await Rows()).Where(r => r.StartsWith("pk", StringComparison.Ordinal) || r.Contains("\tpkok\t", StringComparison.Ordinal)
                        || r.Contains("\tpkno\t", StringComparison.Ordinal)).ToArray();
                    if (ready(last)) return last;
                    if (Environment.TickCount64 > until) throw new InvalidOperationException($"{what}: {string.Join(" | ", last)}");
                }
            }
            long events = 0;
            async Task Game(string command, string? expect = "ok")
            {
                await Sync(bridge, "shared\tpk\t" + command);
                string kind = command.Split('\t')[0];
                var rows = await Until(r => r.Any(x => Answer(x, kind) is { } a && a.Seq > events), "no answer to " + command);
                var answer = rows.Select(x => Answer(x, kind)).Where(a => a is { } v && v.Seq > events).First()!.Value;
                events = answer.Seq;
                log.Add($"game {command} -> {answer.Row}");
                Assert.True(expect == "ok" ? answer.Row.Contains("\tpkok\t", StringComparison.Ordinal) : answer.Row.Contains("\tpkno\t", StringComparison.Ordinal), answer.Row);
            }
            static (long Seq, string Row)? Answer(string row, string kind)
            {
                string[] f = row.Split('\t');
                return f.Length >= 3 && f[1] is "pkok" or "pkno" && f[2] == kind && long.TryParse(f[0], out long seq) ? (seq, row) : null;
            }
            static string[] Obj(string[] rows, int i) => rows.Single(r => r.StartsWith($"pko\t{i}\t", StringComparison.Ordinal)).Split('\t');

            // 1. the room's picnic as it stands, ready after our `get`
            var rows = await Until(r => r.Any(x => x.StartsWith("pk\t1\t", StringComparison.Ordinal)), "the picnic row");
            string gameId = (await Rows())[0].Split('\t')[1];
            Assert.Equal(["6", "6"], rows.Single(r => r.StartsWith("pk\t", StringComparison.Ordinal)).Split('\t')[3..5]);
            // 2. laying the table on Windows: a glass moved and turned, a glass sipped twice and moved, the bottle poured into it
            await Game("take\t0");
            Assert.Equal(["1", "1"], Obj(await Rows(), 0)[10..12]);
            var seen = await web.Next(e => e.TryGetProperty("state", out var s) && s.ValueKind == JsonValueKind.Object
                && s.GetProperty("objects")[0].GetProperty("who").GetString() == gameId, ct);
            await Game("put\t0\t-15520\t11500\t1314.4\t90");
            await Game("take\t1");
            await Game("sip\t1");
            await Game("sip\t1");
            await Game("put\t1\t-15580\t11500\t1314.4\t0");
            await Game("take\t2");
            await Game("pour\t1");
            await Game("pour\t1", expect: "no"); // (full again)
            await Game("put\t2\t-15550\t11450\t1314.4\t45");
            await Game("bite\t0");
            await Game("bite\t1");
            await Game("bite\t1");
            rows = await Until(r => r.Any(x => x.StartsWith("pk\t1\t", StringComparison.Ordinal) && x.EndsWith("\t5\t4", StringComparison.Ordinal)), "the eaten food");
            log.AddRange(rows.Where(r => r.StartsWith("pk", StringComparison.Ordinal)));
            Assert.Equal(["-15520", "11500", "1314.4", "0", "90", "0", "112.5", "0", "0", "0"], Obj(rows, 0)[2..12]);
            Assert.Equal(["112.5", "1"], Obj(rows, 1)[8..10]);   // sipped (used), then poured full
            Assert.Equal("675", Obj(rows, 2)[8]);                 // 750 − 75 ml
            // 3. another web client reads the exact contents (a new connection; the first one reconnects with its key too)
            await using var other = await TvWebPlayer.Join(port, "Sen", [-155.4, 13.104, 115.2], ct, Client);
            var read = (await other.Next(e => e.TryGetProperty("ready", out var r) && r.GetBoolean(), ct)).GetProperty("state");
            log.Add("web " + read.GetRawText());
            Assert.Equal(5, read.GetProperty("food")[0].GetInt32());
            Assert.Equal(4, read.GetProperty("food")[1].GetInt32());
            var objects = read.GetProperty("objects");
            double[] P(int i) => objects[i].GetProperty("p").EnumerateArray().Select(v => v.GetDouble()).ToArray();
            Assert.Equal(ThingSpace.WebPlace(-15520, 11500, 1314.4), P(0));
            Assert.Equal(ThingSpace.WebPlace(-15580, 11500, 1314.4), P(1));
            Assert.Equal(ThingSpace.WebPlace(-15550, 11450, 1314.4), P(2));
            Assert.Equal(ThingSpace.WebTurn(0, 90, 0), objects[0].GetProperty("q").EnumerateArray().Select(v => Math.Round(v.GetDouble(), 3)).ToArray());
            Assert.Equal([112.5, 112.5, 675], Enumerable.Range(0, 3).Select(i => objects[i].GetProperty("ml").GetDouble()).ToArray());
            Assert.Equal([false, true, false], Enumerable.Range(0, 3).Select(i => objects[i].GetProperty("used").GetBoolean()).ToArray());
            Assert.All(Enumerable.Range(0, 3), i => Assert.False(objects[i].GetProperty("held").GetBoolean()));
            // 4. the web plays too: the game sees the web's glass taken and put back home, and its bite
            await web.Do(new { take = 0 });
            rows = await Until(r => Obj(r, 0)[10..12] is ["1", "0"], "the web holds glass 0");
            await Task.Delay(400, ct); // (the room takes one request per connection every ROOF_PICNIC.shared.everyMs)
            await web.Do(new { put = new object[] { 0, new[] { -155.04217499432468, 13.143901777400002, 114.86730649878348 }, 0 } });
            rows = await Until(r => Obj(r, 0)[10] == "0" && Obj(r, 0)[2] == "-15504.2", "the web put glass 0 home");
            await Task.Delay(400, ct);
            await web.Do(new { bite = 0 });
            rows = await Until(r => r.Any(x => x.StartsWith("pk\t1\t", StringComparison.Ordinal) && x.EndsWith("\t4\t4", StringComparison.Ordinal)), "the web's bite");
            // 5. the game holds the bottle and drops out; after the reconnect it holds it again (the same key's `get`)
            await Game("take\t2");
            string welcomes = (await Rows()).First(r => r.StartsWith("things\t", StringComparison.Ordinal));
            Volatile.Write(ref playing, false);
            await Dropped(bridge, ct);
            Volatile.Write(ref playing, true);
            for (long until = Environment.TickCount64 + 15000; (await Rows()).FirstOrDefault(r => r.StartsWith("things\t", StringComparison.Ordinal)) is not { } now || now == welcomes; await Task.Delay(100, ct))
                Assert.True(Environment.TickCount64 < until, $"no new connection: {bridge.RoomHistory}");
            rows = await Until(r => r.Any(x => x.StartsWith("pk\t1\t", StringComparison.Ordinal)) && Obj(r, 2)[10..12] is ["1", "1"], "the bottle after the reconnect");
            log.AddRange(rows.Where(r => r.StartsWith("pk", StringComparison.Ordinal)));
            events = 0; // (a new connection numbers its events afresh)
            await Game("put\t2\t-15550\t11450\t1314.4\t45");
            var final = (await other.Next(e => e.TryGetProperty("state", out var s) && s.ValueKind == JsonValueKind.Object
                && !s.GetProperty("objects")[2].GetProperty("held").GetBoolean() && s.GetProperty("food")[0].GetInt32() == 4, ct)).GetProperty("state");
            Assert.Equal(675, final.GetProperty("objects")[2].GetProperty("ml").GetDouble());
        }
        finally
        {
            string? save = Environment.GetEnvironmentVariable("LUNDEN_PICNIC_LOG");
            if (!string.IsNullOrEmpty(save)) await File.WriteAllLinesAsync(save, log);
            deadline.Cancel();
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await Task.Delay(300);
            dir.Delete(true);
        }
    }
}
