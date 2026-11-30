"""CPU contracts for #2548; run with python3, no Unreal/editor or asset writes."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

PYTHON = Path(__file__).resolve().parents[1] / 'python'


def functions(filename, names, namespace):
    tree = ast.parse((PYTHON / filename).read_bytes())
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    exec(compile(tree, filename, 'exec'), namespace)
    return namespace


class Properties:
    def __init__(self, **values):
        self.values = values

    def get_editor_property(self, name):
        return self.values[name]


class Texture(Properties):
    def get_name(self):
        return self.values['name']


class Collection:
    def __init__(self, path):
        self.path = path

    def get_path_name(self):
        return self.path


class CollectionRead(Properties):
    pass


class TextureRead(Properties):
    pass


class BootstrapContracts(unittest.TestCase):
    def test_controller_cache_depends_on_actual_collection(self):
        stamps = []

        def remember_stamp(data):
            digest = hashlib.sha256(data)
            stamps.append(digest.hexdigest())
            return digest

        blueprint = types.SimpleNamespace(generated_class=lambda: 'saved controller')
        factory = types.SimpleNamespace(set_editor_property=lambda *args: None)
        assets = types.SimpleNamespace(get_metadata_tag=lambda *args: stamps[-1])
        ns = dict(u=types.SimpleNamespace(BlueprintFactory=lambda: factory, Actor=object, Blueprint=object),
                  CONTROLLER='controller', asset=lambda *args: blueprint,
                  ASSETS=assets, material=types.SimpleNamespace(STAMP='stamp'),
                  json=json, Path=Path, sha256=remember_stamp, __file__=PYTHON/'patio_glass_runtime.py')
        functions('patio_glass_runtime.py', {'controller'}, ns)
        points = [(1, None, [types.SimpleNamespace(x=1, y=2, z=3)])]
        old = Collection('/Game/Lunden/Generated/PatioGlass/MPC_PatioGlass.MPC_PatioGlass')
        new = Collection('/Game/Lunden/Lighting/MPC_LundenPatioGlass.MPC_LundenPatioGlass')
        for collection in (old, new, new):
            self.assertEqual(ns['controller'](points, collection), 'saved controller')
        self.assertNotEqual(stamps[0], stamps[1])
        self.assertEqual(stamps[1], stamps[2])

    def test_prepare_precedes_first_authored_dependency_in_both_entrypoints(self):
        class FirstAuthoredBoundary(Exception):
            pass
        for check in (False, True):
            with self.subTest(check=check), tempfile.TemporaryDirectory() as tmp:
                events = []
                material = types.SimpleNamespace(prepare_textures=lambda site, **kwargs: events.append(('prepare', kwargs)))
                def boundary(*args):
                    events.append(('authored-dependency', args))
                    raise FirstAuthoredBoundary()
                values = {'site': {'patioGlass': {}}}
                ns = dict(PROJECT=Path(tmp), load_measurements=lambda path: values,
                          spec_of=lambda m: {'lamps': []}, spec_hash=lambda spec: 'signature',
                          patio_glass_geometry=types.SimpleNamespace(movable_ids=lambda m: set()),
                          patio_glass_material=material, ASSETS=types.SimpleNamespace(does_asset_exist=boundary),
                          neutral_tonemap=types.SimpleNamespace(MATERIAL='tone'),
                          build_window_light=types.SimpleNamespace(PATH='window'),
                          **{k:k for k in ('SKY','LAMP','MPC','PRECIP','CLOUDS','AMBIENT_CUBE')})
                functions('build_lighting.py', {'main'}, ns)
                with self.assertRaises(FirstAuthoredBoundary):
                    ns['main'](['--check'] if check else [])
                self.assertEqual([x[0] for x in events], ['prepare','authored-dependency'])
                self.assertEqual(events[0][1], {'check_only':check})
                events.clear()
                (Path(tmp)/'measurements.json').write_text(json.dumps(values))
                ns = dict(json=json, os=__import__('os'), read_manifest=lambda path:{},
                          material_map=boundary, patio_glass_material=material)
                functions('import_world.py', {'main'}, ns)
                with self.assertRaises(FirstAuthoredBoundary):
                    ns['main']([tmp] + (['--check'] if check else []))
                self.assertEqual([x[0] for x in events], ['prepare','authored-dependency'])
                self.assertEqual(events[0][1], {'check_only':check})

    def test_texture_check_rejects_cold_or_stale_without_import_or_save(self):
        target = '/Game/Lunden/Generated/PatioGlass/T_PaintedCubeUV'
        data = b'source atlas bytes'
        props = dict(compression_settings='hdr',srgb=False,mip_gen_settings='none',filter='linear',address_x='clamp',address_y='clamp')
        current = Texture(**props)
        state = {'asset':None,'stamp':hashlib.sha256(data).hexdigest()}
        assets = types.SimpleNamespace(does_asset_exist=lambda path: state['asset'] is not None,
                                      load_asset=lambda path: state['asset'], get_metadata_tag=lambda *args:state['stamp'])
        u = types.SimpleNamespace(Texture2D=Texture,TextureCompressionSettings=types.SimpleNamespace(TC_HDR='hdr',TC_VECTOR_DISPLACEMENTMAP='vector'),
                                  TextureMipGenSettings=types.SimpleNamespace(TMGS_NO_MIPMAPS='none'),
                                  TextureFilter=types.SimpleNamespace(TF_BILINEAR='linear'),TextureAddress=types.SimpleNamespace(TA_CLAMP='clamp'))
        ns = dict(u=u,ASSETS=assets,FOLDER=target.rsplit('/',1)[0],STAMP='stamp',sha256=hashlib.sha256)
        functions('patio_glass_material.py', {'texture'}, ns)
        with self.assertRaisesRegex(RuntimeError,'Missing or stale generated patio texture'):
            ns['texture']('T_PaintedCubeUV',data,hdr=True,check_only=True)
        state['asset'] = current
        self.assertIs(ns['texture']('T_PaintedCubeUV',data,hdr=True,check_only=True),current)
        state['stamp'] = 'stale'
        with self.assertRaisesRegex(RuntimeError,'Missing or stale generated patio texture'):
            ns['texture']('T_PaintedCubeUV',data,hdr=True,check_only=True)
        self.assertEqual(current.values,props)
        # Import/path/save APIs were deliberately unavailable: all check paths returned or failed before them.

    def test_saved_graph_requires_versioned_collection_and_resolved_complete_inputs(self):
        class Material:
            pass
        class Custom(Properties):
            pass
        collection = '/Game/Lunden/Lighting/MPC_LundenPatioGlass'
        weather = '/Game/Lunden/Lighting/MPC_LundenWeather'
        node = Custom(code='source shader')
        inputs = [CollectionRead(collection=Collection(collection),parameter_name='Enabled'),
                  CollectionRead(collection=Collection(weather),parameter_name='Daylight'),
                  TextureRead(texture=Texture(name='T_PaintedCubeUV')),
                  TextureRead(texture=Texture(name='T_PatioAO0'))]
        guid_errors = []
        u = types.SimpleNamespace(Material=Material,MaterialExpressionCustom=Custom,
                                  MaterialExpressionCollectionParameter=CollectionRead,MaterialExpressionTextureObject=TextureRead,
                                  MaterialProperty=types.SimpleNamespace(MP_EMISSIVE_COLOR='emissive'),
                                  MaterialEditingLibrary=types.SimpleNamespace(get_material_property_input_node=lambda *a:node,
                                                                             get_inputs_for_material_expression=lambda *a:inputs))
        ns = dict(u=u,shader=lambda *a:'source shader',COLLECTION=collection,WEATHER=weather,ENABLED='Enabled',
                  BOX_FIELDS=('Center','X','Y','Z'),WEATHER_PARAMETERS=('Daylight',))
        functions('patio_glass_material.py', {'matches'}, ns)
        site={'patioGlass':{'panes':[],'planar':[{}]}}
        fake_ids=types.SimpleNamespace(unresolved=lambda material:list(guid_errors))
        with patch.dict(sys.modules,{'collection_ids':fake_ids}):
            self.assertTrue(ns['matches'](Material(),site,set()))
            inputs[0].values['collection']=Collection('/Game/Lunden/Generated/PatioGlass/MPC_PatioGlass')
            self.assertFalse(ns['matches'](Material(),site,set()))
            inputs[0].values['collection']=Collection(collection)
            guid_errors.append('Enabled parameter GUID is unresolved')
            self.assertFalse(ns['matches'](Material(),site,set()))
            guid_errors.clear()
            inputs[-1].values['texture']=None
            self.assertFalse(ns['matches'](Material(),site,set()))


if __name__ == '__main__':
    unittest.main(verbosity=2)
