"""Private single invocation wrapper. Native launch requires Root's separate go."""
from pathlib import Path
import contextlib
import datetime
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import traceback

STATE=Path('/home/devcontainers/.local/state/lunden-codex-20261130/2491')
EVIDENCE=STATE
ROOT=Path('/home/devcontainers/wt/codex-2491-frozen')
PROJECT=ROOT/'unreal/Lunden'
SOURCE='a04d9cdefd9ca370f8314a712ffed885f82189c4'
DATA='/mnt/d/LundenLinux/release-2527-20261130'

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name,p):
    spec=importlib.util.spec_from_file_location(name,p);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module

def guard():
    expected=json.loads((EVIDENCE/'fixture-authored-before.json').read_text())
    actual={str(p.relative_to(ROOT)):digest(p) for p in (PROJECT/'Content').rglob('*')
            if p.suffix in ('.uasset','.umap') and 'Generated' not in p.parts}
    if actual!=expected:raise RuntimeError('Authored snapshot changed: '+repr([p for p in set(actual)|set(expected) if actual.get(p)!=expected.get(p)]))
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()!=SOURCE:raise RuntimeError('Frozen HEAD changed')
    return len(actual)

def cache_guard():
    expected=json.loads((EVIDENCE/'cache-complete-inventory.json').read_text())['files']
    actual={prefix+'/'+str(p.relative_to(base))
            for prefix,base in [('Generated',PROJECT/'Content/Lunden/Generated'),('Import',PROJECT/'Import')]
            for p in base.rglob('*') if p.is_file()}
    if actual!=set(expected):
        raise RuntimeError('Frozen cache file set changed: '+repr({'added':sorted(actual-set(expected)),
                                                                 'missing':sorted(set(expected)-actual)}))
    for rel,item in expected.items():
        target=PROJECT/('Content/Lunden/'+rel if rel.startswith('Generated/') else rel)
        if digest(target)!=item['sha256']:raise RuntimeError('Frozen cache changed: '+rel)
    return len(expected)

if sys.argv[1:] != ['--execute-after-root-go']:
    raise SystemExit('Prepared only. Root must approve before --execute-after-root-go.')
runner=load('private_runner_2491_v3',STATE/'private-run-linux.py')
runner.ROOT=ROOT;runner.PROJECT=PROJECT
code=1;error=None;cleanup=[];staged=None;owned=None;before_count=None;candidate_hash=None
before_cache_count=after_count=after_cache_count=None
before_authored_ok=before_cache_ok=after_authored_ok=after_cache_ok=False
with runner.cancellation_signals() as cancelled:
    try:
        candidate_hash=digest(STATE/'native-candidate.json')
        provenance=json.loads((STATE/'native-candidate.json').read_text())
        for name,sha in provenance['privateFiles'].items():
            if digest(STATE/name)!=sha:raise RuntimeError('Private harness drift: '+name)
        if digest(ROOT/'tools/unreal-engine/tests/save_isolation.py')!=provenance['saveIsolationSHA256']:
            raise RuntimeError('Frozen save helper drift')
        for name,info in provenance['frozenSourceFiles'].items():
            if digest(ROOT/name)!=info:raise RuntimeError('Frozen relevant source drift: '+name)
        if digest(STATE/'materialization.json')!=provenance['materializationSHA256']:raise RuntimeError('Materialization receipt changed')
        if digest(STATE/'node-dependency-preflight.json')!=provenance['dependencyPreflightSHA256']:raise RuntimeError('Dependency receipt changed')
        for path,expected in provenance['externalFiles'].items():
            if digest(Path(path))!=expected:raise RuntimeError('Checker dependency drift: '+path)
        if str((ROOT/'node_modules').resolve())!=provenance['nodeModulesTarget']:raise RuntimeError('Checker dependency symlink changed')
        before_count=guard();before_authored_ok=True
        before_cache_count=cache_guard();before_cache_ok=True
        if (STATE/'native-outer.json').exists():raise RuntimeError('Single-shot result already exists')
        for name in ('lighting-result.json','lighting-clock-observation.json'):
            if (PROJECT/'Saved'/name).exists():raise RuntimeError('Unexpected stale output: '+name)
        mem={k:int(v.split()[0]) for k,v in (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())}
        if mem['MemAvailable']<18*2**20 or mem['SwapTotal']!=mem['SwapFree']:raise RuntimeError('Insufficient WSL memory or swap already used')
        native=[]
        for executable in Path('/proc').glob('[0-9]*/exe'):
            try:
                name=str(executable.resolve(strict=True))
                if any(part in name for part in ('/UnrealEditor','/ShaderCompileWorker','/UnrealGame-Linux-Shipping')):native.append(str(executable))
            except (OSError,RuntimeError):pass
        slots=Path.home()/'.local/state/lunden-editor-slots'
        if native or list(slots.glob('slot-*')):raise RuntimeError('Existing native process or PC slot: '+repr(native))
        powershell='/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'
        win=subprocess.run([powershell,'-NoProfile','-NonInteractive','-Command',
            '$ErrorActionPreference="Stop"; $o=Get-CimInstance Win32_OperatingSystem; '
            '$p=@(Get-CimInstance Win32_Process | Where-Object {$_.Name -match "^(UnrealEditor|ShaderCompileWorker|Lunden-Win64-Shipping|UnrealGame)"} | '
            'ForEach-Object {[pscustomobject]@{pid=$_.ProcessId;name=$_.Name;exe=$_.ExecutablePath}}); '
            '[pscustomobject]@{caption=$o.Caption;freeKiB=$o.FreePhysicalMemory;nativeProcesses=$p}|ConvertTo-Json -Compress -Depth 4'],
            check=True,capture_output=True,text=True,timeout=30)
        windows=json.loads(win.stdout)
        (STATE/'native-start-gate.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'wslAvailableGiB':mem['MemAvailable']/2**20,'swapUsedKiB':mem['SwapTotal']-mem['SwapFree'],
            'windows':windows,'native':native,'slots':[]},indent=2)+'\n')
        if windows['nativeProcesses']:raise RuntimeError('Existing Windows native processes: '+repr(windows['nativeProcesses']))
        if int(windows['freeKiB'])<10*2**20:raise RuntimeError('Windows has less than 10 GiB free')
        if cancelled:raise runner.RunCancelled()
        display=load('private_display_2491',STATE/'private-display.py')
        acquire_slot=runner.editor_slot
        # Hold the PC slot through X11 and fixture cleanup, not only editor lifetime.
        with acquire_slot('olw-win10-codex-20261130 #2491 rendered canonical lighting clock'):
            runner.editor_slot=lambda owner:contextlib.nullcontext()
            try:
                staged=PROJECT/'Content/Python/test_lighting.py'
                if staged.exists():raise RuntimeError('Unexpected staged test')
                owned=digest(STATE/'test_lighting-candidate.py');shutil.copy2(STATE/'test_lighting-candidate.py',staged)
                with display.private_display(STATE) as private:
                    (STATE/'native-private-display.json').write_text(json.dumps(private,indent=2)+'\n')
                    if cancelled:raise runner.RunCancelled()
                    code=runner.main(['--engine-root','/mnt/d/UnrealEngine/5.8.4','--data-dir',DATA,
                        '--owner','olw-win10-codex-20261130 #2491 rendered canonical lighting clock',
                        '--render','--render-size','640x360','--allow-cpu-device','--cpu-automation-wait','30',
                        '--shader-reserved-threads','13','--timeout','600',
                        'tests','Editor.Python.Lunden.test_lighting'])
                # Preserve outputs even on honest native/Automation failure. No retry.
                for name in ('lighting-result.json','lighting-clock-observation.json'):
                    source=PROJECT/'Saved'/name
                    if source.is_file():shutil.copyfile(source,STATE/name)
                runs=list((Path(DATA)/'runs').glob('*-'+str(os.getpid())))
                if len(runs)!=1:raise RuntimeError('Cannot bind this one native invocation')
                run=runs[0]
                (STATE/'native-run-binding.json').write_text(json.dumps({'run':str(run),'wrapperPID':os.getpid()},indent=2)+'\n')
                shutil.copyfile(run/'result.json',STATE/'native-result.json')
                if code==0:
                    payload=json.loads((STATE/'lighting-result.json').read_text())
                    observations=payload['clockObservation']
                    if [o['phase'] for o in observations]!=['before-2s','after-2s']:raise RuntimeError('Missing actual clock observations')
                    for row in observations:
                        for key in ('worldTimeSeconds','worldUnpausedTimeSeconds','worldRealTimeSeconds','worldDeltaSeconds','gamePaused','globalTimeDilation','actorTimeDilation','actorTickEnabled','actorTickInterval','timeScale','hour','slateAllowThrottling'):
                            if isinstance(row[key],dict):raise RuntimeError('Critical clock getter unavailable: '+key)
                        if row['gamePaused'] or not row['actorTickEnabled'] or row['timeScale']!=600 or row['slateAllowThrottling']!=0:raise RuntimeError('Unexpected observed clock state')
                    if observations[1]['worldTimeSeconds']<=observations[0]['worldTimeSeconds']:raise RuntimeError('No actual world time advance')
                    log=(run/'editor.log').read_text(errors='replace')
                    if 'LUNDEN_LIGHTING_TEST_OK' not in log or 'clock throttle restore previous=' not in log:raise RuntimeError('Missing functional completion/restore readback')
                    checker=subprocess.run([provenance['nodeExecutable'],str(ROOT/'tools/unreal-engine/check-sun.mjs'),str(STATE/'lighting-result.json')],cwd=ROOT,capture_output=True,text=True,timeout=30)
                    (STATE/'check-sun.stdout.txt').write_text(checker.stdout);(STATE/'check-sun.stderr.txt').write_text(checker.stderr)
                    (STATE/'check-sun-result.json').write_text(json.dumps({'exitCode':checker.returncode},indent=2)+'\n')
                    if checker.returncode:raise RuntimeError('Source sun checker failed')
            finally:
                try:
                    if owned and staged.is_file():
                        if digest(staged)!=owned:raise RuntimeError('Staged fixture changed; retained')
                        staged.unlink()
                except Exception as failure:
                    cleanup.append(repr(failure));code=1
                try:
                    after_count=guard();after_authored_ok=True
                except Exception as failure:
                    cleanup.append(repr(failure));code=1
                try:
                    after_cache_count=cache_guard();after_cache_ok=True
                except Exception as failure:
                    cleanup.append(repr(failure));code=1
    except (Exception,SystemExit) as failure:
        error=repr(failure);code=failure.code if isinstance(failure,SystemExit) and isinstance(failure.code,int) else 1
        traceback.print_exc()
    finally:
        # The cancellation handler records repeated signals throughout all cleanup.
        if cancelled:code=128+cancelled[0]
        (STATE/'native-outer.json').write_text(json.dumps({'outerExitCode':code,'error':error,'cleanupErrors':cleanup,
            'signal':cancelled[0] if cancelled else None,'frozenSource':SOURCE,'protectedAuthoredCount':before_count,
            'nativeCandidateSHA256':candidate_hash,
            'beforeGuards':{'authoredPassed':before_authored_ok,'authoredCount':before_count,
                            'cachePassed':before_cache_ok,'cacheCount':before_cache_count},
            'afterGuards':{'authoredPassed':after_authored_ok,'authoredCount':after_count,
                           'cachePassed':after_cache_ok,'cacheCount':after_cache_count},
            'fixtureSha256':owned,'at':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
sys.exit(code)
