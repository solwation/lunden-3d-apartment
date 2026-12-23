using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// One change the game asked for: the bridge packet and, for a new drawing or the desk sheet, its picture (a data URL).
internal sealed record DrawingChange(string Packet, string? Image)
{
    internal string Verb => Packet.Split('\t', 2)[0];
    internal string Argument => Packet.Split('\t', 2) is [_, var argument] ? argument : "";
}

// #2340: local first, as the web keeps its drawings in IndexedDB and its unsent changes in localStorage
// (src/posters.js, src/cloud.js). Per shared world, under userData/Drawings/Local: `outbox` holds the changes the
// Worker has not taken yet (sent again at the next start), and the mirror holds what was last up on the walls and on
// the desk, so it is shown while the Worker cannot be reached. Only the bridge's exchange loop uses it.
internal sealed class DrawingLocal
{
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    sealed record Mirror(List<DrawingPlacement> Drawings, long PaperUpdated);

    readonly string root, outbox, images;
    Mirror mirror = new([], 0);
    long sequence;

    internal DrawingLocal(string userData, Uri world)
    {
        string key = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(world.AbsoluteUri)))[..16];
        root = Path.Combine(userData, "Drawings", "Local", key);
        outbox = Path.Combine(root, "outbox");
        images = Path.Combine(root, "images");
        Directory.CreateDirectory(outbox);
        Directory.CreateDirectory(images);
        try
        {
            var saved = JsonSerializer.Deserialize<Mirror>(File.ReadAllBytes(MirrorFile), Json);
            if (saved?.Drawings != null) mirror = saved with { Drawings = saved.Drawings.Where(row => row?.IsValid == true).ToList() };
        }
        catch (Exception failure) when (failure is IOException or JsonException or UnauthorizedAccessException) { }
    }

    string MirrorFile => Path.Combine(root, "mirror.json");
    string PaperFile => Path.Combine(root, "paper.bin");
    string ImageFile(string id) => Path.Combine(images, id + ".bin");

    internal bool IsEmpty => mirror.Drawings.Count == 0 && mirror.PaperUpdated == 0;
    internal DrawingPlacement[] Drawings => mirror.Drawings.ToArray();
    internal long PaperUpdated => mirror.PaperUpdated;

    /// <summary>Keeps a change until the Worker has answered it, and shows it in the mirror at once.</summary>
    internal string Keep(DrawingChange change)
    {
        string name = string.Create(CultureInfo.InvariantCulture, $"{DateTime.UtcNow.Ticks:D19}-{++sequence:D6}.json");
        string file = Path.Combine(outbox, name);
        SharedFile.WriteAtomicSync(file, JsonSerializer.SerializeToUtf8Bytes(change, Json));
        Apply(change);
        return file;
    }

    internal void Sent(string file) => File.Delete(file);

    /// <summary>The changes not yet answered, oldest first.</summary>
    internal List<(string File, DrawingChange Change)> Pending()
    {
        var pending = new List<(string, DrawingChange)>();
        foreach (string file in Directory.EnumerateFiles(outbox, "*.json").Order(StringComparer.Ordinal))
        {
            try
            {
                var change = JsonSerializer.Deserialize<DrawingChange>(File.ReadAllBytes(file), Json);
                if (change?.Packet != null) pending.Add((file, change));
            }
            catch (JsonException) { File.Delete(file); }
        }
        return pending;
    }

    internal static DrawingPlacement? Placement(DrawingChange change)
    {
        if (change.Verb != "put") return null;
        try
        {
            var placement = JsonSerializer.Deserialize<DrawingPlacement>(change.Argument, Json);
            return placement?.IsValid == true ? placement : null;
        }
        catch (JsonException) { return null; }
    }

    void Apply(DrawingChange change)
    {
        if (Placement(change) is { } placement)
        {
            var old = mirror.Drawings.Find(row => row.Id == placement.Id);
            if (old != null && old.Updated > placement.Updated) return;
            if (change.Image != null) Write(ImageFile(placement.Id), DrawingImage.Parse(change.Image));
            else if (!File.Exists(ImageFile(placement.Id))) return; // nothing to show it with
            mirror.Drawings.RemoveAll(row => row.Id == placement.Id);
            mirror.Drawings.Add(placement);
        }
        else if (change.Verb == "delete" && DrawingPlacement.ValidId(change.Argument))
        {
            mirror.Drawings.RemoveAll(row => row.Id == change.Argument);
            File.Delete(ImageFile(change.Argument));
        }
        else if (change.Verb == "put-paper" && change.Image != null &&
            long.TryParse(change.Argument, NumberStyles.None, CultureInfo.InvariantCulture, out long updated))
        {
            KeepPaper(DrawingImage.Parse(change.Image), updated);
            return;
        }
        else return;
        Save();
    }

    internal DrawingImage? Image(string id) => DrawingPlacement.ValidId(id) ? Read(ImageFile(id)) : null;

    internal DrawingImage? Paper() => mirror.PaperUpdated == 0 ? null : Read(PaperFile);

    internal void KeepPaper(DrawingImage image, long updated)
    {
        if (updated <= mirror.PaperUpdated) return;
        Write(PaperFile, image);
        mirror = mirror with { PaperUpdated = updated };
        Save();
    }

    /// <summary>The walls as the Worker and the outbox have them; `picture` gives a row's image when the game has it
    /// cached. A row still waiting for its picture keeps what the mirror had.</summary>
    internal void Keep(IReadOnlyList<DrawingPlacement> rows, Func<DrawingPlacement, DrawingImage?> picture)
    {
        var kept = new List<DrawingPlacement>();
        foreach (var row in rows)
        {
            var old = mirror.Drawings.Find(saved => saved.Id == row.Id);
            if (old != null && old.Time == row.Time && File.Exists(ImageFile(row.Id))) kept.Add(row);
            else if (picture(row) is { } image) { Write(ImageFile(row.Id), image); kept.Add(row); }
        }
        foreach (var gone in mirror.Drawings.Where(old => rows.All(row => row.Id != old.Id))) File.Delete(ImageFile(gone.Id));
        if (kept.Count == mirror.Drawings.Count && kept.Zip(mirror.Drawings).All(pair =>
            pair.First.Id == pair.Second.Id && pair.First.Updated == pair.Second.Updated &&
            pair.First.Revision == pair.Second.Revision)) return;
        mirror = mirror with { Drawings = kept };
        Save();
    }

    void Save() => SharedFile.WriteAtomicSync(MirrorFile, JsonSerializer.SerializeToUtf8Bytes(mirror, Json));

    static void Write(string file, DrawingImage image) => SharedFile.WriteAtomicSync(file, image.Bytes);

    static DrawingImage? Read(string file)
    {
        if (!File.Exists(file)) return null;
        byte[] bytes = File.ReadAllBytes(file);
        var image = new DrawingImage(bytes is [255, 216, 255, ..] ? "image/jpeg" : "image/png", bytes);
        return image.FitsViewer() ? image : null;
    }
}
