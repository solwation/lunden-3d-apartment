using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Json;
using System.Net.Sockets;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class BoardsBridgeTests
{
    static string WorkerRoot()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "cloudflare", "dev.mjs"))) return dir.FullName;
        throw new FileNotFoundException("The repository's local Worker fixture is required.");
    }

    static async Task<string?> GameRequest(BoardsBridge bridge, CancellationToken ct, string key = "Packet")
    {
        string id = Guid.NewGuid().ToString("N");
        string result = Path.Combine(bridge.DirectoryPath, $"result-{id}.csv");
        await File.WriteAllTextAsync(Path.Combine(bridge.DirectoryPath, $"boards-{id}.csv"),
            PresencePacket.Write("snapshot"), ct);
        while (!File.Exists(result)) await Task.Delay(25, ct);
        using var stream = TestFiles.Open(result, ct);
        return PresencePacket.Read(stream, key);
    }

    [Fact]
    public void PortraitCodesMatchWebValidation()
    {
        string?[] examples = [null, "", "1203101", "120310101", "120310101100", "120310101200u1",
            "120310101099", "120310101201", "9999999", "1203101x1234", "1203101\n", "1203101A0",
            "120310101175" + string.Concat(Enumerable.Repeat("x123", 15)),
            "1203101" + string.Concat(Enumerable.Repeat("x123", 16))];
        var info = new ProcessStartInfo("node") { WorkingDirectory = WorkerRoot(), UseShellExecute = false, RedirectStandardOutput = true };
        info.ArgumentList.Add("--input-type=module");
        info.ArgumentList.Add("-e");
        info.ArgumentList.Add("import {cleanLook} from './cloudflare/games.js'; console.log(JSON.stringify(" +
            JsonSerializer.Serialize(examples) + ".map(v => cleanLook(v) ?? '-')));");
        using var js = Process.Start(info)!;
        string result = js.StandardOutput.ReadToEnd();
        js.WaitForExit();
        Assert.Equal(0, js.ExitCode);
        Assert.Equal(JsonSerializer.Deserialize<string[]>(result), examples.Select(BoardsBridge.Portrait).ToArray());
    }

    static async Task VerifyStockMenu(string engine, string evidence, string userDir, string mode,
        string? bridgeArgument, CancellationToken ct)
    {
        string root = WorkerRoot();
        string project = Path.Combine(root, "unreal", "Lunden");
        string report = Path.Combine(evidence, $"automation-{mode}");
        string log = Path.Combine(evidence, $"pie-{mode}.log");
        string image = Path.Combine(evidence, $"topplistor-{mode}.png");
        if (File.Exists(image) || File.Exists(log))
            throw new IOException("Choose a fresh boards evidence directory.");
        string source = Path.Combine(root, "tools", "unreal-engine", "tests", "test_boards.py");
        string staged = Path.Combine(project, "Content", "Python", "test_boards.py");
        if (!File.Exists(staged) || !File.ReadAllBytes(source).SequenceEqual(File.ReadAllBytes(staged)))
            throw new IOException("Stage the exact boards automation script in the isolated Unreal project first.");
        Directory.CreateDirectory(userDir);
        var info = new ProcessStartInfo(engine)
        {
            WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden
        };
        info.Environment["LUNDEN_TEST_BOARDS_MODE"] = mode;
        info.Environment["LUNDEN_TEST_BOARDS_EVIDENCE"] = evidence;
        foreach (string value in new[] {
            Path.Combine(project, "Lunden.uproject"), "-EnablePlugins=PythonAutomationTest",
            "-ExecCmds=Automation RunTests Editor.Python.Lunden.test_boards; Quit",
            "-TestExit=Automation Test Queue Empty", "-ReportExportPath=" + report, "-abslog=" + log,
            "-UserDir=" + userDir, "-ResX=1280", "-ResY=720", "-ForceRes",
            "-Unattended", "-D3D12", "-RenderOffscreen", "-NoSplash", "-NoSound", "-NoP4"
        }) info.ArgumentList.Add(value);
        if (bridgeArgument != null) info.ArgumentList.Add(bridgeArgument);
        using var editor = Process.Start(info) ?? throw new IOException("Could not start the stock boards menu.");
        try { await editor.WaitForExitAsync(ct); }
        finally
        {
            if (!editor.HasExited)
            {
                editor.Kill(entireProcessTree: true);
                await editor.WaitForExitAsync();
            }
        }
        Assert.True(editor.ExitCode == 0, $"Boards automation ({mode}) exited {editor.ExitCode}. Log: {log}");
        using var result = JsonDocument.Parse(await File.ReadAllTextAsync(Path.Combine(report, "index.json"), ct));
        Assert.Equal(0, result.RootElement.GetProperty("failed").GetInt32());
        Assert.Equal(0, result.RootElement.GetProperty("notRun").GetInt32());
        Assert.Contains("LUNDEN_BOARDS_PIE_OK " + mode, await File.ReadAllTextAsync(log, ct));
        Assert.True(File.Exists(image), $"No {mode} native menu screenshot.");
    }

    [Fact]
    public async Task ReadsBothRankingsFromTheWorkerAcrossLaunchesAndReportsAnOutage()
    {
        string? engine = Environment.GetEnvironmentVariable("LUNDEN_TEST_BOARDS_EDITOR");
        string? evidence = Environment.GetEnvironmentVariable("LUNDEN_TEST_BOARDS_OUTPUT");
        if (engine != null && (!OperatingSystem.IsWindows() || !File.Exists(engine) ||
            !Path.GetFileName(engine).Equals("UnrealEditor-Cmd.exe", StringComparison.OrdinalIgnoreCase) || evidence == null))
            throw new InvalidOperationException("Set the stock Windows UnrealEditor-Cmd.exe and a fresh evidence directory.");
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(engine == null ? 25 : 180));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var info = new ProcessStartInfo("node")
        {
            WorkingDirectory = WorkerRoot(), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true
        };
        info.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        info.ArgumentList.Add("cloudflare/dev.mjs");
        info.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(info)!;
        var profile = Directory.CreateTempSubdirectory("lunden-boards-synthetic-");
        try
        {
            Assert.Contains($"localhost:{port}", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"http://127.0.0.1:{port}/boards");
            using var webA = new HttpClient();
            using var webB = new HttpClient();
            webA.DefaultRequestHeaders.Add("Origin", "https://solwation.github.io");
            webB.DefaultRequestHeaders.Add("Origin", "https://solwation.github.io");

            string first;
            await using (var empty = BoardsBridge.Open(profile.FullName, endpoint))
            {
                first = empty.DirectoryPath;
                Assert.Equal("ok\tInga resultat ännu.\tInga resultat ännu.", await GameRequest(empty, ct));
            }
            Assert.False(Directory.Exists(first));
            using var a = await webA.PostAsJsonAsync(endpoint, new
            {
                id = "board-test-ava", name = "Åva", avatar = "120310101175u1", c = new { tasks = 26 }
            }, ct);
            a.EnsureSuccessStatusCode();
            using var b = await webB.PostAsJsonAsync(endpoint, new
            {
                id = "board-test-bosse", name = "Bosse", c = new { tasks = 21, duckFeeds = 150 }
            }, ct);
            b.EnsureSuccessStatusCode();
            string before = await webA.GetStringAsync(endpoint, ct);
            await using (var populated = BoardsBridge.Open(profile.FullName, endpoint))
            {
                Assert.NotEqual(first, populated.DirectoryPath);
                string expected = "ok\t1. Åva  ·  26\n2. Bosse  ·  21\t1. Bosse  ·  3\n2. Åva  ·  1";
                Assert.Equal(expected, await GameRequest(populated, ct));
                Assert.Equal(expected, await GameRequest(populated, ct));
                Assert.Equal("120310101175u1\n-", await GameRequest(populated, ct, "TaskLooks"));
                Assert.Equal("-\n120310101175u1", await GameRequest(populated, ct, "MedalLooks"));
                Assert.Equal("Inga resultat ännu", await GameRequest(populated, ct, "Board.score"));
                Assert.Null(await GameRequest(populated, ct, "Scores"));
                if (engine != null)
                    await VerifyStockMenu(engine, evidence!, Path.Combine(profile.FullName, "online"),
                        "online", populated.GameArgument, ct);
            }
            Assert.Equal(before, await webB.GetStringAsync(endpoint, ct));

            worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync(ct);
            await using var stopped = BoardsBridge.Open(profile.FullName, endpoint);
            Assert.Equal("unavailable", await GameRequest(stopped, ct));
            if (engine != null)
                await VerifyStockMenu(engine, evidence!, Path.Combine(profile.FullName, "offline"), "offline", null, ct);
        }
        finally
        {
            if (!worker.HasExited)
            {
                worker.Kill(entireProcessTree: true);
                await worker.WaitForExitAsync();
            }
            profile.Delete(recursive: true);
        }
    }

    static async Task<string?> GameSync(BoardsBridge bridge, string packet, CancellationToken ct)
    {
        string id = Guid.NewGuid().ToString("N");
        string result = Path.Combine(bridge.DirectoryPath, $"result-{id}.csv");
        await File.WriteAllTextAsync(Path.Combine(bridge.DirectoryPath, $"sync-{id}.csv"), PresencePacket.Write(packet), ct);
        while (!File.Exists(result)) await Task.Delay(25, ct);
        using var stream = TestFiles.Open(result, ct);
        return PresencePacket.Read(stream);
    }

    [Fact]
    public async Task UploadsTheCountersAndRestoresTheMedalLevels() // #2877
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(25));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var info = new ProcessStartInfo("node")
        {
            WorkingDirectory = WorkerRoot(), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true
        };
        info.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        info.ArgumentList.Add("cloudflare/dev.mjs");
        info.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(info)!;
        var profile = Directory.CreateTempSubdirectory("lunden-boards-sync-");
        try
        {
            Assert.Contains($"localhost:{port}", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"http://127.0.0.1:{port}/boards");
            const string player = "0123456789ABCDEF0123456789ABCDEF";
            string today = BoardsBridge.Day(DateTimeOffset.Now);
            await using (var bridge = BoardsBridge.Open(profile.FullName, endpoint))
            {
                // a new player with no counters only asks (restore): nothing is stored
                Assert.Equal("ok\t", await GameSync(bridge, $"sync\t{player}\tÅva\t\t", ct));
                // counters above zero are posted; an unknown key is dropped by the Worker; doors 600 = Dörrvakt level 1
                Assert.Equal($"ok\tdoors:1:{today}", await GameSync(bridge,
                    $"sync\t{player}\tÅva\t\tdoors=600;taps=3;metres=12;bogus=9;", ct));
                Assert.Equal("unavailable", await GameSync(bridge, "sync\tbad id!\tÅva\t\tdoors=1;", ct));
            }
            using var web = new HttpClient();
            string lists = await web.GetStringAsync(endpoint, ct);
            Assert.Contains("Åva", lists);
            Assert.DoesNotContain("bogus", lists);
            await using (var again = BoardsBridge.Open(profile.FullName, endpoint))
                // a reinstalled game (empty statistics) gets its levels back
                Assert.Equal($"ok\tdoors:1:{today}", await GameSync(again, $"sync\t{player}\tÅva\t\t", ct));
            // the game's last sync as it quits, written just before the bridge closes, is still posted (another player:
            // the Worker writes a player at most once per MIN_GAP)
            const string quitter = "FEDCBA9876543210FEDCBA9876543210";
            await using (var quitting = BoardsBridge.Open(profile.FullName, endpoint))
                await File.WriteAllTextAsync(Path.Combine(quitting.DirectoryPath, $"sync-{Guid.NewGuid():N}.csv"),
                    PresencePacket.Write($"sync\t{quitter}\tBo\t\tdoors=1300;"), ct);
            await using (var next = BoardsBridge.Open(profile.FullName, endpoint))
                Assert.Equal($"ok\tdoors:2:{today}", await GameSync(next, $"sync\t{quitter}\tBo\t\t", ct));
            worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync(ct);
            await using var stopped = BoardsBridge.Open(profile.FullName, endpoint);
            Assert.Equal("unavailable", await GameSync(stopped, $"sync\t{player}\tÅva\t\tdoors=601;", ct));
        }
        finally
        {
            if (!worker.HasExited)
            {
                worker.Kill(entireProcessTree: true);
                await worker.WaitForExitAsync();
            }
            profile.Delete(recursive: true);
        }
    }

    [Fact]
    public void ShowsTheDayAsTheWebsMedals() =>
        Assert.Equal("6 dec. 2026", BoardsBridge.Day(new DateTimeOffset(2026, 12, 6, 12, 0, 0, TimeSpan.Zero)));

    [Theory]
    [InlineData("https://127.0.0.1:8080/boards")]
    [InlineData("http://127.0.0.1:8080/players")]
    [InlineData("http://example.test/boards")]
    public void RefusesANonFixtureEndpoint(string endpoint)
    {
        Assert.Throws<ArgumentException>(() => BoardsBridge.Open(Path.GetTempPath(), new Uri(endpoint)));
    }

    /// <summary>#3122: the same lists, words, order, days and own row as the web's picker shows for the same answers.</summary>
    [Theory]
    [InlineData("board-test-ava", "Åva")]
    [InlineData("board-test-nobody", "")]
    public async Task ListsAreTheWebs(string id, string name)
    {
        string key = BoardLists.RowKey(id);
        object Row(string who, long value, string? medal = null, string? rowKey = null) => new { key = rowKey ?? "0011223344556677", name = who, value, score = value, updated = 1797000000000 + value, medal };
        var boards = new Dictionary<string, object[]>
        {
            ["flest-steps"] = [Row("åva", 1234567), Row("", 900, rowKey: key), Row("Bo", 12)], ["medaljer-hogsta"] = [Row("Bo", 3, "ducks")],
            ["forst-tasks"] = [Row("Cia", 1796990000000)], ["medaljer-total"] = [Row("Åva", 7)]
        };
        object[] scores = [Row("Bo", 26321), Row("Åva", 120), Row("", 0, rowKey: key)];
        string answer = JsonSerializer.Serialize(new { boards, scores, me = new { id, name } });
        var info = new ProcessStartInfo("node") { WorkingDirectory = WorkerRoot(), UseShellExecute = false, RedirectStandardInput = true, RedirectStandardOutput = true,
            StandardOutputEncoding = new System.Text.UTF8Encoding(false) }; // node writes UTF-8; Windows would read it as the console's code page
        info.ArgumentList.Add("unreal/Launcher.Tests/board-lists.mjs");
        using var js = Process.Start(info)!;
        await using (var input = js.StandardInput.BaseStream) await input.WriteAsync(System.Text.Encoding.UTF8.GetBytes(answer));
        string said = await js.StandardOutput.ReadToEndAsync();
        await js.WaitForExitAsync();
        Assert.Equal(0, js.ExitCode);
        var web = JsonSerializer.Deserialize<Dictionary<string, string>>(said)!;

        using var json = JsonDocument.Parse(answer);
        var root = json.RootElement;
        string table = "Key,SourceString\n" + BoardLists.Web.Table(BoardLists.Read(root.GetProperty("scores"), "score"),
            list => root.GetProperty("boards").TryGetProperty(list, out var rows) ? BoardLists.Read(rows, "value") : [], id, name);
        string Said(string tableKey)
        {
            using var stream = new MemoryStream(System.Text.Encoding.UTF8.GetBytes(table));
            return PresencePacket.Read(stream, tableKey)!;
        }
        Assert.Equal(web["menu"], Said("Boards").Replace('\t', '|'));
        foreach (string list in web.Keys.Where(k => k != "menu"))
            Assert.Equal((list, web[list]), (list, string.Join('\n', Said("Board." + list).Split('\n').Select(line => line.Split('\t'))
                .Select(f => f.Length == 1 ? f[0] : string.Join('|', f[0], f[1], f[2], f[4])))));
    }
}
