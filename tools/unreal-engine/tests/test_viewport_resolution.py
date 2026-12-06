"""#2469: real PIE native screenshot dimensions (stage in Content/Python).

Run through run-linux.py --render; only engine basic shapes are needed.
LUNDEN_VIEWPORT_FIXTURE_OUTPUT optionally selects a new empty evidence directory.
"""
import json
import os
from pathlib import Path
import sys
import uuid
import time
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / 'tools/unreal-engine/tests'))
import viewport_capture
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
OUT = Path(os.environ.get('LUNDEN_VIEWPORT_FIXTURE_OUTPUT', str(PROJECT / 'Saved/Automation' / ('viewport-' + uuid.uuid4().hex))))
OUT.mkdir(parents=True, exist_ok=False)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
u.EditorLoadingAndSavingUtils.new_blank_map(False)
world = editor.get_editor_world()
world.get_world_settings().set_editor_property('default_game_mode', u.load_class(None, '/Script/Engine.GameModeBase'))
mesh = u.load_asset('/Engine/BasicShapes/Cube.Cube')
for index, pos in enumerate((u.Vector(0, -90, 50), u.Vector(0, 90, 100))):
    block = actors.spawn_actor_from_class(u.StaticMeshActor, pos)
    block.static_mesh_component.set_static_mesh(mesh)
    block.set_actor_scale3d(u.Vector(1, 1, 1 + index))
    block.tags = [u.Name('resolution-block')]
actors.spawn_actor_from_class(u.PlayerStart, u.Vector(350, 350, 200))
camera = actors.spawn_actor_from_class(u.CameraActor, u.Vector(450, 400, 300),
    u.MathLibrary.find_look_at_rotation(u.Vector(450, 400, 300), u.Vector(0, 0, 70)))
camera.tags = [u.Name('resolution-camera')]
player_view.keep_horizontal(camera.camera_component)  # its 90 degrees stay horizontal
u.AutomationScheduler.set_latent_command_timeout(450)

@u.AutomationScheduler.add_latent_command
def probe():
    result = {'passed': False, 'method': 'real PIE GameWorld; shot and HighResShot; original native PNG bytes', 'shots': []}
    try:
        levels.editor_request_begin_play()
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            if pc and pc.get_controlled_pawn():
                break
            yield
        else:
            raise RuntimeError('No real PIE player controller/pawn')
        cam, = u.GameplayStatics.get_all_actors_with_tag(game, 'resolution-camera')
        pc.set_view_target_with_blend(cam, 0)
        result.update(gameWorld=game.get_path_name(), camera=cam.get_path_name(), pawn=pc.get_controlled_pawn().get_path_name())
        u.SystemLibrary.execute_console_command(game, 'viewmode unlit', pc)
        for _ in range(20):
            yield
        result['initialViewportSize'] = list(pc.get_viewport_size())
        result['cameraAspectRatio'] = cam.camera_component.get_editor_property('aspect_ratio')
        result['cameraConstrainAspectRatio'] = cam.camera_component.get_editor_property('constrain_aspect_ratio')
        result['cvars'] = {'r.ScreenPercentage': u.SystemLibrary.get_console_variable_float_value('r.ScreenPercentage'),
                          'r.Upscale.Quality': u.SystemLibrary.get_console_variable_int_value('r.Upscale.Quality'),
                          'r.AntiAliasingMethod': u.SystemLibrary.get_console_variable_int_value('r.AntiAliasingMethod')}
        for name, size in (('native-default', None), ('native-320x200', (320, 200))):
            target = OUT / (name + '.png')
            assert not target.exists()
            viewport = pc.get_viewport_size()
            expected = viewport_capture.request(game, target, pc, size=size)
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                yield
                if target.exists() and target.stat().st_size > 32:
                    actual = viewport_capture.verify(target, expected)
                    break
            else:
                raise RuntimeError(f'No complete native screenshot: {target}')
            shot = {'path': str(target), 'requested': list(expected) if expected else None, 'pngSize': list(actual), 'viewportBefore': list(viewport), 'viewportAfter': list(pc.get_viewport_size())}
            result['shots'].append(shot)
            u.log('LUNDEN_2469_SHOT ' + json.dumps(shot))
            for _ in range(5):
                yield
        result['passed'] = True
    except Exception as error:
        result['error'] = repr(error)
        raise
    finally:
        (OUT / 'probe-result.json').write_text(json.dumps(result, indent=2) + '\n')
        levels.editor_request_end_play()
        deadline = time.monotonic() + 30
        while editor.get_game_world() and time.monotonic() < deadline:
            yield
