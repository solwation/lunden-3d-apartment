"""Install the local yard bicycle in the existing generated world interaction level."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import yard_bicycle_ride as ride
from build_interaction import DOOR, LISTENER, KIND_BUTTON, attach, box, interactable, visibility_pick, yaw
from build_network_peers import string_eq

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
SOURCE = "/Game/Lunden/Generated/omgivning/Level_omgivning"
TAG = "yard-bicycle:2357"
OWNER = "yard-bicycle:controller"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
LOADER = u.EditorLoadingAndSavingUtils
STAMP = "Lunden.YardBicycle"
ME = ride.ME


def marked(actor, name, role):
    if not actor:
        raise RuntimeError("Could not place " + name)
    actor.set_actor_label(name)
    actor.tags = [*actor.tags, u.Name(TAG), u.Name(role)]
    return actor


def source_model(bp):
    g, _ = pp.function(bp, "ShowRideModel", outputs=[("Ready", pp.BOOL)])
    first_ride = g.fork(g.branch(g.get("LeftSource")), 450)
    g.ret(Ready=True)
    g = first_ride
    g.run(ride.ARR + "Array_Clear", TargetArray=g.get("OriginalParts"))
    name, _, done = g.loop(g.get("PartTags"))
    source = g.node_of(ride.GAME + "GetAllActorsWithTag", Tag=name)
    found = pp.out(source, "OutActors")
    count = g.pure(ride.ARR + "Array_Length", TargetArray=found)
    g.branch(g.op("EqualEqual_IntInt", A=count, B=1))
    g.run(ride.ARR + "Array_Add", TargetArray=g.get("OriginalParts"), NewItem=g.item(found, 0))
    g = g.fork(done, 850)
    total = g.pure(ride.ARR + "Array_Length", TargetArray=g.get("OriginalParts"))
    missing = g.fork(g.branch(g.op("EqualEqual_IntInt", A=total, B=4)), 1200)
    missing.ret(Ready=False)
    g.ret(Ready=True)


def show_copies(bp):
    g, _ = pp.function(bp, "DetachModel")
    parts, _, done = g.loop(g.get("OriginalParts"))
    g.run("Actor:SetActorHiddenInGame", parts, bNewHidden=True)
    g = g.fork(done, 450)
    clones, _, done = g.loop(g.get("RideParts"))
    g.run("Actor:SetActorHiddenInGame", clones, bNewHidden=False)
    g.fork(done, 850).set("LeftSource", True)


def mount_graph(bp, spec):
    g, _ = pp.function(bp, "Mount")
    g.set("Controller", g.pure(ride.GAME + "GetPlayerController", PlayerIndex=0))
    owner = g.get("Controller")
    g.branch(ride.valid(g, owner))
    pawn = g.pure("Controller:K2_GetPawn", owner)
    character = g.cast(pawn, ("CastToCharacter",), u.Character.static_class())
    g.set("Rider", character)
    comp = g.get("CharacterMovement", ride.CHARACTER, character)
    g.set("Movement", comp)
    g.branch(g.pure("NavMovementComponent:IsMovingOnGround", comp))
    hand_path = pp.class_path(pp.HAND)
    hand = g.pure("Actor:GetComponentByClass", character, ComponentClass=hand_path)
    holding = pp.cast_component(g, hand, pp.HAND)
    g.branch(g.op("Less_IntInt", A=g.get("Held", hand_path, holding), B=0))
    capsule = g.get("CapsuleComponent", ride.CHARACTER, character)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", capsule)
    g.set("CentreHeight", ride.number(g, "Add", half, 2.5))
    reach = g.op("Vector_Distance", V1=ride.position(g), V2=ride.position(g, "Pick"))
    g.branch(ride.number(g, "LessEqual", reach, spec["motion"]["mountReach"]))
    g.run(ride.ARR + "Array_Clear", TargetArray=g.get("TraceIgnore"))
    for name in ("Rider", "Pick"):
        g.run(ride.ARR + "Array_Add", TargetArray=g.get("TraceIgnore"), NewItem=g.get(name))
    g.branch(pp.out(g.run(ME + "ShowRideModel"), "Ready"))
    start = g.op("SelectVector", A=g.get("Feet"), B=g.get("Departure"), bPickA=g.get("LeftSource"))
    # The source departure lies outside the rack. Only the player sweeps to it;
    # the rack's combined collision stays active throughout extraction.
    g.run("Actor:SetActorEnableCollision", g.get("Parking"), bNewActorEnableCollision=False)
    placed = g.run(ME + "TryRideStep", Feet=start, Angle=g.get("Heading"))
    refused = g.fork(g.branch(pp.out(placed, "Safe")), 800)
    refused.run("Actor:SetActorEnableCollision", refused.get("Parking"), bNewActorEnableCollision=refused.get("LeftSource"))
    g.run(ME + "DetachModel")
    g.run("MovementComponent:StopMovementImmediately", comp)
    g.run("CharacterMovementComponent:SetMovementMode", comp, NewMovementMode="MOVE_None", NewCustomMode=0)
    g.run("Controller:SetIgnoreMoveInput", owner, bNewMoveInput=True)
    g.run("Controller:SetControlRotation", owner, NewRotation=ride.rotation(g, g.get("Heading"), -14.3))
    g.set("Speed", 0)
    g.set("Active", True)
    g.run("Actor:SetActorTickEnabled", bEnabled=True)
    g.run(ME + "RideView")


def end_ride(bp):
    g, _ = pp.function(bp, "EndRide")
    g.branch(g.get("Active"))
    g.set("Active", False)
    g.set("Speed", 0)
    g.run("Actor:SetActorTickEnabled", bEnabled=False)
    parked = ride.vector(g, "Add", g.get("Feet"), ride.xyz((0, 0, 55)))
    g.run("Actor:K2_SetActorLocation", g.get("Pick"), NewLocation=parked, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorEnableCollision", g.get("Parking"), bNewActorEnableCollision=True)
    g.branch(ride.valid(g, g.get("Movement")))
    g.run("CharacterMovementComponent:SetMovementMode", g.get("Movement"),
          NewMovementMode="MOVE_Walking", NewCustomMode=0)
    owner = g.get("Controller")
    g.branch(ride.valid(g, owner))
    g.run("Controller:SetIgnoreMoveInput", owner, bNewMoveInput=False)
    g.run("Controller:SetControlRotation", owner, NewRotation=ride.rotation(g, g.get("Heading")))


def events(bp, spec):
    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(graph) for graph in BP.list_graph_names(bp)]:
        editor = pp.GRAPH.get_graph_editor_by_name(bp, event)
    else:
        editor = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    source = pp.out(entry, "Source")
    g.branch(string_eq(g, pp.out(entry, "Id"), spec["id"]))
    g.branch(ride.valid(g, source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    now = g.pure(ride.GAME + "GetTimeSeconds")
    g.branch(ride.number(g, "GreaterEqual", now, g.get("NextUseAt")))
    g.set("NextUseAt", ride.number(g, "Add", now, .18))
    mount = g.fork(g.branch(g.get("Active")), 750)
    g.run(ME + "Dismount")
    mount.run(ME + "Mount")

    g = pp.events(bp)
    pp.event(g, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickEnabled", bEnabled=False)
    tick = pp.event(g, bp, "Event Tick", "ReceiveTick", 540)
    g.branch(g.get("Active"))
    g.run(ME + "RideFrame", Delta=pp.out(tick, "DeltaSeconds"))
    pp.event(g, bp, "Event EndPlay", "ReceiveEndPlay", 1060)
    g.run(ME + "EndRide")


def build_class(spec, digest, check):
    bp = ASSETS.load_asset(ride.BLUEPRINT) if ASSETS.does_asset_exist(ride.BLUEPRINT) else None
    saved = ASSETS.get_metadata_tag(bp, STAMP) if bp else "missing"
    if saved == digest:
        return bp.generated_class()
    if check:
        raise RuntimeError(f"Build the measured yard bicycle before checking it: {saved[:12]} != {digest[:12]}")
    if not bp:
        listener = u.load_class(None, pp.class_path(LISTENER))
        bp = BP.create_blueprint_asset_with_parent(ride.BLUEPRINT, listener) if listener else None
        if not bp:
            raise RuntimeError("The yard bicycle needs the stock interaction listener")
    else:
        pp.events(bp)
        names = [str(graph) for graph in BP.list_graph_names(bp)]
        if "OnInteractableChanged" in names:
            editor = pp.GRAPH.get_graph_editor_by_name(bp, "OnInteractableChanged")
            editor.remove_nodes([node for node in editor.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(bp, name)
    obj = BP.get_object_reference_type
    pp.variables(bp, {
        "Active": pp.BOOL, "LeftSource": pp.BOOL, "Speed": pp.REAL, "LastSpeed": pp.REAL, "Step": pp.REAL,
        "CentreHeight": pp.REAL, "Heading": pp.REAL, "WantedHeading": pp.REAL, "NextUseAt": pp.REAL,
        "BeforeMove": pp.VEC, "Departure": pp.VEC, "Feet": pp.VEC, "PartTags": pp.array(pp.NAME),
        "Bike": obj(u.Actor.static_class()), "Pick": obj(u.Actor.static_class()), "Parking": obj(u.Actor.static_class()),
        "Rider": obj(u.Character.static_class()), "Controller": obj(u.PlayerController.static_class()),
        "Movement": obj(u.CharacterMovementComponent.static_class()), "TraceIgnore": pp.array(obj(u.Actor.static_class())),
        "RideParts": pp.array(obj(u.Actor.static_class())), "OriginalParts": pp.array(obj(u.Actor.static_class())),
    })
    for name in ("Bike", "Pick", "Parking", "Feet", "Heading", "Departure", "RideParts", "PartTags"):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    end_ride(bp)
    ride.install(bp, spec)
    source_model(bp)
    show_copies(bp)
    mount_graph(bp, spec)
    events(bp, spec)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    ASSETS.set_metadata_tag(bp, STAMP, digest)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the yard bicycle Blueprint")
    return bp.generated_class()


def original_parts(actors, spec):
    if not LOADER.load_map(SOURCE):
        raise RuntimeError("Import omgivning before binding its existing yard bicycle")
    by_id = {actor.get_name(): actor for actor in actors.get_all_level_actors()}
    existing = []
    for name in spec["parts"]:
        actor = by_id.get(name)
        mesh = actor.get_component_by_class(u.StaticMeshComponent) if actor else None
        if not mesh or not mesh.static_mesh or not actor.actor_has_tag(name):
            raise RuntimeError("Missing existing imported bicycle part " + name)
        existing.append((mesh.static_mesh, mesh.get_world_transform(),
                         [mesh.get_material(i) for i in range(mesh.get_num_materials())]))
    return existing


def place(actors, spec, cls, parts, digest):
    bike = marked(actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*spec["home"]), yaw(spec["yaw"])),
                  "Yard bicycle pose", "yard-bicycle:pose")
    bike.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    bike.set_actor_enable_collision(False)
    x, y, z = spec["home"]
    motion = spec["motion"]
    half_length = max(-motion["rear"], motion["front"]) + motion["radius"]
    parking = box(actors, bike, "Parked bicycle collision", "yard-bicycle:parking",
                  (x, y, z + 49), (half_length, motion["radius"], 47), yaw(spec["yaw"]))
    marked(parking, "Parked bicycle collision", "yard-bicycle:body")
    parking_shape = parking.get_component_by_class(u.BoxComponent)
    parking_shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    parking_shape.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
    parking.set_actor_enable_collision(False)
    clones = []
    for index, (mesh, transform, materials) in enumerate(parts):
        copy = marked(actors.spawn_actor_from_class(u.StaticMeshActor, transform.translation),
                      f"Yard bicycle mesh {index + 1}", f"yard-bicycle:part-{index + 1}")
        component = copy.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(mesh)
        copy.set_actor_transform(transform, False, True)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        for slot, material in enumerate(materials):
            component.set_material(slot, material)
        copy.set_actor_hidden_in_game(True)
        attach(copy, bike)
        clones.append(copy)
    button = u.load_class(None, pp.class_path(DOOR))
    if not button:
        raise RuntimeError("Build the normal E interaction before the yard bicycle")
    use = interactable(actors, button, spec["id"], KIND_BUTTON, spec["pick"], yaw(0), TargetOpen=False, Seconds=.1)
    marked(use, "Cykla", "yard-bicycle:use")
    pick = visibility_pick(actors, use, "Cykla | E", "yard-bicycle:pick", spec["pick"], (7, 27, 29), yaw(0))
    marked(pick, "Cykla | E", "yard-bicycle:pick-surface")
    actor = marked(actors.spawn_actor_from_class(cls, u.Vector(*spec["home"])),
                   "Cykelgård vid Hus L", OWNER)
    actor.tags = [*actor.tags, u.Name(digest)]
    actor.set_editor_properties({"Bike": bike, "Pick": pick, "Parking": parking, "RideParts": clones, "PartTags": spec["parts"],
                                 "Feet": u.Vector(*spec["home"]), "Heading": spec["yaw"],
                                 "Departure": u.Vector(*spec["departure"])})


def build(check=False):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["yardBicycle"]
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    parts = original_parts(actors, spec)
    stamp = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    for path in (Path(__file__), Path(ride.__file__)):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    for mesh, transform, materials in parts:
        position, rotation, scale = transform.translation, transform.rotation, transform.scale3d
        pose = [position.x, position.y, position.z, rotation.x, rotation.y, rotation.z, rotation.w,
                scale.x, scale.y, scale.z]
        signature = (mesh.get_path_name(), pose, [m.get_path_name() if m else None for m in materials])
        stamp.update(json.dumps(signature).encode())
    digest = stamp.hexdigest()
    cls = build_class(spec, digest, check)
    world = LOADER.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the stock world interaction level before adding the yard bicycle")
    current = [actor for actor in actors.get_all_level_actors() if actor.actor_has_tag(TAG)]
    mounts = [actor for actor in current if actor.actor_has_tag(OWNER)]
    exact = (len(current) == 9 and len(mounts) == 1 and mounts[0].actor_has_tag(digest) and
             mounts[0].get_class() == cls and len(mounts[0].get_editor_property("RideParts")) == len(parts))
    if not exact:
        if check:
            raise RuntimeError("The ordinary world interaction level must bind one exact yard bicycle")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old yard bicycle")
        place(actors, spec, cls, parts, digest)
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the generated yard bicycle placements")
    u.log(f"LUNDEN_YARD_BICYCLE_OK source={spec['webId']} parts={len(parts)} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
