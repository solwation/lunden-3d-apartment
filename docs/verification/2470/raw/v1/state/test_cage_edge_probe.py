"""Private #2470: one frozen-world same-camera PIE renderer diagnostic, no asset saves."""
import json
import os
from pathlib import Path
import sys
import time
import unreal as u

STATE=Path(os.environ['LUNDEN_2470_STATE'])
sys.path.insert(0,str(STATE))
import pixel_probe
PROJECT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
EXPECTED=Path('/home/devcontainers/wt/codex-2470-frozen/unreal/Lunden')
if PROJECT != EXPECTED:raise RuntimeError('Wrong isolated project')
sys.path.insert(0,str(PROJECT.parents[1]/'tools/unreal-engine/tests'))
import save_isolation
OUT=STATE/'probe-images'
OUT.mkdir(exist_ok=True)
MAP='/Game/Lunden/Maps/L_Lunden'
DOOR='door_garage_cage_xm1063_z320'
row=next(x for x in json.loads((PROJECT/'Import/measurements.json').read_text())['doors'] if x['id']==DOOR)
if row['hinge']['unreal'] != [-1063,320,-295] or row['parts'] != ['mesh_l0_xm1018_z320_ym195']:
    raise RuntimeError('Frozen cage source changed')
editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map(MAP):raise RuntimeError('No composed frozen world')
template=actors.spawn_actor_from_class(u.CameraActor,u.Vector(0,0,100))
template.root_component.set_mobility(u.ComponentMobility.MOVABLE)
template.tags=[u.Name('2470-cage-camera')]
saved=save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(1000)

@u.AutomationScheduler.add_latent_command
def probe():
    result={'passed':False,'diagnosticOnly':True,'frozenSource':'a04d9cdefd9ca370f8314a712ffed885f82189c4',
            'originalSource':'19f6083016a36defd7973bca84296fed7b84bac6','sameOriginalMaterialsClaim':False,
            'map':MAP,'door':DOOR,'shots':[],'engine':u.SystemLibrary.get_engine_version()}
    pc=game=None
    original_sp=None
    try:
        levels.editor_request_begin_play()
        deadline=time.monotonic()+100
        while time.monotonic()<deadline:
            game=editor.get_game_world()
            pc=u.GameplayStatics.get_player_controller(game,0) if game else None
            if pc and pc.get_controlled_pawn() and u.GameplayStatics.get_all_actors_with_tag(game,'lunden:sky'):break
            yield
        else:raise RuntimeError('No real frozen PIE world/player/sky')
        def actor(tag):
            found=u.GameplayStatics.get_all_actors_with_tag(game,tag)
            if len(found)!=1:raise RuntimeError(f'{len(found)} actors carry {tag}')
            return found[0]
        camera=actor('2470-cage-camera');leaf=actor('interact:'+DOOR);sky=actor('lunden:sky')
        if leaf.get_editor_property('TargetOpen'):raise RuntimeError('Expected source cage closed without input')
        if (leaf.get_actor_location()-u.Vector(-1063,320,-295)).length()>1:raise RuntimeError('Wrong cage hinge')
        pc.set_view_target_with_blend(camera,0)
        for prop,val in (('UseClock',False),('TimeScale',0.0),('Year',2026),('Month',11),('Day',15),('Hour',14.0),('Rain',0.0),('Snow',0.0),('Wet',0.0)):
            sky.set_editor_property(prop,val,u.PropertyAccessChangeNotifyMode.NEVER)
        sky.call_method('UpdateSky')
        eye=u.Vector(-983,465,-146);aim=u.Vector(-1018,330,-193)
        camera.camera_component.set_field_of_view(86)
        camera.set_actor_location_and_rotation(eye,u.MathLibrary.find_look_at_rotation(eye,aim),False,True)
        def cvars():
            return {n:u.SystemLibrary.get_console_variable_float_value(n) for n in ('r.ScreenPercentage','r.Upscale.Quality','r.AntiAliasingMethod')}
        original_sp=cvars()['r.ScreenPercentage']
        result.update(gameWorld=game.get_path_name(),camera=camera.get_path_name(),eyeCm=[-983,465,-146],
                      aimCm=[-1018,330,-193],horizontalFov=86,cameraAspectRatio=camera.camera_component.get_editor_property('aspect_ratio'),
                      cameraConstrainAspectRatio=camera.camera_component.get_editor_property('constrain_aspect_ratio'),
                      viewportAtStart=list(pc.get_viewport_size()),cvars=cvars(),doorTargetOpen=leaf.get_editor_property('TargetOpen'),
                      sky={'date':'2026-11-15','hour':14,'rain':0,'snow':0,'wet':0},
                      primaryResolutionFraction='Not exposed/observed: ScreenPercentage is a CVar, not proof of runtime fraction')
        materials=[]
        for comp in leaf.get_components_by_class(u.StaticMeshComponent):
            materials.append({'component':comp.get_path_name(),'mesh':comp.static_mesh.get_path_name() if comp.static_mesh else None,
                              'materials':[comp.get_material(i).get_path_name() if comp.get_material(i) else None for i in range(comp.get_num_materials())]})
        result['leafMeshMaterials']=materials
        u.AutomationLibrary.finish_loading_before_screenshot()
        def settle():
            for _ in range(12):yield
        def shot(name,size=None):
            yield from settle()
            target=OUT/(name+'.png')
            if target.exists():raise RuntimeError('Output already exists: '+str(target))
            before=list(pc.get_viewport_size())
            expected=list(size) if size else before
            command=(f'HighResShot {size[0]}x{size[1]} filename="{target.as_posix()}"' if size else
                     f'shot filename="{target.as_posix()}" -nosuffix')
            u.log('LUNDEN_VIEWPORT_TARGET '+json.dumps({'path':str(target),'size':expected,'kind':'highres-control' if size else 'ordinary-live-viewport'}))
            u.SystemLibrary.execute_console_command(game,command,pc)
            deadline=time.monotonic()+120
            while time.monotonic()<deadline:
                yield
                try:
                    if target.is_file():metrics=pixel_probe.measure(target);break
                except (ValueError,OSError):pass
            else:raise RuntimeError('No complete native PNG: '+str(target))
            if metrics['size']!=expected:raise RuntimeError('Native size differs from target')
            after=list(pc.get_viewport_size())
            if before!=after:raise RuntimeError('Continuous viewport changed during screenshot')
            receipt={'name':name,'path':str(target),'command':command,'viewportBefore':before,'viewportAfter':after,
                     'expectedSize':expected,'cvars':cvars(),'pixels':metrics}
            result['shots'].append(receipt)
            (OUT/'probe-result.json').write_text(json.dumps(result,indent=2)+'\n')
            u.log('LUNDEN_2470_SHOT '+json.dumps(receipt))
        yield from shot('cage-baseline')
        yield from shot('cage-highres-1526x910',(1526,910))
        baseline=result['shots'][0]['pixels']
        if baseline['originalLikeGreenEdgeTrigger'] and original_sp<100:
            u.SystemLibrary.execute_console_command(game,'r.ScreenPercentage 100',pc)
            yield from shot('cage-screenpercentage-100')
        else:
            result['percentage100Skipped']='Baseline original-like edge trigger absent or configured percentage already at least 100'
        result['passed']=True
    except Exception as failure:
        result['error']=repr(failure)
        raise
    finally:
        try:
            if game and pc and original_sp is not None:
                u.SystemLibrary.execute_console_command(game,'r.ScreenPercentage '+str(original_sp),pc)
            levels.editor_request_end_play()
            yield from save_isolation.restore_after_play(saved,editor)
        finally:
            (OUT/'probe-result.json').write_text(json.dumps(result,indent=2)+'\n')
