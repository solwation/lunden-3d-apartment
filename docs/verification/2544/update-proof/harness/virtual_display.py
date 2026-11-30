"""Private virtual X server: never connects a game to the user's WSLg desktop."""
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import subprocess
import time
import tempfile
from lifecycle import stop_own

ROOT = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2527/xvfb/root')

@contextmanager
def private_display(output, cleanup):
    output = Path(output)
    auth_base = ROOT.parent / 'auth'
    auth_base.mkdir(mode=0o700, exist_ok=True)
    auth_dir = Path(tempfile.mkdtemp(prefix='display-', dir=auth_base))
    auth = auth_dir / 'private-x.auth'
    auth.touch(mode=0o600, exist_ok=False)
    assert auth_dir.stat().st_mode & 0o777 == 0o700
    assert auth.stat().st_mode & 0o777 == 0o600
    process = None
    previous = {key: os.environ.get(key) for key in ('DISPLAY', 'XAUTHORITY', 'WAYLAND_DISPLAY')}
    try:
        number = next(n for n in range(1700, 1900)
                      if not Path(f'/tmp/.X{n}-lock').exists()
                      and not Path(f'/tmp/.X11-unix/X{n}').exists())
        display = f':{number}'
        subprocess.run(['xauth', '-f', str(auth), 'add', display, '.', secrets.token_hex(16)],
                       check=True, capture_output=True, timeout=10)
        command = [str(ROOT / 'usr/bin/Xvfb'), display, '-screen', '0', '640x360x24',
                   '-nolisten', 'tcp', '-noreset', '-auth', str(auth)]
        environment = dict(os.environ, LD_LIBRARY_PATH=str(ROOT / 'usr/lib/x86_64-linux-gnu'))
        with (output / 'private-x.log').open('wb') as log:
            process = subprocess.Popen(command, env=environment, stdout=log,
                                       stderr=subprocess.STDOUT, start_new_session=True)
        os.environ.update(DISPLAY=display, XAUTHORITY=str(auth))
        os.environ.pop('WAYLAND_DISPLAY', None)
        time.sleep(1)
        if process.poll() is not None:
            raise RuntimeError(f'Private Xvfb startup exited {process.returncode}')
        # Probe in a bounded separate child: XOpenDisplay can otherwise retry a dead socket.
        probe = "import ctypes as c,ctypes.util; x=c.CDLL(ctypes.util.find_library('X11')); x.XOpenDisplay.argtypes=[c.c_char_p]; x.XOpenDisplay.restype=c.c_void_p; x.XCloseDisplay.argtypes=[c.c_void_p]; d=x.XOpenDisplay(None); assert d; x.XCloseDisplay(d)"
        subprocess.run(['python3', '-c', probe], env=os.environ.copy(), check=True,
                       capture_output=True, timeout=5)
        yield {'display': display, 'serverPID': process.pid, 'serverCommand': command,
               'privateVirtualDisplay': True, 'visibleUserDesktop': False,
               'tcpListening': False, 'waylandInherited': False}
    finally:
        cleanup['displayReleased'] = False
        if cleanup.get('nativeCleanupConfirmed', False):
            if process is not None:
                stop_own(process, cleanup.setdefault('displayCleanup', {}), grace=5)
            auth.unlink(missing_ok=True)
            auth_dir.rmdir()
            cleanup['displayReleased'] = True
        else:
            cleanup['retainedAuth'] = str(auth)
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
