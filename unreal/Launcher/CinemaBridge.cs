using System.Net;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2677: the BIO's film choice for the stock runtime, which has no Blueprint HTTP or JSON. The game writes a request
// table (`cinema-<id>.csv`, Packet = "posters", "search\t<text>" or "film\t<video id>"); the launcher asks the web's own
// Worker (GET /cinema/posters, GET /youtube-search, as src/main.js does), checks a chosen film with YouTube's public
// oEmbed (the web learns it from the embedded player's error instead) and stores the films' thumbnails from the fixed
// host i.ytimg.com beside the table. Titles and channels are untrusted text: cleaned as src/cinemaposters.js does and only
// ever drawn as text. Nothing about the player is sent; shared playback is #2678's.
internal sealed partial class CinemaBridge : IAsyncDisposable
{
    static readonly Uri Worker = new("https://lunden-l1007.olw.workers.dev/");
    static readonly Uri YouTube = new("https://www.youtube.com/");
    static readonly Uri Thumbnails = new("https://i.ytimg.com/");
    static readonly Encoding CsvEncoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true);
    internal const int Posters = 6;         // PLAYROOM.cinemaPosters.spots
    internal const int Results = 8;         // cloudflare/youtubesearch.js maxResults
    const int ThumbnailLimit = 512 * 1024;
    internal const string Unreachable = "Filmsökningen kunde inte nås. Försök igen.";
    internal const string Pick = "Välj vad alla ska se på bioduken.";
    internal const string NoneFound = "Inga filmer hittades.";
    internal const string Length = "Skriv minst två och högst 80 tecken.";
    internal const string NotYouTube = "Det där är ingen giltig YouTube-film.";
    internal const string Missing = "Filmen saknas eller är privat. Välj en annan film.";
    internal const string NotAllowed = "Ägaren tillåter inte att filmen visas här. Välj en annan film.";
    internal const string NoYouTube = "YouTube kunde inte nås. Försök igen.";

    readonly CancellationTokenSource stop = new();
    readonly HttpClient http = new(new HttpClientHandler { AllowAutoRedirect = false })
    {
        MaxResponseContentBufferSize = ThumbnailLimit,
        Timeout = TimeSpan.FromSeconds(8)   // PLAYROOM.cinemaPosters.timeoutMs; cinemaplayer.js search timeout
    };
    readonly Uri worker, youtube, thumbnails;
    readonly Task exchange;

    internal string DirectoryPath { get; }
    internal string GameArgument => "-LundenCinemaBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");

    CinemaBridge(string directory, Uri worker, Uri youtube, Uri thumbnails)
    {
        DirectoryPath = directory;
        (this.worker, this.youtube, this.thumbnails) = (worker, youtube, thumbnails);
        exchange = Exchange();
    }

    /// <summary>The three hosts can be loopback fixtures in tests (plain http on 127.0.0.1, a bare root path).</summary>
    internal static CinemaBridge Open(string userData, Uri? testWorker = null, Uri? testYouTube = null, Uri? testThumbnails = null)
    {
        foreach (var fixture in new[] { testWorker, testYouTube, testThumbnails })
            if (fixture != null && (!fixture.IsAbsoluteUri || fixture.Scheme != "http" || !fixture.IsLoopback ||
                fixture.AbsolutePath != "/" || fixture.UserInfo.Length != 0 || fixture.Query.Length != 0 || fixture.Fragment.Length != 0))
                throw new ArgumentException("A cinema fixture must be a loopback http root.", nameof(testWorker));
        string directory = Path.Combine(userData, "Cinema", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        return new CinemaBridge(directory, testWorker ?? Worker, testYouTube ?? YouTube, testThumbnails ?? Thumbnails);
    }

    [GeneratedRegex("^[A-Za-z0-9_-]{11}$")]
    private static partial Regex VideoPattern();
    [GeneratedRegex(@"[\u0000-\u001f\u007f]|\p{Cs}|[‍️]|[☀-➿]|[⬀-⯿]")]
    private static partial Regex Unprintable();
    [GeneratedRegex(@"\s+")]
    private static partial Regex Spaces();

    static string? RequestId(string file)
    {
        string name = Path.GetFileNameWithoutExtension(file);
        if (!name.StartsWith("cinema-", StringComparison.Ordinal)) return null;
        string id = name[7..];
        return Guid.TryParseExact(id, "N", out _) ? id : null;
    }

    /// <summary>src/cinemaposters.js `clean`: no control characters or emoji (surrogate pairs), single spaces, at most `max`.
    /// The Worker's search titles still carry YouTube's HTML entities ("&amp;quot;"); they are decoded first.</summary>
    internal static string Clean(string? text, int max)
    {
        if (text == null) return "";
        string plain = Spaces().Replace(Unprintable().Replace(WebUtility.HtmlDecode(text), " "), " ").Trim();
        return plain.Length > max ? plain[..max].TrimEnd() : plain;
    }

    /// <summary>src/cinemaplayer.js youtubeId: an 11-character id or an https YouTube watch/short/embed/live link.</summary>
    internal static string? VideoId(string value)
    {
        string text = value.Trim();
        if (VideoPattern().IsMatch(text)) return text;
        if (!Uri.TryCreate(text, UriKind.Absolute, out var url) || url.Scheme != "https" || url.UserInfo.Length != 0 || !url.IsDefaultPort)
            return null;
        string host = url.Host.ToLowerInvariant(), path = url.AbsolutePath, id = "";
        if (host == "youtu.be") id = path.TrimStart('/');
        else if (host is "youtube.com" or "www.youtube.com" or "m.youtube.com" or "www.youtube-nocookie.com")
        {
            if (path == "/watch")
                foreach (string pair in url.Query.TrimStart('?').Split('&'))
                    if (pair.StartsWith("v=", StringComparison.Ordinal)) { id = Uri.UnescapeDataString(pair[2..]); break; }
            var m = Regex.Match(path, "^/(?:embed|shorts|live)/([^/]+)$");
            if (m.Success) id = m.Groups[1].Value;
        }
        return VideoPattern().IsMatch(id) ? id : null;
    }

    internal sealed record Film(string Id, string Title, string Channel, string Thumbnail);

    async Task Exchange()
    {
        var ct = stop.Token;
        while (!ct.IsCancellationRequested)
        {
            try
            {
                foreach (string request in Directory.EnumerateFiles(DirectoryPath, "cinema-*.csv"))
                {
                    if (RequestId(request) is not { } id) continue;
                    string? packet;
                    using (var stream = new MemoryStream(await SharedFile.ReadAllBytes(request, ct))) packet = PresencePacket.Read(stream);
                    string reply = await Answer(packet ?? "", ct);
                    string result = Path.Combine(DirectoryPath, $"result-{id}.csv");
                    await SharedFile.WriteAtomic(result, CsvEncoding.GetPreamble().Concat(CsvEncoding.GetBytes(reply)).ToArray(), ct); // #3093
                    File.Delete(request);
                    foreach (string old in Directory.EnumerateFiles(DirectoryPath, "result-*.csv"))
                        if (File.GetLastWriteTimeUtc(old) < DateTime.UtcNow.AddMinutes(-1)) File.Delete(old);
                }
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                // A request or result may still be open in Unreal. Retry this exchange.
            }
            await Task.Delay(150, ct);
        }
    }

    /// <summary>The result table: Kind, Packet ("ok" / "no"), Message (the web's Swedish status text), Count and the rows
    /// I0… = "id\ttitle\tchannel\tthumbnail file\tposter lines" (an empty file when the picture could not be fetched).</summary>
    internal async Task<string> Answer(string packet, CancellationToken ct)
    {
        string[] parts = packet.Split('\t', 2);
        string verb = parts[0], argument = parts.Length > 1 ? parts[1] : "";
        if (verb == "posters") return await PosterList(ct);
        if (verb == "film") return await Choose(argument, ct);
        if (verb != "search") return Table("none", "no", "", []);
        if (VideoId(argument) != null) return await Choose(argument, ct);
        string q = argument.Trim();
        if (q.Length < 2 || q.Length > 80) return Table("search", "no", Length, []);
        if (Regex.IsMatch(q, @"youtube|youtu\.be", RegexOptions.IgnoreCase)) return Table("search", "no", NotYouTube, []);
        try
        {
            var items = await Items(new Uri(worker, "youtube-search?q=" + Uri.EscapeDataString(q)), Results, ct);
            var films = await Task.WhenAll(items.Select(i => WithThumbnail(i, "mqdefault", ct)));
            return Table("search", "ok", films.Length > 0 ? Pick : NoneFound, films);
        }
        catch (Exception ex) when (Expected(ex, ct)) { return Table("search", "no", Unreachable, []); }
    }

    async Task<string> PosterList(CancellationToken ct)
    {
        try
        {
            var items = await Items(new Uri(worker, "cinema/posters"), Posters, ct);
            if (items.Count == 0) throw new InvalidDataException("No posters.");
            return Table("posters", "ok", "", await Task.WhenAll(items.Select(i => WithThumbnail(i, "hqdefault", ct))));
        }
        catch (Exception ex) when (Expected(ex, ct)) { return Table("posters", "no", "", []); }
    }

    /// <summary>A chosen film: oEmbed answers 200 for a public embeddable video, 401/403 when its owner forbids embedding
    /// and 400/404 for a missing or private one (the web's YouTube errors 101/150 and 100, src/cinemaplayer.js youtubeError).</summary>
    async Task<string> Choose(string value, CancellationToken ct)
    {
        if (VideoId(value) is not { } id) return Table("film", "no", "Klistra in en giltig YouTube-länk eller ett video-id.", []);
        try
        {
            var watch = "https://www.youtube.com/watch?v=" + id;
            using var response = await http.GetAsync(new Uri(youtube, "oembed?format=json&url=" + Uri.EscapeDataString(watch)), ct);
            if (response.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden) return Table("film", "no", NotAllowed, []);
            if (response.StatusCode is HttpStatusCode.NotFound or HttpStatusCode.BadRequest) return Table("film", "no", Missing, []);
            response.EnsureSuccessStatusCode();
            using var json = JsonDocument.Parse(await response.Content.ReadAsByteArrayAsync(ct));
            string title = Clean(Text(json.RootElement, "title"), 120), channel = Clean(Text(json.RootElement, "author_name"), 80);
            var film = await WithThumbnail(new Film(id, title.Length > 0 ? title : id, channel, ""), "hqdefault", ct);
            return Table("film", "ok", "", [film]);
        }
        catch (Exception ex) when (Expected(ex, ct)) { return Table("film", "no", NoYouTube, []); }
    }

    static string? Text(JsonElement e, string key) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    /// <summary>`{ items: [{ id, title, channel }] }` → valid films only (id pattern, non-empty clean title), no repeats
    /// (src/cinemaposters.js posterItems, src/cinemaplayer.js search).</summary>
    async Task<List<Film>> Items(Uri url, int max, CancellationToken ct)
    {
        using var response = await http.GetAsync(url, ct);
        response.EnsureSuccessStatusCode();
        using var json = JsonDocument.Parse(await response.Content.ReadAsByteArrayAsync(ct));
        if (json.RootElement.ValueKind != JsonValueKind.Object || !json.RootElement.TryGetProperty("items", out var items) ||
            items.ValueKind != JsonValueKind.Array) throw new InvalidDataException("Invalid cinema response.");
        var films = new List<Film>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var item in items.EnumerateArray())
        {
            string? id = Text(item, "id");
            string title = Clean(Text(item, "title"), 120);
            if (id == null || !VideoPattern().IsMatch(id) || !seen.Add(id) || title.Length == 0) continue;
            films.Add(new Film(id, title, Clean(Text(item, "channel"), 80), ""));
            if (films.Count == max) break;
        }
        return films;
    }

    /// <summary>The film with its stored thumbnail (`thumb-<id>-<size>.jpg`), or none when i.ytimg.com has no picture.</summary>
    async Task<Film> WithThumbnail(Film film, string size, CancellationToken ct)
    {
        string file = Path.Combine(DirectoryPath, $"thumb-{film.Id}-{size}.jpg");
        if (File.Exists(file)) return film with { Thumbnail = file };
        try
        {
            using var response = await http.GetAsync(new Uri(thumbnails, $"vi/{film.Id}/{size}.jpg"), ct);
            response.EnsureSuccessStatusCode();
            byte[] data = await response.Content.ReadAsByteArrayAsync(ct);
            if (data.Length < 4 || data[0] != 0xFF || data[1] != 0xD8) throw new InvalidDataException("Not a JPEG.");
            await SharedFile.WriteAtomic(file, data, ct);
            return film with { Thumbnail = file };
        }
        catch (Exception ex) when (Expected(ex, ct)) { return film; }
    }

    static bool Expected(Exception ex, CancellationToken ct) => !ct.IsCancellationRequested &&
        ex is HttpRequestException or JsonException or InvalidDataException or OperationCanceledException or IOException;

    // #3005: Chromium canvas advances at bold 24px sans-serif, in 1/2048 em.
    // These are the poster's Latin characters, measured individually with
    // round(ctx.measureText(c).width * 2048 / 24). TextRender uses its own
    // sign font, so this approximates the browser without needing a UI or a
    // font installation in the launcher. Reserve one em for unknown glyphs.
    static int TitleWidth(string text)
    {
        int width = 0;
        foreach (Rune c in text.EnumerateRunes())
            width += c.Value switch
            {
                > char.MaxValue => 2048,
                '\u00ad' => 0,
                '\'' => 487,
                _ when " ,./I\\ijl\u00a0ÌÍÎÏìíîï’".Contains((char)c.Value) => 569,
                _ when "|¦".Contains((char)c.Value) => 573,
                _ when "!()-:;[]`ft¡¨²³´·¸¹".Contains((char)c.Value) => 682,
                'º' => 748,
                'ª' => 758,
                _ when "*r{}".Contains((char)c.Value) => 797,
                '°' => 819,
                '"' => 971,
                _ when "z“”".Contains((char)c.Value) => 1024,
                _ when "±÷".Contains((char)c.Value) => 1124,
                '¯' => 1131,
                _ when "#$0123456789J_aceksvxy¢£¤¥§«¶»àáâãäåçèéêëýÿ–".Contains((char)c.Value) => 1139,
                'µ' => 1180,
                _ when "+<=>^~¬×".Contains((char)c.Value) => 1196,
                _ when "?FLTZbdghnopqu¿ßðñòóôõöøùúûüþ".Contains((char)c.Value) => 1251,
                _ when "EPSVXYÈÉÊËÝÞ".Contains((char)c.Value) => 1366,
                _ when "&ABCDHKNRUÀÁÂÃÄÅÇÐÑÙÚÛÜ".Contains((char)c.Value) => 1479,
                _ when "©®".Contains((char)c.Value) => 1509,
                _ when "GOQwÒÓÔÕÖØ".Contains((char)c.Value) => 1593,
                'M' => 1706,
                _ when "¼½¾".Contains((char)c.Value) => 1708,
                _ when "%mæ".Contains((char)c.Value) => 1821,
                'W' => 1933,
                '@' => 1997,
                _ when Rune.GetUnicodeCategory(c) == System.Globalization.UnicodeCategory.NonSpacingMark => 0,
                _ => 2048
            };
        return width;
    }

    /// <summary>src/cinemaposters.js wrap: bold 6.2% of a 256 × 384 cell, 88% wide, up to three lines.</summary>
    internal static string Wrap(string title)
    {
        const double width = 256 * .88 * 2048 / 24;
        const int max = 3;
        var lines = new List<string>();
        string line = "";
        foreach (string word in title.Split(' ', StringSplitOptions.RemoveEmptyEntries))
        {
            string next = line.Length == 0 ? word : line + " " + word;
            if (line.Length == 0 || TitleWidth(next) <= width) line = next;
            else { lines.Add(line); line = word; }
        }
        if (line.Length > 0) lines.Add(line);
        var shown = lines.Take(max).ToList();
        if (shown.Count > 0 && (lines.Count > max || TitleWidth(shown[^1]) > width))
        {
            string last = shown[^1];
            int[] starts = System.Globalization.StringInfo.ParseCombiningCharacters(last);
            for (int i = starts.Length - 1; i > 0 && TitleWidth(last + "…") > width; i--)
                last = last[..starts[i]];
            shown[^1] = last.TrimEnd() + "…";
        }
        return string.Join('\n', shown);
    }

    internal static string Table(string kind, string packet, string message, IReadOnlyList<Film> films)
    {
        var text = new StringBuilder(PresencePacket.Write(packet));
        text.Append(PresencePacket.Row("Kind", kind)).Append(PresencePacket.Row("Message", message))
            .Append(PresencePacket.Row("Count", films.Count.ToString(System.Globalization.CultureInfo.InvariantCulture)));
        for (int i = 0; i < films.Count; i++)
            text.Append(PresencePacket.Row("I" + i, string.Join('\t', films[i].Id, films[i].Title.Replace('\t', ' '),
                films[i].Channel.Replace('\t', ' '), films[i].Thumbnail.Replace('\\', '/'), Wrap(films[i].Title))));
        return text.ToString();
    }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await exchange; } catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        finally
        {
            stop.Dispose();
            http.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
    }
}
