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
grate every 0.9 s (grill_food_effects.py). Not ported: the rustle and chew sounds, the pack's
and the bag's opening and their counts shown, the oven and air fryer for sausages (src/cookstores.js), the hot-dog score.
#3156: a sausage in the hand, E on the frying pan (or the hob) with the pan on the hob and nothing in it, goes into the pan
(src/eggs.js fryingPan store; "Ställ stekpannan på hällen först" / "Stekpannan är upptagen"), rides it and fries while the
hob is on (cookRate('sausage', 'pan'), sizzling every 0.8 s); E with an empty hand on the pan takes it out. SState 5, saved.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import say_hud  # noqa: E402
import tracked_assets  # noqa: E402
import grill_food_effects  # noqa: E402  #2873: the sizzle on a burning grill
from build_pilot_doors import attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenSausages"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_sausages"
GRILL = "/Game/Lunden/Outdoor/BP_LundenGrill"
HOB = "/Game/Lunden/Kitchen/BP_LundenHob"  # #3156: the frying pan on the hob (build_hob.py, built before this)
OVEN = "/Game/Lunden/Kitchen/BP_LundenOven"  # #3156: its tick tells the hob the pan is busy (build_oven.py SausageInPan)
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
PAN_TEXTS = {"panOff": "Ställ stekpannan på hällen först", "panBusy": "Stekpannan är upptagen"}  # src/eggs.js fryingPan refuse
FUNCTIONS = ("Refuse", "FindFixtures", "Held", "Inside", "GrillOf", "GrillIndex", "SpotRel", "FreeSpot", "AimedGrill", "BunAt",
             "SausageOf", "BunOf", "FirstIn", "Ride", "InPan", "SaveSausages", "RestoreSausages", "UseSausages", "EatSausages",
             "TickSausages")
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
        "Profile": pp.STRING, "Loaded": pp.BOOL, "NextSave": pp.REAL, "Cooking": pp.BOOL,
        # #3156: the hob (its pan) and the oven, a sausage lying / frying in the pan, the sizzle's clock and count
        "Hob": pp.BP.get_object_reference_type(hob_class()), "Oven": pp.BP.get_object_reference_type(oven_class()),
        "AnyInPan": pp.BOOL, "Frying": pp.BOOL, "PanSizzleT": pp.REAL, "PanSizzles": pp.INT,
        "TextPanOff": pp.STRING, "TextPanBusy": pp.STRING,
        # #2873: a sausage grills on a burning kettle (the last one seen), the grill sizzle's clock and count
        "SizzleGrill": typed, "GrillSizzling": pp.BOOL, "GrillSizzleT": pp.REAL, "GrillSizzles": pp.INT,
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
    g.run(AL + "Array_Clear", TargetArray=g.get("Grills"))
    found, _, done = g.loop(g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=pp.class_path(GRILL)))
    kettle = g.cast(found, ["CastToActor"], u.Actor.static_class(), grill)
    g.run(AL + "Array_Add", TargetArray=g.get("Grills"), NewItem=kettle)
    g.exec = done
    # #3156: the hob (the frying pan) and the oven
    for var, path, cls in (("Hob", HOB, hob_class()), ("Oven", OVEN, oven_class())):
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

    # #3156: InPan() -> Index: the sausage lying in the frying pan, or -1
    g, _ = pp.function(bp, "InPan", [], [("Index", pp.INT)])
    state, i, done = g.loop(g.get("SState"))
    g.branch(ieq(g, state, IN_PAN))
    g.ret(Index=i)
    g.exec = done
    g.ret(Index=-1)


FIELDS_S = (("SState", "state", pp.INT), ("SCook", "cook", pp.REAL), ("SBites", "bites", pp.INT), ("SGrill", "grill", pp.INT),
            ("SSpot", "spot", pp.INT))
FIELDS_B = (("BunState", "state", pp.INT), ("BunSausage", "sausage", pp.INT), ("BunBites", "bites", pp.INT))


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
            if var == "BunSausage":
                value = g.op("Add_IntInt", A=value, B=1)  # (0: none)
            number = value if kind == pp.REAL else g.op("Conv_IntToDouble", InInt=value)
            g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, prefix, i, field), Value=number)
        g.exec = done
    g.run(MAP + "Map_Add", TargetMap=row, Key=KEY + "hotdogs", Value=g.op("Conv_IntToDouble", InInt=g.get("Hotdogs")))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # RestoreSausages(): what the profile kept (missing = in the pack / the bag, raw, whole)
    g, _ = pp.function(bp, "RestoreSausages")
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
                if var == "BunSausage":
                    value = g.op("Subtract_IntInt", A=value, B=1)
            put(g, var, i, value)
        g.exec = done
    g.set("Hotdogs", g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=KEY + "hotdogs"), "Value")))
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

    y = 500
    # 1. an empty hand on the pack (the bag) put down outside the fridge (the pantry): one sausage (bun) into the hand
    #    (src/cooking.js dispense)
    for box, thing, lo, hi, buns, states, roots, boxes, empty in (
            ("PackBox", "Pack", "FridgeMin", "FridgeMax", False, "SState", "Sausages", "SBoxes", "packEmpty"),
            ("BagBox", "Bag", "PantryMin", "PantryMax", True, "BunState", "Buns", "BunBoxes", "bagEmpty")):
        a = g.branch(both(g, g.op("Not_PreBool", A=has), same(g, hit, g.get(box)), valid(g, g.get(thing)),
                          g.op("Not_PreBool", A=g.pure(me + ":Inside", result="Yes", Location=g.pure(
                              "Actor:K2_GetActorLocation", target=g.get(thing)), Min=g.get(lo), Max=g.get(hi)))))
        first = g.node_of(me + ":FirstIn", Buns=buns)
        index = pp.out(first, "Index")
        left = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
        put(g, states, index, 1)
        if not buns:
            put(g, "SCook", index, 0.0)
            put(g, "SBites", index, 0)
        else:
            put(g, "BunSausage", index, -1)
            put(g, "BunBites", index, 0)
        root = g.item(g.get(roots), index)
        g.run("Actor:K2_SetActorLocation", target=root, NewLocation=g.op("Add_VectorVector", A=g.pure(
            "Actor:K2_GetActorLocation", target=g.get(thing)), B=g.op("MakeVector", X=0, Y=0, Z=LIFT_CM)), bSweep=False, bTeleport=True)
        g.run("Actor:SetActorScale3D", target=root, NewScale3D=g.op("MakeVector", X=1, Y=1, Z=1))
        g.run(me + ":SaveSausages")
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
    # 2. a sausage in the hand
    s = g.node_of(me + ":SausageOf", Thing=held)
    i = pp.out(s, "Index")
    b = g.branch(both(g, has, g.op("GreaterEqual_IntInt", A=i, B=0)))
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
    g, p = pp.function(bp, "EatSausages", [("Held", ACTOR)], [("Used", pp.BOOL), ("Gone", pp.BOOL)])
    i = pp.out(g.node_of(me + ":SausageOf", Thing=p["Held"]), "Index")
    other = g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    cooked = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("SCook"), i), B=g.get("Seconds")))
    put(g, "SBites", i, g.op("Add_IntInt", A=g.item(g.get("SBites"), i), B=1))
    left = g.branch(g.op("Less_IntInt", A=g.item(g.get("SBites"), i), B=g.get("SausageBites")))
    g.run(me + ":SaveSausages")
    g.ret(Used=True)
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
    left = g.branch(g.op("Less_IntInt", A=g.item(g.get("BunBites"), j), B=g.get("BunBitesMax")))
    g.run(me + ":SaveSausages")
    g.ret(Used=True)
    e = g.fork(left, 1300)
    put(e, "BunState", j, 2)
    inside = e.item(e.get("BunSausage"), j)
    plain = e.branch(e.op("GreaterEqual_IntInt", A=inside, B=0))
    put(e, "SState", inside, 4)
    e.set("Hotdogs", e.op("Add_IntInt", A=e.get("Hotdogs"), B=1))  # (src/cooking.js eat: life.bump('hotdogs'))
    join(e, e.exec, plain)
    e.run(me + ":SaveSausages")
    e.ret(Used=True, Gone=True)
    g.fork(none, 1600).ret(Used=False)


def tick(bp, me, grill):
    gp = grill.get_path_name()
    g, p = pp.function(bp, "TickSausages", [("Delta", pp.REAL)])
    delta = p["Delta"]
    def ready():
        return both(g, valid(g, g.get("Pack")), valid(g, g.get("Bag")),
                    g.op("GreaterEqual_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("Grills")), B=2),
                    g.op("Greater_IntInt", A=g.pure(AL + "Array_Length", TargetArray=g.get("SMids")), B=0))
    missing = g.branch(ready())
    f = g.fork(missing, 2400)
    f.run(me + ":FindFixtures")
    join(g, g.exec, f.exec)
    g.branch(ready())  # (the levels stream in their own order: nothing until all are there)
    g.set("Food1", 0)
    g.set("Food2", 0)
    g.set("Cooking", False)
    g.set("AnyInPan", False)
    g.set("Frying", False)
    g.set("GrillSizzling", False)
    top = g.op("Add_DoubleDouble", A=g.get("BurnAt"), B=g.get("Seconds"))
    root, i, done = g.loop(g.get("Sausages"))
    held = g.pure(me + ":Held", result="Yes", Thing=root)
    # taken off its grate into the hand (src/life.js take): out
    taken = g.branch(both(g, either(g, ieq(g, g.item(g.get("SState"), i), 2), ieq(g, g.item(g.get("SState"), i), IN_PAN)), held))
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
    # what shows: out or on a grate (the hand shows every part of a thing it shows; the TargetPoint root and the box never)
    state = g.item(g.get("SState"), i)
    shown = either(g, ieq(g, state, 1), ieq(g, state, 2), ieq(g, state, IN_PAN))
    g.run("Actor:SetActorHiddenInGame", target=root, bNewHidden=True)
    box = g.item(g.get("SBoxes"), i)
    g.run("Actor:SetActorHiddenInGame", target=box, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=both(g, shown, g.op("Not_PreBool", A=held)))
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("SParts"), i), bNewHidden=g.op("Not_PreBool", A=shown))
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
    op = oven_class().get_path_name()
    no_oven = g.branch(valid(g, g.get("Oven")))
    g.set("SausageInPan", g.get("AnyInPan"), op, g.get("Oven"))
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


def colour(g, cook):
    """src/sausagemodels.js sausageColor: RAW.lerp(GRILLED, min(1, cook / seconds)).lerp(BURNT, clamp((cook - burnAt) / seconds))."""
    k = g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=cook, B=g.get("Seconds")))
    b = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=g.get("BurnAt")), B=g.get("Seconds")),
             Min=0, Max=1)
    return g.op("LinearColorLerp", A=g.op("LinearColorLerp", A=g.get("Raw"), B=g.get("Grilled"), Alpha=k), B=g.get("Burnt"), Alpha=b)


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"), Path(__file__).with_name("build_grill.py"),
               Path(grill_food_effects.__file__))  # (#2873: the sizzle)
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)
    signature = hashlib.sha256(code).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class(), signature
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
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    helpers(bp, me, grill)
    save_functions(bp, me)
    use(bp, me, grill)
    eat(bp, me)
    tick(bp, me, grill)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":FindFixtures")
    g.run(me + ":RestoreSausages")
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickSausages", Delta=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "Add Event|Event EndPlay", "ReceiveEndPlay", 1000)
    g.run(me + ":SaveSausages")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class(), signature


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def box_of(store):
    return u.Vector(*store["min"]), u.Vector(*store["max"])


def build_level(cls, spec):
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
        "SGrill": [0] * n, "SSpot": [0] * n,
        "Buns": buns, "BunBoxes": b_boxes, "BunParts": b_parts, "BunPartOf": part_of, "BunLinks": links,
        "BunState": [0] * len(buns), "BunSausage": [-1] * len(buns), "BunBites": [0] * len(buns),
        "Spots1": [u.Vector(*v) for v in spec["grills"]["courtyard"]], "Spots2": [u.Vector(*v) for v in spec["grills"]["patio"]],
        "SpotYaw": float(spec["grills"]["yaw"]),
        "PackTag": u.Name("carry:" + spec["pack"]), "BagTag": u.Name("carry:" + spec["bag"]),
        "FridgeMin": fridge[0], "FridgeMax": fridge[1], "PantryMin": pantry[0], "PantryMax": pantry[1],
        "Seconds": float(spec["seconds"]), "BurnAt": float(spec["burnAt"]), "Rate": float(spec["rate"]),
        "Raw": u.LinearColor(*spec["colours"]["raw"], 1.0), "Grilled": u.LinearColor(*spec["colours"]["grilled"], 1.0),
        "Burnt": u.LinearColor(*spec["colours"]["burnt"], 1.0),
        "SausageBites": int(spec["bites"]["sausage"]), "BunBitesMax": int(spec["bites"]["bun"]),
        "Texts": [spec["texts"][t] for t in TEXTS],
        "TextPanOff": PAN_TEXTS["panOff"], "TextPanBusy": PAN_TEXTS["panBusy"],  # #3156
    }
    for name, value in values.items():
        control.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]["sausages"]
    cls, signature = build_blueprint()
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_sausages.umap"
    stamp = level.with_name("build-stamp-sausages.json")
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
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
    build_level(cls, spec)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_SAUSAGES_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
