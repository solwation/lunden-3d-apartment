"""Capture the #2481 bedroom lamp's live halo in the ordinary L_Lunden game viewport."""

import json
import math
from pathlib import Path
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / 'tools/unreal-engine'
sys.path[:0] = [str(TOOLS / name) for name in ('python', 'tests')]
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical

import build_indoor_halos as halo
import indoor_halos
import save_isolation
import viewport_capture

MAP = '/Game/Lunden/Maps/L_Lunden'
EYE = u.Vector(175, 795, 487)
ROTATION = u.Rotator(pitch=-3, yaw=100, roll=0)
FOV = 104.50486755371094
NOWHERE = u.Vector(175, 795, 2400)
TAG_CAMERA = 'halo-test:camera'
TAG_OCCLUDER = 'halo-test:panel'
NO_NOTIFY = u.PropertyAccessChangeNotifyMode.NEVER


@u.AutomationScheduler.add_latent_command
def indoor_halo_game():
    out = PROJECT / 'Saved/Automation' / ('indoor-halos-' + uuid.uuid4().hex)
    out.mkdir(parents=True)
    data = json.loads((PROJECT / 'Import/measurements.json').read_text(encoding='utf-8'))
    spec = indoor_halos.read(data)
    anchor, = spec['anchors']
    result = {'passed': False, 'engine': u.SystemLibrary.get_engine_version(),
              'sourceCommit': data['sourceCommit'], 'anchor': anchor,
              'date': [2026, 6, 21], 'cameraEye': list(EYE.to_tuple()),
              'cameraRotation': [-3, 100, 0], 'horizontalFov': FOV, 'states': {}, 'shots': {}}

    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 240
    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError('The composed L_Lunden map is required')
        template = actors.spawn_actor_from_class(u.CameraActor, EYE, ROTATION)
        template.camera_component.set_field_of_view(FOV)
        template.camera_component.set_editor_property('constrain_aspect_ratio', False)
        template.tags = [u.Name(TAG_CAMERA)]
        player_view.keep_horizontal(template.camera_component)  # FOV above is horizontal
        panel = actors.spawn_actor_from_class(u.StaticMeshActor, NOWHERE, ROTATION)
        panel.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        panel.static_mesh_component.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube.Cube'))
        panel.static_mesh_component.set_editor_property('cast_shadow', False)
        panel.set_actor_scale3d(u.Vector(.02, 1.15, 1.15))
        panel.tags = [u.Name(TAG_OCCLUDER)]
        levels.editor_request_begin_play()
        while time.monotonic() < deadline:
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            if (pc and pc.get_controlled_pawn() and
                    u.GameplayStatics.get_all_actors_with_tag(game, 'lamp:' + anchor['lamp'])):
                break
            yield
        else:
            raise RuntimeError('The normal player and room lamp did not enter PIE')

        def actor(tag):
            obj, = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            return obj

        def wait(seconds, minimum=3):
            target = u.GameplayStatics.get_time_seconds(game) + seconds
            while minimum > 0 or u.GameplayStatics.get_time_seconds(game) < target:
                if time.monotonic() > deadline:
                    raise RuntimeError('PIE did not settle in time')
                minimum -= 1
                yield

        camera, panel = actor(TAG_CAMERA), actor(TAG_OCCLUDER)
        sky, lamp = actor('lunden:sky'), actor('lamp:' + anchor['lamp'])
        compositor, driver = actor(halo.TAG), actor(halo.DRIVER_TAG)
        light = lamp.get_component_by_class(u.PointLightComponent)
        camera_manager = u.GameplayStatics.get_player_camera_manager(game, 0)
        weather, fades = (u.load_asset(path) for path in (halo.WEATHER, halo.MPC))
        assert math.dist(lamp.get_actor_location().to_tuple(), anchor['center']) < .1
        pc.set_view_target_with_blend(camera, 0)
        for key, value in (('UseClock', False), ('TimeScale', 0.0), ('Year', 2026), ('Month', 6),
                           ('Day', 21), ('Rain', 0.0), ('Snow', 0.0), ('Wet', 0.0)):
            sky.set_editor_property(key, value, NO_NOTIFY)

        def hour(value):
            sky.set_editor_property('Hour', value, NO_NOTIFY)
            sky.call_method('UpdateSky')

        def state(name, forced_glow=None):
            mpc = u.MaterialLibrary.get_scalar_parameter_value
            row = {
                'hour': sky.get_editor_property('Hour'), 'daylight': mpc(game, weather, 'Daylight'),
                'overcast': mpc(game, weather, 'Overcast'), 'enabled': compositor.get_editor_property('enabled'),
                'grid': mpc(game, weather, 'PowerAvailable'), 'supply': lamp.get_editor_property('Supply'),
                'lampOn': lamp.get_editor_property('IsOn'), 'dimmer': lamp.get_editor_property('K'),
                'lampCandela': light.intensity, 'haloFade': mpc(game, fades, 'Glow0'),
                'panel': list(panel.get_actor_location().to_tuple()),
            }
            assert driver.get_editor_property('SourceLamp') == lamp, row
            assert abs(row['supply'] - row['grid']) < .01, row
            expected = row['dimmer'] * row['grid'] if forced_glow is None else forced_glow
            assert abs(row['haloFade'] - expected) < .02, row
            if forced_glow is not None:
                row['fixtureGlowOverride'] = forced_glow
            assert (camera_manager.get_camera_location() - EYE).length() < .1
            rotation = camera_manager.get_camera_rotation()
            assert abs(rotation.pitch - ROTATION.pitch) < .05 and abs(rotation.yaw - ROTATION.yaw) < .05
            result['states'][name] = row
            u.log('LUNDEN_INDOOR_HALO_STATE ' + name + ' ' + json.dumps(row))
            return row

        def picture(name, enabled, forced_glow=None):
            compositor.set_editor_property('enabled', enabled)
            yield from wait(.4, 12)
            row = state(name, forced_glow)
            image = out / (name + '.png')
            expected = viewport_capture.request(game, image, pc)
            while time.monotonic() < deadline:
                yield
                if image.is_file() and image.stat().st_size > 32:
                    result['shots'][name] = list(viewport_capture.verify(image, expected))
                    return row
            raise RuntimeError('No game viewport PNG for ' + name)

        hour(22.0)
        lamp.call_method('TurnOff')
        yield from wait(.25)
        assert state('stock-off')['haloFade'] < .01
        lamp.call_method('TurnOn')
        yield from wait(.25)
        u.AutomationLibrary.finish_loading_before_screenshot()
        stock = yield from picture('evening-before', False)
        # Compare an active pass at zero and the live fade without changing any light property.
        driver.set_actor_tick_enabled(False)
        u.MaterialLibrary.set_scalar_parameter_value(game, fades, 'Glow0', 0)
        zero = yield from picture('evening-pass-zero', True, forced_glow=0)
        u.MaterialLibrary.set_scalar_parameter_value(game, fades, 'Glow0', stock['haloFade'])
        full = yield from picture('evening-halo', True)
        driver.set_actor_tick_enabled(True)
        restore = yield from picture('evening-restore', False)
        assert 0 <= full['daylight'] < spec['profile']['day'][1], full
        assert full['haloFade'] > .98 and full['lampCandela'] > 0, full
        for control in (stock, zero, restore):
            assert abs(full['lampCandela'] - control['lampCandela']) < .01
            assert full['dimmer'] == control['dimmer'] and full['grid'] == control['grid']

        # Observe the stock lamp's own fading tick, then freeze one sample for the matched images.
        lamp.set_editor_property('IsOn', False, NO_NOTIFY)
        until = u.GameplayStatics.get_time_seconds(game) + 2.0
        while u.GameplayStatics.get_time_seconds(game) < until:
            if .28 < lamp.get_editor_property('K') < .72:
                lamp.set_actor_tick_enabled(False)
                break
            yield
        else:
            raise RuntimeError('The stock lamp failed to produce a fractional fade')
        dim = yield from picture('dimming-halo', True)
        dim_stock = yield from picture('dimming-before', False)
        assert .28 < dim['haloFade'] < .72 and 0 < dim['lampCandela'] < full['lampCandela']
        assert abs(dim['lampCandela'] - dim_stock['lampCandela']) < .01
        lamp.set_actor_tick_enabled(True)
        lamp.call_method('TurnOn')

        # Use the same stock electrical bus read by the room lamp and halo. Synthetic only.
        original_grid = u.MaterialLibrary.get_scalar_parameter_value(game, weather, 'PowerAvailable')
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, 'PowerAvailable', 0)
        yield from wait(.4)
        outage = yield from picture('outage', True)
        assert outage['lampOn'] and outage['grid'] == outage['lampCandela'] == outage['haloFade'] == 0, outage
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, 'PowerAvailable', original_grid)
        yield from wait(.4)
        assert state('power-restored')['haloFade'] > .98

        centre_ray = u.Vector(*anchor['center']) - EYE
        panel.set_actor_location(EYE + centre_ray * .80, False, True)
        blocked = yield from picture('occluded-halo', True)
        yield from picture('occluded-before', False)
        assert blocked['haloFade'] > .98
        panel.set_actor_location(NOWHERE, False, True)

        hour(12.0)
        yield from wait(.4)
        lamp.call_method('TurnOn')
        day = yield from picture('day-halo', True)
        yield from picture('day-before', False)
        assert day['haloFade'] > .98 and day['daylight'] >= spec['profile']['day'][1]
        compositor.set_editor_property('enabled', True)
        result['passed'] = True
        u.log('LUNDEN_INDOOR_HALO_PIE_OK ' + str(out))
    except Exception as error:
        result['error'] = repr(error)
        raise
    finally:
        (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
