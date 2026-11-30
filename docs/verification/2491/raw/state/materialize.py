from pathlib import Path
import subprocess,json,os,hashlib,shutil,datetime,time
s=Path('/home/devcontainers/.local/state/lunden-codex-20261130/2491');src=Path('/home/devcontainers/wt/codex-2470-frozen');dst=Path('/home/devcontainers/wt/codex-2491-frozen');source='a04d9cdefd9ca370f8314a712ffed885f82189c4';start=time.monotonic()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not dst.exists()
subprocess.run(['git','worktree','add','--detach','--no-checkout',str(dst),source],cwd=src,check=True)
gitdir=Path(subprocess.check_output(['git','rev-parse','--absolute-git-dir'],cwd=dst,text=True).strip());(gitdir/'orchestra-claim.json').write_text(json.dumps({'session':'olw-win10-codex-20261130','issue':2491,'worker':'windows_acceptance','integrationOwner':'Root','scope':'isolated frozen a04 rendered lighting test fixture; no native before Root go','createdAt':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
patterns=subprocess.check_output(['git','sparse-checkout','list'],cwd=src,text=True)
env=dict(os.environ,GIT_LFS_SKIP_SMUDGE='1');subprocess.run(['git','sparse-checkout','set','--no-cone','--stdin'],cwd=dst,env=env,input=patterns,text=True,check=True,capture_output=True)
subprocess.run(['git','checkout','--force','HEAD'],cwd=dst,env=env,check=True,capture_output=True)
authored=json.loads((s/'fixture-authored-before.json').read_text());authored_bytes=0
for name,expected in authored.items():
 a=src/name;b=dst/name;assert sha(a)==expected
 # The identical frozen Git LFS pointer must itself identify these actual bytes.
 pointer=subprocess.check_output(['git','show',source+':'+name],cwd=dst,text=True);assert 'oid sha256:'+expected in pointer
 b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(a,b);assert sha(b)==expected;authored_bytes+=b.stat().st_size
cache=json.loads((s/'cache-complete-inventory.json').read_text())['files'];cache_bytes=0
for name,row in cache.items():
 relative='unreal/Lunden/'+('Content/Lunden/'+name if name.startswith('Generated/') else name)
 a=src/relative;b=dst/relative;assert sha(a)==row['sha256'];b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(a,b);assert sha(b)==row['sha256'];cache_bytes+=b.stat().st_size
# Exactly this cache set, no Saved/Intermediate carry-over or private test fixture.
actual={prefix+'/'+str(p.relative_to(base)) for prefix,base in [('Generated',dst/'unreal/Lunden/Content/Lunden/Generated'),('Import',dst/'unreal/Lunden/Import')] for p in base.rglob('*') if p.is_file()};assert actual==set(cache)
assert not (dst/'unreal/Lunden/Saved').exists()
modules=Path('/home/devcontainers/kvarteret-lunden/node_modules');assert modules.is_dir();(dst/'node_modules').symlink_to(modules,target_is_directory=True)
result={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'frozenSource':source,'root':str(dst),'copiedFrom':str(src),'authoredFiles':len(authored),'authoredBytes':authored_bytes,'actualAuthoredHashAndLFSPointerOIDMatch':True,'cacheFiles':len(cache),'cacheBytes':cache_bytes,'exactCacheFileSetAndHashesMatch':True,'savedDataCopied':False,'networkFetch':False,'importCookEngineRun':False,'currentMainFullWorldFreshnessClaim':False,'seconds':round(time.monotonic()-start,2),'nodeModulesSymlinkTarget':str(modules),'trackedGitStatus':subprocess.check_output(['git','status','--short','--untracked-files=no'],cwd=dst,text=True)}
assert not result['trackedGitStatus']
(s/'materialization.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
