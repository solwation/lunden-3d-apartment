"""#3485: Förrådet (src/rearrange.js #3481) for the shared furnishings: put a piece away and take it out again.

A row of the shared layout with a tenth field "1" (the web's `stored: true`) is a piece in Förrådet; its pose is where it
last stood. ParkPiece moves the piece PARK cm straight down, below the ground, so everything that follows a moved piece
goes with it through the ordinary Follow* steps: seats, tops, rug places, lamps, screens, sounds, picks and collision.
Loose things on it stay and drop to what is under them (furniture_seats.py `drop`, src/rearrange.js dropLoose); the fixed
decoration listed at build time (Decor, the fruit bowl) goes with the piece. LastFrame keeps where the piece stood, so
taking it out continues from there.

StoreCommand / TakeCommand are the hub's entry points (/möblera förråd, /möblera ta <namn>). A carried piece (Anchor 2: a
TV on its bench, a night lamp) cannot be aimed at a support in Unreal, so on its own it goes back where it stood, when
the piece it stood on is still there; taken out with its carrier it follows as in any move.

The hub reads the web's keys while the rearranging is on (StoreKeys): L puts away, B opens Förrådet's own view
(storage_view.py), RB and the D-pad's left on a gamepad. The view lists the pieces as src/rearrange.js storedPieces (the
last one first); StoreStep draws one picture a frame and takes the pressed thing in hand."""

import json
from pathlib import Path

import unreal as u

import build_network as network
from build_network_peers import local_value, split, string_eq
from furniture_edit_graph import ME, K, S, remote
import player_parts as pp
import storage_view

PARK = 100000.0  # cm; far outside every sound's reach and every trace of the game
REST = "/Game/Lunden/Player/BPC_LundenRest"
CAT = "/Game/Lunden/Cats/BP_LundenIndoorCat"
ARRAY = "KismetArrayLibrary:"
CAPTURE = "/Script/Engine.SceneCaptureComponent"
UMG = "/Script/UMG."
# src/main.js KeyL / KeyB / KeyK; the pad's RB turns a held thing (hand_place.py), and nothing is held while furniture is moved
KEYS = (("L", "Gamepad_RightShoulder", "StoreCommand"), ("B", "Gamepad_DPad_Left", "ShowStore"),
        ("K", "Gamepad_DPad_Right", "ShowConfigure"))  # #3496
PICTURE_FOV = 24.0  # src/pieceproxy.js pictureOf, and its views of a thing, a flat thing on a wall and a rug
VIEWS = {"thing": (0.55, 1.0, 0.42), "flat": (0.12, 1.0, 0.06), "rug": (0.25, 1.0, 1.6)}
FUNCTIONS = ("ParkPiece", "StorePiece", "TakePiece", "StoreCommand", "TakeCommand", "ShowStore", "StorePicture", "StoreStep", "StoreKeys",
             "ShowHeap", "HeapPacket")
PILE = Path(__file__).resolve().parents[1] / "storage-pile.json"
MESH = "/Script/Engine.StaticMeshComponent"
VARIABLES = {"Stored": pp.BOOL, "Returning": pp.BOOL, "DropTo": pp.REAL, "DoneText": pp.STRING, "HeapRow": pp.STRING}


def park(bp):
    """ParkPiece(Away): after furniture_seats.build and furniture_desk.build, before ApplyLayoutRow."""
    from furniture_preview import negate
    g, p = pp.function(bp, "ParkPiece", [("Away", pp.BOOL)])
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    # whoever sits or lies on it gets up while the floor points beside it are still there
    up = g.fork(pp.out(steps, "then_0"), 500)
    up.branch(p["Away"])
    pawn = up.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    up.branch(up.pure(K + "IsValid", Object=pawn))
    R = pp.class_path(REST)
    rest = pp.cast_component(up, up.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=R), REST)
    up.branch(up.pure(ARRAY + "Array_Contains", TargetArray=up.get("SeatIndex"), ItemToFind=up.get("Spot", R, rest)))
    up.run(R + ":StandUp", target=rest)

    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    # a cat resting on it is gone until a door brings the next one (as when the furniture is switched off, furniture_media.py)
    c = g.fork(pp.out(steps, "then_0"), 1000)
    c.branch(p["Away"])
    found = c.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag="indoor-cat")
    c.branch(c.op("Greater_IntInt", A=c.pure(ARRAY + "Array_Length", TargetArray=found), B=0))
    C = pp.class_path(CAT)
    cat = c.cast(c.item(found, 0), ["CastToActor"], u.Actor.static_class(), u.load_class(None, C))
    c.branch(c.op("BooleanAND", A=c.get("Visible", C, cat), B=c.pure(ARRAY + "Array_Contains", TargetArray=c.get("CatIndex"),
                                                                     ItemToFind=c.get("LastSpot", C, cat))))
    for field in ("Released", "Leaving"):
        c.branch(negate(c, c.get(field, C, cat)))
    c.run(C + ":HideCat", target=cat)

    g.set("Stored", p["Away"])
    shift = lambda g: g.op("SelectVector", A=f"0,0,{-PARK}", B=f"0,0,{PARK}", bPickA=p["Away"])  # noqa: E731
    g.run("Actor:K2_AddActorWorldOffset", target=g.get("FurnitureActor"), DeltaLocation=shift(g), bSweep=False, bTeleport=True)
    decor, _, done = g.loop(g.get("Decor"))
    g.run("Actor:K2_AddActorWorldOffset", target=decor, DeltaLocation=shift(g), bSweep=False, bTeleport=True)
    g = g.fork(done, 1500)
    tag, _, done = g.loop(g.get("DecorTags"))
    decor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=decor), NewMobility="Movable")
    g.run("Actor:K2_AddActorWorldOffset", target=decor, DeltaLocation=shift(g), bSweep=False, bTeleport=True)
    g = g.fork(done, 1900)
    g.branch(p["Away"])  # taken out: ApplyLayoutRow places it and runs the same steps
    for step in ("FollowCat", "FollowTops", "FollowLoftDesk", "FollowLamps", "FollowSeats"):
        g.run(ME + step)


def heap(bp):
    """The heap in our basement cage (src/storagepile.js), before ApplyLayoutPacket. The launcher lays it (StoragePile.cs) and
    adds a row per piece to the shared layout's packet; here each piece shows copies of its own models at that pose. They
    are only to look at: no collision, no targets. One box keeps people out, the metre inside the door stays free."""
    comp = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
    pp.variables(bp, {"HeapParts": pp.array(comp), "HeapWall": pp.BP.get_object_reference_type(u.BoxComponent.static_class())})

    def add(g, cls):
        part = g.pure("Actor:AddComponentByClass", Class="/Script/Engine." + cls.static_class().get_name(), bManualAttachment=True,
                      RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
        return g.cast(part, ["CastToActor"], u.Actor.static_class(), cls.static_class())

    def dress(g, part, mesh, source, frame):
        g.run("SceneComponent:SetMobility", part, NewMobility="Movable")
        g.run("PrimitiveComponent:SetCollisionEnabled", part, NewType="NoCollision")
        g.run("StaticMeshComponent:SetStaticMesh", part, NewMesh=mesh)
        g.run("SceneComponent:K2_SetWorldTransform", part, NewTransform=frame, bSweep=False, bTeleport=True)
        g.run(ARRAY + "Array_Add", TargetArray=g.get("HeapParts"), NewItem=part)
        last = g.op("Subtract_IntInt", A=g.pure("PrimitiveComponent:GetNumMaterials", target=part), B=1)
        i, done = g.count(0, last)
        slot = i if source[1] else 0
        g.run("PrimitiveComponent:SetMaterial", part, ElementIndex=i, Material=g.pure("PrimitiveComponent:GetMaterial", target=source[0], ElementIndex=slot))
        return done

    g, p = pp.function(bp, "ShowHeap", [("Row", pp.STRING)])
    g.branch(negated(g, string_eq(g, p["Row"], g.get("HeapRow"))))
    g.set("HeapRow", p["Row"])
    old, _, done = g.loop(g.get("HeapParts"))
    g.run("ActorComponent:K2_DestroyComponent", old, Object=g.pure("ActorComponent:GetOwner", target=old))
    g = g.fork(done, 500)
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("HeapParts"))
    fields = split(g, p["Row"], "\t")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=fields), B=12))
    n = [g.pure(S + "Conv_StringToDouble", InString=g.item(fields, i)) for i in range(2, 12)]
    at = g.op("MakeVector", X=n[0], Y=n[1], Z=n[2])
    turn = g.op("Quat_Rotator", Q=g.op("MakeQuat", X=n[3], Y=n[4], Z=n[5], W=n[6]))
    flat = g.branch(g.op("Greater_DoubleDouble", A=n[9], B=0.0))
    # a rug lies rolled up (src/pieceproxy.js plainGeometry): the engine's 100 cm cylinder along the web's x, in the rug's own material
    mesh = g.cast(g.pure("Actor:GetComponentByClass", target=g.get("FurnitureActor"), ComponentClass=MESH), ["CastToActorComponent"],
                  u.ActorComponent.static_class(), u.StaticMeshComponent.static_class())
    size = g.op("MakeVector", X=g.op("Divide_DoubleDouble", A=n[9], B=50.0), Y=g.op("Divide_DoubleDouble", A=n[9], B=50.0),
                Z=g.op("Divide_DoubleDouble", A=n[8], B=100.0))
    size = g.op("Multiply_VectorFloat", A=size, B=n[7])
    lying = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=0, Pitch=90, Yaw=0), B=turn)
    part = add(g, u.StaticMeshComponent)
    dress(g, part, "/Engine/BasicShapes/Cylinder.Cylinder", (mesh, False), g.op("MakeTransform", Location=at, Rotation=lying, Scale=size))
    g = g.fork(flat, 1200)
    frame = g.op("MakeTransform", Location=at, Rotation=turn, Scale=g.op("MakeVector", X=n[7], Y=n[7], Z=n[7]))
    piece, _, _ = g.loop(g.get("FurnitureParts"))
    g.branch(g.pure(K + "IsValid", Object=piece))
    g.branch(negated(g, g.get("bHidden", "/Script/Engine.Actor", piece)))  # (an unchosen variant's parts)
    found, _, _ = g.loop(g.pure("Actor:K2_GetComponentsByClass", target=piece, ComponentClass=MESH))
    source = g.cast(found, ["CastToActorComponent"], u.ActorComponent.static_class(), u.StaticMeshComponent.static_class())
    g.branch(g.pure("SceneComponent:IsVisible", target=source))
    model = g.get("StaticMesh", MESH, source)
    g.branch(g.pure(K + "IsValid", Object=model))
    rel = g.op("MakeRelativeTransform", A=g.pure("SceneComponent:K2_GetComponentToWorld", target=source),
               RelativeTo=g.pure("Actor:GetTransform", target=g.get("FurnitureActor")))
    part = add(g, u.StaticMeshComponent)
    dress(g, part, model, (source, True), g.op("ComposeTransforms", A=rel, B=frame))

    # HeapPacket(Packet), on the hub: every piece's row, or none
    g, p = pp.function(bp, "HeapPacket", [("Packet", pp.STRING)])
    rows = split(g, p["Packet"], "\n")
    row_of = local_value(g, "RowOf", pp.STRING, "")
    piece, _, done = g.loop(g.get("Receivers"))
    setter = g.at(g.g.add_set_local_variable_node("RowOf"))
    g.step(setter)
    pp.feed(setter, "RowOf", "")
    row, _, last = g.loop(rows)
    g.branch(g.pure(S + "StartsWith", SourceString=row, InPrefix=network.join(g, ["heap\t", remote(g, piece, "FurnitureId"), "\t"])))
    setter = g.at(g.g.add_set_local_variable_node("RowOf"))
    g.step(setter)
    pp.feed(setter, "RowOf", row)
    g = g.fork(last, 700)
    g.run(ME + "ShowHeap", target=piece, Row=row_of)
    g = g.fork(done, 1100)
    room = json.loads(PILE.read_text(encoding="utf-8"))["room"]
    lo, hi = [100 * room[k] for k in ("x0", "z0", "floor")], [100 * room[k] for k in ("x1", "z1", "top")]
    ready = g.g.add_branch_node()
    g.step(ready)
    pp.feed(ready, "Condition", negated(g, g.pure(K + "IsValid", Object=g.get("HeapWall"))))
    g.set("HeapWall", add(g, u.BoxComponent))
    wall = g.get("HeapWall")
    g.run("SceneComponent:SetMobility", wall, NewMobility="Movable")
    g.run("BoxComponent:SetBoxExtent", wall, InBoxExtent=",".join(f"{(b - a) / 2:.3f}" for a, b in zip(lo, hi)), bUpdateOverlaps=False)
    g.run("SceneComponent:K2_SetWorldLocation", wall, NewLocation=",".join(f"{(b + a) / 2:.3f}" for a, b in zip(lo, hi)), bSweep=False, bTeleport=True)
    g.run("PrimitiveComponent:SetCollisionResponseToAllChannels", wall, NewResponse="ECR_Ignore")
    g.run("PrimitiveComponent:SetCollisionResponseToChannel", wall, Channel="ECC_Pawn", NewResponse="ECR_Block")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", g.pure(S + "Contains", SearchIn=p["Packet"], Substring="\nheap\t", bUseCase=True, bSearchFromEnd=False))
    g.step(merge)
    pp.link(pp.out(ready, "else"), pp.inp(merge, "execute"))
    g.run("PrimitiveComponent:SetCollisionEnabled", g.get("HeapWall"), NewType="QueryAndPhysics")
    g.fork(pp.out(merge, "else"), 1500).run("PrimitiveComponent:SetCollisionEnabled", g.get("HeapWall"), NewType="NoCollision")


def negated(g, value):
    return g.op("Not_PreBool", A=value)


def build(bp):
    """After furniture_preview.use, before furniture_edit_graph.build_results."""
    from furniture_preview import both, inside, negate, pose_row, rows_variable, vector, feet_height

    def capital(g, text):
        return network.join(g, [g.pure(S + "ToUpper", SourceString=g.pure(S + "Left", SourceString=text, Count=1)),
                                g.pure(S + "RightChop", SourceString=text, Count=1)])

    def send(g, verb, rows, done):
        g.run(ME + "SendEdit", Verb=verb, Argument=g.pure(S + "JoinStringArray", SourceArray=rows, Separator="\t"))
        g.branch(negate(g, network.empty(g, g.get("EditToken"))))
        g.set("DoneText", network.join(g, [capital(g, g.get("PieceName")), done]))

    g, _ = pp.function(bp, "StorePiece")
    g.branch(both(g, network.empty(g, g.get("EditToken")), negate(g, g.get("Stored"))))
    used = g.branch(g.op("BooleanOR", A=negate(g, g.get("DeskOn")), B=g.pure(ME + "DeskFree", result="Free")))
    g.fork(used, 500).run(ME + "Notice", Text="Plocka undan från loftsängens skrivbord först.")
    g.run(ME + "CancelPreview")
    g.run(ME + "GatherMembers")
    rows = rows_variable(g)
    pose_row(g, rows, g.get("FurnitureId"), g.get("PieceRevision"), g.get("FurnitureActor"))
    member, _, done = g.loop(g.get("Members"))
    pose_row(g, rows, remote(g, member, "FurnitureId"), remote(g, member, "PieceRevision"), remote(g, member, "FurnitureActor"))
    send(g.fork(done, 900), "store", rows, " ligger nu i Förrådet.")

    g, _ = pp.function(bp, "TakePiece")
    g.branch(both(g, network.empty(g, g.get("EditToken")), g.get("Stored")))
    alone = g.branch(g.op("NotEqual_IntInt", A=g.get("Anchor"), B=2))
    g.run(ME + "BeginPiece")
    # src/rearrange.js take: a floor piece only on its own storey, and the message says which
    feet = g.op("Subtract_DoubleDouble", A=feet_height(g), B=g.get("FloorZ"))
    g.branch(both(g, negate(g, g.get("CrossLevels")), negate(g, inside(g, feet, -5, 5))))
    storey = g.op("SelectString", A="Entréplan", B="Övre plan", bPickA=g.op("EqualEqual_IntInt", A=g.get("Level"), B=0))
    g.run(ME + "Notice", Text=network.join(g, ["Gå till våningen där ", g.get("PieceName"), " hör hemma (", storey, ") och placera."]))
    g = g.fork(alone, 700)
    # a carried piece: back on what it stood on (src/furnituregroups.js onTop, as GatherMembers)
    stood = local_value(g, "StoodAt", pp.VEC, g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=g.get("FurnitureActor")),
                                                   B=f"0,0,{PARK}"))
    other, _, none = g.loop(g.get("Receivers"))
    g.branch(both(g, negate(g, remote(g, other, "Stored")), g.op("EqualEqual_IntInt", A=remote(g, other, "Anchor"), B=0)))
    base = g.op("Subtract_VectorVector", A=stood, B=g.op("MakeVector", X=0, Y=0, Z=g.get("BaseDrop")))
    lx, ly, lz = vector(g, g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=remote(g, other, "FurnitureActor")), Location=base))
    nx, ny, nz = vector(g, remote(g, other, "SupportMin"))
    xx, xy, xz = vector(g, remote(g, other, "SupportMax"))
    g.branch(both(g, inside(g, lx, nx, xx), inside(g, ly, ny, xy), inside(g, lz, nz, xz)))
    rows = rows_variable(g)
    pose_row(g, rows, g.get("FurnitureId"), g.get("PieceRevision"), g.get("FurnitureActor"), lift=PARK)
    send(g, "move", rows, " är tillbaka där den stod.")
    g.ret()
    none = g.fork(none, 1500)
    none.run(ME + "Notice", Text=network.join(none, ["Ställ först fram möbeln som ", none.get("PieceName"), " stod på."]))

    g, _ = pp.function(bp, "StoreCommand")
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    g.fork(free, 500).run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    piece, _, done = g.loop(g.get("Receivers"))
    g.branch(remote(g, piece, "Previewing"))
    g.branch(negate(g, remote(g, piece, "Stored")))
    g.run(ME + "StorePiece", target=piece)
    g.ret()
    g = g.fork(done, 900)
    ray = g.run(ME + "Aim", IgnoreFurniture=False)
    missed = g.branch(pp.out(ray, "Hit"))
    g.fork(missed, 1100).run(ME + "Notice", Text="Sikta på det du vill ställa undan i Förrådet.")
    piece, _, nothing = g.loop(g.get("Receivers"))
    g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=remote(g, piece, "FurnitureParts"), ItemToFind=pp.out(ray, "HitActor")))
    g.run(ME + "StorePiece", target=piece)
    g.ret()
    g.fork(nothing, 1400).run(ME + "Notice", Text="Sikta på det du vill ställa undan i Förrådet.")

    g, p = pp.function(bp, "TakeCommand", [("Name", pp.STRING)])
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    g.fork(free, 500).run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    names = local_value(g, "Names", pp.STRING, "")
    piece, _, done = g.loop(g.get("Receivers"))
    g.branch(remote(g, piece, "Stored"))
    name = remote(g, piece, "PieceName")
    other = g.branch(both(g, negate(g, network.empty(g, p["Name"])),
                          g.pure(S + "Contains", SearchIn=name, Substring=p["Name"], bUseCase=False, bSearchFromEnd=False)))
    chosen, _, cancelled = g.loop(g.get("Receivers"))
    g.run(ME + "CancelPreview", target=chosen)
    g = g.fork(cancelled, 1100)
    g.run(ME + "TakePiece", target=piece)
    g.ret()
    keep = g.fork(other, 1400)
    setter = keep.at(keep.g.add_set_local_variable_node("Names"))
    keep.step(setter)
    pp.feed(setter, "Names", network.join(keep, [names, keep.op("SelectString", A="", B=", ", bPickA=network.empty(keep, names)), name]))
    g = g.fork(done, 1700)
    empty = g.branch(negate(g, network.empty(g, names)))
    g.run(ME + "Notice", Text=network.join(g, ["I Förrådet: ", names, ". Skriv /möblera ta och namnet."]))
    g.fork(empty, 1900).run(ME + "Notice", Text="Inget i Förrådet heter så. Sikta på en möbel och tryck på L för att ställa undan den.")

    view_class, item_class = pp.class_path(storage_view.VIEW), pp.class_path(storage_view.ITEM)
    view_ref, item_ref = (pp.BP.get_object_reference_type(u.load_class(None, path)) for path in (view_class, item_class))
    lens_ref = pp.BP.get_object_reference_type(u.SceneCaptureComponent2D.static_class())
    pp.variables(bp, {"StoreView": view_ref, "StoreItems": pp.array(item_ref), "StoreLens": lens_ref, "StoreShot": pp.INT,
                      "StorePieces": pp.array(pp.BP.get_object_reference_type(bp.generated_class()))})

    # the view (src/storageview.js show, render)
    g, _ = pp.function(bp, "ShowStore")
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    g.fork(free, 500).run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    view = g.named("UserInterface|CreateWidget")
    pp.feed(view, "Class", view_class)
    pp.feed(view, "OwningPlayer", player)
    g.step(view)
    g.branch(g.pure(K + "IsValid", Object=pp.out(view, "ReturnValue")))
    g.set("StoreView", pp.out(view, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("StoreView"), ZOrder=8)
    g.run(view_class + ":Begin", g.get("StoreView"))
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("StoreItems"))
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("StorePieces"))
    g.set("StoreShot", 0)
    # src/rearrange.js storedPieces: the last one put there first
    piece, _, sorted_all = g.loop(g.get("Receivers"))
    g.branch(remote(g, piece, "Stored"))
    revision = remote(g, piece, "PieceRevision")
    place = local_value(g, "Place", pp.INT, 0)
    before, i, found = g.loop(g.get("StorePieces"))
    g.branch(g.op("GreaterEqual_Int64Int64", A=remote(g, before, "PieceRevision"), B=revision))
    later = g.at(g.g.add_set_local_variable_node("Place"))
    g.step(later)
    pp.feed(later, "Place", g.op("Add_IntInt", A=i, B=1))
    g = g.fork(found, 1000)
    g.run(ARRAY + "Array_Insert", TargetArray=g.get("StorePieces"), NewItem=piece, Index=place)
    g = g.fork(sorted_all, 1500)
    piece, i, done = g.loop(g.get("StorePieces"))
    thing = g.named("UserInterface|CreateWidget")
    pp.feed(thing, "Class", item_class)
    pp.feed(thing, "OwningPlayer", player)
    g.step(thing)
    made = pp.out(thing, "ReturnValue")
    g.run(ARRAY + "Array_Add", TargetArray=g.get("StoreItems"), NewItem=made)
    g.run(view_class + ":AddItem", g.get("StoreView"), Item=made)
    level = g.op("SelectString", A="Entréplan", B="Övre plan", bPickA=g.op("EqualEqual_IntInt", A=remote(g, piece, "Level"), B=0))
    g.run(item_class + ":Dress", made, Words=capital(g, remote(g, piece, "PieceName")), Place=level)
    g.branch(g.op("EqualEqual_IntInt", A=i, B=0))
    g.run(view_class + ":FocusItem", g.get("StoreView"), Item=made)
    g = g.fork(done, 2100)
    n = g.pure(ARRAY + "Array_Length", TargetArray=g.get("StorePieces"))
    some = g.op("SelectString", A=" sak. Tryck på den du vill ställa ut.", B=" saker. Tryck på den du vill ställa ut.",
                bPickA=g.op("EqualEqual_IntInt", A=n, B=1))
    empty = ("Förrådet är tomt. Välj en möbel eller en tavla i möbleringsläget och tryck på L, eller RB på handkontrollen.")
    g.run(view_class + ":SetCount", g.get("StoreView"), Words=g.op(
        "SelectString", A=empty, B=network.join(g, [g.pure(S + "Conv_IntToString", InInt=n), some]), bPickA=g.op("EqualEqual_IntInt", A=n, B=0)))

    # StorePicture(Piece, Target): src/pieceproxy.js pictureOf, the piece alone in its own colours
    g, p = pp.function(bp, "StorePicture", [("Piece", pp.BP.get_object_reference_type(bp.generated_class())),
                                            ("Target", pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class()))])
    ready = g.g.add_branch_node()
    g.step(ready)
    pp.feed(ready, "Condition", negate(g, g.pure(K + "IsValid", Object=g.get("StoreLens"))))
    part = g.pure("Actor:AddComponentByClass", Class=CAPTURE + "2D", bManualAttachment=True,
                  RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    lens = g.cast(part, ["CastToActor"], u.Actor.static_class(), u.SceneCaptureComponent2D.static_class())
    g.set("StoreLens", lens)
    for field, value, kind in (("bCaptureEveryFrame", False, ""), ("bCaptureOnMovement", False, ""), ("CaptureSource", "SCS_BaseColor", ""),
                               ("PrimitiveRenderMode", "PRM_UseShowOnlyList", ""), ("FOVAngle", PICTURE_FOV, "2D")):
        g.set(field, value, CAPTURE + kind, g.get("StoreLens"))
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(pp.out(ready, "else"), pp.inp(merge, "execute"))
    parts = remote(g, p["Piece"], "FurnitureParts")
    g.set("ShowOnlyActors", parts, CAPTURE, g.get("StoreLens"))
    g.set("TextureTarget", p["Target"], CAPTURE + "2D", g.get("StoreLens"))
    box = g.node_of("GameplayStatics:GetActorArrayBounds", Actors=parts, bOnlyCollidingComponents=False)
    centre, extent = pp.out(box, "Center"), pp.out(box, "BoxExtent")
    _, _, half = vector(g, extent)
    aside = lambda name: ",".join(str(v) for v in VIEWS[name])  # noqa: E731
    way = g.op("SelectVector", A=aside("flat"), B=g.op("SelectVector", A=aside("rug"), B=aside("thing"),
                                                      bPickA=g.op("Less_DoubleDouble", A=half, B=3.0)),
               bPickA=g.op("EqualEqual_IntInt", A=remote(g, p["Piece"], "Anchor"), B=1))
    # (the web's +z is Unreal's +Y: the piece's own front)
    way = g.op("Normal", A=g.op("GreaterGreater_VectorRotator", A=way, B=g.pure(
        "Actor:K2_GetActorRotation", target=remote(g, p["Piece"], "FurnitureActor"))))
    away = g.op("Divide_DoubleDouble", A=g.op("VSize", A=extent), B=g.op("DegSin", A=PICTURE_FOV / 2))
    at = g.op("Add_VectorVector", A=centre, B=g.op("Multiply_VectorFloat", A=way, B=away))
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("StoreLens"), NewLocation=at,
          NewRotation=g.op("FindLookAtRotation", Start=at, Target=centre), bSweep=False, bTeleport=True)
    g.run("SceneCaptureComponent2D:CaptureScene", g.get("StoreLens"))

    # StoreStep(): while the view is open, one picture a frame, and the pressed thing taken in hand (rearrange.js take)
    g, _ = pp.function(bp, "StoreStep")
    g.branch(g.pure(K + "IsValid", Object=g.get("StoreView")))
    g.branch(g.get("Open", view_class, g.get("StoreView")))
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    shot = g.fork(pp.out(steps, "then_0"), 600)
    shot.branch(shot.op("Less_IntInt", A=shot.get("StoreShot"), B=shot.pure(ARRAY + "Array_Length", TargetArray=shot.get("StoreItems"))))
    shot.run(ME + "StorePicture", Piece=shot.item(shot.get("StorePieces"), shot.get("StoreShot")),
             Target=shot.get("Target", item_class, shot.item(shot.get("StoreItems"), shot.get("StoreShot"))))
    shot.set("StoreShot", shot.op("Add_IntInt", A=shot.get("StoreShot"), B=1))
    thing, i, _ = g.loop(g.get("StoreItems"))
    g.branch(g.get("Picked", item_class, thing))
    g.set("Picked", False, item_class, thing)
    g.run(view_class + ":End", g.get("StoreView"))
    g.run(ME + "TakePiece", target=g.item(g.get("StorePieces"), i))
    g.ret()

    # StoreKeys(): the keys count only in the room: no chat, menu or map open, and the rearranging unlocked
    g, _ = pp.function(bp, "StoreKeys")
    g.branch(g.get("Editing"))
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=player))
    g.branch(negate(g, g.get("bShowMouseCursor", "/Script/Engine.PlayerController", player)))
    g.branch(negate(g, g.pure("Controller:IsMoveInputIgnored", player)))
    for index, (key, pad, command) in enumerate(KEYS, 1):
        pressed = [g.pure("PlayerController:WasInputKeyJustPressed", target=player, Key=name) for name in (key, pad)]
        other = g.branch(g.op("BooleanOR", A=pressed[0], B=pressed[1]))
        g.run(ME + command, **({"Id": ""} if command == "ShowConfigure" else {}))
        g = g.fork(other, 400 * index)
