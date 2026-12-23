"""Local surface swimming on the exported reach, using the ordinary Lunden pawn and collision."""

import json
import math

import unreal as u

import build_stats
import player_parts as pp
import river_dive  # #2706: diving, the air and the view under the surface
import river_shark_bite  # #2965: the weekly shark bites a swimmer
import river_shark_attack  # #2965: the swimmer's own attacking shark
from build_pilot_doors import blueprint
from build_drawings import save

PATH = "/Game/Lunden/Generated/SiteWorld/BP_LundenRiverSwim"
ME = pp.class_path(PATH) + ":"
ENGINE = "/Script/Engine."
PAWN, CHARACTER = ENGINE + "Pawn", ENGINE + "Character"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
CHAR = pp.BP.get_object_reference_type(u.Character.static_class())
DRY, SURFACE, CLIMB = range(3)
TAG = "river-swim:local"
LANDING = "/Game/Lunden/Player/BPC_LundenLanding"  # #2719's eye dip on BaseEyeHeight (build_landing.py)
BED_CLEARANCE_CM = 14


def vector(values):
    return ",".join(str(float(value)) for value in values)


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


def profile(bp, data, length):
    g, p = pp.function(bp, "WaterFrame", [("Point", pp.VEC)], [("Along", pp.REAL), ("Across", pp.REAL), ("Water", pp.REAL)])
    offset = minus(g, p["Point"], vector(data["startCm"]))
    along = g.op("Dot_VectorVector", A=offset, B=vector(data["downstream"]))
    across = g.op("Dot_VectorVector", A=offset, B=vector(data["crossStream"]))
    fraction = g.op("Divide_DoubleDouble", A=along, B=length)
    water = g.op("Lerp", A=data["startCm"][2], B=data["endCm"][2], Alpha=fraction)
    g.ret(Along=along, Across=across, Water=water)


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
    g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=p["Across"]), B=data["wetHalfCm"]))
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
    g, p = pp.function(bp, "SweptStep", [("Pawn", CHAR), ("Along", pp.REAL), ("Across", pp.REAL), ("Water", pp.REAL)],
                       [("Advanced", pp.BOOL), ("TravelCm", pp.REAL)])
    pawn = p["Pawn"]
    build_stats.local(g, "BeforeSweep", pp.VEC)
    build_stats.local(g, "Accepted", pp.REAL, "0")
    # Translate within the actual river frame. Read a capsule-radius ahead of an
    # uphill step as well, so the capsule can clear a rising bank without noclip.
    base = add(g, vector(data["startCm"]), normal_scale(g, vector(data["downstream"]), p["Along"]))
    destination = add(g, base, normal_scale(g, vector(data["crossStream"]), p["Across"]))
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


def surface(bp, data, length, movement):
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
    g.set("Up", g.op("SelectFloat", A=g.op("FMax", A=0.0, B=g.op("Divide_DoubleDouble", A=product(g, g.op("Dot_VectorVector", A=stroke, B=vector(data["downstream"])), -1),
                                                                  B=g.op("FMax", A=size, B=1e-6))), B=0.0, bPickA=g.get("Moving")))
    g.set("LastAcross", p["Across"])
    bed = g.node_of(ME + "FloorAt", Pawn=pawn, Point=position(g, pawn), Water=p["Water"])
    g.run(ME + "DiveStep", Water=p["Water"], Bed=g.op("SelectFloat", A=pp.out(bed, "Height"), B=difference(g, p["Water"], 100), bPickA=pp.out(bed, "Found")),
          Delta=p["Delta"])
    # Player.swimStep credits this interval before a climb or rescue changes the state.
    g.run(ME + "RecordDiveTime", WasUnder=build_stats.lget(g, "UnderBeforeStep"), Delta=p["Delta"])
    # Apply the current first. An opposing stroke may cover a distance even
    # while the current keeps the swimmer near one position in world space.
    drift_target = sum_(g, p["Along"], product(g, data["currentCmPerSec"], p["Delta"]))
    drift_along = g.op("FClamp", Value=drift_target, Min=0, Max=length)
    g.run(ME + "SweptStep", Pawn=pawn, Along=drift_along, Across=p["Across"], Water=p["Water"])
    drifting = g.fork(g.branch(g.get("Moving")), 420)
    drifting.run(ME + "SurfaceView", Pawn=pawn, Water=p["Water"], Delta=p["Delta"])

    after_drift = g.node_of(ME + "WaterFrame", Point=position(g, pawn))
    intent = normal_scale(g, stroke, p["Delta"])
    sidestep = g.op("Dot_VectorVector", A=intent, B=vector(data["crossStream"]))
    across = sum_(g, pp.out(after_drift, "Across"), sidestep)
    stroke_along = g.op("Dot_VectorVector", A=intent, B=vector(data["downstream"]))
    along = sum_(g, pp.out(after_drift, "Along"), stroke_along)
    own_along = g.op("FClamp", Value=along, Min=0, Max=length)
    own_across = g.op("FClamp", Value=across, Min=-data["wetHalfCm"], Max=data["wetHalfCm"])
    own = g.node_of(ME + "SweptStep", Pawn=pawn, Along=own_along, Across=own_across, Water=p["Water"])
    g.run(ME + "RecordSwimTravel", TravelCm=pp.out(own, "TravelCm"), IntentCm=g.op("VSizeXY", A=intent), Delta=p["Delta"])
    exceeds = g.op("Greater_DoubleDouble", A=g.op("Abs", A=across), B=data["wetHalfCm"])
    swimming = g.fork(g.branch(exceeds), 420)
    offset = g.op("SelectFloat", A=data["bankOffsetCm"][1], B=-data["bankOffsetCm"][0],
                  bPickA=g.op("Greater_DoubleDouble", A=across, B=0))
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
    advanced = g.node_of(ME + "SweptStep", Pawn=p["Pawn"], Along=p["Along"], Across=target, Water=p["Water"])
    blocked = g.fork(g.branch(pp.out(advanced, "Advanced")), 480)
    blocked.set("Phase", SURFACE)
    g.set("BaseEyeHeight", g.get("StandingEye"), PAWN, p["Pawn"])
    g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=remaining), B=distance))
    location = position(g, p["Pawn"])
    bottom = g.node_of(ME + "FloorAt", Pawn=p["Pawn"], Point=location, Water=p["Water"])
    g.branch(pp.out(bottom, "Found"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=pp.out(bottom, "Height"), B=sum_(g, p["Water"], data["bankDryCm"])))
    g.run(ME + "LeaveWater")


def update(bp, data, length):
    g, p = pp.function(bp, "UpdateRiverSwim", [("Delta", pp.REAL)])
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.fork(g.branch(valid(g, pawn)), 350).run(ME + "LeaveWater")
    g.fork(g.branch(g.pure("Pawn:IsLocallyControlled", pawn)), 500).run(ME + "LeaveWater")
    here = position(g, pawn)
    frame = g.node_of(ME + "WaterFrame", Point=here)
    along, across, water = (pp.out(frame, name) for name in ("Along", "Across", "Water"))
    in_reach = g.op("InRange_FloatFloat", Value=along, Min=-1, Max=length + 1, InclusiveMin=True, InclusiveMax=True)
    g.fork(g.branch(in_reach), 640).run(ME + "LeaveWater")
    # Exiting, respawning or being teleported to the deck must release the pawn.
    min_z = difference(g, water, 400)
    max_z = sum_(g, water, 270)
    within_height = g.op("InRange_FloatFloat", Value=z(g, here), Min=min_z, Max=max_z, InclusiveMin=True, InclusiveMax=True)
    g.fork(g.branch(within_height), 830).run(ME + "LeaveWater")
    active = g.fork(g.branch(at(g, DRY)), 1100)
    g.run(ME + "EnterWater", Pawn=pawn, Here=here, Across=across, Water=water)
    same = active.op("EqualEqual_ObjectObject", A=pawn, B=active.get("Swimmer"))
    active.fork(active.branch(same), 1320).run(ME + "LeaveWater")
    max_across = max(data["bankOffsetCm"]) + 80
    next_to_river = active.op("LessEqual_DoubleDouble", A=active.op("Abs", A=across), B=max_across)
    active.fork(active.branch(next_to_river), 1620).run(ME + "LeaveWater")
    climb = active.fork(active.branch(at(active, SURFACE)), 1900)
    fields = dict(Pawn=pawn, Along=along, Across=across, Water=water, Delta=p["Delta"])
    active.run(ME + "SwimSurface", **fields)
    climb.run(ME + "ClimbBank", **fields)


def build(data, spawner, fish=None):
    if not data or data["version"] != 1:
        raise RuntimeError("The local swim reach requires riverSwim export v1")
    a, b = data["startCm"], data["endCm"]
    span = math.hypot(b[0] - a[0], b[1] - a[1])
    if not span or any(not data["wetHalfCm"] < offset <= data["exitReachCm"] for offset in data["bankOffsetCm"]):
        raise RuntimeError("The local swim reach has invalid geometry or no dry bank")
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in ("WaterFrame", "FloorAt", "EnterWater", "LeaveWater", "SurfaceView", "SweptStep",
                     "SwimSurface", "ClimbBank", "UpdateRiverSwim", "RecordDiveTime", "RecordSwimTravel", *river_dive.FUNCTIONS,
                     *river_shark_bite.FUNCTIONS, *river_shark_attack.FUNCTIONS):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    dive = river_dive.contract()
    gauge = river_dive.gauge_widget(dive)
    look = river_dive.look_material(dive)
    pp.variables(bp, {"Phase": pp.INT, "Swimmer": CHAR, "StandingEye": pp.REAL, "SwimTime": pp.REAL, "ExitAcross": pp.REAL,
                      **river_dive.variables(gauge), **river_shark_bite.variables(), **river_shark_attack.variables()})
    for name in ("Phase", *river_dive.EDITABLE, *river_shark_bite.EDITABLE, *river_shark_attack.EDITABLE):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    profile(bp, data, span)
    floor(bp)
    river_dive.install(bp, ME, dive, data, gauge)
    shark = river_shark_bite.contract()
    river_shark_bite.install(bp, ME, shark)  # #2965
    river_shark_attack.install(bp, ME, shark)  # #2965
    begin(bp, data)
    finish(bp)
    update_eye(bp, data)
    swept_step(bp, data)
    movement = json.loads(build_stats.CONTRACT.read_text(encoding="utf-8"))["movement"]
    surface(bp, data, span, movement)
    update(bp, data, span)
    graph = pp.events(bp)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    graph.run(ME + "UpdateRiverSwim", Delta=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "UpdateAir", Delta=pp.out(tick, "DeltaSeconds"), Swimming=graph.op("NotEqual_IntInt", A=graph.get("Phase"), B=DRY))  # #2706
    graph.run(ME + "UpdateLook", Delta=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "SharkBite")  # #2965
    graph.run(ME + "SharkWake")
    graph.run(ME + "AttackStep", Delta=pp.out(tick, "DeltaSeconds"))
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 300)
    graph.run(ME + "StartDive")
    graph.run(ME + "AttackBegin")  # #2965
    pp.event(graph, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 450)
    graph.run(ME + "LeaveWater")
    pp.compiled(bp)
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
