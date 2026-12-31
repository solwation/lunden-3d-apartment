using System.Globalization;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

/// <summary>#3496: the launcher reads the web's saved options and builds the sofa and the armchair as the web does
/// (furniture-shapes.json "codes" and "samples": src/piececonfig.js and src/foundry-sofa.js themselves).</summary>
public sealed class FurnitureShapeTests
{
    const string Sofa = "f-sofa-0-4.09-11.615-0-0", Armchair = "f-armchair-0-0.78-8.38-0-0", Bunk = "f-bunk-1-0.7-1.52-0-0";
    static readonly FurnitureShape Web = FurnitureShape.Web;
    static readonly string[] MeshKinds = [.. Web.Meshes.Select(mesh => mesh.Kind)];

    static JsonElement[] Contract(string name)
    {
        using var source = typeof(FurnitureShape).Assembly.GetManifestResourceStream("Lunden.furniture-shapes.json")!;
        using var json = JsonDocument.Parse(source);
        return [.. json.RootElement.GetProperty(name).EnumerateArray().Select(row => row.Clone())];
    }

    static double[] Numbers(JsonElement list) => [.. list.EnumerateArray().Select(value => value.GetDouble())];
    static double[] Numbers(string list) => list.Length == 0 ? [] : [.. list.Split(',').Select(value => double.Parse(value, CultureInfo.InvariantCulture))];

    [Fact]
    public void ReadsTheSavedCodesAsTheWebDoes()
    {
        foreach (var row in Contract("codes"))
        {
            string id = row.GetProperty("id").GetString()!, choice = row.GetProperty("choice").GetString()!;
            var values = Web.Decode(id, choice);
            Assert.Equal((choice, row.GetProperty("saved").GetString()), (choice, Web.Encode(id, values)));
            Assert.Equal((choice, row.GetProperty("problem").GetString()), (choice, Web.Problem(id, values)));
            Assert.Equal((choice, row.GetProperty("valid").GetBoolean()), (choice, Web.Valid(id, choice)));
        }
        Assert.False(Web.Valid("f-rug-0-1.4-7.13-0-0", "original"));
    }

    [Fact]
    public void PutsEveryPartWhereTheWebHasIt()
    {
        foreach (var sample in Contract("samples"))
        {
            string type = sample.GetProperty("type").GetString()!, choice = sample.GetProperty("choice").GetString()!;
            var built = Web.Build(type, Web.Decode(type == "sofa" ? Sofa : Armchair, choice));
            var parts = sample.GetProperty("parts").EnumerateArray().ToArray();
            Assert.Equal(parts.Select(part => part.GetProperty("kind").GetString()), built.Cloth.Select(part => MeshKinds[part.Mesh]));
            for (int i = 0; i < parts.Length; i++)
            {
                var (want, part, size) = (Numbers(parts[i].GetProperty("box")), built.Cloth[i], Web.Meshes[built.Cloth[i].Mesh].Size);
                double w = size[0] * part.ScaleX / 2, d = size[1] * part.ScaleZ / 2;
                double[] got = [part.X - w, part.X + w, part.Z - d, part.Z + d];
                // a cushion bulges a little past its nominal size, and the backrest's leans
                double slack = MeshKinds[part.Mesh] == "rest" ? 0.09 : 0.016;
                for (int k = 0; k < 4; k++) Assert.True(Math.Abs(want[k] - got[k]) < (k < 2 ? 0.012 : slack), $"{choice} part {i} {MeshKinds[part.Mesh]}: {string.Join(' ', got)}");
                Assert.InRange(part.ScaleX, 0.75, 1.26);
                Assert.InRange(part.ScaleZ, 0.75, 1.36);
            }
            Assert.Equal(sample.GetProperty("legs").GetDouble(), built.Legs.Count);
            var rects = sample.GetProperty("footprint").EnumerateArray().Select(Numbers).ToArray();
            Assert.Equal(rects.Length, built.Footprint.Count);
            foreach (var (want, got) in rects.Zip(built.Footprint))
                Assert.True(want.Zip([got.X0, got.X1, got.Z0, got.Z1]).All(pair => Math.Abs(pair.First - pair.Second) < 1e-3), choice);
        }
    }

    [Fact]
    public void StoresOnlyWhatHasToMove()
    {
        Assert.Null(Web.UnrealRow(Sofa, "original"));
        Assert.Null(Web.UnrealRow(Sofa, "width=9"));
        Assert.Null(Web.UnrealRow(Bunk, "loft-none-0"));
        var row = Web.UnrealRow(Sofa, "legs=walnut")!.Split('\t');
        Assert.Equal(["shape", Sofa, "legs=walnut"], row[..3]);
        Assert.Equal(11, row.Length);
        Assert.Equal([1], Numbers(row[5]));
        Assert.All(Numbers(row[6]), move => Assert.Equal(0, move));
        Assert.All(Numbers(row[7]), move => Assert.Equal(0, move));
        Assert.Equal([0, 34.5, 141, 79], Numbers(row[9]));

        // mirrored: the chaise's seat, its cushion and the blanket cross to the other side, and the game's axes turn the other way
        row = Web.UnrealRow(Sofa, "chaise=left")!.Split('\t');
        var (loose, seats, soft) = (Numbers(row[6]), Numbers(row[7]), Numbers(row[8]));
        Assert.Equal(192, seats[12], 3);
        Assert.Equal([0, 0, 0], seats[13..]);
        Assert.Equal(86, Math.Round(loose[2]));
        // the export's own place, turned and moved, is the mirrored place
        double turn = loose[2] * Math.PI / 180, x = -116, y = -44.5 + 35 + 10;
        Assert.Equal(116, x * Math.Cos(turn) - y * Math.Sin(turn) + loose[0], 1);
        Assert.Equal(y, x * Math.Sin(turn) + y * Math.Cos(turn) + loose[1], 1);
        Assert.Equal([-45, 6.75, 90, 31.75, 96, 41.25, 39, 66.25], soft[..8].Select(n => Math.Round(n, 2)));

        // without a chaise its place is not free, and a narrow sofa has fewer
        Assert.Equal([0, 0, 0, 1], Free("chaise=none"));
        Assert.Equal([0, 1, 1, 0], Free("width=2;chaiseWidth=1.1"));
        double[] Free(string choice) => [.. Numbers(Web.UnrealRow(Sofa, choice)!.Split('\t')[7]).Where((_, i) => i % 4 == 2)];

        row = Web.UnrealRow(Armchair, "width=1.09;depth=0.99")!.Split('\t');
        Assert.Equal([0, -5, 0, 0, -5, 0, -10, 0, 0], Numbers(row[6]));
        Assert.Equal([0, -5, 0, 5], Numbers(row[7]));
        Assert.Equal("", row[8]);
    }

    [Fact]
    public void TheGameGetsTheShapeBeforeTheChoiceThatShowsIt()
    {
        using var state = JsonDocument.Parse("""{"revision":9,"materialVersion":1,"pieces":{},"materials":{"SOFA":{"variant":{"choice":"chaise=left","revision":8},"textile":{"choice":"upholstery-sand","revision":7}},"CHAIR":{"variant":{"choice":"width=9","revision":6}}}}""".Replace("SOFA", Sofa).Replace("CHAIR", Armchair));
        var rows = FurnitureLayout.Parse(state.RootElement).UnrealMaterials().Split('\n');
        Assert.Equal(["1", Web.UnrealRow(Sofa, "chaise=left")!, $"{Sofa}\ttextile\tupholstery-sand\t7", $"{Sofa}\tvariant\tchaise=left\t8"], rows);
        Assert.NotNull(FurnitureMaterialEdit.FromWire([Sofa, "variant", "width=2.6;chaise=left", "8"]));
        Assert.Null(FurnitureMaterialEdit.FromWire([Sofa, "variant", "width=9", "8"]));
        Assert.Null(FurnitureMaterialEdit.FromWire([Sofa, "textile", "width=2.6", "8"]));
    }

    /// <summary>The rows the game's side is tested with (tools/unreal-engine/tests/furniture_shape_test.py). LUNDEN_WRITE_ROWS=1 updates them.</summary>
    [Fact]
    public void TheGameIsTestedWithTheseRows()
    {
        var folder = new DirectoryInfo(AppContext.BaseDirectory);
        while (!File.Exists(Path.Combine(folder.FullName, "tools", "unreal-engine", "furniture-shapes.json"))) folder = folder.Parent!;
        string file = Path.Combine(folder.FullName, "tools", "unreal-engine", "tests", "furniture-shape-rows.txt");
        var rows = Contract("samples").Select(sample => Web.UnrealRow(sample.GetProperty("type").GetString() == "sofa" ? Sofa : Armchair, sample.GetProperty("choice").GetString()!)).OfType<string>().ToArray();
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_ROWS") == "1") File.WriteAllText(file, string.Join('\n', rows) + "\n");
        Assert.Equal(File.ReadAllLines(file), rows);
    }
}
