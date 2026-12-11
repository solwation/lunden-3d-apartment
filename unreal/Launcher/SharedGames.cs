using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace Lunden.Launcher;

// #2695: the computer games' shared top lists (#1577 src/gameboards.js GameBoards, cloudflare/games.js /games/<game>).
// The web posts a finished Klossar or Meteoriter round with the player's id, name and look and shows the Worker's top ten
// ("Topplista"); without an answer it shows its own best rounds instead. The game does the same through the launcher:
//   shared game get board profile                       (the list, at most every GAME_BOARDS.cacheMs unless a round came)
//   shared game put board profile score ms lines|wave   (one finished round; the answer is the new list)
// and reads one row per list the Worker has answered (board klossar | meteoriter; me 1 marks our own row by its key):
//   gtop board version count name score me …            (count up to GAME_BOARDS.top rows)
// A list that could not be fetched has no row (the game keeps its own rounds, GameBoards.useLocal).
// The id is the web's private player id: one per installation and game profile, the first 32 hex digits of
// HMAC-SHA256(a random key kept in the launcher's user data, profile). Only its one-way row key (src/rowkey.js) comes back.
internal sealed class SharedGames : IAsyncDisposable
{
    static readonly string[] Boards = ["klossar", "meteoriter"];
    const int Top = 10, CacheMs = 30_000, TimeoutMs = 6000; // GAME_BOARDS.top / cacheMs / timeoutMs
    static readonly JsonSerializerOptions Wire = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    readonly Uri? games;
    readonly string keyFile;
    readonly HttpClient http = new(new HttpClientHandler { AllowAutoRedirect = false })
    {
        MaxResponseContentBufferSize = 64 * 1024,
        Timeout = TimeSpan.FromMilliseconds(TimeoutMs),
    };
    readonly object gate = new();
    readonly Queue<(string Board, string Profile, string? Body)> requests = new();
    readonly SemaphoreSlim wake = new(0);
    readonly CancellationTokenSource stop = new();
    readonly Dictionary<string, (long Version, string Row)> lists = [];
    readonly Dictionary<string, long> asked = [];
    readonly Dictionary<string, string> ids = [];
    long version;
    Task? worker;
    byte[]? key;

    internal SharedGames(Uri room, string keyFile)
    {
        this.keyFile = keyFile;
        games = room.Scheme is "ws" or "wss" ? new UriBuilder(room) { Scheme = room.Scheme == "ws" ? "http" : "https", Path = "/games/", Query = "", Fragment = "" }.Uri : null;
    }

    internal int Requests { get; private set; } // (for the tests: how many requests went to the Worker)

    static bool Int(string s, long lo, long hi, out long v) =>
        long.TryParse(s, NumberStyles.None, CultureInfo.InvariantCulture, out v) && v >= lo && v <= hi && s == v.ToString(CultureInfo.InvariantCulture);

    /// <summary>The player's id for a profile (lunden.playerId's counterpart): stable per installation and profile.</summary>
    internal string Id(string profile)
    {
        lock (gate)
        {
            if (ids.TryGetValue(profile, out var id)) return id;
            if (key == null)
            {
                try { key = Convert.FromHexString(File.ReadAllText(keyFile).Trim()); } catch (Exception e) when (e is IOException or UnauthorizedAccessException or FormatException) { }
                if (key is not { Length: 32 })
                {
                    key = RandomNumberGenerator.GetBytes(32);
                    try { Directory.CreateDirectory(Path.GetDirectoryName(keyFile)!); File.WriteAllText(keyFile, Convert.ToHexString(key)); }
                    catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
                }
            }
            id = Convert.ToHexString(HMACSHA256.HashData(key, Encoding.UTF8.GetBytes("profile:" + profile)))[..32].ToLowerInvariant();
            return ids[profile] = id;
        }
    }

    /// <summary>src/rowkey.js rowKey: 16 hex digits of SHA-256('lunden-row:' + id).</summary>
    internal static string RowKey(string id) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes("lunden-row:" + id)))[..16].ToLowerInvariant();

    /// <summary>`shared game get board` or `shared game put board profile score ms lines|wave` from the game.</summary>
    internal bool Offer(string[] f, string name, string look)
    {
        if (games == null || f.Length < 4 || f[1] != "game" || !Boards.Contains(f[3])) return false;
        string board = f[3];
        if (f[2] == "get" && f.Length == 5 && f[4].Length is > 0 and <= 64 && !f[4].Any(char.IsControl))
        {
            lock (gate)
            {
                long now = Environment.TickCount64;
                if (asked.TryGetValue(board, out long at) && now - at < CacheMs) return false;
                asked[board] = now;
                requests.Enqueue((board, f[4], null));
            }
            Start();
            return true;
        }
        if (f[2] != "put" || f.Length != 8 || f[4].Length is 0 or > 64 || f[4].Any(char.IsControl)
            || !Int(f[5], 1, 10_000_000, out long score) || !Int(f[6], 0, 4 * 3600_000, out long ms) || !Int(f[7], 0, 10_000_000, out long extra))
            return false;
        var body = new Dictionary<string, object> { ["id"] = Id(f[4]), ["name"] = name, ["score"] = score, ["ms"] = ms, [board == "klossar" ? "lines" : "wave"] = extra };
        if (look.Length > 0) body["avatar"] = look;
        lock (gate)
        {
            if (requests.Count >= 8) return false;
            asked[board] = Environment.TickCount64;
            requests.Enqueue((board, f[4], JsonSerializer.Serialize(body, Wire)));
        }
        Start();
        return true;
    }

    void Start()
    {
        lock (gate) worker ??= Task.Run(Run);
        wake.Release();
    }

    async Task Run()
    {
        var ct = stop.Token;
        while (!ct.IsCancellationRequested)
        {
            try { await wake.WaitAsync(ct); } catch (OperationCanceledException) { return; }
            (string Board, string Profile, string? Body) request;
            lock (gate) { if (!requests.TryDequeue(out request)) continue; Requests++; }
            string? json = null;
            try
            {
                using var message = new HttpRequestMessage(request.Body == null ? HttpMethod.Get : HttpMethod.Post, new Uri(games!, request.Board));
                if (request.Body != null) message.Content = new StringContent(request.Body, Encoding.UTF8, "text/plain");
                using var answer = await http.SendAsync(message, ct);
                if (answer.IsSuccessStatusCode) json = await answer.Content.ReadAsStringAsync(ct);
            }
            catch (Exception e) when (e is HttpRequestException or TaskCanceledException or InvalidOperationException) { if (ct.IsCancellationRequested) return; }
            Accept(request.Board, json, RowKey(Id(request.Profile)));
        }
    }

    /// <summary>GameBoards.set: the Worker's answer as the board's row; a failed or bad answer drops the list (useLocal).</summary>
    internal void Accept(string board, string? json, string? mine = null)
    {
        var row = new List<string>();
        try
        {
            if (json != null)
                using (var d = JsonDocument.Parse(json))
                    if (d.RootElement.ValueKind == JsonValueKind.Array)
                        foreach (var r in d.RootElement.EnumerateArray())
                        {
                            if (row.Count == Top * 3) break;
                            if (r.ValueKind != JsonValueKind.Object || !r.TryGetProperty("score", out var s) || !s.TryGetInt64(out long score) || score < 0) continue;
                            string name = r.TryGetProperty("name", out var n) && n.ValueKind == JsonValueKind.String
                                ? new string(n.GetString()!.Where(c => !char.IsControl(c)).Take(20).ToArray()) : "";
                            string rowKey = r.TryGetProperty("key", out var k) && k.ValueKind == JsonValueKind.String ? k.GetString()! : "";
                            bool me = rowKey.Length > 0 && rowKey == mine;
                            row.AddRange([PresencePacket.EncodeName(name), score.ToString(CultureInfo.InvariantCulture), me ? "1" : "0"]);
                        }
                    else json = null;
        }
        catch (JsonException) { json = null; }
        lock (gate)
        {
            if (json == null) { lists.Remove(board); return; }
            lists[board] = (++version, string.Join('\t', ["gtop", board, version.ToString(CultureInfo.InvariantCulture), (row.Count / 3).ToString(CultureInfo.InvariantCulture), .. row]));
        }
    }

    internal IEnumerable<string> Rows() { lock (gate) return Boards.Where(lists.ContainsKey).Select(b => lists[b].Row).ToArray(); }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        if (worker != null) await worker;
        stop.Dispose();
        http.Dispose();
    }
}
