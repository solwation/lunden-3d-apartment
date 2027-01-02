"""#2344: the gun, the lightsaber and the wands hurt the indoor cat (src/rifle.js, saber.js, toys.js Wand.onUse: h.cat ->
cat.hurt), beside the Nerf dart (build_indoor_cats.py HurtStep). The cat's figure has no collision, so the cat watches the
weapons as weapons_shared.py does (their own counters; no weapon Blueprint changes): a new rifle shot (Shots, along LastDir),
a new wand wave (Waved, along the view) and the lit blade every frame. It is hit when that line passes within HurtRadiusCm x
its size of its middle and a Visibility trace from the line's start to its middle meets nothing. #3097: the cat stops the
shot, as the web's ray test meets it first: the hole the rifle just made behind it goes again (StopShot), and a dart bounces
off it and falls (StopDart, called by HurtStep). The wand's stars and the blade's burns behind a cat still appear."""

import player_parts as pp

RIFLE = "/Game/Lunden/Rifle/BP_LundenRifle"  # (all three versioned: their classes are there before their builders run)
SABER = "/Game/Lunden/Saber/BP_LundenSaber"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf"  # the wands live there (wand_magic.py)
STATE = ("RifleActor", "SaberActor", "NerfControl")  # the weapons' controllers, found at BeginPlay
FUNCTIONS = ("WeaponHit", "StopShot", "StopDart", "RifleStep", "SaberStep", "WandStep")


def variables(actor):
    return {**{name: actor for name in STATE}, "SeenShots": pp.INT, "SeenHoles": pp.INT, "Struck": pp.BOOL, "SeenWaves": pp.INT, "WeaponIgnore": pp.array(actor)}


def begin_play(graph):
    for name, path in (("RifleActor", RIFLE), ("SaberActor", SABER), ("NerfControl", NERF)):
        graph.set(name, graph.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(path)))


def functions(bp, me, h):
    op, both, figure_location = h["op"], h["both"], h["figure_location"]

    def typed(g, name, path):
        cls = pp.u.load_class(None, pp.class_path(path))
        if not cls:
            raise RuntimeError(f"{path} is required for the indoor cat's weapons (#2344)")
        return g.cast(g.get(name), ["CastToActor"], pp.u.Actor.static_class(), cls)

    def camera(g):
        return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)

    def along(g, start, direction, length):
        return op(g, "Add_VectorVector", A=start, B=op(g, "Multiply_VectorFloat", A=direction, B=length))

    # WeaponHit(Weapon, From, To) -> Struck (a variable): also a cat already running off is in the way
    g, p = pp.function(bp, "WeaponHit", [("Weapon", pp.STRING), ("From", pp.VEC), ("To", pp.VEC)])
    g.set("Struck", False)
    g.branch(both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried")), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0)))
    size = g.item(g.get("FigureSize"), g.get("Figure"))
    middle = op(g, "Add_VectorVector", A=figure_location(g),
                B=op(g, "MakeVector", X=0.0, Y=0.0, Z=op(g, "Multiply_DoubleDouble", A=h["lift"], B=size)))
    near = op(g, "Vector_Distance", V1=op(g, "FindClosestPointOnSegment", Point=middle, SegmentStart=p["From"], SegmentEnd=p["To"]), V2=middle)
    g.branch(op(g, "Less_DoubleDouble", A=near, B=op(g, "Multiply_DoubleDouble", A=g.get("HurtRadiusCm"), B=size)))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("WeaponIgnore"), NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=p["From"], End=middle, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=False, ActorsToIgnore=g.get("WeaponIgnore"), bIgnoreSelf=True)
    g.branch(op(g, "Not_PreBool", A=pp.out(trace, "ReturnValue")))
    g.set("Struck", True)
    g.run(me + "Hurt", Weapon=p["Weapon"])  # (once per flight: Hurt's own condition)

    # StopShot: the hole this shot made behind the cat goes (src/rifle.js: `h.cat` or a mark), unless it rides on the Nerf target
    g, _ = pp.function(bp, "StopShot")
    path = pp.class_path(RIFLE)
    rifle = typed(g, "RifleActor", RIFLE)
    fresh = op(g, "Greater_IntInt", A=g.get("HolesMade", path, rifle), B=g.get("SeenHoles"))
    g.set("Struck", both(g, g.get("Struck"), fresh))
    g.set("SeenHoles", g.get("HolesMade", path, rifle))
    g.branch(g.get("Struck"))
    holes = g.get("Holes", path, rifle)
    last = op(g, "Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=holes), B=1)
    g.branch(op(g, "GreaterEqual_IntInt", A=last, B=0))
    hole = g.item(holes, last)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hole))
    g.branch(op(g, "Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.pure("SceneComponent:GetAttachParent", target=hole))))
    g.run("ActorComponent:K2_DestroyComponent", target=hole)
    g.run("KismetArrayLibrary:Array_Remove", TargetArray=g.get("Holes", path, rifle), IndexToRemove=last)

    # StopDart(Index, At, Away): src/toys.js Darts.impact: a dart that met the cat is spent, 3 cm off it, and falls at 0.6 m/s
    g, p = pp.function(bp, "StopDart", [("Index", pp.INT), ("At", pp.VEC), ("Away", pp.VEC)])
    path = pp.class_path(NERF)
    nerf = typed(g, "NerfControl", NERF)
    for name, item in (("DSpent", True), ("DPos", along(g, p["At"], p["Away"], 3.0)), ("DVel", op(g, "Multiply_VectorFloat", A=p["Away"], B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=60.0)))):
        g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(name, path, nerf), Index=p["Index"], Item=item, bSizeToFit=False)
    g.run(path + ":PlaceDart", target=nerf, Index=p["Index"], Flat=False)

    # RifleStep: each new shot, from the eye along LastDir to RIFLE.range
    g, _ = pp.function(bp, "RifleStep")
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("WeaponIgnore"))
    path = pp.class_path(RIFLE)
    rifle = typed(g, "RifleActor", RIFLE)
    g.branch(op(g, "Greater_IntInt", A=g.get("Shots", path, rifle), B=g.get("SeenShots")))
    g.set("SeenShots", g.get("Shots", path, rifle))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", camera(g))
    g.run(me + "WeaponHit", Weapon="rifle", From=eye,
          To=along(g, eye, g.get("LastDir", path, rifle), g.get("Range", path, rifle)))
    g.run(me + "StopShot")

    # SaberStep: saber.js burnCheck's line, eye to tip, while the lit blade is in the hand
    g, _ = pp.function(bp, "SaberStep")
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("WeaponIgnore"))
    path = pp.class_path(SABER)
    saber = typed(g, "SaberActor", SABER)
    g.branch(both(g, g.get("Held", path, saber), op(g, "GreaterEqual_DoubleDouble", A=g.get("BladeScale", path, saber), B=0.999)))
    blade = g.pure("Actor:GetTransform", target=g.get("Saber", path, saber))
    # (the blade and hilt are in the way of the trace near the tip: burnCheck's own BurnIgnore)
    g.run("KismetArrayLibrary:Array_Append", TargetArray=g.get("WeaponIgnore"), SourceArray=g.get("BurnIgnore", path, saber))
    g.run(me + "WeaponHit", Weapon="saber", From=g.pure("PlayerCameraManager:GetCameraLocation", camera(g)),
          To=op(g, "TransformLocation", T=blade, Location=g.get("TipLocal", path, saber)))

    # WandStep: each new wave, from the eye along the view to the wands' reach
    g, _ = pp.function(bp, "WandStep")
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("WeaponIgnore"))
    path = pp.class_path(NERF)
    nerf = typed(g, "NerfControl", NERF)
    g.branch(op(g, "Greater_IntInt", A=g.get("Waved", path, nerf), B=g.get("SeenWaves")))
    g.set("SeenWaves", g.get("Waved", path, nerf))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", camera(g))
    view = op(g, "GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", camera(g)))
    g.run(me + "WeaponHit", Weapon="wand", From=eye, To=along(g, eye, view, g.get("WandReach", path, nerf)))
