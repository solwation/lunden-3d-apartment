"""Private final Automation case: require current UI/water, then Pilot-only and three patio originals."""
from pathlib import Path
import hashlib
import importlib.util
import json
import runpy
import sys
import time
import unreal as u

STATE = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2544/rendered-2')
C = json.loads((STATE / 'config.json').read_text())
SOURCE, SNAPSHOT, PREP = (Path(C[k]) for k in ('sourceRoot', 'captureRoot', 'preparationRoot'))
PROJECT = SOURCE / 'unreal/Lunden'
result = {'source': C['source'], 'completed': False, 'phases': [], 'moduleBindings': [], 'error': None}


def persist():
    pending = STATE / 'capture-fixture-result.tmp'
    pending.write_text(json.dumps(result, indent=2) + '\n')
    pending.replace(STATE / 'capture-fixture-result.json')


def bind_module(name, path, expected):
    path = path.resolve()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    previous = sys.modules.get(name)
    if previous is not None:
        assert Path(previous.__file__).resolve() == path, 'Conflicting cached module: ' + name
        module = previous
    else:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    result['moduleBindings'].append({'module': name, 'file': str(path), 'sha256': expected,
                                     'reusedExactExistingModule': previous is not None})
    persist()
    return module


@u.AutomationScheduler.add_latent_command
def run():
    old_path, old_argv = list(sys.path), sys.argv
    started = time.monotonic()
    try:
        # Prior tests are separately required Success in the final Automation report.
        # These fresh outputs and no live PIE are hard prerequisites before any own map load.
        water = json.loads((STATE / 'water-result.json').read_text())
        ui_path = PROJECT / 'Saved/ui-result.json'
        ui_data = json.loads(ui_path.read_text())
        assert water['passed'] and water['source'] == C['source']
        assert ui_data and ui_path.stat().st_mtime_ns >= int(__import__('os').environ['LUNDEN_2544_TEST_START_NS'])
        editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
        assert editor.get_game_world() is None, 'UI/water PIE must be completely ended'
        result['prerequisites'] = {'waterPassed': True, 'freshUiResult': str(ui_path), 'gameWorldAbsent': True,
                                   'finalUiAndWaterAutomationSuccess': 'Required separately by outer report'}
        persist()
        sys.path[:0] = [str(SOURCE / 'tools/unreal-engine/tests'),
                        str(SOURCE / 'tools/unreal-engine/python'), str(PREP)]
        # Exact early binding prevents Pilot imports caching a different screenshot helper.
        screenshot = bind_module('screenshot_level', SNAPSHOT / 'tools/unreal-engine/python/screenshot_level.py',
                                 C['screenshotLevelSha256'])
        pilot_path = PREP / 'pilot_guard.py'
        pilot = bind_module('pilot_guard_2544', pilot_path, C['pilotGuardSha256'])
        result['phases'].append({'name': 'Pilot-only', 'startedMonotonic': time.monotonic()})
        persist()
        result['pilot'] = pilot.run(SOURCE, STATE / 'pilot-guard-2542.json', C['source'])
        result['phases'][-1]['finishedMonotonic'] = time.monotonic()
        assert editor.get_game_world() is None
        # All prior UWorld references are finished/discarded. The ordinary capture owns its next map.
        sys.path[:0] = [str(SNAPSHOT / 'tools/unreal-engine/tests'), str(SNAPSHOT / 'tools/unreal-engine/python')]
        bind_module('parasol_control', SNAPSHOT / 'tools/unreal-engine/python/parasol_control.py', C['parasolControlSha256'])
        bind_module('capture_parasol', SNAPSHOT / 'tools/unreal-engine/tests/capture_parasol.py', C['captureParasolSha256'])
        observer = bind_module('render_observer_2544', Path(C['observerModulePath']), C['observerSha256'])
        capture_path = SNAPSHOT / 'tools/unreal-engine/tests/capture_lighting.py'
        image_dir = Path(C['imageDir'])
        assert not image_dir.exists(), 'Never overwrite an earlier image attempt'
        image_dir.mkdir()
        result['phases'].append({'name': 'ordinary-Nanite-preparation-and-three-patio-images',
                                 'startedMonotonic': time.monotonic()})
        persist()
        with observer.observe_render_spawn(screenshot, SNAPSHOT / 'tools/unreal-engine/python/screenshot_level.py',
                                           C['screenshotLevelSha256'], STATE / 'render-observation.jsonl', C['expectedNames']):
            sys.argv = [str(capture_path), C['scene'], str(image_dir), '--exposure=game']
            runpy.run_path(str(capture_path), run_name='__main__')
        result['phases'][-1]['finishedMonotonic'] = time.monotonic()
        reader = bind_module('capture_acceptance_2544', PREP / 'accept_capture.py', C['acceptanceSha256'])
        metadata = reader.accept_capture(SNAPSHOT, PROJECT / 'Import/measurements.json', C['scene'], image_dir,
                                         editor.get_editor_world())
        (STATE / 'capture-metadata-2543.json').write_text(json.dumps(metadata, indent=2) + '\n')
        assert metadata['metadataPassed'], metadata
        result['completed'] = True
        persist()
        u.log('LUNDEN_2544_POST_UI_CAPTURE_OK')
        yield
    except BaseException as error:
        result['error'] = repr(error)
        raise
    finally:
        # Pilot helper and ordinary capture each own their exact map-discard finally.
        # This final scope restores only our Python argv/path, never another UWorld or generic module cache.
        sys.path[:] = old_path
        sys.argv = old_argv
        result['seconds'] = time.monotonic() - started
        persist()
