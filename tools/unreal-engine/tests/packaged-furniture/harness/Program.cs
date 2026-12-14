// #2649: install a signed Windows release into an isolated folder and run the signed launcher's own player and
// furniture bridge against a local Worker (cloudflare/dev.mjs), using the managed code extracted from the signed
// Lunden.exe (see ../run.sh). Nothing touches %LOCALAPPDATA%\Programs\Lunden, %LOCALAPPDATA%\Lunden or the
// production Worker: PlayerBridge.Open only accepts a loopback ws://…/players test room and then sends the layout
// requests to http://<same host>/furniture.
//   install <root> <manifest url> <version> <content>   verified install via UpdateStore, signed launcher next to it
//   start <root> <userData> <ws test room|offline> <command file> <stop file>
//       verifies the installed release, writes the game's command line (the launcher's GameProcess.StartInfo plus the
//       bridge argument) to <command file>, keeps the bridge open until <stop file> exists, then closes it.
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using Lunden.Launcher;

if (!OperatingSystem.IsWindows()) throw new InvalidOperationException("Run on Windows.");
var signed = typeof(UpdateStore).Assembly;
using var key = ECDsa.Create();
using (var resource = signed.GetManifestResourceStream("Lunden.ManifestKey.pem") ?? throw new InvalidDataException("No manifest key."))
using (var reader = new StreamReader(resource)) key.ImportFromPem(await reader.ReadToEndAsync());
var publisher = SignerIdentity.Compiled;
string root = Path.GetFullPath(args[1]);
using var http = new HttpClient { Timeout = TimeSpan.FromMinutes(5) };
var store = new UpdateStore(root, http, (file, manifest, stock) => StockRuntime.Verify(file, manifest, stock, publisher));
const string Channel = "stable";

if (args[0] == "install") {
    var (url, version, content) = (args[2], args[3], int.Parse(args[4]));
    byte[] bytes = await http.GetByteArrayAsync(url), signature = await http.GetByteArrayAsync(url + ".sig");
    var manifest = ReleaseManifest.Read(bytes, signature, key, Channel);
    if (manifest.App.Version != version || manifest.Content.Version != content)
        throw new InvalidOperationException($"Expected {version}/{content}, got {manifest.App.Version}/{manifest.Content.Version}.");
    using (store.Lock()) {
        var state = store.Load(Channel);
        var installed = await store.Apply(manifest, bytes, signature, state, false, default);
        await store.VerifyInstalled(installed, key, Channel, default);
        store.Confirm(store.Load(Channel));
        var launcher = new ReleaseFile("Lunden.exe", manifest.Launcher.Url, manifest.Launcher.Size, manifest.Launcher.Sha256, true);
        string exe = Path.Combine(root, "Lunden.exe");
        await store.Download(launcher, exe, exe + ".partial", default);
        Authenticode.Verify(exe, publisher);
        var receipt = new {
            app = installed.AppVersion, content = installed.ContentVersion, published = installed.Published,
            manifestSha256 = installed.ManifestHash, launcher = manifest.Launcher.Version, launcherSha256 = manifest.Launcher.Sha256,
            launcherFileVersion = FileVersionInfo.GetVersionInfo(exe).FileVersion, authenticode = "verified (SignerIdentity.Compiled)",
            harnessAssemblySha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(signed.Location))).ToLowerInvariant(),
            files = manifest.Files.Count(),
        };
        Console.WriteLine(JsonSerializer.Serialize(receipt, new JsonSerializerOptions { WriteIndented = true }));
    }
    return;
}

if (args[0] != "start") throw new ArgumentException("install or start");
var (userData, room, commandFile, stopFile) = (Path.GetFullPath(args[2]), args[3], args[4], args[5]);
Installation active;
string entry;
using (store.Lock()) {
    var state = store.Load(Channel);
    active = state.Active ?? throw new InvalidOperationException("Nothing installed.");
    entry = await store.VerifyInstalled(active, key, Channel, default);
}
Directory.CreateDirectory(userData);
var info = GameProcess.StartInfo(store.GameFile(active, ""), entry, userData);
PlayerBridge? bridge = room == "offline" ? null : PlayerBridge.Open(userData, new Uri(room));
// #2884: LUNDEN_SYNTHETIC_CODE unlocks the game's editing mode without the real code, through the bridge's own test hook.
// The local Worker still refuses every write with it, so this only shows selecting and previewing.
if (bridge != null && Environment.GetEnvironmentVariable("LUNDEN_SYNTHETIC_CODE") is { Length: > 0 } synthetic)
    typeof(PlayerBridge).GetField("layout", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)!
        .SetValue(bridge, new FurnitureLayoutBridge(bridge.DirectoryPath, default, endpoint: new Uri("http://" + new Uri(room).Authority + "/furniture"),
            codeCheck: code => code == synthetic ? new FurnitureCredential(1, "synthetic") : null));
if (bridge != null) info.ArgumentList.Add(bridge.GameArgument);
File.WriteAllLines(commandFile, [info.FileName, string.Join(" ", info.ArgumentList.Select(a => a.Contains(' ') ? "\"" + a + "\"" : a)),
    $"{active.AppVersion} content {active.ContentVersion} manifest {active.ManifestHash.ToLowerInvariant()}"]);
Console.WriteLine($"verified {active.AppVersion}/{active.ContentVersion}; bridge {(bridge == null ? "off (offline start)" : bridge.DirectoryPath)}");
while (!File.Exists(stopFile)) await Task.Delay(250);
if (bridge != null) await bridge.DisposeAsync();
Console.WriteLine("bridge closed");
