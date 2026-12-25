"""#3183: a kitten and a cup on its floor (src/cat.js updateToy, main.js cat.toySource / cat.onTip), in BP_LundenIndoorCat
(build_indoor_cats.py). Not run on its own.

Every TOY_SCAN s a kitten sitting on the floor looks for a coffee cup (BP_LundenCoffee's Cups) standing upright on its
floor within CAT_FISH.reach with a clear Visibility trace: it turns to it for NOTICE s, walks there at KITTEN.run x the fish
speed to KITTEN.stop (+ 15 cm x its size) short, bats it (the PlayBat clip) and at TIP s the cup goes over on its side, rim
away from the kitten, what it held splashes (a coffee mark, the darts' splash material), with a click. Then it leaves
things alone for KITTEN.look s. A cup is "standing" while it is upright, so no state is kept: the hand sets the rotation
again when it takes or puts a cup, and then it may be knocked over again (web: tippedCups by placedAt). The hand is not
involved. Unsaved, as on the web: after a restart the cup stands upright where it was put.
"""
import unreal as u

import player_parts as pp
from hand_place import join
from build_network_peers import local_value

COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"
SPLASH = "/Game/Lunden/Nerf/M_LundenNerfSplash.M_LundenNerfSplash"  # build_nerf.py SPLASH_MATERIAL (parameter Color)
A, K = "KismetArrayLibrary:", "KismetSystemLibrary:"
TOY_SCAN, NOTICE, TIP, DONE = 0.5, 0.6, 0.7, 1.1  # s: cat.js updateToy
STOP, STOP_SIZE, LOOK_AGAIN = 12.0, 15.0, 8.0  # src/config.js KITTEN.stop and updateToy's 0.15 x size (cm), KITTEN.look (s)
CUP_R = 4.0  # cm: src/config.js CUPS.r, the lift of a cup lying on its side
FLOOR = 6.0  # cm: a cup higher or lower than this from the kitten is on a table or another floor (updateToy 0.06 m)
SPILL_AHEAD, SPILL_HALF, SPILL_MAX = 12.0, 4.5, 8  # cm ahead of the cup, half of the web's 0.09 m mark; marks kept (*guess*)
COFFEE_COLOR = (0x1b, 0x0f, 0x08)  # src/config.js COFFEE.color
FUNCTIONS = ("ToyReady", "ToyFind", "KnockOver", "ToyDone", "ToyStep")


def variables(actor, decal):
    return {"ToyPhase": pp.INT, "ToyT": pp.REAL, "ToyScanT": pp.REAL, "ToyCup": actor, "ToyFound": pp.BOOL, "ToyBest": pp.REAL,
            "ToyFigure": pp.INT, "Tips": pp.INT, "Spills": pp.array(decal)}


def linear(rgb):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return "(R=%.5f,G=%.5f,B=%.5f,A=1)" % tuple(channel(v) for v in rgb)


def functions(bp, me, h):
    """h: build_indoor_cats.py's own helpers and clip numbers (split, both, op, figure_actor, figure_location, face_yaw, ...)."""
    op, both, split = h["op"], h["both"], h["split"]
    figure_location, figure_actor, face_yaw = h["figure_location"], h["figure_actor"], h["face_yaw"]
    coffee_class = u.load_class(None, pp.class_path(COFFEE))
    if not coffee_class:
        raise RuntimeError("BP_LundenCoffee is required for the kitten's cup (build_coffee.py)")
    C = pp.class_path(COFFEE)

    def coffee(g):
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=C)
        g.branch(g.pure(K + "IsValid", Object=found))
        return g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee_class)

    def flat(g, a, b):
        return op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=a, B=b))

    # ToyReady(Cup) -> Yes: standing (not carried: unattached; not broken: it has collision; upright) on the kitten's floor
    g, p = pp.function(bp, "ToyReady", [("Cup", h["ACTOR"])], [("Yes", pp.BOOL)])
    cup = p["Cup"]
    g.fork(g.branch(g.pure(K + "IsValid", Object=cup)), 400).ret(Yes=False)
    turn = g.pure("Actor:K2_GetActorRotation", target=cup)
    broken = g.node_of("KismetMathLibrary:BreakRotator", InRot=turn)
    _, _, z = split(g, g.pure("Actor:K2_GetActorLocation", target=cup))
    _, _, hz = split(g, figure_location(g))
    ready = both(g, g.pure("Actor:GetActorEnableCollision", target=cup),
                 op(g, "Not_PreBool", A=g.pure(K + "IsValid", Object=g.pure("Actor:GetAttachParentActor", target=cup))),
                 op(g, "Less_DoubleDouble", A=op(g, "Abs", A=pp.out(broken, "Pitch")), B=10.0),
                 op(g, "Less_DoubleDouble", A=op(g, "Abs", A=pp.out(broken, "Roll")), B=10.0),
                 op(g, "LessEqual_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z, B=hz)), B=FLOOR))
    g.ret(Yes=ready)

    # ToyFind(): the nearest standing cup within reach in the open -> ToyFound, ToyCup
    g, _ = pp.function(bp, "ToyFind")
    g.set("ToyFound", False)
    g.set("ToyBest", g.get("FishReachCm"))
    cof = coffee(g)
    cup, _, _ = g.loop(g.get("Cups", C, cof))
    state = g.node_of(me + "ToyReady", Cup=cup)
    g.branch(pp.out(state, "Yes"))
    at = g.pure("Actor:K2_GetActorLocation", target=cup)
    g.branch(op(g, "Less_DoubleDouble", A=flat(g, at, figure_location(g)), B=g.get("ToyBest")))
    lift = op(g, "MakeVector", X=0.0, Y=0.0, Z=6.0)
    ignored = g.named("Utilities|Array|MakeArray")
    pp.link(g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    trace = g.run(K + "LineTraceSingle", Start=op(g, "Add_VectorVector", A=figure_location(g), B=lift),
                  End=op(g, "Add_VectorVector", A=at, B=lift), TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                  ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    # (the cup's own grab box is the first thing such a ray meets: a hit this near the cup is the cup)
    g.branch(op(g, "BooleanOR", A=op(g, "Not_PreBool", A=pp.out(trace, "ReturnValue")),
                B=op(g, "GreaterEqual_DoubleDouble", A=pp.out(hit, "Distance"),
                     B=op(g, "Subtract_DoubleDouble", A=flat(g, at, figure_location(g)), B=25.0))))
    g.set("ToyBest", flat(g, at, figure_location(g)))
    g.set("ToyCup", cup)
    g.set("ToyFound", True)

    # KnockOver(Cup): main.js cat.onTip
    g, p = pp.function(bp, "KnockOver", [("Cup", h["ACTOR"])])
    cup = p["Cup"]
    g.set("Tips", op(g, "Add_IntInt", A=g.get("Tips"), B=1))
    base = local_value(g, "CupBase", pp.VEC, g.pure("Actor:K2_GetActorLocation", target=cup))
    yaw = local_value(g, "AwayYaw", pp.REAL, face_yaw(g, figure_location(g), base))
    cof = coffee(g)
    index = local_value(g, "At", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("Cups", C, cof), ItemToFind=cup))
    full = local_value(g, "Full", pp.BOOL, op(g, "Greater_DoubleDouble", A=g.item(g.get("CupAmounts", C, cof), index), B=0.01))
    for name in ("CupAmounts", "CupMilk", "CupHeat"):
        g.run(A + "Array_Set", TargetArray=g.get(name, C, cof), Index=index, Item=0.0, bSizeToFit=False)
    g.run(C + ":ShowCup", target=cof, Index=index)
    g.run(C + ":SaveCoffee", target=cof)
    g.run("Actor:K2_SetActorLocationAndRotation", target=cup,
          NewLocation=op(g, "Add_VectorVector", A=base, B=op(g, "MakeVector", X=0.0, Y=0.0, Z=CUP_R)),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=-90.0, Yaw=yaw), bSweep=False, bTeleport=True)
    g.run(C + ":Sound", target=cof, Sound=g.get("ClickSound", C, cof), Label="tip", At=base)
    g.branch(full)
    ahead = op(g, "GetForwardVector", InRot=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw))
    spot = local_value(g, "Spill", pp.VEC, op(g, "Add_VectorVector", A=base, B=op(g, "Multiply_VectorFloat", A=ahead, B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=SPILL_AHEAD))))  # #3311 (#3208)
    tint = local_value(g, "Tint", h["BP"].get_object_reference_type(u.MaterialInstanceDynamic.static_class()),
                       g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=SPLASH))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=tint, ParameterName="Color", Value=linear(COFFEE_COLOR))
    room = g.branch(op(g, "GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Spills")), B=SPILL_MAX))
    oldest = g.item(g.get("Spills"), 0)
    g.branch(g.pure(K + "IsValid", Object=oldest))
    g.run("ActorComponent:K2_DestroyComponent", target=oldest)
    g.run(A + "Array_Remove", TargetArray=g.get("Spills"), IndexToRemove=0)
    join(g, room)
    mark = g.node_of("GameplayStatics:SpawnDecalAtLocation", DecalMaterial=tint,
                     DecalSize=op(g, "MakeVector", X=3.0, Y=SPILL_HALF, Z=SPILL_HALF), Location=spot,
                     Rotation=op(g, "MakeRotator", Roll=op(g, "RandomFloatInRange", Min=0.0, Max=360.0), Pitch=-90.0, Yaw=0.0), LifeSpan=0)
    g.run(A + "Array_Add", TargetArray=g.get("Spills"), NewItem=pp.out(mark, "ReturnValue"))

    g, _ = pp.function(bp, "ToyDone")
    g.set("ToyPhase", 0)
    g.set("ToyScanT", LOOK_AGAIN)
    g.set("Block", -1)  # (the sitting blocks start over)

    # ToyStep(Dt) -> Busy
    g, p = pp.function(bp, "ToyStep", [("Dt", pp.REAL)], [("Busy", pp.BOOL)])
    same = g.branch(op(g, "NotEqual_IntInt", A=g.get("Figure"), B=g.get("ToyFigure")))
    g.set("ToyFigure", g.get("Figure"))
    g.set("ToyPhase", 0)
    g.set("ToyScanT", 0.0)
    join(g, same)
    other = g.branch(both(g, g.get("IsKitten"), op(g, "EqualEqual_IntInt", A=g.get("On"), B=0)))
    idle = g.branch(op(g, "Greater_IntInt", A=g.get("ToyPhase"), B=0))
    g.set("ToyT", op(g, "Add_DoubleDouble", A=g.get("ToyT"), B=p["Dt"]))
    g.set("Ignored", 0.0)
    # 4: tipped, the swipe ends
    going = g.branch(op(g, "EqualEqual_IntInt", A=g.get("ToyPhase"), B=4))
    ending = g.branch(op(g, "Greater_DoubleDouble", A=g.get("ToyT"), B=DONE - TIP))
    g.run(me + "ToyDone")
    g.ret(Busy=True)
    g.fork(ending, 300).ret(Busy=True)
    g = g.fork(going, 600)
    state = g.node_of(me + "ToyReady", Cup=g.get("ToyCup"))
    taken = g.branch(pp.out(state, "Yes"))
    # 1: notice
    walking = g.branch(op(g, "EqualEqual_IntInt", A=g.get("ToyPhase"), B=1))
    g.run(me + "PlayClip", Index=h["LOOK"])
    g.run(me + "FishTurn", Towards=g.pure("Actor:K2_GetActorLocation", target=g.get("ToyCup")), Dt=p["Dt"])
    waits = [g.branch(op(g, "Greater_DoubleDouble", A=g.get("ToyT"), B=NOTICE))]
    g.set("ToyPhase", 2)
    g.set("ToyT", 0.0)
    g.ret(Busy=True)
    # 2: walk to it
    w = g.fork(walking, 900)
    batting = w.branch(op(w, "EqualEqual_IntInt", A=w.get("ToyPhase"), B=2))
    w.run(me + "PlayClip", Index=h["WALK"])
    stop = op(w, "Add_DoubleDouble", A=STOP, B=op(w, "Multiply_DoubleDouble", A=STOP_SIZE, B=w.item(w.get("FigureSize"), w.get("Figure"))))
    stop = local_value(w, "Short", pp.REAL, stop)
    goal = local_value(w, "Goal", pp.VEC, w.pure("Actor:K2_GetActorLocation", target=w.get("ToyCup")))
    hx, hy, _ = split(w, figure_location(w))
    ax, ay, _ = split(w, goal)
    way = local_value(w, "Way", pp.VEC, op(w, "MakeVector", X=op(w, "Subtract_DoubleDouble", A=ax, B=hx),
                                             Y=op(w, "Subtract_DoubleDouble", A=ay, B=hy), Z=0.0))
    speed = op(w, "Multiply_DoubleDouble", A=w.get("FishSpeedCm"), B=w.get("KittenRun"))
    go = local_value(w, "Go", pp.REAL, op(w, "FMin", A=op(w, "Multiply_DoubleDouble", A=speed, B=p["Dt"]),
                                          B=op(w, "FMax", A=0.0, B=op(w, "Subtract_DoubleDouble", A=op(w, "VSizeXY", A=way), B=stop))))
    left = local_value(w, "Left", pp.REAL, op(w, "Subtract_DoubleDouble", A=op(w, "Subtract_DoubleDouble", A=op(w, "VSizeXY", A=way), B=go), B=stop))
    step = op(w, "Multiply_VectorFloat", A=w.pure("KismetMathLibrary:Normal", A=way, Tolerance=0.0001), B=go)
    w.run("Actor:K2_SetActorLocationAndRotation", figure_actor(w), NewLocation=op(w, "Add_VectorVector", A=figure_location(w), B=step),
          NewRotation=op(w, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=face_yaw(w, figure_location(w), goal)), bSweep=False, bTeleport=True)
    waits.append(w.branch(op(w, "Less_DoubleDouble", A=left, B=1.0)))
    w.set("ToyPhase", 3)
    w.set("ToyT", 0.0)
    w.run(me + "PlayClip", Index=h["BAT"])
    w.ret(Busy=True)
    # 3: the paw swipes; at TIP the cup goes over
    b = w.fork(batting, 1200)
    waits.append(b.branch(op(b, "Greater_DoubleDouble", A=b.get("ToyT"), B=TIP)))
    b.run(me + "KnockOver", Cup=b.get("ToyCup"))
    b.set("ToyPhase", 4)
    b.set("ToyT", 0.0)
    b.ret(Busy=True)
    for k, pin in enumerate(waits):
        g.fork(pin, 1500 + 120 * k).ret(Busy=True)
    # taken away first
    t = g.fork(taken, 2000)
    t.run(me + "ToyDone")
    t.ret(Busy=False)
    # idle: every TOY_SCAN s
    i = g.fork(idle, 2200)
    i.set("ToyScanT", op(i, "Subtract_DoubleDouble", A=i.get("ToyScanT"), B=p["Dt"]))
    scan = i.branch(op(i, "LessEqual_DoubleDouble", A=i.get("ToyScanT"), B=0.0))
    i.set("ToyScanT", TOY_SCAN)
    i.run(me + "ToyFind")
    none = i.branch(i.get("ToyFound"))
    for name, value in (("ToyPhase", 1), ("ToyT", 0.0), ("PlayT", 0.0), ("Ignored", 0.0)):
        i.set(name, value)
    i.ret(Busy=True)
    i.fork(scan, 2500).ret(Busy=False)
    i.fork(none, 2700).ret(Busy=False)
    # not a kitten on the floor
    n = g.fork(other, 3000)
    n.set("ToyPhase", 0)
    n.ret(Busy=False)
