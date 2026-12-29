using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed partial class PlayerBridgeTests
{
    [Fact]
    public async Task OnlyOneQuickRestartInTheSameProfileAndRoomCanTakeTheReturn()
    {
        var dir = Directory.CreateTempSubdirectory("lunden-return-");
        try
        {
            var file = Path.Combine(dir.FullName, "multiplayer-return.txt");
            var room = new Uri("ws://127.0.0.1:8000/players");
            var restart = new AwayReturn(dir.FullName, room);
            const string token = "1234567890abcdef12345678";
            void Save() => restart.Save("Åsa", token, 1000, 4000);

            Save();
            Assert.Null(new AwayReturn(dir.FullName, new Uri("ws://127.0.0.1:8001/players")).Take("Åsa", 8000));
            Save();
            Assert.Null(restart.Take("", 8000));
            Save();
            Assert.Null(restart.Take("Åsa", 999));
            Save();
            Assert.Null(restart.Take("Åsa", 121000));
            Assert.False(File.Exists(file));
            restart.Save("Åsa", token, 1000, 121000);
            Assert.False(File.Exists(file));

            Save();
            if (!OperatingSystem.IsWindows())
                Assert.Equal(UnixFileMode.UserRead | UnixFileMode.UserWrite, File.GetUnixFileMode(file));
            var launches = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ =>
                Task.Run(() => new AwayReturn(dir.FullName, room).Take("Åsa", 120999))));
            Assert.Equal(token, Assert.Single(launches.OfType<string>()));
            Assert.Null(restart.Take("Åsa", 120999));

            var folder = Directory.CreateDirectory(SaveGuard.Folder(dir.FullName));
            var players = Path.Combine(folder.FullName, "LundenPlayers.sav");
            File.WriteAllText(players, "first");
            Save();
            File.WriteAllText(players, "second");
            Assert.Null(restart.Take("Åsa", 8000));
            Save();
            File.Delete(players);
            Assert.Null(restart.Take("Åsa", 8000));

            File.WriteAllText(file, "broken");
            Assert.Null(restart.Take("Åsa", 8000));
            Directory.CreateDirectory(file); // inaccessible as a file, still safe to play
            Save();
            Assert.Null(restart.Take("Åsa", 8000));
        }
        finally { await DeleteFixtureDirectory(dir); }
    }

    [Theory]
    [InlineData("")]
    [InlineData("Klara")]
    public async Task RestartRemovesOnlyOurOwnAwayFigure(string name)
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        var port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") {
            WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true,
            ArgumentList = { "cloudflare/dev.mjs", port.ToString() }
        };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-restart-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var room = new Uri($"ws://127.0.0.1:{port}/players");
            var frame = Frame(name);
            string id;
            // Another game, even from this same save directory, has its own identity.
            await using var other = PlayerBridge.Open(dir.FullName, room);
            var peer = (await Until(() => Sync(other, frame), r => r[0].Length > 2, ct))[0][2..];
            await using (var first = PlayerBridge.Open(dir.FullName, room))
            {
                var rows = await Until(() => Sync(first, frame), r => Figures(r) == 2, ct);
                id = rows[0][2..];
                Assert.NotEqual(peer, id);
                await Until(() => Sync(other, frame), r => Figures(r) == 2, ct);
                await Sync(first, "away"); // Blueprint EndPlay, also sent when pausing
                await Dropped(first, ct);
                var paused = await Until(() => Sync(other, frame),
                    r => Figures(r) == 2 && r[1].Split('\t')[9] == "1", ct);
                Assert.StartsWith(id + "\t", paused[1]);
                Assert.False(File.Exists(Path.Combine(dir.FullName, "multiplayer-return.txt")));
            }

            await using var next = PlayerBridge.Open(dir.FullName, room);
            var back = await Until(() => Sync(next, frame), r => r[0].Length > 2, ct);
            Assert.Equal("1\t" + id, back[0]);
            Assert.Equal(2, Figures(back));
            Assert.StartsWith(peer + "\t", back[1]);
            await Until(() => Sync(other, frame), r => Figures(r) == 2 && r[1].Split('\t')[9] == "0", ct);
            await Until(() => Sync(next, frame, "Visitors"), r => r[0] == "2", ct);
        }
        finally
        {
            if (!worker.HasExited) worker.Kill();
            await worker.WaitForExitAsync();
            await DeleteFixtureDirectory(dir);
        }
    }
}
