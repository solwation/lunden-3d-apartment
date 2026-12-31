"""#3482: the material of the figures' grown hairstyles (the SKM_LundenHair_* pieces, tools/unreal-engine/avatar-hair.mjs):
src/avatarhaircut.js material() and addHaircut(), and of their beards and brows (SKM_LundenWhiskers_*, avatar-whiskers.mjs).
Imported by build_avatar_looks.py.

UV0 = the strand picture (row 0 the roots), UV1 = (the lock's tone, the mix towards the skin at the hairline), UV2.x = 1 on
the band a tail is gathered in. Vectors Hair, Skin and Top (the band) and the scalar Grey (the look's grey hair) are set per
figure (BPC_LundenLook ColourLook).

A beard's and a brow's hairs are blades of geometry without the strand picture: UV2.x is 2 (Beard) or 3 (Brow), UV1.x the
hair's own tone, UV0 and UV2.y its place about the head, where the grey hairs are (AgeA, AgeB and AgeSeed as M_LundenLook)."""
import hashlib
from pathlib import Path

import unreal as u

import avatar_life as life

FOLDER = "/Game/Lunden/Avatar/Looks"
MATERIAL = FOLDER + "/M_LundenHair"
TAG = "Lunden.Hair"
ASSETS = u.EditorAssetLibrary
MATS = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def packages(parts):
    return [MATERIAL, FOLDER + "/" + parts["hair"]["texture"]]


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n")


WHISKERS = "UV2.x > 1.5"


def code(data):
    silver = [int(data["silver"][i:i + 2], 16) / 255 for i in (1, 3, 5)]
    silver = ", ".join(f"{c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4:.6f}" for c in silver)
    # src/avatarheadskin.js: a hair of the beard is coloured and greys as the brows (region 9)
    # (beside the hairstyles' code and not inside a branch: the grey hairs need screen derivatives)
    return f"""float3 bindPos = float3(UV0, UV2.y), c = (UV2.x > 2.5 ? Brow.rgb : Beard.rgb) * UV1.x;
float bare = 0.0, headRole = 0.0, facePart = 0.0, ExprSmile = 0.0;
int r = {WHISKERS} ? 9 : 0;
{life.age_color_code([0, 0, 0], 1)}
if (r == 9) return c;
float3 base = lerp(Hair.rgb, float3({silver}), saturate(Grey));
c = UV2.x > 0.5 ? Top.rgb : lerp(base * UV1.x * {data['lift']}, Skin.rgb, saturate(UV1.y));
return c * Strand;"""


def texture(folder, data):
    path = FOLDER + "/" + data["texture"]
    if ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), TAG) == data["textureSha256"]:
        return ASSETS.load_asset(path)
    source = folder / (data["texture"] + ".png")
    if not source.exists():
        raise RuntimeError(f"{source} is missing: run node tools/unreal-engine/avatar-parts.mjs --out {folder}")
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path = FOLDER
    task.automated = task.replace_existing = task.save = True
    TOOLS.import_asset_tasks([task])
    tex = ASSETS.load_asset(path)
    tex.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    ASSETS.set_metadata_tag(tex, TAG, data["textureSha256"])
    ASSETS.save_loaded_asset(tex, only_if_is_dirty=False)
    return tex


def install(folder, parts):
    """The strand texture and M_LundenHair, filled anew in place when this file or the export's values changed."""
    data = parts["hair"]
    tex = texture(folder, data)
    stamp = hashlib.sha256(stamp_bytes() + Path(life.__file__).read_bytes().replace(b"\r\n", b"\n") + repr(sorted(data.items())).encode()).hexdigest()
    mat = ASSETS.load_asset(MATERIAL) if ASSETS.does_asset_exist(MATERIAL) else None
    if mat and ASSETS.get_metadata_tag(mat, TAG) == stamp:
        return mat
    if mat is None:
        mat = TOOLS.create_asset(MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    MATS.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", data["alphaTest"])

    def expression(kind, x, y):
        return MATS.create_material_expression(mat, kind, x, y)

    uvs = []
    for i in range(3):
        uv = expression(u.MaterialExpressionTextureCoordinate, -900, i * 120)
        uv.set_editor_property("coordinate_index", i)
        uvs.append(uv)
    strand = expression(u.MaterialExpressionTextureSample, -650, -200)
    strand.texture = tex
    MATS.connect_material_expressions(uvs[0], "", strand, "UVs")
    inputs = {"UV0": (uvs[0], ""), "UV1": (uvs[1], ""), "UV2": (uvs[2], ""), "Strand": (strand, "RGB")}
    for i, name in enumerate(("Hair", "Skin", "Top", "Beard", "Brow")):
        vector = expression(u.MaterialExpressionVectorParameter, -900, 400 + 160 * i)
        vector.set_editor_property("parameter_name", name)
        vector.set_editor_property("default_value", u.LinearColor(0.1, 0.06, 0.03, 1.0))
        inputs[name] = (vector, "")
    for i, name in enumerate(("AgeA", "AgeB")):  # (bag, white, temple: young by default)
        vector = expression(u.MaterialExpressionVectorParameter, -900, 1200 + 160 * i)
        vector.set_editor_property("parameter_name", name)
        vector.set_editor_property("default_value", u.LinearColor(0.0, 0.0, 0.0, 0.0))
        inputs[name] = (vector, "")
    for i, name in enumerate(("Grey", "AgeSeed")):
        scalar = expression(u.MaterialExpressionScalarParameter, -900, 1520 + 120 * i)
        scalar.set_editor_property("parameter_name", name)
        scalar.set_editor_property("default_value", 0.0)
        inputs[name] = (scalar, "")

    def custom(text, kind, names, x, y):
        node = expression(u.MaterialExpressionCustom, x, y)
        node.set_editor_property("code", text)
        node.set_editor_property("output_type", kind)
        pins = []
        for name in names:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        node.set_editor_property("inputs", pins)
        for name in names:
            if not MATS.connect_material_expressions(*names[name], node, name):
                raise RuntimeError(f"{MATERIAL}: no input {name}")
        return node

    kinds = u.CustomMaterialOutputType
    colour = custom(code(data), kinds.CMOT_FLOAT3, inputs, -300, 0)
    mask = custom(f"return {WHISKERS} ? 1.0 : Alpha;", kinds.CMOT_FLOAT1, {"UV2": inputs["UV2"], "Alpha": (strand, "A")}, -300, 200)
    rough = custom(f"return {WHISKERS} ? {data['whiskers']['roughness']} : {data['roughness']};", kinds.CMOT_FLOAT1,
                   {"UV2": inputs["UV2"]}, -300, 300)
    for source, channel, prop in ((colour, "", u.MaterialProperty.MP_BASE_COLOR), (mask, "", u.MaterialProperty.MP_OPACITY_MASK),
                                  (rough, "", u.MaterialProperty.MP_ROUGHNESS)):
        if not MATS.connect_material_property(source, channel, prop):
            raise RuntimeError(f"{MATERIAL}: could not wire {prop}")
    MATS.recompile_material(mat)
    ASSETS.set_metadata_tag(mat, TAG, stamp)
    ASSETS.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat
