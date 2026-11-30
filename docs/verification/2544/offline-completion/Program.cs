using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using Lunden.Launcher;

using var config = JsonDocument.Parse(File.ReadAllBytes(args[0]));
var c = config.RootElement;
string S(string name) => c.GetProperty(name).GetString()!;
string Hash(string path) { using var f = File.OpenRead(path); return Convert.ToHexString(SHA256.HashData(f)).ToLowerInvariant(); }
void Require(bool ok, string why) { if (!ok) throw new CompletionRefusal(why); }
JsonDocument Read(string name) => JsonDocument.Parse(File.ReadAllBytes(S(name)));
var result = new Dictionary<string, object?> {
    ["completed"] = false, ["passed"] = false, ["historicalNativeProofReused"] = true,
    ["newNativeStarts"] = 0, ["historicalOuterExitCode"] = 130,
    ["historicalProductionCompleted"] = false, ["historicalUpdaterHTTPCount"] = null,
    ["source"] = S("source"), ["launcherSource"] = S("launcherSource"),
    ["fullAcceptance"] = false, ["requiresRootAcceptance"] = true,
    ["applyCalled"] = false, ["manualConfirmationCalled"] = false
};
var timer = Stopwatch.StartNew();
string output = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[0]))!, "completion-result.json");
Require(!File.Exists(output), "Preserve prior result; no retry");
void Write() {
    string tmp = output + ".tmp";
    using (var stream = new FileStream(tmp, FileMode.Create, FileAccess.Write, FileShare.None)) {
        JsonSerializer.Serialize(stream, result, new JsonSerializerOptions { WriteIndented = true });
        stream.Flush(true);
    }
    File.Move(tmp, output, true);
}
void Bindings() {
    foreach (var pin in c.GetProperty("pins").EnumerateArray()) {
        string path = pin.GetProperty("path").GetString()!;
        Require(new FileInfo(path).Length == pin.GetProperty("bytes").GetInt64()
            && Hash(path) == pin.GetProperty("sha256").GetString(), "Changed pinned bytes: " + path);
    }
}
void Historical() {
    Bindings();
    using var root = Read("rootProof"); var proof = root.RootElement;
    Require(proof.GetProperty("wholeOriginalFrameViewed").GetBoolean()
        && proof.GetProperty("actualNativeGameExit0").GetBoolean()
        && proof.GetProperty("actualCapturePassed").GetBoolean()
        && !proof.GetProperty("pendingAtNativeStart").GetBoolean()
        && proof.GetProperty("originalInodeMtimeBytesUnchanged").GetBoolean()
        && proof.GetProperty("actualOuterExitCode").GetInt32() == 130
        && !proof.GetProperty("actualProductionCompleted").GetBoolean()
        && proof.GetProperty("actualOriginalHTTPCount").ValueKind == JsonValueKind.Null
        && !proof.GetProperty("offlineAccepted").GetBoolean(), "Wrong Root historical scope");
    Require(proof.GetProperty("originalImageSHA256").GetString() == Hash(S("image"))
        && proof.GetProperty("originalStrictImageReceipt").GetProperty("crcAndIendPassed").GetBoolean(), "Wrong Root image binding");
    foreach (var id in proof.GetProperty("exactIdentities").EnumerateArray()) {
        Require(id.GetProperty("exactIdentityAbsent").GetBoolean(), "Root identity not absent");
        string proc = "/proc/" + id.GetProperty("pid").GetInt32() + "/stat";
        if (File.Exists(proc)) {
            string stat = File.ReadAllText(proc);
            string ticks = stat[(stat.LastIndexOf(')') + 2)..].Split(' ', StringSplitOptions.RemoveEmptyEntries)[19];
            Require(ticks != id.GetProperty("startTicks").GetString(), "Historical process still present");
        }
    }
    foreach (var path in proof.GetProperty("ownedPathsAbsent").EnumerateArray())
        Require(!Path.Exists(path.GetString()!), "Historical owned path still present");
    using var outer = Read("oldOuter"); using var oldResult = Read("oldResult"); using var outcome = Read("outcome");
    Require(outer.RootElement.GetProperty("outerExitCode").GetInt32() == 130
        && outer.RootElement.GetProperty("cancelled").GetBoolean()
        && !oldResult.RootElement.GetProperty("completed").GetBoolean()
        && !oldResult.RootElement.GetProperty("passed").GetBoolean(), "Historical negative changed");
    var a = outcome.RootElement;
    Require(a.GetProperty("completed").GetBoolean() && a.GetProperty("passed").GetBoolean()
        && a.GetProperty("gameExitCode").GetInt32() == 0 && !a.GetProperty("pendingAtStart").GetBoolean()
        && a.GetProperty("sourceCommit").GetString() == S("source")
        && a.GetProperty("slot").GetProperty("released").GetBoolean()
        && a.GetProperty("cleanup").GetProperty("nativeCleanupConfirmed").GetBoolean()
        && a.GetProperty("cleanup").GetProperty("displayReleased").GetBoolean()
        && a.GetProperty("image").GetProperty("ownerPID").GetInt32() == a.GetProperty("pid").GetInt32()
        && a.GetProperty("image").GetProperty("sha256").GetString() == Hash(S("image")), "Historical native proof invalid");
}
Dictionary<string,string> Saves() => Directory.GetFiles(Path.Combine(S("userData"), "Saved/SaveGames"), "*", SearchOption.AllDirectories)
    .ToDictionary(f => Path.GetRelativePath(S("userData"), f), Hash, StringComparer.Ordinal);
void SameSaves(Dictionary<string,string> before) {
    var after = Saves();
    Require(before.Count == after.Count && before.All(x => after.TryGetValue(x.Key, out var h) && h == x.Value), "SaveGames changed");
}
using var handler = new DeniedRequests();
Write();
try {
    Historical();
    Require(Hash(typeof(ReleaseManifest).Assembly.Location) == S("launcherDllSHA256"), "Wrong official launcher DLL");
    using var key = ECDsa.Create(); key.ImportFromPem(File.ReadAllText(S("publicKey")));
    var manifest = ReleaseManifest.Read(File.ReadAllBytes(S("manifest")), File.ReadAllBytes(S("signature")), key, "test", "linux-x64");
    Require(manifest.App.Version == "0.3.5" && manifest.Content.Version == 25, "Wrong signed version");
    using var http = new HttpClient(handler);
    var store = new UpdateStore(S("installRoot"), http, (_,_,_) => throw new CompletionRefusal("Unexpected publisher verification"), "linux-x64");
    using var lease = store.Lock();
    string statePath = Path.Combine(S("installRoot"), "state.json"), stateBefore = Hash(statePath), profileBefore = Hash(S("profile"));
    var savesBefore = Saves(); var before = store.Load("test");
    Require(stateBefore == Hash(S("confirmedStateSnapshot")) && profileBefore == S("expectedProfileSHA256"), "Confirmed state/profile changed");
    Require(before.Active?.AppVersion == "0.3.5" && before.Active.ContentVersion == 25 && before.Previous?.AppVersion == "0.3.4"
        && !before.Pending && string.Equals(before.Active.ManifestHash, Hash(S("manifest")), StringComparison.OrdinalIgnoreCase), "Wrong actual confirmed state");
    Require(Hash(Path.Combine(store.PathFor(before.Active!), "manifest.json")) == Hash(S("manifest"))
        && Hash(Path.Combine(store.PathFor(before.Active!), "manifest.sig")) == Hash(S("signature")), "Installed signed pair differs from official candidate");
    Require(savesBefore.Count == c.GetProperty("expectedSaves").EnumerateObject().Count()
        && c.GetProperty("expectedSaves").EnumerateObject().All(x => savesBefore.TryGetValue(x.Name, out var h) && h == x.Value.GetString()), "Wrong actual SaveGames");
    var directories = Directory.GetDirectories(Path.Combine(S("installRoot"), "versions")).Select(Path.GetFileName).ToHashSet();
    Require(directories.SetEquals(new[] { before.Active!.Directory, before.Previous!.Directory }), "Unexpected version directory; refuse any pruning work");
    result["stateSHA256Before"] = stateBefore; result["settingsSHA256Before"] = profileBefore; result["saveFilesBefore"] = savesBefore;
    result["before"] = before; result["phase"] = "verifying-installed"; Write();
    await store.VerifyInstalled(before.Active!, key, "test", CancellationToken.None);
    int calls = 0;
    result["phase"] = "production-run-installed-with-historical-callback"; Write();
    int code = await Lunden.Launcher.Program.RunInstalled(store, before, key, S("userData"), (info, install, pending) => {
        if (++calls != 1) throw new CompletionRefusal("Second callback refused before any action");
        try {
        Require(install == before.Active && !pending && install.AppVersion == "0.3.5" && install.ContentVersion == 25
            && string.Equals(install.ManifestHash, Hash(S("manifest")), StringComparison.OrdinalIgnoreCase), "Fallback/wrong callback refused");
        Historical();
        using var execution = Read("execution"); var e = execution.RootElement;
        string[] actual = new[] { info.FileName }.Concat(info.ArgumentList).ToArray();
        Require(actual.SequenceEqual(e.GetProperty("command").EnumerateArray().Select(x => x.GetString()))
            && info.WorkingDirectory == e.GetProperty("cwd").GetString() && !info.UseShellExecute
            && e.GetProperty("installRoot").GetString() == S("installRoot")
            && e.GetProperty("userData").GetString() == S("userData")
            && e.GetProperty("sourceCommit").GetString() == S("source") && !e.GetProperty("pending").GetBoolean(), "Production StartInfo differs from historical execution");
        using var outcome = Read("outcome");
        string[] append = c.GetProperty("historicalCaptureAppend").EnumerateArray().Select(x => x.GetString()!).ToArray();
        Require(outcome.RootElement.GetProperty("command").EnumerateArray().Select(x => x.GetString()).SequenceEqual(actual.Concat(append)), "Historical native command differs");
        long bytes = 0; int files = 0;
        foreach (var file in manifest.Files) {
            string path = Path.Combine(S("installRoot"), "versions", install.Directory, "game", file.Path);
            Require(new FileInfo(path).Length == file.Size && Hash(path).Equals(file.Sha256, StringComparison.OrdinalIgnoreCase), "Signed payload bytes changed: " + file.Path);
            bytes += file.Size; files++;
        }
        Require(Hash(statePath) == stateBefore && Hash(S("profile")) == profileBefore, "State/profile changed before callback return"); SameSaves(savesBefore);
        result["historicalCallbackValidated"] = true; result["callbackCalls"] = calls;
        result["verifiedPayloadFiles"] = files; result["verifiedPayloadBytes"] = bytes;
        result["productionStartInfo"] = new { command = actual, cwd = info.WorkingDirectory, pending };
        Write();
        return Task.FromResult(true); // Reuse only. No child launch, native operation or manual confirmation.
        } catch (CompletionRefusal) { throw; }
        catch (Exception error) { throw new CompletionRefusal("Historical callback refused; no fallback allowed", error); }
    });
    result["newProductionRunInstalledExitCode"] = code;
    Require(code == 0 && calls == 1 && handler.Count == 0, "New production completion/HTTP/callback check failed");
    Require(Hash(statePath) == stateBefore && Hash(S("profile")) == profileBefore, "State/profile changed after production routine"); SameSaves(savesBefore);
    Historical();
    result["stateSHA256After"] = Hash(statePath); result["settingsSHA256After"] = Hash(S("profile")); result["saveFilesAfter"] = Saves();
    result["after"] = store.Load("test"); result["completed"] = true; result["passed"] = true;
    result["limit"] = "New production completion with explicitly reused historical real native callback. Old outer130/incomplete/unknown HTTP remain unchanged. No OS-wide firewall or historical production0 claim.";
} catch (Exception error) { result["error"] = error.ToString(); Environment.ExitCode = 1; }
finally {
    result["newUpdaterHTTPAttempts"] = handler.Count;
    try {
        result["stateSHA256AtExit"] = Hash(Path.Combine(S("installRoot"), "state.json"));
        result["profileSHA256AtExit"] = Hash(S("profile"));
        result["saveFilesAtExit"] = Saves();
    } catch (Exception error) { result["exitSnapshotError"] = error.ToString(); result["passed"] = false; Environment.ExitCode = 1; }
    result["elapsedSeconds"] = timer.Elapsed.TotalSeconds; Write();
}

sealed class CompletionRefusal(string message, Exception? inner = null) : Exception(message, inner);
sealed class DeniedRequests : HttpMessageHandler {
    int attempts;
    internal int Count => Volatile.Read(ref attempts);
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token) {
        Interlocked.Increment(ref attempts);
        throw new HttpRequestException("Completion proof denies every updater HTTP attempt");
    }
}
