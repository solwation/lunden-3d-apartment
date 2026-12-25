"""One rod, one local catch and the line's real-time state under the bridge."""

import math

import pad_input
import river_fishing_quest as quest  # #2699
import river_fishing_shark as shark  # #2965
import player_parts as pp
from river_fishing_input import (ACTOR, ME, add, and_, controller, eye, forward, game_time, horizontal,
                                 location, not_, pawn, scale, subtract, view, xyz, z)

HOME, ROD, FLIGHT, WAIT, BITE, FISH = range(6)
METHODS = ("SetPhase", "LandNearPlayer", "Reel", "PutRod", "TryCast", "PlanBite", "CountCatch", "LandCatch",
           "UseFishing", "DrawRod", "DrawLine", "FishingFrame")  # (PlanBite: #2355's fixed spot, removed by #2696; kept to delete it)


def at(g, phase):
    return g.op("EqualEqual_IntInt", A=g.get("Phase"), B=phase)


def set_location(g, prop, value):
    g.run("Actor:K2_SetActorLocation", g.get(prop), NewLocation=value, bSweep=False, bTeleport=True)


def visible(g, prop, show):
    g.run("Actor:SetActorHiddenInGame", g.get(prop), bNewHidden=not show)


def age(g):
    return g.op("Subtract_DoubleDouble", A=game_time(g), B=g.get("StateSince"))


def phase(g, value):
    g.run(ME + "SetPhase", Phase=value)


def set_phase(bp):
    g, p = pp.function(bp, "SetPhase", [("Phase", pp.INT)])
    g.set("Phase", p["Phase"])
    g.set("StateSince", game_time(g))


def land_near_player(bp):
    g, p = pp.function(bp, "LandNearPlayer", [("Item", ACTOR), ("Side", pp.REAL)])
    who = pawn(g)
    pc = controller(g)
    rot = g.pure("Controller:GetControlRotation", pc)
    xy = location(g, who)
    facing = g.op("Vector_Normal2D", A=g.op("GetForwardVector", InRot=rot))
    right = horizontal(g, g.op("GetRightVector", InRot=rot))
    ground_xy = add(g, add(g, xy, scale(g, facing, 35)), scale(g, right, p["Side"]))
    capsule = g.get("CapsuleComponent", "/Script/Engine.Character", who)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", capsule)
    foot = g.op("Subtract_DoubleDouble", A=z(g, xy), B=half)
    # #2696: on the ground under that spot (a river bank slopes; the web's dropSpot asks groundAt), else at the feet
    if not g.g.add_local_variable("Ignore", pp.array(ACTOR), ""):
        raise RuntimeError("Could not add the landing trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_Add", TargetArray=ignored, NewItem=who)
    top = add(g, horizontal(g, ground_xy), g.op("MakeVector", X=0, Y=0, Z=g.op("Add_DoubleDouble", A=foot, B=120)))
    bottom = add(g, horizontal(g, ground_xy), g.op("MakeVector", X=0, Y=0, Z=g.op("Subtract_DoubleDouble", A=foot, B=200)))
    # (simple collision, as the hand's own look: on the complex surface a catch could lie under the site's collision proxy,
    # out of the hand's reach, #2697)
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=top, End=bottom, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    impact = g.pure("GameplayStatics:BreakHitResult", result="ImpactPoint", Hit=pp.out(trace, "OutHit"))
    floor = g.op("SelectFloat", A=z(g, impact), B=foot, bPickA=pp.out(trace, "ReturnValue"))
    height = add(g, horizontal(g, ground_xy), g.op("MakeVector", X=0, Y=0, Z=g.op("Add_DoubleDouble", A=floor, B=4)))
    yaw = g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=rot)
    orientation = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("Add_DoubleDouble", A=yaw, B=90))
    g.run("Actor:K2_SetActorLocationAndRotation", p["Item"], NewLocation=height, NewRotation=orientation,
          bSweep=False, bTeleport=True)


def reel_and_place(bp):
    g, _ = pp.function(bp, "Reel")
    visible(g, "Float", False)
    visible(g, "Line", False)
    g.set("BiteAt", 0)
    phase(g, ROD)

    g, _ = pp.function(bp, "PutRod")
    g.run(ME + "Reel")
    g.run(ME + "LandNearPlayer", Item=g.get("Rod"), Side=45)
    phase(g, HOME)


def cast(bp, spec):
    g, _ = pp.function(bp, "TryCast")
    target = g.node_of(ME + "CastTarget")
    dry = g.fork(g.branch(pp.out(target, "Valid")), 400)
    dry.run(ME + "PutRod")
    g.set("WaterPoint", pp.out(target, "Point"))
    rod = g.get("Rod")
    tip = add(g, location(g, rod), scale(g, g.pure("Actor:GetActorForwardVector", rod), spec["rodTipCm"]))
    g.set("FlightFrom", tip)
    g.set("CastTime", game_time(g))
    visible(g, "Float", True)
    visible(g, "Line", True)
    phase(g, FLIGHT)


def record_catch(g, index):
    """Last in a chain of its own branch, so a missing book never stops the landing's other steps."""
    step = g.named("Utilities|FlowControl|Sequence")
    g.step(step, exec_out="then_0")
    pc = controller(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    book = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(shark.BESTIARY)), shark.BESTIARY)
    card = g.pure("KismetStringLibrary:Concat_StrStr", A="fish:",
                  B=g.item(g.get("SpeciesWord"), g.item(g.get("FishSpecies"), index)))
    g.run(pp.class_path(shark.BESTIARY) + ":RecordBest", book, Id=card, Cm=g.item(g.get("FishCm"), index))
    g.run(pp.class_path(shark.BESTIARY) + ":Record", book, Id=card, Action="catch", Times=1)
    g.exec = pp.out(step, "then_1")


def count_catch(bp):
    """CountCatch(Index): main.js onCatch for the river fish Index, whatever landed it (the rod's LandCatch, the harpoon's
    Landed: src/fishing.js land and landSpeared both call onCatch, #1953 / #2355)."""
    g, p = pp.function(bp, "CountCatch", [("Index", pp.INT)])
    index = p["Index"]
    # #2876: src/stats.js recordFishCaught: the medal's counter and the species
    g.run(ME + "CountStat", Key="fishCaught", Amount=1)
    g.run(ME + "CountStat", Key=g.pure("KismetStringLibrary:Concat_StrStr", A="fishBySpecies.",
          B=g.item(g.get("SpeciesWord"), g.item(g.get("FishSpecies"), index))), Amount=1)
    quest.step(g, "rod")  # #2699: main.js onCatch: the rod, then the catch
    quest.step(g, "catch")
    # #2355: main.js onCatch: discoverCreature(`fish:<species>`, 'catch', { cm }): the card found, the catch counted and
    # its longest length kept (the book lives on the player controller)
    record_catch(g, index)


def catch_fish(bp):
    g, _ = pp.function(bp, "LandCatch")
    g.run(ME + "PutRod")
    g.set("Catches", g.op("Add_IntInt", A=g.get("Catches"), B=1))
    g.run(ME + "Keep", Hooked=g.get("Hooked"))  # #2697: a kept catch with the hooked fish's identity, into the hand
    g.run(ME + "Say", Words=g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr",
          A=g.pure("KismetStringLibrary:Concat_StrStr", A="Du fick en ", B=g.item(g.get("SpeciesWord"), g.item(g.get("FishSpecies"), g.get("Hooked")))),
          B=", "), B=g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Conv_IntToString",
          InInt=g.item(g.get("FishCm"), g.get("Hooked"))), B=" cm!")))
    g.run(ME + "CountCatch", Index=g.get("Hooked"))  # main.js onCatch (#2876, #2699, #2355)
    # #2965: the landed fish leaves the river (river_fish_catch.py takes a hidden mesh for a catch and brings it back later)
    g.run(ME + "FindFish")  # (the river's fish, as a bite found them; empty until the first look)
    g.branch(g.pure("KismetArrayLibrary:Array_IsValidIndex", TargetArray=g.get("FishActors"), IndexToTest=g.get("Hooked")))
    g.run("SceneComponent:SetVisibility", g.pure("Actor:GetComponentByClass", target=g.item(g.get("FishActors"), g.get("Hooked")),
          ComponentClass="/Script/Engine.StaticMeshComponent"), bNewVisibility=False, bPropagateToChildren=False)


def use_fishing(bp):
    g, _ = pp.function(bp, "UseFishing")
    pc = controller(g)
    # #2818: the pad's X and RT, as E and the left button
    pressed = pad_input.key(g, pc, "E", "IsInputKeyDown")
    clicked = pad_input.key(g, pc, "LeftMouseButton", "IsInputKeyDown")
    released = g.fork(g.branch(g.op("BooleanOR", A=pressed, B=clicked)), 180)
    released.branch(released.get("UseLatched"))
    released.set("UseLatched", False)
    g.branch(not_(g, g.get("UseLatched")))
    g.set("UseLatched", True)
    allowed = g.node_of(ME + "InputAllowed", CheckHandUse=True)
    g.branch(pp.out(allowed, "Allowed"))

    dropped = g  # #2697: a catch is the hand's (fishing_hand.py), no longer this station's
    idle_rod = g.fork(g.branch(at(g, BITE)), 580)
    g.run(ME + "Strike")  # #2965: the shark's strike, else LandCatch
    g = idle_rod
    idle = g.fork(g.branch(at(g, WAIT)), 780)
    g.run(ME + "Reel")
    g = idle
    on_ground = g.fork(g.branch(at(g, ROD)), 1000)
    g.run(ME + "TryCast")
    g = on_ground
    g.branch(at(g, HOME))
    aim = g.node_of(ME + "AimedAt", Item=g.get("Rod"), Radius=27)
    g.branch(pp.out(aim, "Aimed"))
    phase(g, ROD)
    quest.step(g, "rod")  # #2699: main.js onRod


def hand_pose(g, side):
    rot = view(g)
    right = g.op("GetRightVector", InRot=rot)
    up = g.op("GetUpVector", InRot=rot)
    return add(g, add(g, eye(g), scale(g, forward(g), 40)), add(g, scale(g, right, side), scale(g, up, -21)))


def draw_rod(bp):
    g, _ = pp.function(bp, "DrawRod")
    g.branch(g.op("InRange_FloatFloat", Value=g.op("Conv_IntToDouble", InInt=g.get("Phase")),
                  Min=ROD, Max=FISH, InclusiveMin=True, InclusiveMax=True))  # (#2965 FISH: the room decides on the shark)
    rod_pose = hand_pose(g, 17)
    facing = add(g, forward(g), "0,0,0.65")
    rotate = g.op("MakeRotFromX", X=facing)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Rod"), NewLocation=rod_pose, NewRotation=rotate,
          bSweep=False, bTeleport=True)


def draw_line(bp, spec):
    g, p = pp.function(bp, "DrawLine", [("End", pp.VEC)])
    rod = g.get("Rod")
    tip = add(g, location(g, rod), scale(g, g.pure("Actor:GetActorForwardVector", rod), spec["rodTipCm"]))
    delta = subtract(g, p["End"], tip)
    midpoint = g.op("VLerp", A=tip, B=p["End"], Alpha=.5)
    length = g.op("VSize", A=delta)
    scale3d = g.op("MakeVector", X=.005, Y=.005, Z=g.op("Divide_DoubleDouble", A=length, B=100))
    transform = g.op("MakeTransform", Location=midpoint, Rotation=g.op("MakeRotFromZ", Z=delta), Scale=scale3d)
    g.run("Actor:K2_SetActorTransform", g.get("Line"), NewTransform=transform, bSweep=False, bTeleport=True)
    set_location(g, "Float", p["End"])


def fishing_frame(bp, spec):
    g, _ = pp.function(bp, "FishingFrame")
    flight, bite = spec["cast"], spec["bite"]
    floating = g.fork(g.branch(at(g, FLIGHT)), 420)
    ratio = g.op("Divide_DoubleDouble", A=age(g), B=flight["flightSeconds"])
    arc = g.op("Multiply_DoubleDouble", A=flight["arcCm"],
               B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=math.pi, B=ratio)))
    point = g.op("VLerp", A=g.get("FlightFrom"), B=g.get("WaterPoint"), Alpha=ratio)
    landed = g.fork(g.branch(g.op("Less_DoubleDouble", A=ratio, B=1)), 750)
    g.run(ME + "DrawLine", End=add(g, point, g.op("MakeVector", X=0, Y=0, Z=arc)))
    landed.run(ME + "DrawLine", End=landed.get("WaterPoint"))
    phase(landed, WAIT)
    landed.set("Hinted", False)

    g = floating
    g.branch(g.op("BooleanOR", A=at(g, WAIT), B=at(g, BITE)))
    distance = g.op("Vector_Distance2D", V1=location(g, pawn(g)), V2=g.get("WaterPoint"))
    ahead = g.fork(g.branch(g.op("Greater_DoubleDouble", A=distance, B=flight["reachCm"])), 780)
    g.run(ME + "Reel")
    g.run(ME + "Say", Words="Linan vevades in")
    g = ahead
    wobble = g.op("Sin", A=g.op("Multiply_DoubleDouble", A=2 * math.pi * bite["bobHz"], B=age(g)))
    bob = g.op("Multiply_DoubleDouble", A=bite["bobCm"], B=wobble)
    dip = g.op("SelectFloat", A=bite["dipCm"], B=0, bPickA=at(g, BITE))
    height = g.op("Subtract_DoubleDouble", A=bob, B=dip)
    g.run(ME + "DrawLine", End=add(g, g.get("WaterPoint"), g.op("MakeVector", X=0, Y=0, Z=height)))
    waiting = g.fork(g.branch(at(g, BITE)), 1180)
    window = g.op("SelectFloat", A=g.get("SharkStrikeS"), B=bite["windowSeconds"], bPickA=g.op("EqualEqual_IntInt", A=g.get("Hooked"), B=-1))
    g.branch(g.op("Greater_DoubleDouble", A=age(g), B=window))  # (#2965: SHARK.strike.window for the shark)
    g.set("Misses", g.op("Add_IntInt", A=g.get("Misses"), B=1))
    # the web: the fish (or the shark) that got away is shy for `shySeconds`; the float stays for the next one
    g.run(ME + "SharkMissShy", Seconds=bite["shySeconds"])
    g.set("ShyUntil", g.op("Add_DoubleDouble", A=game_time(g), B=bite["shySeconds"]))
    phase(g, WAIT)
    g.run(ME + "Say", Words="Fisken simmade iväg")
    g = waiting
    g.branch(at(g, WAIT))
    g.branch(g.op("Greater_DoubleDouble", A=age(g), B=bite["minSeconds"]))
    g.run(ME + "TryBite")


def build(bp, spec):
    """After SetPhase, LandNearPlayer (land_near_player) and the #2696 / #2697 functions, which these call."""
    reel_and_place(bp)
    cast(bp, spec)
    count_catch(bp)
    catch_fish(bp)
    shark.late(bp, shark.contract(), {"WAIT": WAIT, "BITE": BITE, "FISH": FISH})  # #2965
    use_fishing(bp)
    draw_rod(bp)
    draw_line(bp, spec)
    fishing_frame(bp, spec)
