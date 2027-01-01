"""#2285: make L1007's doors, windows, light switches and taps usable (successor of build_pilot_doors.py).

    run-python.ps1 tools/unreal-engine/python/build_interaction.py [<measurements.json>] [--check]

1. Rebuilds the graph of /Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor as the general interactable. The class
   stays where the pilot put it because BP_LundenPlayerController's use (E / left mouse: trace 2.2 m, take the hit
   actor's attach parent, cast to BP_LundenSwingDoor, call ToggleDoor) casts to it; every door, sash, switch and tap is
   an instance, so the controller needs no change. Instance values (set by step 2 from measurements.json):
     Id (export id), Kind (0 door or window: move the root between Closed/Open Location/Rotation in Seconds;
     1 switch: TurnOn/TurnOff #2283's BP_LundenLamp actors tagged lamp:<id> for every name in LampTags;
     2 tap: show/hide Water and WaterSplash, fade its sound and move TapLever when present), TargetOpen (the state), PartnerTags (wardrobe: opening this closes the partner,
     src/doors.js wardrobeDoors), ChangeCount (+1 exactly once per change of state; a request for the state it is
     already in changes nothing).
   #2849: Blockers (the fridge's or freezer's drawer interactables) and BlockedText; Blocked() is true while
   the door is open and a blocker is open, and Apply then refuses to shut it (src/fridge.js Fridge.blocked).
   Events: OpenDoor, CloseDoor, ToggleDoor (all set Wanted, then Apply). Open by id without a player (#2292/#2293):
   Get All Actors With Tag "interact:<id>" and call OpenDoor / CloseDoor / ToggleDoor.
   The change event (#2312): on every real change, right after ChangeCount rises, Apply calls
   OnInteractableChanged(Id, IsOpen, Source) on every actor of /Game/Lunden/Interaction/BP_LundenInteractionListener
   (and its child Blueprints). A Blueprint-declared event dispatcher cannot be broadcast from a headless build in
   UE 5.8.4 (no Call node can be placed, #2285/#2312) and a Blueprint interface cannot be added to a listener
   Blueprint headless, so the listener is a class: a subscriber is an actor of that class or of a child Blueprint
   that overrides OnInteractableChanged (BlueprintEditorLibrary.add_function_override). The base class records each
   call (Received "<id>=<true|false>", Total, LastSource), which test_interaction counts.
2. Builds /Game/Lunden/Generated/Interaction/Level_l1007_interaction: a copy of the importer's Level_l1007 (as the
   pilot's door builder did) where each door leaf and window sash hangs on an interactable at its hinge / pivot with a
   blocking box for the use trace, each room switch and tap gets an interactable with a small use box, and each tap a
   hidden water stream, splash ring and a spatial outlet sound. Older exports fall back to the stock cylinder.
   Mixers use their imported web lever mesh and tilt about its pivot.
3. (#2314) Builds /Game/Lunden/Generated/Interaction/Level_hus-l_interaction and Level_kvarteret_interaction: copies of
   the imported Level_hus-l and Level_kvarteret where the doors of measurements.json outside L1007 hang on interactables
   (Hus L's stairwell doors from the portik and the loftgång and its portik's small room, the entrances of Hus A, B and
   C, and the garage door, which tips up about its top edge). They replace the imported levels in world-levels.json.
4. Builds /Game/Lunden/Generated/Interaction/Level_lift_buttons: the four lifts' car and call buttons
   (src/liftpanel.js) as interactables (Kind 3: state + ChangeCount only, since the lifts are not ported yet).
Ends with LUNDEN_INTERACTION_OK. Lock BP_LundenSwingDoor.uasset and Interaction/BP_LundenInteractionListener.uasset
first (git lfs lock); the levels are generated, not versioned. Both classes are skipped when their Lunden.SpecHash
matches this script. --check builds nothing: it fails unless both classes carry this script's hash, compile cleanly
and the door's Apply calls the listener (LUNDEN_INTERACTION_CHECK_OK).
"""
import hashlib
import json
import math
import os
import re
from pathlib import Path
import stat
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import furniture_layout
import garage_control
import home_keep
import player_parts as pp
import lift_control
import power_control
import room_audio
import tap_audio
import storage_audio
import tap_visuals

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
GRAPH = u.BlueprintGraphEditor
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
LISTENER = "/Game/Lunden/Interaction/BP_LundenInteractionListener"  # #2312: the change event's subscriber class
EVENT = "OnInteractableChanged"
SOURCE = "/Game/Lunden/Generated/l1007/Level_l1007"
TARGET = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
LIFTS = "/Game/Lunden/Generated/Interaction/Level_lift_buttons"
# #2314: the doors outside L1007 (Hus L's stairwell doors and its portik's small room, the entrances of Hus A/B/C, the
# garage door) live in these imported zones; each gets a derived copy whose door nodes hang on interactables
ENTRANCE_LEVELS = {"hus-l": ("/Game/Lunden/Generated/hus-l/Level_hus-l", "/Game/Lunden/Generated/Interaction/Level_hus-l_interaction"),
                   "kvarteret": ("/Game/Lunden/Generated/kvarteret/Level_kvarteret",
                                 "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction")}
LEAF_CHECK = 6.0    # cm, how far the exported leaf nodes' centre may lie from the row's hinge + width / 2 (handle, frame)
FOR_EACH = "/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop"  # as build_seasons.py
CYLINDER = "/Engine/BasicShapes/Cylinder.Cylinder"  # 100 cm across, 100 cm high, pivot at its centre
SHOWER_ZONE = "/Game/Lunden/Generated/l1007-showers/Level_l1007-showers"
TAP_LEVER_ZONE = "/Game/Lunden/Generated/l1007-tap-levers/Level_l1007-tap-levers"
TAP_WATER_ZONE = "/Game/Lunden/Generated/l1007-tap-water/Level_l1007-tap-water"
VISIT_TAP_ZONE = "/Game/Lunden/Generated/hus-l-visit-taps/Level_hus-l-visit-taps"
RUG_PILE_ZONE = "/Game/Lunden/Generated/l1007-rug-pile/Level_l1007-rug-pile"  # #2860 (export-rug-pile.js)
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
USE_BOX = 6.0       # cm, half size of a switch's / tap's use box (the web picks the switch plate / tap lever)
LEAF_HALF = 2.5     # cm, half thickness of a door leaf's / sash's blocking box (the pilot's)
KIND_MOVE, KIND_SWITCH, KIND_TAP, KIND_BUTTON = 0, 1, 2, 3  # a button: only its state and ChangeCount (no motion)
KIND_GARAGE_BUTTON = 4
BUTTON_BOX = 4.0    # cm, half size of a lift button's use box (LIFT_PANEL.radius 3.4 cm, ring x 1.32; pitch 12-15 cm)
BUTTON_SECONDS = 0.22  # LIFT_PANEL.pressMs
SPEC_TAG = "Lunden.SpecHash"
# the class depends only on this script (line endings normalised, so a CRLF checkout does not rebuild it)
SPEC = hashlib.sha256((Path(__file__).read_bytes() + Path(garage_control.__file__).read_bytes()
                       + Path(tap_audio.__file__).read_bytes()).replace(b"\r\n", b"\n")).hexdigest()


# ---------------------------------------------------------------------------------------------- graph helpers ----

def pin_out(node, name):
    p = BP.find_output_pin(node, name)
    if not p.is_valid():
        raise RuntimeError(f"{node.get_name()} has no output {name}: {[str(x.get_pin_name()) for x in BP.list_output_pins(node)]}")
    return p


def connect(src, output, dst, name):
    out, inp = pin_out(src, output), BP.find_input_pin(dst, name)
    if not inp.is_valid() or not out.try_create_connection(inp):
        raise RuntimeError(f"Cannot connect {src.get_name()}.{output} to {dst.get_name()}.{name} "
                           f"{[str(p.get_pin_name()) for p in BP.list_input_pins(dst)]}")


def value(node, name, text):
    p = BP.find_input_pin(node, name)
    if not p.is_valid() or not p.set_pin_value(str(text)):
        raise RuntimeError(f"Cannot set {node.get_name()}.{name} to {text}")


class G:
    def __init__(self, bp):
        self.bp, self.g, self.x, self.y = bp, GRAPH.get_graph_editor_by_name(bp, "EventGraph"), 0, 0
        # Saved room and watering components call these events. Keep the existing nodes
        # in place so their functions stay available during Blueprint recompilation.
        event_names = {"Apply", "OpenDoor", "CloseDoor", "ToggleDoor"}
        self.events = {}
        replace = []
        for node in self.g.list_all_nodes():
            if node.get_class().get_name() == "K2Node_CustomEvent":
                title = str(BP.get_node_title(node)).partition("\n")[0]
                name = title.replace(" ", "")
                if name in event_names:
                    self.events[name] = node
                    continue
            replace.append(node)
        self.g.remove_nodes(replace)

    def at(self, node):
        if not node:
            raise RuntimeError(f"Could not create a graph node at {self.x},{self.y}")
        self.x += 280
        BP.set_node_pos(node, u.IntPoint(self.x, self.y))
        return node

    def row(self):
        self.x, self.y = 0, self.y + 700

    def call(self, path, **consts):
        node = self.at(self.g.add_call_function_node(path if path.startswith("/") else "/Script/Engine." + path))
        for k, v in consts.items():
            value(node, k, v)
        return node

    def get(self, name):
        return self.at(self.g.add_get_member_variable_node(name))

    def set(self, name):
        return self.at(self.g.add_set_member_variable_node(name))

    def custom(self, name):
        self.row()
        existing = self.events.get(name)
        return self.at(existing if existing is not None else self.g.add_custom_event_node(name))

    def branch(self):
        return self.at(self.g.add_branch_node())

    def named(self, *names):
        for name in names:
            node = self.g.create_node_from_name(name, u.Vector2D(self.x + 280, self.y), [])
            if node:
                return self.at(node)
        raise RuntimeError("No action " + " / ".join(names))

    def cast(self, cls_bp):
        node = self.named("Utilities|Casting|CastToActor")
        if not self.g.retarget_node_class(node, u.Actor, cls_bp.generated_class()):
            raise RuntimeError("Could not retarget a cast to " + cls_bp.get_name())
        return node, [str(p.get_pin_name()) for p in BP.list_output_pins(node) if str(p.get_pin_name()).startswith("As")][0]


def variables(bp, wanted):
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, typ in wanted.items():
        if name not in have:
            if not BP.add_member_variable(bp, name, typ):
                raise RuntimeError("Could not add the variable " + name)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    BP.compile_blueprint(bp)


def for_each_tag(gr, tags_var, cls_bp, body):
    """for tag in <tags_var>: for actor in GetAllActorsWithTag(tag): body(cast exec node, typed actor pin) -> exec in."""
    outer = gr.at(gr.g.add_macro_node(FOR_EACH))
    connect(gr.get(tags_var), tags_var, outer, "Array")
    find = gr.call("GameplayStatics:GetAllActorsWithTag")
    connect(outer, "LoopBody", find, "execute")
    connect(outer, "Array Element", find, "Tag")
    inner = gr.at(gr.g.add_macro_node(FOR_EACH))
    connect(find, "then", inner, "Exec")
    connect(find, "OutActors", inner, "Array")
    cast, typed = gr.cast(cls_bp)
    connect(inner, "LoopBody", cast, "execute")
    connect(inner, "Array Element", cast, "Object")
    body(cast, typed)
    return outer


def for_each_listener(gr, listener):
    """for actor in GetAllActorsOfClass(listener): OnInteractableChanged(Id, TargetOpen, self) -> (find, loop)."""
    find = gr.call("GameplayStatics:GetAllActorsOfClass")
    value(find, "ActorClass", listener.generated_class().get_path_name())
    loop = gr.at(gr.g.add_macro_node(FOR_EACH))
    connect(find, "then", loop, "Exec")
    connect(find, "OutActors", loop, "Array")
    cast, typed = gr.cast(listener)
    connect(loop, "LoopBody", cast, "execute")
    connect(loop, "Array Element", cast, "Object")
    call = gr.call(listener.generated_class().get_path_name() + ":" + EVENT)
    connect(cast, "then", call, "execute")
    connect(cast, typed, call, "self")
    connect(gr.get("Id"), "Id", call, "Id")
    connect(gr.get("TargetOpen"), "TargetOpen", call, "IsOpen")
    me = gr.call("ActorComponent:GetOwner")  # self, through the root component (the graph editor has no Self node)
    connect(gr.call("Actor:K2_GetRootComponent"), "ReturnValue", me, "self")
    connect(me, "ReturnValue", call, "Source")
    return find, loop


def build_listener():
    """#2312: BP_LundenInteractionListener (Actor). Its function OnInteractableChanged(Id, IsOpen, Source) is the change
    event: every interactable calls it on every listener actor once per real change. The base body records the call
    (Received gets "<id>=<true|false>", Total +1, LastSource); a child Blueprint overrides the function to react."""
    bp = ASSETS.load_asset(LISTENER) if ASSETS.does_asset_exist(LISTENER) else None
    if bp and ASSETS.get_metadata_tag(bp, SPEC_TAG) == SPEC:
        u.log("LUNDEN_INTERACTION listener unchanged, nothing saved")
        return bp
    if not bp:
        bp = BP.create_blueprint_asset_with_parent(LISTENER, u.Actor)
        if not bp:
            raise RuntimeError("Could not create " + LISTENER)
    string, boolean = BP.get_basic_type_by_name("string"), BP.get_basic_type_by_name("bool")
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, typ in (("Received", BP.get_array_type(string)), ("Total", BP.get_basic_type_by_name("int")),
                      ("LastSource", BP.get_object_reference_type(u.Actor))):
        if name not in have and not BP.add_member_variable(bp, name, typ):
            raise RuntimeError("Could not add the variable " + name)
    # Rebuild only the body of an existing function: removing it would break the call in BP_LundenSwingDoor (logged as
    # a compile error) until the door is rebuilt (#2314)
    BP.compile_blueprint(bp)
    ed = (GRAPH.get_graph_editor_by_name(bp, EVENT) if EVENT in [str(n) for n in BP.list_graph_names(bp)]
          else GRAPH.create_and_edit_function_graph(bp, EVENT))
    entry = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry"][0]
    ed.remove_nodes([n for n in ed.list_all_nodes() if n != entry])
    have = {str(p.get_pin_name()) for p in BP.list_output_pins(entry)}
    for name, typ in (("Id", string), ("IsOpen", boolean), ("Source", BP.get_object_reference_type(u.Actor))):
        if name in have:
            continue
        pin = ed.add_graph_input_parameter(name, typ)
        if not pin or not pin.is_valid():
            raise RuntimeError(f"Could not add the input {EVENT}.{name}")
    eq = ed.add_call_function_node("/Script/Engine.KismetStringLibrary:Concat_StrStr")
    connect(entry, "Id", eq, "A")
    value(eq, "B", "=")
    state = ed.add_call_function_node("/Script/Engine.KismetStringLibrary:Conv_BoolToString")
    connect(entry, "IsOpen", state, "InBool")
    text = ed.add_call_function_node("/Script/Engine.KismetStringLibrary:Concat_StrStr")
    connect(eq, "ReturnValue", text, "A")
    connect(state, "ReturnValue", text, "B")
    add = ed.add_call_function_node("/Script/Engine.KismetArrayLibrary:Array_Add")
    connect(entry, "then", add, "execute")
    connect(ed.add_get_member_variable_node("Received"), "Received", add, "TargetArray")
    connect(text, "ReturnValue", add, "NewItem")
    plus = ed.add_call_function_node("/Script/Engine.KismetMathLibrary:Add_IntInt")
    connect(ed.add_get_member_variable_node("Total"), "Total", plus, "A")
    value(plus, "B", 1)
    total = ed.add_set_member_variable_node("Total")
    connect(add, "then", total, "execute")
    connect(plus, "ReturnValue", total, "Total")
    last = ed.add_set_member_variable_node("LastSource")
    connect(total, "then", last, "execute")
    connect(entry, "Source", last, "LastSource")
    for i, node in enumerate(ed.list_all_nodes()):
        BP.set_node_pos(node, u.IntPoint(280 * i, 0))
    BP.compile_blueprint(bp)
    bad = ed.list_nodes_with_errors()
    if bad:
        raise RuntimeError("BP_LundenInteractionListener failed to compile: " + ", ".join(n.get_name() for n in bad))
    ASSETS.set_metadata_tag(bp, SPEC_TAG, SPEC)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + LISTENER + " (git lfs lock it first)")
    return bp


def check():
    """--check: both classes carry this script's hash, compile without errors, and the door's Apply calls the listener."""
    problems = []
    graphs_for = {LISTENER: [EVENT], DOOR: ["EventGraph", "Blocked"]}
    measurements = PROJECT / "Import/measurements.json"
    data = json.loads(measurements.read_text(encoding="utf-8")) if measurements.is_file() else {}
    if data.get("interaction", {}).get("lifts"):
        graphs_for[lift_control.PATH] = ["EventGraph", EVENT, *lift_control.FUNCTIONS]
    if any(d.get("control") for d in data.get("doors", [])):
        graphs_for[garage_control.PATH] = ["EventGraph", garage_control.VEHICLE, garage_control.STEP, garage_control.VISITOR]
    for path, graphs in graphs_for.items():
        bp = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not bp:
            problems.append(path + " is missing")
            continue
        want = lift_control.SIGNATURE if path == lift_control.PATH else SPEC
        if ASSETS.get_metadata_tag(bp, SPEC_TAG) != want:
            problems.append(f"{path}: spec {ASSETS.get_metadata_tag(bp, SPEC_TAG)} != {want}")
        BP.compile_blueprint(bp)
        for name in graphs:
            ed = GRAPH.get_graph_editor_by_name(bp, name)
            if not ed:
                problems.append(f"{path} has no graph {name}")
                continue
            if ed.list_nodes_with_errors():
                problems.append(f"{path} {name} has errors")
            # #3143: only Apply in the event graph calls the listener; Blocked (#2849) is checked for errors alone
            if path == DOOR and name == "EventGraph":
                calls = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "K2Node_CallFunction"
                         and {"Id", "IsOpen", "Source"} <= {str(p.get_pin_name()) for p in BP.list_input_pins(n)}]
                if len(calls) != 1:
                    problems.append(f"{path} {name}: {len(calls)} calls of {EVENT} (expected 1)")
    # Incremental sync checks the generated map as well as the versioned classes. An older copy has no seat walls.
    seat_lids = {s["blocked"]["by"] for s in data.get("spawn", {}).get("rest", {}).get("spots", []) if s.get("blocked")}
    if seat_lids:
        world = u.EditorLoadingAndSavingUtils.load_map(TARGET) if ASSETS.does_asset_exist(TARGET) else None
        for lid in seat_lids:
            walls = u.GameplayStatics.get_all_actors_with_tag(world, "seat-wall:" + lid) if world else []
            if len(walls) != 4:
                problems.append(f"{TARGET}: {lid} has {len(walls)} of its four seat walls")
    if problems:
        raise RuntimeError("LUNDEN_INTERACTION_CHECK failed: " + "; ".join(problems))
    u.log(f"LUNDEN_INTERACTION_CHECK_OK spec {SPEC[:12]}")


def build_class(listener):
    bp = ASSETS.load_asset(DOOR)
    if not bp:
        raise RuntimeError(DOOR + " is missing (the #2246 pilot asset)")
    if ASSETS.get_metadata_tag(bp, SPEC_TAG) == SPEC:
        u.log("LUNDEN_INTERACTION class unchanged, nothing saved")
        return bp.generated_class()
    rot, vec = BP.get_struct_type(u.Rotator.static_struct()), BP.get_struct_type(u.Vector.static_struct())
    names = BP.get_array_type(BP.get_basic_type_by_name("name"))
    variables(bp, {"OpenRotation": rot, "ClosedRotation": rot, "OpenLocation": vec, "ClosedLocation": vec,
                   "TargetOpen": BP.get_basic_type_by_name("bool"), "Wanted": BP.get_basic_type_by_name("bool"),
                   "Seconds": BP.get_basic_type_by_name("real"), "Kind": BP.get_basic_type_by_name("int"),
                   "ChangeCount": BP.get_basic_type_by_name("int"), "Id": BP.get_basic_type_by_name("string"),
                   "GarageGate": BP.get_object_reference_type(u.Actor), "LinearTravel": BP.get_basic_type_by_name("bool"),
                   "LampTags": names, "PartnerTags": names, "Water": BP.get_object_reference_type(u.Actor),
                   "WaterVoice": BP.get_object_reference_type(u.AudioComponent),
                   "OpenSound": BP.get_object_reference_type(u.SoundBase),
                   "CloseSound": BP.get_object_reference_type(u.SoundBase),
                   "WaterSplash": BP.get_object_reference_type(u.Actor),
                   "TapLever": BP.get_object_reference_type(u.Actor),
                   "SwitchRocker": BP.get_object_reference_type(u.Actor), "RockerOn": rot, "RockerOff": rot,
                   "Blockers": BP.get_array_type(BP.get_object_reference_type(u.Actor)),
                   "BlockedText": BP.get_basic_type_by_name("string")})
    lamp = ASSETS.load_asset(LAMP)
    if not lamp:
        raise RuntimeError(LAMP + " is missing: build #2283's lighting first (build_lighting.py)")
    gr = G(bp)
    blocked_function(bp)
    apply = gr.custom("Apply")
    BP.compile_blueprint(bp)  # Apply must exist on the class before the events can call it
    for name, wanted in (("OpenDoor", "true"), ("CloseDoor", "false"), ("ToggleDoor", None)):
        ev = gr.custom(name)
        setter = gr.set("Wanted")
        connect(ev, "then", setter, "execute")
        if wanted is None:
            flip = gr.call("KismetMathLibrary:Not_PreBool")
            connect(gr.get("TargetOpen"), "TargetOpen", flip, "A")
            connect(flip, "ReturnValue", setter, "Wanted")
        else:
            value(setter, "Wanted", wanted)
        go = gr.call(bp.generated_class().get_path_name() + ":Apply")
        connect(setter, "then", go, "execute")
    BP.compile_blueprint(bp)  # CloseDoor must exist before the partner loop calls it
    # Apply: only a real change does anything (and counts once)
    gr.row()
    gr.x = 0
    BP.set_node_pos(apply, u.IntPoint(0, gr.y))
    differs = gr.call("KismetMathLibrary:NotEqual_BoolBool")
    connect(gr.get("Wanted"), "Wanted", differs, "A")
    connect(gr.get("TargetOpen"), "TargetOpen", differs, "B")
    # #2849: an open fridge or freezer door does not shut while one of its drawers is out (src/fridge.js toggle)
    free = gr.call("KismetMathLibrary:Not_PreBool")
    blocked = gr.call(bp.generated_class().get_path_name() + ":Blocked")  # impure: the HUD calls it on another door
    connect(apply, "then", blocked, "execute")
    connect(blocked, "IsBlocked", free, "A")
    allowed = gr.call("KismetMathLibrary:BooleanAND")
    connect(differs, "ReturnValue", allowed, "A")
    connect(free, "ReturnValue", allowed, "B")
    changed = gr.branch()
    connect(blocked, "then", changed, "execute")
    connect(allowed, "ReturnValue", changed, "Condition")
    state = gr.set("TargetOpen")
    connect(changed, "then", state, "execute")
    connect(gr.get("Wanted"), "Wanted", state, "TargetOpen")
    plus = gr.call("KismetMathLibrary:Add_IntInt")
    connect(gr.get("ChangeCount"), "ChangeCount", plus, "A")
    value(plus, "B", 1)  # promotable operators: a literal only after a typed connection
    count = gr.set("ChangeCount")
    connect(state, "then", count, "execute")
    connect(plus, "ReturnValue", count, "ChangeCount")
    # #2312: the change event, once per real change, before the switch / tap / motion below
    gr.row()
    notify, listeners = for_each_listener(gr, listener)
    connect(count, "then", notify, "execute")
    gr.row()
    is_switch = gr.call("KismetMathLibrary:EqualEqual_IntInt")
    connect(gr.get("Kind"), "Kind", is_switch, "A")
    value(is_switch, "B", KIND_SWITCH)
    b_switch = gr.branch()
    garage_button = gr.call("KismetMathLibrary:EqualEqual_IntInt")
    connect(gr.get("Kind"), "Kind", garage_button, "A")
    value(garage_button, "B", KIND_GARAGE_BUTTON)
    selected = gr.branch()
    connect(listeners, "Completed", selected, "execute")
    connect(garage_button, "ReturnValue", selected, "Condition")
    gate, typed = gr.cast(bp)
    connect(selected, "then", gate, "execute")
    connect(gr.get("GarageGate"), "GarageGate", gate, "Object")
    press = gr.call(bp.generated_class().get_path_name() + ":ToggleDoor")
    connect(gate, "then", press, "execute")
    connect(gate, typed, press, "self")
    connect(selected, "else", b_switch, "execute")
    connect(is_switch, "ReturnValue", b_switch, "Condition")

    # switch: every lamp:<id> actor on or off
    gr.row()

    def lamp_body(cast, typed):
        on = gr.branch()
        connect(cast, "then", on, "execute")
        connect(gr.get("TargetOpen"), "TargetOpen", on, "Condition")
        for pin, event in (("then", "TurnOn"), ("else", "TurnOff")):
            call = gr.call(lamp.generated_class().get_path_name() + ":" + event)
            connect(on, pin, call, "execute")
            connect(cast, typed, call, "self")
    lamps = for_each_tag(gr, "LampTags", lamp, lamp_body)
    connect(b_switch, "then", lamps, "Exec")
    rocker = gr.get("SwitchRocker")
    rocker_valid = gr.call("KismetSystemLibrary:IsValid")
    connect(rocker, "SwitchRocker", rocker_valid, "Object")
    b_rocker = gr.branch()
    switch_effects = gr.named("Utilities|FlowControl|Sequence")
    connect(lamps, "Completed", switch_effects, "execute")
    connect(switch_effects, "then_0", b_rocker, "execute")
    connect(rocker_valid, "ReturnValue", b_rocker, "Condition")
    rocker_pose = gr.call("KismetMathLibrary:SelectRotator")
    connect(gr.get("RockerOn"), "RockerOn", rocker_pose, "A")
    connect(gr.get("RockerOff"), "RockerOff", rocker_pose, "B")
    connect(gr.get("TargetOpen"), "TargetOpen", rocker_pose, "bPickA")
    rock = gr.call("Actor:K2_SetActorRotation")
    connect(b_rocker, "then", rock, "execute")
    connect(rocker, "SwitchRocker", rock, "self")
    connect(rocker_pose, "ReturnValue", rock, "NewRotation")

    # Multiple physical rockers in one visit room share their state. The Apply guard stops already-updated peers.
    gr.row()

    def switch_peer(cast, typed):
        active = gr.branch()
        connect(cast, "then", active, "execute")
        connect(gr.get("TargetOpen"), "TargetOpen", active, "Condition")
        for pin, event in (("then", "OpenDoor"), ("else", "CloseDoor")):
            call = gr.call(bp.generated_class().get_path_name() + ":" + event)
            connect(active, pin, call, "execute")
            connect(cast, typed, call, "self")

    peers = for_each_tag(gr, "PartnerTags", bp, switch_peer)
    connect(switch_effects, "then_1", peers, "Exec")

    # tap: the water stream shows while the tap is on
    gr.row()
    is_tap = gr.call("KismetMathLibrary:EqualEqual_IntInt")
    connect(gr.get("Kind"), "Kind", is_tap, "A")
    value(is_tap, "B", KIND_TAP)
    b_tap = gr.branch()
    connect(b_switch, "else", b_tap, "execute")
    connect(is_tap, "ReturnValue", b_tap, "Condition")
    hide = gr.call("Actor:SetActorHiddenInGame")
    connect(b_tap, "then", hide, "execute")
    connect(gr.get("Water"), "Water", hide, "self")
    off = gr.call("KismetMathLibrary:Not_PreBool")
    connect(gr.get("TargetOpen"), "TargetOpen", off, "A")
    connect(off, "ReturnValue", hide, "bNewHidden")

    tap_effects = gr.named("Utilities|FlowControl|Sequence")
    connect(hide, "then", tap_effects, "execute")
    splash_and_audio = gr.named("Utilities|FlowControl|Sequence")
    connect(tap_effects, "then_0", splash_and_audio, "execute")
    splash = gr.get("WaterSplash")
    valid_splash = gr.call("KismetSystemLibrary:IsValid")
    connect(splash, "WaterSplash", valid_splash, "Object")
    with_splash = gr.branch()
    connect(splash_and_audio, "then_0", with_splash, "execute")
    connect(valid_splash, "ReturnValue", with_splash, "Condition")
    hide_splash = gr.call("Actor:SetActorHiddenInGame")
    connect(with_splash, "then", hide_splash, "execute")
    connect(splash, "WaterSplash", hide_splash, "self")
    connect(off, "ReturnValue", hide_splash, "bNewHidden")

    gr.row()
    voice = gr.get("WaterVoice")
    valid = gr.call("KismetSystemLibrary:IsValid")
    connect(voice, "WaterVoice", valid, "Object")
    with_audio = gr.branch()
    connect(splash_and_audio, "then_1", with_audio, "execute")
    connect(valid, "ReturnValue", with_audio, "Condition")
    playing = gr.branch()
    connect(with_audio, "then", playing, "execute")
    connect(gr.get("TargetOpen"), "TargetOpen", playing, "Condition")
    fade_in = gr.call("AudioComponent:FadeIn", FadeInDuration=tap_audio.FADE_SECONDS, FadeVolumeLevel=1)
    fade_out = gr.call("AudioComponent:FadeOut", FadeOutDuration=tap_audio.FADE_SECONDS, FadeVolumeLevel=0)
    for output, node in (("then", fade_in), ("else", fade_out)):
        connect(playing, output, node, "execute")
        connect(voice, "WaterVoice", node, "self")

    gr.row()
    lever = gr.get("TapLever")
    valid_lever = gr.call("KismetSystemLibrary:IsValid")
    connect(lever, "TapLever", valid_lever, "Object")
    with_lever = gr.branch()
    connect(tap_effects, "then_1", with_lever, "execute")
    connect(valid_lever, "ReturnValue", with_lever, "Condition")
    lever_pose = gr.call("KismetMathLibrary:SelectRotator")
    connect(gr.get("OpenRotation"), "OpenRotation", lever_pose, "A")
    connect(gr.get("ClosedRotation"), "ClosedRotation", lever_pose, "B")
    connect(gr.get("TargetOpen"), "TargetOpen", lever_pose, "bPickA")
    lever_root = gr.call("Actor:K2_GetRootComponent")
    lever_location = gr.call("Actor:K2_GetActorLocation")
    connect(lever, "TapLever", lever_root, "self")
    connect(lever, "TapLever", lever_location, "self")
    lever_move = gr.call("KismetSystemLibrary:MoveComponentTo", bEaseIn="true", bEaseOut="true",
                        bForceShortestRotationPath="true")
    connect(with_lever, "then", lever_move, "Move")
    connect(lever_root, "ReturnValue", lever_move, "Component")
    connect(lever_location, "ReturnValue", lever_move, "TargetRelativeLocation")
    connect(lever_pose, "ReturnValue", lever_move, "TargetRelativeRotation")
    connect(gr.get("Seconds"), "Seconds", lever_move, "OverTime")

    # door or window: a wardrobe panel that opens closes its partner first, then the root moves
    gr.row()
    move = gr.call("KismetSystemLibrary:MoveComponentTo")
    gr.row()
    b_partner = gr.branch()
    motion_effects = gr.named("Utilities|FlowControl|Sequence")
    connect(b_tap, "else", motion_effects, "execute")
    # Only storage pivots carry sounds. The existing Apply guard skips repeated requests for the same state.
    storage_sound = gr.branch()
    connect(motion_effects, "then_0", storage_sound, "execute")
    connect(gr.get("TargetOpen"), "TargetOpen", storage_sound, "Condition")
    location = gr.call("Actor:K2_GetActorLocation")
    for pin, name in (("then", "OpenSound"), ("else", "CloseSound")):
        play = gr.call(room_audio.PLAY)
        connect(storage_sound, pin, play, "execute")
        connect(gr.get(name), name, play, "Sound")
        connect(location, "ReturnValue", play, "Location")
    connect(motion_effects, "then_1", b_partner, "execute")
    connect(gr.get("TargetOpen"), "TargetOpen", b_partner, "Condition")

    def partner_body(cast, typed):
        close = gr.call(bp.generated_class().get_path_name() + ":CloseDoor")
        connect(cast, "then", close, "execute")
        connect(cast, typed, close, "self")
    partners = for_each_tag(gr, "PartnerTags", bp, partner_body)
    connect(b_partner, "then", partners, "Exec")
    connect(partners, "Completed", move, "Move")
    connect(b_partner, "else", move, "Move")
    gr.row()
    loc = gr.call("KismetMathLibrary:SelectVector")
    rot_pick = gr.call("KismetMathLibrary:SelectRotator")
    for node, a, b in ((loc, "OpenLocation", "ClosedLocation"), (rot_pick, "OpenRotation", "ClosedRotation")):
        connect(gr.get(a), a, node, "A")
        connect(gr.get(b), b, node, "B")
        connect(gr.get("TargetOpen"), "TargetOpen", node, "bPickA")
    root = gr.call("Actor:K2_GetRootComponent")
    connect(root, "ReturnValue", move, "Component")
    connect(loc, "ReturnValue", move, "TargetRelativeLocation")
    connect(rot_pick, "ReturnValue", move, "TargetRelativeRotation")
    # The web reverses these leaves at their constant speed from their current angle.
    def quat(node, pin):
        q = gr.call("KismetMathLibrary:Conv_RotatorToQuaternion")
        connect(node, pin, q, "InRot")
        return q

    def arc(q1, q2):
        delta = gr.call("KismetMathLibrary:Quat_AngularDistance")
        connect(q1, "ReturnValue", delta, "A")
        connect(q2, "ReturnValue", delta, "B")
        return delta

    gr.row()
    remaining = arc(quat(gr.call("Actor:K2_GetActorRotation"), "ReturnValue"), quat(rot_pick, "ReturnValue"))
    total = arc(quat(gr.get("OpenRotation"), "OpenRotation"), quat(gr.get("ClosedRotation"), "ClosedRotation"))
    ratio = gr.call("KismetMathLibrary:SafeDivide")
    connect(remaining, "ReturnValue", ratio, "A")
    connect(total, "ReturnValue", ratio, "B")
    duration = gr.call("KismetMathLibrary:Multiply_DoubleDouble")
    connect(gr.get("Seconds"), "Seconds", duration, "A")
    connect(ratio, "ReturnValue", duration, "B")
    seconds = gr.call("KismetMathLibrary:SelectFloat")
    connect(gr.get("LinearTravel"), "LinearTravel", seconds, "bPickA")
    connect(duration, "ReturnValue", seconds, "A")
    connect(gr.get("Seconds"), "Seconds", seconds, "B")
    connect(seconds, "ReturnValue", move, "OverTime")
    ease = gr.call("KismetMathLibrary:Not_PreBool")
    connect(gr.get("LinearTravel"), "LinearTravel", ease, "A")
    for name in ("bEaseIn", "bEaseOut"):
        connect(ease, "ReturnValue", move, name)
    value(move, "bForceShortestRotationPath", "true")
    BP.compile_blueprint(bp)
    bad = gr.g.list_nodes_with_errors()
    if bad:
        raise RuntimeError("BP_LundenSwingDoor failed to compile: " + ", ".join(n.get_name() for n in bad))
    ASSETS.set_metadata_tag(bp, SPEC_TAG, SPEC)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + DOOR + " (git lfs lock it first)")
    return bp.generated_class()


# ----------------------------------------------------------------------------------------------------- level ----

def drop_generated(package):
    """#3187: delete a generated (unversioned) package before it is built again. delete_asset fails on a file with the
    Windows read-only attribute, so that is cleared first. A leftover file the asset registry cannot read (a partial save
    from an aborted step) is not an asset to delete_asset, yet makes save_map fail on its path, and delete_asset can leave
    a deleted map's file behind: such files are removed too."""
    if not package.startswith("/Game/Lunden/Generated/"):
        raise RuntimeError("Not a generated package: " + package)
    files = [PROJECT / "Content" / (package[len("/Game/"):] + ext) for ext in (".umap", ".uasset")]
    for file in files:
        if file.is_file() and not os.access(file, os.W_OK):
            file.chmod(stat.S_IREAD | stat.S_IWRITE)
            u.log(f"LUNDEN_INTERACTION cleared the read-only attribute of {file.name}")
    if ASSETS.does_asset_exist(package) and not ASSETS.delete_asset(package):
        raise RuntimeError("Could not delete the previous " + package)
    for file in files:
        if file.is_file():
            file.unlink()
            u.log(f"LUNDEN_INTERACTION removed the leftover file {file.name}")


def yaw(degrees):
    return u.Rotator(roll=0, pitch=0, yaw=degrees)


def near(a, b):
    return abs((a - b + 180) % 360 - 180) < 0.1


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qrot(q, v):
    x, y, z, w = qmul(qmul(q, (v[0], v[1], v[2], 0.0)), (-q[0], -q[1], -q[2], q[3]))
    return (x, y, z)


def axis_quat(axis, degrees):
    n = math.sqrt(sum(c * c for c in axis))
    s = math.sin(math.radians(degrees) / 2)
    return (axis[0] / n * s, axis[1] / n * s, axis[2] / n * s, math.cos(math.radians(degrees) / 2))


def sash_rotation(sash):
    """The world rotation (about the pivot) that takes the closed check point to the open one: the export's axis and
    angle, with the sign that matches (the web is right-handed, Unreal left-handed). Returns (quat, error cm)."""
    pivot, closed, opened = (sash[k]["unreal"] for k in ("pivot", "checkClosed", "checkOpen"))
    rel = [c - p for c, p in zip(closed, pivot)]
    best = None
    for sign in (1, -1):
        q = axis_quat(sash["axis"]["unreal"], sign * sash["angleDeg"])
        got = [p + r for p, r in zip(pivot, qrot(q, rel))]
        err = math.dist(got, opened)
        if best is None or err < best[1]:
            best = (q, err)
    return best


def attach(actor, parent):
    keep = u.AttachmentRule.KEEP_WORLD
    actor.attach_to_actor(parent, "", keep, keep, keep, False)
    if actor.get_attach_parent_actor() != parent:
        raise RuntimeError("Failed to attach " + actor.get_actor_label() + " to " + parent.get_actor_label())


def movable(actor, visibility_only=False):
    for part in [actor] + list(actor.get_attached_actors(recursively_include_attached_actors=True)):
        for comp in part.get_components_by_class(u.SceneComponent):
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            if isinstance(comp, u.PrimitiveComponent):
                if visibility_only:
                    comp.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_IGNORE)
                else:
                    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)


def box(actors, parent, label, tag, centre, extent, rotation=None):
    b = actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*centre), rotation or yaw(0))
    b.set_actor_label(label)
    b.tags = [u.Name(tag)]
    comp = b.get_component_by_class(u.BoxComponent)
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_box_extent(u.Vector(*extent))
    comp.set_collision_profile_name("BlockAllDynamic")
    comp.set_editor_property("generate_overlap_events", False)
    if parent:
        attach(b, parent)
    return b


GRAB_MIN = 3.0  # cm: half of the smallest grab box side, so a flat thing can be aimed at (*guess*)


def visibility_pick(actors, parent, label, tag, centre, extent, rotation):
    proxy = box(actors, parent, label, tag, centre, extent, rotation)
    comp = proxy.get_component_by_class(u.BoxComponent)
    comp.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
    return proxy


def pawn_block(actors, parent, label, tag, centre, extent, rotation):
    """#3352: a box that stops only pawns (the player's capsule), not the view ray, riding with its parent."""
    proxy = box(actors, parent, label, tag, centre, extent, rotation)
    comp = proxy.get_component_by_class(u.BoxComponent)
    comp.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
    return proxy


def rotation_stops(actor, delta, initially_open):
    """Convert the source world-space rotation delta relative to the imported actor's current pose."""
    base = actor.get_actor_rotation().quaternion()
    base = (base.x, base.y, base.z, base.w)
    inverse = (-delta[0], -delta[1], -delta[2], delta[3])
    closed, opened = (qmul(inverse, base), base) if initially_open else (base, qmul(delta, base))
    return (u.Quat(*closed).rotator(), u.Quat(*opened).rotator())


def blocked_function(bp):
    """#2849: Blocked(): open, and one of Blockers (the fridge's or freezer's drawers) is open, as src/fridge.js
    Fridge.blocked. Apply refuses to shut a blocked door; the HUD's use prompt shows BlockedText while one is aimed at.
    Both functions are impure on purpose: a call to a pure function of a Blueprint's own class gets no self (Target)
    pin from BlueprintGraphEditor (UE 5.8), so neither another door's IsOpen() nor the HUD's Blocked() could be aimed."""
    for name in ("Blocked", "IsOpen"):
        if name in map(str, BP.list_graph_names(bp)):
            BP.remove_function_graph(bp, name)
    # IsOpen() reads TargetOpen for another instance (a member get of the own class has no target pin either)
    g, _ = pp.function(bp, "IsOpen", [], [("Open", pp.BOOL)])
    g.ret(Open=g.get("TargetOpen"))
    g, _ = pp.function(bp, "Blocked", [], [("IsBlocked", pp.BOOL)])
    shut = g.branch(g.get("TargetOpen"))
    blocker, _, done = g.loop(g.get("Blockers"))
    typed = g.cast(blocker, ["CastToActor"], u.Actor.static_class(), bp.generated_class())
    g.branch(g.pure(bp.generated_class().get_path_name() + ":IsOpen", target=typed, result="Open"))
    g.ret(IsBlocked=True)
    g.fork(done, 500).ret(IsBlocked=False)
    g.fork(shut, 800).ret(IsBlocked=False)
    BP.compile_blueprint(bp)


def interactable(actors, cls, row_id, kind, location, rotation, **props):
    a = actors.spawn_actor_from_class(cls, u.Vector(*location), rotation)
    a.set_actor_label(row_id + " interact")
    a.tags = [u.Name("interact:" + row_id), u.Name("kind:" + ("move", "switch", "tap", "liftbutton", "garagebutton")[kind])]
    a.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    a.set_editor_property("Id", row_id)
    a.set_editor_property("Kind", kind)
    for k, v in props.items():
        a.set_editor_property(k, v)
    return a


COVER = 0.5  # cm: half the thickness of the plate above a covered drawer


def covers(pick, spot):
    """#2977: a rest spot lies over the closed drawer: its mattress hides the drawer from above (at most 80 cm up)."""
    (x, y, z), (hx, hy, hz), aim = pick["centre"]["unreal"], pick["halfCm"], spot["aim"]["unreal"]
    local = u.MathLibrary.inverse_transform_location(
        u.Transform(u.Vector(x, y, z), u.Quat(*pick["rotation"]).rotator(), u.Vector(1, 1, 1)), u.Vector(aim[0], aim[1], z))
    return abs(local.x) <= hx and abs(local.y) <= hy and 0 <= aim[2] - (z + hz) < 80


TOP_GAP = 15.0  # cm: a placement top at most this far above a closed drawer's use box hides it from above (#3134)


def under_top(pick, top):
    """#3134: the closed drawer lies under a placement top (interaction.carry.surfaces: a worktop, a chest's or a bench's
    top): its use box ends just below that top, which has no collision for the view ray either, so E aimed at the top
    reached the drawer under it, as the mattress did over the bed's drawers (#2977)."""
    (x, y, z), (_, _, hz) = pick["centre"]["unreal"], pick["halfCm"]
    low, high = top["min"]["unreal"], top["max"]["unreal"]
    return low[0] <= x <= high[0] and low[1] <= y <= high[1] and 0 <= low[2] - (z + hz) < TOP_GAP


FRIDGE_DOORS = ("kylskåpet", "frysen")  # src/fridge.js kind 'fridge' (the main doors; build_stats.py tells them by name too)
APPLIANCE_DOORS = {"ugnen": "Oven", "mikron": "Micro", "nyckelskåpet": "Lid"}  # #2872: src/ovens.js ApplianceDoor sound: sfx.ovenDoor, sfx.microDoor; #3229: sfx.lid


def sound_of(row, opening):
    """#2848: the fridge's and freezer's doors sound like src/audio.js fridge, drawers like a drawer, the rest a cupboard;
    #2872: the oven's and the microwave's doors have their own (sfx.ovenDoor, sfx.microDoor), #3229: the key cabinet sfx.lid."""
    if row["mode"] == "drawer":
        return "Drawer"
    if row["name"] in APPLIANCE_DOORS:
        return APPLIANCE_DOORS[row["name"]] + ("Open" if opening else "Close")
    if row["name"] in FRIDGE_DOORS:
        return "FridgeOpen" if opening else "FridgeClose"
    return "CupboardOpen" if opening else "CupboardClose"


def seat_box_walls(actors, body, lid):
    """Stop the use ray at the four rigid sides, leaving the open top accessible (#3359)."""
    height = lid["closed"]["unreal"][2] - body.get_actor_location().z
    depth_half = min(lid["pick"]["halfCm"][:2])
    walls = []
    for part in body.get_attached_actors():
        comp = part.get_component_by_class(u.StaticMeshComponent)
        if not comp or not comp.static_mesh:
            continue
        bounds = comp.static_mesh.get_bounding_box()
        scale = comp.get_world_scale()
        half = [abs(getattr(bounds.max - bounds.min, k) * getattr(scale, k)) / 2 for k in "xyz"]
        # The four body panels span a full side and most of its height. Trim, rails and feet do not.
        if half[2] * 2 > height / 2 and max(half[:2]) * 2 > depth_half:
            center = u.MathLibrary.transform_location(comp.get_world_transform(), (bounds.min + bounds.max) * .5)
            walls.append((part, center, half, comp.get_world_rotation()))
    if len(walls) != 4:
        raise RuntimeError(f'{lid["id"]}: expected four cushion-box walls, found {len(walls)}')
    for part, center, half, rotation in walls:
        visibility_pick(actors, part, part.get_actor_label() + " seat wall", "seat-wall:" + lid["id"],
                        center.to_tuple(), half, rotation)


def build_storage(actors, cls, by_id, rows, spots=(), tops=()):
    pivots = {}
    sounds = storage_audio.build(PROJECT) if rows else {}
    seat_boxes = {s["blocked"]["by"]: s["item"] for s in spots if s.get("blocked")}
    for row in rows:
        ident = row["id"]
        leaf = by_id[ident]
        if ident in seat_boxes:
            seat_box_walls(actors, by_id[seat_boxes[ident]], row)
        closed, opened = (u.Vector(*row[key]["unreal"]) for key in ("closed", "open"))
        current = leaf.get_actor_location()
        expected = opened if row["initiallyOpen"] else closed
        if math.dist((current.x, current.y, current.z), (expected.x, expected.y, expected.z)) > 1.0:
            raise RuntimeError(f"Imported storage pivot differs from the export: {ident}")
        closed_rotation, open_rotation = rotation_stops(leaf, row["openRotationDelta"], row["initiallyOpen"])
        original_parent = leaf.get_attach_parent_actor()
        if original_parent:
            transform = original_parent.get_actor_transform()
            closed, opened = (u.MathLibrary.inverse_transform_location(transform, p) for p in (closed, opened))
            closed_rotation, open_rotation = (u.MathLibrary.inverse_transform_rotation(transform, r)
                                              for r in (closed_rotation, open_rotation))
        pivot = interactable(actors, cls, ident, KIND_MOVE, [current.x, current.y, current.z], leaf.get_actor_rotation(),
                             ClosedLocation=closed, OpenLocation=opened, ClosedRotation=closed_rotation,
                             OpenRotation=open_rotation, TargetOpen=row["initiallyOpen"], Seconds=row["seconds"],
                             OpenSound=sounds[sound_of(row, True)], CloseSound=sounds[sound_of(row, False)])
        pivots[ident] = pivot
        if original_parent:
            attach(pivot, original_parent)
        movable(leaf, visibility_only=True)
        attach(leaf, pivot)
        pick = row["pick"]
        visibility_pick(actors, pivot, ident + " use", "storage-use:" + ident, pick["centre"]["unreal"],
                        pick["halfCm"], u.Quat(*pick["rotation"]).rotator())
        if row.get("blocks"):  # #3352: the open flap stops the player (the web's `segments`); the same box, pawns only
            pawn_block(actors, pivot, ident + " block", "storage-block:" + ident, pick["centre"]["unreal"],
                       pick["halfCm"], u.Quat(*pick["rotation"]).rotator())
        # #2977: furniture has no collision for the view ray, so E at a bed's edge opened the drawer through the mattress;
        # a plate over the closed drawer stops the ray as the web's mattress does (the pulled-out part stays free)
        # #3134: likewise a plate over a closed drawer under a placement top (the kitchen worktop's drawers: E with a thing
        # in the hand aimed at the worktop reached the drawer's box and opened it, or the hob and the waste took the hit)
        rest = row["mode"] == "drawer" and any(covers(pick, spot) for spot in spots)
        top = row["mode"] == "drawer" and not rest and any(under_top(pick, t) for t in tops)
        if rest or top:
            (x, y, z), (hx, hy, hz) = pick["centre"]["unreal"], pick["halfCm"]
            visibility_pick(actors, original_parent, ident + (" mattress" if rest else " top"), ("rest-cover:" if rest else "top-cover:") + ident,
                            [x, y, z + hz + COVER], [hx, hy, COVER], u.Quat(*pick["rotation"]).rotator())
            u.log(f"LUNDEN_{'REST' if rest else 'TOP'}_COVER {ident}")
    for row in rows:  # #2849: the fridge's and freezer's doors know their drawers
        if row.get("blockedBy"):
            missing = [b for b in row["blockedBy"] if b not in pivots]
            if missing:
                raise RuntimeError(f"{row['id']}: its drawers {missing} are not storage pivots")
            pivots[row["id"]].set_editor_property("Blockers", [pivots[b] for b in row["blockedBy"]])
            pivots[row["id"]].set_editor_property("BlockedText", row.get("blockedText") or "")
    return pivots


def imported_water_meshes(zone, ids, levels, actors):
    if not ids:
        return {}
    if not levels.load_map(zone):
        raise RuntimeError("Import the water mesh level " + zone + " first")
    meshes = {}
    for actor in actors.get_all_level_actors():
        if isinstance(actor, u.StaticMeshActor) and actor.tags and str(actor.tags[0]) in ids:
            meshes[str(actor.tags[0])] = (actor.static_mesh_component.static_mesh, actor.get_actor_transform())
    if meshes.keys() != ids:
        raise RuntimeError("Missing imported water meshes: " + ", ".join(sorted(ids - meshes.keys())))
    return meshes


def build_water(actors, row, meshes, materials, role="stream"):
    ident = row["id"]
    label = "water" if role == "stream" else "splash"
    water = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(), yaw(0))
    water.set_actor_label(ident + " " + label)
    water.tags = [u.Name(label + ":" + ident)]
    comp = water.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    if mesh_id := row.get(role):
        mesh, transform = meshes[mesh_id]
        comp.set_static_mesh(mesh)
        water.set_actor_transform(transform, False, False)
        comp.set_editor_property("cast_shadow", False)
        comp.set_editor_property("disallow_nanite", True)
        if not row["shower"] or role == "splash":
            if material := materials.get(role):
                comp.set_material(0, material)
    else:
        out, land = row["outlet"]["unreal"], row["landing"]["unreal"]
        d = [b - a for a, b in zip(out, land)]
        length = math.dist(out, land)
        pitch = math.degrees(math.atan2(math.hypot(d[0], d[1]), -d[2]))
        diameter = 200 * row["radius"]
        comp.set_static_mesh(u.load_asset(CYLINDER))
        water.set_actor_location(u.Vector(*[(a + b) / 2 for a, b in zip(out, land)]), False, False)
        water.set_actor_rotation(u.Rotator(roll=0, pitch=pitch, yaw=math.degrees(math.atan2(d[1], d[0]))), False)
        water.set_actor_scale3d(u.Vector(diameter / 100, diameter / 100, length / 100))
    # Keep water nonblocking after serializing the level and reloading it in play.
    comp.set_collision_profile_name("NoCollision")
    water.set_actor_enable_collision(False)
    water.set_actor_hidden_in_game(True)
    return water


def build_tap_lever(actors, row, meshes):
    detail = row["lever"]
    mesh, transform = meshes[detail["id"]]
    lever = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(), yaw(0))
    lever.set_actor_label(row["id"] + " lever")
    lever.tags = [u.Name("tap-lever:" + row["id"])]
    comp = lever.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    lever.set_actor_transform(transform, False, False)
    comp.set_collision_profile_name("NoCollision")
    lever.set_actor_enable_collision(False)
    closed, opened = rotation_stops(lever, detail["openRotationDelta"], False)
    return dict(TapLever=lever, Seconds=detail["seconds"], ClosedRotation=closed, OpenRotation=opened)


def build_switches(actors, cls, by_id, rows, unit=None):
    for i, sw in enumerate(rows):
        sid = sw["id"] or f"switch_{i}"
        xyz = sw["position"]["unreal"]
        peers = [u.Name("interact:" + peer["id"]) for peer in rows
                 if unit and peer is not sw and peer["lamps"] == sw["lamps"]]
        a = interactable(actors, cls, sid, KIND_SWITCH, xyz, yaw(0), TargetOpen=False,
                         LampTags=[u.Name("lamp:" + lamp) for lamp in sw["lamps"]], PartnerTags=peers)
        a.tags = list(a.tags) + [u.Name(f"room:{sw['room']}"), u.Name(f"level:{sw['level']}")]
        if detail := sw.get("rocker"):
            rocker = by_id[detail["id"]]
            closed, opened = rotation_stops(rocker, detail["openRotationDelta"], detail["exportedOn"])
            movable(rocker)
            rocker.set_actor_rotation(closed, False)
            a.set_editor_property("SwitchRocker", rocker)
            a.set_editor_property("RockerOff", closed)
            a.set_editor_property("RockerOn", opened)
        n = sw["normal"]["unreal"]
        box(actors, a, sid + " use", "switch-use:" + sid, [p + 1.0 * k for p, k in zip(xyz, n)], (USE_BOX, USE_BOX, USE_BOX))
        if unit:
            a.tags = list(a.tags) + [u.Name("unit:" + unit)]


def build_taps(actors, cls, taps, water_meshes, water_materials, water_spec, levers, unit=None):
    sounds = {shower: tap_audio.sound(PROJECT, shower) for shower in sorted({bool(t.get("shower")) for t in taps})}
    for t in taps:
        out = t["outlet"]["unreal"]
        water = build_water(actors, t, water_meshes, water_materials)
        splash = {}
        if t.get("splash"):
            ring = build_water(actors, t, water_meshes, water_materials, "splash")
            if water_spec:
                ring.static_mesh_component.set_editor_property("bounds_scale", 1 + water_spec["splashAmplitude"])
            splash["WaterSplash"] = ring
        shower = bool(t.get("shower"))
        sound = tap_audio.voice(actors, u.Vector(*out), sounds[shower], shower, t["id"])
        motion = build_tap_lever(actors, t, levers) if t.get("lever") else {}
        tap = interactable(actors, cls, t["id"], KIND_TAP, t["pick"]["unreal"], yaw(0),
                           TargetOpen=False, Water=water, WaterVoice=sound, **motion, **splash)
        box(actors, tap, t["id"] + " use", "tap-use:" + t["id"], t["pick"]["unreal"], (USE_BOX, USE_BOX, USE_BOX))
        if unit:
            tap.tags = list(tap.tags) + [u.Name("unit:" + unit)]


def build_level(cls, m, listener):
    levels = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    extra = m.get("interaction") or {}
    taps = extra.get("taps", [])
    sprays = imported_water_meshes(SHOWER_ZONE, {t["stream"] for t in taps if t["shower"] and t.get("stream")}, levels, actors)
    water_ids = {t["stream"] for t in taps if not t["shower"] and t.get("stream")}
    water_ids.update(t["splash"] for t in taps if t.get("splash"))
    water_meshes = sprays | imported_water_meshes(TAP_WATER_ZONE, water_ids, levels, actors)
    water_spec = extra.get("tapVisuals")
    water_materials = tap_visuals.materials(water_spec) if water_spec else {}
    levers = imported_water_meshes(TAP_LEVER_ZONE, {t["lever"]["id"] for t in taps if t.get("lever")}, levels, actors)
    rugs = extra.get("furnitureMaterials", {}).get("surfaces", [])
    piles = imported_water_meshes(RUG_PILE_ZONE, {node for r in rugs if r.get("pile") for node in
                                                  [r["pile"]["shag"]] + ([r["pile"]["tall"]["node"]] if r["pile"].get("tall") else [])},
                                  levels, actors)
    drop_generated(TARGET)  # (main dropped it already; a leftover from an aborted step must not block the copy, #3187)
    world = levels.load_map(SOURCE)
    if not world or not levels.save_map(world, TARGET):
        raise RuntimeError("Could not copy " + SOURCE + " to " + TARGET)
    world = levels.load_map(TARGET)
    by_id = {str(a.tags[0]): a for a in actors.get_all_level_actors() if a.tags}
    counts = {"swing": 0, "sliding": 0, "wardrobe": 0, "sash": 0, "switch": 0, "tap": 0}
    for d in [d for d in m["doors"] if d["zone"] == "l1007"]:
        leaf = by_id.get(d["id"])
        if leaf is None:
            raise RuntimeError("Imported door missing: " + d["id"])
        here = leaf.get_actor_location()
        start = [here.x, here.y, here.z]
        if d["kind"] == "swing":
            xyz = d["hinge"]["unreal"]
            if math.dist(start, xyz) > 1.0:
                raise RuntimeError(f"Imported hinge differs from the export: {d['id']} {start} {xyz}")
            heading = leaf.get_actor_rotation().yaw + 90  # the leaf's local +Y points from the hinge to the latch
            closed, opened = d["closed"]["unrealYaw"], d["open"]["unrealYaw"]
            if not (near(heading, closed) or near(heading, opened)):
                raise RuntimeError(f"Unexpected initial pose {d['id']}: {heading}")
            hinge = interactable(actors, cls, d["id"], KIND_MOVE, xyz, yaw(heading), OpenRotation=yaw(opened),
                                 ClosedRotation=yaw(closed), OpenLocation=u.Vector(*xyz), ClosedLocation=u.Vector(*xyz),
                                 TargetOpen=near(heading, opened), Seconds=d["seconds"])
            movable(leaf)
            attach(leaf, hinge)
            w, h, r = 100 * d["width"], 100 * d["height"], math.radians(heading)
            box(actors, hinge, d["id"] + " collision", "door-leaf:" + d["id"],
                (xyz[0] + w * math.cos(r) / 2, xyz[1] + w * math.sin(r) / 2, xyz[2] + h / 2), (w / 2, LEAF_HALF, h / 2), yaw(heading))
        else:
            c0, c1 = d["closedCentre"]["unreal"], d["openCentre"]["unreal"]
            shift = [b - a for a, b in zip(c0, c1)]
            closed_at = [s - k for s, k in zip(start, shift)] if d["initiallyOpen"] else start
            open_at = [a + k for a, k in zip(closed_at, shift)]
            rot = leaf.get_actor_rotation()
            partner = [u.Name("interact:" + d["partner"])] if d.get("partner") else []
            hinge = interactable(actors, cls, d["id"], KIND_MOVE, start, rot, OpenRotation=rot, ClosedRotation=rot,
                                 OpenLocation=u.Vector(*open_at), ClosedLocation=u.Vector(*closed_at),
                                 TargetOpen=d["initiallyOpen"], Seconds=d["seconds"], PartnerTags=partner)
            movable(leaf)
            attach(leaf, hinge)
            sx, sy, sz = d["size"]  # web axes: x east, y up, z south
            centre = c1 if d["initiallyOpen"] else c0
            box(actors, hinge, d["id"] + " collision", "door-leaf:" + d["id"], centre, (50 * sx, 50 * sz, 50 * sy))
        counts[d["kind"]] += 1
    for c in m["interaction"].get("carry", {}).get("items", []):  # #2613: what can be held (build_hand.py)
        thing = by_id.get(c["id"])
        if thing is None:
            raise RuntimeError("Imported holdable missing: " + c["id"])
        movable(thing)
        t = thing.get_actor_transform()
        centre = u.MathLibrary.transform_location(t, u.Vector(*c["grab"]["centre"]))
        visibility_pick(actors, thing, c["id"] + " grab", "carry:" + c["id"], (centre.x, centre.y, centre.z),
                        [max(h, GRAB_MIN) for h in c["grab"]["half"]], thing.get_actor_rotation())
    for w in m["windows"]:
        for s in w.get("sashes", []):
            sash = by_id.get(s["id"])
            if sash is None:
                raise RuntimeError("Imported window sash missing: " + s["id"])
            here = sash.get_actor_location()
            pivot = s["pivot"]["unreal"]
            if math.dist([here.x, here.y, here.z], pivot) > 1.0:
                raise RuntimeError(f"Imported sash pivot differs from the export: {s['id']} {here} {pivot}")
            q, err = sash_rotation(s)
            if err > 1.0:
                raise RuntimeError(f"{s['id']}: the export's axis/angle miss its open check point by {err:.2f} cm")
            closed = sash.get_actor_rotation()
            cq = closed.quaternion()
            oq = qmul(q, (cq.x, cq.y, cq.z, cq.w))
            opened = u.Quat(*oq).rotator()
            hinge = interactable(actors, cls, s["id"], KIND_MOVE, pivot, closed, OpenRotation=opened, ClosedRotation=closed,
                                 OpenLocation=u.Vector(*pivot), ClosedLocation=u.Vector(*pivot),
                                 TargetOpen=s["initiallyOpen"], Seconds=s["seconds"])
            movable(sash)
            attach(sash, hinge)
            check = s["checkClosed"]["unreal"]
            r = w["rect"]
            width = 100 * (r["x1"] - r["x0"]) if w["facade"] in ("north", "south") else 100 * (r["z1"] - r["z0"])
            half_h = max(5.0, abs(pivot[2] - check[2]) / 2)
            extent = (width / 2 - 5, LEAF_HALF, half_h) if w["facade"] in ("north", "south") else (LEAF_HALF, width / 2 - 5, half_h)
            box(actors, hinge, s["id"] + " collision", "sash:" + s["id"], [(p + c) / 2 for p, c in zip(pivot, check)], extent)
            counts["sash"] += 1
    storage = build_storage(actors, cls, by_id, extra.get("storage", []), m["spawn"]["rest"]["spots"],
                            extra.get("carry", {}).get("surfaces", []))
    counts["storage"] = len(storage)
    cabinet = cabinet_pick = None
    if spec := extra.get("power"):
        cabinet = storage[spec["cabinet"]]
        power_control.build(actors, cls, listener, PROJECT, spec, cabinet,
                            by_id[spec["leds"]], interactable, visibility_pick)
        cabinet_pick, = [a for a in actors.get_all_level_actors() if "fusebox-use" in map(str, a.tags)]
    switches = extra.get("switches", [])
    build_switches(actors, cls, by_id, switches)
    counts["switch"] = len(switches)
    build_taps(actors, cls, taps, water_meshes, water_materials, water_spec, levers)
    counts["tap"] = len(taps)
    furniture_layout.bind(actors, by_id, m, piles)
    home_keep.build(actors, m, cabinet, cabinet_pick)  # #2840: how the player left all of it
    if not levels.save_map(world, TARGET):
        raise RuntimeError("Could not save " + TARGET)
    u.log("LUNDEN_INTERACTION_LEVEL " + TARGET + " " + json.dumps(counts))
    return counts


def leaf_centre(parts):
    lo, hi = None, None
    for a in parts:
        c, e = a.get_actor_bounds(False)
        a_lo, a_hi = [c.x - e.x, c.y - e.y, c.z - e.z], [c.x + e.x, c.y + e.y, c.z + e.z]
        lo = a_lo if lo is None else [min(p, q) for p, q in zip(lo, a_lo)]
        hi = a_hi if hi is None else [max(p, q) for p, q in zip(hi, a_hi)]
    return [(p + q) / 2 for p, q in zip(lo, hi)]


def build_entrances(cls, m, controller, lift_class=None):
    """#2314: the doors of the other zones (measurements.json doors outside l1007). A row with `parts` names the leaf's
    exported nodes (makeDoor's frame bars, fill and handle; the garage door's sections), otherwise the leaf is the node
    `id` (a world door). Each zone's imported level is copied (as Level_l1007_interaction is) and the leaf hangs on an
    interactable at its hinge (a swing door) or at its pivot (the garage door, tipped up like a sash) with a blocking box.
    The imported levels are not edited; build_exterior.py leaves these parts out of its collision copies."""
    levels = u.EditorLoadingAndSavingUtils
    done = {}
    interaction = m["interaction"]
    visits = interaction.get("visits", {})
    visit_taps = [tap for visit in visits.values() for tap in visit["taps"]]
    tap_mesh_ids = {tap[role] for tap in visit_taps for role in ("stream", "splash") if role in tap}
    tap_mesh_ids.update(tap["lever"]["id"] for tap in visit_taps if tap.get("lever"))
    visit_meshes = imported_water_meshes(VISIT_TAP_ZONE, tap_mesh_ids, levels, u.get_editor_subsystem(u.EditorActorSubsystem))
    water_spec = interaction.get("tapVisuals")
    visit_materials = tap_visuals.materials(water_spec) if visit_taps else {}
    for zone, (source, target) in ENTRANCE_LEVELS.items():
        rows = [d for d in m["doors"] if d["zone"] == zone]
        if not rows:
            continue
        drop_generated(target)
        world = levels.load_map(source)
        if not world or not levels.save_map(world, target):
            raise RuntimeError(f"Could not copy {source} to {target} (import_world.py --zones {zone} first)")
        world = levels.load_map(target)
        actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        by_id = {str(a.tags[0]): a for a in actors.get_all_level_actors() if a.tags}
        counts = {}
        for d in rows:
            missing = [p for p in d.get("parts", [d["id"]]) if p not in by_id]
            if missing:
                raise RuntimeError(f"{d['id']}: imported door nodes missing in {source}: {missing}")
            parts = [by_id[p] for p in d.get("parts", [d["id"]])]
            extra_tags = [u.Name("house:" + d["house"])] if d.get("house") else []
            if d["kind"] == "swing":
                xyz = d["hinge"]["unreal"]
                opened = d["initiallyOpen"]
                heading = d["open" if opened else "closed"]["unrealYaw"]
                w, h, r = 100 * d["width"], 100 * d["height"], math.radians(heading)
                if "parts" in d:  # a world door's node sits at its hinge (checked as in build_level); parts: check the leaf
                    centre = leaf_centre(parts)
                    want = [xyz[0] + w * math.cos(r) / 2, xyz[1] + w * math.sin(r) / 2]
                    if math.dist(centre[:2], want) > LEAF_CHECK:
                        raise RuntimeError(f"{d['id']}: the leaf's centre {centre[:2]} is not hinge + width / 2 {want}")
                else:
                    here = parts[0].get_actor_location()
                    if math.dist([here.x, here.y, here.z], xyz) > 1.0:
                        raise RuntimeError(f"Imported hinge differs from the export: {d['id']} {here} {xyz}")
                hinge = interactable(actors, cls, d["id"], KIND_MOVE, xyz, yaw(heading), OpenRotation=yaw(d["open"]["unrealYaw"]),
                                     ClosedRotation=yaw(d["closed"]["unrealYaw"]), OpenLocation=u.Vector(*xyz),
                                     ClosedLocation=u.Vector(*xyz), TargetOpen=opened, Seconds=d["seconds"], LinearTravel=bool(d.get("leafType")))
                for leaf in parts:
                    movable(leaf)
                    attach(leaf, hinge)
                box(actors, hinge, d["id"] + " collision", "door-leaf:" + d["id"],
                    (xyz[0] + w * math.cos(r) / 2, xyz[1] + w * math.sin(r) / 2, xyz[2] + h / 2), (w / 2, LEAF_HALF, h / 2), yaw(heading))
            elif d["kind"] in ("sliding", "wardrobe"):  # #2601: a visitable flat's sliding panel (several nodes)
                c0, c1 = d["closedCentre"]["unreal"], d["openCentre"]["unreal"]
                centre = c1 if d["initiallyOpen"] else c0
                off = math.dist(leaf_centre(parts), centre)
                if off > LEAF_CHECK:
                    raise RuntimeError(f"{d['id']}: the panel is {off:.1f} cm from its exported centre {centre}")
                partner = [u.Name("interact:" + d["partner"])] if d.get("partner") else []
                hinge = interactable(actors, cls, d["id"], KIND_MOVE, centre, yaw(0), OpenRotation=yaw(0), ClosedRotation=yaw(0),
                                     OpenLocation=u.Vector(*c1), ClosedLocation=u.Vector(*c0), TargetOpen=d["initiallyOpen"],
                                     Seconds=d["seconds"], PartnerTags=partner)
                for leaf in parts:
                    movable(leaf)
                    attach(leaf, hinge)
                sx, sy, sz = d["size"]
                box(actors, hinge, d["id"] + " collision", "door-leaf:" + d["id"], centre, (50 * sx, 50 * sz, 50 * sy))
            elif d["kind"] == "overhead":  # the garage door: tipped up about its top edge (see export-scene.js entranceDoors)
                pivot = d["pivot"]["unreal"]
                q, err = sash_rotation(d)
                if err > 1.0:
                    raise RuntimeError(f"{d['id']}: the export's axis/angle miss its open check point by {err:.2f} cm")
                closed = yaw(0)
                opened = u.Quat(*q).rotator()
                hinge = interactable(actors, cls, d["id"], KIND_MOVE, pivot, closed, OpenRotation=opened, ClosedRotation=closed,
                                     OpenLocation=u.Vector(*pivot), ClosedLocation=u.Vector(*pivot),
                                     TargetOpen=d["initiallyOpen"], Seconds=d["seconds"], LinearTravel=bool(d.get("control")))
                for leaf in parts:
                    movable(leaf)
                    attach(leaf, hinge)
                bottom, w = d["checkClosed"]["unreal"], 100 * d["width"]
                box(actors, hinge, d["id"] + " collision", "door-leaf:" + d["id"],
                    [(p + b) / 2 for p, b in zip(pivot, bottom)], (LEAF_HALF, w / 2, abs(pivot[2] - bottom[2]) / 2))
                if "control" in d:
                    garage_control.spawn(actors, controller, hinge, d)
                    for button in d["control"]["buttons"]:
                        xyz = button["position"]["unreal"]
                        b = interactable(actors, cls, button["id"], KIND_GARAGE_BUTTON, xyz, yaw(0), GarageGate=hinge)
                        leaf = by_id[button["part"]]
                        movable(leaf)
                        attach(leaf, b)
                        # Only the yellow cap picks the switch; the adjacent post stays static.
                        box(actors, b, button["id"] + " use", "garagebutton:" + button["id"], xyz, (2.0, 4.0, 4.0))
            else:
                raise RuntimeError(f"{d['id']}: no Unreal door for kind {d['kind']} outside L1007")
            if extra_tags:
                hinge.tags = list(hinge.tags) + extra_tags
            counts[d["kind"]] = counts.get(d["kind"], 0) + 1
        for row in m["interaction"].get("lifts", []):
            if row["zone"] == zone:
                lift_control.spawn(actors, lift_class, row, m["interaction"]["liftButtons"], by_id, box, movable, attach)
                counts["lift"] = counts.get("lift", 0) + 1
        if zone == "hus-l" and visits:
            for unit, visit in visits.items():
                build_switches(actors, cls, by_id, visit["switches"], unit)
                build_taps(actors, cls, visit["taps"], visit_meshes, visit_materials, water_spec, visit_meshes, unit)
                storage = build_storage(actors, cls, by_id, visit["storage"])
                for pivot in storage.values():
                    pivot.tags = list(pivot.tags) + [u.Name("unit:" + unit)]
                counts[unit] = {kind: len(visit[kind]) for kind in ("switches", "taps", "storage")}
        if not levels.save_map(world, target):
            raise RuntimeError("Could not save " + target)
        u.log(f"LUNDEN_INTERACTION_ENTRANCES {target}: {json.dumps(counts)} {sorted(d['id'] for d in rows)}")
        done[zone] = counts
    return done


def build_lift_level(cls, m):
    """The lifts' car and call buttons (src/liftpanel.js) as interactables in their own sub-level. A press
    sets the button's state (lit) and raises the change event, which the house's BP_LundenLift (#2329) answers."""
    rows = (m.get("interaction") or {}).get("liftButtons", [])
    levels = u.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for b in rows:
        xyz = b["position"]["unreal"]
        a = interactable(actors, cls, b["id"], KIND_BUTTON, xyz, yaw(0), TargetOpen=False, Seconds=BUTTON_SECONDS,
                         OpenLocation=u.Vector(*xyz), ClosedLocation=u.Vector(*xyz), OpenRotation=yaw(0), ClosedRotation=yaw(0))
        a.tags = list(a.tags) + [u.Name(f"house:{b['house']}"), u.Name(f"lift:{b['kind']}"), u.Name(f"stop:{b['stop']}"),
                                  u.Name("lift-house:" + b["house"])]
        box(actors, a, b["id"] + " use", "liftbutton-use:" + b["id"], xyz, (BUTTON_BOX, BUTTON_BOX, BUTTON_BOX))
    if not levels.save_map(world, LIFTS):
        raise RuntimeError("Could not save " + LIFTS)
    u.log(f"LUNDEN_INTERACTION_LIFTS {LIFTS}: {len(rows)} buttons")


def main(argv):
    if "--check" in argv:
        check()
        return
    args = [a for a in argv if not a.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    if "interaction" not in m or not any(w.get("sashes") for w in m["windows"]):
        raise RuntimeError("measurements.json has no #2285 interaction data: export again (export-world.mjs)")
    # Drop the generated garage controller after its map and before rebuilding the class it calls.
    # Its old OpenDoor/CloseDoor call sites would otherwise be compiled while those events are being rebuilt.
    # #3161: while the listener and door classes are current the garage and lift controllers stay (each keeps or
    # rebuilds itself in place by its own stamp): deleting BP_LundenGarageControl made the commandlet load its
    # referencers (the car) and took 8 of the step's 10.5 minutes.
    generated = (TARGET, LIFTS) + tuple(t for _, t in ENTRANCE_LEVELS.values()) + (home_keep.PATH,)
    refuse_stale_versioned()
    if not classes_current():
        generated += (garage_control.PATH, lift_control.PATH)
    for package in generated:
        drop_generated(package)
    listener = build_listener()
    cls = build_class(listener)
    build_level(cls, m, listener.generated_class())
    control = garage_control.controller(cls, SPEC) if any(d.get("control") for d in m["doors"]) else None
    lift = lift_control.controller(cls, listener.generated_class()) if m["interaction"].get("lifts") else None
    build_entrances(cls, m, control, lift)
    build_lift_level(cls, m)
    warn_later_builders()
    u.log("LUNDEN_INTERACTION_OK")


def classes_current():
    """#3161: the listener and the door class already carry this SPEC (build_listener/build_class save nothing)."""
    for path in (LISTENER, DOOR):
        bp = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not bp or ASSETS.get_metadata_tag(bp, SPEC_TAG) != SPEC:
            return False
    return True


def refuse_stale_versioned():
    """#3272: BP_LundenSwingDoor and BP_LundenInteractionListener are versioned (Git LFS, read-only until locked) and
    carry SPEC. After a change to this script, garage_control.py or tap_audio.py a checkout whose committed classes
    still carry the old hash would fail to save them halfway through, after the generated garage controller was
    dropped, and leave a half-built BP_LundenGarageControl that breaks build_car.py. Stop before anything is touched."""
    stale = []
    for path in (LISTENER, DOOR):
        bp = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        file = PROJECT / "Content" / (path[len("/Game/"):] + ".uasset")
        if bp and ASSETS.get_metadata_tag(bp, SPEC_TAG) != SPEC and file.is_file() and not os.access(file, os.W_OK):
            stale.append(f"{path} (spec {(ASSETS.get_metadata_tag(bp, SPEC_TAG) or 'none')[:12]}, script {SPEC[:12]})")
    if stale:
        raise RuntimeError("LUNDEN_INTERACTION_STALE the committed classes were not rebuilt after this script changed and "
                           "are read-only: " + "; ".join(stale) + ". Nothing was changed. Take git lfs lock on them, "
                           "clear the read-only attribute, run build_interaction.py again and commit them with the script.")


def warn_later_builders():
    """#3265: the levels above were rebuilt from the imported ones, so every later builder's actors on them (the
    clubhouse and its BIO, the cats, the notes ...) are gone until those builders run again: a standalone run that stops
    here leaves a checkout whose PIE has no clubhouse floor. Names them in sync-import.ps1's own order."""
    text = (PROJECT.parents[1] / "tools/unreal-engine/sync-import.ps1").read_text(encoding="utf-8")
    steps = re.search(r"Invoke-Builders @\(('build_l1007'[^)]*)\)", text)
    names = re.findall(r"'(build_[a-z0-9_]+)'", steps.group(1)) if steps else []
    later = names[names.index("build_interaction") + 1:] if "build_interaction" in names else []
    u.log_warning("LUNDEN_INTERACTION_RERUN the interaction levels were rebuilt without the later builders' actors: run "
                  "sync-import.ps1, or these again in this order: " + (", ".join(n + ".py" for n in later) or "see sync-import.ps1"))


if __name__ == "__main__":
    main(sys.argv[1:])
