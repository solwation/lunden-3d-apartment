"""Global diffuse hemisphere lighting and source-owned window daylight.

build() mutates only its named material graph in memory. Its caller owns asset locks,
transaction/save and the sky actor/MPC integration. No import-time main or asset writes.
Window correction applies to default-lit opaque receivers using exported visibility.
"""
import hashlib
import json
import math

import unreal as u

import collection_ids
import window_light

PATH = '/Game/Lunden/Lighting/M_LundenWindowDaylight'
CUBE = '/Game/Lunden/Lighting/T_LundenHemisphere'
STAMP = 'Lunden.WindowDaylight'
SCENES = {
    'Scene': 'PPI_POST_PROCESS_INPUT0', 'N': 'PPI_WORLD_NORMAL',
    'Diffuse': 'PPI_DIFFUSE_COLOR', 'MaterialAO': 'PPI_MATERIAL_AO',
    'ScreenAO': 'PPI_AMBIENT_OCCLUSION', 'ShadingModel': 'PPI_SHADING_MODEL_ID',
    'Specular': 'PPI_SPECULAR_COLOR', 'Roughness': 'PPI_ROUGHNESS',  # #2863
}
PARAMS = {
    'DayShare': 'Daylight', 'SkyStrength': 'WindowSkyStrength',
    'SunIntensity': 'WindowSunStrength', 'SunDirNative': 'SunDir',
    'AmbientFill': 'WindowAmbientFill',
    # #2751: the coverings' current cover, four per vector in window_light.covering_ids order
    **{f'Covers{i}': f'WindowCovers{i}' for i in range(window_light.COVER_SLOTS // 4)},
}
INPUTS = (*SCENES, 'WPos', 'Cam', 'Cube', *PARAMS)


def _colors(data):
    window_light.validate(data)
    colors = data.get('runtimeColors')
    if not isinstance(colors, dict) or colors.get('space') != 'linear-srgb':
        raise ValueError('Window daylight production material requires runtimeColors in linear-srgb')
    for name in ('skyDay', 'skyNight', 'sunLow', 'sunHigh', 'moon'):
        value = colors.get(name)
        if not isinstance(value, (list, tuple)) or len(value) != 3 or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0
                for v in value):
            raise ValueError('Window daylight requires finite nonnegative linear runtimeColors.' + name)
    return colors


def _float(value):
    text = format(float(value), '.17g')
    return text if '.' in text or 'e' in text.lower() else text + '.0'


def _rgb(value):
    return 'float3(' + ','.join(_float(v) for v in value) + ')'


# #2424: shared diffuse brightness calibration, measured with the rug, palm,
# hedge and railing gates. The replacement carries no environment specular.
DIFFUSE_GAIN = 1.12  # guess
# #2635: inside a window region the web keeps base_factor x its global irradiance and adds the windows' light, both
# through the same Lambert term and tone-mapping exposure. Measured from the player camera at 14:00 on a clear
# 15 October (docs/verification/2635/), in L1007, L1004 and L1201 alike: the kept share H x base already matches the
# web's by day (the earlier extra (DIFFUSE_GAIN - 1) x H on top of it left every indoor surface 1.20 x the web's base;
# the gain now fades in only towards dusk, where the region meets the global light), while
# window irradiance / pi reached the picture at 0.633 x the web's window light (10 lit crops, 0.60 ... 0.66), i.e. a
# gain of 1.58. WINDOW_GAIN 1.575 equals the web's clear-day exposure with the window term (1.5 x 1.05), which the
# window light passes through on the web, *guess*: an overcast day (exposure 1.0) is not measured.
WINDOW_GAIN = 1.575  # guess


# #2863, #2902, #2924: the game has no reflections (build_lighting.py Weather) and this pass lit the diffuse colour only,
# so a metal, which has almost none, stayed dark in a lit room: steel dark grey, copper brown, chrome black. A metal's
# reflection of an evenly lit room is its specular colour x the same light x the environment BRDF (Karis' fit for UE
# mobile). Only what exceeds a dielectric's 4 % counts, so painted, wooden and textile surfaces keep their calibration.
# More realistic than the web, where only the copper things have an environment map (#2952).
DIELECTRIC_F0 = 0.04
METAL_HLSL = '''
float3 metalF0 = max(Specular.rgb-''' + _float(DIELECTRIC_F0) + ''',0.0);
float metalNoV = saturate(dot(normal,normalize(Cam.xyz-WPos.xyz)));
float4 metalR = saturate(Roughness.r)*float4(-1.0,-0.0275,-0.572,0.022)+float4(1.0,0.0425,1.04,-0.04);
float metalA = min(metalR.x*metalR.x,exp2(-9.28*metalNoV))*metalR.x+metalR.y;
float3 metal = metalF0*(-1.04*metalA+metalR.z);
'''


def stair_diffuse(data):
    """Reduce only the night hemisphere contribution on the measured stair-side receivers."""
    stair = data.get("stairDiffuse")
    if stair is None:  # Older exports keep their original diffuse light.
        return ""
    x0, x1, face, y0, y1 = map(_float, stair["shaft"])
    floor, riser = _float(stair["floor"]), _float(stair["riser"])
    flights = []
    for lo_x, lo_z, hi_x, hi_z, first, last in stair["flights"]:
        lo = f"float2({_float(lo_x)},{_float(lo_z)})"
        hi = f"float2({_float(hi_x)},{_float(hi_z)})"
        flights.append(f"(all(stairP.xz >= {lo}) && all(stairP.xz <= {hi}) && tread >= {int(first)} && tread <= {int(last)})")
    in_flight = " ||\n         ".join(flights)
    return f'''
// L1007 #2480: match the actual stair-facing wall and top of each tread.
// The reverse wall face, risers, floor beyond the last step and direct light keep their normal lighting.
if (DayShare < 1.0 && ShadingModel.r <= 1.5) {{
    float3 stairP = float3(WPos.x,WPos.z,WPos.y)*0.01;
    if (normal.y > 0.9 && abs(stairP.z - {face}) < 0.006 &&
        stairP.x >= {x0} && stairP.x <= {x1} && stairP.y >= {y0} && stairP.y <= {y1}) {{
        H *= lerp(0.55,1.0,saturate(DayShare));
    }} else if (normal.z > 0.85) {{
        float tread = round((stairP.y - {floor}) / {riser});
        if (abs(stairP.y - ({floor} + tread*{riser})) < 0.006 &&
            ({in_flight})) {{
            H *= lerp(0.58,1.0,saturate(DayShare));
        }}
    }}
}}
'''


def code(data):
    """Keep the replacement and the window correction in one diffuse pass."""
    colors = _colors(data)
    covers = ', '.join(f'Covers{i // 4}.{"xyzw"[i % 4]}' for i in range(window_light.COVER_SLOTS))
    return window_light.hlsl(data, include_visits=True, live=True) + r'''
if (ShadingModel.r < 0.5) return Scene.rgb;
float3 normal = normalize(N.rgb);
uint width, height, mipCount;
Cube.GetDimensions(0,width,height,mipCount);
// SetupAmbientCubemapParameters: log2(surfaceWidth)+1-GDiffuseConvolveMipLevel(4).
float diffuseMip = log2((float)width)+1.0-4.0;
float3 H = TextureCubeSampleLevel(Cube,CubeSampler,normal,diffuseMip).rgb*AmbientFill;''' + stair_diffuse(data) + r'''
float3 baseDiffuse = H*ScreenAO.r;
float3 irradiance = baseDiffuse*''' + _float(DIFFUSE_GAIN) + r''';
WebWindowDaylight win;
// #2751: each home window's pass from its blinds' and curtains' current cover (src/windowlight.js windowPass)
float cov[''' + str(window_light.COVER_SLOTS) + '] = {' + covers + '''};
''' + window_light.live_pass_hlsl(data) + r'''
float3 p = float3(WPos.x,WPos.z,WPos.y)*0.01;
float3 camera = float3(Cam.x,Cam.z,Cam.y)*0.01;
// GBuffer default-lit ID is 1. Window visibility is already in its irradiance.
int2 windowSources = win.source_range(p,camera,DayShare);
if (ShadingModel.r <= 1.5 && windowSources.y > 0) {
    float3 nWeb = float3(normal.x,normal.z,normal.y);
    float3 sunDirWeb = float3(SunDirNative.x,SunDirNative.z,SunDirNative.y);
    float3 skyRgb = lerp(''' + _rgb(colors['skyNight']) + ',' + _rgb(colors['skyDay']) + r''',DayShare);
    float3 sunRgb = sunDirWeb.y < -0.02 ? ''' + _rgb(colors['moon']) + ' : lerp(' + _rgb(colors['sunLow']) + ',' + _rgb(colors['sunHigh']) + r''',smoothstep(0.05,0.4,sunDirWeb.y));
    float3 windowLight = win.region_irradiance(windowSources,p,nWeb,camera,SkyStrength,skyRgb,sunDirWeb,SunIntensity,sunRgb);
    // #2635: by full day the kept share without DIFFUSE_GAIN (fading back to the global light's gain and screen AO as
    // the base factor returns to 1 at dusk, so the region still switches on without a step), the window light at WINDOW_GAIN.
    float3 kept = H*win.base_factor(DayShare)*win.tint(DayShare)*lerp(''' + _float(DIFFUSE_GAIN) + r'''*ScreenAO.r,1.0,saturate(DayShare));
    irradiance = kept+windowLight*''' + _float(WINDOW_GAIN / math.pi) + r''';
}
''' + METAL_HLSL + r'''return Scene.rgb + (Diffuse.rgb+metal)*MaterialAO.r*irradiance*View.OneOverPreExposure;
'''


def _ids(mpc):
    if not isinstance(mpc, u.MaterialParameterCollection):
        raise ValueError('Window daylight requires the real weather MaterialParameterCollection')
    # Read the supplied object, including unsaved new parameters created by the caller.
    # Parameter struct Id is protected; export_text is the established #2408 path.
    import re
    have = {}
    for prop in ('scalar_parameters', 'vector_parameters'):
        for parameter in mpc.get_editor_property(prop):
            name = str(parameter.get_editor_property('parameter_name'))
            match = re.search(r'Id=([0-9A-F]{32})', parameter.export_text())
            if match:
                have[name] = (prop, match.group(1))
    wanted = {}
    for name in PARAMS.values():
        kind = 'vector_parameters' if name == 'SunDir' or name.startswith('WindowCovers') else 'scalar_parameters'
        if name not in have or have[name][0] != kind:
            raise ValueError('Window daylight MPC missing/wrong parameter type: ' + name)
        wanted[name] = have[name][1]
    return wanted


def _stamp(data, mpc):
    payload = {'code': code(data), 'collection': mpc.get_path_name(), 'parameterIds': _ids(mpc)}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _output_name(custom, source):
    value = u.MaterialEditingLibrary.get_input_node_output_name_for_material_expression(custom, source)
    # bool+out FString is normally exposed as str/None; accept the equivalent tuple
    # form as well, without treating a failed query as a valid unnamed output.
    if isinstance(value, tuple):
        return value[-1] if value and value[0] is not False else None
    return value


def graph_matches(material, data, mpc):
    """Strict read-only graph + current collection GUID check; no exists-only reuse."""
    expected = _stamp(data, mpc)  # invalid source/MPC is an error, not a reason to rebuild blindly
    if not isinstance(material, u.Material):
        return False
    props = {
        'material_domain': u.MaterialDomain.MD_POST_PROCESS,
        'blendable_location': u.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF,
        'blendable_priority': -10, 'disable_pre_exposure_scale': False, 'is_blendable': True,
    }
    if any(material.get_editor_property(name) != value for name, value in props.items()):
        return False
    if collection_ids.unresolved(material) or u.EditorAssetLibrary.get_metadata_tag(material, STAMP) != expected:
        return False
    mel = u.MaterialEditingLibrary
    custom = mel.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(custom, u.MaterialExpressionCustom) or custom.get_editor_property('code') != code(data) \
            or custom.get_editor_property('output_type') != u.CustomMaterialOutputType.CMOT_FLOAT3:
        return False
    names = list(mel.get_material_expression_input_names(custom))
    nodes = list(mel.get_inputs_for_material_expression(material, custom))
    if names != list(INPUTS) or len(nodes) != len(INPUTS) or any(n is None for n in nodes):
        return False
    if len(set(n.get_path_name() for n in nodes)) != len(INPUTS):
        return False
    if {n.get_path_name() for n in mel.get_material_expressions(material)} != {
            n.get_path_name() for n in [custom, *nodes]}:
        return False
    pins = dict(zip(names, nodes))
    for name, enum in SCENES.items():
        node = pins[name]
        if not isinstance(node, u.MaterialExpressionSceneTexture) or node.get_editor_property('scene_texture_id') != getattr(u.SceneTextureId, enum) \
                or node.get_editor_property('filtered') or _output_name(custom, node) != 'Color':
            return False
    for name, cls, output in (('WPos', u.MaterialExpressionWorldPosition, 'XYZ'), ('Cam', u.MaterialExpressionCameraPositionWS, '')):
        if not isinstance(pins[name], cls) or _output_name(custom, pins[name]) != output:
            return False
    if pins['WPos'].get_editor_property('world_position_shader_offset') != u.WorldPositionIncludedOffsets.WPT_DEFAULT:
        return False
    cube = pins['Cube']
    if not isinstance(cube, u.MaterialExpressionTextureObject) or cube.get_editor_property('sampler_type') != u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR:
        return False
    texture = cube.get_editor_property('texture')
    if not isinstance(texture, u.TextureCube) or texture.get_path_name().split('.')[0] != CUBE or texture.get_editor_property('srgb') \
            or _output_name(custom, cube) != '':
        return False
    for name, parameter in PARAMS.items():
        node = pins[name]
        if not isinstance(node, u.MaterialExpressionCollectionParameter) or node.get_editor_property('collection') != mpc \
                or str(node.get_editor_property('parameter_name')) != parameter or _output_name(custom, node) != '':
            return False
    return True


def build(data, mpc):
    """Create/rebuild only PATH, compile, return material. Caller saves under its locks."""
    shader, stamp = code(data), _stamp(data, mpc)
    cube = u.EditorAssetLibrary.load_asset(CUBE)
    if not isinstance(cube, u.TextureCube) or cube.get_editor_property('srgb'):
        raise RuntimeError('Window daylight requires the actual linear HDR hemisphere cube: ' + CUBE)
    mat = u.EditorAssetLibrary.load_asset(PATH) if u.EditorAssetLibrary.does_asset_exist(PATH) else None
    if mat is not None and not isinstance(mat, u.Material):
        raise RuntimeError('Window daylight destination is not a Material: ' + PATH)
    mel = u.MaterialEditingLibrary
    if not graph_matches(mat, data, mpc):
        if mat is None:
            folder, name = PATH.rsplit('/', 1)
            mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
            if not isinstance(mat, u.Material) or mat.get_path_name().split('.')[0] != PATH:
                raise RuntimeError('Could not allocate exact window daylight material')
        else:
            collection_ids.clear_graph(mat)
        for name, value in {
            'material_domain': u.MaterialDomain.MD_POST_PROCESS,
            'blendable_location': u.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF,
            'blendable_priority': -10, 'disable_pre_exposure_scale': False, 'is_blendable': True,
        }.items():
            mat.set_editor_property(name, value)
        custom = mel.create_material_expression(mat, u.MaterialExpressionCustom, 300, 0)
        custom.set_editor_property('description', 'LundenHemisphereAndWindowDiffuse')
        custom.set_editor_property('code', shader)
        custom.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
        inputs = []
        for name in INPUTS:
            pin = u.CustomInput()
            pin.set_editor_property('input_name', name)
            inputs.append(pin)
        custom.set_editor_property('inputs', inputs)

        def wire(name, cls, output='', **props):
            node = mel.create_material_expression(mat, cls, -400, list(INPUTS).index(name) * 80)
            for prop, value in props.items():
                node.set_editor_property(prop, value)
            if not mel.connect_material_expressions(node, output, custom, name):
                raise RuntimeError('Cannot connect window daylight input: ' + name)

        for name, enum in SCENES.items():
            wire(name, u.MaterialExpressionSceneTexture, 'Color', scene_texture_id=getattr(u.SceneTextureId, enum), filtered=False)
        wire('WPos', u.MaterialExpressionWorldPosition, 'XYZ', world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_DEFAULT)
        wire('Cam', u.MaterialExpressionCameraPositionWS)
        wire('Cube', u.MaterialExpressionTextureObject, texture=cube, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        for name, parameter in PARAMS.items():
            wire(name, u.MaterialExpressionCollectionParameter, collection=mpc, parameter_name=parameter)
        if not mel.connect_material_property(custom, '', u.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError('Cannot connect window daylight emissive output')
        # Bind current actual GUIDs; unresolved() also rejects stale loaded nodes.
        u.EditorAssetLibrary.set_metadata_tag(mat, STAMP, stamp)
    errors = list(mel.recompile_material(mat))
    if errors:
        u.EditorAssetLibrary.remove_metadata_tag(mat, STAMP)
        raise RuntimeError('WINDOW_DAYLIGHT_MATERIAL_COMPILE_FAILED: ' + '\n'.join(str(e) for e in errors))
    if not graph_matches(mat, data, mpc):
        u.EditorAssetLibrary.remove_metadata_tag(mat, STAMP)
        raise RuntimeError('Window daylight graph verification failed after compile')
    return mat
