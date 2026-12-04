using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;

namespace Lunden.Launcher;

internal static class WindowsGameWindow
{
    // The launcher apphost's existing application icon group (RT_GROUP_ICON).
    const int LauncherIconGroup = 32512;
    const uint ImageIcon = 1;
    const uint GetIcon = 0x007f, SetIcon = 0x0080;
    const uint AbortIfHungOrExited = 0x0022;
    const int SystemIconWidth = 11, SystemIconHeight = 12;
    const int SystemSmallIconWidth = 49, SystemSmallIconHeight = 50;

    internal static Task Watch(int processId, Task exit)
    {
        return OperatingSystem.IsWindows() ? Task.Run(() => WatchAsync(processId, exit)) : Task.CompletedTask;
    }

    static async Task WatchAsync(int processId, Task exit)
    {
        nint large = 0, small = 0;
        bool seen = false;
        try {
            if (exit.IsCompleted) return;
            using var observer = Process.GetProcessById(processId);
            var module = GetModuleHandle(null);
            if (module == 0) return;
            // Load separate sizes. LR_SHARED can return the first size cached for this resource.
            large = LoadIcon(module, SystemIconWidth, SystemIconHeight);
            small = LoadIcon(module, SystemSmallIconWidth, SystemSmallIconHeight);
            if (large == 0 || small == 0) return;

            var firstWindow = Stopwatch.StartNew();
            while (!exit.IsCompleted && (seen || firstWindow.Elapsed < TimeSpan.FromMinutes(1))) {
                observer.Refresh();
                nint hwnd = observer.MainWindowHandle;
                if (!exit.IsCompleted && IsUnrealWindow(hwnd, (uint)processId)) {
                    seen = true;
                    // Stock Unreal restores the class's small icon when leaving fullscreen.
                    // Check both sizes while the game lives, including after a window change.
                    EnsureIcon(hwnd, 1, large);
                    EnsureIcon(hwnd, 0, small);
                }
                await Task.WhenAny(exit, Task.Delay(seen ? 1000 : 250));
            }
        }
        catch (Exception ex) when (ex is Win32Exception or InvalidOperationException or ArgumentException) {
            // A missing, inaccessible or closing HWND must not affect game startup or exit.
        }
        finally {
            // WM_SETICON retains our handles. Keep both alive until the verified child exits.
            if (seen) await Task.WhenAny(exit);
            if (large != 0) DestroyIcon(large);
            if (small != 0) DestroyIcon(small);
        }
    }

    static nint LoadIcon(nint module, int width, int height) =>
        LoadImage(module, LauncherIconGroup, ImageIcon, GetSystemMetrics(width), GetSystemMetrics(height), 0);

    static bool IsUnrealWindow(nint hwnd, uint processId)
    {
        if (hwnd == 0 || GetWindowThreadProcessId(hwnd, out uint owner) == 0 || owner != processId) return false;
        var name = new StringBuilder(32);
        GetClassName(hwnd, name, name.Capacity);
        return name.ToString() == "UnrealWindow";
    }

    static void EnsureIcon(nint hwnd, nuint size, nint icon)
    {
        // The launcher starts its own child without elevation. A failed message is left to UIPI.
        if (SendMessageTimeout(hwnd, GetIcon, size, 0, AbortIfHungOrExited, 50, out nint current) != 0 && current != icon)
            SendMessageTimeout(hwnd, SetIcon, size, icon, AbortIfHungOrExited, 50, out _);
    }

    [DllImport("kernel32.dll", EntryPoint = "GetModuleHandleW", CharSet = CharSet.Unicode, ExactSpelling = true)]
    static extern nint GetModuleHandle(string? name);
    [DllImport("user32.dll", EntryPoint = "LoadImageW")]
    static extern nint LoadImage(nint module, nint resource, uint type, int width, int height, uint flags);
    [DllImport("user32.dll")]
    static extern int GetSystemMetrics(int index);
    [DllImport("user32.dll")]
    static extern bool DestroyIcon(nint icon);
    [DllImport("user32.dll")]
    static extern uint GetWindowThreadProcessId(nint hwnd, out uint processId);
    [DllImport("user32.dll", EntryPoint = "GetClassNameW", CharSet = CharSet.Unicode, ExactSpelling = true)]
    static extern int GetClassName(nint hwnd, StringBuilder name, int capacity);
    [DllImport("user32.dll", EntryPoint = "SendMessageTimeoutW")]
    static extern nint SendMessageTimeout(nint hwnd, uint message, nuint parameter, nint value, uint flags, uint timeout, out nint result);
}
