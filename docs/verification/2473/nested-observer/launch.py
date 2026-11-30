from pathlib import Path
import argparse,json,os,signal,subprocess,time
from common import *
parser=argparse.ArgumentParser();parser.add_argument('config');parser.add_argument('--execute-after-root-go',action='store_true');args=parser.parse_args()
config_path=Path(args.config).resolve();config=json.loads(config_path.read_text());folder=Path(config['outputDir'])
command=[WSL,'-u','root','--','/usr/bin/python3',str(HERE/'root-gate.py'),str(config_path),'--execute-after-root-go']
if not args.execute_after_root_go:print(json.dumps(command));raise SystemExit(0)
assert config['rootGo'] is True
assert not folder.exists()
folder.mkdir(mode=0o700)
record={'startedUtc':utc(),'own':identity(os.getpid()),'target':verify(config),'command':command,'bridgeRawWait':None,'error':None,'hardBudgetSeconds':900,'bridgeActiveLimitSeconds':880,'targetSignalsSent':0}
save(HERE/'user-launch.json',record)
cancelled,previous=handlers(HERE/'user-cancellation.json',record);bridge=None
try:
 if cancelled:raise RuntimeError('Cancelled before WSL launch')
 verify(config)
 with (HERE/'bridge-output.log').open('wb') as stream:
  bridge=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT)
  record['bridge']=identity(bridge.pid);save(HERE/'bridge-launch.json',record['bridge'])
  deadline=time.monotonic()+880
  while record['bridgeRawWait'] is None:
   record['bridgeRawWait']=raw_poll(bridge)
   if record['bridgeRawWait'] is not None:break
   if cancelled or time.monotonic()>=deadline:
    record['stopReason']='user-observer-cancelled' if cancelled else '880-second-bridge-limit';break
   time.sleep(.1)
except BaseException as error:
 record['error']=repr(error)
finally:
 if bridge is not None and record['bridgeRawWait'] is None:
  record['bridgeCleanup']=stop_own(bridge,signal.SIGTERM)
  record['bridgeRawWait']=record['bridgeCleanup']['raw']
 record['finishedUtc']=utc();record['cancelSignals']=cancelled
 save(HERE/'user-result.json',record);restore(previous)
status=record['bridgeRawWait'];code=status['returncode'] if status is not None else 1
if record['error']:code=1
raise SystemExit(code if code>=0 else 128-code)
