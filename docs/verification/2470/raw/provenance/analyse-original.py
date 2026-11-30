from pathlib import Path
from PIL import Image
from collections import Counter
import hashlib,json,subprocess,zipfile
root=Path('/home/devcontainers/wt/codex-2470-analysis');out=Path('/home/devcontainers/.local/state/lunden-codex-20261130/2470');src=root/'docs/verification/2470/before/cage-closed.png';raw=src.read_bytes();im=Image.open(src).convert('RGB');w,h=im.size;px=im.load()
rows=[]
for y in range(h):
 r=[px[x,y] for x in range(w)];count=Counter(r);sat=lambda p:max(p)-min(p)
 rows.append({'y':y,'nonBlack':sum(n for p,n in count.items() if p!=(0,0,0)),'distinctRGB':len(count),'meanRGB':[round(sum(p[c]*n for p,n in count.items())/w,4) for c in range(3)],'saturationAbove80':sum(n for p,n in count.items() if sat(p)>80),'greenDominanceAbove80':sum(n for p,n in count.items() if p[1]-max(p[0],p[2])>80),'magentaDominanceAbove80':sum(n for p,n in count.items() if min(p[0],p[2])-p[1]>80),'topColors':[[list(p),n] for p,n in count.most_common(5)]})
black=[r['y'] for r in rows if r['nonBlack']==0];runs=[]
for y in black:
 if runs and y==runs[-1][1]+1:runs[-1][1]=y
 else:runs.append([y,y])
frozen=subprocess.check_output(['git','show','7a137273801528d9d02723733664e174ab62c02a:docs/verification/2470/before/cage-closed.png'],cwd=root)
report={'file':'docs/verification/2470/before/cage-closed.png','sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'size':[w,h],'originalCommit':'7a137273801528d9d02723733664e174ab62c02a','byteIdenticalToOriginalCommit':raw==frozen,'blackRowRunsInclusive':runs,'coordinatePolicy':'Original PNG zero-based coordinates; no crop/resample/mask/retouch applied','rows':rows}
(out/'original-pixel-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
for r in rows:
 if r['y'] in range(22,29) or r['y'] in range(874,889):print(json.dumps(r))
archive=Path('/mnt/d/UnrealDownloads/Linux_Unreal_Engine_5.8.4.zip');extract=out/'engine-source';extract.mkdir(exist_ok=True);manifest=[]
names=['Engine/Source/Runtime/Engine/Private/GameViewportClient.cpp','Engine/Source/Runtime/Engine/Private/UnrealClient.cpp','Engine/Source/Runtime/Engine/Private/Slate/SceneViewport.cpp','Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessUpscale.cpp','Engine/Source/Runtime/Renderer/Private/PostProcess/ScreenPass.cpp','Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessing.cpp','Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp','Engine/Shaders/Private/PostProcessUpscale.usf','Engine/Build/Build.version']
with zipfile.ZipFile(archive) as z:
 for n in names:
  if n not in z.namelist():continue
  b=z.read(n);info=z.getinfo(n);dest=extract/Path(n).name;dest.write_bytes(b);manifest.append({'archiveEntry':n,'entryCRC32':f'{info.CRC:08x}','sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'extractedTo':str(dest)})
(extract/'source-manifest.json').write_text(json.dumps({'archive':str(archive),'entries':manifest},indent=2)+'\n');print('Extracted',len(manifest),'source files')
