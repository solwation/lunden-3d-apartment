"""Three focused CPU contracts; never imports or starts Unreal/X11/the updater."""
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
from lifecycle import P, lease, load, stop_own, supervise
import os

start = time.monotonic()
rows = []
with tempfile.TemporaryDirectory(prefix='lunden-2544-lifecycle-') as directory:
    root = Path(directory)
    state = {}
    cleanup = {}
    with lease(root/'clean', state):
        state['cleanupConfirmed'] = False
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True)
        stop_own(child, cleanup, grace=.2)
        assert cleanup['cleanupConfirmed'] and child.returncode is not None
        state['cleanupConfirmed'] = cleanup['cleanupConfirmed']
    assert state['released'] and not (root/'clean').exists()
    rows.append({'case':'own-child-finite-stop-and-release', 'passed':True, 'cleanup':cleanup, 'lease':state})

    state = {}
    cleanup = {}
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True)
    actual_wait = child.wait
    try:
        with lease(root/'uncertain', state):
            state['cleanupConfirmed'] = False
            # Fault injection models a kernel/Popen reap result that remains
            # unavailable. An actual own child is still independently reaped below.
            with patch.object(child, 'poll', return_value=None), patch.object(child, 'wait', side_effect=subprocess.TimeoutExpired(child.args,.2)):
                try:
                    stop_own(child, cleanup, grace=.2)
                except RuntimeError:
                    pass
                else:
                    raise AssertionError('Uncertain cleanup was accepted')
            assert cleanup['cleanupConfirmed'] is False
        assert not state['released'] and (root/'uncertain/owner').is_file()
        rows.append({'case':'own-child-uncertain-reap-retains-lease', 'passed':True, 'cleanup':cleanup, 'lease':state,
                     'faultInjection':'poll/wait unavailable, not an actual unkillable child'})
    finally:
        if child.poll() is None:
            child.kill()
        actual_wait(timeout=2)
    # This is our isolated temporary fixture, after independently confirmed reap.
    (root/'uncertain/owner').unlink()
    (root/'uncertain').rmdir()
# Regression for the real post-Popen identity-read gap: the child remains owned
# even when /proc cannot supply its identity. Cleanup must still run.
pins = json.loads((P/'helper-pins.json').read_text())
runner = load('lunden_fixture_runner', pins['runner']['path'], pins['runner']['sha256'])
cleanup = {'cleanupConfirmed':True}
original_read = Path.read_text

def missing_child_stat(path, *args, **kwargs):
    if str(path).startswith('/proc/') and str(path).endswith('/stat') and str(path) != '/proc/self/stat':
        raise FileNotFoundError('Injected post-Popen identity loss')
    return original_read(path, *args, **kwargs)

with patch.object(Path, 'read_text', missing_child_stat):
    try:
        supervise(runner, [sys.executable,'-c','import time; time.sleep(30)'], os.environ.copy(),
                  2, [], cleanup, lambda: None)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError('Identity loss must remain a failed proof')
assert cleanup['cleanupConfirmed'] is True
rows.append({'case':'post-Popen-identity-failure-still-reaps-own-child', 'passed':True, 'cleanup':cleanup})
receipt = {'passed':True, 'tests':rows, 'seconds':time.monotonic()-start,
           'limits':'Only private ownership/finite cleanup contracts. No launcher protocol, native, X11 or HTTP executed.'}
print(json.dumps(receipt,indent=2))
