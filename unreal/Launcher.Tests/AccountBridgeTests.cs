using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Json;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3483: the game's side of the shared account, against the local Worker (as src/account.test.mjs for the web page).
public sealed class AccountBridgeTests
{
    const string Look = "012340100", Look2 = "112340100", Look3 = "212340100";

    static string Root()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "cloudflare", "dev.mjs"))) return dir.FullName;
        throw new FileNotFoundException("The repository's local Worker fixture is required.");
    }

    static string Node(string script)
    {
        var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, RedirectStandardOutput = true, StandardOutputEncoding = System.Text.Encoding.UTF8 };
        foreach (string a in new[] { "--input-type=module", "-e", script }) info.ArgumentList.Add(a);
        using var js = Process.Start(info)!;
        string text = js.StandardOutput.ReadToEnd();
        js.WaitForExit();
        Assert.Equal(0, js.ExitCode);
        return text;
    }

    sealed class Clock : TimeProvider
    {
        internal TimeSpan Ahead;
        public override DateTimeOffset GetUtcNow() => DateTimeOffset.UtcNow + Ahead;
    }

    /// <summary>The network between the launcher and the Worker: down, or slow by the test's clock.</summary>
    sealed class Wire(Clock clock) : DelegatingHandler(new HttpClientHandler { AllowAutoRedirect = false })
    {
        internal bool Down;
        internal TimeSpan Slow;
        internal readonly List<(string Path, JsonElement Body)> Sent = [];
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            if (Down) throw new HttpRequestException("offline");
            string body = await request.Content!.ReadAsStringAsync(ct);
            lock (Sent) Sent.Add((request.RequestUri!.AbsolutePath, JsonDocument.Parse(body).RootElement));
            var response = await base.SendAsync(request, ct);
            clock.Ahead += Slow;
            return response;
        }
    }

    /// <summary>What build_stats.py's account_sync.py does: a visit's states out, the launcher's answer in.</summary>
    sealed class Game(AccountBridge bridge, string id, string name, CancellationToken ct)
    {
        internal string Visit = Guid.NewGuid().ToString("N"), Look = AccountBridgeTests.Look, Place = "300;400;0;-90;0";
        internal long Score;
        internal bool Choice;

        internal async Task Says(string? name2 = null)
        {
            string file = Path.Combine(bridge.DirectoryPath, $"state-{Guid.NewGuid():N}.csv");
            string packet = string.Join('\t', "account", Visit, id, name2 ?? name, Look, Choice ? "1" : "0", Look, Score, Place);
            await File.WriteAllTextAsync(file + ".tmp", PresencePacket.Write(packet), ct);
            File.Move(file + ".tmp", file);
            while (File.Exists(file)) await Task.Delay(10, ct);
        }

        /// <summary>The answer once `ready` holds: score, counters, look, chosen face, place.</summary>
        internal async Task<string[]> Hears(Func<string[], bool> ready)
        {
            string file = Path.Combine(bridge.DirectoryPath, $"account-{Visit}.csv");
            for (; ; await Task.Delay(20, ct))
            {
                if (!File.Exists(file)) continue;
                using var stream = TestFiles.Open(file, ct);
                string[] f = PresencePacket.Read(stream)?.Split('\t') ?? [];
                if (f.Length == 7 && f[0] == "account" && f[1] == id && ready(f[2..])) return f[2..];
            }
        }
    }

    [Fact]
    public void KeysPlacesAndIntervalsFollowTheWeb()
    {
        string[] names = ["", " Olof ", "OLOF", "A\u030Asa", "Åsa", "<b>Bo</b>", "a&\"b", "Ett mycket långt namn här", "x\ty", "tjugo tecken exakt! och mer"];
        string web = Node("import {accountKey} from './src/accountkey.js'; import {ACCOUNT as A} from './src/config.js';" +
            "console.log(JSON.stringify([" + JsonSerializer.Serialize(names) + ".map(accountKey), [A.timeout, A.every, A.refresh, A.move]]));");
        using var json = JsonDocument.Parse(web);
        Assert.Equal(json.RootElement[0].Deserialize<string[]>(), names.Select(AccountBridge.AccountKey).ToArray());
        Assert.Equal(json.RootElement[1].Deserialize<double[]>()!, new[] { AccountBridge.Timeout.TotalMilliseconds, AccountBridge.Every.TotalMilliseconds,
            AccountBridge.Refresh.TotalMilliseconds, AccountBridge.Move });

        var place = AccountBridge.Place.Read("300;-450.5;1250;0;-30")!.Value; // the game's X, Y, Z are the web's x, z, y
        Assert.Equal((3, -4.505, 12.5), (place.X, place.Z, place.FeetY));
        Assert.Equal(-Math.PI / 2, place.Yaw, 3); // Unreal's +X is the web's east, which the web looks at with yaw -90°
        Assert.Equal(-Math.PI / 6, place.Pitch, 3);
        double[] back = [.. place.Game().Split(';').Select(v => double.Parse(v, CultureInfo.InvariantCulture))];
        Assert.Equal(new[] { 300, -450.5, 1250, 0, -30 }, back.Select(v => Math.Round(v, 1) + 0.0).ToArray());
        Assert.Null(AccountBridge.Place.Read("1;2;3;4"));
        Assert.Null(AccountBridge.Place.Read("1;2;3;4;NaN"));
        Assert.Null(AccountBridge.State.Read("account\tnot-a-guid\tplayer-one\tOlof\t\t0\t\t0\t"));
    }

    [Fact]
    public async Task AVisitTakesOverLookAndPlaceAndOnlyTheGamesOwnNumbersAreSent()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(25));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var info = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, StandardOutputEncoding = System.Text.Encoding.UTF8 };
        info.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        info.ArgumentList.Add("cloudflare/dev.mjs");
        info.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(info)!;
        var profile = Directory.CreateTempSubdirectory("lunden-account-");
        try
        {
            Assert.Contains($"localhost:{port}", await worker.StandardOutput.ReadLineAsync(ct));
            var root = new Uri($"http://127.0.0.1:{port}/");
            using var web = new HttpClient { BaseAddress = root };
            async Task<JsonElement> Web(object extra, string path = "account")
            {
                var body = JsonSerializer.SerializeToNode(extra)!.AsObject();
                body["id"] = "web-browser"; body["name"] = "OLOF";
                using var r = await web.PostAsJsonAsync(path, body, ct);
                r.EnsureSuccessStatusCode();
                return await r.Content.ReadFromJsonAsync<JsonElement>(ct);
            }
            var far = new { x = 30.0, z = 4.0, feetY = 0.0, yaw = -Math.PI / 2, pitch = 0.0 };
            var clock = new Clock();
            var wire = new Wire(clock);
            AccountBridge Open() => AccountBridge.Open(profile.FullName, root, offline: false, wire, clock);
            const string player = "0123456789abcdef0123456789abcdef";

            // an account without a look gets the game's; its own points, never the account's, go to /scores
            await Web(new { score = 700 }, "scores");
            await Web(new { c = new { doors = 40, scooterTopKmh = 50 } }, "boards");
            await using (var bridge = Open())
            {
                var game = new Game(bridge, player, "Olof", ct) { Score = 55 };
                await game.Says();
                string[] a = await game.Hears(f => f[0] == "700");
                Assert.Equal(["700", "doors=40;scooterTopKmh=50;", "", "0", ""], a);
                await game.Says();
                var seen = await Web(new { });
                Assert.Equal(Look, seen.GetProperty("look").GetProperty("code").GetString());
                Assert.False(seen.GetProperty("look").GetProperty("own").GetBoolean());
                Assert.Equal(55, seen.GetProperty("score").GetInt32());

                // a look from another browser waits for the next visit, also when the map starts again for the same player
                await Web(new { look = Look2 + "_I1J0", choice = true }); // #3470: with the web's further choices, which the game does not see
                clock.Ahead += TimeSpan.FromMinutes(6);
                await game.Says();
                game.Visit = Guid.NewGuid().ToString("N");
                await game.Says();
                Assert.Equal(["700", "doors=40;scooterTopKmh=50;", "", "0", ""], await game.Hears(_ => true));
            }

            await Web(new { place = far }); // after the game's own last place

            // a new visit: the look, the chosen face and the place, in the game's axes; none of them is sent back
            await using (var bridge = Open())
            {
                var game = new Game(bridge, player, "Olof", ct);
                await game.Says();
                string[] a = await game.Hears(f => f[2].Length > 0);
                Assert.Equal([Look2, "1", "3000;400;0;0;0"], a[2..]);
                int before = wire.Sent.Count;
                (game.Look, game.Place) = (Look2, "3000;400;0;0;0");
                await game.Says();
                clock.Ahead += TimeSpan.FromSeconds(61);
                await game.Says();
                Assert.Equal(before, wire.Sent.Count);

                // a changed look at once; the place when a minute has gone, and as the game ends
                game.Look = Look3;
                game.Place = "3300;400;0;0;0";
                await game.Says();
                await game.Says();
                var seen = await Web(new { });
                Assert.Equal(Look3 + "_I1J0", seen.GetProperty("look").GetProperty("code").GetString()); // and which are still there afterwards
                game.Place = "3900;400;0;0;0";
                await game.Says();
                Assert.Equal(33, (await Web(new { })).GetProperty("place").GetProperty("x").GetDouble());
            }
            Assert.Equal(39, (await Web(new { })).GetProperty("place").GetProperty("x").GetDouble());

            // seen already: the next visit keeps the player where the save has them
            await using (var bridge = Open())
            {
                var game = new Game(bridge, player, "Olof", ct) { Look = Look3 };
                await game.Says();
                Assert.Equal(["", "0", ""], (await game.Hears(_ => true))[2..]);
            }

            // too late: the points, but neither the look nor the place, which the next visit gets
            await Web(new { look = Look2, place = far });
            await Web(new { score = 800 }, "scores");
            wire.Slow = TimeSpan.FromSeconds(4.5);
            await using (var bridge = Open())
            {
                var game = new Game(bridge, player, "Olof", ct) { Look = Look3 };
                await game.Says();
                Assert.Equal(["", "0", ""], (await game.Hears(f => f[0] == "800"))[2..]);
                wire.Slow = TimeSpan.Zero;
                await game.Says();
            }
            Assert.Equal(Look2, (await Web(new { })).GetProperty("look").GetProperty("code").GetString());

            // offline: the last known sum, and what the game wears does not replace the account's look afterwards
            wire.Down = true;
            await using (var bridge = Open())
            {
                var game = new Game(bridge, player, "Olof", ct) { Look = Look };
                await game.Says();
                Assert.Equal(["800", "doors=40;scooterTopKmh=50;", "", "0", ""], await game.Hears(_ => true));
                await game.Says();
                wire.Down = false;
                clock.Ahead += TimeSpan.FromMinutes(6);
                await game.Says();
                await game.Says();
            }
            Assert.Equal(Look2, (await Web(new { })).GetProperty("look").GetProperty("code").GetString());

            // another player has another account, and an anonymous one has none until a name is typed
            await using (var bridge = Open())
            {
                var game = new Game(bridge, "another-player", "", ct);
                await game.Says();
                Assert.Equal(["0", "", "", "0", ""], await game.Hears(_ => true));
                await game.Says("olof");
                Assert.Equal(Look2, (await game.Hears(f => f[2].Length > 0))[2]);
            }
            Assert.All(wire.Sent.Where(s => s.Path == "/scores"), s => Assert.Equal(55, s.Body.GetProperty("score").GetInt32()));
            Assert.Empty(Directory.EnumerateDirectories(Path.Combine(profile.FullName, "Accounts")));
        }
        finally
        {
            if (!worker.HasExited) { worker.Kill(); await worker.WaitForExitAsync(CancellationToken.None); }
            profile.Delete(true);
        }
    }

    [Fact]
    public async Task OfflineModeAsksNobody()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        var profile = Directory.CreateTempSubdirectory("lunden-account-offline-");
        try
        {
            var clock = new Clock();
            var wire = new Wire(clock);
            await using var bridge = AccountBridge.Open(profile.FullName, null, offline: true, wire, clock);
            var game = new Game(bridge, "offline-player", "Olof", deadline.Token) { Score = 9 };
            await game.Says();
            Assert.Equal(["0", "", "", "0", ""], await game.Hears(_ => true));
            await game.Says();
            Assert.Empty(wire.Sent);
        }
        finally { profile.Delete(true); }
    }
}
