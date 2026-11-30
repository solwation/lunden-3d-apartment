"""Bounded signal observation of one Root-identified #2470 wrapper; no children."""
from pathlib import Path
import argparse
import datetime
import json
import os
import signal
import subprocess
import time

STATE = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2473')
TARGET = 3957620
START = '1195358'
TRACER = STATE/'strace-package/root/usr/bin/strace'
LOG = STATE/'owned-wrapper-signals.strace'
STDERR = STATE/'owned-wrapper-tracer.stderr'
RECEIPT = STATE/'owned-wrapper-trace.json'
COMMAND = [str(TRACER), '-ttt', '-e', 'trace=kill,tgkill,tkill,pidfd_send_signal',
           '-e', 'signal=SIGTERM,SIGINT,SIGHUP,SIGUSR1', '-o', str(LOG), '-p', str(TARGET)]

def identity():
    root = Path('/proc')/str(TARGET)
    stat = (root/'stat').read_text()
    tail = stat[stat.rfind(')')+2:].split()
    return {'pid':TARGET,'startTicks':tail[19],'state':tail[0],
            'exe':str((root/'exe').resolve(strict=True)),
            'argv':(root/'cmdline').read_bytes().decode().split('\0')[:-1]}

def verify_target():
    item = identity()
    assert item['startTicks'] == START and item['exe'] == '/usr/bin/python3.12', item
    assert item['argv'] == ['python3','/home/devcontainers/.local/state/lunden-codex-20261130/2470/run-cage-probe.py','--execute-after-root-go'], item
    return item

def publish(path):
    if path.is_file():
        os.chmod(path,0o600)
        os.chown(path,1000,1000)

parser = argparse.ArgumentParser()
parser.add_argument('--execute-after-root-go',action='store_true')
args = parser.parse_args()
if not args.execute_after_root_go:
    print(json.dumps({'dryRun':True,'command':COMMAND,'maximumSeconds':900,'target':verify_target()},indent=2))
    raise SystemExit(0)

assert os.getuid() == 0
assert not any(path.exists() for path in (LOG,STDERR,RECEIPT))
record = {'command':COMMAND,'target':verify_target(),'maximumSeconds':900,
          'startedUtc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'activeObservationSeconds':890,'detachGraceSeconds':5,'forcedTracerWaitSeconds':5,
          'followsChildren':False,'recordsIO':False,'recordsEnvironment':False,
          'targetSignalsSent':0,'attached':False,'tracerExitCode':None,'error':None}
cancelled=[]
previous={sig:signal.signal(sig,lambda signum,frame:cancelled.append(signum)) for sig in (signal.SIGTERM,signal.SIGINT)}
process=None
reason='target-or-tracer-exit'
try:
    if cancelled:
        raise RuntimeError('Cancelled before attach')
    # Recheck PID/start time immediately before the only attach operation.
    verify_target()
    with STDERR.open('wb') as output:
        process=subprocess.Popen(COMMAND,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
        record['tracerPid']=process.pid
        deadline=time.monotonic()+890
        while process.poll() is None:
            if not record['attached']:
                try:
                    status=(Path('/proc')/str(TARGET)/'status').read_text()
                    tracer=int(next(line.split()[1] for line in status.splitlines() if line.startswith('TracerPid:')))
                    record['attached']=tracer==process.pid
                except (FileNotFoundError,StopIteration):
                    pass
            if cancelled or time.monotonic()>=deadline:
                reason='observer-cancelled' if cancelled else 'observer-890-second-limit-before-detach-and-forced-wait'
                break
            try:
                process.wait(timeout=.25)
            except subprocess.TimeoutExpired:
                pass
except BaseException as failure:
    record['error']=repr(failure)
    raise
finally:
    if process is not None:
        if process.poll() is None:
            # SIGINT is addressed ONLY to our tracer, whose -p cleanup detaches.
            # Never signal a target, target group, editor or unrelated process.
            process.send_signal(signal.SIGINT)
            record['tracerDetachSignal']='SIGINT to owned tracer PID only'
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()  # Owned tracer only; no --kill-on-exit was enabled.
                process.wait(timeout=5)
                record['tracerForcedStop']=True
        record['tracerExitCode']=process.returncode
        if process.returncode and record['error'] is None:
            record['error']=f'Tracer exited {process.returncode}; inspect its own stderr'
        if not record['attached'] and record['error'] is None:
            record['error']='No confirmed attach observed'
    record['stopReason']=reason
    record['cancelSignal']=cancelled[0] if cancelled else None
    record['finishedUtc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        final=identity()
        record['sameTargetStillPresent']=final['startTicks']==START
        record['targetFinalState']=final['state']
    except (FileNotFoundError,ProcessLookupError):
        record['sameTargetStillPresent']=False
    RECEIPT.write_text(json.dumps(record,indent=2)+'\n')
    for path in (LOG,STDERR,RECEIPT):
        publish(path)
    for sig,handler in previous.items():
        signal.signal(sig,handler)
