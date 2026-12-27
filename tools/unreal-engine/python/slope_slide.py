"""#3043: sliding down steep ground in the Höje å valley (#1281, src/farwalk.js slideAt, src/player.js Player.slideStep) on
the site level. Built by build_site.py; the numbers come from tools/unreal-engine/slope-contract.json (slope-contract.mjs,
from WALK, slopeAt, slideAt, slideStep and upstreamRiverZone).

BP_LundenSlopeSlide (tag slope-slide:1281) ticks after the player's CharacterMovement:
  * where: south of z 60 m or in the upstream river zone (the zone's northern edge per metre of x), with the site's ground
    collision (tag derived:site-collision: the web's terrain mesh, paths and bridges) under the feet. There the walkable
    floor angle is raised to `walkableDeg` (over the steepest slide ground), so walking carries the player on every slope
    the web slides on; elsewhere it is the player's own again;
  * the gradient: four traces 0.3 m round the feet onto that ground (slopeAt's central difference), the feet within
    0.25 m of it, walking;
  * the slide (slideStep): over WALK.maxSlope (once sliding, over maxSlope * slideOut) the uphill part of this frame's
    walk is taken back and the player slides down the fall line, easing up to slideSpeed at slideAccel; off the slope the
    slide runs out at twice slideAccel. The step is a swept move of the capsule; walking puts the feet back on the ground.
Not ported: the web's own "no height gained" check per sub-step (taking back the uphill part does its work) and its
`lastDry` bank memory (the Unreal swim has its own exits).
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp
import river_fishing_input as inputs
from build_drawings import save
from build_pilot_doors import blueprint

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/slope-contract.json"
FOLDER = "/Game/Lunden/Generated/SiteWorld"
PATH = FOLDER + "/BP_LundenSlopeSlide"
ME = pp.class_path(PATH) + ":"
CHARACTER = "/Script/Engine.Character"
MOVEMENT = "CharacterMovementComponent:"
TAG = "slope-slide:1281"
GROUND_TAG = "derived:site-collision"  # build_site.py TAGS
ABOVE, BELOW = 100.0, 200.0  # cm a ground trace starts over / ends under the feet (under the road bridge's deck, 3.3 m up)
METHODS = ("Ground", "Gradient", "InZone", "Apply", "Coast", "SlopeStep")
STATE = {"Sliding": pp.BOOL, "SlideV": pp.REAL, "SlideDir": pp.VEC, "BaseWalkable": pp.REAL, "Steep": pp.BOOL,
         "Slope": pp.REAL, "Slides": pp.INT, "Ordered": pp.BOOL, "Moved": pp.VEC}
SETTINGS = {"ZoneEdgeY": pp.array(pp.REAL), "OpenX": pp.REAL, "SplitY": pp.REAL, "MaxSlope": pp.REAL, "SlideOut": pp.REAL,
            "SlideSpeed": pp.REAL, "SlideAccel": pp.REAL, "SampleCm": pp.REAL, "FeetCm": pp.REAL, "WalkableDeg": pp.REAL}


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def half(g, who):
    return g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", g.get("CapsuleComponent", CHARACTER, who))


def feet(g, who):
    return g.op("Subtract_VectorVector", A=inputs.location(g, who), B=g.op("MakeVector", Z=half(g, who)))


def movement(g, who):
    return g.get("CharacterMovement", CHARACTER, who)


def on_ground(g, move):
    """IsMovingOnGround (walking; not falling, flying, swimming or MOVE_None: the ride, swim, jetpack and suit)."""
    for owner in ("NavMovementComponent", "PawnMovementComponent", "MovementComponent", "CharacterMovementComponent"):
        node = g.g.add_call_function_node(f"/Script/Engine.{owner}:IsMovingOnGround")
        if node:
            g.at(node)
            pp.link(move, pp.inp(node, "self"))
            return pp.out(node, "ReturnValue")
    raise RuntimeError("Could not create IsMovingOnGround")


def ground(bp):
    """Ground(At) -> Hit, Z: the site's ground collision straight under `At` (the web's groundY), else no hit."""
    g, p = pp.function(bp, "Ground", [("At", pp.VEC)], [("Hit", pp.BOOL), ("Z", pp.REAL)])
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the slope trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=inputs.pawn(g))
    start = g.op("Add_VectorVector", A=p["At"], B=g.op("MakeVector", Z=ABOVE))
    end = g.op("Subtract_VectorVector", A=p["At"], B=g.op("MakeVector", Z=BELOW))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    miss = g.fork(g.branch(pp.out(trace, "ReturnValue")), g.y + 300)
    miss.ret(Hit=False, Z=0.0)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    actor = pp.out(hit, "HitActor")
    other = g.fork(g.branch(inputs.valid(g, actor)), g.y + 300)
    other.ret(Hit=False, Z=0.0)
    tagged = g.pure("Actor:ActorHasTag", actor, Tag=GROUND_TAG)
    g.ret(Hit=tagged, Z=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=pp.out(hit, "ImpactPoint")))


def gradient(bp):
    """Gradient(Feet) -> Ok, GX, GY: slopeAt: the ground's rise per cm towards +X and +Y, a central difference SampleCm round."""
    g, p = pp.function(bp, "Gradient", [("Feet", pp.VEC)], [("Ok", pp.BOOL), ("GX", pp.REAL), ("GY", pp.REAL)])
    s = g.get("SampleCm")
    neg = num(g, s, "Multiply", -1.0)
    probes = []
    for dx, dy in ((s, 0.0), (neg, 0.0), (0.0, s), (0.0, neg)):
        node = g.node_of(ME + "Ground", At=g.op("Add_VectorVector", A=p["Feet"], B=g.op("MakeVector", X=dx, Y=dy, Z=0.0)))
        probes.append(node)
    ok = None
    for node in probes:
        ok = pp.out(node, "Hit") if ok is None else g.op("BooleanAND", A=ok, B=pp.out(node, "Hit"))
    across = num(g, s, "Multiply", 2.0)
    gx = num(g, num(g, pp.out(probes[0], "Z"), "Subtract", pp.out(probes[1], "Z")), "Divide", across)
    gy = num(g, num(g, pp.out(probes[2], "Z"), "Subtract", pp.out(probes[3], "Z")), "Divide", across)
    g.ret(Ok=ok, GX=gx, GY=gy)


def in_zone(bp):
    """InZone(At) -> Inside: south of SplitY (web z 60 m), or in the upstream river zone (upstreamRiverZone): east of OpenX
    and south of the zone's northern edge in that metre's column."""
    g, p = pp.function(bp, "InZone", [("At", pp.VEC)], [("Inside", pp.BOOL)])
    x, y, _ = split(g, p["At"])
    south = num(g, y, "Greater", g.get("SplitY"))
    last = g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("ZoneEdgeY")), B=1)
    column = g.op("Round", A=num(g, num(g, x, "Subtract", g.get("OpenX")), "Divide", 100.0))
    index = g.op("Clamp", Value=column, Min=0, Max=last)
    upstream = g.op("BooleanAND", A=num(g, x, "GreaterEqual", g.get("OpenX")),
                    B=num(g, y, "GreaterEqual", g.item(g.get("ZoneEdgeY"), index)))
    g.ret(Inside=g.op("BooleanOR", A=south, B=upstream))


def apply(bp):
    """Apply(Offset): the slide's step as a swept move of the player (walls stop it; walking then finds the ground)."""
    g, p = pp.function(bp, "Apply", [("Offset", pp.VEC)])
    g.set("Moved", p["Offset"])
    g.branch(num(g, g.op("VSize", A=p["Offset"]), "Greater", 0.001))
    g.run("Actor:K2_AddActorWorldOffset", inputs.pawn(g), DeltaLocation=p["Offset"], bSweep=True, bTeleport=False)


def coast(bp):
    """Coast(DeltaSeconds, Out): off the slope the slide runs out at twice slideAccel along its last direction."""
    g, p = pp.function(bp, "Coast", [("DeltaSeconds", pp.REAL), ("Out", pp.BOOL)])
    g.set("Sliding", False)
    eased = g.op("FMax", A=0.0, B=num(g, g.get("SlideV"), "Subtract",
                                     num(g, num(g, g.get("SlideAccel"), "Multiply", 2.0), "Multiply", p["DeltaSeconds"])))
    running = g.op("BooleanAND", A=p["Out"], B=num(g, g.get("SlideV"), "Greater", 0.0))
    g.set("SlideV", g.op("SelectFloat", A=eased, B=0.0, bPickA=running))
    step = num(g, g.get("SlideV"), "Multiply", p["DeltaSeconds"])
    g.run(ME + "Apply", Offset=g.op("Multiply_VectorVector", A=g.get("SlideDir"), B=g.op("MakeVector", X=step, Y=step, Z=0.0)))


def slope_step(bp):
    """SlopeStep(DeltaSeconds): Player.slideStep once a frame, after the character's own walk."""
    g, p = pp.function(bp, "SlopeStep", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    move = movement(g, who)
    base = g.get("BaseWalkable")
    g.set("BaseWalkable", g.op("SelectFloat", A=base, B=g.pure(MOVEMENT + "K2_GetWalkableFloorAngle", move),
                               bPickA=num(g, base, "GreaterEqual", 0.0)))
    at = feet(g, who)
    inside = pp.out(g.node_of(ME + "InZone", At=at), "Inside")
    centre = g.node_of(ME + "Ground", At=at)
    site = g.op("BooleanAND", A=inside, B=pp.out(centre, "Hit"))
    g.run(MOVEMENT + "SetWalkableFloorAngle", move,
          InWalkableFloorAngle=g.op("SelectFloat", A=g.get("WalkableDeg"), B=g.get("BaseWalkable"), bPickA=site))
    g.set("Steep", site)
    walking = on_ground(g, movement(g, who))
    _, _, feet_z = split(g, at)
    near = num(g, num(g, feet_z, "Subtract", pp.out(centre, "Z")), "LessEqual", g.get("FeetCm"))
    on = g.op("BooleanAND", A=site, B=g.op("BooleanAND", A=walking, B=near))
    off = g.fork(g.branch(on), g.y + 400)
    off.set("Slope", 0.0)
    off.run(ME + "Coast", DeltaSeconds=dt, Out=off.op("BooleanAND", A=inside, B=on_ground(off, movement(off, inputs.pawn(off)))))
    grad = g.node_of(ME + "Gradient", Feet=at)
    gx, gy = pp.out(grad, "GX"), pp.out(grad, "GY")
    s = g.op("VSize", A=g.op("MakeVector", X=gx, Y=gy, Z=0.0))
    g.set("Slope", s)
    limit = num(g, g.get("MaxSlope"), "Multiply", g.op("SelectFloat", A=g.get("SlideOut"), B=1.0, bPickA=g.get("Sliding")))
    steep = g.op("BooleanAND", A=pp.out(grad, "Ok"), B=num(g, g.get("Slope"), "Greater", limit))
    flat = g.fork(g.branch(steep), g.y + 400)
    flat.run(ME + "Coast", DeltaSeconds=dt, Out=True)
    # sliding: the fall line, the speed, the uphill part of this frame's walk taken back
    g.set("Slides", g.op("Add_IntInt", A=g.get("Slides"), B=g.op("SelectInt", A=0, B=1, bPickA=g.get("Sliding"))))
    g.set("Sliding", True)
    s = g.get("Slope")
    g.set("SlideDir", g.op("MakeVector", X=num(g, num(g, gx, "Multiply", -1.0), "Divide", s),
                           Y=num(g, num(g, gy, "Multiply", -1.0), "Divide", s), Z=0.0))
    g.set("SlideV", g.op("FMin", A=g.get("SlideSpeed"),
                         B=num(g, g.get("SlideV"), "Add", num(g, g.get("SlideAccel"), "Multiply", dt))))
    velocity = g.get("Velocity", "/Script/Engine.MovementComponent", movement(g, inputs.pawn(g)))
    vx, vy, _ = split(g, velocity)
    d = split(g, g.get("SlideDir"))
    along = num(g, num(g, vx, "Multiply", d[0]), "Add", num(g, vy, "Multiply", d[1]))
    up = g.op("FMax", A=0.0, B=num(g, num(g, along, "Multiply", -1.0), "Multiply", dt))
    step = num(g, up, "Add", num(g, g.get("SlideV"), "Multiply", dt))
    g.run(ME + "Apply", Offset=g.op("Multiply_VectorVector", A=g.get("SlideDir"), B=g.op("MakeVector", X=step, Y=step, Z=0.0)))


def build(spawner):
    C = contract()
    U, W = C["unreal"], C["walk"]
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in METHODS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    defaults = {"ZoneEdgeY": [float(v) for v in U["zoneEdgeY"]], "OpenX": float(U["openX"]), "SplitY": float(U["splitY"]),
                "MaxSlope": float(W["maxSlope"]), "SlideOut": float(W["slideOut"]), "SlideSpeed": float(U["slideSpeedCm"]),
                "SlideAccel": float(U["slideAccelCm"]), "SampleCm": float(U["sampleCm"]), "FeetCm": float(U["feetCm"]),
                "WalkableDeg": float(U["walkableDeg"]), "BaseWalkable": -1.0}
    pp.variables(bp, {**SETTINGS, **STATE})
    for name in ("Sliding", "SlideV", "SlideDir", "Steep", "Slope", "Slides", "Moved", "BaseWalkable", "WalkableDeg"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    ground(bp)
    gradient(bp)
    in_zone(bp)
    apply(bp)
    coast(bp)
    slope_step(bp)
    g = pp.events(bp)
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 800)
    # (after the character's walk this frame: its velocity is this frame's step, and the slide follows it)
    g.branch(g.op("Not_PreBool", A=g.get("Ordered")))
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.run("Actor:AddTickPrerequisiteComponent", PrerequisiteComponent=movement(g, who))
    g.set("Ordered", True)
    play.run(ME + "SlopeStep", DeltaSeconds=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1100)
    who = inputs.pawn(g)
    g.branch(g.op("BooleanAND", A=inputs.valid(g, who), B=num(g, g.get("BaseWalkable"), "GreaterEqual", 0.0)))
    g.run(MOVEMENT + "SetWalkableFloorAngle", movement(g, inputs.pawn(g)), InWalkableFloorAngle=g.get("BaseWalkable"))
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    for name, value in defaults.items():
        default.set_editor_property(name, value)
    save(bp)
    first = C["fixtures"][0]["candidates"][0]["startUnreal"]
    actor = spawner.spawn_actor_from_class(bp.generated_class(), u.Vector(*first))
    actor.set_actor_label("Slope slide (#1281)")
    actor.tags = [u.Name(TAG)]
    return actor
