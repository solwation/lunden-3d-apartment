"""#2860: the patio's upholstery surfaces (Verona's fixed cushions and decorative cushions, the parasol's canopy) on the
L1007 receiver. Their nodes are in Level_l1007-uteplats, which the receiver in the L1007 interaction level may not
reference, so each slot is kept as the node's actor tag and the imported material it shows (FabricLateTags/Materials/
Of/Keys); furniture_fabric_graph.py ResolveFabricLate finds them at run time. Kept apart from furniture_fabric_assets.py,
whose own bytes sign every generated instance folder."""

import unreal as u

import furniture_fabric_assets as fabric_assets


def split(measured):
    """(the spec with only L1007's own upholstery surfaces, the patio's surfaces)."""
    upholstery = measured.get("upholstery")
    if not upholstery:
        return measured, []
    own = [s for s in upholstery["surfaces"] if s.get("zone", "l1007") == "l1007"]
    late = [s for s in upholstery["surfaces"] if s.get("zone", "l1007") != "l1007"]
    return {**measured, "upholstery": {**upholstery, "surfaces": own}}, late


def bind(receiver, upholstery, late):
    """Append the patio's surfaces to the receiver fabric_assets.bind filled; each choice's instance is made under the
    slot's own imported material, as for L1007's surfaces."""
    if not late:
        return
    get = receiver.get_editor_property
    mats = dict(get("FabricMaterials"))
    arrays = {name: list(get(name)) for name in ("FabricMeshes", "FabricIds", "FabricSurfaces", "FabricCatalogues",
                                                   "FabricLow", "FabricHigh", "FabricChoices", "FabricRevisions",
                                                   "FabricLateTags", "FabricLateMaterials", "FabricLateOf", "FabricLateKeys")}
    cooked, unbound = {}, []
    for spec in late:
        pairs = []
        for slot in spec["slots"]:
            path = f"/Game/Lunden/Generated/{spec['zone']}/Materials/{slot['key']}"
            material = u.load_asset(path)
            if not material:
                raise RuntimeError(f"The upholstery export names a missing material {path} ({spec['id']}/{spec['surface']})")
            pairs += [(node, material) for node in slot["nodes"]]
        for _, material in pairs:
            path = material.get_path_name()
            if path not in cooked:
                cooked[path] = fabric_assets.upholstery_variations(material, upholstery, smooth=spec.get("smooth", False))
        if any(cooked[m.get_path_name()] is None for _, m in pairs):
            unbound.append(spec["id"] + "/" + spec["surface"])
            continue
        index = len(arrays["FabricIds"])
        for node, material in pairs:
            key = "u:" + material.get_path_name()
            for choice, item in cooked[material.get_path_name()].items():
                mats[key + "/" + choice] = item
            arrays["FabricLateTags"].append(u.Name(node))
            arrays["FabricLateMaterials"].append(material)
            arrays["FabricLateOf"].append(index)
            arrays["FabricLateKeys"].append(key)
        for name, value in (("FabricMeshes", None), ("FabricIds", spec["id"]), ("FabricSurfaces", spec["surface"]),
                            ("FabricCatalogues", "klädsel"), ("FabricLow", u.Vector(1, 1, 1)),
                            ("FabricHigh", u.Vector(-1, -1, -1)), ("FabricChoices", "original"), ("FabricRevisions", 0)):
            arrays[name].append(value)  # (an empty box: found by the part it hits; ResolveFabricLate fills the mesh)
        u.log(f"LUNDEN_FURNITURE_UPHOLSTERY {spec['id']}/{spec['surface']}: {len(pairs)} late slots in {spec['zone']}")
    receiver.set_editor_property("FabricMaterials", mats)
    for name, value in arrays.items():
        receiver.set_editor_property(name, value)
    u.log(f"LUNDEN_FURNITURE_UPHOLSTERY late: {len(late) - len(unbound)} patio surfaces; unbound {unbound}")
