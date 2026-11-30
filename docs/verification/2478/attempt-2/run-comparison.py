"""Private single approved #2478 invocation, no staging or saves in protected world."""
from pathlib import Path
import contextlib,datetime,hashlib,importlib.util,json,os,subprocess,sys,time,traceback
STATE=Path(__file__).resolve().parent
C=json.loads((STATE/'capture-contract.json').read_text());SOURCE=Path(C['sourceRoot']);PROJECT=Path(C['projectRoot']);ROOT=PROJECT.parents[1]

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def write(name,value):
    temp=STATE/(name+'.tmp');temp.write_text(json.dumps(value,indent=2)+'\n');temp.replace(STATE/name)
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module

def guard():
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()!=C['worldSource']:raise RuntimeError('Frozen source HEAD changed')
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip()!=C['sourceBase']:raise RuntimeError('Capture helper source HEAD changed')
    expected=json.loads(Path(C['authoredManifest']).read_text())
    actual={str(p.relative_to(ROOT)):digest(p) for p in (PROJECT/'Content').rglob('*') if p.suffix in ('.uasset','.umap') and 'Generated' not in p.parts}
    if actual!=expected:raise RuntimeError('Authored snapshot changed')
    writable=[rel for rel in actual if (ROOT/rel).stat().st_mode&0o222]
    if writable:raise RuntimeError('Authored write locks changed: '+repr(writable))
    expected_cache=json.loads(Path(C['cacheManifest']).read_text())['files']
    actual_cache={prefix+'/'+str(p.relative_to(base)) for prefix,base in [('Generated',PROJECT/'Content/Lunden/Generated'),('Import',PROJECT/'Import')] for p in base.rglob('*') if p.is_file()}
    if actual_cache!=set(expected_cache):raise RuntimeError('Materialized cache file set changed')
    for rel,item in expected_cache.items():
        target=PROJECT/('Content/Lunden/'+rel if rel.startswith('Generated/') else rel)
        if digest(target)!=item['sha256']:raise RuntimeError('Materialized cache bytes changed: '+rel)
    candidate=json.loads((STATE/'prepared-files.json').read_text())
    for path,item in candidate['files'].items():
        if digest(Path(path))!=item['sha256']:raise RuntimeError('Prepared input changed: '+path)
    return {'at':utc(),'authoredPassed':True,'authoredCount':len(actual),'authoredReadOnly':True,'cachePassed':True,'cacheCount':len(expected_cache),'preparedInputsPassed':True}

def resources():
    mem={k:int(v.split()[0]) for k,v in (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())}
    native=[]
    for executable in Path('/proc').glob('[0-9]*/exe'):
        try:
            name=str(executable.resolve(strict=True))
            if any(part in name for part in ('/UnrealEditor','/ShaderCompileWorker','/UnrealGame-Linux-Shipping')):native.append(str(executable))
        except (OSError,RuntimeError):pass
    slots=list((Path.home()/'.local/state/lunden-editor-slots').glob('slot-*'))
    win=subprocess.run(['/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive','-Command',
        '$ErrorActionPreference="Stop"; $o=Get-CimInstance Win32_OperatingSystem; $p=@(Get-CimInstance Win32_Process | Where-Object {$_.Name -match "^(UnrealEditor|ShaderCompileWorker|Lunden-Win64-Shipping|UnrealGame)"} | ForEach-Object {[pscustomobject]@{pid=$_.ProcessId;name=$_.Name;exe=$_.ExecutablePath}}); [pscustomobject]@{freeKiB=$o.FreePhysicalMemory;nativeProcesses=$p}|ConvertTo-Json -Compress -Depth 4'],check=True,capture_output=True,text=True,timeout=30)
    windows=json.loads(win.stdout)
    record={'at':utc(),'wslAvailableGiB':mem['MemAvailable']/2**20,'swapUsedKiB':mem['SwapTotal']-mem['SwapFree'],'windows':windows,'nativeProcesses':native,'slots':[str(p) for p in slots],'logicalCPUs':os.cpu_count()}
    write('native-start-gate.json',record)
    if mem['MemAvailable']<18*2**20 or mem['SwapTotal']!=mem['SwapFree']:raise RuntimeError('WSL memory/swap gate failed')
    if native or slots or windows['nativeProcesses']:raise RuntimeError('Serial native/PC slot gate failed')
    if int(windows['freeKiB'])<10*2**20:raise RuntimeError('Windows memory gate failed')
    if os.cpu_count()!=16:raise RuntimeError('Reservation13 requires the reviewed16-CPU host')
    return record

if sys.argv[1:]!=['--execute-after-root-go']:raise SystemExit('Prepared only: Root go required')
runner=load('runner_2478_attempt2',SOURCE/'tools/unreal-engine/run-linux.py');runner.ROOT=ROOT;runner.PROJECT=PROJECT
code=1;error=None;cleanup=[];before=None;after=None;private=None;runner_result=None;runner_return=None
recovery={'wrapperPID':os.getpid(),'slots':[],'nativeCommand':None,'run':None,'result':None,'zenGuard':None,'at':utc()}
original_write_result=runner.write_result

def record_result(run,result):
    global runner_result
    original_write_result(run,result)
    runner_result=str(run/'result.json')
    recovery.update(run=str(run),result=runner_result,nativeCommand=result['command'],zenGuard=result.get('zenGuard'),at=utc())
    write('owned-run-state.json',recovery)
runner.write_result=record_result
real_editor_slot=runner.editor_slot

@contextlib.contextmanager
def recorded_editor_slot(owner):
    # Called ONLY by canonical main, after it acquired its real Zen guard.
    # Sole decoration is read-only recovery logging; no extra acquisition or gate.
    try:
        with real_editor_slot(owner):
            recovery['slots']=[{'path':str(path.parent),'owner':path.read_text().strip()} for path in (Path.home()/'.local/state/lunden-editor-slots').glob('slot-*/owner') if path.read_text().strip()==owner]
            recovery['canonicalZenOwnerAtSlot']=json.loads((runner.ZEN_GUARD/'owner.json').read_text())
            recovery['slotEnteredAt']=utc();write('owned-run-state.json',recovery)
            yield
    finally:
        recovery['slotExitedAt']=utc()
        recovery['recordedSlotPathsRemaining']=[slot['path'] for slot in recovery['slots'] if Path(slot['path']).exists()]
        write('owned-run-state.json',recovery)
runner.editor_slot=recorded_editor_slot

with runner.cancellation_signals() as cancelled:
    try:
        before=guard()
        if (STATE/'images').exists():raise RuntimeError('Single-shot output already exists')
        resources()  # Read-only preflight; actual Zen/PC-slot/memory gates stay in canonical main.
        if cancelled:raise runner.RunCancelled()
        display=load('display_2478_attempt2',STATE/'private-display.py')
        try:
            with display.private_display(STATE) as private:
                write('native-private-display.json',private)
                if cancelled:raise runner.RunCancelled()
                os.environ['LUNDEN_2478_RUN_START_MONOTONIC']=str(time.monotonic())
                code=runner.main(['--engine-root','/mnt/d/UnrealEngine/5.8.4','--data-dir','/mnt/d/LundenLinux/release-2527-20261130',
                    '--owner',C['owner'],'--render','--allow-cpu-device','--shader-reserved-threads','13','--timeout','900',
                    'python',str(STATE/'compare_nanite.py'),str(STATE/'capture-contract.json'),str(STATE/'images')])
                runner_return=code
                if runner_result is None:raise RuntimeError('Missing canonical runner result')
                write('runner-result-location.json',{'result':runner_result})
        finally:
            try:after=guard()
            except BaseException as failure:cleanup.append(repr(failure));code=1
    except BaseException as failure:
        error=repr(failure);code=1;traceback.print_exc()
    finally:
        if cancelled:code=128+cancelled[0]
        if private:
            auth=Path(private['serverCommand'][-1]);pid=private['serverPID']
            display_cleanup={'serverPidGone':not Path('/proc/'+str(pid)).exists(),'authFileGone':not auth.exists(),'authDirectoryGone':not auth.parent.exists()}
            if not all(display_cleanup.values()):cleanup.append(repr(display_cleanup));code=1
        else:display_cleanup=None
        zen=None
        if runner_result:
            try:
                zen=json.loads(Path(runner_result).read_text()).get('zenGuard')
                if zen and zen.get('acquired') and not (zen.get('released') and zen.get('cleanupConfirmed')):
                    cleanup.append('Canonical Zen guard retained or cleanup unconfirmed');code=1
            except BaseException as failure:cleanup.append(repr(failure));code=1
        remaining_slots=[slot['path'] for slot in recovery['slots'] if Path(slot['path']).exists()]
        if remaining_slots:cleanup.append('Recorded own slot paths remain: '+repr(remaining_slots));code=1
        write('native-outer.json',{'outerExitCode':code,'signal':cancelled[0] if cancelled else None,'error':error,'cleanupErrors':cleanup,
            'beforeGuards':before,'afterGuards':after,'displayCleanup':display_cleanup,'canonicalZenGuard':zen,
            'recordedOwnSlotPathsRemaining':remaining_slots,'runnerResult':runner_result,'runnerReturnCode':runner_return,'at':utc()})
sys.exit(code)
