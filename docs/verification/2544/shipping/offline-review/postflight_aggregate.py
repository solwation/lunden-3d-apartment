"""Read-only evidence aggregate; preserve private failure and require Root acceptance. No native launch or repair."""
from pathlib import Path
import datetime
import hashlib
import importlib.util
import json
import re
import shlex
import subprocess
import sys

P = Path(__file__).resolve().parents[1]
C = json.loads((P / 'config.json').read_text())
OUT = Path(C['output'])
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'source': C['source'],
          'accepted': False, 'requiresRootReview': True, 'evidenceComplete': False, 'gates': {}, 'inputs': [],
          'limits': 'Existing negative private wrapper/supervisor/recorder/tool1 remain unchanged. Actual stock UAT0 and exact cook-only raw core4/worker3 are distinct. No new native, script change, mode change or status rewrite.'}


def require(value, message):
    if not value:
        raise ValueError(message)


def receipt(path):
    path = Path(path)
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    r = {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha, 'mtimeNs': path.stat().st_mtime_ns}
    report['inputs'].append(r)
    return r


def document(path):
    receipt(path)
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def text(path):
    receipt(path)
    return Path(path).read_text(encoding='utf-8-sig', errors='strict')


def gate(name, operation):
    try:
        report['gates'][name] = {'passed': True, 'detail': operation()}
    except Exception as error:
        report['gates'][name] = {'passed': False, 'error': repr(error)}


def source_world():
    prepared = document(P / 'prepared-files.json')
    require(len(prepared['files']) == 27, 'Prepared inventory differs')
    for path, binding in prepared['files'].items():
        require(receipt(path)['sha256'] == binding['sha256'], 'Prepared input drift: ' + path)
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location('offline_shipping_preflight', P / 'preflight.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # Only unchanged preflight helpers, never run-shipping or native entrypoints.
    return module.guard()


def status_chain():
    release = document(OUT / 'result.json')
    private = document(P / 'native-outer.json')
    supervisor = document(P / 'supervisor-result.json')
    recorder = document(P / 'recorder-result.json')
    tool = document(P / 'caller-tool-status.json')
    log = text(OUT / 'BuildCookRun.log')
    require(release['commit'] == C['source'] and release['passed'] is True and release['uatExitCode'] == 0
            and release['logErrors'] == [], 'Stock release failed/source differs')
    require('BUILD SUCCESSFUL' in log and 'AutomationTool exiting with ExitCode=0 (Success)' in log, 'Actual UAT success markers missing')
    require(private['outerExitCode'] == supervisor['rawWaitpid']['exitCode'] == recorder['actualChildExitCode']
            == recorder['wrapperIntendedExitCode'] == tool['exitCode'] == 1, 'Preserved private failure chain differs')
    require(private['error'] == "RuntimeError('Actual cooker command/core/worker cap not positively verified')"
            and private['uatPassed'] is True and private['signal'] is None, 'Private failure cause differs')
    require(supervisor['rawWaitpid']['exitedNormally'] is True and supervisor['rawWaitpid']['status'] == 256
            and recorder['waitpid']['exitedNormally'] is True and recorder['waitpid']['rawStatus'] == 256, 'Private raw wait differs')
    require(supervisor['cancelReason'] is None and not supervisor['receivedSignals'] and not supervisor['outstandingUnreaped']
            and supervisor['cleanupConfirmed'] is True and not private['cleanupErrors'], 'Timeout/cancel/cleanup uncertainty')
    return {'stockReleasePassed': True, 'stockUatExit': 0, 'privateWrapperExit': 1, 'supervisorExit': 1,
            'recorderExit': 1, 'actualToolExit': 1, 'normalRawWaits': [256, 256], 'originalFailureRetained': True,
            'toolSession': tool['toolSession'], 'toolCompletionChunk': tool['completionChunk']}


def actual_cook_cap():
    provenance = document(P / 'actual-cook-log-provenance.json')
    require(provenance['source'] == C['source'] and provenance['output'] == C['output'], 'Cook provenance source/run differs')
    cook_receipt = receipt(provenance['copyPath'])
    require(cook_receipt['sha256'] == provenance['sha256'] and cook_receipt['mtimeNs'] == provenance['originalArchivedMtimeNs'], 'Actual cook copy bytes/mtime differ')
    cook = text(provenance['copyPath'])
    uat = text(OUT / 'BuildCookRun.log')
    commands = [line for line in uat.splitlines() if line.startswith('Running: ') and '-run=Cook' in line]
    require(commands == [provenance['actualCommandLine']], 'Different/multiple cook invocation')
    argv = shlex.split(commands[0][len('Running: '):])
    require(argv == provenance['actualCookArgv'] == provenance['editorIdentity']['argv'], 'Actual editor argv differs')
    require(argv[0] == str(Path(C['engineRoot']) / 'Engine/Binaries/Linux/UnrealEditor')
            and argv[1] == str(Path(C['sourceRoot']) / 'unreal/Lunden/Lunden.uproject')
            and '-corelimit=4' in argv and '-run=Cook' in argv, 'Cook source/corelimit contract differs')
    require(next(a.split('=', 1)[1] for a in argv if a.startswith('-abslog=')) == provenance['originalAbslogPath'], 'Actual abslog differs')
    require(provenance['originalAbslogPath'] in cook and '-corelimit=4' in cook, 'Actual raw log command metadata missing')
    move_log = text(P / 'actual-uat-full.log')
    expected_events = ['SafeCopyFile ' + provenance['originalAbslogPath'] + ' ' + provenance['automationToolArchivedPath'],
                       'SafeDeleteFile ' + provenance['originalAbslogPath']]
    require(provenance['automationToolRawMoveEvents'] == expected_events
            and all(event in move_log for event in expected_events), 'Exact UAT archival linkage missing')
    cores = [int(n) for n in re.findall(r'Number of logical cores available for the process: (\d+)', cook)]
    workers = [int(n) for n in re.findall(r'Using (\d+) local workers for shader compilation', cook)]
    require(cores and all(0 < n <= 4 for n in cores) and workers and all(0 < n <= 3 for n in workers), 'Actual cook-only cap not verified')
    other = document(P / 'shader-workers.json')
    require(other['actualLogicalCores'] == [16, 16, 16] and other['actualWorkerCounts'] == [3], 'Original process-mixed readback changed')
    current_command = None
    associations = []
    for line in uat.splitlines():
        if line.startswith('Running: '):
            current_command = line
        if 'Number of logical cores available for the process:' in line:
            associations.append({'command': current_command, 'line': line})
    require(len(associations) == 3 and all('/UnrealPak ' in item['command'] for item in associations), 'Unexpected aggregate core-log process attribution')
    return {'actualCookLogicalCores': cores, 'actualCookShaderWorkerCounts': workers,
            'actualCookLog': cook_receipt, 'cookEditorIdentity': provenance['editorIdentity'],
            'archivalMoveEvents': expected_events, 'otherAggregateCoreLines': associations,
            'reasonPrivateCheckerFailed': 'It used all-process UAT aggregate, including UnrealPak16; actual cook-only raw log has4.'}


def vendor_archive():
    mode = document(P / 'tessellation-mode.json')
    vendor = Path(C['engineRoot']) / C['tessellation']
    stat = vendor.stat()
    require(mode['restored'] is True and mode['originalMode'] == mode['modeAfter'] == '0o555'
            and stat.st_mode & 0o777 == 0o555 and (stat.st_dev, stat.st_ino) == (mode['device'], mode['inode']), 'Vendor mode/identity not restored')
    require(all(mode[k] == C['tessellationSHA256'] for k in ('sha256Before', 'sha256Temporary', 'sha256After'))
            and mode['vendorBytesChanged'] is False, 'Vendor bytes changed')
    copies = {}
    for name, path in [('vendor', vendor), ('stage', OUT / 'stage/Linux' / C['tessellation']), ('archive', OUT / 'archive/Linux' / C['tessellation'])]:
        item = receipt(path)
        require(item['sha256'] == C['tessellationSHA256'], 'Tessellation bytes differ in ' + name)
        copies[name] = dict(item, mode=oct(path.stat().st_mode & 0o777))
    package = OUT / 'archive/Linux'
    info = document(package / 'build-info.json')
    require(info['commit'] == C['source'] and info['appVersion'] == C['appVersion'] == '0.3.5'
            and info['contentVersion'] == C['contentVersion'] == 25 and info['engineVersion'] == '5.8.4'
            and info['import']['gate'] == 'passed', 'Build metadata/source differs')
    runtime = info['runtime']['path']
    require(runtime == 'Engine/Binaries/Linux/UnrealGame-Linux-Shipping', 'Unexpected runtime')
    vendor_runtime, archive_runtime = receipt(Path(C['engineRoot']) / runtime), receipt(package / runtime)
    require(vendor_runtime['sha256'] == archive_runtime['sha256'] == info['runtime']['sha256'], 'Stock runtime mismatch')
    expected_blob = subprocess.check_output(['git', 'rev-parse', C['source'] + ':tools/unreal-engine/release-linux.py'], cwd=C['sourceRoot'], text=True).strip()
    require(info['releaseScriptBlob'] == expected_blob, 'Release script source blob differs')
    archive_files = {str(path.relative_to(package)): receipt(path) for path in sorted(package.rglob('*')) if path.is_file()}
    return {'tessellation': copies, 'buildInfo': info, 'runtimeBytesMatchStock': True,
            'archiveFiles': archive_files, 'archiveFileCount': len(archive_files), 'archiveBytes': sum(i['bytes'] for i in archive_files.values())}


def cleanup():
    identities = {}
    def walk(value):
        if isinstance(value, dict):
            if type(value.get('pid')) is int and value.get('startTicks') is not None:
                identities[(value['pid'], str(value['startTicks']))] = value
            for child in value.values(): walk(child)
        elif isinstance(value, list):
            for child in value: walk(child)
    for name in ('launch-start-receipt.json', 'native-start-identities.json', 'cook-native-identities.json', 'supervisor-result.json', 'recorder-result.json'):
        walk(document(P / name))
    states = []
    for pid, ticks in sorted(identities):
        proc = Path('/proc') / str(pid)
        try:
            raw = (proc / 'stat').read_text(); actual = raw[raw.rindex(')')+2:].split()[19]
        except FileNotFoundError:
            actual = None
        states.append({'pid': pid, 'expectedStartTicks': ticks, 'actualStartTicks': actual, 'sameIdentityAlive': actual == ticks})
    display = document(P / 'native-private-display.json')
    auth = Path(display['serverCommand'][-1])
    paths = [Path('/tmp/lunden-unreal-zen-8558.lock'), Path.home() / '.local/state/lunden-editor-slots/slot-1', auth, auth.parent]
    absent = [{'path': str(path), 'absent': not path.exists()} for path in paths]
    require(not any(item['sameIdentityAlive'] for item in states) and all(item['absent'] for item in absent), 'Owned identity or path remains')
    native = []
    for executable in Path('/proc').glob('[0-9]*/exe'):
        try:
            if executable.resolve(strict=True).name in ('UnrealEditor', 'UnrealEditor-Cmd', 'UnrealPak', 'ShaderCompileWorker', 'zenserver'):
                native.append(str(executable))
        except OSError:
            pass
    require(not native, 'Live native processes remain')
    return {'recordedOwnedIdentities': states, 'ownedPaths': absent, 'noLiveLinuxNative': True,
            'scope': 'Recorded own identities plus read-only executable-name check; no process signals or OS changes.'}


gate('sourceAuthoredWorldPrepared', source_world)
gate('unchangedRawStatusChain', status_chain)
gate('actualCookOnlyCap', actual_cook_cap)
gate('vendorStageArchiveRuntime', vendor_archive)
gate('independentCleanup', cleanup)
report['evidenceComplete'] = all(item['passed'] for item in report['gates'].values())
output = P / 'offline-review/postflight-result.json'
with output.open('x') as stream:
    json.dump(report, stream, indent=2); stream.write('\n')
print(json.dumps({'evidenceComplete': report['evidenceComplete'], 'accepted': False,
                  'gates': {name: item['passed'] for name, item in report['gates'].items()}}))
raise SystemExit(0 if report['evidenceComplete'] else 1)
