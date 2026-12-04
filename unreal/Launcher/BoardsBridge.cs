using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// The pause menu requests the two existing public /boards rankings. Only the local, transient
// string table returns to the game. The launcher never submits counters or sends profile data.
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

    static string? RequestId(string file)
    {
        string name = Path.GetFileNameWithoutExtension(file);
        if (!name.StartsWith("boards-", StringComparison.Ordinal)) return null;
        string id = name[7..];
        return Guid.TryParseExact(id, "N", out _) ? id : null;
    }

    async Task Exchange()
    {
        string reply = "unavailable";
        DateTime refreshAfter = DateTime.MinValue;
        var ct = stop.Token;
        while (!ct.IsCancellationRequested)
        {
            try
            {
                foreach (string request in Directory.EnumerateFiles(DirectoryPath, "boards-*.csv"))
                {
                    if (RequestId(request) is not { } id) continue;
                    if (DateTime.UtcNow >= refreshAfter)
                    {
                        reply = await ReadBoards(ct);
                        refreshAfter = DateTime.UtcNow + RefreshGap;
                    }
                    string result = Path.Combine(DirectoryPath, $"result-{id}.csv");
                    await File.WriteAllTextAsync(result + ".tmp", PresencePacket.Write(reply), CsvEncoding, ct);
                    File.Move(result + ".tmp", result, overwrite: true);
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
            return string.Join('\t', "ok", Lines(lists, "flest-tasks"), Lines(lists, "medaljer-total"));
        }
        catch (Exception ex) when (!ct.IsCancellationRequested &&
            ex is HttpRequestException or JsonException or InvalidDataException or OperationCanceledException)
        {
            return "unavailable";
        }
    }

    static string Lines(JsonElement lists, string key)
    {
        if (!lists.TryGetProperty(key, out var rows) || rows.ValueKind != JsonValueKind.Array || rows.GetArrayLength() > 10)
            throw new InvalidDataException("Invalid board list.");
        var lines = new List<string>();
        foreach (var row in rows.EnumerateArray())
        {
            if (row.ValueKind != JsonValueKind.Object || !row.TryGetProperty("name", out var name) ||
                name.ValueKind != JsonValueKind.String || !row.TryGetProperty("value", out var value) ||
                value.ValueKind != JsonValueKind.Number || !value.TryGetInt64(out long count) || count < 1)
                throw new InvalidDataException("Invalid board row.");
            string label = string.Concat(name.GetString()!.Take(20)
                .Select(ch => char.IsControl(ch) || ch is '\u2028' or '\u2029' ? ' ' : ch)).Trim();
            if (label.Length == 0) label = "Anonym";
            lines.Add($"{lines.Count + 1}. {label}  ·  {count.ToString(CultureInfo.InvariantCulture)}");
        }
        return lines.Count == 0 ? "Inga resultat ännu." : string.Join('\n', lines);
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
