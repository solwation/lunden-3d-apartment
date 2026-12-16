"""#2921: a cat figure's coat slots carry the export's src/catfur.js values (strand and sheen strength, the tail flag) on the
coat master with the fur step (import_courtyard_cat.py)."""

import re

import unreal as u


def check(mesh, fur, label):
    """Raise unless every slot of `mesh` matches `fur` (the export row's `fur`); return the slots' [strands, gloss, tail]."""
    edit = u.MaterialEditingLibrary
    seen = []
    for i in range(mesh.get_num_materials()):
        material = mesh.get_material(i)
        found = re.findall(r"material[-_](\d+)", material.get_name()) if material else []
        if not isinstance(material, u.MaterialInstanceConstant) or not found:
            raise RuntimeError(f"{label}: slot {i} is not an exported coat instance")
        want = [float(v) for v in fur["slots"][int(found[-1]) - 1]]
        got = [edit.get_material_instance_scalar_parameter_value(material, k) for k in ("FurStrands", "FurGloss", "FurTail")]
        base = material.get_base_material()
        streak = edit.get_material_default_scalar_parameter_value(base, "FurStreak")
        if any(abs(a - b) > 1e-5 for a, b in zip(got, want)) or abs(streak - fur["streak"]) > 1e-5:
            raise RuntimeError(f"{label}: slot {material.get_name()} has fur {got} (streak {streak}), the export {want} ({fur['streak']})")
        seen.append([round(v, 4) for v in got])
    return seen
