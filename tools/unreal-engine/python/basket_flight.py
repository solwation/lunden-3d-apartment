"""Blueprint port of src/basket.js's ball out of the hand (#2685): Basketball.onUse (the shot), idle (flight, bounces,
rolling, rest and the out-of-bounds return), bounce, score and isThreePoint, and Hoop.collide. Unreal cm, cm/s and the
hoop's own local frame from basket-contract.json; the world casts of the web (marks.segment over the solid meshes) are
Visibility line traces that skip the ball, its grab box, the hoop and the player.

State on BP_LundenBasketball: C (centre), V (velocity), Flying, Returning, Loose (out of the hand and its holder), Air,
Armed, OutTimer, ShotOrigin (the shooter's eye: two or three points), Swish (the net's jump), BadgeT.
"""

import player_parts as pp
from build_network_peers import local_value

A, K, S = "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetStringLibrary:"
ACTOR = None  # set by build_basketball.py (an Actor object reference type)
VARIABLES = {}


def setup(actor_type):
    global ACTOR, VARIABLES
    ACTOR = actor_type
    VARIABLES = {
        "C": pp.VEC, "V": pp.VEC, "Flying": pp.BOOL, "Returning": pp.BOOL, "Loose": pp.BOOL, "Air": pp.REAL, "Armed": pp.BOOL,
        "OutTimer": pp.REAL, "ShotOrigin": pp.VEC, "Contact": pp.BOOL, "Hit": pp.REAL, "Swish": pp.REAL, "BadgeT": pp.REAL,
        "Ball": ACTOR, "Box": ACTOR, "Net": ACTOR, "Ignore": pp.array(ACTOR), "BallTag": pp.NAME,
        "Origin": pp.VEC, "AxisX": pp.VEC, "AxisY": pp.VEC, "AxisZ": pp.VEC, "RimCentre": pp.VEC, "RimLocal": pp.VEC,
        "BoardMin": pp.VEC, "BoardMax": pp.VEC, "BaseMin": pp.VEC, "BaseMax": pp.VEC, "PoleA": pp.VEC, "PoleB": pp.VEC,
        "ReturnSpot": pp.VEC, "BoundsMin": pp.VEC, "BoundsMax": pp.VEC, "Jitter": pp.REAL, "LastShot": pp.REAL,
        "Shots": pp.INT, "Baskets": pp.INT, "Points": pp.INT, "LastPoints": pp.INT, "BadgeText": pp.STRING, "Badge": pp.BP.get_object_reference_type(
            __import__("unreal").UserWidget.static_class()), "Aim": pp.VEC, "AimRim": pp.BOOL, "LcNow": pp.VEC, "LvNow": pp.VEC, "DebugQ": pp.VEC, "DebugL": pp.REAL, "Drawn": pp.INT,
    }
    return VARIABLES


def brk(g, v):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=v)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def vec(g, x, y, z):
    return g.op("MakeVector", X=x, Y=y, Z=z)


def add(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def mul(g, v, s):
    # (Multiply_VectorFloat ignores a literal scale in 5.8: the vector-by-vector product, as billiard_physics.py)
    return g.op("Multiply_VectorVector", A=v, B=g.op("MakeVector", X=s, Y=s, Z=s))


def dot(g, a, b):
    return g.op("Dot_VectorVector", A=a, B=b)


def f(g, name, **args):
    return g.op(name + "_DoubleDouble", **args)


def local(g, name, kind, source):
    return local_value(g, name, kind, source)


def to_local(g, p):
    d = sub(g, p, g.get("Origin"))
    return vec(g, dot(g, d, g.get("AxisX")), dot(g, d, g.get("AxisY")), dot(g, d, g.get("AxisZ")))


def to_world_dir(g, v):
    x, y, z = brk(g, v)
    return add(g, add(g, mul(g, g.get("AxisX"), x), mul(g, g.get("AxisY"), y)), mul(g, g.get("AxisZ"), z))


def trace(g, start, end):
    """The web's cast(a, b): the first solid surface (Visibility), as (hit, point, normal facing the mover)."""
    node = g.node_of(K + "LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=g.get("Ignore"), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    n = pp.out(hit, "ImpactNormal")
    facing = g.op("SelectVector", A=mul(g, n, -1), B=n,
                  bPickA=g.op("Greater_DoubleDouble", A=dot(g, n, sub(g, end, start)), B=0))
    return pp.out(node, "ReturnValue"), pp.out(hit, "ImpactPoint"), facing


def bounce_graph(bp, c):
    """Basketball.bounce(n, e) on V."""
    g, p = pp.function(bp, "Bounce", [("Normal", pp.VEC), ("E", pp.REAL)])
    n = p["Normal"]
    vn = local(g, "Vn", pp.REAL, dot(g, g.get("V"), n))
    g.branch(g.op("Less_DoubleDouble", A=vn, B=0))
    soft = g.branch(g.op("GreaterEqual_DoubleDouble", A=f(g, "Multiply", A=vn, B=-1), B=c["soft"]))
    s = g.fork(soft, g.y + 300)
    s.set("V", s.op("Subtract_VectorVector", A=s.get("V"), B=mul(s, n, vn)))
    g.set("V", add(g, g.get("V"), mul(g, n, f(g, "Multiply", A=f(g, "Add", A=1, B=p["E"]), B=f(g, "Multiply", A=vn, B=-1)))))
    along = local(g, "Along", pp.REAL, dot(g, g.get("V"), n))
    normal = mul(g, n, along)
    g.set("V", add(g, mul(g, sub(g, g.get("V"), normal), 1 - c["slip"]), normal))


def collide_graph(bp, c):
    """Hoop.collide(c, v, r): push the ball out of the rim, the board, the base and the pole (hoop-local cm)."""
    g, _ = pp.function(bp, "HoopCollide")
    r = c["ballR"]
    lc = local(g, "Lc", pp.VEC, to_local(g, g.get("C")))
    # (three.js transformDirection normalises: the web's hoop works on the unit direction of the velocity, and a hit leaves
    # the ball at 1 m/s along the new direction; kept for parity, reported as a web bug)
    lv = local(g, "Lv", pp.VEC, mul(g, g.op("Normal", A=to_local(g, add(g, g.get("Origin"), g.get("V"))), Tolerance=1e-12), 100))
    g.set("Hit", 0)
    pieces = []
    # the rim: the nearest point of its circle
    rim = g.get("RimLocal")
    lx, _, lz = brk(g, lc)
    rx, ry, rz = brk(g, rim)
    flat = vec(g, f(g, "Subtract", A=lx, B=rx), 0, f(g, "Subtract", A=lz, B=rz))
    flat = g.op("SelectVector", A=vec(g, 1, 0, 0), B=flat, bPickA=g.op("Less_DoubleDouble", A=g.op("VSize", A=flat), B=1e-2))
    pieces.append(("Rim", lambda h: add(h, mul(h, h.op("Normal", A=flat, Tolerance=1e-12), c["rimR"]), rim), c["rimTube"], c["rimBounce"]))

    def clamp(h, low, high):
        px, py, pz = brk(h, h.get("LcNow"))
        ax, ay, az = brk(h, h.get(low))
        bx, by, bz = brk(h, h.get(high))
        return vec(h, h.op("FClamp", Value=px, Min=ax, Max=bx), h.op("FClamp", Value=py, Min=ay, Max=by), h.op("FClamp", Value=pz, Min=az, Max=bz))
    pieces.append(("Board", lambda h: clamp(h, "BoardMin", "BoardMax"), 0, c["boardBounce"]))
    pieces.append(("Base", lambda h: clamp(h, "BaseMin", "BaseMax"), 0, c["baseBounce"]))

    def pole(h):
        a, seg = h.get("PoleA"), sub(h, h.get("PoleB"), h.get("PoleA"))
        t = h.op("FClamp", Value=f(h, "Divide", A=dot(h, sub(h, h.get("LcNow"), a), seg), B=dot(h, seg, seg)), Min=0, Max=1)
        return add(h, a, mul(h, seg, t))
    pieces.append(("Pole", pole, c["poleR"], c["poleBounce"]))
    g.set("LcNow", lc)
    g.set("LvNow", lv)
    for name, nearest, thick, e in pieces:
        q = local(g, "Q" + name, pp.VEC, nearest(g))
        d = local(g, "D" + name, pp.VEC, sub(g, g.get("LcNow"), q))
        length = local(g, "L" + name, pp.REAL, g.op("VSize", A=d))
        if name == "Rim":  # (diagnostics: the rim's nearest point and distance of the last call)
            g.set("DebugQ", q)
            g.set("DebugL", length)
        skip = g.branch(g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=length, B=r + thick), B=g.op("Greater_DoubleDouble", A=length, B=1e-4)))
        unit = local(g, "N" + name, pp.VEC, mul(g, d, f(g, "Divide", A=1, B=length)))
        g.set("LcNow", add(g, q, mul(g, unit, r + thick)))
        vn = local(g, "Vn" + name, pp.REAL, dot(g, g.get("LvNow"), unit))
        away = g.branch(g.op("Less_DoubleDouble", A=vn, B=0))
        g.set("LvNow", add(g, g.get("LvNow"), mul(g, unit, f(g, "Multiply", A=-(1 + e), B=vn))))
        g.set("Hit", g.op("FMax", A=g.get("Hit"), B=f(g, "Multiply", A=vn, B=-1)))
        join = g.named("Utilities|FlowControl|Sequence")
        g.step(join, exec_out="then_0")
        pp.link(skip, pp.inp(join, "execute"))
        pp.link(away, pp.inp(join, "execute"))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("Hit"), B=0))
    g.set("C", add(g, g.get("Origin"), to_world_dir(g, g.get("LcNow"))))
    g.set("V", mul(g, g.op("Normal", A=to_world_dir(g, g.get("LvNow")), Tolerance=1e-12), 100))


def three_graph(bp, c3):
    """Basketball.isThreePoint for a shot from Origin (the eye), in the hoop's local frame."""
    g, p = pp.function(bp, "IsThree", [("From", pp.VEC)], [("Three", pp.BOOL)], pure=True)
    x, _, z = brk(g, to_local(g, p["From"]))
    corner = c3["rimZ"] + (max(0.0, c3["radius"] ** 2 - c3["cornerX"] ** 2)) ** 0.5
    side = g.op("Greater_DoubleDouble", A=g.op("Abs", A=x), B=c3["cornerX"])
    dz = f(g, "Subtract", A=z, B=c3["rimZ"])
    arc = g.op("Greater_DoubleDouble", A=g.op("Sqrt", A=f(g, "Add", A=f(g, "Multiply", A=x, B=x), B=f(g, "Multiply", A=dz, B=dz))), B=c3["radius"])
    g.ret(Three=g.op("BooleanOR", A=g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=z, B=corner), B=side),
                     B=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=z, B=corner), B=arc)))


def score_graph(bp, base, c, texts):
    """Basketball.score(prevY, c): down through the rim, once; 3 from beyond the line, else 2."""
    g, p = pp.function(bp, "Score", [("PrevZ", pp.REAL)])
    _, _, cz = brk(g, g.get("C"))
    rx, ry, rz = brk(g, g.get("RimCentre"))
    high = g.branch(g.op("Greater_DoubleDouble", A=cz, B=f(g, "Add", A=rz, B=c["rearm"])))
    g.set("Armed", True)
    on = g.named("Utilities|FlowControl|Sequence")
    g.step(on, exec_out="then_0")
    pp.link(high, pp.inp(on, "execute"))
    _, _, vz = brk(g, g.get("V"))
    _, _, cz = brk(g, g.get("C"))
    down = g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Armed"), B=g.op("GreaterEqual_DoubleDouble", A=p["PrevZ"], B=rz)),
                B=g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=cz, B=rz), B=g.op("Less_DoubleDouble", A=vz, B=0)))
    g.branch(down)
    cx, cy, _ = brk(g, g.get("C"))
    inside = g.op("Sqrt", A=f(g, "Add", A=f(g, "Multiply", A=f(g, "Subtract", A=cx, B=rx), B=f(g, "Subtract", A=cx, B=rx)),
                              B=f(g, "Multiply", A=f(g, "Subtract", A=cy, B=ry), B=f(g, "Subtract", A=cy, B=ry))))
    g.branch(g.op("LessEqual_DoubleDouble", A=inside, B=c["rimR"] - c["rimInside"]))
    g.set("Armed", False)
    three = local(g, "IsThreeShot", pp.BOOL, g.pure(base + "IsThree", result="Three", From=g.get("ShotOrigin")))
    points = local(g, "Got", pp.INT, g.op("SelectInt", A=3, B=2, bPickA=three))
    g.set("LastPoints", points)
    g.set("Points", g.op("Add_IntInt", A=g.get("Points"), B=points))
    g.set("Baskets", g.op("Add_IntInt", A=g.get("Baskets"), B=1))
    g.set("BadgeText", g.op("SelectString", A=texts["three"], B=texts["two"], bPickA=three))
    g.set("BadgeT", texts["badgeSeconds"])
    g.set("Swish", c["swish"])


def return_graph(bp, base, c, court):
    """idle's return (#1036): roll back to the court's spot on the ground at B.return.speed."""
    g, p = pp.function(bp, "ReturnStep", [("Dt", pp.REAL)])
    dt, r = p["Dt"], c["ballR"]
    tx, ty, _ = brk(g, g.get("ReturnSpot"))
    cx, cy, cz = brk(g, g.get("C"))
    dx = local(g, "Rdx", pp.REAL, f(g, "Subtract", A=tx, B=cx))
    dy = local(g, "Rdy", pp.REAL, f(g, "Subtract", A=ty, B=cy))
    dist = local(g, "Rdist", pp.REAL, g.op("Sqrt", A=f(g, "Add", A=f(g, "Multiply", A=dx, B=dx), B=f(g, "Multiply", A=dy, B=dy))))
    near = g.branch(g.op("GreaterEqual_DoubleDouble", A=dist, B=8))
    step = local(g, "Rstep", pp.REAL, g.op("FMin", A=dist, B=f(g, "Multiply", A=court["speed"], B=dt)))
    x = local(g, "Rx", pp.REAL, f(g, "Add", A=cx, B=f(g, "Multiply", A=f(g, "Divide", A=dx, B=dist), B=step)))
    y = local(g, "Ry", pp.REAL, f(g, "Add", A=cy, B=f(g, "Multiply", A=f(g, "Divide", A=dy, B=dist), B=step)))
    hit, point, _ = trace(g, vec(g, x, y, f(g, "Add", A=cz, B=200)), vec(g, x, y, f(g, "Subtract", A=cz, B=400)))
    _, _, gz = brk(g, point)
    g.set("C", vec(g, x, y, g.op("SelectFloat", A=f(g, "Add", A=gz, B=r), B=cz, bPickA=hit)))
    g.run(base + "Spin", Axis=vec(g, dy, f(g, "Multiply", A=dx, B=-1), 0), Distance=step)
    g.run(base + "PlaceBall")
    a = g.fork(near, g.y + 400)
    a.set("C", a.get("ReturnSpot"))
    a.set("V", vec(a, 0, 0, 0))
    a.set("Flying", False)
    a.set("Returning", False)
    a.set("OutTimer", 0)
    a.run(base + "PlaceBall")
    a.run(base + "Rested")


def bounds_graph(bp, base, court):
    """idle's walkable check (B.return.outBounds and the -15 m floor; #2685 leaves out the web's building tests)."""
    g, p = pp.function(bp, "Bounds", [("Dt", pp.REAL)], [("Stop", pp.BOOL)])
    cx, cy, cz = brk(g, g.get("C"))
    x0, y0, _ = brk(g, g.get("BoundsMin"))
    x1, y1, _ = brk(g, g.get("BoundsMax"))
    within = lambda v, lo, hi, m=0: g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=v, B=f(g, "Subtract", A=lo, B=m)),
                                         B=g.op("LessEqual_DoubleDouble", A=v, B=f(g, "Add", A=hi, B=m)))
    inside = g.op("BooleanAND", A=within(cx, x0, x1), B=within(cy, y0, y1))
    near = g.op("BooleanAND", A=within(cx, x0, x1, court["farMargin"]), B=within(cy, y0, y1, court["farMargin"]))
    deep = g.op("Less_DoubleDouble", A=cz, B=court["lowest"])
    out = g.branch(g.op("BooleanAND", A=inside, B=g.op("Not_PreBool", A=deep)))
    g.set("OutTimer", 0)
    g.ret(Stop=False)
    g = g.fork(out, g.y + 300)
    fall = g.branch(deep)
    g.set("C", add(g, g.get("ReturnSpot"), vec(g, 0, 0, 120)))
    g.set("V", vec(g, 0, 0, -100))
    g.set("Flying", True)
    g.set("OutTimer", 0)
    g.run(base + "PlaceBall")
    g.ret(Stop=True)
    g = g.fork(fall, g.y + 300)
    g.set("OutTimer", f(g, "Add", A=g.get("OutTimer"), B=p["Dt"]))
    wait = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("OutTimer"),
                         B=g.op("SelectFloat", A=court["delay"], B=court["farDelay"], bPickA=near)))
    g.set("Returning", True)
    g.set("Flying", True)
    g.set("V", vec(g, 0, 0, 0))
    g.ret(Stop=True)
    g.fork(wait, g.y + 300).ret(Stop=False)


def fly_graph(bp, base, c):
    """idle's flight: gravity, <= 4 cm substeps with a cast ahead and one below, the hoop, the basket; rolling and rest."""
    g, p = pp.function(bp, "Fly", [("Dt", pp.REAL)])
    dt, r = p["Dt"], c["ballR"]
    g.set("Air", f(g, "Add", A=g.get("Air"), B=dt))
    n = local(g, "N", pp.INT, g.op("Max", A=1, B=g.op("FCeil", A=f(g, "Divide", A=f(g, "Multiply", A=g.op("VSize", A=g.get("V")), B=dt), B=c["substep"]))))
    h = local(g, "H", pp.REAL, f(g, "Divide", A=dt, B=g.op("Conv_IntToDouble", InInt=n)))
    g.set("Contact", False)
    _, done = g.count(1, n)
    vx, vy, vz = brk(g, g.get("V"))
    g.set("V", vec(g, vx, vy, f(g, "Subtract", A=vz, B=f(g, "Multiply", A=c["gravity"], B=h))))
    _, _, z0 = brk(g, g.get("C"))
    prev = local(g, "PrevZ", pp.REAL, z0)
    move = local(g, "Move", pp.VEC, mul(g, g.get("V"), h))
    length = local(g, "Len", pp.REAL, g.op("VSize", A=move))
    still = g.branch(g.op("Greater_DoubleDouble", A=length, B=1e-4))
    ahead = local(g, "Ahead", pp.VEC, mul(g, move, f(g, "Divide", A=1, B=length)))
    start = local(g, "From", pp.VEC, g.get("C"))
    hit, point, normal = trace(g, start, add(g, start, mul(g, ahead, f(g, "Add", A=length, B=r))))
    clear = g.branch(hit)
    g.set("C", add(g, point, mul(g, normal, r * 1.001)))
    g.run(base + "Bounce", Normal=normal, E=c["bounce"])
    moved = g.fork(clear, g.y + 400)
    moved.set("C", add(moved, moved.get("C"), move))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(moved.exec, pp.inp(join, "execute"))
    pp.link(still, pp.inp(join, "execute"))
    below = local(g, "Below", pp.VEC, g.get("C"))
    hit, point, normal = trace(g, below, sub(g, below, vec(g, 0, 0, r + c["groundGap"])))
    _, _, nz = brk(g, normal)
    air = g.branch(g.op("BooleanAND", A=hit, B=g.op("Greater_DoubleDouble", A=nz, B=0.5)))
    g.set("Contact", True)
    _, _, pz = brk(g, point)
    cx, cy, cz = brk(g, g.get("C"))
    g.set("C", vec(g, cx, cy, g.op("FMax", A=cz, B=f(g, "Add", A=pz, B=r))))
    _, _, vz2 = brk(g, g.get("V"))
    rising = g.branch(g.op("Less_DoubleDouble", A=vz2, B=0))
    g.run(base + "Bounce", Normal=normal, E=c["bounce"])
    join2 = g.named("Utilities|FlowControl|Sequence")
    g.step(join2, exec_out="then_0")
    pp.link(air, pp.inp(join2, "execute"))
    pp.link(rising, pp.inp(join2, "execute"))
    g.run(base + "HoopCollide")
    g.run(base + "Score", PrevZ=prev)
    _, _, cz3 = brk(g, g.get("C"))
    g.branch(g.op("Less_DoubleDouble", A=cz3, B=c["lost"]))
    g.set("C", g.get("ReturnSpot"))
    g.set("V", vec(g, 0, 0, 0))
    g.set("Flying", False)
    g.run(base + "PlaceBall")
    g.ret()
    e = g.fork(done, g.y + 700)
    rolling = e.branch(e.get("Contact"))
    k = local(e, "K", pp.REAL, e.op("Exp", A=f(e, "Multiply", A=-c["roll"], B=dt)))
    vx, vy, vz = brk(e, e.get("V"))
    e.set("V", vec(e, f(e, "Multiply", A=vx, B=k), f(e, "Multiply", A=vy, B=k), vz))
    j = e.named("Utilities|FlowControl|Sequence")
    e.step(j, exec_out="then_0")
    pp.link(rolling, pp.inp(j, "execute"))
    vx, vy, _ = brk(e, e.get("V"))
    e.run(base + "Spin", Axis=vec(e, vy, f(e, "Multiply", A=vx, B=-1), 0),
          Distance=f(e, "Multiply", A=e.op("Sqrt", A=f(e, "Add", A=f(e, "Multiply", A=vx, B=vx), B=f(e, "Multiply", A=vy, B=vy))), B=dt))
    e.run(base + "PlaceBall")
    e.branch(e.op("BooleanAND", A=e.get("Contact"), B=e.op("Less_DoubleDouble", A=e.op("VSize", A=e.get("V")), B=c["still"])))
    e.set("Flying", False)
    e.set("V", vec(e, 0, 0, 0))
    e.run(base + "Rested")


def step_graph(bp, base):
    """Basketball.idle(dt) for a ball out of the hand and its holder."""
    g, p = pp.function(bp, "Step", [("Dt", pp.REAL)])
    dt = p["Dt"]
    g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=dt, B=0), B=g.get("Loose")))
    other = g.branch(g.get("Returning"))
    g.run(base + "ReturnStep", Dt=dt)
    g.ret()
    g = g.fork(other, g.y + 300)
    stop = g.pure(base + "Bounds", result="Stop", Dt=dt)
    g.branch(g.op("Not_PreBool", A=stop))
    g.branch(g.get("Flying"))
    g.run(base + "Fly", Dt=dt)
