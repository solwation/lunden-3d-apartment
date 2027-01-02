"""Normal camera picking, floor and wall previews, groups and placement for shared furnishings (#2339, #2647).

Each receiver previews its own piece. `Anchor` follows src/rearrange.js `update`: 0 stands on the floor, 1 hangs on a
wall (`piece.picture`), 2 is placed on a support (`usesSupport`) and is, for now, only carried by the piece below it.
A floor piece carries the receivers whose piece stands on its top (src/furnituregroups.js `groupFor`/`onTop`): their
previews follow the carrier's preview and their poses are written in the same revision-checked operation."""

import unreal as u

import build_network as network
from build_network_peers import local_value, string_eq
from furniture_edit_graph import ME, K, S, remote
import player_parts as pp
import river_material

ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
COLLISION = "TraceTypeQuery1"  # Visibility, like Hand.Look
HAND = "/Game/Lunden/Player/BPC_LundenHand"
RUG_SLACK = 2.0  # cm, src/rugs.js rugSupport margin 0.02 m (a rug laid up to a wall carries the headboard against it)
REST = "/Game/Lunden/Player/BPC_LundenRest"
FUNCTIONS = ("ShowPreview", "ShowGroup", "PlaceMembers", "CancelPreview", "RotatePreview", "Aim", "RectsFit", "FloorSpot", "WallSpot",
             "AimedSpot", "TintParts", "TintPreview",
             "RefreshPreview", "Busy", "GatherMembers", "RugLift", "AddRugRows", "BeginPiece", "PlacePiece", "RestorePiece", "UseFurniture",
             "TryFurniture")
VARIABLES = {
    "PreviewRoot": ACTOR, "FurnitureParts": pp.array(ACTOR), "PreviewParts": pp.array(ACTOR),
    "Previewing": pp.BOOL, "ValidSpot": pp.BOOL, "FloorZ": pp.REAL, "FloorLift": pp.REAL, "FloorRest": pp.REAL, "OnRugs": pp.BOOL,
    "RugBest": pp.REAL, "RugAll": pp.BOOL, "RugRows": pp.array(pp.STRING), "RugOld": pp.array(pp.REAL),
    "PlanMax": pp.VEC, "Footprint": pp.VEC, "FootprintOffset": pp.VEC, "AimActors": pp.array(ACTOR),
    # #3182: what a rug must hold (the web's footprint rectangles, furniture_layout.rug_foot), not the trace box above
    "RugFoot": pp.VEC, "RugFootOffset": pp.VEC,
    "Reach": pp.REAL, "Grid": pp.REAL, "TurnStep": pp.REAL, "Turn": pp.REAL,
    "BaseRevision": pp.BP.get_basic_type_by_name("int64"), "BaseRotation": pp.ROT,
    # #2647
    "Anchor": pp.INT, "Level": pp.INT, "CrossLevels": pp.BOOL, "Floors": pp.array(pp.REAL), "Ceilings": pp.array(pp.REAL),
    "HomeLocation": pp.VEC, "HomeRotation": pp.ROT, "SupportMin": pp.VEC, "SupportMax": pp.VEC, "BaseDrop": pp.REAL,
    "Restoring": pp.BOOL, "PieceName": pp.STRING, "WallGap": pp.REAL, "IsHub": pp.BOOL, "LastUse": pp.REAL,
    # #3521: which way a wall piece in hand faced last; the preview's colour now: 0 not set, 1 white, 2 red
    "Facing": pp.VEC, "Tinted": pp.INT,
}
# One press of E reaches UseFurniture in up to three successive frames (#2647: select, then place, then "Väntar"), so
# the hub ignores a use this soon after the previous one. The web acts once per keydown (*guess*: shorter than a
# deliberate second press, longer than a few frames).
USE_REPEAT = 0.25
INSTANCE_FIELDS = ("Anchor", "Level", "CrossLevels", "Floors", "Ceilings", "HomeLocation", "HomeRotation", "SupportMin",
                   "SupportMax", "BaseDrop", "PieceName", "WallGap", "IsHub", "FloorRest", "OnRugs", "RugFoot", "RugFootOffset")
# #3521: src/config.js REARRANGE.good/bad (sRGB) and ahead (m): the preview is white where the piece can stand and red where it cannot,
# and where the aim meets nothing a wall piece is shown this far ahead
GOOD, BAD, AHEAD = 0xffffff, 0xff2a1a, 300.0
WALL_TAGS = ("kind:wall", "kind:collision", "kind:structure")  # import_world.py tags; furniture is kind:furniture/part


def tint(colour):
    """(R, G, B) for the unlit preview material (furniture_layout.ghost_material) so that the screen shows the web's colour."""
    linear = [(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in ((colour >> shift & 255) / 255 for shift in (16, 8, 0))]
    return [round(c * river_material.display_gain(), 4) for c in linear]


def vector(g, value):
    node = g.call("KismetMathLibrary:BreakVector")
    pp.feed(node, "InVec", value)
    return [pp.out(node, axis) for axis in "XYZ"]


def both(g, *parts):
    result = parts[0]
    for part in parts[1:]:
        result = g.op("BooleanAND", A=result, B=part)
    return result


def either(g, *parts):
    result = parts[0]
    for part in parts[1:]:
        result = g.op("BooleanOR", A=result, B=part)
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


def feet_height(g):
    """The player's feet above the world origin (the capsule's bottom)."""
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    _, _, centre = vector(g, g.pure("Actor:K2_GetActorLocation", target=pawn))
    capsule = g.get("CapsuleComponent", "/Script/Engine.Character", pawn)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=capsule)
    return g.op("Subtract_DoubleDouble", A=centre, B=half)


def rows_variable(g):
    """The function's own list of rows for one write (FurnitureMove.ManyFromUnreal), emptied here."""
    if not g.g.add_local_variable("Rows", pp.array(pp.STRING), ""):
        raise RuntimeError("Could not add local Rows")
    rows = pp.out(g.at(g.g.add_get_local_variable_node("Rows")), "Rows")
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=rows)
    return rows


def pose_row(c, rows, piece_id, revision, model, lift=0.0):
    x, y, z = vector(c, c.pure("Actor:K2_GetActorLocation", target=model))
    if lift:
        z = c.op("Add_DoubleDouble", A=z, B=lift)
    rotation = c.op("Conv_RotatorToQuaternion", InRot=c.pure("Actor:K2_GetActorRotation", target=model))
    quat = c.call("KismetMathLibrary:BreakQuat")
    pp.feed(quat, "InQuat", rotation)
    fields = [piece_id, c.pure(S + "Conv_Int64ToString", InInt=revision)]
    fields += [c.pure(S + "Conv_DoubleToString", InDouble=number) for number in [x, y, z] + [pp.out(quat, axis) for axis in "XYZW"]]
    c.run("KismetArrayLibrary:Array_Add", TargetArray=rows, NewItem=network.join(c, fields, "\t"))


def visibility(bp):
    g, p = pp.function(bp, "ShowPreview", [("Show", pp.BOOL)])
    part, _, done = g.loop(g.get("PreviewParts"))
    g.run("Actor:SetActorHiddenInGame", part, bNewHidden=negate(g, p["Show"]))
    original = g.fork(done, 400)
    part, _, restored = original.loop(original.get("FurnitureParts"))
    original.run("Actor:SetActorHiddenInGame", part, bNewHidden=p["Show"])

    # #3503: the drawing paper lies on its desk since the game began (drawing_hand.py desk_sheet), not in FurnitureParts
    paper = original.fork(restored, 800)
    part, _, restored = paper.loop(paper.pure("Actor:GetAttachedActors", target=paper.get("FurnitureActor"), result="OutActors",
                                              bResetArray=True, bRecursivelyIncludeAttachedActors=False))
    paper.branch(paper.pure("Actor:ActorHasTag", target=part, Tag="drawing:desk-sheet"))
    paper.run("Actor:SetActorHiddenInGame", part, bNewHidden=p["Show"])

    restored = paper.fork(restored, 1200)
    restored.branch(negate(restored, p["Show"]))
    restored.set("Tinted", 0)  # (other parts may be shown the next time: furniture_shape.py)
    restored.branch(restored.get("DeskOn"))
    restored.run(ME + "UpdateLoftBed")

    g, p = pp.function(bp, "ShowGroup", [("Show", pp.BOOL)])
    g.run(ME + "ShowPreview", Show=p["Show"])
    member, _, _ = g.loop(g.get("Members"))
    g.run(ME + "ShowPreview", target=member, Show=p["Show"])

    # The carried pieces keep their pose relative to the carrier (src/rearrange.js confirm: delta × matrixWorld).
    g, _ = pp.function(bp, "PlaceMembers")
    carrier = g.pure("Actor:GetTransform", target=g.get("FurnitureActor"))
    preview = g.pure("Actor:GetTransform", target=g.get("PreviewRoot"))
    member, _, _ = g.loop(g.get("Members"))
    own = g.pure("Actor:GetTransform", target=remote(g, member, "FurnitureActor"))
    relative = g.op("MakeRelativeTransform", A=own, RelativeTo=carrier)
    g.run("Actor:K2_SetActorTransform", remote(g, member, "PreviewRoot"),
          NewTransform=g.op("ComposeTransforms", A=relative, B=preview), bSweep=False, bTeleport=True)

    g, _ = pp.function(bp, "CancelPreview")
    g.set("Previewing", False)
    g.set("ValidSpot", False)
    g.set("Restoring", False)
    g.run(ME + "ShowGroup", Show=False)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Members"))
    g.set("MoveChoices", "")  # #3496

    g, _ = pp.function(bp, "RotatePreview")
    g.branch(g.get("Previewing"))
    g.branch(network.empty(g, g.get("EditToken")))
    g.branch(negate(g, g.get("Restoring")))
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
    member, _, carried = g.loop(g.get("Members"))
    g.run("KismetArrayLibrary:Array_Append", TargetArray=g.get("AimActors"),
          SourceArray=remote(g, member, "FurnitureParts"))
    simple_path = g.fork(simple, 640)
    # Both rays use the same camera. The move ray skips the uncommitted group's originals.
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.exec = carried
    g.step(merge)
    pp.link(simple_path.exec, pp.inp(merge, "execute"))
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=cam)
    forward = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    end = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=forward, B=g.get("Reach")))
    # Imported decorative meshes have a visible surface but may lack simple collision.
    # Floor and wall placement and textile aim still use the authored simple room collision.
    ray = trace(g, "LineTraceSingle", eye, end, complex_surface=negate(g, p["IgnoreFurniture"]))
    point, normal, actor = hit_field(g, pp.out(ray, "OutHit"), "ImpactPoint", "ImpactNormal", "HitActor")
    g.ret(Point=point, Normal=normal, HitActor=actor, Hit=pp.out(ray, "ReturnValue"))


def rects_fit(bp):
    """RectsFit(At, Turn): src/rearrange.js fits, the footprint's rectangles of a piece that stands there against what AimActors
    does not pass over (#3514)."""
    g, p = pp.function(bp, "RectsFit", [("At", pp.VEC), ("Turn", pp.ROT)], [("Fits", pp.BOOL)])
    half, i, done = g.loop(g.get("BlockHalf"))
    w, d, _ = vector(g, half)
    x, y, _ = vector(g, g.item(g.get("BlockOffset"), i))
    middle = g.op("MakeVector", X=x, Y=y, Z=vector(g, g.get("FootprintOffset"))[2])
    centre = g.op("Add_VectorVector", A=p["At"], B=g.op("GreaterGreater_VectorRotator", A=middle, B=p["Turn"]))
    size = g.op("MakeVector", X=g.op("Subtract_DoubleDouble", A=w, B=1), Y=g.op("Subtract_DoubleDouble", A=d, B=1), Z=vector(g, g.get("Footprint"))[2])
    wall = trace(g, "BoxTraceSingle", centre, g.op("Add_VectorVector", A=centre, B=g.op("MakeVector", X=0, Y=0, Z=0.2)), HalfSize=size, Orientation=p["Turn"])
    g.branch(pp.out(wall, "ReturnValue"))
    g.ret(Fits=False)
    g.fork(done, 700).ret(Fits=True)


def floor_pose(g, sx, sy):
    """Where the piece stands at the snapped point: src/rearrange.js floor + floorRest + rugFor (#2845; a rug's own lift is none)."""
    floor = g.get("FloorZ")
    turn = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.get("Turn"))
    angle = local_value(g, "NewRotation", pp.ROT, g.op("ComposeRotators", A=g.get("BaseRotation"), B=turn))
    rug = g.run(ME + "RugLift", At=g.op("MakeVector", X=sx, Y=sy, Z=floor), Angle=angle)
    at = local_value(g, "NewLocation", pp.VEC, g.op("MakeVector", X=sx, Y=sy, Z=g.op("Add_DoubleDouble", A=floor, B=g.op(
        "Add_DoubleDouble", A=g.get("FloorRest"), B=pp.out(rug, "Lift")))))
    return at, angle


def wall_pose(g, point, normal):
    at = g.op("Add_VectorVector", A=point, B=g.op("Multiply_VectorFloat", A=normal, B=g.get("WallGap")))
    facing = g.op("MakeRotFromYZ", Y=normal, Z=g.op("MakeVector", X=0, Y=0, Z=1))
    # The web turns a picture by +45 degrees about its facing (local +Z); in the exported Unreal basis that axis is the
    # actor's local Y and the same turn is a positive pitch. Turn accumulates TurnStep, the reflected floor yaw step.
    turn = g.op("MakeRotator", Roll=0, Pitch=g.op("Multiply_DoubleDouble", A=g.get("Turn"), B=-1.0), Yaw=0)
    return at, g.op("ComposeRotators", A=turn, B=facing)


def show_at(g, at, angle):
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("PreviewRoot"), NewLocation=at, NewRotation=angle, bSweep=False, bTeleport=True)


def aimed_spot(bp):
    """AimedSpot (#3521): src/rearrange.js showInvalid: where the piece is shown while it cannot stand there, so that it never
    vanishes: what the aim meets, or a little ahead, with the same grid, turn and rug lift as a place that works. It only moves
    the preview; ValidSpot stays false, so PlacePiece never sends it."""
    g, _ = pp.function(bp, "AimedSpot")
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    hit = pp.out(ray, "Hit")
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=cam)
    forward = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    on_wall = g.branch(g.op("EqualEqual_IntInt", A=g.get("Anchor"), B=1))

    _, _, nz = vector(g, pp.out(ray, "Normal"))
    upright = g.op("BooleanAND", A=hit, B=g.op("Less_DoubleDouble", A=g.op("Abs", A=nz), B=0.1))
    fx, fy, _ = vector(g, forward)
    back = g.op("Normal", A=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=fx, B=-1.0), Y=g.op("Multiply_DoubleDouble", A=fy, B=-1.0), Z=0))
    # off the wall it keeps facing as it did there, until one looks elsewhere
    kept = g.op("Greater_DoubleDouble", A=g.op("Dot_VectorVector", A=g.get("Facing"), B=back), B=0.2)
    g.set("Facing", g.op("SelectVector", A=pp.out(ray, "Normal"), B=g.op("SelectVector", A=g.get("Facing"), B=back, bPickA=kept), bPickA=upright))
    ahead = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=forward, B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=AHEAD)))
    x, y, z = vector(g, g.op("SelectVector", A=pp.out(ray, "Point"), B=ahead, bPickA=hit))
    feet = feet_height(g)
    top = g.op("Add_DoubleDouble", A=feet, B=g.op("Subtract_DoubleDouble", A=g.item(g.get("Ceilings"), g.get("Level")), B=20.0))
    height = g.op("FClamp", Value=z, Min=g.op("Add_DoubleDouble", A=feet, B=20.0), Max=top)
    show_at(g, *wall_pose(g, g.op("MakeVector", X=x, Y=y, Z=height), g.get("Facing")))

    g = g.fork(on_wall, 900)
    far = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=forward, B=g.get("Reach")))
    x, y, _ = vector(g, g.op("SelectVector", A=pp.out(ray, "Point"), B=far, bPickA=hit))
    at, angle = floor_pose(g, snap(g, x), snap(g, y))
    # on another storey than its own (out of Förrådet): on the floor one stands on
    floor, feet = g.get("FloorZ"), feet_height(g)
    here = inside(g, g.op("Subtract_DoubleDouble", A=feet, B=floor), -50, 200)
    rise = g.op("SelectFloat", A=0.0, B=g.op("Subtract_DoubleDouble", A=feet, B=floor), bPickA=here)
    show_at(g, g.op("Add_VectorVector", A=at, B=g.op("MakeVector", X=0, Y=0, Z=rise)), angle)


def tint_preview(bp):
    """TintPreview(Fits): white where it can stand, red where it cannot (#3521), for the piece and what it carries."""
    g, p = pp.function(bp, "TintParts", [("Fits", pp.BOOL)])
    state = g.op("SelectInt", A=1, B=2, bPickA=p["Fits"])
    g.branch(g.op("NotEqual_IntInt", A=g.get("Tinted"), B=state))
    g.set("Tinted", state)
    (r1, g1, b1), (r2, g2, b2) = tint(GOOD), tint(BAD)
    colour = g.op("SelectVector", A=g.op("MakeVector", X=r1, Y=g1, Z=b1), B=g.op("MakeVector", X=r2, Y=g2, Z=b2), bPickA=p["Fits"])
    part, _, _ = g.loop(g.get("PreviewParts"))
    mesh = g.pure("Actor:GetComponentByClass", target=part, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(g.pure(K + "IsValid", Object=mesh))
    g.run("MeshComponent:SetVectorParameterValueOnMaterials", target=mesh, ParameterName="Colour", ParameterValue=colour)

    g, p = pp.function(bp, "TintPreview", [("Fits", pp.BOOL)])
    g.run(ME + "TintParts", Fits=p["Fits"])
    member, _, _ = g.loop(g.get("Members"))
    g.run(ME + "TintParts", target=member, Fits=p["Fits"])


def floor_spot(bp):
    """src/rearrange.js update, floor branch: the aimed floor point on the 10 cm grid, inside the plan, clear of walls."""
    g, _ = pp.function(bp, "FloorSpot", outputs=[("Valid", pp.BOOL)])
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    hit = g.branch(pp.out(ray, "Hit"))
    g.fork(hit, 400).ret(Valid=False)
    _, _, up = vector(g, pp.out(ray, "Normal"))
    px, py, pz = vector(g, pp.out(ray, "Point"))
    floor = g.get("FloorZ")
    feet = g.op("Subtract_DoubleDouble", A=feet_height(g), B=floor)
    mx, my, _ = vector(g, g.get("PlanMax"))
    sx, sy = snap(g, px), snap(g, py)
    floor_hit = g.op("Subtract_DoubleDouble", A=pz, B=floor)
    allowed = g.branch(both(g, g.op("GreaterEqual_DoubleDouble", A=up, B=0.9),
                            inside(g, floor_hit, -2, 4), inside(g, feet, -5, 5),
                            inside(g, sx, 20, g.op("Subtract_DoubleDouble", A=mx, B=20)),
                            inside(g, sy, -200, g.op("Add_DoubleDouble", A=my, B=500))))
    g.fork(allowed, 680).ret(Valid=False)
    at, angle = floor_pose(g, sx, sy)
    box_centre = g.op("Add_VectorVector", A=at, B=g.op("GreaterGreater_VectorRotator", A=g.get("FootprintOffset"), B=angle))
    # A shallow box at the base prevents a preview crossing a wall on the snap grid.
    # Trace upward a fraction of a centimetre so the sweep also catches an initial overlap.
    box_end = g.op("Add_VectorVector", A=box_centre, B="0,0,0.2")
    blocked = trace(g, "BoxTraceSingle", box_centre, box_end, HalfSize=g.get("Footprint"), Orientation=angle)
    # #3514: a piece in a form of its own (furniture_shape.py) by its rectangles, as on the web: the desk for a corner is
    # a triangle, whose whole box would reach through both walls
    form = g.get("ShapeChoice")
    formed = negate(g, either(g, network.empty(g, form), string_eq(g, form, "original")))
    room = g.run(ME + "RectsFit", At=at, Turn=angle)
    overlap = g.branch(either(g, both(g, formed, pp.out(room, "Fits")), negate(g, either(g, formed, pp.out(blocked, "ReturnValue")))))
    g.fork(overlap, 940).ret(Valid=False)
    show_at(g, at, angle)
    g.ret(Valid=True)


def rug_lift(bp):
    """RugLift(At, Angle) -> Lift: src/rugs.js rugSupport over the piece's footprint corners (rearrange.js rugFor): the highest
    rug on this storey that holds all four corners of RugFoot (2 cm slack) lifts it to its top; the hand's rug places (which follow a
    moved rug, furniture_seats.py) give each rug's centre (its top), half size, yaw (the hand's sense) and roundness."""
    g, p = pp.function(bp, "RugLift", [("At", pp.VEC), ("Angle", pp.ROT)], [("Lift", pp.REAL)])
    g.set("RugBest", 0.0)
    none = g.branch(g.get("OnRugs"))
    g.fork(none, 300).ret(Lift=0.0)
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND)), HAND)
    H = pp.class_path(HAND)
    centre, k, done = g.loop(g.get("RugCentre", H, hand))
    cx, cy, cz = vector(g, centre)
    rise = g.op("Subtract_DoubleDouble", A=cz, B=g.get("FloorZ"))
    g.branch(both(g, inside(g, rise, -1, 10), g.op("Greater_DoubleDouble", A=rise, B=g.get("RugBest"))))
    hx, hy, _ = vector(g, g.item(g.get("RugHalf", H, hand), k))
    yaw = g.item(g.get("RugYaw", H, hand), k)
    c, s_ = g.op("DegCos", A=yaw), g.op("DegSin", A=yaw)
    round_one = g.item(g.get("RugRound", H, hand), k)
    g.set("RugAll", True)
    fx, fy, _ = vector(g, g.get("RugFoot"))  # #3182: the web's footprint, not the visible box (the bed's headboard)
    corners = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    for i, (a, b) in enumerate(corners):
        local = g.op("Add_VectorVector", A=g.get("RugFootOffset"), B=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=fx, B=a),
                                                                       Y=g.op("Multiply_DoubleDouble", A=fy, B=b), Z=0))
        px, py, _ = vector(g, g.op("Add_VectorVector", A=p["At"], B=g.op("GreaterGreater_VectorRotator", A=local, B=p["Angle"])))
        dx, dy = g.op("Subtract_DoubleDouble", A=px, B=cx), g.op("Subtract_DoubleDouble", A=py, B=cy)
        rx = g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=c, B=dx), B=g.op("Multiply_DoubleDouble", A=s_, B=dy))
        ry = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=s_, B=dx), B=g.op("Multiply_DoubleDouble", A=c, B=dy))
        square = both(g, g.op("Less_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=rx), B=g.op("Add_DoubleDouble", A=hx, B=RUG_SLACK)),
                      g.op("Less_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=ry), B=g.op("Add_DoubleDouble", A=hy, B=RUG_SLACK)))
        ring = g.op("Less_DoubleDouble", A=g.op("VSizeXY", A=g.op("MakeVector", X=dx, Y=dy, Z=0)), B=g.op("Add_DoubleDouble", A=hx, B=RUG_SLACK))
        g.set("RugAll", g.op("BooleanAND", A=g.get("RugAll"), B=g.op("BooleanOR", A=g.op("BooleanAND", A=round_one, B=ring),
                                                          B=g.op("BooleanAND", A=g.op("Not_PreBool", A=round_one), B=square))))
    g.branch(g.get("RugAll"))
    g.set("RugBest", rise)
    g.fork(done, 1300).ret(Lift=g.get("RugBest"))


def rug_rows(bp):
    """AddRugRows: src/rearrange.js reconcileRugSupport for a rug placed here: every other floor piece standing on the floor
    (at its FloorRest plus the rugs' lift where it stands) gets a row at its rest plus the lift with the rug at its preview
    place, when that differs. The hand's rug places are set to the preview for the question and back after it (the layout
    replay moves them for real, furniture_seats.py). Loose things on the floor are not reconciled here."""
    g, _ = pp.function(bp, "AddRugRows")
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("RugRows"))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("RugOld"))
    g.branch(both(g, g.op("EqualEqual_IntInt", A=g.get("Anchor"), B=0), negate(g, g.get("OnRugs")),
                  g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("RugIndex")), B=0)))
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND)), HAND)
    H = pp.class_path(HAND)

    def lift_of(c, other):
        model = remote(c, other, "FurnitureActor")
        return pp.out(c.run(ME + "RugLift", target=other, At=c.pure("Actor:K2_GetActorLocation", target=model),
                            Angle=c.pure("Actor:K2_GetActorRotation", target=model)), "Lift")

    def place_rugs(c, actor):
        frame = c.pure("Actor:GetTransform", target=actor)
        yaw = pp.out(c.node_of("KismetMathLibrary:BreakRotator", InRot=c.pure("Actor:K2_GetActorRotation", target=actor)), "Yaw")
        home = pp.out(c.node_of("KismetMathLibrary:BreakRotator", InRot=c.get("HomeRotation")), "Yaw")
        spot, n, done = c.loop(c.get("RugIndex"))
        for name, value in (("RugCentre", c.op("TransformLocation", T=frame, Location=c.item(c.get("RugAt"), n))),
                            ("RugYaw", c.op("Subtract_DoubleDouble", A=c.item(c.get("RugYawHome"), n), B=c.op("Subtract_DoubleDouble", A=yaw, B=home)))):
            c.run("KismetArrayLibrary:Array_Set", TargetArray=c.get(name, H, hand), Index=spot, Item=value, bSizeToFit=False)
        return done

    other, _, done = g.loop(g.get("Receivers"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("RugOld"), NewItem=lift_of(g, other))
    g = g.fork(done, 400)
    g = g.fork(place_rugs(g, g.get("PreviewRoot")), 700)
    other, i, done = g.loop(g.get("Receivers"))
    model = remote(g, other, "FurnitureActor")
    old = g.item(g.get("RugOld"), i)
    _, _, z = vector(g, g.pure("Actor:K2_GetActorLocation", target=model))
    rest = g.op("Add_DoubleDouble", A=remote(g, other, "FloorZ"), B=remote(g, other, "FloorRest"))
    standing = g.op("Less_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=g.op("Subtract_DoubleDouble", A=z, B=g.op(
        "Add_DoubleDouble", A=rest, B=old))), B=1.0)
    g.branch(both(g, remote(g, other, "OnRugs"), g.op("EqualEqual_IntInt", A=remote(g, other, "Anchor"), B=0), standing,
                  negate(g, g.pure(S + "EqualEqual_StrStr", A=remote(g, other, "FurnitureId"), B=g.get("FurnitureId")))))
    new = lift_of(g, other)
    rise = g.op("Subtract_DoubleDouble", A=new, B=old)
    g.branch(g.op("Greater_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=rise), B=0.01))

    def row(c, piece, revision, actor):
        x, y, z = vector(c, c.pure("Actor:K2_GetActorLocation", target=actor))
        quat = c.call("KismetMathLibrary:BreakQuat")
        pp.feed(quat, "InQuat", c.op("Conv_RotatorToQuaternion", InRot=c.pure("Actor:K2_GetActorRotation", target=actor)))
        numbers = [x, y, c.op("Add_DoubleDouble", A=z, B=rise)] + [pp.out(quat, axis) for axis in "XYZW"]
        fields = [piece, c.pure(S + "Conv_Int64ToString", InInt=revision)]
        fields += [c.pure(S + "Conv_DoubleToString", InDouble=number) for number in numbers]
        c.run("KismetArrayLibrary:Array_Add", TargetArray=c.get("RugRows"), NewItem=network.join(c, fields, "\t"))

    row(g, remote(g, other, "FurnitureId"), remote(g, other, "PieceRevision"), model)
    # and what stands on it, by the same height (reconcileRugSupport moves groupFor(p); one level here, as GatherMembers' rule)
    carrier = g.pure("Actor:GetTransform", target=model)
    member, _, _ = g.loop(g.get("Receivers"))
    piece = remote(g, member, "FurnitureActor")
    g.branch(both(g, g.pure(K + "IsValid", Object=piece), g.op("NotEqual_IntInt", A=remote(g, member, "Anchor"), B=1),
                  negate(g, g.pure(S + "EqualEqual_StrStr", A=remote(g, member, "FurnitureId"), B=remote(g, other, "FurnitureId")))))
    base = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=piece),
                B=g.op("MakeVector", X=0, Y=0, Z=remote(g, member, "BaseDrop")))
    lx, ly, lz = vector(g, g.op("InverseTransformLocation", T=carrier, Location=base))
    nx, ny, nz = vector(g, remote(g, other, "SupportMin"))
    xx, xy, xz = vector(g, remote(g, other, "SupportMax"))
    g.branch(both(g, inside(g, lx, nx, xx), inside(g, ly, ny, xy), inside(g, lz, nz, xz)))
    row(g, remote(g, member, "FurnitureId"), remote(g, member, "PieceRevision"), piece)
    g = g.fork(done, 1200)
    place_rugs(g, g.get("FurnitureActor"))


def wall_spot(bp):
    """src/rearrange.js update, picture branch: on a wall (horizontal normal), facing out of it, turned about the
    normal by R, inside one storey with 2 cm to spare; a piece that cannot change storey stays on its own."""
    g, _ = pp.function(bp, "WallSpot", outputs=[("Valid", pp.BOOL)])
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    hit = g.branch(pp.out(ray, "Hit"))
    g.fork(hit, 400).ret(Valid=False)
    normal = pp.out(ray, "Normal")
    _, _, nz = vector(g, normal)
    surface = pp.out(ray, "HitActor")
    wall = either(g, *(g.pure("Actor:ActorHasTag", target=surface, Tag=tag) for tag in WALL_TAGS))
    upright = g.branch(both(g, g.op("Less_DoubleDouble", A=g.op("Abs", A=nz), B=0.1), wall))
    g.fork(upright, 620).ret(Valid=False)
    _, _, pz = vector(g, pp.out(ray, "Point"))
    storey = local_value(g, "Storey", pp.INT, -1)
    floor_z, index, found = g.loop(g.get("Floors"))
    top = g.op("Add_DoubleDouble", A=floor_z, B=g.item(g.get("Ceilings"), index))
    g.branch(inside(g, pz, floor_z, top))
    setter = g.at(g.g.add_set_local_variable_node("Storey"))
    g.step(setter)
    pp.feed(setter, "Storey", index)
    g = g.fork(found, 900)
    level = pp.out(g.at(g.g.add_get_local_variable_node("Storey")), "Storey")
    known = g.op("GreaterEqual_IntInt", A=level, B=0)
    own = either(g, g.get("CrossLevels"), g.op("EqualEqual_IntInt", A=level, B=g.get("Level")))
    chosen = g.branch(both(g, known, own))
    g.fork(chosen, 1100).ret(Valid=False)
    base = g.item(g.get("Floors"), level)
    feet = g.op("Subtract_DoubleDouble", A=feet_height(g), B=base)
    present = g.branch(inside(g, feet, -5, 5))  # src/rearrange.js: destination === this.player.level
    g.fork(present, 1300).ret(Valid=False)
    g.set("Facing", normal)
    show_at(g, *wall_pose(g, pp.out(ray, "Point"), normal))
    bounds = g.node_of("GameplayStatics:GetActorArrayBounds", Actors=g.get("PreviewParts"), bOnlyCollidingComponents=False)
    _, _, cz = vector(g, pp.out(bounds, "Center"))
    _, _, ez = vector(g, pp.out(bounds, "BoxExtent"))
    low = g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cz, B=ez), B=base)
    high = g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=cz, B=ez), B=base)
    ceiling = g.op("Subtract_DoubleDouble", A=g.item(g.get("Ceilings"), level), B=2)
    g.ret(Valid=both(g, g.op("GreaterEqual_DoubleDouble", A=low, B=2), g.op("LessEqual_DoubleDouble", A=high, B=ceiling)))


def destination(bp):
    g, _ = pp.function(bp, "RefreshPreview")
    g.branch(g.get("Previewing"))
    g.branch(network.empty(g, g.get("EditToken")))
    g.branch(negate(g, g.get("Restoring")))
    g.set("ValidSpot", False)
    on_wall = g.branch(g.op("EqualEqual_IntInt", A=g.get("Anchor"), B=1))
    spot = g.run(ME + "WallSpot")
    wall_bad = g.branch(pp.out(spot, "Valid"))
    floor = g.fork(on_wall, 300)
    floor_spot_node = floor.run(ME + "FloorSpot")
    floor_bad = floor.branch(pp.out(floor_spot_node, "Valid"))
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(floor.exec, pp.inp(merge, "execute"))
    red = g.fork(wall_bad, 600)
    aimed = red.run(ME + "AimedSpot")  # #3521: shown in red at the aim instead of hidden
    pp.link(floor_bad, pp.inp(aimed, "execute"))
    red.run(ME + "PlaceMembers")
    red.run(ME + "TintPreview", Fits=False)
    red.run(ME + "ShowGroup", Show=True)
    g.run(ME + "PlaceMembers")
    g.set("ValidSpot", True)
    g.run(ME + "TintPreview", Fits=True)
    g.run(ME + "ShowGroup", Show=True)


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

    # src/furnituregroups.js onTop: a piece whose base rests on this piece's top, within supportGap, moves with it.
    # #2845: and what stands on those, in turn (groupFor walks the growing group; the loop reads the length each pass)
    g, _ = pp.function(bp, "GatherMembers")
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Members"))
    g.branch(g.op("EqualEqual_IntInt", A=g.get("Anchor"), B=0))

    def gather(g, carrier_actor, low, high):
        carrier = g.pure("Actor:GetTransform", target=carrier_actor)
        other, _, done = g.loop(g.get("Receivers"))
        model = remote(g, other, "FurnitureActor")
        g.branch(both(g, g.pure(K + "IsValid", Object=model),
                      g.op("NotEqual_IntInt", A=remote(g, other, "Anchor"), B=1),
                      g.op("EqualEqual_BoolBool", A=remote(g, other, "Stored"), B=g.get("Stored")),  # #3485
                      negate(g, g.pure(S + "EqualEqual_StrStr", A=remote(g, other, "FurnitureId"), B=g.get("FurnitureId"))),
                      negate(g, g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("Members"), ItemToFind=other))))
        base = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=model),
                    B=g.op("MakeVector", X=0, Y=0, Z=remote(g, other, "BaseDrop")))
        lx, ly, lz = vector(g, g.op("InverseTransformLocation", T=carrier, Location=base))
        nx, ny, nz = vector(g, low)
        xx, xy, xz = vector(g, high)
        g.branch(both(g, inside(g, lx, nx, xx), inside(g, ly, ny, xy), inside(g, lz, nz, xz)))
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Members"), NewItem=other)
        return done

    done = gather(g, g.get("FurnitureActor"), g.get("SupportMin"), g.get("SupportMax"))
    g = g.fork(done, 700)
    member, _, _ = g.loop(g.get("Members"))
    gather(g, remote(g, member, "FurnitureActor"), remote(g, member, "SupportMin"), remote(g, member, "SupportMax"))

    g, _ = pp.function(bp, "BeginPiece")
    carried = g.branch(g.op("NotEqual_IntInt", A=g.get("Anchor"), B=2))
    held = g.fork(carried, 330)
    held.run(ME + "Notice", Text=network.join(held, [held.get("PieceName"), " följer med möbeln den står på."]))
    g.set("BaseRevision", g.get("PieceRevision"))
    g.set("BaseRotation", g.pure("Actor:K2_GetActorRotation", target=g.get("FurnitureActor")))
    g.set("Turn", 0.0)
    g.set("Restoring", False)
    g.set("Facing", "0,0,0")
    g.run(ME + "GatherMembers")
    g.set("Previewing", True)
    wall = g.branch(g.op("EqualEqual_IntInt", A=g.get("Anchor"), B=1))
    g.run(ME + "Notice", Text=network.join(g, ["Sikta på en vägg. E hänger upp ", g.get("PieceName"), "."]))
    floor = g.fork(wall, 560)
    floor.run(ME + "Notice", Text=network.join(floor, ["Sikta på en ny plats. E placerar ", floor.get("PieceName"), "."]))

    g, _ = pp.function(bp, "PlacePiece")
    fresh = g.branch(negate(g, g.get("Restoring")))
    g.run(ME + "RefreshPreview")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(fresh, pp.inp(merge, "execute"))
    invalid = g.branch(g.get("ValidSpot"))
    blocked = g.fork(invalid, 860)
    wall = blocked.op("EqualEqual_IntInt", A=blocked.get("Anchor"), B=1)
    blocked.run(ME + "Notice", Text=blocked.op("SelectString", A="Sikta på en vägg.", B="Sikta på en ledig plats på golvet.",
                                                bPickA=wall))
    blocked.ret()
    rows = rows_variable(g)
    pose_row(g, rows, g.get("FurnitureId"), g.get("BaseRevision"), g.get("PreviewRoot"))
    member, _, done = g.loop(g.get("Members"))
    pose_row(g, rows, remote(g, member, "FurnitureId"), remote(g, member, "PieceRevision"), remote(g, member, "PreviewRoot"))
    g = g.fork(done, 1150)
    g.run(ME + "AddRugRows")  # #2845: a moved rug lifts or drops the pieces standing on it (reconcileRugSupport)
    row, _, done = g.loop(g.get("RugRows"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=rows, NewItem=row)
    send = g.fork(done, 1300)
    # One operation for the whole group: the launcher sends every row as one `moves` write (src/rearrange.js confirm).
    # #3496: a piece configured to a form that fits here takes the form's choices with it in the same write
    moved, form = send.pure(S + "JoinStringArray", SourceArray=rows, Separator="\t"), send.get("MoveChoices")
    plain = network.empty(send, form)
    send.run(ME + "SendEdit", Verb=send.op("SelectString", A="move", B="reshape", bPickA=plain),
             Argument=send.op("SelectString", A=moved, B=network.join(send, [form, moved], "\t"), bPickA=plain))

    # src/rearrange.js restoreOriginal: the selected piece returns to its exported pose, carrying its group.
    g, _ = pp.function(bp, "RestorePiece")
    g.branch(g.get("Previewing"))
    g.branch(network.empty(g, g.get("EditToken")))
    g.set("Restoring", True)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("PreviewRoot"), NewLocation=g.get("HomeLocation"),
          NewRotation=g.get("HomeRotation"), bSweep=False, bTeleport=True)
    g.run(ME + "PlaceMembers")
    g.set("ValidSpot", True)
    g.run(ME + "TintPreview", Fits=True)
    g.run(ME + "ShowGroup", Show=True)
    g.run(ME + "PlacePiece")

    import furniture_configure
    furniture_configure.build(bp)  # #3496

    g, _ = pp.function(bp, "UseFurniture", outputs=[("Used", pp.BOOL)])
    inactive = g.branch(g.get("Editing"))
    g.fork(inactive, 420).ret(Used=False)
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    again = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("LastUse")),
                          B=USE_REPEAT))
    g.fork(again, 480).ret(Used=True)
    g.set("LastUse", g.pure("GameplayStatics:GetRealTimeSeconds"))
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    occupied = g.fork(free, 530)
    occupied.run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    occupied.ret(Used=False)
    receivers = g.get("Receivers")
    textile, _, fabric_done = g.loop(receivers)
    g.branch(g.op("Not_PreBool", A=network.empty(g, remote(g, textile, "FabricPreview"))))
    g.run(ME + "ConfirmFabric", target=textile)
    g.ret(Used=True)
    g = g.fork(fabric_done, 730)
    piece, _, moves_done = g.loop(receivers)
    g.branch(remote(g, piece, "Previewing"))
    g.run(ME + "PlacePiece", target=piece)
    g.ret(Used=True)
    g = g.fork(moves_done, 1000)
    ray = g.run(ME + "Aim", IgnoreFurniture=False)
    aimed = g.branch(pp.out(ray, "Hit"))
    g.fork(aimed, 1150).run(ME + "Notice", Text="Sikta på en möbel, tavla eller spegel och välj den.")
    piece, _, missed = g.loop(receivers)
    g.branch(g.pure("KismetArrayLibrary:Array_Contains", TargetArray=remote(g, piece, "FurnitureParts"),
                    ItemToFind=pp.out(ray, "HitActor")))
    g.run(ME + "BeginPiece", target=piece)
    g.ret(Used=True)
    # #3496: what can only be configured (a curtain, a towel) opens Konfigurera (src/rearrange.js materialOnly)
    show = g.fork(missed, 1450)
    cloth = show.run(ME + "ConfigAim")
    nothing = show.branch(negate(show, network.empty(show, pp.out(cloth, "Id"))))
    show.run(ME + "ShowConfigure", Id=pp.out(cloth, "Id"))
    show.ret(Used=True)
    show = show.fork(nothing, 1700)
    show.run(ME + "Notice", Text="Sikta på en möbel, tavla eller spegel och välj den.")
    show.ret(Used=True)

    # The controller reaches whichever receiver GetActorOfClass returns (build_pilot_doors.py furniture_input).
    g, _ = pp.function(bp, "TryFurniture", outputs=[("Used", pp.BOOL)])
    here = g.branch(g.get("IsHub"))
    g.ret(Used=g.pure(ME + "UseFurniture", result="Used"))
    away = g.fork(here, 200)
    away.ret(Used=away.pure(ME + "UseFurniture", target=away.get("Hub"), result="Used"))
