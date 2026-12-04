"""Ground play, goal crossings and reset for the campus football Blueprint."""

import player_parts as pp

MATH = "KismetMathLibrary:"
BALL = "/Game/Lunden/Football/BP_LundenFootballBall"
PLAY = "/Game/Lunden/Football/BPC_LundenFootball"
ME = pp.class_path(PLAY) + ":"
FUNCTIONS = ("MoveBall", "TryGoal", "SetReset", "AdvanceBall", "StepBall")


def vector(xyz):
    return ",".join(str(float(value)) for value in xyz)


def add(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def scaled(g, value, scale):
    # A linked vector factor preserves fractional steps across Blueprint save and reload.
    factors = g.op("MakeVector", X=scale, Y=scale, Z=scale)
    return g.op("Multiply_VectorVector", A=value, B=factors)


def horizontal(g, point):
    return g.op("Multiply_VectorVector", A=point, B="1,1,0")


def both(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def either(g, a, b):
    return g.op("BooleanOR", A=a, B=b)


def delta(g, point, pitch, axis):
    return g.op("Dot_VectorVector", A=sub(g, point, vector(pitch["centreCm"])), B=vector(pitch[axis]))


def move_ball(bp, spec):
    pitch, radius = spec["pitch"], spec["ball"]["radiusCm"]
    g, p = pp.function(bp, "MoveBall", [("GroundPoint", pp.VEC)])
    x_y = horizontal(g, p["GroundPoint"])
    terrain = pitch["centreCm"][2]
    up = add(g, x_y, vector((0, 0, terrain + 115)))
    down = add(g, x_y, vector((0, 0, terrain - 150)))
    ray = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=up, End=down,
                    TraceChannel="TraceTypeQuery1", bTraceComplex=True, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(ray, "OutHit"))
    floor = g.op("SelectVector", A=pp.out(hit, "ImpactPoint"), B=add(g, x_y, vector((0, 0, terrain))),
                 bPickA=pp.out(ray, "ReturnValue"))
    g.run("Actor:K2_SetActorLocation", g.get("Ball"), NewLocation=add(g, floor, vector((0, 0, radius))),
          bSweep=False, bTeleport=True)


def set_reset(bp):
    g, p = pp.function(bp, "SetReset", [("Seconds", pp.REAL)])
    g.set("Velocity", "0,0,0")
    g.set("Dribbling", False)
    g.set("ResetAt", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=p["Seconds"]))


def try_goal(bp, spec):
    pitch, play = spec["pitch"], spec["play"]
    g, p = pp.function(bp, "TryGoal", [("Previous", pp.VEC), ("Next", pp.VEC)], [("Scored", pp.BOOL)])
    y0 = delta(g, p["Previous"], pitch, "forward")
    y1 = delta(g, p["Next"], pitch, "forward")
    line = pitch["halfLengthCm"] + spec["ball"]["radiusCm"]
    for sign, score in ((-1, "First"), (1, "Second")):
        y = g.op("Multiply_DoubleDouble", A=y1, B=sign)
        earlier = g.op("Multiply_DoubleDouble", A=y0, B=sign)
        crosses = both(g, g.op("Less_DoubleDouble", A=earlier, B=line), g.op("GreaterEqual_DoubleDouble", A=y, B=line))
        outside = g.fork(g.branch(crosses), g.y + 500)
        fraction = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=line, B=earlier),
                        B=g.op("Subtract_DoubleDouble", A=y, B=earlier))
        at = g.op("VLerp", A=p["Previous"], B=p["Next"], Alpha=fraction)
        across = g.op("Abs", A=delta(g, at, pitch, "side"))
        valid = g.op("LessEqual_DoubleDouble", A=across, B=pitch["goalHalfOpeningCm"])
        g.fork(g.branch(valid), g.y + 220).ret(Scored=False)
        g.set(score, g.op("Min", A=g.op("Add_IntInt", A=g.get(score), B=1), B=play["maxGoals"]))
        # Stop just inside the net, then respawn at the same web centre spot after the web reset delay.
        shift = sign * (pitch["goalDepthCm"] * .45 - spec["ball"]["radiusCm"])
        g.run(ME + "MoveBall", GroundPoint=add(g, at, vector(value * shift for value in pitch["forward"])))
        g.run(ME + "SetReset", Seconds=play["goalResetSeconds"])
        g.ret(Scored=True)
        g = outside
    g.ret(Scored=False)


def advance_ball(bp, spec):
    pitch, play = spec["pitch"], spec["play"]
    g, p = pp.function(bp, "AdvanceBall", [("Next", pp.VEC)])
    old = g.pure("Actor:K2_GetActorLocation", g.get("Ball"))
    goal = pp.out(g.run(ME + "TryGoal", Previous=old, Next=p["Next"]), "Scored")
    g = g.fork(g.branch(goal), 480)
    g.run(ME + "MoveBall", GroundPoint=p["Next"])
    outside = []
    for axis, half in (("side", pitch["halfWidthCm"]), ("forward", pitch["halfLengthCm"])):
        outside.append(g.op("Greater_DoubleDouble", A=g.op("Abs", A=delta(g, p["Next"], pitch, axis)), B=half + pitch["runoffCm"]))
    g.branch(either(g, *outside))
    g.run(ME + "SetReset", Seconds=play["outResetSeconds"])


def step_ball(bp, spec):
    g, _ = pp.function(bp, "StepBall")
    speed = g.op("VSize", A=g.get("Velocity"))
    step = spec["play"]["stepSeconds"]
    g.branch(g.op("Greater_DoubleDouble", A=speed, B=0))
    next_speed = g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=speed, B=spec["play"]["decelerationCm"] * step))
    multiplier = g.op("SelectFloat", A=g.op("Divide_DoubleDouble", A=next_speed, B=speed), B=0,
                      bPickA=g.op("GreaterEqual_DoubleDouble", A=next_speed, B=spec["play"]["stopSpeedCm"]))
    g.set("Velocity", scaled(g, g.get("Velocity"), multiplier))
    at = g.pure("Actor:K2_GetActorLocation", g.get("Ball"))
    g.run(ME + "AdvanceBall", Next=add(g, at, scaled(g, g.get("Velocity"), step)))


def build(bp, spec):
    move_ball(bp, spec)
    set_reset(bp)
    try_goal(bp, spec)
    advance_ball(bp, spec)
    step_ball(bp, spec)
