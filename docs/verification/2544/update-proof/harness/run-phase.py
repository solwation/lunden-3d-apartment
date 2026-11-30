"""One fixed-1200-second updater phase; own resources remain locked if cleanup is uncertain."""
import datetime
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from lifecycle import OWNER, P, lease, load, supervise, write

phase = sys.argv[1]
assert phase in ('baseline', 'candidate', 'offline')
pins = json.loads((P / 'helper-pins.json').read_text())
runner = load('proof_supervisor', pins['runner']['path'], pins['runner']['sha256'])
config = json.loads((P / 'config.json').read_text())
work = Path(config['work'])
receipt = {'phase': phase, 'startedUtc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'completed': False, 'passed': False, 'outerTimeoutSeconds': 1200,
           'outerChildCleanupBudgetSeconds': 21, 'captureCleanupBudgetSeconds': 53, 'wrapperPID': os.getpid(),
           'wrapperStartTicks': Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19]}
output = work / (phase + '-outer.json')
assert not output.exists() and not (work/(phase+'-result.json')).exists(), 'Preserve prior phase evidence; no in-place retry'
write(output, receipt)
start = time.monotonic()
code = 1
cleanup = {'cleanupConfirmed': True}
guard = {}
try:
    with runner.cancellation_signals() as cancelled:
        with lease(P / 'invocation.lock', guard):
            guard['cleanupConfirmed'] = False
            try:
                env = dict(os.environ, LUNDEN_UPDATE_LOG=str(work / (phase + '-console.log')))
                command = ['dotnet', str(P / 'bin/Lunden.Launcher.Tests.dll'), str(P / 'config.json'), phase]
                code = supervise(runner, ['bash', '-c', 'exec "$@" > "$LUNDEN_UPDATE_LOG" 2>&1',
                                         'update-proof', *command], env, 1200, cancelled, cleanup,
                                 lambda: write(output, dict(receipt, cleanup=cleanup, guard=guard)))
            finally:
                # A child may have deliberately retained its display/slot; never infer
                # safe cleanup merely from an exit code or stale owner label.
                capture = work / (phase + '-capture/outcome.json')
                child_safe = phase == 'baseline'
                if capture.is_file():
                    value = json.loads(capture.read_text())
                    child_safe = (value.get('cleanup', {}).get('nativeCleanupConfirmed') is True
                                  and value.get('cleanup', {}).get('displayReleased') is True
                                  and value.get('slot', {}).get('released') is True)
                # No capture path is also safe if no native slot was ever acquired.
                owned_slots = [str(f.parent) for f in (Path.home()/'.local/state/lunden-editor-slots').glob('slot-*/owner')
                               if f.read_text() == OWNER + '\n']
                guard['cleanupConfirmed'] = cleanup['cleanupConfirmed'] and (child_safe if capture.is_file() else not owned_slots)
                receipt['retainedOwnSlots'] = owned_slots
except subprocess.TimeoutExpired:
    code = 124
    receipt['timedOut'] = True
except runner.RunCancelled:
    code = 130
    receipt['cancelled'] = True
except BaseException as error:
    receipt['error'] = repr(error)
finally:
    # No forced stale-slot cleanup. Neither an unconfirmed child nor another
    # invocation's lock is ever removed here.
    result = work / (phase + '-result.json')
    receipt.update(completed=True, outerExitCode=code, elapsedSeconds=round(time.monotonic()-start, 3),
                   cleanup=cleanup, guard=guard)
    receipt['passed'] = (code == 0 and cleanup['cleanupConfirmed'] and guard.get('released') is True
                         and result.exists() and json.loads(result.read_text()).get('passed') is True)
    write(output, receipt)
print(json.dumps(receipt), flush=True)
raise SystemExit(0 if receipt['passed'] else code or 1)
