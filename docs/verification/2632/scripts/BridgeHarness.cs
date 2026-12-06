// #2632: open the launcher's real PlayerBridge against a local /players Worker and print the
// bridge directory as a Windows path for -LundenPlayersBridge. Runs until stdin closes or "quit".
using Lunden.Launcher;
string userData = args[0]; var room = new Uri(args[1]);
await using var bridge = PlayerBridge.Open(userData, room);
string dir = bridge.DirectoryPath;
string win = dir.StartsWith("/mnt/c/") ? "C:\\" + dir[7..].Replace('/', '\\') : dir;
string arg = "-LundenPlayersBridge=" + win.Replace("%", "%25").Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");
Console.WriteLine("BRIDGE " + arg);
Console.Out.Flush();
while (Console.ReadLine() is string line && line != "quit") { }
