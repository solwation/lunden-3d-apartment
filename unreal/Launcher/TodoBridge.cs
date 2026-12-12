using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2717: the fridge's issue post-its. The web reads its published data/todo.json (tools/todo.py writes it from the
// open issues when the site is published) and shows the same selection on the fridge door (src/todo.js loadTodo and
// buildTodoNotes). The launcher downloads that list, keeps the last good copy in the profile for offline starts and
// publishes the projected notes as a local string table that the game reads (-LundenTodoBridge). Without a download and
// without a copy the game shows no notes, like the web with an empty list. While the game runs the list is fetched again
// every RefreshEvery, so a publication during a visit reaches the door. Each table is written to a temporary file and
// moved over the previous one (retried while the game reads it: #3046's race on Windows).
internal sealed class TodoBridge : IAsyncDisposable
{
    static readonly Uri Published = new("https://solwation.github.io/lunden-3d-apartment/data/todo.json");
    internal const string Issues = "https://github.com/solwation/lunden-3d-apartment/issues";
    internal const string TableName = "todo.csv";
    const int ResponseLimit = 1024 * 1024;
    // src/config.js TODO_NOTES (checked against tools/unreal-engine/todo-contract.json by the tests)
    internal const int Cols = 3, Rows = 4, MaxChars = 40;
    internal const double Gap = 0.012, Tilt = 6, Size = 0.076, Margin = 0.008;
    static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    static readonly Encoding CsvEncoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true);

    readonly CancellationTokenSource stop = new();
    readonly HttpClient http = new(new HttpClientHandler { AllowAutoRedirect = false })
    {
        MaxResponseContentBufferSize = ResponseLimit,
        Timeout = TimeSpan.FromSeconds(5)
    };
    readonly Task run;
    readonly string root;
    internal string DirectoryPath { get; }
    internal string GameArgument => "-LundenTodoBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");
    /// <summary>Completes after the first table (or the decision that there is none) is written.</summary>
    internal Task Ready { get; }
    readonly TaskCompletionSource ready = new(TaskCreationOptions.RunContinuationsAsynchronously);

    internal sealed record Item(int N, string? Text, string? Title, string? Kind, bool? InProgress, string? Prio);
    internal sealed record Note(int N, string Text, string? Kind, bool InProgress, int Color, int Row, int Col,
        double Dx, double Dy, double Tilt, string Url);

    TodoBridge(string root, bool offline, Uri endpoint, TimeSpan refreshEvery)
    {
        this.root = root;
        DirectoryPath = Path.Combine(root, Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(DirectoryPath);
        Ready = ready.Task;
        run = Run(offline, endpoint, refreshEvery, stop.Token);
    }

    internal static TodoBridge Open(string userData, bool offline, Uri? fixture = null, TimeSpan? refreshEvery = null)
    {
        if (fixture != null && (!fixture.IsAbsoluteUri || fixture.Scheme != "http" || !fixture.IsLoopback ||
            fixture.AbsolutePath != "/data/todo.json" || fixture.UserInfo.Length != 0 ||
            fixture.Query.Length != 0 || fixture.Fragment.Length != 0))
            throw new ArgumentException("The todo fixture must be a loopback /data/todo.json endpoint.", nameof(fixture));
        return new TodoBridge(Path.Combine(userData, "Todo"), offline, fixture ?? Published, refreshEvery ?? TimeSpan.FromMinutes(5));
    }

    // src/todo.js cleanTitle: no "Bugg:", no "Rum:" prefix, no parentheses or #refs, cut at the first "," / "–",
    // capitalised, at most MaxChars characters (+ "…").
    internal static string CleanTitle(string title)
    {
        string s = Regex.Replace(Regex.Replace(Regex.Replace(title, @"\([^)]*\)", " "), @"#\d+", " "), @"\s+", " ").Trim();
        s = Regex.Replace(s, @"^bugg\s*[:–-]\s*", "", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        var m = Regex.Match(s, @"^([^:]{1,28}):\s*(.+)$");
        if (m.Success) s = m.Groups[2].Value;
        s = Regex.Split(s, @",|–|\(| - ")[0];
        s = Regex.Replace(Regex.Replace(s, "[\"”“]", ""), @"[\s:;.\-–/]+$", "").Trim();
        if (s.Length > MaxChars)
        {
            string cut = s[..(MaxChars + 1)];
            int space = cut.LastIndexOf(' ');
            s = Regex.Replace(space > MaxChars * 0.5 ? cut[..space] : s[..MaxChars], @"[\s,.:;–-]+$", "") + "…";
        }
        return s.Length > 0 ? s[..1].ToUpperInvariant() + s[1..] : s;
    }

    static int Priority(string? prio) => prio switch { "high" => 0, "medium" => 1, _ => 2 };

    // src/todo.js rnd: a small seeded random so every issue keeps its tilt and offset
    static Func<double> Random(long seed) => () =>
    {
        seed = (seed * 16807 + 11) % 2147483647;
        return seed % 10000 / 10000.0;
    };

    static double Round(double value) => Math.Floor(value * 10000 + 0.5) / 10000; // Math.round(v * 1e4) / 1e4

    /// <summary>loadTodo's map and sort and buildTodoNotes' selection: (all issues, the notes on the door).</summary>
    internal static (int Total, Note[] Notes) Project(IEnumerable<Item> list)
    {
        var items = list.Select(t => (t.N, Prio: Priority(t.Prio),
                Text: string.IsNullOrEmpty(t.Text) ? CleanTitle(t.Title ?? "") : t.Text,
                Kind: t.Kind ?? (Regex.IsMatch(t.Title ?? "", "^bugg", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant) ? "bugg" : "nytt"),
                InProgress: t.InProgress == true))
            .OrderBy(t => t.Prio).ThenBy(t => t.N).ToArray();
        int max = Cols * Rows;
        var shown = items.Length > max ? items[..(max - 1)] : items.Take(max).ToArray();
        var notes = shown.Select((t, i) => (t.N, t.Text, Kind: (string?)t.Kind, t.InProgress, Color: i % 4)).ToList();
        if (items.Length > max) notes.Add((0, $"+ {items.Length - shown.Length} till …", null, false, 0));
        return (items.Length, notes.Select((note, i) =>
        {
            var rand = Random(note.N * 7919L + 17);
            double dx = (rand() - 0.5) * Gap, dy = (rand() - 0.5) * Gap, tilt = (rand() * 2 - 1) * Tilt;
            return new Note(note.N, note.Text, note.Kind, note.InProgress, note.Color, i / Cols, i % Cols,
                Round(dx), Round(dy), Round(tilt), note.N > 0 ? $"{Issues}/{note.N}" : Issues);
        }).ToArray());
    }

    static bool Valid(Item[]? items) => items is { Length: <= 5000 } && items.All(item => item != null && item.N > 0 &&
        (item.Text?.Length ?? 0) <= 4096 && (item.Title?.Length ?? 0) <= 4096 && (item.Text?.Length > 0 || item.Title?.Length > 0));

    internal static string Table(Item[] items, bool fresh)
    {
        var (total, notes) = Project(items);
        var rows = new StringBuilder("Key,SourceString\n");
        void Add(string key, string value) => rows.Append(PresencePacket.Row(key, value));
        string F(double v) => v.ToString("R", CultureInfo.InvariantCulture);
        Add("Source", fresh ? "Publicerade ärenden" : "Senast hämtade ärenden");
        Add("Count", notes.Length.ToString(CultureInfo.InvariantCulture));
        Add("Total", total.ToString(CultureInfo.InvariantCulture));
        // the door's block is anchored at its top and at the hinge side (src/todo.js: x = fromHinge + W / 2 with W from
        // the columns in use), so in the full 3 × 4 block the notes sit right-aligned: X/Y = the note's centre in metres
        int used = Math.Min(Cols, notes.Length);
        for (int i = 0; i < notes.Length; i++)
        {
            var n = notes[i];
            Add($"X{i}", F(Margin + (Cols - used + n.Col) * (Size + Gap) + Size / 2 + n.Dx));
            Add($"Y{i}", F(Margin + n.Row * (Size + Gap) + Size / 2 + n.Dy));
            Add($"N{i}", n.N.ToString(CultureInfo.InvariantCulture));
            Add($"Text{i}", PlainText(n.Text));
            Add($"Size{i}", SizeClass(PlainText(n.Text)).ToString(CultureInfo.InvariantCulture));
            Add($"Kind{i}", n.Kind ?? "");
            Add($"Progress{i}", n.InProgress ? "1" : "0");
            Add($"Color{i}", n.Color.ToString(CultureInfo.InvariantCulture));
            Add($"Row{i}", n.Row.ToString(CultureInfo.InvariantCulture));
            Add($"Col{i}", n.Col.ToString(CultureInfo.InvariantCulture));
            Add($"Dx{i}", F(n.Dx));
            Add($"Dy{i}", F(n.Dy));
            Add($"Tilt{i}", F(n.Tilt));
            Add($"Url{i}", n.Url);
        }
        // the game redraws when Stamp changes: the notes themselves, not when the list was fetched
        string body = rows.ToString();
        string stamp = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(body))).ToLowerInvariant()[..16];
        return body + PresencePacket.Row("Stamp", stamp);
    }

    // The web shrinks a note's marker text until it fits four lines (src/todo.js postIt, measured on its canvas). The game's
    // UMG text cannot measure before it is drawn, so the table names one of three sizes (WBP_LundenTodoDoor: 0.17, 0.135 and
    // 0.105 of the note's side) from an estimate: bold letters about 0.62 em wide, lines 1.25 em, the text area 0.8 × 0.52
    // of the side. 0 = the largest size whose greedy wrap fits.
    internal static readonly double[] TextSizes = [0.17, 0.135, 0.105];

    internal static int SizeClass(string text)
    {
        string[] words = text.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        for (int size = 0; size < TextSizes.Length; size++)
        {
            double em = TextSizes[size], line = 0;
            int lines = words.Length > 0 ? 1 : 0;
            bool fits = true;
            foreach (string word in words)
            {
                double width = word.Length * 0.62 * em;
                if (width > 0.8) { fits = false; break; }
                if (line > 0 && line + 0.28 * em + width > 0.8) { lines++; line = width; }
                else line += (line > 0 ? 0.28 * em : 0) + width;
            }
            if (fits && lines * 1.25 * em <= 0.52) return size;
        }
        return TextSizes.Length - 1;
    }

    async Task<Item[]?> Fetch(Uri endpoint, CancellationToken token)
    {
        try
        {
            using var response = await http.GetAsync(endpoint, token);
            response.EnsureSuccessStatusCode();
            byte[] data = await response.Content.ReadAsByteArrayAsync(token);
            var items = JsonSerializer.Deserialize<Item[]>(data, JsonOptions);
            return Valid(items) ? items : null;
        }
        catch (Exception ex) when (!token.IsCancellationRequested && ex is HttpRequestException or JsonException or OperationCanceledException)
        {
            return null;
        }
    }

    static Item[]? Load(string path)
    {
        try
        {
            if (File.Exists(path) && new FileInfo(path).Length <= 4 * ResponseLimit &&
                JsonSerializer.Deserialize<Item[]>(File.ReadAllBytes(path), JsonOptions) is { } items && Valid(items)) return items;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException) { }
        return null;
    }

    /// <summary>Writes `bytes` to `target` through a temporary file in the same directory and an atomic replace; the
    /// replace is retried while a reader has the old file open (Windows refuses to replace an open file).</summary>
    internal static async Task WriteAtomic(string target, byte[] bytes, CancellationToken token)
    {
        string pending = target + "." + Guid.NewGuid().ToString("N")[..8] + ".tmp";
        await File.WriteAllBytesAsync(pending, bytes, token);
        try
        {
            for (int attempt = 0; ; attempt++)
            {
                try { File.Move(pending, target, overwrite: true); return; }
                catch (Exception ex) when (attempt < 50 && ex is IOException or UnauthorizedAccessException)
                {
                    await Task.Delay(20, token);
                }
            }
        }
        finally { File.Delete(pending); }
    }

    async Task Publish(Item[] items, bool fresh, CancellationToken token)
    {
        // #3083: the last good copy first, then the game's table, so a list the game has been shown is always the one an
        // offline start shows, even when the launcher stops right after replacing the table
        if (fresh)
        {
            // the profile's last good copy; one launcher at a time writes it (the lease), a second one keeps its own table
            string lease = Path.Combine(root, "state.lock");
            try
            {
                using var owner = new FileStream(lease, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
                await WriteAtomic(Path.Combine(root, "todo.json"), JsonSerializer.SerializeToUtf8Bytes(items, JsonOptions), token);
            }
            catch (IOException) { }
        }
        await WriteAtomic(Path.Combine(DirectoryPath, TableName), CsvEncoding.GetPreamble().Concat(CsvEncoding.GetBytes(Table(items, fresh))).ToArray(), token);
    }

    async Task Run(bool offline, Uri endpoint, TimeSpan refreshEvery, CancellationToken token)
    {
        string? published = null;
        try
        {
            var items = offline ? null : await Fetch(endpoint, token);
            if (items != null) await Publish(items, true, token);
            else if (Load(Path.Combine(root, "todo.json")) is { } cached) await Publish(cached, false, token);
            published = items == null ? null : JsonSerializer.Serialize(items, JsonOptions);
        }
        finally { ready.TrySetResult(); }
        if (offline) return;
        while (true)
        {
            await Task.Delay(refreshEvery, token);
            var items = await Fetch(endpoint, token);
            if (items == null) continue; // keep what the door shows
            string text = JsonSerializer.Serialize(items, JsonOptions);
            if (text == published) continue;
            await Publish(items, true, token);
            published = text;
        }
    }

    static string PlainText(string value) => string.Concat(value.Select(ch =>
        char.IsControl(ch) || ch is '\u2028' or '\u2029' ? ' ' : ch)).Trim();

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await run; } catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        finally
        {
            http.Dispose();
            stop.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
    }
}
