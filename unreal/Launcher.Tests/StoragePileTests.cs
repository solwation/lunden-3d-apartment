using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

/// <summary>#3485: the launcher lays Förrådet's heap where the web does (storage-pile.json "samples": src/storagepile.js heap itself).</summary>
public sealed class StoragePileTests
{
    [Fact]
    public void TheHeapLiesAsOnTheWeb()
    {
        using var source = typeof(StoragePile).Assembly.GetManifestResourceStream("Lunden.storage-pile.json")!;
        using var contract = JsonDocument.Parse(source);
        var boxes = StoragePile.Web.Pieces.ToDictionary(piece => piece.Id);
        foreach (var sample in contract.RootElement.GetProperty("samples").EnumerateArray())
        {
            var want = sample.EnumerateArray().ToArray();
            var heap = StoragePile.Web.Heap(want.Select(row => boxes[row.GetProperty("id").GetString()!]));
            Assert.Equal(want.Length, heap.Length);
            for (int i = 0; i < want.Length; i++)
            {
                double[] Row(string name) => want[i].GetProperty(name).EnumerateArray().Select(value => value.GetDouble()).ToArray();
                var (lie, at, q) = (heap[i], Row("position"), Row("quaternion"));
                foreach (var (a, b) in new[] { (lie.X, at[0]), (lie.Y, at[1]), (lie.Z, at[2]), (lie.Rotation.X, q[0]), (lie.Rotation.Y, q[1]),
                    (lie.Rotation.Z, q[2]), (lie.Rotation.W, q[3]), (lie.Scale, want[i].GetProperty("scale").GetDouble()) })
                    Assert.True(Math.Abs(a - b) < 2e-5, $"{lie.Piece.Id}: {lie}");
            }
        }
    }

    [Fact]
    public void OnlyStoredPiecesGetARowOldestFirst()
    {
        var boxes = StoragePile.Web.Pieces;
        FurniturePose Pose(string id, long revision, bool stored) => new(id, revision, [0, 0, 0], [0, 0, 0, 1], stored);
        // two put away in the same write lie in the web's name order backwards; the latest lies on top
        var pieces = new[] { Pose(boxes[7].Id, 9, true), Pose(boxes[2].Id, 4, true), Pose(boxes[5].Id, 4, true), Pose(boxes[9].Id, 3, false),
            Pose("f-unknown-0-1-1-0-0", 2, true) };
        var table = new StringBuilder();
        StoragePile.Web.AppendUnrealRows(table, pieces);
        var rows = table.ToString().Split('\n', StringSplitOptions.RemoveEmptyEntries).Select(row => row.Split('\t')).ToArray();
        Assert.Equal([boxes[5].Id, boxes[2].Id, boxes[7].Id], rows.Select(row => row[1]).ToArray());
        Assert.All(rows, row => { Assert.Equal("heap", row[0]); Assert.Equal(12, row.Length); });
        var rug = boxes.First(box => box.Rolled);
        table.Clear();
        StoragePile.Web.AppendUnrealRows(table, [Pose(rug.Id, 1, true)]);
        Assert.Equal(100 * rug.Size[0], double.Parse(table.ToString().Split('\t')[10], System.Globalization.CultureInfo.InvariantCulture), 3);
    }
}
