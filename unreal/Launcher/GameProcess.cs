using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace Lunden.Launcher;

internal static class GameProcess
{
    internal static ProcessStartInfo StartInfo(string gameRoot, string entryPoint, string userData)
    {
        if (entryPoint is not (ReleaseManifest.GameExe or ReleaseManifest.StockGameExe))
            throw new InvalidDataException("Okänd startfil för spelet.");
        string path = Path.Combine(gameRoot, entryPoint);
        var info = new ProcessStartInfo(path) { UseShellExecute = false, WorkingDirectory = gameRoot };
        if (entryPoint == ReleaseManifest.StockGameExe) {
            // The project descriptor is mounted from the pak by Unreal, so it is not a loose file.
            info.ArgumentList.Add(@"..\..\..\Lunden\Lunden.uproject");
        }
        info.ArgumentList.Add("-UserDir=" + userData);
        return info;
    }

    // #3486: Windows is set to show no animations (Settings, Accessibility, Visual effects), the web's
    // prefers-reduced-motion: the game then leaves out slow motion and camera travel (python/ride_crash.py CALM).
    internal const string Calm = "-LundenCalm";

    internal static bool WantsCalm() =>
        OperatingSystem.IsWindows() && SystemParametersInfo(GetClientAreaAnimation, 0, out bool animations, 0) && !animations;

    const uint GetClientAreaAnimation = 0x1042;

    [DllImport("user32.dll", EntryPoint = "SystemParametersInfoW", ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [return: MarshalAs(UnmanagedType.Bool)]
    static extern bool SystemParametersInfo(uint action, uint parameter, [MarshalAs(UnmanagedType.Bool)] out bool value, uint change);

    internal static bool IsRunning(string installRoot)
    {
        foreach (string entry in new[] { ReleaseManifest.GameExe, ReleaseManifest.StockGameExe }) {
            var games = Process.GetProcessesByName(Path.GetFileNameWithoutExtension(entry));
            try {
                foreach (var game in games)
                    if (IsRunning(game, installRoot, entry)) return true;
            }
            finally { foreach (var game in games) game.Dispose(); }
        }
        return false;
    }

    // #3031: Windows still lists a process for a moment after it has ended, and cannot name the image of one that is just
    // starting or ending (no path, or error 299). Such a process is looked at again for up to a second.
    const int IdentifyTries = 20, IdentifyDelayMs = 50;

    static bool IsRunning(Process game, string installRoot, string entry)
    {
        for (int tries = 0; ; tries++) {
            try {
                if (game.MainModule?.FileName is { } path) return IsInstalledProcess(installRoot, path, entry);
            }
            catch (Exception ex) when (ex is Win32Exception or InvalidOperationException or UnauthorizedAccessException) { }
            try { if (game.HasExited) return false; }
            catch (Exception ex) when (ex is Win32Exception or InvalidOperationException or UnauthorizedAccessException) { }
            // Removal and pruning can wait if Windows refuses to identify a running image.
            if (tries == IdentifyTries) return true;
            Thread.Sleep(IdentifyDelayMs);
        }
    }

    internal static bool IsInstalledProcess(string installRoot, string image, string entry)
    {
        string relative = Path.GetRelativePath(Path.Combine(installRoot, "versions"), image).Replace(Path.DirectorySeparatorChar, '/');
        int slash = relative.IndexOf('/');
        return slash > 0 && Guid.TryParseExact(relative[..slash], "N", out _)
            && relative[(slash + 1)..].Equals("game/" + entry, StringComparison.OrdinalIgnoreCase);
    }
}
