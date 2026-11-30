"""One stock Shipping invocation; private CPU limit and exact byte-preserving mode workaround."""
from preflight import C, STATE, SOURCE, digest, guard, load, resources, utc, write
from pathlib import Path
import contextlib
import json
import os
import re
import subprocess
import sys
import traceback

if sys.argv[1:] != ['--execute-after-root-go']:
    raise SystemExit('Preparation only: explicit Root go required')
go = json.loads((STATE/'root-go.json').read_text())
if not (go.get('rootGo') and go.get('renderedAcceptanceReviewed') and go.get('allowExactTessellationModeWorkaround')):
    raise SystemExit('Root reviewed rendered acceptance and concrete Shipping go required')
if (STATE/'native-outer.json').exists() or Path(C['output']).exists():
    raise SystemExit('Never overwrite/retry a prior Shipping attempt')
for path,binding in json.loads((STATE/'prepared-files.json').read_text())['files'].items():
    if digest(Path(path)) != binding['sha256']:
        raise SystemExit('Prepared input changed: '+path)
runner = load('shipping_2544_runner',SOURCE/'tools/unreal-engine/run-linux.py')
release = load('shipping_2544_official_release',SOURCE/'tools/unreal-engine/release-linux.py')
real_arguments, real_run, real_slot = release.uat_arguments, runner.run_process, runner.editor_slot
recovery = {'wrapperPID':os.getpid(),'slots':[],'nativeCommand':None,'run':C['output'],'zenGuard':None,'at':utc()}
code,error,before,after,private = 1,None,None,None,None
cleanup = []


def arguments(engine, output):
    stock = real_arguments(engine,output)
    actual = stock + ['-AdditionalCookerOptions='+C['additionalCookerOptions']]
    if C['additionalCookerOptions'] != '-corelimit=4' or actual[:-1] != stock:
        raise RuntimeError('Only process-local cook CPU limit may differ from stock UAT arguments')
    write('uat-arguments.json',{'stock':stock,'actual':actual,'onlyAdditionalCookerCoreLimit':True})
    return actual


@contextlib.contextmanager
def recorded_slot(owner):
    # The unchanged release.main has already acquired its actual Zen guard.
    zen = json.loads((runner.ZEN_GUARD/'owner.json').read_text())
    if zen['wrapperPid'] != os.getpid() or zen['owner'] != owner:
        raise RuntimeError('Actual own Zen guard must precede PC-slot acquisition')
    with real_slot(owner):
        owned = [{'path':str(path.parent),'owner':path.read_text().strip()}
                 for path in (Path.home()/'.local/state/lunden-editor-slots').glob('slot-*/owner')
                 if path.read_text().strip()==owner]
        if len(owned)!=1 or len(list((Path.home()/'.local/state/lunden-editor-slots').glob('slot-*')))!=1:
            raise RuntimeError('Exactly one own native slot and no others required')
        recovery.update(slots=owned,zenGuard=zen,at=utc())
        write('owned-run-state.json',recovery)
        yield


def checked_run(command, env, timeout, cancelled=(), cleanup_state=None):
    expected = arguments(Path(C['engineRoot']),Path(C['output']))
    if command[4:] != expected or timeout != C['uatTimeoutSeconds']:
        raise RuntimeError('Unexpected UAT invocation or timeout')
    if any(key in env for key in ('VK_DRIVER_FILES','VK_ICD_FILENAMES','SDL_VIDEODRIVER','SDL_VIDEO_DRIVER')):
        raise RuntimeError('Diagnostic driver overrides must not enter this stock Shipping cook')
    recovery.update(nativeCommand=command,at=utc())
    write('owned-run-state.json',recovery)
    vendor = Path(C['engineRoot'])/C['tessellation']
    identity = vendor.stat()
    original_mode = identity.st_mode & 0o777
    if original_mode != 0o555 or digest(vendor) != C['tessellationSHA256']:
        raise RuntimeError('Exact reviewed Tessellation vendor bytes/mode required')
    mode = {'path':str(vendor),'sha256Before':digest(vendor),'originalMode':oct(original_mode),
            'device':identity.st_dev,'inode':identity.st_ino,'restored':False,'vendorBytesChanged':False}
    write('tessellation-mode.json',mode)
    try:
        # Explicit Root-go-bounded recurrence of the 2534 copy-permission workaround.
        # No dummy staged file, copy replacement, cook retry, or vendor-byte write.
        os.chmod(vendor, int(C['tessellationTemporaryMode'],8))
        mode.update(actualTemporaryMode=oct(vendor.stat().st_mode & 0o777),sha256Temporary=digest(vendor))
        write('tessellation-mode.json',mode)
        if mode['sha256Temporary'] != C['tessellationSHA256']:
            raise RuntimeError('Vendor bytes changed during mode-only preparation')
        return real_run(command,env,timeout,cancelled,cleanup_state=cleanup_state)
    finally:
        try:
            current=vendor.stat()
            if (current.st_dev,current.st_ino)!=(identity.st_dev,identity.st_ino) or digest(vendor)!=C['tessellationSHA256']:
                raise RuntimeError('Vendor identity/bytes changed; do not modify an unknown replacement')
            os.chmod(vendor,original_mode)
            if vendor.stat().st_mode & 0o777 != original_mode:
                raise RuntimeError('Vendor original mode restoration failed')
            mode.update(restored=True,sha256After=digest(vendor),modeAfter=oct(original_mode),at=utc())
        except BaseException as failure:
            mode['restoreError']=repr(failure)
            cleanup_state['cleanupConfirmed']=False  # Retain actual Zen guard on uncertainty.
            raise
        finally:
            write('tessellation-mode.json',mode)


release.uat_arguments = arguments
release.load_runner = lambda: runner
runner.editor_slot = recorded_slot
runner.run_process = checked_run
with runner.cancellation_signals() as cancelled:
    try:
        canonical=json.loads(Path(C['canonicalResult']).read_text())
        if not (canonical['completed'] and canonical['passed']):
            raise RuntimeError('Current canonical chain must have passed')
        before=guard()
        resources()
        if cancelled:raise runner.RunCancelled()
        display=load('shipping_private_display',STATE/'private-display.py')
        with display.private_display(STATE) as private:
            write('native-private-display.json',private)
            if cancelled:raise runner.RunCancelled()
            release.main(['--engine-root',C['engineRoot'],'--output',C['output'],
                          '--version',C['appVersion'],'--content',str(C['contentVersion']),
                          '--timeout',str(C['uatTimeoutSeconds'])])
        cook_log=(Path(C['output'])/'BuildCookRun.log').read_text(errors='replace')
        counts=[int(n) for n in re.findall(r'Using (\d+) local workers for shader compilation',cook_log)]
        cores=[int(n) for n in re.findall(r'Number of logical cores available for the process: (\d+)',cook_log)]
        cook_commands=[line for line in cook_log.splitlines() if line.startswith('Running: ') and '-run=Cook' in line]
        write('shader-workers.json',{'actualWorkerCounts':counts,'actualLogicalCores':cores,'actualCookCommands':cook_commands,'limit':3})
        if not counts or max(counts)>3 or not cores or max(cores)>4 or not cook_commands or any('-corelimit=4' not in line for line in cook_commands):
            raise RuntimeError('Actual cooker command/core/worker cap not positively verified')
        copies={}
        for name,path in [('vendor',Path(C['engineRoot'])/C['tessellation']),
                          ('stage',Path(C['output'])/'stage/Linux'/C['tessellation']),
                          ('archive',Path(C['output'])/'archive/Linux'/C['tessellation'])]:
            copies[name]={'path':str(path),'sha256':digest(path),'mode':oct(path.stat().st_mode & 0o777)}
            if copies[name]['sha256']!=C['tessellationSHA256']:
                raise RuntimeError('Tessellation bytes differ in '+name)
        write('tessellation-copy-check.json',copies)
        code=0
    except BaseException as failure:
        error=repr(failure)
        traceback.print_exc()
    finally:
        try:after=guard()
        except BaseException as failure:cleanup.append(repr(failure));code=1
        if cancelled:code=128+cancelled[0]
        display_cleanup=None
        if private:
            auth=Path(private['serverCommand'][-1])
            display_cleanup={'serverPidGone':not Path('/proc/'+str(private['serverPID'])).exists(),
                             'authFileGone':not auth.exists(),'authDirectoryGone':not auth.parent.exists()}
            if not all(display_cleanup.values()):cleanup.append(repr(display_cleanup));code=1
        release_result=Path(C['output'])/'result.json'
        actual=json.loads(release_result.read_text()) if release_result.is_file() else None
        zen=actual.get('zenGuard') if actual else None
        if zen and zen.get('acquired') and not (zen.get('released') and zen.get('cleanupConfirmed')):
            cleanup.append('Canonical Zen guard retained or cleanup unconfirmed');code=1
        remaining=[slot['path'] for slot in recovery['slots'] if Path(slot['path']).exists()]
        if remaining:cleanup.append('Own recorded slots remain: '+repr(remaining));code=1
        write('native-outer.json',{'outerExitCode':code,'error':error,'signal':cancelled[0] if cancelled else None,
             'cleanupErrors':cleanup,'beforeGuards':before,'afterGuards':after,'displayCleanup':display_cleanup,
             'canonicalZenGuard':zen,'recordedOwnSlotPathsRemaining':remaining,
             'uatResult':str(release_result),'uatPassed':actual.get('passed') if actual else False,'at':utc()})
sys.exit(code)
