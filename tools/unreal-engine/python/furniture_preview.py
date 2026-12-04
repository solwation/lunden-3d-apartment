"""Normal camera picking, floor preview and placement for shared furnishings (#2339)."""

import unreal as u

import build_network as network
from build_network_peers import local_value
from furniture_edit_graph import ME, K, S
import player_parts as pp

ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
COLLISION = "TraceTypeQuery1"  # Visibility, like Hand.Look
HAND = "/Game/Lunden/Player/BPC_LundenHand"
REST = "/Game/Lunden/Player/BPC_LundenRest"
FUNCTIONS = ("ShowPreview", "CancelPreview", "RotatePreview", "Aim", "RefreshPreview", "Busy", "TryFurniture")
VARIABLES = {
    "PreviewRoot": ACTOR, "FurnitureParts": pp.array(ACTOR), "PreviewParts": pp.array(ACTOR),
    "Previewing": pp.BOOL, "ValidSpot": pp.BOOL, "FloorZ": pp.REAL, "FloorLift": pp.REAL,
    "PlanMax": pp.VEC, "Footprint": pp.VEC, "FootprintOffset": pp.VEC, "AimActors": pp.array(ACTOR),
    "Reach": pp.REAL, "Grid": pp.REAL, "TurnStep": pp.REAL, "Turn": pp.REAL,
    "BaseRevision": pp.BP.get_basic_type_by_name("int64"), "BaseRotation": pp.ROT,
}


def vector(g, value):
    node = g.call("KismetMathLibrary:BreakVector")
    pp.feed(node, "InVec", value)
    return [pp.out(node, axis) for axis in "XYZ"]


def both(g, *parts):
    result = parts[0]
    for part in parts[1:]:
        result = g.op("BooleanAND", A=result, B=part)
    return result


def negate(g, value):
    return g.op("Not_PreBool", A=value)


def inside(g, value, low, high):
    return g.op("InRange_FloatFloat", Value=value, Min=low, Max=high, InclusiveMin=True, InclusiveMax=True)


def snap(g, value):
    steps = g.op("Round", A=g.op("Divide_DoubleDouble", A=value, B=g.get("Grid")))
    return g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=steps), B=g.get("Grid"))


def trace(g, kind, start, end, complex_surface=False, **options):
    return g.node_of(K + kind, Start=start, End=end, TraceChannel=COLLISION, bTraceComplex=complex_surface,
                     ActorsToIgnore=g.get("AimActors"), DrawDebugType="None", bIgnoreSelf=True, **options)


def hit_field(g, hit, *fields):
    node = g.call("GameplayStatics:BreakHitResult")
    pp.feed(node, "Hit", hit)
    return [pp.out(node, field) for field in fields]


def visibility(bp):
    g, p = pp.function(bp, "ShowPreview", [("Show", pp.BOOL)])
    part, _, done = g.loop(g.get("PreviewParts"))
    g.run("Actor:SetActorHiddenInGame", part, bNewHidden=negate(g, p["Show"]))
    original = g.fork(done, 400)
    part, _, _ = original.loop(original.get("FurnitureParts"))
    original.run("Actor:SetActorHiddenInGame", part, bNewHidden=p["Show"])

    g, _ = pp.function(bp, "CancelPreview")
    g.set("Previewing", False)
    g.set("ValidSpot", False)
    g.run(ME + "ShowPreview", Show=False)

    g, _ = pp.function(bp, "RotatePreview")
    missing = g.branch(g.get("Previewing"))
    g.fork(missing, 330).run(ME + "Notice", Text="Välj växten först.")
    g.branch(network.empty(g, g.get("EditToken")))
    g.set("Turn", g.op("Add_DoubleDouble", A=g.get("Turn"), B=g.get("TurnStep")))


def aim(bp):
    results = [("Point", pp.VEC), ("Normal", pp.VEC), ("HitActor", ACTOR), ("Hit", pp.BOOL)]
    g, p = pp.function(bp, "Aim", [("IgnoreFurniture", pp.BOOL)], results)
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    missing = g.branch(g.pure(K + "IsValid", Object=pawn))
    g.fork(missing, 420).ret(Hit=False)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("AimActors"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("AimActors"), NewItem=pawn)
    simple = g.branch(p["IgnoreFurniture"])
    g.run("KismetArrayLibrary:Array_Append", TargetArray=g.get("AimActors"), SourceArray=g.get("FurnitureParts"))
    simple_path = g.fork(simple, 640)
    # Both rays use the same camera. The move ray skips the uncommitted object's originals.
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(simple_path.exec, pp.inp(merge, "execute"))
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=cam)
    forward = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    end = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=forward, B=g.get("Reach")))
    # Imported decorative meshes have a visible surface but may lack simple collision.
    # Floor placement and textile aim still use the authored simple room collision.
    ray = trace(g, "LineTraceSingle", eye, end, complex_surface=negate(g, p["IgnoreFurniture"]))
    point, normal, actor = hit_field(g, pp.out(ray, "OutHit"), "ImpactPoint", "ImpactNormal", "HitActor")
    g.ret(Point=point, Normal=normal, HitActor=actor, Hit=pp.out(ray, "ReturnValue"))


def destination(bp):
    g, _ = pp.function(bp, "RefreshPreview")
    g.branch(g.get("Previewing"))
    g.branch(network.empty(g, g.get("EditToken")))
    g.set("ValidSpot", False)
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    hit = g.branch(pp.out(ray, "Hit"))
    g.fork(hit, 400).run(ME + "ShowPreview", Show=False)
    _, _, up = vector(g, pp.out(ray, "Normal"))
    px, py, pz = vector(g, pp.out(ray, "Point"))
    floor = g.get("FloorZ")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    _, _, centre = vector(g, g.pure("Actor:K2_GetActorLocation", target=pawn))
    capsule = g.get("CapsuleComponent", "/Script/Engine.Character", pawn)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=capsule)
    feet = g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=centre, B=half), B=floor)
    mx, my, _ = vector(g, g.get("PlanMax"))
    sx, sy = snap(g, px), snap(g, py)
    floor_hit = g.op("Subtract_DoubleDouble", A=pz, B=floor)
    allowed = g.branch(both(g, g.op("GreaterEqual_DoubleDouble", A=up, B=0.9),
                            inside(g, floor_hit, -2, 4), inside(g, feet, -5, 5),
                            inside(g, sx, 20, g.op("Subtract_DoubleDouble", A=mx, B=20)),
                            inside(g, sy, -200, g.op("Add_DoubleDouble", A=my, B=500))))
    g.fork(allowed, 680).run(ME + "ShowPreview", Show=False)
    at = local_value(g, "NewLocation", pp.VEC, g.op("MakeVector", X=sx, Y=sy,
                     Z=g.op("Add_DoubleDouble", A=floor, B=g.get("FloorLift"))))
    turn = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.get("Turn"))
    angle = local_value(g, "NewRotation", VARIABLES["BaseRotation"],
                        g.op("ComposeRotators", A=g.get("BaseRotation"), B=turn))
    box_centre = g.op("Add_VectorVector", A=at, B=g.op("GreaterGreater_VectorRotator", A=g.get("FootprintOffset"), B=angle))
    # A shallow box at the base prevents a preview crossing a wall on the snap grid.
    # Trace upward a fraction of a centimetre so the sweep also catches an initial overlap.
    box_end = g.op("Add_VectorVector", A=box_centre, B="0,0,0.2")
    blocked = trace(g, "BoxTraceSingle", box_centre, box_end, HalfSize=g.get("Footprint"), Orientation=angle)
    overlap = g.branch(negate(g, pp.out(blocked, "ReturnValue")))
    g.fork(overlap, 940).run(ME + "ShowPreview", Show=False)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("PreviewRoot"),
          NewLocation=at, NewRotation=angle, bSweep=False, bTeleport=True)
    g.set("ValidSpot", True)
    g.run(ME + "ShowPreview", Show=True)


def use(bp):
    g, _ = pp.function(bp, "Busy", outputs=[("Busy", pp.BOOL)])
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    missing = g.branch(g.pure(K + "IsValid", Object=pawn))
    g.fork(missing, 300).ret(Busy=True)
    for index, (path, field) in enumerate(((HAND, "Held"), (REST, "Spot")), 1):
        if not u.EditorAssetLibrary.does_asset_exist(path):
            continue
        component = network.component(g, pawn, path)
        unavailable = g.branch(g.pure(K + "IsValid", Object=component))
        g.fork(unavailable, index * 380 + 330).ret(Busy=True)
        active = g.branch(g.op("GreaterEqual_IntInt", A=g.get(field, pp.class_path(path), component), B=0))
        g.ret(Busy=True)
        g = g.fork(active, index * 420)
    g.ret(Busy=False)

    g, _ = pp.function(bp, "TryFurniture", outputs=[("Used", pp.BOOL)])
    inactive = g.branch(g.get("Editing"))
    g.fork(inactive, 420).ret(Used=False)
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    occupied = g.fork(free, 530)
    occupied.run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    occupied.ret(Used=False)
    waiting = g.branch(network.empty(g, g.get("EditToken")))
    g.fork(waiting, 620).ret(Used=True)
    floor = g.branch(g.op("Not_PreBool", A=network.empty(g, g.get("FabricPreview"))))
    g.run(ME + "ConfirmFabric")
    g.ret(Used=True)
    g = g.fork(floor, 730)
    selecting = g.branch(g.get("Previewing"))
    g.run(ME + "RefreshPreview")
    invalid = g.branch(g.get("ValidSpot"))
    blocked = g.fork(invalid, 860)
    blocked.run(ME + "Notice", Text="Sikta på en ledig plats på golvet.")
    blocked.ret(Used=True)
    model = g.get("PreviewRoot")
    location = vector(g, g.pure("Actor:K2_GetActorLocation", target=model))
    rotation = g.op("Conv_RotatorToQuaternion", InRot=g.pure("Actor:K2_GetActorRotation", target=model))
    quat = g.call("KismetMathLibrary:BreakQuat")
    pp.feed(quat, "InQuat", rotation)
    numbers = location + [pp.out(quat, axis) for axis in "XYZW"]
    fields = [g.get("FurnitureId"), g.pure(S + "Conv_Int64ToString", InInt=g.get("BaseRevision"))]
    fields += [g.pure(S + "Conv_DoubleToString", InDouble=number) for number in numbers]
    g.run(ME + "SendEdit", Verb="move", Argument=network.join(g, fields, "\t"))
    g.ret(Used=True)

    begin = g.fork(selecting, 1220)
    ray = begin.run(ME + "Aim", IgnoreFurniture=False)
    target = begin.pure("KismetArrayLibrary:Array_Contains", TargetArray=begin.get("FurnitureParts"),
                        ItemToFind=pp.out(ray, "HitActor"))
    missed = begin.branch(both(begin, pp.out(ray, "Hit"), target))
    show = begin.fork(missed, 1450)
    show.run(ME + "Notice", Text="Sikta på växten för att välja den.")
    show.ret(Used=True)
    begin.set("BaseRevision", begin.get("PieceRevision"))
    begin.set("BaseRotation", begin.pure("Actor:K2_GetActorRotation", target=begin.get("FurnitureActor")))
    begin.set("Turn", 0.0)
    begin.set("Previewing", True)
    begin.run(ME + "Notice", Text="Sikta på en ny plats. E placerar växten.")
    begin.ret(Used=True)
