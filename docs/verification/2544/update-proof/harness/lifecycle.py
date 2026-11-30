"""Private proof ownership only. Failed finite cleanup retains its exact leases."""
from contextlib import contextmanager
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

P = Path(__file__).resolve().parent
OWNER = 'olw-win10-codex-20261130 #2544 installed-proof'


def write(path, value):
    pending = path.with_suffix('.tmp')
    pending.write_text(json.dumps(value, indent=2) + '\n')
    pending.replace(path)


def load(name, path, digest):
    path = Path(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f'Pinned helper changed: {path}')
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def stop_own(process, receipt, grace=10):
    """Only this retained Popen child is signalled; no name/global/group lookup."""
    receipt.update(pid=process.pid, cleanupConfirmed=False)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if process.poll() is not None:
            break
        try:
            process.send_signal(sig)
            receipt.setdefault('signals', []).append(int(sig))
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            continue
    if process.poll() is None:
        raise RuntimeError(f'Own child {process.pid} did not exit after finite TERM/KILL')
    receipt.update(exitCode=process.wait(timeout=1), cleanupConfirmed=True)


@contextmanager
def lease(path, state, marker_name='owner'):
    """A directory can only be removed after cleanup and exact identity checks."""
    path = Path(path)
    path.mkdir(mode=0o700)
    identity = path.stat()
    marker = path / marker_name
    data = (OWNER + '\n').encode()
    state.update(device=identity.st_dev, inode=identity.st_ino, path=str(path), acquired=True, released=False, cleanupConfirmed=True,
                 ownerPID=os.getpid(), startTicks=Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
    try:
        marker.write_bytes(data)
        yield state
    finally:
        if state['cleanupConfirmed']:
            current = path.lstat()
            if ((current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino)
                    or set(path.iterdir()) != {marker} or marker.read_bytes() != data):
                raise RuntimeError('Own lease identity changed; retaining it')
            marker.unlink()
            path.rmdir()
            state['released'] = True


@contextmanager
def slot(state):
    slots = Path.home() / '.local/state/lunden-editor-slots'
    slots.mkdir(parents=True, exist_ok=True)
    selected = next((slots / f'slot-{n}' for n in range(1, 4)
                     if not (slots / f'slot-{n}').exists()), None)
    if selected is None:
        raise RuntimeError('All three PC-wide native slots are occupied')
    # mkdir in lease is atomic; a race fails closed rather than stealing a slot.
    with lease(selected, state):
        if any(path != selected for path in slots.glob('slot-*')):
            raise RuntimeError('This single-native proof requires every other PC slot to be empty')
        yield state


def native_gate(memory):
    first = memory.sample()
    time.sleep(10)
    pressure = memory.baseline_gate(first, memory.sample())
    native = ('UnrealEditor', 'ShaderCompileWorker', 'UnrealGame-Linux-Shipping')
    active = []
    for entry in Path('/proc').iterdir():
        if entry.name.isdigit():
            try:
                exe = (entry / 'exe').resolve(strict=True)
                if any(exe.name.startswith(name) for name in native):
                    active.append({'pid': int(entry.name), 'exe': str(exe)})
            except (OSError, PermissionError):
                pass
    command = "@{free=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory; native=@(Get-CimInstance Win32_Process | Where-Object {$_.Name -match '^(UnrealEditor|ShaderCompileWorker|Lunden-Win64-Shipping|UnrealGame)' } | Select-Object ProcessId,Name,ExecutablePath)} | ConvertTo-Json -Depth 4 -Compress"
    ps = '/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'
    result = subprocess.run([ps, '-NoProfile', '-NonInteractive', '-Command', command],
                            capture_output=True, text=True, timeout=30, check=True)
    windows = json.loads(result.stdout)
    if int(windows['free']) < 10 * 1024**2 or windows['native'] or active:
        raise RuntimeError(f'PC native/memory gate failed: Windows={windows}, Linux={active}')
    slots = list((Path.home()/'.local/state/lunden-editor-slots').glob('slot-*'))
    if len(slots) != 1 or (slots[0]/'owner').read_text() != OWNER + '\n':
        raise RuntimeError('PC slots changed during native preflight')
    return {'memoryPressure': pressure, 'windows': windows, 'linuxNative': active, 'checkedNs': time.time_ns()}


def supervise(runner, command, env, timeout, cancelled, state, on_started):
    """Same isolated invocation/subreaper ownership as the pinned runner; final wait is finite."""
    libc = ctypes.CDLL(None, use_errno=True)
    previous = ctypes.c_int()
    if libc.prctl(37, ctypes.byref(previous), 0, 0, 0) or libc.prctl(36, 1, 0, 0, 0):
        raise OSError(ctypes.get_errno(), 'Cannot supervise own invocation')
    try:
        protected = runner.child_pids()
        if cancelled:
            raise runner.RunCancelled()
        state['cleanupConfirmed'] = False
        deadline = time.monotonic() + timeout
        try:
            process = subprocess.Popen(command, env=env, start_new_session=True)
        except BaseException:
            state['cleanupConfirmed'] = True
            raise
        try:
            state.update(pid=process.pid, command=command)
            state['startTicks'] = Path(f'/proc/{process.pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
            on_started()
            state['deadlineMonotonic'] = deadline
            while True:
                if cancelled:
                    raise runner.RunCancelled()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    return process.wait(timeout=min(.1, remaining))
                except subprocess.TimeoutExpired:
                    pass
        finally:
            runner.stop_children(process, protected)  # Two fixed 10-second cleanup windows.
            state['exitCode'] = process.wait(timeout=1)
            state['cleanupConfirmed'] = True
    finally:
        if libc.prctl(36, previous.value, 0, 0, 0):
            raise OSError(ctypes.get_errno(), 'Cannot restore own subreaper state')
