// #2673: read-only verification of the installed signed Windows Lunden build + isolated PlayerBridge
// against a local loopback Worker (/players). Never writes to %LOCALAPPDATA%\Programs\Lunden,
// %LOCALAPPDATA%\Lunden or the production Worker.
//   start <installRoot> <userData> <ws://127.0.0.1:.../players> <commandFile> <stopFile>
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using Lunden.Launcher;

if (!OperatingSystem.IsWindows()) throw new InvalidOperationException("Run on Windows.");
if (args.Length != 6 || args[0] != "start")
    throw new ArgumentException("usage: start <installRoot> <userData> <ws test room> <commandFile> <stopFile>");

var (root, userData, room, commandFile, stopFile) = (
    Path.GetFullPath(args[1]), Path.GetFullPath(args[2]), args[3], Path.GetFullPath(args[4]), Path.GetFullPath(args[5]));

var signed = typeof(UpdateStore).Assembly;
using var key = ECDsa.Create();
using (var resource = signed.GetManifestResourceStream("Lunden.ManifestKey.pem")
    ?? throw new InvalidDataException("No embedded manifest key."))
using (var reader = new StreamReader(resource))
    key.ImportFromPem(await reader.ReadToEndAsync());

var publisher = SignerIdentity.Compiled;
string launcherExe = Path.Combine(root, "Lunden.exe");
Authenticode.Verify(launcherExe, publisher);

using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(10) };
var store = new UpdateStore(root, http, (file, manifest, stock) => StockRuntime.Verify(file, manifest, stock, publisher));
const string Channel = "stable";

// Purely read-only load & cryptographic verification (no store.Lock() so Programs\Lunden is untouched).
var state = store.Load(Channel);
var active = state.Active ?? throw new InvalidOperationException("No active installation found in " + root);
string entry = await store.VerifyInstalled(active, key, Channel, default);

Directory.CreateDirectory(userData);
var info = GameProcess.StartInfo(store.GameFile(active, ""), entry, userData);
await using var bridge = PlayerBridge.Open(userData, new Uri(room));
info.ArgumentList.Add(bridge.GameArgument);

var receipt = new {
    installRoot = root,
    appVersion = active.AppVersion,
    contentVersion = active.ContentVersion,
    published = active.Published.ToString("O"),
    manifestHash = active.ManifestHash.ToLowerInvariant(),
    launcherFileVersion = FileVersionInfo.GetVersionInfo(launcherExe).FileVersion,
    launcherSha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(launcherExe))).ToLowerInvariant(),
    harnessAssemblySha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(signed.Location))).ToLowerInvariant(),
    authenticode = "verified (SignerIdentity.Compiled)",
    gameExe = info.FileName,
    bridgeDirectory = bridge.DirectoryPath,
    room,
};

File.WriteAllLines(commandFile, [
    info.FileName,
    string.Join(" ", info.ArgumentList.Select(a => a.Contains(' ') ? "\"" + a + "\"" : a)),
    bridge.DirectoryPath,
    JsonSerializer.Serialize(receipt),
]);
Console.WriteLine("verified " + active.AppVersion + "/" + active.ContentVersion + " bridge=" + bridge.DirectoryPath);
while (!File.Exists(stopFile)) await Task.Delay(150);
Console.WriteLine("stopping bridge");
