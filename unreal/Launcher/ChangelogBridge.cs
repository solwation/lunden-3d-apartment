using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// The official web changelog is public. The launcher only downloads the list and publishes a local
// per-game string table. Cached rows and the seen watermark stay in the normal launcher profile.
internal sealed class ChangelogBridge : IAsyncDisposable
{
    static readonly Uri Published = new("https://solwation.github.io/lunden-3d-apartment/data/changelog.json");
    const int Limit = 100;
    const int ResponseLimit = 1024 * 1024;
    // The local JSON adds a profile watermark and the serializer can escape UTF-8 characters.
    const int CacheLimit = 4 * ResponseLimit;
    static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    static readonly Encoding CsvEncoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true);

    readonly CancellationTokenSource stop = new();
    readonly HttpClient http = new(new HttpClientHandler { AllowAutoRedirect = false })
    {
        MaxResponseContentBufferSize = ResponseLimit,
        Timeout = TimeSpan.FromSeconds(5)
    };
    readonly Task prepare;
    internal string DirectoryPath { get; }
    internal string GameArgument => "-LundenNewsBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");

    internal sealed record Row(int Id, string Date, string Text, long? T, string? Group, int[]? Issues);
    internal sealed record State(int SeenId, long SeenTime, Row[] Rows);
    internal sealed record Display(Row Row, bool IsNew);

    ChangelogBridge(string root, bool offline, Uri endpoint)
    {
        DirectoryPath = Path.Combine(root, Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(DirectoryPath);
        prepare = Prepare(root, offline, endpoint, stop.Token);
    }

    internal static ChangelogBridge Open(string userData, bool offline, Uri? fixture = null)
    {
        if (fixture != null && (!fixture.IsAbsoluteUri || fixture.Scheme != "http" || !fixture.IsLoopback ||
            fixture.AbsolutePath != "/data/changelog.json" || fixture.UserInfo.Length != 0 ||
            fixture.Query.Length != 0 || fixture.Fragment.Length != 0))
            throw new ArgumentException("The changelog fixture must be a loopback /data/changelog.json endpoint.", nameof(fixture));
        return new ChangelogBridge(Path.Combine(userData, "News"), offline, fixture ?? Published);
    }

    // Same editorial projection as summarizeChangelog in src/changelog.js. Compare the full official
    // source in the contract test so grouping and markers cannot silently drift between clients.
    static readonly Dictionary<string, (string Text, bool Always)> Labels = new(StringComparer.Ordinal)
    {
        ["head-hits"] = ("Förbättringar för huvudträffar.", true),
        ["nerf-improvements"] = ("Förbättringar för Nerf-skott.", true),
        ["ducks"] = ("Förbättrade ankor: utseende, läten och beteende", false),
        ["cats"] = ("Förbättrade katter: utseende och beteende", false),
        ["squirrels"] = ("Förbättrade ekorrar: utseende, läten och rörelser", false),
        ["ponies"] = ("Förbättrade ponnyer: utseende, läten och rörelser", false),
        ["birds"] = ("Förbättrade fåglar: utseende och beteende", false),
        ["fish"] = ("Förbättrade fiskar: utseende och rörelser", false),
        ["trees"] = ("Förbättrade träd: löv, bark och rörelser", false),
        ["weather"] = ("Förbättrat väder: ljus, nederbörd och vind", false),
        ["avatars"] = ("Förbättrade figurer: utseende och rörelser", false),
        ["kitchen"] = ("Förbättrat kök: matlagning och inredning", false),
        ["nerf"] = ("Förbättrade Nerf-skott: sikte och träffar", false)
    };

    internal static (State Next, Display[] Rows) Project(Row[] entries, State previous)
    {
        bool stamped = entries.Length > 0 && entries.All(row => row.T.HasValue);
        long seenTime = previous.SeenTime;
        if (stamped && seenTime == 0 && previous.SeenId > 0)
        {
            seenTime = entries.FirstOrDefault(row => row.Id == previous.SeenId)?.T ??
                entries.Where(row => row.Id <= previous.SeenId).Select(row => row.T!.Value).DefaultIfEmpty().Max();
        }
        var ordered = stamped ? entries.OrderByDescending(row => row.T).ThenByDescending(row => row.Id) : entries.AsEnumerable();
        var marked = ordered.Select(row => new Display(row, stamped ? seenTime > 0 && row.T > seenTime
            : previous.SeenId > 0 && row.Id > previous.SeenId)).ToArray();
        var groups = marked.Where(item => item.Row.Group != null && Labels.ContainsKey(item.Row.Group))
            .ToLookup(item => item.Row.Group!);
        var emitted = new HashSet<string>();
        var projected = new List<Display>();
        foreach (var item in marked)
        {
            if (item.Row.Group is not { } name || !Labels.TryGetValue(name, out var label) || (groups[name].Count() == 1 && !label.Always))
            {
                projected.Add(item);
                continue;
            }
            if (!emitted.Add(name)) continue;
            int[] issues = groups[name].SelectMany(member => member.Row.Issues ?? []).Where(id => id > 0).Distinct().Order().ToArray();
            string text = label.Text;
            if (issues.Length > 0) text += " (" + string.Join(", ", issues.Select(id => $"#{id}")) + ")";
            projected.Add(new Display(item.Row with { Text = text, Issues = issues }, groups[name].Any(member => member.IsNew)));
        }
        int highestId = Math.Max(previous.SeenId, entries.Select(row => row.Id).DefaultIfEmpty().Max());
        long highestTime = stamped ? Math.Max(seenTime, entries.Max(row => row.T!.Value)) : seenTime;
        return (new State(highestId, highestTime, entries), projected.Take(Limit).ToArray());
    }

    static bool Valid(Row[]? entries) => entries is { Length: > 0 and <= 20000 } && entries.All(row =>
        row != null && row.Id > 0 && row.Text is { Length: > 0 and <= 4096 } && (row.T is null or > 0) &&
        DateOnly.TryParseExact(row.Date, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out _));

    async Task<Row[]?> Fetch(Uri endpoint, CancellationToken token)
    {
        try
        {
            using var response = await http.GetAsync(endpoint, token);
            response.EnsureSuccessStatusCode();
            byte[] data = await response.Content.ReadAsByteArrayAsync(token);
            var rows = JsonSerializer.Deserialize<Row[]>(data, JsonOptions);
            return Valid(rows) ? rows : null;
        }
        catch (Exception ex) when (!token.IsCancellationRequested && ex is HttpRequestException or JsonException or OperationCanceledException)
        {
            return null;
        }
    }

    static State Load(string path)
    {
        try
        {
            if (File.Exists(path) && new FileInfo(path).Length <= CacheLimit &&
                JsonSerializer.Deserialize<State>(File.ReadAllBytes(path), JsonOptions) is { } state &&
                state.SeenId >= 0 && state.SeenTime >= 0 && Valid(state.Rows)) return state;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException) { }
        return new State(0, 0, []);
    }

    async Task Prepare(string root, bool offline, Uri endpoint, CancellationToken token)
    {
        var entries = offline ? null : await Fetch(endpoint, token);
        string cache = Path.Combine(root, "changelog.json");
        string lease = Path.Combine(root, "state.lock");
        for (int attempt = 0; attempt < 5; attempt++)
        {
            token.ThrowIfCancellationRequested();
            try
            {
                using var owner = new FileStream(lease, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
                var previous = Load(cache);
                if (entries == null && previous.Rows.Length == 0) return; // the installed note supplies its own list
                var (next, rows) = Project(entries ?? previous.Rows, previous);
                string target = Path.Combine(DirectoryPath, "changelog.csv");
                string text = string.Join("\n\n", rows.Select(item =>
                    item.Row.Date + (item.IsNew ? "   Nytt" : "") + "\n" + PlainText(item.Row.Text)));
                string table = "Key,SourceString\n" + PresencePacket.Row("Entries", text)
                    + PresencePacket.Row("Source", entries == null ? "Senast hämtade ändringar" : "Publicerade ändringar");
                // #3046: replaced atomically, retried while the game (or a test) reads the old table
                await SharedFile.WriteAtomic(target, CsvEncoding.GetPreamble().Concat(CsvEncoding.GetBytes(table)).ToArray(), token);
                await SharedFile.WriteAtomic(cache, JsonSerializer.SerializeToUtf8Bytes(next, JsonOptions), token);
                return;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                if (attempt < 4) await Task.Delay(40, token);
            }
        }
    }

    static string PlainText(string value) => string.Concat(value.Select(ch =>
        char.IsControl(ch) || ch is '\u2028' or '\u2029' ? ' ' : ch)).Trim();

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await prepare; } catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        finally
        {
            http.Dispose();
            stop.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
    }
}
