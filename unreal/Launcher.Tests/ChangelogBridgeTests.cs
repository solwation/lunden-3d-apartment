using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class ChangelogBridgeTests
{
    static ChangelogBridge.Row Row(int id, string text, long? t = null, string? group = null, int[]? issues = null)
        => new(id, "2026-12-04", text, t, group, issues);

    [Fact]
    public void PublicationTimeWinsOverIdAndGroupingRetainsNewMember()
    {
        var state = new ChangelogBridge.State(13, 30, []);
        var rows = new[] { Row(12, "publicerad senare", 31, "ducks", [2354]), Row(13, "tidigare", 30, "ducks", [2345]),
            Row(14, "samma sekund", 30), Row(11, "tidig rad", 25) };
        var (next, projected) = ChangelogBridge.Project(rows, state);
        Assert.Equal([12, 14, 11], projected.Select(row => row.Row.Id));
        Assert.True(projected[0].IsNew);
        Assert.Equal("Förbättrade ankor: utseende, läten och beteende (#2345, #2354)", projected[0].Row.Text);
        Assert.All(projected.Skip(1), row => Assert.False(row.IsNew));
        Assert.Equal(31, next.SeenTime);
        Assert.Equal(14, next.SeenId);
        Assert.All(ChangelogBridge.Project(rows, next).Rows, row => Assert.False(row.IsNew));
        Assert.True(ChangelogBridge.Project(rows, state with { SeenTime = 0 }).Rows[0].IsNew);
        Assert.False(ChangelogBridge.Project([Row(18, "första besöket")], new(0, 0, [])).Rows[0].IsNew);
        Assert.True(ChangelogBridge.Project([Row(18, "ostämplad")], state).Rows[0].IsNew);
    }

    [Fact]
    public void OfflineCacheKeepsLatePublishedRowsAndOldGroupReferencesBeyondTheDisplayWindow()
    {
        var old = new[] { Row(500, "anknyhet", 800, "ducks", [2354]) }
            .Concat(Enumerable.Range(1, 200).Select(i => Row(i + 100, "tidigare rad", 799 - i))).ToArray();
        var prior = ChangelogBridge.Project(old, new(0, 0, [])).Next;
        var published = old.Concat([Row(12, "senaste publicering", 801), Row(11, "äldre anknyhet", 100, "ducks", [2345])]).ToArray();
        var (cached, online) = ChangelogBridge.Project(published, prior);
        Assert.Equal(12, online[0].Row.Id);
        Assert.True(online[0].IsNew);
        Assert.Equal(100, online.Length);
        var offline = ChangelogBridge.Project(cached.Rows, cached).Rows;
        Assert.Equal(12, offline[0].Row.Id);
        Assert.Equal("Förbättrade ankor: utseende, läten och beteende (#2345, #2354)", offline[1].Row.Text);
        Assert.All(offline, row => Assert.False(row.IsNew));
    }

    static async Task Serve(TcpListener listener, ChangelogBridge.Row[] rows, CancellationToken token)
    {
        using var client = await listener.AcceptTcpClientAsync(token);
        await using var stream = client.GetStream();
        using var reader = new StreamReader(stream, leaveOpen: true);
        Assert.StartsWith("GET /data/changelog.json ", await reader.ReadLineAsync(token));
        string? line;
        do { line = await reader.ReadLineAsync(token); } while (!string.IsNullOrEmpty(line));
        byte[] body = JsonSerializer.SerializeToUtf8Bytes(rows, new JsonSerializerOptions(JsonSerializerDefaults.Web)
        {
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        });
        await stream.WriteAsync(Encoding.ASCII.GetBytes(
            $"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {body.Length}\r\nConnection: close\r\n\r\n"), token);
        await stream.WriteAsync(body, token);
    }

    static async Task<string?> Read(ChangelogBridge bridge, string key, CancellationToken token)
    {
        string table = Path.Combine(bridge.DirectoryPath, "changelog.csv");
        while (!File.Exists(table)) await Task.Delay(20, token);
        using var stream = TestFiles.Open(table, token);
        return PresencePacket.Read(stream, key);
    }

    [Fact]
    public async Task PublishesCurrentRowsOnRepeatVisitsAndUsesTheLastGoodOfflineCopy()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        var token = deadline.Token;
        using var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var endpoint = new Uri($"http://127.0.0.1:{((IPEndPoint)listener.LocalEndpoint).Port}/data/changelog.json");
        var profile = Directory.CreateTempSubdirectory("lunden-changelog-test-");
        try
        {
            var first = new[] { Row(14, "Första publicerade raden", 30) };
            string previousDirectory;
            Task request = Serve(listener, first, token);
            await using (var launch = ChangelogBridge.Open(profile.FullName, offline: false, endpoint))
            {
                previousDirectory = launch.DirectoryPath;
                Assert.StartsWith("-LundenNewsBridge=", launch.GameArgument);
                Assert.Equal("2026-12-04\nFörsta publicerade raden", await Read(launch, "Entries", token));
                Assert.Equal("Publicerade ändringar", await Read(launch, "Source", token));
                await request;
            }
            Assert.False(Directory.Exists(previousDirectory));

            var latest = new[] { Row(13, "Raden med lägre ID kom ändå sist", 32), first[0] };
            request = Serve(listener, latest, token);
            await using (var launch = ChangelogBridge.Open(profile.FullName, offline: false, endpoint))
            {
                string expected = "2026-12-04   Nytt\nRaden med lägre ID kom ändå sist\n\n2026-12-04\nFörsta publicerade raden";
                Assert.Equal(expected, await Read(launch, "Entries", token));
                Assert.Equal(expected, await Read(launch, "Entries", token));
                await request;
            }
            listener.Stop();
            await using (var launch = ChangelogBridge.Open(profile.FullName, offline: true, endpoint))
            {
                Assert.Equal("Senast hämtade ändringar", await Read(launch, "Source", token));
                string? cached = await Read(launch, "Entries", token);
                Assert.Contains("Raden med lägre ID kom ändå sist", cached);
                Assert.DoesNotContain("Nytt", cached);
            }
            await using (var launch = ChangelogBridge.Open(Path.Combine(profile.FullName, "fresh"), offline: true, endpoint))
                Assert.False(File.Exists(Path.Combine(launch.DirectoryPath, "changelog.csv")));
        }
        finally { profile.Delete(recursive: true); }
    }

    [Fact]
    public async Task CacheAcceptsTheEscapedLocalCopyOfAValidUtf8ResponseNearTheDownloadLimit()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        var token = deadline.Token;
        using var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var endpoint = new Uri($"http://127.0.0.1:{((IPEndPoint)listener.LocalEndpoint).Port}/data/changelog.json");
        var profile = Directory.CreateTempSubdirectory("lunden-changelog-utf8-");
        try
        {
            string swedish = new('ä', 4070);
            var rows = Enumerable.Range(1, 125).Select(id => Row(id, swedish, id)).ToArray();
            Task request = Serve(listener, rows, token);
            await using (var online = ChangelogBridge.Open(profile.FullName, offline: false, endpoint))
            {
                Assert.Equal("Publicerade ändringar", await Read(online, "Source", token));
                await request;
            }
            Assert.True(new FileInfo(Path.Combine(profile.FullName, "News", "changelog.json")).Length > 1024 * 1024);
            listener.Stop();
            await using var offline = ChangelogBridge.Open(profile.FullName, offline: true, endpoint);
            Assert.Equal("Senast hämtade ändringar", await Read(offline, "Source", token));
            Assert.Contains(swedish, await Read(offline, "Entries", token));
        }
        finally { profile.Delete(recursive: true); }
    }
}
