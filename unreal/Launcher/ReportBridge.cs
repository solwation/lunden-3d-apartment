using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// #2712: the authorised manual report (the web's src/adminreports.js) from the Windows game to the Worker's separate
// report receiver (cloudflare/reports.js): POST /report-session with the private game code, then PUT /reports/<uuid> with
// the text, the player's name and an optional game screenshot (`image`, a bounded JPEG). The game exchanges one string-
// table request and one reply per file, like the boards panel; the screenshot travels as its own JPEG file. The code is
// read and deleted at once, and the session token stays in this process: the game only learns "in" or "out".
// The game's own photo attachments (`photo`, `photos`, the web's file picker) are not part of the Windows dialog.
internal sealed class ReportBridge : IAsyncDisposable
{
    static readonly Uri Worker = new("https://lunden-l1007.olw.workers.dev/");
    // The receiver accepts writes from the web's origin only (a browser CSRF guard). The launcher is the same product
    // with the same private-code login, so it names that origin; the session token is the authorisation.
    const string WebOrigin = "https://solwation.github.io";
    const int MaxChars = 4000, NameChars = 32, ImageBytes = 200 * 1024, ImageEdge = 1280; // src/config.js REPORTS
    static readonly Encoding CsvEncoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true);
    readonly CancellationTokenSource stop = new();
    readonly HttpClient http;
    readonly Uri worker;
    readonly Task exchange;
    readonly Dictionary<string, Guid> reportIds = []; // the game's submission id -> the receiver's immutable report id
    string token = "";
    long expires;

    internal string DirectoryPath { get; }
    internal string GameArgument => "-LundenReportBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");

    ReportBridge(string directory, Uri worker, HttpMessageHandler? handler)
    {
        DirectoryPath = directory;
        this.worker = worker;
        http = handler == null ? new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false })
            : new HttpClient(handler, false);
        http.Timeout = TimeSpan.FromSeconds(15);
        http.MaxResponseContentBufferSize = 64 * 1024;
        exchange = Exchange();
    }

    static void CheckFixture(Uri? testWorker)
    {
        if (testWorker != null && (!testWorker.IsAbsoluteUri || testWorker.Scheme != "http" || !testWorker.IsLoopback ||
            testWorker.AbsolutePath != "/" || testWorker.UserInfo.Length != 0 || testWorker.Query.Length != 0 || testWorker.Fragment.Length != 0))
            throw new ArgumentException("The report receiver fixture must be a loopback Worker root.", nameof(testWorker));
    }

    internal static ReportBridge Open(string userData, Uri? testWorker = null, HttpMessageHandler? handler = null)
    {
        CheckFixture(testWorker);
        string directory = Path.Combine(userData, "Reports", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        return new ReportBridge(directory, testWorker ?? Worker, handler);
    }

    /// <summary>Tests only: a bridge on a directory the test chose (the PIE harness shares it with the editor).</summary>
    internal static ReportBridge OpenIn(string directory, Uri testWorker, HttpMessageHandler? handler = null)
    {
        CheckFixture(testWorker);
        Directory.CreateDirectory(directory);
        return new ReportBridge(directory, testWorker, handler);
    }

    static string? RequestId(string file)
    {
        string name = Path.GetFileNameWithoutExtension(file);
        if (!name.StartsWith("report-", StringComparison.Ordinal)) return null;
        string id = name[7..];
        return id.Length is > 0 and <= 40 && id.All(char.IsAsciiLetterOrDigit) ? id : null;
    }

    async Task Exchange()
    {
        var ct = stop.Token;
        while (!ct.IsCancellationRequested)
        {
            try
            {
                foreach (string request in Directory.EnumerateFiles(DirectoryPath, "report-*.csv"))
                {
                    if (RequestId(request) is not { } id) { File.Delete(request); continue; }
                    var rows = ReadRows(await SharedFile.ReadAllBytes(request, ct));
                    File.Delete(request); // (it may hold the private code)
                    string reply = await Handle(rows, id, ct);
                    string result = Path.Combine(DirectoryPath, $"reply-{id}.csv");
                    // #3093: the request is gone by now, so a refused replace must be retried here, not by the next round
                    await SharedFile.WriteAtomic(result, CsvEncoding.GetPreamble().Concat(CsvEncoding.GetBytes(PresencePacket.Write(reply))).ToArray(), ct);
                }
                foreach (string old in Directory.EnumerateFiles(DirectoryPath, "reply-*.csv"))
                    if (File.GetLastWriteTimeUtc(old) < DateTime.UtcNow.AddMinutes(-2)) File.Delete(old);
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                // A request may still be open in Unreal. Retry this exchange.
            }
            await Task.Delay(150, ct);
        }
    }

    static Dictionary<string, string> ReadRows(byte[] csv)
    {
        var rows = new Dictionary<string, string>();
        if (csv.Length > 64 * 1024) return rows;
        foreach (string key in new[] { "Packet", "Code", "Name", "Text" })
            if (PresencePacket.Read(new MemoryStream(csv, false), key) is { } value) rows[key] = value;
        return rows;
    }

    /// <summary>Tests only: a session minted from the local Worker's secret, as the login would give it.</summary>
    internal void UseSession(string session)
    {
        token = session;
        expires = long.Parse(session.Split('.')[1], CultureInfo.InvariantCulture);
    }

    bool Active => token.Length != 0 && DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < expires;

    /// <summary>One request from the game; returns the reply packet.</summary>
    internal async Task<string> Handle(IReadOnlyDictionary<string, string> rows, string requestId, CancellationToken ct)
    {
        string[] packet = (rows.GetValueOrDefault("Packet") ?? "").Split('\t');
        switch (packet[0])
        {
            case "state": return Active ? "in" : "out";
            case "logout": token = ""; expires = 0; return "out";
            case "login": return await Login(rows.GetValueOrDefault("Code") ?? "", ct);
            case "send" when packet.Length == 3 && packet[2] is "0" or "1":
                return await Send(packet[1], rows.GetValueOrDefault("Text") ?? "", rows.GetValueOrDefault("Name") ?? "", packet[2] == "1", ct);
            default: return "fail";
        }
    }

    // src/adminreports.js normalizeCode: trim, no leading slash, lower case, single spaces
    internal static string NormalizeCode(string text) =>
        string.Join(' ', text.Trim().TrimStart('/').Trim().ToLowerInvariant().Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));

    HttpRequestMessage Request(HttpMethod method, string path, object body)
    {
        var request = new HttpRequestMessage(method, new Uri(worker, path))
        {
            Content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json")
        };
        request.Headers.TryAddWithoutValidation("Origin", WebOrigin);
        return request;
    }

    async Task<string> Login(string code, CancellationToken ct)
    {
        token = ""; expires = 0;
        string normalized = NormalizeCode(code);
        if (normalized.Length is 0 or > 256) return "denied";
        try
        {
            using var request = Request(HttpMethod.Post, "report-session", new { code = normalized });
            using var response = await http.SendAsync(request, ct);
            if (response.StatusCode == HttpStatusCode.TooManyRequests) return "rate";
            if (response.StatusCode == HttpStatusCode.ServiceUnavailable) return "off";
            if (!response.IsSuccessStatusCode) return "denied";
            using var json = JsonDocument.Parse(await response.Content.ReadAsByteArrayAsync(ct));
            if (!json.RootElement.TryGetProperty("token", out var t) || t.ValueKind != JsonValueKind.String ||
                !json.RootElement.TryGetProperty("expires", out var e) || !e.TryGetInt64(out long until) ||
                until <= DateTimeOffset.UtcNow.ToUnixTimeMilliseconds())
                return "net";
            token = t.GetString()!;
            expires = until;
            return "in";
        }
        catch (Exception ex) when (!ct.IsCancellationRequested && ex is HttpRequestException or JsonException or TaskCanceledException)
        {
            return "net";
        }
    }

    async Task<string> Send(string submission, string text, string name, bool withImage, CancellationToken ct)
    {
        if (submission.Length is 0 or > 40 || !submission.All(char.IsAsciiLetterOrDigit)) return "fail";
        string imageFile = Path.Combine(DirectoryPath, $"report-image-{submission}.jpg");
        byte[]? image = null;
        if (withImage)
        {
            image = File.Exists(imageFile) && new FileInfo(imageFile).Length <= ImageBytes ? await File.ReadAllBytesAsync(imageFile, ct) : null;
            if (image == null || !ValidJpeg(image)) return "image";
        }
        if (!Active) { token = ""; return "out"; }
        if (string.IsNullOrWhiteSpace(text) || text.Length > MaxChars) return "text";
        string player = string.Concat(name.Where(c => !char.IsControl(c)).Take(NameChars)).Trim();
        if (!reportIds.TryGetValue(submission, out var id)) reportIds[submission] = id = Guid.NewGuid(); // a retry keeps its id
        try
        {
            var body = new Dictionary<string, object> { ["text"] = text, ["playerName"] = player };
            if (image != null) body["image"] = "data:image/jpeg;base64," + Convert.ToBase64String(image);
            using var request = Request(HttpMethod.Put, "reports/" + id.ToString("D"), body);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            using var response = await http.SendAsync(request, ct);
            switch ((int)response.StatusCode)
            {
                case 200 or 201:
                    File.Delete(imageFile);
                    reportIds.Remove(submission);
                    return image == null ? "sent\t0" : "sent\t1";
                case 403: token = ""; expires = 0; return "out";
                case 429: return "rate";
                case 413: return "big";
                default: return "fail";
            }
        }
        catch (Exception ex) when (!ct.IsCancellationRequested && ex is HttpRequestException or TaskCanceledException or IOException)
        {
            return "net";
        }
    }

    /// <summary>The receiver's JPEG rules in short (cloudflare/reportimage.js): SOI, a baseline or progressive 8-bit frame of
    /// one or three components no larger than 1280 on each edge, a scan, and EOI as the last bytes.</summary>
    internal static bool ValidJpeg(byte[] b)
    {
        if (b.Length < 4 || b.Length > ImageBytes || b[0] != 0xFF || b[1] != 0xD8 || b[^2] != 0xFF || b[^1] != 0xD9) return false;
        int at = 2;
        bool frame = false;
        while (at + 4 <= b.Length)
        {
            if (b[at] != 0xFF) return false;
            byte marker = b[at + 1];
            if (marker == 0xDA) return frame;
            int length = b[at + 2] << 8 | b[at + 3];
            if (length < 2 || at + 2 + length > b.Length) return false;
            if (marker is 0xC0 or 0xC2)
            {
                if (length < 8 || b[at + 4] != 8) return false;
                int height = b[at + 5] << 8 | b[at + 6], width = b[at + 7] << 8 | b[at + 8], components = b[at + 9];
                if (width == 0 || height == 0 || width > ImageEdge || height > ImageEdge || components is not (1 or 3)) return false;
                frame = true;
            }
            else if (!(marker is 0xC4 or 0xDB or 0xDD or 0xFE || marker is >= 0xE0 and <= 0xEF)) return false;
            at += 2 + length;
        }
        return false;
    }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await exchange; } catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        finally
        {
            token = "";
            stop.Dispose();
            http.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
    }
}
