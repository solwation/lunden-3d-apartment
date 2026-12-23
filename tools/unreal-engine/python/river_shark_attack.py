"""#2965: the swimmer's own attacking shark (the web's #1947: src/sharkattack.js attackStep, src/sharkhunt.js SharkHunt,
src/main.js onWarn / onGone / onBite), installed into BP_LundenRiverSwim by river_swim.py after river_shark_bite.py.

The web: while somebody swims (player.swim, not climbing out) there is a chance per second of 1 - exp(-dt perMinute / 60),
never in the first `calm` s of a swim, for `again` s after an attack, nor while the weekly shark is in the river (`blocked`).
The shark surfaces on the centre line `speed` x `warn` m up or down the river (three quarters of it near the river's ends, the
other way when neither fits), the badge says "En haj! Simma i land!", and it makes for the swimmer at `speed` m/s, its fin
rising over `rise` s; within `bite` m of a swimmer it bites (the weekly shark's bite: splash, chew, death, wake). A swimmer who
gets out of the water is safe: it goes on to where they left it (stopping `bite` m short), waits `linger` s and gives up
("Hajen gav upp – du klarade dig"). After a bite or giving up it sinks over `sink` s, gliding on at 0.4 x speed.
Unreal (AttackStep every tick, after SharkBite):
- The shark lives in the river's own frame (S m along the centre line of site.riverFish.shark.river, D m across it, as
  RiverAt in river_shark.py) and moves towards the swimmer's place in that frame, kept `edgeM` off the bank: the web's
  straight line with its "round a bend along the channel" fallback becomes one rule (it never crosses a bank).
- The meshes are a second set of the weekly shark's (fin, body under the water, wake: StaticMeshActors placed by
  place_parts, hidden in game while no attack is on), drawn as BP_LundenRiverShark draws its own (no rings).
- `blocked`: the weekly shark's controller (river_shark.py PlaceTarget) is placed at its fin, i.e. it swims with its fin
  more than half up (the web blocks for the whole window).
- AttackOn is false while the editor runs automation tests (`Automation RunTests` on the command line), so the other swim
  tests are not bitten by chance; test_river_shark turns it on with AttackTest (the web's `&shark=attack` rates).
Numbers and words from shark-contract.json (`attack`, `texts.warn`, `texts.given`).
Not ported: the harpoon's hit on it (#1953), the badge's emoji.
"""

import unreal as u

import player_parts as pp
import river_fish
import river_shark

FUNCTIONS = ("RiverAt", "AttackBegin", "AttackProject", "AttackPlace", "AttackHide", "AttackDraw", "AttackIdle", "AttackLeave",
             "AttackWarn", "AttackStep")
BODY = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
AWAY_Z = river_shark.TARGET_AWAY[2] / 2  # the weekly shark's controller is below this while it cannot bite (river_shark.py)
HUNTER_TAG = "river-shark:hunter"
FIN_TAG = "river-shark:hunter-fin"  # the bestiary's fish:shark watch row (build_bestiary.py)


def variables():
    v = {name: pp.REAL for name in ("AttackSwum", "AttackCool", "AttackT", "AttackLost", "AttackShow", "AttackS", "AttackD",
                                    "AttackTargetS", "AttackTargetD", "AttackDirS", "AttackDirD", "AttackHeading", "AttackSpeed",
                                    "AttackDist", "AttackDS", "AttackDD", "AttackL", "AttackStepM", "AttackRoll", "AttackSign",
                                    "AttackSpawnS", "ProjBest", "ProjS", "ProjD", "ProjT",
                                    "WaterZero", "FallCm", "AttackEdge", "FinHeight", "FinSink", "BodyTop", "BodyAhead", "WakeFull",
                                    "SwayRadians", "SwayRate")}
    v.update({"AttackOn": pp.BOOL, "AttackTest": pp.BOOL, "AttackPhase": pp.INT, "AttackStarts": pp.INT, "AttackBites": pp.INT,
              "AttackGiven": pp.INT, "AttackPos": pp.VEC, "AttackTargetPos": pp.VEC, "AttackOld": pp.VEC, "AttackFound": pp.BOOL,
              "AttackFin": BODY, "AttackBody": BODY, "AttackWake": BODY,
              "RiverS": pp.array(pp.REAL), "RiverPoints": pp.array(pp.VEC), "RiverNormals": pp.array(pp.VEC),
              "RiverHalf": pp.array(pp.REAL), "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL})
    return v


EDITABLE = ("AttackOn", "AttackTest", "AttackPhase", "AttackStarts", "AttackBites", "AttackGiven", "AttackCool", "AttackSwum",
            "AttackShow", "AttackS", "AttackD", "AttackPos", "AttackDist", "AttackSpeed", "AttackHeading", "AttackFin", "AttackBody",
            "AttackWake", "RiverS", "RiverPoints", "RiverNormals", "RiverHalf", "WaterZero", "FallCm", "AttackEdge", "FinHeight",
            "FinSink", "BodyTop", "BodyAhead", "WakeFull", "SwayRadians", "SwayRate")


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def div(g, a, b):
    return g.op("Divide_DoubleDouble", A=a, B=b)


def rate(g, A, key):
    """The contract's number, or its debug (`&shark=attack`) value with AttackTest."""
    if key not in A["test"]:
        return A[key]
    return g.op("SelectFloat", A=float(A["test"][key]), B=float(A[key]), bPickA=g.get("AttackTest"))


def pawn_at(g):
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    return g.pure("Actor:K2_GetActorLocation", target=pawn)


def xy(g, v, axis):
    return g.op("BreakVector", InVec=v, result=axis)


def project(bp, me):
    """AttackProject(Point) -> S, D: the nearest point of the river's centre line (S m along it) and the signed distance
    across it (m, along RiverAt's normal)."""
    g, p = pp.function(bp, "AttackProject", [("Point", pp.VEC)], [("S", pp.REAL), ("D", pp.REAL)])
    point = g.op("Multiply_VectorVector", A=p["Point"], B="1,1,0")
    g.set("ProjBest", 1.0e12)
    last = g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("RiverPoints")), B=2)
    i, done = g.count(0, last)
    a = g.item(g.get("RiverPoints"), i)
    b = g.item(g.get("RiverPoints"), g.op("Add_IntInt", A=i, B=1))
    ab = g.op("Subtract_VectorVector", A=b, B=a)
    t = g.op("FClamp", Value=div(g, g.op("Dot_VectorVector", A=g.op("Subtract_VectorVector", A=point, B=a), B=ab),
                                 g.op("FMax", A=g.op("Dot_VectorVector", A=ab, B=ab), B=0.0001)), Min=0.0, Max=1.0)
    g.set("ProjT", t)
    q = g.op("Add_VectorVector", A=a, B=g.op("Multiply_VectorFloat", A=ab, B=g.get("ProjT")))
    d = g.op("Vector_Distance2D", V1=point, V2=q)
    g.branch(g.op("Less_DoubleDouble", A=d, B=g.get("ProjBest")))
    g.set("ProjBest", g.op("Vector_Distance2D", V1=point, V2=q))
    s0 = g.item(g.get("RiverS"), i)
    s1 = g.item(g.get("RiverS"), g.op("Add_IntInt", A=i, B=1))
    g.set("ProjS", add(g, s0, mul(g, sub(g, s1, s0), g.get("ProjT"))))
    n = g.op("Normal", A=g.op("VLerp", A=g.item(g.get("RiverNormals"), i), B=g.item(g.get("RiverNormals"), g.op("Add_IntInt", A=i, B=1)),
                              Alpha=g.get("ProjT")), Tolerance=0.0001)
    g.set("ProjD", div(g, g.op("Dot_VectorVector", A=g.op("Subtract_VectorVector", A=point, B=q), B=n), 100.0))
    e = g.fork(done, 700)
    e.ret(S=e.get("ProjS"), D=e.get("ProjD"))


def place_fn(bp, me):
    """AttackPlace(S, D) -> Where (cm, Z the water line there, as river_shark.py Base), Room (m: the half width less edgeM)."""
    g, p = pp.function(bp, "AttackPlace", [("S", pp.REAL), ("D", pp.REAL)], [("Where", pp.VEC), ("Room", pp.REAL)])
    node = g.node_of(me + "RiverAt", S=p["S"])
    water = sub(g, g.get("WaterZero"), mul(g, p["S"], g.get("FallCm")))
    where = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=pp.out(node, "Point"),
                                            B=g.op("Multiply_VectorFloat", A=pp.out(node, "Normal"), B=mul(g, p["D"], 100.0))),
                 B=g.op("MakeVector", X=0.0, Y=0.0, Z=water))
    g.ret(Where=where, Room=g.op("FMax", A=sub(g, pp.out(node, "Half"), g.get("AttackEdge")), B=0.0))


def hidden(g, name, hide):
    g.run("Actor:SetActorHiddenInGame", target=g.pure("ActorComponent:GetOwner", target=g.get(name)), bNewHidden=hide)


def draw(bp):
    g, _ = pp.function(bp, "AttackHide")
    for name in ("AttackFin", "AttackBody", "AttackWake"):
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get(name)))
        hidden(g, name, True)

    # AttackDraw: the fin, the body under it and the wake, as river_shark.py StepSwim (no rings)
    g, _ = pp.function(bp, "AttackDraw")
    for name in ("AttackFin", "AttackBody", "AttackWake"):
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get(name)))
    o = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("AttackPos"))
    water = pp.out(o, "Z")
    drop = add(g, g.get("FinSink"), mul(g, g.get("FinHeight"), sub(g, 1.0, g.get("AttackShow"))))
    base = g.op("MakeVector", X=pp.out(o, "X"), Y=pp.out(o, "Y"), Z=sub(g, water, drop))
    yaw = sub(g, g.get("AttackHeading"), 90.0)  # (the web's nose, +z, is the meshes' local +Y)
    sway = g.op("RadiansToDegrees", A=mul(g, g.get("SwayRadians"), g.op("Sin", A=mul(g, g.get("AttackT"), g.get("SwayRate")))))
    river_shark.place(g, g.get("AttackFin"), base, add(g, yaw, sway))
    rad = g.op("DegreesToRadians", A=g.get("AttackHeading"))
    back = g.op("MakeVector", X=mul(g, g.op("Cos", A=rad), g.get("BodyAhead")), Y=mul(g, g.op("Sin", A=rad), g.get("BodyAhead")),
                Z=g.get("BodyTop"))
    river_shark.place(g, g.get("AttackBody"), g.op("Subtract_VectorVector", A=base, B=back), yaw)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("AttackBody"), DataIndex=0, Value=water)
    river_shark.place(g, g.get("AttackWake"), g.op("MakeVector", X=pp.out(o, "X"), Y=pp.out(o, "Y"), Z=add(g, water, 2.0)), yaw)
    stretch = add(g, 0.4, g.op("FMin", A=div(g, g.get("AttackSpeed"), g.get("WakeFull")), B=1.0))
    g.run("SceneComponent:SetWorldScale3D", g.get("AttackWake"), NewScale=g.op("MakeVector", X=1.0, Y=stretch, Z=1.0))
    for name in ("AttackFin", "AttackBody", "AttackWake"):
        hidden(g, name, False)


def idle(bp, me, A, texts):
    """AttackIdle(Delta, Swimming): attackStep's 'idle' branch: the pause, the swum time, the chance, the place it surfaces."""
    g, p = pp.function(bp, "AttackIdle", [("Delta", pp.REAL), ("Swimming", pp.BOOL)])
    g.set("AttackCool", g.op("FMax", A=0.0, B=sub(g, g.get("AttackCool"), p["Delta"])))
    dry = g.branch(p["Swimming"])
    g.fork(dry, g.y + 300).set("AttackSwum", 0.0)
    g.set("AttackSwum", add(g, g.get("AttackSwum"), p["Delta"]))
    g.branch(g.get("AttackOn"))
    g.run(me + "FindShark")
    shark_up = g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Shark")),
                    B=g.op("Greater_DoubleDouble", A=xy(g, g.pure("Actor:K2_GetActorLocation", target=g.get("Shark")), "Z"), B=AWAY_Z))
    g.branch(g.op("Not_PreBool", A=shark_up))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("AttackCool"), B=0.0))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("AttackSwum"), B=rate(g, A, "calm")))
    g.set("AttackRoll", g.op("RandomFloat"))
    chance = sub(g, 1.0, g.op("Exp", A=div(g, mul(g, mul(g, p["Delta"], -1.0), rate(g, A, "perMinute")), 60.0)))
    g.branch(g.op("Less_DoubleDouble", A=g.get("AttackRoll"), B=chance))
    g.set("AttackSign", g.op("SelectFloat", A=1.0, B=-1.0, bPickA=g.op("Less_DoubleDouble", A=g.op("RandomFloat"), B=0.5)))
    here = g.node_of(me + "AttackProject", Point=pawn_at(g))
    g.set("AttackTargetS", pp.out(here, "S"))
    g.set("AttackTargetD", pp.out(here, "D"))
    g.set("AttackTargetPos", pawn_at(g))
    # sharkhunt.js spawn(sign) ?? spawn(-sign): k = 1, then 0.75, on the river's path
    first = g.item(g.get("RiverS"), 0)
    end = g.item(g.get("RiverS"), g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("RiverS")), B=1))
    reach = A["speed"] * A["warn"]
    tries = []
    for sign, k in ((1, 1), (1, 0.75), (-1, 1), (-1, 0.75)):
        s = add(g, g.get("AttackTargetS"), mul(g, g.get("AttackSign"), reach * k * sign))
        tries.append((s, g.op("InRange_FloatFloat", Value=s, Min=first, Max=end, InclusiveMin=True, InclusiveMax=True)))
    g.set("AttackFound", False)
    for s, ok in reversed(tries):
        g.set("AttackSpawnS", g.op("SelectFloat", A=s, B=g.get("AttackSpawnS"), bPickA=ok))
        g.set("AttackFound", g.op("BooleanOR", A=ok, B=g.get("AttackFound")))
    g.branch(g.get("AttackFound"))
    for name, value in (("AttackPhase", 1), ("AttackT", 0.0), ("AttackLost", 0.0), ("AttackShow", 0.0), ("AttackSpeed", 0.0),
                        ("AttackD", 0.0)):
        g.set(name, value)
    g.set("AttackS", g.get("AttackSpawnS"))
    spot = g.node_of(me + "AttackPlace", S=g.get("AttackS"), D=0.0)
    g.set("AttackPos", pp.out(spot, "Where"))
    to = g.op("Subtract_VectorVector", A=g.get("AttackTargetPos"), B=g.get("AttackPos"))
    g.set("AttackHeading", g.op("RadiansToDegrees", A=g.op("Atan2", Y=xy(g, to, "Y"), X=xy(g, to, "X"))))
    g.set("AttackStarts", g.op("Add_IntInt", A=g.get("AttackStarts"), B=1))
    g.run(me + "Say", Text=texts["warn"])


def leave(bp, me, A):
    """AttackLeave(Delta): sinking, gliding on the way it was heading at 0.4 x speed while there is water."""
    g, p = pp.function(bp, "AttackLeave", [("Delta", pp.REAL)])
    g.set("AttackShow", sub(g, g.get("AttackShow"), div(g, p["Delta"], A["sink"])))
    glide = A["speed"] * A["leaveShare"]
    ns = add(g, g.get("AttackS"), mul(g, g.get("AttackDirS"), mul(g, p["Delta"], glide)))
    nd = add(g, g.get("AttackD"), mul(g, g.get("AttackDirD"), mul(g, p["Delta"], glide)))
    g.set("AttackDS", ns)
    g.set("AttackDD", nd)
    there = g.node_of(me + "AttackPlace", S=g.get("AttackDS"), D=g.get("AttackDD"))
    inside = g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=g.get("AttackDD")), B=pp.out(there, "Room"))
    g.set("AttackS", g.op("SelectFloat", A=g.get("AttackDS"), B=g.get("AttackS"), bPickA=inside))
    g.set("AttackD", g.op("SelectFloat", A=g.get("AttackDD"), B=g.get("AttackD"), bPickA=inside))
    g.set("AttackSpeed", g.op("SelectFloat", A=glide, B=0.0, bPickA=inside))
    spot = g.node_of(me + "AttackPlace", S=g.get("AttackS"), D=g.get("AttackD"))
    g.set("AttackPos", pp.out(spot, "Where"))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("AttackShow"), B=0.0))
    g.set("AttackShow", 0.0)
    g.set("AttackPhase", 0)
    g.set("AttackSwum", 0.0)


def warn(bp, me, A, texts):
    """AttackWarn(Delta, Swimming): attackStep's 'warn' branch: on its way to the swimmer, the bite, giving up."""
    g, p = pp.function(bp, "AttackWarn", [("Delta", pp.REAL), ("Swimming", pp.BOOL)])
    g.set("AttackShow", g.op("FMin", A=1.0, B=add(g, g.get("AttackShow"), div(g, p["Delta"], A["rise"]))))
    g.set("AttackLost", g.op("SelectFloat", A=0.0, B=add(g, g.get("AttackLost"), p["Delta"]), bPickA=p["Swimming"]))
    g.set("AttackTargetPos", g.op("SelectVector", A=pawn_at(g), B=g.get("AttackTargetPos"), bPickA=p["Swimming"]))
    target = g.node_of(me + "AttackProject", Point=g.get("AttackTargetPos"))
    g.set("AttackTargetS", pp.out(target, "S"))
    g.set("AttackTargetD", pp.out(target, "D"))
    g.set("AttackDist", div(g, g.op("Vector_Distance2D", V1=g.get("AttackPos"), V2=g.get("AttackTargetPos")), 100.0))
    # the bite
    on = g.branch(g.op("BooleanAND", A=p["Swimming"], B=g.op("LessEqual_DoubleDouble", A=g.get("AttackDist"), B=A["bite"])))
    g.set("AttackPhase", 2)
    g.set("AttackCool", rate(g, A, "again"))
    g.set("AttackBites", g.op("Add_IntInt", A=g.get("AttackBites"), B=1))
    g.run(me + "SharkBiteNow")
    # giving up: the prey stayed on land
    g = g.fork(on, 700)
    on = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("AttackLost"), B=A["linger"]))
    g.set("AttackPhase", 2)
    g.set("AttackCool", rate(g, A, "again"))
    g.set("AttackGiven", g.op("Add_IntInt", A=g.get("AttackGiven"), B=1))
    g.run(me + "Say", Text=texts["given"])
    # on its way, in the river's frame (it stops short of where the prey went ashore)
    g = g.fork(on, 1400)
    short = g.op("SelectFloat", A=0.0, B=A["bite"], bPickA=p["Swimming"])
    g.set("AttackStepM", g.op("FMin", A=mul(g, A["speed"], p["Delta"]), B=g.op("FMax", A=0.0, B=sub(g, g.get("AttackDist"), short))))
    g.set("AttackDS", sub(g, g.get("AttackTargetS"), g.get("AttackS")))
    g.set("AttackDD", sub(g, g.get("AttackTargetD"), g.get("AttackD")))
    g.set("AttackL", g.op("Sqrt", A=add(g, mul(g, g.get("AttackDS"), g.get("AttackDS")), mul(g, g.get("AttackDD"), g.get("AttackDD")))))
    g.set("AttackOld", g.get("AttackPos"))
    still = g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("AttackStepM"), B=1e-6),
                          B=g.op("Greater_DoubleDouble", A=g.get("AttackL"), B=1e-6)))
    g.fork(still, g.y + 300).set("AttackSpeed", 0.0)
    g.set("AttackDirS", div(g, g.get("AttackDS"), g.get("AttackL")))
    g.set("AttackDirD", div(g, g.get("AttackDD"), g.get("AttackL")))
    g.set("AttackS", add(g, g.get("AttackS"), mul(g, g.get("AttackDirS"), g.get("AttackStepM"))))
    room = g.node_of(me + "AttackPlace", S=g.get("AttackS"), D=0.0)
    g.set("AttackD", g.op("FClamp", Value=add(g, g.get("AttackD"), mul(g, g.get("AttackDirD"), g.get("AttackStepM"))),
                          Min=mul(g, pp.out(room, "Room"), -1.0), Max=pp.out(room, "Room")))
    spot = g.node_of(me + "AttackPlace", S=g.get("AttackS"), D=g.get("AttackD"))
    g.set("AttackPos", pp.out(spot, "Where"))
    moved = div(g, g.op("Vector_Distance2D", V1=g.get("AttackOld"), V2=g.get("AttackPos")), 100.0)
    g.set("AttackSpeed", div(g, moved, g.op("FMax", A=p["Delta"], B=1e-4)))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("AttackSpeed"), B=1e-3))
    way = g.op("Subtract_VectorVector", A=g.get("AttackPos"), B=g.get("AttackOld"))
    to = g.op("RadiansToDegrees", A=g.op("Atan2", Y=xy(g, way, "Y"), X=xy(g, way, "X")))
    turn = g.op("NormalizeAxis", Angle=sub(g, to, g.get("AttackHeading")))
    g.set("AttackHeading", add(g, g.get("AttackHeading"), mul(g, turn, g.op("FMin", A=1.0, B=mul(g, p["Delta"], A["turn"])))))


def install(bp, me, C):
    """After river_shark_bite.install (SharkBiteNow, FindShark) and Say. The event graph calls AttackStep every tick."""
    A, texts = C["attack"], C["texts"]
    river_shark.river_at(bp)
    draw(bp)
    g, _ = pp.function(bp, "AttackBegin")
    line = g.pure("KismetSystemLibrary:GetCommandLine")
    g.set("AttackOn", g.op("Not_PreBool", A=g.pure("KismetStringLibrary:Contains", SearchIn=line, Substring="Automation RunTests",
                                                   bUseCase=False, bSearchFromEnd=False)))
    g.set("AttackPhase", 0)
    g.run(me + "AttackHide")
    project(bp, me)
    place_fn(bp, me)
    idle(bp, me, A, texts)
    leave(bp, me, A)
    warn(bp, me, A, texts)
    g, p = pp.function(bp, "AttackStep", [("Delta", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("RiverS")), B=1))
    swimming = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("Phase"), B=1), B=g.op("Not_PreBool", A=g.get("SharkBitten")))
    busy = g.branch(g.op("EqualEqual_IntInt", A=g.get("AttackPhase"), B=0))
    g.run(me + "AttackIdle", Delta=p["Delta"], Swimming=swimming)
    g.branch(g.op("NotEqual_IntInt", A=g.get("AttackPhase"), B=0))  # (it surfaced just now)
    g.run(me + "AttackDraw")
    g = g.fork(busy, 400)
    g.set("AttackT", add(g, g.get("AttackT"), p["Delta"]))
    warning = g.branch(g.op("EqualEqual_IntInt", A=g.get("AttackPhase"), B=2))
    g.run(me + "AttackLeave", Delta=p["Delta"])
    hide = g.branch(g.op("NotEqual_IntInt", A=g.get("AttackPhase"), B=0))
    g.run(me + "AttackDraw")
    g.fork(hide, g.y + 300).run(me + "AttackHide")
    g = g.fork(warning, 800)
    swimming = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("Phase"), B=1), B=g.op("Not_PreBool", A=g.get("SharkBitten")))
    g.run(me + "AttackWarn", Delta=p["Delta"], Swimming=swimming)
    g.run(me + "AttackDraw")


def defaults(fish):
    """The station's river and mesh numbers, from site.riverFish.shark (the weekly shark's own)."""
    spec = (fish or {}).get("shark")
    if not spec:
        return {}
    r = spec["river"]
    return {"RiverS": [float(v) for v in r["s"]], "RiverPoints": [u.Vector(x, y, 0) for x, y in r["cm"]],
            "RiverNormals": [u.Vector(x, y, 0) for x, y in r["normal"]], "RiverHalf": [float(v) for v in r["halfWidthM"]],
            "WaterZero": float(r["waterAtZeroCm"]), "FallCm": float(r["fallPerM"]) * 100.0, "AttackEdge": float(spec["edgeM"]),
            "FinHeight": float(spec["finHeightCm"]), "FinSink": float(spec["finSinkCm"]), "BodyTop": float(spec["bodyTopCm"]),
            "BodyAhead": float(spec["bodyAheadCm"]), "WakeFull": float(spec["wake"]["speedFull"]),
            "SwayRadians": float(spec["sway"][0]), "SwayRate": float(spec["sway"][1])}


def place_parts(spawner, fish):
    """The attacking shark's fin, body and wake: StaticMeshActors with the weekly shark's meshes, hidden in game."""
    spec = (fish or {}).get("shark")
    if not spec:
        return {}
    n, draw_cm = spec["nodes"], float(spec["drawDistanceCm"])
    meshes = river_fish.meshes_in("/Game/Lunden/Generated/" + river_fish.ZONE, [n["fin"], n["body"], n["wake"]])
    out = {}
    for key, prop in (("fin", "AttackFin"), ("body", "AttackBody"), ("wake", "AttackWake")):
        comp = river_shark.part(spawner, meshes[n[key]], f"Attacking shark {key}", FIN_TAG if key == "fin" else f"{HUNTER_TAG}:{key}", draw_cm)
        comp.set_visibility(True)
        actor = comp.get_owner()
        actor.tags = [u.Name(HUNTER_TAG), u.Name(FIN_TAG if key == "fin" else f"{HUNTER_TAG}:{key}")]
        actor.set_actor_hidden_in_game(True)
        out[prop] = comp
    return out
