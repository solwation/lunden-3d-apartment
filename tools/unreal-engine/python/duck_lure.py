"""#3179: a slice of bread in the hand lures the mallards off their baked day (src/duckbrain.js DuckBrain.update with
`food`, src/ducklife.js duckLureNear, src/ducks.js update).

The web's lure: the player holds a plain slice (heldBread: the sandwich in the hand with nothing on it and bites left)
with the eye within DUCKS.lureReach across and DUCKS.maxFeedHeight up of a bird and inside the mallards' habitat
(duckHabitat.contains). The bird then heads for the eye's place on the ground at its own pace (DUCKS.swimSpeed on the
water, DUCKS.speed ashore), stops DUCKS.stopReach from it and while it eats, wakes from its roost and starts no resting
behaviour. A step that would leave the habitat tries DUCKS.bankTurns instead (DuckBrain.bankStep), else waits.

Unreal: river-duck-day.mjs bakes the habitat as a grid (site.riverDucks.lure.grid: every `cellCm` from x0Cm/y0Cm in
Unreal x/y, `nx` x `ny` points, row by row along y): the surface the bird stands on (duckHabitat.surface: the water's
level less DUCKS.habitat.sink, or the ground) in cm and a code (0 outside the habitat, 1 its dry bank, 2 water).
LureStep runs in AdvanceDay before the bird is placed: while the lure holds (Luring) or the bird is still off its baked
day (Off), At/Yaw are its own place and heading and the clip is its own gait (eat, stroke on the water, waddle ashore,
idle); otherwise At/Yaw are the baked pose. When the lure ends the bird goes back the same way to where the hour puts it
in its baked day, then turns to the baked heading at `turnDegrees` a second and rejoins the day (no jump).
#3200: without a usable grid (GridCell 0, fewer than two points a side or arrays of the wrong length: a level built from
an export before #3179) LureStep keeps the baked pose and touches no grid, so no division by zero or empty array read.
Deviations: the bank step's 3D stride limit (bankStep's travel along a slope) is not ported (the grid's surface gives the
height); the web's female waits for her drake while he is far (DuckFlock speed 0): each Unreal bird comes on its own.
"""

import player_parts as pp

V, R, I, B = pp.VEC, pp.REAL, pp.INT, pp.BOOL
VARS = {
    "BakedAt": V, "BakedYaw": pp.ROT, "At": V, "Yaw": pp.ROT, "Off": B, "Luring": B, "LureMoving": B, "LureWant": I,
    "WaddleClip": I, "LureReach": R, "LureHeight": R, "LureStop": R, "LureSwim": R, "LureWalk": R, "LureTurn": R,
    "LureTurns": pp.array(R), "GridX0": R, "GridY0": R, "GridCell": R, "GridNX": I, "GridNY": I,
    "GridZ": pp.array(R), "GridCode": pp.array(I), "LureGoal": V, "LureFrom": V, "LureDir": V, "LureNext": V,
    "LureFound": B, "LureDist": R, "LureStepCm": R, "Lures": I, "LureT": R,
}
FUNCTIONS = ("GridCodeAt", "SurfaceZ", "TryStep", "LureStep")
LURE_STEP_SECONDS = 0.5  # the longest frame one lure step covers (see LureStep)


def grid_functions(bp, me):
    """GridCodeAt(P) -> Code (the nearest grid point's code, 0 outside the grid) and SurfaceZ(P) -> Z (bilinear)."""
    g, p = pp.function(bp, "GridCodeAt", [("P", V)], [("Code", I)], pure=True)
    br = g.node_of("KismetMathLibrary:BreakVector", InVec=p["P"])
    fi = g.op("Round", A=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=pp.out(br, "X"), B=g.get("GridX0")), B=g.get("GridCell")))
    fj = g.op("Round", A=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=pp.out(br, "Y"), B=g.get("GridY0")), B=g.get("GridCell")))
    inside = g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=fi, B=0), B=g.op("Less_IntInt", A=fi, B=g.get("GridNX"))),
                  B=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=fj, B=0), B=g.op("Less_IntInt", A=fj, B=g.get("GridNY"))))
    ci = g.op("Clamp", Value=fi, Min=0, Max=g.op("Subtract_IntInt", A=g.get("GridNX"), B=1))
    cj = g.op("Clamp", Value=fj, Min=0, Max=g.op("Subtract_IntInt", A=g.get("GridNY"), B=1))
    code = g.item(g.get("GridCode"), g.op("Add_IntInt", A=ci, B=g.op("Multiply_IntInt", A=cj, B=g.get("GridNX"))))
    g.ret(Code=g.op("SelectInt", A=code, B=0, bPickA=inside))

    g, p = pp.function(bp, "SurfaceZ", [("P", V)], [("Z", R)], pure=True)
    br = g.node_of("KismetMathLibrary:BreakVector", InVec=p["P"])
    fx = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=pp.out(br, "X"), B=g.get("GridX0")), B=g.get("GridCell"))
    fy = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=pp.out(br, "Y"), B=g.get("GridY0")), B=g.get("GridCell"))
    i0 = g.op("Clamp", Value=g.op("FFloor", A=fx), Min=0, Max=g.op("Subtract_IntInt", A=g.get("GridNX"), B=2))
    j0 = g.op("Clamp", Value=g.op("FFloor", A=fy), Min=0, Max=g.op("Subtract_IntInt", A=g.get("GridNY"), B=2))
    tx = g.op("FClamp", Value=g.op("Subtract_DoubleDouble", A=fx, B=g.op("Conv_IntToDouble", InInt=i0)), Min=0.0, Max=1.0)
    ty = g.op("FClamp", Value=g.op("Subtract_DoubleDouble", A=fy, B=g.op("Conv_IntToDouble", InInt=j0)), Min=0.0, Max=1.0)
    row0 = g.op("Add_IntInt", A=i0, B=g.op("Multiply_IntInt", A=j0, B=g.get("GridNX")))
    row1 = g.op("Add_IntInt", A=row0, B=g.get("GridNX"))
    z = lambda k: g.item(g.get("GridZ"), k)  # noqa: E731
    a = g.op("Lerp", A=z(row0), B=z(g.op("Add_IntInt", A=row0, B=1)), Alpha=tx)
    b = g.op("Lerp", A=z(row1), B=z(g.op("Add_IntInt", A=row1, B=1)), Alpha=tx)
    g.ret(Z=g.op("Lerp", A=a, B=b, Alpha=ty))


def try_step(bp, me):
    """TryStep: from LureFrom along LureDir by LureStepCm, else turned by each of LureTurns (DUCKS.bankTurns, the first
    0), the first step that stays in the habitat: LureFound, LureNext and LureDir."""
    g, _ = pp.function(bp, "TryStep")
    g.set("LureFound", False)
    turn, _, done = g.loop(g.get("LureTurns"))
    dirs = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("LureDir"))
    rad = g.op("DegreesToRadians", A=turn)
    c, s = g.op("Cos", A=rad), g.op("Sin", A=rad)
    dx = g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(dirs, "X"), B=c), B=g.op("Multiply_DoubleDouble", A=pp.out(dirs, "Y"), B=s))
    dy = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(dirs, "X"), B=s), B=g.op("Multiply_DoubleDouble", A=pp.out(dirs, "Y"), B=c))
    turned = g.op("MakeVector", X=dx, Y=dy, Z=0.0)
    to = g.op("Add_VectorVector", A=g.get("LureFrom"), B=g.op("Multiply_VectorFloat", A=turned, B=g.get("LureStepCm")))
    # (on the way back the bird keeps to the habitat's own baked places, which the nearest grid point can miss at the
    # habitat's edge: only a lured step is held to the grid)
    inside = g.op("BooleanOR", A=g.op("Greater_IntInt", A=g.pure(me + "GridCodeAt", result="Code", P=to), B=0),
                  B=g.op("Not_PreBool", A=g.get("Luring")))
    ok = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("LureFound")), B=inside)
    g.branch(ok)
    g.set("LureFound", True)
    g.set("LureDir", turned)
    g.set("LureNext", to)


def join(g, pins, y):
    """A new chain on row `y` that every exec pin in `pins` enters (a Branch on true)."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def flat(g, vector):
    """(x, y, length across) of a vector."""
    br = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    x, y = pp.out(br, "X"), pp.out(br, "Y")
    return x, y, g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=x, B=x), B=g.op("Multiply_DoubleDouble", A=y, B=y)))


def lure_step(bp, me, sandwich_path):
    """LureStep(Delta): the lure (or the way back to the baked day) for this tick: At, Yaw, Off, LureWant."""
    import unreal as u
    cls = pp.class_path(sandwich_path)
    g, p = pp.function(bp, "LureStep", [("Delta", R)])
    # (DuckBrain clamps a step to DUCKS.maxStep, 0.1 s, for its 60 fps page; a slow Unreal frame would then crawl, so the
    # step here is clamped to LURE_STEP_SECONDS: still under one 50 cm grid cell at the swim speed)
    g.set("LureT", g.op("FClamp", Value=p["Delta"], Min=0.0, Max=LURE_STEP_SECONDS))
    g.set("Luring", False)
    # #3200: no usable grid (a level built from an export before #3179 leaves GridCell 0 and the arrays empty): no lure,
    # the baked pose, quietly. Sequential branches (#3164: a Blueprint AND/OR reads every pin).
    cells = g.op("Multiply_IntInt", A=g.get("GridNX"), B=g.get("GridNY"))
    nogrid = [g.branch(g.op("Greater_DoubleDouble", A=g.get("GridCell"), B=0.0)),
              g.branch(g.op("Greater_IntInt", A=g.get("GridNX"), B=1)),
              g.branch(g.op("Greater_IntInt", A=g.get("GridNY"), B=1)),
              g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("GridCode")), B=cells)),
              g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("GridZ")), B=cells))]
    g.set("LureFrom", g.op("SelectVector", A=g.get("At"), B=g.get("BakedAt"), bPickA=g.get("Off")))
    # the eye and the bread (src/duckbrain.js heldBread: the sandwich in the hand, nothing on it, bites left)
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=cls)
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    skip = g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=found),
                         B=g.pure("KismetSystemLibrary:IsValid", Object=cam)))
    sandwich = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, cls))
    g.set("LureGoal", g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    held = g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Exists", cls, sandwich), B=g.get("InHand", cls, sandwich)),
                B=g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(cls + ":LayerCount", target=sandwich, result="N"), B=0),
                       B=g.op("Greater_IntInt", A=g.get("Bites", cls, sandwich), B=0)))
    rel = g.op("Subtract_VectorVector", A=g.get("LureGoal"), B=g.get("LureFrom"))
    _, _, across = flat(g, rel)
    up = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=rel), "Z")
    near = g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=across, B=g.get("LureReach")),
                B=g.op("Less_DoubleDouble", A=g.op("Abs", A=up), B=g.get("LureHeight")))
    g.set("Luring", g.op("BooleanAND", A=g.op("BooleanAND", A=held, B=near),
                         B=g.op("Greater_IntInt", A=g.pure(me + "GridCodeAt", result="Code", P=g.get("LureGoal")), B=0)))
    g = join(g, [g.exec, skip], 200)

    # Neither lured nor off the day: the baked pose
    back = g.branch(g.op("BooleanOR", A=g.get("Luring"), B=g.get("Off")))
    g.set("Lures", g.op("Add_IntInt", A=g.get("Lures"), B=g.op(
        "SelectInt", A=1, B=0, bPickA=g.op("BooleanAND", A=g.get("Luring"), B=g.op("Not_PreBool", A=g.get("Off"))))))
    g.set("Off", True)
    rel = g.op("Subtract_VectorVector", A=g.op("SelectVector", A=g.get("LureGoal"), B=g.get("BakedAt"), bPickA=g.get("Luring")),
               B=g.get("LureFrom"))
    rx, ry, dist = flat(g, rel)
    g.set("LureDist", dist)
    g.set("LureDir", g.op("MakeVector", X=g.op("Divide_DoubleDouble", A=rx, B=g.op("FMax", A=g.get("LureDist"), B=0.001)),
                          Y=g.op("Divide_DoubleDouble", A=ry, B=g.op("FMax", A=g.get("LureDist"), B=0.001)), Z=0.0))
    stop = g.op("SelectFloat", A=g.get("LureStop"), B=0.5, bPickA=g.get("Luring"))
    eating = g.op("BooleanAND", A=g.get("Luring"), B=g.op("Greater_DoubleDouble", A=g.get("Eating"), B=0.0))
    g.set("LureMoving", g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("LureDist"), B=stop), B=g.op("Not_PreBool", A=eating)))
    wet = g.op("EqualEqual_IntInt", A=g.pure(me + "GridCodeAt", result="Code", P=g.get("LureFrom")), B=2)
    speed = g.op("SelectFloat", A=g.get("LureSwim"), B=g.get("LureWalk"), bPickA=wet)
    g.set("LureStepCm", g.op("FMin", A=g.get("LureDist"), B=g.op("Multiply_DoubleDouble", A=speed, B=g.get("LureT"))))
    still = g.branch(g.get("LureMoving"))
    g.run(me + "TryStep")
    g.set("LureMoving", g.get("LureFound"))
    blocked = g.branch(g.get("LureFound"))
    nxt = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("LureNext"))
    g.set("At", g.op("MakeVector", X=pp.out(nxt, "X"), Y=pp.out(nxt, "Y"), Z=g.pure(me + "SurfaceZ", result="Z", P=g.get("LureNext"))))
    # (DuckBrain: the heading is the step's; the bird's actor yaw is the heading less 90, as river_ducks.py places it)
    dirs = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("LureDir"))
    g.set("Yaw", g.op("MakeRotator", Roll=0.0, Pitch=0.0,
                      Yaw=g.op("Subtract_DoubleDouble", A=g.op("DegAtan2", Y=pp.out(dirs, "Y"), X=pp.out(dirs, "X")), B=90.0)))
    moved = g.exec
    # Not moving (arrived, eating or blocked): stay put on the surface; back at the baked place, turn to the baked heading
    # at LureTurn degrees a second and rejoin the day
    h = join(g, [still, blocked], 500)
    h.set("At", h.op("MakeVector", X=pp.out(h.node_of("KismetMathLibrary:BreakVector", InVec=h.get("LureFrom")), "X"),
                     Y=pp.out(h.node_of("KismetMathLibrary:BreakVector", InVec=h.get("LureFrom")), "Y"),
                     Z=h.pure(me + "SurfaceZ", result="Z", P=h.get("LureFrom"))))
    away = h.branch(h.op("BooleanAND", A=h.op("Not_PreBool", A=h.get("Luring")), B=h.op("LessEqual_DoubleDouble", A=h.get("LureDist"), B=0.5)))
    h.set("Yaw", h.op("RInterpTo_Constant", Current=h.get("Yaw"), Target=h.get("BakedYaw"), DeltaTime=h.get("LureT"),
                      InterpSpeed=h.get("LureTurn")))
    delta = h.node_of("KismetMathLibrary:BreakRotator", InRot=h.op("NormalizedDeltaRotator", A=h.get("Yaw"), B=h.get("BakedYaw")))
    turning = h.branch(h.op("Less_DoubleDouble", A=h.op("Abs", A=pp.out(delta, "Yaw")), B=1.0))
    h.set("Off", False)
    h.set("At", h.get("BakedAt"))
    h.set("Yaw", h.get("BakedYaw"))
    # the clip (src/ducks.js: eat, swim (here the stroke) on the water, waddle ashore, else idle)
    t = join(h, [moved, away, turning, h.exec], 900)
    wet = t.op("EqualEqual_IntInt", A=t.pure(me + "GridCodeAt", result="Code", P=t.get("At")), B=2)
    gait = t.op("SelectInt", A=t.op("SelectInt", A=t.get("StrokeClip"), B=t.get("WaddleClip"), bPickA=wet), B=t.get("IdleClip"),
                bPickA=t.get("LureMoving"))
    t.set("LureWant", t.op("SelectInt", A=t.get("EatClip"), B=gait, bPickA=t.op("Greater_DoubleDouble", A=t.get("Eating"), B=0.0)))
    # the baked pose
    b = g.fork(back, 1300)
    b.set("At", b.get("BakedAt"))
    b.set("Yaw", b.get("BakedYaw"))
    # #3200: without a grid the bird keeps its baked day
    n = join(g, nogrid, 1700)
    n.set("Off", False)
    n.set("At", n.get("BakedAt"))
    n.set("Yaw", n.get("BakedYaw"))


def properties(lure, names, at, yaw):
    """The patrol's lure properties from site.riverDucks.lure."""
    grid = lure["grid"]
    return {"WaddleClip": names.index("waddle"), "LureReach": float(lure["reachCm"]), "LureHeight": float(lure["heightCm"]),
            "LureStop": float(lure["stopCm"]), "LureSwim": float(lure["swimCmPerSec"]), "LureWalk": float(lure["walkCmPerSec"]),
            "LureTurn": float(lure["turnDegrees"]), "LureTurns": [float(t) for t in lure["turns"]],
            "GridX0": float(grid["x0Cm"]), "GridY0": float(grid["y0Cm"]), "GridCell": float(grid["cellCm"]),
            "GridNX": int(grid["nx"]), "GridNY": int(grid["ny"]), "GridZ": [float(z) for z in grid["z"]],
            "GridCode": [int(c) for c in grid["code"]], "At": at, "Yaw": yaw, "BakedAt": at, "BakedYaw": yaw, "Off": False}
