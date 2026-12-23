using System.Buffers.Binary;
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Lunden.Launcher;

internal sealed record DrawingPlacement(string Id, string Surface, double Level, double[] Pos, double[] Normal,
    double Rot, long Time, long Updated, double[]? Up = null, long? ExpiresAt = null, int? Revision = null)
{
    internal static bool ValidId(string? id) => id is { Length: >= 6 and <= 64 } &&
        id.All(ch => char.IsAsciiLetterOrDigit(ch) || ch == '-');

    static bool Vector(double[]? value) => value is { Length: 3 } && value.All(n => n is >= -1000 and <= 1000);

    internal bool IsValid =>
        ValidId(Id) && Surface is "wall" or "fridge" or "freezer" &&
        Level is >= 0 and <= 1 && Rot is >= -1 and <= 1 &&
        Time is >= 1_000_000_000_000 and <= 10_000_000_000_000 &&
        Updated is >= 1_000_000_000_000 and <= 10_000_000_000_000 &&
        Vector(Pos) && Vector(Normal) && (Up == null || Vector(Up));
}

internal sealed record DrawingImage(string MediaType, byte[] Bytes)
{
    internal const int MaxBytes = 300 * 1024;
    internal const int MaxDataUrl = MaxBytes * 4 / 3 + 32;

    internal bool IsValid => Bytes.Length <= MaxBytes && (MediaType switch
    {
        "image/png" => Bytes is [137, 80, 78, 71, ..],
        "image/jpeg" => Bytes is [255, 216, 255, ..],
        _ => false
    });

    // Actual web drawings are 840 pixels wide. Bound native decoding even when an
    // advertised PNG or JPEG packs a much larger bitmap into the Worker's byte limit.
    internal bool FitsViewer()
    {
        const int maxSide = 2048;
        var bytes = Bytes.AsSpan();
        if (!IsValid) return false;
        if (MediaType == "image/png")
        {
            if (bytes.Length < 24 || !bytes[..8].SequenceEqual(new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 }) ||
                !bytes[12..16].SequenceEqual("IHDR"u8)) return false;
            return BinaryPrimitives.ReadUInt32BigEndian(bytes[16..]) is > 0 and <= maxSide &&
                BinaryPrimitives.ReadUInt32BigEndian(bytes[20..]) is > 0 and <= maxSide;
        }
        for (int position = 2; position < bytes.Length;)
        {
            if (bytes[position++] != 255) return false;
            while (position < bytes.Length && bytes[position] == 255) position++;
            if (position == bytes.Length) return false;
            byte marker = bytes[position++];
            if (marker is 0xd9 or 0xda || position + 2 > bytes.Length) return false;
            int size = BinaryPrimitives.ReadUInt16BigEndian(bytes[position..]);
            if (size < 2 || position + size > bytes.Length) return false;
            if (marker is >= 0xc0 and <= 0xcf and not (0xc4 or 0xc8 or 0xcc))
            {
                return size >= 8 && BinaryPrimitives.ReadUInt16BigEndian(bytes[(position + 3)..]) is > 0 and <= maxSide &&
                    BinaryPrimitives.ReadUInt16BigEndian(bytes[(position + 5)..]) is > 0 and <= maxSide;
            }
            position += size;
        }
        return false;
    }

    internal string Encode()
    {
        if (!IsValid) throw new InvalidDataException("Drawing image must be PNG or JPEG and at most 300 KiB.");
        return "data:" + MediaType + ";base64," + Convert.ToBase64String(Bytes);
    }

    internal static DrawingImage Parse(string value)
    {
        if (value.Length > MaxDataUrl || !value.StartsWith("data:", StringComparison.Ordinal))
            throw new InvalidDataException("Invalid drawing image.");
        int separator = value.IndexOf(";base64,", StringComparison.Ordinal);
        if (separator <= 5) throw new InvalidDataException("Invalid drawing image.");
        byte[] bytes;
        try { bytes = Convert.FromBase64String(value[(separator + 8)..]); }
        catch (FormatException failure) { throw new InvalidDataException("Invalid drawing image.", failure); }
        var image = new DrawingImage(value[5..separator], bytes);
        if (!image.IsValid) throw new InvalidDataException("Invalid drawing image.");
        return image;
    }
}

// This is the same public drawing/paper API the web client uses. A taped drawing's image is
// immutable under its ID. Move it with PUT and a newer Updated, or remove it with DELETE.
internal sealed class DrawingCloud
{
    static readonly Uri Production = new("https://lunden-l1007.olw.workers.dev/");
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };
    const int MaxDrawings = 100;
    const int MaxDrawingListBytes = 128 * 1024;
    readonly HttpClient http;
    readonly Uri world;
    internal Uri World => world;

    internal DrawingCloud(HttpClient http, Uri? testWorld = null)
    {
        if (testWorld != null && (!testWorld.IsAbsoluteUri || testWorld.Scheme != "http" || !testWorld.IsLoopback ||
            testWorld.AbsolutePath != "/" || testWorld.UserInfo.Length != 0 || testWorld.Query.Length != 0 || testWorld.Fragment.Length != 0))
            throw new ArgumentException("The drawing fixture must use a loopback Worker root.", nameof(testWorld));
        this.http = http;
        world = testWorld ?? Production;
    }

    internal async Task<DrawingPlacement[]> List(CancellationToken ct)
    {
        using var response = await Send(HttpMethod.Get, "drawings", null, ct);
        var rows = await ReadJson<DrawingPlacement[]>(response, MaxDrawingListBytes, ct);
        if (rows.Length > MaxDrawings || rows.Any(row => row?.IsValid != true) ||
            rows.Select(row => row.Id).Distinct(StringComparer.Ordinal).Count() != rows.Length)
            throw new InvalidDataException("Invalid list of shared drawings.");
        return rows;
    }

    internal async Task<DrawingImage?> ReadImage(string id, CancellationToken ct)
    {
        using var response = await Send(HttpMethod.Get, DrawingPath(id), null, ct);
        if (response.StatusCode == HttpStatusCode.NotFound) return null;
        response.EnsureSuccessStatusCode();
        var image = new DrawingImage(response.Content.Headers.ContentType?.MediaType ?? "",
            await ReadBytes(response, DrawingImage.MaxBytes, ct));
        if (!image.IsValid) throw new InvalidDataException("Invalid drawing image from the Worker.");
        return image;
    }

    internal async Task<DrawingPlacement> Put(DrawingPlacement placement, DrawingImage? image, CancellationToken ct)
    {
        if (!placement.IsValid) throw new InvalidDataException("Invalid drawing placement.");
        var payload = new
        {
            placement.Surface, placement.Level, placement.Pos, placement.Normal, placement.Rot,
            placement.Time, placement.Updated, placement.Up, Image = image?.Encode()
        };
        using var response = await Send(HttpMethod.Put, DrawingPath(placement.Id), payload, ct);
        var accepted = await ReadJson<DrawingPlacement>(response, 4096, ct);
        if (!accepted.IsValid || accepted.Id != placement.Id)
            throw new InvalidDataException("Invalid placement returned by the Worker.");
        return accepted;
    }

    internal async Task Delete(string id, CancellationToken ct)
    {
        using var response = await Send(HttpMethod.Delete, DrawingPath(id), null, ct);
        response.EnsureSuccessStatusCode();
    }

    internal async Task<(DrawingImage Image, long Updated)?> ReadPaper(CancellationToken ct)
    {
        using var response = await Send(HttpMethod.Get, "paper", null, ct);
        if (response.StatusCode == HttpStatusCode.NotFound) return null;
        var paper = await ReadJson<PaperRecord>(response, DrawingImage.MaxDataUrl + 512, ct);
        if (paper.Image == null || !ValidTimestamp(paper.Updated)) throw new InvalidDataException("Invalid shared paper.");
        return (DrawingImage.Parse(paper.Image), paper.Updated);
    }

    internal async Task<long> PutPaper(DrawingImage image, long updated, CancellationToken ct)
    {
        if (!ValidTimestamp(updated)) throw new InvalidDataException("Invalid paper timestamp.");
        using var response = await Send(HttpMethod.Put, "paper", new PaperRecord(image.Encode(), updated), ct);
        var accepted = await ReadJson<PaperRecord>(response, 1024, ct);
        if (!ValidTimestamp(accepted.Updated)) throw new InvalidDataException("Invalid accepted paper timestamp.");
        return accepted.Updated;
    }

    static bool ValidTimestamp(long value) => value is >= 1_000_000_000_000 and <= 10_000_000_000_000;

    static string DrawingPath(string id) => DrawingPlacement.ValidId(id) ? "drawings/" + id :
        throw new ArgumentException("Invalid drawing ID.", nameof(id));

    async Task<HttpResponseMessage> Send(HttpMethod method, string path, object? body, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(method, new Uri(world, path));
        if (body != null) request.Content = JsonContent.Create(body, options: Json);
        return await http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, ct);
    }

    static async Task<T> ReadJson<T>(HttpResponseMessage response, int limit, CancellationToken ct)
    {
        response.EnsureSuccessStatusCode();
        return JsonSerializer.Deserialize<T>(await ReadBytes(response, limit, ct), Json) ??
            throw new InvalidDataException("Missing drawing data.");
    }

    static async Task<byte[]> ReadBytes(HttpResponseMessage response, int limit, CancellationToken ct)
    {
        if (response.Content.Headers.ContentLength > limit) throw new InvalidDataException("Drawing response is too large.");
        using var output = new MemoryStream();
        await using var input = await response.Content.ReadAsStreamAsync(ct);
        byte[] buffer = new byte[8192];
        int count;
        while ((count = await input.ReadAsync(buffer, ct)) != 0)
        {
            if (output.Length + count > limit) throw new InvalidDataException("Drawing response is too large.");
            output.Write(buffer, 0, count);
        }
        return output.ToArray();
    }

    sealed record PaperRecord(string? Image, long Updated);
}
