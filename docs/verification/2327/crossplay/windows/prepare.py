"""Generate the private Windows probe from the original #2632 WASAPI/desktop harness."""
from pathlib import Path
import sys
import shutil

src = Path(__file__).resolve().parents[3] / '2632/scripts'
dst = Path(sys.argv[1])
dst.mkdir(exist_ok=True, parents=True)
shutil.copyfile(src/'tap.ps1', dst/'tap.ps1')
s = (src/'AudioTap.cs').read_text()
s = s.replace('Lunden2632-', 'Lunden2327-').replace('0x10000000;', '0x00ff;')
s = s.replace('Process game = null;', 'IntPtr handle = IntPtr.Zero; Process game = null;')
s = s.replace('CloseHandle(pi.hProcess);', 'handle = pi.hProcess;')
s = s.replace('finally { CloseDesktop(desk); }', 'finally { if (handle != IntPtr.Zero) CloseHandle(handle); CloseDesktop(desk); }')
s = s.replace('    // Start exe', '''    [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr process, out uint code);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint msg, IntPtr key, IntPtr data);
    [DllImport("user32.dll")] static extern uint MapVirtualKey(uint key, uint kind);
    static void Press(IntPtr hwnd, uint pid, int key, int duration) {
        uint owner; GetWindowThreadProcessId(hwnd, out owner);
        if (owner != pid || !new List<int>{13,27,32,65,68,69,83,87}.Contains(key) || duration<30 || duration>5000)
            throw new Exception("Invalid key or target");
        int data = 1 | (int)(MapVirtualKey((uint)key,0)<<16);
        PostMessage(hwnd,0x100,(IntPtr)key,(IntPtr)data);
        Thread.Sleep(duration);
        PostMessage(hwnd,0x101,(IntPtr)key,(IntPtr)(data | unchecked((int)0xc0000000)));
    }
    // Start exe''')
s = s.replace('while (capThread.IsAlive) {','while (!game.HasExited && sw.Elapsed.TotalSeconds < seconds) {')
i = s.index('                    if (hwnd != IntPtr.Zero && next')
j = s.index('                    Thread.Sleep(100);', i)
s = s[:i]+'''                    string action = outPrefix + ".cmd";
                    if (hwnd != IntPtr.Zero && File.Exists(action)) {
                        string[] cmdline=File.ReadAllText(action).Trim().Split(' ');
                        File.Delete(action);
                        File.AppendAllText(outPrefix + ".events", DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()+" "+String.Join(" ",cmdline)+Environment.NewLine);
                        if (cmdline[0]=="close") break;
                        if (cmdline[0]=="key") Press(hwnd,pid,int.Parse(cmdline[1]),int.Parse(cmdline[2]));
                        if (cmdline[0]=="shot") {
                            int number=int.Parse(cmdline[1]);
                            uint owner; GetWindowThreadProcessId(hwnd,out owner);
                            if (owner!=pid) throw new Exception("Wrong window");
                            RECT rr; GetWindowRect(hwnd, out rr); int ww = rr.Right - rr.Left, hh = rr.Bottom - rr.Top;
                            using (var bmp=new Bitmap(ww, hh, PixelFormat.Format32bppArgb)) {
                                using (var g=Graphics.FromImage(bmp)) {
                                    IntPtr dc=g.GetHdc(); bool printed=PrintWindow(hwnd,dc,2); g.ReleaseHdc(dc);
                                    if (!printed) throw new Exception("Could not capture");
                                }
                                bmp.Save(outPrefix + "-" + number + ".png",ImageFormat.Png);
                            }
                        }
                        File.AppendAllText(outPrefix + ".done",String.Join(" ",cmdline)+Environment.NewLine);
                    }
''' + s[j:]
s = s.replace('if (capFail != null) throw capFail;', '''guard.Join(1000);
                if (LastBefore >= 0) SetSessionVolume(pid, LastBefore);
                capThread.Join(5000);
                if (capFail != null) throw capFail;''')
s = s.replace('WriteWav(outPrefix + ".wav", audio, ch, 48000);','''using(var output=new StreamWriter(outPrefix+".levels")) {
                    for(int i=0;i<audio.Length;i+=4800*ch) {
                        int end=Math.Min(i+4800*ch,audio.Length); double sum=0, peak=0;
                        for(int k=i;k<end;k++){sum+=audio[k]*audio[k];peak=Math.Max(peak,Math.Abs(audio[k]));}
                        output.WriteLine(String.Format(System.Globalization.CultureInfo.InvariantCulture,"{0} {1} {2}",
                            t0+i/(48*ch),Math.Sqrt(sum/(end-i)),peak));
                    }
                }''')
s = s.replace('game.Kill(); game.WaitForExit(20000); log.Append("killed; ");','''EnumDesktopWindows(desk, (x,l) => {
            uint owner; GetWindowThreadProcessId(x,out owner); var cls=new StringBuilder(64); GetClassName(x,cls,64);
            if(owner==game.Id && cls.ToString()=="UnrealWindow") PostMessage(x,0x10,IntPtr.Zero,IntPtr.Zero);
            return true;
        },IntPtr.Zero);
        if(!game.WaitForExit(45000)) throw new Exception("WM_CLOSE timeout");
        uint code; if (!GetExitCodeProcess(handle,out code)) throw new Exception("Missing exit code");
        log.Append("exit "+code+"; ");''')
s = s.replace('int next = 0;', '')
s = s.replace('if (was != volume) LastBefore = was;', 'if (LastBefore < 0) LastBefore = was;')
s = s.replace('while (!game.HasExited && sw.Elapsed.TotalSeconds < seconds) {',
              'try { while (!game.HasExited && sw.Elapsed.TotalSeconds < seconds) {')
i = s.index('                stop = true;\n                guard.Join(1000);')
j = s.index('                if (capFail != null)', i)
s = s[:i]+'''                } finally {
                    stop = true;
                    guard.Join(1000);
                    if (LastBefore >= 0 && !game.HasExited) SetSessionVolume(pid, LastBefore);
                    capThread.Join(5000);
                }
''' + s[j:]
s = s.replace('if (failure != null) log.Append("error " + failure.Message);',
              'if (failure != null) throw failure;')
assert 'game.Kill' not in s and 'WM_CLOSE' in s
(dst/'AudioTap.cs').write_text(s)
