"""#2810: the project's diffuse light on lit translucent glTF surfaces.

The game replaces the engine's ambient with its own: M_LundenWindowDaylight (build_window_light.py) adds the hemisphere
cube x WindowAmbientFill, and inside a flat's window region the web's window light, to every default-lit opaque pixel of
the GBuffer, and the sky light has intensity 0. A translucent surface is not in the GBuffer, so it got only the direct
lights: the bread bag's print turned black in the shut pantry and the bag itself dark, while the web lights its
transparent materials with the same hemisphere and window light as everything else.

This adds that same term to the common Surface ForwardShading master (M_LundenGltfSurfaceForward, built by
build_materials.py): Emissive += BaseColor x (1 - Metallic) x the irradiance build_window_light.code computes for an opaque
pixel with no screen AO (the same cube mip, DIFFUSE_GAIN, base factor, tint and window light at WINDOW_GAIN / pi), x the post
process's OneOverPreExposure (#2811). The
translucent blend then weighs it by the surface's opacity, as the direct light. Not the stairwell's diffuse correction
(#2480: stair receivers are opaque).
"""
import math

import build_window_light as bwl
import window_light

# the masters that get the term: the common one (material-map.json `gltfTranslucency`). M_LundenPorticoGlass keeps its
# #2454 opacity calibration (against the web's portico views) without it.
MASTERS = ("/Game/Lunden/Generated/ImportMaterials/M_LundenGltfSurfaceForward",
           "/Game/Lunden/Generated/ImportMaterials/M_LundenGltfCrystal")  # #3146: the crystal glasses' copy
COLLECTION = bwl.PARAMS  # custom input name -> MPC_LundenWeather parameter (vectors: SunDir, WindowCovers*)
INPUTS = ("N", "WPos", "Cam", "Cube", "BaseColorIn", "MetallicIn", *COLLECTION)
DESCRIPTION = "LundenTranslucentDiffuse"


def code(data):
    """HLSL for a CMOT_FLOAT3 Custom node with INPUTS; returns the added emissive (linear, unexposed)."""
    colors = bwl._colors(data)
    f, rgb = bwl._float, bwl._rgb
    covers = ", ".join(f'Covers{i // 4}.{"xyzw"[i % 4]}' for i in range(window_light.COVER_SLOTS))
    return window_light.hlsl(data, include_visits=True, live=True) + r'''
float3 normal = normalize(N.rgb);
uint width, height, mipCount;
Cube.GetDimensions(0,width,height,mipCount);
float diffuseMip = log2((float)width)+1.0-4.0;
float3 H = TextureCubeSampleLevel(Cube,CubeSampler,normal,diffuseMip).rgb*AmbientFill;
float3 irradiance = H*''' + f(bwl.DIFFUSE_GAIN) + r''';
WebWindowDaylight win;
float cov[''' + str(window_light.COVER_SLOTS) + "] = {" + covers + '''};
''' + window_light.live_pass_hlsl(data) + r'''
float3 p = float3(WPos.x,WPos.z,WPos.y)*0.01;
float3 camera = float3(Cam.x,Cam.z,Cam.y)*0.01;
int2 windowSources = win.source_range(p,camera,DayShare);
if (windowSources.y > 0) {
    float3 nWeb = float3(normal.x,normal.z,normal.y);
    float3 sunDirWeb = float3(SunDirNative.x,SunDirNative.z,SunDirNative.y);
    float3 skyRgb = lerp(''' + rgb(colors["skyNight"]) + "," + rgb(colors["skyDay"]) + r''',DayShare);
    float3 sunRgb = sunDirWeb.y < -0.02 ? ''' + rgb(colors["moon"]) + " : lerp(" + rgb(colors["sunLow"]) + "," + rgb(colors["sunHigh"]) + r''',smoothstep(0.05,0.4,sunDirWeb.y));
    float3 windowLight = win.region_irradiance(windowSources,p,nWeb,camera,SkyStrength,skyRgb,sunDirWeb,SunIntensity,sunRgb);
    float3 kept = H*win.base_factor(DayShare)*win.tint(DayShare)*lerp(''' + f(bwl.DIFFUSE_GAIN) + r''',1.0,saturate(DayShare));
    irradiance = kept+windowLight*''' + f(bwl.WINDOW_GAIN / math.pi) + r''';
}
// #2811: the post process adds Diffuse x irradiance x OneOverPreExposure to its scene colour input (in absolute units:
// an emissive at that value matches it). Without the factor the term was about 6 x too weak (grey drinking glasses, a
// dark bread bag); with it twice (as if the input were pre-exposed) white glasses and a white bag
return BaseColorIn.rgb*(1.0-saturate(MetallicIn))*irradiance*View.OneOverPreExposure;
'''


def build(m, data, weather, cube):
    """Wire the term into material `m` (a copy of Interchange's M_Default), adding to its existing emissive."""
    import unreal
    mel = unreal.MaterialEditingLibrary
    prop = unreal.MaterialProperty
    base, base_out = mel.get_material_property_input_node(m, prop.MP_BASE_COLOR), \
        mel.get_material_property_input_node_output_name(m, prop.MP_BASE_COLOR)
    metal, metal_out = mel.get_material_property_input_node(m, prop.MP_METALLIC), \
        mel.get_material_property_input_node_output_name(m, prop.MP_METALLIC)
    emissive, emissive_out = mel.get_material_property_input_node(m, prop.MP_EMISSIVE_COLOR), \
        mel.get_material_property_input_node_output_name(m, prop.MP_EMISSIVE_COLOR)
    if base is None or metal is None:
        raise RuntimeError(f"{m.get_path_name()}: the glTF master has no BaseColor / Metallic input to light")
    x = base.get_editor_property("material_expression_editor_x") + 400
    y = base.get_editor_property("material_expression_editor_y") + 600
    custom = mel.create_material_expression(m, unreal.MaterialExpressionCustom, x + 400, y)
    custom.set_editor_property("description", DESCRIPTION)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", code(data))
    pins = []
    for name in INPUTS:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)

    def wire(node, out, name):
        if not mel.connect_material_expressions(node, out, custom, name):
            raise RuntimeError(f"{m.get_path_name()}: could not connect {name}")

    for i, (name, cls, out, props) in enumerate((
            ("N", unreal.MaterialExpressionPixelNormalWS, "", {}),
            ("WPos", unreal.MaterialExpressionWorldPosition, "XYZ", {}),
            ("Cam", unreal.MaterialExpressionCameraPositionWS, "", {}),
            ("Cube", unreal.MaterialExpressionTextureObject, "", {"texture": cube,
                                                                   "sampler_type": unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR}))):
        node = mel.create_material_expression(m, cls, x, y + i * 80)
        for k, v in props.items():
            node.set_editor_property(k, v)
        wire(node, out, name)
    wire(base, base_out, "BaseColorIn")
    wire(metal, metal_out, "MetallicIn")
    for i, (name, parameter) in enumerate(COLLECTION.items()):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x, y + (5 + i) * 80)
        node.set_editor_property("collection", weather)
        node.set_editor_property("parameter_name", parameter)
        wire(node, "", name)
    if emissive is not None:
        add = mel.create_material_expression(m, unreal.MaterialExpressionAdd, x + 800, y)
        if not (mel.connect_material_expressions(emissive, emissive_out, add, "A")
                and mel.connect_material_expressions(custom, "", add, "B")):
            raise RuntimeError(f"{m.get_path_name()}: could not add the diffuse light to the glTF emissive")
        out = add
    else:
        out = custom
    if not mel.connect_material_property(out, "", prop.MP_EMISSIVE_COLOR):
        raise RuntimeError(f"{m.get_path_name()}: could not connect the translucent diffuse light")


def wired(m, data):
    """Whether m's emissive carries the current term (directly, or as B of an Add)."""
    import unreal
    mel = unreal.MaterialEditingLibrary
    node = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if isinstance(node, unreal.MaterialExpressionAdd):
        node = next((n for n in mel.get_inputs_for_material_expression(m, node)
                     if isinstance(n, unreal.MaterialExpressionCustom)), None)
    return (isinstance(node, unreal.MaterialExpressionCustom) and node.get_editor_property("description") == DESCRIPTION
            and node.get_editor_property("code") == code(data))


def update(m, data, weather, cube):
    """Set the current code on m's existing term, or add the term if m has none yet."""
    import unreal
    for node in unreal.MaterialEditingLibrary.get_material_expressions(m):
        if isinstance(node, unreal.MaterialExpressionCustom) and node.get_editor_property("description") == DESCRIPTION:
            node.set_editor_property("code", code(data))
            return
    if weather is None or cube is None:
        raise RuntimeError(f"{m.get_path_name()}: the translucent diffuse light needs T_LundenHemisphere and MPC_LundenWeather")
    build(m, data, weather, cube)
