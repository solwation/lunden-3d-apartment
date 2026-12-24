"""#2344: the gun, the lightsaber and the wands hurt the indoor cat (src/rifle.js, saber.js, toys.js Wand.onUse: h.cat ->
cat.hurt), beside the Nerf dart (build_indoor_cats.py HurtStep). The cat's figure has no collision, so the cat watches the
weapons as weapons_shared.py does (their own counters; no weapon Blueprint changes): a new rifle shot (Shots, along LastDir),
a new wand wave (Waved, along the view) and the lit blade every frame. It is hit when that line passes within HurtRadiusCm x
its size of its middle and a Visibility trace from the line's start to its middle meets nothing."""

import player_parts as pp

RIFLE = "/Game/Lunden/Rifle/BP_LundenRifle"  # (all three versioned: their classes are there before their builders run)
SABER = "/Game/Lunden/Saber/BP_LundenSaber"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf"  # the wands live there (wand_magic.py)
STATE = ("RifleActor", "SaberActor", "NerfControl")  # the weapons' controllers, found at BeginPlay
FUNCTIONS = ("WeaponHit", "RifleStep", "SaberStep", "WandStep")


def variables(actor):
    return {**{name: actor for name in STATE}, "SeenShots": pp.INT, "SeenWaves": pp.INT, "WeaponIgnore": pp.array(actor)}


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

    # WeaponHit(Weapon, From, To)
    g, p = pp.function(bp, "WeaponHit", [("Weapon", pp.STRING), ("From", pp.VEC), ("To", pp.VEC)])
    g.branch(both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried")), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0),
                  op(g, "Not_PreBool", A=both(g, g.get("Leaving"), g.get("HurtFlight")))))
    size = g.item(g.get("FigureSize"), g.get("Figure"))
    middle = op(g, "Add_VectorVector", A=figure_location(g),
                B=op(g, "MakeVector", X=0.0, Y=0.0, Z=op(g, "Multiply_DoubleDouble", A=h["lift"], B=size)))
    near = op(g, "Vector_Distance", V1=op(g, "FindClosestPointOnSegment", Point=middle, SegmentStart=p["From"], SegmentEnd=p["To"]), V2=middle)
    g.branch(op(g, "Less_DoubleDouble", A=near, B=op(g, "Multiply_DoubleDouble", A=g.get("HurtRadiusCm"), B=size)))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("WeaponIgnore"), NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=p["From"], End=middle, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=False, ActorsToIgnore=g.get("WeaponIgnore"), bIgnoreSelf=True)
    g.branch(op(g, "Not_PreBool", A=pp.out(trace, "ReturnValue")))
    g.run(me + "Hurt", Weapon=p["Weapon"])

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
