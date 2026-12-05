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
u.AutomationScheduler.set_latent_command_timeout(600)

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
    u.log(f'LUNDEN_2498M_PIE_IMAGE {target.name} {readback}')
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
    u.log('LUNDEN_2498M_QUALITY ' + json.dumps(row))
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
AA = 'r.AntiAliasingMethod'
POT = u.TexturePowerOfTwoSetting


def actor_by_tag(world, name):
    actor, = u.GameplayStatics.get_all_actors_with_tag(world, u.Name(name))
    return actor


def renderer():
    names = ('r.Shadow.Virtual.Enable', AA, 'r.Nanite', 'r.ScreenPercentage', 'sg.AntiAliasingQuality',
             'r.DynamicGlobalIlluminationMethod', 'r.ReflectionMethod', 'r.MaxAnisotropy', 'r.MipMapLODBias')
    return {name: u.SystemLibrary.get_console_variable_int_value(name) for name in names}


def describe(tex):
    row = dict(asset=tex.get_path_name(), size=[tex.blueprint_get_size_x(), tex.blueprint_get_size_y()])
    for key in ('power_of_two_mode', 'mip_gen_settings', 'lod_group', 'filter', 'compression_settings', 'srgb',
                'never_stream', 'address_x', 'address_y'):
        try:
            row[key] = str(tex.get_editor_property(key))
        except Exception as exc:  # property names differ between versions; record, never guess
            row[key] = 'n/a: ' + str(exc)[:80]
    return row


def census():
    """Every imported Texture2D under Generated whose source size is not a power of two."""
    reg = u.AssetRegistryHelpers.get_asset_registry()
    flt = u.ARFilter(package_paths=['/Game/Lunden/Generated'], recursive_paths=True,
                     class_paths=[u.TopLevelAssetPath('/Script/Engine', 'Texture2D')])
    out, total, tags = [], 0, {}
    for data in reg.get_assets(flt):
        total += 1
        dims = str(data.get_tag_value('Dimensions') or '')
        tags[dims] = tags.get(dims, 0) + 1
        try:
            w, h = (int(float(v)) for v in dims.lower().split('x')[:2])
        except ValueError:
            continue
        if w & (w - 1) or h & (h - 1):
            row = describe(data.get_asset())
            row['dimensionsTag'] = dims
            out.append(row)
    u.log('LUNDEN_2498M_DIMS ' + json.dumps(sorted(tags.items())[:12]))
    return total, out


def soldier_texture(actor):
    current = actor.static_mesh_component.get_material(0)
    while isinstance(current, u.MaterialInstanceConstant):
        for entry in current.get_editor_property('texture_parameter_values'):
            texture = entry.get_editor_property('parameter_value')
            if isinstance(texture, u.Texture2D) and texture.get_name() == 'site-opening-soldiers':
                return texture
        current = current.get_editor_property('parent')
    raise RuntimeError('No soldier atlas bound')


@u.AutomationScheduler.add_latent_command
def window_soldier_mips():
    cli = u.SystemLibrary.get_command_line().lower()
    assert all(flag in cli for flag in ('-d3d12', '-renderoffscreen', '-nosound'))
    assert u.EditorLoadingAndSavingUtils.load_map(MAP)
    total, npot = census()
    u.log('LUNDEN_2498M_CENSUS ' + json.dumps(dict(total=total, npot=len(npot))))
    mpc = u.EditorAssetLibrary.load_asset(WEATHER)
    tags = '2498:window-camera'
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    camera = editor.spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 180))
    camera.tags = [u.Name(tags)]
    camera.camera_component.set_editor_properties(dict(aspect_ratio=SIZE[0] / SIZE[1], constrain_aspect_ratio=True))
    camera.camera_component.set_field_of_view(LOCK['horizontalFovDeg'])
    out = PROJECT / 'Saved' / ('WindowSoldierMips2498-' + uuid.uuid4().hex)
    out.mkdir()
    settings = u.GameUserSettings.get_game_user_settings()
    save = u.get_default_object(u.load_class(None, '/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C'))
    rows, textures = [], {}
    game, pc, pawn = yield from launch_game()
    configure = u.SystemLibrary.execute_console_command
    atlas, original_mode, original, restore = None, None, None, []
    try:
        quality = yield from configure_quality(game, pc, settings, save)
        original = renderer()
        sky, post = sky_post(game)
        weather(sky, 14)
        lamps = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor)
                 if any(str(tag).startswith('lamp:') for tag in a.tags)]
        for lamp in lamps:
            lamp.call_method('TurnOff')
        yield from until(lambda: all(not a.get_editor_property('IsOn') for a in lamps), 16, 'lamps off')
        atlas = soldier_texture(actor_by_tag(game, SOLDIER))
        original_mode = atlas.get_editor_property('power_of_two_mode')
        textures['before'] = describe(atlas)
        camera = actor_by_tag(game, tags)
        configure(game, 'ListTextures', pc)
        u.AutomationLibrary.finish_loading_before_screenshot()
        MIPS = u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP
        original_mips = atlas.get_editor_property('mip_gen_settings')
        restore.append(('mip_gen_settings', original_mips))
        plan = [('tsr1', 4, None), ('tsr2', 4, None), ('fxaa1', 1, None), ('fxaa2', 1, None),
                ('fxaa-mips', 1, (MIPS, POT.NONE)), ('tsr-mips', 4, (MIPS, POT.NONE)),
                ('fxaa-pot', 1, (MIPS, POT.STRETCH_TO_POWER_OF_TWO)), ('tsr-pot', 4, (MIPS, POT.STRETCH_TO_POWER_OF_TWO))]
        for phase, aa, mode in plan:
            if mode is not None and (atlas.get_editor_property('mip_gen_settings'),
                                     atlas.get_editor_property('power_of_two_mode')) != mode:
                atlas.set_editor_property('mip_gen_settings', mode[0])  # in memory only; never saved
                atlas.set_editor_property('power_of_two_mode', mode[1])
                yield from settle(6.0)
                yield from frames(60)
                u.AutomationLibrary.finish_loading_before_screenshot()
                textures[phase] = describe(atlas)
                u.log('LUNDEN_2498M_TEXTURE ' + phase)
                configure(game, 'ListTextures', pc)
            configure(game, f'{AA} {aa}', pc)
            yield from settle(1.0)
            for shape in LOCK['cameras']:
                rot = u.Rotator(yaw=shape['yaw'], pitch=shape['pitch'])
                camera.set_actor_location_and_rotation(u.Vector(*shape['xyz']), rot, False, True)
                pc.set_view_target_with_blend(camera, 0.)
                yield from settle(1.5)
                yield from frames(45)
                assert u.GameplayStatics.set_game_paused(game, True)
                try:
                    view = yield from shot(game, pc, out, shape, phase)
                finally:
                    u.GameplayStatics.set_game_paused(game, False)
                rows.append(dict(name=shape['id'], sequence=phase, pose=view, renderer=renderer(),
                                 powerOfTwoMode=str(atlas.get_editor_property('power_of_two_mode')),
                                 mipGen=str(atlas.get_editor_property('mip_gen_settings'))))
    finally:
        if atlas is not None and original_mode is not None:
            atlas.set_editor_property('power_of_two_mode', original_mode)
            for key, value in restore:
                atlas.set_editor_property(key, value)
        if original is not None:
            configure(game, f'{AA} {original[AA]}', pc)
        LEVELS.editor_request_end_play()
        yield from until(lambda: not WORLDS.get_game_world(), 25, 'PIE exit')
    capture = dict(renderer='Normal PIE GameViewport D3D12', viewport=SIZE, quality=quality, settings=original,
                   shots=rows, atlas=textures, census=dict(total=total, npot=npot))
    (out / 'capture.json').write_text(json.dumps(capture, indent=2) + '\n')
    u.log(f'LUNDEN_2498M_OK {len(rows)} {out}')
