using System.Net;
using System.Text;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2677: the BIO's film choice through the launcher: the Worker's posters and search, the film check and thumbnails,
// against one loopback fixture standing in for the Worker, YouTube's oEmbed and i.ytimg.com.
public sealed class CinemaBridgeTests
{
    static readonly byte[] Jpeg = [0xFF, 0xD8, 0xFF, 0xE0, 0, 16, (byte)'J', (byte)'F', (byte)'I', (byte)'F', 0, 0xFF, 0xD9];

    sealed class Fixture : IDisposable
    {
        readonly HttpListener listener;
        readonly Task loop;
        internal readonly List<string> Requests = [];
        internal string Posters = """{"day":"2026-12-11","items":[{"id":"oDp-kqXCl5U","title":"Hexe 🎬: Den magiska världen","channel":"Disney Sverige"},{"id":"bad","title":"x"},{"id":"oDp-kqXCl5U","title":"again"},{"id":"IAVdGTQxxR4","title":"Club Kid","channel":"Nordisk Film Sverige"},{"id":"KdH0AjM3Ln8","title":"","channel":"no title"},{"id":"NoPicture01","title":"Utan bild","channel":"Kanal"}],"stale":false}""";
        internal int PostersStatus = 200, SearchStatus = 200;
        internal Uri Root { get; }

        internal Fixture()
        {
            listener = LoopbackHttp.Start(out int port);
            Root = new Uri($"http://127.0.0.1:{port}/");
            loop = Serve();
        }

        async Task Serve()
        {
            while (listener.IsListening)
            {
                HttpListenerContext context;
                try { context = await listener.GetContextAsync(); } catch (Exception) { return; }
                var url = context.Request.Url!;
                lock (Requests) Requests.Add(url.PathAndQuery);
                var (status, body, type) = Route(url);
                context.Response.StatusCode = status;
                context.Response.ContentType = type;
                await context.Response.OutputStream.WriteAsync(body);
                context.Response.Close();
            }
        }

        (int, byte[], string) Route(Uri url)
        {
            string path = url.AbsolutePath;
            byte[] text(string s) => Encoding.UTF8.GetBytes(s);
            if (path == "/cinema/posters") return (PostersStatus, text(Posters), "application/json");
            if (path == "/youtube-search")
            {
                string q = Uri.UnescapeDataString(url.Query.Replace("?q=", ""));
                if (q == "ingenting") return (SearchStatus, text("""{"items":[]}"""), "application/json");
                var items = Enumerable.Range(0, 10).Select(i => $$"""{"id":"Search{{i:D2}}abc","title":"Animated Short Film: &quot;Spring&quot; {{i}}","channel":"Kanal &amp; Co"}""");
                return (SearchStatus, text("{\"items\":[" + string.Join(',', items) + "]}"), "application/json");
            }
            if (path == "/oembed")
            {
                string watch = Uri.UnescapeDataString(url.Query);
                if (watch.Contains("v=NoEmbed000")) return (401, text("Unauthorized"), "text/plain");
                if (watch.Contains("v=Gone0000000")) return (404, text("Not Found"), "text/plain");
                return (200, text("""{"title":"Club Kid – officiell trailer","author_name":"Nordisk Film Sverige"}"""), "application/json");
            }
            if (path.StartsWith("/vi/", StringComparison.Ordinal) && !path.Contains("NoPicture01") && !path.Contains("Gone0000000"))
                return (200, Jpeg, "image/jpeg");
            return (404, text("missing"), "text/plain");
        }

        public void Dispose()
        {
            listener.Close();
            try { loop.Wait(TimeSpan.FromSeconds(2)); } catch (AggregateException) { }
        }
    }

    static async Task<Dictionary<string, string>> GameRequest(CinemaBridge bridge, string packet, CancellationToken ct)
    {
        string id = Guid.NewGuid().ToString("N");
        string result = Path.Combine(bridge.DirectoryPath, $"result-{id}.csv");
        await File.WriteAllTextAsync(Path.Combine(bridge.DirectoryPath, $"cinema-{id}.csv"), PresencePacket.Write(packet), ct);
        while (!File.Exists(result)) await Task.Delay(25, ct);
        var table = new Dictionary<string, string>();
        foreach (string key in new[] { "Packet", "Kind", "Message", "Count" }.Concat(Enumerable.Range(0, 8).Select(i => "I" + i)))
        {
            using var stream = TestFiles.Open(result, ct);
            if (PresencePacket.Read(stream, key) is { } value) table[key] = value;
        }
        return table;
    }

    [Fact]
    public async Task ReadsPostersSearchesAndChecksFilmsThroughTheGamesFiles()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        using var web = new Fixture();
        var profile = Directory.CreateTempSubdirectory("lunden-cinema-");
        try
        {
            string directory;
            await using (var bridge = CinemaBridge.Open(profile.FullName, web.Root, web.Root, web.Root))
            {
                directory = bridge.DirectoryPath;
                Assert.StartsWith("-LundenCinemaBridge=", bridge.GameArgument);

                var posters = await GameRequest(bridge, "posters", ct);
                Assert.Equal(("ok", "posters", "3"), (posters["Packet"], posters["Kind"], posters["Count"]));
                string[] first = posters["I0"].Split('\t');
                Assert.Equal(["oDp-kqXCl5U", "Hexe : Den magiska världen", "Disney Sverige"], first[..3]);
                Assert.True(File.Exists(first[3]) && File.ReadAllBytes(first[3]).SequenceEqual(Jpeg));
                Assert.EndsWith("hqdefault.jpg", first[3]);
                Assert.Equal("IAVdGTQxxR4\tClub Kid\tNordisk Film Sverige", string.Join('\t', posters["I1"].Split('\t')[..3]));
                Assert.Equal("NoPicture01\tUtan bild\tKanal\t\tUtan bild", posters["I2"]); // a film without a picture keeps its poster

                var search = await GameRequest(bridge, "search\tanimerad kortfilm", ct);
                Assert.Equal(("ok", "search", CinemaBridge.Pick, "8"), (search["Packet"], search["Kind"], search["Message"], search["Count"]));
                string[] hit = search["I7"].Split('\t');
                Assert.Equal(["Search07abc", "Animated Short Film: \"Spring\" 7", "Kanal & Co"], hit[..3]);
                Assert.EndsWith("mqdefault.jpg", hit[3]);
                Assert.Equal((CinemaBridge.NoneFound, "0"), ((await GameRequest(bridge, "search\tingenting", ct))["Message"], "0"));
                Assert.Equal(CinemaBridge.Length, (await GameRequest(bridge, "search\tx", ct))["Message"]);
                Assert.Equal(CinemaBridge.NotYouTube, (await GameRequest(bridge, "search\tyoutube.com/kanal", ct))["Message"]);

                var film = await GameRequest(bridge, "search\thttps://youtu.be/IAVdGTQxxR4", ct); // a link chooses directly
                Assert.Equal(("ok", "film"), (film["Packet"], film["Kind"]));
                Assert.Equal(["IAVdGTQxxR4", "Club Kid – officiell trailer", "Nordisk Film Sverige"], film["I0"].Split('\t')[..3]);
                var refused = await GameRequest(bridge, "film\tNoEmbed000x", ct);
                Assert.Equal(("no", "film", CinemaBridge.NotAllowed, "0"), (refused["Packet"], refused["Kind"], refused["Message"], refused["Count"]));
                web.Requests.Clear();
                Assert.Equal(CinemaBridge.Missing, (await GameRequest(bridge, "film\tGone0000000", ct))["Message"]);

                web.PostersStatus = 502;
                web.SearchStatus = 503;
                Assert.Equal(("no", "0"), ((await GameRequest(bridge, "posters", ct))["Packet"], "0"));
                Assert.Equal(CinemaBridge.Unreachable, (await GameRequest(bridge, "search\tnatur djur", ct))["Message"]);
                Assert.DoesNotContain(web.Requests, r => r.Contains("player", StringComparison.OrdinalIgnoreCase));
            }
            Assert.False(Directory.Exists(directory));

            // nothing answers: the film check and the search say so, and the game's request is still answered
            await using var offline = CinemaBridge.Open(profile.FullName, new Uri("http://127.0.0.1:9/"), new Uri("http://127.0.0.1:9/"), new Uri("http://127.0.0.1:9/"));
            Assert.Equal(CinemaBridge.NoYouTube, (await GameRequest(offline, "film\tIAVdGTQxxR4", ct))["Message"]);
            Assert.Equal(CinemaBridge.Unreachable, (await GameRequest(offline, "search\tfilm", ct))["Message"]);
        }
        finally { profile.Delete(recursive: true); }
    }

    [Theory]
    [InlineData("IAVdGTQxxR4", "IAVdGTQxxR4")]
    [InlineData("https://www.youtube.com/watch?v=IAVdGTQxxR4&t=3", "IAVdGTQxxR4")]
    [InlineData("https://youtu.be/IAVdGTQxxR4", "IAVdGTQxxR4")]
    [InlineData("https://www.youtube-nocookie.com/embed/IAVdGTQxxR4", "IAVdGTQxxR4")]
    [InlineData("http://youtu.be/IAVdGTQxxR4", null)]
    [InlineData("https://evil.example/watch?v=IAVdGTQxxR4", null)]
    [InlineData("animerad kortfilm", null)]
    public void ParsesTheWebsVideoIds(string value, string? id) => Assert.Equal(id, CinemaBridge.VideoId(value));

    [Theory]
    // #3005: src/cinemaposters.js wrap, Chromium canvas at 24 px bold, 88% of a 256 px cell.
    [InlineData("Hexe: Den magiska världen", "Hexe: Den magiska\nvärlden")]
    [InlineData("Club Kid", "Club Kid")]
    [InlineData("Bluey: Filmen", "Bluey: Filmen")]
    [InlineData("TONY", "TONY")]
    [InlineData("Smurfar", "Smurfar")]
    [InlineData("Minions & Monsters", "Minions &\nMonsters")]
    [InlineData("Ett mycket långt filmnamn som aldrig tar slut i bion", "Ett mycket långt\nfilmnamn som\naldrig tar slut i bion")]
    [InlineData("III III III III III III", "III III III III III III")]
    [InlineData("WWWW WWWW WWWW", "WWWW WWWW\nWWWW")]
    [InlineData("Vår äventyrsvärld är öppen", "Vår äventyrsvärld\när öppen")]
    [InlineData("Mamma Mu och Kråkan", "Mamma Mu och\nKråkan")]
    [InlineData("En väldigt lång trailer med smala ii och breda WW", "En väldigt lång\ntrailer med smala ii\noch breda WW")]
    [InlineData("iiiiiiiiiiiiiiiiii iiii", "iiiiiiiiiiiiiiiiii iiii")]
    [InlineData("ÅÄÖ åäö", "ÅÄÖ åäö")]
    [InlineData("WWWWWWWWWWWWWWWWWWWW", "WWWWWWWW…")]
    [InlineData("WWWWWWWW WWWWWWWW WWWWWWWW WWWWWWWW", "WWWWWWWW\nWWWWWWWW\nWWWWWWWW…")]
    public void WrapsPosterTitles(string title, string lines) => Assert.Equal(lines, CinemaBridge.Wrap(title));

    [Fact]
    public void RefusesNonLoopbackFixtures() =>
        Assert.Throws<ArgumentException>(() => CinemaBridge.Open(Path.GetTempPath(), new Uri("https://example.com/")));

    /// <summary>Opt-in for tools/unreal-engine/tests/test_cinema.py (LUNDEN_TEST_CINEMA_SERVE=&lt;file&gt;): the real bridge on
    /// the live hosts for one PIE run. Writes its directory into the file and serves until &lt;file&gt;.done exists (at most 20 min).</summary>
    [Fact]
    public async Task ServesAPieRunWhenAsked()
    {
        string? file = Environment.GetEnvironmentVariable("LUNDEN_TEST_CINEMA_SERVE");
        if (file == null) return;
        var profile = Directory.CreateTempSubdirectory("lunden-cinema-pie-");
        try
        {
            await using var bridge = CinemaBridge.Open(profile.FullName);
            File.Delete(file + ".done");
            await File.WriteAllTextAsync(file, bridge.DirectoryPath);
            var end = DateTime.UtcNow.AddMinutes(45);
            while (!File.Exists(file + ".done") && DateTime.UtcNow < end) await Task.Delay(250);
        }
        finally { profile.Delete(recursive: true); }
    }

    /// <summary>Opt-in (LUNDEN_TEST_CINEMA_LIVE=1): the real Worker, oEmbed and i.ytimg.com.</summary>
    [Fact]
    public async Task LiveWorkerAnswersWhenAskedTo()
    {
        if (Environment.GetEnvironmentVariable("LUNDEN_TEST_CINEMA_LIVE") != "1") return;
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        var profile = Directory.CreateTempSubdirectory("lunden-cinema-live-");
        try
        {
            await using var bridge = CinemaBridge.Open(profile.FullName);
            var posters = await GameRequest(bridge, "posters", deadline.Token);
            Assert.Equal("ok", posters["Packet"]);
            string[] first = posters["I0"].Split('\t');
            Assert.True(File.Exists(first[3]));
            var search = await GameRequest(bridge, "search\tanimerad kortfilm", deadline.Token);
            Assert.Equal(("ok", CinemaBridge.Pick), (search["Packet"], search["Message"]));
            Assert.Equal("ok", (await GameRequest(bridge, "film\t" + first[0], deadline.Token))["Packet"]);
            Assert.Equal(CinemaBridge.Missing, (await GameRequest(bridge, "film\tAAAAAAAAAAA", deadline.Token))["Message"]);
        }
        finally { profile.Delete(recursive: true); }
    }
}
