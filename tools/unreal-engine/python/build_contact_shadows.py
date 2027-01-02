"""#3095: lay the web's soft shade on the floor under every loose piece (contact_shadows.py) as decals in the L1007
interaction level. After build_interaction.py, whose furniture moves them by their tag (DecorTags). One material; an
instance per footprint size. --check builds nothing. Ends with LUNDEN_CONTACT_SHADOWS_OK."""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contact_shadows
from season_tags import season_tags

DIR = "/Game/Lunden/Generated/Interaction/ContactShadows"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
TAG = "lunden:contact-shadow"
STAMP = "Lunden.ContactShadow"
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def current(name, cls, stamp):
    path = f"{DIR}/{name}"
    found = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
    return found, isinstance(found, cls) and EAL.get_metadata_tag(found, STAMP) == stamp


def save(asset, stamp):
    EAL.set_metadata_tag(asset, STAMP, stamp)
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def material(spec, stamp, check):
    mat, ok = current("M_ContactShadow", u.Material, stamp)
    if ok:
        return mat
    if check:
        raise RuntimeError("Stale contact shadow material")
    if mat:
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_ContactShadow", DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    black = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, -200)
    black.set_editor_property("constant", u.LinearColor(0, 0, 0, 1))
    half = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -900, 150)
    half.set_editor_property("parameter_name", "Half")
    half.set_editor_property("default_value", u.LinearColor(50, 50, 0, 0))
    uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -900, 0)
    shade = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -500, 50)
    pins = []
    for name in ("UV", "Half"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    shade.set_editor_property("inputs", pins)
    shade.set_editor_property("code", contact_shadows.code(spec))
    shade.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    if not (MEL.connect_material_expressions(uv, "", shade, "UV") and MEL.connect_material_expressions(half, "", shade, "Half")
            and MEL.connect_material_property(black, "", u.MaterialProperty.MP_BASE_COLOR)
            and MEL.connect_material_property(shade, "", u.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("Could not wire the contact shadow material")
    errors = list(MEL.recompile_material(mat) or [])
    if errors:
        raise RuntimeError("Contact shadow material: " + "; ".join(str(e) for e in errors))
    save(mat, stamp)
    return mat


def instance(parent, half, stamp, check):
    name = "MI_ContactShadow_" + "_".join(str(round(h * 10)) for h in half)
    mi, ok = current(name, u.MaterialInstanceConstant, stamp)
    if ok:
        return mi
    if check:
        raise RuntimeError("Stale contact shadow size " + name)
    mi = mi or TOOLS.create_asset(name, DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    info = u.MaterialParameterInfo()
    info.set_editor_property("name", "Half")
    value = u.VectorParameterValue()
    value.set_editor_property("parameter_info", info)
    value.set_editor_property("parameter_value", u.LinearColor(half[0], half[1], 0, 0))
    mi.set_editor_property("vector_parameter_values", [value])
    MEL.update_material_instance(mi)
    save(mi, stamp)
    return mi


def main(argv):
    check = "--check" in argv
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    spec = contact_shadows.data(json.loads((project / "Import/measurements.json").read_text(encoding="utf-8")))
    rows = contact_shadows.rows(spec)
    stamp = hashlib.sha256(json.dumps(spec, sort_keys=True).encode() + b"".join(
        Path(p).read_bytes().replace(b"\r\n", b"\n") for p in (__file__, contact_shadows.__file__))).hexdigest()
    parent = material(spec, stamp, check) if rows else None
    for row in rows:
        row["material"] = instance(parent, row["half"], stamp, check)
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level before its contact shadows")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    old = list(u.GameplayStatics.get_all_actors_with_tag(world, TAG))
    stamp_tag = f"stamp:{stamp[:16]}"
    if len(old) == len(rows) and all(a.actor_has_tag(stamp_tag) for a in old):
        u.log(f"LUNDEN_CONTACT_SHADOWS_OK decals={len(rows)} unchanged")
        return
    if check:
        raise RuntimeError(f"Stale contact shadows in {LEVEL}: {len(old)} of {len(rows)}")
    for actor in old:
        actors.destroy_actor(actor)
    for row in rows:
        # a decal looks along its X: straight down, its Y along the piece's y
        actor = actors.spawn_actor_from_class(u.DecalActor, u.Vector(*row["centre"]), u.MathLibrary.make_rot_from_xy(u.Vector(0, 0, -1), u.Vector(*row["y"])))
        actor.set_actor_label("Kontaktskugga " + row["name"])
        actor.tags = [u.Name(t) for t in [TAG, row["tag"], stamp_tag] + season_tags({}, {"seasonal": row["seasonal"]} if row["seasonal"] else {})]
        decal = actor.get_component_by_class(u.DecalComponent)
        decal.set_editor_property("decal_size", u.Vector(*row["size"]))
        decal.set_decal_material(row["material"])
        size = decal.get_editor_property("decal_size")
        if max(abs(a - b) for a, b in zip((size.x, size.y, size.z), row["size"])) > .01:
            raise RuntimeError(f"The decal kept its size {size} instead of {row['size']}")
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)
    u.log(f"LUNDEN_CONTACT_SHADOWS_OK decals={len(rows)} sizes={len({r['half'] for r in rows})}")


if __name__ == "__main__":
    main(sys.argv[1:])
