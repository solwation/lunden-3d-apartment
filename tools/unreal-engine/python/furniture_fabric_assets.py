"""Cook every L1007 rug's web swatches while retaining each rug's imported material inputs (#2339, #2648), and one
material instance per choice of the web's `klädsel` catalogue on each upholstery surface's own imported material, and of
the `gardin` catalogue on each curtain's printed cloth (#2860)."""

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


def variations(original, spec, nanite, vertex=False):
    """`vertex` (#2860, the long-pile shag): the swatch is multiplied by the mesh's vertex colour, the web's shade-only
    tufts (src/furniture.js shagMaterial: vertexColors on a clone of the flat material)."""
    root, instances = material_chain(original)
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                           + json.dumps([spec, nanite] + ([True] if vertex else []), sort_keys=True).encode())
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
        colour, pin = sample, "RGB"
        if vertex:
            shade = MEL.create_material_expression(parent, u.MaterialExpressionVertexColor, -500, -300)
            colour, pin = MEL.create_material_expression(parent, u.MaterialExpressionMultiply, -250, -450), ""
            if not (MEL.connect_material_expressions(sample, "RGB", colour, "A")
                    and MEL.connect_material_expressions(shade, "", colour, "B")):
                raise RuntimeError("Could not shade the long-pile textile by its vertex colour")
        if not (MEL.connect_material_expressions(coords, "", sample, "UVs")
                and MEL.connect_material_property(colour, pin, u.MaterialProperty.MP_BASE_COLOR)):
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


GLTF_SWITCH = "bHasBaseColorTexture"  # Interchange's glTF master: the base colour texture branch
GLTF_RELIEF = "bHasNormalTexture"


def upholstery_variations(original, catalogue, channel=1, smooth=False):
    """One instance per catalogue choice under the surface's own imported glTF material: a plain choice turns the base
    colour texture off and sets the factor (src/upholstery.js apply: map null, colour); a pattern samples the web's
    canvas on TEXCOORD_1 (the uv1 the export keeps; `channel` 0: #3496's own meshes) at its repeat per metre, with a white factor.
    The original's relief (its glTF normal map) stays under every choice, as on the web; `smooth` (#3096: the surface replaces
    its details, src/upholstery.js) leaves it on the original alone."""
    names = {str(n) for n in MEL.get_vector_parameter_names(original)}
    switches = {str(n) for n in MEL.get_static_switch_parameter_names(original)}
    if "BaseColorFactor" not in names or GLTF_SWITCH not in switches:
        return None
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + original.get_path_name().encode()
                               + json.dumps([catalogue["choices"], channel, smooth], sort_keys=True).encode()).hexdigest()
    folder = DIR + "/Upholstery/" + original.get_name()[:40] + "_" + signature[:10]
    tools = u.AssetToolsHelpers.get_asset_tools()
    mats = {"original": original}
    for choice in catalogue["choices"]:
        if choice["id"] == "original":
            continue
        name = "MI_" + choice["id"].replace("-", "_")
        path = folder + "/" + name
        item = (ASSETS.load_asset(path) if ASSETS.does_asset_exist(path)
                else tools.create_asset(name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()))
        if not item:
            raise RuntimeError("Could not create " + path)
        if ASSETS.get_metadata_tag(item, STAMP) != signature:
            MEL.set_material_instance_parent(item, original)
            MEL.set_material_instance_vector_parameter_value(item, "BaseColorFactor", u.LinearColor(*choice["color"], 1.0))
            pattern = bool(choice.get("png"))
            MEL.set_material_instance_static_switch_parameter_value(item, GLTF_SWITCH, pattern)
            if smooth and GLTF_RELIEF in switches:
                MEL.set_material_instance_static_switch_parameter_value(item, GLTF_RELIEF, False)
            if pattern:
                MEL.set_material_instance_texture_parameter_value(item, "BaseColorTexture", texture(choice))
                MEL.set_material_instance_scalar_parameter_value(item, "BaseColorTexture_TexCoord", float(channel))
                rx, ry = choice["repeat"]
                MEL.set_material_instance_vector_parameter_value(item, "BaseColorTexture_OffsetScale",
                                                                 u.LinearColor(0.0, 0.0, rx, ry))
            MEL.update_material_instance(item)
            if MEL.get_material_instance_static_switch_parameter_value(item, GLTF_SWITCH) != pattern:
                raise RuntimeError("Could not apply " + path)
            save(item, signature)
        mats[choice["id"]] = item
    return mats


def upholstery_slots(by_id, spec):
    """(component, element) of every exported node and material key the surface owns."""
    found = []
    for slot in spec["slots"]:
        for node in slot["nodes"]:
            actor = by_id.get(node)
            if not actor:
                raise RuntimeError(f"The upholstery export names a missing node {node} ({spec['id']}/{spec['surface']})")
            for comp in actor.get_components_by_class(u.StaticMeshComponent):
                if not comp.static_mesh:
                    continue
                names = [str(m.get_editor_property("material_slot_name")) for m in comp.static_mesh.static_materials]
                for index in range(comp.get_num_materials()):
                    material = comp.get_material(index)
                    if (index < len(names) and names[index] == slot["key"]) or (material and material.get_name() == slot["key"]):
                        found.append((comp, index, material))
    return found


def curtain_variations(original, catalogue, repeat):
    """One instance per `gardin` choice under the curtain cloth's imported glTF material: the web's canvas replaces both the
    print's base colour and its emissive map (src/curtains.js fabricMap: map = emissiveMap) at the curtain's own repeat on
    the print's uv; the curtain light controller keeps driving EmissiveFactor on whichever instance is shown."""
    textures = {str(n) for n in MEL.get_texture_parameter_names(original)}
    if not {"BaseColorTexture", "EmissiveTexture"} <= textures:
        raise RuntimeError(f"The curtain print {original.get_path_name()} has no base colour and emissive texture: {sorted(textures)}")
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + original.get_path_name().encode()
                               + json.dumps([catalogue["choices"], repeat], sort_keys=True).encode()).hexdigest()
    folder = DIR + "/Curtains/" + original.get_name()[:40] + "_" + signature[:10]
    tools = u.AssetToolsHelpers.get_asset_tools()
    mats = {"original": original}
    for choice in catalogue["choices"]:
        if choice["id"] == "original":
            continue
        name = "MI_" + choice["id"].replace("-", "_")
        path = folder + "/" + name
        item = (ASSETS.load_asset(path) if ASSETS.does_asset_exist(path)
                else tools.create_asset(name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()))
        if not item:
            raise RuntimeError("Could not create " + path)
        if ASSETS.get_metadata_tag(item, STAMP) != signature:
            MEL.set_material_instance_parent(item, original)
            swatch = texture(choice)
            for slot in ("BaseColorTexture", "EmissiveTexture"):
                MEL.set_material_instance_texture_parameter_value(item, slot, swatch)
                MEL.set_material_instance_vector_parameter_value(item, slot + "_OffsetScale",
                                                                 u.LinearColor(0.0, 0.0, repeat[0], repeat[1]))
            MEL.update_material_instance(item)
            save(item, signature)
        mats[choice["id"]] = item
    return mats


def bind_curtains(hub, spec, panels_of, picks_of):
    """#2860: append the `gardin` surfaces to the hub that furniture_layout.bind filled. build_curtains calls this after
    window_coverings.build, because each curtain's moving alternate panels and pick boxes exist only then. Earlier
    `gardin` rows are dropped first, so a rebuild never doubles them. panels_of(node) gives every panel actor showing that
    exported cloth node; picks_of(actor) the pick boxes the aim ray hits for it."""
    prop = hub.get_editor_property
    keep = [i for i, c in enumerate(prop("FabricCatalogues")) if c != "gardin"]
    remap = {old: new for new, old in enumerate(keep)}
    rows = {name: [list(prop(name))[i] for i in keep] for name in
            ("FabricMeshes", "FabricIds", "FabricSurfaces", "FabricCatalogues", "FabricLow", "FabricHigh",
             "FabricChoices", "FabricRevisions")}
    slot_names = ("FabricSlotMeshes", "FabricSlotElements", "FabricSlotOf", "FabricSlotKeys")
    old_slots = list(zip(*(list(prop(name)) for name in slot_names)))
    slots = [list(s[:2]) + [remap[s[2]], s[3]] for s in old_slots if s[2] in remap]
    aims = [(a, remap[i]) for a, i in zip(prop("FabricAimActors"), prop("FabricAimOf")) if i in remap]
    mats = {k: v for k, v in prop("FabricMaterials").items() if not k.startswith("g:")}
    aliases = {k: v for k, v in prop("FabricAliases").items() if not k.startswith("gardin|")}
    label_sets = dict(prop("FabricLabelSets").items())
    label_sets["gardin"] = catalogue_aliases(aliases, "gardin", spec["choices"])
    for row in spec["surfaces"]:
        found = []
        for slot in row["slots"]:
            for node in slot["nodes"]:
                for actor in panels_of(node):
                    comp = actor.static_mesh_component
                    material = comp.get_material(0)
                    if comp.get_num_materials() != 1 or not material or material.get_name() != slot["key"]:
                        raise RuntimeError(f"Curtain cloth slots changed: {row['id']} {node}")
                    found.append((comp, material))
        if not found:
            raise RuntimeError("No imported cloth for the curtain " + row["id"])
        index = len(rows["FabricIds"])
        for comp, material in found:
            key = "g:" + material.get_path_name()
            for choice, item in curtain_variations(material, spec, row["repeat"]).items():
                mats[key + "/" + choice] = item
            slots.append([comp, 0, index, key])
            aims.extend((pick, index) for pick in picks_of(comp.get_owner()))
        for name, value in (("FabricMeshes", found[0][0]), ("FabricIds", row["id"]), ("FabricSurfaces", row["surface"]),
                            ("FabricCatalogues", "gardin"), ("FabricLow", u.Vector(1, 1, 1)),
                            ("FabricHigh", u.Vector(-1, -1, -1)), ("FabricChoices", "original"), ("FabricRevisions", 0)):
            rows[name].append(value)
        u.log(f"LUNDEN_FURNITURE_CURTAIN {row['id']}/{row['surface']}: {len(found)} panels, "
              f"{sum(1 for _, i in aims if i == index)} picks, repeat {row['repeat']}")
    props = {**rows, "FabricMaterials": mats, "FabricAliases": aliases, "FabricLabelSets": label_sets,
             "FabricAimActors": [a for a, _ in aims], "FabricAimOf": [i for _, i in aims]}
    for name, column in zip(slot_names, zip(*slots)):
        props[name] = list(column)
    for key, value in props.items():
        hub.set_editor_property(key, value)
    from furniture_configure import curtain_names
    curtain_names(hub, spec)  # #3496
    u.log(f"LUNDEN_FURNITURE_CURTAINS bound {rows['FabricCatalogues'].count('gardin')} curtains, "
          f"{len(spec['choices']) - 1} choices")


def catalogue_aliases(aliases, catalogue, choices):
    for choice in choices:
        for alias in (choice["name"].lower(), choice["id"]):
            if aliases.setdefault(catalogue + "|" + alias, choice["id"]) != choice["id"]:
                raise RuntimeError("Ambiguous textile name " + alias)
    return " · ".join(choice["name"] for choice in choices)


def pile_actor(actors, rug, mesh, transform, label):
    """#2860: a long-pile mesh of the zone l1007-rug-pile, hidden on its rug (attached, so it follows a moved rug)."""
    actor = actors.spawn_actor_from_class(u.StaticMeshActor, transform.translation, transform.rotation.rotator())
    actor.set_actor_label(label)
    actor.set_actor_transform(transform, False, False)
    comp = actor.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_visibility(False)
    keep = u.AttachmentRule.KEEP_WORLD
    actor.attach_to_actor(rug, "", keep, keep, keep, False)
    if actor.get_attach_parent_actor() != rug:
        raise RuntimeError("Could not attach " + label)
    return comp


def bind_piles(receiver, by_id, measured, piles, rows, mats, aliases, label_sets):
    """#2860: each rug's Lugg surface (a row of its own after the rugs, with no slot and no floor box: the aimed rug's
    textile row hands a Lugg choice to it) and its long-pile meshes. The shag's choices are `<rug>|shag/<textile choice>`:
    the imported shag material for Original, else the rug's swatches times the tufts' vertex shade. The receiver's
    RenderPile shows the flat mesh, the shag or the plush and lifts the rug's top (furniture_fabric_graph.py). `tall` is the
    textile with a mesh of its own: the plush, or another rug in this one's place (#3525, src/furniture.js printedRug)."""
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    receivers = {r.get_editor_property("FurnitureId"): r for r in receiver.get_editor_property("Receivers")}
    meshes, ids, surfaces, catalogues, low, high = rows
    pile = {name: [] for name in ("PileTextile", "PileRow", "PileFlat", "PileShag", "PileTall", "PileTallChoice", "PileTallLift",
                                  "PileShagKeys", "PileReceiver", "PileLift")}
    height = None
    for spec in measured["surfaces"]:
        row = spec.get("pile")
        if not row:
            raise RuntimeError("The export has no long pile for " + spec["id"] + ": re-export (#2860)")
        if height not in (None, row["lift"]):
            raise RuntimeError("The rugs' long piles differ in height")
        height = row["lift"]
        textile_row = ids.index(spec["id"])
        flat = meshes[textile_row]
        rug = by_id[spec["model"]]
        shag_mesh, transform = piles[row["shag"]]
        shag = pile_actor(actors, rug, shag_mesh, transform, spec["id"] + " lång lugg")
        nanite = shag_mesh.get_editor_property("nanite_settings").enabled
        key = spec["id"] + "|shag"
        for choice, material in variations(shag.get_material(0), spec, nanite, vertex=True).items():
            mats[key + "/" + choice] = material
        tall = None
        if row.get("tall"):
            tall_mesh, transform = piles[row["tall"]["node"]]
            tall = pile_actor(actors, rug, tall_mesh, transform, spec["id"] + " " + row["tall"]["name"])
        names = catalogue_aliases(aliases, "lugg", row["choices"])
        label_sets.setdefault("lugg", names)
        pile["PileTextile"].append(textile_row)
        pile["PileRow"].append(len(ids))
        pile["PileFlat"].append(flat)
        pile["PileShag"].append(shag)
        pile["PileTall"].append(tall)
        pile["PileTallChoice"].append(row["tall"]["choice"] if tall else "")
        pile["PileTallLift"].append(float(row["tall"]["lift"]) if tall else 0.0)
        pile["PileShagKeys"].append(key)
        if spec["id"] not in receivers:
            raise RuntimeError("No layout receiver for the rug " + spec["id"])
        pile["PileReceiver"].append(receivers[spec["id"]])
        pile["PileLift"].append(0.0)
        meshes.append(flat)
        ids.append(spec["id"])
        surfaces.append(row["surface"])
        catalogues.append("lugg")
        low.append(u.Vector(1, 1, 1))  # empty: never aimed at directly
        high.append(u.Vector(-1, -1, -1))
        u.log(f"LUNDEN_FURNITURE_PILE {spec['id']}: shag {row['shag']} nanite={nanite}"
              f" tall={row['tall']['node'] if row.get('tall') else None} lift {row['lift']} cm")
    pile["PileHeight"] = float(height)
    return pile


def bind(receiver, by_id, measured, piles=None):
    """Every rug and upholstery surface goes to one receiver. Materials are keyed `<slot key>/<choice>`; the per-surface
    arrays share an index, and each slot names its surface (FabricSlotOf)."""
    mats, aliases, label_sets = {}, {}, {}
    meshes, ids, surfaces, catalogues, low, high = [], [], [], [], [], []
    slot_meshes, slot_elements, slot_of, slot_keys = [], [], [], []
    for spec in measured["surfaces"]:
        textile = surface_mesh(by_id, spec)
        mesh = textile.static_mesh
        nanite = mesh.get_editor_property("nanite_settings").enabled and not textile.get_editor_property("disallow_nanite")
        for key, material in variations(textile.get_material(0), spec, nanite).items():
            mats[spec["id"] + "/" + key] = material
        # #2860, #3525: a rug with a textile that is a mesh of its own (the living room's Blågrå långlugg, the rug with flowers
        # in Sovrum 3) has a catalogue of its own
        tall = (spec.get("pile") or {}).get("tall")
        catalogue = "matta" if not tall else "matta|" + tall["choice"]
        choices = spec["choices"] + ([{"id": tall["choice"], "name": tall["name"]}] if tall else [])
        names = catalogue_aliases(aliases, catalogue, choices)
        if label_sets.setdefault(catalogue, names) != names:
            raise RuntimeError("Rug catalogues differ in their flat choices; " + spec["id"] + " needs its own labels")
        box = mesh.get_bounding_box()
        slot_meshes.append(textile)
        slot_elements.append(0)
        slot_of.append(len(ids))
        slot_keys.append(spec["id"])
        meshes.append(textile)
        ids.append(spec["id"])
        surfaces.append("textile")
        catalogues.append(catalogue)
        low.append(box.min)
        high.append(box.max)
        u.log(f"LUNDEN_FURNITURE_FABRIC {spec['id']}: {len(spec['choices'])} choices on {textile.get_owner().get_actor_label()}"
              f" nanite={nanite} unported={spec['unported']}")
    pile = bind_piles(receiver, by_id, measured, piles or {}, (meshes, ids, surfaces, catalogues, low, high), mats, aliases,
                      label_sets)
    for catalogue in [c for c in label_sets if c.startswith("matta")]:  # (the Lugg choices are named on the rug too)
        label_sets[catalogue] += " · " + label_sets["lugg"]
    upholstery = measured.get("upholstery")
    if upholstery:
        label_sets["klädsel"] = catalogue_aliases(aliases, "klädsel", upholstery["choices"])
        cooked, unbound = {}, []
        for spec in upholstery["surfaces"]:
            slots = upholstery_slots(by_id, spec)
            if not slots:
                raise RuntimeError(f"No imported slot for the upholstery surface {spec['id']}/{spec['surface']}")
            keys = []
            for comp, index, material in slots:
                path = material.get_path_name()
                if path not in cooked:
                    cooked[path] = upholstery_variations(material, upholstery, smooth=spec.get("smooth", False))
                keys.append(None if cooked[path] is None else "u:" + path)
            if None in keys:
                unbound.append(spec["id"] + "/" + spec["surface"])
                continue
            for (comp, index, material), key in zip(slots, keys):
                for choice, item in cooked[material.get_path_name()].items():
                    mats[key + "/" + choice] = item
                slot_meshes.append(comp)
                slot_elements.append(index)
                slot_of.append(len(ids))
                slot_keys.append(key)
            meshes.append(slots[0][0])
            ids.append(spec["id"])
            surfaces.append(spec["surface"])
            catalogues.append("klädsel")
            low.append(u.Vector(1, 1, 1))  # empty: found by the part it hits, not by a floor box
            high.append(u.Vector(-1, -1, -1))
            u.log(f"LUNDEN_FURNITURE_UPHOLSTERY {spec['id']}/{spec['surface']}: {len(slots)} slots, uv1={spec['uv1']}")
        u.log(f"LUNDEN_FURNITURE_UPHOLSTERY bound {sum(c == 'klädsel' for c in catalogues)} surfaces, "
              f"{len([v for v in cooked.values() if v])} materials; unbound {unbound}")
    props = {"FabricActor": meshes[0].get_owner(), "FabricId": ids[0], "FabricSurface": surfaces[0],
             "FabricMaterials": mats, "FabricAliases": aliases, "FabricLabels": label_sets.get("matta", ""),
             "FabricLabelSets": label_sets, "FabricMeshes": meshes, "FabricIds": ids, "FabricSurfaces": surfaces,
             "FabricCatalogues": catalogues, "FabricLow": low, "FabricHigh": high,
             "FabricChoices": ["original"] * len(ids), "FabricRevisions": [0] * len(ids), "FabricIndex": 0,
             "FabricSlotMeshes": slot_meshes, "FabricSlotElements": slot_elements, "FabricSlotOf": slot_of,
             "FabricSlotKeys": slot_keys, "FabricAimActors": [], "FabricAimOf": [], "FabricShown": ["original"] * len(ids),
             **pile}
    for key, value in props.items():
        receiver.set_editor_property(key, value)
