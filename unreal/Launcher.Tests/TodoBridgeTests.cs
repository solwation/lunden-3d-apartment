using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2717: the fridge's issue post-its. The projection is compared with the web's own src/todo.js through
// tools/unreal-engine/todo-contract.json; the bridge is run against a loopback copy of the published data/todo.json.
public sealed class TodoBridgeTests
{
    static readonly JsonSerializerOptions Web = new(JsonSerializerDefaults.Web);

    static string Repo()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "tools", "unreal-engine", "todo-contract.json"))) return dir.FullName;
        throw new FileNotFoundException("tools/unreal-engine/todo-contract.json above the test binaries");
    }

    static JsonNode Contract() => JsonNode.Parse(File.ReadAllText(Path.Combine(Repo(), "tools", "unreal-engine", "todo-contract.json")))!;

    static TodoBridge.Item[] Items(JsonNode? input) => JsonSerializer.Deserialize<TodoBridge.Item[]>(input!.ToJsonString(), Web)!;

    [Fact]
    public void ProjectionMatchesTheWebsTodoJsForEveryFixture()
    {
        var contract = Contract();
        var config = contract["notesConfig"]!;
        Assert.Equal(TodoBridge.Cols, (int)config["cols"]!);
        Assert.Equal(TodoBridge.Rows, (int)config["rows"]!);
        Assert.Equal(TodoBridge.MaxChars, (int)config["maxChars"]!);
        Assert.Equal(TodoBridge.Gap, (double)config["gap"]!);
        Assert.Equal(TodoBridge.Tilt, (double)config["tilt"]!);
        Assert.Equal(TodoBridge.Size, (double)config["size"]!);
        Assert.Equal(TodoBridge.Margin, (double)config["margin"]!);
        Assert.Equal(TodoBridge.Issues, (string)contract["issues"]!);
        // the game's text size: the largest that fits (estimated), the smallest for a text that never fits
        Assert.Equal(0, TodoBridge.SizeClass("Kranen droppar"));
        Assert.Equal(1, TodoBridge.SizeClass("Laga glitchiga kuddar"));
        Assert.Equal(2, TodoBridge.SizeClass("Dämpa speglarnas ljus"));
        Assert.Equal(2, TodoBridge.SizeClass("Ordsammansättningsövningar"));
        foreach (var pair in contract["cleanTitle"]!.AsArray())
            Assert.Equal((string)pair![1]!, TodoBridge.CleanTitle((string)pair[0]!));
        foreach (var (name, fixture) in contract["fixtures"]!.AsObject())
        {
            var (total, notes) = TodoBridge.Project(Items(fixture!["input"]));
            var want = fixture["output"]!;
            Assert.Equal((int)want["total"]!, total);
            var expected = want["notes"]!.AsArray();
            Assert.True(expected.Count == notes.Length, $"{name}: {notes.Length} notes, want {expected.Count}");
            for (int i = 0; i < notes.Length; i++)
            {
                var e = expected[i]!;
                var got = notes[i];
                string where = $"{name} note {i}";
                Assert.True((int)e["n"]! == got.N, where);
                Assert.Equal((string)e["text"]!, got.Text);
                Assert.Equal((string?)e["kind"], got.Kind);
                Assert.True((bool)e["inProgress"]! == got.InProgress, where);
                Assert.True((int)e["color"]! == got.Color && (int)e["row"]! == got.Row && (int)e["col"]! == got.Col, where);
                Assert.True((double)e["dx"]! == got.Dx && (double)e["dy"]! == got.Dy && (double)e["tilt"]! == got.Tilt,
                    $"{where}: {got.Dx} {got.Dy} {got.Tilt}");
                Assert.Equal((string)e["url"]!, got.Url);
            }
        }
    }

    static async Task Serve(TcpListener listener, string body, CancellationToken token)
    {
        using var client = await listener.AcceptTcpClientAsync(token);
        await using var stream = client.GetStream();
        using var reader = new StreamReader(stream, leaveOpen: true);
        Assert.StartsWith("GET /data/todo.json ", await reader.ReadLineAsync(token));
        string? line;
        do { line = await reader.ReadLineAsync(token); } while (!string.IsNullOrEmpty(line));
        byte[] data = Encoding.UTF8.GetBytes(body);
        await stream.WriteAsync(Encoding.ASCII.GetBytes(
            $"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {data.Length}\r\nConnection: close\r\n\r\n"), token);
        await stream.WriteAsync(data, token);
    }

    // The game opens the table like UE's file reader (shared reading); a missing or replaced file is retried.
    static async Task<string?> Read(TodoBridge bridge, string key, CancellationToken token)
    {
        string table = Path.Combine(bridge.DirectoryPath, TodoBridge.TableName);
        while (true)
        {
            try
            {
                using var stream = new FileStream(table, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                return PresencePacket.Read(stream, key);
            }
            catch (Exception ex) when (ex is FileNotFoundException or IOException) { await Task.Delay(20, token); }
        }
    }

    static string Published(string fixture) => Contract()["fixtures"]![fixture]!["input"]!.ToJsonString();

    [Fact]
    public async Task FetchesCachesRefreshesDuringAVisitAndStartsOffline()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        var token = deadline.Token;
        using var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var endpoint = new Uri($"http://127.0.0.1:{((IPEndPoint)listener.LocalEndpoint).Port}/data/todo.json");
        var profile = Directory.CreateTempSubdirectory("lunden-todo-test-");
        try
        {
            Task request = Serve(listener, Published("sample"), token);
            await using (var launch = TodoBridge.Open(profile.FullName, offline: false, endpoint, TimeSpan.FromMilliseconds(300)))
            {
                Assert.StartsWith("-LundenTodoBridge=", launch.GameArgument);
                await launch.Ready;
                await request;
                Assert.Equal("Publicerade ärenden", await Read(launch, "Source", token));
                Assert.Equal("7", await Read(launch, "Count", token));
                Assert.Equal("335", await Read(launch, "N0", token));
                Assert.Equal("Laga glitchiga kuddar", await Read(launch, "Text0", token));
                Assert.Equal("https://github.com/solwation/lunden-3d-apartment/issues/335", await Read(launch, "Url0", token));
                string? first = await Read(launch, "Stamp", token);
                // a publication during the visit: the next fetch replaces the table while the game may read it
                request = Serve(listener, Published("long"), token);
                await request;
                string? stamp;
                while ((stamp = await Read(launch, "Stamp", token)) == first) await Task.Delay(20, token);
                Assert.Equal("12", await Read(launch, "Count", token));
                Assert.Equal("15", await Read(launch, "Total", token));
                Assert.Equal("+ 4 till …", await Read(launch, "Text11", token));
                Assert.Equal("https://github.com/solwation/lunden-3d-apartment/issues", await Read(launch, "Url11", token));
            }
            listener.Stop();
            // offline with the last good copy: the refreshed list, marked as fetched earlier
            await using (var launch = TodoBridge.Open(profile.FullName, offline: true, endpoint))
            {
                await launch.Ready;
                Assert.Equal("Senast hämtade ärenden", await Read(launch, "Source", token));
                Assert.Equal("12", await Read(launch, "Count", token));
                Assert.Equal("Kranen droppar", await Read(launch, "Text0", token));
            }
            // offline without a copy: no table, so the game shows no notes (the web's empty list)
            await using (var launch = TodoBridge.Open(Path.Combine(profile.FullName, "fresh"), offline: true, endpoint))
            {
                await launch.Ready;
                Assert.False(File.Exists(Path.Combine(launch.DirectoryPath, TodoBridge.TableName)));
            }
        }
        finally { profile.Delete(recursive: true); }
    }

    [Fact]
    public async Task ReplacingTheTableWaitsForAReaderAndNeverShowsAHalfFile()
    {
        var dir = Directory.CreateTempSubdirectory("lunden-todo-atomic-");
        try
        {
            string target = Path.Combine(dir.FullName, TodoBridge.TableName);
            await TodoBridge.WriteAtomic(target, Encoding.UTF8.GetBytes("old"), CancellationToken.None);
            Task write;
            // UE's reader shares reading and writing but not deletion: Windows refuses the replace until it is closed
            using (var reader = new FileStream(target, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
            {
                write = TodoBridge.WriteAtomic(target, Encoding.UTF8.GetBytes(new string('x', 200_000)), CancellationToken.None);
                await Task.Delay(100);
                Assert.Equal("old", new StreamReader(reader).ReadToEnd());
            }
            await write;
            Assert.Equal(200_000, File.ReadAllText(target).Length);
            Assert.Single(Directory.GetFiles(dir.FullName));
        }
        finally { dir.Delete(recursive: true); }
    }

    // Writes the PIE test's tables (tools/unreal-engine/tests/test_todo_notes.py) with the real bridge code:
    // LUNDEN_TODO_GAME_FIXTURE=<directory> dotnet test --filter TodoBridgeTests.WritesTheGameFixture
    [Fact]
    public void WritesTheGameFixture()
    {
        string? target = Environment.GetEnvironmentVariable("LUNDEN_TODO_GAME_FIXTURE");
        if (string.IsNullOrEmpty(target)) return;
        Directory.CreateDirectory(target);
        var expected = new JsonObject();
        foreach (var (name, fixture, fresh) in new[] { ("cached", "sample", false), ("published", "long", true), ("updated", "cleaning", true) })
        {
            var items = Items(Contract()["fixtures"]![fixture]!["input"]);
            File.WriteAllText(Path.Combine(target, name + ".csv"), TodoBridge.Table(items, fresh), new UTF8Encoding(true));
            expected[name] = JsonSerializer.SerializeToNode(TodoBridge.Project(items).Notes, Web);
        }
        File.WriteAllText(Path.Combine(target, "expected.json"), expected.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        File.WriteAllText(Path.Combine(target, "todo-notes-2717-fixture"), "");
    }
}
