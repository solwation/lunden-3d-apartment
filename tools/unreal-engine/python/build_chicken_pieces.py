"""#2341: breaking pieces off the cooked chicken and eating them (src/chicken.js breakOff / ChickenPiece).

Run after `import_world.py --zones l1007-chicken-pieces` and build_oven.py, before build_hand.py and compose_world.py:

    run-python.ps1 tools/unreal-engine/python/build_chicken_pieces.py

BP_LundenChickenPieces (Lunden/Kitchen, versioned; alone in Generated/Kitchen/Level_l1007_chicken_pieces) holds the two legs,
the two wings and the three bits of the body, waiting hidden under the floor. BPC_LundenHand.TryUse asks UseChickenPieces
(chicken_hand.py): E with the view on a leg or a wing of the cooked bird (off the tray and the grill), or on its body once
the limbs are gone, gives that piece's grab box to the hand, which takes it like any thing. The bird's part is hidden (its
body shrinks by thirds) while its piece is away from its place, and the piece wears the bird's own materials, so it has its
colour. With a piece in the hand the right mouse button or the right trigger takes a bite, and so does the left button when
the hand had no use for the press; two bites eat it. A piece sent home whole goes back on the bird. When all seven are eaten
the oven's RenewChicken puts a new raw bird in the fridge; that and the chicken task's own renewal make every piece whole.
Kept in the profile (KitchenValues `l1007.chicken.p<i>`: 0 on the bird, 1 off it, 2 eaten, 3 off it with another player;
`.b<i>`: bites).
The shared room (main.js thingShare 'i0', src/chicken.js shareData / shareLoad): BPC_LundenSharedThings asks ShareData for
what the bird carries where it lies, `{"c":…,"k":…,"g":…,"l":…}` (its cooking in eighths of CHICKEN.cookSeconds, how dark,
a bit per limb that is off it and the body bits left), and gives another player's to ShareLoad: the same cooking (no
reward or deduction, BP_LundenOven's Done/BurntBefore), off our tray and grate, and the same limbs and body bits off it.
A part another player broke off is state 3: hidden here, no piece in our world, and no renewal of its own (renewIfEaten runs
for the player who eats the last piece; their bird sent home raw renews ours through ShareLoad('')). ShareOther: a bird
another player holds is off our tray and grate.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import say_hud  # noqa: E402
import shared_mouth  # noqa: E402
import tracked_assets  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_pilot_doors import attach, blueprint  # noqa: E402
from build_stats import count_function  # noqa: E402
from build_network_peers import split  # noqa: E402  #2341: the shared bird's fields

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
PATH = "/Game/Lunden/Kitchen/BP_LundenChickenPieces"  # versioned: the versioned hand calls it
STAMP = "Lunden.ChickenPiecesSignature"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_chicken_pieces"
BIRD_LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
BIRD = "furn_fridge_chicken"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
OVEN = "/Game/Lunden/Kitchen/BP_LundenOven"
OVEN_CLASS = pp.class_path(OVEN)
CHEW = "/Game/Lunden/Generated/Kitchen/HobAudio/SW_LundenHobChew"
SAVE_LIB = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
AL = "KismetArrayLibrary:"
S = "KismetStringLibrary:"
M = "KismetMathLibrary:"
SCENE = "/Script/Engine.SceneComponent"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
COMPONENT = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
KEY = "l1007.chicken."
BODY, PLATE = -2, -1
# the bird's eleven meshes (src/fridge.js chicken()): which piece each comes off with (src/chicken.js parts and body)
BIRD_PARTS = (PLATE, BODY, BODY, 0, 0, 0, 2, 1, 1, 1, 3)
# each piece's meshes: the bird mesh whose material it wears (src/chickenpiece.js chickenPieceModel)
WEARS = ((3, 4, 4, 4), (7, 8, 8, 8), (6,), (10,), (1, 2), (1, 2), (1, 2))
FUNCTIONS = ("CountStat", "Setup", "Left", "Show", "SaveChicken", "Restore", "Renew", "Aim", "UseChickenPieces", "Bite",
             "Unride", "ShareData", "ShareLoad", "ShareOther", "TickPieces")
OTHER = 3  # #2341: a part another player broke off (src/chicken.js shareLoad: gone here, its piece is theirs)


def valid(g, thing):
    return g.pure("KismetSystemLibrary:IsValid", Object=thing)


def both(g, first, *others):
    for other in others:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def merge(g, *pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def only_if(g, condition):
    """A side chain that runs when `condition`; `g` goes on either way. Returns (side graph, join)."""
    skip = g.branch(condition)
    side = g.fork(g.exec, g.y + 250)

    def done():
        merge(g, side.exec, skip)
    g.exec = None
    return side, done


def hand_of(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(valid(g, found))
    return pp.cast_component(g, found, HAND)


def at(g, array, index):
    return g.item(g.get(array), index)


def put(g, array, index, item):
    g.run(AL + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def text(g, *parts):
    value = parts[0]
    for part in parts[1:]:
        value = g.pure(S + "Concat_StrStr", A=value, B=part)
    return value


def index_text(g, index):
    return g.pure(S + "Conv_IntToString", InInt=index)


def build_blueprint(signature):
    old = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if old and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(old, STAMP), signature, "chicken pieces"):
        return old.generated_class()
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    oven_cls = u.load_class(None, pp.class_path(OVEN))
    if not oven_cls:
        raise RuntimeError("Build the oven first (build_oven.py)")
    wanted = {"Actors": pp.array(ACTOR), "Boxes": pp.array(ACTOR), "Homes": pp.array(pp.VEC), "State": pp.array(pp.INT),
              "Bites": pp.array(pp.INT), "Wears": pp.array(COMPONENT), "WearFrom": pp.array(pp.INT),
              "BirdMeshes": pp.array(pp.BP.get_object_reference_type(u.StaticMesh.static_class())),
              "BirdParts": pp.array(COMPONENT), "PieceOf": pp.array(pp.INT), "Centres": pp.array(pp.VEC),
              "Extents": pp.array(pp.VEC), "BodyScales": pp.array(pp.VEC), "Bird": ACTOR, "BirdBox": ACTOR, "Oven": ACTOR,
              "Loaded": pp.BOOL, "Profile": pp.STRING, "Renewals": pp.INT, "MostBites": pp.INT, "BodyBites": pp.INT,
              "Biting": pp.INT, "BiteT": pp.REAL, "BiteDone": pp.BOOL, "BiteBase": pp.VEC, "BiteSeconds": pp.REAL,
              "ReachCm": pp.VEC, "Pending": pp.REAL, "Chews": pp.INT, "ChewRate": pp.REAL, "Renewed": pp.STRING,
              "ChewSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()), "Best": pp.REAL, "Found": pp.INT,
              "Count": pp.INT, "Grab": ACTOR,
              # #2341: the shared bird (ShareData / ShareLoad): its text, cooking, gone limbs (a bit each) and body bits left
              "Data": pp.STRING, "ShareCook": pp.REAL, "ShareGone": pp.INT, "ShareLeft": pp.INT}
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    count_function(bp)
    oven_ref = lambda g: g.cast(g.get("Oven"), ["CastToActor"], u.Actor.static_class(), oven_cls)  # noqa: E731

    # Left() -> Body: how many bits of the body are still on the bird
    g, _ = pp.function(bp, "Left", [], [("Body", pp.INT)])
    g.set("Count", g.get("BodyBites"))
    value, index, done = g.loop(g.get("State"))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=index, B=4), g.op("Greater_IntInt", A=value, B=0)))
    g.set("Count", g.op("Subtract_IntInt", A=g.get("Count"), B=1))
    g.exec = done
    g.ret(Body=g.get("Count"))

    # Show(): the bird without what is off it, its body smaller, the pieces in its colour and only those off it in sight
    g, _ = pp.function(bp, "Show")
    g.branch(valid(g, g.get("Bird")))
    left = pp.out(g.run(me + "Left"), "Body")
    piece, index, done = g.loop(g.get("PieceOf"))
    part = at(g, "BirdParts", index)
    limb, joined = only_if(g, g.op("GreaterEqual_IntInt", A=piece, B=0))
    limb.run("SceneComponent:SetVisibility", at(limb, "BirdParts", index), bNewVisibility=limb.op(
        "EqualEqual_IntInt", A=at(limb, "State", piece), B=0), bPropagateToChildren=False)
    joined()
    body, joined = only_if(g, g.op("EqualEqual_IntInt", A=piece, B=BODY))
    body.run("SceneComponent:SetVisibility", part, bNewVisibility=body.op("Greater_IntInt", A=left, B=0), bPropagateToChildren=False)
    share = body.op("Add_DoubleDouble", A=0.45, B=body.op("Divide_DoubleDouble", A=body.op(
        "Multiply_DoubleDouble", A=0.55, B=body.op("Conv_IntToDouble", InInt=left)),
        B=body.op("Conv_IntToDouble", InInt=body.get("BodyBites"))))
    body.run("SceneComponent:SetRelativeScale3D", part, NewScale3D=body.op("Multiply_VectorFloat", A=at(body, "BodyScales", index), B=share))
    joined()
    g.exec = done
    wear, index, done = g.loop(g.get("Wears"))
    source = at(g, "BirdParts", at(g, "WearFrom", index))
    g.run("PrimitiveComponent:SetMaterial", wear, ElementIndex=0, Material=g.pure("PrimitiveComponent:GetMaterial", target=source, ElementIndex=0))
    g.exec = done
    value, index, done = g.loop(g.get("State"))
    actor = at(g, "Actors", index)
    loose = g.op("Not_PreBool", A=valid(g, g.pure("Actor:GetAttachParentActor", target=actor)))
    # (a piece in the hand or a pocket is the hand's to show or hide)
    g.branch(loose)
    out = g.op("EqualEqual_IntInt", A=value, B=1)
    attached = g.node_of("Actor:GetAttachedActors", target=at(g, "Actors", index), bResetArray=True, bRecursivelyIncludeAttachedActors=True)
    child, _, _ = g.loop(pp.out(attached, "OutActors"))
    g.run("Actor:SetActorHiddenInGame", child, bNewHidden=g.op("Not_PreBool", A=out))
    g.exec = done

    g, _ = pp.function(bp, "SaveChicken")
    g.branch(g.get("Loaded"))
    saved = g.pure(SAVE_LIB + ":LoadSave", result="Save")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)
    value, index, done = g.loop(g.get("State"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=text(g, KEY + "p", index_text(g, index)), Value=g.op("Conv_IntToDouble", InInt=value))
    g.run(MAP + "Map_Add", TargetMap=values, Key=text(g, KEY + "b", index_text(g, index)),
          Value=g.op("Conv_IntToDouble", InInt=at(g, "Bites", index)))
    g.exec = done
    g.run(SAVE_LIB + ":WriteSave", Save=saved)

    g, _ = pp.function(bp, "Restore")
    saved = g.pure(SAVE_LIB + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    values = g.get("KitchenValues", SAVE, saved)
    _, index, done = g.loop(g.get("State"))
    for letter, array in (("p", "State"), ("b", "Bites")):
        found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=text(g, KEY + letter, index_text(g, index)))
        put(g, array, index, g.op("Round", A=pp.out(found, "Value")))
    # a bitten piece keeps its size
    size = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=at(g, "Bites", index)),
                B=g.op("Add_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("MostBites")), B=0.4)))
    g.run("Actor:SetActorScale3D", at(g, "Actors", index), NewScale3D=g.op("MakeVector", X=size, Y=size, Z=size))
    g.exec = done

    # Renew(): a new whole bird: every piece back on it (out of the hand first)
    g, _ = pp.function(bp, "Renew")
    value, index, done = g.loop(g.get("State"))
    put(g, "State", index, 0)
    put(g, "Bites", index, 0)
    actor = at(g, "Actors", index)
    g.run("Actor:K2_DetachFromActor", actor, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocation", at(g, "Actors", index), NewLocation=at(g, "Homes", index), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", at(g, "Actors", index), NewScale3D=g.op("MakeVector", X=1.0, Y=1.0, Z=1.0))
    g.run("Actor:SetActorEnableCollision", at(g, "Boxes", index), bNewActorEnableCollision=False)
    g.exec = done
    g.set("Biting", -1)
    g.run(me + "SaveChicken")
    g.run(me + "Show")

    # Setup(): the bird's grab box, its meshes and the oven, in whatever order their levels stream in; then what was kept
    g, _ = pp.function(bp, "Setup")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag="carry:" + BIRD)
    g.branch(g.op("Greater_IntInt", A=g.pure(AL + "Array_Length", TargetArray=found), B=0))
    g.set("BirdBox", g.item(found, 0))
    g.set("Bird", g.pure("Actor:GetAttachParentActor", target=g.get("BirdBox")))
    g.branch(valid(g, g.get("Bird")))
    oven = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(OVEN))
    g.branch(valid(g, oven))
    g.set("Oven", g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(OVEN)))
    g.run(AL + "Array_Clear", TargetArray=g.get("BirdParts"))
    wanted_mesh, _, done = g.loop(g.get("BirdMeshes"))
    attached = g.node_of("Actor:GetAttachedActors", target=g.get("Bird"), bResetArray=True, bRecursivelyIncludeAttachedActors=True)
    child, _, _ = g.loop(pp.out(attached, "OutActors"))
    found = g.pure("Actor:GetComponentByClass", target=child, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(valid(g, found))
    typed = g.cast(found, ["CastToStaticMeshComponent"], u.StaticMeshComponent.static_class())
    g.branch(g.op("EqualEqual_ObjectObject", A=g.get("StaticMesh", "/Script/Engine.StaticMeshComponent", typed), B=wanted_mesh))
    g.run(AL + "Array_Add", TargetArray=g.get("BirdParts"), NewItem=typed)
    g.exec = done
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("BirdParts")),
                  B=g.pure(AL + "Array_Length", TargetArray=g.get("BirdMeshes"))))
    part, index, done = g.loop(g.get("BirdParts"))
    put(g, "BodyScales", index, g.get("RelativeScale3D", SCENE, part))
    g.exec = done
    g.set("Renewals", g.get("ChickenRenewals", OVEN_CLASS, oven_ref(g)))
    g.run(me + "Restore")
    g.set("Loaded", True)
    g.run(me + "Show")

    # Aim(Eye, Ahead) -> Part: the bird's mesh the view ray meets first (each taken as the ellipsoid in its bounds), or -1
    g, p = pp.function(bp, "Aim", [("Eye", pp.VEC), ("Ahead", pp.VEC)], [("Part", pp.INT)])
    g.set("Best", 1.0e9)
    g.set("Found", -1)
    piece, index, done = g.loop(g.get("PieceOf"))
    part = at(g, "BirdParts", index)
    g.branch(both(g, g.op("NotEqual_IntInt", A=piece, B=PLATE), g.pure("SceneComponent:IsVisible", target=part)))
    transform = g.pure("SceneComponent:K2_GetComponentToWorld", target=at(g, "BirdParts", index))
    origin = g.pure(M + "InverseTransformLocation", T=transform, Location=p["Eye"])
    onward = g.pure(M + "InverseTransformLocation", T=transform, Location=g.op("Add_VectorVector", A=p["Eye"], B=p["Ahead"]))
    scaled = lambda v: g.op("Divide_VectorVector", A=v, B=at(g, "Extents", index))  # noqa: E731
    o = scaled(g.op("Subtract_VectorVector", A=origin, B=at(g, "Centres", index)))
    d = scaled(g.op("Subtract_VectorVector", A=onward, B=origin))
    a = g.op("Dot_VectorVector", A=d, B=d)
    b = g.op("Dot_VectorVector", A=o, B=d)
    c = g.op("Subtract_DoubleDouble", A=g.op("Dot_VectorVector", A=o, B=o), B=1.0)
    disc = g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=b, B=b), B=g.op("Multiply_DoubleDouble", A=a, B=c))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=disc, B=0.0))
    t = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=b, B=-1.0),
                                           B=g.op("Sqrt", A=disc)), B=a)
    g.branch(both(g, g.op("GreaterEqual_DoubleDouble", A=t, B=0.0), g.op("Less_DoubleDouble", A=t, B=g.get("Best"))))
    g.set("Best", t)
    g.set("Found", index)
    g.exec = done
    g.ret(Part=g.get("Found"))

    # UseChickenPieces(Hit, Eye, Ahead) -> Grab: the grab box of the piece that comes off where the player aims (else none)
    g, p = pp.function(bp, "UseChickenPieces", [("Hit", ACTOR), ("Eye", pp.VEC), ("Ahead", pp.VEC)], [("Grab", ACTOR)])
    g.set("Grab", None)
    ready = g.branch(both(g, g.get("Loaded"), g.op("EqualEqual_ObjectObject", A=p["Hit"], B=g.get("BirdBox"))))
    oven = oven_ref(g)
    cooked = both(g, g.op("GreaterEqual_DoubleDouble", A=g.get("ChickenCook", OVEN_CLASS, oven), B=g.get("CookSeconds", OVEN_CLASS, oven)),
                  g.op("Not_PreBool", A=g.get("ChickenOnTray", OVEN_CLASS, oven)),
                  g.op("EqualEqual_IntInt", A=g.get("ChickenGrill", OVEN_CLASS, oven), B=0))
    raw = g.branch(cooked)
    found = pp.out(g.run(me + "Aim", Eye=p["Eye"], Ahead=p["Ahead"]), "Part")
    g.set("Found", found)
    miss = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    g.set("Count", at(g, "PieceOf", g.get("Found")))
    limb = g.fork(g.exec, g.y + 300)
    body = limb.branch(limb.op("GreaterEqual_IntInt", A=limb.get("Count"), B=0))
    limb.branch(limb.op("EqualEqual_IntInt", A=at(limb, "State", limb.get("Count")), B=0))
    limb.set("Grab", at(limb, "Boxes", limb.get("Count")))
    limb.ret(Grab=limb.get("Grab"))
    # the body only once both legs and both wings are off (Chicken.retarget); its first bit still on it
    b = limb.fork(body, limb.y + 300)
    b.branch(b.op("EqualEqual_IntInt", A=b.get("Count"), B=BODY))
    whole = both(b, *(b.op("Greater_IntInt", A=at(b, "State", i), B=0) for i in range(4)))
    b.branch(whole)
    for i in (4, 5, 6):
        nxt = b.branch(b.op("EqualEqual_IntInt", A=at(b, "State", i), B=0))
        b.set("Grab", at(b, "Boxes", i))
        b.ret(Grab=b.get("Grab"))
        b = b.fork(nxt, b.y + 250)
    for pin in ready, raw, miss:
        g.fork(pin, 1400).ret(Grab=None)

    # Bite(Index): the web's use: the chew, the mouth, the piece on its way to the lips
    g, p = pp.function(bp, "Bite", [("Index", pp.INT)])
    i = p["Index"]
    g.branch(g.op("Less_IntInt", A=g.get("Biting"), B=0))
    g.branch(g.op("Less_IntInt", A=at(g, "Bites", i), B=g.get("MostBites")))
    root = g.pure("Actor:K2_GetRootComponent", target=at(g, "Actors", i))
    g.set("BiteBase", g.get("RelativeLocation", SCENE, root))
    g.set("Biting", i)
    g.set("BiteT", 0.0)
    g.set("BiteDone", False)
    g.set("Chews", g.op("Add_IntInt", A=g.get("Chews"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ChewSound"), VolumeMultiplier=g.get("ChewRate"),
          Location=g.pure("Actor:K2_GetActorLocation", target=at(g, "Actors", i)))
    g = shared_mouth.send(g, "bite")

    share_room(bp, me, oven_ref)

    g, p = pp.function(bp, "TickPieces", [("Delta", pp.REAL)])
    delta = p["Delta"]
    side, done = only_if(g, g.op("Not_PreBool", A=g.get("Loaded")))
    hand = hand_of(side)
    side.branch(side.get("HomeReady", pp.class_path(HAND), hand))
    side.run(me + "Setup")
    done()
    g.branch(g.get("Loaded"))
    hand = hand_of(g)
    holder = pp.class_path(HAND)
    held_now = g.op("GreaterEqual_IntInt", A=g.get("Held", holder, hand), B=0)

    # the chicken task or a new day made the bird raw and whole again (BP_LundenOven.ChickenRenewals)
    oven = oven_ref(g)
    side, done = only_if(g, g.op("NotEqual_IntInt", A=g.get("ChickenRenewals", OVEN_CLASS, oven), B=g.get("Renewals")))
    side.set("Renewals", side.get("ChickenRenewals", OVEN_CLASS, oven_ref(side)))
    piece, index, loop_done = side.loop(side.get("Actors"))
    side.branch(both(side, side.op("GreaterEqual_IntInt", A=side.get("Held", holder, hand), B=0),
                     side.op("EqualEqual_ObjectObject", A=side.get("HeldActor", holder, hand), B=piece)))
    side.run(holder + ":Release", hand, Location=at(side, "Homes", index), Rotation=side.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=0.0), Returned=True)
    side.exec = loop_done
    side.run(me + "Renew")
    done()

    # a piece taken is off the bird; one that came home whole is back on it (ChickenPiece.putBack)
    value, index, done = g.loop(g.get("State"))
    actor = at(g, "Actors", index)
    parent = valid(g, g.pure("Actor:GetAttachParentActor", target=actor))
    taken, joined = only_if(g, both(g, g.op("EqualEqual_IntInt", A=value, B=0), parent))
    put(taken, "State", index, 1)
    taken.run(me + "SaveChicken")
    joined()
    home = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=at(g, "Actors", index)),
                                            V2=at(g, "Homes", index)), B=1.0)
    g.branch(both(g, g.op("EqualEqual_IntInt", A=at(g, "State", index), B=1),
                  g.op("Not_PreBool", A=valid(g, g.pure("Actor:GetAttachParentActor", target=at(g, "Actors", index)))), home))
    put(g, "State", index, 0)
    put(g, "Bites", index, 0)
    g.run("Actor:SetActorScale3D", at(g, "Actors", index), NewScale3D=g.op("MakeVector", X=1.0, Y=1.0, Z=1.0))
    g.run("Actor:SetActorEnableCollision", at(g, "Boxes", index), bNewActorEnableCollision=False)
    g.run(me + "SaveChicken")
    g.exec = done
    g.run(me + "Show")

    # the last piece eaten: a fresh raw chicken on its plate in the fridge (renewIfEaten); the oven bumps ChickenRenewals
    # (#2341: parts another player broke off count as gone, but only our own eating renews: renewIfEaten is the eater's)
    eaten = both(g, *(g.op("GreaterEqual_IntInt", A=at(g, "State", i), B=2) for i in range(7)))
    eaten = both(g, eaten, g.pure(AL + "Array_Contains", TargetArray=g.get("State"), ItemToFind=2))
    side, done = only_if(g, eaten)
    side.run(pp.class_path(OVEN) + ":RenewChicken", target=oven_ref(side))
    renewed, joined = only_if(side, side.op("NotEqual_IntInt", A=side.get("ChickenRenewals", OVEN_CLASS, oven_ref(side)), B=side.get("Renewals")))
    pc = renewed.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    renewed.branch(valid(renewed, pc))
    say_hud.notice(renewed, renewed.get("Renewed"))
    renewed.exec = None
    joined()
    done()

    held = g.get("HeldActor", holder, hand)
    index = g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=held)

    # the bite under way
    idle = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Biting"), B=0))
    bite = g
    still = bite.branch(both(bite, held_now, bite.op("EqualEqual_ObjectObject", A=bite.get("HeldActor", holder, hand),
                                                     B=at(bite, "Actors", bite.get("Biting")))))
    gone = bite.fork(still, bite.y + 600)
    gone.set("Biting", -1)  # put down (or swapped) before the lips: nothing is taken off
    bite.set("BiteT", bite.op("FMin", A=bite.op("Add_DoubleDouble", A=bite.get("BiteT"),
                                                B=bite.op("Divide_DoubleDouble", A=delta, B=bite.get("BiteSeconds"))), B=1.0))
    k = bite.op("Sin", A=bite.op("Multiply_DoubleDouble", A=bite.get("BiteT"), B=3.14159265))
    bite.run("Actor:K2_SetActorRelativeLocation", at(bite, "Actors", bite.get("Biting")),
             NewRelativeLocation=bite.op("Add_VectorVector", A=bite.get("BiteBase"),
                                         B=bite.op("Multiply_VectorFloat", A=bite.get("ReachCm"), B=k)),
             bSweep=False, bTeleport=True)
    side, done = only_if(bite, both(bite, bite.op("GreaterEqual_DoubleDouble", A=bite.get("BiteT"), B=0.5),
                                    bite.op("Not_PreBool", A=bite.get("BiteDone"))))
    side.set("BiteDone", True)
    b = side.get("Biting")
    put(side, "Bites", b, side.op("Add_IntInt", A=at(side, "Bites", b), B=1))
    size = side.op("Subtract_DoubleDouble", A=1.0, B=side.op("Divide_DoubleDouble", A=side.op(
        "Conv_IntToDouble", InInt=at(side, "Bites", side.get("Biting"))),
        B=side.op("Add_DoubleDouble", A=side.op("Conv_IntToDouble", InInt=side.get("MostBites")), B=0.4)))
    side.run("Actor:SetActorScale3D", at(side, "Actors", side.get("Biting")),
             NewScale3D=side.op("MakeVector", X=size, Y=size, Z=size))
    side.run(me + "SaveChicken")
    side.branch(side.op("GreaterEqual_IntInt", A=at(side, "Bites", side.get("Biting")), B=side.get("MostBites")))
    put(side, "State", side.get("Biting"), 2)
    side.run(me + "CountStat", Key="chicken", Amount=1)
    side.run(holder + ":Release", hand, Location=at(side, "Homes", side.get("Biting")),
             Rotation=side.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=0.0), Returned=True)
    side.run("Actor:SetActorEnableCollision", at(side, "Boxes", side.get("Biting")), bNewActorEnableCollision=False)
    side.set("Biting", -1)
    side.run(me + "SaveChicken")
    side.run(me + "Show")
    done()
    bite.branch(both(bite, bite.op("GreaterEqual_IntInt", A=bite.get("Biting"), B=0),
                     bite.op("GreaterEqual_DoubleDouble", A=bite.get("BiteT"), B=1.0)))
    bite.set("Biting", -1)

    # nothing under way: a piece in the hand takes the press
    g = g.fork(idle, g.y + 1600)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    g.branch(both(g, held_now, g.op("GreaterEqual_IntInt", A=index, B=0),
                  g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)),
                  g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused"))))

    def pressed(chain, key):
        return chain.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key)
    direct = g.op("BooleanOR", A=pressed(g, "RightMouseButton"), B=pressed(g, "Gamepad_RightTrigger"))
    other = g.branch(direct)
    g.set("Pending", -1.0)
    g.run(me + "Bite", Index=index)
    # the left button is the hand's first (E on what is aimed at): a frame later, a press it had no use for is a bite
    left = g.fork(other, g.y + 500)
    click = pressed(left, "LeftMouseButton")
    waiting = left.branch(click)
    left.set("Pending", left.pure("GameplayStatics:GetTimeSeconds"))
    later = left.fork(waiting, left.y + 300)
    later.branch(both(later, later.op("GreaterEqual_DoubleDouble", A=later.get("Pending"), B=0.0),
                      later.op("Greater_DoubleDouble", A=later.pure("GameplayStatics:GetTimeSeconds"), B=later.get("Pending"))))
    unused = later.op("Less_DoubleDouble", A=later.get("LastUse", holder, hand), B=later.get("Pending"))
    side, done = only_if(later, unused)
    side.run(me + "Bite", Index=index)
    done()
    later.set("Pending", -1.0)

    events = pp.events(bp)
    tick = pp.event(events, bp, "Add Event|Event Tick", "ReceiveTick", 400)
    events.run(me + "TickPieces", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def reset_piece(g, index):
    """A part back on the bird (Renew for one piece): whole, home, out of reach."""
    put(g, "State", index, 0)
    put(g, "Bites", index, 0)
    g.run("Actor:K2_SetActorLocation", at(g, "Actors", index), NewLocation=at(g, "Homes", index), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", at(g, "Actors", index), NewScale3D=g.op("MakeVector", X=1.0, Y=1.0, Z=1.0))
    g.run("Actor:SetActorEnableCollision", at(g, "Boxes", index), bNewActorEnableCollision=False)


def share_room(bp, me, oven_ref):
    """#2341: the bird in the shared room (main.js thingShare.register('i0', chicken, …), src/chicken.js shareData/shareLoad)."""
    oven_cls = OVEN_CLASS

    def oven_get(g, oven, name):
        return g.get(name, oven_cls, oven)

    # Unride(): off our tray and our grate (the 'i0' `lie`: inPan = inGrill = inOven = false), not riding either
    g, _ = pp.function(bp, "Unride")
    oven = oven_ref(g)
    riding = g.op("BooleanOR", A=oven_get(g, oven, "ChickenOnTray"), B=g.op("Greater_IntInt", A=oven_get(g, oven, "ChickenGrill"), B=0))
    side, done = only_if(g, riding)
    side.run("Actor:K2_DetachFromActor", side.get("Bird"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    done()
    g.set("ChickenOnTray", False, oven_cls, oven)
    g.set("ChickenGrill", 0, oven_cls, oven)
    g.set("ChickenGrillPlaced", False, oven_cls, oven)
    g.set("SmokeT", 0.0, oven_cls, oven)

    # ShareData(Thing) -> Data: the bird's `\t{"c":…,"k":…,"g":…,"l":…}` as the launcher's bridge takes it (quotes as %22);
    # '' while it is raw and whole, and for any other thing
    g, p = pp.function(bp, "ShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    g.set("Data", "")
    other = g.branch(both(g, g.get("Loaded"), g.op("EqualEqual_ObjectObject", A=p["Thing"], B=g.get("Bird"))))
    oven = oven_ref(g)
    seconds, burn = oven_get(g, oven, "CookSeconds"), oven_get(g, oven, "BurnSeconds")
    cook = g.op("FClamp", Value=oven_get(g, oven, "ChickenCook"), Min=0.0, Max=burn)
    eighths = g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=cook, B=seconds), B=8.0)))
    g.set("ShareCook", g.op("Divide_DoubleDouble", A=eighths, B=8.0))
    gone = g.op("SelectInt", A=1, B=0, bPickA=g.op("Greater_IntInt", A=at(g, "State", 0), B=0))
    for i in range(1, 4):
        gone = g.op("Add_IntInt", A=gone, B=g.op("SelectInt", A=1 << i, B=0, bPickA=g.op("Greater_IntInt", A=at(g, "State", i), B=0)))
    g.set("ShareGone", gone)
    g.set("ShareLeft", pp.out(g.run(me + "Left"), "Body"))
    whole = both(g, g.op("LessEqual_DoubleDouble", A=g.get("ShareCook"), B=0.0), g.op("EqualEqual_IntInt", A=g.get("ShareGone"), B=0),
                 g.op("GreaterEqual_IntInt", A=g.get("ShareLeft"), B=g.get("BodyBites")))
    raw = g.branch(whole)
    g.ret(Data="")
    g = g.fork(raw, g.y + 300)
    dark = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=seconds),
                                     B=g.op("Subtract_DoubleDouble", A=burn, B=seconds)), Min=0.0, Max=1.0)
    tenths = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.op("Multiply_DoubleDouble", A=dark, B=10.0))), B=10.0)
    number = lambda v: g.pure(S + "Conv_DoubleToString", InDouble=v)  # noqa: E731
    g.set("Data", text(g, "\t{%22c%22:", number(g.get("ShareCook")), ",%22k%22:", number(tenths),
                       ",%22g%22:", index_text(g, g.get("ShareGone")), ",%22l%22:", index_text(g, g.get("ShareLeft")), "}"))
    g.ret(Data=g.get("Data"))
    g.fork(other, g.y + 600).ret(Data="")

    # ShareLoad(Thing, Data): another player's bird (or '' : raw and whole, sent home) on ours
    g, p = pp.function(bp, "ShareLoad", [("Thing", ACTOR), ("Data", pp.STRING)])
    g.branch(both(g, g.get("Loaded"), g.op("EqualEqual_ObjectObject", A=p["Thing"], B=g.get("Bird"))))
    oven = oven_ref(g)
    seconds, burn = oven_get(g, oven, "CookSeconds"), oven_get(g, oven, "BurnSeconds")
    g.set("ShareCook", 0.0)
    g.set("ShareGone", 0)
    g.set("ShareLeft", g.get("BodyBites"))
    fields = split(g, p["Data"], ",")
    side, done = only_if(g, g.op("GreaterEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=fields), B=4))

    def field(chain, i):  # the number after `%22x%22:` (the last one ends with `}`, which the conversion stops at)
        return chain.item(split(chain, chain.item(fields, i), ":"), 1)
    side.set("ShareCook", side.op("FClamp", Value=side.op("Multiply_DoubleDouble", A=side.pure(S + "Conv_StringToDouble", InString=field(side, 0)),
                                                           B=seconds), Min=0.0, Max=burn))
    side.set("ShareGone", side.pure(S + "Conv_StringToInt", InString=field(side, 2)))
    side.set("ShareLeft", side.op("Clamp", Value=side.pure(S + "Conv_StringToInt", InString=field(side, 3)), Min=0, Max=side.get("BodyBites")))
    done()
    # its cooking: no reward and no deduction for a bird somebody else cooked (Chicken.shareLoad: rewarded, burntCounted)
    g.set("ChickenCook", g.get("ShareCook"), oven_cls, oven)
    g.set("ChickenDoneBefore", g.op("GreaterEqual_DoubleDouble", A=g.get("ShareCook"), B=seconds), oven_cls, oven)
    g.set("ChickenBurntBefore", g.op("GreaterEqual_DoubleDouble", A=g.get("ShareCook"), B=burn), oven_cls, oven)
    g.run(me + "Unride")
    g.run(oven_cls + ":Paint", target=oven)
    g.run(oven_cls + ":SaveOven", target=oven)
    # the limbs: off it there, off it here (unless it is our piece); on it there, back on it here (unless in our hand)
    for i in range(4):
        bit = g.op("NotEqual_IntInt", A=g.op("And_IntInt", A=g.get("ShareGone"), B=1 << i), B=0)
        side, done = only_if(g, both(g, bit, g.op("EqualEqual_IntInt", A=at(g, "State", i), B=0)))
        put(side, "State", i, OTHER)
        done()
        side, done = only_if(g, both(g, g.op("Not_PreBool", A=bit), g.op("GreaterEqual_IntInt", A=at(g, "State", i), B=2)))
        reset_piece(side, i)
        done()
    # the body: as many bits off it as there (`l`), the first ones first (UseChickenPieces takes 4, 5, 6 in turn)
    want = lambda chain: chain.op("Subtract_IntInt", A=chain.get("BodyBites"), B=chain.get("ShareLeft"))  # noqa: E731
    g.set("Count", g.op("Subtract_IntInt", A=g.get("BodyBites"), B=pp.out(g.run(me + "Left"), "Body")))
    for i in (4, 5, 6):
        side, done = only_if(g, both(g, g.op("Less_IntInt", A=g.get("Count"), B=want(g)), g.op("EqualEqual_IntInt", A=at(g, "State", i), B=0)))
        put(side, "State", i, OTHER)
        side.set("Count", side.op("Add_IntInt", A=side.get("Count"), B=1))
        done()
    for i in (6, 5, 4):
        side, done = only_if(g, both(g, g.op("Greater_IntInt", A=g.get("Count"), B=want(g)), g.op("GreaterEqual_IntInt", A=at(g, "State", i), B=2)))
        reset_piece(side, i)
        side.set("Count", side.op("Subtract_IntInt", A=side.get("Count"), B=1))
        done()
    g.run(me + "SaveChicken")
    g.run(me + "Show")

    # ShareOther(Thing, Other): held by another player, the bird is off our tray and grate (it is hidden at home meanwhile)
    g, p = pp.function(bp, "ShareOther", [("Thing", ACTOR), ("Other", pp.BOOL)])
    g.branch(both(g, g.get("Loaded"), p["Other"], g.op("EqualEqual_ObjectObject", A=p["Thing"], B=g.get("Bird"))))
    oven = oven_ref(g)
    g.run(me + "Unride")
    g.run(oven_cls + ":SaveOven", target=oven)


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def bird_meshes():
    """The bird's eleven meshes in the web's order, from the imported interaction level (nodes furn_fridge_chicken__N)."""
    maps = u.EditorLoadingAndSavingUtils
    if not maps.load_map(BIRD_LEVEL):
        raise RuntimeError("Could not load " + BIRD_LEVEL)
    meshes = {a.get_actor_label(): a.static_mesh_component.static_mesh
              for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
              if isinstance(a, u.StaticMeshActor) and a.get_actor_label().startswith(BIRD + "__")}
    names = [f"{BIRD}__{i + 1}" for i in range(len(BIRD_PARTS))]
    missing = [n for n in names if n not in meshes]
    if missing or len(meshes) != len(names):
        raise RuntimeError(f"The bird's meshes differ: missing {missing}, found {sorted(meshes)}")
    return [meshes[n] for n in names]


def build_level(cls, spec, sound):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    birds = bird_meshes()
    centres, extents = [], []
    for mesh in birds:
        box = mesh.get_bounding_box()
        centres.append(u.Vector((box.min.x + box.max.x) / 2, (box.min.y + box.max.y) / 2, (box.min.z + box.max.z) / 2))
        extents.append(u.Vector(*(max(0.05, (getattr(box.max, k) - getattr(box.min, k)) / 2) for k in "xyz")))
    zone = spec["zone"]
    source = f"/Game/Lunden/Generated/{zone}/Level_{zone}"
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    imported = maps.load_map(source)
    if not imported or not maps.save_map(imported, LEVEL):
        raise RuntimeError(f"Could not copy {source} to {LEVEL}")
    world = maps.load_map(LEVEL)
    by_id = {a.get_actor_label(): a for a in actors.get_all_level_actors() if isinstance(a, u.StaticMeshActor)}
    for actor in by_id.values():
        component = actor.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    control = actors.spawn_actor_from_class(cls, u.Vector())
    control.set_actor_label("L1007 chicken pieces")
    control.tags = [u.Name("lunden:chicken-pieces")]
    anchors, boxes, homes, wears, wear_from = [], [], [], [], []
    for i, row in enumerate(spec["pieces"]):
        anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*row["location"]))
        anchor.set_actor_label(row["id"])
        anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        missing = [n for n in row["parts"] if n not in by_id]
        if missing or len(row["parts"]) != len(WEARS[i]):
            raise RuntimeError(f"Imported chicken piece meshes differ: {row['id']} {missing}")
        for name, source_part in zip(row["parts"], WEARS[i]):
            actor = by_id[name]
            attach(actor, anchor)
            actor.set_actor_hidden_in_game(True)
            wears.append(actor.static_mesh_component)
            wear_from.append(source_part)
        centre = [row["location"][k] + row["centreCm"][k] for k in range(3)]
        box = visibility_pick(actors, anchor, row["id"] + " grab", "carry:" + row["id"], centre, [max(2.0, a) for a in row["halfCm"]])
        box.set_actor_enable_collision(False)
        anchors.append(anchor)
        boxes.append(box)
        homes.append(u.Vector(*row["location"]))
    n = len(anchors)
    values = {
        "Actors": anchors, "Boxes": boxes, "Homes": homes, "State": [0] * n, "Bites": [0] * n, "Wears": wears, "WearFrom": wear_from,
        "BirdMeshes": birds, "PieceOf": list(BIRD_PARTS), "Centres": centres, "Extents": extents,
        "BodyScales": [u.Vector(1, 1, 1)] * len(birds), "MostBites": int(spec["bites"]), "BodyBites": int(spec["bodyBites"]),
        "BiteSeconds": float(spec["biteSeconds"]), "ReachCm": u.Vector(*spec["reachCm"]), "ChewRate": float(spec["chewRate"]),
        "Renewed": spec["texts"]["renewed"], "ChewSound": sound, "Biting": -1, "Pending": -1.0,
    }
    for name, value in values.items():
        control.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    measurements = PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]["chickenPieces"]
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_chicken_pieces.umap"
    stamp = level.with_name("build-stamp-chicken-pieces.json")
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in (Path(__file__), Path(pp.__file__), Path(say_hud.__file__)))
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": hashlib.sha256(code).hexdigest(), "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    built = stamp.is_file() and level.is_file() and tracked_assets.asset_file(PATH).is_file()
    if built:
        old = json.loads(stamp.read_text(encoding="utf-8"))
        built = old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not built:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_CHICKEN_PIECES_CHECK_OK")
        return
    if built and "--force" not in argv:
        u.log("LUNDEN_CHICKEN_PIECES_BUILD_OK (unchanged)")
        return
    sound = u.load_asset(CHEW)
    if not sound:
        raise RuntimeError("Missing " + CHEW + " (build_hob.py)")
    build_level(build_blueprint(inputs["blueprint"]), spec, sound)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_CHICKEN_PIECES_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
