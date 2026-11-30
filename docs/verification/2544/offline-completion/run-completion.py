"""CPU/files only, one invocation, real own-child wait status, finite own cleanup."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time

P = Path(__file__).resolve().parent
RESULT = P / 'supervisor-result.json'
assert not RESULT.exists() and not (P / 'completion-result.json').exists(), 'No in-place retry'
C = json.loads((P / 'config.json').read_text())
go = json.loads((P / 'root-go.json').read_text())
assert go['rootGo'] is True and go['newNativeStartsAllowed'] == 0
assert go['commandSeconds'] == 180
assert go['preparedManifestSHA256'] == hashlib.sha256((P / 'prepared-files.json').read_bytes()).hexdigest()
start = time.monotonic()
deadline = start + 180
cancelled = []
for watched in (signal.SIGTERM, signal.SIGINT):
    signal.signal(watched, lambda number, frame: cancelled.append(number))
r = {'startedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
     'completed': False, 'passed': False, 'newNativeStarts': 0,
     'commandSeconds': 180, 'finiteOwnChildCleanupSeconds': 10,
     'pid': os.getpid(), 'startTicks': Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19],
     'child': None, 'waitid': None, 'waitpid': None}
child = None


def write():
    tmp = RESULT.with_suffix('.tmp')
    with tmp.open('w') as stream:
        stream.write(json.dumps(r, indent=2) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(RESULT)


def checkpoint():
    if cancelled:
        raise RuntimeError(f'Own supervisor received {cancelled}; sender unknown')
    if time.monotonic() >= deadline:
        raise TimeoutError('Fixed 180-second command budget expired')


def bindings():
    assert hashlib.sha256((P / 'prepared-files.json').read_bytes()).hexdigest() == go['preparedManifestSHA256']
    pins = json.loads((P / 'prepared-files.json').read_text())['files']
    for row in pins:
        checkpoint()
        f = Path(row['path'])
        stat = f.stat()
        assert (stat.st_size, stat.st_mtime_ns, stat.st_ino, stat.st_dev) == (
            row['bytes'], row['mtimeNs'], row['inode'], row['device']), str(f)
        assert hashlib.sha256(f.read_bytes()).hexdigest() == row['sha256'], str(f)
        checkpoint()


def status():
    return os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)


def reap(value):
    r['waitid'] = {'si_pid': value.si_pid, 'si_code': value.si_code, 'si_status': value.si_status}
    pid, raw = os.waitpid(child.pid, os.WNOHANG)
    assert pid == child.pid, 'Only reap our observed terminal child'
    child.returncode = os.waitstatus_to_exitcode(raw)
    r['waitpid'] = {'pid': pid, 'rawStatus': raw, 'exitCode': child.returncode,
                    'signalled': os.WIFSIGNALED(raw),
                    'signal': os.WTERMSIG(raw) if os.WIFSIGNALED(raw) else None}


write()
try:
    bindings()
    r['preflightBindingsPassed'] = True
    command = ['dotnet', str(P / 'bin/Lunden.Launcher.Tests.dll'), str(P / 'config.json')]
    r['command'] = command
    checkpoint()
    child = subprocess.Popen(command, cwd=P)
    r['child'] = {'pid': child.pid, 'startTicks': Path(f'/proc/{child.pid}/stat').read_text().rsplit(')', 1)[1].split()[19]}
    write()
    while True:
        value = status()
        if value is not None:
            reap(value)
            break
        checkpoint()
        time.sleep(.1)
    assert child.returncode == 0, 'Actual completion verifier failed'
    bindings()
    r['postflightBindingsPassed'] = True
    actual = json.loads((P / 'completion-result.json').read_text())
    assert actual['passed'] and actual['completed'] and actual['newNativeStarts'] == 0
    assert actual['newUpdaterHTTPAttempts'] == 0 and actual['newProductionRunInstalledExitCode'] == 0
    r.update(completed=True, passed=True)
except BaseException as error:
    r['error'] = repr(error)
finally:
    if child is not None and r['waitpid'] is None:
        for number in (signal.SIGTERM, signal.SIGKILL):
            value = status()
            if value is not None:
                reap(value)
                break
            try:
                # Only this still-unreaped own child: do not call Popen.send_signal,
                # whose implicit poll could consume the raw wait status.
                os.kill(child.pid, number)
                r.setdefault('ownChildCleanupSignals', []).append(int(number))
            except ProcessLookupError:
                pass
            end = time.monotonic() + 5
            while time.monotonic() < end:
                value = status()
                if value is not None:
                    reap(value)
                    break
                time.sleep(.1)
            if r['waitpid'] is not None:
                break
    r['ownChildReaped'] = child is None or r['waitpid'] is not None
    r['outstandingOwnIdentity'] = r['child'] if not r['ownChildReaped'] else None
    r['receivedSignals'] = cancelled
    r['seconds'] = round(time.monotonic() - start, 6)
    r['finishedAt'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    write()
raise SystemExit(0 if r['passed'] and r['ownChildReaped'] else 1)
