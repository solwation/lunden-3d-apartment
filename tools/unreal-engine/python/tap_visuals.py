"""Build the L1007 water materials from the exported Three.js inputs."""
import hashlib
import json
from pathlib import Path

import unreal as u

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
FOLDER = "/Game/Lunden/Generated/Interaction"
TEXTURES = "/Game/Lunden/Generated/l1007-tap-water"
STAMP = "Lunden.TapVisualSpec"


def streak_texture():
    paths = ASSETS.list_assets(TEXTURES + "/Textures", recursive=False, include_folder=False)
    textures = [asset for path in paths if isinstance(asset := ASSETS.load_asset(path), u.Texture2D)]
    if len(textures) != 1:
        raise RuntimeError(f"Expected one water streak texture in {TEXTURES}, found {len(textures)}")
    return textures[0]


def connect(source, output, target, pin):
    if not MEL.connect_material_expressions(source, output, target, pin):
        raise RuntimeError(f"Could not connect water material {source.get_name()} to {target.get_name()}.{pin}")


def apply(source, property_name, output=""):
    if not MEL.connect_material_property(source, output, getattr(u.MaterialProperty, "MP_" + property_name)):
        raise RuntimeError("Could not connect water material " + property_name)


def material(name, signature, configure):
    path = FOLDER + "/" + name
    if ASSETS.does_asset_exist(path):
        mat = ASSETS.load_asset(path)
        if ASSETS.get_metadata_tag(mat, STAMP) == signature:
            return mat
        MEL.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    def node(cls, x, y, **props):
        expression = MEL.create_material_expression(mat, cls, x, y)
        for key, value in props.items():
            expression.set_editor_property(key, value)
        return expression

    configure(mat, node)
    if errors := list(MEL.recompile_material(mat)):
        raise RuntimeError(f"{path} failed material compilation: {errors}")
    ASSETS.set_metadata_tag(mat, STAMP, signature)
    if not ASSETS.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return mat


def materials(spec):
    texture = streak_texture() if spec["stream"] else None
    inputs = json.dumps([spec, texture.get_path_name() if texture else None], sort_keys=True).encode()
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + inputs).hexdigest()

    def stream(mat, node):
        source = spec["stream"]
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        uv = node(u.MaterialExpressionPanner, -900, 160, speed_y=spec["streamScroll"], fractional_part=True)
        sampler = (u.MaterialSamplerType.SAMPLERTYPE_COLOR if texture.get_editor_property("srgb")
                   else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        sample = node(u.MaterialExpressionTextureSample, -640, 160, texture=texture, sampler_type=sampler)
        connect(uv, "", sample, "UVs")
        tint = node(u.MaterialExpressionConstant3Vector, -640, -30, constant=u.LinearColor(*source["tint"], 1))
        albedo = node(u.MaterialExpressionMultiply, -380, 0)
        connect(tint, "", albedo, "A")
        connect(sample, "RGB", albedo, "B")
        apply(albedo, "BASE_COLOR")
        alpha = node(u.MaterialExpressionMultiply, -380, 220, const_b=source["opacity"])
        connect(sample, "A", alpha, "A")
        apply(alpha, "OPACITY")
        apply(node(u.MaterialExpressionConstant, -380, 350, r=source["roughness"]), "ROUGHNESS")

    def splash(mat, node):
        source = spec["splash"]
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        tint = node(u.MaterialExpressionConstant3Vector, -510, -130, constant=u.LinearColor(*source["tint"], 1))
        apply(tint, "EMISSIVE_COLOR")
        apply(node(u.MaterialExpressionConstant, -510, 0, r=source["opacity"]), "OPACITY")
        offset = node(u.MaterialExpressionCustom, -310, 160, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
                      description="Web splash pulse about the ring centre",
                      code="return float3(WorldCm.xy - CentreCm.xy, 0) * Amplitude * sin(Seconds * Rate);")
        sources = {
            "WorldCm": node(u.MaterialExpressionWorldPosition, -800, 150),
            "CentreCm": node(u.MaterialExpressionActorPositionWS, -800, 280),
            "Seconds": node(u.MaterialExpressionTime, -800, 410),
            "Amplitude": node(u.MaterialExpressionConstant, -800, 540, r=spec["splashAmplitude"]),
            "Rate": node(u.MaterialExpressionConstant, -800, 670, r=spec["splashRadiansPerSecond"]),
        }
        pins = []
        for name in sources:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        offset.set_editor_property("inputs", pins)
        for name, expression in sources.items():
            connect(expression, "", offset, name)
        apply(offset, "WORLD_POSITION_OFFSET")

    result = {"splash": material("M_LundenTapSplash", signature, splash)}
    if texture:
        result["stream"] = material("M_LundenTapStream", signature, stream)
    return result
