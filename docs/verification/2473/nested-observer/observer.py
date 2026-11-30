from pathlib import Path
import argparse,json,os,signal,subprocess,time
from common import *
parser=argparse.ArgumentParser();parser.add_argument('config');parser.add_argument('--execute-after-root-go',action='store_true');args=parser.parse_args()
config=json.loads(Path(args.config).read_text());folder=Path(config['outputDir'])
command=[str(TRACER),'-ttt','-e','trace=kill,tgkill,tkill,pidfd_send_signal','-e','signal=all','-o',str(folder/'target-signals.strace'),'-p',str(config['target']['pid'])]
if not args.execute_after_root_go:print(json.dumps(command));raise SystemExit(0)
assert os.getuid()==0 and config['rootGo'] is True
record={'startedUtc':utc(),'own':identity(os.getpid()),'target':verify(config),'command':command,'targetSignalsSent':0,'followsChildren':False,'attached':False,'innerRawWait':None,'error':None}
save(folder/'observer-start.json',record)
cancelled,previous=handlers(folder/'observer-cancellation.json',record);process=None
try:
 if cancelled:raise RuntimeError('Cancelled before attach')
 verify(config)
 with (folder/'inner-stderr.log').open('wb') as stream:
  process=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
  record['innerTracer']=identity(process.pid);save(folder/'inner-launch.json',record['innerTracer'])
  deadline=time.monotonic()+820
  while record['innerRawWait'] is None:
   record['innerRawWait']=raw_poll(process)
   if record['innerRawWait'] is not None:break
   try:
    status=(Path('/proc')/str(config['target']['pid'])/'status').read_text()
    record['attached']=record['attached'] or any(line==f'TracerPid:\t{process.pid}' for line in status.splitlines())
   except FileNotFoundError:pass
   if cancelled or time.monotonic()>=deadline:
    record['stopReason']='observer-cancelled' if cancelled else '820-second-observation-limit';break
   time.sleep(.1)
except BaseException as error:
 record['error']=repr(error)
finally:
 if process is not None and record['innerRawWait'] is None:
  record['innerCleanup']=stop_own(process,signal.SIGINT)
  record['innerRawWait']=record['innerCleanup']['raw']
 record['cancelSignals']=cancelled;record['finishedUtc']=utc()
 save(folder/'observer-result.json',record);restore(previous)
raise SystemExit(0 if record['error'] is None and record['attached'] else 1)
