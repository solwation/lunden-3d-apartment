"""Private one-shot #2544 canonical invocation; authored files protected, Generated may rebuild."""
from pathlib import Path
import contextlib,datetime,hashlib,importlib.util,json,os,subprocess,sys,time,traceback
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
    candidate=json.loads((STATE/'prepared-files.json').read_text())
    for path,item in candidate['files'].items():
        if digest(Path(path))!=item['sha256']:raise RuntimeError('Prepared input changed: '+path)
    return {'at':utc(),'authoredPassed':True,'authoredCount':len(actual),'authoredReadOnly':True,'authoredExactModesPassed':True,'authoredNlinkOne':True,'preparedInputsPassed':True}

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

if sys.argv[1:]!=['--execute-after-root-go']:raise SystemExit('Prepared only: Root go required')
if not (STATE/'root-go.json').exists() or not json.loads((STATE/'root-go.json').read_text()).get('rootGo'):raise SystemExit('Explicit Root go receipt required')
if (STATE/'native-outer.json').exists():raise SystemExit('Never overwrite previous attempt')
runner=load('runner_2544_canonical',SOURCE/'tools/unreal-engine/run-linux.py');runner.ROOT=ROOT;runner.PROJECT=PROJECT
# Private NullRHI configuration only: public CLI validation remains unchanged.
# Use the existing generator; no rendering, shared/default ini or product change.
real_low_ini=runner.low_ini
def canonical_low_ini(cpu_wait=None,shader_reserved_threads=None):
    if cpu_wait is not None or shader_reserved_threads is not None:
        raise RuntimeError('Unexpected public configuration override')
    return real_low_ini(None,C['privateConfigShaderReservedThreads'])
runner.low_ini=canonical_low_ini
real_run_process=runner.run_process
def checked_run_process(command,env,timeout,cancelled=(),cleanup_state=None):
    paths=[Path(arg.split('=',1)[1]) for arg in command if arg.startswith('-DefEngineIni=')]
    if len(paths)!=1:raise RuntimeError('Expected one per-run engine ini')
    actual=paths[0].read_bytes();expected=(STATE/'expected-LowEngine.ini').read_bytes()
    if actual!=expected or hashlib.sha256(actual).hexdigest()!=C['expectedEngineIniSha256']:
        raise RuntimeError('Generated per-run engine configuration differs before Popen')
    write('private-engine-config.json',{'path':str(paths[0]),'sha256':hashlib.sha256(actual).hexdigest(),
        'privateConfigShaderReservedThreads':C['privateConfigShaderReservedThreads'],
        'exactPreparedBytesPassed':True,'checkedBeforeNativePopen':True,'at':utc()})
    return real_run_process(command,env,timeout,cancelled=cancelled,cleanup_state=cleanup_state)
runner.run_process=checked_run_process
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
        if (Path(C['privateState'])/'canonical-sync-result.json').exists():raise RuntimeError('Canonical output already exists')
        seed=json.loads(Path(C['seedManifest']).read_text())
        base=PROJECT/'Content/Lunden/Generated'
        actual={str(p.relative_to(base)):digest(p) for p in base.rglob('*') if p.is_file()}
        if actual!={rel:item['sha256'] for rel,item in seed['files'].items()}:raise RuntimeError('Seed bytes/file set changed before native')
        resources()  # Read-only preflight; actual Zen/PC-slot/memory gates stay in canonical main.
        if cancelled:raise runner.RunCancelled()
        try:
            code=runner.main(['--engine-root',C['engineRoot'],'--data-dir',C['dataDir'],
                '--owner',C['owner'],'--timeout',str(C['engineTimeoutSeconds']),
                'python',str(Path(C['privateState'])/'canonical-sync.py')])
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
        display_cleanup=None  # NullRHI: no Xvfb or visible display is started.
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
