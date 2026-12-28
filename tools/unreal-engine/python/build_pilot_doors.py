"""Build the pilot's L1007 door sublevel with the versioned Lunden interactable."""
import json
import math
from pathlib import Path
import sys
import unreal as u

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
GRAPH = u.BlueprintGraphEditor
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor.BP_LundenSwingDoor_C"
SOURCE = "/Game/Lunden/Generated/l1007/Level_l1007"
TARGET = "/Game/Lunden/Generated/PilotDoors/Level_l1007_doors"


def blueprint(path, parent):
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path), False
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    folder, name = path.rsplit("/", 1)
    return u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory), True


def connect(src, output, dst, name):
    a, b = BP.find_output_pin(src, output), BP.find_input_pin(dst, name)
    if not a.is_valid() or not b.is_valid() or not a.try_create_connection(b):
        raise RuntimeError(f"Cannot connect {src.get_name()}.{output} to {dst.get_name()}.{name}")


def value(node, name, text):
    p = BP.find_input_pin(node, name)
    if not p.is_valid() or not p.set_pin_value(str(text)):
        raise RuntimeError(f"Cannot set {node.get_name()}.{name} to {text}")


def pos(node, x, y):
    if not node:
        raise RuntimeError(f"Could not create graph node at {x},{y}")
    BP.set_node_pos(node, u.IntPoint(x, y))
    return node


def call(graph, path, x, y):
    return pos(graph.add_call_function_node(path if path.startswith("/") else "/Script/Engine." + path), x, y)


def compile_save(bp, graph):
    BP.compile_blueprint(bp)
    if graph.list_nodes_with_errors() or not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Failed to compile/save " + bp.get_name())


def interaction_target(graph, entry, door, controller=None, seat_lid=False):
    """Build the same view trace and cast for UseDoor and the HUD's read-only prompt."""
    trace = call(graph, "KismetSystemLibrary:LineTraceSingle", 850, 0)
    if not entry.try_create_connection(BP.find_input_pin(trace, "execute")):
        raise RuntimeError("Could not wire UseDoor")
    camera = pos(graph.add_get_member_variable_node("PlayerCameraManager", "/Script/Engine.PlayerController"), 0, 260)
    eye = call(graph, "PlayerCameraManager:GetCameraLocation", 240, 185)
    aim = call(graph, "PlayerCameraManager:GetCameraRotation", 240, 370)
    for n in (eye, aim):
        connect(camera, "PlayerCameraManager", n, "self")
    view = call(graph, "KismetMathLibrary:MakeTransform", 485, 350)
    connect(eye, "ReturnValue", view, "Location")
    connect(aim, "ReturnValue", view, "Rotation")
    end = call(graph, "KismetMathLibrary:TransformLocation", 665, 270)
    connect(view, "ReturnValue", end, "T")
    value(end, "Location", "(X=220.0,Y=0.0,Z=0.0)")  # 2.2 metres, src/main.js
    connect(eye, "ReturnValue", trace, "Start")
    connect(end, "ReturnValue", trace, "End")
    pawn = call(graph, "Controller:K2_GetPawn", 260, 580)
    if controller is not None:
        for node in (camera, pawn):
            if not controller.try_create_connection(BP.find_input_pin(node, "self")):
                raise RuntimeError(f"Could not wire interaction controller to {node.get_name()}")
    ignore = graph.create_node_from_name("Utilities|Array|MakeArray", u.Vector2D(535, 565), [])
    connect(ignore, "Array", trace, "ActorsToIgnore")
    connect(pawn, "ReturnValue", ignore, "[0]")
    hit = call(graph, "GameplayStatics:BreakHitResult", 1090, 250)
    connect(trace, "OutHit", hit, "Hit")
    blocked = pos(graph.add_branch_node(), 1090, 0)
    connect(trace, "then", blocked, "execute")
    connect(trace, "ReturnValue", blocked, "Condition")
    # The movable blocking box is parented directly to the Blueprint hinge.
    owner = call(graph, "Actor:GetAttachParentActor", 1350, 270)
    connect(hit, "HitActor", owner, "self")
    cast = graph.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(1580, 0), [])
    if not cast or not graph.retarget_node_class(cast, u.Actor, door):
        raise RuntimeError("Could not configure the pilot door cast")
    connect(owner, "ReturnValue", cast, "Object")
    missed = BP.find_output_pin(blocked, "else")
    if not seat_lid:
        connect(blocked, "then", cast, "execute")
        return cast, missed

    # #3359: the lid directly under the seated player drops out of focus (src/main.js updateFocus).
    # All other hinges keep their ordinary priority, including when the pawn has no rest component.
    import player_parts as pp
    g = pp.Graph(graph, pp.out(blocked, "then"))
    g.x, g.y = 1350, 620
    player = pp.out(pawn, "ReturnValue")
    no_pawn = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=player))
    comp = g.pure("Actor:GetComponentByClass", target=player, ComponentClass=REST)
    as_rest = g.named("Utilities|Casting|CastToActorComponent")
    if not graph.retarget_node_class(as_rest, u.ActorComponent.static_class(), u.load_class(None, REST)):
        raise RuntimeError("Could not configure the seat lid check")
    g.step(as_rest)
    pp.link(comp, pp.inp(as_rest, "Object"))
    other = g.branch(g.pure(REST + ":IgnoresSeatLid", target=pp.cast_out(as_rest), result="Ignore",
                            Hinge=pp.out(owner, "ReturnValue")))
    for use in (no_pawn, pp.out(as_rest, "CastFailed"), other):
        pp.link(use, pp.inp(cast, "execute"))
    no_focus = graph.add_branch_node()
    value(no_focus, "Condition", "true")
    g.step(no_focus)
    pp.link(missed, pp.inp(no_focus, "execute"))
    return cast, pp.out(no_focus, "then")


HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"  # #2613, build_hand.py
HAND_TAG = "Lunden.HandGate"
FLASHLIGHT_TAG = "Lunden.FlashlightClick"
FURNITURE = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
FURNITURE_TAG = "Lunden.FurnitureGate"
REST = "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C"  # #2300, player_parts.py; built before the controller
REST_TAG = "Lunden.RestGate"  # #2917: UseDoor calls Rest.Use, the one use dispatcher
REST_GATE = "2"


def furniture_input(graph, entry, furniture):
    receiver = call(graph, "GameplayStatics:GetActorOfClass", -1600, 340)
    value(receiver, "ActorClass", FURNITURE)
    if not entry.try_create_connection(BP.find_input_pin(receiver, "execute")):
        raise RuntimeError("Could not wire the furniture lookup")
    selected = graph.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(-1330, 0), [])
    if not selected or not graph.retarget_node_class(selected, u.Actor.static_class(), furniture):
        raise RuntimeError("Could not cast to the furniture editor")
    connect(receiver, "ReturnValue", selected, "Object")
    connect(receiver, "then", selected, "execute")
    owner, = [str(pin.get_pin_name()) for pin in BP.list_output_pins(selected) if str(pin.get_pin_name()).startswith("As")]
    use = call(graph, FURNITURE + ":TryFurniture", -1100, 0)
    connect(selected, "then", use, "execute")
    connect(selected, owner, use, "self")
    taken = pos(graph.add_branch_node(), -910, 0)
    connect(use, "then", taken, "execute")
    connect(use, "Used", taken, "Condition")
    through = pos(graph.add_branch_node(), -770, 0)
    value(through, "Condition", "true")
    connect(taken, "else", through, "execute")
    connect(selected, "CastFailed", through, "execute")
    return BP.find_output_pin(through, "then")


def primary_click(bp, hand, already_wired, fresh):
    import player_parts as pp

    if "UsePrimaryClick" in map(str, BP.list_graph_names(bp)):
        graph = GRAPH.get_graph_editor_by_name(bp, "UsePrimaryClick")
        graph.remove_nodes([node for node in graph.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
        g = pp.Graph(graph, graph.find_graph_entry_pin(), bp)
    else:
        g, _ = pp.function(bp, "UsePrimaryClick")
    pawn = g.pure("Controller:K2_GetPawn")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    comp = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=HAND)
    as_hand = g.cast(comp, ["CastToActorComponent"], u.ActorComponent.static_class(), hand)
    # The cast and an unused click reconnect to the stock parameterless keyboard/gamepad route.
    cast, = [node for node in g.g.list_all_nodes() if node.get_class().get_name() == "K2Node_DynamicCast"]
    click = g.run(HAND + ":TryFlashlightClick", target=as_hand)
    unused = g.branch(pp.out(click, "Used"))
    fallback = g.fork(unused, 650).run(bp.generated_class().get_path_name() + ":UseClick")  # no rest (#2917)
    pp.link(pp.out(cast, "CastFailed"), pp.inp(fallback, "execute"))
    if already_wired:
        return
    events = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    if not fresh:
        # Replace our two legacy bindings and calls. Other input and lifecycle nodes stay intact.
        keys, calls = {}, []
        for node in events.list_all_nodes():
            kind = node.get_class().get_name()
            if kind not in {"K2Node_InputKey", "K2Node_CallFunction"}:
                continue
            title = str(BP.get_node_title(node)).partition("\n")[0].lower()
            name = "".join(character for character in title if character.isalpha())
            if kind == "K2Node_InputKey" and name in {"e", "leftmousebutton"}:
                if name in keys:
                    raise RuntimeError("The controller has duplicate legacy use key: " + title)
                keys[name] = node
            if kind == "K2Node_CallFunction" and name == "usedoor":
                calls.append(node)
        if set(keys) != {"e", "leftmousebutton"} or len(calls) != 2:
            raise RuntimeError(f"Expected the two owned legacy UseDoor bindings: keys={list(keys)}, calls={len(calls)}")
        events.remove_nodes([*keys.values(), *calls])
    BP.compile_blueprint(bp)
    bind_use_events(bp, events, mouse="UsePrimaryClick")


def bind_use_events(bp, events, mouse):
    for row, (key, method) in enumerate((("Input|KeyboardEvents|E", "UseDoor"),
                                         ("Input|MouseEvents|LeftMouseButton", mouse))):
        pressed = events.create_node_from_name(key, u.Vector2D(0, row * 220), [])
        use = call(events, bp.generated_class().get_path_name() + ":" + method, 310, row * 220)
        connect(pressed, "Pressed", use, "execute")


def use_function(bp, name, door, hand, furniture, rest, seat_lid):
    """One use dispatcher (#2917): the furniture editor, then BPC_LundenHand.TryUse (its Used ends the press), then the
    door the view trace hits, and with `rest` BPC_LundenRest.Use when no door is hit (stand up while resting, else a
    rumpled bed's TryMake or a rest spot; src/main.js's E: a focused thing first, then standUp). Nothing else calls
    TryUse or Rest.Use for a press, so one press reaches the hand exactly once; HandUses counts the calls for
    test_use_once.py."""
    import player_parts as pp

    existing = name in map(str, BP.list_graph_names(bp))
    if not existing:
        BP.add_function_graph(bp, name)
    graph = GRAPH.get_graph_editor_by_name(bp, name)
    if existing:
        # Keep the function entry so existing E, mouse and gamepad callers remain valid during compilation.
        graph.remove_nodes([node for node in graph.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
    entry = graph.find_graph_entry_pin()
    if furniture:
        entry = furniture_input(graph, entry, furniture)
    if hand:  # #2613: the hand first (take, put down); its Used stops the door and the rest
        comp = call(graph, "Actor:GetComponentByClass", -650, 700)
        connect(call(graph, "Controller:K2_GetPawn", -950, 700), "ReturnValue", comp, "self")
        BP.find_input_pin(comp, "ComponentClass").set_pin_value(HAND)
        as_hand = graph.create_node_from_name("Utilities|Casting|CastToActorComponent", u.Vector2D(-450, 0), [])
        if not as_hand or not graph.retarget_node_class(as_hand, u.ActorComponent.static_class(), hand):
            raise RuntimeError("Could not cast to the hand")
        connect(comp, "ReturnValue", as_hand, "Object")
        if not entry.try_create_connection(BP.find_input_pin(as_hand, "execute")):
            raise RuntimeError("Could not wire the hand")
        pin, = [x for x in BP.list_output_pins(as_hand) if str(x.get_pin_name()).startswith("As")]
        g = pp.Graph(graph, BP.find_output_pin(as_hand, "then"), bp)
        g.x, g.y = -200, 0
        g.set("HandUses", g.op("Add_IntInt", A=g.get("HandUses"), B=1))
        unused = g.branch(g.pure(HAND + ":TryUse", target=pin, result="Used"))
        merge = graph.add_branch_node()  # both ways on to the door end here
        BP.find_input_pin(merge, "Condition").set_pin_value("true")
        connect(as_hand, "CastFailed", merge, "execute")
        pp.link(unused, BP.find_input_pin(merge, "execute"))
        entry = BP.find_output_pin(merge, "then")
    cast, missed = interaction_target(graph, entry, door, seat_lid=seat_lid)
    toggle = call(graph, door.get_path_name() + ":ToggleDoor", 1860, 0)
    connect(cast, "then", toggle, "execute")
    result, = [str(pin.get_pin_name()) for pin in BP.list_output_pins(cast) if str(pin.get_pin_name()).startswith("As")]
    connect(cast, result, toggle, "self")
    if rest:  # #2917: no door hit: the rest (it no longer reads E itself)
        merge = pos(graph.add_branch_node(), 1860, 500)
        value(merge, "Condition", "true")
        connect(cast, "CastFailed", merge, "execute")
        pp.link(missed, BP.find_input_pin(merge, "execute"))
        r = pp.Graph(graph, BP.find_output_pin(merge, "then"), bp)
        r.x, r.y = 2100, 500
        found = r.pure("Actor:GetComponentByClass", target=r.pure("Controller:K2_GetPawn"), ComponentClass=REST)
        as_rest = r.cast(found, ["CastToActorComponent"], u.ActorComponent.static_class(), rest)
        r.run(REST + ":Use", target=as_rest)
    return graph


def controller_class(door, path):
    """The use input (E / left mouse / the pad's X) on a PlayerController. Since #2284 the controller is the production
    /Game/Lunden/Player/BP_LundenPlayerController, which build_player.py creates through this function. UseDoor (E and
    the pad's X through BPC_LundenGamepad's timer) includes the rest; UseClick (the left mouse when the flashlight
    does not take it) does not, as before #2917."""
    bp, fresh = blueprint(path, u.PlayerController)
    hand = u.load_class(None, HAND) if ASSETS.does_asset_exist(HAND.split(".")[0]) else None
    furniture = u.load_class(None, FURNITURE) if ASSETS.does_asset_exist(FURNITURE.split(".")[0]) else None
    rest = u.load_class(None, REST) if ASSETS.does_asset_exist(REST.split(".")[0]) else None
    gated = ASSETS.get_metadata_tag(bp, HAND_TAG) == "1"
    gate_version = "2" if furniture else "0"
    saved_version = ASSETS.get_metadata_tag(bp, FURNITURE_TAG) or "0"
    seat_lid = bool(rest and BP.find_graph(ASSETS.load_asset(REST.split(".")[0]), "IgnoresSeatLid"))
    rest_version = REST_GATE if seat_lid else ("1" if rest else "0")
    saved_rest = ASSETS.get_metadata_tag(bp, REST_TAG) or "0"
    wired = ASSETS.get_metadata_tag(bp, FLASHLIGHT_TAG) == "1"
    hand_bp = ASSETS.load_asset(HAND.split(".")[0]) if hand else None
    flashlight = hand_bp is not None and "TryFlashlightClick" in map(str, BP.list_graph_names(hand_bp))
    if (not fresh and (gated or not hand) and saved_version == gate_version and saved_rest == rest_version
            and (wired or not flashlight)):
        return bp.generated_class()
    import player_parts as pp
    pp.variables(bp, {"HandUses": pp.INT})
    BP.compile_blueprint(bp)
    graph = use_function(bp, "UseDoor", door, hand, furniture, rest, seat_lid)
    use_function(bp, "UseClick", door, hand, furniture, None, seat_lid)
    BP.compile_blueprint(bp)
    if hand:
        ASSETS.set_metadata_tag(bp, HAND_TAG, "1")
    ASSETS.set_metadata_tag(bp, FURNITURE_TAG, gate_version)
    ASSETS.set_metadata_tag(bp, REST_TAG, rest_version)
    if flashlight:
        primary_click(bp, hand, wired, fresh)
        ASSETS.set_metadata_tag(bp, FLASHLIGHT_TAG, "1")
    events = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    if fresh and not flashlight:
        bind_use_events(bp, events, mouse="UseClick")
    compile_save(bp, graph)
    if events.list_nodes_with_errors():
        raise RuntimeError("Controller input failed to compile")
    return bp.generated_class()


def yaw(degrees):
    return u.Rotator(roll=0, pitch=0, yaw=degrees)


def near(a, b):
    return abs((a - b + 180) % 360 - 180) < 0.1


def attach(actor, hinge):
    keep = u.AttachmentRule.KEEP_WORLD
    actor.attach_to_actor(hinge, "", keep, keep, keep, False)
    if actor.get_attach_parent_actor() != hinge:
        raise RuntimeError("Failed to attach " + actor.get_actor_label() + " to its hinge")


def build_level(door, measurements):
    data = json.loads(Path(measurements).read_text(encoding="utf8"))
    entries = [d for d in data["doors"] if d["zone"] == "l1007" and d["kind"] == "swing"]
    if not any(d["id"] == "door_l0_x80_z0" for d in entries):
        raise RuntimeError("Missing L1007 entrance")
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(SOURCE)
    if not world or not levels.save_map(world, TARGET):
        raise RuntimeError("Could not create the pilot copy of " + SOURCE)
    world = levels.load_map(TARGET)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    by_id = {str(a.tags[0]): a for a in actors.get_all_level_actors() if a.tags}
    for entry in entries:
        leaf = by_id[entry["id"]]
        xyz = entry["hinge"]["unreal"]
        pivot = u.Vector(*xyz)
        placed = leaf.get_actor_location()
        if math.dist((placed.x, placed.y, placed.z), xyz) > 1.0:
            raise RuntimeError("Imported hinge differs from source: " + entry["id"])
        # The imported leaf's local +Y points from the hinge to the latch.
        heading = leaf.get_actor_rotation().yaw + 90
        closed, opened = entry["closed"]["unrealYaw"], entry["open"]["unrealYaw"]
        if not (near(heading, closed) or near(heading, opened)):
            raise RuntimeError(f"Unexpected initial pose {entry['id']}: {heading}")
        hinge = actors.spawn_actor_from_class(door, pivot, yaw(heading))
        hinge.set_actor_label(entry["id"] + " hinge")
        hinge.tags = [u.Name("pilot-door:" + entry["id"]), u.Name("interact:" + entry["id"]), u.Name("kind:move")]
        hinge.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        hinge.set_editor_property("Id", entry["id"])
        hinge.set_editor_property("Kind", 0)  # BP_LundenSwingDoor's moving door/window
        hinge.set_editor_property("ClosedLocation", pivot)
        hinge.set_editor_property("OpenLocation", pivot)
        # Original #2246 pilot exports predate the per-door duration.
        hinge.set_editor_property("Seconds", entry.get("seconds", 1 / 1.8))
        hinge.set_editor_property("OpenRotation", yaw(opened))
        hinge.set_editor_property("ClosedRotation", yaw(closed))
        hinge.set_editor_property("TargetOpen", near(heading, opened))
        # Keep the original imported panels, glass and fittings. The strike stays on the jamb.
        parts = [leaf] + list(leaf.get_attached_actors(recursively_include_attached_actors=True))
        for part in parts:
            for comp in part.get_components_by_class(u.SceneComponent):
                comp.set_mobility(u.ComponentMobility.MOVABLE)
                if isinstance(comp, u.PrimitiveComponent):
                    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        attach(leaf, hinge)
        width, height = 100 * entry["width"], 100 * entry["height"]
        radians = math.radians(heading)
        centre = u.Vector(xyz[0] + width * math.cos(radians) / 2, xyz[1] + width * math.sin(radians) / 2, xyz[2] + height / 2)
        box = actors.spawn_actor_from_class(u.TriggerBox, centre, yaw(heading))
        box.set_actor_label(entry["id"] + " collision")
        box.tags = [u.Name("pilot-door-leaf:" + entry["id"])]
        comp = box.get_component_by_class(u.BoxComponent)
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_box_extent(u.Vector(width / 2, 2.5, height / 2))
        comp.set_collision_profile_name("BlockAllDynamic")
        comp.set_editor_property("generate_overlap_events", False)
        attach(box, hinge)
    if not levels.save_map(world, TARGET):
        raise RuntimeError("Could not save the playable door sublevel")
    u.log(f"LUNDEN_PILOT_DOORS_OK {len(entries)} hinges in {TARGET}")


if __name__ == "__main__":
    # The door controller moved to /Game/Lunden/Player/BP_LundenPlayerController (#2284); build_player.py builds it.
    door = u.load_class(None, DOOR)
    if not door:
        raise RuntimeError("Restore the versioned interactable from Git LFS before building the pilot: " + DOOR)
    build_level(door, sys.argv[1])
