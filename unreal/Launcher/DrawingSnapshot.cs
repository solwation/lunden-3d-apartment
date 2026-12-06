using System.Globalization;
using System.Numerics;

namespace Lunden.Launcher;

// Web posters store metres in Y-up coordinates. The stock mesh uses Unreal centimetres and
// local X for image right, local -Y for image top, and local Z facing out of the picture.
// A fridge or freezer poster (#2638) keeps the door's own frame (src/posters.js tape): the same
// conversion gives the pose relative to the door, which the game attaches to that door's pivot.
// The row ends with the surface and the poster's `time`, the seed of the web's tape strips.
internal static class DrawingPose
{
    internal static string? ToWire(DrawingPlacement placement, string image)
    {
        if (placement.Surface is not ("wall" or "fridge" or "freezer")) return null;
        Vector3 normal = Vector(placement.Normal);
        if (normal.LengthSquared() < .000001f) return null;
        normal = Vector3.Normalize(normal);
        Vector3 reference = placement.Up != null && Math.Abs(normal.Y) > .5f ?
            Vector(placement.Up) : Vector3.UnitY;
        Vector3 right = Vector3.Cross(reference, normal);
        if (right.LengthSquared() < .000001f) return null;
        right = Vector3.Normalize(right);
        Vector3 up = Vector3.Cross(normal, right);
        right = right * (float)Math.Cos(placement.Rot) + up * (float)Math.Sin(placement.Rot);
        Vector3 position = Unreal(Vector(placement.Pos)) * 100;
        right = Unreal(right);
        normal = Unreal(normal);
        return string.Join('\t', placement.Id, image, Wire(position), Wire(right), Wire(normal),
            placement.Updated.ToString(CultureInfo.InvariantCulture),
            placement.Revision.GetValueOrDefault().ToString(CultureInfo.InvariantCulture), placement.Surface,
            placement.Time.ToString(CultureInfo.InvariantCulture));
    }

    static Vector3 Vector(double[] source) => new((float)source[0], (float)source[1], (float)source[2]);
    static Vector3 Unreal(Vector3 vector) => new(vector.X, vector.Z, vector.Y);

    static string Wire(Vector3 vector) =>
        FormattableString.Invariant($"{vector.X:R}\t{vector.Y:R}\t{vector.Z:R}");
}

internal sealed class DrawingSnapshot(string directory, DrawingCloud service)
{
    sealed record CachedImage(DrawingPlacement Placement, string Name);
    const int ImagesPerPoll = 8;
    readonly Dictionary<string, CachedImage> images = new(StringComparer.Ordinal);
    readonly Dictionary<string, DrawingPlacement> rejected = new(StringComparer.Ordinal);
    int fetchOffset;

    internal async Task<string> Poll(CancellationToken ct)
    {
        var rows = (await service.List(ct)).Where(row => DrawingPose.ToWire(row, "") != null).ToArray();
        // UGC records can arrive back under an old ID after a removal or expiry. A normal move
        // increments its revision and keeps the image, while a new record can start at one again.
        var missing = rows.Where(row => (!rejected.TryGetValue(row.Id, out var rejectedRow) ||
            !SameImage(rejectedRow, row)) && (!images.TryGetValue(row.Id, out var saved) ||
            !SameImage(saved.Placement, row) || !File.Exists(Path.Combine(directory, saved.Name)))).ToArray();
        int limit = Math.Min(ImagesPerPoll, missing.Length);
        var fetched = await Task.WhenAll(Enumerable.Range(0, limit).Select(async i =>
        {
            var row = missing[(i + fetchOffset) % missing.Length];
            try { return (Row: row, Image: await service.ReadImage(row.Id, ct), Rejected: false); }
            catch (InvalidDataException) { return (Row: row, Image: (DrawingImage?)null, Rejected: true); }
        }));
        fetchOffset = missing.Length > limit ? (fetchOffset + limit) % missing.Length : 0;
        foreach (var reply in fetched)
        {
            var row = reply.Row;
            if (reply.Rejected || (reply.Image != null && !reply.Image.FitsViewer()))
            {
                rejected[row.Id] = row;
                Forget(row.Id);
                continue;
            }
            if (reply.Image == null) continue;
            rejected.Remove(row.Id);
            string name = $"drawing-cache-{row.Id}-{row.Updated}" + (reply.Image.MediaType == "image/png" ? ".png" : ".jpg");
            string filename = Path.Combine(directory, name);
            await File.WriteAllBytesAsync(filename + ".tmp", reply.Image.Bytes, ct);
            File.Move(filename + ".tmp", filename, true);
            Forget(row.Id, except: name);
            images[row.Id] = new(row, name);
        }
        var active = rows.Select(row => row.Id).ToHashSet(StringComparer.Ordinal);
        foreach (string id in images.Keys.Where(id => !active.Contains(id)).ToArray()) Forget(id);
        foreach (string id in rejected.Keys.Where(id => !active.Contains(id)).ToArray()) rejected.Remove(id);
        var lines = new List<string> { missing.Length > ImagesPerPoll ? "more" : "ok" };
        foreach (var row in rows)
        {
            if (!images.TryGetValue(row.Id, out var saved)) continue;
            bool current = SameImage(saved.Placement, row);
            lines.Add(DrawingPose.ToWire(current ? row : saved.Placement, saved.Name)!);
            if (current) images[row.Id] = saved with { Placement = row };
        }
        return string.Join('\n', lines);
    }

    static bool SameImage(DrawingPlacement previous, DrawingPlacement current) =>
        previous.Time == current.Time && (previous.Updated == current.Updated ||
            (current.Revision ?? 0) > (previous.Revision ?? 0));

    void Forget(string id, string? except = null)
    {
        if (!images.Remove(id, out var saved) || saved.Name == except) return;
        try { File.Delete(Path.Combine(directory, saved.Name)); }
        catch (IOException) { /* Unreal may still be opening the old image. Session cleanup owns it. */ }
    }
}
