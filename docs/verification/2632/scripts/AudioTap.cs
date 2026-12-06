using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

// #2632: start the packaged game on a private desktop, turn its own Windows audio session down
// (never the user's speakers), and record that process tree's output with WASAPI process loopback.
// Based on #2591's GameShot.cs. Run from an MTA PowerShell.

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator { int EnumAudioEndpoints(int f, int m, out IntPtr c); int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice d); }
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice { int Activate(ref Guid iid, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionManager2 { int GetAudioSessionControl(IntPtr g, int f, out IntPtr c); int GetSimpleAudioVolume(IntPtr g, int f, out IntPtr v); int GetSessionEnumerator(out IAudioSessionEnumerator e); }
[ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionEnumerator { int GetCount(out int n); int GetSession(int i, out IAudioSessionControl2 s); }
[ComImport, Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionControl2 {
    int GetState(out int s); int GetDisplayName(out IntPtr n); int SetDisplayName(string n, ref Guid g); int GetIconPath(out IntPtr p); int SetIconPath(string p, ref Guid g);
    int GetGroupingParam(out Guid g); int SetGroupingParam(ref Guid g, ref Guid c); int RegisterAudioSessionNotification(IntPtr n); int UnregisterAudioSessionNotification(IntPtr n);
    int GetSessionIdentifier(out IntPtr s); int GetSessionInstanceIdentifier(out IntPtr s); int GetProcessId(out uint pid);
}
[ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISimpleAudioVolume { int SetMasterVolume(float v, ref Guid g); int GetMasterVolume(out float v); int SetMute(bool m, ref Guid g); int GetMute(out bool m); }
[ComImport, Guid("72A22D78-CDE4-431D-B8CC-843A71199B6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IActivateAudioInterfaceAsyncOperation { int GetActivateResult(out int hr, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[ComImport, Guid("41D949AB-9862-444A-80F6-C261334DA5EB"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IActivateAudioInterfaceCompletionHandler { void ActivateCompleted(IActivateAudioInterfaceAsyncOperation op); }
[ComImport, Guid("94ea2b94-e9cc-49e0-c0ff-ee64ca8f5b90"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IAgileObject { }
[ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioClient {
    int Initialize(int share, uint flags, long dur, long per, IntPtr fmt, IntPtr session); int GetBufferSize(out uint n); int GetStreamLatency(out long l); int GetCurrentPadding(out uint p);
    int IsFormatSupported(int s, IntPtr f, out IntPtr c); int GetMixFormat(out IntPtr f); int GetDevicePeriod(out long a, out long b); int Start(); int Stop(); int Reset();
    int SetEventHandle(IntPtr h); int GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object o);
}
[ComImport, Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioCaptureClient { int GetBuffer(out IntPtr d, out uint frames, out uint flags, out ulong pos, out ulong qpc); int ReleaseBuffer(uint n); int GetNextPacketSize(out uint n); }

[ComVisible(true), ClassInterface(ClassInterfaceType.None)]
public class TapHandler : IActivateAudioInterfaceCompletionHandler, IAgileObject
{
    public readonly ManualResetEvent Done = new ManualResetEvent(false);
    public object Client; public int Hr;
    public void ActivateCompleted(IActivateAudioInterfaceAsyncOperation op) { int hr; object o; op.GetActivateResult(out hr, out o); Hr = hr; Client = o; Done.Set(); }
}

public static class AudioTap
{
    public static float LastBefore = -1;
    [DllImport("Mmdevapi.dll", ExactSpelling = true, PreserveSig = false)]
    static extern void ActivateAudioInterfaceAsync([MarshalAs(UnmanagedType.LPWStr)] string path, ref Guid iid, IntPtr p, IActivateAudioInterfaceCompletionHandler h, out IActivateAudioInterfaceAsyncOperation op);
    [DllImport("kernel32.dll")] static extern IntPtr CreateEvent(IntPtr a, bool manual, bool initial, string name);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr h, uint ms);

    // Set the volume of every session owned by pid on the default render endpoint; returns how many.
    public static int SetSessionVolume(uint pid, float volume)
    {
        var e = (IMMDeviceEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
        IMMDevice dev; e.GetDefaultAudioEndpoint(0, 1, out dev);
        var iid = typeof(IAudioSessionManager2).GUID; object o; dev.Activate(ref iid, 23, IntPtr.Zero, out o);
        var mgr = (IAudioSessionManager2)o; IAudioSessionEnumerator en; mgr.GetSessionEnumerator(out en);
        int n; en.GetCount(out n); int hits = 0; var ctx = Guid.Empty;
        for (int i = 0; i < n; i++) {
            IAudioSessionControl2 s; en.GetSession(i, out s); uint p; s.GetProcessId(out p);
            if (p != pid) continue;
            var v = (ISimpleAudioVolume)s; float was; v.GetMasterVolume(out was); if (was != volume) LastBefore = was; v.SetMasterVolume(volume, ref ctx); hits++;
        }
        return hits;
    }

    public static float[] Capture(uint pid, int seconds, Func<bool> keepGoing, out long startUnixMs, out int channels)
    {
        channels = 2; const int rate = 48000;
        var prm = Marshal.AllocHGlobal(12); Marshal.WriteInt32(prm, 0, 1); Marshal.WriteInt32(prm, 4, (int)pid); Marshal.WriteInt32(prm, 8, 0);
        var pv = Marshal.AllocHGlobal(24); for (int i = 0; i < 24; i++) Marshal.WriteByte(pv, i, 0);
        Marshal.WriteInt16(pv, 0, 65); Marshal.WriteInt32(pv, 8, 12); Marshal.WriteIntPtr(pv, 16, prm);
        var h = new TapHandler(); var iid = typeof(IAudioClient).GUID; IActivateAudioInterfaceAsyncOperation op;
        ActivateAudioInterfaceAsync("VAD\\Process_Loopback", ref iid, pv, h, out op);
        if (!h.Done.WaitOne(10000) || h.Hr != 0) throw new Exception("activate hr " + h.Hr.ToString("X"));
        var client = (IAudioClient)h.Client;
        var fmt = Marshal.AllocHGlobal(18);
        Marshal.WriteInt16(fmt, 0, 3); Marshal.WriteInt16(fmt, 2, 2); Marshal.WriteInt32(fmt, 4, rate); Marshal.WriteInt32(fmt, 8, rate * 8);
        Marshal.WriteInt16(fmt, 12, 8); Marshal.WriteInt16(fmt, 14, 32); Marshal.WriteInt16(fmt, 16, 0);
        int hr = client.Initialize(0, 0x20000 | 0x40000 | 0x80000000, 2000000, 0, fmt, IntPtr.Zero);
        if (hr != 0) throw new Exception("Initialize " + hr.ToString("X"));
        var ev = CreateEvent(IntPtr.Zero, false, false, null); client.SetEventHandle(ev);
        var cid = typeof(IAudioCaptureClient).GUID; object co; client.GetService(ref cid, out co); var cap = (IAudioCaptureClient)co;
        var data = new List<float>(rate * 2 * seconds);
        client.Start(); startUnixMs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        var sw = Stopwatch.StartNew(); var tmp = new float[48000 * 2];
        while (sw.Elapsed.TotalSeconds < seconds && keepGoing()) {
            WaitForSingleObject(ev, 200);
            uint size; cap.GetNextPacketSize(out size);
            while (size > 0) {
                IntPtr d; uint frames, flags; ulong pos, qpc; cap.GetBuffer(out d, out frames, out flags, out pos, out qpc);
                int count = (int)frames * 2; if (tmp.Length < count) tmp = new float[count];
                if ((flags & 2) != 0) Array.Clear(tmp, 0, count); else Marshal.Copy(d, tmp, 0, count);
                for (int i = 0; i < count; i++) data.Add(tmp[i]);
                cap.ReleaseBuffer(frames); cap.GetNextPacketSize(out size);
            }
        }
        client.Stop();
        return data.ToArray();
    }

    public static void WriteWav(string path, float[] s, int ch, int rate)
    {
        using (var w = new BinaryWriter(File.Create(path))) {
            w.Write(Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + s.Length * 4); w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
            w.Write(16); w.Write((short)3); w.Write((short)ch); w.Write(rate); w.Write(rate * ch * 4); w.Write((short)(ch * 4)); w.Write((short)32);
            w.Write(Encoding.ASCII.GetBytes("data")); w.Write(s.Length * 4); foreach (var x in s) w.Write(x);
        }
    }

    // --- private desktop launch (from #2591 GameShot.cs) ---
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
    [DllImport("kernel32.dll")] static extern uint ResumeThread(IntPtr h);
    [DllImport("user32.dll")] static extern bool EnumDesktopWindows(IntPtr d, EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
    static string ObjName(IntPtr h) { var sb = new StringBuilder(256); int n; GetUserObjectInformation(h, 2, sb, 512, out n); return sb.ToString(); }

    // Start exe with args (suspended until the capture is attached), record `seconds` of its audio
    // with its session at `volume`, take window shots at the listed seconds, then stop it.
    public static string Run(string exe, string args, string outPrefix, int seconds, float volume, string shotSeconds)
    {
        var log = new StringBuilder();
        string station = ObjName(GetProcessWindowStation());
        string name = "Lunden2632-" + Guid.NewGuid().ToString("N").Substring(0, 8);
        IntPtr desk = CreateDesktop(name, IntPtr.Zero, IntPtr.Zero, 0, GENERIC_ALL, IntPtr.Zero);
        if (desk == IntPtr.Zero) throw new Exception("CreateDesktop " + Marshal.GetLastWin32Error());
        Process game = null; Exception failure = null; bool stop = false;
        var t = new Thread(() => {
            try {
                if (!SetThreadDesktop(desk)) throw new Exception("SetThreadDesktop " + Marshal.GetLastWin32Error());
                var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(si); si.lpDesktop = station + "\\" + name;
                PROCESS_INFORMATION pi;
                var cmd = new StringBuilder("\"" + exe + "\" " + args);
                if (!CreateProcess(exe, cmd, IntPtr.Zero, IntPtr.Zero, false, 4 /*CREATE_SUSPENDED*/, IntPtr.Zero, Path.GetDirectoryName(exe), ref si, out pi))
                    throw new Exception("CreateProcess " + Marshal.GetLastWin32Error());
                game = Process.GetProcessById(pi.dwProcessId); log.Append("pid " + pi.dwProcessId + "; ");
                uint pid = (uint)pi.dwProcessId;
                // Volume guard: lower the game's session as soon as it exists, and keep it lowered.
                var guard = new Thread(() => { int seen = 0; while (!stop) { try { int n = SetSessionVolume(pid, volume); if (n > seen) { seen = n; lock (log) log.Append("session lowered at " + DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() + " (volume before " + LastBefore + "); "); } } catch { } Thread.Sleep(20); } });
                guard.SetApartmentState(ApartmentState.MTA); guard.IsBackground = true; guard.Start();
                float[] audio = null; long t0 = 0; int ch = 2; Exception capFail = null;
                var capThread = new Thread(() => { try { audio = Capture(pid, seconds, () => !stop && !game.HasExited, out t0, out ch); } catch (Exception ex) { capFail = ex; } });
                capThread.SetApartmentState(ApartmentState.MTA); capThread.Start();
                Thread.Sleep(500);
                ResumeThread(pi.hThread); CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
                var sw = Stopwatch.StartNew(); IntPtr hwnd = IntPtr.Zero;
                var shots = new List<int>(); foreach (var x in shotSeconds.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries)) shots.Add(int.Parse(x));
                int next = 0;
                while (capThread.IsAlive) {
                    if (hwnd == IntPtr.Zero) {
                        IntPtr found = IntPtr.Zero; uint gid = (uint)game.Id;
                        EnumDesktopWindows(desk, (x, l) => { uint o; GetWindowThreadProcessId(x, out o); var c = new StringBuilder(64); GetClassName(x, c, 64);
                            if (o == gid && c.ToString() == "UnrealWindow" && IsWindowVisible(x)) { found = x; return false; } return true; }, IntPtr.Zero);
                        if (found != IntPtr.Zero) { hwnd = found; lock (log) log.Append("window after " + sw.Elapsed.TotalSeconds.ToString("0.0") + " s; "); }
                    }
                    if (hwnd != IntPtr.Zero && next < shots.Count && sw.Elapsed.TotalSeconds >= shots[next]) {
                        RECT rr; GetWindowRect(hwnd, out rr); int ww = rr.Right - rr.Left, hh = rr.Bottom - rr.Top;
                        using (var bmp = new Bitmap(ww, hh, PixelFormat.Format32bppArgb)) { using (var g = Graphics.FromImage(bmp)) { IntPtr hdc = g.GetHdc(); PrintWindow(hwnd, hdc, 2); g.ReleaseHdc(hdc); } bmp.Save(outPrefix + "-" + shots[next] + "s.png", ImageFormat.Png); }
                        next++;
                    }
                    Thread.Sleep(100);
                }
                stop = true;
                if (capFail != null) throw capFail;
                WriteWav(outPrefix + ".wav", audio, ch, 48000);
                lock (log) log.Append("captureStartUnixMs " + t0 + "; frames " + (audio.Length / ch) + "; ");
            } catch (Exception ex) { failure = ex; stop = true; }
        });
        t.SetApartmentState(ApartmentState.MTA); t.Start(); t.Join();
        try { if (game != null && !game.HasExited) { game.Kill(); game.WaitForExit(20000); log.Append("killed; "); } }
        finally { CloseDesktop(desk); }
        if (failure != null) log.Append("error " + failure.Message);
        return log.ToString();
    }
}
