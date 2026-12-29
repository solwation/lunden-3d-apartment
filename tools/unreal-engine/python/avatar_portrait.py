"""Import the original project's Olof portrait and build its two vertex-colour materials."""
import hashlib
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import olof_portrait

FOLDER = "/Game/Lunden/Avatar/Looks"
MESH = FOLDER + "/Pieces/SKM_LundenOlofPortrait"
TEXTURE = FOLDER + "/T_OlofPortrait"
SKIN = FOLDER + "/M_OlofPortraitSkin"
PLAIN = FOLDER + "/M_OlofPortraitPlain"
ASSETS = u.EditorAssetLibrary
MATS = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def build_material(path, texture=None):
    if ASSETS.does_asset_exist(path):
        mat = ASSETS.load_asset(path)
        MATS.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(path.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)
    mat.set_editor_property("two_sided", True)
    vertex = MATS.create_material_expression(mat, u.MaterialExpressionVertexColor, -650, 200)
    color, channel = vertex, ""
    if texture:
        sample = MATS.create_material_expression(mat, u.MaterialExpressionTextureSample, -650, 0)
        sample.texture = texture
        product = MATS.create_material_expression(mat, u.MaterialExpressionMultiply, -410, 40)
        MATS.connect_material_expressions(sample, "RGB", product, "A")
        MATS.connect_material_expressions(vertex, "", product, "B")
        color = MATS.create_material_expression(mat, u.MaterialExpressionMultiply, -200, 80)
        color.set_editor_property("const_b", 4.0)
        MATS.connect_material_expressions(product, "", color, "A")
        channel = ""
    if not MATS.connect_material_property(color, channel, u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError(f"No portrait colour connected on {path}")
    rough = MATS.create_material_expression(mat, u.MaterialExpressionConstant, -200, 180)
    rough.set_editor_property("r", 0.75)
    MATS.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MATS.recompile_material(mat)
    ASSETS.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def install(folder, skeleton, import_glb):
    source = olof_portrait.ROOT / "models/olof-portrait-desktop.glb"
    stamp = hashlib.sha256(source.read_bytes() + Path(olof_portrait.__file__).read_bytes() + Path(__file__).read_bytes()).hexdigest()
    if ASSETS.does_asset_exist(MESH) and ASSETS.get_metadata_tag(ASSETS.load_asset(MESH), "Lunden.Portrait") == stamp:
        return
    olof_portrait.generate(folder)
    task = u.AssetImportTask()
    task.filename = str(folder / "T_OlofPortrait.png")
    task.destination_path = FOLDER
    task.automated = task.replace_existing = task.save = True
    TOOLS.import_asset_tasks([task])
    tex = ASSETS.load_asset(TEXTURE)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    ASSETS.save_loaded_asset(tex, only_if_is_dirty=False)
    materials = {"OlofFace": build_material(SKIN, tex), "OlofPlain": build_material(PLAIN)}
    paths = import_glb(folder / "SKM_LundenOlofPortrait.glb", skeleton)
    mesh = ASSETS.load_asset(MESH)
    if not mesh or mesh.skeleton != skeleton:
        raise RuntimeError(f"Portrait did not import on the player skeleton: {paths}")
    slots = list(mesh.get_editor_property("materials"))
    if [str(s.get_editor_property("imported_material_slot_name")) for s in slots] != list(materials):
        raise RuntimeError("The portrait requires the face and plain slots in that order")
    for slot in slots:
        name = str(slot.get_editor_property("imported_material_slot_name"))
        slot.set_editor_property("material_interface", materials[name])
    mesh.set_editor_property("materials", slots)
    ASSETS.set_metadata_tag(mesh, "Lunden.Portrait", stamp)
    ASSETS.save_loaded_asset(mesh, only_if_is_dirty=False)
    u.log("LUNDEN_OLOF_PORTRAIT_IMPORTED")
