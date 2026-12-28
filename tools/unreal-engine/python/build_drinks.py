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
  #2914 tap water (src/dishes.js fillWater / pourOut): UseDrinks with a drinking glass in the hand aimed at a basin tap
                 (every tap but the showers) does the web's first allowed row: at the running tap a glass with room
                 and no milk fills with water to the brim over LIFE.drink.fill s (FillWater, TickFill: the level rises; the
                 glass out of the hand or the tap shut first, nothing changes); otherwise what is in it is poured out
                 (PourOut). An empty glass at a shut tap, or an empty used / dirty one, is left to BPC_LundenDishes (the
                 tap turned on, the wash). FillWater refuses milk in the glass ("Häll ut mjölken först"), the carton
                 refuses a glass of water ("Häll ut vattnet först"); a sip of water only makes the glass used. While a
                 glass holds water its levels wear M_LundenGlassWater (DRINKS.water) instead of the milk's material.
  CleanUp(Everything) #2837, the chat's cleaning codes: a glass that is not full emptied, the empty carton and beers thrown away.
  ShareData / ShareLoad / ShareOther #2341 (drinks_share.py): a living room glass's drink in the shared room (`t<i>`).
Save: the active player's KitchenValues keep l1007.drinks.milk (ml in the carton; missing = full, as the web's keepState
null), l1007.drinks.away (1 while thrown away; missing = 0), l1007.drinks.<glass id> (ml in the glass; missing = empty) and
l1007.drinks.<glass id>.water (1 while that is tap water; missing = milk). Återställ hemmet clears KitchenValues: a full carton and
empty glasses, as the web's restock. The hand's own save keeps the carton's place. Build before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import shared_mouth  # #3224
import tracked_assets  # noqa: E402  #3198: a stale committed asset is kept without its LFS lock
from build_pilot_doors import DOOR, attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
import coffee_milk  # noqa: E402
import drinks_motion as motion  # noqa: E402 (#2915)
import drinks_beer as beers  # noqa: E402 (#2341)
import drinks_wine as wine  # noqa: E402 (#2341)
import drinks_share as share  # noqa: E402 (#2341: the shared room's glasses)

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
MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
KEY = "l1007.drinks."
DIRTY = 2  # items.js clean: a milk sip leaves a film (src/dishes.js drink: 'dirty')
USED = 1  # #2914: a sip of water only uses the glass (src/dishes.js drink: else clean -> 'used')
WATER_KEY = ".water"  # #2914: l1007.drinks.<glass id>.water = 1 while the glass's drink is tap water (missing = milk)
WATER_MATERIAL = "/Game/Lunden/Kitchen/M_LundenGlassWater"
# dishes.js `the`: a drink's definite form in `Häll ut ${the(k)} först` (the fillWater / pourIn checks)
MIX_TEXTS = {"water": "Häll ut vattnet först", "milk": "Häll ut mjölken först"}
REPO = PROJECT.parents[1]
# #2914: the web bodies transcribed here (fillWater, pourOut, and the drink commit's clean rule); a change fails the build
TRANSCRIBED = {
    "fillWater": ("    id: 'fillWater',", "\n  });\n", "9b589032b777965d6cb833af0b5e5c11c15782644cfc1f5bfdfb45415c41447a"),
    "pourOut": ("    id: 'pourOut',", "\n  });\n", "e0020661cb6c0b4a32d826875e1b4e5d6af148f2d5808c20d2b22021f437c9fd"),
    "drink.commit": ("      const it = c.target, kind = drinkIn(it);", "\n    },\n",
                     "77876d24bae9c37cb18641fbbdce3c0e603c1845f73d12238bc9e322e0b5d26c"),
}


def web_water():
    """#2914: what the web says about tap water, read from its sources (src/config.js LIFE.drink.fill, DRINKS.water);
    fails when the transcribed src/dishes.js bodies change, so the port is looked at again."""
    dishes = (REPO / "src/dishes.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    for name, (start, end, digest) in TRANSCRIBED.items():
        i = dishes.find(start)
        j = dishes.find(end, i + len(start)) if i >= 0 else -1
        if i < 0 or j < 0 or hashlib.sha256(dishes[i:j + len(end)].encode()).hexdigest() != digest:
            raise RuntimeError(f"src/dishes.js {name} changed: check build_drinks.py's tap water (#2914) and update TRANSCRIBED")
    config = (REPO / "src/config.js").read_text(encoding="utf-8")
    fill = re.search(r"drink: \{ fill: ([0-9.]+),", config)
    water = re.search(r"water: \{ color: 0x([0-9a-fA-F]{6}), opacity: ([0-9.]+),", config)
    if not fill or not water:
        raise RuntimeError("LIFE.drink.fill or DRINKS.water not found in src/config.js")
    return {"fillSeconds": float(fill.group(1)), "colour": water.group(1).lower(), "opacity": float(water.group(2))}


WATER_RECIPE = 1  # raise it when water_material makes something else of the same colour and opacity


def water_material(colour, opacity, path=WATER_MATERIAL):
    """M_LundenGlassWater: DRINKS.water's light tint, translucent at its opacity (the web's GlassLiquid material:
    MeshStandardMaterial roughness 0.15), lit as a surface."""
    mel = u.MaterialEditingLibrary
    # (#2915: rebuilt in place: the drinks level loaded in this editor still references it, so it cannot be deleted)
    m = pp.ASSETS.load_asset(path) if pp.ASSETS.does_asset_exist(path) else None
    # #3198: saved only when it is made of something else: a full sync used to write the committed file every time
    signature = hashlib.sha256(json.dumps([WATER_RECIPE, colour, opacity]).encode()).hexdigest()
    have = pp.ASSETS.get_metadata_tag(m, STAMP) if m else None
    if m and (have == signature or tracked_assets.keep_committed(path, have, signature, "drink liquid")):
        return m
    if m:
        mel.delete_all_material_expressions(m)
    else:
        folder, name = path.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    # #2341: the dense drinks (wine, beer ...) are opaque: a translucent liquid indoors got no bounce light and read dark
    # (amber beer as brown); only clear tap water stays see-through (#2952: what reads right in Unreal)
    if opacity < 0.5:
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    lin = [(c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
           for c in bytes.fromhex(colour)]
    base = mel.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
    base.set_editor_property("constant", u.LinearColor(*lin, 1))
    alpha = mel.create_material_expression(m, u.MaterialExpressionConstant, -400, 200)
    alpha.set_editor_property("r", opacity)
    rough = mel.create_material_expression(m, u.MaterialExpressionConstant, -400, 300)
    rough.set_editor_property("r", 0.15)
    mel.connect_material_property(base, "", u.MaterialProperty.MP_BASE_COLOR)
    if opacity < 0.5:
        mel.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    pp.ASSETS.set_metadata_tag(m, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return m
VARIABLES = {"Carton": ACTOR, "CartonBox": ACTOR, "CartonTag": pp.NAME, "GlassTags": pp.array(pp.NAME),
             "GlassIds": pp.array(pp.STRING), "GlassBoxes": pp.array(ACTOR), "Glasses": pp.array(ACTOR),
             "LiquidRoots": pp.array(ACTOR), "Levels": pp.array(ACTOR), "GlassMl": pp.array(pp.REAL), "MilkMl": pp.REAL,
             "MilkFull": pp.REAL, "GlassCap": pp.REAL, "PourMl": pp.REAL, "SipMl": pp.REAL, "SipSeconds": pp.REAL,
             "Steps": pp.INT, "EmptyText": pp.STRING, "FullText": pp.STRING, "CupFullText": pp.STRING, "DrainedText": pp.STRING,
             "LastRefusal": pp.STRING, "Profile": pp.STRING, "Loaded": pp.BOOL, "NextSip": pp.REAL, "Sips": pp.INT,
             "Pours": pp.INT, "Found": pp.INT, "Got": pp.REAL, "Shown": pp.INT,
             # #2912: the thrown-away carton and the fridge door that brings it back
             "FridgeTag": pp.NAME, "Fridge": ACTOR, "Away": pp.BOOL, "FridgeWas": pp.BOOL, "Discards": pp.INT,
             "Restocks": pp.INT, "SeenThrows": pp.INT,
             # #2914: tap water (dishes.js fillWater / pourOut): which glasses hold water, the basin taps, the fill job
             "GlassWater": pp.array(pp.BOOL), "TapIds": pp.array(pp.STRING), "FillSeconds": pp.REAL, "FillIndex": pp.INT,
             "FillFrom": pp.REAL, "FillStart": pp.REAL, "FillTap": ACTOR, "Fills": pp.INT, "PourOuts": pp.INT,
             "SipWater": pp.BOOL, "WaterText": pp.STRING, "MilkText": pp.STRING, "WaterMaterial": MATERIAL,
             "LevelMilk": pp.array(MATERIAL),
             "FillSound": pp.BP.get_object_reference_type(u.SoundBase), "FillSounds": pp.INT}
FUNCTIONS = ("Refuse", "FindGlass", "FindBox", "ShowKind", "Setup", "SaveDrinks", "UpdateDrinks", "UseDrinks", "DrinkHeld",
             "FridgeOpen", "ShowCarton", "TickMilk", "PourOut", "FillWater", "TickFill", "CleanUp") + motion.FUNCTIONS + beers.FUNCTIONS + wine.FUNCTIONS + share.FUNCTIONS
PACKAGE = "waste:package"  # build_waste.py's hook: a held thing with this tag is package waste
NAMED = "name:den tomma mjölkkartongen"  # build_waste.py NameOf (#2898): src/milk.js name at ml <= 0.5, for its wrong-bin text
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
    g.set("RefusedAt", g.pure(G + "GetTimeSeconds"))  # #2915: shown on the drinks' hint line for a while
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

    # ShowKind(Index): #2914: the glass's levels in tap water's material while it holds water, else their own milk
    g, p = pp.function(bp, "ShowKind", [("Index", pp.INT)])
    level, _ = g.count(1, g.get("Steps"))
    index = g.op("Subtract_IntInt", A=g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["Index"], B=g.get("Steps")), B=level), B=1)
    mesh = g.pure("Actor:GetComponentByClass", target=g.item(g.get("Levels"), index), ComponentClass="/Script/Engine.StaticMeshComponent")
    typed = g.cast(mesh, ["CastToStaticMeshComponent", "CastToPrimitiveComponent"], None)
    plain = g.branch(g.op("Greater_IntInt", A=g.item(g.get("GlassDrink"), p["Index"]), B=0))
    g.run("PrimitiveComponent:SetMaterial", typed, ElementIndex=0,
          Material=g.item(g.get("DrinkMaterials"), g.item(g.get("GlassDrink"), p["Index"])))
    g = g.fork(plain, 150)
    milk = g.branch(g.item(g.get("GlassWater"), p["Index"]))
    g.run("PrimitiveComponent:SetMaterial", typed, ElementIndex=0, Material=g.get("WaterMaterial"))
    w = g.fork(milk, 300)
    w.run("PrimitiveComponent:SetMaterial", typed, ElementIndex=0, Material=w.item(w.get("LevelMilk"), index))

    # Setup(): a looping timer until the kitchen's glasses and the carton are loaded and the active profile is known:
    # each glass's milk rides with it (the liquid root snaps onto the glass), then the saved amounts come back
    beers.build_functions(bp, me)  # #2341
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
    values = g.get("KitchenValues", SAVE, saved)
    beers.setup(g)
    wine.setup(g)
    g.run(K + "K2_ClearTimer", FunctionName="Setup")
    beers.restore(g, me, values)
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
    water = g.node_of(MAP + "Map_Find", TargetMap=values, Key=g.pure(
        S + "Concat_StrStr", A=key_of(g, g.item(g.get("GlassIds"), k)), B=WATER_KEY))
    put(g, "GlassWater", k, g.op("Greater_DoubleDouble", A=pp.out(water, "Value"), B=0.5))
    drink = g.node_of(MAP + "Map_Find", TargetMap=values, Key=g.pure(
        S + "Concat_StrStr", A=key_of(g, g.item(g.get("GlassIds"), k)), B=".drink"))
    put(g, "GlassDrink", k, g.op("Clamp", Value=g.op("Round", A=pp.out(drink, "Value")), Min=0, Max=wine.BEER))
    g.run(me + "ShowKind", Index=k)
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
    g.run(MAP + "Map_Add", TargetMap=values, Key=g.pure(S + "Concat_StrStr", A=key_of(g, ident), B=WATER_KEY),
          Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.item(g.get("GlassWater"), k)))
    g.run(MAP + "Map_Add", TargetMap=values, Key=g.pure(S + "Concat_StrStr", A=key_of(g, ident), B=".drink"),
          Value=g.op("Conv_IntToDouble", InInt=g.item(g.get("GlassDrink"), k)))
    g = g.fork(done, 500)
    beers.save(g, values)
    g.run(LIBRARY + ":WriteSave", Save=saved)

    beers.build_drink(bp, me, WASTE)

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

    # (WineKind .. HintWine before the motion: UpdateHint calls HintWine; PourWine needs StartTilt, StopVoice)
    motion.build_functions(bp, me, HAND, before_hint=lambda: wine.build_functions(bp, me, HAND))  # #2915, #2341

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
    g.run(A + "Array_AddUnique", TargetArray=tags(g), NewItem=NAMED)  # (#2898: only read while it is waste)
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

    # PourOut(Index): #2914 (dishes.js pourOut): what is in the glass poured out at a tap, the glass empty
    g, p = pp.function(bp, "PourOut", [("Index", pp.INT)])
    put(g, "GlassMl", p["Index"], 0.0)
    put(g, "GlassWater", p["Index"], False)
    put(g, "GlassDrink", p["Index"], 0)
    g.set("PourOuts", g.op("Add_IntInt", A=g.get("PourOuts"), B=1))
    g.run(me + "SaveDrinks")
    g.run(me + "UpdateDrinks")
    g.run(me + "ShowKind", Index=p["Index"])

    # FillWater(Index, Tap) -> Used: #2914 (dishes.js fillWater): the glass in the hand at the running tap fills with water
    # to the brim over FillSeconds (TickFill); milk in it is refused ("Häll ut mjölken först"), a full glass too
    g, p = pp.function(bp, "FillWater", [("Index", pp.INT), ("Tap", ACTOR)], [("Used", pp.BOOL)])
    ml = g.item(g.get("GlassMl"), p["Index"])
    plain = g.branch(both(g, g.op("Greater_DoubleDouble", A=ml, B=0.5), g.op("Not_PreBool", A=g.item(g.get("GlassWater"), p["Index"]))))
    g.run(me + "Refuse", Text=g.get("MilkText"))
    g.ret(Used=True)
    g = g.fork(plain, 300)
    room = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("GlassMl"), p["Index"]),
                         B=g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=0.5)))
    g.run(me + "Refuse", Text=g.get("FullText"))
    g.ret(Used=True)
    g = g.fork(room, 500)
    g.set("FillFrom", g.item(g.get("GlassMl"), p["Index"]))
    g.set("FillStart", g.pure(G + "GetTimeSeconds"))
    g.set("FillTap", p["Tap"])
    g.set("FillIndex", p["Index"])
    g.run(me + "StopVoice")
    g.set("PourVoice", g.pure(G + "SpawnSoundAtLocation", Sound=g.get("FillSound"),
                              Location=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Glasses"), p["Index"]))))
    g.set("FillSounds", g.op("Add_IntInt", A=g.get("FillSounds"), B=1))
    put(g, "GlassWater", p["Index"], True)
    put(g, "GlassDrink", p["Index"], 0)
    g.run(me + "ShowKind", Index=p["Index"])
    g.ret(Used=True)

    # TickFill(): every frame while filling: the level rises to the brim over FillSeconds; done, the glass is full of
    # water and saved; the glass out of the hand or the tap shut first, it is as before (the web's cancelled action)
    g, _ = pp.function(bp, "TickFill")
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("FillIndex"), B=0), valid(g, g.get("Hand"))))
    tap = g.cast(g.get("FillTap"), ["CastToActor"], u.Actor.static_class(), door_class)
    hand = g.get("Hand")
    kept = both(g, g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, hand), B=0),
                g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, hand), B=g.item(g.get("Glasses"), g.get("FillIndex"))),
                g.get("TargetOpen", door_class.get_path_name(), tap))
    cancel = g.branch(kept)
    t = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("FillStart")),
             B=g.op("FMax", A=g.get("FillSeconds"), B=0.01))
    finished = g.branch(g.op("Less_DoubleDouble", A=t, B=1.0))
    put(g, "GlassMl", g.get("FillIndex"), g.op("Add_DoubleDouble", A=g.get("FillFrom"), B=g.op(
        "Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=g.get("FillFrom")), B=t)))
    f = g.fork(finished, 300)
    put(f, "GlassMl", f.get("FillIndex"), f.get("GlassCap"))
    f.set("Fills", f.op("Add_IntInt", A=f.get("Fills"), B=1))
    f.set("FillIndex", -1)
    f.run(me + "SaveDrinks")
    c = g.fork(cancel, 600)
    put(c, "GlassMl", c.get("FillIndex"), c.get("FillFrom"))
    put(c, "GlassWater", c.get("FillIndex"), c.op("Greater_DoubleDouble", A=c.get("FillFrom"), B=0.5))
    c.run(me + "ShowKind", Index=c.get("FillIndex"))
    c.run(me + "StopVoice")
    c.set("FillIndex", -1)

    # UseDrinks(Hit, Held, HasHeld) -> Used: the carton in the hand aimed at a glass standing out pours (dishes.js pourIn)
    g, p = pp.function(bp, "UseDrinks", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)], [("Used", pp.BOOL)])
    # #2914: a drinking glass in the hand aimed at a basin tap: E does the web's first allowed row (actions.js): water in
    # a glass that has room at the running tap (fillWater, order 0), else what is in it poured out (pourOut). An empty
    # glass at a shut tap, or a used / dirty one, goes on to BPC_LundenDishes (the tap turned on, the wash; Unreal has no
    # action menu, so the empty used glass is washed before it is filled again: deviation)
    g.branch(both(g, g.get("Loaded"), p["HasHeld"], valid(g, p["Hit"])))
    g.set("Found", pp.out(g.run(me + "FindGlass", Thing=p["Held"]), "Index"))
    t = g.fork(g.branch(g.op("Less_IntInt", A=g.get("Found"), B=0)), 300)
    tap = t.cast(t.pure("Actor:GetAttachParentActor", target=p["Hit"]), ["CastToActor"], u.Actor.static_class(), door_class)
    t.branch(t.pure(A + "Array_Contains", TargetArray=t.get("TapIds"), ItemToFind=t.get("Id", door_class.get_path_name(), tap)))
    idle = t.branch(t.op("GreaterEqual_IntInt", A=t.get("FillIndex"), B=0))
    t.ret(Used=True)  # (filling: the press is taken)
    t = t.fork(idle, 500)
    ml = t.item(t.get("GlassMl"), t.get("Found"))
    running = t.get("TargetOpen", door_class.get_path_name(), tap)
    empty = t.branch(t.op("Greater_DoubleDouble", A=ml, B=0.5))
    pour = t.branch(both(t, t.item(t.get("GlassWater"), t.get("Found")), running,
                         t.op("Less_DoubleDouble", A=ml, B=t.op("Subtract_DoubleDouble", A=t.get("GlassCap"), B=0.5))))
    t.ret(Used=pp.out(t.run(me + "FillWater", Index=t.get("Found"), Tap=tap), "Used"))
    o = t.fork(pour, 700)
    o.run(me + "PourOut", Index=o.get("Found"))
    o.ret(Used=True)
    e = t.fork(empty, 900)
    e.branch(running)
    pawn = e.pure(G + "GetPlayerPawn", PlayerIndex=0)
    dishes = e.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=DISHES)
    plain = e.branch(valid(e, dishes))
    typed = pp.cast_component(e, dishes, DISHES.rsplit(".", 1)[0])
    item = pp.out(e.run(DISHES + ":Find", target=typed, Thing=p["Held"]), "Index")
    e.branch(e.op("BooleanOR", A=e.op("Less_IntInt", A=item, B=0), B=e.op(
        "EqualEqual_IntInt", A=e.item(e.get("Levels", DISHES, typed), item), B=0)))
    e = merge(e, [e.exec, plain], 1100)
    e.ret(Used=pp.out(e.run(me + "FillWater", Index=e.get("Found"), Tap=tap), "Used"))
    # (a shut tap with an empty glass, or a used / dirty one, ends with Used false: BPC_LundenDishes is next)
    unready = g.branch(both(g, g.get("Loaded"), p["HasHeld"], valid(g, p["Hit"]),
                            g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Carton"))))
    k = pp.out(g.run(me + "FindBox", Thing=p["Hit"]), "Index")
    g.set("Found", k)
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    busy = g.branch(g.op("Less_IntInt", A=g.get("PourIndex"), B=0))  # #2915: a pour going on takes the press
    empty = g.branch(g.op("Greater_DoubleDouble", A=g.get("MilkMl"), B=0.5))
    # #2914: water and milk are not mixed (pourIn: `Häll ut ${the(k)} först`, after the empty carton, before the brim)
    mixed = g.branch(g.op("Not_PreBool", A=both(g, g.op("BooleanOR", A=g.item(g.get("GlassWater"), g.get("Found")), B=g.op(
        "Greater_IntInt", A=g.item(g.get("GlassDrink"), g.get("Found")), B=0)),
        g.op("Greater_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=0.5))))
    held = g.item(g.get("GlassMl"), g.get("Found"))
    full = g.branch(g.op("Less_DoubleDouble", A=held, B=g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=0.5)))
    # #2915: the carton tips and the level rises over LIFE.drink.pour s; the milk moves at the end (TickPour)
    motion.start_pour(g, me)
    g.ret(Used=True)
    g.fork(busy, 1400).ret(Used=True)
    r = g.fork(empty, 1500)
    r.run(me + "Refuse", Text=r.get("EmptyText"))
    r.ret(Used=True)
    r = g.fork(full, 1700)
    r.run(me + "Refuse", Text=r.get("FullText"))
    r.ret(Used=True)
    r = g.fork(mixed, 1800)
    r.run(me + "Refuse", Text=r.op("SelectString", A=r.pure(S + "Concat_StrStr", A=r.pure(
        S + "Concat_StrStr", A="Häll ut ", B=r.item(r.get("TheWords"), r.item(r.get("GlassDrink"), r.get("Found")))), B=" först"),
        B=r.get("WaterText"), bPickA=r.op("Greater_IntInt", A=r.item(r.get("GlassDrink"), r.get("Found")), B=0)))
    r.ret(Used=True)
    u_ = g.fork(unready, 1900)  # #2341: a bottle or a beer pours into a living room glass
    cupped = u_.branch(u_.op("Not_PreBool", A=pp.out(u_.run(me + "PourCup", Hit=p["Hit"], Held=p["Held"]), "Used")))
    u_.ret(Used=pp.out(u_.run(me + "PourWine", Hit=p["Hit"], Held=p["Held"]), "Used"))
    u_.fork(cupped, 1700).ret(Used=True)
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
    c.set("PourThing", c.get("Carton"))
    c.set("PourTime", c.get("PourSeconds"))
    c.run(me + "StartTilt", At=c.pure("Actor:K2_GetActorLocation", target=p["Hit"]))  # #2915: the carton tips, sfx.pour
    c.run(me + "SaveDrinks")
    c.ret(Used=True)
    r = c.fork(refused, 2400)
    cup_full = r.branch(pp.out(poured, "Full"))
    r.run(me + "Refuse", Text=r.get("CupFullText"))  # Cup.blockedText
    # #2341, #288: and it runs over; the carton loses nothing
    r.run(me + "SpillAt", At=r.pure("Actor:K2_GetActorLocation", target=p["Hit"]),
          Look=r.item(r.get("DrinkMaterials"), wine.MILK_LOOK), Held=r.get("Carton"))
    r.ret(Used=True)
    r = r.fork(cup_full, 2550)
    r.run(me + "Refuse", Text=r.get("EmptyText"))
    r.ret(Used=True)
    merge(c, [not_cup, no_coffee], 2700).ret(Used=False)

    # DrinkHeld(Held) -> Used: a sip from the glass in the hand (dishes.js drink); a milk sip makes the glass dirty
    g, p = pp.function(bp, "DrinkHeld", [("Held", ACTOR)], [("Used", pp.BOOL)])
    unready = g.branch(g.get("Loaded"))
    beer = g.run(me + "DrinkBeer", Held=p["Held"])  # #2341
    plain = g.branch(pp.out(beer, "IsBeer"))
    g.ret(Used=pp.out(beer, "Used"))
    g = g.fork(plain, 2500)
    k = pp.out(g.run(me + "FindGlass", Thing=p["Held"]), "Index")
    g.set("Found", k)
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    now = g.pure(G + "GetTimeSeconds")
    busy = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSip")))
    drained = g.branch(g.op("Greater_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=0.5))
    g.set("Got", g.op("FMin", A=g.op("SelectFloat", A=g.get("WineSipMl"), B=g.get("SipMl"), bPickA=g.op(
        "GreaterEqual_IntInt", A=g.get("Found"), B=g.get("LivingStart"))), B=g.item(g.get("GlassMl"), g.get("Found"))))
    g.set("SipWater", g.item(g.get("GlassWater"), g.get("Found")))  # #2914: what was drunk (its dirt below)
    left = g.op("Subtract_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=g.get("Got"))
    put(g, "GlassMl", g.get("Found"), g.op("SelectFloat", A=0, B=left, bPickA=g.op("Less_DoubleDouble", A=left, B=0.5)))
    put(g, "GlassWater", g.get("Found"), both(g, g.get("SipWater"),
                                              g.op("Greater_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=0.5)))
    g.set("Sips", g.op("Add_IntInt", A=g.get("Sips"), B=1))
    g = shared_mouth.send(g, "sip")  # #3224: src/dishes.js drink: sfx.mouth('sip'), others see the arm go to the mouth
    g.set("NextSip", g.op("Add_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("SipSeconds")))
    motion.start_sip(g)  # #2915: up to the mouth and tipped, the gulp halfway
    g.run(me + "AfterSip", Index=g.get("Found"))  # #2341
    g.run(me + "SaveDrinks")
    g.run(me + "UpdateDrinks")
    # the milky film (#383): BPC_LundenDishes on the player's pawn makes the glass dirty and saves it
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    dishes = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=DISHES)
    none = g.branch(valid(g, dishes))
    typed = pp.cast_component(g, dishes, DISHES.rsplit(".", 1)[0])
    g.run(DISHES + ":Soil", target=typed, Id=g.item(g.get("GlassIds"), g.get("Found")),
          Level=g.op("SelectInt", A=USED, B=DIRTY, bPickA=g.get("SipWater")))  # #2914: water only uses the glass
    g.ret(Used=True)
    g.fork(none, 1300).ret(Used=True)
    g.fork(busy, 1500).ret(Used=True)  # (still drinking: the click is taken)
    r = g.fork(drained, 1700)
    r.run(me + "Refuse", Text=r.op("SelectString", A="Glaset är tomt", B=r.get("DrainedText"), bPickA=r.op(
        "GreaterEqual_IntInt", A=r.get("Found"), B=r.get("LivingStart"))))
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


def clean_up(bp, me):
    """#2837: CleanUp(Everything): the chat's cleaning codes (src/cheatclean.js cleanHome): a glass that is not full is
    emptied (a full one keeps its drink; the glasses' cleanliness is BPC_LundenDishes'), and the empty carton and the
    empty beers (CleanBeers, #2341) are thrown away as Milk.discard / BeerCan.discard (one in the hand goes home first;
    away until the fridge is opened again). Saved."""
    g, _ = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(g.get("Loaded"))
    _, k, done = g.loop(g.get("GlassMl"))
    g.branch(g.op("Less_DoubleDouble", A=g.item(g.get("GlassMl"), k), B=g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=0.001)))
    # #3354: a glass that had a drink in it goes back to its own free slot too (cheatclean.js: a used glass not full goes home)
    poured = g.named("Utilities|FlowControl|Sequence")
    g.step(poured, exec_out="then_1")
    home = g.fork(pp.out(poured, "then_0"), g.y + 300)
    home.branch(home.op("Greater_DoubleDouble", A=home.item(home.get("GlassMl"), k), B=0.0))
    found = home.pure("Actor:GetComponentByClass", target=home.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    home.branch(valid(home, found))
    home.run(HAND + ":SendHome", pp.cast_component(home, found, HAND.rsplit(".", 1)[0]),
             Item=home.pure(S + "Conv_StringToName", InString=home.item(home.get("GlassIds"), k)))
    put(g, "GlassMl", k, 0.0)
    put(g, "GlassWater", k, False)
    put(g, "GlassDrink", k, 0)
    g.run(me + "ShowKind", Index=k)
    g = g.fork(done, 400)
    g.run(me + "SaveDrinks")
    g.run(me + "UpdateDrinks")
    g.run(me + "CleanBeers")  # #2341: the empty beers thrown away too (drinks_beer.py)
    g.branch(both(g, valid(g, g.get("Carton")), g.op("LessEqual_DoubleDouble", A=g.get("MilkMl"), B=0.5),
                  g.op("Not_PreBool", A=g.get("Away"))))
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    no_hand = g.branch(valid(g, hand))
    typed = pp.cast_component(g, hand, HAND.rsplit(".", 1)[0])
    other = g.branch(g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, typed), B=g.get("Carton")))
    held = g.get("Held", HAND, typed)
    g.run(HAND + ":Release", typed, Location=g.item(g.get("HomeLocation", HAND, typed), held),
          Rotation=g.item(g.get("HomeRotation", HAND, typed), held), Returned=True)
    g = merge(g, [g.exec, other, no_hand], 800)
    g.run(A + "Array_RemoveItem", TargetArray=g.get("ComponentTags", TAGS, g.pure("Actor:K2_GetRootComponent", target=g.get("Carton"))),
          Item=PACKAGE)
    g.set("Away", True)
    g.set("MilkMl", g.get("MilkFull"))
    g.set("FridgeWas", pp.out(g.run(me + "FridgeOpen"), "Open"))
    g.set("Discards", g.op("Add_IntInt", A=g.get("Discards"), B=1))
    g.run(me + "ShowCarton")
    g.run(me + "SaveDrinks")


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(coffee_milk.__file__), Path(motion.__file__), Path(beers.__file__),
               Path(wine.__file__), Path(share.__file__))
    signature = hashlib.sha256(b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if bp and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature, "drinks"):  # #3198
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
    variables = {**VARIABLES, **motion.variables(motion.make_widget()), **beers.VARIABLES, **wine.VARIABLES, **share.VARIABLES}  # #2915, #2341
    pp.variables(bp, variables)
    for name in variables:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    build_functions(bp, me)
    clean_up(bp, me)  # #2837
    share.build_functions(bp, me)  # #2341: the living room's glasses in the shared room
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Setup", Time=0.25, bLooping=True)
    pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 400)
    g.run(me + "TickPour")  # #2915 (before UpdateDrinks: the risen level shows this frame)
    g.run(me + "TickSip")
    g.run(me + "TickTilt", Delta=g.pure(G + "GetWorldDeltaSeconds"))
    g.run(me + "UpdateDrinks")
    g.run(me + "TickMilk")
    g.run(me + "TickBeers")
    g.run(me + "TickFill")
    g.run(me + "TickHome")
    g.run(me + "TickRaise")
    g.run(me + "UpdateHint")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name, value in {"Found": -1, "NextSip": -1.0, "FillIndex": -1, **motion.DEFAULTS, **wine.DEFAULTS, **share.DEFAULTS}.items():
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
    living = len(spec["glasses"])
    glasses = spec["glasses"] + spec["living"]  # #2341: the living room's glasses after the kitchen's
    for glass in glasses:
        liquid = root(glass["id"] + " milk", glass)
        for id_ in glass["levels"]:
            attach(by_id[id_], liquid)
            by_id[id_].set_actor_hidden_in_game(True)
            levels.append(by_id[id_])
        roots.append(liquid)
    values = {
        "CartonTag": u.Name("carry:" + c["id"]), "GlassTags": [u.Name("carry:" + g["id"]) for g in glasses],
        "GlassIds": [g["id"] for g in glasses], "LiquidRoots": roots, "Levels": levels,
        "GlassMl": [0.0] * len(glasses), "MilkFull": float(spec["milk"]["ml"]), "MilkMl": float(spec["milk"]["ml"]),
        "GlassCap": float(spec["glass"]["ml"]), "PourMl": float(spec["pourMl"]), "SipMl": float(spec["sipMl"]),
        "SipSeconds": float(spec["sipSeconds"]), "Steps": int(spec["steps"]), "EmptyText": spec["texts"]["empty"],
        "FullText": spec["texts"]["full"], "DrainedText": spec["texts"]["drained"],
        "CupFullText": coffee_milk.config()["fullText"], "FridgeTag": u.Name("interact:" + spec["fridgeDoor"]),
        # #2914: tap water
        "GlassWater": [False] * len(glasses), "TapIds": spec["taps"], "FillSeconds": spec["water"]["fillSeconds"],
        "WaterText": MIX_TEXTS["water"], "MilkText": MIX_TEXTS["milk"],
        "WaterMaterial": water_material(spec["water"]["colour"], spec["water"]["opacity"]),
        # (the living glasses' levels are exported in wine's colour: milk in them looks as in the kitchen's)
        "LevelMilk": [levels[i % spec["steps"] if i >= living * spec["steps"] else i].static_mesh_component.get_material(0)
                      for i in range(len(levels))],
        # #2915: the pour's time and the carton's tilt (src/config.js), the pour and gulp sounds
        "PourSeconds": spec["motion"]["pourSeconds"], "TiltDegrees": spec["motion"]["tiltDegrees"], **motion.sounds(PROJECT),
        "FillSound": motion.fill_wave(PROJECT, spec["water"]["fillSeconds"]),
    }
    values.update(beers.values(spec["beers"]))
    names = ["dricksglaset"] * living + [g["name"] for g in spec["living"]]
    values.update(wine.values(spec["wine"], names, living, lambda path, colour, opacity: water_material(colour, opacity, path)))
    splash = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector())
    splash.set_actor_label("L1007 drinks splash")
    part = splash.static_mesh_component
    part.set_mobility(u.ComponentMobility.MOVABLE)
    part.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cylinder"))
    part.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    part.set_cast_shadow(False)
    splash.set_actor_scale3d(u.Vector(wine.SPILL_CM / 100, wine.SPILL_CM / 100, 0.0005))
    splash.set_actor_hidden_in_game(True)
    values["Splash"] = splash
    for name, value in values.items():
        drinks.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def read_spec(path):
    spec = json.loads(path.read_text(encoding="utf-8"))["interaction"]["drinks"]
    if "milk" not in spec["glass"]["drinks"]:
        raise RuntimeError("The drinking glass no longer takes milk (ITEMS.glass.drinks)")
    for glass in spec["glasses"] + spec["living"]:
        if len(glass["levels"]) != spec["steps"]:
            raise RuntimeError(f"{glass['id']}: expected {spec['steps']} milk levels")
    # #2914: the basin taps (dishes.js isBasinTap: every tap but the showers) fill and empty the glass
    taps = json.loads(path.read_text(encoding="utf-8"))["interaction"]["taps"]
    spec["taps"] = [t["id"] for t in taps if not t["shower"]]
    if not spec["taps"]:
        raise RuntimeError("The export has no basin taps")
    spec["water"] = web_water()
    spec["motion"] = motion.web_motion(REPO)  # #2915
    spec["wine"] = wine.data(spec)  # #2341
    spec["beers"] = beers.data(REPO, json.loads(path.read_text(encoding="utf-8"))["interaction"]["carry"]["items"])  # #2341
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
