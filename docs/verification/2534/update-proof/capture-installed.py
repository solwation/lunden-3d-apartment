"""Capture only the exact installed Shipping child's X11 drawable; never the desktop."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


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
    allowed = Path('/mnt/d/LundenLinux/release-2534-20261130/update-proof').resolve()
    if not out.is_relative_to(allowed) or out.name not in ('candidate-capture', 'offline-capture'):
        raise RuntimeError('Unexpected private proof output')
    command = spec['command']
    binary = Path(command[0]).resolve(strict=True)
    if not binary.is_relative_to(Path(spec['installRoot']).resolve() / 'versions'):
        raise RuntimeError('Game must come from the verified private installation')
    if binary.name != 'UnrealGame-Linux-Shipping':
        raise RuntimeError('Unexpected installed entry point')
    helpers = module('lunden_prior_own_window_capture',
        '/home/devcontainers/.local/state/lunden-codex-20261127/2422/packaged-smoke/smoke-windowed-v3.py')
    runner = module('lunden_release_slot',
        '/home/devcontainers/wt/codex-orchestra-20261130/tools/unreal-engine/run-linux.py')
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
    x = None
    display = None
    display_entered = False
    start = time.monotonic()
    slot = runner.editor_slot('olw-win10-codex-20261130 #2534 installed-proof')
    slot_entered = False
    previous_signals = {}
    def cancelled(signum, frame):
        result['signal'] = signum
        raise RuntimeError(f'Installed capture cancelled by signal {signum}')
    try:
        for signum in (signal.SIGTERM, signal.SIGINT):
            previous_signals[signum] = signal.signal(signum, cancelled)
        slot.__enter__()
        slot_entered = True
        virtual = module('lunden_private_display', str(Path(__file__).with_name('virtual_display.py')))
        display = virtual.private_display(out)
        result['virtualDisplay'] = display.__enter__()
        display_entered = True
        env.update(DISPLAY=os.environ['DISPLAY'], XAUTHORITY=os.environ['XAUTHORITY'])
        env.pop('WAYLAND_DISPLAY', None)
        x = helpers.X11()
        with (out / 'console.log').open('wb') as log:
            process = subprocess.Popen(command, cwd=spec['cwd'], env=env,
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            result['pid'] = process.pid
            write(receipt, result)
            deadline = time.monotonic() + 600
            owned = []
            while time.monotonic() < deadline and process.poll() is None:
                owned = x.owned(process.pid)
                if owned:
                    break
                time.sleep(.5)
            if not owned:
                raise RuntimeError('No exact-child mapped Shipping window')
            alive = time.monotonic()
            while time.monotonic() - alive < 30:
                if process.poll() is not None:
                    raise RuntimeError('Installed Shipping exited before liveness observation')
                time.sleep(.5)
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
            if process is not None and process.poll() is None:
                result['forcedCleanup'] = True
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=10)
                except ProcessLookupError:
                    process.wait()
            if process is not None:
                result['gameExitCode'] = process.returncode
            if x is not None:
                result['x11Errors'] = x.errors
                x.close()
        finally:
            try:
                if display_entered:
                    display.__exit__(None, None, None)
            finally:
                if slot_entered:
                    slot.__exit__(None, None, None)
        result['profileSHA256After'] = hashlib.sha256(profile.read_bytes()).hexdigest() if profile.is_file() else None
        for signum, handler in previous_signals.items():
            signal.signal(signum, handler)
        result['seconds'] = round(time.monotonic() - start, 3)
        write(receipt, result)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
