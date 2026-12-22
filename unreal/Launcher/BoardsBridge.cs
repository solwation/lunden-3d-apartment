using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// The pause menu requests the two existing public /boards rankings. Only the local, transient
// string table returns to the game. Since #2877 the game's statistics also send sync-<guid>.csv:
// the player id, name, look code and board counters, posted as src/boards.js does (body(), or
// restore() when there are no counters yet); the Worker's medal levels go back to the game. The game writes a last
// sync as it quits (the web's sendBeacon on pagehide): DisposeAsync, after the game has exited, still posts it.
internal sealed class BoardsBridge : IAsyncDisposable
{
    static readonly Uri Boards = new("https://lunden-l1007.olw.workers.dev/boards");
    static readonly Encoding CsvEncoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true);
    static readonly TimeSpan RefreshGap = TimeSpan.FromSeconds(5);
    readonly CancellationTokenSource stop = new();
    readonly HttpClient http = new(new HttpClientHandler { AllowAutoRedirect = false })
    {
        MaxResponseContentBufferSize = 128 * 1024,
        Timeout = TimeSpan.FromSeconds(5)
    };
    readonly Uri endpoint;
    readonly Task exchange;

    internal string DirectoryPath { get; }
    internal string GameArgument => "-LundenBoardsBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");

    BoardsBridge(string directory, Uri endpoint)
    {
        DirectoryPath = directory;
        this.endpoint = endpoint;
        exchange = Exchange();
    }

    internal static BoardsBridge Open(string userData, Uri? testBoards = null)
    {
        if (testBoards != null && (!testBoards.IsAbsoluteUri || testBoards.Scheme != "http" ||
            !testBoards.IsLoopback || testBoards.AbsolutePath != "/boards" || testBoards.UserInfo.Length != 0 ||
            testBoards.Query.Length != 0 || testBoards.Fragment.Length != 0))
            throw new ArgumentException("The boards fixture must be a loopback /boards Worker.", nameof(testBoards));
        string directory = Path.Combine(userData, "Boards", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        return new BoardsBridge(directory, testBoards ?? Boards);
    }

    static string? RequestId(string file, string prefix = "boards-")
    {
        string name = Path.GetFileNameWithoutExtension(file);
        if (!name.StartsWith(prefix, StringComparison.Ordinal)) return null;
        string id = name[prefix.Length..];
        return Guid.TryParseExact(id, "N", out _) ? id : null;
    }

    async Task Exchange()
    {
        string reply = PresencePacket.Write("unavailable");
        DateTime refreshAfter = DateTime.MinValue;
        var ct = stop.Token;
        while (!ct.IsCancellationRequested)
        {
            try
            {
                await SyncRequests(ct);
                foreach (string request in Directory.EnumerateFiles(DirectoryPath, "boards-*.csv"))
                {
                    if (RequestId(request) is not { } id) continue;
                    if (DateTime.UtcNow >= refreshAfter)
                    {
                        reply = await ReadBoards(ct);
                        refreshAfter = DateTime.UtcNow + RefreshGap;
                    }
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

    async Task SyncRequests(CancellationToken ct)
    {
        foreach (string request in Directory.EnumerateFiles(DirectoryPath, "sync-*.csv"))
        {
            if (RequestId(request, "sync-") is not { } id) continue;
            string? packet;
            using (var stream = File.OpenRead(request)) packet = PresencePacket.Read(stream);
            string answer = packet == null ? "unavailable" : await Sync(packet, ct);
            await SharedFile.WriteAtomic(Path.Combine(DirectoryPath, $"result-{id}.csv"),
                CsvEncoding.GetPreamble().Concat(CsvEncoding.GetBytes(PresencePacket.Write(answer))).ToArray(), ct);
            File.Delete(request);
        }
    }

    async Task<string> ReadBoards(CancellationToken ct)
    {
        try
        {
            using var response = await http.GetAsync(endpoint, ct);
            response.EnsureSuccessStatusCode();
            using var json = JsonDocument.Parse(await response.Content.ReadAsByteArrayAsync(ct));
            if (json.RootElement.ValueKind != JsonValueKind.Object ||
                !json.RootElement.TryGetProperty("lists", out var lists) || lists.ValueKind != JsonValueKind.Object)
                throw new InvalidDataException("Invalid boards response.");
            // #2836: keep Packet at exactly three fields for existing games. Each optional key follows its own ranking.
            var tasks = Lines(lists, "flest-tasks");
            var medals = Lines(lists, "medaljer-total");
            return PresencePacket.Write(string.Join('\t', "ok", tasks.Text, medals.Text)) +
                PresencePacket.Row("TaskLooks", tasks.Looks) + PresencePacket.Row("MedalLooks", medals.Looks);
        }
        catch (Exception ex) when (!ct.IsCancellationRequested &&
            ex is HttpRequestException or JsonException or InvalidDataException or OperationCanceledException)
        {
            return PresencePacket.Write("unavailable");
        }
    }

    // cloudflare/boards.js ID; a counter is a src/boardcatalog.js COUNTERS key (the Worker ignores any other)
    static readonly Regex PlayerId = new("^[A-Za-z0-9-]{6,64}$", RegexOptions.CultureInvariant);
    static readonly Regex CounterKey = new("^[A-Za-z][A-Za-z0-9_]{0,47}$", RegexOptions.CultureInvariant);
    // sv-SE toLocaleDateString month: 'short', as src/medals.js shows a level's day (stats-contract.json months)
    static readonly string[] Months = ["jan.", "feb.", "mars", "apr.", "maj", "juni", "juli", "aug.", "sep.", "okt.", "nov.", "dec."];

    /// <summary>The game's "sync\tid\tname\tlook\tkey=value;…" to /boards; "ok\tmedal:level:day;…" or "unavailable".</summary>
    internal async Task<string> Sync(string packet, CancellationToken ct)
    {
        string[] f = packet.Split('\t');
        if (f.Length != 5 || f[0] != "sync" || !PlayerId.IsMatch(f[1])) return "unavailable";
        var counters = new SortedDictionary<string, long>(StringComparer.Ordinal);
        foreach (string pair in f[4].Split(';', StringSplitOptions.RemoveEmptyEntries).Take(200))
        {
            string[] kv = pair.Split('=');
            if (kv.Length == 2 && CounterKey.IsMatch(kv[0]) &&
                long.TryParse(kv[1], NumberStyles.None, CultureInfo.InvariantCulture, out long v) && v > 0)
                counters[kv[0]] = v;
        }
        string name = string.Concat(f[2].Where(ch => !char.IsControl(ch) && ch is not ('<' or '>' or '&' or '"'))).Trim();
        string look = f[3].Trim();
        object body = counters.Count == 0 ? new { id = f[1], restore = true } // src/boards.js restore(): reads only
            : look.Length is > 0 and <= 200 ? new { id = f[1], name = name.Length > 40 ? name[..40] : name, c = counters, avatar = look }
            : new { id = f[1], name = name.Length > 40 ? name[..40] : name, c = counters };
        try
        {
            using var content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "text/plain");
            using var response = await http.PostAsync(endpoint, content, ct);
            response.EnsureSuccessStatusCode();
            using var json = JsonDocument.Parse(await response.Content.ReadAsByteArrayAsync(ct));
            if (json.RootElement.ValueKind != JsonValueKind.Object) throw new InvalidDataException("Invalid boards answer.");
            var medals = new List<string>();
            if (json.RootElement.TryGetProperty("m", out var m) && m.ValueKind == JsonValueKind.Object)
                foreach (var medal in m.EnumerateObject())
                {
                    if (!CounterKey.IsMatch(medal.Name) || medal.Value.ValueKind != JsonValueKind.Array) continue;
                    int level = Math.Min(medal.Value.GetArrayLength(), 99);
                    if (level < 1) continue;
                    var top = medal.Value[level - 1];
                    string day = top.ValueKind == JsonValueKind.Number && top.TryGetDouble(out double ms) && ms > 0 && ms < 8.64e15
                        ? Day(DateTimeOffset.FromUnixTimeMilliseconds((long)ms).ToLocalTime()) : "";
                    medals.Add($"{medal.Name}:{level.ToString(CultureInfo.InvariantCulture)}:{day}");
                }
            return "ok\t" + string.Join(';', medals);
        }
        catch (Exception ex) when (!ct.IsCancellationRequested &&
            ex is HttpRequestException or JsonException or InvalidDataException or OperationCanceledException)
        {
            return "unavailable";
        }
    }

    internal static string Day(DateTimeOffset at) =>
        $"{at.Day.ToString(CultureInfo.InvariantCulture)} {Months[at.Month - 1]} {at.Year.ToString(CultureInfo.InvariantCulture)}";

    // cloudflare/games.js cleanLook and src/config.js avatarCodeValid, including legacy 7 and 9 digit looks.
    static readonly Regex Look = new(@"\A[0-4][0-9][0-5][0-3][0-7][0-4][01](?:[01][0-3](?:1[0-9]{2}|200)?)?(?:[a-z][0-9]{1,3})*\z",
        RegexOptions.CultureInvariant | RegexOptions.NonBacktracking);

    internal static string Portrait(string? code) =>
        code is { Length: <= 72 } && Look.IsMatch(code) && code.Length - code.TakeWhile(char.IsAsciiDigit).Count() <= 60 ? code : "-";

    static (string Text, string Looks) Lines(JsonElement lists, string key)
    {
        if (!lists.TryGetProperty(key, out var rows) || rows.ValueKind != JsonValueKind.Array || rows.GetArrayLength() > 10)
            throw new InvalidDataException("Invalid board list.");
        var lines = new List<string>();
        var looks = new List<string>();
        foreach (var row in rows.EnumerateArray())
        {
            if (row.ValueKind != JsonValueKind.Object || !row.TryGetProperty("name", out var name) ||
                name.ValueKind != JsonValueKind.String || !row.TryGetProperty("value", out var value) ||
                value.ValueKind != JsonValueKind.Number || !value.TryGetInt64(out long count) || count < 1)
                throw new InvalidDataException("Invalid board row.");
            string label = string.Concat(name.GetString()!.Take(20)
                .Select(ch => char.IsControl(ch) || ch is '\u2028' or '\u2029' ? ' ' : ch)).Trim();
            if (label.Length == 0) label = "Anonym";
            looks.Add(Portrait(row.TryGetProperty("avatar", out var av) && av.ValueKind == JsonValueKind.String ? av.GetString() : null));
            lines.Add($"{lines.Count + 1}. {label}  ·  {count.ToString(CultureInfo.InvariantCulture)}");
        }
        return lines.Count == 0 ? ("Inga resultat ännu.", "-") : (string.Join('\n', lines), string.Join('\n', looks));
    }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await exchange; } catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        try
        {
            // #2877: the sync the game wrote as it quit (one post at most, within the client's 5 s timeout)
            using var last = new CancellationTokenSource(TimeSpan.FromSeconds(6));
            await SyncRequests(last.Token);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or OperationCanceledException) { }
        finally
        {
            stop.Dispose();
            http.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
    }
}
