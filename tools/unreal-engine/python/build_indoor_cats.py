"""Put the web's indoor cat behind L1007's doors (#2655, part of #2344).

The web's cat (src/cat.js CatSpawner) turns up behind a door the visitor opens: 30 % on an empty door, 12 % stolen from
another door, and reopening its own door after closing it, half the time it is gone, else it moves. It rests where the
moment says (catrest.js restPlan: a sun patch while the sun shines in, the bed in the evening, a radiator otherwise),
else sits up on furniture or on the floor beyond the door. It sleeps until the visitor comes near (a stretch, then it
sits), washes or looks about in blocks while it sits (catlife.js sitChoice), and walks off when left alone (countIgnored,
leave: away from the visitor, round obstacles; on furniture it turns away where it is).

export-indoor-cats.js runs the production placement on the real world for every door and side and keeps the spots each
choice can give (measurements.json interaction.indoorCats). BP_LundenIndoorCat (a child of BP_LundenInteractionListener,
#2312) makes the web's draws on every door change and plays one of the breed/coat models (import_courtyard_cat.py) with
its Walk, Look, Wash and Sleep clips. Logs LUNDEN_INDOOR_CATS_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_interaction import LISTENER
from import_world import GENERATED_ROOT, read_stamp, sha256_file
from import_courtyard_cat import model_assets

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
DEST = "/Game/Lunden/Generated/IndoorCats"
CONTROL = DEST + "/BP_LundenIndoorCat"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
ME = pp.class_path(CONTROL) + ":"
ARRAY = "KismetArrayLibrary:"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
ANIMATION = BP.get_object_reference_type(u.AnimationAsset.static_class())
WALK, LOOK, WASH, SLEEP = range(4)  # clip order (export-indoor-cats.js INDOOR_CLIPS)
LEAVE_OFFSETS = [0, 0.5, -0.5, 1.0, -1.0, 1.5, -1.5, 2.2, -2.2]  # src/cat.js leave(): radians off "away"
LEAVE_CLEAR = 16.0  # cm: src/cat.js leave() keeps 0.16 m from a wall
R, I, B, S, V = pp.REAL, pp.INT, pp.BOOL, pp.STRING, pp.VEC
TUNABLES = {
    "Appear": R, "Steal": R, "Vanish": R, "FurnitureChance": R, "RestChance": R, "MinSun": R, "LowSun": R,
    "EveningFrom": R, "EveningTo": R, "WakeCm": R, "StayScale": R, "StretchSeconds": R, "SitBlock": R, "GroomWeight": R,
    "WrapWeight": R, "LookWeight": R, "IgnoredSeconds": R, "LeaveDistCm": R, "LeaveSpeedCm": R, "LeaveFade": R, "Rise": R,
    "Sets": I, "ClipCount": I,
}
DATA = {
    "FigureActors": pp.array(ACTOR), "Figures": pp.array(FIGURE), "AllClips": pp.array(ANIMATION), "Weights": pp.array(R),
    "Names": pp.array(S), "Breeds": pp.array(S), "DoorIds": pp.array(S), "DoorCentres": pp.array(V), "DoorNormals": pp.array(V),
    "SpotCm": pp.array(V), "SpotYaw": pp.array(R), "SpotOn": pp.array(I), "SpotSleep": pp.array(I),
    "SetStart": pp.array(I), "SetCount": pp.array(I), "SetSpots": pp.array(I), "LeaveOffsets": pp.array(R),
}
STATE = {
    "Sky": ACTOR, "Visible": B, "Figure": I, "CatName": S, "CatDoor": S, "ClosedSince": B, "Rest": I, "Waking": B,
    "WakeT": R, "On": I, "Ignored": R, "SitT": R, "Block": I, "Clip": I, "Leaving": B, "LeaveT": R, "LeaveYaw": R,
    "LeaveFrom": R, "LeaveD": R, "LeaveGone": R, "LastSet": I, "LastSpot": I, "Base": I, "SetPick": I, "NewFigure": I,
    "Roll": R, "BestD": R, "BestYaw": R, "Away": R, "TryD": R, "Encounters": I, "Wakes": I, "Leaves": I, "Vanished": I,
    # test hooks (#2655): -1 = the web's own draw
    "ForceRoll": R, "ForceSet": I, "ForceSpot": I, "ForceFigure": I,
}
VARIABLES = {**TUNABLES, **DATA, **STATE}
FUNCTIONS = ("PlayClip", "HideCat", "DrawRoll", "ChooseSet", "MaybeNewCat", "PlaceBehind", "StartLeave", "LeaveStep", "Step")
EVENT = "OnInteractableChanged"


def op(g, name, **args):
    return g.op(name, **args)


def player_location(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    return g.pure("Actor:K2_GetActorLocation", pawn)


def figure_actor(g):
    return g.item(g.get("FigureActors"), g.get("Figure"))


def play_clip(bp):
    """PlayClip(Index): the clip on the current figure, only when it changes."""
    g, p = pp.function(bp, "PlayClip", [("Index", I)])
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    g.branch(op(g, "NotEqual_IntInt", A=p["Index"], B=g.get("Clip")))
    g.set("Clip", p["Index"])
    clip = g.item(g.get("AllClips"), op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=g.get("Figure"), B=g.get("ClipCount")), B=g.get("Clip")))
    g.run("SkeletalMeshComponent:PlayAnimation", g.item(g.get("Figures"), g.get("Figure")), NewAnimToPlay=clip, bLooping=True)


def hide_cat(bp):
    """HideCat: src/cat.js hide()."""
    g, _ = pp.function(bp, "HideCat")
    for name, value in (("Visible", False), ("CatDoor", ""), ("Leaving", False), ("Rest", 0), ("Waking", False), ("Clip", -1)):
        g.set(name, value)
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    g.run("Actor:SetActorHiddenInGame", figure_actor(g), bNewHidden=True)


def draw_roll(bp):
    """DrawRoll: Roll = a uniform draw, or ForceRoll when a test sets it."""
    g, _ = pp.function(bp, "DrawRoll")
    forced = op(g, "GreaterEqual_DoubleDouble", A=g.get("ForceRoll"), B=0.0)
    g.set("Roll", op(g, "SelectFloat", A=g.get("ForceRoll"), B=op(g, "RandomFloat"), bPickA=forced))


def count_at(g, offset):
    return g.item(g.get("SetCount"), op(g, "Add_IntInt", A=g.get("Base"), B=offset))


def choose_set(bp, sky_class):
    """ChooseSet: roomSpot's order. Rest (CAT_REST.chance) where restPlan says (sun ≥ minSun: the month and hour's sun set;
    evening: the bed; else a radiator) when that set has a spot; else furniture (CAT_FURNITURE.chance); else the floor."""
    g, _ = pp.function(bp, "ChooseSet")
    furniture = op(g, "BooleanAND", A=op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("FurnitureChance")),
                   B=op(g, "Greater_IntInt", A=count_at(g, 1), B=0))
    g.set("SetPick", op(g, "SelectInt", A=1, B=0, bPickA=furniture))
    rest_roll = op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("RestChance"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    sun_y = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("SunDirection", SKY, sky)), "Z")
    t = op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=sun_y, B=g.get("LowSun")),
                                  B=op(g, "Subtract_DoubleDouble", A=0.35, B=g.get("LowSun"))), Min=0.0, Max=1.0)
    smooth = op(g, "Multiply_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=t, B=t),
                B=op(g, "Subtract_DoubleDouble", A=3.0, B=op(g, "Multiply_DoubleDouble", A=2.0, B=t)))
    own = g.get("WeatherOvercast", SKY, sky)
    overcast = op(g, "FClamp", Value=op(g, "SelectFloat", A=own, B=op(g, "FMax", A=g.get("Rain", SKY, sky), B=g.get("Snow", SKY, sky)),
                                         bPickA=op(g, "GreaterEqual_DoubleDouble", A=own, B=0.0)), Min=0.0, Max=1.0)
    sun = op(g, "Multiply_DoubleDouble", A=smooth, B=op(g, "Subtract_DoubleDouble", A=1.0, B=overcast))
    hour = op(g, "FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.999)
    evening = op(g, "BooleanOR", A=op(g, "GreaterEqual_DoubleDouble", A=hour, B=g.get("EveningFrom")),
                 B=op(g, "Less_DoubleDouble", A=hour, B=g.get("EveningTo")))
    month = op(g, "Clamp", Value=g.get("Month", SKY, sky), Min=1, Max=12)
    sun_set = op(g, "Add_IntInt", A=4, B=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=op(g, "Subtract_IntInt", A=month, B=1), B=24),
                                            B=op(g, "FFloor", A=hour)))
    rest_set = op(g, "SelectInt", A=sun_set, B=op(g, "SelectInt", A=2, B=3, bPickA=evening),
                  bPickA=op(g, "GreaterEqual_DoubleDouble", A=sun, B=g.get("MinSun")))
    usable = op(g, "BooleanAND", A=rest_roll, B=op(g, "Greater_IntInt", A=count_at(g, rest_set), B=0))
    g.set("SetPick", op(g, "SelectInt", A=rest_set, B=g.get("SetPick"), bPickA=usable))


def maybe_new_cat(bp):
    """MaybeNewCat: a cat turning up from nowhere is a new cat (pickCat's breed weight and coat, a name); one that moved keeps it."""
    g, _ = pp.function(bp, "MaybeNewCat")
    g.branch(op(g, "Not_PreBool", A=g.get("Visible")))
    weights = g.get("Weights")
    total = g.item(weights, op(g, "Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=weights), B=1))
    g.set("Roll", op(g, "Multiply_DoubleDouble", A=op(g, "RandomFloat"), B=total))
    g.set("NewFigure", 0)
    item, index, done = g.loop(g.get("Weights"))
    g.set("NewFigure", op(g, "SelectInt", A=op(g, "Add_IntInt", A=index, B=1), B=g.get("NewFigure"),
                          bPickA=op(g, "LessEqual_DoubleDouble", A=item, B=g.get("Roll"))))
    end = g.fork(done, 400)
    last = op(end, "Subtract_IntInt", A=end.pure(ARRAY + "Array_Length", TargetArray=end.get("Weights")), B=1)
    pick = op(end, "Min", A=end.get("NewFigure"), B=last)
    forced = op(end, "GreaterEqual_IntInt", A=end.get("ForceFigure"), B=0)
    end.set("Figure", op(end, "SelectInt", A=op(end, "Min", A=end.get("ForceFigure"), B=last), B=pick, bPickA=forced))
    names = end.get("Names")
    end.set("CatName", end.item(names, op(end, "RandomIntegerInRange", Min=0,
                                         Max=op(end, "Subtract_IntInt", A=end.pure(ARRAY + "Array_Length", TargetArray=names), B=1))))
    end.set("Encounters", op(end, "Add_IntInt", A=end.get("Encounters"), B=1))


def place_behind(bp):
    """PlaceBehind(Door): the side the visitor opened it from, the set, a spot of it; src/cat.js placeBehind."""
    g, p = pp.function(bp, "PlaceBehind", [("Door", I)])
    rel = op(g, "Subtract_VectorVector", A=player_location(g), B=g.item(g.get("DoorCentres"), p["Door"]))
    side = op(g, "SelectInt", A=0, B=1, bPickA=op(g, "GreaterEqual_DoubleDouble",
                                                  A=op(g, "Dot_VectorVector", A=rel, B=g.item(g.get("DoorNormals"), p["Door"])), B=0.0))
    g.set("Base", op(g, "Multiply_IntInt", A=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=p["Door"], B=2), B=side), B=g.get("Sets")))
    g.run(ME + "ChooseSet")
    forced_set = op(g, "GreaterEqual_IntInt", A=g.get("ForceSet"), B=0)
    g.set("SetPick", op(g, "SelectInt", A=g.get("ForceSet"), B=g.get("SetPick"), bPickA=forced_set))
    count = count_at(g, g.get("SetPick"))
    g.branch(op(g, "Greater_IntInt", A=count, B=0))
    count = count_at(g, g.get("SetPick"))
    last = op(g, "Subtract_IntInt", A=count, B=1)
    forced = op(g, "GreaterEqual_IntInt", A=g.get("ForceSpot"), B=0)
    k = op(g, "SelectInt", A=op(g, "Min", A=g.get("ForceSpot"), B=last), B=op(g, "RandomIntegerInRange", Min=0, Max=last), bPickA=forced)
    first = g.item(g.get("SetStart"), op(g, "Add_IntInt", A=g.get("Base"), B=g.get("SetPick")))
    g.set("LastSpot", g.item(g.get("SetSpots"), op(g, "Add_IntInt", A=first, B=k)))
    g.set("LastSet", g.get("SetPick"))
    g.run(ME + "MaybeNewCat")
    spot = g.get("LastSpot")
    turn = op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.item(g.get("SpotYaw"), spot))
    g.run("Actor:K2_SetActorLocationAndRotation", figure_actor(g), NewLocation=g.item(g.get("SpotCm"), g.get("LastSpot")),
          NewRotation=turn, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", figure_actor(g), bNewHidden=False)
    g.set("Rest", g.item(g.get("SpotSleep"), g.get("LastSpot")))
    g.set("On", g.item(g.get("SpotOn"), g.get("LastSpot")))
    g.set("Visible", True)
    g.set("CatDoor", g.item(g.get("DoorIds"), p["Door"]))
    for name, value in (("ClosedSince", False), ("Ignored", 0.0), ("Block", -1), ("Waking", False), ("Leaving", False), ("Clip", -1)):
        g.set(name, value)
    g.set("SitT", op(g, "Multiply_DoubleDouble", A=op(g, "RandomFloat"), B=4.0))
    g.run(ME + "PlayClip", Index=op(g, "SelectInt", A=SLEEP, B=WASH, bPickA=op(g, "Greater_IntInt", A=g.get("Rest"), B=0)))


def on_changed(bp):
    """OnInteractableChanged: src/cat.js onOpen (appear / steal / vanish / move) and onClose."""
    names = {str(n) for n in BP.list_graph_names(bp)}
    graph = pp.GRAPH.get_graph_editor_by_name(bp, EVENT) if EVENT in names else pp.GRAPH.get_graph_editor(BP.add_function_override(bp, EVENT))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    graph.remove_nodes([n for n in graph.list_all_nodes() if n != entry])
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    door = g.pure(ARRAY + "Array_Find", TargetArray=g.get("DoorIds"), ItemToFind=pp.out(entry, "Id"))
    g.branch(op(g, "GreaterEqual_IntInt", A=door, B=0))
    ours = op(g, "BooleanAND", A=g.get("Visible"), B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("CatDoor"), B=pp.out(entry, "Id")))
    closed = g.branch(pp.out(entry, "IsOpen"))
    shut = g.fork(closed, 300)
    shut.branch(op(shut, "BooleanAND", A=shut.get("Visible"),
                   B=shut.pure("KismetStringLibrary:EqualEqual_StrStr", A=shut.get("CatDoor"), B=pp.out(entry, "Id"))))
    shut.set("ClosedSince", True)
    g.run(ME + "DrawRoll")
    door_now = g.pure(ARRAY + "Array_Find", TargetArray=g.get("DoorIds"), ItemToFind=pp.out(entry, "Id"))
    other = g.branch(ours)
    g.branch(g.get("ClosedSince"))
    move = g.branch(op(g, "Less_DoubleDouble", A=g.get("Roll"), B=g.get("Vanish")))
    g.set("Vanished", op(g, "Add_IntInt", A=g.get("Vanished"), B=1))
    g.run(ME + "HideCat")
    m = g.fork(move, 600)
    m.run(ME + "PlaceBehind", Door=door_now)
    o = g.fork(other, 900)
    chance = op(o, "SelectFloat", A=o.get("Steal"), B=o.get("Appear"), bPickA=o.get("Visible"))
    o.branch(op(o, "Less_DoubleDouble", A=o.get("Roll"), B=chance))
    o.run(ME + "PlaceBehind", Door=o.pure(ARRAY + "Array_Find", TargetArray=o.get("DoorIds"), ItemToFind=pp.out(entry, "Id")))


def heading_vector(g, degrees):
    return op(g, "MakeVector", X=op(g, "DegCos", A=degrees), Y=op(g, "DegSin", A=degrees), Z=0.0)


def start_leave(bp):
    """StartLeave: src/cat.js leave(): away from the visitor, the free direction (9 tries, the longest by 30 cm), or on
    furniture turn away where it is."""
    g, _ = pp.function(bp, "StartLeave")
    cat = g.pure("Actor:K2_GetActorLocation", figure_actor(g))
    rel = op(g, "Subtract_VectorVector", A=cat, B=player_location(g))
    parts = g.node_of("KismetMathLibrary:BreakVector", InVec=rel)
    g.set("Away", op(g, "DegAtan2", Y=pp.out(parts, "Y"), X=pp.out(parts, "X")))
    turn = g.pure("Actor:K2_GetActorRotation", figure_actor(g))
    g.set("LeaveFrom", pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=turn), "Yaw"))
    for name, value in (("Leaving", True), ("LeaveT", 0.0), ("LeaveGone", 0.0), ("Rest", 0), ("Waking", False), ("Ignored", 0.0),
                        ("BestD", -1000.0)):
        g.set(name, value)
    g.set("BestYaw", g.get("Away"))
    g.set("Leaves", op(g, "Add_IntInt", A=g.get("Leaves"), B=1))
    floor = g.branch(op(g, "Greater_IntInt", A=g.get("On"), B=0))
    g.set("LeaveD", 0.0)
    g.set("LeaveYaw", g.get("Away"))
    g.run(ME + "PlayClip", Index=LOOK)
    f = g.fork(floor, 400)
    offset, _, done = f.loop(f.get("LeaveOffsets"))
    yaw = op(f, "Add_DoubleDouble", A=f.get("Away"), B=op(f, "Multiply_DoubleDouble", A=offset, B=57.29577951308232))
    start = op(f, "Add_VectorVector", A=f.pure("Actor:K2_GetActorLocation", figure_actor(f)), B=op(f, "MakeVector", X=0.0, Y=0.0, Z=15.0))
    end = op(f, "Add_VectorVector", A=start, B=op(f, "Multiply_VectorFloat", A=heading_vector(f, yaw), B=f.get("LeaveDistCm")))
    ignored = f.named("Utilities|Array|MakeArray")
    trace = f.run("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=False, ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(f.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    hit = f.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    free = op(f, "SelectFloat", A=op(f, "FMax", A=op(f, "Subtract_DoubleDouble", A=pp.out(hit, "Distance"), B=LEAVE_CLEAR), B=0.0),
              B=f.get("LeaveDistCm"), bPickA=pp.out(trace, "ReturnValue"))
    f.set("TryD", free)
    better = op(f, "Greater_DoubleDouble", A=f.get("TryD"), B=op(f, "Add_DoubleDouble", A=f.get("BestD"), B=30.0))
    f.set("BestYaw", op(f, "SelectFloat", A=yaw, B=f.get("BestYaw"), bPickA=better))
    f.set("BestD", op(f, "SelectFloat", A=f.get("TryD"), B=f.get("BestD"), bPickA=better))
    e = f.fork(done, 700)
    e.set("LeaveD", e.get("BestD"))
    e.set("LeaveYaw", e.get("BestYaw"))
    e.run(ME + "PlayClip", Index=WALK)


def leave_step(bp):
    """LeaveStep(Dt): src/cat.js updateLeaving: turn in 0.5 s, walk LeaveD at CAT_LEAVE.speed, gone after the fade."""
    g, p = pp.function(bp, "LeaveStep", [("Dt", R)])
    g.set("LeaveT", op(g, "Add_DoubleDouble", A=g.get("LeaveT"), B=p["Dt"]))
    t = op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=g.get("LeaveT"), B=0.5), Min=0.0, Max=1.0)
    ease = op(g, "Multiply_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=t, B=t),
              B=op(g, "Subtract_DoubleDouble", A=3.0, B=op(g, "Multiply_DoubleDouble", A=2.0, B=t)))
    target = op(g, "Subtract_DoubleDouble", A=g.get("LeaveYaw"), B=90.0)
    delta = op(g, "NormalizeAxis", Angle=op(g, "Subtract_DoubleDouble", A=target, B=g.get("LeaveFrom")))
    yaw = op(g, "Add_DoubleDouble", A=g.get("LeaveFrom"), B=op(g, "Multiply_DoubleDouble", A=delta, B=ease))
    left = op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.get("LeaveD"), B=g.get("LeaveGone")), B=0.0)
    go = op(g, "SelectFloat", A=op(g, "FMin", A=op(g, "Multiply_DoubleDouble", A=g.get("LeaveSpeedCm"), B=p["Dt"]), B=left), B=0.0,
            bPickA=op(g, "GreaterEqual_DoubleDouble", A=t, B=1.0))
    g.set("TryD", go)
    g.set("LeaveGone", op(g, "Add_DoubleDouble", A=g.get("LeaveGone"), B=g.get("TryD")))
    where = op(g, "Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", figure_actor(g)),
               B=op(g, "Multiply_VectorFloat", A=heading_vector(g, g.get("LeaveYaw")), B=g.get("TryD")))
    g.run("Actor:K2_SetActorLocationAndRotation", figure_actor(g), NewLocation=where,
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)
    walk = op(g, "Add_DoubleDouble", A=op(g, "Divide_DoubleDouble", A=g.get("LeaveD"), B=g.get("LeaveSpeedCm")),
              B=op(g, "Add_DoubleDouble", A=0.5, B=g.get("Rise")))
    gone = op(g, "Add_DoubleDouble", A=op(g, "FMax", A=0.5, B=op(g, "Subtract_DoubleDouble", A=walk, B=g.get("LeaveFade"))), B=g.get("LeaveFade"))
    g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("LeaveT"), B=gone))
    g.run(ME + "HideCat")


def step(bp):
    """Step(Dt): every frame while the cat is out: leaving, left alone (countIgnored), asleep / waking (restBehave), sitting."""
    g, p = pp.function(bp, "Step", [("Dt", R)])
    g.branch(g.get("Visible"))
    staying = g.branch(g.get("Leaving"))
    g.run(ME + "LeaveStep", Dt=p["Dt"])
    s = g.fork(staying, 300)
    scale = op(s, "SelectFloat", A=s.get("StayScale"), B=1.0, bPickA=op(s, "Greater_IntInt", A=s.get("Rest"), B=0))
    s.set("Ignored", op(s, "Add_DoubleDouble", A=s.get("Ignored"), B=op(s, "Multiply_DoubleDouble", A=p["Dt"], B=scale)))
    stay = s.branch(op(s, "GreaterEqual_DoubleDouble", A=s.get("Ignored"), B=s.get("IgnoredSeconds")))
    s.run(ME + "StartLeave")
    a = s.fork(stay, 600)
    sitting = a.branch(op(a, "Greater_IntInt", A=a.get("Rest"), B=0))
    asleep = a.branch(a.get("Waking"))
    a.set("WakeT", op(a, "Add_DoubleDouble", A=a.get("WakeT"), B=p["Dt"]))
    a.branch(op(a, "GreaterEqual_DoubleDouble", A=a.get("WakeT"), B=a.get("StretchSeconds")))
    for name, value in (("Rest", 0), ("Waking", False), ("SitT", 0.0), ("Ignored", 0.0), ("Block", -1)):
        a.set(name, value)
    z = a.fork(asleep, 900)
    cat = z.pure("Actor:K2_GetActorLocation", figure_actor(z))
    near = op(z, "Less_DoubleDouble", A=op(z, "VSizeXY", A=op(z, "Subtract_VectorVector", A=cat, B=player_location(z))), B=z.get("WakeCm"))
    z.branch(near)
    z.set("Waking", True)
    z.set("WakeT", 0.0)
    z.set("Wakes", op(z, "Add_IntInt", A=z.get("Wakes"), B=1))
    z.run(ME + "PlayClip", Index=LOOK)
    w = a.fork(sitting, 1200)
    w.set("SitT", op(w, "Add_DoubleDouble", A=w.get("SitT"), B=p["Dt"]))
    block = op(w, "FFloor", A=op(w, "Divide_DoubleDouble", A=w.get("SitT"), B=w.get("SitBlock")))
    w.branch(op(w, "NotEqual_IntInt", A=block, B=w.get("Block")))
    w.set("Block", op(w, "FFloor", A=op(w, "Divide_DoubleDouble", A=w.get("SitT"), B=w.get("SitBlock"))))
    total = op(w, "Add_DoubleDouble", A=w.get("GroomWeight"), B=op(w, "Add_DoubleDouble", A=w.get("WrapWeight"), B=w.get("LookWeight")))
    groom = op(w, "BooleanOR", A=op(w, "LessEqual_IntInt", A=w.get("Block"), B=0),
               B=op(w, "Less_DoubleDouble", A=op(w, "Multiply_DoubleDouble", A=op(w, "RandomFloat"), B=total), B=w.get("GroomWeight")))
    w.run(ME + "PlayClip", Index=op(w, "SelectInt", A=WASH, B=LOOK, bPickA=groom))


def control_class():
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and ASSETS.get_metadata_tag(existing, "Lunden.IndoorCatGraph") == signature:
        return existing.generated_class()
    if existing:
        pp.events(existing)
        for name in FUNCTIONS:
            BP.remove_function_graph(existing, name)
        bp = existing
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.load_class(None, pp.class_path(LISTENER)))
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], DEST, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the indoor cat controller")
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the indoor cat's rest plan")
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    play_clip(bp)
    hide_cat(bp)
    draw_roll(bp)
    choose_set(bp, sky_class)
    maybe_new_cat(bp)
    place_behind(bp)
    start_leave(bp)
    leave_step(bp)
    step(bp)
    pp.compiled(bp)
    on_changed(bp)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.set("Sky", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(ME + "Step", Dt=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, "Lunden.IndoorCatGraph", signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the indoor cat controller")
    return bp.generated_class()


def build(import_dir):
    spec = json.loads((import_dir / "measurements.json").read_text(encoding="utf-8"))["interaction"].get("indoorCats")
    if not spec:
        u.log("LUNDEN_INDOOR_CATS skipped, not part of this export")
        return
    rigs = []
    for cat in spec["cats"]:
        stamp = read_stamp(cat["zone"])
        glb = import_dir / (cat["zone"] + ".glb")
        if not stamp or not glb.is_file() or stamp["export"]["sha256"] != sha256_file(glb):
            raise RuntimeError(f"Import the exact stamped {cat['zone']} assets before placing the indoor cat")
        rig, clips, _ = model_assets(f"{GENERATED_ROOT}/{cat['zone']}", cat)
        if [c["name"].rsplit("_", 1)[-1] for c in cat["clips"]] != spec["clipNames"]:
            raise RuntimeError(f"{cat['zone']}: clips differ from {spec['clipNames']}")
        rigs.append((rig, clips))
    controller_class = control_class()
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level before adding the indoor cat")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if any(str(tag).startswith(("indoor-cat", "indoor-cat-model:")) for tag in actor.tags):
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace a previous indoor cat actor")
    home = u.Vector(*spec["doors"][0]["centreCm"])
    figure_actors, figures, all_clips, cumulative, total = [], [], [], [], 0.0
    for cat, (rig, clips) in zip(spec["cats"], rigs, strict=True):
        a = actors.spawn_actor_from_class(u.SkeletalMeshActor, home, u.Rotator())
        a.set_actor_label("Indoor cat " + cat["name"])
        a.tags = [u.Name("indoor-cat-model:" + cat["zone"]), u.Name("cat-breed:" + cat["breed"]), u.Name("cat-coat:" + cat["coat"])]
        f = a.skeletal_mesh_component
        f.set_skeletal_mesh_asset(rig)
        f.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        f.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        f.set_mobility(u.ComponentMobility.MOVABLE)
        f.play_animation(clips[WASH], True)
        a.set_actor_hidden_in_game(True)
        a.set_is_temporarily_hidden_in_editor(False)
        figure_actors.append(a)
        figures.append(f)
        all_clips.extend(clips)
        total += cat["weight"]
        cumulative.append(total)
    controller = actors.spawn_actor_from_class(controller_class, home, u.Rotator())
    controller.set_actor_label("Indoor cat")
    controller.tags = [u.Name("indoor-cat")]
    sp, ch, rest, sit, lv = spec["spots"], spec["chances"], spec["rest"], spec["sit"], spec["leave"]
    values = {
        "Appear": ch["appear"], "Steal": ch["steal"], "Vanish": ch["vanish"], "FurnitureChance": ch["furniture"], "RestChance": ch["rest"],
        "MinSun": rest["minSun"], "LowSun": rest["lowSun"], "EveningFrom": rest["evening"][0], "EveningTo": rest["evening"][1],
        "WakeCm": rest["wakeCm"], "StayScale": rest["stayScale"], "StretchSeconds": rest["stretchSeconds"], "SitBlock": sit["blockSeconds"],
        "GroomWeight": sit["groom"], "WrapWeight": sit["wrap"], "LookWeight": sit["look"], "IgnoredSeconds": spec["ignoredSeconds"],
        "LeaveDistCm": lv["distCm"], "LeaveSpeedCm": lv["speedCm"], "LeaveFade": lv["fadeSeconds"], "Rise": lv["riseSeconds"],
        "Sets": spec["sets"], "ClipCount": len(spec["clipNames"]),
        "FigureActors": figure_actors, "Figures": figures, "AllClips": all_clips, "Weights": cumulative,
        "Names": spec["names"], "Breeds": [c["breed"] for c in spec["cats"]],
        "DoorIds": [d["id"] for d in spec["doors"]], "DoorCentres": [u.Vector(*d["centreCm"]) for d in spec["doors"]],
        "DoorNormals": [u.Vector(d["normal"][0], d["normal"][1], 0.0) for d in spec["doors"]],
        "SpotCm": [u.Vector(*c) for c in sp["cm"]], "SpotYaw": [float(y) for y in sp["yaw"]], "SpotOn": sp["on"], "SpotSleep": sp["sleep"],
        "SetStart": spec["setStart"], "SetCount": spec["setCount"], "SetSpots": spec["setSpots"],
        "LeaveOffsets": [float(o) for o in LEAVE_OFFSETS], "Figure": -1, "Clip": -1, "Block": -1, "LastSet": -1, "LastSpot": -1,
        "ForceRoll": -1.0, "ForceSet": -1, "ForceSpot": -1, "ForceFigure": -1,
    }
    controller.set_editor_properties(values)
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated L1007 interaction level")
    u.log(f"LUNDEN_INDOOR_CATS_OK {len(spec['cats'])} models, {len(spec['doors'])} doors, {len(sp['cm'])} spots")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Import")
