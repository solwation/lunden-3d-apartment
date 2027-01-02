"""#2845: the places to sit move with a moved chair, stool or armchair (src/rearrange.js placePiece: rest.spots).

The player's BPC_LundenRest and BPC_LundenNetwork keep the spots as world coordinates in arrays by spot index
(measurements.json spawn.rest.spots). Each receiver knows its piece's indices and the spots in the piece's own frame;
FollowSeats writes them back from where the piece stands, so E finds the seat there and the others see you sit on it.
A clubhouse's later spots are appended after these, so the indices hold.

The same step moves what else belongs to the piece: the floor points to stand up on (ExitCandidates, build_rest_exit.py), a
plant's watering box on it (BPC_LundenWatering PlantCentres, build_watering.py: the wardrobe plant's too, #2339), the
indoor cat's places on it and the soft tops where a carried cat may be put down (build_indoor_cats.py). A soft top is an
axis-aligned box: exact at quarter turns, else the largest box of its shape inside the turned one.

FollowTops moves the hand's put-down tops on the piece (BPC_LundenHand TopMin/TopMax, the same boxes), the carried things
whose export home is inside the piece while they still are, a rug's place for the hand (RugCentre, RugYaw) (HomeItems: the basketball in its wall holder) and the others lying on them (src/furnituregroups.js looseOn, src/rearrange.js carry): every thing of the hand that is neither held nor in
a slot and stands on one of the piece's tops where the piece stood (LastFrame) keeps its place on it. Its new pose is
saved as a placed thing (RememberHome), so a restart, which replays the layout from the export pose, finds it there. Fixed
decoration on a top that the web carries along but Unreal imports as a level actor of its own (the fruit bowl, src/fruit.js
FruitBowl.carryable) is listed at build time (Decor) and moves with the piece, and so do the actors built later under its
tags (DecorTags: the display cabinet's own light and washes, build_cabinet_washes.py; the soft shade under each piece,
build_contact_shadows.py).

FollowLamps moves the piece's BP_LundenLamp actors (the lighting level's lamp:<id>, src/rearrange.js placePiece: lamp.pos).
Their light function (stair_lamp.py, #2732) is the plan's visibility from the exported place, so away from it a lamp's light
casts real shadows instead (the walls stop it; #2952: Unreal may be better than the web's wash), and back home it is masked again."""
import json
from pathlib import Path

import unreal as u

import contact_shadows
from furniture_edit_graph import ME, remote
import player_parts as pp

HAND = "/Game/Lunden/Player/BPC_LundenHand"
BP_ACTOR = u.BlueprintEditorLibrary.get_object_reference_type(u.Actor.static_class())
MATERIAL = u.BlueprintEditorLibrary.get_object_reference_type(u.MaterialInterface.static_class())
LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
TRANSFORM = u.BlueprintEditorLibrary.get_struct_type(u.Transform.static_struct())
CABINET_WASHES = 5  # build_cabinet_washes.py: three door washes and two glass compartments
THING_ABOVE = 30.0  # cm over a top a thing may stand (a fruit in the bowl on the coffee table; assumption)
WATERING = "/Game/Lunden/Watering/BPC_LundenWatering"  # build_watering.py: the plants' pick boxes (PlantCentres)
REST = "/Game/Lunden/Player/BPC_LundenRest"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
CAT = "/Game/Lunden/Cats/BP_LundenIndoorCat"
CAT_TAG = "indoor-cat"
ON_PIECE = (1, 2)  # export-indoor-cats.js spots.on: a seat, a bed
WARM = 3  # a warm top (a table, a chest): follows the piece that owns that top
ARRAY = "KismetArrayLibrary:"
VECTORS = {"SeatEye": "SpotEye", "SeatAim": "SpotAim"}
TURNS = {"SeatYaw": "SpotYaw", "SeatStartYaw": "SpotStartYaw"}
INSTANCE_FIELDS = ("SeatIndex", *VECTORS, *TURNS, "SeatRoot", "ExitIndex", "ExitAt", "CatIndex", "CatAt", "CatYaw", "SoftIndex", "SoftAt", "SoftHalf", "TopIndex", "TopAt",
                   "TopHalf", "TopSpan", "LastFrame", "Decor", "DecorTags", "LampTags", "LampAt", "PlantIndex", "PlantAt", "HomeItems", "BoxLow", "BoxHigh", "RugIndex", "RugAt", "RugYawHome")
VARIABLES = {**{n: pp.array(pp.INT) for n in ("SeatIndex", "ExitIndex", "CatIndex", "SoftIndex", "TopIndex")},
             **{n: pp.array(pp.VEC) for n in (*VECTORS, "SeatRoot", "ExitAt", "CatAt", "SoftAt", "SoftHalf", "TopAt", "TopHalf", "TopSpan")},
             "LastFrame": TRANSFORM, "Decor": pp.array(BP_ACTOR), "DecorTags": pp.array(pp.NAME), "PlantIndex": pp.array(pp.INT), "PlantAt": pp.array(pp.VEC), "HomeItems": pp.array(pp.INT), "BoxLow": pp.VEC, "BoxHigh": pp.VEC,
             "RugIndex": pp.array(pp.INT), "RugAt": pp.array(pp.VEC), "RugYawHome": pp.array(pp.REAL), "LampTags": pp.array(pp.NAME), "LampAt": pp.array(pp.VEC),
             "LampMasks": pp.array(MATERIAL), "LampsFound": pp.BOOL,
             **{n: pp.array(pp.REAL) for n in (*TURNS, "CatYaw")}}
BED_CARE = "/Game/Lunden/BedCare/BPC_LundenBedCare"
LOFT_SPEC = Path(__file__).resolve().parents[1] / "loft-bed.json"
LOFT_FIELDS = {"LoftUpperSpot": pp.INT, "LoftEye": pp.VEC, "LoftAim": pp.VEC, "LoftRoot": pp.VEC,
               "BunkName": pp.STRING, "BunkItem": pp.STRING}
VARIABLES.update(LOFT_FIELDS)
INSTANCE_FIELDS += tuple(LOFT_FIELDS)
FUNCTIONS = ("UpdateLoftBed", "FollowSeats", "FollowCat", "FollowTops", "FollowLamps")


def loft_active(g):
    return g.pure("KismetStringLibrary:StartsWith", SourceString=g.get("LoftChoice"), InPrefix="loft-")


def update_loft_bed(bp):
    g, _ = pp.function(bp, "UpdateLoftBed")
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("LoftUpperSpot"), B=0))
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    path = pp.class_path(BED_CARE)
    care = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=path), BED_CARE)
    g.run(path + ":SetLoft", target=care, Upper=g.get("LoftUpperSpot"), Active=loft_active(g),
          Flat=g.get("LoftDuvet"), Folded=g.get("LoftRumpled"))


def loft_props(row, spots, local):
    if not (row.get("webId") or "").startswith("f-bunk-"):
        return {"LoftUpperSpot": -1}
    top, original = next((i, s) for i, s in spots if s["kind"] == "lie" and s["index"] == 1)
    loft = json.loads(LOFT_SPEC.read_text(encoding="utf-8"))["spot"]
    # Model origins and rotations can differ from the exported furniture frame.
    pose = row["unreal"]
    def point(v):
        return local([x + sum(pose["axes"][axis][k] * d for axis, d in zip("xyz", v))
                      for k, x in enumerate(pose["location"])])
    return {"LoftUpperSpot": top, "BunkName": original["name"], "BunkItem": original["item"],
            "LoftEye": point(loft["eye"]["unreal"]), "LoftAim": point(loft["aim"]["unreal"]),
            "LoftRoot": point(loft["networkRoot"]["baseCm"])}


def build(bp):
    update_loft_bed(bp)
    g, _ = pp.function(bp, "FollowSeats")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    part = lambda path: pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(path)), path)  # noqa: E731
    rest, network = part(REST), part(NETWORK)
    piece = g.get("FurnitureActor")
    frame = g.pure("Actor:GetTransform", target=piece)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=piece)), "Yaw")
    spot, n, done = g.loop(g.get("SeatIndex"))

    def write(owner, path, name, item, g=g, spot=spot):
        g.run(ARRAY + "Array_Set", TargetArray=g.get(name, pp.class_path(path), owner), Index=spot, Item=item, bSizeToFit=False)

    # Keep network/rest indices stable. As in build_picnic, park only the unused
    # aim points. PickBlocked must also ignore these places when counting free beds.
    upper = g.op("EqualEqual_IntInt", A=spot, B=g.get("LoftUpperSpot"))
    active = loft_active(g)
    use = g.op("BooleanAND", A=active, B=upper)
    parked = g.op("BooleanAND", A=active, B=g.op("Not_PreBool", A=upper))

    def moved(name):
        at = g.op("SelectVector", A=g.get("Loft" + name), B=g.item(g.get("Seat" + name), n), bPickA=use)
        return g.op("TransformLocation", T=frame, Location=at)

    write(rest, REST, "SpotEye", moved("Eye"))
    write(rest, REST, "SpotAim", g.op("SelectVector", A="0,0,100000", B=moved("Aim"), bPickA=parked))
    for mine, theirs in TURNS.items():
        write(rest, REST, theirs, g.op("Add_DoubleDouble", A=g.item(g.get(mine), n), B=yaw))
    write(network, NETWORK, "RootBases", moved("Root"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("LoftUpperSpot"), B=0))
    write(rest, REST, "SpotName", g.op("SelectString", A="loftsängen", B=g.get("BunkName"), bPickA=use))
    write(rest, REST, "SpotItem", g.op("SelectString", A="", B=g.get("BunkItem"), bPickA=parked))
    g = g.fork(done, 900)
    spot, n, done = g.loop(g.get("ExitIndex"))
    write(rest, REST, "ExitCandidates", g.op("TransformLocation", T=frame, Location=g.item(g.get("ExitAt"), n)), g, spot)
    g = g.fork(done, 1050)
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("PlantIndex")), B=0))
    water = part(WATERING)
    spot, n, _ = g.loop(g.get("PlantIndex"))
    write(water, WATERING, "PlantCentres", g.op("TransformLocation", T=frame, Location=g.item(g.get("PlantAt"), n)), g, spot)

    g, _ = pp.function(bp, "FollowCat")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=CAT_TAG)
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=found), B=0))
    cat = g.cast(g.item(found, 0), ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CAT)))
    piece = g.get("FurnitureActor")
    frame = g.pure("Actor:GetTransform", target=piece)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=piece)), "Yaw")
    spot, n, done = g.loop(g.get("CatIndex"))
    write(cat, CAT, "SpotCm", g.op("TransformLocation", T=frame, Location=g.item(g.get("CatAt"), n)), g, spot)
    write(cat, CAT, "SpotYaw", g.op("Add_DoubleDouble", A=g.item(g.get("CatYaw"), n), B=yaw), g, spot)
    g = g.fork(done, 700)
    spot, n, _ = g.loop(g.get("SoftIndex"))
    centre, half = fitted(g, frame, yaw, g.item(g.get("SoftAt"), n), g.item(g.get("SoftHalf"), n))
    write(cat, CAT, "SoftMin", g.op("Subtract_VectorVector", A=centre, B=half), g, spot)
    write(cat, CAT, "SoftMax", g.op("Add_VectorVector", A=centre, B=half), g, spot)

    tops(bp, write)
    lamps(bp)


def lamps(bp):
    g, _ = pp.function(bp, "FollowLamps")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("LampTags")), B=0))
    # (the lighting level streams in on its own: until every lamp is there, try again shortly)
    found = g.branch(g.op("Not_PreBool", A=g.get("LampsFound")))  # (first: find them and keep their masks)
    g.set("LampsFound", True)
    tag, i, done = g.loop(g.get("LampTags"))
    there = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=there), B=0))
    g.set("LampsFound", False)
    g = g.fork(done, 700)
    absent = g.branch(g.get("LampsFound"))
    g.fork(absent, 850).run("KismetSystemLibrary:K2_SetTimer", FunctionName="FollowLamps", Time=0.5, bLooping=False)
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("LampMasks"))
    tag, i, done = g.loop(g.get("LampTags"))
    there = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    light = g.pure("Actor:GetComponentByClass", target=g.item(there, 0), ComponentClass="/Script/Engine.PointLightComponent")
    g.run(ARRAY + "Array_Add", TargetArray=g.get("LampMasks"), NewItem=g.get("LightFunctionMaterial", "/Script/Engine.LightComponent",
                                                                             g.cast(light, ["CastToActor"], u.Actor.static_class(), u.PointLightComponent.static_class())))
    g.fork(done, 1000).run("KismetSystemLibrary:K2_SetTimer", FunctionName="FollowLamps", Time=0.01, bLooping=False)  # (now placed)
    g = g.fork(found, 1100)
    piece = g.get("FurnitureActor")
    frame = g.pure("Actor:GetTransform", target=piece)
    away = g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=piece),
                                                                  V2=g.get("HomeLocation")), B=0.5),
                B=g.op("Not_PreBool", A=g.op("EqualEqual_RotatorRotator", A=g.pure("Actor:K2_GetActorRotation", target=piece),
                                             B=g.get("HomeRotation"), ErrorTolerance=0.01)))
    tag, i, _ = g.loop(g.get("LampTags"))
    lamp = g.item(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag), 0)
    g.run("Actor:K2_SetActorLocation", target=lamp, NewLocation=g.op("TransformLocation", T=frame, Location=g.item(g.get("LampAt"), i)),
          bSweep=False, bTeleport=True)
    light = g.cast(g.pure("Actor:GetComponentByClass", target=lamp, ComponentClass="/Script/Engine.PointLightComponent"),
                   ["CastToActor"], u.Actor.static_class(), u.PointLightComponent.static_class())
    g.run("LightComponentBase:SetCastShadows", target=light, bNewValue=away)
    home = g.branch(away)
    g.run("LightComponent:SetLightFunctionMaterial", target=light)  # (none)
    h = g.fork(home, 1300)
    h.run("LightComponent:SetLightFunctionMaterial", target=light, NewLightFunctionMaterial=h.item(h.get("LampMasks"), i))


def fitted(g, frame, yaw, at, half_at_home):
    """A box's centre and half size where the piece stands (see the module's note)."""
    home = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.get("HomeRotation")), "Yaw")
    turn = g.op("Subtract_DoubleDouble", A=yaw, B=home)
    size = g.node_of("KismetMathLibrary:BreakVector", InVec=half_at_home)
    mul, div, add = ("%s_DoubleDouble" % op for op in ("Multiply", "Divide", "Add"))
    c, s = (g.pure("KismetMathLibrary:Abs", A=g.pure("KismetMathLibrary:" + f, A=turn)) for f in ("DegCos", "DegSin"))
    straight = g.op("GreaterEqual_DoubleDouble", A=c, B=s)
    a = g.op("SelectFloat", A=pp.out(size, "X"), B=pp.out(size, "Y"), bPickA=straight)
    b = g.op("SelectFloat", A=pp.out(size, "Y"), B=pp.out(size, "X"), bPickA=straight)
    more, less = g.op("FMax", A=c, B=s), g.op("FMin", A=c, B=s)
    fit = lambda x, y: g.op(div, A=x, B=g.op(add, A=g.op(mul, A=x, B=more), B=g.op(mul, A=y, B=less)))  # noqa: E731
    scale = g.op("FMin", A=fit(a, b), B=fit(b, a))
    half = g.op("MakeVector", X=g.op(mul, A=a, B=scale), Y=g.op(mul, A=b, B=scale), Z=0)
    return g.op("TransformLocation", T=frame, Location=at), half


def in_turn(g):
    """Two chains that run before g goes on, each to its end. (A new Sequence node has two outputs, so the second chain hangs on another.)"""
    ends = []
    for _ in range(2):
        node = g.named("Utilities|FlowControl|Sequence")
        g.step(node, exec_out="then_1")
        ends.append(pp.out(node, "then_0"))
    return ends


def tops(bp, write):
    g, _ = pp.function(bp, "FollowTops")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND)), HAND)
    H = pp.class_path(HAND)
    # (the hand restores the saved things first: until then try again shortly, the layout row is not offered twice)
    ready = g.branch(g.get("HomeReady", H, hand))
    g.fork(ready, 900).run("KismetSystemLibrary:K2_SetTimer", FunctionName="FollowTops", Time=0.5, bLooping=False)
    piece = g.get("FurnitureActor")
    frame = g.pure("Actor:GetTransform", target=piece)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=piece)), "Yaw")
    # #3422: PlantCentres (FollowSeats) is where to aim. The water stream
    # instead ends at SoilPoints, a different point inside the same pot.
    # Convert it before LastFrame is replaced, even on a move without tops.
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    soil = g.fork(pp.out(steps, "then_0"), g.y + 600)
    away = lambda g: g.get("Stored")  # noqa: E731  (#3485, furniture_store.py ParkPiece: the piece is parked, LastFrame is where it stood)
    here = lambda g: g.op("Not_PreBool", A=away(g))  # noqa: E731
    soil.branch(here(soil))
    soil.branch(soil.op("Greater_IntInt", A=soil.pure(ARRAY + "Array_Length", TargetArray=soil.get("PlantIndex")), B=0))
    water = pp.cast_component(soil, soil.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(WATERING)), WATERING)
    plant, _, _ = soil.loop(soil.get("PlantIndex"))
    old = soil.item(soil.get("SoilPoints", pp.class_path(WATERING), water), plant)
    local = soil.op("InverseTransformLocation", T=soil.get("LastFrame"), Location=old)
    write(water, WATERING, "SoilPoints", soil.op("TransformLocation", T=frame, Location=local), soil, plant)

    parked = g.branch(here(g))  # (ParkPiece has moved the decoration)
    decor, _, after = g.loop(g.get("Decor"))
    g.run("Actor:K2_SetActorTransform", target=decor, bSweep=False, bTeleport=True, NewTransform=g.op(
        "ComposeTransforms", A=g.op("MakeRelativeTransform", A=g.pure("Actor:GetTransform", target=decor), RelativeTo=g.get("LastFrame")), B=frame))
    g = g.fork(after, 1650)
    # (built after the interaction level, so found by tag: the display cabinet's washes and its own light)
    tag, _, after = g.loop(g.get("DecorTags"))
    decor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=decor), NewMobility="Movable")  # (built static)
    g.run("Actor:K2_SetActorTransform", target=decor, bSweep=False, bTeleport=True, NewTransform=g.op(
        "ComposeTransforms", A=g.op("MakeRelativeTransform", A=g.pure("Actor:GetTransform", target=decor), RelativeTo=g.get("LastFrame")), B=frame))
    g = g.fork(after, 1800)
    any_items = g.op("Greater_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("TopAt")),
                                             B=g.pure(ARRAY + "Array_Length", TargetArray=g.get("HomeItems"))),
                                             B=g.pure(ARRAY + "Array_Length", TargetArray=g.get("RugIndex"))), B=0)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(parked, pp.inp(merge, "execute"))
    bare = g.branch(any_items)
    b = g.fork(bare, 1100)
    b.branch(here(b))
    b.set("LastFrame", frame)
    first, second = in_turn(g)
    case = g.fork(first, g.y + 600)
    case.branch(away(case))
    case.run(ME + "FindCase")  # #3579
    back = g.fork(second, g.y + 1200)
    back.branch(here(back))
    back.branch(back.get("Returning"))

    def thing_of(g, item, index, also, recover=False):
        """(thing, its pose relative to LastFrame) of a loose thing of the hand (not held, not in a slot), else the chain stops."""
        loose = g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=g.get("Held", H, hand), B=index),
                     B=g.op("Not_PreBool", A=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("SlotItems", H, hand), ItemToFind=index)))
        # #3422: a thing in a drawer already moved with its front. Even after a short
        # move it can still be within the old bounds, so never carry it a second time.
        free = g.op("Less_IntInt", A=g.item(g.get("ItemPlaces", H, hand), index), B=0)
        g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=loose, B=free), B=also))
        tag = g.pure("KismetStringLibrary:Conv_StringToName", InString=g.pure("KismetStringLibrary:Concat_StrStr", A="carry:",
                     B=g.pure("KismetStringLibrary:Conv_NameToString", InName=item)))
        boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
        g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=boxes), B=0))
        if recover:
            # Place disables a peer-held thing's grab box. Only local finds
            # can be hidden like that in their drawer without a remote owner.
            local = g.pure(ARRAY + "Array_Contains", TargetArray=g.get("DrawerItems", H, hand), ItemToFind=index)
            g.branch(g.op("BooleanOR", A=local, B=g.pure("Actor:GetActorEnableCollision", target=g.item(boxes, 0))))
        thing = g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0))
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
        return thing, g.op("MakeRelativeTransform", A=g.pure("Actor:GetTransform", target=thing), RelativeTo=g.get("LastFrame"))

    def on_secretary(g, tag):
        return g.op("BooleanOR", A=g.op("EqualEqual_NameName", A=tag, B="furn_secretary_cactus"),
                    B=g.op("EqualEqual_NameName", A=tag, B="furn_secretary_owl"))

    def move_home(g, index):
        g.branch(g.item(g.get("HomeKnown", H, hand), index))
        moved = lambda v: g.op("TransformLocation", T=frame, Location=g.op("InverseTransformLocation", T=g.get("LastFrame"), Location=v))  # noqa: E731
        write(hand, HAND, "HomeLocation", moved(g.item(g.get("HomeLocation", H, hand), index)), g, index)
        turned = g.op("ComposeRotators", A=g.item(g.get("HomeRotation", H, hand), index),
                      B=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("Subtract_DoubleDouble", A=yaw, B=pp.out(
                          g.node_of("KismetMathLibrary:BreakRotator", InRot=g.op("TransformRotation", T=g.get("LastFrame"), Rotation="0,0,0")), "Yaw"))))
        write(hand, HAND, "HomeRotation", turned, g, index)

    def near_home(g, index, thing):
        return g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing),
                                                V2=g.item(g.get("HomeLocation", H, hand), index)), B=1.0)

    def come_back(g):
        """#3579: out of Förrådet: what fell from the piece and was never touched goes back to its place on it (src/rearrange.js `dropped`);
        the rest has its place there again, wherever it is now."""
        index, k, done = g.loop(g.get("Dropped"))
        g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
        g.set("AtHome", False)
        first, second = in_turn(g)
        tag = g.item(g.get("ItemTags", H, hand), index)
        still = g.fork(first, g.y + 300)
        thing, _ = thing_of(still, tag, index, True)
        still.set("AtHome", near_home(still, index, thing))
        home = g.fork(second, g.y + 600)
        write(hand, HAND, "HomeLocation", home.item(home.get("DroppedAt"), k), home, index)
        write(hand, HAND, "HomeRotation", home.item(home.get("DroppedTurn"), k), home, index)
        move_home(home, index)
        other, _, _ = home.loop(home.get("Receivers"))
        home.run(ME + "ForgetDropped", target=other, Index=index)
        g.branch(g.get("AtHome"))
        thing, _ = thing_of(g, tag, index, True)
        g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=g.item(g.get("HomeLocation", H, hand), index),
              NewRotation=g.item(g.get("HomeRotation", H, hand), index), bSweep=False, bTeleport=True)
        g.run(H + ":RememberHome", target=hand, Placed=True, Index=index, Thing=thing, Returned=True)
        g = g.fork(done, g.y + 900)
        g.run(ARRAY + "Array_Clear", TargetArray=g.get("Dropped"))

    def drop(g, index, thing):
        """#3485: src/rearrange.js dropLoose: straight down to the highest top under it, else the rug or the floor. #3579: a glass or
        bottle goes behind the cabinet's glass doors when there is one under the piece (FindCase). A thing in its own place keeps
        being in its place (Returned: nothing is saved, so a restart lets it fall again), and remembers the old one."""
        g.run(H + ":CacheHome", target=hand, Index=index, Thing=thing)
        g.set("AtHome", near_home(g, index, thing))
        steps = g.named("Utilities|FlowControl|Sequence")
        g.step(steps, exec_out="then_1")
        keep = g.fork(pp.out(steps, "then_0"), g.y + 300)
        keep.branch(keep.get("AtHome"))
        keep.run(ARRAY + "Array_Add", TargetArray=keep.get("Dropped"), NewItem=index)
        keep.run(ARRAY + "Array_Add", TargetArray=keep.get("DroppedAt"), NewItem=keep.item(keep.get("HomeLocation", H, hand), index))
        keep.run(ARRAY + "Array_Add", TargetArray=keep.get("DroppedTurn"), NewItem=keep.item(keep.get("HomeRotation", H, hand), index))
        place = g.run(ME + "CasePlace", Index=index)
        falls = g.branch(g.op("BooleanAND", A=g.get("AtHome"), B=pp.out(place, "Found")))
        cabinet = remote(g, g.item(g.get("ShowCabinets"), g.get("CaseSet")), "FurnitureActor")
        yaw_of = lambda turn: pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=turn), "Yaw")  # noqa: E731
        by = g.op("Subtract_DoubleDouble", A=yaw_of(g.pure("Actor:K2_GetActorRotation", target=cabinet)), B=yaw_of(g.op("TransformRotation", T=g.get("LastFrame"), Rotation="0,0,0")))
        write(hand, HAND, "HomeLocation", g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=cabinet), Location=pp.out(place, "At")), g, index)
        write(hand, HAND, "HomeRotation", g.op("ComposeRotators", A=g.item(g.get("HomeRotation", H, hand), index), B=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=by)), g, index)
        g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=g.item(g.get("HomeLocation", H, hand), index),
              NewRotation=g.item(g.get("HomeRotation", H, hand), index), bSweep=False, bTeleport=True)
        g.run(H + ":RememberHome", target=hand, Placed=True, Index=index, Thing=thing, Returned=True)
        g = g.fork(falls, g.y + 700)
        box = g.node_of("Actor:GetActorBounds", target=thing, bOnlyCollidingComponents=False)
        # #3466: multi-part holdables (such as the TV remote) keep their meshes on attached child actors under an empty
        # SceneComponent root, so GetActorBounds returns (0,0,0)/(0,0,0); fall back to actor location and RestLift.
        has_box = g.op("Greater_DoubleDouble", A=g.op("VSize", A=pp.out(box, "BoxExtent")), B=0.01)
        origin = g.op("SelectVector", A=pp.out(box, "Origin"), B=g.pure("Actor:K2_GetActorLocation", target=thing), bPickA=has_box)
        at = g.node_of("KismetMathLibrary:BreakVector", InVec=origin)
        box_bottom = g.op("Subtract_DoubleDouble", A=pp.out(at, "Z"), B=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=pp.out(box, "BoxExtent")), "Z"))
        loc_bottom = g.op("Subtract_DoubleDouble", A=pp.out(at, "Z"),
                          B=g.op("Subtract_DoubleDouble", A=g.item(g.get("RestLift", H, hand), index), B=0.1))
        bottom = g.op("SelectFloat", A=box_bottom, B=loc_bottom, bPickA=has_box)
        g.set("DropTo", g.get("FloorZ"))
        spot, r, done = g.loop(g.get("RugCentre", H, hand))
        rug = g.node_of("KismetMathLibrary:BreakVector", InVec=spot)
        size = g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("RugHalf", H, hand), r))
        # (RugYaw is the hand's sense, furniture_preview.rug_lift)
        off = g.op("RotateAngleAxis", InVect=g.op("MakeVector", X=g.op("Subtract_DoubleDouble", A=pp.out(at, "X"), B=pp.out(rug, "X")),
                                                  Y=g.op("Subtract_DoubleDouble", A=pp.out(at, "Y"), B=pp.out(rug, "Y")), Z=0),
                   AngleDeg=g.item(g.get("RugYaw", H, hand), r), Axis="0,0,1")
        o = g.node_of("KismetMathLibrary:BreakVector", InVec=off)
        less = lambda a, b: g.op("LessEqual_DoubleDouble", A=a, B=b)  # noqa: E731
        size_of = lambda v: g.pure("KismetMathLibrary:Abs", A=v)  # noqa: E731
        square = g.op("BooleanAND", A=less(size_of(pp.out(o, "X")), pp.out(size, "X")), B=less(size_of(pp.out(o, "Y")), pp.out(size, "Y")))
        on = g.op("BooleanOR", A=g.op("BooleanAND", A=g.item(g.get("RugRound", H, hand), r), B=less(g.op("VSizeXY", A=off), pp.out(size, "X"))),
                  B=g.op("BooleanAND", A=g.op("Not_PreBool", A=g.item(g.get("RugRound", H, hand), r)), B=square))
        rise = g.op("Subtract_DoubleDouble", A=pp.out(rug, "Z"), B=g.get("FloorZ"))
        g.branch(g.op("BooleanAND", A=on, B=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=pp.out(rug, "Z"), B=g.get("DropTo")), B=less(rise, 10.0))))
        g.set("DropTo", pp.out(rug, "Z"))
        g = g.fork(done, g.y + 350)
        low, t, done = g.loop(g.get("TopMin", H, hand))
        lo = g.node_of("KismetMathLibrary:BreakVector", InVec=low)
        hi = g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("TopMax", H, hand), t))
        inside = [g.op("InRange_FloatFloat", Value=pp.out(at, axis), Min=pp.out(lo, axis), Max=pp.out(hi, axis), InclusiveMin=True, InclusiveMax=True) for axis in "XY"]
        # (its own tops are still written where it stood; the web's supportGap 6 cm)
        g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=inside[0], B=inside[1]), B=g.op("Not_PreBool", A=g.pure(
            ARRAY + "Array_Contains", TargetArray=g.get("TopIndex"), ItemToFind=t))))
        g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=pp.out(hi, "Z"), B=g.get("DropTo")),
                      B=g.op("Less_DoubleDouble", A=pp.out(hi, "Z"), B=g.op("Add_DoubleDouble", A=bottom, B=6.0))))
        g.set("DropTo", pp.out(hi, "Z"))
        g = g.fork(done, g.y + 350)
        fall = g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=g.get("DropTo"), B=0.1), B=bottom)
        g.set("DropTo", fall)  # (now the way down: the bounds change with the move)
        g.branch(g.op("Less_DoubleDouble", A=g.get("DropTo"), B=0.0))
        down = g.op("MakeVector", X=0, Y=0, Z=g.get("DropTo"))
        g.run("Actor:K2_AddActorWorldOffset", target=thing, DeltaLocation=down, bSweep=False, bTeleport=True)
        g.run(H + ":RememberHome", target=hand, Placed=True, Index=index, Thing=thing, Returned=g.get("AtHome"))
        g.branch(g.item(g.get("HomeKnown", H, hand), index))
        write(hand, HAND, "HomeLocation", g.op("Add_VectorVector", A=g.item(g.get("HomeLocation", H, hand), index), B=down), g, index)

    def carry(g, index, thing, rel):
        fallen = g.branch(here(g))
        drop(g.fork(fallen, g.y + 900), index, thing)
        g.branch(g.op("Not_PreBool", A=g.get("Returning")))  # (nothing lay on it in Förrådet)
        g.run("Actor:K2_SetActorTransform", target=thing, NewTransform=g.op("ComposeTransforms", A=rel, B=frame), bSweep=False, bTeleport=True)
        g.run(H + ":RememberHome", target=hand, Placed=True, Index=index, Thing=thing, Returned=False)
        g.branch(g.op("Not_PreBool", A=on_secretary(g, g.item(g.get("ItemTags", H, hand), index))))
        move_home(g, index)

    come_back(back)
    # the things whose home is in the piece (src/furnituregroups.js looseOn: furnitureHome within it), while still inside it
    index, _, after = g.loop(g.get("HomeItems"))
    # A drawer item outside its slot is not fixed decoration inside the box.
    thing, rel = thing_of(g, g.item(g.get("ItemTags", H, hand), index), index,
                          g.op("Not_PreBool", A=g.item(g.get("ItemNeedsOpen", H, hand), index)))
    p = pp.out(g.node_of("KismetMathLibrary:BreakTransform", InTransform=rel), "Location")
    q = g.node_of("KismetMathLibrary:BreakVector", InVec=p)
    lo = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("BoxLow"))
    hi = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("BoxHigh"))
    within = [g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=pp.out(q, axis), B=g.op("Subtract_DoubleDouble", A=pp.out(lo, axis), B=1.0)),
                   B=g.op("LessEqual_DoubleDouble", A=pp.out(q, axis), B=g.op("Add_DoubleDouble", A=pp.out(hi, axis), B=1.0))) for axis in "XYZ"]
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=within[0], B=within[1]), B=within[2]))
    carry(g, index, thing, rel)
    g = g.fork(after, 1300)
    # and the others lying on its tops (onTop)
    item, index, done = g.loop(g.get("ItemTags", H, hand))
    # #3422: a restored owl or cactus may already be on the new top, in someone's
    # hand or on another table. Its home still follows the secretary (and only it).
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    homes = g.fork(pp.out(steps, "then_0"), g.y + 600)
    homes.branch(here(homes))
    homes.branch(homes.pure("KismetStringLibrary:EqualEqual_StrStr", A=homes.get("FurnitureId"), B="f-secretary-0-5.5-9.35-0-0"))
    drawer = homes.branch(on_secretary(homes, item))
    move_home(homes, index)

    # Original offline replays sometimes saved drawer contents as loose things
    # at their moved slot. Recover only there, during cache replay, never on a
    # live move. SendHome checks Fits and drops just that stale placement.
    r = homes.fork(drawer, homes.y + 600)
    r.branch(r.get("RestoringLayout"))
    r.branch(r.item(r.get("ItemNeedsOpen", H, hand), index))
    slot = r.item(r.get("ItemHomeSlots", H, hand), index)
    loose, _ = thing_of(r, item, index, r.op("GreaterEqual_IntInt", A=slot, B=0), recover=True)
    pose = r.node_of(H + ":SlotPose", target=hand, Slot=slot)
    distance = r.op("Vector_Distance", V1=r.pure("Actor:K2_GetActorLocation", target=loose), V2=pp.out(pose, "Location"))
    r.branch(r.op("Less_DoubleDouble", A=distance, B=1.0))  # hand_stores.SETTLE, cm
    r.run(H + ":SendHome", target=hand, Item=item)
    thing, rel = thing_of(g, item, index, g.op("Not_PreBool", A=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("HomeItems"), ItemToFind=index)))
    p = g.node_of("KismetMathLibrary:BreakVector", InVec=pp.out(g.node_of("KismetMathLibrary:BreakTransform", InTransform=rel), "Location"))
    top, t, _ = g.loop(g.get("TopAt"))
    c = g.node_of("KismetMathLibrary:BreakVector", InVec=top)
    h = g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("TopSpan"), t))
    near = lambda axis: g.op("LessEqual_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=g.op(  # noqa: E731
        "Subtract_DoubleDouble", A=pp.out(p, axis), B=pp.out(c, axis))), B=pp.out(h, axis))
    lift = g.op("Subtract_DoubleDouble", A=pp.out(p, "Z"), B=pp.out(c, "Z"))
    on = g.op("BooleanAND", A=g.op("BooleanAND", A=near("X"), B=near("Y")),
              B=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=lift, B=-2.0), B=g.op("LessEqual_DoubleDouble", A=lift, B=THING_ABOVE)))
    g.branch(on)
    carry(g, index, thing, rel)
    g = g.fork(done, 1500)
    # a rug's place for the hand (BPC_LundenHand RugCentre / RugYaw, build_hand.py FindSpot: the yaw turns the offset the other way)
    spot, n, after = g.loop(g.get("RugIndex"))
    write(hand, HAND, "RugCentre", g.op("TransformLocation", T=frame, Location=g.item(g.get("RugAt"), n)), g, spot)
    home_yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.get("HomeRotation")), "Yaw")
    write(hand, HAND, "RugYaw", g.op("Subtract_DoubleDouble", A=g.item(g.get("RugYawHome"), n),
                                     B=g.op("Subtract_DoubleDouble", A=yaw, B=home_yaw)), g, spot)
    g = g.fork(after, 1650)
    spot, n, last = g.loop(g.get("TopIndex"))
    centre, half = fitted(g, frame, yaw, g.item(g.get("TopAt"), n), g.item(g.get("TopHalf"), n))
    write(hand, HAND, "TopMin", g.op("Subtract_VectorVector", A=centre, B=half), g, spot)
    write(hand, HAND, "TopMax", g.op("Add_VectorVector", A=centre, B=half), g, spot)
    g = g.fork(last, 1800)
    g.branch(here(g))
    g.set("LastFrame", frame)


def top_owners(pieces, measurements):
    """Each hand top's owner among the bound pieces [(row id, model, low, high)]: the smallest one whose box holds its centre
    (the Christmas tree's wide box holds the side table's top; a dresser's highest point is the lamp on it), and not at that
    piece's foot (a night lamp's box starts on the nightstand's top)."""
    owners = {}
    for i, s in enumerate(measurements["interaction"]["carry"]["surfaces"]):
        at = u.Vector(*[(a + b) / 2 for a, b in zip(s["min"]["unreal"], s["max"]["unreal"])])
        best = None
        for ident, model, low, high in pieces:
            p = u.MathLibrary.inverse_transform_location(model.get_actor_transform(), at)
            if low.x - 2 < p.x < high.x + 2 and low.y - 2 < p.y < high.y + 2 and low.z + 5 < p.z < high.z + 2:  # (not at its foot)
                area = (high.x - low.x) * (high.y - low.y)
                if not best or area < best[0]:
                    best = (area, ident)
        if best:
            owners[i] = best[1]
    return owners


def item_owners(pieces, measurements, by_id):
    """The hand's things whose export home is inside a bound piece but on none of the hand's tops (the basketball in its
    wall holder; the web's furnitureHome, the thing's parent there, is not exported), each to the smallest such piece."""
    tops = [(s["min"]["unreal"], s["max"]["unreal"]) for s in measurements["interaction"]["carry"]["surfaces"]]
    owners = {}
    for i, c in enumerate(measurements["interaction"]["carry"]["items"]):
        if c["id"] not in by_id:
            continue
        at = by_id[c["id"]].get_actor_location()
        if any(lo[0] - 2 <= at.x <= hi[0] + 2 and lo[1] - 2 <= at.y <= hi[1] + 2 and -2 <= at.z - lo[2] <= THING_ABOVE for lo, hi in tops):
            continue  # (on a top: the tops' rule takes it)
        best = None
        for ident, model, low, high in pieces:
            p = u.MathLibrary.inverse_transform_location(model.get_actor_transform(), at)
            if low.x - 1 < p.x < high.x + 1 and low.y - 1 < p.y < high.y + 1 and low.z - 1 < p.z < high.z + 1:
                area = (high.x - low.x) * (high.y - low.y)
                if not best or area < best[0]:
                    best = (area, ident)
        if best:
            owners[i] = best[1]
    return owners


def props(row, model, measurements, low, high, by_id=None, owners=None, item_owners=None):
    """The piece's spots in its own frame at the exported place."""
    home, turn = model.get_actor_transform(), model.get_actor_rotation().yaw
    local = lambda cm: u.MathLibrary.inverse_transform_location(home, u.Vector(*cm))  # noqa: E731
    spots = [(i, s) for i, s in enumerate(measurements["spawn"]["rest"]["spots"]) if s["item"] == row["id"]]
    mine = {i for i, _ in spots}
    flat = [(r["spot"], at) for r in measurements["spawn"]["restExit"]["rows"] for at in r["candidates"]]  # (build_rest_exit.py defaults)
    exits = [(j, at) for j, (spot, at) in enumerate(flat) if spot in mine]
    cats = measurements["interaction"]["indoorCats"]

    def on(at, margin=2.0):
        p = local(at)
        return low.x - margin < p.x < high.x + margin and low.y - margin < p.y < high.y + margin and low.z < p.z < high.z + margin

    places = cats["spots"]
    sits = [i for i, kind in enumerate(places["on"]) if spots and kind in ON_PIECE and on(places["cm"][i])]  # (warm tops: below)
    soft = [(i, [(a + b) / 2 for a, b in zip(box["min"], box["max"])], box) for i, box in enumerate(cats["carry"]["soft"])]
    soft = [(i, at, u.Vector((box["max"][0] - box["min"][0]) / 2, (box["max"][1] - box["min"][1]) / 2, 0))
            for i, at, box in soft if spots and on(at)]
    surfaces = measurements["interaction"]["carry"]["surfaces"]
    top_rows = [(i, [(a + b) / 2 for a, b in zip(s["min"]["unreal"], s["max"]["unreal"])], s) for i, s in enumerate(surfaces)]
    top_rows = [(i, at, u.Vector((s["max"]["unreal"][0] - s["min"]["unreal"][0]) / 2, (s["max"]["unreal"][1] - s["min"]["unreal"][1]) / 2, 0))
                for i, at, s in top_rows if (owners or {}).get(i) == row["id"]]
    warm = [i for i, kind in enumerate(places["on"]) if kind == WARM and any(
        abs(places["cm"][i][0] - c[0]) <= h.x + 2 and abs(places["cm"][i][1] - c[1]) <= h.y + 2 and abs(places["cm"][i][2] - c[2]) <= 3
        for _, c, h in top_rows)]
    sits += [i for i in warm if i not in sits]
    carried = {c["id"] for c in measurements["interaction"]["carry"]["items"]}

    def under(actor, parent):  # (a part attached to the piece moves already)
        while actor:
            if actor == parent:
                return True
            actor = actor.get_attach_parent_actor()
        return False

    def on_top(at):
        p = local(at)
        return any(abs(p.x - local(c).x) <= h.x + 1 and abs(p.y - local(c).y) <= h.y + 1 and -2 <= at[2] - c[2] <= THING_ABOVE
                   for _, c, h in top_rows)  # (the export's tops are square to the plan, so the world box is the local one)
    decor = [by_id[r["id"]] for r in measurements["furnishing"]["items"] if r["kind"] == "furniture" and not r.get("webId")
             and r["id"] not in carried and r["id"] in (by_id or {}) and r["zone"] == row["zone"] and on_top(r["unreal"]["location"])
             and not under(by_id[r["id"]], model)]
    for actor in decor:
        for component in actor.get_components_by_class(u.SceneComponent):
            component.set_mobility(u.ComponentMobility.MOVABLE)
    quarter = round(turn / 90) % 2 == 1  # (the export's pieces stand square to the plan)
    pieces = {r["id"] for r in measurements["furnishing"]["items"]}  # (the upper wall lamp's light is its own piece's, not _2 of the lower)
    lights = [l for l in measurements.get("lights", []) if l["id"] == row["id"] or (l["id"].startswith(row["id"] + "_") and l["id"] not in pieces)]
    washes = [u.Name(row["id"] + ":cabinet-light")] + [u.Name(f"{row['id']}:wash:{i}") for i in range(CABINET_WASHES)]
    plants = [(i, p) for i, p in enumerate(measurements["interaction"].get("watering", {}).get("plants", []))
              if p["id"] == "furniture:" + (row.get("webId") or "") or any(s["actorId"].startswith(row["id"] + "__") for s in p["soil"])]
    inside = [i for i, owner in (item_owners or {}).items() if owner == row["id"]]
    at = model.get_actor_location()
    rugs = [(i, r) for i, r in enumerate(measurements["interaction"]["carry"]["rugs"]) if row["webId"].split("-")[1] == "rug"
            and abs(r["centre"]["unreal"][0] - at.x) < 2 and abs(r["centre"]["unreal"][1] - at.y) < 2 and abs(r["centre"]["unreal"][2] - at.z) < 10]
    return {**loft_props(row, spots, local), "RugIndex": [i for i, _ in rugs], "RugAt": [local(r["centre"]["unreal"]) for _, r in rugs],
            "RugYawHome": [float(r["yaw"]) for _, r in rugs], "HomeItems": inside, "BoxLow": low, "BoxHigh": high, "PlantIndex": [i for i, _ in plants], "PlantAt": [local(p["centreCm"]) for _, p in plants], "DecorTags": (washes if any(l["id"] == row["id"] and "cabinetWashes" in l for l in measurements.get("lights", [])) else []) + contact_shadows.tags(row["id"], measurements), "LampTags": [u.Name("lamp:" + l["id"]) for l in lights], "LampAt": [local(l["position"]["unreal"]) for l in lights],
            "TopIndex": [i for i, _, _ in top_rows], "TopAt": [local(at) for _, at, _ in top_rows], "TopHalf": [h for _, _, h in top_rows],
            "TopSpan": [u.Vector(h.y, h.x, 0) if quarter else h for _, _, h in top_rows], "LastFrame": home, "Decor": decor,
            "ExitIndex": [j for j, _ in exits], "ExitAt": [local(at) for _, at in exits],
            "CatIndex": sits, "CatAt": [local(places["cm"][i]) for i in sits], "CatYaw": [places["yaw"][i] - turn for i in sits],
            "SoftIndex": [i for i, _, _ in soft], "SoftAt": [local(at) for _, at, _ in soft], "SoftHalf": [h for _, _, h in soft],
            "SeatIndex": [i for i, _ in spots], "SeatEye": [local(s["eye"]["unreal"]) for _, s in spots],
            "SeatAim": [local(s["aim"]["unreal"]) for _, s in spots], "SeatRoot": [local(s["networkRoot"]["baseCm"]) for _, s in spots],
            "SeatYaw": [s["yaw"] - turn for _, s in spots], "SeatStartYaw": [s["startYaw"] - turn for _, s in spots]}
