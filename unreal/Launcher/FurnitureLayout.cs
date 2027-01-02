using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

internal sealed record FurniturePose(string Id, long Revision, double[] Position, double[] Rotation, bool Stored = false)
{
    // The map imports the web's X/east, Z/south, Y/up basis in centimetres. Swapping the
    // last two axes reflects the basis, so the quaternion's axial vector also changes sign.
    internal void AppendUnrealRow(StringBuilder table)
    {
        double[] transform = [
            100 * Position[0], 100 * Position[2], 100 * Position[1],
            -Rotation[0], -Rotation[2], -Rotation[1], Rotation[3]
        ];
        table.Append('\n').Append(Id).Append('\t').Append(Revision.ToString(CultureInfo.InvariantCulture));
        foreach (double value in transform)
            table.Append('\t').Append(value.ToString("R", CultureInfo.InvariantCulture));
        if (Stored) table.Append("\t1"); // in Förrådet (#3481, #3485): the pose is where it last stood
    }
}

internal sealed record FurnitureMaterial(string Id, string Surface, string Choice, long Revision);

internal sealed record FurnitureLayout(long Revision, FurniturePose[] Pieces, int MaterialVersion,
    FurnitureMaterial[] Materials)
{
    internal const long MaxRevision = 9_007_199_254_740_991;

    // Same ID and numeric bounds as cloudflare/layout.js. The server may retain old IDs
    // after a furniture model moves. Unreal only applies rows to matching webId actor tags.
    internal static bool ValidId(string id) =>
        id.Length is >= 3 and <= 102 && id.StartsWith("f-", StringComparison.Ordinal) &&
        id.AsSpan(2).IndexOfAnyExcept("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-") == -1;

    internal static bool ValidMaterialKey(string key) =>
        key.Length is > 0 and <= 100 &&
        key.AsSpan().IndexOfAnyExcept("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-") == -1;

    // A surface's material, or a piece's shape: a word of the same kind or a code like "width=2.6;chaise=left" (#3496)
    internal static bool ValidChoice(string id, string surface, string choice) =>
        ValidMaterialKey(choice) || surface == "variant" && FurnitureShape.Web.Valid(id, choice);

    static bool TryRevision(JsonElement element, out long revision)
    {
        revision = 0;
        return element.ValueKind == JsonValueKind.Object &&
            element.TryGetProperty("revision", out var value) && value.ValueKind == JsonValueKind.Number &&
            value.TryGetInt64(out revision) && revision is >= 0 and <= MaxRevision;
    }

    static double[]? Vector(JsonElement element, string property, int size, double limit)
    {
        if (!element.TryGetProperty(property, out var array) || array.ValueKind != JsonValueKind.Array ||
            array.GetArrayLength() != size) return null;
        var result = new double[size];
        int index = 0;
        foreach (var value in array.EnumerateArray())
        {
            if (value.ValueKind != JsonValueKind.Number || !value.TryGetDouble(out double component) ||
                !double.IsFinite(component) || Math.Abs(component) > limit) return null;
            result[index++] = component;
        }
        return result;
    }

    internal static FurnitureLayout Parse(JsonElement state)
    {
        if (!TryRevision(state, out long revision) || !state.TryGetProperty("pieces", out var pieces) ||
            pieces.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("Ogiltig planlösning.");
        var poses = new List<FurniturePose>();
        var ids = new HashSet<string>(StringComparer.Ordinal);
        foreach (var entry in pieces.EnumerateObject())
        {
            if (ids.Count >= 1000 || !ids.Add(entry.Name))
                throw new InvalidDataException("Ogiltig lista över möbler.");
            if (!ValidId(entry.Name) || !TryRevision(entry.Value, out long pieceRevision) ||
                pieceRevision == 0 || pieceRevision > revision) continue;
            var position = Vector(entry.Value, "pos", 3, 100);
            var rotation = Vector(entry.Value, "quat", 4, 1);
            if (position == null || rotation == null || Math.Abs(rotation.Sum(value => value * value) - 1) > 0.001)
                continue;
            poses.Add(new FurniturePose(entry.Name, pieceRevision, position, rotation,
                entry.Value.TryGetProperty("stored", out var stored) && stored.ValueKind == JsonValueKind.True));
        }
        int materialVersion = state.TryGetProperty("materialVersion", out var version) &&
            version.ValueKind == JsonValueKind.Number && version.TryGetInt32(out int value) ? value : 0;
        var materials = new List<FurnitureMaterial>();
        if (materialVersion == 1 && state.TryGetProperty("materials", out var surfaces) &&
            surfaces.ValueKind == JsonValueKind.Object)
        {
            foreach (var piece in surfaces.EnumerateObject())
            {
                if (!ValidId(piece.Name) || piece.Value.ValueKind != JsonValueKind.Object) continue;
                foreach (var surface in piece.Value.EnumerateObject())
                {
                    if (!ValidMaterialKey(surface.Name) || !TryRevision(surface.Value, out long edited) ||
                        edited == 0 || edited > revision || !surface.Value.TryGetProperty("choice", out var choice) ||
                        choice.ValueKind != JsonValueKind.String || choice.GetString() is not { } key || !ValidChoice(piece.Name, surface.Name, key))
                        continue;
                    materials.Add(new FurnitureMaterial(piece.Name, surface.Name, key, edited));
                }
            }
        }
        return new FurnitureLayout(revision, poses.ToArray(), materialVersion, materials.ToArray());
    }

    internal string UnrealPacket()
    {
        var table = new StringBuilder(Revision.ToString(CultureInfo.InvariantCulture));
        var pieces = StoragePile.Web.WithFirstStored(Pieces);
        foreach (var piece in pieces.OrderBy(piece => piece.Id, StringComparer.Ordinal))
            piece.AppendUnrealRow(table);
        StoragePile.Web.AppendUnrealRows(table, pieces); // #3485: the heap in the basement
        return table.ToString();
    }

    internal string UnrealMaterials()
    {
        var table = new StringBuilder(MaterialVersion.ToString(CultureInfo.InvariantCulture));
        foreach (var row in Materials.Where(row => row.Surface == "variant").OrderBy(row => row.Id, StringComparer.Ordinal))
            if (FurnitureShape.Web.UnrealRow(row.Id, row.Choice) is { } shape) table.Append('\n').Append(shape); // #3496: before the choice that shows it
        foreach (var row in Materials.OrderBy(row => row.Id, StringComparer.Ordinal).ThenBy(row => row.Surface, StringComparer.Ordinal))
            table.Append('\n').Append(row.Id).Append('\t').Append(row.Surface).Append('\t').Append(row.Choice)
                .Append('\t').Append(row.Revision.ToString(CultureInfo.InvariantCulture));
        return table.ToString();
    }
}
