using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace Lunden.Launcher;

// #3406: EndPlay sends the same "away" as pause. Only a finished launcher can hand
// its token to a successor. One slot per save directory, never a permanent player id.
internal sealed class AwayReturn(string userData, Uri room)
{
    readonly string file = Path.Combine(userData, "multiplayer-return.txt");
    // src/config.js AWAY.ms. Start the clock at the away close, even if the game stays paused.
    const int LifetimeMs = 120_000;
    static bool Fresh(long stamp, long now) => stamp <= now && stamp > now - LifetimeMs;
    string Scope(string name)
    {
        // The wire name can be truncated to 20 characters. The small player list includes
        // the active slot. Compare it locally without parsing the save or storing names.
        string registry = "";
        try
        {
            using var stream = File.OpenRead(Path.Combine(SaveGuard.Folder(userData), "LundenPlayers.sav"));
            if (stream.Length > 1024 * 1024) throw new IOException("Oversized player list");
            registry = Convert.ToHexString(SHA256.HashData(stream));
        }
        catch (FileNotFoundException) { } // legacy save
        catch (DirectoryNotFoundException) { }
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(room.AbsoluteUri + "\n" + name + "\n" + registry)));
    }

    internal string? Take(string name, long now)
    {
        string claim = file + "." + Guid.NewGuid().ToString("N");
        try
        {
            // Same-directory rename before reading: simultaneous launches cannot both win.
            File.Move(file, claim, overwrite: true);
            try
            {
                if (new FileInfo(claim).Length > 160) return null;
                string[] fields = File.ReadAllLines(claim);
                return fields is [var stamp, var scope, var token] &&
                    long.TryParse(stamp, CultureInfo.InvariantCulture, out long at) && Fresh(at, now) &&
                    scope == Scope(name) && token.Length == 24 && token.All(char.IsAsciiHexDigitLower) ? token : null;
            }
            finally { File.Delete(claim); }
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { return null; }
    }

    internal void Save(string name, string token, long stamp, long now)
    {
        if (!Fresh(stamp, now)) return;
        string temp = file + "." + Guid.NewGuid().ToString("N");
        try
        {
            var options = new FileStreamOptions { Mode = FileMode.CreateNew, Access = FileAccess.Write, Share = FileShare.None };
            if (!OperatingSystem.IsWindows()) options.UnixCreateMode = UnixFileMode.UserRead | UnixFileMode.UserWrite;
            using (var writer = new StreamWriter(temp, options))
            {
                writer.WriteLine(stamp.ToString(CultureInfo.InvariantCulture));
                writer.WriteLine(Scope(name));
                writer.WriteLine(token);
            }
            File.Move(temp, file, overwrite: true);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            try { File.Delete(temp); } catch (Exception cleanup) when (cleanup is IOException or UnauthorizedAccessException) { }
        }
    }
}
