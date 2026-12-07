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

// #2656: the carried cat's look crosses the wire as the web's `cat: [breed, coat, kitten]` (src/ghostcat.js heldCatState);
// the cat itself stays local to each client.
public sealed partial class PlayerBridgeTests
{
    static string CatFrame(string cat, double x = -450) => Frame(x: x) + "\n" + cat;

    static string? CatRow(string[] rows, string id) =>
        rows.FirstOrDefault(r => r.StartsWith("k\t" + id + "\t", StringComparison.Ordinal))?[(3 + id.Length)..];

    [Fact]
    public void HeldCatLookUsesTheWebField()
    {
        var plain = PresenceFrame.Read(Frame())!;
        Assert.Equal("", plain.Cat);
        Assert.Equal(plain.Message, PresenceFrame.Read(CatFrame(""))!.Message); // the twelfth row is optional and may be empty
        var carrying = PresenceFrame.Read(CatFrame("3,1,0"))!;
        using (var m = JsonDocument.Parse(carrying.Message))
        {
            var cat = m.RootElement.GetProperty("cat");
            Assert.Equal(3, cat[0].GetInt32());
            Assert.Equal(1, cat[1].GetInt32());
            Assert.Equal(JsonValueKind.False, cat[2].ValueKind);
        }
        Assert.True(carrying.ChangedFrom(plain)); // taking the cat up is sent even when standing still
        Assert.True(plain.ChangedFrom(carrying));
        Assert.False(PresenceFrame.Read(CatFrame("3,1,0"))!.ChangedFrom(carrying));
        foreach (string bad in new[] { "3,1", "3,1,2", "-1,0,0", "a,0,0", "3,1,0,0", "100,0,0" })
            Assert.Null(PresenceFrame.Read(CatFrame(bad)));

        using var row = JsonDocument.Parse("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cat":[0,5,true]}""");
        Assert.Equal("0\t5\t1", new RoomPeer().Update(row.RootElement).Cat);
        using var none = JsonDocument.Parse("""{"t":"s","i":"A","p":[1,0,1],"r":0}""");
        Assert.Equal(HeldCat.None, new RoomPeer().Update(none.RootElement).Cat);
        using var odd = JsonDocument.Parse("""{"t":"s","i":"A","p":[1,0,1],"r":0,"cat":[0,"5",true]}""");
        Assert.Equal(HeldCat.None, new RoomPeer().Update(odd.RootElement).Cat);
    }

    [Fact]
    public async Task HeldCatCrossesTheLocalWorkerBothWaysAndAfterReconnecting()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(40));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        start.ArgumentList.Add("cloudflare/dev.mjs");
        start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-held-cat-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"ws://127.0.0.1:{port}/players");
            await using var bridge = PlayerBridge.Open(dir.FullName, endpoint);
            async Task<ClientWebSocket> Web()
            {
                var ws = new ClientWebSocket();
                ws.Options.SetRequestHeader("Origin", "https://solwation.github.io");
                await ws.ConnectAsync(new Uri(endpoint + "?n=Webb"), ct);
                return ws;
            }
            async Task Send(ClientWebSocket ws, string json) =>
                await ws.SendAsync(Encoding.UTF8.GetBytes(json).AsMemory(), WebSocketMessageType.Text, true, ct);
            bool Holding(JsonElement e, string id, int breed, int coat) =>
                e.GetProperty("t").GetString() == "s" && e.GetProperty("i").GetString() == id && e.TryGetProperty("cat", out var c) &&
                c[0].GetInt32() == breed && c[1].GetInt32() == coat && c[2].ValueKind == JsonValueKind.False;

            var web = await Web();
            var welcome = await WaitFor(web, e => e.GetProperty("t").GetString() == "w", ct);
            string webId = welcome.GetProperty("i").GetString()!;
            var rows = await Until(() => Sync(bridge, CatFrame("")), r => r[0].Length > 2, ct);
            string nativeId = rows[0][2..];

            // Windows takes up a British shorthair, blue (BREEDS[0].coats[1]): the web sees the look, as from another browser.
            await Until(() => Sync(bridge, CatFrame("0,1,0")), _ => true, ct);
            await WaitFor(web, e => Holding(e, nativeId, 0, 1), ct);
            // The web player carries one too: the launcher gives the game a "k" row for that figure.
            await Send(web, """{"p":[1,0.45,1],"r":3.14,"av":"1203101","cat":[3,2,false]}""");
            rows = await Until(() => Sync(bridge, CatFrame("0,1,0")), r => CatRow(r, webId) == "3\t2\t0", ct);
            Assert.Equal(2, Figures(rows));
            // A look the room does not know is dropped there and reaches no one.
            await Send(web, """{"p":[1,0.45,1],"r":3.14,"av":"1203101","cat":[3,9,false]}""");
            rows = await Until(() => Sync(bridge, CatFrame("0,1,0")), r => CatRow(r, webId) == HeldCat.None, ct);

            // Windows goes away and comes back: the room hears the cat again with the fresh connection.
            await Until(() => Sync(bridge, "away"), _ => true, ct);
            await WaitFor(web, e => e.TryGetProperty("aw", out var a) && a.GetInt32() == 1, ct);
            rows = await Until(() => Sync(bridge, CatFrame("0,1,0", x: -440)), r => r[0] == "1\t" + nativeId, ct);
            await WaitFor(web, e => Holding(e, nativeId, 0, 1), ct);

            // The web player reconnects carrying a cat: the welcome and its first state give the row again.
            await web.CloseAsync(WebSocketCloseStatus.NormalClosure, "", ct);
            web.Dispose();
            await Until(() => Sync(bridge, CatFrame("0,1,0", x: -440)), r => Figures(r) == 1, ct);
            web = await Web();
            welcome = await WaitFor(web, e => e.GetProperty("t").GetString() == "w", ct);
            Assert.Contains(welcome.GetProperty("ps").EnumerateArray(), p => p.GetProperty("i").GetString() == nativeId &&
                p.TryGetProperty("cat", out var c) && c[0].GetInt32() == 0 && c[1].GetInt32() == 1);
            webId = welcome.GetProperty("i").GetString()!;
            await Send(web, """{"p":[1,0.45,1],"r":3.14,"av":"1203101","cat":[1,0,false]}""");
            rows = await Until(() => Sync(bridge, CatFrame("0,1,0", x: -440)), r => CatRow(r, webId) == "1\t0\t0", ct);
            // Windows puts its cat down; the web lets go of its own.
            await Until(() => Sync(bridge, CatFrame("", x: -440)), _ => true, ct);
            await WaitFor(web, e => e.GetProperty("t").GetString() == "s" && e.GetProperty("i").GetString() == nativeId && !e.TryGetProperty("cat", out _), ct);
            await Send(web, """{"p":[1,0.45,1],"r":3.14,"av":"1203101"}""");
            await Until(() => Sync(bridge, CatFrame("", x: -440)), r => CatRow(r, webId) == HeldCat.None, ct);
            await web.CloseAsync(WebSocketCloseStatus.NormalClosure, "", ct);
            web.Dispose();
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
    // Opt-in (LUNDEN_TEST_BROWSER_PEERS=1, under tools/browsertest.sh): the web's own Ghosts client in a page and this
    // launcher share their carried cats through a local Worker, both ways and across both reconnections
    // (tools/unreal-engine/tests/held-cat-web.cjs; pictures in LUNDEN_TEST_HELD_CAT_OUT when set).
    [Fact]
    public async Task HeldCatReachesTheWebPageAndBackThroughTheLocalWorker()
    {
        if (Environment.GetEnvironmentVariable("LUNDEN_TEST_BROWSER_PEERS") != "1") return;
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(180));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        start.ArgumentList.Add("cloudflare/dev.mjs");
        start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-held-cat-web-");
        string output = Environment.GetEnvironmentVariable("LUNDEN_TEST_HELD_CAT_OUT") ?? Path.Combine(dir.FullName, "out");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            await using var bridge = PlayerBridge.Open(dir.FullName, new Uri($"ws://127.0.0.1:{port}/players"));
            var test = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true };
            foreach (string arg in new[] { "tools/unreal-engine/tests/held-cat-web.cjs", port.ToString(CultureInfo.InvariantCulture), bridge.DirectoryPath, output })
                test.ArgumentList.Add(arg);
            using var browserTest = Process.Start(test)!;
            var stdout = browserTest.StandardOutput.ReadToEndAsync(ct);
            var stderr = browserTest.StandardError.ReadToEndAsync(ct);
            try {
                await browserTest.WaitForExitAsync(ct);
                await Task.WhenAll(stdout, stderr);
                Assert.True(browserTest.ExitCode == 0, $"held-cat-web.cjs exited {browserTest.ExitCode}: {await stderr}");
                Console.WriteLine((await stdout).TrimEnd());
            } finally {
                if (!browserTest.HasExited) browserTest.Kill(entireProcessTree: true);
            }
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
