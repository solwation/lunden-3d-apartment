using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2648: two separate launcher clients share every rug's textile through the repository's real
// cloudflare/layout.js (cloudflare/dev.mjs, in-memory storage). Nothing reaches the production Worker.
public sealed class FurnitureMaterialSharingTests
{
    const string Living = "f-rug-0-3.9-10.6-0-0";
    const string Zigzag = "f-rug-1-4.34-2.44-0-0";
    const string Bath = "f-rug-0-1.4-7.13-0-0";
    const string Plant = "f-zzplant-0-0.37-11.4-0-0";

    static string WorkerRoot()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "cloudflare", "dev.mjs"))) return dir.FullName;
        throw new FileNotFoundException("The repository's local Worker fixture is required.");
    }

    // The public layout credential the launcher sends after a correct code (src/privatecodes.js layoutWriteCredential).
    static FurnitureCredential Credential()
    {
        var digest = typeof(FurnitureCredential).GetField("DigestV1", BindingFlags.NonPublic | BindingFlags.Static)!;
        return new FurnitureCredential(1, (string)digest.GetRawConstantValue()!);
    }

    sealed class Client(string name, Uri endpoint, CancellationToken stop) : IAsyncDisposable
    {
        readonly DirectoryInfo directory = Directory.CreateTempSubdirectory("lunden-fabric-" + name + "-");
        readonly HttpClient http = new();
        FurnitureLayoutBridge? bridge;
        FurnitureLayoutBridge Bridge => bridge ??= new FurnitureLayoutBridge(directory.FullName, stop, http, endpoint,
            code => code == "synthetic-layout-code" ? Credential() : null);

        internal async Task<string> Edit(string command)
        {
            string token = Guid.NewGuid().ToString("N");
            await Bridge.OfferEdit("furniture-edit\t" + token + "\t" + command);
            string result = Table("furniture-edit.csv");
            Assert.StartsWith(token + "\t", result);
            return result[(token.Length + 1)..];
        }

        bool polled;

        internal async Task Read()
        {
            // The bridge polls at most every 3 s (src/config.js REARRANGE.poll): wait for the next ordinary poll.
            if (polled) await Task.Delay(3100, stop);
            polled = true;
            await Bridge.Refresh();
        }

        internal string Table(string name)
        {
            using var file = TestFiles.Open(Path.Combine(directory.FullName, name));
            return PresencePacket.Read(file)!;
        }

        public async ValueTask DisposeAsync()
        {
            if (bridge != null) await bridge.Close();
            http.Dispose();
            Assert.Empty(directory.EnumerateFiles());
            directory.Delete();
        }
    }

    [Fact]
    public async Task TwoClientsShareEachRugsTextileWithItsOwnRevisionAndLeaveFurnitureInPlace()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var info = new ProcessStartInfo("node")
        {
            WorkingDirectory = WorkerRoot(), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true
        };
        info.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        info.ArgumentList.Add("cloudflare/dev.mjs");
        info.ArgumentList.Add(port.ToString(CultureInfo.InvariantCulture));
        using var worker = Process.Start(info)!;
        try
        {
            Assert.Contains($"localhost:{port}", await worker.StandardOutput.ReadLineAsync(ct));
            var endpoint = new Uri($"http://127.0.0.1:{port}/furniture");
            await using var a = new Client("a", endpoint, ct);
            await using var b = new Client("b", endpoint, ct);

            await a.Read();
            await b.Read();
            Assert.Equal("1", a.Table("furniture-materials.csv"));

            // Client A moves the plant and saves the living-room rug's Olivgrön from its surface revision 0.
            Assert.Equal("unlocked", await a.Edit("unlock\tsynthetic-layout-code"));
            Assert.Equal("applied", await a.Edit("move\t" + Plant + "\t0\t87\t1190\t0\t0\t0\t0\t1"));
            string plant = a.Table("furniture.csv").Split('\n').Single(row => row.StartsWith(Plant, StringComparison.Ordinal));
            Assert.Equal("applied", await a.Edit($"material\t{Living}\ttextile\trug-olive\t0"));
            Assert.Equal($"1\n{Living}\ttextile\trug-olive\t2", a.Table("furniture-materials.csv"));

            // Client B is a separate viewer: it cannot write before its own unlock.
            Assert.Equal("denied", await b.Edit($"material\t{Zigzag}\ttextile\trug-check\t0"));
            Assert.Equal("unlocked", await b.Edit("unlock\tsynthetic-layout-code"));
            // B still believes the living-room rug is at revision 0: the Worker refuses, and B gets the latest state.
            Assert.Equal("conflict", await b.Edit($"material\t{Living}\ttextile\trug-sand\t0"));
            Assert.Equal($"1\n{Living}\ttextile\trug-olive\t2", b.Table("furniture-materials.csv"));
            // Another rug has its own revision 0, so B's save there succeeds without touching the living-room rug.
            Assert.Equal("applied", await b.Edit($"material\t{Zigzag}\ttextile\trug-check\t0"));
            Assert.Equal($"1\n{Living}\ttextile\trug-olive\t2\n{Zigzag}\ttextile\trug-check\t3",
                b.Table("furniture-materials.csv"));
            Assert.Equal("applied", await b.Edit($"material\t{Living}\ttextile\trug-sand\t2"));
            // A catalogue choice the rug does not have is refused (the long pile belongs to the living-room rug only).
            Assert.Equal("invalid", await b.Edit($"material\t{Bath}\ttextile\trug-longpile-bluegrey\t0"));
            Assert.Equal("invalid", await b.Edit($"material\t{Bath}\ttextile\tcurtain-sand\t0"));

            // A reads B's saves by the ordinary poll; the plant keeps A's pose through every textile write.
            await a.Read();
            Assert.Equal($"1\n{Living}\ttextile\trug-sand\t4\n{Zigzag}\ttextile\trug-check\t3",
                a.Table("furniture-materials.csv"));
            Assert.Contains(plant, a.Table("furniture.csv").Split('\n'));
            Assert.Contains(plant, b.Table("furniture.csv").Split('\n'));
            // A's next save on the living-room rug from its old revision 2 is a conflict, not an overwrite.
            Assert.Equal("conflict", await a.Edit($"material\t{Living}\ttextile\trug-black\t2"));
            Assert.Equal($"1\n{Living}\ttextile\trug-sand\t4\n{Zigzag}\ttextile\trug-check\t3",
                a.Table("furniture-materials.csv"));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync(CancellationToken.None);
        }
    }
}
