"""The local player's interaction and the web channel's cast geometry."""

import math

import unreal as u

import player_parts as pp

FOLDER = "/Game/Lunden/Generated/RiverFishing"
CONTROL = FOLDER + "/BP_LundenRiverFishing"
ME = pp.class_path(CONTROL) + ":"
SYS = "KismetSystemLibrary:"
ENGINE = "/Script/Engine."
HAND = pp.class_path("/Game/Lunden/Player/BPC_LundenHand")
REST = pp.class_path("/Game/Lunden/Player/BPC_LundenRest")
UI = pp.class_path("/Game/Lunden/UI/BPC_LundenUI")
HUD = pp.class_path("/Game/Lunden/UI/WBP_LundenHud")
FURNITURE = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
METHODS = ("InputAllowed", "ClearSight", "AimedAt", "CastTarget")


def xyz(values):
    return ",".join(str(float(value)) for value in values)


def add(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def subtract(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def scale(g, vector, scalar):
    # Explicit vector pins preserve fractional factors through Blueprint reconstruction.
    factors = g.op("MakeVector", X=scalar, Y=scalar, Z=scalar)
    return g.op("Multiply_VectorVector", A=vector, B=factors)


def horizontal(g, vector):
    return g.op("Multiply_VectorVector", A=vector, B="1,1,0")


def z(g, vector):
    return g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=vector)


def with_z(g, vector, height):
    return add(g, horizontal(g, vector), g.op("MakeVector", X=0, Y=0, Z=height))


def not_(g, value):
    return g.op("Not_PreBool", A=value)


def and_(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def valid(g, value):
    return g.pure(SYS + "IsValid", Object=value)


def controller(g):
    return g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)


def pawn(g):
    return g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)


def camera(g):
    return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)


def eye(g):
    return g.pure("PlayerCameraManager:GetCameraLocation", camera(g))


def view(g):
    return g.pure("PlayerCameraManager:GetCameraRotation", camera(g))


def forward(g):
    return g.op("GetForwardVector", InRot=view(g))


def location(g, actor):
    return g.pure("Actor:K2_GetActorLocation", actor)


def game_time(g):
    return g.pure("GameplayStatics:GetTimeSeconds")


def typed_component(g, owner, path):
    value = g.pure("Actor:GetComponentByClass", owner, ComponentClass=path)
    return g.cast(value, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, path))


def input_allowed(bp):
    g, p = pp.function(bp, "InputAllowed", [("CheckHandUse", pp.BOOL)], [("Allowed", pp.BOOL)])

    def require(condition):
        g.fork(g.branch(condition), g.y + 400).ret(Allowed=False)

    pc, who = controller(g), pawn(g)
    require(valid(g, who))
    require(not_(g, g.get("bShowMouseCursor", ENGINE + "PlayerController", pc)))
    require(not_(g, g.pure("Controller:IsMoveInputIgnored", pc)))
    movement = g.get("CharacterMovement", ENGINE + "Character", who)
    require(g.pure("NavMovementComponent:IsMovingOnGround", movement))
    rest = typed_component(g, who, REST)
    require(g.op("Less_IntInt", A=g.get("Spot", REST, rest), B=0))
    hand = typed_component(g, who, HAND)
    require(g.op("Less_IntInt", A=g.get("Held", HAND, hand), B=0))
    used = g.op("GreaterEqual_DoubleDouble", A=g.get("LastUse", HAND, hand), B=game_time(g))
    require(not_(g, and_(g, p["CheckHandUse"], used)))
    ui = typed_component(g, pc, UI)
    hud = g.get("Hud", UI, ui)
    require(valid(g, hud))
    require(not_(g, g.get("MeasureActive", HUD, hud)))
    furniture_class = u.load_class(None, FURNITURE)
    if furniture_class:
        manager = g.pure("GameplayStatics:GetActorOfClass", ActorClass=FURNITURE)
        missing = g.fork(g.branch(valid(g, manager)), g.y + 550)
        manager = g.cast(manager, ["CastToActor"], u.Actor.static_class(), furniture_class)
        require(not_(g, g.get("Editing", FURNITURE, manager)))
        missing.ret(Allowed=True)
    g.ret(Allowed=True)


def clear_sight(bp):
    g, p = pp.function(bp, "ClearSight", [("From", pp.VEC), ("To", pp.VEC)], [("Clear", pp.BOOL)])
    if not g.g.add_local_variable("Ignore", pp.array(ACTOR), ""):
        raise RuntimeError("Could not add the fishing trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_Add", TargetArray=ignored, NewItem=pawn(g))
    obstruction = g.pure(SYS + "LineTraceSingle", Start=p["From"], End=p["To"], TraceChannel="TraceTypeQuery1",
                         bTraceComplex=True, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    g.ret(Clear=not_(g, obstruction))


def aimed_at(bp):
    """The eye's ray within `Radius` of the item's middle, or (#2696) of its origin: a rod laid on a river bank may have
    its middle in the slope while its grip lies on the ground."""
    g, p = pp.function(bp, "AimedAt", [("Item", ACTOR), ("Radius", pp.REAL)], [("Aimed", pp.BOOL)])
    box = g.node_of("Actor:GetActorBounds", p["Item"], bOnlyCollidingComponents=False)

    def aimed(c, point):
        origin, ray = eye(c), forward(c)
        relative = subtract(c, point, origin)
        along = c.op("Dot_VectorVector", A=relative, B=ray)
        miss = c.op("VSize", A=subtract(c, relative, scale(c, ray, along)))
        in_range = c.op("InRange_FloatFloat", Value=along, Min=0, Max=240, InclusiveMin=False, InclusiveMax=True)
        return and_(c, in_range, c.op("LessEqual_DoubleDouble", A=miss, B=p["Radius"]))

    def by_grip(c):
        grip = add(c, location(c, p["Item"]), "0,0,12")
        c.fork(c.branch(aimed(c, grip)), c.y + 300).ret(Aimed=False)
        sight = c.node_of(ME + "ClearSight", From=eye(c), To=grip)
        c.ret(Aimed=pp.out(sight, "Clear"))

    # Thin props can rest partly in the grass. Trace to their reachable space just above the mesh.
    middle = add(g, pp.out(box, "Origin"), "0,0,12")
    by_grip(g.fork(g.branch(aimed(g, middle)), 500))
    seen = g.node_of(ME + "ClearSight", From=eye(g), To=middle)
    by_grip(g.fork(g.branch(pp.out(seen, "Clear")), 1100))
    g.ret(Aimed=True)


def cast_target(bp, spec):
    """The web's aim(): the eye's ray on the river's surface (the water line where the eye stands in the river frame),
    within cast.min..max m horizontally (a longer look is shortened to max), and not within `edge` of a bank (#2696: the
    whole river, RiverProject over the exported centre line)."""
    g, _ = pp.function(bp, "CastTarget", outputs=[("Valid", pp.BOOL), ("Point", pp.VEC)])

    def require(condition):
        g.fork(g.branch(condition), g.y + 450).ret(Valid=False)

    cast = spec["cast"]
    origin, ray = eye(g), forward(g)
    at_eye = g.node_of(ME + "RiverProject", Point=origin)
    surface, down = pp.out(at_eye, "Water"), z(g, ray)
    require(g.op("Less_DoubleDouble", A=down, B=-.01))
    require(g.op("Greater_DoubleDouble", A=z(g, origin), B=surface))
    dz = g.op("Subtract_DoubleDouble", A=surface, B=z(g, origin))
    reach = g.op("Divide_DoubleDouble", A=dz, B=down)
    movement = horizontal(g, scale(g, ray, reach))
    distance = g.op("VSize", A=movement)
    require(g.op("GreaterEqual_DoubleDouble", A=distance, B=cast["minCm"]))
    ratio = g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=cast["maxCm"], B=distance))
    landing = add(g, origin, scale(g, movement, ratio))
    there = g.node_of(ME + "RiverProject", Point=landing)
    open_water = g.op("Subtract_DoubleDouble", A=pp.out(there, "Half"), B=cast["edgeCm"])
    require(g.op("LessEqual_DoubleDouble", A=pp.out(there, "Abs"), B=open_water))
    point = with_z(g, landing, pp.out(there, "Water"))
    sight = g.node_of(ME + "ClearSight", From=origin, To=add(g, point, "0,0,1"))
    require(pp.out(sight, "Clear"))
    g.ret(Valid=True, Point=point)


def build(bp, spec):
    """Before cast_target, which needs RiverProject (river_fishing_species)."""
    input_allowed(bp)
    clear_sight(bp)
    aimed_at(bp)
