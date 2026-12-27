"""Build the grill sausages and hot-dog buns (#2873; src/sausages.js, src/sausagemodels.js, src/cooking.js dispense / addTopping /
eat, src/config.js SAUSAGE).

    run-python.ps1 tools/unreal-engine/python/build_sausages.py [<measurements.json>] [--force | --check]

measurements.json interaction.sausages (export-sausages.js) carries SAUSAGE.pack sausages waiting at the sausage pack's home in
the fridge, SAUSAGE.buns buns at the bun bag's home in the pantry (each with the grilled sausage that lies in its split), their
held poses and grab boxes, the sausage spots on each kettle's grate, the fridge's and the pantry's boxes, the grilling times,
colours, bites and the web's texts. This builder copies the imported l1007-sausages level to
Generated/Kitchen/Level_l1007_sausages and gives it one BP_LundenSausages actor:

- E with an empty hand on the sausage pack put down outside the fridge takes one sausage into the hand (dispense; the web opens
  the pack first, Unreal treats a pack outside the fridge as open, as the egg carton); the bun bag outside the pantry gives a
  bun the same way. Empty: "Korvpaketet är tomt" / "Korvbrödspåsen är tom".
- A sausage in the hand, E on a kettle grill (its E box, bowl or lid, or a sausage already on its grate) lays it on the next
  free spot of that grate (src/sausages.js: four spots across the bars, clear of the chicken's middle); a full grate says
  "Det får inte plats fler korvar på grillen", the whole chicken on it "Kycklingen tar upp grillen". The chicken refuses a grate
  with sausages (BP_LundenOven, through BP_LundenGrill.Food).
- On the grate it grills only while that kettle burns (cookRate('sausage', 'grill')), pale pink -> browned at SAUSAGE.seconds
  -> charred towards burnAt + seconds (sausagemodels.js sausageColor). It rides a rearranged patio kettle. E with an empty
  hand takes it off.
- A grilled sausage in the hand, E on a bun put down: into the bun's split (addTopping: "Grilla korven först" while raw, "Det
  ligger redan en korv i brödet"); the sausage leaves the hand and the bun shows it.
- E with a sausage or a bun in the hand and no place in view takes a bite (eat: a raw sausage says "Grilla korven först"):
  three for a sausage, four for a bun or a hot dog; the last eats it up. Each bite makes it shorter (src/sausagemodels.js show).
Save (KitchenValues, the web saves the life items with their place and cooking): l1007.sausages.s<i>.state (0 in the pack,
1 out, 2 on a grate, 3 in a bun, 4 eaten), .cook, .bites, .grill (1 the courtyard's, 2 the patio's), .spot; b<j>.state (0 in
the bag, 1 out, 2 eaten), .sausage (the sausage in it + 1), .bites; .hotdogs. The hand's own save keeps the places.
Build after build_grill.py and build_oven.py, before build_hand.py. #2873: a sausage grilling on a burning kettle sizzles at its
grate every 0.9 s (grill_food_effects.py).
#2341: the pack and the bag are opened by the first E on them ("öppna korvpaketet", saved .PackOpen / .BagOpen), show as many
sausages / buns as are left in them (ShowCounts, the meshes' visibility), and an eaten hot dog counts `hotdogs` (BPC_LundenStats:
"Korv med bröd!" and its points).
#3156: a sausage in the hand, E on the frying pan (or the hob) with the pan on the hob and nothing in it, goes into the pan
(src/eggs.js fryingPan store; "Ställ stekpannan på hällen först" / "Stekpannan är upptagen"), rides it and fries while the
hob is on (cookRate('sausage', 'pan'), sizzling every 0.8 s); E with an empty hand on the pan takes it out. SState 5, saved.
#2341 (the microwave and the food sounds):
- A sausage in the hand, E on a plate: onto the plate's middle (src/life.js putOn; SState 8, .plate), riding it (into the
  microwave and round on its turntable); the plate is used. E with an empty hand takes it off; a bite of a sausage taken from
  a plate leaves that plate dirty (src/cooking.js eat, #383).
- A grilled sausage on a plate on the running microwave's turntable (BP_LundenMicrowave.Live) gathers heat as the egg and
  the frozen meals (src/microwave.js heatOne: MICROWAVE.clock display seconds per second, a 'microwaved' at warm, hot and
  burn, saved as .heat); from burn its cooking time is at least SAUSAGE.burnAt (cookBurn). The names ("(varm)") are not shown.
- Sounds (src/life.js open: sfx.click; src/cooking.js dispense: sfx.rustle, eat: sfx.chew(where, 0.7); src/cookstores.js
  update: sfx.sizzle at the basket every 1.1 s while the running air fryer cooks a sausage). The click, the chew and the
  sizzle are the hob's baked waves (hob_audio.py), the rustle the waste's (waste_audio.py).
#2341 (closing again, src/life.js close "stänga korvpaketet", a row of the web's choice menu; Unreal's E has no menu): the right
mouse button (the pad's LT) with an empty hand aimed at the opened pack or bag closes it again with a click ("Du stänger
korvpaketet"), on a closed one it opens it as the first E does (PackKeys, each tick). The notice of an opening names the key
("· högerklick: stäng", "· LT: stäng" while the pad was used last). The web has no way to put a sausage back into its pack,
and no smoke from a sausage in the air fryer.
#2341 (the shared room, SharedLife.cs): the sausages out of the pack, the pack's and the bag's counts and the buns out of the
bag with the sausage in them (the web's hotdogBun instances, a sausage in one is its part) follow the room's rows; a bun the
room lays on a plate lies in its middle (BunPlate, not riding it), one on the cutting board on its spot (BunBoard).
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import shared_mouth  # noqa: E402
import say_hud  # noqa: E402
import source_parts  # noqa: E402  #3334
import tracked_assets  # noqa: E402
import grill_food_effects  # noqa: E402  #2873: the sizzle on a burning grill
import pad_input  # noqa: E402  #2341: the right mouse button / the pad's LT closes the pack again
from build_pilot_doors import attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_stats import count_function  # noqa: E402  #2876
from build_network import join as join_text  # noqa: E402  #2341: the shared room's sausages
from build_network_peers import local_value, split as split_text, string_eq  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenSausages"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_sausages"
GRILL = "/Game/Lunden/Outdoor/BP_LundenGrill"
HOB = "/Game/Lunden/Kitchen/BP_LundenHob"
MICROWAVE = "/Game/Lunden/Kitchen/BP_LundenMicrowave"  # #2341: its turntable warms a plate (build_microwave.py, built before this)
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")  # #2341: a plate used / dirty (as build_frozen_meals.py)
VISIBILITY = "/Game/Lunden/Generated/Interaction/BFL_LundenCurtainLighting"  # build_curtains.py IsLampVisible (an actor shown)
RUSTLE = "/Game/Lunden/Generated/Kitchen/Audio/SW_LundenWasteRustle"  # #2341: sfx.rustle (waste_audio.py, build_waste.py)  # #3156: the frying pan on the hob (build_hob.py, built before this)
OVEN = "/Game/Lunden/Kitchen/BP_LundenOven"  # #3156: its tick tells the hob the pan is busy (build_oven.py SausageInPan)
ROOM_PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"  # #2341: the shared room's table and commands
ROOM = pp.class_path(ROOM_PATH)
HAND = "/Game/Lunden/Player/BPC_LundenHand"  # #2341: PackKeys reads its empty hand and its view ray (Look)
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
KL, AL, K = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic)
KEY = "l1007.sausages."
LIFT_CM = 8.0  # a sausage / bun taken out of its pack appears this far over it before the hand takes it (as the egg)
SAVE_EVERY = 5.0  # s: grilling is checkpointed this often (*guess*, as the grill's burn time)
IN_PAN = 5  # SState (#3156): in the frying pan (src/eggs.js fryingPan store: it takes a sausage too, #1640)
SIZZLE_EVERY = 0.8  # s: src/eggs.js update, sfx.sizzle at the pan every 0.8 s while what lies in it fries
ON_TRAY, IN_BASKET = 6, 7  # SState (#2341): on the oven tray / in the air fryer's basket (src/cookstores.js)
ON_PLATE = 8  # SState (#2341): on a plate's middle (src/life.js putOn)
BOARD_CONTRACT = json.loads((Path(__file__).resolve().parents[1] / "sandwich-contract.json").read_text(encoding="utf-8"))
BOARD_SPOTS = len(BOARD_CONTRACT["board"]["spots"])  # #2341: ITEMS.board.carrier.slots (src/lifemodels.js board anchors)
BOARD_LIFT_CM = 0.3  # #2341: a bun's bottom over the board's top face (build_sandwich.py LIFT_CM)
PLATE_LIFT = 0.7  # cm: src/lifemodels.js plate anchors[0] (the middle spot over the plate's foot, as build_hob.py)
PLATE_AIM = 7.0  # cm: an empty hand aimed this close to a sausage on a plate takes it, not the plate (as build_frozen_meals.py)
ON_TURNTABLE = 4.0  # cm: a plate this close to the turntable's spot stands in the microwave (build_microwave.py)
FRYER_SIZZLE = 1.1  # s: src/cookstores.js update, sfx.sizzle at the air fryer's basket while it cooks a sausage
CHEW_K = 0.7  # src/cooking.js eat: sfx.chew(where, 0.7)
SPOT_AIM = 6.0  # cm: an empty hand this close to a sausage on the tray takes it, not the tray (as BP_LundenOven FOOD_AIM)
# #2341: src/cookstores.js add (fullText, shutText) and src/main.js vesselBusy
STORE_TEXTS = {"TextNoTray": "Lägg maten på ugnsplåten", "TextOvenShut": "Öppna ugnen först",
               "TextTrayFull": "Det får inte plats mer i ugnsplåten", "TextBasketFull": "Det får inte plats mer i korgen i airfryern",
               "TextTrayFish": "Det ligger redan fiskpinnar på ugnsplåten", "TextTrayChicken": "Det ligger redan kycklingen på ugnsplåten",
               "TextTrayFries": "Det ligger redan pommes frites på ugnsplåten", "TextBasketFish": "Korgen har fiskpinnar",
               "TextBasketFries": "Korgen har pommes frites",
               "TextTrayCatch": "Det ligger redan en fisk på ugnsplåten", "TextBasketCatch": "Korgen har en fisk"}
PAN_TEXTS = {"panOff": "Ställ stekpannan på hällen först", "panBusy": "Stekpannan är upptagen"}  # src/eggs.js fryingPan refuse
FUNCTIONS = ("Refuse", "FindFixtures", "Held", "Inside", "GrillOf", "GrillIndex", "SpotRel", "FreeSpot", "AimedGrill", "BunAt",
             "SausageOf", "BunOf", "FirstIn", "Ride", "InPan", "FreeSlot", "Lying", "SaveSausages", "FitPlates", "RestoreSausages", "UseSausages", "EatSausages",
             "TickSausages", "CountStat", "ShowCounts", "PlateActor", "SoilPlate", "Sound",
             "SausageReport", "ShareSausages", "ApplySharedSausages", "SyncSharedSausages", "PackKeys", pad_input.FUNCTION)
# #2341: src/life.js open ("öppna korvpaketet"): the pack is opened before anything comes out of it (our notice; one E)
OPEN_TEXTS = {"TextOpenPack": "Du öppnar korvpaketet", "TextOpenBag": "Du öppnar korvbrödspåsen",
              # #2341: src/life.js close ("stänga korvpaketet"); our notice
              "TextClosePack": "Du stänger korvpaketet", "TextCloseBag": "Du stänger korvbrödspåsen"}
CLOSE_HINT = (" · högerklick: stäng", " · LT: stäng")  # #2341: the opening notice names the key (pad_input.words)
TEXTS = ("packEmpty", "bagEmpty", "cook", "full", "chicken", "oneSausage")


def grill_class():
    cls = u.load_class(None, pp.class_path(GRILL))
    if not cls:
        raise RuntimeError("Build BP_LundenGrill (build_grill.py) before the sausages")
    return cls


def hob_class():
    cls = u.load_class(None, pp.class_path(HOB))
    if not cls:
        raise RuntimeError("Build BP_LundenHob (build_hob.py) before the sausages")
    return cls


def microwave_class():
    cls = u.load_class(None, pp.class_path(MICROWAVE))
    if not cls:
        raise RuntimeError("Build BP_LundenMicrowave (build_microwave.py) before the sausages")
    return cls


def oven_class():
    cls = u.load_class(None, pp.class_path(OVEN))
    if not cls:
        raise RuntimeError("Build BP_LundenOven (build_oven.py) before the sausages")
    return cls


def variables(grill):
    typed = pp.BP.get_object_reference_type(grill)
    return {
        "Sausages": pp.array(ACTOR), "SBoxes": pp.array(ACTOR), "SParts": pp.array(ACTOR), "SMids": pp.array(MID),
        "SState": pp.array(pp.INT), "SCook": pp.array(pp.REAL), "SBites": pp.array(pp.INT), "SGrill": pp.array(pp.INT),
        "SSpot": pp.array(pp.INT),
        "Buns": pp.array(ACTOR), "BunBoxes": pp.array(ACTOR), "BunParts": pp.array(ACTOR), "BunPartOf": pp.array(pp.INT),
        "BunLinks": pp.array(ACTOR), "LinkMids": pp.array(MID), "BunState": pp.array(pp.INT), "BunSausage": pp.array(pp.INT),
        "BunBites": pp.array(pp.INT),
        "Grills": pp.array(typed), "Spots1": pp.array(pp.VEC), "Spots2": pp.array(pp.VEC), "SpotYaw": pp.REAL,
        "PackTag": pp.NAME, "BagTag": pp.NAME, "PackBox": ACTOR, "BagBox": ACTOR, "Pack": ACTOR, "Bag": ACTOR,
        "FridgeMin": pp.VEC, "FridgeMax": pp.VEC, "PantryMin": pp.VEC, "PantryMax": pp.VEC,
        "Seconds": pp.REAL, "BurnAt": pp.REAL, "Rate": pp.REAL, "Raw": COLOR, "Grilled": COLOR, "Burnt": COLOR,
        "SausageBites": pp.INT, "BunBitesMax": pp.INT, "Texts": pp.array(pp.STRING),
        "Food1": pp.INT, "Food2": pp.INT, "Busy": pp.BOOL, "Hotdogs": pp.INT, "LastRefusal": pp.STRING,
        # #2341: the pack and the bag opened, their links / buns still in them (actors of the stored things' meshes)
        "PackOpen": pp.BOOL, "BagOpen": pp.BOOL, "PackLinkTags": pp.array(pp.NAME), "BagLinkTags": pp.array(pp.NAME),
        "PackLinks": pp.array(ACTOR), "BagLinks": pp.array(ACTOR), **{name: pp.STRING for name in OPEN_TEXTS},
        "Profile": pp.STRING, "Loaded": pp.BOOL, "NextSave": pp.REAL, "Cooking": pp.BOOL,
        # #3156: the hob (its pan) and the oven, a sausage lying / frying in the pan, the sizzle's clock and count
        "Hob": pp.BP.get_object_reference_type(hob_class()), "Oven": pp.BP.get_object_reference_type(oven_class()),
        "AnyInPan": pp.BOOL, "Frying": pp.BOOL, "PanSizzleT": pp.REAL, "PanSizzles": pp.INT,
        "TextPanOff": pp.STRING, "TextPanBusy": pp.STRING,
        # #2341: the oven tray's and the air fryer basket's two spots, their rates and the web's texts
        "TraySpots": pp.array(pp.VEC), "TraySpotRot": pp.ROT, "BasketSpots": pp.array(pp.VEC), "BasketYaw": pp.REAL,
        "OvenRate": pp.REAL, "FryerRate": pp.REAL, "AnyOnTray": pp.BOOL, "AnyInFryer": pp.BOOL,
        **{name: pp.STRING for name in STORE_TEXTS},
        # #2873: a sausage grills on a burning kettle (the last one seen), the grill sizzle's clock and count
        "SizzleGrill": typed, "GrillSizzling": pp.BOOL, "GrillSizzleT": pp.REAL, "GrillSizzles": pp.INT,
        # #2341: the plates (their grab boxes and dish ids), a sausage's plate (-1 none) and the plate it was taken from,
        # its microwave heat, the microwave, the heat before this frame and the 'microwaved' count
        "SPlate": pp.array(pp.INT), "SFrom": pp.array(pp.INT), "SHeat": pp.array(pp.REAL),
        "PlateTags": pp.array(pp.NAME), "PlateIds": pp.array(pp.STRING), "PlateBoxes": pp.array(ACTOR),
        "Microwave": pp.BP.get_object_reference_type(microwave_class()), "Was": pp.REAL, "Microwaved": pp.INT,
        # #2341: the sounds (counted for the tests, which run without sound) and the air fryer's sizzle clock
        "RustleSound": pp.BP.get_object_reference_type(u.SoundBase), "Rustles": pp.INT, "Chews": pp.INT, "Clicks": pp.INT,
        "FryerSizzling": pp.BOOL, "FryerSizzleT": pp.REAL, "FryerSizzles": pp.INT,
        # #2341: the shared room's sausages (unreal/Launcher/SharedLife.cs): its rows live, the rev shown, the report last sent,
        # the last command (tests), the last packet, scratch, and counts (rebuilt from the room, reports sent)
        "ShareLive": pp.BOOL, "ShareRevText": pp.STRING, "ShareSent": pp.STRING, "ShareCommand": pp.STRING, "SharePacket": pp.STRING,
        "ShareText": pp.STRING, "ShareRows": pp.array(pp.STRING), "ShareRevRow": pp.INT, "ShareOrder": pp.array(pp.INT),
        "ShareFree": pp.array(pp.INT), "ShareW": pp.INT, "ShareApplied": pp.INT, "ShareShared": pp.INT,
        # #2341: the buns in the shared room: the plate row a bun was laid on by the room (-1 none), the `bn` rows, the order
        "BunPlate": pp.array(pp.INT), "ShareBunRows": pp.array(pp.STRING), "ShareBunOrder": pp.array(pp.INT),
        # #2341: a bun the room laid on the cutting board: its spot (-1 none), the board's carry tag and spots (its frame)
        "BunBoard": pp.array(pp.INT), "BoardTag": pp.NAME, "BoardSpots": pp.array(pp.VEC),
    }


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def either(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanOR", A=first, B=other)
    return first


def same(g, a, b):
    return g.op("EqualEqual_ObjectObject", A=a, B=b)


def ieq(g, a, b):
    return g.op("EqualEqual_IntInt", A=a, B=b)


def parent(g, actor):
    return g.pure("Actor:GetAttachParentActor", target=actor)


def join(g, *pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def due(g, var, every=1.0):
    """#3318: continue at most once per `every` game seconds (sets `var`, the next allowed time); returns the skip pin.
    A fixture that never streams in (or was eaten, or removed) was searched for on every tick, a scan of the whole world."""
    now = g.pure("GameplayStatics:GetTimeSeconds")
    skip = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get(var)))
    g.set(var, g.op("Add_DoubleDouble", A=now, B=every))
    return skip


def put(g, array, index, value):
    g.run(AL + "Array_Set", TargetArray=g.get(array), Index=index, Item=value, bSizeToFit=False)


def text(g, name):
    return g.item(g.get("Texts"), TEXTS.index(name))


def key(g, prefix, index, field):
    return g.pure(KL + "Concat_StrStr", A=g.pure(KL + "Concat_StrStr", A=KEY + prefix, B=g.pure(KL + "Conv_IntToString", InInt=index)),
                  B="." + field)


def helpers(bp, me, grill):
    gp = grill.get_path_name()
    typed = pp.BP.get_object_reference_type(grill)

    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # (#2874: on the badge line, the web's life.say)

    # FindFixtures(): the pack and the bag (their grab boxes by tag, the things their parents), the two kettles and the
    # dynamic materials of the sausages and the buns' links, once. The tick asks again until all are there.
    g, _ = pp.function(bp, "FindFixtures")
    for var, tag, thing in (("PackBox", "PackTag", "Pack"), ("BagBox", "BagTag", "Bag")):
        found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get(tag))
        skip = g.branch(g.op("Greater_IntInt", A=g.pure(AL + "Array_Length", TargetArray=found), B=0))
        g.set(var, g.item(found, 0))
        g.set(thing, parent(g, g.get(var)))
        join(g, g.exec, skip)
    for links, tags in (("PackLinks", "PackLinkTags"), ("BagLinks", "BagLinkTags")):  # #2341 (ShowCounts)
        g.run(AL + "Array_Clear", TargetArray=g.get(links))
        tag, _, done = g.loop(g.get(tags))
        found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
        g.branch(g.op("Greater_IntInt", A=g.pure(AL + "Array_Length", TargetArray=found), B=0))
        g.run(AL + "Array_Add", TargetArray=g.get(links), NewItem=g.item(found, 0))
        g.exec = done
    g.run(AL + "Array_Clear", TargetArray=g.get("Grills"))
    found, _, done = g.loop(g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=pp.class_path(GRILL)))
    kettle = g.cast(found, ["CastToActor"], u.Actor.static_class(), grill)
    g.run(AL + "Array_Add", TargetArray=g.get("Grills"), NewItem=kettle)
    g.exec = done
    # #2341: the plates' grab boxes (one per PlateIds row, an unfound one None so the rows keep their places)
    g.run(AL + "Array_Clear", TargetArray=g.get("PlateBoxes"))
    tag, _, done = g.loop(g.get("PlateTags"))
    g.run(AL + "Array_Add", TargetArray=g.get("PlateBoxes"),
          NewItem=g.item(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag), 0))
    g.exec = done
    # #3156: the hob (the frying pan) and the oven; #2341: the microwave
    for var, path, cls in (("Hob", HOB, hob_class()), ("Oven", OVEN, oven_class()), ("Microwave", MICROWAVE, microwave_class())):
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(path))
        none = g.branch(valid(g, found))
        g.set(var, g.cast(found, ["CastToActor"], u.Actor.static_class(), cls))
        join(g, g.exec, none)
    g.branch(ieq(g, g.pure(AL + "Array_Length", TargetArray=g.get("SMids")), 0))
    for parts, mids in (("SParts", "SMids"), ("BunLinks", "LinkMids")):
        part, _, done = g.loop(g.get(parts))
        mesh = g.cast(part, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
        component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh)
        g.run(AL + "Array_Add", TargetArray=g.get(mids),
              NewItem=g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0))
        g.exec = done

    # Held(Thing): in the hand (attached to the camera)
    g, p = pp.function(bp, "Held", [("Thing", ACTOR)], [("Yes", pp.BOOL)])
    missing = g.branch(valid(g, p["Thing"]))
    g.ret(Yes=same(g, parent(g, p["Thing"]), g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)))
    g.fork(missing, 300).ret(Yes=False)

    # Inside(Location, Min, Max): within the store's box (the pack in the fridge, the bag in the pantry)
    g, p = pp.function(bp, "Inside", [("Location", pp.VEC), ("Min", pp.VEC), ("Max", pp.VEC)], [("Yes", pp.BOOL)], pure=True)
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Location"])
    lo = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Min"])
    hi = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Max"])
    g.ret(Yes=both(g, *[g.op("InRange_FloatFloat", Value=pp.out(at, k), Min=pp.out(lo, k), Max=pp.out(hi, k), InclusiveMin=True,
                                  InclusiveMax=True) for k in "XYZ"]))

    # GrillOf(Index) -> Grill: 1 the courtyard's (its saved grill), 2 the patio's; GrillIndex(Grill) -> Index
    g, p = pp.function(bp, "GrillOf", [("Index", pp.INT)], [("Grill", typed)])
    kettle, _, done = g.loop(g.get("Grills"))
    g.branch(both(g, g.op("Greater_IntInt", A=p["Index"], B=0),
                  g.op("EqualEqual_BoolBool", A=g.get("Saved", gp, kettle), B=ieq(g, p["Index"], 1))))
    g.ret(Grill=kettle)
    g.exec = done
    g.ret(Grill=None)
    g, p = pp.function(bp, "GrillIndex", [("Grill", typed)], [("Index", pp.INT)], pure=True)
    g.ret(Index=g.op("SelectInt", A=1, B=2, bPickA=g.get("Saved", gp, p["Grill"])))

    # SpotRel(Index, Spot) -> Location: the spot on that kettle's grate in its own frame
    g, p = pp.function(bp, "SpotRel", [("Index", pp.INT), ("Spot", pp.INT)], [("Location", pp.VEC)], pure=True)
    g.ret(Location=g.op("SelectVector", A=g.item(g.get("Spots1"), p["Spot"]), B=g.item(g.get("Spots2"), p["Spot"]),
                        bPickA=ieq(g, p["Index"], 1)))

    # FreeSpot(Index) -> Spot: the first spot of that grate no sausage lies on, or -1
    g, p = pp.function(bp, "FreeSpot", [("Index", pp.INT)], [("Spot", pp.INT)])
    spot, all_done = g.count(0, g.op("Subtract_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("Spots1")), B=1))
    g.set("Busy", False)
    state, i, done = g.loop(g.get("SState"))
    g.branch(both(g, ieq(g, state, 2), ieq(g, g.item(g.get("SGrill"), i), p["Index"]), ieq(g, g.item(g.get("SSpot"), i), spot)))
    g.set("Busy", True)
    g.exec = done
    g.branch(g.op("Not_PreBool", A=g.get("Busy")))
    g.ret(Spot=spot)
    g.exec = all_done
    g.ret(Spot=-1)

    # AimedGrill(Hit) -> Index: the kettle the view is on (its E box, bowl or lid: BP_LundenGrill.Owns), or one of the
    # sausages on its grate; 0 none
    g, p = pp.function(bp, "AimedGrill", [("Hit", ACTOR)], [("Index", pp.INT)])
    kettle, _, done = g.loop(g.get("Grills"))
    g.branch(g.pure(gp + ":Owns", target=kettle, result="Yes", Hit=p["Hit"]))
    g.ret(Index=g.pure(me + ":GrillIndex", result="Index", Grill=kettle))
    g.exec = done
    box, i, done = g.loop(g.get("SBoxes"))
    g.branch(both(g, same(g, box, p["Hit"]), ieq(g, g.item(g.get("SState"), i), 2)))
    g.ret(Index=g.item(g.get("SGrill"), i))
    g.exec = done
    g.ret(Index=0)

    # BunAt(Hit) -> Bun: a bun put down (out of the bag, not in the hand) whose box the view is on, or -1
    g, p = pp.function(bp, "BunAt", [("Hit", ACTOR)], [("Bun", pp.INT)])
    box, j, done = g.loop(g.get("BunBoxes"))
    g.branch(both(g, same(g, box, p["Hit"]), ieq(g, g.item(g.get("BunState"), j), 1)))
    g.ret(Bun=j)
    g.exec = done
    g.ret(Bun=-1)

    for name, things in (("SausageOf", "Sausages"), ("BunOf", "Buns")):
        g, p = pp.function(bp, name, [("Thing", ACTOR)], [("Index", pp.INT)])
        thing, i, done = g.loop(g.get(things))
        g.branch(both(g, valid(g, p["Thing"]), same(g, thing, p["Thing"])))
        g.ret(Index=i)
        g.exec = done
        g.ret(Index=-1)

    # FirstIn(Buns) -> Index: the first sausage (or bun) still in its pack (state 0), or -1
    g, p = pp.function(bp, "FirstIn", [("Buns", pp.BOOL)], [("Index", pp.INT)])
    pick = g.branch(p["Buns"])
    for h, states in ((g, "BunState"), (g.fork(pick, 400), "SState")):
        state, i, done = h.loop(h.get(states))
        h.branch(ieq(h, state, 0))
        h.ret(Index=i)
        h.exec = done
        h.ret(Index=-1)

    # Ride(Thing, Parent, Location, Rotation): lying on a kettle's grate, a child of it at its spot (as BP_LundenOven Ride)
    g, p = pp.function(bp, "Ride", [("Thing", ACTOR), ("Parent", ACTOR), ("Location", pp.VEC), ("Rotation", pp.ROT)])
    g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=p["Thing"])))
    other = g.branch(g.op("NotEqual_ObjectObject", A=parent(g, p["Thing"]), B=p["Parent"]))
    g.run("Actor:K2_AttachToActor", target=p["Thing"], ParentActor=p["Parent"], LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    join(g, g.exec, other)
    g.run("Actor:K2_SetActorRelativeLocation", target=p["Thing"], NewRelativeLocation=p["Location"], bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=p["Thing"], NewRelativeRotation=p["Rotation"], bSweep=False, bTeleport=True)

    # #2341: FreeSlot(State) -> Slot: the first of the two spots of the tray (the basket) no sausage lies on, or -1
    g, p = pp.function(bp, "FreeSlot", [("State", pp.INT)], [("Slot", pp.INT)])
    spot, all_done = g.count(0, 1)
    g.set("Busy", False)
    state, i, done = g.loop(g.get("SState"))
    g.branch(both(g, ieq(g, state, p["State"]), ieq(g, g.item(g.get("SSpot"), i), spot)))
    g.set("Busy", True)
    g.exec = done
    g.branch(g.op("Not_PreBool", A=g.get("Busy")))
    g.ret(Slot=spot)
    g.exec = all_done
    g.ret(Slot=-1)

    # #2341: Lying(Hit, State) -> Yes: the view is on a sausage on the tray (in the basket), so the next one goes there too
    g, p = pp.function(bp, "Lying", [("Hit", ACTOR), ("State", pp.INT)], [("Yes", pp.BOOL)])
    box, i, done = g.loop(g.get("SBoxes"))
    g.branch(both(g, same(g, box, p["Hit"]), ieq(g, g.item(g.get("SState"), i), p["State"])))
    g.ret(Yes=True)
    g.exec = done
    g.ret(Yes=False)

    # #2341: PlateActor(Index) -> Plate: the plate thing of that PlateIds row (the parent of its grab box), or None
    g, p = pp.function(bp, "PlateActor", [("Index", pp.INT)], [("Plate", ACTOR)])
    inside = g.branch(g.op("InRange_IntInt", Value=p["Index"], Min=0, InclusiveMin=True, InclusiveMax=False,
                           Max=g.pure(AL + "Array_Length", TargetArray=g.get("PlateBoxes"))))
    box = g.item(g.get("PlateBoxes"), p["Index"])
    missing = g.branch(valid(g, box))
    g.ret(Plate=parent(g, box))
    g.fork(missing, 300).ret(Plate=None)
    g.fork(inside, 450).ret(Plate=None)

    # #2341: SoilPlate(Index, Level): BPC_LundenDishes on the player's pawn (its Soil: used 1, dirty 2, never cleaner)
    g, p = pp.function(bp, "SoilPlate", [("Index", pp.INT), ("Level", pp.INT)])
    g.branch(g.op("GreaterEqual_IntInt", A=p["Index"], B=0))
    dishes = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), ComponentClass=DISHES)
    g.branch(valid(g, dishes))
    typed_dishes = pp.cast_component(g, dishes, DISHES.rsplit(".", 1)[0])
    g.run(DISHES + ":Soil", target=typed_dishes, Id=g.item(g.get("PlateIds"), p["Index"]), Level=p["Level"])

    # #2341: Sound(Kind, At, Volume): 0 the click, 1 the rustle, 2 the chew (the hob's click and chew, the waste's rustle),
    # counted (the tests run without sound)
    g, p = pp.function(bp, "Sound", [("Kind", pp.INT), ("At", pp.VEC), ("Volume", pp.REAL)])
    hp = hob_class().get_path_name()
    other = g.branch(ieq(g, p["Kind"], 1))
    g.set("Rustles", g.op("Add_IntInt", A=g.get("Rustles"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("RustleSound"), Location=p["At"], VolumeMultiplier=p["Volume"])
    g = g.fork(other, g.y + 250)
    g.branch(valid(g, g.get("Hob")))
    for kind, count, name in ((0, "Clicks", "ClickSound"), (2, "Chews", "ChewSound")):
        this = g.branch(ieq(g, p["Kind"], kind))
        g.set(count, g.op("Add_IntInt", A=g.get(count), B=1))
        g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get(name, hp, g.get("Hob")), Location=p["At"],
              VolumeMultiplier=p["Volume"])
        g = g.fork(this, g.y + 250)

    # #3156: InPan() -> Index: the sausage lying in the frying pan, or -1
    g, _ = pp.function(bp, "InPan", [], [("Index", pp.INT)])
    state, i, done = g.loop(g.get("SState"))
    g.branch(ieq(g, state, IN_PAN))
    g.ret(Index=i)
    g.exec = done
    g.ret(Index=-1)


FIELDS_S = (("SState", "state", pp.INT), ("SCook", "cook", pp.REAL), ("SBites", "bites", pp.INT), ("SGrill", "grill", pp.INT),
            ("SSpot", "spot", pp.INT), ("SPlate", "plate", pp.INT), ("SFrom", "from", pp.INT), ("SHeat", "heat", pp.REAL))
FIELDS_B = (("BunState", "state", pp.INT), ("BunSausage", "sausage", pp.INT), ("BunBites", "bites", pp.INT))
SHIFTED = ("BunSausage", "SPlate", "SFrom")  # saved + 1 (0: none, also for a save from before #2341)


def save_functions(bp, me):
    g, _ = pp.function(bp, "SaveSausages")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(KL + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    row = g.get("KitchenValues", SAVE, saved)
    for things, prefix, fields in (("Sausages", "s", FIELDS_S), ("Buns", "b", FIELDS_B)):
        _, i, done = g.loop(g.get(things))
        for var, field, kind in fields:
            value = g.item(g.get(var), i)
            if var in SHIFTED:
                value = g.op("Add_IntInt", A=value, B=1)  # (0: none)
            number = value if kind == pp.REAL else g.op("Conv_IntToDouble", InInt=value)
            g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, prefix, i, field), Value=number)
        g.exec = done
    g.run(MAP + "Map_Add", TargetMap=row, Key=KEY + "hotdogs", Value=g.op("Conv_IntToDouble", InInt=g.get("Hotdogs")))
    for flag in ("PackOpen", "BagOpen"):
        g.run(MAP + "Map_Add", TargetMap=row, Key=KEY + flag, Value=g.op("SelectFloat", A=1, B=0, bPickA=g.get(flag)))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # FitPlates() (#2341): SPlate / SFrom / SHeat one per sausage (-1, -1, 0). A Level_l1007_sausages generated before the
    # plates (f14447da6) leaves them empty, and each read or write logged an invalid index; the level is generated per
    # checkout and can lag the Blueprint
    g, _ = pp.function(bp, "FitPlates")
    g.branch(g.op("NotEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("SPlate")),
                  B=g.pure(AL + "Array_Length", TargetArray=g.get("Sausages"))))
    for var in ("SPlate", "SFrom", "SHeat"):
        g.run(AL + "Array_Clear", TargetArray=g.get(var))
    _, _, done = g.loop(g.get("Sausages"))
    for var, value in (("SPlate", -1), ("SFrom", -1), ("SHeat", 0.0)):
        g.run(AL + "Array_Add", TargetArray=g.get(var), NewItem=value)
    g.exec = done

    # RestoreSausages(): what the profile kept (missing = in the pack / the bag, raw, whole)
    g, _ = pp.function(bp, "RestoreSausages")
    g.run(me + ":FitPlates")  # (#2341)
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    for things, prefix, fields in (("Sausages", "s", FIELDS_S), ("Buns", "b", FIELDS_B)):
        _, i, done = g.loop(g.get(things))
        for var, field, kind in fields:
            found = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, prefix, i, field))
            value = pp.out(found, "Value")
            if kind == pp.INT:
                value = g.op("Round", A=value)
                if var in SHIFTED:
                    value = g.op("Subtract_IntInt", A=value, B=1)
            put(g, var, i, value)
        g.exec = done
    g.set("Hotdogs", g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=KEY + "hotdogs"), "Value")))
    for flag in ("PackOpen", "BagOpen"):
        g.set(flag, g.op("Greater_DoubleDouble", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=KEY + flag), "Value"), B=0.5))
    g.set("Loaded", True)


def use(bp, me, grill):
    gp = grill.get_path_name()
    g, p = pp.function(bp, "UseSausages", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT),
                        ("PutBack", pp.BOOL), ("GrabOverride", ACTOR)])
    hit, held, has = p["Hit"], p["Held"], p["HasHeld"]
    landed = g.branch(valid(g, hit))
    g.fork(landed, 300).ret(Used=False)

    def refuse(h, name):
        h.run(me + ":Refuse", Text=text(h, name))
        h.ret(Used=True)

    # 0. #2341: an empty hand aimed at a plate within PLATE_AIM of a sausage lying on it: the sausage, not the plate (as the
    #    frozen meals); further out the plate is taken with the sausage riding it
    plate = g.pure(AL + "Array_Find", TargetArray=g.get("PlateBoxes"), ItemToFind=hit)
    z = g.branch(both(g, g.op("Not_PreBool", A=has), g.op("GreaterEqual_IntInt", A=plate, B=0)))
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    root, i, done = g.loop(g.get("Sausages"))
    g.branch(both(g, ieq(g, g.item(g.get("SState"), i), ON_PLATE), ieq(g, g.item(g.get("SPlate"), i), plate)))
    rel = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=root),
               B=g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    across = g.op("VSize", A=g.op("Subtract_VectorVector", A=rel, B=g.op("Multiply_VectorFloat", A=ahead,
                                                                         B=g.op("Dot_VectorVector", A=rel, B=ahead))))
    g.branch(g.op("Less_DoubleDouble", A=across, B=PLATE_AIM))
    g.ret(Used=False, GrabOverride=g.item(g.get("SBoxes"), i))
    g.exec = done
    join(g, g.exec, z)

    y = 500
    # 1. an empty hand on the pack (the bag) put down outside the fridge (the pantry): one sausage (bun) into the hand
    #    (src/cooking.js dispense)
    for box, thing, lo, hi, buns, states, roots, boxes, empty in (
            ("PackBox", "Pack", "FridgeMin", "FridgeMax", False, "SState", "Sausages", "SBoxes", "packEmpty"),
            ("BagBox", "Bag", "PantryMin", "PantryMax", True, "BunState", "Buns", "BunBoxes", "bagEmpty")):
        a = g.branch(both(g, g.op("Not_PreBool", A=has), same(g, hit, g.get(box)), valid(g, g.get(thing)),
                          g.op("Not_PreBool", A=g.pure(me + ":Inside", result="Yes", Location=g.pure(
                              "Actor:K2_GetActorLocation", target=g.get(thing)), Min=g.get(lo), Max=g.get(hi)))))
        # src/cooking.js dispense: "Öppna korvpaketet först"; here the first E opens it (src/life.js open)
        opened, note = ("BagOpen", "TextOpenBag") if buns else ("PackOpen", "TextOpenPack")
        shut = g.branch(g.get(opened))
        f = g.fork(shut, y + 250)
        f.set(opened, True)
        f.run(me + ":SaveSausages")
        f.run(me + ":Sound", Kind=0, At=f.pure("Actor:K2_GetActorLocation", target=f.get(thing)), Volume=1.0)  # (sfx.click)
        say_hud.notice(f, f.pure(KL + "Concat_StrStr", A=f.get(note), B=pad_input.words(f, me + ":", *CLOSE_HINT)))  # #2341
        f.ret(Used=True)
        first = g.node_of(me + ":FirstIn", Buns=buns)
        index = pp.out(first, "Index")
        left = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
        put(g, states, index, 1)
        if not buns:
            put(g, "SCook", index, 0.0)
            put(g, "SBites", index, 0)
            put(g, "SPlate", index, -1)  # #2341
            put(g, "SFrom", index, -1)
            put(g, "SHeat", index, 0.0)
        else:
            put(g, "BunSausage", index, -1)
            put(g, "BunBites", index, 0)
        root = g.item(g.get(roots), index)
        g.run("Actor:K2_SetActorLocation", target=root, NewLocation=g.op("Add_VectorVector", A=g.pure(
            "Actor:K2_GetActorLocation", target=g.get(thing)), B=g.op("MakeVector", X=0, Y=0, Z=LIFT_CM)), bSweep=False, bTeleport=True)
        g.run("Actor:SetActorScale3D", target=root, NewScale3D=g.op("MakeVector", X=1, Y=1, Z=1))
        g.run(me + ":SaveSausages")
        g.run(me + ":Sound", Kind=1, At=g.pure("Actor:K2_GetActorLocation", target=g.get(thing)), Volume=1.0)  # #2341: sfx.rustle
        g.ret(Used=False, GrabOverride=g.item(g.get(boxes), index))
        refuse(g.fork(left, y + 150), empty)
        y += 400
        g = g.fork(a, y)
    # 1b. #3156: an empty hand on the pan with a sausage in it takes the sausage (src/life.js take; as the hob's egg)
    hp = hob_class().get_path_name()
    no_hob = g.branch(valid(g, g.get("Hob")))
    k = pp.out(g.node_of(me + ":InPan"), "Index")
    a = g.branch(both(g, g.op("Not_PreBool", A=has), same(g, hit, g.get("PanBox", hp, g.get("Hob"))),
                      g.op("GreaterEqual_IntInt", A=k, B=0)))
    g.ret(Used=False, GrabOverride=g.item(g.get("SBoxes"), k))
    g = g.fork(no_hob, y)
    join(g, g.exec, a)
    y += 300
    # 1c. #2341: an empty hand aimed at a sausage on the tray (in the basket) takes it, not the tray (the basket)
    op = oven_class().get_path_name()

    def oven(h, name):
        return h.get(name, op, h.get("Oven"))

    no_oven = g.branch(valid(g, g.get("Oven")))
    bare = g.branch(g.op("Not_PreBool", A=has))
    for state, boxes, ready in ((ON_TRAY, ("TrayBox", "CavityBox", "TrayFriesBox"), "TrayOpen"),
                                (IN_BASKET, ("FryerTray", "FryerHandle"), "FryerOpen")):
        is_open = g.pure(op + ":TrayOpen", target=g.get("Oven"), result="Yes") if ready == "TrayOpen" else oven(g, ready)
        a = g.branch(both(g, either(g, *[same(g, hit, oven(g, box)) for box in boxes]), is_open))
        lying, i, done = g.loop(g.get("SState"))
        g.branch(ieq(g, lying, state))
        near = g.pure(op + ":Aimed", target=g.get("Oven"), result="Yes", Radius=SPOT_AIM,
                      Target=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("SBoxes"), i)))
        g.branch(near)
        g.ret(Used=False, GrabOverride=g.item(g.get("SBoxes"), i))
        g.exec = done
        join(g, g.exec, a)
    join(g, g.exec, no_oven, bare)
    y += 600
    # 2. a sausage in the hand
    s = g.node_of(me + ":SausageOf", Thing=held)
    i = pp.out(s, "Index")
    b = g.branch(both(g, has, g.op("GreaterEqual_IntInt", A=i, B=0)))
    no_oven = g.branch(valid(g, g.get("Oven")))

    def say(h, name):
        h.run(me + ":Refuse", Text=h.get(name))
        h.ret(Used=True)

    def lay(h, state, spots, frame, rotation, full):
        """Onto the first free spot of the tray (the basket), or `full`."""
        slot = pp.out(h.node_of(me + ":FreeSlot", State=state), "Slot")
        room = h.branch(h.op("GreaterEqual_IntInt", A=slot, B=0))
        put(h, "SState", i, state)
        put(h, "SSpot", i, slot)
        h.run(me + ":SaveSausages")
        transform = h.pure("Actor:GetTransform", target=frame(h))
        h.ret(Used=False, Place=True, PlaceLocation=h.op("TransformLocation", T=transform, Location=h.item(h.get(spots), slot)),
              PlaceRotation=h.op("ComposeRotators", A=rotation(h), B=h.pure("Actor:K2_GetActorRotation", target=frame(h))))
        say(h.fork(room, h.y + 200), full)

    # 2d. #2341: on the tray, or into the open oven with the tray in it (src/cookstores.js 'ovenRack'): one kind of food
    on_it = g.pure(me + ":Lying", result="Yes", Hit=hit, State=ON_TRAY)
    at_tray = g.branch(either(g, on_it, same(g, hit, oven(g, "TrayBox")), same(g, hit, oven(g, "CavityBox")),
                              same(g, hit, oven(g, "TrayFriesBox")),
                              both(g, same(g, hit, g.get("FishBox", hob_class().get_path_name(), g.get("Hob"))), oven(g, "FishOnTray")),
                              both(g, same(g, hit, oven(g, "ChickenBox")), oven(g, "ChickenOnTray"))))
    bare_oven = g.branch(either(g, g.op("Not_PreBool", A=same(g, hit, oven(g, "CavityBox"))),
                                g.pure(op + ":TrayInOven", target=g.get("Oven"), result="Yes")))
    shut = g.branch(g.pure(op + ":TrayOpen", target=g.get("Oven"), result="Yes"))
    no_fish = g.branch(g.op("Not_PreBool", A=oven(g, "FishOnTray")))
    no_bird = g.branch(g.op("Not_PreBool", A=oven(g, "ChickenOnTray")))
    no_fries = g.branch(g.op("LessEqual_IntInt", A=oven(g, "TrayFriesCount"), B=0))
    no_catch = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=oven(g, "CatchOnTray"))))
    lay(g, ON_TRAY, "TraySpots", lambda h: oven(h, "Tray"), lambda h: h.get("TraySpotRot"), "TextTrayFull")
    for n, (pin, name) in enumerate(((bare_oven, "TextNoTray"), (shut, "TextOvenShut"), (no_fish, "TextTrayFish"),
                                     (no_bird, "TextTrayChicken"), (no_fries, "TextTrayFries"),
                                     (no_catch, "TextTrayCatch"))):
        say(g.fork(pin, y + 200 * (n + 1)), name)
    y += 1400
    g = g.fork(at_tray, y)
    # 2e. #2341: into the pulled-out basket (its box answers only while it is out; 'fryerBasket')
    on_it = g.pure(me + ":Lying", result="Yes", Hit=hit, State=IN_BASKET)
    at_basket = g.branch(both(g, oven(g, "FryerOpen"), either(g, on_it, same(g, hit, oven(g, "FryerTray")), both(
        g, same(g, hit, g.get("FishBox", hob_class().get_path_name(), g.get("Hob"))), oven(g, "FishInFryer")))))
    no_fish = g.branch(g.op("Not_PreBool", A=oven(g, "FishInFryer")))
    no_fries = g.branch(g.op("LessEqual_IntInt", A=oven(g, "FriesCount"), B=0))
    no_catch = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=oven(g, "CatchInFryer"))))
    lay(g, IN_BASKET, "BasketSpots", lambda h: oven(h, "FryerAnchor"),
        lambda h: h.op("MakeRotator", Roll=0, Pitch=0, Yaw=h.get("BasketYaw")), "TextBasketFull")
    say(g.fork(no_fish, y + 200), "TextBasketFish")
    say(g.fork(no_fries, y + 400), "TextBasketFries")
    say(g.fork(no_catch, y + 500), "TextBasketCatch")
    y += 600
    g = g.fork(at_basket, y)
    join(g, g.exec, no_oven)
    # 2f. #2341: on a plate: onto its middle (src/life.js putOn); it rides the plate, which is used
    plate = g.pure(AL + "Array_Find", TargetArray=g.get("PlateBoxes"), ItemToFind=hit)
    at_plate = g.branch(g.op("GreaterEqual_IntInt", A=plate, B=0))
    thing = pp.out(g.node_of(me + ":PlateActor", Index=plate), "Plate")
    gone = g.branch(valid(g, thing))
    put(g, "SState", i, ON_PLATE)
    put(g, "SPlate", i, plate)
    g.run(me + ":SoilPlate", Index=plate, Level=1)
    g.run(me + ":SaveSausages")
    frame = g.pure("Actor:GetTransform", target=thing)
    g.ret(Used=False, Place=True, PlaceLocation=g.op("TransformLocation", T=frame, Location=g.op("MakeVector", X=0, Y=0, Z=PLATE_LIFT)),
          PlaceRotation=g.pure("Actor:K2_GetActorRotation", target=thing))
    g = g.fork(at_plate, y + 200)
    join(g, g.exec, gone)
    y += 400
    # 2a. on a kettle (or a sausage on its grate): onto the next free spot of that grate (src/sausages.js grate store)
    aim = g.node_of(me + ":AimedGrill", Hit=hit)
    k = pp.out(aim, "Index")
    on = g.branch(g.op("Greater_IntInt", A=k, B=0))
    kettle = pp.out(g.node_of(me + ":GrillOf", Index=k), "Grill")
    free_of_bird = g.branch(g.op("Not_PreBool", A=g.get("HasChicken", gp, kettle)))
    spot = pp.out(g.node_of(me + ":FreeSpot", Index=k), "Spot")
    room = g.branch(g.op("GreaterEqual_IntInt", A=spot, B=0))
    put(g, "SState", i, 2)
    put(g, "SGrill", i, k)
    put(g, "SSpot", i, spot)
    g.run(me + ":SaveSausages")
    frame = g.pure("Actor:GetTransform", target=kettle)
    g.ret(Used=False, Place=True,
          PlaceLocation=g.op("TransformLocation", T=frame, Location=g.pure(me + ":SpotRel", result="Location", Index=k, Spot=spot)),
          PlaceRotation=g.op("ComposeRotators", A=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.get("SpotYaw")),
                             B=g.pure("Actor:K2_GetActorRotation", target=kettle)))
    full = g.fork(room, y + 150)
    full.run(me + ":Refuse", Text=full.pure(KL + "Concat_StrStr", A=text(full, "full"), B=full.get("GrillName", gp, kettle)))
    full.ret(Used=True)
    refuse(g.fork(free_of_bird, y + 300), "chicken")
    y += 500
    g = g.fork(on, y)
    # 2c. #3156: on the frying pan or the hob: into the pan (src/eggs.js fryingPan store: the pan on the hob, nothing in it;
    #     the egg, the fish finger or another sausage makes it busy: the hob's PanBusy, which the oven keeps)
    hp = hob_class().get_path_name()
    hob = g.get("Hob")
    no_hob = g.branch(valid(g, hob))
    at_pan = g.branch(either(g, same(g, hit, g.get("PanBox", hp, hob)), same(g, hit, g.get("HobBox", hp, hob))))
    on_hob = g.branch(g.pure(hp + ":PanOnHob", target=hob, result="Yes"))
    free = g.branch(g.op("Not_PreBool", A=either(g, ieq(g, g.get("EggState", hp, hob), 1), g.get("PanBusy", hp, hob),
                                                 g.op("GreaterEqual_IntInt", A=g.pure(me + ":InPan", result="Index"), B=0))))
    put(g, "SState", i, IN_PAN)
    g.run(me + ":SaveSausages")
    g.ret(Used=False, Place=True, PlaceLocation=g.pure(hp + ":AnchorWorld", target=hob, result="Location"),
          PlaceRotation=g.pure("Actor:K2_GetActorRotation", target=g.get("Pan", hp, hob)))
    for pin, name, dy in ((on_hob, "TextPanOff", 150), (free, "TextPanBusy", 300)):
        r = g.fork(pin, y + dy)
        r.run(me + ":Refuse", Text=r.get(name))
        r.ret(Used=True)
    g = g.fork(no_hob, y + 450)
    join(g, g.exec, at_pan)
    y += 600
    # 2b. on a bun put down: into its split (src/cooking.js addTopping: cooked first, one sausage per bun); it leaves the hand
    j = pp.out(g.node_of(me + ":BunAt", Hit=hit), "Bun")
    c = g.branch(g.op("GreaterEqual_IntInt", A=j, B=0))
    cooked = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("SCook"), i), B=g.get("Seconds")))
    empty_bun = g.branch(g.op("Less_IntInt", A=g.item(g.get("BunSausage"), j), B=0))
    put(g, "SState", i, 3)
    put(g, "BunSausage", j, i)
    g.run(me + ":SaveSausages")
    g.ret(Used=False, PutBack=True)
    refuse(g.fork(empty_bun, y + 150), "oneSausage")
    refuse(g.fork(cooked, y + 300), "cook")
    g.fork(c, y + 450).ret(Used=False)
    g.fork(b, y + 600).ret(Used=False)


def eat(bp, me):
    """EatSausages(Held) -> Used, Gone: a bite of the sausage or the bun in the hand (src/cooking.js eat); the last eats it."""
    g, p = pp.function(bp, "EatSausages", [("Held", ACTOR)], [("Used", pp.BOOL), ("Gone", pp.BOOL), ("Bit", pp.BOOL)])
    i = pp.out(g.node_of(me + ":SausageOf", Thing=p["Held"]), "Index")
    other = g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    cooked = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("SCook"), i), B=g.get("Seconds")))
    put(g, "SBites", i, g.op("Add_IntInt", A=g.item(g.get("SBites"), i), B=1))
    g.run(me + ":Sound", Kind=2, At=g.pure("Actor:K2_GetActorLocation", target=p["Held"]), Volume=CHEW_K)  # #2341: sfx.chew
    g.run(me + ":SoilPlate", Index=g.item(g.get("SFrom"), i), Level=2)  # #2341: the plate it was taken from: crumbs, dirty
    g = shared_mouth.send(g, "bite")  # #3224: src/cooking.js eat: sfx.mouth('bite')
    left = g.branch(g.op("Less_IntInt", A=g.item(g.get("SBites"), i), B=g.get("SausageBites")))
    g.run(me + ":SaveSausages")
    g.ret(Used=True, Bit=True)
    e = g.fork(left, 500)
    put(e, "SState", i, 4)
    e.run(me + ":SaveSausages")
    e.ret(Used=True, Gone=True)
    r = g.fork(cooked, 700)
    r.run(me + ":Refuse", Text=text(r, "cook"))
    r.ret(Used=True)
    g = g.fork(other, 1000)
    j = pp.out(g.node_of(me + ":BunOf", Thing=p["Held"]), "Index")
    none = g.branch(g.op("GreaterEqual_IntInt", A=j, B=0))
    put(g, "BunBites", j, g.op("Add_IntInt", A=g.item(g.get("BunBites"), j), B=1))
    g.run(me + ":Sound", Kind=2, At=g.pure("Actor:K2_GetActorLocation", target=p["Held"]), Volume=CHEW_K)  # #2341: sfx.chew
    g = shared_mouth.send(g, "bite")  # #3224: src/cooking.js eat: sfx.mouth('bite')
    left = g.branch(g.op("Less_IntInt", A=g.item(g.get("BunBites"), j), B=g.get("BunBitesMax")))
    g.run(me + ":SaveSausages")
    g.ret(Used=True, Bit=True)
    e = g.fork(left, 1300)
    put(e, "BunState", j, 2)
    inside = e.item(e.get("BunSausage"), j)
    plain = e.branch(e.op("GreaterEqual_IntInt", A=inside, B=0))
    put(e, "SState", inside, 4)
    e.set("Hotdogs", e.op("Add_IntInt", A=e.get("Hotdogs"), B=1))  # (src/cooking.js eat: life.bump('hotdogs'))
    e.run(me + ":CountStat", Key="hotdogs", Amount=1)  # #2341: "Korv med bröd!" and its points (SCORE hotdogs)
    join(e, e.exec, plain)
    e.run(me + ":SaveSausages")
    e.ret(Used=True, Gone=True)
    g.fork(none, 1600).ret(Used=False)


def counts(bp, me):
    """ShowCounts(): the pack shows as many sausages as are left in it, the bag its buns (src/sausagemodels.js sausagePack /
    bunBag show). The meshes' own visibility, which the hand's showing and hiding of the actors leaves alone."""
    g, _ = pp.function(bp, "ShowCounts")
    for links, states in (("PackLinks", "SState"), ("BagLinks", "BunState")):
        # what is in it: the things in state 0; link k shows while k < that
        link, k, done = g.loop(g.get(links))
        g.branch(valid(g, link))
        actor = g.cast(link, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
        component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", actor)
        # (states are taken from the front: the first one in it is the count taken)
        first = pp.out(g.node_of(me + ":FirstIn", Buns=states == "BunState"), "Index")
        total = g.pure(AL + "Array_Length", TargetArray=g.get(states))
        taken = g.op("SelectInt", A=total, B=first, bPickA=g.op("Less_IntInt", A=first, B=0))
        g.run("SceneComponent:SetVisibility", target=component, bNewVisibility=g.op(
            "Less_IntInt", A=k, B=g.op("Subtract_IntInt", A=total, B=taken)), bPropagateToChildren=False)
        g.exec = done


def tick(bp, me, grill):
    gp = grill.get_path_name()
    g, p = pp.function(bp, "TickSausages", [("Delta", pp.REAL)])
    g.run(me + ":FitPlates")  # (#2341: a level built before the plates)
    delta = p["Delta"]
    def ready():
        return both(g, valid(g, g.get("Pack")), valid(g, g.get("Bag")),
                    g.op("GreaterEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("Grills")), B=2),
                    g.op("Greater_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("SMids")), B=0))
    missing = g.branch(ready())
    f = g.fork(missing, 2400)
    later = due(f, "FindAt")
    f.run(me + ":FindFixtures")
    join(g, g.exec, f.exec, later)
    g.branch(ready())  # (the levels stream in their own order: nothing until all are there)
    g.run(me + ":ShowCounts")
    g.set("Food1", 0)
    g.set("Food2", 0)
    g.set("Cooking", False)
    g.set("AnyInPan", False)
    g.set("Frying", False)
    g.set("GrillSizzling", False)
    g.set("AnyOnTray", False)
    g.set("AnyInFryer", False)
    g.set("FryerSizzling", False)  # #2341
    op = oven_class().get_path_name()
    mp = microwave_class().get_path_name()

    def oven(name):
        return g.get(name, op, g.get("Oven"))

    top = g.op("Add_DoubleDouble", A=g.get("BurnAt"), B=g.get("Seconds"))
    root, i, done = g.loop(g.get("Sausages"))
    held = g.pure(me + ":Held", result="Yes", Thing=root)
    # #2341: taken off its plate into the hand: out, remembering the plate (crumbs on it when bitten); anything else that
    # is not out forgets it
    taken = g.branch(both(g, ieq(g, g.item(g.get("SState"), i), ON_PLATE), held))
    put(g, "SState", i, 1)
    put(g, "SFrom", i, g.item(g.get("SPlate"), i))
    put(g, "SPlate", i, -1)
    g.run(me + ":SaveSausages")
    join(g, g.exec, taken)
    kept = g.branch(g.op("NotEqual_IntInt", A=g.item(g.get("SState"), i), B=1))
    put(g, "SFrom", i, -1)
    join(g, g.exec, kept)
    # taken off its grate into the hand (src/life.js take): out
    taken = g.branch(both(g, either(g, *[ieq(g, g.item(g.get("SState"), i), n) for n in (2, IN_PAN, ON_TRAY, IN_BASKET)]), held))
    put(g, "SState", i, 1)
    g.run(me + ":SaveSausages")
    join(g, g.exec, taken)
    # on a grate: it lies at its spot (riding a moved kettle) and grills while that kettle burns (src/sausages.js update)
    lying = g.branch(ieq(g, g.item(g.get("SState"), i), 2))
    index = g.item(g.get("SGrill"), i)
    kettle = pp.out(g.node_of(me + ":GrillOf", Index=index), "Grill")
    found = g.branch(valid(g, kettle))
    g.set("Food1", g.op("Add_IntInt", A=g.get("Food1"), B=g.op("SelectInt", A=1, B=0, bPickA=ieq(g, index, 1))))
    g.set("Food2", g.op("Add_IntInt", A=g.get("Food2"), B=g.op("SelectInt", A=1, B=0, bPickA=ieq(g, index, 2))))
    g.run(me + ":Ride", Thing=root, Parent=kettle,
          Location=g.pure(me + ":SpotRel", result="Location", Index=index, Spot=g.item(g.get("SSpot"), i)),
          Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.get("SpotYaw")))
    lit = g.branch(g.get("On", gp, kettle))
    put(g, "SCook", i, g.op("FMin", A=top, B=g.op("Add_DoubleDouble", A=g.item(g.get("SCook"), i),
                                                   B=g.op("Multiply_DoubleDouble", A=delta, B=g.get("Rate")))))
    g.set("Cooking", True)
    g.set("GrillSizzling", True)
    g.set("SizzleGrill", kettle)
    join(g, g.exec, lying, found, lit)
    # #3156: in the frying pan: it lies at the pan's anchor (riding the pan) and fries while the pan stands on the lit hob,
    # at cookRate('sausage', 'pan') = the grill's rate (src/eggs.js update)
    hp = hob_class().get_path_name()
    hob = g.get("Hob")
    in_pan = g.branch(both(g, ieq(g, g.item(g.get("SState"), i), IN_PAN), valid(g, hob)))
    g.set("AnyInPan", True)
    pan = g.get("Pan", hp, hob)
    g.run(me + ":Ride", Thing=root, Parent=pan, Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0),
          Location=g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=pan),
                        Location=g.pure(hp + ":AnchorWorld", target=hob, result="Location")))
    fry = g.branch(both(g, g.get("HobOn", hp, hob), g.pure(hp + ":PanOnHob", target=hob, result="Yes")))
    put(g, "SCook", i, g.op("FMin", A=top, B=g.op("Add_DoubleDouble", A=g.item(g.get("SCook"), i),
                                                   B=g.op("Multiply_DoubleDouble", A=delta, B=g.get("Rate")))))
    g.set("Cooking", True)
    g.set("Frying", True)
    join(g, g.exec, in_pan, fry)
    # #2341: on the oven tray / in the basket: at its spot (riding the tray, the basket), cooked while that appliance heats
    # (src/cookstores.js update, at COOKING's rates)
    for state, any_, parent_, spots, rotation, rate in (
            (ON_TRAY, "AnyOnTray", "Tray", "TraySpots", lambda: g.get("TraySpotRot"), "OvenRate"),
            (IN_BASKET, "AnyInFryer", "FryerAnchor", "BasketSpots",
             lambda: g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.get("BasketYaw")), "FryerRate")):
        here = g.branch(ieq(g, g.item(g.get("SState"), i), state))
        no_oven = g.branch(valid(g, g.get("Oven")))
        no_parent = g.branch(valid(g, oven(parent_)))
        g.set(any_, True)
        g.run(me + ":Ride", Thing=root, Parent=oven(parent_), Location=g.item(g.get(spots), g.item(g.get("SSpot"), i)),
              Rotation=rotation())
        if state == ON_TRAY:
            heats = g.pure(op + ":Cooking", target=g.get("Oven"), result="Yes")
        else:
            heats = both(g, oven("FryerRunning"), g.op("Not_PreBool", A=oven("FryerOpen")),
                         g.op("Less_DoubleDouble", A=oven("FryerTravel"), B=0.02),
                         g.pure(op + ":Powered", target=g.get("Oven"), result="Yes"))
        cold = g.branch(heats)
        put(g, "SCook", i, g.op("FMin", A=top, B=g.op("Add_DoubleDouble", A=g.item(g.get("SCook"), i),
                                                       B=g.op("Multiply_DoubleDouble", A=delta, B=g.get(rate)))))
        g.set("Cooking", True)
        if state == IN_BASKET:
            g.set("FryerSizzling", True)  # #2341: src/cookstores.js update (the air fryer only)
        join(g, g.exec, here, no_oven, no_parent, cold)
    # #2341: on a plate: on its middle (riding it into the microwave and round on its turntable); on the running microwave's
    # turntable a grilled sausage warms (src/microwave.js heatables / heatOne; cookBurn SAUSAGE.burnAt)
    lying = g.branch(ieq(g, g.item(g.get("SState"), i), ON_PLATE))
    plate = pp.out(g.node_of(me + ":PlateActor", Index=g.item(g.get("SPlate"), i)), "Plate")
    found = g.branch(valid(g, plate))
    g.run(me + ":Ride", Thing=root, Parent=plate, Location=g.op("MakeVector", X=0, Y=0, Z=PLATE_LIFT),
          Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0))
    no_mw = g.branch(valid(g, g.get("Microwave")))
    mw = g.get("Microwave")
    cold = g.branch(both(g, g.get("Live", mp, mw), g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("SCook"), i), B=g.get("Seconds"))))
    away = g.branch(g.op("Less_DoubleDouble", B=ON_TURNTABLE, A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=plate),
                                                                 V2=g.get("Turntable", mp, mw))))
    g.set("Was", g.item(g.get("SHeat"), i))
    put(g, "SHeat", i, g.op("FMin", A=g.op("Add_DoubleDouble", A=g.get("Burn", mp, mw), B=30), B=g.op(
        "Add_DoubleDouble", A=g.get("Was"), B=g.op("Multiply_DoubleDouble", A=delta, B=g.get("Clock", mp, mw)))))
    now = g.item(g.get("SHeat"), i)
    crossed = [g.op("SelectInt", A=1, B=0, bPickA=both(g, g.op("Less_DoubleDouble", A=g.get("Was"), B=g.get(t, mp, mw)),
                                                         g.op("GreaterEqual_DoubleDouble", A=now, B=g.get(t, mp, mw))))
               for t in ("Warm", "Hot", "Burn")]
    g.set("Microwaved", g.op("Add_IntInt", A=g.get("Microwaved"), B=g.op("Add_IntInt", A=crossed[0], B=g.op(
        "Add_IntInt", A=crossed[1], B=crossed[2]))))  # (src/microwave.js: a 'microwaved' event per threshold)
    burnt = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("SHeat"), i), B=g.get("Burn", mp, mw)))
    put(g, "SCook", i, g.op("FMax", A=g.item(g.get("SCook"), i), B=g.get("BurnAt")))
    join(g, g.exec, burnt)
    g.set("Cooking", True)  # (checkpointed as the grilling)
    join(g, g.exec, lying, found, no_mw, cold, away)
    # what shows: out or on a grate (the hand shows every part of a thing it shows; the TargetPoint root and the box never)
    state = g.item(g.get("SState"), i)
    shown = either(g, *[ieq(g, state, n) for n in (1, 2, IN_PAN, ON_TRAY, IN_BASKET, ON_PLATE)])
    g.run("Actor:SetActorHiddenInGame", target=root, bNewHidden=True)
    box = g.item(g.get("SBoxes"), i)
    g.run("Actor:SetActorHiddenInGame", target=box, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=both(g, shown, g.op("Not_PreBool", A=held)))
    # #2341: behind the shut oven door, in the shut basket or on the tray in the hand it cannot be aimed at
    for n, name in ((ON_TRAY, "TrayOpen"), (IN_BASKET, "FryerOpen")):
        inside = g.branch(ieq(g, g.item(g.get("SState"), i), n))
        no_oven = g.branch(valid(g, g.get("Oven")))
        no_tray = g.branch(valid(g, oven("Tray")))  # (the oven finds it on its own tick, after a restart too)
        is_open = g.pure(op + ":TrayOpen", target=g.get("Oven"), result="Yes") if n == ON_TRAY else oven(name)
        g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=is_open)
        join(g, g.exec, inside, no_oven, no_tray)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("SParts"), i), bNewHidden=g.op("Not_PreBool", A=shown))
    # #2341: on a plate it is hidden with the plate (a pocketed plate)
    if pp.ASSETS.does_asset_exist(VISIBILITY):  # (an Actor graph's bHidden getter always means self: build_curtains.py)
        on_plate = g.branch(ieq(g, g.item(g.get("SState"), i), ON_PLATE))
        plate = pp.out(g.node_of(me + ":PlateActor", Index=g.item(g.get("SPlate"), i)), "Plate")
        found = g.branch(valid(g, plate))
        seen = g.pure(pp.class_path(VISIBILITY) + ":IsLampVisible", result="Visible", Lamp=plate)
        g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("SParts"), i), bNewHidden=g.op("Not_PreBool", A=seen))
        g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=both(g, seen, g.op("Not_PreBool", A=held)))
        join(g, g.exec, on_plate, found)
    # its colour (sausagemodels.js sausageColor: raw -> grilled over SAUSAGE.seconds, -> burnt from burnAt over seconds) and
    # length (shorter by its bites)
    cook = g.item(g.get("SCook"), i)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.item(g.get("SMids"), i), ParameterName="BaseColorFactor",
          Value=colour(g, cook))
    left = g.op("FMax", A=0.15, B=g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=g.op(
        "Conv_IntToDouble", InInt=g.item(g.get("SBites"), i)), B=g.op("Conv_IntToDouble", InInt=g.get("SausageBites")))))
    g.run("Actor:SetActorScale3D", target=root, NewScale3D=g.op("MakeVector", X=left, Y=1, Z=1))
    g.exec = done
    # #3156: the oven keeps the hob's PanBusy (a sausage in the pan: no egg, no fish finger, the pan not home with food);
    # sfx.sizzle at the pan every SIZZLE_EVERY s while it fries (src/eggs.js update)
    no_oven = g.branch(valid(g, g.get("Oven")))
    g.set("SausageInPan", g.get("AnyInPan"), op, g.get("Oven"))
    g.set("SausageOnTray", g.get("AnyOnTray"), op, g.get("Oven"))  # (#2341: the oven refuses other food then)
    g.set("SausageInFryer", g.get("AnyInFryer"), op, g.get("Oven"))
    join(g, g.exec, no_oven)
    quiet = g.branch(g.get("Frying"))
    g.set("PanSizzleT", g.op("Subtract_DoubleDouble", A=g.get("PanSizzleT"), B=delta))
    later = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("PanSizzleT"), B=0))
    g.set("PanSizzleT", SIZZLE_EVERY)
    g.set("PanSizzles", g.op("Add_IntInt", A=g.get("PanSizzles"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("SizzleSound", hp, g.get("Hob")),
          Location=g.pure(hp + ":AnchorWorld", target=g.get("Hob"), result="Location"))
    join(g, g.exec, quiet, later)
    # #2873: while a sausage grills, sfx.sizzle at that kettle's grate every 0.9 s (src/sausages.js update)
    still = g.branch(both(g, g.get("GrillSizzling"), valid(g, g.get("Hob")), valid(g, g.get("SizzleGrill"))))
    g.set("GrillSizzleT", g.op("Subtract_DoubleDouble", A=g.get("GrillSizzleT"), B=delta))
    wait = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("GrillSizzleT"), B=0))
    g.set("GrillSizzleT", grill_food_effects.SAUSAGE_SIZZLE)
    g.set("GrillSizzles", g.op("Add_IntInt", A=g.get("GrillSizzles"), B=1))
    sizzling = g.get("SizzleGrill")
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("SizzleSound", hp, g.get("Hob")),
          Location=g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=sizzling), Location=g.get("Grate", gp, sizzling)))
    join(g, g.exec, still, wait)
    # #2341: while the running air fryer cooks a sausage, sfx.sizzle at its basket every 1.1 s (src/cookstores.js update)
    quiet = g.branch(both(g, g.get("FryerSizzling"), valid(g, g.get("Hob")), valid(g, g.get("Oven"))))
    g.set("FryerSizzleT", g.op("Subtract_DoubleDouble", A=g.get("FryerSizzleT"), B=delta))
    wait = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("FryerSizzleT"), B=0))
    g.set("FryerSizzleT", FRYER_SIZZLE)
    g.set("FryerSizzles", g.op("Add_IntInt", A=g.get("FryerSizzles"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("SizzleSound", hp, g.get("Hob")),
          Location=g.pure("Actor:K2_GetActorLocation", target=oven("FryerAnchor")))
    join(g, g.exec, quiet, wait)
    # each kettle knows its sausages (its lid stays open over them; the chicken is refused: BP_LundenGrill Food)
    kettle, _, done = g.loop(g.get("Grills"))
    g.set("Food", g.op("SelectInt", A=g.get("Food1"), B=g.get("Food2"), bPickA=g.get("Saved", gp, kettle)), gp, kettle)
    g.exec = done
    # the buns: shown while out; the link in the split while a sausage lies in it, in that sausage's colour; shorter by bites
    root, j, done = g.loop(g.get("Buns"))
    out_ = ieq(g, g.item(g.get("BunState"), j), 1)
    g.run("Actor:SetActorHiddenInGame", target=root, bNewHidden=True)
    box = g.item(g.get("BunBoxes"), j)
    g.run("Actor:SetActorHiddenInGame", target=box, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=both(g, out_, g.op(
        "Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=root))))
    inside = g.item(g.get("BunSausage"), j)
    has = g.op("GreaterEqual_IntInt", A=inside, B=0)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("BunLinks"), j), bNewHidden=g.op("Not_PreBool", A=both(g, out_, has)))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.item(g.get("LinkMids"), j), ParameterName="BaseColorFactor",
          Value=colour(g, g.op("SelectFloat", A=g.item(g.get("SCook"), g.op("Max", A=inside, B=0)), B=g.get("Seconds"), bPickA=has)))
    left = g.op("FMax", A=0.15, B=g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=g.op(
        "Conv_IntToDouble", InInt=g.item(g.get("BunBites"), j)), B=g.op("Conv_IntToDouble", InInt=g.get("BunBitesMax")))))
    g.run("Actor:SetActorScale3D", target=root, NewScale3D=g.op("MakeVector", X=left, Y=1, Z=1))
    g.exec = done
    part, n, done = g.loop(g.get("BunParts"))
    g.run("Actor:SetActorHiddenInGame", target=part,
          bNewHidden=g.op("NotEqual_IntInt", A=g.item(g.get("BunState"), g.item(g.get("BunPartOf"), n)), B=1))
    g.exec = done
    # grilling is checkpointed every SAVE_EVERY s
    g.branch(g.get("Cooking"))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSave")))
    g.set("NextSave", g.op("Add_DoubleDouble", A=now, B=SAVE_EVERY))
    g.run(me + ":SaveSausages")


def pack_keys(bp, me):
    """#2341: src/life.js close / open. PackKeys(): the right mouse button (the pad's LT) just pressed with an empty hand, not
    paused or in a menu, aimed (the hand's own view ray, Look) at the pack or the bag: an opened one closes again, a closed one
    opens (as the first E). A click and a notice; saved and told to the shared room by the report (its open flag)."""
    g, _ = pp.function(bp, "PackKeys")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    g.branch(both(g, pad_input.key(g, pc, "RightMouseButton"), g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                  g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(valid(g, found))
    hand = pp.cast_component(g, found, HAND)
    holder = pp.class_path(HAND)
    g.branch(both(g, g.get("HomeReady", holder, hand), g.op("Less_IntInt", A=g.get("Held", holder, hand), B=0)))
    g.run(holder + ":Look", hand)
    hit = g.get("HitActor", holder, hand)
    for box, thing, flag, opened, closed in (("PackBox", "Pack", "PackOpen", "TextOpenPack", "TextClosePack"),
                                             ("BagBox", "Bag", "BagOpen", "TextOpenBag", "TextCloseBag")):
        other = g.branch(both(g, same(g, hit, g.get(box)), valid(g, g.get(thing))))
        was = g.get(flag)
        g.set(flag, g.op("Not_PreBool", A=was))
        g.run(me + ":SaveSausages")
        g.run(me + ":Sound", Kind=0, At=g.pure("Actor:K2_GetActorLocation", target=g.get(thing)), Volume=1.0)  # (sfx.click)
        shut = g.branch(g.get(flag))
        say_hud.notice(g, g.pure(KL + "Concat_StrStr", A=g.get(opened), B=pad_input.words(g, me + ":", *CLOSE_HINT)))
        c = g.fork(shut, g.y + 200)
        say_hud.notice(c, c.get(closed))
        g = g.fork(other, g.y + 400)


def colour(g, cook):
    """src/sausagemodels.js sausageColor: RAW.lerp(GRILLED, min(1, cook / seconds)).lerp(BURNT, clamp((cook - burnAt) / seconds))."""
    k = g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=cook, B=g.get("Seconds")))
    b = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=g.get("BurnAt")), B=g.get("Seconds")),
             Min=0, Max=1)
    return g.op("LinearColorLerp", A=g.op("LinearColorLerp", A=g.get("Raw"), B=g.get("Grilled"), Alpha=k), B=g.get("Burnt"), Alpha=b)


# #2341: the game's sausage states and the room's places (SharedLife.cs: w 1 the hand, 2 a grate, 3 the pan, 4 a plate, 5 the
# oven tray, 6 the basket, 7 lying loose); state 1 is the hand (held) or lying loose
WIRE_OF = ((2, 2), (IN_PAN, 3), (ON_PLATE, 4), (ON_TRAY, 5), (IN_BASKET, 6))
STATE_OF = ((1, 1), (2, 2), (3, IN_PAN), (4, ON_PLATE), (5, ON_TRAY), (6, IN_BASKET), (7, 1))


def select_int(g, value, pairs, default):
    """The int of the first (match, result) pair whose match equals `value`, else `default` (nested SelectInt)."""
    result = default
    for match, out_ in reversed(pairs):
        result = g.op("SelectInt", A=out_, B=result, bPickA=ieq(g, value, match))
    return result


def int_text(g, value):
    return g.pure(KL + "Conv_IntToString", InInt=value)


def share_functions(bp, me):
    """#2341: the grill sausages and the pack's and the bun bag's counts in the shared room (unreal/Launcher/SharedLife.cs,
    its comment has the wire). The game knows no room ids: it tells what it has (ShareSausages, five times a second when it
    changed) and rebuilds its sausages from the room's rows whenever their rev is new (ApplySharedSausages): a sausage in a
    bun stays the game's own, the one in the hand takes the first row, the pack the last free ones. Offline nothing changes."""
    # SausageReport() -> Text: `<pack> <open> <buns> <open>` and `w,c,n,g,s,p,x,y,z,yaw` per sausage out of the pack (not in a
    # bun, not eaten); its cooking in whole seconds (tenths on the wire), so a grilling sausage is told once a second
    g, _ = pp.function(bp, "SausageReport", [], [("Text", pp.STRING)])
    for var, states in (("ShareW", "SState"), ("ShareRevRow", "BunState")):  # (scratch: the counts in the pack and the bag)
        g.set(var, 0)
        state, _, done = g.loop(g.get(states))
        g.branch(ieq(g, state, 0))
        g.set(var, g.op("Add_IntInt", A=g.get(var), B=1))
        g.exec = done
    g.set("ShareText", join_text(g, [int_text(g, g.get("ShareW")), int_text(g, g.op("SelectInt", A=1, B=0, bPickA=g.get("PackOpen"))),
                                     int_text(g, g.get("ShareRevRow")), int_text(g, g.op("SelectInt", A=1, B=0, bPickA=g.get("BagOpen")))], "\t"))
    root, i, done = g.loop(g.get("Sausages"))
    state = g.item(g.get("SState"), i)
    held = g.pure(me + ":Held", result="Yes", Thing=root)
    g.set("ShareW", select_int(g, state, ((1, g.op("SelectInt", A=1, B=7, bPickA=held)), *WIRE_OF), 0))
    w = g.get("ShareW")
    plate = g.item(g.get("SPlate"), i)
    grill = g.item(g.get("SGrill"), i)
    g.branch(both(g, g.op("Greater_IntInt", A=w, B=0), either(g, g.op("NotEqual_IntInt", A=w, B=4), g.op("GreaterEqual_IntInt", A=plate, B=0)),
                  either(g, g.op("NotEqual_IntInt", A=w, B=2), ieq(g, grill, 1), ieq(g, grill, 2))))
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=root))
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=root)), "Yaw")
    loose = ieq(g, w, 7)

    def only(cond, value):
        return g.op("SelectInt", A=value, B=0, bPickA=cond)

    spot = g.item(g.get("SSpot"), i)
    fields = [w, g.op("Multiply_IntInt", A=g.op("FTrunc", A=g.item(g.get("SCook"), i)), B=10), g.item(g.get("SBites"), i),
              only(ieq(g, w, 2), grill), only(either(g, ieq(g, w, 2), ieq(g, w, 5), ieq(g, w, 6)), spot), only(ieq(g, w, 4), plate),
              *[only(loose, g.op("Round", A=pp.out(at, k))) for k in "XYZ"], only(loose, g.op("Round", A=yaw))]
    g.set("ShareText", join_text(g, [g.get("ShareText"), join_text(g, [int_text(g, f) for f in fields], ",")], "\t"))
    g.exec = done
    # `b,w,c,n,p,x,y,z,yaw` per bun out of the bag: w 1 in the hand, 4 on the plate the room laid it on, 7 lying loose; c the
    # sausage in it (its cooking in tenths, 0 none: it does not cook there, so no rounding to whole seconds)
    root, j, done = g.loop(g.get("Buns"))
    g.branch(ieq(g, g.item(g.get("BunState"), j), 1))
    held = g.pure(me + ":Held", result="Yes", Thing=root)
    kept = g.branch(held)
    put(g, "BunPlate", j, -1)  # (taken off the plate or the board: lying loose once put down)
    put(g, "BunBoard", j, -1)
    join(g, g.exec, kept)
    plate = g.item(g.get("BunPlate"), j)
    spot = g.item(g.get("BunBoard"), j)
    on_plate = g.op("GreaterEqual_IntInt", A=plate, B=0)
    on_board = g.op("GreaterEqual_IntInt", A=spot, B=0)
    w = g.op("SelectInt", A=1, B=g.op("SelectInt", A=8, B=g.op("SelectInt", A=4, B=7, bPickA=on_plate), bPickA=on_board),
             bPickA=g.pure(me + ":Held", result="Yes", Thing=root))
    inside = g.item(g.get("BunSausage"), j)
    cook = g.op("Round", A=g.op("Multiply_DoubleDouble", A=g.item(g.get("SCook"), g.op("Max", A=inside, B=0)), B=10.0))
    c = g.op("SelectInt", A=g.op("Min", A=g.op("Max", A=cook, B=1), B=int(10 * 48)), B=0, bPickA=g.op("GreaterEqual_IntInt", A=inside, B=0))
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=root))
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=root)), "Yaw")
    loose = ieq(g, w, 7)
    fields = [w, c, g.item(g.get("BunBites"), j), g.op("SelectInt", A=plate, B=only(ieq(g, w, 8), spot), bPickA=ieq(g, w, 4)),
              *[only(loose, g.op("Round", A=pp.out(at, k))) for k in "XYZ"], only(loose, g.op("Round", A=yaw))]
    g.set("ShareText", join_text(g, [g.get("ShareText"), join_text(g, ["b", *[int_text(g, f) for f in fields]], ",")], "\t"))
    g.exec = done
    g.ret(Text=g.get("ShareText"))

    def room(h):
        found = h.pure("Actor:GetComponentByClass", target=h.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), ComponentClass=ROOM)
        missing = h.branch(valid(h, found))
        return pp.cast_component(h, found, ROOM_PATH), missing

    # ShareSausages(): what we have now, told once (`shared sg <rev> <report>`) while the room's sausages are live
    g, _ = pp.function(bp, "ShareSausages")
    g.branch(g.get("Loaded"))
    g.branch(g.get("ShareLive"))
    report = local_value(g, "Report", pp.STRING, pp.out(g.run(me + ":SausageReport"), "Text"))
    g.branch(g.pure(KL + "NotEqual_StrStr", A=report, B=g.get("ShareSent")))
    g.set("ShareCommand", join_text(g, ["shared\tsg", g.get("ShareRevText"), report], "\t"))
    shared, _ = room(g)
    g.branch(pp.out(g.run(ROOM + ":SendShared", target=shared, Command=g.get("ShareCommand")), "Sent"))
    g.set("ShareSent", report)
    g.set("ShareShared", g.op("Add_IntInt", A=g.get("ShareShared"), B=1))

    # ApplySharedSausages(Packet): the Shared table's `sg-rev <rev> <pack> <open> <buns> <open>` and `sg w c n g s p x y z yaw`
    # rows; a new rev rebuilds the sausages, the pack's and the bag's counts from them
    g, p = pp.function(bp, "ApplySharedSausages", [("Packet", pp.STRING)])
    g.branch(g.pure(KL + "NotEqual_StrStr", A=p["Packet"], B=g.get("SharePacket")))
    g.set("SharePacket", p["Packet"])
    rows = local_value(g, "Rows", pp.array(pp.STRING), split_text(g, p["Packet"], "\n"))
    g.set("ShareRevRow", -1)
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareRows"))
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareBunRows"))
    row, i, done = g.loop(rows)
    fields = local_value(g, "Fields", pp.array(pp.STRING), split_text(g, row, "\t"))
    count = g.pure(AL + "Array_Length", TargetArray=fields)
    not_rev = g.branch(both(g, ieq(g, count, 6), string_eq(g, g.item(fields, 0), "sg-rev")))
    g.set("ShareRevRow", i)
    g = g.fork(not_rev, 300)
    not_sausage = g.branch(both(g, ieq(g, count, 11), string_eq(g, g.item(fields, 0), "sg")))
    g.run(AL + "Array_Add", TargetArray=g.get("ShareRows"), NewItem=row)
    g = g.fork(not_sausage, g.y + 300)
    g.branch(both(g, ieq(g, count, 9), string_eq(g, g.item(fields, 0), "bn")))
    g.run(AL + "Array_Add", TargetArray=g.get("ShareBunRows"), NewItem=row)
    g.exec = done
    offline = g.branch(g.op("GreaterEqual_IntInt", A=g.get("ShareRevRow"), B=0))
    g.set("ShareLive", True)
    head = local_value(g, "Head", pp.array(pp.STRING), split_text(g, g.item(rows, g.get("ShareRevRow")), "\t"))
    g.branch(g.pure(KL + "NotEqual_StrStr", A=g.item(head, 1), B=g.get("ShareRevText")))
    g.set("ShareRevText", g.item(head, 1))
    pack = local_value(g, "PackLeft", pp.INT, g.pure(KL + "Conv_StringToInt", InString=g.item(head, 2)))
    buns = local_value(g, "BunsLeft", pp.INT, g.pure(KL + "Conv_StringToInt", InString=g.item(head, 4)))
    # the buns are the room's too: a sausage in one is free until the room's bun rows put one back (below)
    state, i, done = g.loop(g.get("SState"))
    g.branch(ieq(g, state, 3))
    put(g, "SState", i, 4)
    g.exec = done
    # the sausages the room may place, the one in the hand first
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareOrder"))
    root, i, done = g.loop(g.get("Sausages"))
    g.branch(g.op("NotEqual_IntInt", A=g.item(g.get("SState"), i), B=3))
    loose = g.branch(g.pure(me + ":Held", result="Yes", Thing=root))
    g.run(AL + "Array_Insert", TargetArray=g.get("ShareOrder"), NewItem=i, Index=0)
    g.fork(loose, g.y + 200).run(AL + "Array_Add", TargetArray=g.get("ShareOrder"), NewItem=i)
    g.exec = done
    total = g.pure(AL + "Array_Length", TargetArray=g.get("ShareOrder"))
    rowed = g.pure(AL + "Array_Length", TargetArray=g.get("ShareRows"))
    s, k, done = g.loop(g.get("ShareOrder"))
    no_row = g.branch(g.op("Less_IntInt", A=k, B=rowed))
    f = local_value(g, "F", pp.array(pp.STRING), split_text(g, g.item(g.get("ShareRows"), k), "\t"))
    n = [g.pure(KL + "Conv_StringToInt", InString=g.item(f, j)) for j in range(1, 11)]
    put(g, "SState", s, select_int(g, n[0], STATE_OF, 4))
    put(g, "SCook", s, g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=n[1]), B=10.0))
    put(g, "SBites", s, n[2])
    put(g, "SGrill", s, n[3])
    put(g, "SSpot", s, n[4])
    put(g, "SPlate", s, g.op("SelectInt", A=n[5], B=-1, bPickA=ieq(g, n[0], 4)))
    put(g, "SFrom", s, -1)
    thing = g.item(g.get("Sausages"), s)
    g.branch(both(g, ieq(g, n[0], 7), g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=thing))))
    g.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, bSweep=False, bTeleport=True,
          NewLocation=g.op("MakeVector", X=g.op("Conv_IntToDouble", InInt=n[6]), Y=g.op("Conv_IntToDouble", InInt=n[7]),
                           Z=g.op("Conv_IntToDouble", InInt=n[8])),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("Conv_IntToDouble", InInt=n[9])))
    h = g.fork(no_row, g.y + 600)
    # no row: the pack's last ones are in it (ShowCounts counts them from the back), the rest are gone; without the room's
    # pack the game keeps what is in its own
    in_pack = h.op("GreaterEqual_IntInt", A=k, B=h.op("Subtract_IntInt", A=total, B=pack))
    kept = h.op("Less_IntInt", A=pack, B=0)
    was = h.item(h.get("SState"), s)
    put(h, "SState", s, h.op("SelectInt", A=h.op("SelectInt", A=0, B=4, bPickA=ieq(h, was, 0)),
                             B=h.op("SelectInt", A=0, B=4, bPickA=in_pack), bPickA=kept))
    fresh = h.branch(ieq(h, h.item(h.get("SState"), s), 0))
    for var, value in (("SCook", 0.0), ("SBites", 0), ("SPlate", -1), ("SFrom", -1), ("SHeat", 0.0)):
        put(h, var, s, value)
    g.exec = done
    # the buns: the one in the hand takes the first `bn` row, the others the next; a row's sausage is one of the gone ones
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareBunOrder"))
    root, j, done = g.loop(g.get("Buns"))
    loose = g.branch(g.pure(me + ":Held", result="Yes", Thing=root))
    g.run(AL + "Array_Insert", TargetArray=g.get("ShareBunOrder"), NewItem=j, Index=0)
    g.fork(loose, g.y + 200).run(AL + "Array_Add", TargetArray=g.get("ShareBunOrder"), NewItem=j)
    g.exec = done
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareFree"))
    rowed = g.pure(AL + "Array_Length", TargetArray=g.get("ShareBunRows"))
    b, k, done = g.loop(g.get("ShareBunOrder"))
    no_row = g.branch(g.op("Less_IntInt", A=k, B=rowed))
    f = local_value(g, "BF", pp.array(pp.STRING), split_text(g, g.item(g.get("ShareBunRows"), k), "\t"))
    n = [g.pure(KL + "Conv_StringToInt", InString=g.item(f, x)) for x in range(1, 9)]  # w c n p x y z yaw
    put(g, "BunState", b, 1)
    put(g, "BunBites", b, g.op("Clamp", Value=n[2], Min=0, Max=g.op("Subtract_IntInt", A=g.get("BunBitesMax"), B=1)))
    put(g, "BunPlate", b, g.op("SelectInt", A=n[3], B=-1, bPickA=ieq(g, n[0], 4)))
    put(g, "BunBoard", b, g.op("SelectInt", A=n[3], B=-1, bPickA=ieq(g, n[0], 8)))  # #2341: on the board's spot
    put(g, "BunSausage", b, -1)
    plain = g.branch(g.op("Greater_IntInt", A=n[1], B=0))
    g.set("ShareW", -1)
    state, i, inner = g.loop(g.get("SState"))
    g.branch(both(g, ieq(g, state, 4), ieq(g, g.get("ShareW"), -1)))
    g.set("ShareW", i)
    g.exec = inner
    none = g.branch(g.op("GreaterEqual_IntInt", A=g.get("ShareW"), B=0))
    claimed = g.get("ShareW")
    put(g, "SState", claimed, 3)
    put(g, "SCook", claimed, g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=n[1]), B=10.0))
    for var, value in (("SBites", 0), ("SPlate", -1), ("SFrom", -1), ("SHeat", 0.0)):
        put(g, var, claimed, value)
    put(g, "BunSausage", b, claimed)
    join(g, g.exec, plain, none)
    # its place: lying loose where the row says, or in the middle of the room's plate (not while our hand holds it)
    thing = g.item(g.get("Buns"), b)
    g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=thing)))
    not_loose = g.branch(ieq(g, n[0], 7))
    g.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, bSweep=False, bTeleport=True,
          NewLocation=g.op("MakeVector", X=g.op("Conv_IntToDouble", InInt=n[4]), Y=g.op("Conv_IntToDouble", InInt=n[5]),
                           Z=g.op("Conv_IntToDouble", InInt=n[6])),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("Conv_IntToDouble", InInt=n[7])))
    h = g.fork(not_loose, g.y + 300)
    # #2341: on the cutting board's spot (in its frame, as BP_LundenSandwich's BoardSpots; not riding it, as on a plate)
    not_board = h.branch(ieq(h, n[0], 8))
    boards = h.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=h.get("BoardTag"))
    h.branch(h.op("Greater_IntInt", A=h.pure(AL + "Array_Length", TargetArray=boards), B=0))
    board = local_value(h, "OnBoard", ACTOR, parent(h, h.item(boards, 0)))
    h.branch(valid(h, board))
    h.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    h.run("Actor:K2_SetActorLocationAndRotation", target=thing, bSweep=False, bTeleport=True,
          NewLocation=h.op("TransformLocation", T=h.pure("Actor:GetTransform", target=board),
                           Location=h.item(h.get("BoardSpots"), h.op("Clamp", Value=n[3], Min=0, Max=BOARD_SPOTS - 1))),
          NewRotation=h.pure("Actor:K2_GetActorRotation", target=board))
    h = h.fork(not_board, h.y + 300)
    h.branch(ieq(h, n[0], 4))
    dish = local_value(h, "Dish", ACTOR, pp.out(h.run(me + ":PlateActor", Index=n[3]), "Plate"))
    h.branch(valid(h, dish))
    h.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    h.run("Actor:K2_SetActorLocationAndRotation", target=thing, bSweep=False, bTeleport=True,
          NewLocation=h.op("TransformLocation", T=h.pure("Actor:GetTransform", target=dish), Location=h.op("MakeVector", X=0, Y=0, Z=PLATE_LIFT)),
          NewRotation=h.pure("Actor:K2_GetActorRotation", target=dish))
    g.fork(no_row, g.y + 600).run(AL + "Array_Add", TargetArray=g.get("ShareFree"), NewItem=b)
    g.exec = done
    # the buns without a row: the bag's last ones are in it, the rest gone; without the room's bag the game keeps what is in
    # its own
    free = g.pure(AL + "Array_Length", TargetArray=g.get("ShareFree"))
    b, k, loop_done = g.loop(g.get("ShareFree"))
    bag = g.op("GreaterEqual_IntInt", A=buns, B=0)
    inside = either(g, both(g, bag, g.op("GreaterEqual_IntInt", A=k, B=g.op("Subtract_IntInt", A=free, B=buns))),
                    both(g, g.op("Not_PreBool", A=bag), ieq(g, g.item(g.get("BunState"), b), 0)))
    put(g, "BunState", b, g.op("SelectInt", A=0, B=2, bPickA=inside))
    put(g, "BunSausage", b, -1)
    put(g, "BunBites", b, 0)
    put(g, "BunPlate", b, -1)
    put(g, "BunBoard", b, -1)
    g.exec = loop_done
    no_bag = g.branch(g.op("GreaterEqual_IntInt", A=buns, B=0))
    g.set("BagOpen", string_eq(g, g.item(head, 5), "1"))
    join(g, g.exec, no_bag)
    no_pack = g.branch(g.op("GreaterEqual_IntInt", A=pack, B=0))
    g.set("PackOpen", string_eq(g, g.item(head, 3), "1"))
    join(g, g.exec, no_pack)
    g.run(me + ":ShowCounts")
    g.set("ShareSent", pp.out(g.run(me + ":SausageReport"), "Text"))  # (what the room says is no news to tell it)
    g.run(me + ":SaveSausages")
    g.set("ShareApplied", g.op("Add_IntInt", A=g.get("ShareApplied"), B=1))
    g.run(K + "PrintString", InString=g.pure(KL + "Concat_StrStr", A="LUNDEN_SAUSAGES_SHARED ", B=g.get("ShareRevText")),
          bPrintToScreen=False, bPrintToLog=True)
    g.fork(offline, g.y + 900).set("ShareLive", False)

    # SyncSharedSausages(): the shared room's table, five times a second (BeginPlay's timer); then what changed here
    g, _ = pp.function(bp, "SyncSharedSausages")
    g.branch(g.get("Loaded"))
    shared, missing = room(g)
    offline = g.branch(g.get("Joined", ROOM, shared))
    g.run(me + ":ApplySharedSausages", Packet=g.get("Previous", ROOM, shared))
    g.run(me + ":ShareSausages")
    off = g.fork(missing, g.y + 400)
    join(off, off.exec, offline)
    off.set("ShareLive", False)


def build_blueprint():
    # #3334: build_grill.py whole (BP_LundenGrill's interface); of the shared modules only the parts this builder uses
    signature = source_parts.signature((Path(__file__), Path(__file__).with_name("build_grill.py"),
                                        Path(__file__).resolve().parents[1] / "sandwich-contract.json"),  # (#2341: BOARD_SPOTS)
                                       (Path(grill_food_effects.__file__),  # (#2873: the sizzle)
                                        Path(pad_input.__file__),  # (#2341: PackKeys)
                                        Path(__file__).with_name("build_network_peers.py"), Path(__file__).with_name("build_network.py"),
                                        Path(__file__).with_name("say_hud.py"), Path(pp.__file__)))
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    have = bp and pp.ASSETS.get_metadata_tag(bp, STAMP)
    if bp and source_parts.matches(PATH, have, signature) and "--force" not in sys.argv:
        return bp.generated_class(), have
    if bp and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature, "sausages"):
        return bp.generated_class(), pp.ASSETS.get_metadata_tag(bp, STAMP)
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
    grill = grill_class()
    wanted = variables(grill)
    wanted["FindAt"] = pp.REAL  # #3318: next FindFixtures retry
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    pad_input.add_pad_active(bp)  # #2341: the opening notice's key name (UseSausages, PackKeys)
    helpers(bp, me, grill)
    save_functions(bp, me)
    count_function(bp)
    counts(bp, me)
    use(bp, me, grill)
    eat(bp, me)
    tick(bp, me, grill)
    share_functions(bp, me)  # #2341
    pack_keys(bp, me)  # #2341: closing the pack and the bag again
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":FindFixtures")
    g.run(me + ":RestoreSausages")
    g.run(K + "K2_SetTimer", FunctionName="SyncSharedSausages", Time=0.2, bLooping=True)  # #2341
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickSausages", Delta=pp.out(tick_event, "DeltaSeconds"))
    g.run(me + ":PackKeys")  # #2341
    pp.event(g, bp, "Add Event|Event EndPlay", "ReceiveEndPlay", 1000)
    g.run(me + ":SaveSausages")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class(), signature


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def rustle():
    """#2341: the waste's baked sfx.rustle (build_waste.py, built before this)."""
    sound = u.load_asset(RUSTLE)
    if not sound:
        raise RuntimeError("Missing " + RUSTLE + " (build_waste.py)")
    return sound


def box_of(store):
    return u.Vector(*store["min"]), u.Vector(*store["max"])


def board_spec(interaction):
    """#2341: the cutting board's carry id and its spots in its own frame, as build_sandwich.py has them (the
    sandwich contract's board spots on its grab box's top, LIFT_CM over it): a bun the room lays on spot k lies there."""
    item = next(i for i in interaction["carry"]["items"] if i["id"].startswith("furn_life_boardRack_"))
    grab = item["grab"]
    top = grab["centre"][2] + grab["half"][2] + BOARD_LIFT_CM
    return {"id": item["id"], "spots": [[x, y, top] for x, y, _ in BOARD_CONTRACT["board"]["spots"]]}


def build_level(cls, spec, appliances, plates, board):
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
    by_id = {a.get_actor_label(): a for a in actors.get_all_level_actors() if a.tags}
    for actor in by_id.values():
        if isinstance(actor, u.StaticMeshActor):
            component = actor.static_mesh_component
            component.set_mobility(u.ComponentMobility.MOVABLE)
            component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    control = actors.spawn_actor_from_class(cls, u.Vector())
    control.set_actor_label("L1007 sausages")
    control.tags = [u.Name("lunden:sausages")]

    def thing(row, part_ids):
        anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*row["location"]), rotator(row["axes"]))
        anchor.set_actor_label(row["id"])
        anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        found = []
        for id_ in part_ids:
            actor = by_id[id_]
            attach(actor, anchor)
            actor.set_actor_hidden_in_game(True)
            found.append(actor)
        pick = row["pick"]
        box = visibility_pick(actors, anchor, row["id"] + " grab", "carry:" + row["id"], pick["centre"], [max(2.0, a) for a in pick["halfCm"]])
        box.set_actor_enable_collision(False)
        return anchor, box, found

    sausages, s_boxes, s_parts = [], [], []
    for row in spec["sausages"]:
        anchor, box, found = thing(row, row["parts"])
        if len(found) != 1:
            raise RuntimeError(f"{row['id']}: one part expected (src/sausagemodels.js sausage), got {len(found)}")
        sausages.append(anchor)
        s_boxes.append(box)
        s_parts.append(found[0])
    buns, b_boxes, b_parts, part_of, links = [], [], [], [], []
    for j, row in enumerate(spec["buns"]):
        anchor, box, found = thing(row, [*row["parts"], row["link"]])
        buns.append(anchor)
        b_boxes.append(box)
        links.append(found[-1])
        b_parts.extend(found[:-1])
        part_of.extend([j] * (len(found) - 1))
    fridge, pantry = box_of(spec["fridge"]), box_of(spec["pantry"])
    n = len(spec["sausages"])
    values = {
        "Sausages": sausages, "SBoxes": s_boxes, "SParts": s_parts, "SState": [0] * n, "SCook": [0.0] * n, "SBites": [0] * n,
        "SGrill": [0] * n, "SSpot": [0] * n, "SPlate": [-1] * n, "SFrom": [-1] * n, "SHeat": [0.0] * n,  # #2341
        "PlateTags": [u.Name("carry:" + i) for i in plates], "PlateIds": plates, "RustleSound": rustle(),
        "Buns": buns, "BunBoxes": b_boxes, "BunParts": b_parts, "BunPartOf": part_of, "BunLinks": links,
        "BunState": [0] * len(buns), "BunSausage": [-1] * len(buns), "BunBites": [0] * len(buns), "BunPlate": [-1] * len(buns),
        "BunBoard": [-1] * len(buns), "BoardTag": u.Name("carry:" + board["id"]), "BoardSpots": board["spots"],  # #2341
        "Spots1": [u.Vector(*v) for v in spec["grills"]["courtyard"]], "Spots2": [u.Vector(*v) for v in spec["grills"]["patio"]],
        "SpotYaw": float(spec["grills"]["yaw"]),
        "PackTag": u.Name("carry:" + spec["pack"]), "BagTag": u.Name("carry:" + spec["bag"]),
        "FridgeMin": fridge[0], "FridgeMax": fridge[1], "PantryMin": pantry[0], "PantryMax": pantry[1],
        "Seconds": float(spec["seconds"]), "BurnAt": float(spec["burnAt"]), "Rate": float(spec["rate"]),
        "Raw": u.LinearColor(*spec["colours"]["raw"], 1.0), "Grilled": u.LinearColor(*spec["colours"]["grilled"], 1.0),
        "Burnt": u.LinearColor(*spec["colours"]["burnt"], 1.0),
        "SausageBites": int(spec["bites"]["sausage"]), "BunBitesMax": int(spec["bites"]["bun"]),
        "Texts": [spec["texts"][t] for t in TEXTS],
        "PackLinkTags": [u.Name(f"{spec['pack']}__{i + 1}") for i in range(n)],  # (src/sausagemodels.js: the links first)
        "BagLinkTags": [u.Name(f"{spec['bag']}__{i + 1}") for i in range(len(buns))], **OPEN_TEXTS,
        "TextPanOff": PAN_TEXTS["panOff"], "TextPanBusy": PAN_TEXTS["panBusy"],  # #3156
        "TraySpots": [u.Vector(*s["location"]) for s in appliances["oven"]["spots"]],  # #2341
        "TraySpotRot": rotator(appliances["oven"]["spots"][0]["axes"]),
        "BasketSpots": [u.Vector(*v) for v in appliances["airFryer"]["spots"]], "BasketYaw": float(appliances["airFryer"]["yaw"]),
        "OvenRate": float(appliances["oven"]["rate"]), "FryerRate": float(appliances["airFryer"]["rate"]),
        **STORE_TEXTS,
    }
    values["BoardSpots"] = [u.Vector(*v) for v in values["BoardSpots"]]
    for name, value in values.items():
        control.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    interaction = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]
    spec = interaction["sausages"]
    appliances = {name: interaction[name]["sausage"] for name in ("oven", "airFryer")}  # #2341
    plates = list(interaction["microwave"]["plates"])  # #2341: the kitchen's plates (export-microwave.js)
    board = board_spec(interaction)  # #2341: a bun the room lays on the cutting board
    cls, signature = build_blueprint()
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_sausages.umap"
    stamp = level.with_name("build-stamp-sausages.json")
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec, "appliances": appliances,
              "plates": plates, "board": board}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_SAUSAGES_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_SAUSAGES_BUILD_OK (unchanged)")
            return
    build_level(cls, spec, appliances, plates, board)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_SAUSAGES_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
