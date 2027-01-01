using System.Globalization;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

/// <summary>#3496: the launcher reads the web's saved options and builds the sofa and the armchair as the web does
/// (furniture-shapes.json "codes" and "samples": src/piececonfig.js and src/foundry-sofa.js themselves).</summary>
public sealed class FurnitureShapeTests
{
    const string Sofa = "f-sofa-0-4.09-11.615-0-0", Armchair = "f-armchair-0-0.78-8.38-0-0", Bunk = "f-bunk-1-0.7-1.52-0-0",
        Desk = "f-tillydesk-1-2.292-9.43-0-0", Daybed = "f-daybed-1-0.66-11.078700000000001-0-0";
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
        Assert.Equal(12, row.Length);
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
    public void TheDeskForACornerIsWholePartsInTheirPlaces()
    {
        Assert.Null(Web.UnrealRow(Desk, "original"));
        var row = Web.UnrealRow(Desk, "corner")!.Split('\t');
        Assert.Equal(12, row.Length);
        Assert.Equal(Enumerable.Range(0, Web.Desk.Parts).SelectMany(i => new double[] { i, 0, 0, 1, 1 }), Numbers(row[3]));
        Assert.Equal(["", "0", "", "", ""], row[4..9]);
        Assert.Equal([0, 9.25, 78, 42.25, 0, 14.5, 70, 30.5], Numbers(row[9])); // the whole desk, then what a rug has to hold
        Assert.Equal([0, 39.5, 70, 5.5], Numbers(row[10])[..4]);                 // src/config.js TILLY_DESK.corner.footprint
        Assert.Equal(4 * Web.Desk.Footprint.Length, Numbers(row[10]).Length);
    }

    [Fact]
    public void TheDaybedsBeddingChangesEnds()
    {
        Assert.Null(Web.UnrealRow(Daybed, "original"));
        Assert.Null(Web.UnrealRow(Daybed, "right"));
        var row = Web.UnrealRow(Daybed, "left")!.Split('\t');
        Assert.Equal(12, row.Length);
        Assert.Equal(["", "", ""], row[3..6]);
        Assert.Equal(["", "", "", "", "1"], row[7..]);
        var moves = Numbers(row[6]);
        Assert.Equal(3 * Web.Daybed.Linen.Length, moves.Length);
        int pillow = Array.FindIndex(Web.Daybed.Linen, part => part is { Surface: "linen-fur", X: < 0 }); // (the one to sleep on)
        Assert.Equal([148, 0, 0], moves[(3 * pillow)..(3 * pillow + 3)]);
        Assert.Equal(["left", "", Web.UnrealRow(Daybed, "left")!], Web.FormAnswer(Daybed, "original", "head", 1)!.Split('\n')[..3]);
        Assert.Equal("original", Web.FormAnswer(Daybed, "left", "head", 1)!.Split('\n')[0]);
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
        var rows = Contract("samples").Select(sample => Web.UnrealRow(sample.GetProperty("type").GetString() == "sofa" ? Sofa : Armchair, sample.GetProperty("choice").GetString()!))
            .Append(Web.UnrealRow(Desk, "corner")).Append(Web.UnrealRow(Daybed, "left")).OfType<string>().ToArray();
        if (Environment.GetEnvironmentVariable("LUNDEN_WRITE_ROWS") == "1") File.WriteAllText(file, string.Join('\n', rows) + "\n");
        Assert.Equal(File.ReadAllLines(file), rows);
    }

    [Fact]
    public async Task TheViewsOptionsComeFromTheLauncher()
    {
        // opening: the saved form, its row for the preview, and the options that apply to it
        var lines = Web.FormAnswer(Sofa, "original", "", 0)!.Split('\n');
        Assert.Equal(["original", "", ""], lines[..3]);
        Assert.Equal(["width\tBredd\t282 cm\t", "depth\tDjup\t89 cm\t", "seats\tSittplatser\tAutomatiskt\t",
            "chaise\tSchäslong\tHöger\tVänster och höger sett från den som sitter i soffan.", "chaiseWidth\tSchäslongens bredd\t90 cm\t",
            "chaiseDepth\tSchäslongens längd\t158 cm\t", "legs\tBen\tEk\t", "seam\tSömmar\tMed passpoal\t"], lines[3..]);
        string Next(string id, string choice, string key, int steps) => Web.FormAnswer(id, choice, key, steps)!.Split('\n')[0];
        // measures go to whole 5 cm and stop at the ends, choices go round
        Assert.Equal("width=2.85", Next(Sofa, "original", "width", 1));
        Assert.Equal("width=2.8", Next(Sofa, "original", "width", -1));
        Assert.Equal("width=2.95", Next(Sofa, "width=2.85", "width", 2));
        Assert.Equal("width=3.4", Next(Sofa, "original", "width", 500));
        Assert.Equal("chaise=none", Next(Sofa, "original", "chaise", 1));
        Assert.Equal("chaise=left", Next(Sofa, "chaise=none", "chaise", 1));
        Assert.Equal("original", Next(Sofa, "chaise=left", "chaise", 1));
        Assert.Equal("legs=black", Next(Armchair, "original", "legs", -1));
        Assert.Equal("seam=stitched", Next(Armchair, "original", "seam", 1));
        Assert.Equal("loft-none-0", Next(Bunk, "original", "form", 1));
        Assert.Equal("loft-desktop-1", Next(Bunk, "loft-desktop-0", "lamp", 1));
        Assert.Equal("original", Next(Bunk, "loft-desktop-7", "form", 1));
        Assert.Equal(["corner", "", Web.UnrealRow(Desk, "corner")!, "form\tSkrivbord\tHörn\t"], Web.FormAnswer(Desk, "original", "form", 1)!.Split('\n'));
        Assert.Equal("original", Next(Desk, "corner", "form", 1));
        // without a chaise its measures are not offered, and the preview's row follows the choice
        lines = Web.FormAnswer(Sofa, "chaiseWidth=1;legs=walnut", "chaise", 1)!.Split('\n');
        Assert.Equal(["chaise=none;legs=walnut", "", Web.UnrealRow(Sofa, "chaise=none;legs=walnut")], lines[..3]);
        Assert.DoesNotContain(lines, line => line.StartsWith("chaiseWidth", StringComparison.Ordinal));
        // seats that would be too narrow: the reason instead of a form
        lines = Web.FormAnswer(Sofa, "width=2;seats=1", "seats", 3)!.Split('\n');
        Assert.StartsWith("Sittplatserna blir för smala", lines[1]);
        Assert.Equal(("width=2;seats=4", ""), (lines[0], lines[2]));
        Assert.Null(Web.FormAnswer("f-rug", "original", "", 0));
        Assert.Null(Web.FormAnswer(Sofa, "original", "height", 1));
        Assert.Null(Web.FormAnswer(Sofa, "chaise=none", "chaiseWidth", 1));

        // through the bridge: no code and no server needed
        var directory = Directory.CreateTempSubdirectory("lunden-form-");
        var bridge = new FurnitureLayoutBridge(directory.FullName, CancellationToken.None);
        string token = Guid.NewGuid().ToString("N");
        async Task<string> Ask(string argument)
        {
            await bridge.OfferEdit($"furniture-edit\t{token}\tform\t{argument}");
            using var file = TestFiles.Open(Path.Combine(directory.FullName, "furniture-edit.csv"));
            return PresencePacket.Read(file)!;
        }
        Assert.Equal($"{token}\tform\n{Web.FormAnswer(Sofa, "original", "chaise", 1)}", await Ask($"{Sofa}\toriginal\tchaise\t1"));
        Assert.Equal($"{token}\tinvalid", await Ask($"{Sofa}\toriginal\tchaise\tx"));
        await bridge.Close();
        directory.Delete();
    }

    [Fact]
    public void SavesEverythingChangedOnAPieceAtOnce()
    {
        string[] shape = [Sofa, "variant", "chaise=left", "3"], cloth = [Sofa, "textile", "upholstery-sand", "0"];
        Assert.Equal([new(Sofa, "variant", "chaise=left", 3), new(Sofa, "textile", "upholstery-sand", 0)], FurnitureMaterialEdit.ManyFromWire([.. shape, .. cloth])!);
        Assert.Null(FurnitureMaterialEdit.ManyFromWire([.. shape, .. shape]));
        Assert.Null(FurnitureMaterialEdit.ManyFromWire([]));
        Assert.Null(FurnitureMaterialEdit.ManyFromWire([.. shape, Sofa, "variant"]));
        string[] move = [Sofa, "7", "400", "1100", "0", "0", "0", "0", "1"];
        var both = FurnitureMaterialEdit.WithMoves(["2", .. shape, .. cloth, .. move])!.Value;
        Assert.Equal((2, 1, 7L), (both.Materials.Length, both.Moves.Length, both.Moves[0].Base));
        foreach (string[] bad in new string[][] { ["2", .. shape, .. cloth], ["0", .. move], ["x"], ["9", .. shape, .. move], ["1", .. shape, .. move[..8]] })
            Assert.Null(FurnitureMaterialEdit.WithMoves(bad));
    }
}
