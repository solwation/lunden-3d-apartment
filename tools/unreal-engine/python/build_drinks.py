"""Build L1007's cold drink chain (#2641): the milk carton from the fridge, poured into a drinking glass and drunk.

    run-python.ps1 tools/unreal-engine/python/build_drinks.py [<measurements.json>] [--force | --check]

measurements.json interaction.drinks (export-drinks.js) carries the web's milk carton at home on its fridge shelf (src/milk.js)
and the milk in each drinking glass of the glass cabinet at `steps` levels (drinks.js GlassLiquid). This builder copies the
imported l1007-drinks level to Generated/Kitchen/Level_l1007_drinks and gives it one BP_LundenDrinks actor that owns the
rules of src/dishes.js pourIn / drink and src/milk.js:
  UseDrinks(Hit, Held, HasHeld) -> Used
                 called by BPC_LundenHand.TryUse after the hob (build_hand.py): the carton in the hand aimed at a glass that
                 stands out pours LIFE.drink.pourMl ml (what is left, never over the brim): "Mjölken är slut",
                 "Dricksglaset är fullt".
  DrinkHeld(Held) -> Used
                 called by BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, the web's "Dricka") while no lamp is
                 held: a sip of LIFE.drink.sip ml from the glass in the hand ("Dricksglaset är tomt"); a milk sip leaves a
                 film, so the glass becomes dirty (BPC_LundenDishes.Soil, #2651).
  UpdateDrinks() every frame: each glass shows the milk level nearest its amount, hidden while the glass is (a pocket).
  TickMilk() every frame (#2912, src/milk.js wasteKind / discard / idle): the empty carton's root component carries
                 the tag waste:package, so BP_LundenWaste takes it into Förpackningar; a thrown carton (BP_LundenWaste's Throws / LastThrown;
                 the hand sends it home) is away: hidden and out of reach, full again, until the fridge
                 door is next opened after being shut, when it stands on its shelf.
Save: the active player's KitchenValues keep l1007.drinks.milk (ml in the carton; missing = full, as the web's keepState
null), l1007.drinks.away (1 while thrown away; missing = 0) and l1007.drinks.<glass id> (ml of milk; missing = empty). Återställ hemmet clears KitchenValues: a full carton and
empty glasses, as the web's restock. The hand's own save keeps the carton's place. Build before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
from build_pilot_doors import DOOR, attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
import coffee_milk  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenDrinks"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_drinks"
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
HAND = pp.class_path("/Game/Lunden/Player/BPC_LundenHand")
COFFEE = pp.class_path("/Game/Lunden/Kitchen/BP_LundenCoffee")  # #2835: coffee cup sips through DrinkHeldCoffee
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
KEY = "l1007.drinks."
DIRTY = 2  # items.js clean: a milk sip leaves a film (src/dishes.js drink: 'dirty')
VARIABLES = {"Carton": ACTOR, "CartonBox": ACTOR, "CartonTag": pp.NAME, "GlassTags": pp.array(pp.NAME),
             "GlassIds": pp.array(pp.STRING), "GlassBoxes": pp.array(ACTOR), "Glasses": pp.array(ACTOR),
             "LiquidRoots": pp.array(ACTOR), "Levels": pp.array(ACTOR), "GlassMl": pp.array(pp.REAL), "MilkMl": pp.REAL,
             "MilkFull": pp.REAL, "GlassCap": pp.REAL, "PourMl": pp.REAL, "SipMl": pp.REAL, "SipSeconds": pp.REAL,
             "Steps": pp.INT, "EmptyText": pp.STRING, "FullText": pp.STRING, "CupFullText": pp.STRING, "DrainedText": pp.STRING,
             "LastRefusal": pp.STRING, "Profile": pp.STRING, "Loaded": pp.BOOL, "NextSip": pp.REAL, "Sips": pp.INT,
             "Pours": pp.INT, "Found": pp.INT, "Got": pp.REAL, "Shown": pp.INT,
             # #2912: the thrown-away carton and the fridge door that brings it back
             "FridgeTag": pp.NAME, "Fridge": ACTOR, "Away": pp.BOOL, "FridgeWas": pp.BOOL, "Discards": pp.INT,
             "Restocks": pp.INT, "SeenThrows": pp.INT}
FUNCTIONS = ("Refuse", "FindGlass", "FindBox", "Setup", "SaveDrinks", "UpdateDrinks", "UseDrinks", "DrinkHeld",
             "FridgeOpen", "ShowCarton", "TickMilk")
PACKAGE = "waste:package"  # build_waste.py's hook: a held thing with this tag is package waste
WASTE = pp.class_path("/Game/Lunden/Kitchen/BP_LundenWaste")
TAGS = "/Script/Engine.ActorComponent"


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def key_of(g, glass_id):
    return g.pure(S + "Concat_StrStr", A=KEY, B=glass_id)


def build_functions(bp, me):
    pp.variables(bp, {"Hand": pp.BP.get_object_reference_type(u.load_class(None, HAND))})
    door_class = u.load_class(None, DOOR)
    # FridgeOpen() -> Open: the fridge door's state (its TargetOpen; false until found)
    g, _ = pp.function(bp, "FridgeOpen", [], [("Open", pp.BOOL)])
    missing = g.branch(valid(g, g.get("Fridge")))
    typed = g.cast(g.get("Fridge"), ["CastToActor"], u.Actor.static_class(), door_class)
    g.ret(Open=g.get("TargetOpen", door_class.get_path_name(), typed))
    g.fork(missing, 300).ret(Open=False)

    # ShowCarton(): the carton's parts hidden and its grab box out of reach while it is away (Milk.discard: not visible)
    g, _ = pp.function(bp, "ShowCarton")
    g.branch(valid(g, g.get("Carton")))
    g.run("Actor:SetActorEnableCollision", target=g.get("CartonBox"), bNewActorEnableCollision=g.op("Not_PreBool", A=g.get("Away")))
    part, _, _ = g.loop(g.pure("Actor:GetAttachedActors", target=g.get("Carton"), result="OutActors", bResetArray=True,
                               bRecursivelyIncludeAttachedActors=True))
    g.branch(g.op("NotEqual_ObjectObject", A=part, B=g.get("CartonBox")))
    g.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=g.get("Away"))
    # Refuse(Text): the web's blocked action (its prompt text; Unreal has no refusal line yet, #2874), kept for tests
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)

    # FindGlass(Thing) -> Index: which drinking glass the actor is, or -1
    for name, array in (("FindGlass", "Glasses"), ("FindBox", "GlassBoxes")):
        g, p = pp.function(bp, name, [("Thing", ACTOR)], [("Index", pp.INT)])
        g.set("Found", -1)
        invalid = g.branch(valid(g, p["Thing"]))
        thing, k, done = g.loop(g.get(array))
        g.branch(g.op("EqualEqual_ObjectObject", A=thing, B=p["Thing"]))
        g.set("Found", k)
        end = merge(g, [done, invalid], 600)
        end.ret(Index=end.get("Found"))

    # Setup(): a looping timer until the kitchen's glasses and the carton are loaded and the active profile is known:
    # each glass's milk rides with it (the liquid root snaps onto the glass), then the saved amounts come back
    g, _ = pp.function(bp, "Setup")
    found = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=g.get("CartonTag"))
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=found), B=0))
    g.set("CartonBox", g.item(found, 0))
    g.set("Carton", g.pure("Actor:GetAttachParentActor", target=g.get("CartonBox")))
    fridges = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=g.get("FridgeTag"))
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=fridges), B=0))
    g.set("Fridge", g.item(fridges, 0))
    g.run(A + "Array_Clear", TargetArray=g.get("GlassBoxes"))
    g.run(A + "Array_Clear", TargetArray=g.get("Glasses"))
    tag, _, done = g.loop(g.get("GlassTags"))
    boxes = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    g.run(A + "Array_Add", TargetArray=g.get("GlassBoxes"), NewItem=g.item(boxes, 0))
    g.run(A + "Array_Add", TargetArray=g.get("Glasses"), NewItem=g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0)))
    g = g.fork(done, 700)
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Glasses")),
                  B=g.pure(A + "Array_Length", TargetArray=g.get("GlassTags"))))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Setup")
    values = g.get("KitchenValues", SAVE, saved)
    milk = g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + "milk")
    g.set("MilkMl", g.op("FClamp", Value=g.op("SelectFloat", A=pp.out(milk, "Value"), B=g.get("MilkFull"), bPickA=pp.out(milk, "ReturnValue")),
                         Min=0, Max=g.get("MilkFull")))
    # #2912: thrown away (Milk.loadKeep away): hidden until the fridge is next opened after being shut
    g.set("Away", g.op("Greater_DoubleDouble", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + "away"), "Value"), B=0.5))
    g.set("FridgeWas", pp.out(g.run(me + "FridgeOpen"), "Open"))
    g.run(me + "ShowCarton")
    glass, k, done = g.loop(g.get("Glasses"))
    g.run("Actor:K2_AttachToActor", target=g.item(g.get("LiquidRoots"), k), ParentActor=glass, LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    amount = g.node_of(MAP + "Map_Find", TargetMap=values, Key=key_of(g, g.item(g.get("GlassIds"), k)))
    put(g, "GlassMl", k, g.op("FClamp", Value=pp.out(amount, "Value"), Min=0, Max=g.get("GlassCap")))
    g = g.fork(done, 1100)
    g.set("Loaded", True)  # (UpdateDrinks shows the levels on the next tick)

    # SaveDrinks(): read the profile right before writing, so its other keys survive
    g, _ = pp.function(bp, "SaveDrinks")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)
    g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + "milk", Value=g.get("MilkMl"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + "away", Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("Away")))
    ident, k, done = g.loop(g.get("GlassIds"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=key_of(g, ident), Value=g.item(g.get("GlassMl"), k))
    g = g.fork(done, 500)
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # UpdateDrinks(): each glass shows the level nearest its milk (none when empty), nothing while the glass is in a
    # pocket (in the hand's SlotItems but not the held one: the hand hides it and everything attached to it)
    g, _ = pp.function(bp, "UpdateDrinks")
    g.branch(g.get("Loaded"))
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    g.branch(valid(g, hand))
    g.set("Hand", pp.cast_component(g, hand, HAND.rsplit(".", 1)[0]))
    glass, k, _ = g.loop(g.get("Glasses"))
    steps = g.get("Steps")
    fill = g.op("Divide_DoubleDouble", A=g.item(g.get("GlassMl"), k), B=g.get("GlassCap"))
    g.set("Shown", g.op("Clamp", Value=g.op("Round", A=g.op("Multiply_DoubleDouble", A=fill, B=g.op("Conv_IntToDouble", InInt=steps))),
                        Min=0, Max=steps))
    item = g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", HAND, g.get("Hand")),
                  ItemToFind=g.pure(S + "Conv_StringToName", InString=g.item(g.get("GlassIds"), k)))
    pocket = g.pure(A + "Array_Contains", TargetArray=g.get("SlotItems", HAND, g.get("Hand")), ItemToFind=item)
    hide_all = both(g, g.op("GreaterEqual_IntInt", A=item, B=0), pocket,
                    g.op("NotEqual_IntInt", A=item, B=g.get("Held", HAND, g.get("Hand"))))
    level, j = g.count(1, g.get("Steps"))
    index = g.op("Subtract_IntInt", A=g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=k, B=g.get("Steps")), B=level), B=1)
    hide = g.op("BooleanOR", A=hide_all, B=g.op("NotEqual_IntInt", A=level, B=g.get("Shown")))
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Levels"), index), bNewHidden=hide)

    # TickMilk(): the empty carton is package waste; thrown, it is away until the fridge is opened again (src/milk.js)
    g, _ = pp.function(bp, "TickMilk")
    g.branch(both(g, g.get("Loaded"), valid(g, g.get("Carton"))))
    # the tag goes on the carton's root component (an actor's own Tags cannot be reached from another actor's graph
    # here: the getter binds to self); BP_LundenWaste.KindOf reads the actor's and its root component's tags
    root = g.pure("Actor:K2_GetRootComponent", target=g.get("Carton"))
    tags = lambda h: h.get("ComponentTags", TAGS, root)  # noqa: E731
    # thrown into a bin (Milk.discard; BP_LundenWaste.LastThrown): a full carton again, away (out of sight and reach)
    # until the fridge opens
    waste_cls = u.load_class(None, WASTE)
    if not waste_cls:
        raise RuntimeError("Build the waste first (build_waste.py): the empty carton is thrown into its bins")
    found = g.pure(G + "GetActorOfClass", ActorClass=WASTE)
    no_waste = g.branch(valid(g, found))
    bins = g.cast(found, ["CastToActor"], u.Actor.static_class(), waste_cls)
    # a new throw since the last look (its Throws count), and it was the carton
    seen = g.branch(g.op("NotEqual_IntInt", A=g.get("Throws", WASTE, bins), B=g.get("SeenThrows")))
    g.set("SeenThrows", g.get("Throws", WASTE, bins))
    kept = g.branch(g.op("EqualEqual_ObjectObject", A=g.get("LastThrown", WASTE, bins), B=g.get("Carton")))
    g.run(A + "Array_RemoveItem", TargetArray=tags(g), Item=PACKAGE)
    g.set("Away", True)
    g.set("MilkMl", g.get("MilkFull"))
    g.set("FridgeWas", pp.out(g.run(me + "FridgeOpen"), "Open"))
    g.set("Discards", g.op("Add_IntInt", A=g.get("Discards"), B=1))
    g.run(me + "ShowCarton")
    g.run(me + "SaveDrinks")
    g = merge(g, [g.exec, kept, seen, no_waste], 400)
    # Milk.wasteKind: 'package' once empty (ml <= 0.5), else none
    full = g.branch(both(g, g.op("LessEqual_DoubleDouble", A=g.get("MilkMl"), B=0.5), g.op("Not_PreBool", A=g.get("Away"))))
    g.run(A + "Array_AddUnique", TargetArray=tags(g), NewItem=PACKAGE)
    f = g.fork(full, 600)
    f.run(A + "Array_RemoveItem", TargetArray=tags(f), Item=PACKAGE)
    g = merge(g, [g.exec, f.exec], 800)
    # Milk.idle: back on its shelf the next time the fridge is opened after being shut
    g.branch(g.get("Away"))
    open_ = pp.out(g.run(me + "FridgeOpen"), "Open")
    later = g.branch(both(g, open_, g.op("Not_PreBool", A=g.get("FridgeWas"))))
    g.set("Away", False)
    g.set("Restocks", g.op("Add_IntInt", A=g.get("Restocks"), B=1))
    g.run(me + "ShowCarton")
    g.run(me + "SaveDrinks")
    g = merge(g, [g.exec, later], 1000)
    g.set("FridgeWas", open_)

    # UseDrinks(Hit, Held, HasHeld) -> Used: the carton in the hand aimed at a glass standing out pours (dishes.js pourIn)
    g, p = pp.function(bp, "UseDrinks", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)], [("Used", pp.BOOL)])
    unready = g.branch(both(g, g.get("Loaded"), p["HasHeld"], valid(g, p["Hit"]),
                            g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Carton"))))
    k = pp.out(g.run(me + "FindBox", Thing=p["Hit"]), "Index")
    g.set("Found", k)
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    empty = g.branch(g.op("Greater_DoubleDouble", A=g.get("MilkMl"), B=0.5))
    held = g.item(g.get("GlassMl"), g.get("Found"))
    full = g.branch(g.op("Less_DoubleDouble", A=held, B=g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=0.5)))
    room = g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=g.item(g.get("GlassMl"), g.get("Found")))
    g.set("Got", g.op("FMin", A=g.get("PourMl"), B=g.op("FMin", A=room, B=g.get("MilkMl"))))
    put(g, "GlassMl", g.get("Found"), g.op("Add_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=g.get("Got")))
    g.set("MilkMl", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("MilkMl"), B=g.get("Got"))))
    g.set("Pours", g.op("Add_IntInt", A=g.get("Pours"), B=1))
    g.run(me + "SaveDrinks")
    g.run(me + "UpdateDrinks")
    g.ret(Used=True)
    r = g.fork(empty, 1500)
    r.run(me + "Refuse", Text=r.get("EmptyText"))
    r.ret(Used=True)
    r = g.fork(full, 1700)
    r.run(me + "Refuse", Text=r.get("FullText"))
    r.ret(Used=True)
    g.fork(unready, 1900).ret(Used=False)
    # #2913: not a drinking glass: a coffee cup that stands out takes milk (BP_LundenCoffee.PourMilk, cups.js pourFrom);
    # the carton loses what went in
    c = g.fork(other, 2100)
    coffee_cls = u.load_class(None, COFFEE)
    if not coffee_cls:
        raise RuntimeError("Build the coffee first (build_coffee.py): the milk pours into its cups")
    found_coffee = c.pure(G + "GetActorOfClass", ActorClass=COFFEE)
    no_coffee = c.branch(valid(c, found_coffee))
    as_coffee = c.cast(found_coffee, ["CastToActor"], u.Actor.static_class(), coffee_cls)
    poured = c.run(COFFEE + ":PourMilk", target=as_coffee, Hit=p["Hit"], MilkMl=c.get("MilkMl"))
    not_cup = c.branch(c.op("GreaterEqual_IntInt", A=pp.out(poured, "Cup"), B=0))
    refused = c.branch(c.op("Greater_DoubleDouble", A=pp.out(poured, "Poured"), B=0))
    c.set("MilkMl", c.op("FMax", A=0, B=c.op("Subtract_DoubleDouble", A=c.get("MilkMl"), B=pp.out(poured, "Poured"))))
    c.set("Pours", c.op("Add_IntInt", A=c.get("Pours"), B=1))
    c.run(me + "SaveDrinks")
    c.ret(Used=True)
    r = c.fork(refused, 2400)
    cup_full = r.branch(pp.out(poured, "Full"))
    r.run(me + "Refuse", Text=r.get("CupFullText"))  # Cup.blockedText
    r.ret(Used=True)
    r = r.fork(cup_full, 2550)
    r.run(me + "Refuse", Text=r.get("EmptyText"))
    r.ret(Used=True)
    merge(c, [not_cup, no_coffee], 2700).ret(Used=False)

    # DrinkHeld(Held) -> Used: a sip from the glass in the hand (dishes.js drink); a milk sip makes the glass dirty
    g, p = pp.function(bp, "DrinkHeld", [("Held", ACTOR)], [("Used", pp.BOOL)])
    unready = g.branch(g.get("Loaded"))
    k = pp.out(g.run(me + "FindGlass", Thing=p["Held"]), "Index")
    g.set("Found", k)
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    now = g.pure(G + "GetTimeSeconds")
    busy = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSip")))
    drained = g.branch(g.op("Greater_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=0.5))
    g.set("Got", g.op("FMin", A=g.get("SipMl"), B=g.item(g.get("GlassMl"), g.get("Found"))))
    left = g.op("Subtract_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=g.get("Got"))
    put(g, "GlassMl", g.get("Found"), g.op("SelectFloat", A=0, B=left, bPickA=g.op("Less_DoubleDouble", A=left, B=0.5)))
    g.set("Sips", g.op("Add_IntInt", A=g.get("Sips"), B=1))
    g.set("NextSip", g.op("Add_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("SipSeconds")))
    g.run(me + "SaveDrinks")
    g.run(me + "UpdateDrinks")
    # the milky film (#383): BPC_LundenDishes on the player's pawn makes the glass dirty and saves it
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    dishes = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=DISHES)
    none = g.branch(valid(g, dishes))
    typed = pp.cast_component(g, dishes, DISHES.rsplit(".", 1)[0])
    g.run(DISHES + ":Soil", target=typed, Id=g.item(g.get("GlassIds"), g.get("Found")), Level=DIRTY)
    g.ret(Used=True)
    g.fork(none, 1300).ret(Used=True)
    g.fork(busy, 1500).ret(Used=True)  # (still drinking: the click is taken)
    r = g.fork(drained, 1700)
    r.run(me + "Refuse", Text=r.get("DrainedText"))
    r.ret(Used=True)
    # #2835: not a drinking glass -> delegate held coffee cups to BP_LundenCoffee.DrinkHeldCoffee
    fallback = merge(g, [unready, other], 1900)
    coffee_cls = u.load_class(None, COFFEE)
    if coffee_cls:
        found_coffee = fallback.pure(G + "GetActorOfClass", ActorClass=COFFEE)
        no_coffee = fallback.branch(valid(fallback, found_coffee))
        as_coffee = fallback.cast(found_coffee, ["CastToActor"], u.Actor.static_class(), coffee_cls)
        coffee_sip = fallback.run(COFFEE + ":DrinkHeldCoffee", target=as_coffee, Held=p["Held"])
        fallback.ret(Used=pp.out(coffee_sip, "Used"))
        fallback.fork(no_coffee, 2200).ret(Used=False)
    else:
        fallback.ret(Used=False)


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(coffee_milk.__file__))
    signature = hashlib.sha256(b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if "--check" in sys.argv:
        raise RuntimeError(f"{PATH} is not built from this builder ({signature[:16]})")
    if not u.load_class(None, DISHES):
        raise RuntimeError("Build the dishes component first (build_dishes.py)")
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
    build_functions(bp, me)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Setup", Time=0.25, bLooping=True)
    pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 400)
    g.run(me + "UpdateDrinks")
    g.run(me + "TickMilk")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name, value in {"Found": -1, "NextSip": -1.0}.items():
        defaults.set_editor_property(name, value)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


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
    drinks = actors.spawn_actor_from_class(cls, u.Vector())
    drinks.set_actor_label("L1007 drinks")
    drinks.tags = [u.Name("lunden:drinks")]

    def root(name, row):
        anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*row["location"]), rotator(row["axes"]))
        anchor.set_actor_label(name)
        anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        return anchor

    c = spec["carton"]
    carton = root(c["id"], c)
    for id_ in c["parts"]:
        attach(by_id[id_], carton)
    visibility_pick(actors, carton, c["id"] + " grab", "carry:" + c["id"], c["pick"]["centre"], [max(2.0, a) for a in c["pick"]["halfCm"]])
    roots, levels = [], []
    for glass in spec["glasses"]:
        liquid = root(glass["id"] + " milk", glass)
        for id_ in glass["levels"]:
            attach(by_id[id_], liquid)
            by_id[id_].set_actor_hidden_in_game(True)
            levels.append(by_id[id_])
        roots.append(liquid)
    values = {
        "CartonTag": u.Name("carry:" + c["id"]), "GlassTags": [u.Name("carry:" + g["id"]) for g in spec["glasses"]],
        "GlassIds": [g["id"] for g in spec["glasses"]], "LiquidRoots": roots, "Levels": levels,
        "GlassMl": [0.0] * len(spec["glasses"]), "MilkFull": float(spec["milk"]["ml"]), "MilkMl": float(spec["milk"]["ml"]),
        "GlassCap": float(spec["glass"]["ml"]), "PourMl": float(spec["pourMl"]), "SipMl": float(spec["sipMl"]),
        "SipSeconds": float(spec["sipSeconds"]), "Steps": int(spec["steps"]), "EmptyText": spec["texts"]["empty"],
        "FullText": spec["texts"]["full"], "DrainedText": spec["texts"]["drained"],
        "CupFullText": coffee_milk.config()["fullText"], "FridgeTag": u.Name("interact:" + spec["fridgeDoor"]),
    }
    for name, value in values.items():
        drinks.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def read_spec(path):
    spec = json.loads(path.read_text(encoding="utf-8"))["interaction"]["drinks"]
    if "milk" not in spec["glass"]["drinks"]:
        raise RuntimeError("The drinking glass no longer takes milk (ITEMS.glass.drinks)")
    for glass in spec["glasses"]:
        if len(glass["levels"]) != spec["steps"]:
            raise RuntimeError(f"{glass['id']}: expected {spec['steps']} milk levels")
    return spec


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    spec = read_spec(Path(paths[0]) if paths else PROJECT / "Import/measurements.json")
    cls = build_blueprint()
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_drinks.umap"
    stamp = level.with_name("build-stamp-drinks.json")
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP),
              "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    current = stamp.is_file() and level.is_file() and json.loads(stamp.read_text(encoding="utf-8")).get("inputs") == inputs \
        and json.loads(stamp.read_text(encoding="utf-8")).get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not current:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_DRINKS_CHECK_OK")
        return
    if current and "--force" not in argv:
        u.log("LUNDEN_DRINKS_BUILD_OK (unchanged)")
        return
    build_level(cls, spec)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_DRINKS_BUILD_OK glasses={len(spec['glasses'])} steps={spec['steps']}")


if __name__ == "__main__":
    main(sys.argv[1:])
