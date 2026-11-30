"""Private one-shot #2544 rendered release checks; temporary scripts and every owned map have scoped cleanup."""
from pathlib import Path
import contextlib,datetime,hashlib,importlib.util,json,os,shutil,subprocess,sys,time,traceback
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

if sys.argv[1:]!=['--execute-after-root-go']:raise SystemExit('Prepared only: Root go required')
if not (STATE/'root-go.json').exists() or not json.loads((STATE/'root-go.json').read_text()).get('rootGo'):raise SystemExit('Explicit Root go receipt required')
if (STATE/'native-outer.json').exists():raise SystemExit('Never overwrite previous attempt')
runner=load('runner_2544_canonical',SOURCE/'tools/unreal-engine/run-linux.py');runner.ROOT=ROOT;runner.PROJECT=PROJECT
real_run_process=runner.run_process
def checked_run_process(command,env,timeout,cancelled=(),cleanup_state=None):
    paths=[Path(arg.split('=',1)[1]) for arg in command if arg.startswith('-DefEngineIni=')]
    if len(paths)!=1:raise RuntimeError('Expected one per-run engine ini')
    actual=paths[0].read_bytes();expected=(STATE/'expected-LowEngine.ini').read_bytes()
    if actual!=expected or hashlib.sha256(actual).hexdigest()!=C['expectedEngineIniSha256']:
        raise RuntimeError('Generated per-run engine configuration differs before Popen')
    write('private-engine-config.json',{'path':str(paths[0]),'sha256':hashlib.sha256(actual).hexdigest(),
        'shaderReservedThreads':13,'cpuAutomationWaitSeconds':30,
        'exactPreparedBytesPassed':True,'checkedBeforeNativePopen':True,'at':utc()})
    return real_run_process(command,env,timeout,cancelled=cancelled,cleanup_state=cleanup_state)
runner.run_process=checked_run_process
code=1;error=None;cleanup=[];before=None;after=None;private=None;runner_result=None;runner_return=None
staged=[]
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
        canonical=json.loads(Path(C['canonicalResult']).read_text())
        if not (canonical['completed'] and canonical['passed']):raise RuntimeError('Current canonical chain has not passed')
        before=guard()
        if (STATE/'capture-fixture-result.json').exists() or (STATE/'water-result.json').exists():raise RuntimeError('Never overwrite previous fixture results')
        if (PROJECT/'Saved/ui-result.json').exists():raise RuntimeError('Expected fresh owned UI result path')
        resources()  # Read-only preflight; actual Zen/PC-slot/memory gates stay in canonical main.
        if cancelled:raise runner.RunCancelled()
        try:
            for source,target in [(SOURCE/'tools/unreal-engine/tests/test_ui.py',PROJECT/'Content/Python/test_ui.py'),
                                  (STATE/'test_release_water.py',PROJECT/'Content/Python/test_release_water.py'),
                                  (STATE/'test_zz_release_capture.py',PROJECT/'Content/Python/test_zz_release_capture.py')]:
                if target.exists():raise RuntimeError('Refusing to overwrite staged script: '+str(target))
                target.parent.mkdir(parents=True,exist_ok=True)
                content=source.read_bytes()
                with target.open('xb') as stream:stream.write(content)
                expected=digest(source)
                staged.append((target,expected))
                if digest(target)!=expected:raise RuntimeError('Staged script bytes differ')
            write('staged-owned-scripts.json',{'files':[{'path':str(path),'sha256':sha} for path,sha in staged]})
            display=load('display_2544_rendered',STATE/'private-display.py')
            with display.private_display(STATE) as private:
                write('native-private-display.json',private)
                if cancelled:raise runner.RunCancelled()
                test_start_ns=time.time_ns()
                write('test-start-receipt.json',{'source':C['source'],'testStartNs':test_start_ns,'at':utc()})
                os.environ['LUNDEN_2544_TEST_START_NS']=str(test_start_ns)
                code=runner.main(['--engine-root',C['engineRoot'],'--data-dir',C['dataDir'],
                    '--owner',C['owner'],'--render','--allow-cpu-device','--cpu-automation-wait','30',
                    '--shader-reserved-threads','13','--timeout',str(C['engineTimeoutSeconds']),
                    'tests','Editor.Python.Lunden.test_release_water+Editor.Python.Lunden.test_ui+Editor.Python.Lunden.test_zz_release_capture'])
                runner_return=code
                if runner_result is None:raise RuntimeError('Missing canonical runner result')
                write('runner-result-location.json',{'result':runner_result})
        finally:
            for target,expected in reversed(staged):
                try:
                    if digest(target)!=expected:raise RuntimeError('Own staged script changed; retaining '+str(target))
                    target.unlink()
                except BaseException as failure:cleanup.append(repr(failure));code=1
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
