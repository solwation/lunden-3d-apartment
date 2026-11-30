"""One own self-signal control; root entry requires Root's separate go."""
from pathlib import Path
import datetime,hashlib,json,os,re,secrets,signal,subprocess,sys,time
HERE=Path(__file__).resolve().parent
OBSERVER=HERE.parent/'instance-observer/observe.py'
EXPECTED='e564fea969af597c9b39e5e2b793360b522f3c8069dbf291180cd093e27c1a53'
TARGET_SHA='97eb0ae83cb3324ecce66c48558d21a7ad670955c5af607ccbfb8af4eb1f3cdf'
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(path,value):
 temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(value,indent=2)+'\n');temp.replace(path)
def identity(pid):
 p=Path('/proc')/str(pid);tail=(p/'stat').read_text().rsplit(')',1)[1].split()
 return {'pid':pid,'startTicks':tail[19],'exe':str((p/'exe').resolve()),'argv':(p/'cmdline').read_bytes().decode().split('\0')[:-1]}
if len(sys.argv)!=3 or sys.argv[1]!='--execute-after-root-go':print('Prepared only: --execute-after-root-go OUTER_START_MONOTONIC required.');raise SystemExit(0)
assert os.getuid()==0 and hashlib.sha256(OBSERVER.read_bytes()).hexdigest()==EXPECTED
assert hashlib.sha256((HERE/'target.py').read_bytes()).hexdigest()==TARGET_SHA
started=float(sys.argv[2]);assert 0<=time.monotonic()-started<15
out=HERE/'run-01';out.mkdir(mode=0o700);trace=out/'trace';trace.mkdir(mode=0o700)
children={};waits={};record={'startedUtc':utc(),'driver':identity(os.getpid()),'outerBudgetStartMonotonic':started,'children':{},'rawWaits':waits,'actions':[],'error':None}
def poll(role):
 if role in waits:return waits[role]
 child=children[role];info=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOWAIT|os.WNOHANG)
 if info is None:return None
 pid,status=os.waitpid(child.pid,0);child.returncode=os.waitstatus_to_exitcode(status)
 waits[role]={'pid':pid,'waitidCode':info.si_code,'waitidStatus':info.si_status,'rawWaitpidStatus':status,'WIFEXITED':os.WIFEXITED(status),'WIFSIGNALED':os.WIFSIGNALED(status),'returncode':child.returncode,'at':utc()};return waits[role]
def wait(role,cutoff):
 while time.monotonic()<started+cutoff:
  if poll(role) is not None:return waits[role]
  time.sleep(.02)
 return None
def spawn(role,args):
 with (out/(role+'.log')).open('wb') as log:children[role]=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT)
 record['children'][role]=identity(children[role].pid);save(out/'partial.json',record)
def stop(role,cutoff):
 if role not in children or poll(role) is not None:return
 for number in (signal.SIGTERM,signal.SIGKILL):
  if time.monotonic()>=started+cutoff:break
  record['actions'].append({'role':role,'pid':children[role].pid,'deliberateCleanupSignal':int(number),'at':utc()})
  children[role].send_signal(number)
  if wait(role,min(cutoff,time.monotonic()-started+1)) is not None:break
 poll(role)
def hard_stop(number,frame):
 record.update(hardTimeout=True,cleanupIncompleteAtHardBound=True);save(out/'hard-timeout.json',record)
 for role,child in children.items():
  if role not in waits:
   try:child.kill();poll(role)
   except (ProcessLookupError,ChildProcessError):pass
 save(out/'hard-timeout.json',record);os._exit(124)
signal.signal(signal.SIGALRM,hard_stop);signal.setitimer(signal.ITIMER_REAL,max(.001,started+60-time.monotonic()))
config=None;instance=None;cleaning=False
def cancelled(number,frame):
 record.setdefault('receivedSignals',[]).append({'signal':number,'at':utc()})
 if not cleaning:raise InterruptedError('Control driver cancelled')
for number in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(number,cancelled)
try:
 spawn('target',['/usr/bin/python3',str(HERE/'target.py'),str(out)])
 while not (out/'target-ready.json').exists() and time.monotonic()<started+5:time.sleep(.02)
 assert (out/'target-ready.json').exists(),'Target not ready'
 target=identity(children['target'].pid);assert json.loads((out/'target-ready.json').read_text())['pid']==target['pid']
 config={'rootGo':True,'instanceName':'lunden-2473-olw-20261130-'+secrets.token_hex(8),'includeWrapperSignals':True,'target':target,'outputDir':str(trace)}
 save(out/'config.json',config);instance=Path('/sys/kernel/tracing/instances')/config['instanceName']
 spawn('observer',['/usr/bin/python3',str(OBSERVER),'observe',str(out/'config.json'),'--execute-after-root-go'])
 while not (trace/'observer-enabled.json').exists() and time.monotonic()<started+10:time.sleep(.02)
 assert (trace/'observer-enabled.json').exists(),'Observer did not enable'
 paths=['tracing_on','tracing_cpumask','set_event_pid','set_event_notrace_pid']
 paths += ['events/signal/'+event+'/'+name for event in ('signal_generate','signal_deliver') for name in ('enable','filter')]
 values={p:(instance/p).read_text() if (instance/p).exists() else None for p in paths}
 record['preSignalInstanceReadback']=values;save(out/'pre-signal-readback.json',record)
 assert all(values[p].strip()=='1' for p in ['tracing_on','events/signal/signal_generate/enable','events/signal/signal_deliver/enable'])
 enabled=json.loads((trace/'observer-enabled.json').read_text());assert enabled['configSha256']==hashlib.sha256((out/'config.json').read_bytes()).hexdigest()
 assert all(enabled['own'][key]==record['children']['observer'][key] for key in ('pid','startTicks','exe','argv'))
 assert identity(target['pid'])==target,'Target identity changed'
 for event,expected in enabled['eventFilters'].items():assert ''.join(values['events/signal/'+event+'/filter'].split())==''.join(expected.split())
 (out/'send-approved').write_text(utc()+'\n');record['releaseUtc']=utc();save(out/'partial.json',record)
 assert wait('target',22) and waits['target']['returncode']==0,'Target did not complete normally'
 wait('observer',25)
except BaseException as error:record['error']=repr(error)
finally:
 cleaning=True
 try:
  stop('target',27)
  if config is not None:
   spawn('finalizer',['/usr/bin/python3',str(OBSERVER),'finalize',str(out/'config.json'),'--execute-after-root-go']);wait('finalizer',45)
 except BaseException as error:record['finalizerError']=repr(error)
 try:
  for role in ('observer','finalizer'):stop(role,52)
  record['instanceAbsent']=instance is None or not instance.exists()
  record['handlerReceipt']=json.loads((out/'handled.json').read_text()) if (out/'handled.json').exists() else None
  text=(trace/'signal-events-observer.trace').read_text() if (trace/'signal-events-observer.trace').exists() else ''
  record['knownSignalEvents']=[line for line in text.splitlines() if 'sig=10 ' in line and ('signal_generate:' in line and re.search(r'\bpid='+str(config['target']['pid'])+r'\b',line) or 'signal_deliver:' in line and re.search(r'-'+str(config['target']['pid'])+r'\s',line))]
  record['methodValidated']=bool(record['handlerReceipt'] and len(record['handlerReceipt'])==1 and record['handlerReceipt'][0]['signal']==int(signal.SIGUSR1) and record['handlerReceipt'][0]['selfPid']==config['target']['pid']) and all(any(event+':' in line for line in record['knownSignalEvents']) for event in ('signal_generate','signal_deliver'))
 except BaseException as error:record['cleanupError']=repr(error)
 record['unreapedChildren']=[role for role in children if role not in waits]
 record['elapsedSeconds']=time.monotonic()-started;record['finishedUtc']=utc();save(out/'driver-result.json',record)
 for path in [*out.rglob('*'),out]:
  if not path.is_symlink():os.chown(path,1000,1000)
 signal.setitimer(signal.ITIMER_REAL,0)
raise SystemExit(0 if record['error'] is None and 'cleanupError' not in record and 'finalizerError' not in record and record.get('methodValidated') and record.get('instanceAbsent') and all(role in waits and waits[role]['returncode']==0 for role in ('target','observer','finalizer')) else 1)
