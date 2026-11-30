from pathlib import Path
import shutil,json,hashlib,subprocess
s=Path('/home/devcontainers/.local/state/lunden-codex-20261130/2491');old=s.parent/'2470/followup-v3';repo=Path('/home/devcontainers/wt/codex-2491-linux')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['private-run-linux.py','private-display.py']:
 shutil.copyfile(old/name,s/name)
for name in ['fixture-authored-before.json','cache-complete-inventory.json']:
 shutil.copyfile(s.parent/'2470'/name,s/name)
shutil.copyfile(repo/'tools/unreal-engine/linux-low.ini',s/'linux-low.ini')
shutil.copyfile(repo/'tools/unreal-engine/tests/test_lighting.py',s/'test_lighting-candidate.py')
(s/'candidate.diff').write_text(subprocess.check_output(['git','diff','--','tools/unreal-engine/tests/test_lighting.py'],cwd=repo,text=True))
text=(old/'run-cage-probe-v3.py').read_text().replace("STATE=Path('/home/devcontainers/.local/state/lunden-codex-20261130/2470/followup-v3')","STATE=Path('/home/devcontainers/.local/state/lunden-codex-20261130/2491')").replace('EVIDENCE=STATE.parent','EVIDENCE=STATE').replace('codex-2470-frozen','codex-2491-frozen')
a=text.index("        if digest(EVIDENCE/'first-attempt-manifest.json')");b=text.index('        before_count=guard()',a)
text=text[:a]+'''        for name,info in provenance['frozenSourceFiles'].items():
            if digest(ROOT/name)!=info:raise RuntimeError('Frozen relevant source drift: '+name)
'''+text[b:]
text=text.replace("if (STATE/'probe-images').exists():raise RuntimeError('Single-shot output directory already exists')", "if (STATE/'native-outer.json').exists():raise RuntimeError('Single-shot result already exists')\n        for name in ('lighting-result.json','lighting-clock-observation.json'):\n            if (PROJECT/'Saved'/name).exists():raise RuntimeError('Unexpected stale output: '+name)")
text=text.replace('private_runner_2470','private_runner_2491').replace('private_display_2470_v3','private_display_2491')
text=text.replace("        before_count=guard();before_authored_ok=True","        for path,expected in provenance['externalFiles'].items():\n            if digest(Path(path))!=expected:raise RuntimeError('Checker dependency drift: '+path)\n        if str((ROOT/'node_modules').resolve())!=provenance['nodeModulesTarget']:raise RuntimeError('Checker dependency symlink changed')\n        before_count=guard();before_authored_ok=True")
text=text.replace("['node',str(ROOT/'tools/unreal-engine/check-sun.mjs')","[provenance['nodeExecutable'],str(ROOT/'tools/unreal-engine/check-sun.mjs')")
text=text.replace("        for path,expected in provenance['externalFiles'].items():","        if digest(STATE/'materialization.json')!=provenance['materializationSHA256']:raise RuntimeError('Materialization receipt changed')\n        if digest(STATE/'node-dependency-preflight.json')!=provenance['dependencyPreflightSHA256']:raise RuntimeError('Dependency receipt changed')\n        for path,expected in provenance['externalFiles'].items():")
text=text.replace('#2470 frozen cage v3 AA diagnostic','#2491 rendered canonical lighting clock').replace("staged=PROJECT/'Content/Python/test_cage_edge_probe_v3.py'","staged=PROJECT/'Content/Python/test_lighting.py'")
text=text.replace("STATE/'test_cage_edge_probe_v3.py'","STATE/'test_lighting-candidate.py'").replace("                os.environ['LUNDEN_2470_V3_STATE']=str(STATE)\n",'')
text=text.replace("'--render-size','1526x910'","'--render-size','640x360'").replace("'--timeout','600','--screenshot-dir',str(STATE/'probe-images'),","'--timeout','600',").replace('Editor.Python.Lunden.test_cage_edge_probe_v3','Editor.Python.Lunden.test_lighting')
anchor='''            finally:
                try:
                    if owned and staged.is_file():'''
addition='''                # Preserve outputs even on honest native/Automation failure. No retry.
                for name in ('lighting-result.json','lighting-clock-observation.json'):
                    source=PROJECT/'Saved'/name
                    if source.is_file():shutil.copyfile(source,STATE/name)
                runs=list((Path(DATA)/'runs').glob('*-'+str(os.getpid())))
                if len(runs)!=1:raise RuntimeError('Cannot bind this one native invocation')
                run=runs[0]
                (STATE/'native-run-binding.json').write_text(json.dumps({'run':str(run),'wrapperPID':os.getpid()},indent=2)+'\\n')
                shutil.copyfile(run/'result.json',STATE/'native-result.json')
                if code==0:
                    payload=json.loads((STATE/'lighting-result.json').read_text())
                    observations=payload['clockObservation']
                    if [o['phase'] for o in observations]!=['before-2s','after-2s']:raise RuntimeError('Missing actual clock observations')
                    for row in observations:
                        for key in ('worldTimeSeconds','worldUnpausedTimeSeconds','worldRealTimeSeconds','worldDeltaSeconds','gamePaused','globalTimeDilation','actorTimeDilation','actorTickEnabled','actorTickInterval','timeScale','hour','slateAllowThrottling'):
                            if isinstance(row[key],dict):raise RuntimeError('Critical clock getter unavailable: '+key)
                        if row['gamePaused'] or not row['actorTickEnabled'] or row['timeScale']!=600 or row['slateAllowThrottling']!=0:raise RuntimeError('Unexpected observed clock state')
                    if observations[1]['worldTimeSeconds']<=observations[0]['worldTimeSeconds']:raise RuntimeError('No actual world time advance')
                    log=(run/'editor.log').read_text(errors='replace')
                    if 'LUNDEN_LIGHTING_TEST_OK' not in log or 'clock throttle restore previous=' not in log:raise RuntimeError('Missing functional completion/restore readback')
                    checker=subprocess.run(['node',str(ROOT/'tools/unreal-engine/check-sun.mjs'),str(STATE/'lighting-result.json')],cwd=ROOT,capture_output=True,text=True,timeout=30)
                    (STATE/'check-sun.stdout.txt').write_text(checker.stdout);(STATE/'check-sun.stderr.txt').write_text(checker.stderr)
                    (STATE/'check-sun-result.json').write_text(json.dumps({'exitCode':checker.returncode},indent=2)+'\\n')
                    if checker.returncode:raise RuntimeError('Source sun checker failed')
            finally:
                try:
                    if owned and staged.is_file():'''
assert text.count(anchor)==1;text=text.replace(anchor,addition)
text=text.replace("subprocess.run(['node',str(ROOT/'tools/unreal-engine/check-sun.mjs')","subprocess.run([provenance['nodeExecutable'],str(ROOT/'tools/unreal-engine/check-sun.mjs')")
(s/'run-clock-probe.py').write_text(text)
source=json.loads((s/'relevant-source-equality.json').read_text())['files'];frozen={n:v['sha256'] for n,v in source.items() if not v['lfsPointer']}
for n in ['tools/unreal-engine/check-sun.mjs','src/daycycle.js','src/moon.js','src/config.js','src/cloudshadow.js','tools/unreal-engine/coordinates.mjs']:
 a=subprocess.check_output(['git','show','a04d9cdefd9ca370f8314a712ffed885f82189c4:'+n],cwd=repo);assert a==(repo/n).read_bytes(),n
 frozen[n]=hashlib.sha256(a).hexdigest()
candidate={'issue':2491,'candidateBase':'4a5d05b6c5c2b748a683483812b063397b29c300','frozenSource':'a04d9cdefd9ca370f8314a712ffed885f82189c4','privateFiles':{n:sha(s/n) for n in ['run-clock-probe.py','test_lighting-candidate.py','private-run-linux.py','private-display.py','linux-low.ini','fixture-authored-before.json','cache-complete-inventory.json']},'frozenSourceFiles':frozen,'saveIsolationSHA256':sha(repo/'tools/unreal-engine/tests/save_isolation.py'),'nativeTimeoutSeconds':600,'originalWaitSeconds':2.0,'originalMinimumGameMinutes':5,'nativeInvocations':1,'scope':'Test harness Slate protection + additive real clock observation; no product/assets/geometry/material changes','currentMainFullWorldFreshnessClaim':False,'materializedNativeFixtureYet':True,'materializationSHA256':sha(s/'materialization.json'),'dependencyPreflightSHA256':sha(s/'node-dependency-preflight.json'),'nodeExecutable':next(p for p in json.loads((s/'node-dependency-preflight.json').read_text())['actualExternalFiles'] if p.endswith('/bin/node')),'nodeModulesTarget':json.loads((s/'node-dependency-preflight.json').read_text())['preservedDependencySource'],'externalFiles':json.loads((s/'node-dependency-preflight.json').read_text())['actualExternalFiles']}
(s/'native-candidate.json').write_text(json.dumps(candidate,indent=2)+'\\n'.replace('\\n','\n'))
print('candidate',sha(s/'native-candidate.json'));print('wrapper',sha(s/'run-clock-probe.py'));print('test',sha(s/'test_lighting-candidate.py'))
