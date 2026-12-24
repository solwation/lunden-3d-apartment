"""Blueprint port of the fixed-step courtyard game in src/boulephysics.js."""

import player_parts as pp

ARRAY = "KismetArrayLibrary:"
ZERO = "0,0,0"


def array_set(g, key, index, item):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(key), Index=index, Item=item, bSizeToFit=False)


def axis(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return pp.out(node, "X"), pp.out(node, "Y")


def point(g, x, y):
    return g.op("MakeVector", X=x, Y=y, Z=0)


def add(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def scale(g, vector, scalar):
    # Connect both vector pins explicitly so Unreal's promotable operator preserves fractional defaults.
    factors = g.op("MakeVector", X=scalar, Y=scalar, Z=scalar)
    return g.op("Multiply_VectorVector", A=vector, B=factors)


def between(g, value, low, high, inclusive=True):
    # This node has concrete real pins through Blueprint reconstruction on map reload.
    return g.op("InRange_FloatFloat", Value=value, Min=low, Max=high, InclusiveMin=inclusive, InclusiveMax=inclusive)


def allowed(g, position, radius, court):
    x, y = axis(g, position)
    return point(g, g.op("FClamp", Value=x, Min=g.op("Add_DoubleDouble", A=court["x0"], B=radius),
                        Max=g.op("Subtract_DoubleDouble", A=court["x1"], B=radius)),
                    g.op("FClamp", Value=y, Min=g.op("Add_DoubleDouble", A=court["y0"], B=radius),
                        Max=g.op("Subtract_DoubleDouble", A=court["y1"], B=radius)))


def edge_graph(bp, court, settings):
    g, p = pp.function(bp, "ReflectAtEdge", [("Position", pp.VEC), ("Velocity", pp.VEC), ("Index", pp.INT)],
                       [("Clamped", pp.VEC), ("Reflected", pp.VEC)])
    # This function returns both values before either array is changed by the caller.
    radius = g.item(g.get("Radii"), p["Index"])
    clamped = allowed(g, p["Position"], g.op("Add_DoubleDouble", A=radius, B=settings["edge"]), court)
    x, y = axis(g, p["Position"])
    cx, cy = axis(g, clamped)
    vx, vy = axis(g, p["Velocity"])

    def reflected(velocity, raw, limit):
        delta = g.op("Subtract_DoubleDouble", A=raw, B=limit)
        outward = between(g, g.op("Multiply_DoubleDouble", A=delta, B=velocity), 0, 1e30, False)
        return g.op("SelectFloat", A=g.op("Multiply_DoubleDouble", A=velocity, B=-settings["edgeBounce"]),
                    B=velocity, bPickA=outward)

    g.ret(Clamped=clamped, Reflected=point(g, reflected(vx, x, cx), reflected(vy, y, cy)))


def land_graph(bp, court, settings):
    g, p = pp.function(bp, "Land", [("Index", pp.INT), ("Position", pp.VEC), ("Velocity", pp.VEC)])
    radius = g.item(g.get("Radii"), p["Index"])
    pos = allowed(g, p["Position"], g.op("Add_DoubleDouble", A=radius, B=settings["edge"]), court)
    vx, vy = axis(g, p["Velocity"])
    array_set(g, "Positions", p["Index"], pos)
    array_set(g, "Velocities", p["Index"], point(g, vx, vy))
    array_set(g, "Active", p["Index"], True)


def pair_graph(bp, base):
    g, p = pp.function(bp, "ResolvePair", [("I", pp.INT), ("J", pp.INT)])
    i, j = p["I"], p["J"]
    active = g.get("Active")
    g.branch(g.op("BooleanAND", A=g.item(active, i), B=g.item(active, j)))
    positions = g.get("Positions")
    delta = sub(g, g.item(positions, j), g.item(positions, i))
    distance = g.op("VSize", A=delta)
    radii = g.get("Radii")
    touching = g.op("Add_DoubleDouble", A=g.item(radii, i), B=g.item(radii, j))
    g.branch(g.op("Less_DoubleDouble", A=distance, B=touching))
    g.run(base + "PairHit", I=i, J=j, Delta=delta, Distance=distance)
    out = g.run(base + "CollisionResponse", I=i, J=j, Delta=delta, Distance=distance,
                Overlap=g.op("Subtract_DoubleDouble", A=touching, B=distance))
    for key, a, b in (("Positions", "FirstPosition", "SecondPosition"), ("Velocities", "FirstVelocity", "SecondVelocity")):
        array_set(g, key, i, pp.out(out, a))
        array_set(g, key, j, pp.out(out, b))


def hit_graphs(bp, base, settings):
    """src/boulephysics.js onHit: two balls closing on each other, and a ball bouncing off the court's edge."""
    g, p = pp.function(bp, "PairHit", [("I", pp.INT), ("J", pp.INT), ("Delta", pp.VEC), ("Distance", pp.REAL)])
    unit = scale(g, p["Delta"], g.op("Divide_DoubleDouble", A=1, B=g.op("FMax", A=p["Distance"], B=1e-7)))
    vel = g.get("Velocities")
    closing = g.op("Dot_VectorVector", A=sub(g, g.item(vel, p["J"]), g.item(vel, p["I"])), B=unit)
    g.branch(g.op("Less_DoubleDouble", A=closing, B=-1e-3))
    pos = g.get("Positions")
    middle = scale(g, add(g, g.item(pos, p["I"]), g.item(pos, p["J"])), .5)
    g.run(base + "Hit", Kind=0, Position=middle, Speed=g.op("Multiply_DoubleDouble", A=closing, B=-1))

    g, p = pp.function(bp, "EdgeHit", [("Position", pp.VEC), ("Before", pp.VEC), ("After", pp.VEC)])
    change = g.op("VSize", A=sub(g, p["After"], p["Before"]))
    g.branch(g.op("Greater_DoubleDouble", A=change, B=1e-3))
    g.run(base + "Hit", Kind=1, Position=p["Position"],
          Speed=g.op("Divide_DoubleDouble", A=change, B=1 + settings["edgeBounce"]))


def response_graph(bp, settings):
    outputs = [(name, pp.VEC) for name in ("FirstPosition", "SecondPosition", "FirstVelocity", "SecondVelocity")]
    g, p = pp.function(bp, "CollisionResponse", [("I", pp.INT), ("J", pp.INT), ("Delta", pp.VEC),
                                                   ("Distance", pp.REAL), ("Overlap", pp.REAL)], outputs)
    distances = g.op("FMax", A=p["Distance"], B=1e-7)
    unit = scale(g, p["Delta"], g.op("Divide_DoubleDouble", A=1, B=distances))
    normal = g.op("SelectVector", A=unit, B="1,0,0", bPickA=between(g, p["Distance"], 1e-7, 1e30, False))
    mass = g.get("InverseMasses")
    im, jm = g.item(mass, p["I"]), g.item(mass, p["J"])
    total = g.op("Add_DoubleDouble", A=im, B=jm)
    correction = scale(g, normal, g.op("Divide_DoubleDouble", A=p["Overlap"], B=total))
    pos, vel = g.get("Positions"), g.get("Velocities")
    va, vb = g.item(vel, p["I"]), g.item(vel, p["J"])
    closing = g.op("Dot_VectorVector", A=sub(g, vb, va), B=normal)
    impulse = scale(g, normal, g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble",
                    A=g.op("FMin", A=closing, B=0), B=-(1 + settings["bounce"])), B=total))
    g.ret(FirstPosition=sub(g, g.item(pos, p["I"]), scale(g, correction, im)),
          SecondPosition=add(g, g.item(pos, p["J"]), scale(g, correction, jm)),
          FirstVelocity=sub(g, va, scale(g, impulse, im)), SecondVelocity=add(g, vb, scale(g, impulse, jm)))


def step_graph(bp, base, settings):
    g, _ = pp.function(bp, "PhysicsStep")
    active = g.get("Active")
    pos, vel = g.get("Positions"), g.get("Velocities")
    is_active, index, moved = g.loop(active)
    g.branch(is_active)
    old_v = g.item(vel, index)
    speed = g.op("VSize", A=old_v)
    factor = g.op("Divide_DoubleDouble", A=g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=speed,
                  B=settings["friction"] * settings["step"])), B=g.op("FMax", A=speed, B=1e-9))
    new_v = scale(g, old_v, factor)
    out = g.run(base + "ReflectAtEdge", Position=add(g, g.item(pos, index), scale(g, new_v, settings["step"])),
                Velocity=new_v, Index=index)
    g.run(base + "EdgeHit", Position=pp.out(out, "Clamped"), Before=new_v, After=pp.out(out, "Reflected"))
    array_set(g, "Positions", index, pp.out(out, "Clamped"))
    array_set(g, "Velocities", index, pp.out(out, "Reflected"))
    collide = g.fork(moved, 600)
    # The web simulation separates and resolves the seven objects twice per substep.
    _, pairs_done = collide.count(1, 2)
    i, _ = collide.count(0, settings["balls"] * 2 - 1)
    j, _ = collide.count(collide.op("Add_IntInt", A=i, B=1), settings["balls"] * 2)
    collide.run(base + "ResolvePair", I=i, J=j)
    stop = g.fork(pairs_done, 1000)
    enabled, index, _ = stop.loop(active)
    stop.branch(enabled)
    out = stop.run(base + "ReflectAtEdge", Position=stop.item(pos, index), Velocity=stop.item(vel, index), Index=index)
    stop.run(base + "EdgeHit", Position=pp.out(out, "Clamped"), Before=stop.item(vel, index), After=pp.out(out, "Reflected"))
    array_set(stop, "Positions", index, pp.out(out, "Clamped"))
    new_v = pp.out(out, "Reflected")
    still = stop.op("Less_DoubleDouble", A=stop.op("VSize", A=new_v), B=settings["stopSpeed"])
    array_set(stop, "Velocities", index, stop.op("SelectVector", A=ZERO, B=new_v, bPickA=still))


def install(bp, base, contract):
    settings, court = contract["constants"], contract["court"]
    edge_graph(bp, court, settings)
    land_graph(bp, court, settings)
    response_graph(bp, settings)
    hit_graphs(bp, base, settings)
    pair_graph(bp, base)
    step_graph(bp, base, settings)
