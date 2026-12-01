"""#2550: persist InstancedStaticMeshes usage on the Generated materials that instanced vegetation draws.

build_vegetation.py turns the meshes of the import zone `vegetation` into FoliageType_InstancedStaticMesh instances.
Their non-leaf slots (bark, birch bark, the hedge's vertex-coloured leaves, a double-sided shrub) keep the importer's
material instances under /Game/Lunden/Generated/vegetation/Materials/. Interchange saves those without the
InstancedStaticMeshes usage, so UE 5.8.4 logs "missing usage flag InstancedStaticMeshes! Default Material will be used
in game" and recompiles the instance at every editor start. Only the leaf master M_LundenFoliage set the usage.

The importer owns those packages (its stamp hashes every file), so it persists the usage while importing the zone
(`prepare_zone`), exactly like prepare_nanite_materials.py's Nanite usage, and `--check` verifies it. build_vegetation.py
checks every slot of its foliage meshes read-only (`check_folder`), which also covers the versioned leaf instances.

Authored packages (/Game/Lunden/ outside Generated/) and engine materials are never saved here: an authored or engine
material without the usage is an error to fix at its own builder.
"""
import hashlib
from pathlib import Path

GENERATED_ROOT = "/Game/Lunden/Generated/"
# build_vegetation.ZONE: the import zone whose meshes become foliage instances. Importing build_vegetation would run it.
ZONES = ("vegetation",)


def _unreal(unreal_mod=None):
    if unreal_mod is not None:
        return unreal_mod
    import unreal
    return unreal


def is_generated(path):
    return isinstance(path, str) and path.startswith(GENERATED_ROOT)


def signature():
    """Goes into the importer stamp of ZONES, so a changed rule re-imports only those zones."""
    return hashlib.sha256(b"instancedUsage-v1\0" + Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def usage_flag(unreal_mod=None):
    return _unreal(unreal_mod).MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES


def parent_chain(material, unreal_mod=None):
    """Ancestors from the direct parent up to the base Material, guarding against cycles."""
    u = _unreal(unreal_mod)
    ancestors, seen = [], {material.get_path_name()}
    current = material
    while isinstance(current, u.MaterialInstance):
        parent = current.get_editor_property("parent")
        if parent is None:
            break
        path = parent.get_path_name()
        if path in seen:
            break
        seen.add(path)
        ancestors.append(parent)
        current = parent
    return ancestors


def _save(asset, u):
    if not u.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def ensure_material(material, check_only=False, unreal_mod=None):
    """Persist MATUSAGE_INSTANCED_STATIC_MESHES on a material and any Generated base Material it derives from
    (Generated/HedgeMaterials/M_*, #2461). Returns the Generated package paths saved (always empty with check_only).
    A Generated instance must carry its own override: the editor enables a usage only for the running session while it
    draws a mesh, so has_material_usage alone can be true although nothing is saved."""
    u = _unreal(unreal_mod)
    mel = u.MaterialEditingLibrary
    usage = usage_flag(u)
    saved = []

    for ancestor in reversed(parent_chain(material, u)):
        anc_path = ancestor.get_path_name()
        if not is_generated(anc_path) or not isinstance(ancestor, u.Material) or mel.has_material_usage(ancestor, usage):
            continue
        if check_only:
            raise RuntimeError("Missing persisted InstancedStaticMeshes usage on generated master: " + anc_path)
        mel.set_base_material_usage(ancestor, usage, True)
        mel.recompile_material(ancestor)
        _save(ancestor, u)
        if not mel.has_material_usage(ancestor, usage):
            raise RuntimeError("Could not enable InstancedStaticMeshes usage on generated master: " + anc_path)
        saved.append(anc_path)

    path = material.get_path_name()
    generated = is_generated(path)
    instance = isinstance(material, u.MaterialInstanceConstant)
    needs_override = generated and instance

    def persisted():
        return mel.has_material_usage(material, usage) and (not needs_override or mel.has_material_usage_override(material, usage))

    if persisted():
        return saved
    if check_only:
        raise RuntimeError("Missing persisted InstancedStaticMeshes usage: " + path)
    if not generated:
        raise RuntimeError("Read-only material lacks InstancedStaticMeshes usage (fix it at its builder): " + path)
    if instance:
        mel.set_material_usage_override(material, usage, True, True)
        mel.update_material_instance(material)
    elif isinstance(material, u.Material):
        mel.set_base_material_usage(material, usage, True)
        mel.recompile_material(material)
    else:
        raise RuntimeError("Unsupported material type for InstancedStaticMeshes usage: " + path)
    _save(material, u)
    if not persisted():
        raise RuntimeError("Could not persist InstancedStaticMeshes usage: " + path)
    saved.append(path)
    return saved


def prepare_materials(materials, check_only=False, skip_keys=(), unreal_mod=None):
    """Prepare (or with check_only verify) every distinct material, in path order; skip_keys are material names."""
    skip = set(skip_keys)
    by_path = {mat.get_path_name(): mat for mat in materials if mat is not None and mat.get_name() not in skip}
    checked, saved = [], []
    for path in sorted(by_path):
        checked.append(path)
        for saved_path in ensure_material(by_path[path], check_only=check_only, unreal_mod=unreal_mod):
            if saved_path not in saved:
                saved.append(saved_path)
    return {"checked": checked, "saved": saved}


def mesh_materials(folder, unreal_mod=None):
    """Every slot material of the StaticMeshes under a content folder."""
    u = _unreal(unreal_mod)
    eal = u.EditorAssetLibrary
    if not eal.does_directory_exist(folder):
        raise RuntimeError("Missing meshes in " + folder)
    slots = []
    for path in eal.list_assets(folder, recursive=True, include_folder=False):
        mesh = eal.load_asset(path)
        if isinstance(mesh, u.StaticMesh):
            slots += [slot.get_editor_property("material_interface") for slot in mesh.get_editor_property("static_materials")]
    return [m for m in slots if m is not None]


def prepare_zone(zone, skip_keys=(), check_only=False, unreal_mod=None):
    """Prepare or check every slot material of Generated/<zone>/StaticMeshes for instanced drawing (the importer)."""
    u = _unreal(unreal_mod)
    result = prepare_materials(mesh_materials(f"{GENERATED_ROOT}{zone}/StaticMeshes", u), check_only, skip_keys, u)
    u.log(f"LUNDEN_INSTANCED_MATERIALS zone {zone}: {len(result['checked'])} materials checked, "
          f"{len(result['saved'])} saved{' (check)' if check_only else ''}")
    return result


def check_folder(folder, unreal_mod=None):
    """Read-only: every slot material of the meshes under folder (build_vegetation's foliage copies) has the usage."""
    u = _unreal(unreal_mod)
    result = prepare_materials(mesh_materials(folder, u), check_only=True, unreal_mod=u)
    u.log(f"LUNDEN_INSTANCED_MATERIALS {folder}: {len(result['checked'])} materials have persisted usage")
    return result
