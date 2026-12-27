"""#2341: eating the fruit from the coffee table's bowl (src/fruit.js).

Run after `import_world.py --zones l1007-fruit` and build_hob.py (its baked chew), before compose_world.py:

    run-python.ps1 tools/unreal-engine/python/build_fruit.py

BP_LundenFruit (Generated/Fruit, alone in Generated/Kitchen/Level_l1007_fruit) polls while a fruit is in the hand: the right
mouse button or the right trigger, or the left button when the hand had no use for the press, takes a bite (the web's
`use`). The piece goes to the mouth and back (Fruit.pose); half way the bite comes off: the held actor's mesh becomes the
web's shape after that many bites (export-fruit.js) and it turns to a fresh side. The last bite of a pear, an orange or a
clementine leaves nothing: the hand lets go and the piece is hidden. An apple leaves its core and a banana its peel,
tagged for the food bin (BP_LundenWaste KindOf); thrown away it is gone. Bites are kept in the profile
(KitchenValues `l1007.fruit.<slot>`; one past the fruit's bites = gone), so Återställ hemmet makes every piece whole.
#2774: in the shared room each piece is BPC_LundenSharedThings' `q<slot>` (build_shared_things.py CONTENTS, its home keeps
contents as main.js fruitShare has no `plainHome`): ShareData tells its bites as src/fruit.js shareData, `{"b":N}` and `"e":1`
once eaten up (a pear, an orange or a clementine eaten, a core or peel thrown away), with the quotes as %22 for the launcher's
bridge. The web's bite places (`s`) are not sent: Unreal's shapes are baked (export-fruit.js), so a web player sees the
bites where its loadShare puts them without places. ShareLoad shows another player's bites as the baked shape after that
many bites (whole again for none), eaten up hidden; nothing is counted. KeepGone hides an eaten piece again twice a second
(a welcome's home row shows every thing at home).
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import shared_mouth  # noqa: E402
from build_pilot_doors import blueprint  # noqa: E402
from build_stats import count_function  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
FOLDER = "/Game/Lunden/Generated/Fruit"
PATH = FOLDER + "/BP_LundenFruit"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_fruit"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
CHEW = "/Game/Lunden/Generated/Kitchen/HobAudio/SW_LundenHobChew"
SAVE_LIB = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
WASTE_ASSET = "/Game/Lunden/Kitchen/BP_LundenWaste"
WASTE = pp.class_path(WASTE_ASSET)
MAP = "/Script/Engine.BlueprintMapLibrary:"
AL = "KismetArrayLibrary:"
KM = "KismetMathLibrary:"
S = "KismetStringLibrary:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
KEY = "l1007.fruit."
CHEW_CRISP, CHEW_SOFT = 1.3, 0.6  # src/fruit.js use: sfx.chew(at, apple or pear ? 1.3 : 0.6)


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


def build_blueprint():
    bp, fresh = blueprint(PATH, u.Actor)
    names = ("Setup", "Show", "SaveFruit", "Restore", "CountStat", "Bite", "WatchWaste", "KeepGone", "ShareData", "ShareLoad",
             "ShareOther", "TickFruit")
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in names:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    actors = pp.array(ACTOR)
    wanted = {"FruitTags": pp.array(pp.NAME), "BoxTags": pp.array(pp.NAME), "Start": pp.array(pp.INT), "Stages": pp.array(pp.INT),
              "Most": pp.array(pp.INT), "Remains": pp.array(pp.STRING), "Crisp": pp.array(pp.BOOL), "Homes": pp.array(pp.VEC),
              "Meshes": pp.array(pp.BP.get_object_reference_type(u.StaticMesh.static_class())),
              "Actors": actors, "Boxes": actors,
              "Parts": pp.array(pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())), "Taken": pp.array(pp.INT),
              "ReachCm": pp.VEC, "Turns": pp.array(pp.REAL), "BiteSeconds": pp.REAL,
              "ChewSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()),
              "Loaded": pp.BOOL, "Profile": pp.STRING, "Age": pp.REAL, "Biting": pp.INT, "BiteT": pp.REAL, "BiteDone": pp.BOOL,
              "BiteBase": pp.VEC, "Pending": pp.REAL, "Chews": pp.INT, "SeenThrows": pp.INT, "Thrown": pp.INT,
              # #2774: each piece's whole mesh (Setup), the shared room's word, the next KeepGone
              "Whole": pp.array(pp.BP.get_object_reference_type(u.StaticMesh.static_class())), "ShareIndex": pp.INT,
              "ShareAt": pp.INT, "ShareTaken": pp.INT, "NextCheck": pp.REAL}
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    count_function(bp)

    # Show(Index): the piece as it is after its bites
    g, p = pp.function(bp, "Show", [("Index", pp.INT)])
    i = p["Index"]
    taken, most = g.item(g.get("Taken"), i), g.item(g.get("Most"), i)
    piece = g.item(g.get("Actors"), i)
    gone = g.op("BooleanOR", A=g.op("Greater_IntInt", A=taken, B=most),
                B=both(g, g.op("GreaterEqual_IntInt", A=taken, B=most),
                       g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("Remains"), i), B="")))
    side, done = only_if(g, gone)
    side.run("Actor:SetActorHiddenInGame", side.item(side.get("Actors"), i), bNewHidden=True)
    side.run("Actor:SetActorEnableCollision", side.item(side.get("Actors"), i), bNewActorEnableCollision=False)
    side.run("Actor:SetActorEnableCollision", side.item(side.get("Boxes"), i), bNewActorEnableCollision=False)
    done()
    g.branch(both(g, g.op("Not_PreBool", A=gone), g.op("Greater_IntInt", A=taken, B=0)))
    shape = g.op("Add_IntInt", A=g.item(g.get("Start"), i),
                 B=g.op("Subtract_IntInt", A=g.op("Min", A=taken, B=g.item(g.get("Stages"), i)), B=1))
    g.run("StaticMeshComponent:SetStaticMesh", g.item(g.get("Parts"), i), NewMesh=g.item(g.get("Meshes"), shape))
    # the core / the peel: for the food bin (waste.js wasteKind), under its own name
    g.branch(g.op("GreaterEqual_IntInt", A=taken, B=most))
    root = g.pure("Actor:K2_GetRootComponent", target=piece)
    owner = "/Script/Engine.ActorComponent"
    g.run(AL + "Array_AddUnique", TargetArray=g.get("ComponentTags", owner, root), NewItem=u.Name("waste:food"))
    g.run(AL + "Array_AddUnique", TargetArray=g.get("ComponentTags", owner, root),
          NewItem=g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="name:", B=g.item(g.get("Remains"), i))))

    g, _ = pp.function(bp, "SaveFruit")
    g.branch(g.get("Loaded"))
    saved = g.pure(SAVE_LIB + ":LoadSave", result="Save")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)
    value, index, done = g.loop(g.get("Taken"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=g.pure(S + "Concat_StrStr", A=KEY, B=g.pure(S + "Conv_IntToString", InInt=index)),
          Value=g.op("Conv_IntToDouble", InInt=value))
    g.exec = done
    g.run(SAVE_LIB + ":WriteSave", Save=saved)

    g, _ = pp.function(bp, "Restore")
    saved = g.pure(SAVE_LIB + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    values = g.get("KitchenValues", SAVE, saved)
    _, index, done = g.loop(g.get("FruitTags"))
    found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=g.pure(S + "Concat_StrStr", A=KEY, B=g.pure(S + "Conv_IntToString", InInt=index)))
    g.run(AL + "Array_Set", TargetArray=g.get("Taken"), Index=index, Item=g.op("Round", A=pp.out(found, "Value")), bSizeToFit=False)
    g.run(me + "Show", Index=index)
    g.exec = done
    g.set("Loaded", True)

    # Setup(): the nine pieces and their grab boxes by tag (the levels stream in their own order), then what was kept
    g, _ = pp.function(bp, "Setup")
    g.run(AL + "Array_Clear", TargetArray=g.get("Actors"))
    g.run(AL + "Array_Clear", TargetArray=g.get("Boxes"))
    for tags, into in (("FruitTags", "Actors"), ("BoxTags", "Boxes")):
        tag, _, done = g.loop(g.get(tags))
        found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
        g.branch(g.op("Greater_IntInt", A=g.pure(AL + "Array_Length", TargetArray=found), B=0))
        g.run(AL + "Array_Add", TargetArray=g.get(into), NewItem=g.item(found, 0))
        g.exec = done
    # the mesh of each: on the thing itself or on a part attached to it
    g.run(AL + "Array_Clear", TargetArray=g.get("Parts"))
    piece, _, done = g.loop(g.get("Actors"))
    own = g.pure("Actor:GetComponentByClass", target=piece, ComponentClass="/Script/Engine.StaticMeshComponent")
    side, joined = only_if(g, valid(g, own))
    typed = side.cast(own, ["CastToStaticMeshComponent"], u.StaticMeshComponent.static_class())
    side.run(AL + "Array_Add", TargetArray=side.get("Parts"), NewItem=typed)
    joined()
    g.branch(g.op("Not_PreBool", A=valid(g, own)))
    attached = g.node_of("Actor:GetAttachedActors", target=piece, bResetArray=True, bRecursivelyIncludeAttachedActors=True)
    child, _, _ = g.loop(pp.out(attached, "OutActors"))
    found = g.pure("Actor:GetComponentByClass", target=child, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(valid(g, found))
    typed = g.cast(found, ["CastToStaticMeshComponent"], u.StaticMeshComponent.static_class())
    g.run(AL + "Array_AddUnique", TargetArray=g.get("Parts"), NewItem=typed)
    g.exec = done
    count = g.pure(AL + "Array_Length", TargetArray=g.get("FruitTags"))
    g.branch(both(g, g.op("EqualEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("Parts")), B=count),
                  g.op("EqualEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("Actors")), B=count),
                  g.op("EqualEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("Boxes")), B=count)))
    # #2774: the whole shapes, before Restore bites them (ShareLoad makes a piece whole again)
    g.run(AL + "Array_Clear", TargetArray=g.get("Whole"))
    part, _, done = g.loop(g.get("Parts"))
    g.run(AL + "Array_Add", TargetArray=g.get("Whole"), NewItem=g.get("StaticMesh", "/Script/Engine.StaticMeshComponent", part))
    g.exec = done
    g.run(me + "Restore")

    # Bite(Index): the web's use: the chew, the mouth, the piece on its way to the lips
    g, p = pp.function(bp, "Bite", [("Index", pp.INT)])
    i = p["Index"]
    g.branch(g.op("Less_IntInt", A=g.get("Biting"), B=0))
    g.branch(g.op("Less_IntInt", A=g.item(g.get("Taken"), i), B=g.item(g.get("Most"), i)))
    piece = g.item(g.get("Actors"), i)
    root = g.pure("Actor:K2_GetRootComponent", target=piece)
    g.set("BiteBase", g.get("RelativeLocation", "/Script/Engine.SceneComponent", root))
    g.set("Biting", i)
    g.set("BiteT", 0.0)
    g.set("BiteDone", False)
    g.set("Chews", g.op("Add_IntInt", A=g.get("Chews"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ChewSound"),
          VolumeMultiplier=g.op("SelectFloat", A=CHEW_CRISP, B=CHEW_SOFT, bPickA=g.item(g.get("Crisp"), i)),
          Location=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Actors"), i)))
    g = shared_mouth.send(g, "bite")

    # WatchWaste(): a core or a peel thrown into a bin is gone (src/fruit.js discard; BP_LundenWaste.Throws / LastThrown,
    # the hand sends it home). Put back in the bowl by hand it stays there, as on the web (Fruit.home). A function of its
    # own: its branches end it, not the tick.
    waste_cls = u.load_class(None, WASTE)
    if not waste_cls:
        raise RuntimeError("Build the waste first (build_waste.py): the cores and peels go into its bins")
    g, _ = pp.function(bp, "WatchWaste")
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(WASTE_ASSET))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    bins = g.cast(found, ["CastToActor"], u.Actor.static_class(), waste_cls)
    g.branch(g.op("NotEqual_IntInt", A=g.get("Throws", WASTE, bins), B=g.get("SeenThrows")))
    g.set("SeenThrows", g.get("Throws", WASTE, bins))
    g.set("Thrown", g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=g.get("LastThrown", WASTE, bins)))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Thrown"), B=0))
    g.branch(both(g, g.op("EqualEqual_IntInt", A=g.item(g.get("Taken"), g.get("Thrown")), B=g.item(g.get("Most"), g.get("Thrown"))),
                  g.op("Not_PreBool", A=g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("Remains"), g.get("Thrown")), B=""))))
    g.run(AL + "Array_Set", TargetArray=g.get("Taken"), Index=g.get("Thrown"),
          Item=g.op("Add_IntInt", A=g.item(g.get("Most"), g.get("Thrown")), B=1), bSizeToFit=False)
    g.run(me + "Show", Index=g.get("Thrown"))
    g.run(me + "SaveFruit")

    share_room(bp, me)

    g, p = pp.function(bp, "TickFruit", [("Delta", pp.REAL)])
    delta = p["Delta"]
    side, done = only_if(g, g.op("Not_PreBool", A=g.get("Loaded")))
    side.run(me + "Setup")
    done()
    g.branch(g.get("Loaded"))
    g.set("Age", g.op("Add_DoubleDouble", A=g.get("Age"), B=delta))
    g.run(me + "KeepGone")
    hand = hand_of(g)
    holder = pp.class_path(HAND)
    g.branch(g.get("HomeReady", holder, hand))
    held_now = g.op("GreaterEqual_IntInt", A=g.get("Held", holder, hand), B=0)

    g.run(me + "WatchWaste")
    held = g.get("HeldActor", holder, hand)
    index = g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=held)

    # the bite under way
    idle = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Biting"), B=0))
    bite = g
    i = bite.get("Biting")
    still = bite.branch(both(bite, held_now, bite.op("EqualEqual_ObjectObject", A=bite.get("HeldActor", holder, hand),
                                                     B=bite.item(bite.get("Actors"), i))))
    gone = bite.fork(still, bite.y + 600)
    gone.set("Biting", -1)  # put down (or swapped) before the lips: nothing is taken off
    bite.set("BiteT", bite.op("FMin", A=bite.op("Add_DoubleDouble", A=bite.get("BiteT"),
                                                B=bite.op("Divide_DoubleDouble", A=delta, B=bite.get("BiteSeconds"))), B=1.0))
    k = bite.op("Sin", A=bite.op("Multiply_DoubleDouble", A=bite.get("BiteT"), B=3.14159265))
    bite.run("Actor:K2_SetActorRelativeLocation", bite.item(bite.get("Actors"), bite.get("Biting")),
             NewRelativeLocation=bite.op("Add_VectorVector", A=bite.get("BiteBase"),
                                         B=bite.op("Multiply_VectorFloat", A=bite.get("ReachCm"), B=k)),
             bSweep=False, bTeleport=True)
    side, done = only_if(bite, both(bite, bite.op("GreaterEqual_DoubleDouble", A=bite.get("BiteT"), B=0.5),
                                    bite.op("Not_PreBool", A=bite.get("BiteDone"))))
    b = side.get("Biting")
    side.set("BiteDone", True)
    side.run(AL + "Array_Set", TargetArray=side.get("Taken"), Index=b,
             Item=side.op("Add_IntInt", A=side.item(side.get("Taken"), b), B=1), bSizeToFit=False)
    side.run(me + "Show", Index=side.get("Biting"))
    side.run("Actor:K2_AddActorLocalRotation", side.item(side.get("Actors"), side.get("Biting")),
             DeltaRotation=side.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=side.item(side.get("Turns"), side.get("Biting"))), bSweep=False, bTeleport=True)
    last = side.op("GreaterEqual_IntInt", A=side.item(side.get("Taken"), side.get("Biting")),
                   B=side.item(side.get("Most"), side.get("Biting")))
    side.run(me + "SaveFruit")
    side.branch(last)
    side.run(me + "CountStat", Key="fruit", Amount=1)
    # nothing left of it: the hand lets go
    side.branch(side.pure(S + "EqualEqual_StrStr", A=side.item(side.get("Remains"), side.get("Biting")), B=""))
    side.run(pp.class_path(HAND) + ":Release", hand, Location=side.item(side.get("Homes"), side.get("Biting")),
             Rotation=side.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=0.0), Returned=True)
    side.run(me + "Show", Index=side.get("Biting"))
    side.set("Biting", -1)
    done()
    bite.branch(both(bite, bite.op("GreaterEqual_IntInt", A=bite.get("Biting"), B=0),
                     bite.op("GreaterEqual_DoubleDouble", A=bite.get("BiteT"), B=1.0)))
    bite.set("Biting", -1)

    # nothing under way: a fruit in the hand takes the press
    g = g.fork(idle, g.y + 1600)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    g.branch(both(g, held_now, g.op("GreaterEqual_IntInt", A=index, B=0),
                  g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)),
                  g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused"))))
    now = g.pure("GameplayStatics:GetTimeSeconds")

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
    events.run(me + "TickFruit", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def gone_at(g, i):
    """Piece i is eaten up: past its bites (remains thrown away), or at them with no remains (Show's test)."""
    taken, most = g.item(g.get("Taken"), i), g.item(g.get("Most"), i)
    return g.op("BooleanOR", A=g.op("Greater_IntInt", A=taken, B=most),
                B=both(g, g.op("GreaterEqual_IntInt", A=taken, B=most),
                       g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("Remains"), i), B="")))


def share_room(bp, me):
    """#2774: the pieces in the shared room (main.js fruitShare `q<i>`, src/fruit.js shareData / loadShare)."""
    q = "%22"  # a quote as the launcher's bridge carries it (PresencePacket.EncodeName)

    # KeepGone(): an eaten piece stays hidden (BPC_LundenSharedThings' Place shows every thing a welcome has at home)
    g, _ = pp.function(bp, "KeepGone")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Age"), B=g.get("NextCheck")))
    g.set("NextCheck", g.op("Add_DoubleDouble", A=g.get("Age"), B=0.5))
    _, index, _ = g.loop(g.get("Taken"))
    g.branch(gone_at(g, index))
    g.run(me + "Show", Index=index)

    # ShareData(Thing) -> Data: `\t{"b":N}` (`,"e":1` eaten up), '' while whole and for anything that is not a piece
    g, p = pp.function(bp, "ShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    g.set("ShareIndex", g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=p["Thing"]))
    i = g.get("ShareIndex")
    other = g.branch(both(g, g.get("Loaded"), g.op("GreaterEqual_IntInt", A=i, B=0)))
    whole = g.branch(g.op("Greater_IntInt", A=g.item(g.get("Taken"), i), B=0))  # (after the index test: no Array_Get(-1))
    bites = g.op("Min", A=g.item(g.get("Taken"), i), B=g.item(g.get("Most"), i))
    text = g.pure(S + "Concat_StrStr", A=f"\t{{{q}b{q}:", B=g.pure(S + "Conv_IntToString", InInt=bites))
    text = g.pure(S + "Concat_StrStr", A=text, B=g.op("SelectString", A=f",{q}e{q}:1}}", B="}", bPickA=gone_at(g, i)))
    g.ret(Data=text)
    g.fork(other, g.y + 400).ret(Data="")
    g.fork(whole, g.y + 700).ret(Data="")

    # ShareLoad(Thing, Data): another player's bites on our piece ('' : whole again, load(f, null)); nothing is counted
    g, p = pp.function(bp, "ShareLoad", [("Thing", ACTOR), ("Data", pp.STRING)])
    data = p["Data"]
    g.set("ShareIndex", g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=p["Thing"]))
    g.branch(both(g, g.get("Loaded"), g.op("GreaterEqual_IntInt", A=g.get("ShareIndex"), B=0)))
    i = g.get("ShareIndex")
    most = g.item(g.get("Most"), i)
    g.set("ShareTaken", 0)
    token = f"{q}b{q}:"
    g.set("ShareAt", g.pure(S + "FindSubstring", SearchIn=data, Substring=token, bUseCase=True, bSearchFromEnd=False, StartPosition=-1))
    side, done = only_if(g, g.op("GreaterEqual_IntInt", A=g.get("ShareAt"), B=0))
    # (the number runs to the next `,` or `}`, where the conversion stops)
    number = side.pure(S + "Conv_StringToInt", InString=side.pure(
        S + "RightChop", SourceString=data, Count=side.op("Add_IntInt", A=side.get("ShareAt"), B=len(token))))
    side.set("ShareTaken", side.op("Clamp", Value=number, Min=0, Max=side.item(side.get("Most"), side.get("ShareIndex"))))
    done()
    side, done = only_if(g, g.pure(S + "Contains", SearchIn=data, Substring=f"{q}e{q}:1", bUseCase=True, bSearchFromEnd=False))
    side.set("ShareTaken", side.op("Add_IntInt", A=side.item(side.get("Most"), side.get("ShareIndex")), B=1))
    done()
    g.run(AL + "Array_Set", TargetArray=g.get("Taken"), Index=i, Item=g.get("ShareTaken"), bSizeToFit=False)
    # not eaten up: takeable again (Show turns the collision off only); no remains: not for the food bin
    side, done = only_if(g, g.op("Not_PreBool", A=gone_at(g, i)))
    side.run("Actor:SetActorEnableCollision", side.item(side.get("Actors"), side.get("ShareIndex")), bNewActorEnableCollision=True)
    done()
    side, done = only_if(g, g.op("Less_IntInt", A=g.get("ShareTaken"), B=most))
    root = side.pure("Actor:K2_GetRootComponent", target=side.item(side.get("Actors"), side.get("ShareIndex")))
    tags = side.get("ComponentTags", "/Script/Engine.ActorComponent", root)
    side.run(AL + "Array_RemoveItem", TargetArray=tags, Item=u.Name("waste:food"))
    side.run(AL + "Array_RemoveItem", TargetArray=tags, Item=side.pure(S + "Conv_StringToName", InString=side.pure(
        S + "Concat_StrStr", A="name:", B=side.item(side.get("Remains"), side.get("ShareIndex")))))
    done()
    side, done = only_if(g, g.op("EqualEqual_IntInt", A=g.get("ShareTaken"), B=0))
    side.run("StaticMeshComponent:SetStaticMesh", side.item(side.get("Parts"), side.get("ShareIndex")),
             NewMesh=side.item(side.get("Whole"), side.get("ShareIndex")))
    done()
    g.run(me + "Show", Index=i)
    g.run(me + "SaveFruit")

    # ShareOther(Thing, Other): nothing (a piece another player holds is hidden at its home by BPC_LundenSharedThings)
    pp.function(bp, "ShareOther", [("Thing", ACTOR), ("Other", pp.BOOL)])


def build_level(cls, spec, sound):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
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
    shapes = {}
    for actor in actors.get_all_level_actors():
        if isinstance(actor, u.StaticMeshActor):
            shapes[actor.get_actor_label()] = actor.static_mesh_component.static_mesh
            actors.destroy_actor(actor)
    control = actors.spawn_actor_from_class(cls, u.Vector())
    control.set_actor_label("L1007 fruit")
    control.tags = [u.Name("lunden:fruit")]
    meshes, start = [], []
    for row in spec["fruit"]:
        start.append(len(meshes))
        missing = [i for i in row["stages"] if i not in shapes]
        if missing:
            raise RuntimeError(f"Imported fruit stages missing: {missing}")
        meshes.extend(shapes[i] for i in row["stages"])
    rows = spec["fruit"]
    reach = spec["reachCm"]
    values = {
        "FruitTags": [u.Name(f"furn_fruit_{r['slot']}") for r in rows], "BoxTags": [u.Name(f"carry:furn_fruit_{r['slot']}") for r in rows],
        "Start": start, "Stages": [len(r["stages"]) for r in rows], "Most": [r["bites"] for r in rows],
        "Remains": [r["remains"] for r in rows], "Crisp": [r["kind"] in spec["crisp"] for r in rows],
        "Homes": [u.Vector(*r["home"]) for r in rows], "Meshes": meshes, "Taken": [0] * len(rows),
        "ReachCm": u.Vector(*reach), "Turns": [0.0 if r["kind"] == "banana" else float(spec["turnDegrees"]) for r in rows],  # (Fruit.pose: no banana)
        "BiteSeconds": float(spec["biteSeconds"]),
        "ChewSound": sound, "Biting": -1, "Pending": -1.0,
    }
    for name, value in values.items():
        control.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    measurements = PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]["fruit"]
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_fruit.umap"
    stamp = level.with_name("build-stamp-fruit.json")
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in (Path(__file__), Path(pp.__file__)))
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": hashlib.sha256(code).hexdigest(), "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    built = stamp.is_file() and level.is_file() and (PROJECT / "Content/Lunden/Generated/Fruit/BP_LundenFruit.uasset").is_file()
    if built:
        old = json.loads(stamp.read_text(encoding="utf-8"))
        built = old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not built:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_FRUIT_CHECK_OK")
        return
    if built and "--force" not in argv:
        u.log("LUNDEN_FRUIT_BUILD_OK (unchanged)")
        return
    sound = u.load_asset(CHEW)
    if not sound:
        raise RuntimeError("Missing " + CHEW + " (build_hob.py)")
    build_level(build_blueprint(), spec, sound)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_FRUIT_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
