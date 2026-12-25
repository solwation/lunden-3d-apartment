using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2350, opt-in: the launcher's side of the live billiard and boule acceptance (tools/unreal-engine/tests/games-live.cjs):
// a PlayerBridge to the driver's private local room, kept open until the driver writes `stop`. The Windows game in PIE is
// started by the driver with this bridge's directory, which bridge.txt names.
//   LUNDEN_TEST_GAMES_LIVE_DIR       a dedicated directory on a Windows drive
//   LUNDEN_TEST_GAMES_LIVE_ENDPOINT  ws://127.0.0.1:PORT/players (never the production room)
public sealed partial class PlayerBridgeTests
{
    [Fact]
    public async Task GamesLiveBridge()
    {
        string? root = Environment.GetEnvironmentVariable("LUNDEN_TEST_GAMES_LIVE_DIR");
        if (root == null) return;
        var endpoint = new Uri(Environment.GetEnvironmentVariable("LUNDEN_TEST_GAMES_LIVE_ENDPOINT")!);
        Assert.Equal("127.0.0.1", endpoint.Host);
        string stop = Path.Combine(root, "stop");
        File.Delete(stop);
        await using var bridge = PlayerBridge.Open(root, endpoint);
        await File.WriteAllTextAsync(Path.Combine(root, "bridge.txt"), bridge.DirectoryPath);
        for (var end = DateTime.UtcNow.AddMinutes(45); !File.Exists(stop) && DateTime.UtcNow < end;)
            await Task.Delay(500);
    }
}
