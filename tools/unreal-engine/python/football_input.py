"""Local input only when the campus ball is the active target."""

import unreal as u

import pad_input
import player_parts as pp
from football_roll import K, ME, add, both, delta, either, scaled, sub, f, put, uv, flat, mul, plus

ENGINE = "/Script/Engine."
HAND = pp.class_path("/Game/Lunden/Player/BPC_LundenHand")
REST = pp.class_path("/Game/Lunden/Player/BPC_LundenRest")
UI = pp.class_path("/Game/Lunden/UI/BPC_LundenUI")
HUD = pp.class_path("/Game/Lunden/UI/WBP_LundenHud")
FURNITURE = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
FUNCTIONS = ("CanPlay", "CanTake", "Kick", "PollInput")


def valid(g, value):
    return g.pure("KismetSystemLibrary:IsValid", Object=value)


def not_(g, value):
    return g.op("Not_PreBool", A=value)


def controller(g):
    return g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)


def pawn(g):
    return g.pure("ActorComponent:GetOwner")


def key(g, name):
    """The keyboard key or the pad key that does the same (#2818: X for E, RT for the left and LT for the right button)."""
    return pad_input.key(g, controller(g), name)


def look(g):
    return g.op("GetForwardVector", InRot=g.pure("Controller:GetControlRotation", controller(g)))


def heading(g):
    return g.op("Vector_Normal2D", A=look(g))


def typed_component(g, actor, path):
    obj = g.pure("Actor:GetComponentByClass", actor, ComponentClass=path)
    return g.cast(obj, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, path))


def can_play(bp, spec):
    g, _ = pp.function(bp, "CanPlay", outputs=[("Allowed", pp.BOOL)])

    def require(condition):
        g.fork(g.branch(condition), g.y + 400).ret(Allowed=False)

    pitch = spec["pitch"]
    pos = g.pure("Actor:K2_GetActorLocation", pawn(g))
    for axis, half in (("side", pitch["halfWidthCm"]), ("forward", pitch["halfLengthCm"])):
        require(g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=delta(g, pos, pitch, axis)), B=half + pitch["runoffCm"]))
    pc = controller(g)
    require(not_(g, g.get("bShowMouseCursor", ENGINE + "PlayerController", pc)))
    require(not_(g, g.pure("Controller:IsMoveInputIgnored", pc)))
    who = pp.owner_character(g)
    movement = g.get("CharacterMovement", ENGINE + "Character", who)
    require(g.pure("NavMovementComponent:IsMovingOnGround", movement))
    hand = typed_component(g, pawn(g), HAND)
    # The ordinary controller and Rest paths get first use of E or left-click.
    require(g.op("Less_DoubleDouble", A=g.get("LastUse", HAND, hand), B=g.pure("GameplayStatics:GetTimeSeconds")))
    # Stowing clears the slot index while preserving the previous actor reference.
    require(g.op("Less_IntInt", A=g.get("Held", HAND, hand), B=0))
    rest = typed_component(g, pawn(g), REST)
    require(g.op("Less_IntInt", A=g.get("Spot", REST, rest), B=0))
    ui = typed_component(g, pc, UI)
    hud = g.get("Hud", UI, ui)
    require(valid(g, hud))
    require(not_(g, g.get("MeasureActive", HUD, hud)))
    furniture_class = u.load_class(None, FURNITURE)
    if furniture_class:
        furniture = g.pure("GameplayStatics:GetActorOfClass", ActorClass=FURNITURE)
        missing = g.fork(g.branch(valid(g, furniture)), g.y + 550)
        typed = g.cast(furniture, ["CastToActor"], u.Actor.static_class(), furniture_class)
        require(not_(g, g.get("Editing", FURNITURE, typed)))
        missing.ret(Allowed=True)
    g.ret(Allowed=True)


def can_take(bp, spec):
    """CanTake(I): ball I is aimed at, within reach, in sight, at rest at home or on the field and low (web take: h <= 0.7 m)."""
    g, p = pp.function(bp, "CanTake", [("I", pp.INT)], outputs=[("Allowed", pp.BOOL)])
    ball = f(g, "Balls", p["I"])
    g.fork(g.branch(valid(g, ball)), 200).ret(Allowed=False)
    low = both(g, both(g, g.op("LessEqual_DoubleDouble", A=f(g, "Heights", p["I"]), B=K["takeHeight"]),
                       g.op("LessEqual_DoubleDouble", A=f(g, "ResetAts", p["I"]), B=0)),
               g.op("Not_PreBool", A=f(g, "Held", p["I"])))  # (#2684: not at another player's feet)
    g.fork(g.branch(low), 280).ret(Allowed=False)
    location = g.pure("Actor:K2_GetActorLocation", ball)
    feet = g.pure("Actor:K2_GetActorLocation", pawn(g))
    reach = g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance2D", V1=feet, V2=location), B=spec["play"]["reachCm"])
    g.fork(g.branch(reach), 350).ret(Allowed=False)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", camera)
    ahead = look(g)
    relative = sub(g, location, eye)
    distance = g.op("Dot_VectorVector", A=relative, B=ahead)
    offset = g.op("VSize", A=sub(g, relative, scaled(g, ahead, distance)))
    aimed = both(g, g.op("Greater_DoubleDouble", A=distance, B=0),
                 g.op("LessEqual_DoubleDouble", A=offset, B=spec["ball"]["radiusCm"] + 2))
    g.fork(g.branch(aimed), 550).ret(Allowed=False)
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye, End=location, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=True, DrawDebugType="None", bIgnoreSelf=True)
    g.ret(Allowed=not_(g, pp.out(trace, "ReturnValue")))


STRINGS = "KismetStringLibrary:"


def text(g, value):
    return g.pure(STRINGS + "Conv_DoubleToString", InDouble=value)


def kick(bp):
    """Kick(Speed): src/footballphysics.js footballCommand kick: the view's upward share lofts the ball (at most 0.85; over
    0.05 it leaves the ground at 5 cm, climbing at loft x speed x 0.85, and keeps 1 - loft x 0.35 of the speed along)."""
    g, p = pp.function(bp, "Kick", [("Speed", pp.REAL)])
    i = g.get("Dribble")
    g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    ahead = g.pure(ME + "ToLocal", result="Local", World=add(g, heading(g), g.pure(ME + "ToWorld", result="World", Local="0,0,0")))
    loft = g.op("FClamp", Value=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=look(g)), "Z"), Min=0, Max=K["maxLoft"])
    lofted = g.op("Greater_DoubleDouble", A=loft, B=K["loftMin"])
    along = mul(g, p["Speed"], g.op("Subtract_DoubleDouble", A=1, B=mul(g, loft, K["loftSpeedShare"])))
    put(g, "Velocities", i, scaled(g, ahead, along))
    put(g, "Climbs", i, g.op("SelectFloat", A=mul(g, mul(g, loft, p["Speed"]), K["loftLift"]), B=0, bPickA=lofted))
    put(g, "Heights", i, g.op("SelectFloat", A=K["kickStart"], B=0, bPickA=lofted))
    # #2684: the same kick for the room (src/football.js kick: the view's x/z, 1 a shot / 0 a pass, the loft)
    hx, hy = uv(g, heading(g))
    power = g.op("SelectString", A="1", B="0", bPickA=g.op("GreaterEqual_DoubleDouble", A=p["Speed"], B=K["kick"][1] - 1))
    parts = ["shared\tft\tkick\t", g.pure(STRINGS + "Conv_IntToString", InInt=i), "\t", text(g, hx), "\t", text(g, hy),
             "\t", power, "\t", text(g, loft)]
    command = parts[0]
    for part in parts[1:]:
        command = g.pure(STRINGS + "Concat_StrStr", A=command, B=part)
    g.run(ME + "Tell", Command=command)
    g.set("Current", i)
    g.set("Dribble", -1)
    g.set("Dribbling", False)


def poll_input(bp, spec):
    g, _ = pp.function(bp, "PollInput")
    use = key(g, "E")
    primary, secondary = key(g, "LeftMouseButton"), key(g, "RightMouseButton")
    g.branch(either(g, use, either(g, primary, secondary)))
    allowed = g.node_of(ME + "CanPlay")
    g.branch(pp.out(allowed, "Allowed"))
    free = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Dribble"), B=0)), 450)
    keep = g.fork(g.branch(use), 240)
    put(g, "Velocities", g.get("Dribble"), "0,0,0")
    g.run(ME + "Tell", Command=g.pure("KismetStringLibrary:Concat_StrStr", A="shared\tft\tdrop\t",
                                      B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("Dribble"))))  # (#2684)
    g.set("Dribble", -1)
    g.set("Dribbling", False)
    keep.branch(either(keep, primary, secondary))
    pass_speed, kick_speed = spec["play"]["speedsCm"]
    speed = keep.op("SelectFloat", A=kick_speed, B=pass_speed, bPickA=primary)
    keep.run(ME + "Kick", Speed=speed)
    free.branch(use)
    for i in range(2):  # the aimed ball: the first, else the second
        target = free.node_of(ME + "CanTake", I=i)
        other = free.branch(pp.out(target, "Allowed"))
        put(free, "Velocities", i, "0,0,0")
        put(free, "Climbs", i, 0)
        free.set("Dribble", i)
        free.set("Current", i)
        free.run(ME + "Tell", Command=f"shared\tft\ttake\t{i}")  # (#2684: the room decides; its next row confirms)
        free.set("Dribbling", True)
        free = free.fork(other, free.y + 260)


def build(bp, spec):
    can_play(bp, spec)
    can_take(bp, spec)
    kick(bp)
    poll_input(bp, spec)
