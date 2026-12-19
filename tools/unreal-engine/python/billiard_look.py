"""#3000: the billiard balls' numerals and stripes (src/billiards.js #1638), for build_billiards.py.

One material, M_LundenBilliardBall, draws every ball as the web's stripe shader does, from the sphere-local normal:
the ball's colour, the white caps of a stripe ball beyond `stripeY` x its radius (local up), and the numeral discs on the
two opposite sides of local X (`spotRadius` sphere radii, where |x| > `spotSide`), each the ball's cell of the web's own
4x4 numeral atlas (export-clubhouse-textures.mjs BilliardNumbers.png, as the web's canvas), black ink on a near-white
disc that fades into the colour at its rim. The colour, the number and the stripe flag are the ball's custom primitive
data (0-2 the linear colour, 3 the number, 4 the stripe flag), set on its mesh in the level: one material, no instances.
The numerals turn with the ball (build_billiards.py DrawBalls rolls each ball by distance / radius, as the web).
Map: web sphere (x, y up, z) -> Unreal local (X, Z up, Y); a disc's u is -side x local Y (the viewer's right from that side).
A racked ball's local X runs along the table's length (build_billiards.py NewRack), as the web's balls in the table's group.
Deviation (#2952): the web's cheap overhead-lamp specular term (lampGloss/lampSharp) is not added: Unreal lights and
reflects the glossy ball (roughness 0.1) from the room's own lamp.
"""
import hashlib
from pathlib import Path

import unreal as u

ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
FOLDER = "/Game/Lunden/Generated/Billiards"
MATERIAL = FOLDER + "/M_LundenBilliardBall"
TEXTURE = FOLDER + "/T_LundenBilliardNumbers"
ATLAS = Path(__file__).resolve().parents[1] / "clubhouse-textures" / "BilliardNumbers.png"
FLAG = "Lunden.BilliardLook"
DATA_COLOUR, DATA_NUMBER, DATA_STRIPE = 0, 3, 4

CODE = """float3 bn = normalize(P);
float3 c = Colour;
if (Stripe > 0.5 && abs(bn.z) > STRIPE_Y) c = STRIPE_WHITE.xxx;
if (Num > 0.5) {
  float side = bn.x >= 0 ? 1.0 : -1.0;
  float2 q = float2(-side * bn.y, bn.z) / SPOT;
  if (bn.x * side > SPOT_SIDE && dot(q, q) < 1.0) {
    float id = floor(Num + 0.5);
    float2 cuv = (float2(fmod(id, 4.0), floor(id / 4.0)) + float2(q.x, -q.y) * 0.5 + 0.5) / 4.0;
    float ink = Texture2DSample(Atlas, AtlasSampler, cuv).r;
    float t = saturate((length(q) - 1.0) / (RIM - 1.0));
    float e = t * t * (3.0 - 2.0 * t);
    c = lerp(INK.xxx, PAPER.xxx, ink) * e + c * (1.0 - e);
  }
}
return c;"""


def _save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def texture():
    if not ATLAS.is_file():
        raise RuntimeError(f"{ATLAS} is missing: run export-clubhouse-textures.mjs")
    digest = hashlib.sha256(ATLAS.read_bytes()).hexdigest()
    asset = ASSETS.load_asset(TEXTURE) if ASSETS.does_asset_exist(TEXTURE) else None
    if isinstance(asset, u.Texture2D) and ASSETS.get_metadata_tag(asset, FLAG) == digest:
        return asset
    task = u.AssetImportTask()
    for k, v in {"filename": str(ATLAS), "destination_path": FOLDER, "destination_name": TEXTURE.rsplit("/", 1)[1],
                 "automated": True, "replace_existing": True, "save": False}.items():
        task.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = ASSETS.load_asset(TEXTURE)
    if not isinstance(asset, u.Texture2D):
        raise RuntimeError("Expected an imported Texture2D at " + TEXTURE)
    asset.set_editor_property("srgb", True)
    for axis in ("address_x", "address_y"):
        asset.set_editor_property(axis, u.TextureAddress.TA_CLAMP)
    ASSETS.set_metadata_tag(asset, FLAG, digest)
    _save(asset)
    return asset


def _expr(m, kind, x, y, **props):
    node = MEL.create_material_expression(m, kind, x, y)
    for key, value in props.items():
        node.set_editor_property(key, value)
    return node


def _wire(source, target, pin, output=""):
    if not MEL.connect_material_expressions(source, output, target, pin):
        raise RuntimeError(f"Could not wire {pin} of the billiard ball material")


def material(look):
    atlas = texture()
    code = CODE
    for key, value in (("STRIPE_WHITE", look["stripeWhite"]), ("STRIPE_Y", look["stripeY"]), ("SPOT_SIDE", look["spotSide"]),
                       ("SPOT", look["spotRadius"]), ("RIM", look["rimFade"]), ("INK", look["ink"][0]), ("PAPER", look["ink"][1])):
        code = code.replace(key, repr(float(value)))
    stamp = hashlib.sha256((code + repr(look) + ASSETS.get_metadata_tag(atlas, FLAG)).encode()
                           + Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    m = ASSETS.load_asset(MATERIAL) if ASSETS.does_asset_exist(MATERIAL) else None
    if isinstance(m, u.Material) and ASSETS.get_metadata_tag(m, FLAG) == stamp:
        return m
    if m is None:
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(m)
    world = _expr(m, u.MaterialExpressionWorldPosition, -1400, -200)
    local = _expr(m, u.MaterialExpressionTransformPosition, -1200, -200,
                  transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                  transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    _wire(world, local, "")
    colour = _expr(m, u.MaterialExpressionVectorParameter, -1200, 0, parameter_name="Colour", use_custom_primitive_data=True,
                   primitive_data_index=DATA_COLOUR, default_value=u.LinearColor(1, 1, 1, 1))
    number = _expr(m, u.MaterialExpressionScalarParameter, -1200, 200, parameter_name="Num", use_custom_primitive_data=True,
                   primitive_data_index=DATA_NUMBER, default_value=0.0)
    stripe = _expr(m, u.MaterialExpressionScalarParameter, -1200, 300, parameter_name="Stripe", use_custom_primitive_data=True,
                   primitive_data_index=DATA_STRIPE, default_value=0.0)
    sheet = _expr(m, u.MaterialExpressionTextureObjectParameter, -1200, 400, parameter_name="Atlas", texture=atlas)
    surface = _expr(m, u.MaterialExpressionCustom, -800, 0, code=code, description="Lunden billiard ball (billiards.js #1638)",
                    output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in ("P", "Colour", "Num", "Stripe", "Atlas"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    surface.set_editor_property("inputs", pins)
    _wire(local, surface, "P")
    _wire(colour, surface, "Colour", "RGB")
    _wire(number, surface, "Num")
    _wire(stripe, surface, "Stripe")
    _wire(sheet, surface, "Atlas")
    rough = _expr(m, u.MaterialExpressionConstant, -800, 300, r=float(look["roughness"]))
    metal = _expr(m, u.MaterialExpressionConstant, -800, 400, r=float(look["metalness"]))
    for source, prop in ((surface, u.MaterialProperty.MP_BASE_COLOR), (rough, u.MaterialProperty.MP_ROUGHNESS),
                         (metal, u.MaterialProperty.MP_METALLIC)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire {prop} of the billiard ball material")
    MEL.recompile_material(m)
    ASSETS.set_metadata_tag(m, FLAG, stamp)
    _save(m)
    return m


def dress(mesh, ball_id, colour):
    """A ball's mesh: the shared material and its colour (linear), number and stripe flag as custom primitive data."""
    mesh.set_material(0, ASSETS.load_asset(MATERIAL))
    for i, v in enumerate((colour.r, colour.g, colour.b)):
        mesh.set_default_custom_primitive_data_float(DATA_COLOUR + i, v)
    mesh.set_default_custom_primitive_data_float(DATA_NUMBER, float(ball_id))
    mesh.set_default_custom_primitive_data_float(DATA_STRIPE, 1.0 if ball_id >= 9 else 0.0)
