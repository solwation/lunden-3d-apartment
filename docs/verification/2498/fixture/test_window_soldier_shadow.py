import json
import math
from pathlib import Path
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / 'tools/unreal-engine/tests'))
import viewport_capture

sys.path.insert(0, str(REPO / 'tools/unreal-engine/python'))

MAP = '/Game/Lunden/Maps/L_Lunden'

LOCK = json.loads((REPO / '2498-lock.json').read_text(encoding='utf-8'))
SIZE = tuple(LOCK['viewport'])
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(220)

def until(test, seconds, what):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = test()
        if value:
            return value
        yield
    raise RuntimeError(f'Timed out waiting for {what}')


def frames(count=12):
    for _ in range(count):
        yield


def weather(sky, hour):
    for key, value in (('UseClock', False), ('TimeScale', 0.), ('Year', 2026), ('Month', 6), ('Day', 21),
                       ('Hour', float(hour)), ('Rain', 0.), ('Snow', 0.), ('Wet', 0.)):
        sky.set_editor_property(key, value, u.PropertyAccessChangeNotifyMode.NEVER)
    sky.call_method('UpdateSky')
    if not math.isclose(sky.get_editor_property('Hour'), hour):
        raise RuntimeError('The authored sky changed the fixed hour')


def pose(pc, shape):
    manager = pc.player_camera_manager
    point, rotation = manager.get_camera_location(), manager.get_camera_rotation()
    xyz = list(point.to_tuple())
    if math.dist(xyz, shape['xyz']) > .1:
        raise RuntimeError(f'Real PIE camera moved from {shape["xyz"]} to {xyz}')
    if abs(rotation.pitch - shape['pitch']) > .01 or abs((rotation.yaw - shape['yaw'] + 180) % 360 - 180) > .01:
        raise RuntimeError(f'Real PIE camera rotation mismatch {rotation}')
    if abs(manager.get_fov_angle() - LOCK['horizontalFovDeg']) > .01:
        raise RuntimeError(f'Real PIE camera FOV mismatch {manager.get_fov_angle()}')
    return {'xyz': xyz, 'yaw': rotation.yaw, 'pitch': rotation.pitch, 'horizontalFov': manager.get_fov_angle()}


def shot(game, pc, out, shape, suffix):
    yield from frames()
    target = out / (shape['id'] + '-' + suffix + '.png')
    expected = viewport_capture.request(game, target, pc, SIZE)
    yield from until(lambda: target.is_file() and target.stat().st_size > 32, 18, target.name)
    viewport_capture.verify(target, SIZE if expected is None else expected)
    readback = pose(pc, shape)
    u.log(f'LUNDEN_2498_PIE_IMAGE {target.name} {readback}')
    return readback





def launch_game():
    LEVELS.editor_request_begin_play()
    game = yield from until(WORLDS.get_game_world, 35, 'composed L_Lunden')
    pc = yield from until(lambda: u.GameplayStatics.get_player_controller(game, 0), 12, 'stock controller')
    pawn = yield from until(pc.get_controlled_pawn, 10, 'stock player')
    return game, pc, pawn


def menu_for(pc):
    klass = u.load_class(None, '/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C')
    components = pc.get_components_by_class(klass)
    return components[0].get_editor_property('Menu') if len(components) == 1 else None


def click(menu, name):
    handler = menu.get_editor_property(name).get_editor_property('on_clicked')
    assert handler.is_bound(), name
    handler.broadcast()


def quality_state(game, menu, settings, save):
    vsm = u.SystemLibrary.get_console_variable_int_value('r.Shadow.Virtual.Enable')
    graphics = str(menu.get_editor_property('BtnQualityLabel').get_content().get_text())
    row = dict(quality=settings.get_overall_scalability_level(), virtualShadowMaps=vsm, label=graphics,
               saved=save.call_method('GetSetting', ('graphics.quality', 'missing', game))[0],
               name=save.call_method('GetPlayerName', (game,)))
    u.log('LUNDEN_2498_QUALITY ' + json.dumps(row))
    return row



def settle(seconds=.5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        yield


def sky_post(world):
    sky, = u.GameplayStatics.get_all_actors_with_tag(world, 'lunden:sky')
    post = {c.get_name(): c for c in sky.get_components_by_class(u.PostProcessComponent)}
    return sky, post


def configure_quality(game, pc, settings, save):
    menu = yield from until(lambda: menu_for(pc), 8, 'stock menu')
    menu.call_method('Open', (True,))
    yield from frames(5)
    menu.get_editor_property('NameBox').set_text(u.Text('Gårdsplattor 2498'))
    click(menu, 'BtnPlay')
    yield from frames(6)
    assert not u.GameplayStatics.is_game_paused(game)
    menu.call_method('Open', (False,))
    click(menu, 'BtnSettings')
    yield from frames(4)
    for _ in range(5):
        if (settings.get_overall_scalability_level() == 3 and
                save.call_method('GetSetting', ('graphics.quality', 'missing', game))[0] == '3'):
            break
        click(menu, 'BtnQuality')
        yield from frames(4)
    stored = quality_state(game, menu, settings, save)
    assert stored == dict(quality=3, virtualShadowMaps=1, label='Grafiknivå: Hög', saved='3',
                          name='Gårdsplattor 2498'), stored
    menu.call_method('Close')
    list_save = u.GameplayStatics.load_game_from_slot('LundenPlayers', 0)
    assert list_save and list_save.get_editor_property('Settings')['graphics.quality'] == '3'
    yield from settle()
    return stored

WEATHER = '/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather'
SOLDIER = 'mesh_l0_xm3059_z3498_y605'
BRICK = 'mesh_l0_xm3059_z3497_y600'
FRAME = 'mesh_l0_xm3059_z3497_y600_2'
PAVING = 'mesh_l0_xm2640_z3230_ym42'
VSM = 'r.Shadow.Virtual.Enable'
SOLDIER_MATERIAL = 'std_ffffff_r60_m0_tex_site_opening_soldiers'


def actor_by_tag(world, name):
    actor, = u.GameplayStatics.get_all_actors_with_tag(world, u.Name(name))
    return actor


def renderer():
    names = (VSM, 'r.Shadow.Classic.ProjectEnabled', 'r.Shadow.CSM.MaxCascades',
             'r.ShadowQuality', 'r.Shadow.MaxCSMResolution', 'r.AntiAliasingMethod',
             'r.Nanite', 'r.ScreenPercentage', 'sg.AntiAliasingQuality', 'sg.ShadowQuality',
             'r.DynamicGlobalIlluminationMethod', 'r.ReflectionMethod', 'r.TemporalAA.Upsampling')
    return {name:u.SystemLibrary.get_console_variable_int_value(name) for name in names}


def angles(rotation):
    return [round(float(getattr(rotation, field)), 6) for field in ('pitch','yaw','roll')]


def mesh_state(actor):
    comp = actor.static_mesh_component
    assert comp.is_visible() and comp.get_num_materials() == 1, actor.get_name()
    mat = comp.get_material(0)
    return dict(mesh=comp.static_mesh.get_path_name(), material=mat.get_path_name(),
                location=comp.get_world_location().to_tuple(), rotation=angles(comp.get_world_rotation()),
                scale=comp.get_world_transform().scale3d.to_tuple(), cast=comp.get_editor_property('cast_shadow'))


@u.AutomationScheduler.add_latent_command
def window_soldier_shadow():
    cli = u.SystemLibrary.get_command_line().lower()
    assert all(flag in cli for flag in ('-d3d12', '-renderoffscreen', '-nosound'))
    assert not list((PROJECT / 'Saved' / 'SaveGames').glob('Lunden*'))
    assert u.EditorLoadingAndSavingUtils.load_map(MAP)
    mpc = u.EditorAssetLibrary.load_asset(WEATHER)
    assert isinstance(mpc, u.MaterialParameterCollection)
    tags = '2498:window-camera'
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    camera = editor.spawn_actor_from_class(u.CameraActor, u.Vector(0,0,180))
    camera.tags = [u.Name(tags)]
    camera.camera_component.set_editor_properties(dict(aspect_ratio=SIZE[0]/SIZE[1], constrain_aspect_ratio=True))
    camera.camera_component.set_field_of_view(LOCK['horizontalFovDeg'])
    out = PROJECT / 'Saved' / ('WindowSoldier2498-' + uuid.uuid4().hex)
    out.mkdir()
    settings = u.GameUserSettings.get_game_user_settings()
    save = u.get_default_object(u.load_class(None, '/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C'))
    rows = []
    game,pc,pawn = yield from launch_game()
    sun = None
    original = None
    configure = u.SystemLibrary.execute_console_command
    try:
        assert u.GameplayStatics.get_current_level_name(game) == 'L_Lunden'
        quality = yield from configure_quality(game,pc,settings,save)
        original = renderer()
        assert [original[name] for name in (VSM, 'r.Shadow.Classic.ProjectEnabled', 'r.Nanite',
                                           'r.AntiAliasingMethod', 'r.DynamicGlobalIlluminationMethod',
                                           'r.ReflectionMethod')] == [1,1,1,4,1,1], original
        assert original['r.ShadowQuality'] > 0 and original['r.Shadow.CSM.MaxCascades'] > 0, original
        sky,post = sky_post(game)
        weather(sky,14)
        lamps = [a for a in u.GameplayStatics.get_all_actors_of_class(game,u.Actor)
                 if any(str(tag).startswith('lamp:') for tag in a.tags)]
        assert len(lamps) >= 62, len(lamps)
        for lamp in lamps:
            lamp.call_method('TurnOff')
        def settled():
            return all(not a.get_editor_property('IsOn') and abs(a.get_editor_property('K')) < 1e-5 for a in lamps)
        yield from until(settled,16,'actual stock lamps off')
        directional = {c.get_name().removesuffix('_GEN_VARIABLE'):c
                       for c in sky.get_components_by_class(u.DirectionalLightComponent)}
        assert {'Sun','SunAtmosphere','Moon'} <= directional.keys(), list(directional)
        sun = directional['Sun']
        def sun_state():
            return dict(name=sun.get_name(), rotation=angles(sun.get_world_rotation()),
                        intensity=sun.get_editor_property('intensity'), casts=sun.get_editor_property('cast_shadows'),
                        movableDistance=sun.get_editor_property('dynamic_shadow_distance_movable_light'))
        sunlight = sun_state()
        assert sunlight['casts'] and sunlight['intensity'] > 0, sunlight
        assert not directional['SunAtmosphere'].get_editor_property('cast_shadows')

        actors = {name:actor_by_tag(game,name) for name in (SOLDIER, BRICK, FRAME, PAVING)}
        meshes = {name:mesh_state(actor) for name,actor in actors.items()}
        assert meshes[SOLDIER]['material'].split('.')[-1] == SOLDIER_MATERIAL, meshes[SOLDIER]
        soldiers = actors[SOLDIER].static_mesh_component.get_material(0)
        assert isinstance(soldiers, u.MaterialInstanceConstant)
        assert u.MaterialEditingLibrary.get_material_instance_static_switch_parameter_value(soldiers, 'bHasBaseColorTexture')
        atlases = []
        current = soldiers
        while isinstance(current, u.MaterialInstanceConstant):
            for entry in current.get_editor_property('texture_parameter_values'):
                texture = entry.get_editor_property('parameter_value')
                if isinstance(texture, u.Texture2D) and texture.get_name() == 'site-opening-soldiers':
                    atlases.append(dict(asset=texture.get_path_name(), size=[texture.blueprint_get_size_x(),
                                        texture.blueprint_get_size_y()], srgb=texture.get_editor_property('srgb')))
            current = current.get_editor_property('parent')
        assert atlases and all(atlas['size'] == [256,320] and atlas['srgb'] for atlas in atlases), atlases
        assert not meshes[SOLDIER]['cast'] and meshes[BRICK]['cast'] and meshes[FRAME]['cast'], meshes
        assert 'MI_LundenExposedPatioPaving' in meshes[PAVING]['material'], meshes[PAVING]
        camera = actor_by_tag(game,tags)

        def scene():
            assert settled()
            read = u.MaterialLibrary.get_scalar_parameter_value
            m = {name:read(game,mpc,name) for name in ('Hour','DuskLight','Rain','PowerAvailable')}
            assert m == dict(Hour=14.,DuskLight=1.,Rain=0.,PowerAvailable=1.), m
            return dict(mpc=m, lampsOff=len(lamps),
                        bias=[post[k].get_editor_property('settings').get_editor_property('auto_exposure_bias')
                              for k in ('Weather','Exposure')],
                        blend=[post[k].get_editor_property('blend_weight') for k in ('Weather','Exposure')])
        arrangement = scene()
        u.AutomationLibrary.finish_loading_before_screenshot()
        for phase,value in (('a1',1),('b',0),('a2',1)):
            configure(game, f'{VSM} {value}', pc)
            yield from settle(1.5)
            yield from frames(45)
            expected_renderer = original | {VSM:value}
            assert renderer() == expected_renderer and sun_state() == sunlight, (phase,renderer(),sun_state(),sunlight)
            for shape in LOCK['cameras']:
                rot = u.Rotator(yaw=shape['yaw'],pitch=shape['pitch'])
                camera.set_actor_location_and_rotation(u.Vector(*shape['xyz']),rot,False,True)
                pc.set_view_target_with_blend(camera,0.)
                yield from settle(1.5)
                yield from frames(45)
                assert u.GameplayStatics.set_game_paused(game,True)
                try:
                    view = yield from shot(game,pc,out,shape,phase)
                finally:
                    u.GameplayStatics.set_game_paused(game,False)
                assert renderer() == expected_renderer and sun_state() == sunlight
                assert scene() == arrangement and settings.get_overall_scalability_level() == 3
                assert {name:mesh_state(actor) for name,actor in actors.items()} == meshes
                rows.append(dict(name=shape['id'],sequence=phase,pose=view,renderer=renderer(),sun=sun_state()))
                if phase == 'b' and shape['id'] == 'courtyard':
                    sun.set_cast_shadows(False)
                    try:
                        yield from settle(1.5)
                        yield from frames(45)
                        assert renderer() == expected_renderer and sun_state() == (sunlight | {'casts':False})
                        assert u.GameplayStatics.set_game_paused(game,True)
                        try:
                            view = yield from shot(game,pc,out,shape,'b-aux-sun-shadow-off')
                        finally:
                            u.GameplayStatics.set_game_paused(game,False)
                        assert scene() == arrangement
                        rows.append(dict(name=shape['id'],sequence='b-aux-sun-shadow-off',pose=view,
                                         renderer=renderer(),sun=sun_state()))
                    finally:
                        sun.set_cast_shadows(True)
                    assert sun_state() == sunlight
    finally:
        if sun:
            sun.set_cast_shadows(True)
        if original is not None:
            configure(game,f'{VSM} {original[VSM]}',pc)
        LEVELS.editor_request_end_play()
        yield from until(lambda:not WORLDS.get_game_world(),25,'PIE exit')
    capture = dict(renderer='Normal PIE GameViewport D3D12', viewport=SIZE, quality=quality,
                   settings=original, scene=arrangement, shots=rows, meshes=meshes, sunlight=sunlight, atlases=atlases)
    assert len(rows) == 7
    (out/'capture.json').write_text(json.dumps(capture,indent=2)+'\n')
    u.log(f'LUNDEN_2498_STOCK_OK {len(rows)} {out}')
