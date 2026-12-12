namespace Lunden.Launcher;

// #3093 / #3046: the bridges' files are read by the game (UE opens them for shared reading), by the tests and by
// Windows' own scanners while the launcher replaces them. On Windows a replace fails while another handle lacks
// FILE_SHARE_DELETE, and an open fails during somebody else's replace, so both sides retry briefly; Linux never refuses.
internal static class SharedFile
{
    const int Attempts = 50, PauseMs = 20; // about a second in all

    /// <summary>Writes `bytes` to `target` through a temporary file in the same directory and an atomic replace; the
    /// replace is retried while a reader has the old file open (Windows refuses to replace an open file).</summary>
    internal static async Task WriteAtomic(string target, byte[] bytes, CancellationToken token)
    {
        string pending = target + "." + Guid.NewGuid().ToString("N")[..8] + ".tmp";
        await File.WriteAllBytesAsync(pending, bytes, token);
        try
        {
            for (int attempt = 0; ; attempt++)
            {
                try { File.Move(pending, target, overwrite: true); return; }
                catch (Exception ex) when (attempt < Attempts && ex is IOException or UnauthorizedAccessException)
                {
                    await Task.Delay(PauseMs, token);
                }
            }
        }
        finally { File.Delete(pending); }
    }

    /// <summary>WriteAtomic for the bridges' synchronous paths (the weather cache and table).</summary>
    internal static void WriteAtomicSync(string target, byte[] bytes)
    {
        string pending = target + "." + Guid.NewGuid().ToString("N")[..8] + ".tmp";
        File.WriteAllBytes(pending, bytes);
        try
        {
            for (int attempt = 0; ; attempt++)
            {
                try { File.Move(pending, target, overwrite: true); return; }
                catch (Exception ex) when (attempt < Attempts && ex is IOException or UnauthorizedAccessException) { Thread.Sleep(PauseMs); }
            }
        }
        finally { File.Delete(pending); }
    }

    /// <summary>Reads a whole file opened for shared reading (others may write, replace or delete it meanwhile); a
    /// sharing conflict is retried, a missing file is not.</summary>
    internal static async Task<byte[]> ReadAllBytes(string path, CancellationToken token)
    {
        for (int attempt = 0; ; attempt++)
        {
            try
            {
                await using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                var copy = new MemoryStream();
                await stream.CopyToAsync(copy, token);
                return copy.ToArray();
            }
            catch (Exception ex) when (attempt < Attempts && ex is IOException or UnauthorizedAccessException
                && ex is not FileNotFoundException and not DirectoryNotFoundException)
            {
                await Task.Delay(PauseMs, token);
            }
        }
    }
}
