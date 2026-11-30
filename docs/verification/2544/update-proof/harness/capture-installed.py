"""Capture only the exact installed Shipping child's X11 drawable; never the desktop."""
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
from lifecycle import load, native_gate, slot, stop_own


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def write(path, data):
    pending = path.with_suffix('.tmp')
    pending.write_text(json.dumps(data, indent=2) + '\n')
    pending.replace(path)


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    out = Path(spec['output']).resolve()
    allowed = Path('/mnt/d/LundenLinux/release-2544-20261130/update-proof').resolve()
    if not out.is_relative_to(allowed) or out.name not in ('candidate-capture', 'offline-capture'):
        raise RuntimeError('Unexpected private proof output')
    command = spec['command']
    binary = Path(command[0]).resolve(strict=True)
    if not binary.is_relative_to(Path(spec['installRoot']).resolve() / 'versions'):
        raise RuntimeError('Game must come from the verified private installation')
    if binary.name != 'UnrealGame-Linux-Shipping':
        raise RuntimeError('Unexpected installed entry point')
    pins = json.loads(Path(__file__).with_name('helper-pins.json').read_text())
    helpers = load('lunden_prior_own_window_capture', pins['window']['path'], pins['window']['sha256'])
    runner = load('lunden_capture_ownership', pins['runner']['path'], pins['runner']['sha256'])
    memory = load('lunden_capture_memory', pins['memory']['path'], pins['memory']['sha256'])
    health = memory.Health()
    baseline = None
    next_health = 0
    profile = Path(spec['userData']) / 'Saved/Config/Linux/GameUserSettings.ini'
    if not profile.is_file():
        raise RuntimeError('Installed proof must reuse actual UserData settings seeded before Apply')
    command += ['-unattended', '-vulkan', '-sm5', '-AllowCPUDevices', '-windowed', '-nohighdpi',
                '-ResX=640', '-ResY=360', '-nosplash', '-nosound', '-stdout',
                '-FullStdOutLogOutput', f'-abslog={out}/game.log']
    env = dict(os.environ, VK_DRIVER_FILES='/usr/share/vulkan/icd.d/lvp_icd.json',
               VK_ICD_FILENAMES='/usr/share/vulkan/icd.d/lvp_icd.json',
               SDL_VIDEODRIVER='x11', SDL_VIDEO_DRIVER='x11')
    result = {'completed': False, 'passed': False, 'command': command,
              'sourceCommit': spec['sourceCommit'], 'pendingAtStart': spec['pending'],
              'binarySHA256': hashlib.file_digest(binary.open('rb'), 'sha256').hexdigest(),
              'profileSHA256Before': hashlib.sha256(profile.read_bytes()).hexdigest(),
              'qualityLimit': 'Explicit software Vulkan/SM5, low stored graphics, 640x360 window, sound disabled; no ordinary GPU/Windows/audio parity claim',
              'offlineLimit': 'Production updater HTTP is denied by the parent; this does not claim an OS-wide network firewall'}
    receipt = out / 'outcome.json'
    write(receipt, result)
    process = None
    protected = []
    libc = ctypes.CDLL(None, use_errno=True)
    previous_subreaper = ctypes.c_int()
    if libc.prctl(37, ctypes.byref(previous_subreaper), 0, 0, 0) or libc.prctl(36, 1, 0, 0, 0):
        raise OSError(ctypes.get_errno(), 'Cannot supervise capture descendants')
    x = None
    display = None
    display_entered = False
    start = time.monotonic()
    cleanup = {'nativeCleanupConfirmed': True, 'displayReleased': True}
    slot_state = {}
    native_slot = slot(slot_state)
    slot_entered = False
    previous_signals = {}
    cancelled_signals = []
    def cancelled(signum, frame):
        result['signal'] = signum
        cancelled_signals.append(signum)
    def check_cancelled():
        nonlocal next_health
        if baseline is not None and time.monotonic() >= next_health:
            record = health.observe(memory.sample(), baseline)
            result.setdefault('memoryHealth', []).append(record)
            next_health = time.monotonic() + 10
            write(receipt, result)
            if record['cancelReason']:
                raise RuntimeError(record['cancelReason'])
        if cancelled_signals:
            raise RuntimeError(f'Installed capture cancelled by signals {cancelled_signals}')
    try:
        for signum in (signal.SIGTERM, signal.SIGINT):
            previous_signals[signum] = signal.signal(signum, cancelled)
        native_slot.__enter__()
        slot_entered = True
        result['slot'] = slot_state
        write(receipt, result)
        virtual = module('lunden_private_display', str(Path(__file__).with_name('virtual_display.py')))
        display = virtual.private_display(out, cleanup)
        cleanup['displayReleased'] = False
        result['virtualDisplay'] = display.__enter__()
        display_entered = True
        write(receipt, result)
        env.update(DISPLAY=os.environ['DISPLAY'], XAUTHORITY=os.environ['XAUTHORITY'])
        env.pop('WAYLAND_DISPLAY', None)
        x = helpers.X11()
        with (out / 'console.log').open('wb') as log:
            result['preflight'] = native_gate(memory)
            baseline = result['preflight']['memoryPressure']['baseline']
            check_cancelled()
            protected = runner.child_pids()  # Includes our separately owned Xvfb.
            process = subprocess.Popen(command, cwd=spec['cwd'], env=env,
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            cleanup['nativeCleanupConfirmed'] = False
            slot_state['cleanupConfirmed'] = False
            result['pid'] = process.pid
            result['startTicks'] = Path(f'/proc/{process.pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
            write(receipt, result)
            deadline = time.monotonic() + 600
            owned = []
            while time.monotonic() < deadline and process.poll() is None:
                check_cancelled()
                owned = x.owned(process.pid)
                if owned:
                    break
                time.sleep(.5)
            if not owned:
                raise RuntimeError('No exact-child mapped Shipping window')
            alive = time.monotonic()
            while time.monotonic() - alive < 30:
                check_cancelled()
                if process.poll() is not None:
                    raise RuntimeError('Installed Shipping exited before liveness observation')
                time.sleep(.5)
            check_cancelled()
            owned = x.owned(process.pid)
            if not owned:
                raise RuntimeError('Installed Shipping window disappeared')
            window, width, height = owned[0]
            if (width, height) != (640, 360):
                raise RuntimeError(f'Unexpected actual drawable {width}x{height}')
            result['image'] = x.capture(process.pid, window, width, height, out / 'shipping-window.png')
            result['aliveSecondsAfterWindow'] = round(time.monotonic() - alive, 3)
            if result['image']['distinctRGB'] < 2:
                raise RuntimeError('Empty/uniform capture; no visible result')
            result['wmDeleteSent'] = x.close_window(process.pid, window)
            if not result['wmDeleteSent']:
                raise RuntimeError('Own-window WM_DELETE failed')
            result['gameExitCode'] = process.wait(timeout=60)
            if process.returncode:
                raise RuntimeError(f'Installed game exit {process.returncode}')
            result['completed'] = True
            result['passed'] = True
    except BaseException as error:
        result['error'] = repr(error)
    finally:
        for signum in previous_signals:
            signal.signal(signum, signal.SIG_IGN)
        try:
            if process is not None:
                stop_own(process, cleanup.setdefault('gameCleanup', {}))
                cleanup['nativeCleanupConfirmed'] = False
                runner.stop_children(process, protected)
                process.wait(timeout=1)
                result['gameExitCode'] = process.returncode
            cleanup['nativeCleanupConfirmed'] = True
        except BaseException as error:
            result['cleanupError'] = repr(error)
            result['passed'] = False
        try:
            if x is not None:
                result['x11Errors'] = x.errors
                x.close()
            if display_entered:
                display.__exit__(None, None, None)
        except BaseException as error:
            result['resourceCleanupError'] = repr(error)
            result['passed'] = False
        finally:
            slot_state['cleanupConfirmed'] = cleanup['nativeCleanupConfirmed'] and cleanup.get('displayReleased', not display_entered)
            try:
                if slot_entered:
                    native_slot.__exit__(None, None, None)
            except BaseException as error:
                result['slotCleanupError'] = repr(error)
                result['passed'] = False
            result['cleanup'] = cleanup
            result['slot'] = slot_state
            if libc.prctl(36, previous_subreaper.value, 0, 0, 0):
                result['subreaperRestoreError'] = ctypes.get_errno()
                result['passed'] = False
        result['profileSHA256After'] = hashlib.sha256(profile.read_bytes()).hexdigest() if profile.is_file() else None
        for signum, handler in previous_signals.items():
            signal.signal(signum, handler)
        result['seconds'] = round(time.monotonic() - start, 3)
        write(receipt, result)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
