"""Surface swimming in Höje å, using the ordinary Lunden pawn and collision.

#3335: the whole river's swim chain (river_frame.py, measurements site.riverSwim.chain) instead of #2358's one straight
reach: UpdateRiverSwim resolves the pawn against the nearest piece every tick and keeps that piece's frame (Origin, Down,
Cross, its wet strip and bank exits) in member variables for the stroke, the current and the climb out."""

import json
import math

import unreal as u

import build_stats
import player_parts as pp
import river_frame  # #3335: the whole river's chain
import river_dive  # #2706: diving, the air and the view under the surface
import river_shark_bite  # #2965: the weekly shark bites a swimmer
import river_shark_attack  # #2965: the swimmer's own attacking shark
import river_fish_feed  # #2969: the swim and its stroke, told to the river fish's feeding coordinator
import river_drift_under  # #2969: the specks drifting under the surface for a diver
from build_pilot_doors import blueprint
from build_drawings import save

PATH = "/Game/Lunden/Generated/SiteWorld/BP_LundenRiverSwim"
ME = pp.class_path(PATH) + ":"
ENGINE = "/Script/Engine."
PAWN, CHARACTER = ENGINE + "Pawn", ENGINE + "Character"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
CHAR = pp.BP.get_object_reference_type(u.Character.static_class())
DRY, SURFACE, CLIMB = range(3)
FRAME = ("Origin", "Down", "Cross", "WetNeg", "WetPos", "BankNeg", "BankPos")  # #3335: the swimmer's piece
TAG = "river-swim:local"
LANDING = "/Game/Lunden/Player/BPC_LundenLanding"  # #2719's eye dip on BaseEyeHeight (build_landing.py)
BED_CLEARANCE_CM = 14


def add(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def minus(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def product(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def sum_(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def difference(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def normal_scale(g, a, b):
    pins = g.op("MakeVector", X=b, Y=b, Z=b)
    return g.op("Multiply_VectorVector", A=a, B=pins)


def z(g, source):
    return g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=source)


def set_z(g, source, height):
    xy = g.op("Multiply_VectorVector", A=source, B="1,1,0")
    return add(g, xy, g.op("MakeVector", X=0, Y=0, Z=height))


def at(g, phase):
    return g.op("EqualEqual_IntInt", A=g.get("Phase"), B=phase)


def valid(g, actor):
    return g.pure("KismetSystemLibrary:IsValid", Object=actor)


def move(g, pawn):
    return g.get("CharacterMovement", CHARACTER, pawn)


def position(g, pawn):
    return g.pure("Actor:K2_GetActorLocation", pawn)


def capsule_size(g, pawn, kind):
    return g.pure("CapsuleComponent:GetScaledCapsule" + kind, g.get("CapsuleComponent", CHARACTER, pawn))


def shift(g, pawn, target):
    return g.run("Actor:K2_SetActorLocation", pawn, NewLocation=target, bSweep=True, bTeleport=False)


def frame_point(g, along, across):
    """Origin + Down x along + Cross x across: a point of the current piece's frame (#3335)."""
    return add(g, add(g, g.get("Origin"), normal_scale(g, g.get("Down"), along)), normal_scale(g, g.get("Cross"), across))


def keep_frame(g, frame):
    """The piece's frame for this tick's stroke, current and climb (#3335)."""
    for name in FRAME:
        g.set(name, pp.out(frame, name))


def negative(g, value):
    return g.op("Multiply_DoubleDouble", A=value, B=-1.0)


def confine(bp):
    """Confine(Point, Strip) -> Inside: Point kept inside its reach's closed ends and, with Strip, its piece's wet strip."""
    g, p = pp.function(bp, "Confine", [("Point", pp.VEC), ("Strip", pp.BOOL)], [("Inside", pp.VEC)])
    f = g.node_of(ME + "WaterFrame", Point=p["Point"])
    along = pp.out(f, "Along")
    along = g.op("SelectFloat", A=g.op("FMax", A=along, B=0.0), B=along, bPickA=pp.out(f, "Head"))
    along = g.op("SelectFloat", A=g.op("FMin", A=along, B=pp.out(f, "Length")), B=along, bPickA=pp.out(f, "Tail"))
    across = pp.out(f, "Across")
    clamped = g.op("FClamp", Value=across, Min=negative(g, pp.out(f, "WetNeg")), Max=pp.out(f, "WetPos"))
    across = g.op("SelectFloat", A=clamped, B=across, bPickA=p["Strip"])
    point = add(g, add(g, pp.out(f, "Origin"), normal_scale(g, pp.out(f, "Down"), along)), normal_scale(g, pp.out(f, "Cross"), across))
    g.ret(Inside=set_z(g, point, z(g, p["Point"])))


def floor(bp):
    g, p = pp.function(bp, "FloorAt", [("Pawn", CHAR), ("Point", pp.VEC), ("Water", pp.REAL)],
                       [("Found", pp.BOOL), ("Height", pp.REAL)])
    if not g.g.add_local_variable("Ignore", pp.array(ACTOR), ""):
        raise RuntimeError("Could not add swim floor-trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_Add", TargetArray=ignored, NewItem=p["Pawn"])

    start = set_z(g, p["Point"], sum_(g, p["Water"], 220))
    end = set_z(g, p["Point"], difference(g, p["Water"], 500))

    def hit_floor(graph, row):
        trace = graph.node_of("KismetSystemLibrary:LineTraceSingleByProfile", Start=start, End=end,
                              ProfileName="Pawn", bTraceComplex=False, ActorsToIgnore=ignored,
                              DrawDebugType="None", bIgnoreSelf=True)
        graph.fork(graph.branch(pp.out(trace, "ReturnValue")), row).ret(Found=False)
        hit = graph.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
        actor = pp.out(hit, "HitActor")
        tagged = graph.pure("Actor:ActorHasTag", actor, Tag="derived:site-collision")
        return actor, tagged, z(graph, pp.out(hit, "ImpactPoint"))

    actor, ground, height = hit_floor(g, 400)
    other = g.fork(g.branch(ground), 650)
    g.ret(Found=True, Height=height)
    # A fence or blocker can conceal the bed from this vertical query. It must
    # never become the floor that lifts the capsule over the horizontal sweep.
    other.run("KismetArrayLibrary:Array_Add", TargetArray=ignored, NewItem=actor)
    _, ground, height = hit_floor(other, 930)
    other.ret(Found=ground, Height=height)


def begin(bp, data):
    g, p = pp.function(bp, "EnterWater", [("Pawn", CHAR), ("Here", pp.VEC), ("Across", pp.REAL), ("Water", pp.REAL)])
    pawn, movement = p["Pawn"], move(g, p["Pawn"])
    walking = g.pure("NavMovementComponent:IsMovingOnGround", movement)
    falling = g.pure("NavMovementComponent:IsFalling", movement)
    g.branch(g.op("BooleanOR", A=walking, B=falling))
    g.branch(g.op("InRange_FloatFloat", Value=p["Across"], Min=negative(g, g.get("WetNeg")), Max=g.get("WetPos"),
                  InclusiveMin=True, InclusiveMax=True))
    feet = difference(g, z(g, p["Here"]), capsule_size(g, pawn, "HalfHeight"))
    g.branch(g.op("Less_DoubleDouble", A=feet, B=difference(g, p["Water"], data["entryDepthCm"])))
    bottom = g.node_of(ME + "FloorAt", Pawn=pawn, Point=p["Here"], Water=p["Water"])
    g.branch(pp.out(bottom, "Found"))
    g.branch(g.op("Less_DoubleDouble", A=pp.out(bottom, "Height"), B=difference(g, p["Water"], data["entryDepthCm"])))
    g.set("Swimmer", pawn)
    g.set("StandingEye", g.get("BaseEyeHeight", PAWN, pawn))
    g.set("SwimTime", 0)
    g.set("Depth", 0.0)  # #2706
    g.run("MovementComponent:StopMovementImmediately", movement)
    g.run("CharacterMovementComponent:SetMovementMode", movement, NewMovementMode="MOVE_None", NewCustomMode=0)
    g.set("Phase", SURFACE)
    # #3290: walking off the bank onto the bed is a landing, and its dip (#2719) may still be in BaseEyeHeight. The
    # standing eye is the eye without it (the web's PLAYER.eye), and the water ends the dip as the web's swimCheck comes
    # before a landing. Last in the chain: a pawn without the component (its cast fails) still swims.
    landing = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(LANDING)), LANDING)
    g.set("StandingEye", difference(g, g.get("StandingEye"), g.get("Applied", pp.class_path(LANDING), landing)))
    for name in ("Offset", "Applied"):
        g.set(name, 0.0, pp.class_path(LANDING), landing)


def finish(bp):
    g, _ = pp.function(bp, "LeaveWater")
    g.branch(g.op("NotEqual_IntInt", A=g.get("Phase"), B=DRY))
    g.set("Phase", DRY)
    for name, value in (("Depth", 0.0), ("DiveWant", False), ("Diving", False), ("Moving", False), ("KickOn", False), ("KickV", "0,0,0")):  # #2706, #3035
        g.set(name, value)
    pawn = g.get("Swimmer")
    g.branch(valid(g, pawn))
    g.set("BaseEyeHeight", g.get("StandingEye"), PAWN, pawn)
    # Resume stock ground checking from the capsule's final swept position.
    g.run("CharacterMovementComponent:SetMovementMode", move(g, pawn), NewMovementMode="MOVE_Walking", NewCustomMode=0)


def update_eye(bp, data):
    g, p = pp.function(bp, "SurfaceView", [("Pawn", CHAR), ("Water", pp.REAL), ("Delta", pp.REAL)])
    pawn = p["Pawn"]
    g.set("SwimTime", sum_(g, g.get("SwimTime"), p["Delta"]))
    bob = product(g, data["bobCm"], g.op("Sin", A=product(g, g.get("SwimTime"), math.tau * data["bobHz"])))
    eye = difference(g, sum_(g, sum_(g, p["Water"], data["eyeCm"]), bob), g.get("Depth"))  # #2706: swimEye(t, depth)
    eye = sum_(g, eye, g.get("ShakeZ"))  # #3035: the warning's shake
    g.set("BaseEyeHeight", difference(g, eye, z(g, position(g, pawn))), PAWN, pawn)


def swept_step(bp, data):
    g, p = pp.function(bp, "SweptStep", [("Pawn", CHAR), ("Destination", pp.VEC), ("Water", pp.REAL)],
                       [("Advanced", pp.BOOL), ("TravelCm", pp.REAL)])
    pawn = p["Pawn"]
    build_stats.local(g, "BeforeSweep", pp.VEC)
    build_stats.local(g, "Accepted", pp.REAL, "0")
    # The destination lies in the river's frame (#3335: the caller's piece). Read a capsule-radius ahead of an
    # uphill step as well, so the capsule can clear a rising bank without noclip.
    destination = p["Destination"]
    here = position(g, pawn)
    heading = g.op("Vector_Normal2D", A=minus(g, destination, here))
    probe = add(g, destination, normal_scale(g, heading, capsule_size(g, pawn, "Radius")))
    ahead = g.node_of(ME + "FloorAt", Pawn=pawn, Point=probe, Water=p["Water"])
    g.fork(g.branch(pp.out(ahead, "Found")), 400).ret(Advanced=False, TravelCm=0)
    ground = g.node_of(ME + "FloorAt", Pawn=pawn, Point=destination, Water=p["Water"])
    g.fork(g.branch(pp.out(ground, "Found")), 620).ret(Advanced=False, TravelCm=0)
    half = capsule_size(g, pawn, "HalfHeight")
    # The bank slopes across the capsule as well as along the step. Leave
    # enough space for its rounded base when the current runs along that slope.
    level = sum_(g, g.op("FMax", A=pp.out(ahead, "Height"), B=pp.out(ground, "Height")),
                 sum_(g, half, BED_CLEARANCE_CM))
    # Lift before the horizontal sweep if needed, lower afterwards. Each move
    # is swept and only the player's real capsule can decide whether it fits.
    shift(g, pawn, set_z(g, here, g.op("FMax", A=z(g, here), B=level)))
    build_stats.lset(g, "BeforeSweep", position(g, pawn))
    before = build_stats.lget(g, "BeforeSweep")
    moved = shift(g, pawn, set_z(g, destination, z(g, before)))
    arrived = position(g, pawn)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(moved, "SweepHitResult"))
    requested = minus(g, destination, before)
    forward = g.op("Dot_VectorVector", A=minus(g, arrived, before), B=g.op("Vector_Normal2D", A=requested))
    # Keep partial swept travel. An initial overlap or an incidental sideways
    # or backwards correction is not a successful stroke.
    accepted = g.op("FClamp", Value=forward, Min=0, Max=g.op("VSizeXY", A=requested))
    build_stats.lset(g, "Accepted", g.op("SelectFloat", A=0, B=accepted, bPickA=pp.out(hit, "bInitialOverlap")))
    miss = g.op("Vector_Distance2D", V1=arrived, V2=destination)
    travel = build_stats.lget(g, "Accepted")
    g.fork(g.branch(g.op("LessEqual_DoubleDouble", A=miss, B=1)), 880).ret(Advanced=False, TravelCm=travel)
    shift(g, pawn, set_z(g, arrived, level))
    g.ret(Advanced=True, TravelCm=travel)


def surface(bp, data, movement):
    g, p = pp.function(bp, "RecordSwimTravel", [("TravelCm", pp.REAL), ("IntentCm", pp.REAL), ("Delta", pp.REAL)])
    g.branch(g.op("InRange_FloatFloat", Value=p["Delta"], Min=0, Max=movement["maxDt"],
                  InclusiveMin=False, InclusiveMax=True))
    g.branch(g.op("Greater_DoubleDouble", A=p["TravelCm"], B=0))
    budget = g.op("FMin", A=product(g, movement["maxSwimSpeed"] * 100, p["Delta"]), B=p["IntentCm"])
    metres = product(g, g.op("FMin", A=p["TravelCm"], B=budget), .01)
    g.run(build_stats.ME + "AddSwimTravel", build_stats.local_stats(g), Metres=metres)

    g, p = pp.function(bp, "RecordDiveTime", [("WasUnder", pp.BOOL), ("Delta", pp.REAL)])
    g.branch(g.op("BooleanAND", A=p["WasUnder"], B=g.get("Diving")))
    g.run(build_stats.ME + "AddDiveTime", build_stats.local_stats(g), Seconds=p["Delta"])

    params = [("Pawn", CHAR), ("Along", pp.REAL), ("Across", pp.REAL), ("Water", pp.REAL), ("Delta", pp.REAL)]
    g, p = pp.function(bp, "SwimSurface", params)
    pawn = p["Pawn"]
    build_stats.local(g, "UnderBeforeStep", pp.BOOL, "false")
    build_stats.lset(g, "UnderBeforeStep", g.get("Diving"))
    raw = g.pure("Pawn:GetLastMovementInputVector", pawn)
    g.run(ME + "KickStep", Delta=p["Delta"])  # #3035: the jump button's stroke, part of the swimmer's own (swim.js kickStep)
    kick = g.op("Multiply_VectorVector", A=g.get("KickV"), B="1,1,0")
    stroke = add(g, normal_scale(g, g.op("ClampVectorSize", A=raw, Min=0, Max=1), data["strokeCmPerSec"]), kick)
    # #2706: the dive (crouch held: the ordinary Crouch input's wish), the stroke for the air (moving, its upstream part)
    g.set("DiveWant", g.get("bWantsToCrouch", "/Script/Engine.CharacterMovementComponent", move(g, pawn)))
    size = g.op("VSize", A=stroke)
    g.set("Moving", g.op("Greater_DoubleDouble", A=size, B=0.0))
    # #2969: the own stroke with the kick's vertical push (player.js swimV sx, sy, sz), for the fish's scare
    g.set("StrokeCm", g.op("VSize", A=add(g, stroke, g.op("Multiply_VectorVector", A=g.get("KickV"), B="0,0,1"))))
    g.set("Up", g.op("SelectFloat", A=g.op("FMax", A=0.0, B=g.op("Divide_DoubleDouble", A=product(g, g.op("Dot_VectorVector", A=stroke, B=g.get("Down")), -1),
                                                                  B=g.op("FMax", A=size, B=1e-6))), B=0.0, bPickA=g.get("Moving")))
    g.set("LastAcross", p["Across"])
    bed = g.node_of(ME + "FloorAt", Pawn=pawn, Point=position(g, pawn), Water=p["Water"])
    g.run(ME + "DiveStep", Water=p["Water"], Bed=g.op("SelectFloat", A=pp.out(bed, "Height"), B=difference(g, p["Water"], 100), bPickA=pp.out(bed, "Found")),
          Delta=p["Delta"])
    # Player.swimStep credits this interval before a climb or rescue changes the state.
    g.run(ME + "RecordDiveTime", WasUnder=build_stats.lget(g, "UnderBeforeStep"), Delta=p["Delta"])
    # Apply the current first. An opposing stroke may cover a distance even
    # while the current keeps the swimmer near one position in world space.
    # #3335: the current runs down the swimmer's piece and stops at a reach's closed end (the bridges, the square's edge).
    drift = add(g, position(g, pawn), normal_scale(g, g.get("Down"), product(g, data["currentCmPerSec"], p["Delta"])))
    drifted = g.node_of(ME + "Confine", Point=drift, Strip=False)
    g.run(ME + "SweptStep", Pawn=pawn, Destination=pp.out(drifted, "Inside"), Water=p["Water"])
    drifting = g.fork(g.branch(g.get("Moving")), 420)
    drifting.run(ME + "SurfaceView", Pawn=pawn, Water=p["Water"], Delta=p["Delta"])

    # The own stroke from there, in the frame of the piece it reaches: confined to that piece's wet strip; past it,
    # towards a bank with a dry exit, it starts the climb out.
    intent = normal_scale(g, stroke, p["Delta"])
    target = add(g, position(g, pawn), g.op("Multiply_VectorVector", A=intent, B="1,1,0"))
    reached = g.node_of(ME + "WaterFrame", Point=target)
    across = pp.out(reached, "Across")
    own = g.node_of(ME + "Confine", Point=target, Strip=True)
    step = g.node_of(ME + "SweptStep", Pawn=pawn, Destination=pp.out(own, "Inside"), Water=p["Water"])
    g.run(ME + "RecordSwimTravel", TravelCm=pp.out(step, "TravelCm"), IntentCm=g.op("VSizeXY", A=intent), Delta=p["Delta"])
    left = g.op("Greater_DoubleDouble", A=across, B=0)
    exceeds = g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=across, B=pp.out(reached, "WetPos")),
                   B=g.op("Less_DoubleDouble", A=across, B=negative(g, pp.out(reached, "WetNeg"))))
    offset = g.op("SelectFloat", A=pp.out(reached, "BankPos"), B=negative(g, pp.out(reached, "BankNeg")), bPickA=left)
    # a bank without a dry exit straight across (0: an inner bend) holds the swimmer at the edge of the water
    swimming = g.fork(g.branch(g.op("BooleanAND", A=exceeds, B=g.op("NotEqual_DoubleDouble", A=offset, B=0.0))), 420)
    keep_frame(g, reached)
    g.set("ExitAcross", offset)
    g.set("Phase", CLIMB)
    swimming.run(ME + "SurfaceView", Pawn=pawn, Water=p["Water"], Delta=p["Delta"])

    g, p = pp.function(bp, "ClimbBank", params)
    g.set("DiveWant", False)  # #2706: climbing out always surfaces
    g.set("KickOn", False)  # #3035: climbing out ends a stroke
    g.set("KickV", "0,0,0")
    g.set("Depth", g.op("FMax", A=0.0, B=difference(g, g.get("Depth"), product(g, river_dive.contract()["dive"]["rate"] * 100, p["Delta"]))))
    g.set("Diving", g.op("Greater_DoubleDouble", A=g.get("Depth"), B=(river_dive.contract()["swim"]["eye"] + river_dive.contract()["dive"]["under"]) * 100))
    remaining = difference(g, g.get("ExitAcross"), p["Across"])
    distance = product(g, data["climbCmPerSec"], p["Delta"])
    offset = g.op("FClamp", Value=remaining, Min=product(g, distance, -1), Max=distance)
    target = sum_(g, p["Across"], offset)
    advanced = g.node_of(ME + "SweptStep", Pawn=p["Pawn"], Destination=frame_point(g, p["Along"], target), Water=p["Water"])
    blocked = g.fork(g.branch(pp.out(advanced, "Advanced")), 480)
    blocked.set("Phase", SURFACE)
    g.set("BaseEyeHeight", g.get("StandingEye"), PAWN, p["Pawn"])
    g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=remaining), B=distance))
    location = position(g, p["Pawn"])
    bottom = g.node_of(ME + "FloorAt", Pawn=p["Pawn"], Point=location, Water=p["Water"])
    g.branch(pp.out(bottom, "Found"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=pp.out(bottom, "Height"), B=sum_(g, p["Water"], data["bankDryCm"])))
    g.run(ME + "LeaveWater")


def update(bp, data):
    g, p = pp.function(bp, "UpdateRiverSwim", [("Delta", pp.REAL)])
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.fork(g.branch(valid(g, pawn)), 350).run(ME + "LeaveWater")
    g.fork(g.branch(g.pure("Pawn:IsLocallyControlled", pawn)), 500).run(ME + "LeaveWater")
    here = position(g, pawn)
    frame = g.node_of(ME + "WaterFrame", Point=here)
    along, across, water = (pp.out(frame, name) for name in ("Along", "Across", "Water"))
    # #3335: the nearest piece of the whole chain; past a reach's closed end (the bridges, the square's edge) is no water
    in_reach = g.op("BooleanAND", A=pp.out(frame, "Found"), B=pp.out(frame, "Inside"))
    g.fork(g.branch(in_reach), 640).run(ME + "LeaveWater")
    keep_frame(g, frame)
    # Exiting, respawning or being teleported to the deck must release the pawn.
    min_z = difference(g, water, 400)
    max_z = sum_(g, water, 270)
    within_height = g.op("InRange_FloatFloat", Value=z(g, here), Min=min_z, Max=max_z, InclusiveMin=True, InclusiveMax=True)
    g.fork(g.branch(within_height), 830).run(ME + "LeaveWater")
    active = g.fork(g.branch(at(g, DRY)), 1100)
    g.run(ME + "EnterWater", Pawn=pawn, Here=here, Across=across, Water=water)
    same = active.op("EqualEqual_ObjectObject", A=pawn, B=active.get("Swimmer"))
    active.fork(active.branch(same), 1320).run(ME + "LeaveWater")
    widest = active.op("FMax", A=active.op("FMax", A=active.get("BankNeg"), B=active.get("BankPos")),
                       B=active.op("FMax", A=active.get("WetNeg"), B=active.get("WetPos")))
    max_across = sum_(active, widest, 80)
    next_to_river = active.op("LessEqual_DoubleDouble", A=active.op("Abs", A=across), B=max_across)
    active.fork(active.branch(next_to_river), 1620).run(ME + "LeaveWater")
    climb = active.fork(active.branch(at(active, SURFACE)), 1900)
    fields = dict(Pawn=pawn, Along=along, Across=across, Water=water, Delta=p["Delta"])
    active.run(ME + "SwimSurface", **fields)
    climb.run(ME + "ClimbBank", **fields)


def build(data, spawner, fish=None):
    if not data or data["version"] != 2:
        raise RuntimeError("Swimming in Höje å requires riverSwim export v2 (#3335: the whole river's chain)")
    a = data["startCm"]
    for row in river_frame.chain(data):
        if not all(0 < wet for wet in row["wetCm"]) or not any(row["bankCm"]) or any(
                bank and not row["wetCm"][k] < bank <= row["wetCm"][k] + data["exitReachCm"] for k, bank in enumerate(row["bankCm"])):
            raise RuntimeError(f"The swim chain's piece at {row['a']} has invalid geometry or no dry bank")
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in ("WaterFrame", "Confine", "FloorAt", "EnterWater", "LeaveWater", "SurfaceView", "SweptStep",
                     "SwimSurface", "ClimbBank", "UpdateRiverSwim", "RecordDiveTime", "RecordSwimTravel", "TellFeed", *river_drift_under.FUNCTIONS, *river_dive.FUNCTIONS,
                     *river_shark_bite.FUNCTIONS, *river_shark_attack.FUNCTIONS):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    dive = river_dive.contract()
    gauge = river_dive.gauge_widget(dive)
    look = river_dive.look_material(dive)
    pp.variables(bp, {"Phase": pp.INT, "Swimmer": CHAR, "StandingEye": pp.REAL, "SwimTime": pp.REAL, "ExitAcross": pp.REAL,
                      **{name: pp.VEC for name in FRAME[:3]}, **{name: pp.REAL for name in FRAME[3:]},  # #3335
                      **river_dive.variables(gauge), **river_shark_bite.variables(), **river_shark_attack.variables()})
    for name in ("Phase", *river_dive.EDITABLE, *river_shark_bite.EDITABLE, *river_shark_attack.EDITABLE):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    river_frame.install(bp)  # #3335: WaterFrame
    confine(bp)
    floor(bp)
    river_dive.install(bp, ME, dive, data, gauge)
    shark = river_shark_bite.contract()
    river_shark_bite.install(bp, ME, shark)  # #2965
    river_shark_attack.install(bp, ME, shark)  # #2965
    river_fish_feed.install_swim(bp, ME, SURFACE)  # #2969
    river_drift_under.install(bp, ME)  # #2969 (after WaterFrame and the dive's EyeUnder)
    begin(bp, data)
    finish(bp)
    update_eye(bp, data)
    swept_step(bp, data)
    movement = json.loads(build_stats.CONTRACT.read_text(encoding="utf-8"))["movement"]
    surface(bp, data, movement)
    update(bp, data)
    graph = pp.events(bp)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    graph.run(ME + "UpdateRiverSwim", Delta=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "TellFeed")  # #2969
    graph.run(ME + "UpdateAir", Delta=pp.out(tick, "DeltaSeconds"), Swimming=graph.op("NotEqual_IntInt", A=graph.get("Phase"), B=DRY))  # #2706
    graph.run(ME + "UpdateLook", Delta=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "DriftStep")  # #2969
    graph.run(ME + "SharkBite")  # #2965
    graph.run(ME + "SharkWake")
    graph.run(ME + "AttackStep", Delta=pp.out(tick, "DeltaSeconds"))
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 300)
    graph.run(ME + "StartDive")
    graph.run(ME + "AttackBegin")  # #2965
    pp.event(graph, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 450)
    graph.run(ME + "LeaveWater")
    pp.compiled(bp)
    river_frame.defaults(u.get_default_object(bp.generated_class()), data)  # #3335
    save(bp)
    station = spawner.spawn_actor_from_class(bp.generated_class(), u.Vector(*a))
    if not station:
        raise RuntimeError("Could not place the local swim actor")
    station.set_actor_label("Höje å local surface swim")
    station.tags = [u.Name(TAG)]
    station.set_editor_property("Look", river_dive.place_look(spawner, look))  # #2706
    station.set_editor_properties(river_dive.sounds(dive))  # #3035
    station.set_editor_properties(river_shark_bite.sounds(river_dive.PROJECT, shark))  # #2965
    station.set_editor_properties({**river_shark_attack.defaults(fish), **river_shark_attack.place_parts(spawner, fish)})
