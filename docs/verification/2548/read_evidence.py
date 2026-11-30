"""Read preserved inputs/metadata only. No CLI checker, tests or editor invoked."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path('/home/devcontainers/wt/codex-2544-linux')
STATE = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2544')
OUT = STATE / 'lighting-read-review'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
files = ['tools/unreal-engine/python/'+x+'.py' for x in ('build_lighting','build_materials','neutral_tonemap','patio_glass_material','collection_ids','build_window_light')]
files += ['tools/unreal-engine/check-lighting.py','.github/workflows/unreal-export.yml']
source = '8e5e1bf0c870c92863d266215754706b8481c5c9'
source_rows = []
for rel in files:
    data = subprocess.check_output(['git','show',source+':'+rel],cwd=ROOT)
    source_rows.append({'path':rel,'sha256':sha(ROOT/rel),'matchesPinnedGitBlob':data==(ROOT/rel).read_bytes()})
baseline = json.loads((STATE/'canonical-3/authored-before.json').read_text())
authored = {rel:sha(ROOT/rel) for rel in baseline}
seed = json.loads((STATE/'canonical-3/before-generated-manifest.json').read_text())['files']
# Reuse only the existing read-only package/spec parsers as artifact analysis.
spec = importlib.util.spec_from_file_location('lighting_package_read_review',ROOT/'tools/unreal-engine/check-lighting.py')
reader = importlib.util.module_from_spec(spec); spec.loader.exec_module(reader)
measurements=ROOT/'unreal/Lunden/Import/measurements.json'
sky=ROOT/'unreal/Lunden/Content/Lunden/Lighting/BP_LundenSky.uasset'
actual=reader.blueprint_signature(sky.read_bytes())
expected=reader.lighting_signature(measurements)
# The name table identifies serialized package references, not resolved native objects.
tone=ROOT/'unreal/Lunden/Content/Lunden/Lighting/M_LundenNeutralTonemap.uasset'
r=reader.PackageReader(tone.read_bytes());r.seek(48);versions=r.count();r.seek(20*versions,1);package=r.string();flags=r.integer()
count,offset=r.count(),r.integer();r.seek(offset);names=[]
for _ in range(count):names.append(r.string());r.seek(4,1)
refs=[n for n in names if n.startswith('/Game/Lunden/Generated/PatioGlass/')]
log=STATE/'canonical-3/native-console.log';lines=log.read_text(errors='replace').splitlines()
markers=[{'line':i,'text':s}for i,s in enumerate(lines,1) if ('LUNDEN_2544_SYNC_START build_lighting' in s or 'LUNDEN_LIGHTING clouds:' in s or 'LogFileHelpers: Saving Package: /Game/Lunden/Generated/PatioGlass/' in s or "MPC_LundenWeather.uasset' as it is read only" in s)]
archive='/mnt/d/UnrealDownloads/Linux_Unreal_Engine_5.8.4.zip';member='Engine/Source/Runtime/Engine/Public/Materials/MaterialParameterCollection.h'
with zipfile.ZipFile(archive) as z:data=z.read(member)
report={'source':source,'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'sourceRows':source_rows,
 'authoredManifest':{'path':str(STATE/'canonical-3/authored-before.json'),'sha256':sha(STATE/'canonical-3/authored-before.json'),'count':len(baseline),'allBytesStillExact':authored==baseline},
 'skySpecHash':{'actualSerialized':actual,'expectedFromPinnedSourceAndActualImport':expected,'equal':actual==expected,'limitation':'Artifact metadata/spec computation, not native ASSETS metadata getter or graph predicate readback'},
 'measurementsSha256':sha(measurements),'tonePackage':package,'toneSha256':sha(tone),'toneSerializedNameTableReferences':refs,
 'missingFromBeforeGeneratedManifest':[p for p in refs if p.removeprefix('/Game/Lunden/Generated/')+'.uasset' not in seed],
 'createdPatioFilesNow':[{'path':str(p.relative_to(ROOT)),'sha256':sha(p)}for p in sorted((ROOT/'unreal/Lunden/Content/Lunden/Generated/PatioGlass').glob('*.uasset'))],
 'rawInputs':[{'path':str(p),'sha256':sha(p)}for p in (log,STATE/'canonical-3/canonical-sync-result.json',STATE/'canonical-3/before-generated-manifest.json',STATE/'canonical-3/prepared-files.json')],
 'markers':markers,'engineGuidSource':{'archive':archive,'member':member,'sha256':hashlib.sha256(data).hexdigest(),'constructor':'FCollectionParameterBase calls FPlatformMisc::CreateGuid(Id), lines27-30','fullArchiveRehash':False},
 'limits':['No native graph/predicate values observed','No checker CLI/test/rerun or native invoked','No asset, source or mode changed']}
(OUT/'evidence.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in ('authoredManifest','skySpecHash','toneSerializedNameTableReferences','missingFromBeforeGeneratedManifest','markers')},indent=2))
