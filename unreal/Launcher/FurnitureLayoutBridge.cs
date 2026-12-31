using System.Globalization;
using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// The signed stock game reads Unreal string tables and leaves HTTP to the launcher.
// Layout reads must never delay another player's movement packets.
internal sealed class FurnitureLayoutBridge(string directory, CancellationToken stop, HttpClient? client = null,
    Uri? endpoint = null, Func<string, FurnitureCredential?>? codeCheck = null)
{
    const string SnapshotFile = "furniture.csv";
    const string MaterialsFile = "furniture-materials.csv";
    const string EditFile = "furniture-edit.csv";
    const int PollMilliseconds = 3000; // src/config.js REARRANGE.poll
    static readonly Uri Furniture = new("https://lunden-l1007.olw.workers.dev/furniture");
    static readonly HttpClient Client = new()
    {
        Timeout = TimeSpan.FromSeconds(5),
        MaxResponseContentBufferSize = 1024 * 1024
    };

    static readonly JsonSerializerOptions Wire = new(JsonSerializerDefaults.Web);
    static readonly UTF8Encoding CsvEncoding = new(encoderShouldEmitUTF8Identifier: true);
    FurnitureCredential? credential;
    long nextRefresh;
    long revision = -1;
    string? lastPacket;
    string? lastMaterials;
    int materialVersion;
    Task pending = Task.CompletedTask;
    Task editing = Task.CompletedTask;

    internal Task Refresh()
    {
        if (stop.IsCancellationRequested || !pending.IsCompleted) return pending;
        long now = Environment.TickCount64;
        if (now < nextRefresh) return pending;
        nextRefresh = now + PollMilliseconds;
        return pending = ReadSnapshot();
    }

    internal Task OfferEdit(string packet)
    {
        if (stop.IsCancellationRequested || !editing.IsCompleted || FurnitureEdit.Parse(packet) is not { } edit)
            return editing;
        // #3496: Konfigurera's options are worked out here and wait for no server
        if (edit.Verb == "form") return editing = Answer(edit, Form(edit.Argument.Split('\t')));
        // The game allows one confirmed operation at a time. Queue it after an active
        // read without pausing the player's presence exchange or starting a competing read.
        return pending = editing = EditAfter(pending, edit);
    }

    async Task ReadSnapshot()
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, endpoint ?? Furniture);
            request.Headers.CacheControl = new() { NoCache = true, NoStore = true };
            using var response = await (client ?? Client).SendAsync(request, stop);
            response.EnsureSuccessStatusCode();
            await ApplySnapshot(await ReadJson(response));
        }
        catch (Exception failure) when (ExchangeFailed(failure))
        {
            // Keep the last accepted snapshot through an outage or failed file exchange.
        }
    }

    async Task EditAfter(Task before, FurnitureEdit edit)
    {
        await before;
        string result;
        try
        {
            result = await Edit(edit);
        }
        catch (Exception failure) when (ExchangeFailed(failure))
        {
            result = "retry";
        }
        await Answer(edit, result);
    }

    static string Form(string[] fields) => fields.Length == 4 && int.TryParse(fields[3], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out int steps) &&
        Math.Abs(steps) <= 1000 && FurnitureShape.Web.FormAnswer(fields[0], fields[1], fields[2], steps) is { } answer ? "form\n" + answer : "invalid";

    async Task Answer(FurnitureEdit edit, string result)
    {
        try
        {
            await WriteTable(EditFile, edit.Token + "\t" + result);
        }
        catch (Exception failure) when (failure is IOException or UnauthorizedAccessException or OperationCanceledException)
        {
            // The game times out and refreshes the accepted state. Do not send the move again.
        }
    }

    async Task<string> Edit(FurnitureEdit edit)
    {
        if (edit.Verb == "unlock")
        {
            credential = (codeCheck ?? FurnitureCredential.FromCode)(edit.Argument);
            return credential != null ? "unlocked" : "denied";
        }
        if (edit.Verb == "lock" && edit.Argument.Length == 0)
        {
            credential = null;
            return "locked";
        }
        if (credential == null)
            return "denied";

        var fields = edit.Argument.Split('\t');
        JsonContent content;
        if (edit.Verb is "move" or "store" && FurnitureMove.ManyFromUnreal(fields) is { } moves)
        {
            // #3485: "store" puts the group in Förrådet, a later "move" takes it out (src/rearrange.js store, confirm)
            if (edit.Verb == "store") moves = Array.ConvertAll(moves, move => move with { Stored = true });
            content = JsonContent.Create(new { credential, moves }, options: Wire);
        }
        else if (edit.Verb == "material" && FurnitureMaterialEdit.ManyFromWire(fields) is { } materials)
        {
            if (materialVersion != 1) return "retry";
            content = JsonContent.Create(new { credential, materials }, options: Wire);
        }
        else if (edit.Verb == "reshape" && FurnitureMaterialEdit.WithMoves(fields) is { } both)
        {
            if (materialVersion != 1) return "retry";
            content = JsonContent.Create(new { credential, moves = both.Moves, materials = both.Materials }, options: Wire);
        }
        else return "invalid";

        using var request = new HttpRequestMessage(HttpMethod.Put, endpoint ?? Furniture) { Content = content };
        using var response = await (client ?? Client).SendAsync(request, stop);
        if (response.StatusCode is HttpStatusCode.Forbidden or HttpStatusCode.Unauthorized)
        {
            credential = null;
            return "denied";
        }
        if (response.StatusCode is HttpStatusCode.Conflict or HttpStatusCode.Gone)
        {
            var conflict = await ReadJson(response);
            if (conflict.TryGetProperty("state", out var state))
                await ApplySnapshot(state);
            nextRefresh = Environment.TickCount64;
            return "conflict";
        }
        if (response.StatusCode is HttpStatusCode.BadRequest or HttpStatusCode.RequestEntityTooLarge)
            return "invalid";
        response.EnsureSuccessStatusCode();

        await ApplySnapshot(await ReadJson(response));
        return "applied";
    }

    async Task<JsonElement> ReadJson(HttpResponseMessage response)
    {
        await using var stream = await response.Content.ReadAsStreamAsync(stop);
        using var json = await JsonDocument.ParseAsync(stream, cancellationToken: stop);
        if (json.RootElement.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("Ogiltig planlösning.");
        return json.RootElement.Clone();
    }

    async Task ApplySnapshot(JsonElement state)
    {
        var snapshot = FurnitureLayout.Parse(state);
        if (snapshot.Revision < revision) return;
        string packet = snapshot.UnrealPacket();
        if (packet != lastPacket)
        {
            await WriteTable(SnapshotFile, packet);
            lastPacket = packet;
        }
        if (snapshot.MaterialVersion == 1)
        {
            string materials = snapshot.UnrealMaterials();
            if (materials != lastMaterials)
            {
                await WriteTable(MaterialsFile, materials);
                lastMaterials = materials;
            }
        }
        materialVersion = snapshot.MaterialVersion;
        revision = snapshot.Revision;
    }

    async Task WriteTable(string name, string packet)
    {
        string output = Path.Combine(directory, name);
        await SharedFile.WriteAtomic(output, CsvEncoding.GetPreamble().Concat(CsvEncoding.GetBytes(PresencePacket.Write(packet))).ToArray(), stop); // #3093
    }

    static bool ExchangeFailed(Exception failure) => failure is HttpRequestException or JsonException or
        InvalidDataException or IOException or UnauthorizedAccessException or OperationCanceledException;

    internal async Task Close()
    {
        await pending;
        foreach (string name in new[] { SnapshotFile, MaterialsFile, EditFile })
        {
            File.Delete(Path.Combine(directory, name));
            File.Delete(Path.Combine(directory, name + ".tmp"));
        }
    }
}
