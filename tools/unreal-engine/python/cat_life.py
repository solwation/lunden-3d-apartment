"""#3192: the indoor cat's ears towards what it hears and its tail's spring (src/catlife.js TailMotion, earYaw; src/cat.js
live, hear, onOpen), on top of the clips, which keep playing in single-node mode.

Each cat zone has a post-process AnimBlueprint (ABP_LundenCatLife_<zone>, generated), which BeginPlay puts on the placed
figure's component (SetOverridePostProcessAnimBP, from the controller's LifeAnims; #3357): it reads BP_LundenIndoorCat through the figure actor's owner (BeginPlay makes the
controller own every figure) and, on the figure being shown only (LifeOn and LifeActor), turns
  - each ear in its bone space about the axis the web's ear.rotation.y turns about (the Euler XYZ y after the ear's rest
    z tilt: Rz(s * rot[2])^-1 y), by the controller's EarRotL / EarRotR;
  - each tail ring (one rigid bone per ring, all children of the rig root) and the tip in component space: the web bends
    the tail in its shader about the tail's root (catfur.js bendPoint: Ry(yaw w) then Rx(lift w), w = u^BEND_POW), so a
    ring turns by TailRot[j] and moves by TailMove[j] = R (q - p) - (q - p), q its clip position and p ring 0 (u = 0, never
    moved). The ring bones have no parent but the root, so the controller reads the shown pose (GetSocketTransform) and
    takes away the move it gave last time to get q; a stale pose (off screen) converges, as |R - I| < 1.

LifeStep(Dt) on the controller, every tick:
  - the mood (catlife moodOf as src/cat.js behave picks it): asleep, happy (carried, petted, tail up), cross (running off
    hurt), alert (a fish finger or a cup), play (a kitten's game), else calm;
  - the ears: Hear(At) (a door opening, the visitor moving faster than ears.moving within ears.reach or waking it, the fish,
    the cup) is followed ears.hold s; its angle in the head bone's frame gives earYaw(rel, side), approached at
    ears.speed rad/s; asleep they rest;
  - the tail: the figure's yaw rate drives TailMotion's spring (1/60 s steps), the mood's flicks and sway (bumps as
    catlife.js, drawn per window instead of hashed: the same rate, length and share), the lift (alert / stalk up, cross
    down), all eased by min(1, dt x 12) and scaled by the clip's posture (src/cat.js live: x mix(mix(0.35, 0.15, wrap), 1,
    stand), the lift x stand).
Deviations: the clips already carry the calm mood's flicks and the ears' twitch (baked from the web), so the calm mood adds
only the spring and the other moods add their flicks on top of the baked calm ones; the cross mood's flat ears are not
drawn; the tail turns about the cat's up and side axes, not the tail group's own (it is turned at most 0.3 rad about up).
"""
import math

import unreal as u

import player_parts as pp

ASSETS = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
FOLDER = "/Game/Lunden/Generated/IndoorCats/Life"
TAG, VERSION = "Lunden.CatLife", "1"
DEG = 180.0 / math.pi
# the clip slots' posture (build_indoor_cats.py clip order): stand (src/cat.js `k`, 0 sitting / lying, 1 on its feet) and
# the wrap (the tail round the paws); held, hugged and petted it sits in the web's pose terms
CLIP_STAND = {"Walk": 1, "Eat": 1, "PlayPounce": 1, "PlaySpin": 1, "PlayBat": 1, "Stretch": 1, "WalkTail": 1, "StandTail": 1,
              "Stand": 1}
CLIP_WRAP = {"Wrap": 1}
MOODS = ("calm", "sleep", "alert", "stalk", "play", "cross", "happy")
CALM, SLEEP, ALERT, STALK, PLAY, CROSS, HAPPY = range(7)
EAR_L, EAR_R, HEAD, RING0 = 0, 1, 2, 3  # LifeBones per figure: the ears, the head, the rings, the tip
R, I, B, V = pp.REAL, pp.INT, pp.BOOL, pp.VEC


def variables(actor):
    return {
        # the export's life row
        "TailStiff": R, "TailDamp": R, "TailFollow": R, "TailMax": R, "TailMaxLift": R, "TailLiftUp": R, "BendPow": R,
        "MoodRate": pp.array(R), "MoodAmp": pp.array(R), "MoodLen": pp.array(R), "MoodSway": pp.array(R), "MoodHz": pp.array(R),
        "EarMax": R, "EarSpeed": R, "EarHold": R, "EarMovingCm": R, "EarReachCm": R, "EarAxisL": V, "EarAxisR": V,
        "LifeBones": pp.array(pp.NAME), "LifeStride": I, "Rings": I, "ClipStand": pp.array(R), "ClipWrap": pp.array(R),
        # state
        "LifeOn": B, "LifeActor": actor, "LifeFigure": I, "LifeT": R, "Mood": I, "EarAt": V, "HearT": R, "Hears": I,
        "EarCurL": R, "EarCurR": R, "EarRotL": pp.ROT, "EarRotR": pp.ROT, "EarRel": R, "LastEye": V, "LastYaw": R,
        "TailX": R, "TailV": R, "TailBend": R, "TailLift": R, "PostBend": R, "PostLift": R, "BendNow": R, "LiftNow": R,
        "BumpWin": I, "BumpMood": I, "BumpOn": B, "BumpStart": R, "BumpSign": R, "Phase": R, "Turn": R,
        "TailRot": pp.array(pp.ROT), "TailMove": pp.array(V), "RingQ": V, "RingD": V, "RingRot": pp.ROT, "RootP": V,
        # #3357: each figure's ABP_LundenCatLife class (the component's override is transient, so BeginPlay sets it)
        "LifeAnims": pp.array(u.BlueprintEditorLibrary.get_class_reference_type(u.AnimInstance.static_class())),
    }


def values(spec):
    """The controller's defaults from measurements.json interaction.indoorCats (`life` and each cat's `life` bones)."""
    life = spec.get("life")
    if not life or any("life" not in c for c in spec["cats"]):
        raise RuntimeError("measurements.json interaction.indoorCats has no life row: re-export with this commit (#3192)")
    t, e = life["tail"], life["ears"]
    if [m["name"] for m in t["moods"]] != list(MOODS):
        raise RuntimeError(f"export-indoor-cats.js LIFE_MOODS differ from cat_life.py MOODS {MOODS}")
    rings = len(spec["cats"][0]["life"]["tail"])
    bones = []
    for c in spec["cats"]:
        b = c["life"]
        if len(b["tail"]) != rings or len(b["ears"]) != 2:
            raise RuntimeError(f"{c['zone']}: the life bones differ in count")
        bones += [*b["ears"], b["head"], *b["tail"], b["tip"]]
    z = e["rotation"][2]
    # bone space: glTF (x, y, z) is Unreal (X, Z, Y) (a mirror, so an angle turns the other way: LifeStep negates it)
    axis = lambda s: u.Vector(math.sin(s * z), 0.0, math.cos(s * z))  # noqa: E731  Rz(s z)^-1 y
    clip_names = spec["kitten"]["clipNames"]
    return {
        "TailStiff": t["stiff"], "TailDamp": t["damp"], "TailFollow": t["follow"], "TailMax": t["max"], "TailMaxLift": t["maxLift"],
        "TailLiftUp": t["lift"], "BendPow": life["bendPow"],
        "MoodRate": [m["rate"] for m in t["moods"]], "MoodAmp": [m["amp"] for m in t["moods"]], "MoodLen": [m["len"] for m in t["moods"]],
        "MoodSway": [m["sway"] for m in t["moods"]], "MoodHz": [m["hz"] for m in t["moods"]],
        "EarMax": e["max"], "EarSpeed": e["speed"], "EarHold": e["hold"], "EarMovingCm": e["moving"] * 100, "EarReachCm": e["reach"] * 100,
        "EarAxisL": axis(-1), "EarAxisR": axis(1),
        "LifeBones": bones, "LifeStride": rings + 4, "Rings": rings,
        "ClipStand": [float(CLIP_STAND.get(n, 0)) for n in clip_names], "ClipWrap": [float(CLIP_WRAP.get(n, 0)) for n in clip_names],
        "LifeOn": False, "LifeFigure": -1, "BumpWin": -1, "BumpMood": -1, "PostBend": 0.35, "PostLift": 0.0,
        "TailRot": [u.Rotator()] * (rings + 1), "TailMove": [u.Vector()] * (rings + 1),
    }


def functions(bp, me, h):
    """Hear(At), HearDoor(Id, IsOpen) and LifeStep(Dt) (with LifeMood, LifeEars, LifeTail, LifeRings) on the controller."""
    op, both, figure_actor = h["op"], h["both"], h["figure_actor"]

    def num(g, a, b, name):
        return op(g, name + "_DoubleDouble", A=a, B=b)

    def add(g, a, b):
        return num(g, a, b, "Add")

    def sub(g, a, b):
        return num(g, a, b, "Subtract")

    def mul(g, a, b):
        return num(g, a, b, "Multiply")

    def div(g, a, b):
        return num(g, a, b, "Divide")

    def sel(g, a, b, pick):
        return op(g, "SelectFloat", A=a, B=b, bPickA=pick)

    def approach(g, cur, to, step):
        return add(g, cur, op(g, "FClamp", Value=sub(g, to, cur), Min=mul(g, -1.0, step), Max=step))

    def figure(g):
        return g.item(g.get("Figures"), g.get("Figure"))

    def bone(g, offset):
        index = op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=g.get("Figure"), B=g.get("LifeStride")), B=offset)
        return g.item(g.get("LifeBones"), index)

    def mood_row(g, name):
        return g.item(g.get(name), g.get("Mood"))

    # Hear(At): src/cat.js hear
    g, p = pp.function(bp, "Hear", [("At", V)])
    g.set("EarAt", p["At"])
    g.set("HearT", g.get("EarHold"))
    g.set("Hears", op(g, "Add_IntInt", A=g.get("Hears"), B=1))

    # HearDoor(Id, IsOpen): src/cat.js onOpen's ears to the door (a shown cat, a door opening)
    g, p = pp.function(bp, "HearDoor", [("Id", pp.STRING), ("IsOpen", B)])
    door = g.pure(A + "Array_Find", TargetArray=g.get("DoorIds"), ItemToFind=p["Id"])
    g.branch(both(g, p["IsOpen"], g.get("Visible"), op(g, "GreaterEqual_IntInt", A=door, B=0)))
    g.run(me + "Hear", At=g.item(g.get("DoorCentres"), g.pure(A + "Array_Find", TargetArray=g.get("DoorIds"), ItemToFind=p["Id"])))

    # LifeMood: catlife moodOf as src/cat.js behave sets this.mood
    g, _ = pp.function(bp, "LifeMood")
    asleep = both(g, op(g, "Greater_IntInt", A=g.get("Rest"), B=0), op(g, "Not_PreBool", A=g.get("Waking")))
    happy = op(g, "BooleanOR", A=op(g, "BooleanOR", A=g.get("Carried"), B=op(g, "Greater_DoubleDouble", A=g.get("PetT"), B=0.0)),
               B=g.get("TailUp"))
    cross = both(g, g.get("Leaving"), g.get("HurtFlight"))
    alert = op(g, "BooleanOR", A=op(g, "Greater_IntInt", A=g.get("FishPhase"), B=0), B=op(g, "Greater_IntInt", A=g.get("ToyPhase"), B=0))
    play = op(g, "Greater_DoubleDouble", A=g.get("PlayT"), B=0.0)
    mood = op(g, "SelectInt", A=PLAY, B=CALM, bPickA=play)
    mood = op(g, "SelectInt", A=ALERT, B=mood, bPickA=alert)
    mood = op(g, "SelectInt", A=CROSS, B=mood, bPickA=cross)
    mood = op(g, "SelectInt", A=HAPPY, B=mood, bPickA=happy)
    g.set("Mood", op(g, "SelectInt", A=SLEEP, B=mood, bPickA=asleep))

    g, p = pp.function(bp, "LifeEarTurn", [("Dt", R)])
    dt = p["Dt"]
    g.set("LastEye", g.pure("Actor:K2_GetActorLocation", g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)))
    g.set("HearT", op(g, "FMax", A=sub(g, g.get("HearT"), dt), B=0.0))
    head = g.pure("SceneComponent:GetSocketTransform", target=figure(g), InSocketName=bone(g, HEAD), TransformSpace="RTS_World")
    local = g.node_of("KismetMathLibrary:BreakVector", InVec=op(g, "InverseTransformLocation", T=head, Location=g.get("EarAt")))
    g.set("EarRel", op(g, "Atan2", Y=pp.out(local, "X"), X=pp.out(local, "Y")))  # (head-local glTF x, z = Unreal X, Y)
    heard = both(g, op(g, "Greater_DoubleDouble", A=g.get("HearT"), B=0.0), op(g, "NotEqual_IntInt", A=g.get("Mood"), B=SLEEP))
    m = g.get("EarMax")
    for side, cur, rot, axis in ((-1, "EarCurL", "EarRotL", "EarAxisL"), (1, "EarCurR", "EarRotR", "EarAxisR")):
        # catlife earYaw: outwards up to max, inwards 0.35 of it
        lo = mul(g, m, -1.0) if side < 0 else mul(g, m, -0.35)
        hi = mul(g, m, 0.35) if side < 0 else m
        to = sel(g, op(g, "FClamp", Value=g.get("EarRel"), Min=lo, Max=hi), 0.0, heard)
        g.set(cur, approach(g, g.get(cur), to, mul(g, g.get("EarSpeed"), dt)))
        g.set(rot, op(g, "RotatorFromAxisAndAngle", Axis=g.get(axis), Angle=mul(g, g.get(cur), -DEG)))

    g, p = pp.function(bp, "LifeEarsOn", [("Dt", R)])
    dt = p["Dt"]
    eye = g.pure("Actor:K2_GetActorLocation", g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    cat = g.pure("Actor:K2_GetActorLocation", figure_actor(g))
    moved = div(g, op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=eye, B=g.get("LastEye"))), op(g, "FMax", A=dt, B=0.001))
    near = op(g, "Less_DoubleDouble", A=op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=eye, B=cat)), B=g.get("EarReachCm"))
    still = g.branch(both(g, op(g, "Greater_DoubleDouble", A=moved, B=g.get("EarMovingCm")), near))
    g.run(me + "Hear", At=g.pure("Actor:K2_GetActorLocation", g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)))
    rest = g.fork(still, 300)
    g.run(me + "LifeEarTurn", Dt=dt)
    rest.run(me + "LifeEarTurn", Dt=dt)

    # LifeEars(Dt): what it hears (src/cat.js behave: the fish, the cup, the visitor moving near), then the ears
    g, p = pp.function(bp, "LifeEars", [("Dt", R)])
    dt = p["Dt"]
    fish = g.branch(op(g, "Greater_IntInt", A=g.get("FishPhase"), B=0))
    g.set("EarAt", g.get("FishAt"))
    g.set("HearT", g.get("EarHold"))
    t = g.fork(fish, 200)
    no_toy = t.branch(both(t, op(t, "Greater_IntInt", A=t.get("ToyPhase"), B=0), t.pure(K + "IsValid", Object=t.get("ToyCup"))))
    t.set("EarAt", t.pure("Actor:K2_GetActorLocation", t.get("ToyCup")))
    t.set("HearT", t.get("EarHold"))
    for chain in (g, t, t.fork(no_toy, 400)):  # (the three ways on join in LifeEarsOn)
        chain.run(me + "LifeEarsOn", Dt=dt)

    g, p = pp.function(bp, "LifeBend", [("Dt", R)])
    dt = p["Dt"]
    x = div(g, sub(g, g.get("LifeT"), g.get("BumpStart")), op(g, "FMax", A=mood_row(g, "MoodLen"), B=1e-4))
    on = both(g, g.get("BumpOn"), op(g, "Greater_DoubleDouble", A=x, B=0.0), op(g, "Less_DoubleDouble", A=x, B=1.0))
    bump = sel(g, mul(g, g.get("BumpSign"), op(g, "Sin", A=mul(g, x, math.pi))), 0.0, on)
    sway = mul(g, mood_row(g, "MoodSway"), op(g, "Sin", A=add(g, mul(g, g.get("LifeT"), mul(g, mood_row(g, "MoodHz"), 2 * math.pi)), g.get("Phase"))))
    extra = sel(g, 0.0, add(g, mul(g, mood_row(g, "MoodAmp"), bump), sway), op(g, "EqualEqual_IntInt", A=g.get("Mood"), B=CALM))
    mx = g.get("TailMax")
    raw = op(g, "FClamp", Value=add(g, g.get("TailX"), extra), Min=mul(g, mx, -1.0), Max=mx)
    k = op(g, "FMin", A=mul(g, dt, 12.0), B=1.0)
    g.set("TailBend", op(g, "FClamp", Value=add(g, g.get("TailBend"), mul(g, sub(g, raw, g.get("TailBend")), k)), Min=mul(g, mx, -1.0), Max=mx))
    up = op(g, "BooleanOR", A=op(g, "EqualEqual_IntInt", A=g.get("Mood"), B=ALERT), B=op(g, "EqualEqual_IntInt", A=g.get("Mood"), B=STALK))
    lift = sel(g, g.get("TailLiftUp"), sel(g, mul(g, g.get("TailLiftUp"), -0.5), 0.0, op(g, "EqualEqual_IntInt", A=g.get("Mood"), B=CROSS)), up)
    ml = g.get("TailMaxLift")
    k2 = op(g, "FMin", A=mul(g, dt, 12.0), B=1.0)
    g.set("TailLift", op(g, "FClamp", Value=add(g, g.get("TailLift"), mul(g, sub(g, lift, g.get("TailLift")), k2)), Min=mul(g, ml, -1.0), Max=ml))
    # the posture: lying round it on the floor the tail only stirs, less still round the paws; on its feet it swings
    clip = op(g, "Max", A=g.get("Clip"), B=0)
    stand, wrap = g.item(g.get("ClipStand"), clip), g.item(g.get("ClipWrap"), clip)
    share = op(g, "Lerp", A=op(g, "Lerp", A=0.35, B=0.15, Alpha=wrap), B=1.0, Alpha=stand)
    ease = div(g, dt, 0.3)  # (*guess*: the web eases stand and wrap over its pose blends, a few tenths of a second)
    g.set("PostBend", approach(g, g.get("PostBend"), share, ease))
    g.set("PostLift", approach(g, g.get("PostLift"), g.item(g.get("ClipStand"), op(g, "Max", A=g.get("Clip"), B=0)), ease))
    g.set("BendNow", mul(g, g.get("TailBend"), g.get("PostBend")))
    g.set("LiftNow", mul(g, g.get("TailLift"), g.get("PostLift")))

    g, p = pp.function(bp, "LifeFlick", [("Dt", R)])
    dt = p["Dt"]
    length = mood_row(g, "MoodLen")
    window = op(g, "FMax", A=mul(g, length, 1.6), B=div(g, 1.0, op(g, "FMax", A=mood_row(g, "MoodRate"), B=1e-4)))
    win = op(g, "FFloor", A=div(g, g.get("LifeT"), window))
    same = g.branch(op(g, "BooleanOR", A=op(g, "NotEqual_IntInt", A=win, B=g.get("BumpWin")),
                       B=op(g, "NotEqual_IntInt", A=g.get("Mood"), B=g.get("BumpMood"))))
    g.set("BumpWin", op(g, "FFloor", A=div(g, g.get("LifeT"), window)))
    g.set("BumpMood", g.get("Mood"))
    g.set("BumpOn", op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=0.75))  # (catlife bumps: a quarter of the windows none)
    g.set("BumpStart", add(g, mul(g, op(g, "Conv_IntToDouble", InInt=g.get("BumpWin")), window),
                           mul(g, op(g, "RandomFloat"), op(g, "FMax", A=sub(g, window, length), B=0.0))))
    g.set("BumpSign", sel(g, -1.0, 1.0, op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=0.5)))
    g.run(me + "LifeBend", Dt=dt)
    g.fork(same, 400).run(me + "LifeBend", Dt=dt)

    # LifeTail(Dt): TailMotion.step with the figure's turn rate; the posture's share (src/cat.js live)
    g, p = pp.function(bp, "LifeTail", [("Dt", R)])
    dt = op(g, "FClamp", Value=p["Dt"], Min=0.0, Max=0.25)
    yaw = g.pure("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", figure_actor(g)), result="Yaw")
    # web yaw = -Unreal yaw (coordinates.mjs webRotationYToUnrealYaw), so the web's turn is minus Unreal's
    g.set("Turn", div(g, mul(g, op(g, "NormalizeAxis", Angle=sub(g, yaw, g.get("LastYaw"))), -1.0 / DEG), op(g, "FMax", A=p["Dt"], B=0.001)))
    g.set("LastYaw", g.pure("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", figure_actor(g)), result="Yaw"))
    target = op(g, "FClamp", Value=mul(g, mul(g, g.get("Turn"), -1.0), g.get("TailFollow")), Min=mul(g, g.get("TailMax"), -1.0), Max=g.get("TailMax"))
    steps = op(g, "Max", A=op(g, "FCeil", A=sub(g, mul(g, dt, 60.0), 1e-6)), B=1)
    h = div(g, op(g, "FClamp", Value=p["Dt"], Min=0.0, Max=0.25), op(g, "Conv_IntToDouble", InInt=steps))
    _, done = g.count(1, steps)
    g.set("TailV", add(g, g.get("TailV"), mul(g, sub(g, mul(g, g.get("TailStiff"), sub(g, target, g.get("TailX"))),
                                                    mul(g, g.get("TailDamp"), g.get("TailV"))), h)))
    g.set("TailX", op(g, "FClamp", Value=add(g, g.get("TailX"), mul(g, g.get("TailV"), h)), Min=mul(g, g.get("TailMax"), -1.0), Max=g.get("TailMax")))
    f = g.fork(done, 500)
    f.run(me + "LifeFlick", Dt=op(f, "FClamp", Value=p["Dt"], Min=0.0, Max=0.25))

    # LifeRings: each ring (and the tip) turned about the tail's root by the bend at its u (catfur.js bendPoint)
    g, _ = pp.function(bp, "LifeRings")
    fig = figure(g)
    g.set("RootP", g.pure("KismetMathLibrary:BreakTransform", InTransform=g.pure(
        "SceneComponent:GetSocketTransform", target=fig, InSocketName=bone(g, RING0), TransformSpace="RTS_Component"), result="Location"))
    j, _ = g.count(1, g.get("Rings"))
    last = op(g, "Subtract_IntInt", A=g.get("Rings"), B=1)
    u_ = div(g, op(g, "Conv_IntToDouble", InInt=op(g, "Min", A=j, B=last)), op(g, "Conv_IntToDouble", InInt=last))
    w = op(g, "MultiplyMultiply_FloatFloat", Base=u_, Exp=g.get("BendPow"))
    yaw = op(g, "RotatorFromAxisAndAngle", Axis=op(g, "MakeVector", X=0.0, Y=0.0, Z=1.0), Angle=mul(g, mul(g, g.get("BendNow"), w), -DEG))
    lift = op(g, "RotatorFromAxisAndAngle", Axis=op(g, "MakeVector", X=1.0, Y=0.0, Z=0.0), Angle=mul(g, mul(g, g.get("LiftNow"), w), -DEG))
    g.set("RingRot", op(g, "ComposeRotators", A=yaw, B=lift))  # (the yaw first, then the lift: bendPoint's order)
    at = g.pure("KismetMathLibrary:BreakTransform", InTransform=g.pure(
        "SceneComponent:GetSocketTransform", target=figure(g), InSocketName=bone(g, op(g, "Add_IntInt", A=RING0, B=j)),
        TransformSpace="RTS_Component"), result="Location")
    g.set("RingQ", op(g, "Subtract_VectorVector", A=at, B=g.item(g.get("TailMove"), j)))
    g.set("RingD", op(g, "Subtract_VectorVector", A=g.get("RingQ"), B=g.get("RootP")))
    moved = op(g, "Subtract_VectorVector", A=op(g, "GreaterGreater_VectorRotator", A=g.get("RingD"), B=g.get("RingRot")), B=g.get("RingD"))
    g.run(A + "Array_Set", TargetArray=g.get("TailMove"), Index=j, Item=moved, bSizeToFit=False)
    tip = op(g, "EqualEqual_IntInt", A=j, B=g.get("Rings"))  # (the web moves the tip's blob, it does not turn it)
    g.run(A + "Array_Set", TargetArray=g.get("TailRot"), Index=j, Item=op(g, "SelectRotator", A=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=0.0),
                                                                          B=g.get("RingRot"), bPickA=tip), bSizeToFit=False)

    g, p = pp.function(bp, "LifeRun", [("Dt", R)])
    g.set("LifeOn", True)
    g.set("LifeT", add(g, g.get("LifeT"), p["Dt"]))
    g.run(me + "LifeMood")
    g.run(me + "LifeEars", Dt=p["Dt"])
    g.run(me + "LifeTail", Dt=p["Dt"])
    g.run(me + "LifeRings")

    # LifeStep(Dt): every tick
    g, p = pp.function(bp, "LifeStep", [("Dt", R)])
    shown = g.branch(both(g, g.get("Visible"), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0)))
    fresh = g.branch(op(g, "NotEqual_IntInt", A=g.get("Figure"), B=g.get("LifeFigure")))
    # a new figure: everything from rest
    g.set("LifeFigure", g.get("Figure"))
    g.set("LifeActor", figure_actor(g))
    for name, value in (("TailX", 0.0), ("TailV", 0.0), ("TailBend", 0.0), ("TailLift", 0.0), ("EarCurL", 0.0), ("EarCurR", 0.0),
                        ("HearT", 0.0), ("LifeT", 0.0), ("BumpWin", -1)):
        g.set(name, value)
    g.set("Phase", op(g, "Conv_IntToDouble", InInt=op(g, "RandomIntegerInRange", Min=0, Max=7)))  # (catlife: seed & 7)
    g.set("LastYaw", g.pure("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", figure_actor(g)), result="Yaw"))
    g.set("LastEye", g.pure("Actor:K2_GetActorLocation", g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)))
    ring, cleared = g.count(0, g.get("Rings"))
    g.run(A + "Array_Set", TargetArray=g.get("TailMove"), Index=ring, Item=op(g, "MakeVector", X=0.0, Y=0.0, Z=0.0), bSizeToFit=False)
    c = g.fork(cleared, 400)
    c.run(me + "LifeRun", Dt=p["Dt"])
    g.fork(fresh, 700).run(me + "LifeRun", Dt=p["Dt"])
    off = g.fork(shown, 1000)
    off.set("LifeOn", False)
    off.set("LifeFigure", -1)


FUNCTIONS = ("Hear", "HearDoor", "LifeMood", "LifeEars", "LifeEarsOn", "LifeEarTurn", "LifeTail", "LifeFlick", "LifeBend", "LifeRings",
             "LifeStep", "LifeRun")


# The post-process AnimBlueprint per cat zone -----------------------------------------------------------------------------

def _node(ag, name, **props):
    node = ag.named(name)
    if props:
        data = node.get_editor_property("node")
        for key, v in props.items():
            data.set_editor_property(key, v)
        node.set_editor_property("node", data)
    return node


def _bone(name):
    ref = u.BoneReference()
    ref.set_editor_property("bone_name", name)
    return ref


def _input_pose(ed):
    found = [str(n) for n in ed.list_available_nodes([]) if str(n).replace(" ", "").endswith("InputPose")]
    if not found:
        raise RuntimeError("No Input Pose action for the post-process AnimBlueprint")
    return found[0]


def anim_blueprint(zone, rig, life, control_path, signature):
    """ABP_LundenCatLife_<zone>: the input pose with the ears and the tail rings turned by the controller (on the shown figure
    only). Rebuilt when missing or of another signature. #3357: the rig itself is left alone: it belongs to the zone's import,
    whose stamp covers every file, so saving it here made import_world.py --check fail and every sync import all cats again."""
    name = "ABP_LundenCatLife_" + zone.replace("-", "_")
    path = f"{FOLDER}/{name}"
    tag = f"{VERSION}:{signature}"
    existing = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if existing and ASSETS.get_metadata_tag(existing, TAG) == tag:
        abp = existing
    else:
        # #3357: rebuilt in place (its graphs emptied), as build_olof.py's: a deleted AnimBlueprint stays loaded, so
        # create_asset refused its name the first time the signature changed
        abp = _build(name, rig, life, control_path, existing if isinstance(existing, u.AnimBlueprint) else None)
        ASSETS.set_metadata_tag(abp, TAG, tag)
        if not ASSETS.save_loaded_asset(abp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + name)
    return abp.generated_class()


def _build(name, rig, life, control_path, abp=None):
    rings = len(life["tail"]) - 1  # (ring 0, the root, is never moved; the tip is the last)
    if abp is None:
        if ASSETS.does_asset_exist(f"{FOLDER}/{name}") and not ASSETS.delete_asset(f"{FOLDER}/{name}"):
            raise RuntimeError(f"Could not replace {FOLDER}/{name}")  # (another class at the path)
        factory = u.AnimBlueprintFactory()
        factory.set_editor_property("target_skeleton", rig.get_editor_property("skeleton"))
        factory.set_editor_property("parent_class", u.AnimInstance)
        factory.set_editor_property("preview_skeletal_mesh", rig)
        abp = TOOLS.create_asset(name, FOLDER, u.AnimBlueprint, factory)
    if not abp:
        raise RuntimeError("Could not create " + name)
    moved = [*life["tail"][1:], life["tip"]]
    wanted = {"Alpha": R, "EarL": pp.ROT, "EarR": pp.ROT}
    wanted.update({f"T{j}": pp.ROT for j in range(1, len(moved) + 1)})
    wanted.update({f"M{j}": V for j in range(1, len(moved) + 1)})
    pp.variables(abp, wanted)
    control = pp.class_path(control_path)
    ev = pp.events(abp)
    found = [str(n) for n in ev.g.list_available_nodes([]) if str(n).replace(" ", "").endswith("EventBlueprintUpdateAnimation")]
    if not found:
        raise RuntimeError("No Event Blueprint Update Animation action")
    pp.event(ev, abp, found[0], "BlueprintUpdateAnimation", 0)
    ev.set("Alpha", 0.0)
    figure = ev.pure("AnimInstance:GetOwningActor")
    owner = ev.pure("Actor:GetOwner", target=ev.pure("AnimInstance:GetOwningActor"))
    ev.branch(ev.pure(K + "IsValid", Object=owner))
    me = ev.cast(owner, ("CastToActor",), u.Actor.static_class(), u.load_class(None, control))

    def of(var):
        return ev.get(var, control, me)
    ev.branch(ev.op("BooleanAND", A=of("LifeOn"), B=ev.op("EqualEqual_ObjectObject", A=of("LifeActor"), B=figure)))
    ev.set("Alpha", 1.0)
    ev.set("EarL", of("EarRotL"))
    ev.set("EarR", of("EarRotR"))
    for j in range(1, len(moved) + 1):
        ev.set(f"T{j}", ev.item(of("TailRot"), j))
        ev.set(f"M{j}", ev.item(of("TailMove"), j))
    ed = u.BlueprintGraphEditor.get_graph_editor_by_name(abp, "AnimGraph")
    for n in ed.list_all_nodes():
        if n.get_class().get_name() != "AnimGraphNode_Root":
            ed.remove_nodes([n])
    root = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "AnimGraphNode_Root"][0]
    ag = pp.Graph(ed, None, abp)
    source = ag.named(_input_pose(ed))
    to_cs = ag.named("Animation|ConvertSpaces|LocalToComponent")
    pp.link(pp.out(source, "Pose"), pp.inp(to_cs, "LocalPose"))
    last = pp.out(to_cs, "ComponentPose")
    ignore = u.BoneModificationMode.BMM_IGNORE
    add = u.BoneModificationMode.BMM_ADDITIVE
    turns = [(b, f"Ear{s}", None, u.BoneControlSpace.BCS_BONE_SPACE) for b, s in zip(life["ears"], "LR")]
    turns += [(b, f"T{j}", f"M{j}", u.BoneControlSpace.BCS_COMPONENT_SPACE) for j, b in enumerate(moved, 1)]
    for bone_name, rot, move, space in turns:
        node = _node(ag, "Animation|SkeletalControls|Transform(Modify)Bone", bone_to_modify=_bone(bone_name),
                     rotation_mode=add, rotation_space=space, translation_mode=add if move else ignore,
                     translation_space=u.BoneControlSpace.BCS_COMPONENT_SPACE, scale_mode=ignore)
        pp.link(last, pp.inp(node, "ComponentPose"))
        pp.link(ag.get(rot), pp.inp(node, "Rotation"))
        if move:
            pp.link(ag.get(move), pp.inp(node, "Translation"))
        pp.link(ag.get("Alpha"), pp.inp(node, "Alpha"))
        last = pp.out(node, "Pose")
    to_ls = ag.named("Animation|ConvertSpaces|ComponentToLocal")
    pp.link(last, pp.inp(to_ls, "ComponentPose"))
    pp.link(pp.out(to_ls, "Pose"), pp.inp(root, "Result"))
    pp.compiled(abp)
    return abp


def begin_play(graph):
    """BeginPlay: the controller owns every figure, so each figure's post-process AnimBlueprint finds it (GetOwner), and each
    figure's component gets its AnimBlueprint (#3357: SetOverridePostProcessAnimBP, a transient property the level cannot keep;
    the imported rig is never changed)."""
    me = graph.pure("ActorComponent:GetOwner", target=graph.pure("Actor:K2_GetRootComponent"))
    actor, index, done = graph.loop(graph.get("FigureActors"))
    graph.run("Actor:SetOwner", actor, NewOwner=me)
    graph.run("SkeletalMeshComponent:SetOverridePostProcessAnimBP", graph.item(graph.get("Figures"), index),
              InPostProcessAnimBlueprint=graph.item(graph.get("LifeAnims"), index), ReinitAnimInstances=True)
    graph.exec = done
