"""#3096 (#3156): the sandwich's meshes and materials (build_sandwich.py), from the web's own models: tools/unreal-engine/sandwich-shapes.json
(export-sandwich.mjs reads src/lifemodels.js breadSlice, sandwichLayers, cheeseSlice, cucumberSlice and src/eggmodels.js friedEgg).

`mesh(name)` is one shape with a material slot per look; bread, butter and cheese come cut back by 0 - 3 bites. `looks()` gives the
materials: the web's colour and roughness each, the cucumber's cut face painted from its canvas calls (face_hlsl)."""
import hashlib
import json
from pathlib import Path

import unreal as u

import asset_reuse

ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
SHAPES = Path(__file__).resolve().parents[1] / "sandwich-shapes.json"
FOLDER = "/Game/Lunden/Kitchen/Sandwich"
FLAG = "Lunden.SandwichShape"
DATA = json.loads(SHAPES.read_text(encoding="utf-8"))
BITES = DATA["bites"]


def corners(name):
    """A shape's corners: [(x, y, z), (nx, ny, nz), (u, v)], cm in Unreal's frame."""
    rows = [[float(n) for n in row.split()] for row in DATA["shapes"][name]["corners"].split(",")]
    return [(row[:3], row[3:6], row[6:]) for row in rows]


def slots(name):
    return list(DATA["shapes"][name]["triangles"])


def face_hlsl():
    """The cucumber's cut face from UV: each canvas fill an ellipse blended over the ones before it in sRGB, its edge a pixel
    wide on screen, then to linear. (a fill's `from` - `to`: a radial gradient about the canvas's middle)"""
    face = DATA["face"]
    size = face["size"]

    def rgb(c):
        return "float3(%s)" % ", ".join(f"{v / 255:.5f}" for v in c[:3])
    lines = [f"float2 P = float2(UV.x, 1.0 - UV.y) * {size:.1f};", "float W = max(length(fwidth(P)) * 0.7, 0.001);",
             f"float R = length(P - {size / 2:.1f});", f"float3 C = {rgb(face['fills'][0]['inner'])};", "float2 Q; float D;"]
    for fill in face["fills"][1:]:
        x, y, rx, ry, turn = fill["at"]
        lines.append(f"Q = P - float2({x:.4f}, {y:.4f}); Q = float2(dot(Q, float2(cos({turn:.4f}), sin({turn:.4f}))), "
                     f"dot(Q, float2(-sin({turn:.4f}), cos({turn:.4f}))));")
        lines.append(f"D = (length(Q / float2({rx:.3f}, {ry:.3f})) - 1.0) * {min(rx, ry):.3f};")
        colour = (f"lerp({rgb(fill['inner'])}, {rgb(fill['outer'])}, saturate((R - {fill['from']:.1f}) / {fill['to'] - fill['from']:.1f}))"
                  if "outer" in fill else rgb(fill["inner"]))
        lines.append(f"C = lerp(C, {colour}, saturate(0.5 - D / W) * {fill['inner'][3]:.3f});")
    lines.append("return lerp(C / 12.92, pow((C + 0.055) / 1.055, 2.4), step(0.04045, C));")
    return "\n".join(lines)


def _save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def _kept(path, stamp):
    asset = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    return asset if asset and ASSETS.get_metadata_tag(asset, FLAG) == stamp else None


def look(name):
    """The material of one slot: opaque, the web's colour (or the painted face) and roughness."""
    spec = DATA["materials"][name]
    path = f"{FOLDER}/M_LundenSandwich{name[0].upper()}{name[1:]}"
    code = face_hlsl() if spec.get("face") else None
    stamp = hashlib.sha256(repr((1, spec, code)).encode()).hexdigest()
    kept = _kept(path, stamp)
    if kept:
        return kept
    m = asset_reuse.fresh_material(path)
    if code:
        colour = MEL.create_material_expression(m, u.MaterialExpressionCustom, -400, 0)
        pin = u.CustomInput()
        pin.set_editor_property("input_name", "UV")
        colour.set_editor_property("inputs", [pin])
        colour.set_editor_property("code", code)
        colour.set_editor_property("description", "Cucumber face")
        colour.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        uv = MEL.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -650, 0)
        if not MEL.connect_material_expressions(uv, "", colour, "UV"):
            raise RuntimeError("Could not wire " + path)
    else:
        rgb = [int(spec["color"][i:i + 2], 16) / 255 for i in (0, 2, 4)]
        colour = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
        colour.set_editor_property("constant", u.LinearColor(*(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb), 1.0))
    rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -400, 220)
    rough.set_editor_property("r", float(spec["roughness"]))
    if not (MEL.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR)
            and MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)):
        raise RuntimeError("Could not wire " + path)
    errors = list(MEL.recompile_material(m) or [])
    if errors:
        raise RuntimeError(f"Could not compile {path}: {errors}")
    ASSETS.set_metadata_tag(m, FLAG, stamp)
    _save(m)
    return m


def mesh(name):
    """The static mesh of a shape, a slot per look in `slots(name)`'s order."""
    path = f"{FOLDER}/SM_LundenSandwich{name[0].upper()}{name[1:]}"
    spec = DATA["shapes"][name]
    stamp = hashlib.sha256(repr((1, spec)).encode()).hexdigest()
    kept = _kept(path, stamp)
    if kept:
        return kept
    sm = asset_reuse.fresh_mesh(path)
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=look(k), material_slot_name=u.Name(k)) for k in slots(name)])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    points = corners(name)
    for k in slots(name):
        group = desc.create_polygon_group()
        desc.set_polygon_group_material_slot_name(group, u.Name(k))
        ids = [int(i) for i in spec["triangles"][k].split()]
        for triangle in zip(ids[::3], ids[1::3], ids[2::3]):
            made = []
            for at, normal, uv in (points[i] for i in triangle):
                vertex = desc.create_vertex()
                desc.set_vertex_position(vertex, u.Vector(*at))
                corner = desc.create_vertex_instance(vertex)
                if hasattr(desc, "set_vertex_instance_normal"):
                    desc.set_vertex_instance_normal(corner, u.Vector(*normal))
                desc.set_vertex_instance_uv(corner, u.Vector2D(*uv))
                made.append(corner)
            desc.create_triangle(group, made)  # (the web's order: y and z change places, which turns the winding to Unreal's)
    sm.build_from_static_mesh_descriptions([desc], False, False)
    ASSETS.set_metadata_tag(sm, FLAG, stamp)
    _save(sm)
    return sm
