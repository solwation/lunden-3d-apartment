"""Blueprint port of the fixed-step billiards in src/billiardphysics.js (#2679).

Table metres, as the web: Positions/Velocities hold (x along the length, z across, 0) per ball id 0..15. The order of
operations follows BilliardPhysics.step: per substep every active ball is slowed, moved and bounded, then all pairs are
resolved twice, then every active ball is bounded again and stopped below stopSpeed; after the substeps a pocketed cue
ball is respotted once the table rests. Hypot is VSize and a division by a length divides each component, as the web.
#3000: the web's onSound calls are the controller's Sound(Kind, Spot, Speed) (build_billiards.py, installed first): the
stroke (0, cue), a ball against a ball (1, at their middle, the closing speed), a rail (2, the larger bounced speed) and a
pocket (3, the ball's speed), at the same points of the step.
"""

import player_parts as pp
from build_network_peers import local_value

A = "KismetArrayLibrary:"
ZERO = "0,0,0"
BALLS = 16


def array_set(g, key, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(key), Index=index, Item=item, bSizeToFit=False)


def xy(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return pp.out(node, "X"), pp.out(node, "Y")


def vec(g, x, y):
    return g.op("MakeVector", X=x, Y=y, Z=0)


def mul(g, vector, scalar):
    return g.op("Multiply_VectorVector", A=vector, B=g.op("MakeVector", X=scalar, Y=scalar, Z=scalar))


def div(g, vector, scalar):
    return g.op("Divide_VectorVector", A=vector, B=g.op("MakeVector", X=scalar, Y=scalar, Z=scalar))


def add(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def f(g, name, **args):
    return g.op(name + "_DoubleDouble", **args)


def boundary_graph(bp, base, c):
    g, p = pp.function(bp, "Boundary", [("Index", pp.INT)])
    i = p["Index"]
    pocket, _, done = g.loop(g.get("Pockets"))
    near = g.op("Less_DoubleDouble", A=g.op("VSize", A=sub(g, g.item(g.get("Positions"), i), pocket)), B=c["pocketR"])
    g.branch(near)
    g.run(base + "Sound", Kind=3, Spot=g.item(g.get("Positions"), i), Speed=g.op("VSize", A=g.item(g.get("Velocities"), i)))
    array_set(g, "Active", i, False)
    array_set(g, "Velocities", i, ZERO)
    g.run(base + "NotePocket", Id=i)
    g.ret()
    rail = g.fork(done, 500)
    x, z = xy(rail, rail.item(rail.get("Positions"), i))
    vx, vz = xy(rail, rail.item(rail.get("Velocities"), i))
    bounce = c["cushionBounce"]

    def side(value, speed, limit):
        # if (v < -limit) { v = -limit; if (speed < 0) speed = -speed * bounce }; then the same against +limit
        low = rail.op("Less_DoubleDouble", A=value, B=-limit)
        value1 = rail.op("SelectFloat", A=-limit, B=value, bPickA=low)
        flip1 = rail.op("BooleanAND", A=low, B=rail.op("Less_DoubleDouble", A=speed, B=0))
        speed1 = rail.op("SelectFloat", A=f(rail, "Multiply", A=speed, B=-bounce), B=speed, bPickA=flip1)
        high = rail.op("Greater_DoubleDouble", A=value1, B=limit)
        value2 = rail.op("SelectFloat", A=limit, B=value1, bPickA=high)
        flip2 = rail.op("BooleanAND", A=high, B=rail.op("Greater_DoubleDouble", A=speed1, B=0))
        speed2 = rail.op("SelectFloat", A=f(rail, "Multiply", A=speed1, B=-bounce), B=speed1, bPickA=flip2)
        # #3000: the web's impact, |v| before the flip that happened
        impact = rail.op("FMax", A=rail.op("SelectFloat", A=rail.op("Abs", A=speed), B=0, bPickA=flip1),
                         B=rail.op("SelectFloat", A=rail.op("Abs", A=speed1), B=0, bPickA=flip2))
        return value2, speed2, impact

    hx, hz = c["length"] / 2 - c["ballR"], c["width"] / 2 - c["ballR"]
    x2, vx2, ix = side(x, vx, hx)
    z2, vz2, iz = side(z, vz, hz)
    # Pure nodes re-read the arrays at every use: keep the results before either array changes.
    place = local_value(rail, "Placed", pp.VEC, vec(rail, x2, z2))
    speed = local_value(rail, "Bounced", pp.VEC, vec(rail, vx2, vz2))
    impact = local_value(rail, "Impact", pp.REAL, rail.op("FMax", A=ix, B=iz))
    array_set(rail, "Positions", i, place)
    array_set(rail, "Velocities", i, speed)
    rail.branch(rail.op("Greater_DoubleDouble", A=impact, B=0))
    rail.run(base + "Sound", Kind=2, Spot=place, Speed=impact)


def pair_graph(bp, base, c):
    g, p = pp.function(bp, "CollidePair", [("I", pp.INT), ("J", pp.INT)])
    i, j = p["I"], p["J"]
    active = g.get("Active")
    g.branch(g.op("BooleanAND", A=g.item(active, i), B=g.item(active, j)))
    pi = local_value(g, "PA", pp.VEC, g.item(g.get("Positions"), i))
    pj = local_value(g, "PB", pp.VEC, g.item(g.get("Positions"), j))
    va = local_value(g, "VA", pp.VEC, g.item(g.get("Velocities"), i))
    vb = local_value(g, "VB", pp.VEC, g.item(g.get("Velocities"), j))
    delta = local_value(g, "Delta", pp.VEC, sub(g, pj, pi))
    d = local_value(g, "Distance", pp.REAL, g.op("VSize", A=delta))
    two_r = 2 * c["ballR"]
    g.branch(g.op("Less_DoubleDouble", A=d, B=two_r))
    # the first object ball the cue ball touches in this stroke (rules, #1354)
    cue_pair = g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=i, B=0), B=g.op("EqualEqual_IntInt", A=j, B=0))
    first = g.op("BooleanAND", A=g.op("Less_IntInt", A=g.get("FirstHit"), B=0), B=cue_pair)
    g.set("FirstHit", g.op("SelectInt", A=g.op("SelectInt", A=j, B=i, bPickA=g.op("EqualEqual_IntInt", A=i, B=0)),
                           B=g.get("FirstHit"), bPickA=first))
    normal = local_value(g, "Normal", pp.VEC, g.op("SelectVector", A=div(g, delta, d), B="1,0,0",
                                                    bPickA=g.op("Greater_DoubleDouble", A=d, B=1e-9)))
    move = f(g, "Divide", A=f(g, "Subtract", A=two_r, B=d), B=2)
    array_set(g, "Positions", i, sub(g, pi, mul(g, normal, move)))
    array_set(g, "Positions", j, add(g, pj, mul(g, normal, move)))
    closing = local_value(g, "Closing", pp.REAL, g.op("Dot_VectorVector", A=sub(g, vb, va), B=normal))
    g.branch(g.op("Less_DoubleDouble", A=closing, B=0))
    g.set("Knocks", g.op("Add_IntInt", A=g.get("Knocks"), B=1))
    g.run(base + "Sound", Kind=1, Spot=mul(g, add(g, pi, pj), 0.5), Speed=g.op("Multiply_DoubleDouble", A=closing, B=-1))
    impulse = f(g, "Divide", A=f(g, "Multiply", A=-(1 + c["bounce"]), B=closing), B=2)
    array_set(g, "Velocities", i, sub(g, va, mul(g, normal, impulse)))
    array_set(g, "Velocities", j, add(g, vb, mul(g, normal, impulse)))


def integrate_graph(bp, base, c):
    g, _ = pp.function(bp, "Integrate")
    on, i, _ = g.loop(g.get("Active"))
    g.branch(on)
    v = g.item(g.get("Velocities"), i)
    speed = g.op("VSize", A=v)
    after = g.op("FMax", A=0, B=f(g, "Subtract", A=speed, B=c["friction"] * c["h"]))
    factor = g.op("SelectFloat", A=f(g, "Divide", A=after, B=g.op("FMax", A=speed, B=1e-300)), B=0,
                  bPickA=g.op("Greater_DoubleDouble", A=speed, B=0))
    nv = local_value(g, "Slowed", pp.VEC, mul(g, v, factor))
    array_set(g, "Velocities", i, nv)
    array_set(g, "Positions", i, add(g, g.item(g.get("Positions"), i), mul(g, nv, c["h"])))
    g.run(base + "Boundary", Index=i)


def settle_graph(bp, base, c):
    g, _ = pp.function(bp, "Settle")
    on, i, _ = g.loop(g.get("Active"))
    g.branch(on)
    g.run(base + "Boundary", Index=i)
    v = g.item(g.get("Velocities"), i)
    still = g.op("Less_DoubleDouble", A=g.op("VSize", A=v), B=c["stopSpeed"])
    array_set(g, "Velocities", i, g.op("SelectVector", A=ZERO, B=v, bPickA=still))


def moving_graph(bp, c):
    g, _ = pp.function(bp, "IsMoving", outputs=[("Moving", pp.BOOL)])
    on, i, done = g.loop(g.get("Active"))
    g.branch(on)
    g.branch(g.op("Greater_DoubleDouble", A=g.op("VSizeSquared", A=g.item(g.get("Velocities"), i)), B=c["stopSpeed"] ** 2))
    g.ret(Moving=True)
    g.fork(done, 400).ret(Moving=False)


def free_graph(bp, c):
    g, p = pp.function(bp, "IsFree", [("Spot", pp.VEC)], [("Free", pp.BOOL)])
    on, i, done = g.loop(g.get("Active"))
    g.branch(g.op("BooleanAND", A=on, B=g.op("NotEqual_IntInt", A=i, B=0)))
    gap = g.op("VSize", A=sub(g, g.item(g.get("Positions"), i), p["Spot"]))
    g.branch(g.op("LessEqual_DoubleDouble", A=gap, B=c["ballR"] * 2.1))
    g.ret(Free=False)
    g.fork(done, 400).ret(Free=True)


def respot_graph(bp, base):
    g, _ = pp.function(bp, "RespotCue", outputs=[("Placed", pp.BOOL)])
    spot, _, done = g.loop(g.get("RespotSpots"))
    g.branch(g.pure(base + "IsFree", result="Free", Spot=spot))
    array_set(g, "Positions", 0, spot)
    array_set(g, "Velocities", 0, ZERO)
    array_set(g, "Active", 0, True)
    g.ret(Placed=True)
    g.fork(done, 400).ret(Placed=False)


def step_graph(bp, base, c):
    g, _ = pp.function(bp, "PhysicsStep")
    _, substeps = g.count(1, c["substeps"])
    g.run(base + "Integrate")
    _, passes = g.count(1, 2)
    i, _ = g.count(0, BALLS - 2)
    j, _ = g.count(g.op("Add_IntInt", A=i, B=1), BALLS - 1)
    g.run(base + "CollidePair", I=i, J=j)
    settle = g.fork(passes, 600)
    settle.run(base + "Settle")
    end = g.fork(substeps, 1000)
    moving = end.pure(base + "IsMoving", result="Moving")
    end.branch(end.op("Not_PreBool", A=moving))
    end.branch(end.op("Not_PreBool", A=end.item(end.get("Active"), 0)))
    end.run(base + "RespotCue")


def reset_graph(bp):
    g, _ = pp.function(bp, "ResetRack")
    g.set("FirstHit", -1)
    g.set("Positions", g.get("Rack"))
    g.run(A + "Array_Clear", TargetArray=g.get("Velocities"))
    g.run(A + "Array_Clear", TargetArray=g.get("Active"))
    _, _ = g.count(0, BALLS - 1)
    g.run(A + "Array_Add", TargetArray=g.get("Velocities"), NewItem=ZERO)
    g.run(A + "Array_Add", TargetArray=g.get("Active"), NewItem=True)


def objects_graph(bp):
    g, _ = pp.function(bp, "ActiveObjects", outputs=[("Count", pp.INT)])
    g.set("Counted", 0)
    on, i, done = g.loop(g.get("Active"))
    g.branch(g.op("BooleanAND", A=on, B=g.op("Greater_IntInt", A=i, B=0)))
    g.set("Counted", g.op("Add_IntInt", A=g.get("Counted"), B=1))
    g.fork(done, 400).ret(Count=g.get("Counted"))


def ensure_graphs(bp, base):
    g, _ = pp.function(bp, "EnsureRack")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(base + "ActiveObjects", result="Count"), B=0))
    g.run(base + "ResetRack")
    g, _ = pp.function(bp, "EnsureCue", outputs=[("Ready", pp.BOOL)])
    missing = g.fork(g.branch(g.item(g.get("Active"), 0)), 400)
    missing.ret(Ready=missing.pure(base + "RespotCue", result="Placed"))  # (on the fork: an impure call runs where it is chained)
    g.ret(Ready=True)


def shoot_graph(bp, base, c):
    g, p = pp.function(bp, "PhysicsShoot", [("Direction", pp.VEC), ("Power", pp.REAL)], [("Shot", pp.BOOL)])

    def refuse(condition):
        g.fork(g.branch(condition), g.y + 350).ret(Shot=False)

    refuse(g.op("Not_PreBool", A=g.pure(base + "IsMoving", result="Moving")))
    length = g.op("VSize", A=p["Direction"])
    refuse(g.op("GreaterEqual_DoubleDouble", A=length, B=1e-6))
    g.run(base + "EnsureRack")
    ready = g.run(base + "EnsureCue")
    refuse(pp.out(ready, "Ready"))
    g.set("FirstHit", -1)
    speed = f(g, "Multiply", A=c["strokeSpeed"], B=g.op("FMin", A=1, B=g.op("FMax", A=c["minPower"], B=p["Power"])))
    array_set(g, "Velocities", 0, mul(g, div(g, p["Direction"], length), speed))
    g.run(base + "Sound", Kind=0, Spot=g.item(g.get("Positions"), 0), Speed=speed)
    g.ret(Shot=True)


def install(bp, base, contract):
    c = contract["constants"]
    boundary_graph(bp, base, c)
    pair_graph(bp, base, c)
    integrate_graph(bp, base, c)
    settle_graph(bp, base, c)
    moving_graph(bp, c)
    free_graph(bp, c)
    respot_graph(bp, base)
    step_graph(bp, base, c)
    reset_graph(bp)
    objects_graph(bp)
    ensure_graphs(bp, base)
    shoot_graph(bp, base, c)
