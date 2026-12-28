"""#2461: continuous source Worley colour on the imported hedge's original leaf UVs.

The former mirrored two-tile bake repeated every1.92m on patio hedges. Keep the
source leaf atlas and evaluate the source rule at unbounded UVs instead. As in the
old bake this is the side reference (low=up=0); normal relief/stems are not added.
No tint, PBR parameter, geometry or exposure calibration changes.
#2784: the patio hedge (src/world.js M.hedge, registerSnow(M.hedge, SEASON.snow.hedge)) turns SEASON.snow.hedge as a whole
while snow lies (MPC_LundenVegetation.SnowLies), the web's whole-material switch; the boxwood keeps its own caps.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import struct

DIR = '/Game/Lunden/Generated/HedgeMaterials'
KEY = re.compile(r'^std_(78a64b_r95|48733c_r92)_m0_vc_tex$')
SOURCE_TAG = 'Lunden.HedgeOriginal'
SIGNATURE_TAG = 'Lunden.HedgeSignature'
SNOW_KEY = re.compile(r'^std_78a64b_r95_m0_vc_tex$')  # #2784: the patio hedge (src/patio.js patioHedgeMaterial, M.hedge)
SNOW_COLLECTION = '/Game/Lunden/Seasons/MPC_LundenVegetation'


def snow_colour():
    """SEASON.snow.hedge as linear RGB (tools/unreal-engine/snow-params.json `hedge`)."""
    text = json.loads((Path(__file__).resolve().parents[1] / 'snow-params.json').read_text(encoding='utf-8'))['hedge']
    out = []
    for i in (1, 3, 5):
        c = int(text[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def entries(materials):
    result = {}
    for key, material in materials.items():
        if not KEY.fullmatch(key) and 'hedgeClump' not in material:
            continue
        profile = material.get('hedgeClump')
        validate(profile)
        result[key] = {**profile, 'snow': snow_colour()} if SNOW_KEY.fullmatch(key) else profile
    return result


def validate(profile):
    if not isinstance(profile, dict) or profile.get('source') != 'src/hedgeclump.js#CLUMP_COLOR' or profile.get('reference') != 'side':
        raise ValueError('Missing source hedgeClump profile: re-export before importing #2461')
    for name in ('uvScale', 'mean', 'jitter', 'edge', 'creviceDark', 'dome'):
        value = profile.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError('Invalid hedge clump coefficient: ' + name)
    for name in ('fade', 'aa'):
        values = profile.get(name)
        if (not isinstance(values, list) or len(values) != 2 or any(isinstance(v, bool) or not isinstance(v, (int,float))
                or not math.isfinite(v) for v in values) or not 0 <= values[0] < values[1]):
            raise ValueError('Invalid hedge clump range: ' + name)
    return profile


def signature(data):
    """Importer stamp follows the helper and all exported source coefficients, including check-only runs."""
    return hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n', b'\n')
                          + json.dumps(data, sort_keys=True).encode()).hexdigest()


def import_signature(data):
    """Cross-language stamp: normalised helper plus exact exported float64 coefficients."""
    helper = Path(__file__).read_bytes().replace(b'\r\n', b'\n')
    digest = hashlib.sha256(b'hedgeImport-v1\0' + hashlib.sha256(helper).digest())
    for key, profile in sorted(data.items()):
        validate(profile)
        for value in (key, profile['source'], profile['reference']):
            digest.update(value.encode('utf-8') + b'\0')
        numbers = [profile[name] for name in ('uvScale','mean','jitter','edge','creviceDark','dome')]
        numbers += profile['fade'] + profile['aa']
        digest.update(struct.pack('>10d', *numbers))
    return digest.hexdigest()


def expected_keys(glb, data):
    """Exact exported material names, including the texture suffix, actually used by this zone."""
    result = set()
    materials = glb.get('materials', [])
    for node in glb.get('nodes', []):
        if 'mesh' not in node:
            continue
        for primitive in glb['meshes'][node['mesh']]['primitives']:
            if 'material' not in primitive:
                continue
            key = materials[primitive['material']].get('name', '')
            if key in data or KEY.fullmatch(key):
                if key not in data:
                    raise RuntimeError('GLB hedge has no source profile: ' + key)
                result.add(key)
    return result


def require_coverage(zone, expected, actual):
    """A renamed/replaced/suffixed native material must fail rather than report zero successes."""
    expected, actual = set(expected), set(actual)
    if expected != actual:
        raise RuntimeError(f'{zone}: hedge material coverage differs; expected {sorted(expected)}, '
                           f'actual {sorted(actual)}, missing {sorted(expected-actual)}, '
                           f'unexpected {sorted(actual-expected)}')


def shader(profile):
    validate(profile)
    n = lambda value: format(float(value), '.17g')
    # Hoskins hash is transcribed from hcHash, not a sin hash or fitted texture.
    return f'''// #2461 src/hedgeclump.js CLUMP_COLOR, side reference low=up=0.
float2 q = UV * {n(profile['uvScale'])};
float2 cell = floor(q), fq = q - cell;
float d1 = 8.0, d2 = 8.0;
[unroll] for (int y = -1; y <= 1; ++y) {{
    [unroll] for (int x = -1; x <= 1; ++x) {{
        float2 g = float2(x, y), i = cell + g;
        float3 p = frac(float3(i.x, i.y, i.x) * float3(.1031, .1030, .0973));
        float h = p.x * (p.y + 33.33) + p.y * (p.z + 33.33) + p.z * (p.x + 33.33);
        p += h;
        float2 random = frac(float2((p.x + p.x) * p.z, (p.x + p.y) * p.y));
        float2 r = g + random * {n(profile['jitter'])} + {n((1-profile['jitter'])/2)} - fq;
        float d = dot(r,r);
        if (d < d1) {{ d2 = d1; d1 = d; }} else if (d < d2) d2 = d;
    }}
}}
float2 w = sqrt(float2(d1,d2));
float ridge = smoothstep(0.0, {n(profile['edge'])}, w.y-w.x);
float dome = 1.0-min(1.0,w.x);
float k = ({n(profile['creviceDark'])} + (1.0-{n(profile['creviceDark'])})*ridge)
        * (1.0+{n(profile['dome'])}*(dome-.5));
float2 fw = abs(ddx(q)) + abs(ddy(q));
float amp = (1.0-smoothstep({n(profile['fade'][0])},{n(profile['fade'][1])},distance(CameraWS,PositionWS)*.01))
          * (1.0-smoothstep({n(profile['aa'][0])},{n(profile['aa'][1])},max(fw.x,fw.y)));
return {"lerp(" if profile.get('snow') else ""}Colour * lerp(1.0,k/{n(profile['mean'])},amp){snow_tail(profile)};'''


def snow_tail(profile):
    """#2784: `, snow, SnowLies)` closing the whole-material snow lerp of a hedge with a snow colour, else nothing."""
    snow = profile.get('snow')
    return f", float3({', '.join(format(float(c), '.17g') for c in snow)}), SnowLies)" if snow else ""


def graph_ok(material, profile):
    import unreal as u
    edit = u.MaterialEditingLibrary
    node = edit.get_material_property_input_node(material, u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(node, u.MaterialExpressionCustom) or node.get_editor_property('code') != shader(profile):
        return False
    names = {str(pin.get_editor_property('input_name')) for pin in node.get_editor_property('inputs')}
    want = {'Colour','UV','CameraWS','PositionWS'} | ({'SnowLies'} if profile.get('snow') else set())
    return names == want and len(edit.get_inputs_for_material_expression(material,node)) == len(want)


def copied_parent(parent, profile, check_only=False):
    """Copy the complete original instance chain, preserving inherited switches/PBR and overrides."""
    import unreal as u
    assets, edit = u.EditorAssetLibrary, u.MaterialEditingLibrary
    original_path = assets.get_metadata_tag(parent,SOURCE_TAG) or parent.get_path_name()
    original = assets.load_asset(original_path)
    if not original:
        raise RuntimeError('Missing original hedge parent: ' + original_path)
    sig = signature(profile) + '/' + u.SystemLibrary.get_engine_version()
    token = hashlib.sha256((sig + original_path).encode()).hexdigest()[:16]
    path = DIR + '/' + ('M_' if isinstance(original,u.Material) else 'MI_') + token
    current = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if current:
        if assets.get_metadata_tag(current,SIGNATURE_TAG) != sig or assets.get_metadata_tag(current,SOURCE_TAG) != original_path:
            raise RuntimeError('Generated hedge parent provenance differs: ' + path)
        if isinstance(current,u.Material):
            if not graph_ok(current,profile):
                raise RuntimeError('Generated hedge colour graph missing or changed: ' + path)
        else:
            expected_parent = copied_parent(original.get_editor_property('parent'),profile,True)
            if current.get_editor_property('parent') != expected_parent:
                raise RuntimeError('Generated hedge instance chain differs: ' + path)
        return current
    if check_only:
        raise RuntimeError('Missing generated continuous hedge parent: ' + path)
    if isinstance(original,u.MaterialInstanceConstant):
        new_parent = copied_parent(original.get_editor_property('parent'),profile)
    elif isinstance(original,u.Material):
        if not original_path.startswith('/InterchangeAssets/gltf/'):
            raise RuntimeError('Unsupported hedge source master: ' + original_path)
    else:
        raise RuntimeError('Unsupported hedge parent: ' + original_path)
    folder,name = path.rsplit('/',1)
    current = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(name,folder,original)
    if not current:
        raise RuntimeError('Cannot copy hedge parent: ' + original_path)
    if isinstance(original,u.MaterialInstanceConstant):
        edit.set_material_instance_parent(current,new_parent)
        edit.update_material_instance(current)
    else:
        prop = u.MaterialProperty.MP_BASE_COLOR
        colour = edit.get_material_property_input_node(current,prop)
        output = edit.get_material_property_input_node_output_name(current,prop)
        if not colour:
            raise RuntimeError('Original glTF hedge has no BaseColor expression')
        nodes = {'Colour':colour,
                 'UV':edit.create_material_expression(current,u.MaterialExpressionTextureCoordinate,0,500),
                 'CameraWS':edit.create_material_expression(current,u.MaterialExpressionCameraPositionWS,0,650),
                 'PositionWS':edit.create_material_expression(current,u.MaterialExpressionWorldPosition,0,800)}
        if profile.get('snow'):  # #2784
            lies = edit.create_material_expression(current,u.MaterialExpressionCollectionParameter,0,950)
            lies.set_editor_property('collection',assets.load_asset(SNOW_COLLECTION))
            lies.set_editor_property('parameter_name','SnowLies')
            nodes['SnowLies'] = lies
        custom = edit.create_material_expression(current,u.MaterialExpressionCustom,400,0)
        pins=[]
        for name in nodes:
            pin=u.CustomInput();pin.set_editor_property('input_name',name);pins.append(pin)
        custom.set_editor_property('inputs',pins)
        custom.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
        custom.set_editor_property('description','Continuous source hedge clumps (#2461)')
        custom.set_editor_property('code',shader(profile))
        if not all(edit.connect_material_expressions(value,output if name=='Colour' else '',custom,name) for name,value in nodes.items()):
            raise RuntimeError('Cannot connect continuous hedge shader inputs')
        if not edit.connect_material_property(custom,'',prop):
            raise RuntimeError('Cannot connect continuous hedge BaseColor')
        edit.set_base_material_usage(current,u.MaterialUsage.MATUSAGE_NANITE,True)
        edit.recompile_material(current)
        if not graph_ok(current,profile):
            raise RuntimeError('Continuous hedge graph did not retain its inputs')
    assets.set_metadata_tag(current,SOURCE_TAG,original_path)
    assets.set_metadata_tag(current,SIGNATURE_TAG,sig)
    if not assets.save_loaded_asset(current,only_if_is_dirty=False):
        raise RuntimeError('Cannot save generated hedge parent: ' + path)
    return current


def process(zone, data, glb_path, check_only=False):
    import unreal as u
    from import_world import zone_meshes, glb_json
    assets, edit = u.EditorAssetLibrary,u.MaterialEditingLibrary
    expected = expected_keys(glb_json(glb_path), data)
    targets = {}
    available = set()
    for _,mesh in zone_meshes(zone):
        for slot in mesh.static_materials:
            mi=slot.material_interface
            if mi:
                available.add(mi.get_name())
            if not mi or mi.get_name() not in data:
                continue
            if not isinstance(mi,u.MaterialInstanceConstant) or not mi.get_path_name().startswith('/Game/Lunden/Generated/'+zone+'/'):
                raise RuntimeError('A custom material replaced the imported hedge: '+mi.get_path_name())
            targets[mi.get_path_name()] = mi
    # Check before mutation, including a GLB target for which no native name matched.
    try:
        require_coverage(zone, expected, (mi.get_name() for mi in targets.values()))
    except RuntimeError as err:
        raise RuntimeError(f'{err}; native slot names={sorted(available)}') from err
    for mi in targets.values():
        profile=data[mi.get_name()]
        parent=mi.get_editor_property('parent')
        target=copied_parent(parent,profile,check_only)
        if check_only:
            if parent != target:
                raise RuntimeError('Imported hedge lacks continuous source shader: '+mi.get_path_name())
        elif parent != target:
            # Preserve the imported instance itself and every local parameter. The
            # generated chain copies all inherited switches, textures and overrides.
            edit.set_material_instance_parent(mi,target)
            edit.update_material_instance(mi)
    u.log(f'LUNDEN_HEDGE_CLUMP zone {zone}: {len(targets)} continuous source instances; '
          f'keys={sorted(expected)}; check={check_only}')
    return set(targets)
