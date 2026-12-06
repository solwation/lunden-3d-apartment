"""Local input only when the campus ball is the active target."""

import unreal as u

import pad_input
import player_parts as pp
from football_roll import ME, add, both, delta, either, scaled, sub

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
    g, _ = pp.function(bp, "CanTake", outputs=[("Allowed", pp.BOOL)])
    location = g.pure("Actor:K2_GetActorLocation", g.get("Ball"))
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


def kick(bp):
    g, p = pp.function(bp, "Kick", [("Speed", pp.REAL)])
    g.set("Dribbling", False)
    g.set("Velocity", scaled(g, heading(g), p["Speed"]))


def poll_input(bp, spec):
    g, _ = pp.function(bp, "PollInput")
    use = key(g, "E")
    primary, secondary = key(g, "LeftMouseButton"), key(g, "RightMouseButton")
    g.branch(either(g, use, either(g, primary, secondary)))
    allowed = g.node_of(ME + "CanPlay")
    g.branch(pp.out(allowed, "Allowed"))
    free = g.fork(g.branch(g.get("Dribbling")), 450)
    keep = g.fork(g.branch(use), 240)
    g.set("Dribbling", False)
    g.set("Velocity", "0,0,0")
    keep.branch(either(keep, primary, secondary))
    pass_speed, kick_speed = spec["play"]["speedsCm"]
    speed = keep.op("SelectFloat", A=kick_speed, B=pass_speed, bPickA=primary)
    keep.run(ME + "Kick", Speed=speed)
    free.branch(use)
    target = free.node_of(ME + "CanTake")
    free.branch(pp.out(target, "Allowed"))
    free.set("Velocity", "0,0,0")
    free.set("Dribbling", True)


def build(bp, spec):
    can_play(bp, spec)
    can_take(bp, spec)
    kick(bp)
    poll_input(bp, spec)
