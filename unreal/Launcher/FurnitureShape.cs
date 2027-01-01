using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Lunden.Launcher;

// #3496: a piece with other options than the exported ones (src/piececonfig.js, src/pieceshape.js). The shared layout
// keeps them as one string, "width=2.6;chaise=left". The launcher works out where every part of the sofa then goes, its
// seats, soft tops and size, from tools/unreal-engine/furniture-shapes.json (furniture-shapes.mjs), and the game
// (furniture_shape.py) only shows them, as with the heap of Förrådet (StoragePile.cs).
internal sealed record FurnitureShape(Dictionary<string, string> Pieces, Dictionary<string, FurnitureShape.Form> Forms,
    FurnitureShape.Seating Seat, Dictionary<string, FurnitureShape.Cushion[]> Cushions, FurnitureShape.Blanket Throw,
    string ChairThrow, string[] Woods, FurnitureShape.Corner Desk, FurnitureShape.Bedding Daybed, FurnitureShape.Mesh[] Meshes)
{
    internal sealed record Choice(JsonElement Value, string Label);
    internal sealed record Field(string Key, string Label, string? Help, JsonElement Default, Dictionary<string, string[]>? When,
        Choice[]? Choices, double Min, double Max, double Step);
    internal sealed record Form(Field[] Fields, Dictionary<string, JsonElement> Fixed);
    internal sealed record Seating(double Height, double Back, double Step, double Inset, double Place);
    internal sealed record Cushion(string Id, double X, double Z, double Yaw);
    internal sealed record Blanket(string Id, double X, double ZFront, double Yaw);
    internal sealed record Mesh(string Kind, double[] Size, string? Seam = null); // (a seam: the same part sewn instead of piped)
    /// <summary>#3514: Olof's desk for a corner: how many meshes it is made of, its size and the rectangles it stops you with (x0, x1, z0, z1).</summary>
    internal sealed record Corner(int Parts, double[] Box, double[][] Footprint);
    /// <summary>#3525: the daybed's pillows and spread, each at its place along the bed (metres from the middle).</summary>
    internal sealed record Bedding(Linen[] Linen);
    internal sealed record Linen(string Surface, double X);
    /// <summary>One mesh, stretched, at its place on the floor (metres, the piece's own space, the web's axes).</summary>
    internal readonly record struct Part(int Mesh, double X, double Z, double ScaleX, double ScaleZ);
    /// <summary>How a loose part moves from its exported place: turned about the origin, then moved.</summary>
    internal readonly record struct Move(double X, double Z, double Yaw);
    internal readonly record struct Place(double X, double Z, bool Free, double Front);
    internal readonly record struct Rect(double X0, double X1, double Z0, double Z1);
    internal sealed record Built(List<Part> Cloth, List<(double X, double Z)> Legs, int Wood, List<Move> Loose, List<Place> Places, List<Rect> Soft,
        Rect Box, List<Rect> Footprint);

    internal static readonly FurnitureShape Web = Load();
    static readonly CultureInfo Plain = CultureInfo.InvariantCulture;

    static FurnitureShape Load()
    {
        using var source = typeof(FurnitureShape).Assembly.GetManifestResourceStream("Lunden.furniture-shapes.json")!;
        return JsonSerializer.Deserialize<FurnitureShape>(source, new JsonSerializerOptions(JsonSerializerDefaults.Web))!;
    }

    internal static string Text(JsonElement value) => value.ValueKind == JsonValueKind.String ? value.GetString()! : value.GetRawText();
    static double Number(IReadOnlyDictionary<string, string> values, string key) => double.Parse(values[key], Plain);
    static string Number(double value) => Math.Round(value, 2, MidpointRounding.AwayFromZero).ToString("0.##", Plain);

    internal Form? FormOf(string id) => Pieces.TryGetValue(id, out var type) ? Forms[type] : null;
    internal static bool Applies(Field field, IReadOnlyDictionary<string, string> values) =>
        field.When == null || field.When.All(need => need.Value.Contains(values[need.Key]));

    // src/piececonfig.js decode, encode and problem. The loft bed's older code: loft-<computer>-<1 lamp, 2 books, 4 headphones>,
    // the desk's: its form alone. The daybed's: "left" when the pillows lie at the other end.
    static readonly string[] LoftFlags = ["lamp", "books", "headphones"];

    internal Dictionary<string, string> Decode(string id, string choice)
    {
        var form = FormOf(id)!;
        var values = form.Fields.ToDictionary(field => field.Key, field => Text(field.Default));
        if (choice == "original") return values;
        if (Pieces[id] == "desk")
        {
            if (choice == "corner") values["form"] = choice;
            return values;
        }
        if (Pieces[id] == "daybed")
        {
            if (choice == "left") values["head"] = choice;
            return values;
        }
        if (Pieces[id] == "bunk")
        {
            var words = choice.Split('-');
            if (words is not ["loft", "none" or "desktop" or "laptop", { Length: 1 } mask] || mask[0] is < '0' or > '7') return values;
            (values["form"], values["computer"]) = ("loft", words[1]);
            for (int i = 0; i < LoftFlags.Length; i++)
                if (((mask[0] - '0') & (1 << i)) != 0)
                    values[LoftFlags[i]] = Text(form.Fields.Single(field => field.Key == LoftFlags[i]).Choices!.First(c => Text(c.Value) != "none").Value);
            return values;
        }
        foreach (var pair in choice.Split(';').Select(part => part.Split('=')))
        {
            if (pair.Length < 2 || form.Fields.FirstOrDefault(field => field.Key == pair[0]) is not { } field) continue;
            if (field.Choices != null)
            {
                if (field.Choices.Any(option => Text(option.Value) == pair[1])) values[field.Key] = pair[1];
            }
            else if (pair[1].Length > 0 && pair[1].All(c => char.IsAsciiDigit(c) || c == '.') && char.IsAsciiDigit(pair[1][0]) && char.IsAsciiDigit(pair[1][^1]) &&
                double.TryParse(pair[1], NumberStyles.AllowDecimalPoint, Plain, out double value))
                values[field.Key] = Number(Math.Min(field.Max, Math.Max(field.Min, value)));
        }
        return values;
    }

    internal string Encode(string id, IReadOnlyDictionary<string, string> values)
    {
        if (Pieces[id] == "desk") return values["form"];
        if (Pieces[id] == "daybed") return values["head"] == "left" ? "left" : "original";
        if (Pieces[id] == "bunk")
            return values["form"] != "loft" ? "original" : $"loft-{values["computer"]}-{LoftFlags.Select((key, i) => values[key] == "none" ? 0 : 1 << i).Sum()}";
        var said = FormOf(id)!.Fields.Where(field => Applies(field, values) && values[field.Key] != Text(field.Default)).ToArray();
        return said.Length == 0 ? "original" : string.Join(';', said.Select(field => field.Key + "=" + values[field.Key]));
    }

    /// <summary>Why these options cannot be had together, or "" (src/piececonfig.js seatWidth).</summary>
    internal string Problem(string id, IReadOnlyDictionary<string, string> values)
    {
        if (Pieces[id] != "sofa") return "";
        var (inner, seats) = Seats(values);
        return inner / seats < 0.5 ? "Sittplatserna blir för smala. Välj färre platser eller en bredare soffa." : "";
    }

    /// <summary>src/piececonfig.js validConfig: exactly a string the form would save.</summary>
    internal bool Valid(string id, string choice)
    {
        if (choice.Length > 200 || !Pieces.ContainsKey(id)) return false;
        var values = Decode(id, choice);
        return Encode(id, values) == choice && Problem(id, values).Length == 0;
    }

    // --- Konfigurera's options (src/configureview.js) for the game's view (furniture_configure.py)

    /// <summary>A press on a measure: the next whole 5 cm (the web's slider and number box go by the centimetre).</summary>
    const double Notch = 0.05;

    /// <summary>The option <paramref name="key"/> moved by <paramref name="steps"/> presses, or nothing when it is empty:
    /// the new choice, why it cannot be had, its shape row, then a line per option (key, label, value, help). Null: no such piece.</summary>
    internal string? FormAnswer(string id, string choice, string key, int steps)
    {
        if (FormOf(id) is not { } form || choice.Length > 200) return null;
        var values = Decode(id, choice);
        if (key.Length > 0)
        {
            if (form.Fields.FirstOrDefault(field => field.Key == key) is not { } field || !Applies(field, values)) return null;
            if (field.Choices is { } options)
            {
                int now = Array.FindIndex(options, option => Text(option.Value) == values[key]);
                values[key] = Text(options[((now + steps) % options.Length + options.Length) % options.Length].Value);
            }
            else if (steps != 0)
            {
                double at = Number(values, key) / Notch, whole = steps > 0 ? Math.Floor(at + 1e-6) : Math.Ceiling(at - 1e-6);
                values[key] = Number(Math.Clamp((whole + steps) * Notch, field.Min, field.Max));
            }
        }
        string next = Encode(id, values), problem = Problem(id, values);
        values = Decode(id, next); // (an option that no longer applies is back at its default, as when the piece is opened again)
        var lines = new List<string> { next, problem, problem.Length == 0 ? UnrealRow(id, next) ?? "" : "" };
        foreach (var field in form.Fields.Where(field => Applies(field, values)))
            lines.Add(string.Join('\t', field.Key, field.Label, field.Choices?.First(option => Text(option.Value) == values[field.Key]).Label
                ?? Math.Round(Number(values, field.Key) * 100).ToString(Plain) + " cm", field.Help ?? ""));
        return string.Join('\n', lines);
    }

    // src/realism-foundry-3d/sofa.js: the arm, the seat's back edge and the backrest's depth
    const double Arm = 0.12, Back = 0.28, Slab = 0.14;

    static (double Inner, int Seats) Seats(IReadOnlyDictionary<string, string> values)
    {
        double width = Number(values, "width"), inner = values["chaise"] == "none" ? width - 2 * Arm : width - Number(values, "chaiseWidth") - Arm;
        return (inner, values["seats"] == "auto" ? (int)Math.Clamp(Math.Floor(inner / 0.9 + 0.5), 1, 4) : int.Parse(values["seats"], Plain));
    }

    static readonly string[] Sewn = ["seat", "rest", "arm"]; // the parts with a cord along their edge

    /// <summary>The nearest mesh of a kind, stretched to the size it should have.</summary>
    Part Fit(string kind, double x, double z, double width, double depth, string seam)
    {
        static double Off(double a, double b) => Math.Abs(Math.Log(a / b));
        int best = Enumerable.Range(0, Meshes.Length).Where(i => Meshes[i].Kind == kind && Meshes[i].Seam == (seam == "stitched" && Sewn.Contains(kind) ? seam : null))
            .MinBy(i => Off(width, Meshes[i].Size[0]) + Off(depth, Meshes[i].Size[1]));
        return new Part(best, x, z, width / Meshes[best].Size[0], depth / Meshes[best].Size[1]);
    }

    internal Built Build(string type, IReadOnlyDictionary<string, string> chosen)
    {
        var values = new Dictionary<string, string>(chosen);
        foreach (var (key, value) in Forms[type].Fixed) values[key] = Text(value);
        double width = Number(values, "width"), depth = Number(values, "depth"), back = -depth / 2, front = depth / 2;
        int side = values["chaise"] switch { "right" => -1, "left" => 1, _ => 0 }; // the sitter's right is −x
        double chaiseWidth = side == 0 ? 0 : Number(values, "chaiseWidth"), end = side == 0 ? front : back + Number(values, "chaiseDepth");
        double x0 = -width / 2 + (side < 0 ? chaiseWidth : 0), x1 = width / 2 - (side > 0 ? chaiseWidth : 0);
        string seam = values["seam"];
        var cloth = new List<Part>();
        var legs = new List<(double, double)>();
        var walls = new List<Rect>();

        void Section(double a, double b, double foot, int seats, bool left, bool right, bool chaise)
        {
            cloth.Add(Fit("frame", (a + b) / 2, (back + foot) / 2, b - a, foot - back, seam));
            cloth.Add(Fit("back", (a + b) / 2, back + Slab / 2, b - a, Slab, seam));
            double from = a + (right && !chaise ? Arm : 0), to = b - (left && !chaise ? Arm : 0), pitch = (to - from) / seats, length = foot - back - Back + 0.08;
            for (int i = 0; i < seats; i++)
            {
                cloth.Add(Fit("seat", from + pitch * (i + 0.5), foot - length / 2 + 0.01, pitch - 0.01, length, seam));
                cloth.Add(Fit("rest", from + pitch * (i + 0.5), back + 0.235, pitch - 0.02, 0.42, seam));
            }
            if (right) cloth.Add(Fit("arm", a + Arm / 2, (back + front) / 2, Arm, front - back, seam));
            if (left) cloth.Add(Fit("arm", b - Arm / 2, (back + front) / 2, Arm, front - back, seam));
            foreach (double x in new[] { a + 0.06, b - 0.06 }) foreach (double z in new[] { back + 0.06, foot - 0.06 }) legs.Add((x, z));
            double sitting = back + Back;
            walls.Add(new Rect(a, b, back, sitting));
            if (right) walls.Add(new Rect(a, a + Arm, sitting, front));
            if (left) walls.Add(new Rect(b - Arm, b, sitting, front));
            walls.Add(new Rect(a + (right ? Arm : 0), b - (left ? Arm : 0), sitting, front));
            if (foot > front) walls.Add(new Rect(a, b, front, foot));
        }

        Section(x0, x1, front, side == 0 && type == "armchair" ? 1 : Seats(values).Seats, side <= 0, side >= 0, false);
        if (side != 0) Section(side < 0 ? -width / 2 : x1, side < 0 ? x0 : width / 2, end, 1, side > 0, side < 0, true);

        // src/furniture.js sofa and armchair: the loose cushions, the blanket, the seats and the soft tops
        var loose = new List<Move>();
        var places = new List<Place>();
        var soft = new List<Rect>();
        double seatZ = back + Seat.Place, middle = side * (width - chaiseWidth) / 2;
        if (type == "armchair")
        {
            foreach (var cushion in Cushions[type]) loose.Add(new Move(cushion.X, back + Seat.Back + cushion.Z, cushion.Yaw));
            loose.Add(new Move(-width / 2, 0, 0));
            places.Add(new Place(0, seatZ, true, front));
        }
        else
        {
            var home = Forms[type].Fields.ToDictionary(field => field.Key, field => Text(field.Default));
            double homeWidth = Number(home, "width"), homeChaise = Number(home, "chaiseWidth"), flip = side > 0 ? -1 : 1, wide = width / homeWidth;
            foreach (var cushion in Cushions[type]) loose.Add(new Move(cushion.X * flip * wide, back + Seat.Back + cushion.Z, cushion.Yaw * flip));
            loose.Add(new Move(side == 0 ? Throw.X * wide : middle + (Throw.X + (homeWidth - homeChaise) / 2) * flip,
                (side == 0 ? front : end) - Throw.ZFront, Throw.Yaw * flip));
            // The game has three places on the long part and one, with the legs up, on the chaise. A sofa with room for more
            // than three on the web has the three spread over it; the ones that do not fit are not free.
            double from = x0 + (side < 0 ? 0 : Seat.Inset), to = x1 - (side > 0 ? 0 : Seat.Inset);
            int count = Math.Clamp((int)Math.Floor((to - from) / Seat.Step + 0.5), 1, 3);
            for (int k = 0; k < 3; k++) places.Add(new Place(from + (to - from) / count * (Math.Min(k, count - 1) + 0.5), seatZ, k < count, front));
            places.Add(side == 0 ? places[count - 1] with { Free = false } : new Place(middle, seatZ, true, end));
            Rect Top(double a, double b, double foot) => new(a + 0.06, b - 0.06, back + 0.195, foot - 0.06);
            soft.Add(Top(x0, x1, front));
            if (side != 0) soft.Add(Top(middle - chaiseWidth / 2, middle + chaiseWidth / 2, end));
        }
        return new Built(cloth, legs, Array.IndexOf(Woods, values["legs"]), loose, places, soft, new Rect(-width / 2, width / 2, back, end), walls);
    }

    /// <summary>
    /// The shape for the game, or null (an unknown piece or option, the loft bed, which the build has itself): "shape", id,
    /// choice, then lists of numbers in centimetres and Unreal's axes (x, the web's z). Loose parts and seats are given as
    /// how far they are from where the export has them. The desk's parts are whole already, each in its place; its box is
    /// followed by the footprint's, which a rug has to hold. The last list is 1 for a daybed made the other way round, where
    /// only the bedding is listed and the game mirrors the places itself.
    /// </summary>
    internal string? UnrealRow(string id, string choice)
    {
        if (choice == "original" || !Pieces.TryGetValue(id, out var type) || type == "bunk" || !Valid(id, choice)) return null;
        var row = new StringBuilder("shape\t").Append(id).Append('\t').Append(choice);
        void List(IEnumerable<double> numbers) => row.Append('\t').AppendJoin(',', numbers.Select(n => (Math.Round(n, 3) + 0.0).ToString("0.###", Plain)));
        IEnumerable<double> Middle(Rect r) => [50 * (r.X0 + r.X1), 50 * (r.Z0 + r.Z1), 50 * (r.X1 - r.X0), 50 * (r.Z1 - r.Z0)];

        if (type == "daybed")
        {
            for (int i = 0; i < 3; i++) List([]);
            List(Daybed.Linen.SelectMany(part => new[] { -200 * part.X, 0, 0 })); // (the web sets each part's x to −x)
            for (int i = 0; i < 4; i++) List([]);
            List([1]);
            return row.ToString();
        }
        if (type == "desk")
        {
            Rect[] floor = [.. Desk.Footprint.Select(r => new Rect(r[0], r[1], r[2], r[3]))];
            List(Enumerable.Range(0, Desk.Parts).SelectMany(i => new double[] { i, 0, 0, 1, 1 }));
            List([]);
            List([0]);
            for (int i = 0; i < 3; i++) List([]); // (nothing loose, no seats, no soft top)
            List([.. Middle(new Rect(Desk.Box[0], Desk.Box[1], Desk.Box[2], Desk.Box[3])),
                .. Middle(new Rect(floor.Min(r => r.X0), floor.Max(r => r.X1), floor.Min(r => r.Z0), floor.Max(r => r.Z1)))]);
            List(floor.SelectMany(Middle));
            List([0]);
            return row.ToString();
        }
        Built now = Build(type, Decode(id, choice)), home = Build(type, Decode(id, "original"));
        List(now.Cloth.SelectMany(p => new[] { p.Mesh, 100 * p.X, 100 * p.Z, p.ScaleX, p.ScaleZ }));
        List(now.Legs.SelectMany(p => new[] { 100 * p.X, 100 * p.Z }));
        List([now.Wood]);
        List(now.Loose.Zip(home.Loose).SelectMany(pair =>
        {
            var (to, from) = pair;
            double turn = to.Yaw - from.Yaw, c = Math.Cos(turn), s = Math.Sin(turn); // about the web's y: x' = x c + z s
            return new[] { 100 * (to.X - (from.X * c + from.Z * s)), 100 * (to.Z - (from.Z * c - from.X * s)), -turn * 180 / Math.PI };
        }));
        List(now.Places.Zip(home.Places).SelectMany(pair => new[]
        {
            100 * (pair.First.X - pair.Second.X), 100 * (pair.First.Z - pair.Second.Z), pair.First.Free ? 0 : 1, 100 * (pair.First.Front - pair.Second.Front)
        }));
        List(now.Soft.SelectMany(Middle));
        List(Middle(now.Box));
        List(now.Footprint.SelectMany(Middle));
        List([0]);
        return row.ToString();
    }
}
