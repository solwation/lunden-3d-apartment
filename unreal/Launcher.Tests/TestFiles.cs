using Lunden.Launcher;

namespace Lunden.Launcher.Tests;

// #3093 / #3046: a test reads a bridge's table the way the game does (shared, retried while the bridge replaces it),
// never with File.OpenRead, which Windows refuses during a replace and which blocks the bridge's own replace.
internal static class TestFiles
{
    internal static Stream Open(string path, CancellationToken token = default) =>
        new MemoryStream(SharedFile.ReadAllBytes(path, token).GetAwaiter().GetResult());
}
