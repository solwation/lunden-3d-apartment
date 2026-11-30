"""Supervise one isolated real updater/Shipping proof, including detached descendants."""
import datetime,importlib.util,json,os,subprocess,sys,time
from pathlib import Path
P=Path(__file__).parent
phase=sys.argv[1]
assert phase in ('baseline','candidate','offline')
s=importlib.util.spec_from_file_location('proof_supervisor','/home/devcontainers/wt/codex-orchestra-20261130/tools/unreal-engine/run-linux.py');runner=importlib.util.module_from_spec(s);sys.modules[s.name]=runner;s.loader.exec_module(runner)
config=json.loads((P/'config.json').read_text());work=Path(config['work']);owner='olw-win10-codex-20261130 #2534 installed-proof\n';slots=Path.home()/'.local/state/lunden-editor-slots'
assert not any(f.read_text()==owner for f in slots.glob('slot-*/owner'))
receipt={'phase':phase,'startedUtc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'completed':False,'passed':False}
output=work/(phase+'-outer.json');output.write_text(json.dumps(receipt,indent=2)+'\n');start=time.monotonic();code=1
try:
 with runner.cancellation_signals() as cancelled:
  env=dict(os.environ,LUNDEN_UPDATE_LOG=str(work/(phase+'-console.log')))
  command=['dotnet',str(P/'bin/Lunden.Launcher.Tests.dll'),str(P/'config.json'),phase]
  code=runner.run_process(['bash','-c','exec "$@" > "$LUNDEN_UPDATE_LOG" 2>&1','update-proof',*command],env,1200,cancelled)
except subprocess.TimeoutExpired:
 code=124;receipt['timedOut']=True
except runner.RunCancelled:
 code=130;receipt['cancelled']=True
except Exception as error:
 receipt['error']=repr(error)
finally:
 # run_process has reaped this invocation's descendants; release only its exact stale lock if hard cleanup was needed.
 for f in slots.glob('slot-*/owner'):
  if f.read_text()==owner:
   f.unlink();f.parent.rmdir();receipt['forcedSlotCleanup']=True;code=code or 1
 result=work/(phase+'-result.json')
 receipt.update(completed=True,outerExitCode=code,elapsedSeconds=round(time.monotonic()-start,3))
 receipt['passed']=code==0 and result.exists() and json.loads(result.read_text()).get('passed') is True
 output.write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
raise SystemExit(0 if receipt['passed'] else code or 1)
