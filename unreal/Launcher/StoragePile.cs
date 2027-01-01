using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// #3485: the heap of what is in Förrådet, in our cage in the basement: src/storagepile.js heap() step by step, so every
// player sees the same heap in both versions. The pieces' boxes come from tools/unreal-engine/storage-pile.json
// (storage-pile.cjs); the game (furniture_store.py ShowHeap) only copies the pieces' models to the poses given here.
internal sealed record StoragePile(double[] Tilt, double Sink, StoragePile.Cage Room, StoragePile.Box[] Pieces)
{
    internal sealed record Cage(double X0, double X1, double Z0, double Z1, double Floor, double Top);
    internal sealed record Box(string Id, double[] Size, double[] Centre, bool Rolled = false, Home? Stored = null);
    internal sealed record Home(double[] Position, double[] Quaternion);
    internal readonly record struct Turn(double X, double Y, double Z, double W)
    {
        internal static Turn About(double x, double y, double z, double angle) =>
            new(x * Math.Sin(angle / 2), y * Math.Sin(angle / 2), z * Math.Sin(angle / 2), Math.Cos(angle / 2));
        public static Turn operator *(Turn a, Turn b) => new(
            a.X * b.W + a.W * b.X + a.Y * b.Z - a.Z * b.Y, a.Y * b.W + a.W * b.Y + a.Z * b.X - a.X * b.Z,
            a.Z * b.W + a.W * b.Z + a.X * b.Y - a.Y * b.X, a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z);
        internal (double X, double Y, double Z) Apply(double x, double y, double z)
        {
            double tx = 2 * (Y * z - Z * y), ty = 2 * (Z * x - X * z), tz = 2 * (X * y - Y * x);
            return (x + W * tx + Y * tz - Z * ty, y + W * ty + Z * tx - X * tz, z + W * tz + X * ty - Y * tx);
        }
    }
    internal sealed record Lie(Box Piece, double X, double Y, double Z, Turn Rotation, double Scale);

    internal static readonly StoragePile Web = Load();

    static StoragePile Load()
    {
        using var source = typeof(StoragePile).Assembly.GetManifestResourceStream("Lunden.storage-pile.json")!;
        return JsonSerializer.Deserialize<StoragePile>(source, new JsonSerializerOptions(JsonSerializerDefaults.Web))!;
    }

    // hash() and random(): FNV-1a over the id's UTF-16 units, then the 16807 generator
    static Func<double> Dice(string id)
    {
        uint hash = 2166136261;
        foreach (char unit in id) hash = unchecked((hash ^ unit) * 16777619);
        long seed = hash % 2147483646 + 1;
        return () => (seed = seed * 16807 % 2147483647) / 2147483647d;
    }

    /// <summary>What is put away, oldest first (src/rearrange.js storedPieces reversed: revision, then the web's names backwards).</summary>
    internal Box[] InOrder(IEnumerable<FurniturePose> pieces)
    {
        var stored = pieces.Where(piece => piece.Stored).ToDictionary(piece => piece.Id, piece => piece.Revision);
        return Pieces.Select((box, place) => (box, place)).Where(row => stored.ContainsKey(row.box.Id))
            .OrderBy(row => stored[row.box.Id]).ThenByDescending(row => row.place).Select(row => row.box).ToArray();
    }

    /// <summary>The layout's pieces and, without an entry of their own, those that lie in Förrådet from the start (#3543; `stored` in
    /// src/config.js FURNITURE). Revision 1: the game applies only what is newer than 0, and any write of theirs is newer.</summary>
    internal FurniturePose[] WithFirstStored(FurniturePose[] pieces)
    {
        var known = pieces.Select(piece => piece.Id).ToHashSet(StringComparer.Ordinal);
        return [.. pieces, .. Pieces.Where(box => box.Stored != null && !known.Contains(box.Id))
            .Select(box => new FurniturePose(box.Id, 1, box.Stored!.Position, box.Stored.Quaternion, true))];
    }

    internal Lie[] Heap(IEnumerable<Box> items)
    {
        const double cell = 0.1;
        double width = Room.X1 - Room.X0, depth = Room.Z1 - Room.Z0, height = Room.Top - Room.Floor;
        int nx = (int)Math.Ceiling(width / cell), nz = (int)Math.Ceiling(depth / cell);
        var high = new float[nx * nz];
        double Under(double cx, double cz, double ex, double ez, double? set = null)
        {
            double top = 0;
            for (int i = Math.Max(0, (int)Math.Floor((cx - ex * 0.35) / cell)); i <= Math.Min(nx - 1, (int)Math.Floor((cx + ex * 0.35) / cell)); i++)
                for (int k = Math.Max(0, (int)Math.Floor((cz - ez * 0.35) / cell)); k <= Math.Min(nz - 1, (int)Math.Floor((cz + ez * 0.35) / cell)); k++)
                    if (set is { } y) high[i * nz + k] = (float)Math.Max(high[i * nz + k], y);
                    else top = Math.Max(top, high[i * nz + k]);
            return top;
        }
        var heap = new List<Lie>();
        foreach (var item in items)
        {
            var roll = Dice(item.Id);
            roll(); roll();
            Turn turn = default;
            double ex = 0, ey = 0, ez = 0, scale = double.NegativeInfinity;
            for (int k = 0; k < 9; k++)
            {
                var (lieX, lieZ) = (int)Math.Floor(roll() * 4) switch { 0 => (0d, 0d), 1 => (Math.PI / 2, 0d), 2 => (0d, Math.PI / 2), _ => (Math.PI, 0d) };
                double tilt = Tilt[0] + roll() * (Tilt[1] - Tilt[0]);
                if (roll() < 0.5) tilt = -tilt;
                double round = roll() * Math.PI * 2;
                var q = Turn.About(0, 1, 0, round) * Turn.About(Math.Cos(round), 0, Math.Sin(round), tilt)
                    * (Turn.About(1, 0, 0, lieX) * Turn.About(0, 0, 1, lieZ));
                double x = 0, y = 0, z = 0;
                for (int i = 0; i < 4; i++)
                {
                    var c = q.Apply(item.Size[0] * ((i & 1) != 0 ? 1 : -1), item.Size[1] * ((i & 2) != 0 ? 1 : -1), item.Size[2]);
                    (x, y, z) = (Math.Max(x, Math.Abs(c.X)), Math.Max(y, Math.Abs(c.Y)), Math.Max(z, Math.Abs(c.Z)));
                }
                double fits = Math.Min(Math.Min(1, width / x), Math.Min(depth / z, height / y));
                if (k == 0 || fits > scale + 0.001) (turn, scale, ex, ey, ez) = (q, fits, x * fits, y * fits, z * fits);
            }
            double atX = 0, atZ = 0, floor = double.PositiveInfinity;
            for (int k = 0; k < 10; k++)
            {
                double x = ex / 2 + roll() * (width - ex), z = ez / 2 + roll() * (depth - ez), y = Under(x, z, ex, ez);
                if (y < floor) (atX, atZ, floor) = (x, z, y);
            }
            double bottom = Math.Min(Math.Max(0, floor - Sink * ey), height - ey);
            Under(atX, atZ, ex, ez, bottom + ey * 0.8);
            heap.Add(new Lie(item, Room.X0 + atX, Room.Floor + bottom + ey / 2, Room.Z0 + atZ, turn, scale));
        }
        return heap.ToArray();
    }

    /// <summary>One line per piece in the heap: heap, id, the model's origin (cm), its rotation, scale, and a rolled-up rug's length and radius (cm; else 0).</summary>
    internal void AppendUnrealRows(StringBuilder table, IEnumerable<FurniturePose> pieces)
    {
        foreach (var lie in Heap(InOrder(pieces)))
        {
            // the heap places the middle of the box; the game moves the model by its own origin
            var c = lie.Piece.Rolled ? default : lie.Rotation.Apply(lie.Piece.Centre[0] * lie.Scale, lie.Piece.Centre[1] * lie.Scale, lie.Piece.Centre[2] * lie.Scale);
            var size = lie.Piece.Size;
            double[] row = [
                100 * (lie.X - c.X), 100 * (lie.Z - c.Z), 100 * (lie.Y - c.Y), // the axes as FurniturePose.AppendUnrealRow
                -lie.Rotation.X, -lie.Rotation.Z, -lie.Rotation.Y, lie.Rotation.W, lie.Scale,
                lie.Piece.Rolled ? 100 * size[0] : 0, lie.Piece.Rolled ? 50 * size[1] : 0
            ];
            table.Append("\nheap\t").Append(lie.Piece.Id);
            foreach (double value in row) table.Append('\t').Append(Math.Round(value, 5).ToString("0.#####", CultureInfo.InvariantCulture));
        }
    }
}
