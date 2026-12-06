using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

// #2591: start the packaged game on a private desktop (nothing on the user's input desktop), wait, capture its window.
public static class GameShot
{
    const uint GENERIC_ALL = 0x10000000;
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct STARTUPINFO { public int cb; public string lpReserved, lpDesktop, lpTitle; public int dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags; public short wShowWindow, cbReserved2; public IntPtr lpReserved2, hStdInput, hStdOutput, hStdError; }
    [StructLayout(LayoutKind.Sequential)] struct PROCESS_INFORMATION { public IntPtr hProcess, hThread; public int dwProcessId, dwThreadId; }
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    delegate bool EnumProc(IntPtr hwnd, IntPtr l);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateDesktop(string name, IntPtr dev, IntPtr mode, int flags, uint access, IntPtr sa);
    [DllImport("user32.dll", SetLastError = true)] static extern bool CloseDesktop(IntPtr d);
    [DllImport("user32.dll", SetLastError = true)] static extern bool SetThreadDesktop(IntPtr d);
    [DllImport("user32.dll", SetLastError = true)] static extern IntPtr GetProcessWindowStation();
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool GetUserObjectInformation(IntPtr h, int index, StringBuilder info, int len, out int needed);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool CreateProcess(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("user32.dll")] static extern bool EnumDesktopWindows(IntPtr d, EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);

    static string ObjName(IntPtr h) { var sb = new StringBuilder(256); int n; GetUserObjectInformation(h, 2, sb, 512, out n); return sb.ToString(); }

    public static string Run(string exe, string args, string outPng, int waitSeconds)
    {
        var log = new StringBuilder();
        string station = ObjName(GetProcessWindowStation());
        string name = "Lunden2591-" + Guid.NewGuid().ToString("N").Substring(0, 8);
        IntPtr desk = CreateDesktop(name, IntPtr.Zero, IntPtr.Zero, 0, GENERIC_ALL, IntPtr.Zero);
        if (desk == IntPtr.Zero) throw new Exception("CreateDesktop " + Marshal.GetLastWin32Error());
        Process game = null; Exception failure = null;
        var t = new Thread(() => {
            try {
                if (!SetThreadDesktop(desk)) throw new Exception("SetThreadDesktop " + Marshal.GetLastWin32Error());
                var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(si); si.lpDesktop = station + "\\" + name;
                PROCESS_INFORMATION pi;
                var cmd = new StringBuilder("\"" + exe + "\" " + args);
                if (!CreateProcess(exe, cmd, IntPtr.Zero, IntPtr.Zero, false, 0, IntPtr.Zero, Path.GetDirectoryName(exe), ref si, out pi))
                    throw new Exception("CreateProcess " + Marshal.GetLastWin32Error());
                CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
                game = Process.GetProcessById(pi.dwProcessId); log.Append("pid " + pi.dwProcessId + "; ");
                var sw = Stopwatch.StartNew(); IntPtr hwnd = IntPtr.Zero;
                while (sw.Elapsed.TotalSeconds < 150 && hwnd == IntPtr.Zero && !game.HasExited) {
                    IntPtr found = IntPtr.Zero; uint gid = (uint)game.Id;
                    EnumDesktopWindows(desk, (x, l) => { uint o; GetWindowThreadProcessId(x, out o); var c = new StringBuilder(64); GetClassName(x, c, 64);
                        if (o == gid && c.ToString() == "UnrealWindow" && IsWindowVisible(x)) { found = x; return false; } return true; }, IntPtr.Zero);
                    hwnd = found; Thread.Sleep(200);
                }
                if (hwnd == IntPtr.Zero) throw new Exception("no UnrealWindow");
                log.Append("window after " + sw.Elapsed.TotalSeconds.ToString("0.0") + " s; ");
                Thread.Sleep(waitSeconds * 1000);
                RECT rr; GetWindowRect(hwnd, out rr); int ww = rr.Right - rr.Left, hh = rr.Bottom - rr.Top;
                using (var bmp = new Bitmap(ww, hh, PixelFormat.Format32bppArgb)) { using (var g = Graphics.FromImage(bmp)) { IntPtr hdc = g.GetHdc(); PrintWindow(hwnd, hdc, 2); g.ReleaseHdc(hdc); } bmp.Save(outPng, ImageFormat.Png); }
                log.Append("captured " + ww + "x" + hh + " at " + DateTime.Now.ToString("HH:mm:ss") + "; ");
            } catch (Exception ex) { failure = ex; }
        });
        t.Start(); t.Join();
        try { if (game != null && !game.HasExited) { game.Kill(); game.WaitForExit(20000); log.Append("killed; "); } }
        finally { CloseDesktop(desk); }
        if (failure != null) log.Append("error " + failure.Message);
        return log.ToString();
    }
}
