"""Interchange art adapter for the Kanel skeletal export zone (#2344) and the other outdoor cats' zones (#2654, coat CAT_COAT).

#3552: the cats are Realism Foundry 3D's: their coat, markings and fur are modelled and coloured per vertex. The generated coat master is the
Lunden glTF master with the vertex colours multiplied in and skeletal usage; the coat shader of #2921 went with the web's."""

import hashlib
import json

import unreal as u

ZONE = "gard-kanel"
ASSETS = u.EditorAssetLibrary
COAT = "M_KanelCoat"
CAT_COAT = "M_OutdoorCatCoat"  # (#2654: the other cats' zones)


def one(asset_paths, cls, label, name=None):
    matches = [asset for asset in asset_paths if isinstance(asset, cls) and (name is None or asset.get_name().endswith(name))]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {label}, found {[asset.get_name() for asset in matches]}")
    return matches[0]


def has_coat_shader(master):
    """#3552: a master from before Foundry's cats: a Custom node on BaseColor."""
    return isinstance(u.MaterialEditingLibrary.get_material_property_input_node(master, u.MaterialProperty.MP_BASE_COLOR), u.MaterialExpressionCustom)


def coat_materials(rig, folder, overrides, coat=COAT):
    # Interchange's untextured glTF master ignores COLOR_0; reuse the Lunden coat-colour
    # multiply, with skeletal usage on a generated copy for this rig only.
    path = folder + "/" + coat
    existing = ASSETS.does_asset_exist(path)
    master = ASSETS.load_asset(path) if existing else ASSETS.duplicate_asset(
        "/Game/Lunden/Materials/M_LundenGltfVertexColor", path)
    if not master:
        raise RuntimeError("Run build_materials.py before importing Kanel's coat")
    edit = u.MaterialEditingLibrary
    usage = u.MaterialUsage.MATUSAGE_SKELETAL_MESH
    if existing and has_coat_shader(master):
        raise RuntimeError(f"{path} still has the old coat shader: re-import the zone with --force")
    if not existing or not edit.has_material_usage(master, usage):
        edit.set_base_material_usage(master, usage, True)
        edit.recompile_material(master)
        if not ASSETS.save_loaded_asset(master, only_if_is_dirty=False):
            raise RuntimeError("Could not save Kanel's generated coat master")
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant) or not material.get_path_name().startswith(folder + "/"):
            raise RuntimeError("Kanel requires its own generated glTF material instances")
        if material.get_base_material() == master:
            continue
        inherited = overrides(material)
        edit.set_material_instance_parent(material, master)
        material.set_editor_property("base_property_overrides", inherited)
        edit.set_material_usage_override(material, usage, True, True)
        edit.update_material_instance(material)
        if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
            raise RuntimeError("Could not save a generated coat material for Kanel")


def model_assets(folder, spec):
    paths = ASSETS.list_assets(folder, recursive=True) if ASSETS.does_directory_exist(folder) else []
    assets = [asset for path in sorted(paths) if (asset := ASSETS.load_asset(path))]
    rig = one(assets, u.SkeletalMesh, "Kanel rig")
    clips = [one(assets, u.AnimSequence, f"Kanel clip {row['name']}", row["name"]) for row in spec["clips"]]
    for clip, row in zip(clips, spec["clips"], strict=True):
        if abs(clip.get_play_length() - row["seconds"]) > 0.1:
            raise RuntimeError(f"The native clip length differs from the source for {row['name']}")
    return rig, clips, assets


def import_assets(glb_path, folder, spec, overrides, coat=COAT):
    task = u.AssetImportTask()
    task.filename = glb_path
    task.destination_path = folder
    task.automated = True
    task.save = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    rig, _, _ = model_assets(folder, spec)
    coat_materials(rig, folder, overrides, coat)


def fingerprint(folder, spec, coat=COAT):
    rig, clips, assets = model_assets(folder, spec)
    slots = [slot.get_editor_property("material_interface") for slot in rig.get_editor_property("materials")]
    material_paths = []
    for material in slots:
        if not isinstance(material, u.MaterialInstanceConstant):
            raise RuntimeError("Kanel requires generated glTF material instances")
        master = material.get_base_material()
        if not master or master.get_path_name() != f"{folder}/{coat}.{coat}":
            raise RuntimeError("Kanel's mesh has a slot without the generated coat master")
        if has_coat_shader(master):
            raise RuntimeError(f"{coat} still has the old coat shader (#2921): re-import the zone with --force")
        material_paths.append(material.get_path_name())
    if not material_paths:
        raise RuntimeError("Kanel's skeletal mesh has no coat material slots")
    art = {"assets": [(asset.get_path_name(), asset.get_class().get_name()) for asset in assets],
           "clips": [(clip.get_name(), round(clip.get_play_length(), 4)) for clip in clips], "coat": material_paths}
    return hashlib.sha256(json.dumps(art, sort_keys=True).encode("utf-8")).hexdigest(), 0, len(assets)
