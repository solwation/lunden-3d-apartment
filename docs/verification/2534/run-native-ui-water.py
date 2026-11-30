"""Private bounded #2534 native fixture orchestration; owns only exact temporary test copies."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, shutil, stat, subprocess, sys
ROOT=Path('/home/devcontainers/wt/codex-2534-linux')
STATE=Path('/home/devcontainers/.local/state/lunden-codex-20261130/2534')
DATA=Path('/mnt/d/LundenLinux/release-2527-20261130')
HEAD='a04d9cdefd9ca370f8314a712ffed885f82189c4'

def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()

def guard():
    baseline=json.loads((STATE/'authored-before.json').read_text())
    for name,value in baseline.items():
        path=ROOT/name
        assert sha(path)==value and stat.S_IMODE(path.stat().st_mode)==0o444,name
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==HEAD
    assert not subprocess.check_output(['git','status','--porcelain=v1','--untracked-files=all'],cwd=ROOT)

assert json.loads((STATE/'canonical-sync-result.json').read_text())['passed']
guard()
mem={key:int(value.split()[0]) for key,value in (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())}
assert mem['MemAvailable']>=12*1024*1024 and mem['SwapTotal']==mem['SwapFree']
for path in Path('/proc').iterdir():
    if not path.name.isdigit():continue
    try:
        executable=str((path/'exe').resolve())
        assert not any(name in executable for name in ['/UnrealEditor','/ShaderCompileWorker','/UnrealGame-Linux-Shipping']),executable
    except (FileNotFoundError,PermissionError,ProcessLookupError):pass
assert not list(Path.home().joinpath('.local/state/lunden-editor-slots').glob('slot-*'))
ps='$os=Get-CimInstance Win32_OperatingSystem; $p=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match "UnrealEditor|ShaderCompileWorker|Lunden|UnrealGame" } | Select-Object ProcessId,Name); @{FreePhysicalMemoryKiB=$os.FreePhysicalMemory; Processes=$p} | ConvertTo-Json -Depth 4 -Compress'
windows=json.loads(subprocess.check_output(['/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive','-Command',ps],text=True))
assert int(windows['FreePhysicalMemoryKiB'])>=6*1024*1024 and not windows['Processes'],windows
(STATE/'native-ui-water-preflight.json').write_text(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'windows':windows,'wslAvailableGiB':round(mem['MemAvailable']/1024/1024,3),'swapUsedMiB':0,'linuxNativeProcesses':[],'occupiedSlots':[]},indent=2)+'\n')

commands=['python3',str(ROOT/'tools/unreal-engine/run-linux.py'),'--engine-root','/mnt/d/UnrealEngine/5.8.4','--data-dir',str(DATA),'--owner','olw-win10-codex-20261130 #2534 native UI water','--timeout','600','tests','Editor.Python.Lunden.test_ui+Editor.Python.Lunden.test_release_water']
inputs=[(ROOT/'tools/unreal-engine/tests/test_ui.py',ROOT/'unreal/Lunden/Content/Python/test_ui.py'),(STATE/'test_release_water.py',ROOT/'unreal/Lunden/Content/Python/test_release_water.py')]
owned=[]
receipt={'source':HEAD,'command':commands,'startedAt':datetime.now(timezone.utc).isoformat(),'outerExitCode':None,'completed':False,'wslAvailableGiBAtLaunch':round(mem['MemAvailable']/1024/1024,3),'swapUsedMiB':0,'inputs':[]}
before={path.name for path in (DATA/'runs').iterdir()}
try:
    for source,target in inputs:
        assert not target.exists(),target
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
        digest=sha(source)
        assert sha(target)==digest
        owned.append((target,digest))
        receipt['inputs'].append({'source':str(source),'testCopy':str(target),'sha256':digest})
    (STATE/'native-ui-water-outer.json').write_text(json.dumps(receipt,indent=2)+'\n')
    with (STATE/'native-ui-water-console.log').open('w') as log:
        result=subprocess.run(commands,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    receipt['outerExitCode']=result.returncode
    added=[path for path in (DATA/'runs').iterdir() if path.name not in before]
    assert len(added)==1,added
    receipt['run']=str(added[0])
    native=json.loads((added[0]/'result.json').read_text())
    shutil.copyfile(added[0]/'result.json',STATE/'native-ui-water-runner.json')
    receipt['nativeExitCode']=native['exitCode']
    receipt['runnerPassed']=native['passed']
    receipt['completed']=True
finally:
    for target,digest in owned:
        assert sha(target)==digest,target
        target.unlink()
    guard()
    receipt['authoredUnchanged']=258
    receipt['authoredMode']='444'
    receipt['sourceCleanAfter']=True
    receipt['endedAt']=datetime.now(timezone.utc).isoformat()
    (STATE/'native-ui-water-outer.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
sys.exit(receipt['outerExitCode'] if receipt['outerExitCode'] is not None else 1)
