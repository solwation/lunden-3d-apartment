from pathlib import Path
import argparse,datetime,hashlib,json,os,signal,subprocess,time
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WSL='/mnt/c/Windows/System32/wsl.exe'
TRACER=ROOT/'strace-package/root/usr/bin/strace'

def save(path,value):path.write_text(json.dumps(value,indent=2)+'\n')
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def raw_wait(process,deadline):
 while time.monotonic()<deadline:
  info=os.waitid(os.P_PID,process.pid,os.WEXITED|os.WNOWAIT|os.WNOHANG)
  if info:
   pid,status=os.waitpid(process.pid,0)
   process.returncode=os.waitstatus_to_exitcode(status)
   return {'pid':pid,'rawWaitpidStatus':status,'waitidCode':info.si_code,'waitidStatus':info.si_status,'WIFEXITED':os.WIFEXITED(status),'WIFSIGNALED':os.WIFSIGNALED(status),'exitCode':os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,'terminatingSignal':os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,'popenReturncode':process.returncode,'observedUtc':utc()}
  time.sleep(.05)
 raise TimeoutError(f'Owned child {process.pid} exceeded deadline; no target signal sent')

parser=argparse.ArgumentParser();parser.add_argument('--execute-after-root-go',action='store_true');args=parser.parse_args()
plan={'cases':[{'name':'normal-0','targetExitCode':0},{'name':'child-error-7','targetExitCode':7}],'targetSleepSeconds':8,'rootObservationSeconds':10,'rootDetachGraceSeconds':5,'rootForcedTracerWaitSeconds':5,'caseOuterBudgetSeconds':35,'commonHardBudgetSeconds':90,'newNativeJobs':0,'targetSignalsInjected':0,'thirdCase':'Deferred unless these two demonstrate a specific WSL-bridge failure.','targetArgv':['/usr/bin/python3',str(HERE/'target.py'),'<new-case-dir>','<0-or-7>'],'observerArgv':[WSL,'-u','root','--','/usr/bin/python3',str(HERE/'observe.py'),'<new-case-config.json>','--execute-after-root-go'],'driverArgv':['/usr/bin/python3',str(HERE/'run.py'),'--execute-after-root-go'],'rawWait':'waitid WEXITED|WNOWAIT followed by waitpid, retaining unnormalized Linux child status for target and wsl.exe bridge. This cannot itself reveal the raw status of Python inside Windows wsl.exe.'}
if not args.execute_after_root_go:print(json.dumps(plan,indent=2));raise SystemExit(0)
assert not (HERE/'control-result.json').exists()
started=time.monotonic();result={'plan':plan,'startedUtc':utc(),'driverPid':os.getpid(),'cases':[],'error':None}
def alarm(signum,frame):raise TimeoutError('Common 90-second hard budget reached; no target signals sent')
old=signal.signal(signal.SIGALRM,alarm);signal.alarm(90)
try:
 for case in plan['cases']:
  folder=HERE/case['name'];folder.mkdir()
  item={'name':case['name'],'startedUtc':utc()};result['cases'].append(item)
  with (folder/'target-stdout.log').open('wb') as stream:
   target=subprocess.Popen(['/usr/bin/python3',str(HERE/'target.py'),str(folder),str(case['targetExitCode'])],stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
   deadline=min(started+90,time.monotonic()+35)
   while not (folder/'target-start.json').exists():
    if time.monotonic()>deadline:raise TimeoutError('Own target identity not ready')
    time.sleep(.02)
   identity=json.loads((folder/'target-start.json').read_text())
   config={'caseDir':str(folder),'tracer':str(TRACER),'target':identity}
   save(folder/'config.json',config)
   command=[WSL,'-u','root','--','/usr/bin/python3',str(HERE/'observe.py'),str(folder/'config.json'),'--execute-after-root-go']
   item['observerArgv']=command
   with (folder/'bridge-stdout.log').open('wb') as output:
    bridge=subprocess.Popen(command,stdout=output,stderr=subprocess.STDOUT)
    item['bridgePid']=bridge.pid;save(folder/'launch.json',item)
    try:item['bridgeRawWait']=raw_wait(bridge,deadline)
    finally:save(folder/'partial-result.json',item)
   item['targetRawWait']=raw_wait(target,deadline)
   item['targetExitIntentExists']=(folder/'target-exit-intent.json').exists()
   item['observerFinalReceiptExists']=(folder/'owned-wrapper-trace.json').exists()
   if item['observerFinalReceiptExists']:item['observerFinalReceipt']=json.loads((folder/'owned-wrapper-trace.json').read_text())
   item['finishedUtc']=utc();save(folder/'result.json',item)
except BaseException as error:
 result['error']=repr(error)
 raise
finally:
 signal.alarm(0);signal.signal(signal.SIGALRM,old)
 result['finishedUtc']=utc();result['elapsedSeconds']=time.monotonic()-started
 save(HERE/'control-result.json',result)
