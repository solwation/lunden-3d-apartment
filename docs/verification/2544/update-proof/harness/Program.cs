using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using Lunden.Launcher;

var configPath=Path.GetFullPath(args[0]);
var c=JsonSerializer.Deserialize<Dictionary<string,string>>(File.ReadAllText(configPath))!;
string phase=args[1], work=c["work"], root=Path.Combine(work,"install"), userData=Path.Combine(work,"UserData");
if (phase is not ("baseline" or "candidate" or "offline")) throw new ArgumentException("Unknown proof phase");
var r=new Dictionary<string,object?> { ["phase"]=phase,["completed"]=false,["passed"]=false,
    ["gameSourceCommit"]=c["gameSourceCommit"],["launcherSourceCommit"]=c["launcherSourceCommit"] };
string output=Path.Combine(work,phase+"-result.json");
var timer=Stopwatch.StartNew();
void Write()=>File.WriteAllText(output,JsonSerializer.Serialize(r,new JsonSerializerOptions{WriteIndented=true})+"\n");
string Hash(string f){using var stream=File.OpenRead(f);return Convert.ToHexString(SHA256.HashData(stream)).ToLowerInvariant();}
void Require(bool ok,string message){if(!ok)throw new InvalidOperationException(message);}
string saved=Path.Combine(userData,"Saved","SaveGames","release-2527-preserve.sav");
string settings=Path.Combine(userData,"Saved","Config","Linux","GameUserSettings.ini");
Dictionary<string,string> SaveFiles()=>Directory.GetFiles(Path.GetDirectoryName(saved)!,"*",SearchOption.AllDirectories)
    .ToDictionary(f=>Path.GetRelativePath(userData,f),Hash,StringComparer.Ordinal);
Write();
try{
    Require(Hash(c["publicKey"])=="2d03f1dc6fb5c7365dab1a5ece1738dfca2a408d6cbbb5b82be22ae09b4271ba","Wrong official public key");
    Require(Hash(typeof(ReleaseManifest).Assembly.Location)=="0b28334e8ac323b77547ce9a657554c0a9b351d97426f93ba3a79ca6fa267feb","Wrong preserved official-launcher build DLL");
    using var key=ECDsa.Create();key.ImportFromPem(File.ReadAllText(c["publicKey"]));
    using var handler=new Requests{Offline=phase=="offline"};
    using var http=new HttpClient(handler){Timeout=TimeSpan.FromMinutes(5)};
    var store=new UpdateStore(root,http,(_,_,_)=>throw new Exception("Windows publisher verification on Linux"),"linux-x64");
    using var lease=store.Lock();
    Require(Hash(c["baselineProofFile"])==c["baselineProofSHA256"],"Wrong published baseline proof bytes");
    using(var accepted=JsonDocument.Parse(File.ReadAllText(c["baselineProofFile"])))
        Require(accepted.RootElement.GetProperty("passed").GetBoolean() && !accepted.RootElement.GetProperty("after").GetProperty("Pending").GetBoolean() && accepted.RootElement.GetProperty("after").GetProperty("Active").GetProperty("AppVersion").GetString()=="0.3.4","Baseline proof is not an actual confirmed 0.3.4 run");
    using(var clone=JsonDocument.Parse(File.ReadAllText(Path.Combine(work,"accepted-baseline-clone.json"))))
        Require(clone.RootElement.GetProperty("passed").GetBoolean() && clone.RootElement.GetProperty("byValue").GetBoolean() && !clone.RootElement.GetProperty("confirmationSeeded").GetBoolean() && clone.RootElement.GetProperty("proofSHA256").GetString()==c["baselineProofSHA256"],"Verified by-value accepted baseline copy missing");
    var before=store.Load("test");r["before"]=before;
    Require(!before.Pending,"Proof must start from an already confirmed real installation");
    Require(before.Active?.AppVersion==(phase=="offline"?"0.3.5":"0.3.4"),"Unexpected existing active version");
    Require(Hash(saved)=="4a69a7117a9248d754c9ba09f24662de38ef01e598f59d7dc2378f7f82f58677","Actual baseline SaveGames marker changed");
    string profileBefore=Hash(settings);var savesBefore=SaveFiles();
    r["settingsSHA256Before"]=profileBefore;r["saveFilesBefore"]=savesBefore;
    r["sourceDllSHA256"]=Hash(typeof(ReleaseManifest).Assembly.Location);r["harnessDllSHA256"]=Hash(typeof(Program).Assembly.Location);
    if(phase=="baseline"){
        byte[] bytes=File.ReadAllBytes(c["baseline"]),sig=File.ReadAllBytes(c["baseline"]+".sig");
        var m=ReleaseManifest.Read(bytes,sig,key,"test","linux-x64");
        Require(m.App.Version=="0.3.4"&&m.Content.Version==24,"Wrong official accepted baseline");
        Require(string.Equals(before.Active!.ManifestHash,Hash(c["baseline"]),StringComparison.OrdinalIgnoreCase),"Installed manifest differs from official baseline");
        await store.VerifyInstalled(before.Active,key,"test",CancellationToken.None);
        r["alreadyAcceptedBaselineFrom"]=c["baselineProof"];r["gameStarted"]=false;r["confirmationSeeded"]=false;
    }
    if(phase=="candidate"){
        Require(File.Exists(Path.Combine(work,"baseline-result.json")),"Baseline inspection missing");
        using(var baseline=JsonDocument.Parse(File.ReadAllText(Path.Combine(work,"baseline-result.json"))))
            Require(baseline.RootElement.GetProperty("passed").GetBoolean(),"Baseline inspection failed");
        byte[] bytes=File.ReadAllBytes(c["candidate"]),sig=File.ReadAllBytes(c["candidate"]+".sig");
        var m=ReleaseManifest.Read(bytes,sig,key,"test","linux-x64");
        Require(m.App.Version=="0.3.5"&&m.Content.Version==25,"Wrong signed candidate");
        await store.Apply(m,bytes,sig,before,false,CancellationToken.None);
        var installed=store.Load("test");
        Require(installed.Pending&&installed.Active?.AppVersion=="0.3.5"&&installed.Previous?.Directory==before.Active!.Directory,"Wrong pending update/previous version");
        await store.VerifyInstalled(installed.Active!,key,"test",CancellationToken.None);
        Require(Hash(settings)==profileBefore,"Existing real settings changed during Apply");
        var after=SaveFiles();Require(after.Count==savesBefore.Count&&savesBefore.All(x=>after.TryGetValue(x.Key,out var h)&&h==x.Value),"Existing SaveGames files changed during Apply");
        r["settingsBytePreservedAcrossApply"]=true;r["saveFilesBytePreservedAcrossApply"]=true;
        r["manifestSHA256"]=Hash(c["candidate"]);r["manifestFiles"]=m.Files.Count();r["manifestMappedBytes"]=m.Files.Sum(f=>f.Size);
    }
    if(phase is "candidate" or "offline"){
        int captureCalls=0;
        int code=await Lunden.Launcher.Program.RunInstalled(store,store.Load("test"),key,userData,async(info,install,pending)=>{
            if(++captureCalls!=1)throw new ProofCaptureFailure("A second native callback is forbidden");
          try {
            Require(install.AppVersion=="0.3.5" && install.ContentVersion==25 && string.Equals(install.ManifestHash,Hash(c["candidate"]),StringComparison.OrdinalIgnoreCase) && pending==(phase=="candidate"),"Refuse any fallback/wrong-version or wrong-pending native start");
            string capture=Path.Combine(work,phase+"-capture");Directory.CreateDirectory(capture);
            var command=new List<string>{info.FileName};command.AddRange(info.ArgumentList);
            string spec=Path.Combine(capture,"execution.json");
            File.WriteAllText(spec,JsonSerializer.Serialize(new{command,cwd=info.WorkingDirectory,userData,installRoot=root,output=capture,sourceCommit=c["gameSourceCommit"],pending},new JsonSerializerOptions{WriteIndented=true}));
            var start=new ProcessStartInfo("python3"){UseShellExecute=false};start.ArgumentList.Add(c["captureScript"]);start.ArgumentList.Add(spec);
            using var child=Process.Start(start)??throw new Exception("Private capture did not start");
            using var captureDeadline=new CancellationTokenSource(TimeSpan.FromSeconds(850));
            await child.WaitForExitAsync(captureDeadline.Token);
            string receipt=Path.Combine(capture,"outcome.json");Require(child.ExitCode==0&&File.Exists(receipt),"Actual installed Shipping capture failed");
            using var outcome=JsonDocument.Parse(File.ReadAllText(receipt));Require(outcome.RootElement.GetProperty("passed").GetBoolean(),"Installed capture receipt failed");
            r["capture"]=JsonSerializer.Deserialize<object>(File.ReadAllText(receipt));return true;
          } catch(Exception error) { throw new ProofCaptureFailure("Capture failed; outer supervisor owns finite cleanup, no rollback launch",error); }
        });
        var confirmed=store.Load("test");Require(code==0&&!confirmed.Pending&&confirmed.Active?.AppVersion=="0.3.5"&&confirmed.Previous?.AppVersion=="0.3.4","Production RunInstalled did not confirm correct version/previous");
        r["productionRunInstalledExitCode"]=code;r["gameStarted"]=true;
        if(phase=="offline")Require(handler.Rows.Count==0,"Offline updater attempted HTTP");
    }
    Require(Hash(saved)=="4a69a7117a9248d754c9ba09f24662de38ef01e598f59d7dc2378f7f82f58677","Actual UserData marker changed");
    r["actualUserDataSaveMarkerPreserved"]=true;r["saveLimit"]="Byte preservation of named marker files, not a marker loaded as a valid SaveGame; native UI separately tests real settings save/restart";
    r["settingsSHA256After"]=Hash(settings);r["after"]=store.Load("test");r["httpRequests"]=handler.Rows;
    r["completed"]=true;r["passed"]=true;
}catch(Exception error){r["error"]=error.ToString();Environment.ExitCode=1;Console.Error.WriteLine(error);}
finally{r["elapsedSeconds"]=timer.Elapsed.TotalSeconds;Write();}

sealed class Requests:DelegatingHandler{
    internal bool Offline;internal readonly List<object> Rows=[];
    internal Requests():base(new HttpClientHandler()){}
    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,CancellationToken ct){
        if(Offline){Rows.Add(new{denied=true});throw new HttpRequestException("Offline proof denies all updater HTTP");}
        var response=await base.SendAsync(request,ct);Rows.Add(new{url=request.RequestUri!.GetLeftPart(UriPartial.Path),status=(int)response.StatusCode,length=response.Content.Headers.ContentLength});return response;
    }
}

// Intentionally outside production ExpectedFailure: a failed bounded probe must not launch a fallback game.
sealed class ProofCaptureFailure(string message,Exception? inner=null):Exception(message,inner);
