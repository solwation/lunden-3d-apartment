"""#2708: the courtyard slide ride (#1414, src/slidemovement.js SlideRide) on the site level: up the ladder, onto the
deck, down the chute and off at its end, as the web guides it. Built by build_site.py; the numbers come from
tools/unreal-engine/slide-contract.json (slide-contract.mjs, from COURTYARD.slide, slideLayout, slideSample, PLAYER and
main.js's words).

BP_LundenSlideRide (tag slide-ride:courtyard):
  * aim: the view ray meets one of the web's two pick boxes (`slide-ladder`, `slide-top`) within HOLD.reach with nothing
    in front: "Klättra upp och åk rutschkanan · E" under the crosshair (main.js use / updateFocus);
  * E (pad X) begins (SlideRide.begin) when the ordinary rules allow it (empty hands, not resting, walking) and the player
    stands on the deck (atop) or west of the deck within entryReach of the ladder's foot; else the web's blocked line.
    Walking and the capsule's collision stop, the view turns east and down (R.pitch), and the path's nodes are set: from
    the feet to the ladder's foot, up to its top, the deck (the eye down to the seated eye), the chute's bottom, the
    run-out and the exit (the first of exitSpot's candidates with level ground there and room for the capsule);
  * riding: every frame the feet and the eye follow slideSample (smoothstep along each leg); the view stays free to look
    round; "Åker rutschkana · E / mellanslag avbryter";
  * the end: off at the exit, walking again with the standing eye, facing the way the view looks (SlideRide.finish);
  * E, Space or C (pad X, A, B) cancel (SlideRide.cancel): back where you stood, walking again.
#3044: the web's free-path checks along the ground (from the feet to the ladder's foot, and from the run-out to the exit) are
a sweep of the player's capsule (ClearPath). Not ported: `life.interrupt` (the web's chore runner, G13, is not in Unreal).
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp
import river_fishing_input as inputs
from build_drawings import ensure_asset, save
from build_pilot_doors import blueprint

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/slide-contract.json"
FOLDER = "/Game/Lunden/Generated/SiteWorld"
PATH = FOLDER + "/BP_LundenSlideRide"
WIDGET = FOLDER + "/WBP_LundenSlidePrompt"
ME = pp.class_path(PATH) + ":"
UMG = "/Script/UMG."
PAWN = "/Script/Engine.Pawn"
CHARACTER = "/Script/Engine.Character"
TAG = "slide-ride:courtyard"
SETTLE = .25  # s between a start and an end (as build_outdoor_gym.py: one E press never starts and ends a ride)
TINY = 1e-6
BADGE_S = 2.5  # s the blocked line shows (*guess*: the web shows it as a passing badge)
REACH_CM = 220.0  # src/config.js HOLD.reach (main.js raycaster.far)
PATH_LIFT_CM = 5.0  # #3044: the free-path sweep's capsule over the ground (*guess*: clear of the level courtyard's floor)
METHODS = ("InputAllowed", "ClearSight", "Aimed", "ClearPath", "FindExit", "Begin", "Ride", "Finish", "Cancel", "ShowLine", "TickSlide")
STATE = {"Active": pp.BOOL, "Elapsed": pp.REAL, "NodeFeet": pp.array(pp.VEC), "NodeEye": pp.array(pp.REAL),
         "NodeSeconds": pp.array(pp.REAL), "NodePhase": pp.array(pp.STRING), "Phase": pp.STRING, "Exit": pp.VEC,
         "StandFeet": pp.VEC, "StandEye": pp.REAL, "SwitchedAt": pp.REAL, "Ordered": pp.BOOL, "Rides": pp.INT,
         "Ended": pp.STRING, "Holding": pp.BOOL, "BlockedUntil": pp.REAL, "LastLine": pp.STRING, "BestAlong": pp.REAL, "Found": pp.BOOL}


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def pressed(g, keys):
    pc = inputs.controller(g)
    result = None
    for key in keys:
        down = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key)
        result = down if result is None else g.op("BooleanOR", A=result, B=down)
    return result


def settled(g):
    return num(g, g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("SwitchedAt")), "Greater", SETTLE)


def half(g, who):
    return g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", g.get("CapsuleComponent", CHARACTER, who))


def feet(g, who):
    return g.op("Subtract_VectorVector", A=inputs.location(g, who), B=g.op("MakeVector", Z=half(g, who)))


def merge(g, other):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    pp.link(other.exec, pp.inp(node, "execute"))


# the prompt ----------------------------------------------------------------------------------------------------------------

def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def prompt_widget():
    """index.html #prompt under the crosshair: one line on a dark rounded panel."""
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Line"):
        add(bp, u.CanvasPanel, "Root", "")
        add(bp, u.Border, "Panel", "Root")
        box = add(bp, u.InvalidationBox, "Line", "Panel")
        box.set_editor_property("can_cache", False)
        add(bp, u.TextBlock, "LineText", "Line")
    slot = lookup(bp, "Panel").get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, 0))
    slot.set_position(u.Vector2D(0, 36))
    slot.set_auto_size(True)
    panel = lookup(bp, "Panel")
    panel.set_padding(u.Margin(10, 4, 10, 4))
    panel.set_brush_color(u.LinearColor(srgb(20), srgb(35), srgb(45), .75))
    text = lookup(bp, "LineText")
    font = text.get_editor_property("font")
    font.set_editor_property("size", 14)
    text.set_editor_property("font", font)
    text.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "SetLine") if "SetLine" in map(str, pp.BP.list_graph_names(bp)) else None
    if editor:
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {"Text": pp.out(entry, "Text")}
    else:
        g, p = pp.function(bp, "SetLine", [("Text", pp.STRING)])
    label = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Line")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Text"]))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


# the ride ------------------------------------------------------------------------------------------------------------------

def aimed(bp):
    """Aimed() -> Hit: the view ray enters one of the pick boxes within REACH_CM with clear sight (slab test, axis aligned)."""
    g, _ = pp.function(bp, "Aimed", [], [("Hit", pp.BOOL)])
    g.set("Found", False)
    g.set("BestAlong", REACH_CM)
    eye, ray = inputs.eye(g), inputs.forward(g)
    centre, index, done = g.loop(g.get("PickCentre"))
    o = split(g, g.op("Subtract_VectorVector", A=eye, B=centre))
    d = split(g, ray)
    h = split(g, g.item(g.get("PickExtent"), index))
    enter = leave = None
    for oi, di, hi in zip(o, d, h):
        safe = g.op("SelectFloat", A=di, B=TINY, bPickA=num(g, g.op("Abs", A=di), "Greater", TINY))
        t1 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=hi, B=-1), B=oi), B=safe)
        t2 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=hi, B=oi), B=safe)
        lo, hi_ = g.op("FMin", A=t1, B=t2), g.op("FMax", A=t1, B=t2)
        enter = lo if enter is None else g.op("FMax", A=enter, B=lo)
        leave = hi_ if leave is None else g.op("FMin", A=leave, B=hi_)
    along = g.op("FMax", A=enter, B=0)
    hit = g.op("BooleanAND", A=num(g, enter, "LessEqual", leave), B=num(g, leave, "GreaterEqual", 0))
    g.branch(g.op("BooleanAND", A=hit, B=num(g, along, "Less", g.get("BestAlong"))))
    point = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=ray, B=along))
    g.branch(pp.out(g.node_of(ME + "ClearSight", From=eye, To=point), "Clear"))
    g.set("Found", True)
    g.set("BestAlong", along)
    tail = g.fork(done, 900)
    tail.ret(Hit=tail.get("Found"))


def clear_path(bp):
    """ClearPath(From, To) -> Clear (#3044): the web's free-path test (SlideRide begin / exitSpot: `free` every clearanceStep
    along the ground from one point to the other, the slide's own outline ignored) as a sweep of the player's capsule from
    one pair of feet to the other, PATH_LIFT_CM over the ground (the courtyard's level ground; the slide's imported meshes
    have no simple collision, so it is not in the way)."""
    g, p = pp.function(bp, "ClearPath", [("From", pp.VEC), ("To", pp.VEC)], [("Clear", pp.BOOL)])
    who = inputs.pawn(g)
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the slide path ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=who)
    lift = g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=half(g, who), B=PATH_LIFT_CM))
    radius = g.pure("CapsuleComponent:GetScaledCapsuleRadius", g.get("CapsuleComponent", CHARACTER, who))
    sweep = g.node_of("KismetSystemLibrary:CapsuleTraceSingleByProfile", Start=g.op("Add_VectorVector", A=p["From"], B=lift),
                      End=g.op("Add_VectorVector", A=p["To"], B=lift), Radius=radius, HalfHeight=half(g, who), ProfileName="Pawn",
                      bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    g.ret(Clear=g.op("Not_PreBool", A=pp.out(sweep, "ReturnValue")))


def find_exit(bp, C):
    """FindExit() -> Found, Spot: exitSpot's candidates in order: the floor under it within maxExitDrop of the courtyard's
    level and room there for the player's capsule."""
    g, _ = pp.function(bp, "FindExit", [], [("Found", pp.BOOL), ("Spot", pp.VEC)])
    who = inputs.pawn(g)
    drop = C["slide"]["ride"]["maxExitDrop"] * 100
    spot, _, done = g.loop(g.get("Exits"))
    start = g.op("Add_VectorVector", A=spot, B=g.op("MakeVector", Z=150.0))
    end = g.op("Subtract_VectorVector", A=spot, B=g.op("MakeVector", Z=150.0))
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the slide exit ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=who)
    trace = g.node_of("KismetSystemLibrary:LineTraceSingleByProfile", Start=start, End=end, ProfileName="Pawn", bTraceComplex=False,
                      ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    g.branch(pp.out(trace, "ReturnValue"))
    floor = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit")), "ImpactPoint"))
    g.branch(num(g, g.op("Abs", A=g.op("Subtract_DoubleDouble", A=floor, B=split(g, spot)[2])), "LessEqual", drop))
    x, y, _ = split(g, spot)
    at = g.op("MakeVector", X=x, Y=y, Z=floor)
    capsule = g.get("CapsuleComponent", CHARACTER, who)
    radius = g.pure("CapsuleComponent:GetScaledCapsuleRadius", capsule)
    centre = g.op("Add_VectorVector", A=at, B=g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=half(g, who), B=2.0)))
    room = g.node_of("KismetSystemLibrary:CapsuleTraceSingleByProfile", Start=centre,
                     End=g.op("Add_VectorVector", A=centre, B=g.op("MakeVector", Z=1.0)), Radius=radius, HalfHeight=half(g, who),
                     ProfileName="Pawn", bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    blocked = pp.out(room, "ReturnValue")
    g.branch(g.op("Not_PreBool", A=blocked))
    # #3044: and the way there from the run-out along the ground is free (exitSpot's free path)
    rx, ry, _ = split(g, g.get("Runout"))
    g.branch(pp.out(g.node_of(ME + "ClearPath", From=g.op("MakeVector", X=rx, Y=ry, Z=floor), To=at), "Clear"))
    g.ret(Found=True, Spot=at)
    tail = g.fork(done, 1200)
    tail.ret(Found=False, Spot=tail.op("MakeVector"))


def begin(bp, C):
    """Begin() -> Started: SlideRide.begin."""
    g, _ = pp.function(bp, "Begin", [], [("Started", pp.BOOL)])
    no = lambda chain: chain.ret(Started=False)
    who, pc = inputs.pawn(g), inputs.controller(g)
    no(g.fork(g.branch(g.op("Not_PreBool", A=g.get("Active"))), g.y + 300))
    no(g.fork(g.branch(pp.out(g.node_of(ME + "InputAllowed", CheckHandUse=False), "Allowed")), g.y + 300))
    hand = inputs.typed_component(g, who, inputs.HAND)  # #2340: nor with a drawing (main.js !heldItem())
    no(g.fork(g.branch(g.op("Not_PreBool", A=g.get("SheetHeld", inputs.HAND, hand))), g.y + 300))
    at = feet(g, who)
    x, y, z = split(g, at)
    S, E = C["slide"], C["entry"]
    atop = g.op("BooleanAND", A=num(g, g.op("Abs", A=g.op("Subtract_DoubleDouble", A=z, B=S["h"] * 100)), "LessEqual", C["player"]["stepUp"] * 100),
                B=g.op("BooleanAND", A=num(g, g.op("Abs", A=g.op("Subtract_DoubleDouble", A=x, B=S["x"] * 100)), "LessEqual", E["atopHalf"] * 100),
                       B=num(g, g.op("Abs", A=g.op("Subtract_DoubleDouble", A=y, B=S["z"] * 100)), "LessEqual", E["atopHalf"] * 100)))
    ladder = g.get("Ladder")
    near = g.op("BooleanAND", A=num(g, x, "LessEqual", E["westOf"] * 100),
                B=num(g, g.op("Vector_Distance2D", V1=at, V2=ladder), "LessEqual", E["reach"] * 100))
    no(g.fork(g.branch(g.op("BooleanOR", A=atop, B=near)), g.y + 300))
    # #3044: from beside the ladder, the way to its foot along the ground is free (SlideRide.begin's free path)
    free = pp.out(g.node_of(ME + "ClearPath", From=at, To=g.op("MakeVector", X=split(g, ladder)[0], Y=split(g, ladder)[1], Z=z)), "Clear")
    no(g.fork(g.branch(g.op("BooleanOR", A=atop, B=free)), g.y + 300))
    exit_ = g.node_of(ME + "FindExit")
    no(g.fork(g.branch(pp.out(exit_, "Found")), g.y + 300))
    g.set("Exit", pp.out(exit_, "Spot"))
    move = g.get("CharacterMovement", CHARACTER, who)
    g.run("MovementComponent:StopMovementImmediately", target=move)
    g.run("CharacterMovementComponent:SetMovementMode", target=move, NewMovementMode="MOVE_None", NewCustomMode=0)
    g.run("Actor:SetActorEnableCollision", target=who, bNewActorEnableCollision=False)
    g.set("StandFeet", feet(g, who))
    g.set("StandEye", g.get("BaseEyeHeight", PAWN, who))
    eye, seat = C["player"]["eye"] * 100, C["player"]["seatEye"] * 100
    R = S["ride"]
    for name in ("NodeFeet", "NodeEye", "NodeSeconds", "NodePhase"):
        g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get(name))

    def node(chain, where, eye_cm, seconds, phase):
        chain.run("KismetArrayLibrary:Array_Add", TargetArray=chain.get("NodeFeet"), NewItem=where)
        chain.run("KismetArrayLibrary:Array_Add", TargetArray=chain.get("NodeEye"), NewItem=eye_cm)
        chain.run("KismetArrayLibrary:Array_Add", TargetArray=chain.get("NodeSeconds"), NewItem=seconds)
        chain.run("KismetArrayLibrary:Array_Add", TargetArray=chain.get("NodePhase"), NewItem=phase)
    node(g, g.get("StandFeet"), eye, 0.0, "start")
    skip = g.fork(g.branch(g.op("Not_PreBool", A=atop)), g.y + 400)  # (on the deck: no ladder)
    node(g, g.get("Ladder"), eye, R["approach"], "approach")
    node(g, g.get("Top"), eye, R["climb"], "climb")
    merge(g, skip)
    node(g, g.get("Deck"), seat, R["settle"], "sit")
    node(g, g.get("Bottom"), seat, R["slide"], "slide")
    node(g, g.get("Runout"), seat, R["runout"], "runout")
    node(g, g.get("Exit"), eye, R["exit"], "exit")
    g.run("Controller:SetControlRotation", target=pc, NewRotation=g.op("MakeRotator", Roll=0, Pitch=C["view"]["pitch"], Yaw=C["view"]["yaw"]))
    g.set("Elapsed", 0.0)
    g.set("Phase", "start")
    g.set("Active", True)
    g.set("Holding", True)
    g.set("Rides", g.op("Add_IntInt", A=g.get("Rides"), B=1))
    g.set("SwitchedAt", inputs.game_time(g))
    g.ret(Started=True)


def ride(bp):
    """Ride(DeltaSeconds): SlideRide.update: slideSample along the nodes (smoothstep per leg); the end calls Finish."""
    g, p = pp.function(bp, "Ride", [("DeltaSeconds", pp.REAL)])
    g.branch(g.get("Active"))
    g.set("Elapsed", g.op("Add_DoubleDouble", A=g.get("Elapsed"), B=g.op("FMax", A=0, B=p["DeltaSeconds"])))
    if not g.g.add_local_variable("Left", pp.REAL, ""):
        raise RuntimeError("Could not add Left")
    left = lambda chain: pp.out(chain.at(chain.g.add_get_local_variable_node("Left")), "Left")

    def set_left(chain, value):
        node = chain.at(chain.g.add_set_local_variable_node("Left"))
        chain.step(node)
        pp.feed(node, "Left", value)
    set_left(g, g.get("Elapsed"))
    index, done = g.count(1, g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("NodeSeconds")), B=1))
    seconds = g.item(g.get("NodeSeconds"), index)
    later = g.fork(g.branch(num(g, left(g), "LessEqual", seconds)), g.y + 500)
    set_left(later, later.op("Subtract_DoubleDouble", A=left(later), B=later.item(later.get("NodeSeconds"), index)))
    t = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=left(g), B=g.op("FMax", A=seconds, B=TINY)), Min=0, Max=1)
    s = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=t, B=t), B=g.op("Subtract_DoubleDouble", A=3, B=g.op("Multiply_DoubleDouble", A=2, B=t)))
    prev = g.op("Subtract_IntInt", A=index, B=1)
    at = g.op("VLerp", A=g.item(g.get("NodeFeet"), prev), B=g.item(g.get("NodeFeet"), index), Alpha=s)
    eye = g.op("Lerp", A=g.item(g.get("NodeEye"), prev), B=g.item(g.get("NodeEye"), index), Alpha=s)
    who = inputs.pawn(g)
    g.run("Actor:K2_SetActorLocation", target=who, NewLocation=g.op("Add_VectorVector", A=at, B=g.op("MakeVector", Z=half(g, who))),
          bSweep=False, bTeleport=True)
    g.set("BaseEyeHeight", g.op("Subtract_DoubleDouble", A=eye, B=half(g, who)), PAWN, who)
    g.set("Phase", g.item(g.get("NodePhase"), index))
    g.ret()
    tail = g.fork(done, 1400)
    tail.run(ME + "Finish")


def finish(bp):
    """Finish() / Cancel(): off at the exit (finish) or back where the ride began (cancel), walking with the standing eye."""
    for name, place, why in (("Finish", "Exit", "complete"), ("Cancel", "StandFeet", "abort")):
        g, _ = pp.function(bp, name)
        g.branch(g.get("Active"))
        who = inputs.pawn(g)
        g.set("Active", False)
        g.set("BaseEyeHeight", g.get("StandEye"), PAWN, who)
        g.run("Actor:SetActorEnableCollision", target=who, bNewActorEnableCollision=True)
        g.run("Actor:K2_SetActorLocation", target=who, NewLocation=g.op("Add_VectorVector", A=g.get(place),
              B=g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=half(g, who), B=2.0))), bSweep=False, bTeleport=True)
        g.run("CharacterMovementComponent:SetMovementMode", target=g.get("CharacterMovement", CHARACTER, who),
              NewMovementMode="MOVE_Walking", NewCustomMode=0)
        g.set("Phase", "")
        g.set("Ended", why)
        g.set("SwitchedAt", inputs.game_time(g))


def show_line(bp):
    g, p = pp.function(bp, "ShowLine", [("Text", pp.STRING)])
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=p["Text"], B=g.get("LastLine")))
    g.set("LastLine", p["Text"])
    once = g.fork(g.branch(inputs.valid(g, g.get("Board"))), 600)
    widget = once.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", inputs.controller(once))
    once.step(widget)
    once.set("Board", pp.out(widget, "ReturnValue"))
    once.run(UMG + "UserWidget:AddToViewport", once.get("Board"), ZOrder=2)
    merge(g, once)
    empty = g.pure("KismetStringLibrary:IsEmpty", InString=p["Text"])
    hide = g.fork(g.branch(g.op("Not_PreBool", A=empty)), 900)
    hide.run(UMG + "Widget:SetVisibility", hide.get("Board"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("Board"), InVisibility="HitTestInvisible")
    g.run(pp.class_path(WIDGET) + ":SetLine", g.get("Board"), Text=p["Text"])


def tick(bp, C):
    g, p = pp.function(bp, "TickSlide", [("DeltaSeconds", pp.REAL)])
    T = C["texts"]
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    near = num(g, g.op("Vector_Distance", V1=inputs.location(g, who), V2=g.get("Deck")), "LessEqual", 1500.0)
    far = g.fork(g.branch(g.op("BooleanOR", A=near, B=g.get("Active"))), 300)
    far.run(ME + "ShowLine", Text="")
    standing = g.fork(g.branch(g.get("Active")), 900)
    # riding: cancel keys, then the path
    # (the E that began the ride counts only once it is let go: the web ignores a held key's repeats, e.repeat)
    pc = inputs.controller(g)
    held = g.op("BooleanOR", A=g.pure("PlayerController:IsInputKeyDown", target=pc, Key="E"),
                B=g.pure("PlayerController:IsInputKeyDown", target=pc, Key="Gamepad_FaceButton_Left"))
    g.set("Holding", g.op("BooleanAND", A=g.get("Holding"), B=held))
    keys = pressed(g, ("E", "SpaceBar", "C", "Gamepad_FaceButton_Left", "Gamepad_FaceButton_Bottom", "Gamepad_FaceButton_Right"))
    ready = g.op("BooleanAND", A=settled(g), B=g.op("Not_PreBool", A=g.get("Holding")))
    going = g.fork(g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=keys, B=ready))), 1200)
    going.run(ME + "Cancel")
    going.run(ME + "ShowLine", Text="")
    g.run(ME + "ShowLine", Text=T["riding"])
    g.run(ME + "Ride", DeltaSeconds=p["DeltaSeconds"])
    # standing: aim, the words and E
    s = standing
    hide = s.fork(s.branch(pp.out(s.node_of(ME + "Aimed"), "Hit")), 600)
    hide.run(ME + "ShowLine", Text="")
    # (the web's badge with the blocked line stays a while: BADGE_S s, then the words under the crosshair again)
    recent = num(s, inputs.game_time(s), "Less", s.get("BlockedUntil"))
    s.run(ME + "ShowLine", Text=s.op("SelectString", A=T["blocked"], B=f"{T['verb']} {T['name']} · E", bPickA=recent))
    s.branch(s.op("BooleanAND", A=pressed(s, ("E", "Gamepad_FaceButton_Left")), B=settled(s)))
    s.set("SwitchedAt", inputs.game_time(s))
    started = pp.out(s.node_of(ME + "Begin"), "Started")
    s.branch(s.op("Not_PreBool", A=started))
    s.set("Ended", "blocked")
    s.set("BlockedUntil", s.op("Add_DoubleDouble", A=inputs.game_time(s), B=BADGE_S))
    s.run(ME + "ShowLine", Text=T["blocked"])


def build(spawner):
    C = contract()
    board = prompt_widget()
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in METHODS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    L = C["layout"]
    defaults = {
        "PickCentre": [u.Vector(*p["centre"]) for p in C["picks"]],
        "PickExtent": [u.Vector(*(v / 2 for v in p["size"])) for p in C["picks"]],
        "Exits": [u.Vector(*e) for e in C["exits"]],
        **{k.capitalize(): u.Vector(*L[k]["unreal"]) for k in ("ladder", "top", "deck", "bottom", "runout")},
        "SwitchedAt": -1e9,
    }
    kinds = {"PickCentre": pp.array(pp.VEC), "PickExtent": pp.array(pp.VEC), "Exits": pp.array(pp.VEC),
             "Ladder": pp.VEC, "Top": pp.VEC, "Deck": pp.VEC, "Bottom": pp.VEC, "Runout": pp.VEC}
    pp.variables(bp, {**kinds, **STATE, "Board": pp.BP.get_object_reference_type(board)})
    for name in ("Active", "Elapsed", "Phase", "Rides", "Ended", "Exit", "StandFeet", "NodeFeet", "NodeEye"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    inputs.input_allowed(bp)
    inputs.clear_sight(bp)
    aimed(bp)
    clear_path(bp)
    find_exit(bp, C)
    begin(bp, C)
    finish(bp)
    ride(bp)
    show_line(bp)
    tick(bp, C)
    g = pp.events(bp)
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 800)
    g.branch(g.op("Not_PreBool", A=g.get("Ordered")))  # (the controller reads its keys first: one press, one frame)
    g.branch(inputs.valid(g, inputs.controller(g)))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=inputs.controller(g))
    g.set("Ordered", True)
    play.run(ME + "TickSlide", DeltaSeconds=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1100)
    g.run(ME + "Cancel")
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    for name, value in defaults.items():
        default.set_editor_property(name, value)
    save(bp)
    actor = spawner.spawn_actor_from_class(bp.generated_class(), u.Vector(*L["deck"]["unreal"]))
    actor.set_actor_label("Courtyard slide ride")
    actor.tags = [u.Name(TAG)]
    return actor
