using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;

var configPath = Path.GetFullPath(args[0]);
var config = JsonSerializer.Deserialize<Dictionary<string,string>>(File.ReadAllText(configPath))!;
string phase = args[1], work = config["work"], root = Path.Combine(work, "install");
Directory.CreateDirectory(work);
var result = new Dictionary<string,object?> {
    ["sourceCommit"] = config["sourceCommit"], ["phase"] = phase,
    ["completed"] = false, ["passed"] = false
};
string output = Path.Combine(work, phase + "-result.json");
var timer = Stopwatch.StartNew();
void Write() => File.WriteAllText(output, JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }) + "\n");
string Hash(string file) => Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(file))).ToLowerInvariant();
void Require(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }
Write();
try {
    string keyPath = config["publicKey"];
    Require(Hash(keyPath) == "2d03f1dc6fb5c7365dab1a5ece1738dfca2a408d6cbbb5b82be22ae09b4271ba", "Unexpected official public key");
    using var key = ECDsa.Create(); key.ImportFromPem(File.ReadAllText(keyPath));
    using var handler = new Requests { Offline = phase == "offline" };
    using var http = new HttpClient(handler) { Timeout = TimeSpan.FromMinutes(5) };
    var store = new UpdateStore(root, http, (_,_,_) => throw new Exception("Windows publisher verification on Linux"), "linux-x64");
    using var lease = store.Lock();
    string saved = Path.Combine(root, "Saved", "release-2527-preserve.sav");
    string userData = Path.Combine(work, "UserData");
    string playerSave = Path.Combine(userData, "Saved", "SaveGames", "release-2527-preserve.sav");
    string settings = Path.Combine(userData, "Saved", "Config", "Linux", "GameUserSettings.ini");
    byte[] sentinel = Encoding.UTF8.GetBytes("#2527 isolated real updater save preservation\n");
    result["sourceDllSHA256"] = Hash(typeof(ReleaseManifest).Assembly.Location);
    Require(Hash(typeof(ReleaseManifest).Assembly.Location) == "0b28334e8ac323b77547ce9a657554c0a9b351d97426f93ba3a79ca6fa267feb", "Unexpected preserved release-build source DLL");
    result["harnessDllSHA256"] = Hash(typeof(Program).Assembly.Location);
    result["before"] = store.Load("test");
    if (phase == "baseline") {
        Require(store.Load("test").Active == null, "Baseline requires a fresh isolated install");
        Directory.CreateDirectory(Path.GetDirectoryName(saved)!);
        File.WriteAllBytes(saved, sentinel);
    } else Require(File.ReadAllBytes(saved).SequenceEqual(sentinel), "Save sentinel changed before update/restart");
    if (phase == "candidate") {
        Require(!File.Exists(playerSave), "Candidate actual UserData save marker already exists");
        Directory.CreateDirectory(Path.GetDirectoryName(playerSave)!);
        File.WriteAllBytes(playerSave, sentinel);
        result["actualUserDataMarkerSeededBeforeApply"] = true;
        Require(!File.Exists(settings), "Candidate expected fresh private diagnostic settings");
        Directory.CreateDirectory(Path.GetDirectoryName(settings)!);
        File.Copy(config["diagnosticProfile"], settings);
        result["settingsSHA256BeforeApply"] = Hash(settings);
    }
    if (phase != "baseline") Require(File.ReadAllBytes(playerSave).SequenceEqual(sentinel), "Actual UserData save marker changed before update/restart");
    string manifestPath = config[phase == "baseline" ? "baseline" : "candidate"];
    if (phase != "offline") {
        byte[] bytes = File.ReadAllBytes(manifestPath), signature = File.ReadAllBytes(manifestPath + ".sig");
        var manifest = ReleaseManifest.Read(bytes, signature, key, "test", "linux-x64");
        Require(manifest.App.Version == (phase == "baseline" ? "0.3.2" : "0.3.3"), "Unexpected signed app version");
        Require(manifest.Content.Version == (phase == "baseline" ? 22 : 23), "Unexpected signed content version");
        result["manifestSHA256"] = Hash(manifestPath);
        result["manifestFiles"] = manifest.Files.Count();
        result["manifestMappedBytes"] = manifest.Files.Sum(f => f.Size);
        var before = store.Load("test");
        await store.Apply(manifest, bytes, signature, before, false, CancellationToken.None);
        if (phase == "candidate") {
            Require(Hash(settings) == Hash(config["diagnosticProfile"]), "Actual UserData settings changed during Apply");
            result["settingsBytePreservedAcrossApply"] = true;
        }
        var installed = store.Load("test");
        Require(installed.Pending && installed.Active != null, "Update did not create a pending complete installation");
        await store.VerifyInstalled(installed.Active!, key, "test", CancellationToken.None);
        if (phase == "baseline") {
            // Seed an already accepted prior release. No baseline game-start claim.
            store.Confirm(installed);
            result["baselineConfirmationSeeded"] = true;
            result["gameStarted"] = false;
        } else {
            Require(before.Active?.AppVersion == "0.3.2", "Expected genuine update from 0.3.2");
            Require(installed.Previous?.Directory == before.Active.Directory, "Previous installation not retained");
        }
    }
    if (phase is "candidate" or "offline") {
        var state = store.Load("test");
        Require(state.Active?.AppVersion == "0.3.3" && state.Active.ContentVersion == 23, "Wrong installed candidate");
        int start = await Lunden.Launcher.Program.RunInstalled(store, state, key, userData, async (info, install, pending) => {
            var command = new List<string> { info.FileName }; command.AddRange(info.ArgumentList);
            string capture = Path.Combine(work, phase + "-capture");
            Directory.CreateDirectory(capture);
            var spec = new { command, cwd = info.WorkingDirectory, userData, installRoot = root,
                output = capture, sourceCommit = config["sourceCommit"], pending };
            string specPath = Path.Combine(capture, "execution.json");
            File.WriteAllText(specPath, JsonSerializer.Serialize(spec, new JsonSerializerOptions { WriteIndented = true }));
            var child = new ProcessStartInfo("python3") { UseShellExecute = false };
            child.ArgumentList.Add(config["captureScript"]); child.ArgumentList.Add(specPath);
            using var process = Process.Start(child) ?? throw new Exception("Capture runner did not start");
            await process.WaitForExitAsync();
            string receipt = Path.Combine(capture, "outcome.json");
            Require(process.ExitCode == 0 && File.Exists(receipt), "Real installed Shipping capture failed");
            using var outcome = JsonDocument.Parse(File.ReadAllText(receipt));
            Require(outcome.RootElement.GetProperty("passed").GetBoolean(), "Installed Shipping receipt failed");
            result["capture"] = JsonSerializer.Deserialize<object>(File.ReadAllText(receipt));
            return true;
        });
        Require(start == 0 && !store.Load("test").Pending, "Production RunInstalled did not accept and confirm the game");
        Require(store.Load("test").Active?.AppVersion == "0.3.3", "Unexpected rollback");
        result["productionRunInstalledExitCode"] = start;
        result["gameStarted"] = true;
        if (phase == "offline") Require(handler.Rows.Count == 0, "Offline updater attempted network");
    }
    Require(File.ReadAllBytes(saved).SequenceEqual(sentinel), "Saved data changed");
    result["savedSentinelSHA256"] = Hash(saved);
    result["savedDataPreserved"] = true;
    if (phase != "baseline") {
        Require(File.ReadAllBytes(playerSave).SequenceEqual(sentinel), "Actual UserData save marker changed");
        result["actualUserDataSaveMarkerSHA256"] = Hash(playerSave);
        result["actualUserDataSaveMarkerPreserved"] = true;
        result["saveLimit"] = "Byte preservation of named marker files, not a marker loaded as a valid Unreal SaveGame; native UI/save tests cover in-game settings separately";
    }
    result["after"] = store.Load("test");
    result["httpRequests"] = handler.Rows;
    result["completed"] = true; result["passed"] = true;
} catch (Exception ex) { result["error"] = ex.ToString(); Environment.ExitCode = 1; Console.Error.WriteLine(ex); }
finally { result["elapsedSeconds"] = timer.Elapsed.TotalSeconds; Write(); }

sealed class Requests : DelegatingHandler {
    internal bool Offline;
    internal readonly List<object> Rows = [];
    internal Requests() : base(new HttpClientHandler()) { }
    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct) {
        if (Offline) { Rows.Add(new { denied = true }); throw new HttpRequestException("Offline proof denies updater network"); }
        var response = await base.SendAsync(request, ct);
        Rows.Add(new { url = request.RequestUri!.GetLeftPart(UriPartial.Path), status = (int)response.StatusCode,
            length = response.Content.Headers.ContentLength });
        return response;
    }
}
