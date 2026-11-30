"""Private #2478 matched commandlet comparison. No saves or product changes."""
from pathlib import Path
import argparse,contextlib,datetime,hashlib,importlib.util,json,os,struct,sys,time
import unreal as u

parser=argparse.ArgumentParser();parser.add_argument('contract');parser.add_argument('output');args=parser.parse_args()
CONTRACT_PATH=Path(args.contract).resolve();C=json.loads(CONTRACT_PATH.read_text());OUT=Path(args.output).resolve()
assert not OUT.exists(),'Never overwrite a previous attempt'
OUT.mkdir();SOURCE=Path(C['sourceRoot']);PROJECT=Path(C['projectRoot'])
actual_project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert actual_project==PROJECT,(actual_project,PROJECT)
assert u.SystemLibrary.get_engine_version().startswith('5.8.4-')
sys.path[:0]=[str(SOURCE/'tools/unreal-engine/python'),str(SOURCE/'tools/unreal-engine/tests')]
import screenshot_level
import capture_light
import prepare_nanite_materials
hook_spec=importlib.util.spec_from_file_location("guard_acceptance_2542",OUT.parent/"guard_acceptance.py")
hook_module=importlib.util.module_from_spec(hook_spec);hook_spec.loader.exec_module(hook_module)
acceptance=hook_module.GuardAcceptance(SOURCE,OUT,C)
ORIGIN=float(os.environ['LUNDEN_2478_RUN_START_MONOTONIC'])
R={'completed':False,'contractSha256':hashlib.sha256(CONTRACT_PATH.read_bytes()).hexdigest(),'worldSource':C['worldSource'],'sourceBase':C['sourceBase'],'engine':u.SystemLibrary.get_engine_version(),'pythonStartedUtc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'runnerStartToPythonSeconds':time.monotonic()-ORIGIN,'currentPhase':'python-start','phases':[],'shots':[],'completedOriginalPNGs':0,'legacySetNaniteCalls':0,'error':None}
world=None

def persist():
 temp=OUT/'progress.tmp';temp.write_text(json.dumps(R,indent=2)+'\n');temp.replace(OUT/'progress.json')
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
@contextlib.contextmanager
def phase(name):
 item={'name':name,'startedUtc':utc(),'runnerElapsedStartSeconds':time.monotonic()-ORIGIN};R['phases'].append(item);R['currentPhase']=name;persist();u.log('LUNDEN_2478_PHASE '+json.dumps(item))
 started=time.monotonic()
 try:yield
 finally:
  item.update(finishedUtc=utc(),seconds=time.monotonic()-started);persist();u.log('LUNDEN_2478_PHASE '+json.dumps(item))
def save_json(name,value):
 path=OUT/name;path.write_text(json.dumps(value,indent=2)+'\n');return {'path':str(path),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
def components():
 rows=[]
 for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
  for component in actor.get_components_by_class(u.StaticMeshComponent):
   mesh=component.static_mesh
   if not mesh:continue
   transform=component.get_world_transform()
   rows.append({'component':component.get_path_name(),'mesh':mesh.get_path_name(),'translation':list(transform.translation.to_tuple()),'rotation':[transform.rotation.x,transform.rotation.y,transform.rotation.z,transform.rotation.w],'scale':list(transform.scale3d.to_tuple()),'materials':[component.get_material(i).get_path_name() if component.get_material(i) else None for i in range(component.get_num_materials())]})
 return sorted(rows,key=lambda row:row['component'])
def mesh_record(mesh):
 settings=mesh.get_editor_property('nanite_settings');bounds=mesh.get_bounding_box()
 return {'mesh':mesh.get_path_name(),'naniteEnabled':bool(settings.enabled),'fallbackTarget':str(settings.fallback_target),'fallbackPercentTriangles':float(settings.fallback_percent_triangles),'fallbackRelativeError':float(settings.fallback_relative_error),'generateFallback':str(settings.generate_fallback),'verticesLOD0':int(mesh.get_num_vertices(0)),'trianglesLOD0':int(mesh.get_num_triangles(0)),'bounds':[bounds.min.x,bounds.min.y,bounds.min.z,bounds.max.x,bounds.max.y,bounds.max.z],'materialSlots':[slot.material_interface.get_path_name() if slot.material_interface else None for slot in mesh.static_materials]}
def png(path):
 data=path.read_bytes();assert data[:8]==b'\x89PNG\r\n\x1a\n' and data[12:16]==b'IHDR'
 size=struct.unpack('>II',data[16:24]);assert size==(640,360),size
 return {'path':str(path),'size':list(size),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'originalNativeExport':True,'postResized':False}
def capture_pair(label):
 for shot in C['shots']:
  with phase(label+'-render-'+shot['id']):
   hidden=rig.use('day',capture_light.VIEWS['lighting']['day'],date=C['date'])
   for prop,value in C['weather'].items():rig.sky.set_editor_property(prop,value,u.PropertyAccessChangeNotifyMode.NEVER)
   capture_light.update_sky_for_capture(world,rig.sky)
   capture_light.settle_furnishing_lights(world);rig.skylight.recapture_sky()
   for prop,value in [('UseClock',False),('TimeScale',0.0),('Year',C['date'][0]),('Month',C['date'][1]),('Day',C['date'][2]),('Hour',C['hour'])]:assert rig.sky.get_editor_property(prop)==value,(prop,rig.sky.get_editor_property(prop))
   bias=capture_light.game_bias(rig.sky)
   name=label+'-'+shot['id'];loc=u.Vector(*shot['nativeLocationCm']);rot=u.Rotator(roll=shot['roll'],pitch=shot['pitch'],yaw=shot['yaw'])
   observed=screenshot_level.render_view(world,str(OUT),name,loc,rot,640,360,shot['horizontalFov'],bias,excluded+hidden,lumen=False)
   for key in ['yaw','pitch','roll','horizontalFov']:assert abs(observed[key]-shot[key])<.001,(key,observed[key],shot[key])
   assert all(abs(a-b)<.01 for a,b in zip(observed['xyz'],shot['nativeLocationCm']))
   image=png(OUT/(name+'.png'))
   R['shots'].append({'phase':label,'camera':shot['id'],'image':image,'actualCamera':observed,'date':C['date'],'hour':rig.sky.get_editor_property('Hour'),'exposureBias':bias,'weather':{k:rig.sky.get_editor_property(k) for k in C['weather']},'hiddenSeasonalActors':len(hidden),'legacySetNaniteCallsBeforeThisShot':R['legacySetNaniteCalls']})
   R['completedOriginalPNGs']+=1;persist()

try:
 persist()
 with phase('map-load'):
  assert u.EditorLoadingAndSavingUtils.load_map('/Game/Lunden/Maps/L_Lunden')
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
 with phase('ordinary-scene-lighting'):
  rig=capture_light.light_for(world);assert isinstance(rig,capture_light.MapLight)
  R['loadedLevels']=rig.seasons.loaded_levels;R['lightOwners']=capture_light.count_lights(world,rig)
  actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors();excluded=[a for a in actors if 'kind:collision' in [str(t) for t in a.tags]]
  names=['r.Nanite','r.Nanite.ProjectEnabled','r.AntiAliasingMethod','r.ShadowQuality','r.ScreenPercentage','r.SeparateTranslucency']
  R['actualCVars']={name:u.SystemLibrary.get_console_variable_float_value(name) for name in names}
  assert R['actualCVars']['r.Nanite']==R['actualCVars']['r.Nanite.ProjectEnabled']==0
  assert R['actualCVars']['r.AntiAliasingMethod']==0
 with phase('guard-acceptance-before-A'):
  acceptance.before_a(world,rig)
 # No list_assets/load_asset loop or broad geometry query occurs before these two images.
 capture_pair('A-saved-fallback')
 assert R['legacySetNaniteCalls']==0 and R['completedOriginalPNGs']==2
 with phase('broad-saved-fallback-inventory-after-A'):
  meshes=[];before=[]
  for path in u.EditorAssetLibrary.list_assets('/Game/Lunden/Generated',recursive=True,include_folder=False):
   if '/StaticMeshes/' not in path:continue
   mesh=u.EditorAssetLibrary.load_asset(path)
   if not isinstance(mesh,u.StaticMesh):continue
   record=mesh_record(mesh);save_json('inventory-last-record.json',record)
   if record['naniteEnabled']:
    settings=mesh.get_editor_property('nanite_settings')
    assert settings.fallback_target==prepare_nanite_materials.FULL_FALLBACK and settings.fallback_percent_triangles==1.0,record
    assert record['verticesLOD0']>0 and record['trianglesLOD0']>0,record
   meshes.append(mesh);before.append(record)
   if len(meshes)%100==0:R['inventoryProgressMeshes']=len(meshes);persist()
  assert any(row['naniteEnabled'] for row in before),'No saved Nanite meshes: not the intended comparison'
  R['beforeInventory']=save_json('saved-fallback-inventory.json',before)
  component_before=components();R['beforeComponents']=save_json('components-before.json',component_before)
 with phase('legacy-all-generated-nanite-off'):
  for mesh,row in zip(meshes,before):
   if not row['naniteEnabled']:continue
   settings=mesh.get_editor_property('nanite_settings');settings.enabled=False
   prepare_nanite_materials.static_mesh_editor().set_nanite_settings(mesh,settings,True)
   assert not mesh.get_editor_property('nanite_settings').enabled
   R['legacySetNaniteCalls']+=1
   if R['legacySetNaniteCalls']%100==0:persist()
  assert R['legacySetNaniteCalls']==sum(row['naniteEnabled'] for row in before)
 capture_pair('B-legacy-raster')
 with phase('post-B-geometry-inventory'):
  after=[mesh_record(mesh) for mesh in meshes];R['afterInventory']=save_json('legacy-raster-inventory.json',after)
  changed=[{'before':a,'after':b} for a,b in zip(before,after) if any(a[key]!=b[key] for key in ['mesh','verticesLOD0','trianglesLOD0','bounds','materialSlots'])]
  R['geometryDifferences']=save_json('geometry-differences.json',changed)
  component_after=components();R['afterComponents']=save_json('components-after.json',component_after)
  R['componentsUnchanged']=component_before==component_after
  assert not changed,'LOD0 geometry counts differ; preserve evidence, no skip claim'
  assert R['componentsUnchanged'],'Scene component geometry/material assignments changed'
  assert R['completedOriginalPNGs']==4
  for a,b in zip(R['shots'][:2],R['shots'][2:]):
   assert a['camera']==b['camera'] and a['exposureBias']==b['exposureBias'] and a['weather']==b['weather']
 with phase('guard-acceptance-after-B'):
  acceptance.after_b()
 R['completed']=True
except BaseException as failure:
 R['error']=repr(failure);raise
finally:
 try:
  if world is not None:u.EditorLoadingAndSavingUtils.new_blank_map(False)
  R['discardedInMemoryMap']=True
 except BaseException as cleanup_failure:
  R['completed']=False;R['cleanupError']=repr(cleanup_failure);raise
 finally:
  R['finishedUtc']=utc();R['runnerElapsedEndSeconds']=time.monotonic()-ORIGIN;persist();save_json('comparison-result.json',R)
