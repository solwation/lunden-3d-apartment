"""Build L1007's rubbish (#2898): the three bins under the sink, the tied bag and the portik's drop-off.

    run-python.ps1 tools/unreal-engine/python/build_waste.py [<measurements.json>] [--force | --check]

measurements.json interaction.waste (export-waste.js) carries each bin's opening under the sink (the bodies are the sink
cabinet's own exported boxes), the web's ITEMS rules, the tied bag's held pose and hand and the drop-off containers. This
builder makes Generated/Kitchen/Level_l1007_waste with one BP_LundenWaste actor that owns the rules of src/waste.js and
src/cooking.js throwAway (the arrays are indexed by sort: 0 food / Matavfall, 1 package / Förpackningar, 2 rest /
Restavfall; a bin part index is bin * 3 + kind and a tied bag part index is slot * 3 + kind):
  UseWaste(Hit, Held, HasHeld) -> Used, Gone
                 called by BPC_LundenHand.TryUse after the drinks (waste_hand.py). At a bin, with waste in the hand (a thing
                 with the tag `waste:<kind>` on the actor or its root component, the hook for the empty milk carton #2912 and later waste): into the bin
                 ("Det där ska inte slängas", "Sätt i en ny påse först", "<Name> → Matavfall" while LIFE.rules.strictSorting,
                 the name from the thing's root component tag name:<name> (NameOf), else "Det där",
                 the bin's fullText); Gone = the hand sends the thing home; LastThrown names it (#2912: BP_LundenDrinks watches it). With a free hand: a bin with something in it is
                 tied up (tieBag: the bin's amount and parts move into a free bag slot for that sort, which the hand takes; the bin is left
                 without a bag), a bin without a bag gets a new one off the roll (newBag). At a drop-off container: only a
                 bag ("Bara soppåsar här"), in its own category's container while sorting is strict; the bag is emptied
                 (Gone: the hand sends it home, where the tick hides it) and RubbishOut counts once; a bag with something
                 in it completes the task goal resetKitchen.rubbish (src/tasks.js, #2898); the container's lid lifts.
  EmptyVacuum()  #2900: E with the stick vacuum in the hand at a bin empties its dust bin there (src/waste.js
                 emptyVacuum: "Dammsugaren är redan tom", "Sätt i en ny påse först", "Damm ska slängas i restavfall" while
                 sorting is strict, the bin's fullText; else the bin +1, BP_LundenMess.DustBin 0, "Dammsugaren tömd").
  Sounds (#2898, waste_audio.py): sfx.rustle when a bag is tied or a new one goes in, sfx.lid at the drop-off, the
                 louder sfx.lid(p, false) when its lid lands shut again.
  HideSpentBags() every frame: a bag with nothing in it is hidden and cannot be grabbed; a pocketed bag stays hidden.
  SwingLids() every frame: a lifted lid drops shut on its back hinge over 0.9 s (waste.js buildDropoff update).
  Watch() every 0.5 s: a hand wash (BPC_LundenDishes.Washed), a finished dishwasher run (Plings) or a cloth wipe
                 (BP_LundenMess.WipeCount) while no bin and no bag holds anything completes resetKitchen.rubbish
                 (src/tasks.js hasRubbish).
  CleanUp(Everything) #2837: the chat's cleaning codes: the bins empty with their bags, the tied bags gone, saved.
Save: KitchenValues keep l1007.waste.<sort>.amount / .nobag / .part.<kind> and .bag / .bagpart.<kind> per bag slot.
The first slot uses <sort> as before. Extra slots use <sort>-2 through <sort>-4.
(missing = 0: an empty bin with its bag, as the web's restock). Återställ hemmet clears KitchenValues. The hand's own save
keeps the bag's place. Build before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import say_hud  # noqa: E402  #2874
from build_network_peers import local_value, split, string_eq  # noqa: E402
from build_pilot_doors import attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_stats import count_function  # noqa: E402  #2876
import waste_audio  # noqa: E402  #2898
import waste_shared_bags  # noqa: E402  #2898
import source_parts  # noqa: E402  #3334
import versioned_guard  # noqa: E402  #3273

PATH = "/Game/Lunden/Kitchen/BP_LundenWaste"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_waste"
FOLDER = "/Game/Lunden/Kitchen/Waste"
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
HAND_PATH = "/Game/Lunden/Player/BPC_LundenHand"
HAND = pp.class_path(HAND_PATH)
NET_PATH = "/Game/Lunden/Network/BPC_LundenNetwork"
NET = pp.class_path(NET_PATH)
ROOM_PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
ROOM = pp.class_path(ROOM_PATH)
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
KEY = "l1007.waste."
SORTS = ("food", "package", "rest")
BAG_ID = "waste-bag-"
BAGS_PER_SORT = 4
# The first row keeps the original bag IDs, array positions and save keys.
BAG_SLOTS = tuple((index, sort if row == 0 else f"{sort}-{row + 1}")
                  for row in range(BAGS_PER_SORT) for index, sort in enumerate(SORTS))
VARIABLES = {"Amount": pp.array(pp.REAL), "NoBag": pp.array(pp.BOOL), "Parts": pp.array(pp.REAL),
             "BagAmount": pp.array(pp.REAL), "BagParts": pp.array(pp.REAL), "Capacity": pp.array(pp.REAL),
             "Volumes": pp.array(pp.REAL), "FullTexts": pp.array(pp.STRING), "Labels": pp.array(pp.STRING),
             "BagNames": pp.array(pp.STRING), "BinBoxes": pp.array(ACTOR), "Rims": pp.array(ACTOR), "Heaps": pp.array(ACTOR),
             "Bags": pp.array(ACTOR), "Necks": pp.array(ACTOR), "BagBoxes": pp.array(ACTOR), "DropBoxes": pp.array(ACTOR),
             "Strict": pp.BOOL, "TextNotWaste": pp.STRING, "TextNoBag": pp.STRING, "TextOnlyBags": pp.STRING,
             "TextDropInfo": pp.STRING, "TextBagOut": pp.STRING, "LastRefusal": pp.STRING, "Profile": pp.STRING,
             "Loaded": pp.BOOL, "Throws": pp.INT, "LastThrown": ACTOR, "Ties": pp.INT, "NewBags": pp.INT, "RubbishOut": pp.INT,
             "Bin": pp.INT, "Kind": pp.INT, "Found": pp.INT, "BagSlot": pp.INT, "BagSorts": pp.array(pp.INT),
             # #2898: sfx.rustle (tie, new bag) and sfx.lid (the drop-off), counted for the tests (-nosound); OutAmount the
             # emptied bag's amount (the task goal wants one with something in it)
             "RustleSound": pp.BP.get_object_reference_type(u.SoundBase), "LidSound": pp.BP.get_object_reference_type(u.SoundBase),
             "Rustles": pp.INT, "Lids": pp.INT, "OutAmount": pp.REAL,
             # #2898: each container's lid on a hinge at its back edge (HingeTurns: the closed rotation) lifts and drops
             # shut (LidT 1 -> 0 over 0.9 s, waste.js buildDropoff update) with sfx.lid(p, false) as it lands (Shuts)
             "Hinges": pp.array(ACTOR), "HingeTurns": pp.array(pp.ROT), "LidT": pp.array(pp.REAL), "Swing": pp.REAL,
             "ShutSound": pp.BP.get_object_reference_type(u.SoundBase), "Shuts": pp.INT,
             # #2898: src/tasks.js: a wash, a dishwasher run or a wipe while the kitchen has no rubbish (hasRubbish)
             # completes resetKitchen.rubbish; Watch() sums those counters (QuietNow) against the last look (QuietSeen)
             "QuietNow": pp.INT, "QuietSeen": pp.INT, "Quiet": pp.INT, "Place": pp.INT,
             # #2900: the vacuum's dust bin emptied into a bin (src/waste.js emptyVacuum), counted for the tests
             "Emptied": pp.INT, "SharedBinSession": pp.STRING, "SharedBinPacket": pp.STRING, "SharedBinActive": pp.array(pp.BOOL),
             "SharedBinAmount": pp.array(pp.REAL), "SharedBinNoBag": pp.array(pp.BOOL), "SharedBagVersion": pp.array(pp.STRING),
             "SharedBinActionVersion": pp.array(pp.STRING),
             **waste_shared_bags.VARIABLES}
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")
DISHES = "/Game/Lunden/Dishes/BPC_LundenDishes"  # its Washed (dishes.js commit: 'washed')
DISHWASHER = "/Game/Lunden/Dishwasher/BP_LundenDishwasher"  # its Plings (DishProgramme.finish: 'dishwasher')
MESS = "/Game/Lunden/Kitchen/BP_LundenMess"  # its WipeCount (cloth.js wipe: 'wipe')
TAGS = "/Script/Engine.ActorComponent"
# #2900: src/waste.js emptyVacuum's texts (its check and run)
VACUUM_TEXTS = {"empty": "Dammsugaren är redan tom", "rest": "Damm ska slängas i restavfall", "done": "Dammsugaren tömd"}
LID_SECONDS, LID_DEGREES = 0.9, 63.025  # waste.js buildDropoff update: t -= dt / 0.9, rotation.x = -1.1 rad * sin(pi (1 - t))
FUNCTIONS = ("RubbishGoal", "CompleteRubbish", "CountStat", "Refuse", "KindOf", "NameOf", "InPocket", "Setup", "SaveWaste",
             "ShowBins", "HideSpentBags", "SwingLids", "DishesWashed", "DishwasherRuns", "ClothWipes", "Watch", "VacuumIn",
             "EmptyVacuum", "FindFreeBag", "UseWaste", "CleanUp", "ApplySharedBins", "SyncSharedBins", "UseSharedBin") + waste_shared_bags.FUNCTIONS


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def at(g, array, index):
    return g.item(g.get(array), index)


def show_bag(g, k, hidden, y):
    """Bag slot k's body and neck hidden or shown and its grab box off or on, each only while its actor is valid
    (#3227: sequential IsValid branches, since a Blueprint AND reads every pin)."""
    for n, (array, call, pin, value) in enumerate((("Bags", "Actor:SetActorHiddenInGame", "bNewHidden", hidden),
                                                   ("Necks", "Actor:SetActorHiddenInGame", "bNewHidden", hidden),
                                                   ("BagBoxes", "Actor:SetActorEnableCollision",
                                                    "bNewActorEnableCollision", not hidden))):
        thing = at(g, array, k)
        gone = g.branch(valid(g, thing))
        g.run(call, target=thing, **{pin: value})
        g = merge(g, [g.exec, gone], y + 50 * n)
    return g


def level_fits(g):
    """#3227: the placed actor's arrays have this Blueprint's sizes. A waste level built before the bag slots grew
    (build_waste.py rebuilds it on the next sync) would read past them every frame; returns the False exec pins."""
    slots = len(BAG_SLOTS)
    sizes = (("Bags", slots), ("Necks", slots), ("BagBoxes", slots), ("BagAmount", slots), ("BagSorts", slots),
             ("BagParts", len(SORTS) * slots), ("Hinges", len(SORTS)), ("HingeTurns", len(SORTS)), ("LidT", len(SORTS)))
    return [g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get(name)), B=size))
            for name, size in sizes]


def part(g, bin_pin, kind):
    return g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=bin_pin, B=3), B=kind)


def refuse(g, me, text):
    g.run(me + "Refuse", Text=text)
    g.ret(Used=True, Gone=False)


def build_functions(bp, me, spec):
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump
    # RubbishGoal(): src/tasks.js: a 'rubbishOut' with amount > 0 completes resetKitchen.rubbish (#2898; a function of its
    # own: its chain stops without the tasks)
    g, _ = pp.function(bp, "CompleteRubbish")  # (first: RubbishGoal and Watch call it)
    pc = g.pure(G + "GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    tasks = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=TASKS)
    g.branch(valid(g, tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    g.run(TASKS + ":CompleteGoal", target=typed, Task="resetKitchen", Goal="rubbish")
    g, _ = pp.function(bp, "RubbishGoal")
    g.branch(g.op("Greater_DoubleDouble", A=g.get("OutAmount"), B=0))
    g.run(me + "CompleteRubbish")
    # Refuse(Text): the web's blocked row (its prompt text) on the badge line (#2874), kept for tests
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # #2874: on the badge line, as the web's life.say

    # KindOf(Thing) -> Kind: the waste kind of a carry thing (cooking.js wasteKind): the tag waste:<kind> on the actor or
    # (#2912: what another actor's graph can set, the milk carton's) on its root component, else -1
    g, p = pp.function(bp, "KindOf", [("Thing", ACTOR)], [("WasteKind", pp.INT)])
    none = g.branch(valid(g, p["Thing"]))
    for k, sort in enumerate(SORTS):
        root = g.pure("Actor:K2_GetRootComponent", target=p["Thing"])
        other = g.branch(g.op("BooleanOR", A=g.pure("Actor:ActorHasTag", p["Thing"], Tag="waste:" + sort),
                              B=g.pure("ActorComponent:ComponentHasTag", root, Tag="waste:" + sort)))
        g.ret(WasteKind=k)
        g = g.fork(other, 300 * (k + 1))
    merge(g, [g.exec, none], 1200).ret(WasteKind=-1)

    # NameOf(Thing) -> Name: the thing's own name for the wrong-bin text (cooking.js throwAway "Gurkänden → Matavfall"):
    # the tag name:<name> on its root component (#2898: BP_LundenDrinks gives the empty carton one), else "det där"
    g, p = pp.function(bp, "NameOf", [("Thing", ACTOR)], [("Name", pp.STRING)])
    none = g.branch(valid(g, p["Thing"]))
    root = g.pure("Actor:K2_GetRootComponent", target=p["Thing"])
    no_root = g.branch(valid(g, root))
    tag, _, done = g.loop(g.get("ComponentTags", TAGS, root))
    text = g.pure(S + "Conv_NameToString", InName=tag)
    g.branch(g.pure(S + "StartsWith", SourceString=text, InPrefix="name:"))
    g.ret(Name=g.pure(S + "RightChop", SourceString=text, Count=5))
    merge(g, [done, none, no_root], 900).ret(Name="det där")

    # InPocket(Bag) -> Yes: the bag is in one of the hand's places but not the one in the hand (#2898: the bags are
    # pocketable; a pocketed bag stays hidden)
    g, p = pp.function(bp, "InPocket", [("Bag", ACTOR)], [("Yes", pp.BOOL)])
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    no_hand = g.branch(valid(g, hand))
    typed = pp.cast_component(g, hand, HAND_PATH)
    g.set("Place", g.pure(A + "Array_Find", TargetArray=g.get("SlotActors", HAND, typed), ItemToFind=p["Bag"]))
    nowhere = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Place"), B=0))
    # (SlotActors keeps the last thing of an emptied place: the place counts only while its SlotItems entry is set)
    empty = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("SlotItems", HAND, typed), g.get("Place")), B=0))
    # (HeldActor keeps the last thing after a switch to an empty place: the place in the hand is the active one)
    g.ret(Yes=g.op("NotEqual_IntInt", A=g.get("ActiveSlot", HAND, typed), B=g.get("Place")))
    merge(g, [no_hand, nowhere, empty], 900).ret(Yes=False)

    # SaveWaste(): read the profile right before writing, so its other keys survive
    g, _ = pp.function(bp, "SaveWaste")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)

    def store(key, value):
        g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + key, Value=value)

    for k, sort in enumerate(SORTS):
        store(sort + ".amount", at(g, "Amount", k))
        store(sort + ".nobag", g.op("SelectFloat", A=1.0, B=0.0, bPickA=at(g, "NoBag", k)))
        for j, kind in enumerate(SORTS):
            store(f"{sort}.part.{kind}", at(g, "Parts", k * 3 + j))
    for k, (_, bag_key) in enumerate(BAG_SLOTS):
        store(bag_key + ".bag", at(g, "BagAmount", k))
        for j, kind in enumerate(SORTS):
            store(f"{bag_key}.bagpart.{kind}", at(g, "BagParts", k * 3 + j))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # ShowBins(): each bin's bag rim while it has a bag, its heap rising with the amount (lifemodels.js bin.show)
    g, _ = pp.function(bp, "ShowBins")
    for k, row in enumerate(spec["bins"]):
        bx, by, bz = row["base"]
        w, d, h = row["sizeCm"]
        shared = at(g, "SharedBinActive", k)
        no_bag = g.op("BooleanOR", A=both(g, shared, at(g, "SharedBinNoBag", k)),
                     B=both(g, g.op("Not_PreBool", A=shared), at(g, "NoBag", k)))
        amount = g.op("SelectFloat", A=at(g, "SharedBinAmount", k), B=at(g, "Amount", k), bPickA=shared)
        g.run("Actor:SetActorHiddenInGame", target=at(g, "Rims", k), bNewHidden=no_bag)
        frac = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=amount, B=at(g, "Capacity", k)), Min=0, Max=1)
        tall = g.op("Multiply_DoubleDouble", A=frac, B=0.85 * h)
        heap = at(g, "Heaps", k)
        g.run("Actor:SetActorHiddenInGame", target=heap, bNewHidden=g.op("LessEqual_DoubleDouble", A=frac, B=0.001))
        g.run("Actor:SetActorScale3D", target=heap, NewScale3D=g.op(
            "MakeVector", X=0.009 * w, Y=0.009 * d, Z=g.op("FMax", A=g.op("Divide_DoubleDouble", A=tall, B=100.0), B=0.001)))
        g.run("Actor:K2_SetActorLocation", target=heap, NewLocation=g.op(
            "MakeVector", X=bx, Y=by, Z=g.op("Add_DoubleDouble", A=bz + 0.01 * h, B=g.op("Multiply_DoubleDouble", A=tall, B=0.5))),
            bSweep=False, bTeleport=True)

    # Setup(): a looping timer until the active profile is known; the saved bins and bags come back
    g, _ = pp.function(bp, "Setup")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Setup")
    # (#3227: a stale level leaves the waste off, with one line in the log, instead of errors every frame)
    merge(g, level_fits(g), 1600).run(K + "PrintString", bPrintToScreen=False, bPrintToLog=True,
                                      InString="BP_LundenWaste: the waste level is older than the Blueprint; "
                                               "rebuild it with build_waste.py. The waste stays off.")
    values = g.get("KitchenValues", SAVE, saved)

    def found(key):
        return pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + key), "Value")

    for k, sort in enumerate(SORTS):
        put(g, "Amount", k, g.op("FMax", A=found(sort + ".amount"), B=0))
        put(g, "NoBag", k, g.op("Greater_DoubleDouble", A=found(sort + ".nobag"), B=0.5))
        for j, kind in enumerate(SORTS):
            put(g, "Parts", k * 3 + j, g.op("FMax", A=found(f"{sort}.part.{kind}"), B=0))
    for k, (_, bag_key) in enumerate(BAG_SLOTS):
        put(g, "BagAmount", k, g.op("FMax", A=found(bag_key + ".bag"), B=0))
        for j, kind in enumerate(SORTS):
            put(g, "BagParts", k * 3 + j, g.op("FMax", A=found(f"{bag_key}.bagpart.{kind}"), B=0))
        # a tied bag that was out when the game stopped is out again (the hand's save puts it where it was)
        out = g.branch(g.op("Greater_DoubleDouble", A=at(g, "BagAmount", k), B=0))
        pocket = g.branch(g.op("Not_PreBool", A=g.pure(me + "InPocket", result="Yes", Bag=at(g, "Bags", k))))  # (hidden there)
        g = show_bag(g, k, False, 200 * (k + 1))
        g = merge(g, [g.exec, out, pocket], 200 * (k + 1) + 150)
    g.set("Loaded", True)
    g.run(me + "ShowBins")
    g.run(K + "K2_SetTimer", FunctionName="Watch", Time=0.5, bLooping=True)  # (#2898: the hasRubbish goal)

    # HideSpentBags(): a bag with nothing in it (not tied yet, or emptied at the drop-off) is hidden and cannot be grabbed
    g, _ = pp.function(bp, "HideSpentBags")
    g.branch(g.get("Loaded"))
    for k in range(len(BAG_SLOTS)):
        skip = g.branch(g.op("LessEqual_DoubleDouble", A=at(g, "BagAmount", k), B=0))
        g = show_bag(g, k, True, 200 * (k + 1))
        g = merge(g, [g.exec, skip], 200 * (k + 1) + 150)

    # SwingLids(): a lifted lid drops shut over 0.9 s and thuds as it lands (waste.js buildDropoff update, sfx.lid false)
    g, _ = pp.function(bp, "SwingLids")
    g.branch(g.get("Loaded"))  # (#3227: not before Setup has checked the level's arrays)
    dt = g.pure(G + "GetWorldDeltaSeconds")
    for k in range(3):
        still = g.branch(g.op("Greater_DoubleDouble", A=at(g, "LidT", k), B=0))
        g.set("Swing", g.op("FMax", A=g.op("Subtract_DoubleDouble", A=at(g, "LidT", k),
                                           B=g.op("Divide_DoubleDouble", A=dt, B=LID_SECONDS)), B=0.0))
        put(g, "LidT", k, g.get("Swing"))
        # (the hinge's X runs along the lid's back edge, its Y to the front: a negative roll lifts the front)
        angle = g.op("Multiply_DoubleDouble", A=-LID_DEGREES, B=g.op("Sin", A=g.op(
            "Multiply_DoubleDouble", A=3.141592653589793, B=g.op("Subtract_DoubleDouble", A=1.0, B=g.get("Swing")))))
        g.run("Actor:K2_SetActorRotation", target=at(g, "Hinges", k), bTeleportPhysics=True,
              NewRotation=g.op("ComposeRotators", A=g.op("MakeRotator", Roll=angle, Pitch=0, Yaw=0), B=at(g, "HingeTurns", k)))
        open_ = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Swing"), B=0))
        g.set("Shuts", g.op("Add_IntInt", A=g.get("Shuts"), B=1))
        g.run(G + "PlaySoundAtLocation", Sound=g.get("ShutSound"), Location=g.op(
            "Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=at(g, "Hinges", k)), B="0,0,50"))
        g = merge(g, [g.exec, still, open_], 300 * (k + 1))

    # the counters of the events that complete the rubbish goal in an empty kitchen (0 while their system is missing)
    def counter(name, path, variable, component):
        c, _ = pp.function(bp, name, outputs=[("Count", pp.INT)])
        cls = pp.class_path(path)
        if component:
            found = c.pure("Actor:GetComponentByClass", target=c.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=cls)
            c.branch(valid(c, found))
            typed = pp.cast_component(c, found, path)
        else:
            found = c.pure(G + "GetActorOfClass", ActorClass=cls)
            c.branch(valid(c, found))
            typed = c.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, cls))
        c.ret(Count=c.get(variable, cls, typed))

    counter("DishesWashed", DISHES, "Washed", True)
    counter("DishwasherRuns", DISHWASHER, "Plings", False)
    counter("ClothWipes", MESS, "WipeCount", False)
    # Watch() (a 0.5 s timer from Setup): src/tasks.js 'washed' / 'dishwasher' / 'wipe' with !hasRubbish() (no bin and
    # no tied bag with an amount) completes resetKitchen.rubbish; the first look only takes the counters as they are
    g, _ = pp.function(bp, "Watch")
    g.branch(g.get("Loaded"))
    g.set("QuietNow", g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.pure(me + "DishesWashed", result="Count"),
                                                    B=g.pure(me + "DishwasherRuns", result="Count")),
                           B=g.pure(me + "ClothWipes", result="Count")))
    first = g.branch(g.op("GreaterEqual_IntInt", A=g.get("QuietSeen"), B=0))
    same = g.branch(g.op("Greater_IntInt", A=g.get("QuietNow"), B=g.get("QuietSeen")))
    g.set("QuietSeen", g.get("QuietNow"))
    amounts = [g.op("SelectFloat", A=at(g, "SharedBinAmount", k), B=at(g, "Amount", k), bPickA=at(g, "SharedBinActive", k))
               for k in range(len(SORTS))]
    amounts.extend(at(g, "BagAmount", k) for k in range(len(BAG_SLOTS)))
    empty = both(g, *(g.op("LessEqual_DoubleDouble", A=amount, B=0) for amount in amounts),
                 g.op("EqualEqual_IntInt", A=g.get("SharedBagCount"), B=0))
    g.branch(empty)
    g.set("Quiet", g.op("Add_IntInt", A=g.get("Quiet"), B=1))
    g.run(me + "CompleteRubbish")
    g.fork(first, 900).set("QuietSeen", g.get("QuietNow"))
    del same  # (no new event since the last look: nothing)

    # VacuumIn(Held) -> Yes: the held thing is the stick vacuum (BP_LundenMess.Vacuum, #2900)
    mess_cls = u.load_class(None, pp.class_path(MESS))
    g, p = pp.function(bp, "VacuumIn", [("Held", ACTOR)], [("Yes", pp.BOOL)])
    found = g.pure(G + "GetActorOfClass", ActorClass=pp.class_path(MESS))
    g.branch(valid(g, found))
    typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), mess_cls)
    g.ret(Yes=g.op("BooleanAND", A=valid(g, p["Held"]), B=g.op("EqualEqual_ObjectObject", A=p["Held"],
                                                                 B=g.get("Vacuum", pp.class_path(MESS), typed))))
    # EmptyVacuum(): the vacuum's dust into the aimed bin (src/waste.js emptyVacuum): refused while it is empty, the bin
    # has no bag, sorting is strict and the bin is not Restavfall, or one more would overfill it; else the bin +1, the
    # dust bin empty (its full note can come again), sfx.rustle and sfx.vacuumSlurp, "Dammsugaren tömd"
    g, _ = pp.function(bp, "EmptyVacuum")
    found = g.pure(G + "GetActorOfClass", ActorClass=pp.class_path(MESS))
    g.branch(valid(g, found))
    m = g.cast(found, ["CastToActor"], u.Actor.static_class(), mess_cls)
    mess = lambda name: g.get(name, pp.class_path(MESS), m)  # noqa: E731
    empty = g.branch(g.op("Greater_DoubleDouble", A=mess("DustBin"), B=1e-4))
    bagless = g.branch(g.op("Not_PreBool", A=at(g, "NoBag", g.get("Bin"))))
    strict = g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("Strict")), B=g.op("EqualEqual_IntInt", A=g.get("Bin"), B=2)))
    full = g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Add_DoubleDouble", A=at(g, "Amount", g.get("Bin")), B=1.0),
                         B=g.op("Add_DoubleDouble", A=at(g, "Capacity", g.get("Bin")), B=1e-6)))
    put(g, "Amount", g.get("Bin"), g.op("Add_DoubleDouble", A=at(g, "Amount", g.get("Bin")), B=1.0))
    g.set("DustBin", 0.0, pp.class_path(MESS), m)
    g.set("FullSaid", False, pp.class_path(MESS), m)
    g.set("Emptied", g.op("Add_IntInt", A=g.get("Emptied"), B=1))
    box = at(g, "BinBoxes", g.get("Bin"))
    rustle(g, box)
    g.run(G + "PlaySoundAtLocation", Sound=mess("SlurpSound"), Location=g.pure("Actor:K2_GetActorLocation", target=box))
    g.run(me + "SaveWaste")
    g.run(me + "ShowBins")
    g.run(me + "Refuse", Text=VACUUM_TEXTS["done"])  # (the web's badge: the same line)
    g.fork(empty, 600).run(me + "Refuse", Text=VACUUM_TEXTS["empty"])
    g.fork(bagless, 800).run(me + "Refuse", Text=g.get("TextNoBag"))
    g.fork(strict, 1000).run(me + "Refuse", Text=VACUUM_TEXTS["rest"])
    r = g.fork(full, 1200)
    r.run(me + "Refuse", Text=at(r, "FullTexts", r.get("Bin")))

    g, p = pp.function(bp, "FindFreeBag", [("Sort", pp.INT)], [("Slot", pp.INT)])
    for k, (sort, _) in enumerate(BAG_SLOTS):
        miss = g.branch(both(g, g.op("EqualEqual_IntInt", A=p["Sort"], B=sort),
                             g.op("LessEqual_DoubleDouble", A=at(g, "BagAmount", k), B=0)))
        g.ret(Slot=k)
        g = g.fork(miss, 300 * (k + 1))
    g.ret(Slot=-1)

    waste_shared_bags.build_functions(bp, me)
    build_shared_bins(bp, me)

    # UseWaste(Hit, Held, HasHeld) -> Used, Gone
    g, p = pp.function(bp, "UseWaste", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("Gone", pp.BOOL)])
    unready = g.branch(both(g, g.get("Loaded"), valid(g, p["Hit"])))
    g.set("Bin", g.pure(A + "Array_Find", TargetArray=g.get("BinBoxes"), ItemToFind=p["Hit"]))
    not_bin = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Bin"), B=0))
    g.run(me + "SyncSharedBins")
    shared = g.branch(g.op("Not_PreBool", A=at(g, "SharedBinActive", g.get("Bin"))))
    shared_use = g.fork(shared, 250)
    used_shared = pp.out(shared_use.run(me + "UseSharedBin", Held=p["Held"], HasHeld=p["HasHeld"]), "Used")
    shared_use.ret(Used=used_shared, Gone=False)
    free = g.branch(p["HasHeld"])
    # #2900: the stick vacuum in the hand empties its dust bin into this bin (waste.js emptyVacuum)
    vac = g.branch(g.op("Not_PreBool", A=g.pure(me + "VacuumIn", result="Yes", Held=p["Held"])))
    v = g.fork(vac, 450)
    v.run(me + "EmptyVacuum")
    v.ret(Used=True, Gone=False)
    # waste in the hand into the bin (cooking.js throwAway)
    g.set("Kind", pp.out(g.run(me + "KindOf", Thing=p["Held"]), "WasteKind"))
    not_waste = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Kind"), B=0))
    bagless = g.branch(g.op("Not_PreBool", A=at(g, "NoBag", g.get("Bin"))))
    wrong = g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("Strict")),
                          B=g.op("EqualEqual_IntInt", A=g.get("Kind"), B=g.get("Bin"))))
    more = g.op("Add_DoubleDouble", A=at(g, "Amount", g.get("Bin")), B=at(g, "Volumes", g.get("Kind")))
    full = g.branch(g.op("LessEqual_DoubleDouble", A=more, B=g.op("Add_DoubleDouble", A=at(g, "Capacity", g.get("Bin")), B=1e-6)))
    put(g, "Amount", g.get("Bin"), g.op("Add_DoubleDouble", A=at(g, "Amount", g.get("Bin")), B=at(g, "Volumes", g.get("Kind"))))
    index = part(g, g.get("Bin"), g.get("Kind"))
    put(g, "Parts", index, g.op("Add_DoubleDouble", A=at(g, "Parts", part(g, g.get("Bin"), g.get("Kind"))), B=1.0))
    g.set("Throws", g.op("Add_IntInt", A=g.get("Throws"), B=1))
    g.set("LastThrown", p["Held"])  # #2912: its owner may react (BP_LundenDrinks: the carton is away until the fridge opens)
    g.run(me + "SaveWaste")
    g.run(me + "ShowBins")
    g.ret(Used=True, Gone=True)
    refuse(g.fork(not_waste, 600), me, g.get("TextNotWaste"))
    refuse(g.fork(bagless, 800), me, g.get("TextNoBag"))
    r = g.fork(wrong, 1000)
    name = r.pure(me + "NameOf", result="Name", Thing=p["Held"])  # (#2898: "Den tomma mjölkkartongen → Förpackningar")
    named = r.pure(S + "Concat_StrStr", A=r.pure(S + "ToUpper", SourceString=r.pure(S + "GetSubstring", SourceString=name,
                                                                                       StartIndex=0, Length=1)),
                   B=r.pure(S + "RightChop", SourceString=name, Count=1))
    refuse(r, me, r.pure(S + "Concat_StrStr", A=named, B=r.pure(S + "Concat_StrStr", A=" → ", B=at(r, "Labels", r.get("Kind")))))
    r = g.fork(full, 1200)
    refuse(r, me, at(r, "FullTexts", r.get("Bin")))
    # a free hand: a new bag into a bin without one (newBag), else tie up a bin with something in it (tieBag)
    e = g.fork(free, 1400)
    new_bag = e.branch(e.op("Not_PreBool", A=at(e, "NoBag", e.get("Bin"))))
    nothing = e.branch(e.op("Greater_DoubleDouble", A=at(e, "Amount", e.get("Bin")), B=0))
    e.set("BagSlot", pp.out(e.run(me + "FindFreeBag", Sort=e.get("Bin")), "Slot"))
    out = e.branch(e.op("GreaterEqual_IntInt", A=e.get("BagSlot"), B=0))
    put(e, "BagAmount", e.get("BagSlot"), at(e, "Amount", e.get("Bin")))
    j, done = e.count(0, 2)
    put(e, "BagParts", part(e, e.get("BagSlot"), j), at(e, "Parts", part(e, e.get("Bin"), j)))
    put(e, "Parts", part(e, e.get("Bin"), j), 0.0)
    e = e.fork(done, 1500)
    put(e, "Amount", e.get("Bin"), 0.0)  # (what was in it is in the bag now: moved, never in both)
    put(e, "NoBag", e.get("Bin"), True)
    e.set("Ties", e.op("Add_IntInt", A=e.get("Ties"), B=1))
    rustle(e, p["Hit"])  # waste.js tieBag: sfx.rustle
    e.run(me + "SaveWaste")
    e.run(me + "ShowBins")
    bag = at(e, "Bags", e.get("BagSlot"))
    e.run("Actor:K2_SetActorLocation", target=bag, NewLocation=e.pure("Actor:K2_GetActorLocation", target=p["Hit"]),
          bSweep=False, bTeleport=True)
    e.run("Actor:SetActorHiddenInGame", target=bag, bNewHidden=False)
    e.run("Actor:SetActorHiddenInGame", target=at(e, "Necks", e.get("BagSlot")), bNewHidden=False)
    e.run("Actor:SetActorEnableCollision", target=at(e, "BagBoxes", e.get("BagSlot")), bNewActorEnableCollision=True)
    # the hand takes the bag (as BP_LundenRiverFishing hands over a catch) and this press counts as its use
    hand = e.pure("Actor:GetComponentByClass", target=e.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    no_hand = e.branch(valid(e, hand))
    typed = pp.cast_component(e, hand, HAND_PATH)
    e.set("HitActor", at(e, "BagBoxes", e.get("BagSlot")), HAND, typed)
    e.node_of(HAND + ":TryTake", target=typed)
    e.set("LastUse", e.pure(G + "GetTimeSeconds"), HAND, typed)
    e.ret(Used=True, Gone=False)
    e.fork(no_hand, 1700).ret(Used=True, Gone=False)
    refuse(e.fork(out, 1900), me, e.get("TextBagOut"))
    e.fork(nothing, 2100).ret(Used=False, Gone=False)
    n = e.fork(new_bag, 2300)
    put(n, "NoBag", n.get("Bin"), False)
    n.set("NewBags", n.op("Add_IntInt", A=n.get("NewBags"), B=1))
    rustle(n, p["Hit"])  # waste.js newBag: sfx.rustle
    n.run(me + "SaveWaste")
    n.run(me + "ShowBins")
    n.ret(Used=True, Gone=False)
    # the drop-off (waste.js dropBag / dropInfo)
    d = g.fork(not_bin, 2600)
    d.set("Found", d.pure(A + "Array_Find", TargetArray=d.get("DropBoxes"), ItemToFind=p["Hit"]))
    no_drop = d.branch(d.op("GreaterEqual_IntInt", A=d.get("Found"), B=0))
    empty = d.branch(p["HasHeld"])
    d.set("BagSlot", d.pure(A + "Array_Find", TargetArray=d.get("Bags"), ItemToFind=p["Held"]))
    not_bag = d.branch(d.op("GreaterEqual_IntInt", A=d.get("BagSlot"), B=0))
    spent = d.branch(d.op("Greater_DoubleDouble", A=at(d, "BagAmount", d.get("BagSlot")), B=0))
    d.set("Kind", at(d, "BagSorts", d.get("BagSlot")))
    wrong = d.branch(d.op("BooleanOR", A=d.op("Not_PreBool", A=d.get("Strict")),
                          B=d.op("EqualEqual_IntInt", A=d.get("Kind"), B=d.get("Found"))))
    d.set("OutAmount", at(d, "BagAmount", d.get("BagSlot")))
    put(d, "BagAmount", d.get("BagSlot"), 0.0)
    j, done = d.count(0, 2)
    put(d, "BagParts", part(d, d.get("BagSlot"), j), 0.0)
    d = d.fork(done, 2700)
    d.set("RubbishOut", d.op("Add_IntInt", A=d.get("RubbishOut"), B=1))
    d.run(me + "CountStat", Key="rubbishOut", Amount=1)  # waste.js dropBag: life.bump('rubbishOut', 1) (#2876)
    d.set("Lids", d.op("Add_IntInt", A=d.get("Lids"), B=1))  # waste.js dropBag: sfx.lid(the container, true)
    put(d, "LidT", d.get("Found"), 1.0)  # (c.raw.lift: the lid lifts; SwingLids drops it shut)
    d.run(G + "PlaySoundAtLocation", Sound=d.get("LidSound"),
          Location=d.op("Add_VectorVector", A=d.pure("Actor:K2_GetActorLocation", target=p["Hit"]), B="0,0,50"))
    d.run(me + "RubbishGoal")  # (#2898: the task's goal when the bag held something)
    d.run(me + "SaveWaste")
    d.ret(Used=True, Gone=True)
    refuse(merge(d, [not_bag, spent], 2900), me, d.get("TextOnlyBags"))
    r = d.fork(wrong, 3100)
    named = r.pure(S + "Concat_StrStr", A=at(r, "BagNames", r.get("Kind")), B=" → ")
    refuse(r, me, r.pure(S + "Concat_StrStr", A=named, B=at(r, "Labels", r.get("Kind"))))
    refuse(d.fork(empty, 3300), me, d.get("TextDropInfo"))
    merge(d, [no_drop, unready], 3500).ret(Used=False, Gone=False)


def rustle(g, at_actor):
    g.set("Rustles", g.op("Add_IntInt", A=g.get("Rustles"), B=1))
    g.run(G + "PlaySoundAtLocation", Sound=g.get("RustleSound"), Location=g.pure("Actor:K2_GetActorLocation", target=at_actor))


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def clean_up(bp, me):
    """#2837: CleanUp(Everything): the chat's cleaning codes (src/cheatclean.js cleanHome): every bin empty with a bag
    in it, and the tied bags gone (a bag in the hand goes home first; HideSpentBags hides it). Saved."""
    g, _ = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(g.get("Loaded"))
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    no_hand = g.branch(valid(g, hand))
    typed = pp.cast_component(g, hand, HAND_PATH)
    for k in range(len(BAG_SLOTS)):
        other = g.branch(g.op("BooleanAND", A=g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, typed), B=at(g, "Bags", k)),
                              B=g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, typed), B=0)))  # (#2898: not a pocketed one)
        held = g.get("Held", HAND, typed)
        g.run(HAND + ":Release", typed, Location=g.item(g.get("HomeLocation", HAND, typed), held),
              Rotation=g.item(g.get("HomeRotation", HAND, typed), held), Returned=True)
        g = merge(g, [g.exec, other], 300 * (k + 1))
    g = merge(g, [g.exec, no_hand], 300 * (len(BAG_SLOTS) + 1))
    for k in range(len(SORTS)):
        put(g, "Amount", k, 0.0)
        put(g, "NoBag", k, False)
        for j in range(len(SORTS)):
            put(g, "Parts", k * 3 + j, 0.0)
    for k in range(len(BAG_SLOTS)):
        # (#2898: a bag in a pocket stays a bag there: emptying it would leave a hidden nothing in the hand's place)
        pocket = g.branch(g.op("Not_PreBool", A=g.pure(me + "InPocket", result="Yes", Bag=at(g, "Bags", k))))
        put(g, "BagAmount", k, 0.0)
        for j in range(len(SORTS)):
            put(g, "BagParts", k * 3 + j, 0.0)
        g = merge(g, [g.exec, pocket], 300 * (len(BAG_SLOTS) + k + 2))
    g.run(me + "ShowBins")
    g.run(me + "HideSpentBags")
    g.run(me + "SaveWaste")


def build_shared_bins(bp, me):
    # The complete launcher snapshot selects which bins to display from the room.
    # Local amounts, bags and saves remain the authority for bins without a room record.
    g, p = pp.function(bp, "ApplySharedBins", [("Packet", pp.STRING)])
    g.branch(g.op("Not_PreBool", A=string_eq(g, p["Packet"], g.get("SharedBinPacket"))))
    g.set("SharedBinPacket", p["Packet"])
    for kind in range(len(SORTS)):
        put(g, "SharedBinActive", kind, False)
        put(g, "SharedBagVersion", kind, "")
        put(g, "SharedBinActionVersion", kind, "")
    clean_packet = g.pure(S + "Replace", SourceString=p["Packet"], From="\r", To="")
    rows = local_value(g, "Rows", pp.array(pp.STRING), split(g, clean_packet, "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "Fields", pp.array(pp.STRING), split(g, row, "\t"))
    count = g.pure(A + "Array_Length", TargetArray=fields)
    g.branch(g.op("GreaterEqual_IntInt", A=count, B=3))
    index = local_value(g, "Index", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.item(fields, 1)))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=index, B=0), g.op("Less_IntInt", A=index, B=len(SORTS))))
    kind = g.item(fields, 0)
    bin_row = g.branch(string_eq(g, kind, "waste"))
    v = g.fork(bin_row, 750)
    not_nb_row = v.branch(both(v, string_eq(v, kind, "waste-newbag"), v.op("EqualEqual_IntInt", A=count, B=3)))
    put(v, "SharedBagVersion", index, v.item(fields, 2))
    vb = v.fork(not_nb_row, 950)
    vb.branch(both(vb, string_eq(vb, kind, "waste-bin"), vb.op("EqualEqual_IntInt", A=count, B=3)))
    put(vb, "SharedBinActionVersion", index, vb.item(fields, 2))
    g.branch(g.op("EqualEqual_IntInt", A=count, B=4))
    put(g, "SharedBinActive", index, True)
    put(g, "SharedBinNoBag", index, string_eq(g, g.item(fields, 2), "1"))
    put(g, "SharedBinAmount", index, g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 3)))
    done_bins = g.fork(done, 1150)
    done_bins.run(me + "ShowBins")
    done_bins.run(me + "ApplySharedBags", Packet=p["Packet"])

    g, _ = pp.function(bp, "SyncSharedBins")
    g.branch(g.get("Loaded"))
    g.run(me + "CheckSharedMoveTimeout")
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(valid(g, pawn))
    network = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    no_network = g.branch(valid(g, network))
    transport = pp.cast_component(g, network, NET_PATH)
    session = g.get("SessionPath", NET, transport)
    same_session = g.branch(g.pure(S + "NotEqual_StrStr", A=session, B=g.get("SharedBinSession")))
    g.set("SharedBinSession", session)
    g.run(me + "ApplySharedBins", Packet="")
    g = merge(g, [g.exec, same_session], 400)
    # Explicit offline mode or launcher disposal ends the mirror. During a socket
    # reconnect the file remains, but the welcome can arrive before the item pages.
    peers_file = g.pure(S + "Concat_StrStr", A=session, B="/peers.csv")
    no_snapshot = g.branch(both(g, g.pure(S + "NotEqual_StrStr", A=session, B=""),
                                g.op("Not_PreBool", A=g.get("Away", NET, transport)),
                                g.pure("BlueprintPathsLibrary:FileExists", InPath=peers_file)))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=ROOM)
    no_component = g.branch(valid(g, found))
    room = pp.cast_component(g, found, ROOM_PATH)
    packet = g.get("Previous", ROOM, room)
    g.branch(both(g, g.get("Joined", ROOM, room),
                  g.pure(S + "Contains", SearchIn=packet, Substring="\nwaste-ready\t1", bUseCase=True)))
    g.run(me + "ApplySharedBins", Packet=packet)
    merge(g, [no_pawn, no_network, no_snapshot, no_component], 900).run(me + "ApplySharedBins", Packet="")

    g, p = pp.function(bp, "UseSharedBin", [("Held", ACTOR), ("HasHeld", pp.BOOL)], [("Used", pp.BOOL)])
    not_pending = g.branch(g.get("SharedMovePending"))
    g.run(me + "Refuse", Text="Väntar på det delade kärlet")
    g.ret(Used=True)
    g = g.fork(not_pending, 250)
    free = g.branch(p["HasHeld"])
    # Held item at a shared bin: refuse vacuum (handled in #2900), validate waste kind / bag / strict sorting / capacity,
    # then send tagged shared ws request and wait for room ok before releasing the held item.
    not_vac = g.branch(g.op("Not_PreBool", A=g.pure(me + "VacuumIn", result="Yes", Held=p["Held"])))
    v = g.fork(not_vac, 420)
    v.run(me + "Refuse", Text="Det delade kärlet ändras i webbspelet")
    v.ret(Used=True)
    g.set("Kind", pp.out(g.run(me + "KindOf", Thing=p["Held"]), "WasteKind"))
    not_waste = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Kind"), B=0))
    bagless = g.branch(g.op("Not_PreBool", A=at(g, "SharedBinNoBag", g.get("Bin"))))
    wrong = g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("Strict")),
                          B=g.op("EqualEqual_IntInt", A=g.get("Kind"), B=g.get("Bin"))))
    more = g.op("Add_DoubleDouble", A=at(g, "SharedBinAmount", g.get("Bin")), B=at(g, "Volumes", g.get("Kind")))
    full = g.branch(g.op("LessEqual_DoubleDouble", A=more,
                         B=g.op("Add_DoubleDouble", A=at(g, "Capacity", g.get("Bin")), B=1e-6)))
    kind_extra = g.pure(S + "Concat_StrStr", A="\t", B=g.pure(S + "Conv_IntToString", InInt=g.get("Kind")))
    g.run(me + "SendSharedBinAction", Action="sort", Verb="ws", BinIndex=g.get("Bin"),
          Version=at(g, "SharedBinActionVersion", g.get("Bin")), Extra=kind_extra, HeldActor=p["Held"])
    g.ret(Used=True)
    nw = g.fork(not_waste, 580)
    nw.run(me + "Refuse", Text=nw.get("TextNotWaste"))
    nw.ret(Used=True)
    nb_err = g.fork(bagless, 720)
    nb_err.run(me + "Refuse", Text=nb_err.get("TextNoBag"))
    nb_err.ret(Used=True)
    wr = g.fork(wrong, 860)
    name = wr.pure(me + "NameOf", result="Name", Thing=p["Held"])
    named = wr.pure(S + "Concat_StrStr",
                    A=wr.pure(S + "ToUpper", SourceString=wr.pure(S + "GetSubstring", SourceString=name, StartIndex=0, Length=1)),
                    B=wr.pure(S + "RightChop", SourceString=name, Count=1))
    wr.run(me + "Refuse", Text=wr.pure(S + "Concat_StrStr", A=named,
                                       B=wr.pure(S + "Concat_StrStr", A=" → ", B=at(wr, "Labels", wr.get("Kind")))))
    wr.ret(Used=True)
    fl = g.fork(full, 1020)
    fl.run(me + "Refuse", Text=at(fl, "FullTexts", fl.get("Bin")))
    fl.ret(Used=True)
    # Free hand at a shared bin: bagless -> new bag (wb), non-empty bagged -> tie bag (wt), empty bagged -> unused.
    e = g.fork(free, 1200)
    has_bag = e.branch(at(e, "SharedBinNoBag", e.get("Bin")))
    e.run(me + "SendSharedBinAction", Action="newbag", Verb="wb", BinIndex=e.get("Bin"),
          Version=at(e, "SharedBagVersion", e.get("Bin")), Extra="", HeldActor=p["Held"])
    e.ret(Used=True)
    hb = e.fork(has_bag, 1380)
    empty_bin = hb.branch(hb.op("Greater_DoubleDouble", A=at(hb, "SharedBinAmount", hb.get("Bin")), B=0))
    hb.run(me + "SendSharedBinAction", Action="tie", Verb="wt", BinIndex=hb.get("Bin"),
           Version=at(hb, "SharedBinActionVersion", hb.get("Bin")), Extra="", HeldActor=p["Held"])
    hb.ret(Used=True)
    hb.fork(empty_bin, 1560).ret(Used=False)


def build_blueprint(spec):
    # #3334: of the shared modules only the parts this builder uses
    signature = source_parts.signature((Path(__file__), Path(__file__).with_name("waste_audio.py"), Path(__file__).with_name("waste_shared_bags.py")),
                                       (Path(__file__).with_name("build_network_peers.py"), Path(__file__).with_name("say_hud.py"), Path(pp.__file__)))
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and source_parts.matches(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature) and "--force" not in sys.argv:
        return bp.generated_class()
    if "--check" in sys.argv:
        raise RuntimeError(f"{PATH} is not built from this builder ({signature[:16]})")
    versioned_guard.require_writable(PATH, Path(__file__).name, bp and pp.ASSETS.get_metadata_tag(bp, STAMP), signature)
    if not u.load_class(None, HAND):
        raise RuntimeError("Build the hand first (build_hand.py): the tied bag is handed to it")
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    build_functions(bp, me, spec)
    clean_up(bp, me)  # #2837
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Setup", Time=0.25, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="SyncSharedBins", Time=0.2, bLooping=True)
    pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 400)
    g.run(me + "HideSpentBags")
    g.run(me + "SwingLids")  # #2898
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name, value in {"Bin": -1, "Kind": -1, "Found": -1, "QuietSeen": -1, "Place": -1}.items():
        defaults.set_editor_property(name, value)
    for name, value in (("SharedBinActive", False), ("SharedBinAmount", 0.0), ("SharedBinNoBag", False),
                        ("SharedBagVersion", ""), ("SharedBinActionVersion", "")):
        defaults.set_editor_property(name, [value] * len(SORTS))
    bag_materials = [colour_material("Bag" + row["sort"].title(), row["bag"]) for row in spec["bins"]]
    waste_shared_bags.defaults(defaults, spec, bag_materials, rotator)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def colour_material(name, hex_colour, opacity=1.0):
    """A plain lit colour (sRGB hex from the export), made once."""
    path = f"{FOLDER}/M_LundenWaste{name}"
    if pp.ASSETS.does_asset_exist(path):
        return pp.ASSETS.load_asset(path)
    folder, asset = path.rsplit("/", 1)
    material = u.AssetToolsHelpers.get_asset_tools().create_asset(asset, folder, u.Material, u.MaterialFactoryNew())
    srgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    edit = u.MaterialEditingLibrary
    node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -320, 0)
    node.set_editor_property("constant", u.LinearColor(*linear, 1))
    edit.connect_material_property(node, "", u.MaterialProperty.MP_BASE_COLOR)
    rough = edit.create_material_expression(material, u.MaterialExpressionConstant, -320, 160)
    rough.set_editor_property("r", 0.6)
    edit.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    edit.recompile_material(material)
    pp.ASSETS.save_loaded_asset(material, only_if_is_dirty=False)
    return material


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def shape(actors, label, asset, material, centre, rotation, size_cm, collide=False):
    obj = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre), rotation)
    obj.set_actor_label(label)
    comp = obj.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(u.load_asset(f"/Engine/BasicShapes/{asset}.{asset}"))
    comp.set_material(0, material)
    if collide:
        comp.set_collision_profile_name("BlockAll")
    else:
        comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("cast_shadow", collide)
    obj.set_actor_scale3d(u.Vector(*[s / 100 for s in size_cm]))
    return obj


def build_level(cls, spec):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    world = maps.new_blank_map(False)
    if not world or not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not make " + LEVEL)
    world = maps.load_map(LEVEL)
    waste = actors.spawn_actor_from_class(cls, u.Vector(*spec["bins"][2]["base"]))
    waste.set_actor_label("L1007 waste")
    waste.tags = [u.Name("lunden:waste")]
    boxes, rims, heaps, bags, necks, bag_boxes, drops, hinges, hinge_turns = [], [], [], [], [], [], [], [], []
    for row in spec["bins"]:
        sort, (bx, by, bz), (w, d, h) = row["sort"], row["base"], row["sizeCm"]
        turn = rotator(row["axes"])
        rims.append(shape(actors, f"Waste {sort} bag rim", "Cube", colour_material("Bag" + sort.title(), row["bag"]),
                          (bx, by, bz + 0.985 * h), turn, (1.02 * w, 1.02 * d, 0.04 * h)))
        heaps.append(shape(actors, f"Waste {sort} heap", "Cube", colour_material("Heap" + sort.title(), row["heap"]),
                           (bx, by, bz + 0.01 * h), turn, (0.9 * w, 0.9 * d, 0.1)))
        heaps[-1].set_actor_hidden_in_game(True)
        boxes.append(visibility_pick(actors, waste, f"Waste {sort} bin", "waste:bin:" + sort,
                                     (bx, by, bz + 0.88 * h), (w / 2, d / 2, max(2.0, 0.15 * h))))
    # The bag actors are hidden in their home bins until a tying action uses a free slot.
    bag = spec["bag"]
    for index, bag_key in BAG_SLOTS:
        row = spec["bins"][index]
        sort, (bx, by, bz), (_, _, h) = row["sort"], row["base"], row["sizeCm"]
        turn = rotator(row["axes"])
        body = shape(actors, f"Waste {bag_key} bag", "Sphere", colour_material("Bag" + sort.title(), row["bag"]),
                     (bx, by, bz + h / 2), turn, bag["bodyCm"])
        body.tags = [u.Name(BAG_ID + bag_key)]
        neck = shape(actors, f"Waste {bag_key} bag neck", "Cylinder", colour_material("Bag" + sort.title(), row["bag"]),
                     (bx, by, bz + h / 2 + bag["neckCm"]), turn, (7, 7, 6))
        attach(neck, body)
        for piece in (body, neck):
            piece.set_actor_hidden_in_game(True)
        pick = visibility_pick(actors, body, f"Waste {bag_key} bag grab", "carry:" + BAG_ID + bag_key, (bx, by, bz + h / 2 + 3),
                               bag["pickHalfCm"])
        pick.set_actor_enable_collision(False)
        bags.append(body)
        necks.append(neck)
        bag_boxes.append(pick)
    grey = colour_material("Container", "#55585b")
    for row in spec["containers"]:
        sort, (bx, by, bz), (w, d, h) = row["sort"], row["base"], row["sizeCm"]
        turn = rotator(row["axes"])
        shape(actors, f"Waste drop-off {sort}", "Cube", grey, (bx, by, bz + (h - 7) / 2), turn, (w, d, h - 7), collide=True)
        lid = shape(actors, f"Waste drop-off {sort} lid", "Cube", colour_material("Lid" + sort.title(), row["lid"]),
                    (bx, by, bz + h - 4.2), turn, (w + 6, d + 6, 5.5), collide=True)
        # #2898: the lid's hinge at its back edge (waste.js: the lid group at (0, h - 0.07, -d / 2)), an empty movable actor
        back = [bx - row["axes"]["y"][0] * d / 2, by - row["axes"]["y"][1] * d / 2, bz - row["axes"]["y"][2] * d / 2 + h - 7]
        hinge = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*back), turn)
        hinge.set_actor_label(f"Waste drop-off {sort} lid hinge")
        hinge.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        hinge.static_mesh_component.set_collision_profile_name("NoCollision")
        attach(lid, hinge)
        hinges.append(hinge)
        hinge_turns.append(turn)
        drops.append(visibility_pick(actors, waste, f"Waste drop-off {sort} use", "waste:dropoff:" + sort,
                                     (bx, by, bz + h / 2), (w / 2 + 4, d / 2 + 4, h / 2 + 2)))
    t = spec["texts"]
    values = {
        "BinBoxes": boxes, "Rims": rims, "Heaps": heaps, "Bags": bags, "Necks": necks, "BagBoxes": bag_boxes, "DropBoxes": drops,
        "Hinges": hinges, "HingeTurns": hinge_turns, "LidT": [0.0] * 3,
        "Amount": [0.0] * 3, "NoBag": [False] * 3, "Parts": [0.0] * 9,
        "BagAmount": [0.0] * len(BAG_SLOTS), "BagParts": [0.0] * (len(SORTS) * len(BAG_SLOTS)),
        "BagSorts": [index for index, _ in BAG_SLOTS],
        "Capacity": [float(b["capacity"]) for b in spec["bins"]], "FullTexts": [b["fullText"] for b in spec["bins"]],
        "Labels": [b["label"] for b in spec["bins"]], "Volumes": [float(spec["volumes"][s]) for s in SORTS],
        "BagNames": [n[0].upper() + n[1:] for n in spec["bag"]["names"]], "Strict": bool(spec["strictSorting"]),
        "TextNotWaste": t["notWaste"], "TextNoBag": t["noBag"], "TextOnlyBags": t["onlyBags"], "TextDropInfo": t["dropInfo"],
        "TextBagOut": t["bagOut"], **{effect + "Sound": sound for effect, sound in waste_audio.build(PROJECT).items()},
    }
    for name, value in values.items():
        waste.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def read_spec(path):
    spec = json.loads(path.read_text(encoding="utf-8"))["interaction"]["waste"]
    if [b["sort"] for b in spec["bins"]] != list(SORTS) or [c["sort"] for c in spec["containers"]] != list(SORTS):
        raise RuntimeError("interaction.waste must list the bins and containers food, package, rest")
    return spec


def carry_items(m):
    """The tied bag slots as carry items for build_hand.py (interaction.waste.bag). Pocketable as the web's bag (#2898):
    the waste actor hides a bag only while it is empty and leaves a pocketed one hidden (InPocket)."""
    spec = (m["interaction"].get("waste") or {})
    if not spec:
        return []
    bag, identity = spec["bag"], {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
    return [{"id": BAG_ID + bag_key, "held": {k: v for k, v in bag["held"].items() if k != "hand"}, "pocketable": True,
             "grab": {"half": bag["pickHalfCm"]}, "icon": "\U0001F5D1️", "hand": bag["held"].get("hand"),
             "rest": {"lift": 0, "axes": identity}} for _, bag_key in BAG_SLOTS]


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    spec = read_spec(Path(paths[0]) if paths else PROJECT / "Import/measurements.json")
    cls = build_blueprint(spec)
    level = PROJECT / "Content/Lunden/Generated/Kitchen/Level_l1007_waste.umap"
    stamp = level.with_name("build-stamp-waste.json")
    inputs = {"blueprint": pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP),
              "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    current = stamp.is_file() and level.is_file() and json.loads(stamp.read_text(encoding="utf-8")).get("inputs") == inputs \
        and json.loads(stamp.read_text(encoding="utf-8")).get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not current:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_WASTE_CHECK_OK")
        return
    if current and "--force" not in argv:
        u.log("LUNDEN_WASTE_BUILD_OK (unchanged)")
        return
    build_level(cls, spec)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_WASTE_BUILD_OK bins=3 containers=3")


if __name__ == "__main__":
    main(sys.argv[1:])
