"""#3452. Build the web loft's shared, actor-local parts under Generated.

furniture_layout binds these to both existing bunk actors. The made and rumpled
duvets are alternatives. All other variants share the frame and individual props.
"""
import base64
import hashlib
import json
from pathlib import Path
import tempfile

import unreal as u

import asset_reuse

FOLDER = "/Game/Lunden/Generated/Interaction/Loft"
TAG = "Lunden.LoftPart"
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
MP = u.MaterialProperty
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, TAG, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + asset.get_path_name())
    return asset


def texture(path, encoded):
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / (path.rsplit("/", 1)[1] + ".png")
        source.write_bytes(base64.b64decode(encoded, validate=True))
        task = u.AssetImportTask()
        task.filename = str(source)
        task.destination_path = FOLDER
        task.automated = task.replace_existing = task.save = True
        TOOLS.import_asset_tasks([task])
        tex = ASSETS.load_asset(path)
        if not tex:
            raise RuntimeError("Cannot import " + path)
        tex.set_editor_property("srgb", True)
        # Only the perforated side panel tiles. Keep the display edges clamped.
        mode = u.TextureAddress.TA_WRAP if path.endswith(("_Perforated", "_Felt")) else u.TextureAddress.TA_CLAMP
        tex.set_editor_property("address_x", mode)
        tex.set_editor_property("address_y", mode)
        return tex


def material(path, data, maps):
    mat = asset_reuse.fresh_material(path)
    mat.set_editor_property("two_sided", data["doubleSided"])

    def node(cls, x, y, **settings):
        expression = MEL.create_material_expression(mat, cls, x, y)
        for key, value in settings.items():
            expression.set_editor_property(key, value)
        return expression

    def wire(value, prop, channel=""):
        if not MEL.connect_material_property(value, channel, prop):
            raise RuntimeError(f"No {prop} connection for {path}")

    def color(rgb, name, prop, y):
        value = node(u.MaterialExpressionConstant3Vector, -580, y, constant=u.LinearColor(*rgb, 1))
        if name:
            sample = node(u.MaterialExpressionTextureSample, -580, y + 100, texture=maps[name])
            product = node(u.MaterialExpressionMultiply, -280, y)
            if not (MEL.connect_material_expressions(value, "", product, "A") and
                    MEL.connect_material_expressions(sample, "RGB", product, "B")):
                raise RuntimeError("Cannot tint texture " + name)
            if prop == MP.MP_BASE_COLOR and data["alphaTest"]:
                wire(sample, MP.MP_OPACITY_MASK, "A")
            value = product
        wire(value, prop)

    if data["alphaTest"]:
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        mat.set_editor_property("opacity_mask_clip_value", data["alphaTest"])
    elif data["opacity"] < 1:
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        wire(node(u.MaterialExpressionConstant, -260, 550, r=data["opacity"]), MP.MP_OPACITY)
    color(data["color"], data["texture"], MP.MP_BASE_COLOR, -350)
    if any(data["emissive"]):
        color(data["emissive"], data["emissiveTexture"], MP.MP_EMISSIVE_COLOR, 100)
    wire(node(u.MaterialExpressionConstant, -260, -220, r=data["roughness"]), MP.MP_ROUGHNESS)
    wire(node(u.MaterialExpressionConstant, -260, -100, r=data["metalness"]), MP.MP_METALLIC)
    MEL.recompile_material(mat)
    return mat


def mesh(path, geometry, mat):
    """Same winding convention as build_bedcare.mesh. Coordinates are already in cm."""
    sm = asset_reuse.fresh_mesh(path)
    slot = u.Name("loft")
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=mat, material_slot_name=slot)])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, slot)
    pos, normals, uv = geometry["position"], geometry["normal"], geometry["uv"]
    corners = []
    for i in range(len(pos) // 3):
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, u.Vector(*pos[3*i:3*i+3]))
        corner = desc.create_vertex_instance(vertex)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(corner, u.Vector(*normals[3*i:3*i+3]))
        desc.set_vertex_instance_uv(corner, u.Vector2D(*uv[2*i:2*i+2]))
        corners.append(corner)
    tri = geometry["triangles"]
    for i in range(0, len(tri), 3):
        desc.create_triangle(group, [corners[k] for k in tri[i:i+3]])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, mat)
    body = sm.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        body.set_editor_property("double_sided_geometry", True)
    return sm


def parts(spec, check=False):
    """Return [(variant key, static mesh)] in source order. Never write on --check."""
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n")

    def get(prefix, name, cls, data, builder):
        path = FOLDER + "/" + prefix + "_Loft_" + name.replace("-", "_")
        stamp = hashlib.sha256(source + json.dumps(data, sort_keys=True).encode()).hexdigest()
        asset = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if isinstance(asset, cls) and ASSETS.get_metadata_tag(asset, TAG) == stamp:
            return asset
        if check:
            raise RuntimeError("Missing or stale loft asset " + path)
        return save(builder(path), stamp)

    maps = {name: get("T", name, u.Texture2D, encoded, lambda path: texture(path, encoded))
            for name, encoded in spec["textures"].items()}
    materials, result = {}, []
    for part in spec["parts"]:
        data = part["material"]
        name = data["name"]
        if name not in materials:
            materials[name] = get("M", name, u.Material, data, lambda path: material(path, data, maps))
        mat = materials[name]
        model = get("SM", part["name"], u.StaticMesh, part, lambda path: mesh(path, part["geometry"], mat))
        if model.get_material(0) != mat:
            raise RuntimeError("Wrong material on " + model.get_path_name())
        result.append((part["key"], model))
    u.log(f"LUNDEN_LOFT_PARTS_OK {len(result)} meshes, {len(materials)} materials, {len(maps)} textures")
    return result
