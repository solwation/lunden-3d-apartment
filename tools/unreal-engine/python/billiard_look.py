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

import asset_reuse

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


CUE = FOLDER + "/SM_LundenBilliardCue"


def cue_mesh(spec, length_m, shaft_material, tip_material):
    """#3000: the web's cue (playroomcues.js buildCueGeometry): an 8-sided shaft tapering from the butt to the tip and a
    light tip of tipShare × the length, centred on its origin along +Z (the butt at -Z, the tip at +Z), in cm. Two
    material slots: 0 the shaft, 1 the tip. Smooth sides and flat ends, as three's CylinderGeometry."""
    import math
    length = length_m * 100
    half, join = length / 2, length / 2 - spec["tipShare"] * length
    n = int(spec["sides"])
    rings = ((-half, spec["buttRadiusCm"], join, spec["shaftTipRadiusCm"], 0), (join, spec["tipRadiusCm"], half, spec["tipRadiusCm"], 1))
    stamp = hashlib.sha256(repr((spec, length_m, shaft_material.get_path_name(), tip_material.get_path_name(), 2)).encode()).hexdigest()
    if ASSETS.does_asset_exist(CUE):
        old = ASSETS.load_asset(CUE)
        if ASSETS.get_metadata_tag(old, FLAG) == stamp:
            return old
    sm = asset_reuse.fresh_mesh(CUE)  # #3161
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=m, material_slot_name=u.Name(k))
                                                for k, m in (("shaft", shaft_material), ("tip", tip_material))])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    groups = []
    for k in ("shaft", "tip"):
        group = desc.create_polygon_group()
        desc.set_polygon_group_material_slot_name(group, u.Name(k))
        groups.append(group)

    def corner(p, normal):
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, p)
        c = desc.create_vertex_instance(vertex)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(c, normal)
        desc.set_vertex_instance_uv(c, u.Vector2D(0, 0))
        return c, p

    def triangle(group, a, b, c, outward):
        # Unreal's front face: (c - a) × (b - a) along the outward normal (the order build_bedcare.py's export gives)
        (ia, pa), (ib, pb), (ic, pc) = a, b, c
        if (pc - pa).cross(pb - pa).dot(outward) < 0:
            ib, ic = ic, ib
        desc.create_triangle(group, [ia, ib, ic])

    for z0, r0, z1, r1, slot in rings:
        group = groups[slot]
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            mid = (a0 + a1) / 2
            outward = u.Vector(math.cos(mid), math.sin(mid), 0)
            ring = [corner(u.Vector(r * math.cos(a), r * math.sin(a), z), u.Vector(math.cos(a), math.sin(a), 0))
                    for a in (a0, a1) for z, r in ((z0, r0), (z1, r1))]  # (a0 low, a0 high, a1 low, a1 high)
            triangle(group, ring[0], ring[2], ring[1], outward)
            triangle(group, ring[1], ring[2], ring[3], outward)
        for z, r, way in ((z0, r0, -1), (z1, r1, 1)):  # the ends (the shaft's top is under the tip)
            if slot == 0 and way > 0:
                continue
            normal = u.Vector(0, 0, way)
            centre = corner(u.Vector(0, 0, z), normal)
            for i in range(n):
                a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                triangle(group, centre, corner(u.Vector(r * math.cos(a0), r * math.sin(a0), z), normal),
                         corner(u.Vector(r * math.cos(a1), r * math.sin(a1), z), normal), normal)
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, shaft_material)
    sm.set_material(1, tip_material)
    ASSETS.set_metadata_tag(sm, FLAG, stamp)
    _save(sm)
    return sm
