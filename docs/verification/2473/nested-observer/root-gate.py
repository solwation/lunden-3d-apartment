from pathlib import Path
import argparse,json,os,signal,subprocess,time
from common import *
parser=argparse.ArgumentParser();parser.add_argument('config');parser.add_argument('--execute-after-root-go',action='store_true');args=parser.parse_args()
config=json.loads(Path(args.config).read_text());folder=Path(config['outputDir'])
command=[str(TRACER),'-ttt','-ff','-I','2','-e',f'trace={PROCESS_CALLS}','-e','signal=all','-o',str(folder/'observer-chain.strace'),'/usr/bin/python3',str(HERE/'observer.py'),str(Path(args.config).resolve()),'--execute-after-root-go']
if not args.execute_after_root_go:print(json.dumps(command));raise SystemExit(0)
assert os.getuid()==0 and config['rootGo'] is True
assert folder.is_dir() and not any(folder.iterdir())
record={'startedUtc':utc(),'own':identity(os.getpid()),'target':verify(config),'command':command,'outerTracerRawWait':None,'error':None,'targetSignalsSent':0}
save(folder/'root-gate-start.json',record)
cancelled,previous=handlers(folder/'root-gate-cancellation.json',record);process=None
owned={}
inner_command=[str(TRACER),'-ttt','-e','trace=kill,tgkill,tkill,pidfd_send_signal','-e','signal=all','-o',str(folder/'target-signals.strace'),'-p',str(config['target']['pid'])]
def collect_owned():
 # PID files belong only to descendants followed by this newly launched outer tracer.
 for path in folder.glob('observer-chain.strace.*'):
  suffix=path.name.rsplit('.',1)[1]
  if not suffix.isdigit():continue
  pid=int(suffix)
  if pid==config['target']['pid']:
   record['scopeViolation']='Outer tracer unexpectedly followed target';continue
  try:item=identity(pid)
  except (FileNotFoundError,ProcessLookupError):continue
  if item['argv'] in [command[-4:],inner_command]:
   if pid not in owned or any(owned[pid][key]!=item[key] for key in ['pid','startTicks','exe','argv']):
    owned[pid]=item;save(folder/'owned-identities.json',list(owned.values()))
try:
 if cancelled:raise RuntimeError('Cancelled before own outer tracer launch')
 verify(config)
 with (folder/'outer-stderr.log').open('wb') as stream:
  process=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
  record['outerTracer']=identity(process.pid);save(folder/'outer-launch.json',record['outerTracer'])
  deadline=time.monotonic()+840
  while record['outerTracerRawWait'] is None:
   collect_owned()
   record['outerTracerRawWait']=raw_poll(process)
   if record['outerTracerRawWait'] is not None:break
   if cancelled or record.get('scopeViolation') or time.monotonic()>=deadline:
    record['stopReason']='gate-cancelled' if cancelled else '840-second-own-outer-tracer-limit';break
   time.sleep(.1)
except BaseException as error:
 record['error']=repr(error)
finally:
 if process is not None and record['outerTracerRawWait'] is None:
  record['outerCleanup']=stop_own(process,signal.SIGINT)
  record['outerTracerRawWait']=record['outerCleanup']['raw']
 # A dead observer may leave its own inner tracer alive; bind cleanup to its exact identity.
 collect_owned()
 launch=folder/'inner-launch.json'
 if launch.exists():
  item=json.loads(launch.read_text());owned[item['pid']]=item
 for previous_identity in list(owned.values()):
  if previous_identity['argv']!=inner_command:continue
  try:current=identity(previous_identity['pid'])
  except (FileNotFoundError,ProcessLookupError):continue
  if any(current[key]!=previous_identity[key] for key in ['pid','startTicks','exe','argv']):
   record['innerCleanupIdentityMismatch']=True;continue
  os.kill(current['pid'],signal.SIGINT) # Owned inner tracer only; never target/group.
  record['orphanInnerDetachPid']=current['pid']
  until=time.monotonic()+5
  while time.monotonic()<until and same_live_identity(current):time.sleep(.05)
  if same_live_identity(current):
   os.kill(current['pid'],signal.SIGKILL);record['orphanInnerForcedStop']=True
   until=time.monotonic()+5
   while time.monotonic()<until and same_live_identity(current):time.sleep(.05)
  record['orphanInnerStillAlive']=same_live_identity(current)
 record['cancelSignals']=cancelled;record['finishedUtc']=utc()
 # -ff filenames enumerate actual followed PIDs; compare to exact own identities.
 known=[]
 for name in ['observer-start.json','inner-launch.json']:
  item=folder/name
  if item.exists():
   entry=json.loads(item.read_text());known.append(entry['own']['pid'] if 'own' in entry else entry['pid'])
 followed=sorted(int(f.name.rsplit('.',1)[1]) for f in folder.glob('observer-chain.strace.*') if f.name.rsplit('.',1)[1].isdigit())
 record['knownExpectedFollowedPids']=sorted(known);record['actualFollowedPids']=followed
 record['unexpectedFollowedPids']=sorted(set(followed)-set(known))
 record['targetFollowedByOuter']=config['target']['pid'] in followed
 save(folder/'root-gate-result.json',record);export_owned(folder);restore(previous)
status=record['outerTracerRawWait']
code=status['returncode'] if status is not None else 1
if record['error'] or record['unexpectedFollowedPids'] or record['targetFollowedByOuter']:code=1
raise SystemExit(code if code>=0 else 128-code)
