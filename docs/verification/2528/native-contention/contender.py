"""One bounded guard probe during an independently required native invocation.

The canonical main is unchanged. Safety traps prevent any PC slot or native
launch even if the first invocation unexpectedly finishes before our probe.
"""
from pathlib import Path
import argparse,datetime,hashlib,importlib.util,json,os,sys
p=argparse.ArgumentParser();p.add_argument('--runner',type=Path,required=True);p.add_argument('--runner-sha',required=True);p.add_argument('--holder-pid',type=int,required=True);p.add_argument('--holder-start',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
assert hashlib.sha256(a.runner.read_bytes()).hexdigest()==a.runner_sha
assert not a.output.exists();a.output.mkdir(parents=True)
record={'startedUtc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'runner':str(a.runner),'runnerSha256':a.runner_sha,'editorSlotAttempted':False,'nativeLaunchAttempted':False,'holderPid':a.holder_pid,'holderStartTicks':a.holder_start,'error':None}
spec=importlib.util.spec_from_file_location('guard_probe_runner',a.runner);r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def holder():
 stat=(Path('/proc')/str(a.holder_pid)/'stat').read_text().rsplit(')',1)[1].split();assert stat[19]==a.holder_start and stat[0]!='Z'
 b=(r.ZEN_GUARD/'owner.json').read_bytes();v=json.loads(b);assert v['wrapperPid']==a.holder_pid and v['wrapperStartTicks']==a.holder_start;return b
before=holder();(a.output/'holder-before.json').write_bytes(before)
def no_slot(*args,**kwargs):
 record['editorSlotAttempted']=True;raise RuntimeError('Safety trap: no PC slot permitted for contender')
def no_native(*args,**kwargs):
 record['nativeLaunchAttempted']=True;raise RuntimeError('Safety trap: no editor permitted for contender')
r.editor_slot=no_slot;r.run_process=no_native
try:
 record['runnerReturncode']=r.main(['--engine-root','/mnt/d/UnrealEngine/5.8.4','--data-dir',str(a.output/'data'),'--owner','olw-win10-codex-20261130 #2528 contender','--timeout','5','python',str(r.ROOT/'tools/unreal-engine/python/smoke_create_asset.py')])
 result_files=list((a.output/'data/runs').glob('*/result.json'));assert len(result_files)==1;result=json.loads(result_files[0].read_text());record['result']=result
 record['holderMarkerUnchanged']=holder()==before
 record['passed']=record['runnerReturncode']==1 and not record['editorSlotAttempted'] and not record['nativeLaunchAttempted'] and not result['zenGuard']['acquired'] and not result['passed'] and 'guard is occupied' in result['error'] and record['holderMarkerUnchanged'] and not Path(result['log']).exists()
except BaseException as error:record['error']=repr(error);record['passed']=False
record['finishedUtc']=datetime.datetime.now(datetime.timezone.utc).isoformat();(a.output/'contender-result.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2));raise SystemExit(0 if record['passed'] else 1)
