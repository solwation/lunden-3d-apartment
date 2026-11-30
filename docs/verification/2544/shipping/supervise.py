"""One Shipping wrapper: 600s progress review, 1200s wall, 30s finite cleanup."""
from pathlib import Path
import datetime,hashlib,json,os,re,signal,subprocess,sys,time
from memory_health import sample as memory_sample, Health
STATE=Path(__file__).resolve().parent

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def write(value):
    temp=STATE/'supervisor-result.tmp';temp.write_text(json.dumps(value,indent=2)+'\n');temp.replace(STATE/'supervisor-result.json')
def identity(pid):
    base=Path('/proc')/str(pid)
    try:stat=base.joinpath('stat').read_text()
    except FileNotFoundError:return None
    fields=stat[stat.rindex(')')+2:].split()
    try:exe=str(base.joinpath('exe').resolve(strict=True))
    except OSError:exe=None
    try:argv=base.joinpath('cmdline').read_bytes().decode().strip('\0').split('\0')
    except FileNotFoundError:argv=None
    return {'pid':pid,'startTicks':fields[19],'state':fields[0],'exe':exe,'argv':argv}
def progress():
    output=Path(json.loads((STATE/'config.json').read_text())['output'])
    log=output/'BuildCookRun.log'
    result={'outputExists':output.exists(),'cookLogBytes':log.stat().st_size if log.exists() else 0}
    if log.exists():
        content=log.read_text(errors='replace')
        result['lastLines']=content.splitlines()[-12:]
        result['actualShaderWorkerCounts']=[int(n) for n in re.findall(r'Using (\d+) local workers for shader compilation',content)]
    return result

def recovery(child):
    try:owned=json.loads((STATE/'owned-run-state.json').read_text())
    except FileNotFoundError:owned=None
    try:pids=Path(f'/proc/{child.pid}/task/{child.pid}/children').read_text().split()
    except FileNotFoundError:pids=[]
    children=[]
    for pid in pids:
        item=identity(int(pid))
        if item is None:continue
        item['exactNativeCommandMatch']=bool(owned and item['argv']==owned['nativeCommand'])
        item['scope']='direct child of our unreaped wrapper; shared services are not signal targets'
        children.append(item)
    previous=r.get('recovery',{}).get('knownOwnedChildren',{})
    for item in children:previous[str(item['pid'])+':'+item['startTicks']]=item
    return {'at':utc(),'wrapper':identity(child.pid),'ownedRun':owned,'directChildrenNow':children,'knownOwnedChildren':previous,'cleanupAuthority':'Only own wrapper signalled here; Root must verify exact identities before any recovery'}
def poll_exit(child):
    status=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    if status is not None:return {'si_pid':status.si_pid,'si_code':status.si_code,'si_status':status.si_status}
    return None

if sys.argv[1:]!=['--execute-after-root-go']:raise SystemExit('Prepared only: Root go required')
if (STATE/'supervisor-result.json').exists():raise SystemExit('Never overwrite a previous attempt')
prepared=json.loads((STATE/'prepared-files.json').read_text())
for path,item in prepared['files'].items():
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=item['sha256']:raise SystemExit('Prepared input drift: '+path)
received=[]
for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,lambda number,frame:received.append(number))
start=time.monotonic();r={'startedUtc':utc(),'command':[sys.executable,str(STATE/'run-shipping.py'),'--execute-after-root-go'],'wallBudgetSeconds':1200,'reassessmentSeconds':600,'cleanupGraceSeconds':30,'killReapPollSeconds':2,'cancelReason':None,'progressAt600':None,'wrapperIdentity':None,'rawWaitid':None,'rawWaitpid':None,'outstandingUnreaped':False,'preparedManifestSha256':hashlib.sha256((STATE/'prepared-files.json').read_bytes()).hexdigest()};write(r)
child=None;error=None;checked600=False;next_health=0
health=Health()
pinned_memory_baseline=None
try:
    if received:raise RuntimeError('Cancelled before wrapper launch')
    with (STATE/'native-console.log').open('xb') as log:
        child=subprocess.Popen(r['command'],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        r['wrapperIdentity']=identity(child.pid);write(r)
        while True:
            r['rawWaitid']=poll_exit(child)
            if r['rawWaitid'] is not None:break
            elapsed=time.monotonic()-start
            if elapsed>=next_health:
                next_health=elapsed+10
                current=memory_sample()
                r['latestResources']=current
                gate_path=STATE/'native-start-gate.json'
                if gate_path.exists():
                    observed_baseline=json.loads(gate_path.read_text())['memoryBaseline']
                    if pinned_memory_baseline is None:pinned_memory_baseline=observed_baseline
                    elif pinned_memory_baseline!=observed_baseline:raise RuntimeError('Pinned prelaunch memory baseline changed')
                elif pinned_memory_baseline is not None:
                    raise RuntimeError('Pinned prelaunch memory gate disappeared')
                observation=health.observe(current,pinned_memory_baseline)
                r['memoryHealth']=observation
                if observation['cancelReason'] and not r['cancelReason']:
                    r['cancelReason']=observation['cancelReason']
                r['recovery']=recovery(child);write(r)
                actual_workers=[]
                for executable in Path('/proc').glob('[0-9]*/exe'):
                    try:
                        if executable.resolve(strict=True).name=='ShaderCompileWorker':
                            actual_workers.append(int(executable.parent.name))
                    except OSError:pass
                r['actualShaderWorkerPIDs']=actual_workers
                if len(actual_workers)>3 and not r['cancelReason']:
                    r['cancelReason']='actual live shader worker processes exceeded reviewed maximum 3'
                own=r['recovery'].get('ownedRun')
                if own and own.get('run'):
                    log=Path(own['run'])/'BuildCookRun.log'
                    if log.exists():
                        counts=[int(n) for n in re.findall(r'Using (\d+) local workers for shader compilation',log.read_text(errors='replace'))]
                        if counts:
                            r['actualShaderWorkerCounts']=counts
                            if max(counts)>3 and not r['cancelReason']:
                                r['cancelReason']='actual shader worker count exceeded reviewed maximum 3'
            if not checked600 and elapsed>=600:
                checked600=True;r['progressAt600']=progress();r['resourcesAt600']=r.get('latestResources')
                # Read-only review at 600 s; no extension, restart or image gate for a Shipping cook.
                write(r)
            if received and not r['cancelReason']:r['cancelReason']='supervisor received signal '+str(received[0])
            if elapsed>=1200 and not r['cancelReason']:r['cancelReason']='declared1200s wall deadline'
            if r['cancelReason']:break
            time.sleep(.5)
except BaseException as failure:
    error=repr(failure);r['supervisorError']=error
finally:
    if child is not None:
        try:
            if r['rawWaitid'] is None:
                r['cancelReason']=r['cancelReason'] or 'supervisor exception cleanup'
                r['recovery']=recovery(child);write(r)
                # Never reap via Popen.poll/send_signal. This unreaped child PID cannot be reused.
                os.kill(child.pid,signal.SIGTERM);r['ownedWrapperTermSentUtc']=utc();write(r)
                until=min(start+1230,time.monotonic()+30);kill_at=until-2;kill_sent=False
                while time.monotonic()<until:
                    r['rawWaitid']=poll_exit(child)
                    if r['rawWaitid'] is not None:break
                    if not kill_sent and time.monotonic()>=kill_at:
                        r['recovery']=recovery(child);write(r)
                        os.kill(child.pid,signal.SIGKILL);kill_sent=True;r['ownedWrapperKillSentUtc']=utc();write(r)
                    time.sleep(.1)
                # No blocking waitid/waitpid, even after SIGKILL or at the hard boundary.
                if r['rawWaitid'] is None:r['rawWaitid']=poll_exit(child)
            if r['rawWaitid'] is not None:
                pid,status=os.waitpid(child.pid,os.WNOHANG)
                if pid:
                    child.returncode=os.waitstatus_to_exitcode(status)
                    r['rawWaitpid']={'pid':pid,'status':status,'exitCode':child.returncode,'exitedNormally':os.WIFEXITED(status),'signal':os.WTERMSIG(status) if os.WIFSIGNALED(status) else None}
            r['outstandingUnreaped']=r['rawWaitpid'] is None
            r['recovery']=recovery(child)
        except BaseException as failure:
            r['cleanupError']=repr(failure);r['outstandingUnreaped']=r['rawWaitpid'] is None
    r.update(finishedUtc=utc(),seconds=time.monotonic()-start,finalProgress=progress(),wrapperGone=child is None or identity(child.pid) is None,receivedSignals=received,cleanupConfirmed=False)
    try:
        outer=json.loads((STATE/'native-outer.json').read_text())
        r['cleanupConfirmed']=bool(not r.get('ownedWrapperKillSentUtc') and not r['outstandingUnreaped'] and r['wrapperGone'] and not outer['cleanupErrors'] and outer['afterGuards'] and outer['displayCleanup'] and all(outer['displayCleanup'].values()))
    except FileNotFoundError:pass
    write(r)
sys.exit(0 if child is not None and child.returncode==0 and not r['cancelReason'] and not r['outstandingUnreaped'] and error is None and r['cleanupConfirmed'] else 1)
