using System.Globalization;
using System.Net;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.VisualBasic.FileIO;

namespace Lunden.Launcher;

// The stock game exchanges one request and one acknowledgement per numbered string-table
// file. Images travel as separate bounded PNG/JPEG files, outside the string table.
internal sealed class DrawingBridge : IAsyncDisposable
{
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };
    static readonly UTF8Encoding CsvEncoding = new(encoderShouldEmitUTF8Identifier: true);
    const string RequestPrefix = "drawing-request-";
    const string ResponsePrefix = "drawing-response-";
    readonly HttpClient http;
    readonly DrawingCloud service;
    readonly DrawingSnapshot snapshot;
    readonly CancellationTokenSource stop = new();
    readonly Task exchange;
    readonly Dictionary<long, string> pendingReplies = new();
    // #2855: local first, as src/cloud.js: a change (put, delete, put-paper) the Worker could not take now (no network, 429,
    // 5xx) keeps its request and image and is sent again after RetryFirst, doubling up to RetryMost, while the launcher
    // runs. Later changes wait behind it, so the Worker sees them in the game's order; reads (snapshot, list, image,
    // paper) are answered meanwhile. #2340: a change is also kept on disk (DrawingLocal) until the Worker has answered it,
    // so what is still unsent when the launcher closes goes out at the next start, before that game's own changes.
    internal static TimeSpan RetryFirst = TimeSpan.FromSeconds(2), RetryMost = TimeSpan.FromSeconds(60);
    readonly Dictionary<long, (DateTime At, TimeSpan Wait)> retries = new();
    readonly DrawingLocal local;
    readonly Queue<(string File, DrawingChange Change)> earlier; // unsent by an earlier start
    readonly Dictionary<long, string> kept = new(); // request number → its outbox file
    (DateTime At, TimeSpan Wait) earlierRetry;
    internal string DirectoryPath { get; }

    internal string GameArgument => "-LundenDrawingsBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");

    DrawingBridge(string directory, HttpClient http, DrawingCloud service, DrawingLocal local)
    {
        DirectoryPath = directory;
        this.http = http;
        this.service = service;
        this.local = local;
        earlier = new(local.Pending());
        snapshot = new DrawingSnapshot(directory, service, local);
        exchange = Exchange();
    }

    internal static DrawingBridge Open(string userData, Uri? testWorld = null, bool offline = false)
    {
        var http = new HttpClient(offline ? new NoNetwork() : new HttpClientHandler { AllowAutoRedirect = false })
        {
            Timeout = TimeSpan.FromSeconds(8)
        };
        try
        {
            var service = new DrawingCloud(http, testWorld);
            string directory = Path.Combine(userData, "Drawings", Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(directory);
            return new DrawingBridge(directory, http, service, new DrawingLocal(userData, service.World));
        }
        catch
        {
            http.Dispose();
            throw;
        }
    }

    // --offline: the walls come from the mirror and every change waits in the outbox for an online start.
    sealed class NoNetwork : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token) =>
            Task.FromException<HttpResponseMessage>(new HttpRequestException("The launcher was started offline."));
    }

    // The outbox of an earlier start, oldest first; the same waits as for this game's own changes.
    async Task SendEarlier(CancellationToken ct)
    {
        while (earlier.Count > 0 && DateTime.UtcNow >= earlierRetry.At)
        {
            var (file, change) = earlier.Peek();
            if (await Attempt(token => SendChange(change, token), ct) == "retry")
            {
                var wait = earlierRetry.Wait == default ? RetryFirst : Min(earlierRetry.Wait * 2, RetryMost);
                earlierRetry = (DateTime.UtcNow + wait, wait);
                return;
            }
            local.Sent(file);
            earlier.Dequeue();
            earlierRetry = default;
        }
    }

    async Task Exchange()
    {
        var ct = stop.Token;
        DateTime cleanAt = DateTime.UtcNow.AddMinutes(1);
        while (!ct.IsCancellationRequested)
        {
            try
            {
                await SendEarlier(ct);
                foreach (long gone in retries.Keys.Where(n => !File.Exists(Path.Combine(DirectoryPath,
                    RequestPrefix + n.ToString(CultureInfo.InvariantCulture) + ".csv"))).ToList())
                    retries.Remove(gone);
                foreach (var request in new DirectoryInfo(DirectoryPath).EnumerateFiles(RequestPrefix + "*.csv")
                    .Select(file => (File: file, Number: RequestNumber(file.Name))).Where(row => row.Number > 0)
                    .OrderBy(row => row.Number))
                {
                    bool waiting = retries.TryGetValue(request.Number, out var retry);
                    if (waiting && DateTime.UtcNow < retry.At || !waiting && (earlier.Count > 0 ||
                        retries.Count > 0 && retries.Keys.Min() < request.Number) && IsChange(request.File))
                    {
                        await Intake(request.File, request.Number, ct);
                        continue; // its turn has not come (a change waits behind an earlier one that is retried)
                    }
                    if (!waiting && !IsChange(request.File) && DateTime.UtcNow - request.File.LastWriteTimeUtc > TimeSpan.FromMinutes(1))
                    {
                        File.Delete(request.File.FullName);
                        pendingReplies.Remove(request.Number);
                        continue;
                    }
                    await Acknowledge(request.File, request.Number, ct);
                }
                if (DateTime.UtcNow >= cleanAt)
                {
                    CleanOldReplies();
                    cleanAt = DateTime.UtcNow.AddMinutes(1);
                }
            }
            catch (Exception failure) when (failure is IOException or UnauthorizedAccessException)
            {
                // A game process still holds a string table or image file. Try the read again
                // without holding up later passes after the other process releases it.
            }
            await Task.Delay(150, ct);
        }
    }

    async Task Acknowledge(FileInfo request, long number, CancellationToken ct)
    {
        string numberText = number.ToString(CultureInfo.InvariantCulture);
        string response = Path.Combine(DirectoryPath, ResponsePrefix + numberText + ".csv");
        if (!File.Exists(response))
        {
            if (!pendingReplies.TryGetValue(number, out string? reply))
            {
                string? packet = null;
                if (request.Length is > 0 and <= 4096)
                {
                    using var input = new MemoryStream(await SharedFile.ReadAllBytes(request.FullName, ct)); // #3093
                    try { packet = PresencePacket.Read(input); }
                    catch (MalformedLineException) { }
                }
                if (packet == null && DateTime.UtcNow - request.LastWriteTimeUtc < TimeSpan.FromSeconds(2))
                    return; // the game may still be exporting
                reply = await Reply(packet, numberText, ct);
                if (reply == "retry" && IsChange(packet))
                {
                    var wait = retries.TryGetValue(number, out var earlier) ? Min(earlier.Wait * 2, RetryMost) : RetryFirst;
                    retries[number] = (DateTime.UtcNow + wait, wait);
                    return; // the request and its image stay for the next try
                }
                retries.Remove(number);
                pendingReplies.Add(number, reply);
            }
            // #3271: the reply no longer needs the game's image, so it goes before the acknowledgement appears: a game
            // (or test) that sees the response never sees the consumed input.
            DeleteInputs(numberText);
            if (kept.Remove(number, out string? sent)) local.Sent(sent); // accepted or refused: not sent again
            // Keep the accepted reply in memory until its acknowledgement is fully written.
            // Retrying a failed local write does not repeat the outgoing mutation.
            await SharedFile.WriteAtomic(response, CsvEncoding.GetPreamble().Concat(CsvEncoding.GetBytes(PresencePacket.Write(reply))).ToArray(), ct); // #3093
        }
        pendingReplies.Remove(number);
        File.Delete(request.FullName);
        DeleteInputs(numberText);
    }

    void DeleteInputs(string number)
    {
        foreach (string extension in new[] { ".png", ".jpg" })
            File.Delete(Path.Combine(DirectoryPath, "drawing-input-" + number + extension));
    }

    static TimeSpan Min(TimeSpan a, TimeSpan b) => a < b ? a : b;

    static bool IsChange(string? packet)
    {
        string verb = (packet ?? "").Split('\t', 2)[0];
        return verb is "put" or "delete" or "put-paper";
    }

    static bool IsChange(FileInfo request)
    {
        try
        {
            using var input = new MemoryStream(File.ReadAllBytes(request.FullName));
            return IsChange(PresencePacket.Read(input));
        }
        catch (Exception failure) when (failure is IOException or UnauthorizedAccessException or MalformedLineException)
        {
            return true; // not readable yet: keep the order
        }
    }

    async Task<string> Reply(string? packet, string number, CancellationToken ct)
    {
        string[] fields = (packet ?? "").Split('\t', 2);
        string argument = fields.Length == 2 ? fields[1] : "";
        if (IsChange(packet))
        {
            long sequence = long.Parse(number, CultureInfo.InvariantCulture);
            return await Attempt(async token => await SendChange(await KeepChange(packet!, sequence, token), token), ct);
        }
        return await Attempt(async token =>
        {
            switch (fields[0])
            {
                case "snapshot" when argument.Length == 0:
                    return await snapshot.Poll(token);
                case "list" when argument.Length == 0:
                    return Ok(await service.List(token));
                case "image":
                    var drawing = await service.ReadImage(argument, token);
                    return drawing?.FitsViewer() != true ? "missing" : Ok(new { image = SaveImage(drawing, number) });
                case "paper" when argument.Length == 0:
                    var paper = await service.ReadPaper(token);
                    return paper is { } value && value.Image.FitsViewer() ?
                        Ok(new { image = SaveImage(value.Image, number), value.Updated }) : "missing";
                default:
                    return "bad-request";
            }
        }, ct);
    }

    static async Task<string> Attempt(Func<CancellationToken, Task<string>> work, CancellationToken ct)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(8));
        try { return await work(deadline.Token); }
        catch (HttpRequestException failure)
        {
            int code = (int?)failure.StatusCode ?? 0;
            return code == 0 || code == 429 || code >= 500 ? "retry" : $"rejected\t{code}";
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested) { return "retry"; }
        catch (Exception failure) when (failure is ArgumentException or InvalidDataException or JsonException or FileNotFoundException)
        {
            return "bad-request";
        }
    }

    // A game change is kept (and so shown) as soon as it is read, also while it waits for its turn to be sent.
    async Task<DrawingChange> KeepChange(string packet, long number, CancellationToken ct)
    {
        var change = await Change(packet, number.ToString(CultureInfo.InvariantCulture), ct);
        if (!kept.ContainsKey(number)) kept[number] = local.Keep(change);
        return change;
    }

    async Task Intake(FileInfo request, long number, CancellationToken ct)
    {
        if (kept.ContainsKey(number)) return;
        try
        {
            using var input = new MemoryStream(await SharedFile.ReadAllBytes(request.FullName, ct));
            string? packet = PresencePacket.Read(input);
            if (IsChange(packet)) await KeepChange(packet!, number, ct);
        }
        catch (Exception failure) when (failure is IOException or UnauthorizedAccessException or InvalidDataException or
            MalformedLineException or ArgumentException) { } // not readable yet, or refused when its turn comes
    }

    // A change as it is kept and sent: the packet with the picture the game wrote beside it.
    async Task<DrawingChange> Change(string packet, string number, CancellationToken ct)
    {
        string input = InputImage(number);
        bool pictured = packet.StartsWith("put-paper\t", StringComparison.Ordinal) ||
            packet.StartsWith("put\t", StringComparison.Ordinal) && File.Exists(input);
        return new DrawingChange(packet, pictured ? (await ReadImage(input, ct)).Encode() : null);
    }

    async Task<string> SendChange(DrawingChange change, CancellationToken ct)
    {
        var image = change.Image == null ? null : DrawingImage.Parse(change.Image);
        switch (change.Verb)
        {
            case "put":
                var placement = JsonSerializer.Deserialize<DrawingPlacement>(change.Argument, Json);
                return placement == null ? "bad-request" : Ok(await service.Put(placement, image, ct));
            case "delete":
                await service.Delete(change.Argument, ct);
                return "ok";
            case "put-paper" when image != null &&
                long.TryParse(change.Argument, NumberStyles.None, CultureInfo.InvariantCulture, out long updated):
                return Ok(new { updated = await service.PutPaper(image, updated, ct) });
            default:
                return "bad-request";
        }
    }

    // The game's last changes before it closed: kept for the next start, not dropped with the session folder.
    async Task KeepUnsent()
    {
        foreach (var request in new DirectoryInfo(DirectoryPath).EnumerateFiles(RequestPrefix + "*.csv")
            .Select(file => (File: file, Number: RequestNumber(file.Name))).Where(row => row.Number > 0)
            .OrderBy(row => row.Number))
        {
            string number = request.Number.ToString(CultureInfo.InvariantCulture);
            if (!File.Exists(Path.Combine(DirectoryPath, ResponsePrefix + number + ".csv")))
                await Intake(request.File, request.Number, default);
        }
    }

    static long RequestNumber(string name) =>
        long.TryParse(Path.GetFileNameWithoutExtension(name).AsSpan(RequestPrefix.Length), NumberStyles.None,
            CultureInfo.InvariantCulture, out long value) ? value : -1;

    static string Ok<T>(T value) => "ok\t" + JsonSerializer.Serialize(value, Json);

    // #2854: the game writes its sheet as a JPEG (drawing-input-<n>.jpg, as the web's toDataURL('image/jpeg')), which
    // keeps it within the Worker's 300 KiB; an older game's PNG (drawing-input-<n>.png) is still taken.
    string InputImage(string number)
    {
        string jpeg = Path.Combine(DirectoryPath, "drawing-input-" + number + ".jpg");
        return File.Exists(jpeg) ? jpeg : Path.Combine(DirectoryPath, "drawing-input-" + number + ".png");
    }

    static async Task<DrawingImage> ReadImage(string file, CancellationToken ct)
    {
        if (new FileInfo(file).Length is < 4 or > DrawingImage.MaxBytes) throw new InvalidDataException("Invalid drawing input size.");
        byte[] bytes = await SharedFile.ReadAllBytes(file, ct); // #3093
        if (bytes.Length is < 4 or > DrawingImage.MaxBytes) throw new InvalidDataException("Invalid drawing input size.");
        var image = new DrawingImage(bytes is [255, 216, 255, ..] ? "image/jpeg" : "image/png", bytes);
        return image.FitsViewer() ? image : throw new InvalidDataException("Invalid drawing input image.");
    }

    string SaveImage(DrawingImage image, string number)
    {
        string basename = "drawing-image-" + number + (image.MediaType == "image/png" ? ".png" : ".jpg");
        string path = Path.Combine(DirectoryPath, basename);
        SharedFile.WriteAtomicSync(path, image.Bytes); // #3093
        return basename;
    }

    void CleanOldReplies()
    {
        DateTime cutoff = DateTime.UtcNow.AddMinutes(-5);
        var directory = new DirectoryInfo(DirectoryPath);
        foreach (string pattern in new[] { ResponsePrefix + "*", "drawing-image-*", "drawing-input-*" })
            foreach (var file in directory.EnumerateFiles(pattern))
                if (file.LastWriteTimeUtc < cutoff) file.Delete();
    }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await exchange; }
        catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        finally
        {
            await KeepUnsent();
            stop.Dispose();
            http.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception failure) when (failure is IOException or UnauthorizedAccessException) { }
        }
    }
}
