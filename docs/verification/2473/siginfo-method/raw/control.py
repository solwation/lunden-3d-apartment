import ctypes
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
RESULT = BASE / 'control-result.json'
assert not RESULT.exists()
DEADLINE = time.monotonic() + 25
MAGIC = 0x4c554e44454e3331


def ident(pid):
    root = Path('/proc') / str(pid)
    stat = (root / 'stat').read_text()
    return {'pid': pid, 'startTicks': stat[stat.rfind(')') + 2:].split()[19],
            'exe': os.readlink(root / 'exe'),
            'argv': (root / 'cmdline').read_bytes().decode().rstrip('\0').split('\0')}


def events(path):
    raw = path.read_bytes()
    assert len(raw) % 80 == 0
    rows = [struct.unpack('<10q', raw[i:i+80]) for i in range(0, len(raw), 80)]
    assert all(r[0] == MAGIC and r[1] in (1, 2, 3, 4) for r in rows)
    return [dict(zip(('magic', 'type', 'pid', 'childPid', 'signal', 'senderPid',
                      'senderUid', 'siCode', 'rawChildWait', 'monotonicNs'), row)) for row in rows]


def reap(pid):
    while time.monotonic() < DEADLINE:
        status = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        if status is not None:
            actual, raw = os.waitpid(pid, 0)
            assert actual == pid
            return {'waitid': {'si_pid': status.si_pid, 'si_code': status.si_code,
                               'si_status': status.si_status}, 'rawWaitpid': raw,
                    'signedExit': os.waitstatus_to_exitcode(raw)}
        time.sleep(0.01)
    raise TimeoutError('finite control deadline')


start = time.monotonic()
result = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'driver': ident(os.getpid()), 'uid': os.getuid(), 'cases': [], 'signalsSent': [],
          'sourceSha256': hashlib.sha256((BASE / 'watch.c').read_bytes()).hexdigest(),
          'binarySha256': hashlib.sha256((BASE / 'watch').read_bytes()).hexdigest(),
          'passed': False, 'error': None}
libc = ctypes.CDLL(None, use_errno=True)
prior = ctypes.c_int()
assert libc.prctl(37, ctypes.byref(prior), 0, 0, 0) == 0  # own PR_GET_CHILD_SUBREAPER
assert libc.prctl(36, 1, 0, 0, 0) == 0
try:
    for code in (0, 7):
        path = BASE / f'normal-{code}.bin'
        command = [str(BASE / 'watch'), str(path), '--', sys.executable, '-c', f'raise SystemExit({code})']
        child = subprocess.Popen(command)
        wrapper = ident(child.pid)
        wait = reap(child.pid)
        child.returncode = wait['signedExit']
        rows = events(path)
        assert [x['type'] for x in rows] == [1, 2, 4]
        assert wait['rawWaitpid'] == code << 8 and rows[-1]['rawChildWait'] == code << 8
        result['cases'].append({'kind': f'normal{code}', 'wrapper': wrapper, 'events': rows, 'wait': wait})

    path = BASE / 'known-parent-term.bin'
    own_child = BASE / 'short-child.json'
    source = 'import os,time,pathlib,json; time.sleep(0.4); pathlib.Path(' + repr(str(own_child)) + ').write_text(json.dumps({"pid":os.getpid(),"exit":0}))'
    child = subprocess.Popen([str(BASE / 'watch'), str(path), '--', sys.executable, '-c', source])
    wrapper = ident(child.pid)
    while time.monotonic() < DEADLINE:
        if path.exists():
            rows = events(path)
            if len(rows) == 2:
                target = ident(rows[1]['childPid'])
                if target['exe'] == os.readlink('/proc/self/exe'):
                    break
        time.sleep(0.005)
    else:
        raise TimeoutError('child identity not ready')
    assert ident(child.pid)['startTicks'] == wrapper['startTicks']
    result['signalsSent'].append({'sender': result['driver'], 'receiver': wrapper, 'signal': 15})
    os.kill(child.pid, signal.SIGTERM)  # only this exact newly owned wrapper
    wait = reap(child.pid)
    child.returncode = wait['signedExit']
    rows = events(path)
    incoming = [x for x in rows if x['type'] == 3]
    assert len(incoming) == 1
    assert incoming[0]['senderPid'] == os.getpid() and incoming[0]['senderUid'] == os.getuid()
    assert incoming[0]['siCode'] == 0 and incoming[0]['signal'] == 15
    assert incoming[0]['pid'] == child.pid and incoming[0]['rawChildWait'] == -1
    assert wait['rawWaitpid'] == 15 and wait['signedExit'] == -15
    orphan_wait = reap(target['pid'])  # same short child, adopted by this test only
    assert orphan_wait['rawWaitpid'] == 0 and json.loads(own_child.read_text())['pid'] == target['pid']
    result['cases'].append({'kind': 'known-parent-term', 'wrapper': wrapper,
                            'selfFinishingChild': target, 'events': rows,
                            'wait': wait, 'orphanWait': orphan_wait})
    result['passed'] = True
except BaseException as exc:
    result['error'] = repr(exc)
    raise
finally:
    restored = libc.prctl(36, prior.value, 0, 0, 0) == 0
    result.update(seconds=time.monotonic() - start, priorOwnSubreaper=prior.value,
                  ownSubreaperRestored=restored)
    RESULT.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'passed': result['passed'], 'error': result['error'],
                      'seconds': result['seconds'], 'ownSubreaperRestored': restored}))
