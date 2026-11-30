"""Three focused CPU contracts, using real generated presets and unchanged Pilot methods; no Unreal launch."""
import ast
import hashlib
import json
from pathlib import Path
import tempfile
import time
import types
import unittest

STATE = Path(__file__).resolve().parent
C = json.loads((STATE / 'config.json').read_text())
SOURCE = Path(C['sourceRoot'])


def definitions(path, names, namespace):
    tree = ast.parse(path.read_text())
    tree.body = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    assert {node.name for node in tree.body} == names
    exec(compile(tree, str(path), 'exec'), namespace)
    return namespace


helper = definitions(STATE / 'preparation/pilot_guard.py', {'validated_scene', 'run'},
                     dict(Path=Path, hashlib=hashlib, json=json, math=__import__('math')))


class PilotContract(unittest.TestCase):
    def test_real_generated_presets_flow_through_actual_pilot_methods(self):
        scene = helper['validated_scene'](SOURCE, C['pilotScene'], C['pilotSceneSha256'], C['pilotSceneInputs'])
        for name in ('day', 'evening'):
            with self.subTest(preset=name):
                calls = []
                class Component:
                    def set_editor_property(self, key, value): calls.append(('componentProperty', key, value))
                    def set_intensity(self, value): calls.append(('intensity', value))
                    def set_visibility(self, value): calls.append(('visible', value))
                    def recapture_sky(self): calls.append(('recapture',))
                class Actor:
                    def __init__(self, label):
                        self.label = label; self.light_component = Component(); self.point_light_component = Component(); self.settings = Component()
                    def get_actor_label(self): return 'Lunden Pilot ' + self.label
                    def set_actor_rotation(self, value, sweep): calls.append(('rotation', value, sweep))
                unreal = types.SimpleNamespace(Rotator=lambda **kwargs: kwargs)
                pilot = types.SimpleNamespace(LABEL='Lunden Pilot ')
                pilot.set_time = definitions(SOURCE / 'tools/unreal-engine/python/capture_pilot.py', {'set_time'}, {'unreal': unreal})['set_time']
                rig_type = definitions(SOURCE / 'tools/unreal-engine/tests/capture_light.py', {'PilotRig'}, {'capture_pilot': pilot})['PilotRig']
                rig = rig_type([Actor(label) for label in ('Sun', 'Sky', 'Ambient', 'Lamp test')])
                preset = scene['lighting'][name]
                rig.use(name, preset)
                self.assertIn(('rotation', {'roll': 0, 'pitch': preset['sunPitch'], 'yaw': preset['sunYaw']}, False), calls)
                self.assertIn(('visible', preset['lampsOn']), calls)
                self.assertIn(('intensity', .25 if preset['lampsOn'] else 8.0), calls)
                self.assertIn(('intensity', .06 if preset['lampsOn'] else .8), calls)
                self.assertIn(('componentProperty', 'ambient_cubemap_intensity', .015 if preset['lampsOn'] else .25), calls)
                self.assertEqual(calls.count(('recapture',)), 1)

    def assert_rejected_before_map_load(self, lighting):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory); scene = p / 'scene.json'; scene.write_text(json.dumps({'lighting': lighting}))
            map_loads = []
            helper['u'] = types.SimpleNamespace(EditorLoadingAndSavingUtils=types.SimpleNamespace(load_map=lambda path: map_loads.append(path)))
            with self.assertRaises((KeyError, AssertionError)):
                helper['run'](SOURCE, p / 'never-created.json', C['source'], scene, hashlib.sha256(scene.read_bytes()).hexdigest(), {})
            self.assertEqual(map_loads, [])
            self.assertFalse((p / 'never-created.json').exists())

    def test_map_light_views_are_rejected_before_world_load(self):
        views = json.loads((SOURCE / 'unreal/Lunden/Tests/views.json').read_text())
        self.assert_rejected_before_map_load(views['lighting'])

    def test_invalid_angles_and_non_bool_lamps_are_rejected_before_world_load(self):
        actual = json.loads(Path(C['pilotScene']).read_text())['lighting']
        for field, value in [('sunPitch', float('nan')), ('sunYaw', float('inf')), ('sunPitch', True), ('lampsOn', 1)]:
            with self.subTest(field=field, value=value):
                lighting = json.loads(json.dumps(actual)); lighting['evening'][field] = value
                self.assert_rejected_before_map_load(lighting)


if __name__ == '__main__':
    began = time.monotonic()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PilotContract))
    (STATE / 'pilot-cpu-result.json').write_text(json.dumps({'passed': result.wasSuccessful(), 'testsRun': result.testsRun,
        'failures': len(result.failures), 'errors': len(result.errors), 'seconds': time.monotonic() - began,
        'source': C['source'], 'pilotSceneSha256': C['pilotSceneSha256'],
        'scope': 'Actual generated presets through AST-extracted unchanged PilotRig.use and capture_pilot.set_time with recording CPU objects; wrong MapLight and invalid values rejected by private run before map load. No editor/process/native control.'}, indent=2) + '\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
