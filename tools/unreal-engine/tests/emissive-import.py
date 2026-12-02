"""#2460: source radiance conversion, including real beer RGB and bad/stale data rejection."""
from pathlib import Path
import math
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'python'))
from emissive_import import values, display_gain

# Independently retained linear glTF/Interchange colour from the #2460 source probe.
raw_beer = (0.1441284709, 0.0423114106, 0.0015176349)
beer = values({'beer': {'emissive': '#6a3a05', 'emissiveIntensity': .25}})['beer']
assert all(math.isclose(a, b * .25 * display_gain(), abs_tol=1e-8) for a, b in zip(beer, raw_beer)), beer
# Unit-strength white is brighter at the native locked exposure; the small lamp's idle .04 is dimmer.
a = values({'idle': {'emissive': '#ffffff', 'emissiveIntensity': .04},
            'lit': {'emissive': '#ffffff', 'emissiveIntensity': .9},
            'off': {'emissive': '#ffffff', 'emissiveIntensity': 0}})
assert a['off'] == (0, 0, 0)
assert all(math.isclose(lit / idle, 22.5) for lit, idle in zip(a['lit'], a['idle']))
assert a['idle'][0] < 1 < a['lit'][0]
assert values({'curtain': {'emissive': None}, 'plain': {}, 'label': {'unlit': True, 'emissive': '#ffffff'}}) == {}
for intensity in (None, float('nan'), float('inf'), -1, True, '0.25'):
    try:
        values({'bad': {'emissive': '#ffffff', 'emissiveIntensity': intensity}})
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted missing/nonfinite/malformed source strength: ' + repr(intensity))
print('Source emissive: actual beer RGB, idle/lit/off radiance and malformed/stale data rejection PASS')

# Execute the real importer iterator without Unreal startup. Unknown native suffixes
# must fail instead of allowing an empty apply/check pass against a nonempty GLB.
import ast
import types
source = Path(__file__).resolve().parents[1] / 'python/import_world.py'
tree = ast.parse(source.read_text())
tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'emissive_instances']
class Instance:
    def __init__(self, name): self.name = name
    def get_name(self): return self.name
    def get_path_name(self): return '/Game/Lunden/Generated/l1007/Materials/' + self.name
slots = []
scope = {'unreal': types.SimpleNamespace(MaterialInstanceConstant=Instance),
         'GENERATED_ROOT': '/Game/Lunden/Generated',
         'glb_json': lambda _: {'materials': [{'name': 'shade'}, {'name': 'beer'}]},
         'zone_meshes': lambda _: [('actor', types.SimpleNamespace(static_materials=slots))]}
exec(compile(tree, str(source), 'exec'), scope)
iterate = lambda: list(scope['emissive_instances']('l1007', {'shade': (1, 1, 1), 'beer': beer}, 'l1007.glb'))
for names in ([], ['shade_2', 'beer'], ['shade']):
    slots[:] = [types.SimpleNamespace(material_interface=Instance(name)) for name in names]
    try: iterate()
    except RuntimeError as error: assert 'keys missing' in str(error)
    else: raise AssertionError('Accepted missing native emissive keys: ' + repr(names))
slots[:] = [types.SimpleNamespace(material_interface=Instance(name)) for name in ('shade', 'beer', 'beer')]
assert len(iterate()) == 2
print('Real importer rejects zero/missing/suffixed GLB keys and deduplicates shared instances PASS')
