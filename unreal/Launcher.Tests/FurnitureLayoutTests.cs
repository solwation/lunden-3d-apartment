using System.Globalization;
using System.Net;
using System.Numerics;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed class FurnitureLayoutTests
{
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
        var fields = packet[1].Split('\t');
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
            await using var file = File.OpenRead(Path.Combine(directory.FullName, "furniture.csv"));
            string[] rows = PresencePacket.Read(file)!.Split('\n');
            Assert.Equal(new[] { "3", "f-chair\t2\t100\t300\t200\t-0\t-0\t-0\t1" }, rows);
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
            using var file = File.OpenRead(Path.Combine(directory.FullName, name));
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
            using var file = File.OpenRead(Path.Combine(directory.FullName, name));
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
