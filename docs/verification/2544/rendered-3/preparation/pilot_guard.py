"""Private #2544 shared invocation: only the pending #2542 Pilot acceptance, no pictures/saves."""
import hashlib
import importlib
import json
import math
from pathlib import Path
import time
import unreal as u

GUARD_SHA = 'd9456ada0190443782f81cb563344cc93273da7cd925d17756eb3811eb503996'


def validated_scene(source, scene_path, expected_sha, inputs):
    """Validate the complete two-preset contract before any world load or Unreal operation."""
    source, scene_path = Path(source).resolve(), Path(scene_path).resolve()
    for name, binding in inputs.items():
        path = Path(name).resolve()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == binding['sha256'], 'Pilot input drift: ' + str(path)
    raw = scene_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected_sha, 'Pilot scene hash differs'
    scene = json.loads(raw)
    for name in ('day', 'evening'):
        preset = scene['lighting'][name]
        for field in ('sunPitch', 'sunYaw'):
            value = preset[field]
            assert type(value) in (int, float) and math.isfinite(value), 'Invalid Pilot angle: ' + name + '/' + field
        assert type(preset['lampsOn']) is bool, 'Pilot lampsOn must be bool: ' + name
    return scene


def run(source, output, source_pin, scene_path, scene_sha, generator_inputs):
    source, output = Path(source).resolve(), Path(output)
    assert output.parent.is_dir() and not output.exists(), 'Never overwrite a prior Pilot acceptance'
    scene = validated_scene(source, scene_path, scene_sha, generator_inputs)
    capture = importlib.import_module('capture_light')
    path = Path(capture.__file__).resolve()
    assert path == source / 'tools/unreal-engine/tests/capture_light.py', path
    assert hashlib.sha256(path.read_bytes()).hexdigest() == GUARD_SHA
    result = {'issue': 2542, 'pilotOnly': True, 'completed': False, 'checksCompleted': False, 'source': source_pin,
              'guardSource': str(path), 'guardSha256': GUARD_SHA,
              'helperSha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'states': [], 'ownMapDiscarded': False, 'sceneSource': str(Path(scene_path).resolve()),
              'sceneSha256': scene_sha, 'generatorInputs': generator_inputs}
    started = time.monotonic()
    owned = None

    def persist():
        temporary = output.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, indent=2) + '\n')
        temporary.replace(output)

    persist()
    try:
        editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
        assert editor.get_game_world() is None, 'PIE must have ended before Pilot loading'
        loaded = u.EditorLoadingAndSavingUtils.load_map('/Game/Lunden/Maps/Pilot_L1007')
        assert isinstance(loaded, u.World), 'load_map must return the actual Pilot UWorld'
        assert editor.get_editor_world() == loaded, 'Loaded Pilot world is not current'
        assert loaded.get_outermost().get_name() == '/Game/Lunden/Maps/Pilot_L1007', 'Wrong loaded package'
        owned = loaded
        result['ownedWorld'] = owned.get_path_name()
        light = capture.light_for(owned)
        assert isinstance(light, capture.PilotRig), type(light)
        for preset in ('day', 'evening'):
            light.use(preset, scene['lighting'][preset])
            counts = capture.count_lights(owned, light)
            bindings, _ = capture.light_roles(light)
            counts['componentReadbacks'] = [
                {'role': role, 'owner': owner.get_path_name(), 'component': component.get_path_name(),
                 'actualOwner': component.get_owner().get_path_name(), 'visible': bool(component.is_visible()),
                 'intensity': float(component.intensity)} for role, owner, component in bindings]
            result['states'].append({'preset': preset, 'values': scene['lighting'][preset], 'counts': counts})
            persist()
            assert (counts['directional'], counts['surfaceDirectional'],
                    counts['atmosphereDirectional'], counts['sky']) == (1, 1, 0, 1)
        result['checksCompleted'] = True
    except BaseException as error:
        result['error'] = repr(error)
        raise
    finally:
        try:
            if owned is not None:
                current = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
                if current != owned:
                    result['discardRefused'] = 'Current editor world differs from the exact owned loaded map'
                    raise RuntimeError(result['discardRefused'])
                blank = u.EditorLoadingAndSavingUtils.new_blank_map(False)
                after = editor.get_editor_world()
                assert isinstance(blank, u.World) and after == blank and blank != owned, 'Blank UWorld/current mismatch'
                assert blank.get_outermost().get_name() != '/Game/Lunden/Maps/Pilot_L1007', 'Pilot package remained current'
                assert editor.get_game_world() is None, 'Unexpected game world after Pilot discard'
                result['postDiscardWorld'] = blank.get_path_name()
                result['postDiscardPackage'] = blank.get_outermost().get_name()
                result['ownMapDiscarded'] = True
        except BaseException as cleanup_error:
            result['cleanupError'] = repr(cleanup_error)
            if result.get('error') is None:
                raise
        finally:
            result['seconds'] = time.monotonic() - started
            persist()
    result['completed'] = result['checksCompleted'] and result['ownMapDiscarded']
    persist()
    assert result['completed']
    u.log('LUNDEN_2542_PILOT_ONLY_OK ' + json.dumps(result))
    return result
