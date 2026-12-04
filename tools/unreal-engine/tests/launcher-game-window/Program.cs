using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using Lunden.Launcher;

internal static class Program
{
    const string GameWindowClass = "UnrealWindow";
    const uint Destroy = 0x0002, GetIcon = 0x007f, SetIcon = 0x0080;
    const uint Small = 0, Large = 1;
    const int LargeWidth = 11, LargeHeight = 12, SmallWidth = 49, SmallHeight = 50;
    static readonly WindowProcedure ChildProcedure = HandleChildMessage;
    static readonly TimeSpan Timeout = TimeSpan.FromSeconds(5);

    static async Task Main(string[] args)
    {
        if (args is ["--window"]) {
            RunWindow();
            return;
        }

        string exe = Environment.ProcessPath!;
        Require(Path.GetFileName(exe) == "Lunden.Launcher.Tests.exe", "Run the Windows probe apphost.");
        var start = new ProcessStartInfo(exe) { UseShellExecute = false };
        start.ArgumentList.Add("--window");
        using var child = Process.Start(start) ?? throw new IOException("Could not start the synthetic game window.");
        var exit = child.WaitForExitAsync();
        var watcher = WindowsGameWindow.Watch(child.Id, exit);
        nint large = LoadResourceIcon(LargeWidth, LargeHeight);
        nint small = LoadResourceIcon(SmallWidth, SmallHeight);
        try {
            nint hwnd = 0;
            await WaitUntil(() => {
                child.Refresh();
                hwnd = child.MainWindowHandle;
                return hwnd != 0;
            }, "The synthetic window did not appear.");
            var name = new StringBuilder(32);
            GetClassName(hwnd, name, name.Capacity);
            GetWindowThreadProcessId(hwnd, out uint pid);
            Require(pid == child.Id && name.ToString() == GameWindowClass, "Expected the exact child and window class.");

            var largePixels = ReadIcon(large, LargeWidth, LargeHeight);
            var smallPixels = ReadIcon(small, SmallWidth, SmallHeight);
            await WaitUntil(() => Matches(hwnd, Large, largePixels, LargeWidth, LargeHeight), "The large launcher icon was not applied.");
            await WaitUntil(() => Matches(hwnd, Small, smallPixels, SmallWidth, SmallHeight), "The small launcher icon was not applied.");

            // FWindowsWindow restores the class's large icon into ICON_SMALL when leaving fullscreen.
            nint defaultIcon = GetClassLongPtr(hwnd, -14);
            Require(!ReadIcon(defaultIcon, SmallWidth, SmallHeight).SequenceEqual(smallPixels), "The class reset needs a different icon.");
            nint prior = WindowMessage(hwnd, SetIcon, Small, defaultIcon);
            Require(ReadIcon(prior, SmallWidth, SmallHeight).SequenceEqual(smallPixels), "The class reset did not replace Lunden's small icon.");
            await WaitUntil(() => Matches(hwnd, Small, smallPixels, SmallWidth, SmallHeight), "The watcher did not restore the small launcher icon.");
            Require(Matches(hwnd, Large, largePixels, LargeWidth, LargeHeight), "Resetting the small icon changed the large icon.");

            Require(child.CloseMainWindow(), "Could not close the synthetic window.");
            await Task.WhenAll(exit, watcher).WaitAsync(Timeout);
            Require(child.ExitCode == 0, "The synthetic window did not exit gracefully.");
            Console.WriteLine("Both launcher icons, the Unreal small-icon reset and child exit passed.");
        } finally {
            if (!child.HasExited) {
                child.Kill();
                await exit.WaitAsync(Timeout);
            }
            if (large != 0) DestroyIcon(large);
            if (small != 0) DestroyIcon(small);
        }
    }

    static void RunWindow()
    {
        var windowClass = new WindowClass {
            Procedure = ChildProcedure, Instance = GetModuleHandle(null),
            Icon = LoadIcon(0, 32512), Name = GameWindowClass
        };
        Require(RegisterClass(ref windowClass) != 0, "Could not register the synthetic window class.");
        // A visible-style HWND is needed for Process.MainWindowHandle. It stays offscreen and does not activate.
        Require(CreateWindowEx(0x08000000, GameWindowClass, "Lunden watcher CI fixture", 0x10cf0000,
            -10000, -10000, 256, 180, 0, 0, windowClass.Instance, 0) != 0, "Could not create the synthetic window.");
        int result;
        while ((result = GetMessage(out var message, 0, 0, 0)) > 0) DispatchMessage(ref message);
        Require(result == 0, "The synthetic window message loop failed.");
    }

    static nint HandleChildMessage(nint hwnd, uint message, nuint wparam, nint lparam)
    {
        if (message != Destroy) return DefWindowProc(hwnd, message, wparam, lparam);
        PostQuitMessage(0);
        return 0;
    }

    static bool Matches(nint hwnd, nuint kind, byte[] expected, int width, int height)
    {
        nint icon = WindowMessage(hwnd, GetIcon, kind, 0);
        return icon != 0 && ReadIcon(icon, width, height).SequenceEqual(expected);
    }

    static async Task WaitUntil(Func<bool> condition, string message)
    {
        var timer = Stopwatch.StartNew();
        while (!condition()) {
            Require(timer.Elapsed < Timeout, message);
            await Task.Delay(50);
        }
    }

    static nint LoadResourceIcon(int width, int height) =>
        LoadImage(GetModuleHandle(null), 32512, 1, GetSystemMetrics(width), GetSystemMetrics(height), 0);

    static nint WindowMessage(nint hwnd, uint message, nuint wparam, nint lparam)
    {
        if (SendMessageTimeout(hwnd, message, wparam, lparam, 0x22, 400, out var result) == 0)
            throw new Win32Exception(Marshal.GetLastWin32Error());
        return result;
    }

    static byte[] ReadIcon(nint icon, int metricWidth, int metricHeight)
    {
        Require(icon != 0, "Expected a native icon handle.");
        int width = GetSystemMetrics(metricWidth), height = GetSystemMetrics(metricHeight);
        nint dc = CreateCompatibleDC(0);
        Require(dc != 0, "Could not create the icon readback context.");
        var info = new BitmapInfo { Size = 40, Width = width, Height = -height, Planes = 1, BitCount = 32 };
        nint bitmap = CreateDIBSection(dc, ref info, 0, out nint bits, 0, 0);
        try {
            Require(bitmap != 0 && bits != 0, "Could not create the icon readback bitmap.");
            nint prior = SelectObject(dc, bitmap);
            try {
                var pixels = new byte[width * height * 4];
                Marshal.Copy(pixels, 0, bits, pixels.Length);
                Require(DrawIconEx(dc, 0, 0, icon, width, height, 0, 0, 3) && GdiFlush(), "Could not read the native icon pixels.");
                Marshal.Copy(bits, pixels, 0, pixels.Length);
                return pixels;
            } finally { SelectObject(dc, prior); }
        } finally {
            if (bitmap != 0) DeleteObject(bitmap);
            DeleteDC(dc);
        }
    }

    static void Require(bool good, string description)
    {
        if (!good) throw new InvalidOperationException(description);
    }

    delegate nint WindowProcedure(nint hwnd, uint message, nuint wparam, nint lparam);

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct WindowClass
    {
        internal uint Style;
        internal WindowProcedure Procedure;
        internal int ClassExtra, WindowExtra;
        internal nint Instance, Icon, Cursor, Background;
        internal string? Menu;
        internal string Name;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct Message
    {
        internal nint Window;
        internal uint Kind;
        internal nuint WParam;
        internal nint LParam;
        internal uint Time;
        internal int X, Y;
        internal uint Private;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct BitmapInfo
    {
        internal uint Size;
        internal int Width, Height;
        internal ushort Planes, BitCount;
        internal uint Compression, ImageSize;
        internal int Xppm, Yppm;
        internal uint Used, Important, FirstColor;
    }

    [DllImport("kernel32", EntryPoint = "GetModuleHandleW", CharSet = CharSet.Unicode, ExactSpelling = true)] static extern nint GetModuleHandle(string? name);
    [DllImport("user32", EntryPoint = "RegisterClassW", CharSet = CharSet.Unicode, ExactSpelling = true)] static extern ushort RegisterClass(ref WindowClass windowClass);
    [DllImport("user32", EntryPoint = "CreateWindowExW", CharSet = CharSet.Unicode, ExactSpelling = true)] static extern nint CreateWindowEx(uint exStyle, string className, string title, uint style, int x, int y, int width, int height, nint parent, nint menu, nint instance, nint data);
    [DllImport("user32", EntryPoint = "DefWindowProcW")] static extern nint DefWindowProc(nint hwnd, uint message, nuint wparam, nint lparam);
    [DllImport("user32", EntryPoint = "GetMessageW")] static extern int GetMessage(out Message message, nint window, uint minimum, uint maximum);
    [DllImport("user32", EntryPoint = "DispatchMessageW")] static extern nint DispatchMessage(ref Message message);
    [DllImport("user32")] static extern void PostQuitMessage(int exitCode);
    [DllImport("user32", EntryPoint = "GetClassLongPtrW")] static extern nint GetClassLongPtr(nint hwnd, int index);
    [DllImport("user32", EntryPoint = "LoadImageW")] static extern nint LoadImage(nint module, nint group, uint type, int width, int height, uint flags);
    [DllImport("user32", EntryPoint = "LoadIconW")] static extern nint LoadIcon(nint module, nint name);
    [DllImport("user32")] static extern bool DestroyIcon(nint icon);
    [DllImport("user32")] static extern int GetSystemMetrics(int index);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(nint hwnd, out uint pid);
    [DllImport("user32", EntryPoint = "GetClassNameW", CharSet = CharSet.Unicode, ExactSpelling = true)] static extern int GetClassName(nint hwnd, StringBuilder name, int capacity);
    [DllImport("user32", EntryPoint = "SendMessageTimeoutW", SetLastError = true)] static extern nint SendMessageTimeout(nint hwnd, uint message, nuint type, nint value, uint flags, uint timeout, out nint result);
    [DllImport("user32")] static extern bool DrawIconEx(nint dc, int x, int y, nint icon, int width, int height, uint step, nint brush, uint flags);
    [DllImport("gdi32")] static extern bool GdiFlush();
    [DllImport("gdi32")] static extern nint CreateCompatibleDC(nint dc);
    [DllImport("gdi32")] static extern nint CreateDIBSection(nint dc, ref BitmapInfo info, uint usage, out nint bits, nint section, uint offset);
    [DllImport("gdi32")] static extern nint SelectObject(nint dc, nint value);
    [DllImport("gdi32")] static extern bool DeleteObject(nint value);
    [DllImport("gdi32")] static extern bool DeleteDC(nint dc);
}
