"""#3530: Foundry's shared person, /Game/Lunden/Generated/AvatarPerson/, built headless from avatar-person.json, avatar-person-pieces.json and the files that
`node tools/unreal-engine/avatar-person.mjs --out unreal/Lunden/Saved/avatar-person` and the same with avatar-person-pieces.mjs write.

Assets (one owner, #3530): SKM_LundenPerson_{man,woman,child}_{body,clothes} on the looks' skeleton (SK_LundenLook), their pictures T_LundenPerson*,
M_LundenPersonSkin with one instance per figure (MI_LundenPersonSkin_*), M_LundenPersonEyes and M_LundenPersonPlain. The pieces
SKM_LundenPerson_*_{hair,brows,beard,top,bottom,shoes,socks,glasses,hat}* wear M_LundenHair, M_LundenLook, M_LundenLookLens and the figure's skin.
person_look.py puts them on the players; build_avatar_looks.py runs this builder before the component. tests/capture_avatar_person.py shows the two side by side.

Run after build_avatar_looks.py (it makes the skeleton and M_LundenLook):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_avatar_person.py [--force | --check]
"""
import hashlib
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avatar_person  # noqa: E402
import build_avatar_looks as looks  # noqa: E402  (its GLB import and material binding; nothing of it is built)

FOLDER = "/Game/Lunden/Generated/AvatarPerson"
GLB_DIR = looks.PROJECT / "Saved/avatar-person"
SKIN, EYES, PLAIN = (FOLDER + "/" + name for name in ("M_LundenPersonSkin", "M_LundenPersonEyes", "M_LundenPersonPlain"))
TAG = "Lunden.Person"
MASKS = ("T_LundenPersonBeard", "T_LundenPersonMarks", "T_LundenPersonMakeup")
ASSETS, MATS, TOOLS = u.EditorAssetLibrary, u.MaterialEditingLibrary, u.AssetToolsHelpers.get_asset_tools()
AGAIN = f"run node tools/unreal-engine/avatar-person.mjs --out {GLB_DIR} and avatar-person-pieces.mjs with the same --out"
VECTOR_PINS = {"BeardPaint": "RGBA", "Marks": "RGBA", "Makeup": "RGBA"}  # (the node's first output has no alpha)
SKIN_VECTORS = {"Beard": (0.02, 0.015, 0.01, 1.0), "BeardPaint": (0.0, 0.0, 0.0, 0.0), "Marks": (0.0, 0.0, 0.0, 0.0),
                "Lips": (0.0, 0.0, 0.0, 1.0), "Makeup": (0.0, 0.0, 0.0, 0.0)}  # no beard, freckles, moles or make-up


def instance(figure):
    return FOLDER + "/MI_LundenPersonSkin_" + figure


def packages(data, pieces):
    return [SKIN, EYES, PLAIN] + [FOLDER + "/" + name for name in {**data["textures"], **pieces["textures"]}] + [instance(f) for f in data["figures"]] + [
        FOLDER + "/" + mesh["name"] for f in data["figures"].values() for mesh in f["meshes"].values()] + [FOLDER + "/" + p["mesh"] for p in pieces["pieces"]]


def stamp():
    return hashlib.sha256(b"".join(Path(p).read_bytes().replace(b"\r\n", b"\n") for p in (__file__, avatar_person.__file__, avatar_person.DATA, avatar_person.PIECES))).hexdigest()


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
    elif name in MASKS:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    ASSETS.set_metadata_tag(tex, TAG, pixels)
    ASSETS.save_loaded_asset(tex, only_if_is_dirty=False)
    return tex


def material(path, code, colours, roughness, pictures=None, scalars=(), normal=None, two_sided=False):
    """One of the person's materials, filled anew in place: a Custom node for the colour with the UV sets, the named vectors, scalars and pictures
    {name: (texture, sampler type)} it reads, and one for the normal (`normal`, its code)."""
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

    def custom(text, y):
        made = node(u.MaterialExpressionCustom, -350, y, code=text, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        used = [name for name in inputs if re.search(rf"\b{name}\b", text)]
        looks.avatar_life._custom_inputs(made, used)
        for name in used:
            connect(*inputs[name], made, name)
        return made

    uvs = [node(u.MaterialExpressionTextureCoordinate, -1100, 120 * i, coordinate_index=i) for i in range(3)]
    inputs = {f"UV{i}": (uvs[i], "") for i in (1, 2)}
    for i, (name, value) in enumerate(colours.items()):
        inputs[name] = (node(u.MaterialExpressionVectorParameter, -1100, 400 + 200 * i, parameter_name=name, default_value=u.LinearColor(*(list(value) + [1.0])[:4])), VECTOR_PINS.get(name, ""))
    for i, name in enumerate(scalars):
        inputs[name] = (node(u.MaterialExpressionScalarParameter, -1400, 400 + 120 * i, parameter_name=name, default_value=0.0), "")
    for i, (name, (tex, kind)) in enumerate((pictures or {}).items()):
        sample = node(u.MaterialExpressionTextureSampleParameter2D, -750, -300 + 280 * i, parameter_name=name, texture=tex, sampler_type=kind)
        connect(uvs[0], "", sample, "UVs")
        inputs[name] = (sample, "RGB" if kind == u.MaterialSamplerType.SAMPLERTYPE_NORMAL else "RGBA")
    rough = node(u.MaterialExpressionConstant, -350, 300, r=roughness)
    wires = [(custom(code, 0), u.MaterialProperty.MP_BASE_COLOR), (rough, u.MaterialProperty.MP_ROUGHNESS)] + ([(custom(normal, 450), u.MaterialProperty.MP_NORMAL)] if normal else [])
    for source, prop in wires:
        if not MATS.connect_material_property(source, "", prop):
            raise RuntimeError(f"{path}: no {prop}")
    MATS.recompile_material(mat)
    ASSETS.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def skin_pictures(data, pieces, name, pictures):
    """The pictures of a figure's skin; a child's old ones are its own."""
    figure, kinds = data["figures"][name], u.MaterialSamplerType
    old, relief = f"T_LundenPersonSkin_{name}_old", "T_LundenPersonRelief_old"
    grown = old in pieces["textures"]
    return {"Picture": (pictures[figure["skin"]], kinds.SAMPLERTYPE_COLOR), "OldPicture": (pictures[old if grown else figure["skin"]], kinds.SAMPLERTYPE_COLOR),
            "BeardMask": (pictures[MASKS[0]], kinds.SAMPLERTYPE_MASKS), "MarksMask": (pictures[MASKS[1]], kinds.SAMPLERTYPE_MASKS), "MakeupMask": (pictures[MASKS[2]], kinds.SAMPLERTYPE_MASKS),
            "Relief": (pictures[figure["relief"]], kinds.SAMPLERTYPE_NORMAL), "OldRelief": (pictures[relief if grown else figure["relief"]], kinds.SAMPLERTYPE_NORMAL)}


def skin_instance(figure, parent, pictures):
    path = instance(figure)
    made = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else TOOLS.create_asset(
        path.rsplit("/", 1)[1], FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MATS.set_material_instance_parent(made, parent)
    for name, (tex, _) in pictures.items():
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
    looks.extend_small_bounds(have)
    ASSETS.set_metadata_tag(have, TAG, row["sha256"])
    ASSETS.save_loaded_asset(have, only_if_is_dirty=False)


def main(argv):
    data, pieces, spec = avatar_person.load(), avatar_person.load(avatar_person.PIECES), stamp()
    missing = [p for p in packages(data, pieces) if not ASSETS.does_asset_exist(p)]
    have = None if missing else ASSETS.get_metadata_tag(ASSETS.load_asset(SKIN), "Lunden.PersonSpec")
    if "--check" in argv and have != spec:
        raise RuntimeError(f"the shared person is out of date: missing {missing}, spec {have} != {spec}")
    if have == spec and "--force" not in argv:
        u.log("LUNDEN_AVATAR_PERSON_OK")
        return
    for path in (looks.LOOK_SKELETON, looks.MATERIAL, looks.LENS_MATERIAL, looks.avatar_hair.MATERIAL):
        if not ASSETS.does_asset_exist(path):
            raise RuntimeError(f"{path} is missing: run build_avatar_looks.py first")
    skeleton, cloth = ASSETS.load_asset(looks.LOOK_SKELETON), ASSETS.load_asset(looks.MATERIAL)
    pictures = {name: texture(name, row["pixels"]) for name, row in {**data["textures"], **pieces["textures"]}.items()}
    first, palette = next(iter(data["figures"])), data["palette"]
    skin = material(SKIN, avatar_person.skin_hlsl(), {"Skin": palette["skin"][1], "Brow": palette["brow"][1], **SKIN_VECTORS}, 0.58, skin_pictures(data, pieces, first, pictures), ("Old",), avatar_person.relief_hlsl())
    eyes = material(EYES, avatar_person.eyes_hlsl(), {"Iris": palette["iris"][0]}, 0.24, {"Picture": (pictures[data["figures"][first]["iris"]], u.MaterialSamplerType.SAMPLERTYPE_COLOR)})
    plain = material(PLAIN, avatar_person.plain_hlsl(), {}, 0.85, two_sided=True)
    shared = {"M_LundenLook": cloth, "M_LundenLookLens": ASSETS.load_asset(looks.LENS_MATERIAL), "M_LundenHair": ASSETS.load_asset(looks.avatar_hair.MATERIAL)}
    for name, figure in data["figures"].items():
        own = skin_instance(name, skin, skin_pictures(data, pieces, name, pictures))
        mesh(figure["meshes"]["body"], skeleton, dict(zip(data["slots"], (own, eyes, plain))))
        mesh(figure["meshes"]["clothes"], skeleton, {"M_LundenLook": cloth})
        for piece in (p for p in pieces["pieces"] if p["figure"] == name):
            mesh({**piece, "name": piece["mesh"]}, skeleton, {slot: own if slot == data["slots"][0] else shared[slot] for slot in piece["slots"]})
    ASSETS.save_asset(looks.LOOK_SKELETON, only_if_is_dirty=True)
    ASSETS.set_metadata_tag(skin, "Lunden.PersonSpec", spec)  # last: a build that stopped halfway is not up to date
    ASSETS.save_loaded_asset(skin, only_if_is_dirty=False)
    u.log(f"LUNDEN_AVATAR_PERSON_OK built {len(packages(data, pieces))} assets")


if __name__ == "__main__":
    main(sys.argv[1:])
