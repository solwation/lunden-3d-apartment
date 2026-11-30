"""Private #2470 v2: config AA0, AA1 reversal and published helper, no asset saves."""
import json
import os
from pathlib import Path
import sys
import time
import unreal as u

STATE=Path(os.environ['LUNDEN_2470_V3_STATE'])
sys.path.insert(0,str(STATE))
import pixel_probe
import viewport_capture
import hashlib
if Path(viewport_capture.__file__).resolve()!=STATE/'viewport_capture.py':raise RuntimeError('Wrong published helper module')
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
u.AutomationScheduler.set_latent_command_timeout(480)

@u.AutomationScheduler.add_latent_command
def probe():
    result={'passed':False,'diagnosticOnly':True,'frozenSource':'a04d9cdefd9ca370f8314a712ffed885f82189c4',
            'originalSource':'19f6083016a36defd7973bca84296fed7b84bac6','sameOriginalMaterialsClaim':False,
            'map':MAP,'door':DOOR,'shots':[],'controls':[],'engine':u.SystemLibrary.get_engine_version(),
            'fixedSequence':['AA0-config-startup','AA1-forced','AA0-restored','helper640-AA0-config-cvars'],
            'firstAttemptNotOverwritten':True}
    pc=game=None
    original_aa=None
    initial_viewport=None
    def persist():
        (OUT/'probe-result.json').write_text(json.dumps(result,indent=2)+'\n')
    def set_aa(label,value):
        record={'label':label,'command':'r.AntiAliasingMethod '+str(value),'requested':value,'readback':None,'passed':False}
        try:
            u.SystemLibrary.execute_console_command(game,record['command'],pc)
            actual=u.SystemLibrary.get_console_variable_float_value('r.AntiAliasingMethod')
            record.update(readback=actual,viewport=list(pc.get_viewport_size()))
            if abs(actual-value)>0.001:raise RuntimeError('AA readback mismatch')
            if initial_viewport is not None and list(pc.get_viewport_size())!=initial_viewport:
                raise RuntimeError('Continuous live viewport changed')
            for name,expected in (('r.ScreenPercentage',75),('r.Upscale.Quality',3)):
                actual_fixed=u.SystemLibrary.get_console_variable_float_value(name)
                record[name]=actual_fixed
                if abs(actual_fixed-expected)>0.001:raise RuntimeError('Fixed control changed: '+name)
            record['passed']=True
        except Exception as failure:
            record['error']=repr(failure)
            raise
        finally:
            result['controls'].append(record)
            u.log('LUNDEN_2470_V3_CONTROL '+json.dumps(record));persist()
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
            numeric=('r.ScreenPercentage','r.Upscale.Quality','r.AntiAliasingMethod','sg.PostProcessQuality','r.PostProcessAAQuality','r.FXAA.Quality',
                     'r.ScreenPercentage.MinResolution','r.ScreenPercentage.MaxResolution',
                     'r.SecondaryScreenPercentage.GameViewport','r.DynamicRes.OperationMode',
                     'r.DynamicRes.TestScreenPercentage','r.HighResScreenshotDelay',
                     'r.SceneColorFormat','r.PostProcessingColorFormat','r.DefaultBackBufferPixelFormat')
            data={}
            for name in numeric:
                try:data[name]={'getterSucceeded':True,'value':u.SystemLibrary.get_console_variable_float_value(name),
                                'supportLimitation':'Getter succeeded; existence/support not independently verified; a missing CVar may return zero'}
                except Exception as failure:data[name]={'getterSucceeded':False,'reason':repr(failure)}
            name='r.HighResScreenshot.AdditionalCmds'
            try:data[name]={'getterSucceeded':True,'value':u.SystemLibrary.get_console_variable_string_value(name),
                            'supportLimitation':'Getter succeeded; runtime existence/support not independently verified; no invented fallback value'}
            except Exception as failure:data[name]={'getterSucceeded':False,'reason':repr(failure)}
            return data
        initial_cvars=cvars()
        for key in ('r.ScreenPercentage','r.Upscale.Quality','r.AntiAliasingMethod'):
            if not initial_cvars[key]['getterSucceeded']:raise RuntimeError('Required control CVar unavailable: '+key)
        original_aa=initial_cvars['r.AntiAliasingMethod']['value']
        if original_aa!=0:raise RuntimeError('Candidate AA0 must be active at startup without console override')
        for name,expected in (('r.ScreenPercentage',75),('r.Upscale.Quality',3)):
            if initial_cvars[name]['value']!=expected:raise RuntimeError('Original fixed control differs: '+name)
        argv=[x.decode() for x in Path('/proc/self/cmdline').read_bytes().split(b'\0') if x]
        ini_args=[x.split('=',1)[1] for x in argv if x.startswith('-DefEngineIni=')]
        if len(ini_args)!=1:raise RuntimeError('No unique actual native default-engine INI argument')
        ini=Path(ini_args[0]);ini_text=ini.read_text()
        aa_lines=[line.strip() for line in ini_text.splitlines() if line.strip().startswith('r.AntiAliasingMethod=')]
        if aa_lines!=['r.AntiAliasingMethod=0']:raise RuntimeError('Actual startup INI is not the single-setting AA0 candidate')
        profile=(STATE/'linux-low.ini').read_text()
        if profile not in ini_text:raise RuntimeError('Actual startup INI does not contain the pinned candidate profile')
        result['configStartupProof']={'ini':str(ini),'iniSHA256':hashlib.sha256(ini.read_bytes()).hexdigest(),
            'candidateProfileSHA256':hashlib.sha256((STATE/'linux-low.ini').read_bytes()).hexdigest(),
            'antiAliasingLines':aa_lines,'startupAAReadback':original_aa,'consoleControlsBeforeFirstShot':0}

        initial_viewport=list(pc.get_viewport_size())
        if len(initial_viewport)!=2 or min(initial_viewport)<=0:raise RuntimeError('No positive live viewport')
        result.update(gameWorld=game.get_path_name(),camera=camera.get_path_name(),eyeCm=[-983,465,-146],
                      aimCm=[-1018,330,-193],horizontalFov=86,cameraAspectRatio=camera.camera_component.get_editor_property('aspect_ratio'),
                      cameraConstrainAspectRatio=camera.camera_component.get_editor_property('constrain_aspect_ratio'),
                      viewportAtStart=initial_viewport,viewportMatchesFirstAttempt=initial_viewport==[842,430],
                      viewportDifferencePolicy='Keep this actual size fixed; no embedded PIE resize and no cross-run fix acceptance',
                      cvars=initial_cvars,doorTargetOpen=leaf.get_editor_property('TargetOpen'),
                      sky={'date':'2026-11-15','hour':14,'rain':0,'snow':0,'wet':0},
                      primaryResolutionFraction='Not exposed/observed: ScreenPercentage is a CVar, not proof of runtime fraction')
        materials=[]
        inventory=json.loads((STATE.parent/'cache-complete-inventory.json').read_text())['files']
        def package_binding(obj):
            path=obj.get_path_name()
            record={'loadedPath':path}
            package=path.split('.')[0]
            if package.startswith('/Game/Lunden/Generated/'):
                rel='Generated/'+package[len('/Game/Lunden/Generated/'):]+'.uasset'
                file=PROJECT/'Content/Lunden'/rel
                sha=hashlib.sha256(file.read_bytes()).hexdigest()
                if rel not in inventory or sha!=inventory[rel]['sha256']:
                    raise RuntimeError('Loaded Generated package does not match frozen inventory: '+rel)
                record.update(cachePath=rel,sha256=sha,matchesFrozenInventory=True)
            else:
                record['bindingLimit']='Loaded path observed; not a Generated inventory package'
            return record
        for part_id in row['parts']:
            parts=u.GameplayStatics.get_all_actors_with_tag(game,part_id)
            if len(parts)!=1:raise RuntimeError(f'Expected one loaded cage part {part_id}, got {len(parts)}')
            part=parts[0]
            parent=part.get_attach_parent_actor()
            if parent!=leaf:raise RuntimeError('Loaded cage part is not attached to the selected interaction hinge')
            for comp in part.get_components_by_class(u.StaticMeshComponent):
                mesh=comp.static_mesh
                if not mesh:continue
                slots=[]
                for index in range(comp.get_num_materials()):
                    material=comp.get_material(index)
                    if material is None:raise RuntimeError('Loaded cage mesh has an empty material slot')
                    base=material.get_base_material()
                    if base is None:raise RuntimeError('Loaded cage material has no base material')
                    slots.append({'slot':index,'material':package_binding(material),'baseMaterial':package_binding(base)})
                if slots:
                    materials.append({'partTag':part_id,'actor':part.get_path_name(),'attachParent':parent.get_path_name(),
                                      'component':comp.get_path_name(),'mesh':package_binding(mesh),'materials':slots})
        if not materials:raise RuntimeError('No loaded cage part mesh/material runtime bindings')
        result['leafMeshMaterials']=materials
        u.AutomationLibrary.finish_loading_before_screenshot()
        def settle():
            for _ in range(12):yield
        def shot(name,expected_aa,helper=False):
            yield from settle()
            target=OUT/(name+'.png')
            if target.exists():raise RuntimeError('Output already exists: '+str(target))
            for key,wanted in (('r.AntiAliasingMethod',expected_aa),('r.ScreenPercentage',75),('r.Upscale.Quality',3)):
                actual=u.SystemLibrary.get_console_variable_float_value(key)
                if abs(actual-wanted)>0.001:raise RuntimeError('Pre-shot state differs: '+key)
            before=list(pc.get_viewport_size())
            if before!=initial_viewport:raise RuntimeError('Live viewport changed before shot')
            if helper:
                expected=list(viewport_capture.request(game,target,pc,size=(640,360)))
                command='published viewport_capture.request(game,target,pc,size=(640,360))'
            else:
                expected=before
                command=f'shot filename="{target.as_posix()}" -nosuffix'
                u.log('LUNDEN_VIEWPORT_TARGET '+json.dumps({'path':str(target),'size':expected,'kind':'ordinary-live-viewport'}))
                u.SystemLibrary.execute_console_command(game,command,pc)
            deadline=time.monotonic()+90
            while time.monotonic()<deadline:
                yield
                try:
                    if target.is_file():metrics=pixel_probe.measure(target);break
                except (ValueError,OSError):pass
            else:raise RuntimeError('No complete native PNG: '+str(target))
            if metrics['size']!=expected:raise RuntimeError('Native size differs from target')
            if helper and tuple(viewport_capture.verify(target,expected))!=(640,360):raise RuntimeError('Published helper verification failed')
            after=list(pc.get_viewport_size())
            if before!=after or after!=initial_viewport:raise RuntimeError('Continuous viewport changed during screenshot')
            receipt={'name':name,'path':str(target),'command':command,'viewportBefore':before,'viewportAfter':after,
                     'expectedSize':expected,'cvars':cvars(),'pixels':metrics,'binaryTriggerIsNotAcceptance':True}
            result['shots'].append(receipt);persist()
            u.log('LUNDEN_2470_V3_SHOT '+json.dumps(receipt))
        # Candidate startup image is deliberately captured before any console setter.
        yield from shot('cage-AA0-config-startup',0)
        set_aa('force-AA1',1)
        yield from shot('cage-AA1-forced',1)
        set_aa('restore-AA0',original_aa)
        yield from shot('cage-AA0-restored',0)
        result['beforeHelperOriginalCvarsRestored']=True
        yield from shot('cage-helper-640x360-AA0',0,helper=True)
        result['passed']=True
    except Exception as failure:
        result['error']=repr(failure)
        raise
    finally:
        try:
            try:
                if game and pc and original_aa is not None:
                    set_aa('finally-restore-AA0',original_aa)
                    result['finallyOriginalCvarsRestored']=True
            except Exception as failure:
                result['passed']=False;result['restoreError']=repr(failure)
                raise
            finally:
                levels.editor_request_end_play()
                yield from save_isolation.restore_after_play(saved,editor)
        finally:
            (OUT/'probe-result.json').write_text(json.dumps(result,indent=2)+'\n')
