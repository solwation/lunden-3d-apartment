using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

// #2815: play a packaged Windows build with a scripted gamepad, on a private desktop (after #2591's GameShot.cs).
// The test copy of the game loads the stand-in xinput1_4.dll from its own folder; this harness writes pad 0's state
// into that DLL's LundenPadBlock (WriteProcessMemory), follows a step script and captures the window with PrintWindow.
// Nothing appears on the user's input desktop and no system setting or driver is touched.
public static class PadShot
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
    [DllImport("kernel32.dll", SetLastError = true)] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool WriteProcessMemory(IntPtr p, IntPtr addr, byte[] buf, IntPtr size, out IntPtr written);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool ReadProcessMemory(IntPtr p, IntPtr addr, byte[] buf, IntPtr size, out IntPtr read);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr LoadLibraryEx(string path, IntPtr file, uint flags);
    [DllImport("kernel32.dll", CharSet = CharSet.Ansi, SetLastError = true)] static extern IntPtr GetProcAddress(IntPtr mod, string name);
    [DllImport("user32.dll")] static extern bool EnumDesktopWindows(IntPtr d, EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);

    static readonly Dictionary<string, ushort> Buttons = new Dictionary<string, ushort>(StringComparer.OrdinalIgnoreCase) {
        {"DPAD_UP", 0x0001}, {"DPAD_DOWN", 0x0002}, {"DPAD_LEFT", 0x0004}, {"DPAD_RIGHT", 0x0008}, {"START", 0x0010},
        {"BACK", 0x0020}, {"LS", 0x0040}, {"RS", 0x0080}, {"LB", 0x0100}, {"RB", 0x0200},
        {"A", 0x1000}, {"B", 0x2000}, {"X", 0x4000}, {"Y", 0x8000} };

    // Block offsets (xinput1_4.c): magic 0, connected 4, packet 8, buttons 12, lt 14, rt 15, lx 16, ly 18, rx 20, ry 22,
    // get_calls 24, set_calls 28.
    static IntPtr proc, block; static uint packet = 1; static ushort buttons; static byte lt, rt; static short lx, ly, rx, ry;
    static StringBuilder log; static Stopwatch clock;

    static string ObjName(IntPtr h) { var sb = new StringBuilder(256); int n; GetUserObjectInformation(h, 2, sb, 512, out n); return sb.ToString(); }
    static void Log(string s) { log.AppendLine(clock.Elapsed.TotalSeconds.ToString("000.00") + " " + s); }

    static void Push() {
        packet++;
        var b = new byte[16];
        BitConverter.GetBytes(packet).CopyTo(b, 0); BitConverter.GetBytes(buttons).CopyTo(b, 4); b[6] = lt; b[7] = rt;
        BitConverter.GetBytes(lx).CopyTo(b, 8); BitConverter.GetBytes(ly).CopyTo(b, 10);
        BitConverter.GetBytes(rx).CopyTo(b, 12); BitConverter.GetBytes(ry).CopyTo(b, 14);
        IntPtr w; if (!WriteProcessMemory(proc, block + 8, b, (IntPtr)16, out w)) throw new Exception("WriteProcessMemory " + Marshal.GetLastWin32Error());
    }
    static uint[] Counters() {
        var b = new byte[32]; IntPtr r;
        if (!ReadProcessMemory(proc, block, b, (IntPtr)32, out r)) throw new Exception("ReadProcessMemory " + Marshal.GetLastWin32Error());
        return new uint[] { BitConverter.ToUInt32(b, 0), BitConverter.ToUInt32(b, 4), BitConverter.ToUInt32(b, 24), BitConverter.ToUInt32(b, 28) };
    }
    static ushort Mask(string names) { ushort m = 0; foreach (var n in names.Split('+')) m |= Buttons[n]; return m; }

    static void Shot(IntPtr hwnd, string path) {
        RECT rr; GetWindowRect(hwnd, out rr); int ww = rr.Right - rr.Left, hh = rr.Bottom - rr.Top;
        using (var bmp = new Bitmap(ww, hh, PixelFormat.Format32bppArgb)) {
            using (var g = Graphics.FromImage(bmp)) { IntPtr hdc = g.GetHdc(); PrintWindow(hwnd, hdc, 2); g.ReleaseHdc(hdc); }
            bmp.Save(path, ImageFormat.Png);
        }
    }

    // #2330: keyboard messages posted to the game window (for a PC whose application control refuses the stand-in DLL):
    // the window is told it is active (WM_ACTIVATEAPP, WM_ACTIVATE), then WM_KEYDOWN / WM_KEYUP with the key's scan code.
    static void Key(IntPtr hwnd, uint vk, bool down) {
        uint scan = MapVirtualKey(vk, 0);
        long l = 1 | ((long)scan << 16) | (down ? 0 : (3L << 30));
        PostMessage(hwnd, down ? 0x0100u : 0x0101u, (IntPtr)vk, (IntPtr)l);
    }
    static void Activate(IntPtr hwnd) {
        PostMessage(hwnd, 0x001C /* WM_ACTIVATEAPP */, (IntPtr)1, IntPtr.Zero);
        PostMessage(hwnd, 0x0006 /* WM_ACTIVATE */, (IntPtr)1 /* WA_ACTIVE */, IntPtr.Zero);
        PostMessage(hwnd, 0x0007 /* WM_SETFOCUS */, IntPtr.Zero, IntPtr.Zero);
    }
    static uint Vk(string k) {
        if (k.Length == 1) return (uint)char.ToUpperInvariant(k[0]);
        switch (k.ToUpperInvariant()) { case "LEFT": return 0x25; case "UP": return 0x26; case "RIGHT": return 0x27; case "DOWN": return 0x28;
            case "SPACE": return 0x20; case "ESC": return 0x1B; case "SHIFT": return 0x10; default: return Convert.ToUInt32(k, 16); }
    }

    // Steps, one per line (# comments): wait MS | shot NAME | tap BTN[+BTN] [MS] | down BTN | up BTN |
    // trigger L|R VALUE MS | stick L|R X Y MS | stats LABEL | connect 0|1 | activate | key KEY MS (#2330: keyboard)
    static void Play(string[] steps, IntPtr hwnd, string outDir) {
        foreach (var raw in steps) {
            var line = raw.Split('#')[0].Trim(); if (line.Length == 0) continue;
            var p = line.Split((char[])null, StringSplitOptions.RemoveEmptyEntries);
            switch (p[0]) {
                case "wait": Thread.Sleep(int.Parse(p[1])); break;
                case "shot": Shot(hwnd, Path.Combine(outDir, p[1] + ".png")); Log("shot " + p[1]); break;
                case "tap": {
                    ushort m = Mask(p[1]); int ms = p.Length > 2 ? int.Parse(p[2]) : 120;
                    buttons |= m; Push(); Thread.Sleep(ms); buttons &= (ushort)~m; Push(); Log("tap " + p[1] + " " + ms + " ms"); break; }
                case "down": buttons |= Mask(p[1]); Push(); Log("down " + p[1]); break;
                case "up": buttons &= (ushort)~Mask(p[1]); Push(); Log("up " + p[1]); break;
                case "trigger": {
                    byte v = byte.Parse(p[2]); int ms = int.Parse(p[3]);
                    if (p[1] == "L") lt = v; else rt = v; Push(); Thread.Sleep(ms);
                    if (p[1] == "L") lt = 0; else rt = 0; Push(); Log("trigger " + p[1] + " " + v + " " + ms + " ms"); break; }
                case "stick": {
                    short x = short.Parse(p[2]), y = short.Parse(p[3]); int ms = int.Parse(p[4]);
                    if (p[1] == "L") { lx = x; ly = y; } else { rx = x; ry = y; } Push(); Thread.Sleep(ms);
                    if (p[1] == "L") { lx = 0; ly = 0; } else { rx = 0; ry = 0; } Push(); Log("stick " + p[1] + " " + x + "," + y + " " + ms + " ms"); break; }
                case "activate": Activate(hwnd); Log("activate"); break;
                case "key": {
                    uint vk = Vk(p[1]); int ms = p.Length > 2 ? int.Parse(p[2]) : 120;
                    Key(hwnd, vk, true); int held = 0; while (held + 30 < ms) { Thread.Sleep(30); held += 30; Key(hwnd, vk, true); }
                    Thread.Sleep(Math.Max(0, ms - held)); Key(hwnd, vk, false); Log("key " + p[1] + " " + ms + " ms"); break; }
                case "connect": {
                    var b = BitConverter.GetBytes(uint.Parse(p[1])); IntPtr w; WriteProcessMemory(proc, block + 4, b, (IntPtr)4, out w);
                    Log("connect " + p[1]); break; }
                case "stats": { if (block == IntPtr.Zero) { Log("stats " + p[1] + ": no pad"); break; } var c = Counters(); Log("stats " + p[1] + ": XInputGetState calls " + c[2] + ", XInputSetState calls " + c[3]); break; }
                default: throw new Exception("unknown step: " + line);
            }
        }
    }

    public static string Run(string exe, string args, string dll, string scriptPath, string outDir)
    {
        log = new StringBuilder(); clock = Stopwatch.StartNew();
        Directory.CreateDirectory(outDir);
        string[] steps = File.ReadAllLines(scriptPath);
        // RVA of LundenPadBlock from the same file the game loads (it has no imports, so mapping it here is harmless).
        // dll "none": no test pad, keyboard steps only (#2330)
        bool pad = dll != "none"; long rva = 0;
        if (pad) {
            IntPtr mine = LoadLibraryEx(dll, IntPtr.Zero, 0x00000001 /* DONT_RESOLVE_DLL_REFERENCES */);
            if (mine == IntPtr.Zero) throw new Exception("LoadLibraryEx " + Marshal.GetLastWin32Error());
            rva = (long)GetProcAddress(mine, "LundenPadBlock") - (long)mine;
            Log("LundenPadBlock RVA 0x" + rva.ToString("x"));
        }
        string station = ObjName(GetProcessWindowStation());
        string name = "Lunden2815-" + Guid.NewGuid().ToString("N").Substring(0, 8);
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
                proc = OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, false, pi.dwProcessId);
                if (proc == IntPtr.Zero) throw new Exception("OpenProcess " + Marshal.GetLastWin32Error());
                var sw = Stopwatch.StartNew(); IntPtr hwnd = IntPtr.Zero;
                while (sw.Elapsed.TotalSeconds < 150 && hwnd == IntPtr.Zero && !game.HasExited) {
                    IntPtr found = IntPtr.Zero; uint gid = (uint)game.Id;
                    EnumDesktopWindows(desk, (x, l) => { uint o; GetWindowThreadProcessId(x, out o); var c = new StringBuilder(64); GetClassName(x, c, 64);
                        if (o == gid && c.ToString() == "UnrealWindow" && IsWindowVisible(x)) { found = x; return false; } return true; }, IntPtr.Zero);
                    hwnd = found; Thread.Sleep(200);
                }
                if (hwnd == IntPtr.Zero) throw new Exception("no UnrealWindow");
                Log("window");
                string loaded = null;
                if (!pad) { Play(steps, hwnd, outDir); return; }
                while (sw.Elapsed.TotalSeconds < 180 && loaded == null) {
                    game.Refresh();
                    foreach (ProcessModule m in game.Modules)
                        if (m.ModuleName.Equals("xinput1_4.dll", StringComparison.OrdinalIgnoreCase)) { loaded = m.FileName; block = m.BaseAddress + (int)rva; }
                    if (loaded == null) Thread.Sleep(500);
                }
                if (loaded == null) throw new Exception("xinput1_4.dll never loaded");
                Log("xinput1_4.dll loaded from " + loaded);
                if (!string.Equals(Path.GetFullPath(loaded), Path.GetFullPath(dll), StringComparison.OrdinalIgnoreCase))
                    throw new Exception("the game loaded another xinput1_4.dll: " + loaded);
                var c0 = Counters();
                if (c0[0] != 0x4450414c) throw new Exception("no LPAD block at the export: 0x" + c0[0].ToString("x"));
                Push();
                Play(steps, hwnd, outDir);
            } catch (Exception ex) { failure = ex; }
        });
        t.Start(); t.Join();
        try { if (game != null && !game.HasExited) { game.Kill(); game.WaitForExit(20000); Log("killed"); } }
        finally { CloseDesktop(desk); if (proc != IntPtr.Zero) CloseHandle(proc); }
        if (failure != null) Log("error " + failure.Message);
        return log.ToString();
    }
}
