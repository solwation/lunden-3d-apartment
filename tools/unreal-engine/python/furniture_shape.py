"""#3496, #3514, #3525: the sofa, the armchair, Olof's desk and the daybed in the form chosen in Möblera om (src/piececonfig.js, src/pieceshape.js).

The launcher (FurnitureShape.cs) works out the form and sends it in furniture-materials.csv before the piece's `variant`
row: "shape", id, choice, then nine lists of numbers in centimetres (see FIELDS). Here a pool of parts per piece shows
it: blocks and cushions from ../furniture-shape-meshes.json, a few sizes of each, stretched to fit. The exported model
stays for the original form. Seats, places to stand up on, soft tops, the footprint and the support box follow, always
from the export's own values (the Shape* copies), so one form never builds on another. FollowSeats, FollowCat and
FollowTops then write them out where the piece stands.

Olof's desk has one other form, for a corner: its parts (../desk-corner.json) are whole meshes in the exported materials,
already in their places. ShapeCarrier holds what stands on it and is not part of the model, its computer
(home_computers.py), which slides to the other form's screen.

The daybed (#3525) keeps its model: only its bedding, its place to lie and the cat's change ends ("Ends", ShapeEnds).
"""
import hashlib
import json
from pathlib import Path

import unreal as u

import build_network as network
from build_network_peers import local_value, split, string_eq
from furniture_edit_graph import K, ME, S
import furniture_fabric_assets as fabric_assets
import furniture_loft_mesh as meshes
import patio_glass_runtime as patio
from furniture_preview import ACTOR, both, negate, vector
from furniture_seats import MATERIAL, TRANSFORM
import player_parts as pp

ARRAY, COMPONENT = "KismetArrayLibrary:", "SceneComponent:"
SPEC = Path(__file__).resolve().parents[1] / "furniture-shapes.json"
MESHES = Path(__file__).resolve().parents[1] / "furniture-shape-meshes.json"
CORNER = Path(__file__).resolve().parents[1] / "desk-corner.json"
FOLDER = "/Game/Lunden/Generated/Interaction/Shape"
MEL = u.MaterialEditingLibrary
# Numbers per entry of each list of a row, after "shape", id and choice (FurnitureShape.cs UnrealRow)
FIELDS = {"Cloth": 5,   # mesh, x, y, the scale in x and y
          "Feet": 2,    # x, y
          "Wood": 1,    # oak, walnut or black
          "Loose": 3,   # x, y and the turn from the exported place: the cushions and the blanket
          "Seats": 4,   # x and y from the exported place, 1 when nobody can sit there, how far the front has moved
          "Soft": 4,    # middle and half size
          "Box": 4,     # middle and half size of the whole piece; a second entry when its footprint is smaller
          "Blocks": 4,  # middle and half size of each footprint rectangle
          "Ends": 1}    # 1 when the bed is made the other way round: its loose parts move, and nothing else of its form
CLOTH = {"sofa": 16, "armchair": 6}  # the most parts a form has: a chaise and four seats; no chaise and one seat
FEET = {"sofa": 8, "armchair": 4}
AWAY = 100000  # cm: a seat or a soft top that is not there (as furniture_seats.py parks the bunk's)
MARGIN = 1.0  # furniture_layout.FOOTPRINT_MARGIN
BEDDING_OFF = 8.0  # cm: a soft part's own middle against its place on the web; two of one cloth lie 142 cm apart

MESH = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
MODEL = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
VECTORS = ("SeatEye", "SeatAim", "SeatRoot", "ExitAt", "SoftAt", "SoftHalf", "BlockHalf", "BlockOffset")
ENDS, TURNS = ("SeatEye", "SeatAim", "SeatRoot", "ExitAt", "CatAt"), ("SeatYaw", "SeatStartYaw")  # what ShapeEnds mirrors
LISTS = (*VECTORS, "CatAt", *TURNS)
BOXES = ("Footprint", "FootprintOffset", "RugFoot", "RugFootOffset", "SupportMin", "SupportMax", "BoxLow", "BoxHigh")
VARIABLES = {
    "ShapeCloth": pp.array(MESH), "ShapeClothCopies": pp.array(MESH), "ShapeFeet": pp.array(MESH), "ShapeFeetCopies": pp.array(MESH),
    "ShapeModels": pp.array(MODEL), "ShapeWoods": pp.array(MATERIAL),
    "ShapeSwapped": pp.array(ACTOR), "ShapeSwappedCopies": pp.array(ACTOR),
    "ShapeLoose": pp.array(MESH), "ShapeLooseCopies": pp.array(MESH), "ShapeLooseHome": pp.array(TRANSFORM),
    "ShapeParts": pp.array(ACTOR), "ShapePreviews": pp.array(ACTOR), "ShapeExitSeat": pp.array(pp.INT),
    **{"Shape" + name: pp.array(pp.REAL if name in TURNS else pp.VEC) for name in LISTS}, **{"Shape" + name: pp.VEC for name in BOXES},
    "ShapeRows": pp.array(pp.INT), "ShapePieces": pp.array(pp.INT), "ShapeCarrier": ACTOR, "ShapeCarrierAt": pp.VEC,
}
INSTANCE_FIELDS = tuple(VARIABLES)
VARIABLES.update(ShapeData=pp.BP.get_map_type(pp.STRING, pp.STRING), ShapeNumbers=pp.array(pp.REAL), ShapeChoice=pp.STRING,
                 DeferredShape=pp.STRING, DeferredShapeData=pp.STRING)
FUNCTIONS = ("ReadShapeNumbers", "KeepShape", "ShapeHome", "ShapeSeats", "ShapeBoxes", "ShapeEnds", "ShapeModel", "SetShape", "RetryShape", "ShowShapeRow")


def length(g, array):
    return g.pure(ARRAY + "Array_Length", TargetArray=array)


def put(g, name, index, item):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=index, Item=item, bSizeToFit=False)


def numbers(g, name, data, field):
    """Local array `name` of one list of the row."""
    g.run(ME + "ReadShapeNumbers", Text=g.item(data, 3 + list(FIELDS).index(field)))
    return local_value(g, name, pp.array(pp.REAL), g.get("ShapeNumbers"))


def times(g, index, size):
    """index * size; a promotable operator takes no two literals."""
    return index * size if isinstance(index, int) else g.op("Multiply_IntInt", A=index, B=size)


def plus(g, first, k):
    return first + k if isinstance(first, int) else g.op("Add_IntInt", A=first, B=k) if k else first


def entry(g, values, index, field):
    """The numbers of entry `index`."""
    size = FIELDS[field]
    first = times(g, index, size)
    return [g.item(values, plus(g, first, k)) for k in range(size)]


def has(g, values, index, field):
    return g.op("Greater_IntInt", A=length(g, values), B=times(g, index, FIELDS[field]))


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def less(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def shift(g, at, x, y, z=0):
    return g.op("Add_VectorVector", A=at, B=g.op("MakeVector", X=x, Y=y, Z=z))


def build(bp):
    """Before furniture_fabric_graph.build, whose SetFabricOn and ApplyFabricPacket call ShowShapeRow and KeepShape."""
    g, p = pp.function(bp, "ReadShapeNumbers", [("Text", pp.STRING)])
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("ShapeNumbers"))
    word, _, _ = g.loop(split(g, p["Text"], ","))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("ShapeNumbers"), NewItem=g.pure(S + "Conv_StringToDouble", InString=word))

    # On the hub: a row waits here for the choice that shows it. The same choice always has the same form.
    g, p = pp.function(bp, "KeepShape", [("Line", pp.STRING)])
    fields = local_value(g, "Fields", pp.array(pp.STRING), split(g, p["Line"], "\t"))
    g.branch(g.op("EqualEqual_IntInt", A=length(g, fields), B=3 + len(FIELDS)))
    g.run("BlueprintMapLibrary:Map_Add", TargetMap=g.get("ShapeData"), Value=p["Line"],
          Key=network.join(g, [g.item(fields, 1), "/", g.item(fields, 2)]))

    # Back to the export's own values
    g, _ = pp.function(bp, "ShapeHome")
    for name in (*LISTS, *BOXES):
        g.set(name, g.get("Shape" + name))
    g.set("FurnitureParts", g.get("ShapeParts"))
    g.set("PreviewParts", g.get("ShapePreviews"))
    for name in ("ShapeLoose", "ShapeLooseCopies"):
        part, i, done = g.loop(g.get(name))
        g.run(COMPONENT + "K2_SetRelativeTransform", target=part, NewTransform=g.item(g.get("ShapeLooseHome"), i), bSweep=False, bTeleport=True)
        g = g.fork(done, g.y + 300)

    g, p = pp.function(bp, "ShapeSeats", [("Data", pp.array(pp.STRING))])
    seats = numbers(g, "Seats", p["Data"], "Seats")
    eye, i, done = g.loop(g.get("ShapeSeatEye"))
    g.branch(has(g, seats, i, "Seats"))
    x, y, taken, _ = entry(g, seats, i, "Seats")
    put(g, "SeatEye", i, shift(g, eye, x, y))
    put(g, "SeatRoot", i, shift(g, g.item(g.get("ShapeSeatRoot"), i), x, y))
    put(g, "SeatAim", i, shift(g, g.item(g.get("ShapeSeatAim"), i), x, y, g.op("Multiply_DoubleDouble", A=taken, B=AWAY)))
    g = g.fork(done, 500)
    stand, i, done = g.loop(g.get("ShapeExitAt"))
    seat = g.item(g.get("ShapeExitSeat"), i)
    g.branch(has(g, seats, seat, "Seats"))
    x, _, _, front = entry(g, seats, seat, "Seats")
    put(g, "ExitAt", i, shift(g, stand, x, front))
    g = g.fork(done, 900)
    soft = numbers(g, "Soft", p["Data"], "Soft")
    at, i, _ = g.loop(g.get("ShapeSoftAt"))
    gone = g.branch(has(g, soft, i, "Soft"))
    x, y, w, d = entry(g, soft, i, "Soft")
    put(g, "SoftAt", i, g.op("MakeVector", X=x, Y=y, Z=vector(g, at)[2]))
    put(g, "SoftHalf", i, g.op("MakeVector", X=w, Y=d, Z=0))
    g = g.fork(gone, 1200)
    put(g, "SoftAt", i, g.op("MakeVector", X=0, Y=0, Z=-AWAY))
    put(g, "SoftHalf", i, g.op("MakeVector", X=0, Y=0, Z=0))

    g, p = pp.function(bp, "ShapeBoxes", [("Data", pp.array(pp.STRING))])
    box = numbers(g, "Box", p["Data"], "Box")
    x, y, w, d = entry(g, box, 0, "Box")

    def same_height(name, a, b):
        g.set(name, g.op("MakeVector", X=a, Y=b, Z=vector(g, g.get("Shape" + name))[2]))
    same_height("Footprint", less(g, w, MARGIN), less(g, d, MARGIN))
    same_height("FootprintOffset", x, y)
    fx, fy, fw, fd = entry(g, box, g.op("SelectInt", A=1, B=0, bPickA=has(g, box, 1, "Box")), "Box")
    same_height("RugFoot", fw, fd)
    same_height("RugFootOffset", fx, fy)
    for low, high in (("SupportMin", "SupportMax"), ("BoxLow", "BoxHigh")):
        same_height(low, less(g, x, w), less(g, y, d))
        same_height(high, add(g, x, w), add(g, y, d))
    blocks = numbers(g, "Blocks", p["Data"], "Blocks")
    base = local_value(g, "BaseHeight", pp.REAL, g.op("Multiply_DoubleDouble", A=g.get("FloorLift"), B=-1))
    for name in ("BlockHalf", "BlockOffset"):
        g.run(ARRAY + "Array_Clear", TargetArray=g.get(name))
    count = g.op("Divide_IntInt", A=length(g, blocks), B=FIELDS["Blocks"])
    i, _ = g.count(0, g.op("Subtract_IntInt", A=count, B=1))
    x, y, w, d = entry(g, blocks, i, "Blocks")
    g.run(ARRAY + "Array_Add", TargetArray=g.get("BlockHalf"), NewItem=g.op("MakeVector", X=w, Y=d, Z=0))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("BlockOffset"), NewItem=g.op("MakeVector", X=x, Y=y, Z=base))

    # The same places at the other end of the bed
    g, _ = pp.function(bp, "ShapeEnds")
    for name in ENDS:
        at, i, done = g.loop(g.get("Shape" + name))
        x, y, z = vector(g, at)
        put(g, name, i, g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=x, B=-1), Y=y, Z=z))
        g = g.fork(done, g.y + 300)
    for name in TURNS:
        yaw, i, done = g.loop(g.get("Shape" + name))
        put(g, name, i, g.op("Subtract_DoubleDouble", A=180, B=yaw))
        g = g.fork(done, g.y + 300)

    # The parts themselves and their copies in the move preview, after ShapeHome
    g, p = pp.function(bp, "ShapeModel", [("Data", pp.array(pp.STRING))])
    cloth = numbers(g, "Cloth", p["Data"], "Cloth")
    feet = numbers(g, "Feet", p["Data"], "Feet")
    wood = numbers(g, "Wood", p["Data"], "Wood")
    loose = numbers(g, "Loose", p["Data"], "Loose")
    owner = lambda part: g.pure("ActorComponent:GetOwner", target=part)  # noqa: E731
    for hidden, shown in (("ShapeSwapped", "FurnitureParts"), ("ShapeSwappedCopies", "PreviewParts")):
        part, _, done = g.loop(g.get(hidden))
        g.run(ARRAY + "Array_RemoveItem", TargetArray=g.get(shown), Item=part)
        g = g.fork(done, g.y + 300)
    for name, shown in (("ShapeCloth", "FurnitureParts"), ("ShapeClothCopies", "PreviewParts")):
        part, i, done = g.loop(g.get(name))
        g.branch(has(g, cloth, i, "Cloth"))
        model, x, y, w, d = entry(g, cloth, i, "Cloth")
        g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=g.item(g.get("ShapeModels"), g.op("Round", A=model)))
        g.run(COMPONENT + "K2_SetRelativeTransform", target=part, bSweep=False, bTeleport=True, NewTransform=g.op(
            "MakeTransform", Location=g.op("MakeVector", X=x, Y=y, Z=0), Scale=g.op("MakeVector", X=w, Y=d, Z=1)))
        g.run(ARRAY + "Array_Add", TargetArray=g.get(shown), NewItem=owner(part))
        g = g.fork(done, g.y + 300)
    for name, shown in (("ShapeFeet", "FurnitureParts"), ("ShapeFeetCopies", "PreviewParts")):
        part, i, done = g.loop(g.get(name))
        g.branch(has(g, feet, i, "Feet"))
        x, y = entry(g, feet, i, "Feet")
        g.run(COMPONENT + "K2_SetRelativeLocation", target=part, NewLocation=g.op("MakeVector", X=x, Y=y, Z=0), bSweep=False, bTeleport=True)
        if shown == "FurnitureParts":
            g.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0,
                  Material=g.item(g.get("ShapeWoods"), g.op("Round", A=g.item(wood, 0))))
        g.run(ARRAY + "Array_Add", TargetArray=g.get(shown), NewItem=owner(part))
        g = g.fork(done, g.y + 300)
    for name in ("ShapeLoose", "ShapeLooseCopies"):
        part, i, done = g.loop(g.get(name))
        g.branch(has(g, loose, i, "Loose"))
        x, y, turn = entry(g, loose, i, "Loose")
        moved = g.op("MakeTransform", Location=g.op("MakeVector", X=x, Y=y, Z=0), Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=turn),
                     Scale=g.op("MakeVector", X=1, Y=1, Z=1))
        g.run(COMPONENT + "K2_SetRelativeTransform", target=part, bSweep=False, bTeleport=True,
              NewTransform=g.op("ComposeTransforms", A=g.item(g.get("ShapeLooseHome"), i), B=moved))
        g = g.fork(done, g.y + 300)

    g, p = pp.function(bp, "SetShape", [("Choice", pp.STRING), ("Data", pp.STRING)])
    # A game mode that hides the furniture (Santa, the dance floor) must not get it back part by part (as SetLoftChoice)
    controller = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    off = g.branch(g.pure("Actor:ActorHasTag", controller, Tag="lunden:furniture-off"))
    g.set("DeferredShape", p["Choice"])
    g.set("DeferredShapeData", p["Data"])
    g = g.fork(off, 350)
    g.set("DeferredShape", "")
    now = g.get("ShapeChoice")
    was = local_value(g, "Was", pp.STRING, g.op("SelectString", A="original", B=now, bPickA=network.empty(g, now)))
    g.branch(negate(g, string_eq(g, p["Choice"], was)))
    g.set("ShapeChoice", p["Choice"])
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    moving = g.fork(pp.out(steps, "then_0"), 900)  # (its ghost is about to change)
    moving.branch(moving.get("Previewing"))
    moving.run(ME + "CancelPreview")
    data = local_value(g, "Fields", pp.array(pp.STRING), split(g, p["Data"], "\t"))
    own = local_value(g, "Own", pp.BOOL, negate(g, network.empty(g, p["Data"])))
    g.run(ME + "ShapeHome")
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    form = g.fork(pp.out(steps, "then_0"), 1200)
    form.branch(own)
    form.run(ME + "ShapeModel", Data=data)
    ends = numbers(form, "Ends", data, "Ends")
    other = form.branch(form.op("Greater_DoubleDouble", A=form.item(ends, 0), B=0.5))
    form.run(ME + "ShapeEnds")
    form = form.fork(other, 1500)
    for name in ("ShapeSeats", "ShapeBoxes"):
        form.run(ME + name, Data=data)
    # Only what belongs to the form can be seen, aimed at and walked into
    for name in ("ShapeCloth", "ShapeFeet"):
        part, _, done = g.loop(g.get(name))
        actor = g.pure("ActorComponent:GetOwner", target=part)
        used = g.pure(ARRAY + "Array_Contains", TargetArray=g.get("FurnitureParts"), ItemToFind=actor)
        g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=negate(g, used))
        g.run("Actor:SetActorEnableCollision", actor, bNewActorEnableCollision=used)
        g = g.fork(done, g.y + 250)
    actor, _, done = g.loop(g.get("ShapeSwapped"))
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=own)
    g.run("Actor:SetActorEnableCollision", actor, bNewActorEnableCollision=negate(g, own))
    g = g.fork(done, g.y + 250)
    for name in ("FollowSeats", "FollowCat", "FollowTops"):
        g.run(ME + name)
    g.branch(g.pure(K + "IsValid", Object=g.get("ShapeCarrier")))
    g.run("Actor:K2_SetActorRelativeLocation", g.get("ShapeCarrier"), bSweep=False, bTeleport=True,
          NewRelativeLocation=g.op("SelectVector", A=g.get("ShapeCarrierAt"), B=g.op("MakeVector", X=0, Y=0, Z=0), bPickA=own))

    g, _ = pp.function(bp, "RetryShape")
    g.branch(negate(g, network.empty(g, g.get("DeferredShape"))))
    g.run(ME + "SetShape", Choice=g.get("DeferredShape"), Data=g.get("DeferredShapeData"))

    g, p = pp.function(bp, "ShowShapeRow", [("Row", pp.INT), ("Choice", pp.STRING)])
    row, i, _ = g.loop(g.get("ShapeRows"))
    g.branch(g.op("EqualEqual_IntInt", A=row, B=p["Row"]))
    kept = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("ShapeData"),
                     Key=network.join(g, [g.item(g.get("FabricIds"), row), "/", p["Choice"]]))
    original = string_eq(g, p["Choice"], "original")
    g.branch(g.op("BooleanOR", A=original, B=pp.out(kept, "ReturnValue")))
    g.run(ME + "SetShape", target=g.item(g.get("Receivers"), g.item(g.get("ShapePieces"), i)), Choice=p["Choice"],
          Data=g.op("SelectString", A="", B=pp.out(kept, "Value"), bPickA=original))


def models(spec, cloth, wood):
    """The static meshes in the spec's order: the launcher names a part's mesh by its number."""
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n") + Path(meshes.__file__).read_bytes().replace(b"\r\n", b"\n")
    result = []
    for i, part in enumerate(spec["meshes"]):
        geometry = part["geometry"] if "geometry" in part else {**spec["meshes"][part["like"]]["geometry"], "position": part["position"]}  # (sewn)
        path = f"{FOLDER}/SM_Shape_{part['kind']}_{i}"
        material = wood if part["kind"] == "leg" else cloth
        stamp = hashlib.sha256(source + (json.dumps([part, geometry], sort_keys=True) + material.get_path_name()).encode()).hexdigest()
        asset = meshes.ASSETS.load_asset(path) if meshes.ASSETS.does_asset_exist(path) else None
        if not isinstance(asset, u.StaticMesh) or meshes.ASSETS.get_metadata_tag(asset, meshes.TAG) != stamp:
            asset = meshes.save(meshes.mesh(path, geometry, material), stamp)
        result.append(asset)
    return result


def woods(oak, colors):
    """The exported oak and one instance of it per other colour of the legs."""
    if "BaseColorFactor" not in {str(n) for n in MEL.get_vector_parameter_names(oak)}:
        raise RuntimeError("The sofa's legs have no base colour factor: " + oak.get_path_name())
    tools, result = u.AssetToolsHelpers.get_asset_tools(), []
    for name, color in colors.items():
        if name == "oak":
            result.append(oak)
            continue
        path = f"{FOLDER}/MI_Shape_{name}"
        stamp = hashlib.sha256((json.dumps(color) + oak.get_path_name()).encode()).hexdigest()
        item = (meshes.ASSETS.load_asset(path) if meshes.ASSETS.does_asset_exist(path)
                else tools.create_asset(path.rsplit("/", 1)[1], FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()))
        if not item:
            raise RuntimeError("Could not create " + path)
        if meshes.ASSETS.get_metadata_tag(item, meshes.TAG) != stamp:
            MEL.set_material_instance_parent(item, oak)
            MEL.set_material_instance_vector_parameter_value(item, "BaseColorFactor", u.LinearColor(*color, 1.0))
            MEL.update_material_instance(item)
            meshes.save(item, stamp)
        result.append(item)
    return result


def component(actor):
    return actor.get_component_by_class(u.StaticMeshComponent)


def spawn(actors, bed, label, model):
    actor = actors.spawn_actor_from_class(u.StaticMeshActor, bed.get_actor_location(), bed.get_actor_rotation())
    actor.set_actor_label(label)
    actor.tags = [u.Name("layout:shape")]
    comp = actor.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(model)
    comp.set_collision_profile_name("BlockAll")
    snap = u.AttachmentRule.SNAP_TO_TARGET
    actor.attach_to_actor(bed, "", snap, snap, snap, False)
    return actor


def copies_of(actors, receiver, parts, ghost):
    """The parts' copies in the move preview; parts and copies are hidden until their form is shown."""
    import furniture_layout as layout
    extra, copies = layout.preview_parts(actors, receiver.get_editor_property("FurnitureActor"), parts, ghost)
    keep = u.AttachmentRule.KEEP_WORLD
    for copy in copies:
        copy.attach_to_actor(receiver.get_editor_property("PreviewRoot"), "", keep, keep, keep, False)
    actors.destroy_actor(extra)
    for actor in parts:
        actor.set_actor_hidden_in_game(True)
        actor.set_actor_enable_collision(False)
    return copies


def exported(get, originals):
    """What ShapeHome puts back."""
    return {"ShapeParts": originals, "ShapePreviews": list(get("PreviewParts")), **{"Shape" + name: get(name) for name in (*LISTS, *BOXES)}}


def add_row(table, web_id, part):
    """The piece's `variant` surface on the hub; its number."""
    for name, value in (("Meshes", component(part)), ("Ids", web_id), ("Surfaces", "variant"), ("Catalogues", "form"),
                        ("Low", u.Vector(1, 1, 1)), ("High", u.Vector(-1, -1, -1)), ("Choices", "original"), ("Revisions", 0),
                        ("Shown", "original")):
        table["Fabric" + name].append(value)
    return len(table["FabricIds"]) - 1


def desk_models(originals):
    """[(mesh, material, part)] of the desk's corner form, each in the material of the exported desk's part like it."""
    worn = {patio.binding_source(component(a), 0).get_name(): component(a).get_material(0)
            for a in originals if component(a) and component(a).static_mesh}
    source, result = Path(__file__).read_bytes().replace(b"\r\n", b"\n") + Path(meshes.__file__).read_bytes().replace(b"\r\n", b"\n"), []
    for i, part in enumerate(json.loads(CORNER.read_text(encoding="utf-8"))["parts"]):
        like = part["like"]  # (a picture's material ends with its hash)
        material = next((item for name, item in worn.items() if name == like or like.endswith("_tex_") and name.startswith(like)), None)
        if material is None:
            raise RuntimeError(f"The exported desk has no part in {like}: {sorted(worn)}")
        path = f"{FOLDER}/SM_Shape_desk_{i}"
        stamp = hashlib.sha256(source + (json.dumps(part, sort_keys=True) + material.get_path_name()).encode()).hexdigest()
        asset = meshes.ASSETS.load_asset(path) if meshes.ASSETS.does_asset_exist(path) else None
        if not isinstance(asset, u.StaticMesh) or meshes.ASSETS.get_metadata_tag(asset, meshes.TAG) != stamp:
            asset = meshes.save(meshes.mesh(path, part["geometry"], material), stamp)
        result.append((asset, material, part))
    return result


def bind_desk(actors, receiver, ghost):
    """Olof's desk for a corner: its parts, tagged `light:<colour>` when the computer lights them (home_computers.py)."""
    get = receiver.get_editor_property
    desk, originals, web_id = get("FurnitureActor"), list(get("FurnitureParts")), get("FurnitureId")
    models = desk_models(originals)
    made = []
    for i, (model, material, part) in enumerate(models):
        actor = spawn(actors, desk, f"{web_id} hörn {i}", model)
        if part["light"]:
            actor.tags = [*actor.tags, u.Name("light:" + part["light"])]
        component(actor).set_material(0, material)
        component(actor).set_cast_shadow(part["shadow"])
        made.append(actor)
    copies = copies_of(actors, receiver, made, ghost)
    solid = [a for a in originals if component(a) and component(a).static_mesh]
    fields = {"ShapeCloth": [component(a) for a in made], "ShapeClothCopies": [component(a) for a in copies],
              "ShapeModels": [model for model, _, _ in models], "ShapeSwapped": solid, "ShapeSwappedCopies": list(get("PreviewParts")),
              **exported(get, originals)}
    for key, value in fields.items():
        receiver.set_editor_property(key, value)
    return made


def bind_daybed(receiver, upholstery, by_id, linen):
    """The daybed's bedding, each exported part found by its surface and its place (furniture-shapes.json `daybed`)."""
    get = receiver.get_editor_property
    web_id, originals, frame = get("FurnitureId"), list(get("FurnitureParts")), get("FurnitureActor").get_actor_transform()
    worn, loose = {}, []
    for surface in upholstery["surfaces"]:
        if surface["id"] == web_id:
            worn[surface["surface"]] = [by_id[node] for slot in surface["slots"] for node in slot["nodes"]]

    def middle(actor):
        box = component(actor).static_mesh.get_bounding_box()
        low, high = box.min, box.max
        place = component(actor).get_world_transform()
        corners = [frame.inverse_transform_location(place.transform_location(u.Vector(x, y, z)))
                   for x in (low.x, high.x) for y in (low.y, high.y) for z in (low.z, high.z)]
        return (min(p.x for p in corners) + max(p.x for p in corners)) / 2
    for part in linen:
        found = [a for a in worn.get(part["surface"], []) if a not in loose and abs(middle(a) - 100 * part["x"]) < BEDDING_OFF]
        if len(found) != 1:
            raise RuntimeError(f"The exported {part} of {web_id} has changed: {[(a.get_actor_label(), middle(a)) for a in worn.get(part['surface'], [])]}")
        loose.append(found[0])
    old = iter(get("PreviewParts"))
    ghosts = {a: next(old) for a in originals if component(a) and component(a).static_mesh}
    fields = {"ShapeLoose": [component(a) for a in loose], "ShapeLooseCopies": [component(ghosts[a]) for a in loose],
              "ShapeLooseHome": [component(a).get_relative_transform() for a in loose], **exported(get, originals)}
    for key, value in fields.items():
        receiver.set_editor_property(key, value)
    return loose


def bind(actors, receivers, by_id, measurements, ghost):
    """The pool of parts on the exported sofa and armchair, the desk's parts, and their `variant` surface on the hub. After
    loft.bind, which fills BlockHalf and BlockOffset."""
    spec, build_spec = (json.loads(path.read_text(encoding="utf-8")) for path in (SPEC, MESHES))
    upholstery = measurements["interaction"]["furnitureMaterials"]["upholstery"]
    hub = next(r for r in receivers if r.get_editor_property("IsHub"))
    prop = hub.get_editor_property
    lists = ("FabricMeshes", "FabricIds", "FabricSurfaces", "FabricCatalogues", "FabricLow", "FabricHigh", "FabricChoices",
             "FabricRevisions", "FabricShown", "FabricSlotMeshes", "FabricSlotElements", "FabricSlotOf", "FabricSlotKeys")
    table = {name: list(prop(name)) for name in lists}
    materials = dict(prop("FabricMaterials").items())
    exit_spots = [row["spot"] for row in measurements["spawn"]["restExit"]["rows"] for _ in row["candidates"]]  # (furniture_seats.props)
    rows, pieces = [], []
    for index, receiver in enumerate(receivers):
        get = receiver.get_editor_property
        web_id = get("FurnitureId")
        kind = spec["pieces"].get(web_id)
        if kind == "desk":
            made = bind_desk(actors, receiver, ghost)
            rows.append(add_row(table, web_id, made[0]))
            pieces.append(index)
            u.log(f"LUNDEN_FURNITURE_SHAPE {web_id}: {len(made)} parts for a corner, row {rows[-1]}")
        if kind == "daybed":
            made = bind_daybed(receiver, upholstery, by_id, spec["daybed"]["linen"])
            rows.append(add_row(table, web_id, made[0]))
            pieces.append(index)
            u.log(f"LUNDEN_FURNITURE_SHAPE {web_id}: {len(made)} parts of the bedding, row {rows[-1]}")
        if kind not in CLOTH:
            continue
        bed, originals = get("FurnitureActor"), list(get("FurnitureParts"))
        nodes = {}
        for surface in upholstery["surfaces"]:
            if surface["id"] == web_id:
                nodes[surface["surface"]] = [by_id[node] for slot in surface["slots"] for node in slot["nodes"]]
        names = [c["id"] for c in spec["cushions"][kind]] + [spec["throw"]["id"] if kind == "sofa" else spec["chairThrow"]]
        if set(nodes) != {"textile", *names} or any(len(found) != 1 for found in nodes.values()):
            raise RuntimeError(f"The exported parts of {web_id} have changed: {sorted(nodes)}")
        cover, loose = nodes["textile"][0], [nodes[name][0] for name in names]
        legs = [a for a in originals if a not in (cover, *loose) and component(a) and component(a).static_mesh]
        if len(legs) != 1:
            raise RuntimeError(f"Expected one mesh with the legs of {web_id}, found {len(legs)}")
        fabric, wood = component(cover).get_material(0), component(legs[0]).get_material(0)
        stock = models(build_spec, fabric, wood)
        leg = next(model for model, part in zip(stock, build_spec["meshes"]) if part["kind"] == "leg")

        cloth = [spawn(actors, bed, f"{web_id} klädsel {i}", stock[0]) for i in range(CLOTH[kind])]
        feet = [spawn(actors, bed, f"{web_id} ben {i}", leg) for i in range(FEET[kind])]
        copies = copies_of(actors, receiver, cloth + feet, ghost)
        old = iter(get("PreviewParts"))
        ghosts = {a: next(old) for a in originals if component(a) and component(a).static_mesh}
        swapped = [cover, legs[0]]
        seats = list(get("SeatIndex"))
        fields = {
            "ShapeCloth": [component(a) for a in cloth], "ShapeClothCopies": [component(a) for a in copies[:len(cloth)]],
            "ShapeFeet": [component(a) for a in feet], "ShapeFeetCopies": [component(a) for a in copies[len(cloth):]],
            "ShapeModels": stock, "ShapeWoods": woods(wood, build_spec["woods"]),
            "ShapeSwapped": swapped, "ShapeSwappedCopies": [ghosts[a] for a in swapped],
            "ShapeLoose": [component(a) for a in loose], "ShapeLooseCopies": [component(ghosts[a]) for a in loose],
            "ShapeLooseHome": [component(a).get_relative_transform() for a in loose],
            "ShapeExitSeat": [seats.index(exit_spots[j]) for j in get("ExitIndex")],
            **exported(get, originals),
        }
        if kind == "sofa" and (len(seats), len(fields["ShapeSoftAt"])) != (4, 2):
            raise RuntimeError(f"The exported sofa has {len(seats)} seats and {len(fields['ShapeSoftAt'])} soft tops, not 4 and 2")
        for key, value in fields.items():
            receiver.set_editor_property(key, value)
        # The parts wear the sofa's own textile surface, with the fabric's metres in their only UV channel
        textile = next(i for i, pair in enumerate(zip(table["FabricIds"], table["FabricSurfaces"])) if pair == (web_id, "textile"))
        key = "s:" + fabric.get_path_name()
        for choice, item in fabric_assets.upholstery_variations(fabric, upholstery, channel=0).items():
            materials[key + "/" + choice] = item
        for actor in cloth:
            component(actor).set_material(0, fabric)
            for name, value in (("Meshes", component(actor)), ("Elements", 0), ("Of", textile), ("Keys", key)):
                table["FabricSlot" + name].append(value)
        rows.append(add_row(table, web_id, cloth[0]))
        pieces.append(index)
        u.log(f"LUNDEN_FURNITURE_SHAPE {web_id}: {len(cloth)} cloth parts, {len(feet)} legs, {len(loose)} loose, row {rows[-1]}")
    if len(rows) != len(CLOTH) + 2:
        raise RuntimeError(f"Expected {len(CLOTH) + 2} pieces with a form of their own, found {len(rows)}")
    for name, value in {**table, "FabricMaterials": materials, "ShapeRows": rows, "ShapePieces": pieces}.items():
        hub.set_editor_property(name, value)
