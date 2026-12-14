using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

// #2649: play an installed packaged Windows build with scripted keyboard input on a private desktop (after #2815's
// PadShot.cs and #2591's GameShot.cs). Keys go to the game window as ordinary WM_KEYDOWN/WM_KEYUP messages, typed text
// as WM_CHAR; the window is captured with PrintWindow. Nothing appears on the user's input desktop, no file is added to
// the installation and no system setting is touched.
public static class KeyShot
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
    [DllImport("user32.dll", SetLastError = true)] static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);

    static readonly Dictionary<string, uint> Keys = new Dictionary<string, uint>(StringComparer.OrdinalIgnoreCase) {
        {"TAB", 0x09}, {"ENTER", 0x0D}, {"ESCAPE", 0x1B}, {"SPACE", 0x20}, {"LEFT", 0x25}, {"UP", 0x26}, {"RIGHT", 0x27}, {"DOWN", 0x28} };
    static StringBuilder log; static Stopwatch clock;

    static string ObjName(IntPtr h) { var sb = new StringBuilder(256); int n; GetUserObjectInformation(h, 2, sb, 512, out n); return sb.ToString(); }
    static void Log(string s) { log.AppendLine(clock.Elapsed.TotalSeconds.ToString("000.00") + " " + s); }
    static uint Vk(string name) { uint vk; if (Keys.TryGetValue(name, out vk)) return vk; if (name.Length == 1) return (uint)char.ToUpperInvariant(name[0]); throw new Exception("unknown key " + name); }
    static void Key(IntPtr hwnd, string name, bool down) {
        uint vk = Vk(name), scan = MapVirtualKey(vk, 0);
        long l = 1 | (scan << 16) | (down ? 0 : (3L << 30));
        if (!PostMessage(hwnd, down ? 0x0100u : 0x0101u, (IntPtr)vk, (IntPtr)l)) throw new Exception("PostMessage " + Marshal.GetLastWin32Error());
    }
    static void Shot(IntPtr hwnd, string path) {
        RECT rr; GetWindowRect(hwnd, out rr); int ww = rr.Right - rr.Left, hh = rr.Bottom - rr.Top;
        using (var bmp = new Bitmap(ww, hh, PixelFormat.Format32bppArgb)) {
            using (var g = Graphics.FromImage(bmp)) { IntPtr hdc = g.GetHdc(); PrintWindow(hwnd, hdc, 2); g.ReleaseHdc(hdc); }
            bmp.Save(path, ImageFormat.Png);
        }
    }
    static string Expand(string text) {
        return System.Text.RegularExpressions.Regex.Replace(text, @"\$([A-Z_]+)", m => Environment.GetEnvironmentVariable(m.Groups[1].Value) ?? "");
    }

    // Steps, one per line (# comments): wait MS | hold FILE [S] | shot NAME | key NAME [MS] | down NAME | up NAME | type TEXT ($VAR expands
    // from the environment and is not logged) | mark TEXT (written to the log, e.g. for the run script to wait on)
    static void Play(string[] steps, IntPtr hwnd, string outDir) {
        foreach (var raw in steps) {
            var line = raw.Split('#')[0].Trim(); if (line.Length == 0) continue;
            var p = line.Split((char[])null, 2, StringSplitOptions.RemoveEmptyEntries);
            switch (p[0]) {
                case "wait": Thread.Sleep(int.Parse(p[1])); break;
                case "shot": Shot(hwnd, Path.Combine(outDir, p[1] + ".png")); Log("shot " + p[1]); break;
                case "key": {
                    var a = p[1].Split(' '); int ms = a.Length > 1 ? int.Parse(a[1]) : 120;
                    Key(hwnd, a[0], true); Thread.Sleep(ms); Key(hwnd, a[0], false); Log("key " + a[0] + " " + ms + " ms"); break; }
                case "down": Key(hwnd, p[1], true); Log("down " + p[1]); break;
                case "up": Key(hwnd, p[1], false); Log("up " + p[1]); break;
                case "type": {
                    foreach (char c in Expand(p[1])) { PostMessage(hwnd, 0x0102, (IntPtr)c, (IntPtr)1); Thread.Sleep(15); }
                    Log("type " + (p[1].Contains("$") ? "(" + p[1].Length + " characters with a variable)" : p[1])); break; }
                case "hold": {
                    // Pause until the named file exists (the run script's cue, e.g. after another client wrote).
                    // Optional second field: give up after that many seconds instead of 120 (#2673).
                    var h = p[1].Split(' '); string cue = h[0]; int limit = h.Length > 1 ? int.Parse(h[1]) : 120;
                    var sw = Stopwatch.StartNew(); while (!File.Exists(cue) && sw.Elapsed.TotalSeconds < limit) Thread.Sleep(200);
                    Log("hold " + cue + (File.Exists(cue) ? " released" : " timed out")); break; }
                case "mark": Log("mark " + p[1]); File.AppendAllText(Path.Combine(outDir, "marks.txt"), p[1] + "\n"); break;
                default: throw new Exception("unknown step: " + line);
            }
        }
    }

    public static string Run(string exe, string args, string scriptPath, string outDir)
    {
        log = new StringBuilder(); clock = Stopwatch.StartNew();
        Directory.CreateDirectory(outDir);
        string[] steps = File.ReadAllLines(scriptPath);
        string station = ObjName(GetProcessWindowStation());
        string name = "Lunden2649-" + Guid.NewGuid().ToString("N").Substring(0, 8);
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
                game = Process.GetProcessById(pi.dwProcessId); Log("pid " + pi.dwProcessId);
                var sw = Stopwatch.StartNew(); IntPtr hwnd = IntPtr.Zero;
                while (sw.Elapsed.TotalSeconds < 150 && hwnd == IntPtr.Zero && !game.HasExited) {
                    IntPtr found = IntPtr.Zero; uint gid = (uint)game.Id;
                    EnumDesktopWindows(desk, (x, l) => { uint o; GetWindowThreadProcessId(x, out o); var c = new StringBuilder(64); GetClassName(x, c, 64);
                        if (o == gid && c.ToString() == "UnrealWindow" && IsWindowVisible(x)) { found = x; return false; } return true; }, IntPtr.Zero);
                    hwnd = found; Thread.Sleep(200);
                }
                if (hwnd == IntPtr.Zero) throw new Exception("no UnrealWindow");
                Log("window");
                Play(steps, hwnd, outDir);
            } catch (Exception ex) { failure = ex; }
        });
        t.Start(); t.Join();
        try { if (game != null && !game.HasExited) { game.Kill(); game.WaitForExit(20000); Log("killed"); } }
        finally { CloseDesktop(desk); }
        if (failure != null) Log("error " + failure.Message);
        return log.ToString();
    }
}
