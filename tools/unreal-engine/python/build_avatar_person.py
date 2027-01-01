"""#3530: Foundry's shared person, /Game/Lunden/Avatar/Person/, built headless from avatar-person.json and the files that
`node tools/unreal-engine/avatar-person.mjs --out unreal/Lunden/Saved/avatar-person` writes.

Assets (one owner, #3530): SKM_LundenPerson_{man,woman,child}_{body,clothes} on the looks' skeleton (SK_LundenLook), their pictures T_LundenPerson*,
M_LundenPersonSkin with one instance per figure (MI_LundenPersonSkin_*), M_LundenPersonEyes and M_LundenPersonPlain. The clothes wear M_LundenLook.
Nothing in the game refers to them yet: players keep the earlier figure. tests/capture_avatar_person.py shows the two side by side.

Run after build_avatar_looks.py (it makes the skeleton and M_LundenLook):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_avatar_person.py [--force | --check]
"""
import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avatar_person  # noqa: E402
import build_avatar_looks as looks  # noqa: E402  (its GLB import and material binding; nothing of it is built)

FOLDER = "/Game/Lunden/Avatar/Person"
GLB_DIR = looks.PROJECT / "Saved/avatar-person"
SKIN, EYES, PLAIN = (FOLDER + "/" + name for name in ("M_LundenPersonSkin", "M_LundenPersonEyes", "M_LundenPersonPlain"))
TAG = "Lunden.Person"
ASSETS, MATS, TOOLS = u.EditorAssetLibrary, u.MaterialEditingLibrary, u.AssetToolsHelpers.get_asset_tools()
AGAIN = f"run node tools/unreal-engine/avatar-person.mjs --out {GLB_DIR}"


def instance(figure):
    return FOLDER + "/MI_LundenPersonSkin_" + figure


def packages(data):
    return [SKIN, EYES, PLAIN] + [FOLDER + "/" + name for name in data["textures"]] + [instance(f) for f in data["figures"]] + [
        FOLDER + "/" + mesh["name"] for f in data["figures"].values() for mesh in f["meshes"].values()]


def stamp():
    return hashlib.sha256(b"".join(Path(p).read_bytes().replace(b"\r\n", b"\n") for p in (__file__, avatar_person.__file__, avatar_person.DATA))).hexdigest()


def texture(name, pixels):
    path = FOLDER + "/" + name
    if ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), TAG) == pixels:
        return ASSETS.load_asset(path)
    source = GLB_DIR / (name + ".png")
    if not source.exists():
        raise RuntimeError(f"{source} is missing: {AGAIN}")
    task = u.AssetImportTask()
    task.filename, task.destination_path = str(source), FOLDER
    task.automated = task.replace_existing = task.save = True
    TOOLS.import_asset_tasks([task])
    tex = ASSETS.load_asset(path)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    if "Relief" in name:  # green points along +V, as Unreal's own normal maps do
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
    ASSETS.set_metadata_tag(tex, TAG, pixels)
    ASSETS.save_loaded_asset(tex, only_if_is_dirty=False)
    return tex


def material(path, code, colours, roughness, picture=None, relief=None, two_sided=False):
    """One of the person's materials, filled anew in place: a Custom node for the colour with the UV sets and the named colours it reads."""
    mat = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else TOOLS.create_asset(path.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    MATS.delete_all_material_expressions(mat)
    for flag in ("used_with_skeletal_mesh", "used_with_morph_targets"):
        mat.set_editor_property(flag, True)
    mat.set_editor_property("two_sided", two_sided)

    def node(kind, x, y, **props):
        made = MATS.create_material_expression(mat, kind, x, y)
        for key, value in props.items():
            made.set_editor_property(key, value)
        return made

    def connect(a, pin, b, name):
        if not MATS.connect_material_expressions(a, pin, b, name):
            raise RuntimeError(f"{path}: could not connect {name}")

    uvs = [node(u.MaterialExpressionTextureCoordinate, -1100, 120 * i, coordinate_index=i) for i in range(3)]
    inputs = {f"UV{i}": (uvs[i], "") for i in (1, 2) if f"UV{i}" in code}
    for i, (name, value) in enumerate(colours.items()):
        inputs[name] = (node(u.MaterialExpressionVectorParameter, -1100, 400 + 200 * i, parameter_name=name, default_value=u.LinearColor(*value, 1.0)), "")
    for name, tex, kind in (("Picture", picture, u.MaterialSamplerType.SAMPLERTYPE_COLOR), ("Relief", relief, u.MaterialSamplerType.SAMPLERTYPE_NORMAL)):
        if tex:
            sample = node(u.MaterialExpressionTextureSampleParameter2D, -750, -300 if name == "Picture" else 700, parameter_name=name, texture=tex, sampler_type=kind)
            connect(uvs[0], "", sample, "UVs")
            if name == "Picture":
                inputs[name] = (sample, "RGBA")
            elif not MATS.connect_material_property(sample, "RGB", u.MaterialProperty.MP_NORMAL):
                raise RuntimeError(f"{path}: no normal")
    colour = node(u.MaterialExpressionCustom, -350, 0, code=code, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    looks.avatar_life._custom_inputs(colour, list(inputs))
    for name, (source, pin) in inputs.items():
        connect(source, pin, colour, name)
    rough = node(u.MaterialExpressionConstant, -350, 300, r=roughness)
    if not MATS.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR) or not MATS.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS):
        raise RuntimeError(f"{path}: no colour or roughness")
    MATS.recompile_material(mat)
    ASSETS.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def skin_instance(figure, parent, picture, relief):
    path = instance(figure)
    made = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else TOOLS.create_asset(
        path.rsplit("/", 1)[1], FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MATS.set_material_instance_parent(made, parent)
    for name, tex in (("Picture", picture), ("Relief", relief)):
        MATS.set_material_instance_texture_parameter_value(made, name, tex)
    MATS.update_material_instance(made)
    ASSETS.save_loaded_asset(made, only_if_is_dirty=False)
    return made


def mesh(row, skeleton, materials):
    path, source = FOLDER + "/" + row["name"], GLB_DIR / (row["name"] + ".glb")
    have = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if not have or ASSETS.get_metadata_tag(have, TAG) != row["sha256"]:
        if not source.exists() or hashlib.sha256(source.read_bytes()).hexdigest() != row["sha256"]:
            raise RuntimeError(f"{source} is missing or stale: {AGAIN}")
        looks.PIECES = FOLDER  # where import_glb puts it
        paths = looks.import_glb(source, skeleton)
        have = ASSETS.load_asset(path)
        if not have or have.skeleton.get_path_name() != skeleton.get_path_name():
            raise RuntimeError(f"{row['name']} did not import onto {looks.LOOK_SKELETON}: {paths}")
    missing = set(row["morphs"]) - set(map(str, have.get_all_morph_target_names()))
    if missing:
        raise RuntimeError(f"{row['name']} lacks the morph targets {sorted(missing)}")
    slots = list(have.get_editor_property("materials"))
    names = [str(s.get_editor_property("imported_material_slot_name")) for s in slots]
    if sorted(names) != sorted(materials):
        raise RuntimeError(f"{row['name']} has the slots {names}, not {list(materials)}")
    for slot, name in zip(slots, names):
        slot.set_editor_property("material_interface", materials[name])
    have.set_editor_property("materials", slots)
    ASSETS.set_metadata_tag(have, TAG, row["sha256"])
    ASSETS.save_loaded_asset(have, only_if_is_dirty=False)


def main(argv):
    data, spec = avatar_person.load(), stamp()
    missing = [p for p in packages(data) if not ASSETS.does_asset_exist(p)]
    have = None if missing else ASSETS.get_metadata_tag(ASSETS.load_asset(SKIN), "Lunden.PersonSpec")
    if "--check" in argv and have != spec:
        raise RuntimeError(f"the shared person is out of date: missing {missing}, spec {have} != {spec}")
    if have == spec and "--force" not in argv:
        u.log("LUNDEN_AVATAR_PERSON_OK")
        return
    for path in (looks.LOOK_SKELETON, looks.MATERIAL):
        if not ASSETS.does_asset_exist(path):
            raise RuntimeError(f"{path} is missing: run build_avatar_looks.py first")
    skeleton, cloth = ASSETS.load_asset(looks.LOOK_SKELETON), ASSETS.load_asset(looks.MATERIAL)
    pictures = {name: texture(name, row["pixels"]) for name, row in data["textures"].items()}
    first, palette = next(iter(data["figures"].values())), data["palette"]
    skin = material(SKIN, avatar_person.skin_hlsl(), {"Skin": palette["skin"][1], "Brow": palette["brow"][1]}, 0.58, pictures[first["skin"]], pictures[first["relief"]])
    eyes = material(EYES, avatar_person.eyes_hlsl(), {"Iris": palette["iris"][0]}, 0.24, pictures[first["iris"]])
    plain = material(PLAIN, avatar_person.plain_hlsl(), {}, 0.85, two_sided=True)
    for name, figure in data["figures"].items():
        own = skin_instance(name, skin, pictures[figure["skin"]], pictures[figure["relief"]])
        mesh(figure["meshes"]["body"], skeleton, dict(zip(data["slots"], (own, eyes, plain))))
        mesh(figure["meshes"]["clothes"], skeleton, {"M_LundenLook": cloth})
    ASSETS.save_asset(looks.LOOK_SKELETON, only_if_is_dirty=True)
    ASSETS.set_metadata_tag(skin, "Lunden.PersonSpec", spec)  # last: a build that stopped halfway is not up to date
    ASSETS.save_loaded_asset(skin, only_if_is_dirty=False)
    u.log(f"LUNDEN_AVATAR_PERSON_OK built {len(packages(data))} assets")


if __name__ == "__main__":
    main(sys.argv[1:])
