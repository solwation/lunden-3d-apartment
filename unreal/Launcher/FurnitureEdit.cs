using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;

namespace Lunden.Launcher;

internal sealed record FurnitureMove(string Id, long Base, double[] Pos, double[] Quat,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? Stored = null)
{
    internal static FurnitureMove? FromUnreal(string[] fields)
    {
        if (fields.Length != 9 || !FurnitureLayout.ValidId(fields[0]) ||
            !long.TryParse(fields[1], NumberStyles.None, CultureInfo.InvariantCulture, out long revision) ||
            revision > FurnitureLayout.MaxRevision)
            return null;

        var values = new double[7];
        for (int i = 0; i < values.Length; i++)
        {
            double limit = i < 3 ? 10_000 : 1;
            if (!double.TryParse(fields[i + 2], NumberStyles.Float, CultureInfo.InvariantCulture, out double value) ||
                !double.IsFinite(value) || Math.Abs(value) > limit)
                return null;
            values[i] = value;
        }

        // Inverse of FurniturePose.AppendUnrealRow: centimetres to metres, with Y and Z
        // exchanged and the quaternion's axial vector reflected back to the web basis.
        double[] position = [values[0] / 100, values[2] / 100, values[1] / 100];
        double[] rotation = [-values[3], -values[5], -values[4], values[6]];
        if (Math.Abs(rotation.Sum(value => value * value) - 1) > 0.001)
            return null;
        return new FurnitureMove(fields[0], revision, position, rotation);
    }

    // #2647: a group (a TV bench with the TV on it) is one operation, like src/rearrange.js confirm's `moves`.
    internal const int MaxGroup = 32;

    internal static FurnitureMove[]? ManyFromUnreal(string[] fields)
    {
        if (fields.Length == 0 || fields.Length % 9 != 0 || fields.Length / 9 > MaxGroup)
            return null;
        var moves = new FurnitureMove[fields.Length / 9];
        var ids = new HashSet<string>(StringComparer.Ordinal);
        for (int i = 0; i < moves.Length; i++)
        {
            if (FromUnreal(fields[(i * 9)..(i * 9 + 9)]) is not { } move || !ids.Add(move.Id))
                return null;
            moves[i] = move;
        }
        return moves;
    }
}

internal sealed record FurnitureMaterialEdit(string Id, string Surface, string Choice, long Base)
{
    internal static FurnitureMaterialEdit? FromWire(string[] fields)
    {
        if (fields.Length != 4 || !FurnitureLayout.ValidId(fields[0]) ||
            !FurnitureLayout.ValidMaterialKey(fields[1]) || !FurnitureLayout.ValidChoice(fields[0], fields[1], fields[2]) ||
            !long.TryParse(fields[3], NumberStyles.None, CultureInfo.InvariantCulture, out long revision) ||
            revision > FurnitureLayout.MaxRevision)
            return null;
        return new FurnitureMaterialEdit(fields[0], fields[1], fields[2], revision);
    }

    /// <summary>#3496: everything Konfigurera changed on one piece (src/rearrange.js configPatch), each with its own revision.</summary>
    internal static FurnitureMaterialEdit[]? ManyFromWire(string[] fields)
    {
        if (fields.Length == 0 || fields.Length % 4 != 0 || fields.Length / 4 > FurnitureMove.MaxGroup) return null;
        var edits = new FurnitureMaterialEdit[fields.Length / 4];
        for (int i = 0; i < edits.Length; i++)
        {
            if (FromWire(fields[(i * 4)..(i * 4 + 4)]) is not { } edit || edits.Take(i).Any(other => (other.Id, other.Surface) == (edit.Id, edit.Surface)))
                return null;
            edits[i] = edit;
        }
        return edits;
    }

    /// <summary>"reshape": the number of choices, the choices, then the moves: a piece put down in the form it was configured to.</summary>
    internal static (FurnitureMaterialEdit[] Materials, FurnitureMove[] Moves)? WithMoves(string[] fields)
    {
        if (!int.TryParse(fields[0], NumberStyles.None, CultureInfo.InvariantCulture, out int count) || count is 0 or > FurnitureMove.MaxGroup || fields.Length <= 1 + count * 4 ||
            ManyFromWire(fields[1..(1 + count * 4)]) is not { } materials || FurnitureMove.ManyFromUnreal(fields[(1 + count * 4)..]) is not { } moves)
            return null;
        return (materials, moves);
    }
}

internal sealed record FurnitureEdit(string Token, string Verb, string Argument)
{
    internal static FurnitureEdit? Parse(string packet)
    {
        var fields = packet.Split('\t', 4);
        if (fields.Length < 3 || fields[0] != "furniture-edit" ||
            fields[1].Length > 36 ||
            !(Guid.TryParseExact(fields[1], "N", out _) || Guid.TryParseExact(fields[1], "D", out _)))
            return null;
        string argument = fields.Length == 4 ? fields[3] : "";
        return new FurnitureEdit(fields[1], fields[2], argument);
    }
}

internal sealed record FurnitureCredential(int Version, string Digest)
{
    // Public, versioned game mechanic from src/privatecodes.js. The launcher never
    // persists the typed code or sends it to the room chat.
    const string Frame = "lunden/private-layout/v1\0";
    const string DigestV1 = "fafc1c9031ca1709b37efc55d70c1ed185a33160adf2ff350b5aff93164d829c";

    internal static FurnitureCredential? FromCode(string input)
    {
        var code = input.Trim();
        if (code.Length is 0 or > 256)
            return null;
        var digest = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(Frame + code)));
        return digest == DigestV1 ? new FurnitureCredential(1, digest) : null;
    }
}
