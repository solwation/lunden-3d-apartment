"""One reviewed tracefs instance; defaults to plan only. No ptrace or native launch."""
from pathlib import Path
import argparse,datetime,hashlib,json,os,re,signal,subprocess,time
HERE=Path(__file__).resolve().parent
PREFIX='lunden-2473-olw-20261130-'
BASE=Path('/sys/kernel/tracing/instances')
WSL='/mnt/c/Windows/System32/wsl.exe'

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(path,data):
 tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(path)
def identity(pid):
 p=Path('/proc')/str(pid);s=(p/'stat').read_text();t=s[s.rfind(')')+2:].split()
 return {'pid':pid,'startTicks':t[19],'state':t[0],'exe':str((p/'exe').resolve(strict=True)),'argv':(p/'cmdline').read_bytes().decode().split('\0')[:-1]}
def same(expected):
 try:
  stat=(Path('/proc')/str(expected['pid'])/'stat').read_text();tail=stat[stat.rfind(')')+2:].split()
  if tail[19]!=expected['startTicks']:return False
  actual=identity(expected['pid'])
 except (FileNotFoundError,ProcessLookupError):return False
 return actual['state']!='Z' and all(actual[k]==expected[k] for k in ['pid','startTicks','exe','argv'])
def verify_target(config):
 assert same(config['target']),'Exact native wrapper identity no longer matches'
def raw_poll(child):
 info=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOWAIT|os.WNOHANG)
 if info is None:return None
 pid,status=os.waitpid(child.pid,0);child.returncode=os.waitstatus_to_exitcode(status)
 return {'pid':pid,'rawWaitpidStatus':status,'waitidCode':info.si_code,'waitidStatus':info.si_status,'WIFEXITED':os.WIFEXITED(status),'WIFSIGNALED':os.WIFSIGNALED(status),'exitCode':os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,'signal':os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,'returncode':child.returncode,'at':utc()}
def wait(child,seconds):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  value=raw_poll(child)
  if value is not None:return value
  time.sleep(.05)
 return None
def stop_bridge(child,actions):
 status=raw_poll(child)
 if status is not None:return status
 actions.append({'at':utc(),'kind':'deliberate-observation-bridge-TERM','pid':child.pid});child.send_signal(signal.SIGTERM)
 status=wait(child,5)
 if status is None:
  actions.append({'at':utc(),'kind':'deliberate-observation-bridge-KILL','pid':child.pid});child.kill();status=wait(child,5)
 return status
def catches(path):
 values=[]
 def caught(number,frame):values.append(number);save(path,{'at':utc(),'pid':os.getpid(),'signals':values})
 old={s:signal.signal(s,caught) for s in [signal.SIGTERM,signal.SIGINT,signal.SIGHUP]}
 return values,old
def restore(old):
 for sig,handler in old.items():signal.signal(sig,handler)
def location(config):
 name=config['instanceName'];assert re.fullmatch(re.escape(PREFIX)+r'[0-9a-f]{16}',name)
 return BASE/name

def cleanup(config,folder,role,record):
 """Only the fresh unique instance bound by our prior ownership intent."""
 instance=location(config);owner_file=folder/'instance-owner.json'
 if not owner_file.exists():record['cleanup']='No ownership intent exists; no tracefs write';return
 owner=json.loads(owner_file.read_text())
 assert owner['instanceName']==config['instanceName'] and owner['configSha256']==CONFIG_SHA
 assert owner['instanceAbsentBeforeCreation'] is True
 if role=='finalizer' and same(owner['identity']):
  # Own root observer only, with exact PID/startTicks/exe/argv; never wrapper/group.
  assert owner['identity']['pid']!=config['target']['pid']
  record['deliberateObserverStop']={'at':utc(),'signal':15,'identity':owner['identity']}
  save(folder/'finalizer-actions.json',record['deliberateObserverStop'])
  os.kill(owner['identity']['pid'],signal.SIGTERM)
  end=time.monotonic()+5
  while time.monotonic()<end and same(owner['identity']):time.sleep(.05)
  if same(owner['identity']):
   record['deliberateObserverKill']={'at':utc(),'signal':9,'identity':owner['identity']}
   save(folder/'finalizer-kill.json',record['deliberateObserverKill']);os.kill(owner['identity']['pid'],signal.SIGKILL)
   end=time.monotonic()+5
   while time.monotonic()<end and same(owner['identity']):time.sleep(.05)
   record['ownerStillAliveAfterOwnCleanup']=same(owner['identity'])
 if not instance.exists():record['cleanup']='Own instance already absent';return
 if 'instanceInode' in owner:assert instance.stat().st_ino==owner['instanceInode'],'Instance identity changed'
 # Every control write below is under this unique new instance. Never BASE/global.
 errors=[];record['cleanupActions']=[]
 for relative in ['tracing_on','events/signal/signal_generate/enable','events/signal/signal_deliver/enable']:
  path=instance/relative
  try:
   if path.exists():path.write_text('0');record['cleanupActions'].append({'at':utc(),'path':relative,'value':'0'})
  except OSError as error:errors.append(f'{relative}: {error!r}')
 trace=folder/f'signal-events-{role}.trace'
 try:
  with trace.open('xb') as stream:stream.write((instance/'trace').read_bytes())
  record['traceArtifact']=trace.name;record['traceBytes']=trace.stat().st_size
  record['traceSha256']=hashlib.sha256(trace.read_bytes()).hexdigest()
  record['perCpuStats']={str(f.relative_to(instance)):f.read_text() for f in instance.glob('per_cpu/cpu*/stats')}
 except OSError as error:errors.append(f'Own buffer snapshot: {error!r}')
 try:instance.rmdir()
 except OSError as error:errors.append(f'Own instance removal: {error!r}')
 record['instanceRemoved']=not instance.exists()
 if errors:record['cleanupError']=errors

parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['plan','launch','observe','finalize']);parser.add_argument('config');parser.add_argument('--execute-after-root-go',action='store_true');args=parser.parse_args()
CONFIG_PATH=Path(args.config).resolve();CONFIG_SHA=hashlib.sha256(CONFIG_PATH.read_bytes()).hexdigest();config=json.loads(CONFIG_PATH.read_text());instance=location(config);folder=Path(config['outputDir'])
command=[WSL,'-u','root','--','/usr/bin/python3',str(Path(__file__).resolve()),'observe',str(CONFIG_PATH),'--execute-after-root-go']
if args.mode=='plan' or not args.execute_after_root_go:
 print(json.dumps({'instance':str(instance),'command':command,'includeWrapperSignals':config['includeWrapperSignals'],'ptrace':False,'maximumSeconds':600},indent=2));raise SystemExit(0)
assert config['rootGo'] is True
record={'startedUtc':utc(),'mode':args.mode,'own':identity(os.getpid()),'configSha256':CONFIG_SHA,'instanceName':config['instanceName'],'targetSignalsSent':0,'groupSignalsSent':0,'actions':[],'error':None}
if args.mode=='launch':
 assert not folder.exists();folder.mkdir(mode=0o700);verify_target(config)
 cancelled,old=catches(folder/'user-cancellation.json');bridge=None
 save(folder/'user-start.json',record)
 try:
  if cancelled:raise RuntimeError('Cancelled before observation launch')
  with (folder/'bridge-output.log').open('wb') as output:
   bridge=subprocess.Popen(command,stdout=output,stderr=subprocess.STDOUT);record['bridgeIdentity']=identity(bridge.pid);save(folder/'bridge-launch.json',record['bridgeIdentity'])
   end=time.monotonic()+540;record['bridgeRawWait']=None
   while record['bridgeRawWait'] is None:
    record['bridgeRawWait']=raw_poll(bridge)
    if record['bridgeRawWait'] is not None or cancelled or time.monotonic()>=end:break
    time.sleep(.1)
 except BaseException as error:record['error']=repr(error)
 finally:
  if bridge is not None and record.get('bridgeRawWait') is None:record['bridgeRawWait']=stop_bridge(bridge,record['actions'])
  try:
   final_command=command.copy();final_command[final_command.index('observe')]='finalize'
   with (folder/'finalizer-output.log').open('wb') as output:
    finalizer=subprocess.Popen(final_command,stdout=output,stderr=subprocess.STDOUT);record['finalizerIdentity']=identity(finalizer.pid)
    record['finalizerRawWait']=wait(finalizer,25)
    if record['finalizerRawWait'] is None:record['finalizerRawWait']=stop_bridge(finalizer,record['actions'])
  except BaseException as error:record['finalizerError']=repr(error)
  finally:
   record['finishedUtc']=utc();record['cancelSignals']=cancelled;save(folder/'user-result.json',record);restore(old)
 raise SystemExit(0 if record['error'] is None and record.get('bridgeRawWait',{}).get('returncode')==0 and record.get('finalizerRawWait') and record['finalizerRawWait']['returncode']==0 else 1)

assert os.getuid()==0
cancelled,old=catches(folder/f'{args.mode}-cancellation.json')
try:
 if args.mode=='observe':
  verify_target(config);assert not instance.exists(),'Refuse an existing instance';assert not (folder/'instance-owner.json').exists()
  owner={'instanceName':config['instanceName'],'identity':record['own'],'configSha256':CONFIG_SHA,'instanceAbsentBeforeCreation':True,'intentUtc':utc()}
  save(folder/'instance-owner.json',owner);instance.mkdir();owner['instanceInode']=instance.stat().st_ino;save(folder/'instance-owner.json',owner)
  def write(relative,value):
   path=instance/relative;before=path.read_text() if relative!='trace' else 'Own buffer cleared without reading';path.write_text(value);record['actions'].append({'at':utc(),'path':relative,'before':before,'value':value})
  write('tracing_on','0');write('events/enable','0');write('buffer_size_kb','64')
  # Kernel docs warn that trace_options may be shared. Never write options/current_tracer.
  record['traceOptionsReadOnly']=(instance/'trace_options').read_text()
  enabled_options=set(record['traceOptionsReadOnly'].split())
  assert not enabled_options.intersection({'stacktrace','userstacktrace','trace_printk_dest','copy_trace_marker'}),'Existing trace options would broaden this capture'
  assert 'context-info' in enabled_options,'Sender PID/comm context unavailable without option changes'
  tracer=instance/'current_tracer'
  record['currentTracerReadOnly']=tracer.read_text() if tracer.exists() else 'Absent: event-only instance'
  assert not tracer.exists() or record['currentTracerReadOnly'].strip()=='nop','Refuse a non-nop instance without changing options'
  pids=[os.getpid()]
  if config['includeWrapperSignals']:pids.append(config['target']['pid'])
  filters={'signal_generate':' || '.join(f'pid == {pid}' for pid in pids),'signal_deliver':' || '.join(f'common_pid == {pid}' for pid in pids)}
  record['filteredPids']=pids;record['eventFilters']=filters
  record['formats']={event:(instance/'events/signal'/event/'format').read_text() for event in filters}
  for event,value in filters.items():
   assert ('field:pid_t pid;' in record['formats'][event]) if event=='signal_generate' else ('field:int common_pid;' in record['formats'][event])
   write(f'events/signal/{event}/filter',value)
   readback=(instance/'events/signal'/event/'filter').read_text();assert ''.join(readback.split())==''.join(value.split()),'Filter readback differs; refuse enable'
   record.setdefault('filterReadbacks',{})[event]=readback
  write('trace','');save(folder/'observer-configured.json',record)
  verify_target(config)
  if cancelled:raise RuntimeError('Cancelled before event enable')
  for event in filters:write(f'events/signal/{event}/enable','1')
  write('tracing_on','1');record['enabledUtc']=utc();save(folder/'observer-enabled.json',record)
  end=time.monotonic()+500
  while not cancelled and time.monotonic()<end and same(config['target']):time.sleep(.2)
  record['endReason']='cancelled' if cancelled else 'target-ended-or-500-second-bound'
except BaseException as error:record['error']=repr(error)
finally:
 try:cleanup(config,folder,'observer' if args.mode=='observe' else 'finalizer',record)
 except BaseException as error:record['cleanupError']=repr(error)
 record['cancelSignals']=cancelled;record['finishedUtc']=utc();save(folder/f'{args.mode}-result.json',record);restore(old)
 # Export only this newly created observation's own artifacts, no original receipts.
 for path in folder.iterdir():
  if path.is_file():os.chmod(path,0o600);os.chown(path,1000,1000)
raise SystemExit(128+cancelled[0] if cancelled else (0 if record['error'] is None and 'cleanupError' not in record else 1))
