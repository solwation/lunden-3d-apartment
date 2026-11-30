from pathlib import Path
import datetime,json,os,signal,time
HERE=Path(__file__).resolve().parent
TRACER=HERE.parent/'strace-package/root/usr/bin/strace'
WSL='/mnt/c/Windows/System32/wsl.exe'
PROCESS_CALLS='clone,clone3,fork,vfork,execve,execveat,exit,exit_group,wait4,waitid,kill,tgkill,tkill,pidfd_send_signal'

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(path,value):
 temporary=path.with_name(path.name+'.tmp')
 temporary.write_text(json.dumps(value,indent=2)+'\n');temporary.replace(path)
def identity(pid):
 folder=Path('/proc')/str(pid);stat=(folder/'stat').read_text();tail=stat[stat.rfind(')')+2:].split()
 return {'pid':pid,'startTicks':tail[19],'state':tail[0],'parentPid':int(tail[1]),'processGroup':int(tail[2]),'sessionId':int(tail[3]),'exe':str((folder/'exe').resolve(strict=True)),'argv':(folder/'cmdline').read_bytes().decode().split('\0')[:-1]}
def verify(config):
 expected=config['target'];actual=identity(expected['pid'])
 for key in ['pid','startTicks','exe','argv']:
  if actual[key]!=expected[key]:raise RuntimeError(f'Exact target identity mismatch: {key}')
 return actual
def raw_poll(process):
 info=os.waitid(os.P_PID,process.pid,os.WEXITED|os.WNOWAIT|os.WNOHANG)
 if info is None:return None
 pid,status=os.waitpid(process.pid,0);process.returncode=os.waitstatus_to_exitcode(status)
 return {'pid':pid,'rawWaitpidStatus':status,'waitidCode':info.si_code,'waitidStatus':info.si_status,'WIFEXITED':os.WIFEXITED(status),'WIFSIGNALED':os.WIFSIGNALED(status),'exitCode':os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,'terminatingSignal':os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,'returncode':process.returncode,'at':utc()}
def wait_for(process,seconds):
 deadline=time.monotonic()+seconds
 while time.monotonic()<deadline:
  result=raw_poll(process)
  if result is not None:return result
  time.sleep(.05)
 return None
def stop_own(process,first_signal):
 # Only a Popen child owned by this observation; never target/group signals.
 result=raw_poll(process)
 if result is not None:return {'alreadyExited':True,'raw':result}
 process.send_signal(first_signal)
 result=wait_for(process,5)
 if result is not None:return {'firstSignal':first_signal,'raw':result}
 process.kill();result=wait_for(process,5)
 return {'firstSignal':first_signal,'forcedOwnedChildKill':True,'raw':result,'stillUnreaped':result is None}
def handlers(path,record):
 cancelled=[]
 def caught(signum,frame):
  cancelled.append(signum)
  # Sender metadata is supplied by the external strace, not Python's handler.
  save(path,{'at':utc(),'ownPid':os.getpid(),'signal':signum,'allSignals':cancelled})
 previous={sig:signal.signal(sig,caught) for sig in [signal.SIGINT,signal.SIGTERM,signal.SIGHUP]}
 return cancelled,previous
def restore(previous):
 for sig,value in previous.items():signal.signal(sig,value)
def export_owned(folder):
 # This run's new output folder only; original raw observations are untouched.
 for path in folder.iterdir():
  if path.is_file():os.chmod(path,0o600);os.chown(path,1000,1000)

def same_live_identity(previous):
 try:current=identity(previous['pid'])
 except (FileNotFoundError,ProcessLookupError):return False
 return current['state']!='Z' and all(current[key]==previous[key] for key in ['pid','startTicks','exe','argv'])
