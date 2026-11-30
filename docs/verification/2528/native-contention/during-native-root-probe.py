"""One Root-owned canonical contention probe; both launch traps must stay unused."""
from pathlib import Path
import datetime,hashlib,json,os,signal,subprocess,sys,time
P=Path(__file__).resolve().parent
SOURCE=Path('/home/devcontainers/wt/codex-2478-attempt2-linux')
STATE=P.parent/'2478/attempt-2'
OUT=P/'contention-one'
RECEIPT=P/'actual-contention.json'
assert not OUT.exists() and not RECEIPT.exists()
assert hashlib.sha256((P/'contender.py').read_bytes()).hexdigest()=='b05e84c8cff76867b8367470d8e0796cbba5d114128d035b58969975dc95d62e'
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def identity(pid,ticks):
 p=Path('/proc')/str(pid);stat=(p/'stat').read_text().rsplit(')',1)[1].split();assert stat[19]==ticks and stat[0]!='Z'
 return {'pid':pid,'startTicks':stat[19],'exe':str((p/'exe').resolve(strict=True)),'argv':(p/'cmdline').read_bytes().decode().split('\0')[:-1]}
def snapshot():
 values={name:identity(pid,ticks) for name,pid,ticks in [('wrapper',2024898,'1905835'),('editor',2026047,'1906265'),('zen',2046730,'1912531')]}
 native=json.loads((STATE/'owned-run-state.json').read_text())
 assert values['editor']['argv']==native['nativeCommand']
 zen=values['zen'];assert zen['exe']==str(Path.home()/'.config/Epic/UnrealEngine/Common/Zen/Install/zenserver')
 assert all(a in list(zip(zen['argv'],zen['argv'][1:])) for a in [('--port','8558'),('--data-dir','/mnt/d/LundenLinux/release-2527-20261130/Zen'),('--owner-pid','2026047')])
 values['guardMarker']=(Path('/tmp/lunden-unreal-zen-8558.lock')/'owner.json').read_text()
 marker=json.loads(values['guardMarker']);assert marker['wrapperPid']==2024898 and marker['wrapperStartTicks']=='1905835'
 values['slotOwner']=Path('/home/devcontainers/.local/state/lunden-editor-slots/slot-1/owner').read_text();assert values['slotOwner'].strip()==marker['owner']
 return values
record={'startedUtc':utc(),'completed':False,'passed':False,'before':snapshot(),'rawWait':None,'actions':[]}
RECEIPT.write_text(json.dumps(record,indent=2)+'\n')
runner=SOURCE/'tools/unreal-engine/run-linux.py';sha=hashlib.sha256(runner.read_bytes()).hexdigest()
command=['/usr/bin/python3',str(P/'contender.py'),'--runner',str(runner),'--runner-sha',sha,'--holder-pid','2024898','--holder-start','1905835','--output',str(OUT)]
record['command']=command;record['runnerSHA256']=sha
started=time.monotonic()
with (P/'actual-contention-console.log').open('xb') as log:
 child=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
 record['contenderPid']=child.pid
 while True:
  status=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOWAIT|os.WNOHANG)
  if status is not None:
   pid,raw=os.waitpid(child.pid,os.WNOHANG);assert pid==child.pid;child.returncode=os.waitstatus_to_exitcode(raw)
   record['rawWait']={'pid':pid,'siCode':status.si_code,'siStatus':status.si_status,'rawWaitpidStatus':raw,'returncode':child.returncode};break
  if time.monotonic()-started>15:
   child.kill();record['actions'].append('Only own unreaped contender killed at15s');break
  time.sleep(.02)
record['after']=snapshot();record['holderEditorServiceAndMarkerUnchanged']=record['before']==record['after']
probe=json.loads((OUT/'contender-result.json').read_text());record['contenderReportedPassed']=probe['passed']
record['completed']=record['rawWait'] is not None;record['passed']=record['completed'] and record['rawWait']['returncode']==0 and probe['passed'] and record['holderEditorServiceAndMarkerUnchanged'] and not record['actions']
record['elapsedSeconds']=time.monotonic()-started;record['finishedUtc']=utc();RECEIPT.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({key:record[key] for key in ('passed','completed','rawWait','elapsedSeconds','holderEditorServiceAndMarkerUnchanged','actions')},indent=2));sys.exit(0 if record['passed'] else 1)
