"""Byte-identical reviewed preflight functions, copied without any native entrypoint."""
from pathlib import Path
import datetime,hashlib,importlib.util,json,os,subprocess,sys,time
from memory_health import sample as memory_sample, baseline_gate
STATE=Path(__file__).resolve().parent
C=json.loads((STATE/'config.json').read_text());SOURCE=Path(C['sourceRoot']);ROOT=SOURCE;PROJECT=ROOT/'unreal/Lunden'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def write(name,value):
    temp=STATE/(name+'.tmp');temp.write_text(json.dumps(value,indent=2)+'\n');temp.replace(STATE/name)

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module

def guard():
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip()!=C['sourceBase']:raise RuntimeError('Source HEAD changed')
    if subprocess.check_output(['git','status','--porcelain=v1','--untracked-files=all'],cwd=SOURCE):raise RuntimeError('Source is dirty')
    expected=json.loads(Path(C['authoredManifest']).read_text())
    actual={str(p.relative_to(ROOT)):digest(p) for p in (PROJECT/'Content').rglob('*') if p.suffix in ('.uasset','.umap') and 'Generated' not in p.parts}
    if actual!=expected:raise RuntimeError('Authored snapshot changed')
    if any((ROOT/rel).stat().st_mode&0o222 for rel in actual):raise RuntimeError('Authored read locks changed')
    modes=json.loads(Path(C['authoredModes']).read_text())['files']
    if set(modes)!=set(actual) or any((ROOT/rel).stat().st_mode&0o777!=int(item['expectedReadOnlyMode'],8) or (ROOT/rel).stat().st_nlink!=1 for rel,item in modes.items()):
        raise RuntimeError('Authored Git-derived read-only modes or nlink changed')
    cached=json.loads(Path(C['cacheManifest']).read_text())['files']
    seen={prefix+'/'+str(path.relative_to(base)) for prefix,base in [('Generated',PROJECT/'Content/Lunden/Generated'),('Import',PROJECT/'Import')] for path in base.rglob('*') if path.is_file()}
    if seen!=set(cached):raise RuntimeError('Current canonical materialized file set changed')
    for rel,item in cached.items():
        path=PROJECT/('Content/Lunden/'+rel if rel.startswith('Generated/') else rel)
        if digest(path)!=item['sha256']:raise RuntimeError('Current canonical world bytes changed: '+rel)
    candidate=json.loads((STATE/'prepared-files.json').read_text())
    for path,item in candidate['files'].items():
        if digest(Path(path))!=item['sha256']:raise RuntimeError('Prepared input changed: '+path)
    return {'at':utc(),'authoredPassed':True,'authoredCount':len(actual),'authoredReadOnly':True,'authoredExactModesPassed':True,'authoredNlinkOne':True,'materializedWorldPassed':True,'materializedFileCount':len(cached),'preparedInputsPassed':True}

def resources():
    first=memory_sample()
    time.sleep(10)
    second=memory_sample()
    write('memory-baseline-samples.json',{'first':first,'second':second})
    baseline=baseline_gate(first,second)
    write('memory-baseline.json',baseline)
    native=[]
    for executable in Path('/proc').glob('[0-9]*/exe'):
        try:
            name=str(executable.resolve(strict=True))
            if any(part in name for part in ('/UnrealEditor','/ShaderCompileWorker','/UnrealGame-Linux-Shipping','/zenserver')):native.append(str(executable))
        except (OSError,RuntimeError):pass
    slots=list((Path.home()/'.local/state/lunden-editor-slots').glob('slot-*'))
    win=subprocess.run(['/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive','-Command',
        '$ErrorActionPreference="Stop"; $o=Get-CimInstance Win32_OperatingSystem; $p=@(Get-CimInstance Win32_Process | Where-Object {$_.Name -match "^(UnrealEditor|ShaderCompileWorker|Lunden-Win64-Shipping|UnrealGame)"} | ForEach-Object {[pscustomobject]@{pid=$_.ProcessId;name=$_.Name;exe=$_.ExecutablePath}}); [pscustomobject]@{freeKiB=$o.FreePhysicalMemory;nativeProcesses=$p}|ConvertTo-Json -Compress -Depth 4'],check=True,capture_output=True,text=True,timeout=30)
    windows=json.loads(win.stdout)
    record={'at':utc(),'wslAvailableGiB':second['memAvailableGiB'],'swapUsedKiB':second['swapUsedKiB'],'memoryBaseline':second,'prelaunchMemoryGate':baseline,'windows':windows,'nativeProcesses':native,'slots':[str(p) for p in slots],'logicalCPUs':os.cpu_count()}
    write('native-start-gate.json',record)
    if native or slots or windows['nativeProcesses']:raise RuntimeError('Serial native/PC slot gate failed')
    if int(windows['freeKiB'])<10*2**20:raise RuntimeError('Windows memory gate failed')
    if os.cpu_count()!=16:raise RuntimeError('Reservation13 requires the reviewed16-CPU host')
    return record
