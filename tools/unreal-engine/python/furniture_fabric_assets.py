"""Cook every L1007 rug's web swatches while retaining each rug's imported material inputs (#2339, #2648)."""

import base64
import hashlib
import json
from pathlib import Path

import unreal as u

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
DIR = "/Game/Lunden/Generated/Interaction/FurnitureTextile"
STAMP = "Lunden.FurnitureTextile"
ALBEDO = "LundenTextileSwatch"
NANITE = u.MaterialUsage.MATUSAGE_NANITE


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())
    return asset


def texture(choice, folder=DIR + "/Swatches"):
    # One texture per catalogue choice: every rug draws the same canvas and only scales it by its own UV repeat.
    name = "T_" + choice["id"].replace("-", "_")
    path = folder + "/" + name
    asset = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    data = base64.b64decode(choice["png"], validate=True)
    stamp = hashlib.sha256(data).hexdigest()
    if asset and ASSETS.get_metadata_tag(asset, STAMP) == stamp:
        return asset
    intermediate = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_intermediate_dir()))
    intermediate.mkdir(parents=True, exist_ok=True)
    file = intermediate / (name + ".png")
    file.write_bytes(data)
    task = u.AssetImportTask()
    task.filename, task.destination_path = str(file), folder
    task.automated, task.replace_existing, task.save = True, True, False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = ASSETS.load_asset(path)
    if not isinstance(asset, u.Texture2D):
        raise RuntimeError("Could not import textile " + choice["id"])
    asset.set_editor_property("srgb", True)
    for axis in ("address_x", "address_y"):
        asset.set_editor_property(axis, u.TextureAddress.TA_WRAP)
    return save(asset, stamp)


def material_chain(original):
    instances = []
    asset = original
    while isinstance(asset, u.MaterialInstanceConstant):
        instances.append(asset)
        asset = asset.get_editor_property("parent")
    if not isinstance(asset, u.Material) or asset.get_editor_property("use_material_attributes"):
        raise RuntimeError("The original rug material has no directly editable base colour: " + original.get_path_name())
    return asset, list(reversed(instances))


def duplicate(source, path):
    return ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else ASSETS.duplicate_asset(source.get_path_name(), path)


def variations(original, spec, nanite):
    root, instances = material_chain(original)
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                           + json.dumps([spec, nanite], sort_keys=True).encode())
    for source in [root, *instances]:
        package = source.get_path_name().split(".")[0]
        filename = u.PackageTools.package_name_to_filename(package, ".uasset")
        file = Path(u.Paths.convert_relative_path_to_full(filename))
        stamp.update(file.read_bytes())
    signature = stamp.hexdigest()
    folder = DIR + "/Surface_" + signature[:12]
    choices = [choice for choice in spec["choices"] if choice["id"] != "original"]
    tiles = {tuple(choice["repeat"]) for choice in choices}
    if len(tiles) != 1:
        raise RuntimeError(f"The swatches of {spec['id']} do not share the same UV repeat")
    width, length = tiles.pop()
    swatches = {choice["id"]: texture(choice) for choice in choices}
    parent = duplicate(root, folder + "/M_Fabric")
    if not parent:
        raise RuntimeError("Could not copy the original rug material")
    if ASSETS.get_metadata_tag(parent, STAMP) != signature:
        coords = MEL.create_material_expression(parent, u.MaterialExpressionTextureCoordinate, -760, -510)
        coords.set_editor_property("u_tiling", width)
        coords.set_editor_property("v_tiling", length)
        sample = MEL.create_material_expression(parent, u.MaterialExpressionTextureSampleParameter2D, -500, -510)
        sample.set_editor_property("parameter_name", u.Name(ALBEDO))
        sample.set_editor_property("texture", next(iter(swatches.values())))
        sample.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        if not (MEL.connect_material_expressions(coords, "", sample, "UVs")
                and MEL.connect_material_property(sample, "RGB", u.MaterialProperty.MP_BASE_COLOR)):
            raise RuntimeError("Could not connect the exported textile with its measured UV repeat")
        if nanite:
            MEL.set_base_material_usage(parent, NANITE, True)
        if errors := list(MEL.recompile_material(parent)):
            raise RuntimeError(f"Textile material errors: {errors}")
        save(parent, signature)
    for index, source in enumerate(instances):
        instance = duplicate(source, folder + "/MI_FabricParent_" + str(index))
        if ASSETS.get_metadata_tag(instance, STAMP) != signature:
            MEL.set_material_instance_parent(instance, parent)
            if nanite:
                MEL.set_material_usage_override(instance, NANITE, True, True)
            MEL.update_material_instance(instance)
            save(instance, signature)
        parent = instance

    mats = {"original": original}
    tools = u.AssetToolsHelpers.get_asset_tools()
    for key, swatch in swatches.items():
        name = "MI_" + key.replace("-", "_")
        path = folder + "/" + name
        item = (ASSETS.load_asset(path) if ASSETS.does_asset_exist(path)
                else tools.create_asset(name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()))
        if not item:
            raise RuntimeError("Could not create " + path)
        if ASSETS.get_metadata_tag(item, STAMP) != signature:
            MEL.set_material_instance_parent(item, parent)
            # UE-291403: the setter can report false after applying the override.
            MEL.set_material_instance_texture_parameter_value(item, ALBEDO, swatch)
            if nanite:
                MEL.set_material_usage_override(item, NANITE, True, True)
            MEL.update_material_instance(item)
            if MEL.get_material_instance_texture_parameter_value(item, ALBEDO) != swatch:
                raise RuntimeError("Could not apply " + key)
            save(item, signature)
        if nanite and not (MEL.has_material_usage_override(item, NANITE) and MEL.has_material_usage(item, NANITE)):
            raise RuntimeError("Nanite shader usage is missing for " + key)
        mats[key] = item
    return mats


def surface_mesh(by_id, spec):
    root = by_id.get(spec["model"])
    if not root or not root.actor_has_tag("webId:" + spec["id"]):
        raise RuntimeError("The textile export does not identify the rug " + spec["id"])
    parts = [root, *root.get_attached_actors(recursively_include_attached_actors=True)]
    surfaces = [comp for part in parts for comp in part.get_components_by_class(u.StaticMeshComponent)
                if comp.static_mesh and comp.get_material(0)]
    if len(surfaces) != 1:
        raise RuntimeError(f"Expected a single textile on {spec['id']}, found {len(surfaces)}")
    return surfaces[0]


def bind(receiver, by_id, measured):
    """All rug surfaces go to one receiver. Materials are keyed `<webId>/<choice>`; the per-surface arrays share an index."""
    mats, aliases, labels = {}, {}, None
    meshes, ids, low, high = [], [], [], []
    for spec in measured["surfaces"]:
        textile = surface_mesh(by_id, spec)
        mesh = textile.static_mesh
        nanite = mesh.get_editor_property("nanite_settings").enabled and not textile.get_editor_property("disallow_nanite")
        for key, material in variations(textile.get_material(0), spec, nanite).items():
            mats[spec["id"] + "/" + key] = material
        flat = [choice for choice in spec["choices"]]
        names = " · ".join(choice["name"] for choice in flat)
        if labels not in (None, names):
            raise RuntimeError("Rug catalogues differ in their flat choices; " + spec["id"] + " needs its own labels")
        labels = names
        for choice in flat:
            for alias in (choice["name"].lower(), choice["id"]):
                if aliases.setdefault(alias, choice["id"]) != choice["id"]:
                    raise RuntimeError("Ambiguous textile name " + alias)
        box = mesh.get_bounding_box()
        meshes.append(textile)
        ids.append(spec["id"])
        low.append(box.min)
        high.append(box.max)
        u.log(f"LUNDEN_FURNITURE_FABRIC {spec['id']}: {len(flat)} choices on {textile.get_owner().get_actor_label()}"
              f" nanite={nanite} unported={spec['unported']}")
    props = {"FabricActor": meshes[0].get_owner(), "FabricId": ids[0], "FabricSurface": "textile",
             "FabricMaterials": mats, "FabricAliases": aliases, "FabricLabels": labels,
             "FabricMeshes": meshes, "FabricIds": ids, "FabricLow": low, "FabricHigh": high,
             "FabricChoices": ["original"] * len(ids), "FabricRevisions": [0] * len(ids), "FabricIndex": 0}
    for key, value in props.items():
        receiver.set_editor_property(key, value)
