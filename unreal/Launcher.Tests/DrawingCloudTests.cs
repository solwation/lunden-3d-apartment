using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Json;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class DrawingCloudTests
{
    // A one-pixel PNG. Every write goes to the isolated local Worker with a fresh in-memory store.
    const string Png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a0psAAAAASUVORK5CYII=";

    // #2854: the game's sheet as the web sends it (a canvas toDataURL('image/jpeg', 0.85), here 2 x 1 pixels).
    const string Jpeg = "/9j/4AAQSkZJRgABAQAAAQABAAD/4gHYSUNDX1BST0ZJTEUAAQEAAAHIAAAAAAQwAABtbnRyUkdCIFhZWiAH4AABAAEAAAAAAABhY3NwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQAA9tYAAQAAAADTLQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAlkZXNjAAAA8AAAACRyWFlaAAABFAAAABRnWFlaAAABKAAAABRiWFlaAAABPAAAABR3dHB0AAABUAAAABRyVFJDAAABZAAAAChnVFJDAAABZAAAAChiVFJDAAABZAAAAChjcHJ0AAABjAAAADxtbHVjAAAAAAAAAAEAAAAMZW5VUwAAAAgAAAAcAHMAUgBHAEJYWVogAAAAAAAAb6IAADj1AAADkFhZWiAAAAAAAABimQAAt4UAABjaWFlaIAAAAAAAACSgAAAPhAAAts9YWVogAAAAAAAA9tYAAQAAAADTLXBhcmEAAAAAAAQAAAACZmYAAPKnAAANWQAAE9AAAApbAAAAAAAAAABtbHVjAAAAAAAAAAEAAAAMZW5VUwAAACAAAAAcAEcAbwBvAGcAbABlACAASQBuAGMALgAgADIAMAAxADb/2wBDAAUDBAQEAwUEBAQFBQUGBwwIBwcHBw8LCwkMEQ8SEhEPERETFhwXExQaFRERGCEYGh0dHx8fExciJCIeJBweHx7/2wBDAQUFBQcGBw4ICA4eFBEUHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh7/wAARCAABAAIDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAb/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAABgj/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCRAD1DP//Z";

    const string ReplacementPng = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGMwClgAAAHaASOtMiGfAAAAAElFTkSuQmCC";

    static string WorkerRoot()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "cloudflare", "dev.mjs"))) return dir.FullName;
        throw new FileNotFoundException("The repository's local Worker fixture is required.");
    }

    static async Task<string> GameCommand(DrawingBridge bridge, long number, string packet, CancellationToken ct,
        byte[]? image = null, string extension = ".png")
    {
        if (image != null)
            await File.WriteAllBytesAsync(Path.Combine(bridge.DirectoryPath, $"drawing-input-{number}{extension}"), image, ct);
        string request = Path.Combine(bridge.DirectoryPath, $"drawing-request-{number}.csv");
        string response = Path.Combine(bridge.DirectoryPath, $"drawing-response-{number}.csv");
        await File.WriteAllTextAsync(request, PresencePacket.Write(packet), Encoding.Unicode, ct);
        while (!File.Exists(response)) await Task.Delay(25, ct);
        using var input = new FileStream(response, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);
        return PresencePacket.Read(input)!;
    }

    static async Task VerifyStockViewer(string engine, Uri endpoint, CancellationToken ct)
    {
        string root = WorkerRoot();
        string project = Path.Combine(root, "unreal", "Lunden");
        string source = Path.Combine(root, "tools", "unreal-engine", "tests", "test_drawings.py");
        string staged = Path.Combine(project, "Content", "Python", "test_drawings.py");
        Directory.CreateDirectory(Path.GetDirectoryName(staged)!);
        bool ownsScript = !File.Exists(staged);
        if (ownsScript) File.Copy(source, staged);
        else if (!File.ReadAllBytes(source).SequenceEqual(File.ReadAllBytes(staged)))
            throw new IOException("A different drawing automation script is already staged.");

        var profile = Directory.CreateTempSubdirectory("lunden-drawings-pie-");
        string evidence = Environment.GetEnvironmentVariable("LUNDEN_TEST_DRAWINGS_OUTPUT") ?? profile.FullName;
        try
        {
            Directory.CreateDirectory(evidence);
            string report = Path.Combine(evidence, "drawings-automation");
            string log = Path.Combine(evidence, "drawings-pie.log");
            string capture = Path.Combine(evidence, "native-shared-drawing.png");
            if (File.Exists(capture)) throw new IOException("Choose a fresh drawing evidence directory.");
            await using var native = DrawingBridge.Open(profile.FullName, endpoint);
            var info = new ProcessStartInfo(engine)
            {
                UseShellExecute = false, CreateNoWindow = true, WindowStyle = ProcessWindowStyle.Hidden, WorkingDirectory = root
            };
            info.Environment["LUNDEN_DRAWINGS_TEST_URL"] = endpoint.ToString();
            info.Environment["LUNDEN_DRAWINGS_TEST_CAPTURE"] = capture;
            foreach (string value in new[] {
                Path.Combine(project, "Lunden.uproject"), "-EnablePlugins=PythonAutomationTest",
                "-ExecCmds=Automation RunTests Editor.Python.Lunden.test_drawings; Quit", "-TestExit=Automation Test Queue Empty",
                "-ReportExportPath=" + report, "-abslog=" + log, "-UserDir=" + profile.FullName,
                "-unattended", "-d3d12", "-RenderOffScreen", "-nosplash", "-nosound", "-nop4", native.GameArgument
            }) info.ArgumentList.Add(value);
            using var editor = Process.Start(info) ?? throw new IOException("Could not start the stock drawing viewer.");
            try { await editor.WaitForExitAsync(ct); }
            finally
            {
                if (!editor.HasExited) { editor.Kill(entireProcessTree: true); await editor.WaitForExitAsync(); }
            }
            Assert.True(editor.ExitCode == 0, $"Drawing automation exited {editor.ExitCode}. Log: {log}");
            using var result = JsonDocument.Parse(await File.ReadAllTextAsync(Path.Combine(report, "index.json"), ct));
            var summary = result.RootElement;
            Assert.Equal(0, summary.GetProperty("failed").GetInt32());
            Assert.Equal(0, summary.GetProperty("notRun").GetInt32());
            Assert.True(summary.GetProperty("succeeded").GetInt32() + summary.GetProperty("succeededWithWarnings").GetInt32() > 0);
            Assert.True(File.Exists(capture), "The native screenshot was not written.");
            Assert.Contains("LUNDEN_DRAWINGS_PIE_OK", await File.ReadAllTextAsync(log, ct));
        }
        finally
        {
            if (ownsScript) File.Delete(staged);
            if (evidence != profile.FullName) profile.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task DrawingAndPaperRoundTripBetweenLauncherAndWebProtocol()
    {
        string? engine = Environment.GetEnvironmentVariable("LUNDEN_TEST_DRAWINGS_EDITOR");
        if (engine != null && (!OperatingSystem.IsWindows() || !File.Exists(engine) ||
            !Path.GetFileName(engine).Equals("UnrealEditor-Cmd.exe", StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException("LUNDEN_TEST_DRAWINGS_EDITOR must point to the stock Windows UnrealEditor-Cmd.exe.");
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(engine == null ? 25 : 900));
        var ct = deadline.Token;
        // #2637: LUNDEN_TEST_DRAWINGS_WORKER_PORT names a fresh loopback cloudflare/dev.mjs that outlives the test, so a
        // browser can read what the native player taped up (LUNDEN_DRAWINGS_TEST_KEEP keeps it there).
        string? external = Environment.GetEnvironmentVariable("LUNDEN_TEST_DRAWINGS_WORKER_PORT");
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = external != null ? int.Parse(external, CultureInfo.InvariantCulture) : ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo(external != null ? "cmd.exe" : "node")
        {
            WorkingDirectory = WorkerRoot(),
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true
        };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        if (external != null)
        {
            start.ArgumentList.Add("/c");
            start.ArgumentList.Add($"echo localhost:{port}");
        }
        else
        {
            start.ArgumentList.Add("cloudflare/dev.mjs");
            start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        }
        using var worker = Process.Start(start)!;
        try
        {
            Assert.Contains($"localhost:{port}", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"http://127.0.0.1:{port}/");
            using var nativeHttp = new HttpClient();
            using var browser = new HttpClient { BaseAddress = endpoint };
            browser.DefaultRequestHeaders.Add("Origin", "https://solwation.github.io");
            var native = new DrawingCloud(nativeHttp, endpoint);
            var image = DrawingImage.Parse("data:image/png;base64," + Png);
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();

            Assert.Empty(await native.List(ct));
            var drawing = new DrawingPlacement("synthetic-one", "wall", 1, [1.5, 2, 3.25], [0, -1, 0], .125,
                now, now, [0, 0, -1]);
            var created = await native.Put(drawing, image, ct);
            Assert.Equal(1, created.Revision);
            using (var published = await browser.GetAsync("drawings", ct))
            {
                published.EnsureSuccessStatusCode();
                Assert.Contains("https://solwation.github.io", published.Headers.GetValues("Access-Control-Allow-Origin"));
                var list = await published.Content.ReadFromJsonAsync<JsonElement>(ct);
                var webRow = Assert.Single(list.EnumerateArray());
                Assert.Equal(drawing.Id, webRow.GetProperty("id").GetString());
                Assert.Equal(new[] { 1.5, 2, 3.25 }, webRow.GetProperty("pos").EnumerateArray().Select(p => p.GetDouble()));
                Assert.Equal(new[] { 0d, 0, -1 }, webRow.GetProperty("up").EnumerateArray().Select(p => p.GetDouble()));
            }
            Assert.Equal(image.Bytes, await browser.GetByteArrayAsync("drawings/synthetic-one", ct));

            using (var moved = await browser.PutAsJsonAsync("drawings/synthetic-one", drawing with
            {
                Surface = "fridge", Pos = [.12, .15, .41], Up = null, Updated = now + 10
            }, new JsonSerializerOptions(JsonSerializerDefaults.Web)
            {
                DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull
            }, ct))
                moved.EnsureSuccessStatusCode();

            using var restartedHttp = new HttpClient();
            var restarted = new DrawingCloud(restartedHttp, endpoint);
            var movedRow = Assert.Single(await restarted.List(ct));
            Assert.Equal("fridge", movedRow.Surface);
            Assert.Equal(new[] { .12, .15, .41 }, movedRow.Pos);
            Assert.Equal(now + 10, movedRow.Updated);
            Assert.Equal(2, movedRow.Revision);
            Assert.Equal(image.Bytes, (await restarted.ReadImage(drawing.Id, ct))!.Bytes);
            var rejectedOlder = await restarted.Put(drawing, null, ct);
            Assert.Equal(movedRow.Updated, rejectedOlder.Updated);

            Assert.Null(await restarted.ReadPaper(ct));
            Assert.Equal(now, await restarted.PutPaper(image, now, ct));
            using (var oldPaper = await browser.GetAsync("paper", ct))
                Assert.Equal(image.Encode(), (await oldPaper.Content.ReadFromJsonAsync<JsonElement>(ct)).GetProperty("image").GetString());
            var secondImage = DrawingImage.Parse("data:image/png;base64," + ReplacementPng);
            using (var replacement = await browser.PutAsJsonAsync("paper", new { image = secondImage.Encode(), updated = now + 20 }, ct))
                replacement.EnsureSuccessStatusCode();
            var receivedPaper = (await restarted.ReadPaper(ct))!.Value;
            Assert.Equal(now + 20, receivedPaper.Updated);
            Assert.Equal(secondImage.Bytes, receivedPaper.Image.Bytes);
            Assert.Equal(now + 20, await restarted.PutPaper(image, now, ct));

            await restarted.Delete(drawing.Id, ct);
            using (var gone = await browser.GetAsync("drawings/synthetic-one", ct))
                Assert.Equal(HttpStatusCode.NotFound, gone.StatusCode);
            Assert.Null(await restarted.ReadImage(drawing.Id, ct));
            Assert.Empty(await restarted.List(ct));

            var syntheticProfile = Directory.CreateTempSubdirectory("lunden-drawings-");
            try
            {
                string firstSession;
                await using (var bridge = DrawingBridge.Open(syntheticProfile.FullName, endpoint))
                {
                    firstSession = bridge.DirectoryPath;
                    var placement = drawing with { Id = "synthetic-file-drawing", Updated = now + 30 };
                    var serialized = JsonSerializer.Serialize(placement, new JsonSerializerOptions(JsonSerializerDefaults.Web));
                    Assert.StartsWith("ok\t", await GameCommand(bridge, 1, "put\t" + serialized, ct, secondImage.Bytes));
                    Assert.Equal(secondImage.Bytes, await browser.GetByteArrayAsync("drawings/synthetic-file-drawing", ct));
                }
                Assert.False(Directory.Exists(firstSession));

                await using (var resumed = DrawingBridge.Open(syntheticProfile.FullName, endpoint))
                {
                    Assert.NotEqual(firstSession, resumed.DirectoryPath);
                    Assert.Contains("synthetic-file-drawing", await GameCommand(resumed, 1, "list", ct));
                    string reply = await GameCommand(resumed, 2, "image\tsynthetic-file-drawing", ct);
                    Assert.StartsWith("ok\t", reply);
                    using var data = JsonDocument.Parse(reply[3..]);
                    string name = data.RootElement.GetProperty("image").GetString()!;
                    Assert.Equal(secondImage.Bytes, await File.ReadAllBytesAsync(Path.Combine(resumed.DirectoryPath, name), ct));
                    string snapshot = await GameCommand(resumed, 3, "snapshot", ct);
                    var rows = snapshot.Split('\n');
                    Assert.Equal("ok", rows[0]);
                    // #2854: the shared desk sheet is the last row, its image beside the drawings'
                    var paperRow = rows[^1].Split('\t');
                    Assert.Equal(new[] { "paper", $"drawing-paper-{now + 20}.png", (now + 20).ToString(CultureInfo.InvariantCulture) }, paperRow);
                    Assert.Equal(secondImage.Bytes, await File.ReadAllBytesAsync(Path.Combine(resumed.DirectoryPath, paperRow[1]), ct));
                    var pose = rows[1].Split('\t');
                    Assert.Equal(15, pose.Length);
                    Assert.Equal("wall", pose[13]);
                    Assert.Equal(now.ToString(CultureInfo.InvariantCulture), pose[14]);
                    Assert.Equal("synthetic-file-drawing", pose[0]);
                    Assert.Equal(new[] { "150", "325", "200" }, pose[2..5]);
                    Assert.Equal(secondImage.Bytes, await File.ReadAllBytesAsync(Path.Combine(resumed.DirectoryPath, pose[1]), ct));

                    Assert.StartsWith("ok\t", await GameCommand(resumed, 4, $"put-paper\t{now + 40}", ct, image.Bytes));
                    using (var replaced = await browser.GetAsync("paper", ct))
                        Assert.Equal(image.Encode(), (await replaced.Content.ReadFromJsonAsync<JsonElement>(ct)).GetProperty("image").GetString());

                    // #2854: the game's own sheet is a JPEG (drawing-input-<n>.jpg), sent as the web's
                    byte[] jpeg = Convert.FromBase64String(Jpeg);
                    Assert.StartsWith("ok\t", await GameCommand(resumed, 5, $"put-paper\t{now + 50}", ct, jpeg, ".jpg"));
                    using (var drawn = await browser.GetAsync("paper", ct))
                        Assert.Equal("data:image/jpeg;base64," + Jpeg, (await drawn.Content.ReadFromJsonAsync<JsonElement>(ct)).GetProperty("image").GetString());
                    Assert.False(File.Exists(Path.Combine(resumed.DirectoryPath, "drawing-input-5.jpg")));

                    Assert.Equal("ok", await GameCommand(resumed, 6, "delete\tsynthetic-file-drawing", ct));
                    using var removed = await browser.GetAsync("drawings/synthetic-file-drawing", ct);
                    Assert.Equal(HttpStatusCode.NotFound, removed.StatusCode);
                    string paperOnly = await GameCommand(resumed, 7, "snapshot", ct);
                    Assert.Equal($"ok\npaper\tdrawing-paper-{now + 50}.jpg\t{now + 50}", paperOnly);
                    Assert.Equal(jpeg, await File.ReadAllBytesAsync(Path.Combine(resumed.DirectoryPath, $"drawing-paper-{now + 50}.jpg"), ct));
                    Assert.False(File.Exists(Path.Combine(resumed.DirectoryPath, $"drawing-paper-{now + 20}.png")));
                }
            }
            finally { syntheticProfile.Delete(recursive: true); }
            if (engine != null) await VerifyStockViewer(engine, endpoint, ct);
        }
        finally
        {
            if (!worker.HasExited) { worker.Kill(entireProcessTree: true); await worker.WaitForExitAsync(); }
        }
    }

    [Fact]
    public async Task ChangesWaitAndAreSentAgainInOrderWhileTheWorkerIsAway()
    {
        // #2855: local first (src/cloud.js). With no Worker a put and a delete stay queued and are sent again; a read is
        // answered meanwhile; once the Worker is up both arrive, the delete after the put.
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(40));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var endpoint = new Uri($"http://127.0.0.1:{port}/");
        var (first, most) = (DrawingBridge.RetryFirst, DrawingBridge.RetryMost);
        DrawingBridge.RetryFirst = TimeSpan.FromMilliseconds(200);
        DrawingBridge.RetryMost = TimeSpan.FromSeconds(1);
        var profile = Directory.CreateTempSubdirectory("lunden-drawings-retry-");
        Process? worker = null;
        try
        {
            await using var bridge = DrawingBridge.Open(profile.FullName, endpoint);
            async Task Send(long number, string packet, byte[]? image = null)
            {
                if (image != null)
                    await File.WriteAllBytesAsync(Path.Combine(bridge.DirectoryPath, $"drawing-input-{number}.png"), image, ct);
                await File.WriteAllTextAsync(Path.Combine(bridge.DirectoryPath, $"drawing-request-{number}.csv"),
                    PresencePacket.Write(packet), Encoding.Unicode, ct);
            }
            string Response(long number) => Path.Combine(bridge.DirectoryPath, $"drawing-response-{number}.csv");
            async Task<string> Answer(long number)
            {
                while (!File.Exists(Response(number))) await Task.Delay(25, ct);
                using var input = new FileStream(Response(number), FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);
                return PresencePacket.Read(input)!;
            }
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var placement = new DrawingPlacement("synthetic-queued", "wall", 1, [1.5, 2, 3.25], [0, -1, 0], .125, now, now, null);
            await Send(1, "put\t" + JsonSerializer.Serialize(placement, new JsonSerializerOptions(JsonSerializerDefaults.Web)),
                Convert.FromBase64String(Png));
            await Send(2, "delete\tsynthetic-queued");
            await Send(3, "list");
            Assert.Equal("retry", await Answer(3)); // a read is answered at once, not held behind the queue
            await Task.Delay(1500, ct);
            Assert.False(File.Exists(Response(1)));
            Assert.False(File.Exists(Response(2)));
            Assert.True(File.Exists(Path.Combine(bridge.DirectoryPath, "drawing-input-1.png")), "the queued put keeps its image");

            var start = new ProcessStartInfo("node") { WorkingDirectory = WorkerRoot(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true };
            start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
            start.ArgumentList.Add("cloudflare/dev.mjs");
            start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
            worker = Process.Start(start)!;
            Assert.Contains($"localhost:{port}", await worker.StandardOutput.ReadLineAsync(ct));
            Assert.StartsWith("ok\t", await Answer(1));
            Assert.Equal("ok", await Answer(2));
            Assert.True(File.GetLastWriteTimeUtc(Response(1)) <= File.GetLastWriteTimeUtc(Response(2)));
            using var browser = new HttpClient { BaseAddress = endpoint };
            using var gone = await browser.GetAsync("drawings/synthetic-queued", ct);
            Assert.Equal(HttpStatusCode.NotFound, gone.StatusCode); // the delete came after the put
        }
        finally
        {
            (DrawingBridge.RetryFirst, DrawingBridge.RetryMost) = (first, most);
            if (worker is { HasExited: false }) { worker.Kill(entireProcessTree: true); await worker.WaitForExitAsync(); }
            worker?.Dispose();
            profile.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task DrawingsStayOnTheWallsAndUnsentChangesGoOutAtTheNextStart()
    {
        // #2340: local first across a restart (src/posters.js IndexedDB, src/cloud.js's kept queue).
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(90));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var endpoint = new Uri($"http://127.0.0.1:{port}/");
        var profile = Directory.CreateTempSubdirectory("lunden-drawings-kept-");
        Process? worker = null;
        async Task StartWorker()
        {
            var start = new ProcessStartInfo("node") { WorkingDirectory = WorkerRoot(), UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true };
            start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
            start.ArgumentList.Add("cloudflare/dev.mjs");
            start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
            worker = Process.Start(start)!;
            Assert.Contains($"localhost:{port}", await worker.StandardOutput.ReadLineAsync(ct));
        }
        async Task Write(DrawingBridge bridge, long number, string packet, byte[]? image = null)
        {
            if (image != null)
                await File.WriteAllBytesAsync(Path.Combine(bridge.DirectoryPath, $"drawing-input-{number}.png"), image, ct);
            await File.WriteAllTextAsync(Path.Combine(bridge.DirectoryPath, $"drawing-request-{number}.csv"),
                PresencePacket.Write(packet), Encoding.Unicode, ct);
        }
        try
        {
            byte[] png = Convert.FromBase64String(Png);
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var placement = new DrawingPlacement("synthetic-kept", "wall", 1, [1.5, 2, 3.25], [0, 0, 1], .125, now, now, null);
            string Put(DrawingPlacement row) => "put\t" + JsonSerializer.Serialize(row, new JsonSerializerOptions(JsonSerializerDefaults.Web));

            // no Worker: the game's last changes are written just as the launcher closes
            await using (var away = DrawingBridge.Open(profile.FullName, endpoint))
            {
                await Write(away, 1, Put(placement), png);
                await Write(away, 2, $"put-paper\t{now}", png);
            }

            // next start, still no Worker: both are shown, a move waits behind them
            var moved = placement with { Pos = [2.5, 2, 3.25], Updated = now + 10 };
            await using (var still = DrawingBridge.Open(profile.FullName, endpoint))
            {
                var rows = (await GameCommand(still, 1, "snapshot", ct)).Split('\n');
                Assert.Equal("ok", rows[0]);
                Assert.Equal("synthetic-kept", rows[1].Split('\t')[0]);
                Assert.Equal(png, await File.ReadAllBytesAsync(Path.Combine(still.DirectoryPath, rows[1].Split('\t')[1]), ct));
                Assert.Equal($"paper\tdrawing-paper-{now}.png\t{now}", rows[2]);
                await Write(still, 2, Put(moved));
                Assert.Equal("150", rows[1].Split('\t')[2]);
                string later = await GameCommand(still, 3, "snapshot", ct);
                Assert.Equal("250", later.Split('\n')[1].Split('\t')[2]);
            }

            // next start with the Worker: the put, the sheet and the move arrive in order
            await StartWorker();
            using var browser = new HttpClient { BaseAddress = endpoint };
            await using (var online = DrawingBridge.Open(profile.FullName, endpoint))
            {
                JsonElement[] list = [];
                while (list.Length == 0 || list[0].GetProperty("pos")[0].GetDouble() != 2.5)
                {
                    await Task.Delay(100, ct);
                    list = (await browser.GetFromJsonAsync<JsonElement[]>("drawings", ct))!;
                }
                Assert.Equal(png, await browser.GetByteArrayAsync("drawings/synthetic-kept", ct));
                var paper = await browser.GetFromJsonAsync<JsonElement>("paper", ct);
                Assert.Equal(now, paper.GetProperty("updated").GetInt64());
                Assert.Equal("250", (await GameCommand(online, 1, "snapshot", ct)).Split('\n')[1].Split('\t')[2]);
            }
            worker!.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync(ct);

            // thrown away with no Worker: gone at once and after a restart
            await using (var away = DrawingBridge.Open(profile.FullName, endpoint))
            {
                await Write(away, 1, "delete\tsynthetic-kept");
                Assert.DoesNotContain("synthetic-kept", await GameCommand(away, 2, "snapshot", ct));
            }
            await using (var again = DrawingBridge.Open(profile.FullName, endpoint, offline: true))
                Assert.DoesNotContain("synthetic-kept", await GameCommand(again, 1, "snapshot", ct));
        }
        finally
        {
            if (worker is { HasExited: false }) { worker.Kill(entireProcessTree: true); await worker.WaitForExitAsync(); }
            worker?.Dispose();
            profile.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task RejectsUnsafeAddressesAndOversizeImagesBeforeAnyWrite()
    {
        using var http = new HttpClient();
        Assert.Throws<ArgumentException>(() => new DrawingCloud(http, new Uri("https://example.test/")));
        var local = new DrawingCloud(http, new Uri("http://127.0.0.1:1/"));
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        await Assert.ThrowsAsync<ArgumentException>(() => local.ReadImage("../paper", deadline.Token));
        var invalid = new DrawingImage("image/png", new byte[DrawingImage.MaxBytes + 1]);
        await Assert.ThrowsAsync<InvalidDataException>(() => local.PutPaper(invalid,
            DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), deadline.Token));
    }
}
