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
                  TextureRead(texture=Texture(name='T_PatioAOData')),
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

    def test_f32_ao_data_texture_check_and_exr_roundtrip(self):
        import struct
        sys.path.insert(0, str(PYTHON))
        import patio_glass_geometry as geom
        # Minimal synthetic wall + contact matching the exported contract
        wall = {
            'vertices': [[1.0, 0.0, 0.0], [1.0, 2.0, 0.0], [1.0, 0.0, 3.0]],
            'distances': [[0.0, 2.0, 0.1, 0.2], [2.0, 0.0, 0.3, 0.4], [0.5, 1.5, 0.6, 0.7]],
            'coefficients': {'floor': [0.3, 0.4], 'ceil': [0.2, 0.5], 'corner': [0.25, 0.35]},
        }
        contact = {
            'world': [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -1.25, 0.02, 11.5, 1],
            'half': [0.5, 0.4], 'soft': 0.08, 'radius': 0.1, 'strength': 0.35,
        }
        data = {'walls': [wall], 'contacts': [contact]}
        layout = geom.ao_data_layout(data)
        self.assertEqual(layout['width'], geom.AO_DATA_WIDTH)
        self.assertEqual(layout['height'], 1)
        self.assertEqual(len(layout['texels']), 2 + 5 + 3)

        ns_exr = {'struct': struct}
        functions('patio_glass_material.py', {'_exr_rgba', 'exr_rgba32f'}, ns_exr)
        exr = ns_exr['exr_rgba32f'](layout['raw'], layout['width'], layout['height'])
        self.assertTrue(exr.startswith(struct.pack('<2I', 20000630, 2)))
        # Decode scanline 0 and verify exact float32 bit preservation (including negative coords)
        pos = 8
        while exr[pos] != 0:
            name_end = exr.index(0, pos)
            kind_end = exr.index(0, name_end + 1)
            size = struct.unpack_from('<I', exr, kind_end + 1)[0]
            pos = kind_end + 5 + size
        pos += 1
        offset, = struct.unpack_from('<Q', exr, pos)
        row_y, row_size = struct.unpack_from('<2i', exr, offset)
        self.assertEqual((row_y, row_size), (0, layout['width'] * 16))
        base = offset + 8
        w = layout['width']
        planes = [struct.unpack_from(f'<{w}f', exr, base + k * w * 4) for k in range(4)]
        for idx, want in enumerate(layout['texels']):
            got = (planes[3][idx], planes[2][idx], planes[1][idx], planes[0][idx])
            self.assertEqual(got, struct.unpack('<4f', struct.pack('<4f', *want)))

        # Verify shader emits AoData.Load and zero static const arrays (avoids SM5 FXC X4600)
        hlsl = geom.wall_code(*layout['walls'][0]) + geom.contacts_code(layout['contact_base'], layout['contact_count'])
        self.assertNotIn('static const', hlsl)
        self.assertIn('AoData.Load(', hlsl)

        # Verify f32 check_only enforces TC_HDR_F32 / TF_NEAREST / never_stream without importing
        props = dict(compression_settings='hdr_f32', srgb=False, mip_gen_settings='none',
                     filter='nearest', address_x='clamp', address_y='clamp', never_stream=True)
        current = Texture(**props)
        state = {'asset': current, 'stamp': hashlib.sha256(exr).hexdigest()}
        assets = types.SimpleNamespace(does_asset_exist=lambda path: state['asset'] is not None,
                                      load_asset=lambda path: state['asset'], get_metadata_tag=lambda *a: state['stamp'])
        u = types.SimpleNamespace(Texture2D=Texture,
                                  TextureCompressionSettings=types.SimpleNamespace(TC_HDR_F32='hdr_f32'),
                                  TextureMipGenSettings=types.SimpleNamespace(TMGS_NO_MIPMAPS='none'),
                                  TextureFilter=types.SimpleNamespace(TF_NEAREST='nearest'),
                                  TextureAddress=types.SimpleNamespace(TA_CLAMP='clamp'))
        ns = dict(u=u, ASSETS=assets, FOLDER='/Game/Lunden/Generated/PatioGlass', STAMP='stamp', sha256=hashlib.sha256)
        functions('patio_glass_material.py', {'texture'}, ns)
        self.assertIs(ns['texture']('T_PatioAOData', exr, f32=True, dimensions=(w, 1), check_only=True), current)
        current.values['never_stream'] = False
        with self.assertRaisesRegex(RuntimeError, 'Missing or stale generated patio texture'):
            ns['texture']('T_PatioAOData', exr, f32=True, dimensions=(w, 1), check_only=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
