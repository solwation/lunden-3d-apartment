"""The butterflies the outdoor cats chase (#2926): the art adapter of the zone `utekatt-fjarilar` (import_world.py).

export-outdoor-cats.js writes one static mesh per colour (src/butterflymodel.js butterflyGeometry: the yellow of the
courtyard's cats, the orange of the others; the web's tints times the colour as vertex colours, UV0.x the web's `wing`
attribute). They are imported without Nanite, with their vertex colours and full-precision UVs, and get
M_LundenCatButterfly: the vertex colour, two-sided, and the web's wing hinge (hingeButterfly) as a World Position Offset:
each wing turns about the body's long axis, `hinge` out from it, by fold = max - (max - min) * |sin(t * hz)|
(butterflyFold), the phase from custom primitive data 0. build_outdoor_cats.py places one per cat and moves it along its
baked flight.
"""

import hashlib
import json
import re

import unreal as u

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
ZONE = "utekatt-fjarilar"
MATERIAL = "M_LundenCatButterfly"
# hingeButterfly (src/butterflymodel.js) in the imported mesh's own frame (Interchange's glTF axes: X the front, web +z; Y the
# side, web x; Z up, web y; cm): the web turns (side, up) by the wing's angle about the hinge line; the sense of the side axis
# does not matter, the turn follows its sign
HINGE = """float side = P.y >= 0.0 ? 1.0 : -1.0;
float w = Wing.x;
float a = w * side * (FoldMax - (FoldMax - FoldMin) * abs(sin(Time * Hz + Phase)));
float c = cos(a), s = sin(a);
float h = w * side * Hinge;
float y = P.y - h;
return float3(0.0, c * y - s * P.z + h - P.y, s * y + c * P.z - P.z);"""


def flat(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def meshes_in(folder, nodes):
    found = {}
    for path in ASSETS.list_assets(folder, recursive=True):
        asset = ASSETS.load_asset(path)
        if isinstance(asset, u.StaticMesh):
            for node in nodes:
                if flat(asset.get_name()).endswith(flat(node)):
                    found.setdefault(node, []).append(asset)
    missing = [n for n in nodes if len(found.get(n, [])) != 1]
    if missing:
        raise RuntimeError(f"Expected one static mesh each in {folder} for {missing}")
    return {n: found[n][0] for n in nodes}


def expr(m, kind, x, y, **props):
    node = MEL.create_material_expression(m, kind, x, y)
    for key, value in props.items():
        node.set_editor_property(key, value)
    return node


def material(folder, spec):
    path = f"{folder}/{MATERIAL}"
    if ASSETS.does_asset_exist(path):
        ASSETS.delete_asset(path)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(MATERIAL, folder, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError("Cannot create " + path)
    m.set_editor_property("two_sided", True)
    fold = spec["fold"]
    hinge = MEL.create_material_expression(m, u.MaterialExpressionCustom, -600, 400)
    hinge.set_editor_property("description", "Lunden butterfly wing hinge (src/butterflymodel.js, #2926)")
    hinge.set_editor_property("code", HINGE)
    hinge.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    sources = {
        "P": expr(m, u.MaterialExpressionPreSkinnedPosition, -1000, 300),
        "Wing": expr(m, u.MaterialExpressionTextureCoordinate, -1000, 400, coordinate_index=0),
        "Time": expr(m, u.MaterialExpressionTime, -1000, 500),
        "Phase": expr(m, u.MaterialExpressionScalarParameter, -1000, 600, parameter_name="Phase", use_custom_primitive_data=True,
                      primitive_data_index=0),
        "Hz": expr(m, u.MaterialExpressionConstant, -1000, 700, r=float(fold["hz"])),
        "FoldMin": expr(m, u.MaterialExpressionConstant, -1000, 800, r=float(fold["min"])),
        "FoldMax": expr(m, u.MaterialExpressionConstant, -1000, 900, r=float(fold["max"])),
        "Hinge": expr(m, u.MaterialExpressionConstant, -1000, 1000, r=float(spec["hingeCm"])),
    }
    pins = []
    for name in sources:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    hinge.set_editor_property("inputs", pins)
    for name, source in sources.items():
        if not MEL.connect_material_expressions(source, "", hinge, name):
            raise RuntimeError(f"Cannot wire the butterfly hinge's {name}")
    world = expr(m, u.MaterialExpressionTransform, -300, 400,
                 transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    if not MEL.connect_material_expressions(hinge, "", world, ""):
        raise RuntimeError("Cannot turn the butterfly hinge into world space")
    colour = expr(m, u.MaterialExpressionVertexColor, -300, 0)
    for source, pin, prop in ((colour, "", u.MaterialProperty.MP_BASE_COLOR),
                              (expr(m, u.MaterialExpressionConstant, -300, 200, r=1.0), "", u.MaterialProperty.MP_ROUGHNESS),
                              (world, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)):
        if not MEL.connect_material_property(source, pin, prop):
            raise RuntimeError(f"Cannot wire the butterfly material's {prop}")
    MEL.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + MATERIAL)
    return m


def fingerprint(folder, spec):
    meshes = meshes_in(folder, spec["nodes"])
    data = {"packages": sorted(ASSETS.list_assets(folder, recursive=True)), "meshes": {}}
    for node, mesh in meshes.items():
        m = mesh.get_material(0)
        if not m or m.get_name() != MATERIAL:
            raise RuntimeError(f"{mesh.get_name()} lost {MATERIAL}")
        data["meshes"][node] = [mesh.get_path_name(), m.get_path_name()]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(data["packages"])


def import_model(glb, folder, model, overrides=None):
    """The butterfly meshes as static meshes (no Nanite: world position offset), their vertex colours kept, then the
    material."""
    pipe = u.InterchangeGenericAssetsPipeline()
    meshes = pipe.get_editor_property("mesh_pipeline")
    for prop, value in (("combine_static_meshes", False), ("build_nanite", False)):
        try:
            meshes.set_editor_property(prop, value)
        except Exception:  # (not present in every engine build; checked on the result below)
            pass
    pipe.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("force_all_mesh_as_type", u.InterchangeForceMeshType.IFMT_STATIC_MESH)
    common.set_editor_property("recompute_normals", False)
    common.set_editor_property("use_full_precision_u_vs", True)
    stack = u.InterchangePipelineStackOverride()
    stack.add_pipeline(pipe)
    task = u.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = folder
    task.automated = True
    task.save = True
    task.replace_existing = True
    task.options = stack
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    found = meshes_in(folder, model["nodes"])
    m = material(folder, model)
    for mesh in found.values():
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.get_editor_property("enabled"):
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        mesh.set_material(0, m)
        if not ASSETS.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError("Cannot save " + mesh.get_path_name())
