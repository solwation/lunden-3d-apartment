"""Add the alternate L1007 curtain and blind poses to its existing interaction map."""
import hashlib
from pathlib import Path

import unreal as u
import player_parts as pp

ZONE = "/Game/Lunden/Generated/l1007-window-coverings/Level_l1007-window-coverings"
LISTENER = "/Game/Lunden/Interaction/BP_LundenInteractionListener"
CONTROLLER = "/Game/Lunden/Generated/Interaction/BP_LundenWindowCoveringListener"
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
EVENT = "OnInteractableChanged"
TARGET = "lunden:window-covering"
LISTENS = TARGET + "-listener"
DRAWN = TARGET + ":drawn"
PICK = TARGET + ":use"
ALTERNATE = TARGET + ":alternate-of:"


def tags(actor):
    return {str(t) for t in actor.tags}


def controller():
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assets, bp_lib = pp.ASSETS, pp.BP
    if assets.does_asset_exist(CONTROLLER):
        bp = assets.load_asset(CONTROLLER)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == signature:
            return bp.generated_class()
        if EVENT in map(str, bp_lib.list_graph_names(bp)):
            bp_lib.remove_function_graph(bp, EVENT)
    else:
        listener = assets.load_blueprint_class(LISTENER)
        if not listener:
            raise RuntimeError("Build the regular interaction listener before the window coverings")
        bp = bp_lib.create_blueprint_asset_with_parent(CONTROLLER, listener)
    graph = bp_lib.add_function_override(bp, EVENT)
    if not graph:
        raise RuntimeError("Could not override " + EVENT)
    editor = pp.GRAPH.get_graph_editor(graph)
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    owner = pp.out(entry, "Source")
    g.branch(g.pure("Actor:ActorHasTag", target=owner, Tag=TARGET))
    attached = g.pure("Actor:GetAttachedActors", target=owner, result="OutActors")
    item, _, _ = g.loop(attached)
    drawn = g.pure("Actor:ActorHasTag", target=item, Tag=DRAWN)
    pick = g.pure("Actor:ActorHasTag", target=item, Tag=PICK)
    active = g.op("EqualEqual_BoolBool", A=pp.out(entry, "IsOpen"), B=drawn)
    visible = g.op("BooleanAND", A=active, B=g.op("Not_PreBool", A=pick))
    g.run("Actor:SetActorHiddenInGame", target=item, bNewHidden=g.op("Not_PreBool", A=visible))
    g.run("Actor:SetActorEnableCollision", target=item, bNewActorEnableCollision=g.op("BooleanAND", A=active, B=pick))
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", signature)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + CONTROLLER)
    return bp.generated_class()


def alternate_meshes(rows):
    if not rows:
        return {}
    if not u.EditorLoadingAndSavingUtils.load_map(ZONE):
        raise RuntimeError("Import the generated window covering pose zone first")
    edits = u.get_editor_subsystem(u.EditorActorSubsystem)
    imported = {str(a.tags[0]): a for a in edits.get_all_level_actors() if isinstance(a, u.StaticMeshActor) and a.tags}
    alternates = {}
    for row in rows:
        for part in row["parts"]:
            source = imported[part["alternate"]]
            comp = source.static_mesh_component
            alternates[part["alternate"]] = (comp.static_mesh, source.get_actor_transform(),
                                              comp.get_editor_property("cast_shadow"))
    return alternates


def attach(child, parent):
    rule = u.AttachmentRule.KEEP_WORLD
    child.attach_to_actor(parent, "", rule, rule, rule, False)
    if child.get_attach_parent_actor() != parent:
        raise RuntimeError("Could not attach " + child.get_name() + " to " + parent.get_name())


def pick_box(edits, actor, part, bounds, drawn, active):
    pick = edits.spawn_actor_from_class(u.TriggerBox, u.Vector(*bounds["centre"]))
    pick.set_actor_label(part + " use")
    pick.tags = [u.Name("window-covering-use:" + part), u.Name(PICK)] + ([u.Name(DRAWN)] if drawn else [])
    box = pick.get_component_by_class(u.BoxComponent)
    box.set_mobility(u.ComponentMobility.MOVABLE)
    # A nearly flat sheet must have depth to be picked.
    box.set_box_extent(u.Vector(*(max(0.5, v) for v in bounds["half"])))
    box.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    box.set_editor_property("generate_overlap_events", False)
    response = u.CollisionResponseType
    box.set_collision_response_to_all_channels(response.ECR_IGNORE)
    box.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, response.ECR_BLOCK)
    pick.set_actor_hidden_in_game(True)
    pick.set_actor_enable_collision(active)
    attach(pick, actor)


def match_raster_path(original, alternate):
    source = original.static_mesh_component
    target = alternate.static_mesh_component
    # The companion GLB uses an opaque placeholder. After the real L1007 material
    # is assigned, keep the original's raster path for translucent or tagged meshes.
    raster = (source.get_editor_property("disallow_nanite")
              or not source.static_mesh.get_editor_property("nanite_settings").enabled)
    if target.get_editor_property("disallow_nanite") == raster:
        return False
    target.set_editor_property("disallow_nanite", raster)
    return True


def build(rows, edits, by_id, alternates, listener):
    """Return the extra printed panels for the original material controller and whether the map changed."""
    if not rows:
        return {}, False
    existing = {str(a.tags[0]): a for a in by_id.values() if TARGET in tags(a)}
    expected = {"interact:" + row["id"] for row in rows}
    if existing:
        if existing.keys() != expected or LISTENS not in by_id:
            raise RuntimeError("Rebuild the base interaction level after changing the source coverage")
        mixed = {part["original"]: by_id[part["alternate"]] for row in rows for part in row["parts"]}
        updated = [match_raster_path(by_id[ident], alternate) for ident, alternate in mixed.items()]
        return mixed, any(updated)
    door = pp.ASSETS.load_blueprint_class(DOOR)
    listener_actor = edits.spawn_actor_from_class(listener, u.Vector(0, 0, 0))
    listener_actor.tags = [u.Name(LISTENS)]
    mixed = {}
    for row in rows:
        centre = u.Vector(*row["parts"][0]["rest"]["centre"])
        actor = edits.spawn_actor_from_class(door, centre)
        actor.set_actor_label(row["id"] + " interact")
        actor.tags = [u.Name("interact:" + row["id"]), u.Name(TARGET), u.Name("kind:" + row["kind"])]
        actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        for name, value in {"Id": row["id"], "Kind": 3, "TargetOpen": row["drawn"], "Seconds": 0,
                            "ClosedLocation": centre, "OpenLocation": centre,
                            "ClosedRotation": u.Rotator(), "OpenRotation": u.Rotator()}.items():
            actor.set_editor_property(name, value)
        for part in row["parts"]:
            original = by_id[part["original"]]
            mesh, transform, shadow = alternates[part["alternate"]]
            variant = edits.spawn_actor_from_class(u.StaticMeshActor, transform.translation, transform.rotation.rotator())
            variant.set_actor_scale3d(transform.scale3d)
            variant.set_actor_label(part["alternate"])
            variant.tags = [u.Name(part["alternate"]), u.Name(ALTERNATE + part["original"])]
            comp = variant.static_mesh_component
            match_raster_path(original, variant)
            comp.set_static_mesh(mesh)
            comp.set_editor_property("cast_shadow", shadow)
            for index, material in enumerate(original.static_mesh_component.get_materials()):
                comp.set_material(index, material)
            mixed[part["original"]] = variant
            for panel, pose, initial, drawn in ((original, "rest", True, row["drawn"]),
                                                 (variant, "change", False, not row["drawn"])):
                comp = panel.static_mesh_component
                comp.set_mobility(u.ComponentMobility.MOVABLE)
                panel.set_actor_hidden_in_game(not initial)
                panel.set_actor_enable_collision(False)
                if drawn:
                    panel.tags = list(panel.tags) + [u.Name(DRAWN)]
                attach(panel, actor)
                pick_box(edits, actor, str(panel.tags[0]), part.get(pose + "Pick", part[pose]), drawn, initial)
    u.log(f"LUNDEN_WINDOW_COVERINGS_OK {len(rows)} controls, {len(mixed)} alternate meshes")
    return mixed, True
