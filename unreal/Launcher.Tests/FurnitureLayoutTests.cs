using System.Globalization;
using System.Net;
using System.Numerics;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class FurnitureLayoutTests
{
    [Theory]
    [InlineData("f-bunk-1-0.7-1.52-0-0")]
    [InlineData("f-bunk-1-5.05-11.1-0-0")]
    public void LoftDeskChoicesRoundTripThroughTheExistingMaterialProtocol(string id)
    {
        var variants = from computer in new[] { "none", "desktop", "laptop" }
                       from flags in Enumerable.Range(0, 8)
                       select $"loft-{computer}-{flags}";
        foreach (var choice in variants.Prepend("original"))
        {
            using var state = JsonDocument.Parse(JsonSerializer.Serialize(new
            {
                revision = 12, pieces = new { }, materialVersion = 1,
                materials = new Dictionary<string, object> { [id] = new { variant = new { revision = 10, choice } } }
            }));
            var row = FurnitureLayout.Parse(state.RootElement).UnrealMaterials();
            Assert.Equal($"1\n{id}\tvariant\t{choice}\t10", row);
            Assert.Equal(new FurnitureMaterialEdit(id, "variant", choice, 10),
                         FurnitureMaterialEdit.FromWire(row.Split('\n')[1].Split('\t')));
        }
    }

    [Fact]
    public void ConvertsWebQuaternionsByReflectingTheSameAxesAsTheSceneExporter()
    {
        var web = Quaternion.Normalize(new Quaternion(0.13f, -0.21f, 0.40f, 0.68f));
        using var state = JsonDocument.Parse(JsonSerializer.Serialize(new
        {
            revision = 4,
            pieces = new Dictionary<string, object>
            {
                ["f-skansnasChair-0-4.9-8.3"] = new { revision = 4, pos = new[] { 4.9, 0.2, 8.3 }, quat = new[] { web.X, web.Y, web.Z, web.W } }
            }
        }));
        var packet = FurnitureLayout.Parse(state.RootElement).UnrealPacket().Split('\n');
        Assert.Equal("4", packet[0]);
        var fields = packet.Single(row => row.StartsWith("f-skansnasChair", StringComparison.Ordinal)).Split('\t');
        Assert.Equal("f-skansnasChair-0-4.9-8.3", fields[0]);
        Assert.Equal("4", fields[1]);
        var values = fields.Skip(2).Select(value => double.Parse(value, CultureInfo.InvariantCulture)).ToArray();
        Assert.Equal(490, values[0], precision: 9);
        Assert.Equal(830, values[1], precision: 9);
        Assert.Equal(20, values[2], precision: 9);
        var unreal = new Quaternion((float)values[3], (float)values[4], (float)values[5], (float)values[6]);
        static Vector3 Swap(Vector3 axis) => new(axis.X, axis.Z, axis.Y);
        foreach (var axis in new[] { Vector3.UnitX, Vector3.UnitY, Vector3.UnitZ })
        {
            var expected = Swap(Vector3.Transform(Swap(axis), web));
            Assert.InRange(Vector3.Distance(expected, Vector3.Transform(axis, unreal)), 0, 0.000001f);
        }
    }

    [Fact]
    public void WhatLiesInForradetFromTheStartIsPutAwayUntilTheLayoutTakesItOut()
    {
        var first = StoragePile.Web.Pieces.Where(box => box.Stored != null).Select(box => box.Id).ToArray();
        Assert.Equal(8, first.Length); // the bookcase, the desk and the desk chair (#3543), and five cabinets (#3564)
        string[] Rows(string pieces)
        {
            using var state = JsonDocument.Parse("{\"revision\":5,\"pieces\":" + pieces + "}");
            return FurnitureLayout.Parse(state.RootElement).UnrealPacket().Split('\n');
        }
        var rows = Rows("{}");
        foreach (string id in first)
        {
            Assert.EndsWith("\t1", rows.Single(row => row.StartsWith(id, StringComparison.Ordinal)));
            Assert.Single(rows, row => row.StartsWith($"heap\t{id}", StringComparison.Ordinal));
        }
        rows = Rows("{\"" + first[0] + "\":{\"revision\":5,\"pos\":[1,0,9],\"quat\":[0,0,0,1]}}");
        Assert.Equal(9, rows.Single(row => row.StartsWith(first[0], StringComparison.Ordinal)).Split('\t').Length);
        Assert.DoesNotContain(rows, row => row.StartsWith($"heap\t{first[0]}", StringComparison.Ordinal));
    }

    [Fact]
    public void InvalidRowsDoNotMakeValidSavedFurnitureDisappear()
    {
        using var state = JsonDocument.Parse("""
            {"revision":10,"pieces":{
                "f-valid":{"revision":9,"pos":[0,1.5,-100],"quat":[0,0,0,1]},
                "f-stale":{"revision":11,"pos":[0,0,0],"quat":[0,0,0,1]},
                "f-axis":{"revision":10,"pos":[0,0,101],"quat":[0,0,0,1]},
                "f-orientation":{"revision":10,"pos":[0,0,0],"quat":[0,0,0,0]},
                "f-bad\tcolumn":{"revision":10,"pos":[0,0,0],"quat":[0,0,0,1]},
                "f-malformed":{"revision":"10","pos":null}
            }}
            """);
        var layout = FurnitureLayout.Parse(state.RootElement);
        Assert.Equal(10, layout.Revision);
        Assert.Equal("f-valid", Assert.Single(layout.Pieces).Id);
    }

    [Fact]
    public async Task ReadsASnapshotThroughTheStockStringTableAndCleansUpItsOwnFiles()
    {
        var directory = Directory.CreateTempSubdirectory("lunden-layout-");
        using var stop = new CancellationTokenSource();
        using var client = new HttpClient(new LayoutResponse("""{"revision":3,"pieces":{"f-chair":{"revision":2,"pos":[1,2,3],"quat":[0,0,0,1]}}}"""));
        var bridge = new FurnitureLayoutBridge(directory.FullName, stop.Token, client);
        try
        {
            await bridge.Refresh();
            await using var file = TestFiles.Open(Path.Combine(directory.FullName, "furniture.csv"));
            string[] rows = PresencePacket.Read(file)!.Split('\n');
            // (and what lies in Förrådet from the start: the test above)
            var first = StoragePile.Web.Pieces.Where(box => box.Stored != null).Select(box => box.Id).ToArray();
            Assert.Equal(new[] { "3", "f-chair\t2\t100\t300\t200\t-0\t-0\t-0\t1" }, rows.Where(row => !first.Any(row.Contains)).ToArray());
        }
        finally
        {
            stop.Cancel();
            await bridge.Close();
            Assert.Empty(directory.EnumerateFiles());
            directory.Delete();
        }
    }

    [Fact]
    public async Task InvalidSnapshotDoesNotReplaceThePreviousBridgeFile()
    {
        var directory = Directory.CreateTempSubdirectory("lunden-layout-");
        using var stop = new CancellationTokenSource();
        using var client = new HttpClient(new LayoutResponse("""{"revision":3,"pieces":[]}"""));
        var bridge = new FurnitureLayoutBridge(directory.FullName, stop.Token, client);
        string path = Path.Combine(directory.FullName, "furniture.csv");
        await File.WriteAllTextAsync(path, "previous snapshot", stop.Token);
        try
        {
            await bridge.Refresh();
            Assert.Equal("previous snapshot", await File.ReadAllTextAsync(path, stop.Token));
        }
        finally
        {
            stop.Cancel();
            await bridge.Close();
            directory.Delete();
        }
    }

    [Fact]
    public async Task EditRequiresAnUnlockAndAppliesTheLatestStateAfterAConflict()
    {
        var directory = Directory.CreateTempSubdirectory("lunden-layout-edit-");
        using var stop = new CancellationTokenSource();
        var worker = new LayoutEditResponse();
        using var client = new HttpClient(worker);
        var bridge = new FurnitureLayoutBridge(directory.FullName, stop.Token, client,
            new Uri("http://127.0.0.1:8080/furniture"),
            code => code == "synthetic-layout-code" ? new FurnitureCredential(1, "synthetic-digest") : null);
        const string move = "move\tf-chair\t1\t100\t300\t200\t0\t0\t0\t1";
        try
        {
            await Request(move, "denied");
            await Request("unlock\tincorrect-code", "denied");
            Assert.Equal(0, worker.Writes);
            await Request("unlock\tsynthetic-layout-code", "unlocked");
            await Request(move, "applied");
            Assert.StartsWith("2\n", Table("furniture.csv"));
            await Request(move, "conflict");
            Assert.StartsWith("3\n", Table("furniture.csv"));
            await Request("lock", "locked");
            await Request(move, "denied");
            Assert.Equal(2, worker.Writes);
        }
        finally
        {
            stop.Cancel();
            await bridge.Close();
            Assert.Empty(directory.EnumerateFiles());
            directory.Delete();
        }

        string Table(string name)
        {
            using var file = TestFiles.Open(Path.Combine(directory.FullName, name));
            return PresencePacket.Read(file)!;
        }

        async Task Request(string command, string expected)
        {
            string token = Guid.NewGuid().ToString("N");
            await bridge.OfferEdit("furniture-edit\t" + token + "\t" + command);
            Assert.Equal(token + "\t" + expected, Table("furniture-edit.csv"));
        }
    }

    sealed class LayoutEditResponse : HttpMessageHandler
    {
        internal int Writes { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Put, request.Method);
            Assert.Equal("http://127.0.0.1:8080/furniture", request.RequestUri!.AbsoluteUri);
            using var json = JsonDocument.Parse(await request.Content!.ReadAsStringAsync(cancellationToken));
            var body = json.RootElement;
            var move = Assert.Single(body.GetProperty("moves").EnumerateArray());
            Assert.Equal("synthetic-digest", body.GetProperty("credential").GetProperty("digest").GetString());
            Assert.Equal(1, move.GetProperty("base").GetInt64());
            Assert.Equal(new[] { 1.0, 2.0, 3.0 }, move.GetProperty("pos").EnumerateArray().Select(value => value.GetDouble()));
            Assert.Equal(new[] { 0.0, 0.0, 0.0, 1.0 }, move.GetProperty("quat").EnumerateArray().Select(value => value.GetDouble()));
            Writes++;
            bool accepted = Writes == 1;
            return new HttpResponseMessage(accepted ? HttpStatusCode.OK : HttpStatusCode.Conflict)
            {
                Content = new StringContent(accepted
                    ? """{"revision":2,"pieces":{"f-chair":{"revision":2,"pos":[1,2,3],"quat":[0,0,0,1]}}}"""
                    : """{"error":"conflict","state":{"revision":3,"pieces":{"f-chair":{"revision":3,"pos":[3,2,1],"quat":[0,0,0,1]}}}}""")
            };
        }
    }

    [Fact]
    public void GroupMovesAreOneOperationWithDistinctValidRows()
    {
        string[] Row(string id, string revision = "4") => [id, revision, "425", "820", "45", "0", "0", "0", "1"];
        var group = FurnitureMove.ManyFromUnreal([.. Row("f-byas-0-4.25-8.01-0-0"), .. Row("f-tv-0-4.25-8-0-0", "7")]);
        Assert.NotNull(group);
        Assert.Equal(new[] { "f-byas-0-4.25-8.01-0-0", "f-tv-0-4.25-8-0-0" }, group!.Select(move => move.Id));
        Assert.Equal(new long[] { 4, 7 }, group.Select(move => move.Base));
        Assert.Equal(new[] { 4.25, 0.45, 8.2 }, group[1].Pos);
        Assert.Single(FurnitureMove.ManyFromUnreal(Row("f-painting-0-5.5-11.35-0-0"))!);
        Assert.Null(FurnitureMove.ManyFromUnreal([.. Row("f-tv-0-4.25-8-0-0"), .. Row("f-tv-0-4.25-8-0-0")]));
        Assert.Null(FurnitureMove.ManyFromUnreal([.. Row("f-tv-0-4.25-8-0-0"), "f-byas-0-4.25-8.01-0-0"]));
        Assert.Null(FurnitureMove.ManyFromUnreal([.. Row("f-tv-0-4.25-8-0-0"), .. Row("not-a-piece")]));
        Assert.Null(FurnitureMove.ManyFromUnreal([]));
        var many = Enumerable.Range(0, FurnitureMove.MaxGroup + 1).SelectMany(i => Row("f-piece-" + i)).ToArray();
        Assert.Null(FurnitureMove.ManyFromUnreal(many));
    }

    [Fact]
    public async Task GroupEditSendsEveryRowInOneWrite()
    {
        var directory = Directory.CreateTempSubdirectory("lunden-layout-group-");
        using var stop = new CancellationTokenSource();
        var worker = new LayoutGroupResponse();
        using var client = new HttpClient(worker);
        var bridge = new FurnitureLayoutBridge(directory.FullName, stop.Token, client,
            new Uri("http://127.0.0.1:8080/furniture"),
            code => code == "synthetic-layout-code" ? new FurnitureCredential(1, "synthetic-digest") : null);
        try
        {
            await bridge.OfferEdit("furniture-edit\t" + Guid.NewGuid().ToString("N") + "\tunlock\tsynthetic-layout-code");
            string token = Guid.NewGuid().ToString("N");
            await bridge.OfferEdit("furniture-edit\t" + token + "\tmove\tf-byas-0-4.25-8.01-0-0\t5\t400\t800\t0\t0\t0\t0\t1" +
                                   "\tf-tv-0-4.25-8-0-0\t5\t400\t800\t45\t0\t0\t0\t1");
            using var file = TestFiles.Open(Path.Combine(directory.FullName, "furniture-edit.csv"));
            Assert.Equal(token + "\tapplied", PresencePacket.Read(file));
            Assert.Equal(1, worker.Writes);
        }
        finally
        {
            stop.Cancel();
            await bridge.Close();
            directory.Delete(true);
        }
    }

    // #2647: the same group write through a private local Worker (cloudflare/dev.mjs on a loopback port, in-memory
    // storage, never the production KV). The bench and the TV are one revision; a second client still holding the old
    // revisions gets a conflict with the newer layout, and the newer poses stay.
    [Fact]
    public async Task GroupMoveIsAtomicAndAStaleWriteCannotOverwriteItInTheLocalWorker()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        using var reservation = new System.Net.Sockets.TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new System.Diagnostics.ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false,
            CreateNoWindow = true, RedirectStandardOutput = true };
        start.ArgumentList.Add("cloudflare/dev.mjs"); start.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        using var worker = System.Diagnostics.Process.Start(start)!;
        var endpoint = new Uri($"http://127.0.0.1:{port}/furniture");
        // The public, versioned layout credential (src/privatecodes.js layoutWriteCredential), so no code is needed here.
        FurnitureCredential? Credential(string code) => code == "synthetic-layout-code"
            ? new FurnitureCredential(1, "fafc1c9031ca1709b37efc55d70c1ed185a33160adf2ff350b5aff93164d829c") : null;
        var first = Directory.CreateTempSubdirectory("lunden-layout-worker-a-");
        var second = Directory.CreateTempSubdirectory("lunden-layout-worker-b-");
        using var stop = new CancellationTokenSource();
        using var client = new HttpClient();
        var a = new FurnitureLayoutBridge(first.FullName, stop.Token, client, endpoint, Credential);
        var b = new FurnitureLayoutBridge(second.FullName, stop.Token, client, endpoint, Credential);
        const string Bench = "f-byas-0-4.25-8.01-0-0", Tv = "f-tv-0-4.25-8-0-0", Painting = "f-painting-0-5.5-11.35-0-0";
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(deadline.Token));
            await Request(a, first, "unlock\tsynthetic-layout-code", "unlocked");
            await Request(b, second, "unlock\tsynthetic-layout-code", "unlocked");
            await Request(a, first, $"move\t{Painting}\t0\t540\t1110\t150\t0\t0\t0\t1", "applied");
            await Request(a, first, $"move\t{Bench}\t0\t400\t900\t0\t0\t0\t0.3826834\t0.9238795" +
                                    $"\t{Tv}\t0\t400\t900\t45\t0\t0\t0.3826834\t0.9238795", "applied");
            using (var state = JsonDocument.Parse(await client.GetStringAsync(endpoint, deadline.Token)))
            {
                var root = state.RootElement;
                Assert.Equal(2, root.GetProperty("revision").GetInt64());
                Assert.Equal(2, root.GetProperty("pieces").GetProperty(Bench).GetProperty("revision").GetInt64());
                Assert.Equal(2, root.GetProperty("pieces").GetProperty(Tv).GetProperty("revision").GetInt64());
                Assert.Equal(0.45, root.GetProperty("pieces").GetProperty(Tv).GetProperty("pos")[1].GetDouble(), 9);
            }
            // The other client still starts from revision 0 for the bench (and the TV): the whole group is refused.
            await Request(b, second, $"move\t{Bench}\t0\t300\t800\t0\t0\t0\t0\t1\t{Tv}\t0\t300\t800\t45\t0\t0\t0\t1", "conflict");
            Assert.StartsWith("2\n", Table(second, "furniture.csv"));
            using (var state = JsonDocument.Parse(await client.GetStringAsync(endpoint, deadline.Token)))
            {
                var pieces = state.RootElement.GetProperty("pieces");
                Assert.Equal(2, state.RootElement.GetProperty("revision").GetInt64());
                Assert.Equal(4.0, pieces.GetProperty(Bench).GetProperty("pos")[0].GetDouble(), 9);
                Assert.Equal(4.0, pieces.GetProperty(Tv).GetProperty("pos")[0].GetDouble(), 9);
                Assert.Equal(1, pieces.GetProperty(Painting).GetProperty("revision").GetInt64());
            }
            // From the newer revision the same client's group write is accepted.
            await Request(b, second, $"move\t{Bench}\t2\t425\t801\t0\t0\t0\t0\t1\t{Tv}\t2\t425\t800\t45\t0\t0\t0\t1", "applied");
            Assert.StartsWith("3\n", Table(second, "furniture.csv"));

            // #3485: a group in Förrådet, as src/rearrange.js store writes it; the other launcher reads it, a move takes it out
            string group = $"{Bench}\t3\t425\t801\t0\t0\t0\t0\t1\t{Tv}\t3\t425\t800\t45\t0\t0\t0\t1";
            await Request(b, second, "store\t" + group, "applied");
            await Request(a, first, "store\t" + group, "conflict");
            foreach (var folder in new[] { first, second })
            {
                string[] rows = Table(folder, "furniture.csv").Split('\n');
                Assert.EndsWith("\t1", Assert.Single(rows, row => row.StartsWith(Bench)));
                Assert.Equal(10, Assert.Single(rows, row => row.StartsWith(Tv)).Split('\t').Length);
                Assert.Equal(9, Assert.Single(rows, row => row.StartsWith(Painting)).Split('\t').Length);
            }
            using (var state = JsonDocument.Parse(await client.GetStringAsync(endpoint, deadline.Token)))
            {
                var pieces = state.RootElement.GetProperty("pieces");
                Assert.True(pieces.GetProperty(Bench).GetProperty("stored").GetBoolean());
                Assert.Equal(4.25, pieces.GetProperty(Bench).GetProperty("pos")[0].GetDouble(), 9);
                Assert.False(pieces.GetProperty(Painting).TryGetProperty("stored", out _));
            }
            await Request(a, first, $"move\t{Tv}\t4\t425\t800\t45\t0\t0\t0\t1", "applied");
            Assert.Equal(9, Table(first, "furniture.csv").Split('\n').Single(row => row.StartsWith(Tv)).Split('\t').Length);
            Assert.Equal(10, Table(first, "furniture.csv").Split('\n').Single(row => row.StartsWith(Bench)).Split('\t').Length);
        }
        finally
        {
            stop.Cancel();
            await a.Close();
            await b.Close();
            if (!worker.HasExited) worker.Kill(true);
            first.Delete(true);
            second.Delete(true);
        }

        static string Table(DirectoryInfo folder, string name)
        {
            using var file = TestFiles.Open(Path.Combine(folder.FullName, name));
            return PresencePacket.Read(file)!;
        }

        static async Task Request(FurnitureLayoutBridge bridge, DirectoryInfo folder, string command, string expected)
        {
            string token = Guid.NewGuid().ToString("N");
            await bridge.OfferEdit("furniture-edit\t" + token + "\t" + command);
            Assert.Equal(token + "\t" + expected, Table(folder, "furniture-edit.csv"));
        }
    }

    static string Root()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "cloudflare/dev.mjs"))) return dir.FullName;
        throw new FileNotFoundException("The repository's local Worker (cloudflare/dev.mjs) is required.");
    }

    sealed class LayoutGroupResponse : HttpMessageHandler
    {
        internal int Writes { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            using var json = JsonDocument.Parse(await request.Content!.ReadAsStringAsync(cancellationToken));
            var moves = json.RootElement.GetProperty("moves").EnumerateArray().ToArray();
            Assert.Equal(new[] { "f-byas-0-4.25-8.01-0-0", "f-tv-0-4.25-8-0-0" }, moves.Select(move => move.GetProperty("id").GetString()));
            Assert.All(moves, move => Assert.Equal(5, move.GetProperty("base").GetInt64()));
            Assert.Equal(0.45, moves[1].GetProperty("pos")[1].GetDouble());
            Writes++;
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("""{"revision":6,"pieces":{"f-byas-0-4.25-8.01-0-0":{"revision":6,"pos":[4,0,8],"quat":[0,0,0,1]},"f-tv-0-4.25-8-0-0":{"revision":6,"pos":[4,0.45,8],"quat":[0,0,0,1]}}}""")
            };
        }
    }

    [Fact]
    public async Task MaterialEditUsesTheSurfaceRevisionAndLeavesTheFurniturePoseIntact()
    {
        var directory = Directory.CreateTempSubdirectory("lunden-layout-material-");
        using var stop = new CancellationTokenSource();
        var worker = new LayoutMaterialResponse();
        using var client = new HttpClient(worker);
        var bridge = new FurnitureLayoutBridge(directory.FullName, stop.Token, client,
            codeCheck: code => code == "synthetic-layout-code" ? new FurnitureCredential(1, "synthetic-digest") : null);
        try
        {
            await bridge.Refresh();
            await bridge.OfferEdit("furniture-edit\t" + Guid.NewGuid().ToString("N") + "\tunlock\tsynthetic-layout-code");
            string token = Guid.NewGuid().ToString("N");
            await bridge.OfferEdit("furniture-edit\t" + token + "\tmaterial\tf-rug\ttextile\trug-sand\t2");
            Assert.Equal(token + "\tapplied", Table("furniture-edit.csv"));
            Assert.Contains("f-rug\t3\t100\t300\t200", Table("furniture.csv"));
            Assert.Equal("1\nf-rug\ttextile\trug-sand\t4", Table("furniture-materials.csv"));
            Assert.Equal(1, worker.Writes);
        }
        finally
        {
            stop.Cancel();
            await bridge.Close();
            Assert.Empty(directory.EnumerateFiles());
            directory.Delete();
        }

        string Table(string name)
        {
            using var file = TestFiles.Open(Path.Combine(directory.FullName, name));
            return PresencePacket.Read(file)!;
        }
    }

    sealed class LayoutMaterialResponse : HttpMessageHandler
    {
        internal int Writes { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            if (request.Method == HttpMethod.Get)
                return new HttpResponseMessage(HttpStatusCode.OK)
                {
                    Content = new StringContent(
                        """{"revision":3,"materialVersion":1,"pieces":{"f-rug":{"revision":3,"pos":[1,2,3],"quat":[0,0,0,1]}},"materials":{"f-rug":{"textile":{"choice":"original","revision":2}}}}""")
                };

            Assert.Equal(HttpMethod.Put, request.Method);
            using var json = JsonDocument.Parse(await request.Content!.ReadAsStringAsync(cancellationToken));
            Assert.False(json.RootElement.TryGetProperty("moves", out _));
            var edit = Assert.Single(json.RootElement.GetProperty("materials").EnumerateArray());
            Assert.Equal("f-rug", edit.GetProperty("id").GetString());
            Assert.Equal("textile", edit.GetProperty("surface").GetString());
            Assert.Equal("rug-sand", edit.GetProperty("choice").GetString());
            Assert.Equal(2, edit.GetProperty("base").GetInt64());
            Writes++;
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(
                    """{"revision":4,"materialVersion":1,"pieces":{"f-rug":{"revision":3,"pos":[1,2,3],"quat":[0,0,0,1]}},"materials":{"f-rug":{"textile":{"choice":"rug-sand","revision":4}}}}""")
            };
        }
    }

    sealed class LayoutResponse(string body) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Assert.Equal("/furniture", request.RequestUri!.AbsolutePath);
            Assert.True(request.Headers.CacheControl!.NoStore);
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(body)
            });
        }
    }

    [Theory]
    [InlineData("""{"revision":-1,"pieces":{}}""")]
    [InlineData("""{"revision":1,"pieces":[]}""")]
    [InlineData("""{"revision":1,"pieces":{"f-chair":null,"f-chair":null}}""")]
    public void RejectsInvalidSnapshots(string input)
    {
        using var state = JsonDocument.Parse(input);
        Assert.Throws<InvalidDataException>(() => FurnitureLayout.Parse(state.RootElement));
    }
}
