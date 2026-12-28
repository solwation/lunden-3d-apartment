"""#2651 (part of #2342): the web's washing up by hand (src/dishes.js `wash`) for the active local player.

    run-python.ps1 tools/unreal-engine/python/build_dishes.py [<measurements.json>] [--force | --check]

Builds /Game/Lunden/Dishes/BPC_LundenDishes, a character component (player-extensions.json row Dishes):
  Levels         each washable kitchen thing's cleanliness (items.js `clean`: 0 clean, 1 used, 2 dirty), kept in the active
                 player's KitchenValues as l1007.dishes.<carry id> (missing = clean, as Life.restock gives; Återställ hemmet
                 clears KitchenValues, so the home's dishes start clean again, as the web's restock).
  TryUse(Held, HitActor) -> Used
                 called by BPC_LundenHand.TryUse before its stores (dishes_hand.py): a washable thing in the hand aimed at
                 a kitchen tap of LIFE.wash.taps: a closed tap is turned on; a clean thing turns it off (the wash row is
                 quiet, the tap's own row is next); a used or dirty thing starts the scrub of LIFE.wash.seconds.
  Finish()       the scrub's end: still in the hand and the tap still running -> clean, saved at once, and the task
                 goals the web's 'washed' event completes (BPC_LundenTasks.CompleteGoal: washDish.wash, resetKitchen.dishes).
  Soil(Id, Level) -> Changed
                 makes a thing used or dirty (never cleaner); the hook for the eating and drinking flows still to be ported
                 (the web's bite / sip, #2651 child issues) and for the test.
  ApplyLooks()   #2910: a used or dirty thing shows the web's dirt (lifemodels.js): a dirty plate its greasy smear and a
                 used one its crumbs, a dirty drinking glass its milky film, a dirty knife, butter knife or cheese slicer
                 the smear on its blade. CollectLooks() adds them once as hidden, shadowless overlay meshes
                 (M_LundenDishDirt for the film, M_LundenDishDirtSolid for crumbs and pre-blended smears) on each thing's actor.
  Scrub()        #2910: the scrub (dishes.js wash animate): the thing round and round under the stream for the wash's
                 seconds, with sfx.handwash's splashy swishes (dishes_audio.py, logged in Heard).
  Refuse(Text)   #2910: the web's refusal texts (LastRefusal, the log and the badge line, #2874):
                 "Diska den först" for a used or dirty thing at an open cabinet or drawer of its own (stores with
                 `cleanOnly`, LIFE.rules.washFirst; asked before the hand's stores) and "Häll ut mjölken först" for a glass
                 with milk in it at the tap.
  CleanUp(Everything)
                 #2837: the chat's cleaning codes (src/cheatclean.js): every used or dirty thing clean and saved.
Data: tools/unreal-engine/dishes-contract.json (src/dishes.js, LIFE.wash, ITEMS, the cleanOnly stores) and
measurements.json (the carry items with a store type, the stores' slots, the taps by name).
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import say_hud  # noqa: E402  #2874
import asset_reuse  # noqa: E402  #3161
import dishes_audio
import hand_stores
import room_audio
import tracked_assets
from build_stats import count_function  # noqa: E402  #2876

ROOT = "/Game/Lunden/Dishes"
COMPONENT = ROOT + "/BPC_LundenDishes"
PROFILE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
DATA = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")
TAP = pp.class_path("/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor")
HAND = "/Game/Lunden/Player/BPC_LundenHand"
DIRT = ROOT + "/M_LundenDishDirt"
SOLID = ROOT + "/M_LundenDishDirtSolid"
INTERACTION = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
COFFEE = "/Game/Lunden/Generated/Kitchen/Level_l1007_coffee"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/dishes-contract.json"
SPEC_TAG = "Lunden.DishesSpec"
ME = pp.class_path(COMPONENT) + ":"
SAVE_MAP = "KitchenValues"
KEY = "l1007.dishes."
MILK_KEY = "l1007.drinks."  # build_drinks.py: ml of milk in a glass (missing = empty)
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
COLOUR = pp.BP.get_struct_type(u.LinearColor.static_struct())
PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
STRINGS = pp.array(pp.STRING)
FUNCTIONS = ("CountStat", "Key", "Find", "Refuse", "CollectLooks", "ApplyLooks", "Restore", "Commit", "Soil", "Unscrub", "Scrub", "Finish",
             "TryUse", "CleanUp", "ApplyCupRings", "CoverCupRing")
WASH_FIRST = "Diska den först"  # life.js store check (LIFE.rules.washFirst)
MILK_FIRST = "Häll ut mjölken först"  # dishes.js wash check: `Häll ut ${the(drink)} först` (milk is the only drink here)
SCRUB_TICK = 1 / 60  # s between the scrub's poses (the web poses it every frame)
PORCELAIN, STEEL, WOOD = 0xf7f5f0, 0xc9ccd0, 0x8f6a3c  # under the opaque smears (assumption: white plate, steel blade; the board as rendered)
CYLINDER, CUBE, PLANE = "/Engine/BasicShapes/Cylinder.Cylinder", "/Engine/BasicShapes/Cube.Cube", "/Engine/BasicShapes/Plane.Plane"


def srgb(hex_colour, opacity):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return (lin(hex_colour >> 16 & 255), lin(hex_colour >> 8 & 255), lin(hex_colour & 255), opacity)


def over(hex_colour, opacity, under):
    """The web's translucent smear blended once over the opaque surface under it (an opaque colour, alpha 1): a translucent
    disc over the plate hardly showed in Unreal's captures (#2910)."""
    a, b = srgb(hex_colour, 1), srgb(under, 1)
    return tuple(x * opacity + y * (1 - opacity) for x, y in zip(a[:3], b[:3])) + (1.0,)


def dirt(kind):
    """src/lifemodels.js's dirt per item type as overlays [(mesh, location cm, scale, rgba, shown at level)] in the item's
    own frame (web x, z, y -> Unreal X, Y, Z; the engine shapes are 100 cm, so a scale is the size in metres)."""
    if kind == "plate":  # plate(): crumbs (used) and smear(0.075, 0x8a6a3c, 0.0072) on the well (dirty)
        import math
        crumbs = []
        for k in range(14):
            a, r, sz = k * 2.4, 0.012 + (k * 37 % 60) / 1000, 0.002 + (k % 3) * 0.0012
            crumbs.append((CUBE, (math.cos(a) * r * 100, math.sin(a) * r * 100, 0.72 + r * 2 + sz * 35), (sz, sz * 1.2, sz * 0.7),
                           srgb(0xe8d3a8 if k % 3 else 0x9a6332, 1.0), 1))  # (opaque)
        # (the well's top rises from 0.7 cm in the middle to 0.9 cm at r 9.8 cm: at the web's 0.72 cm most of the disc lies
        # under it in Unreal's depth test, so it lies at 0.93 cm, just over the well)
        return crumbs + [(CYLINDER, (0, 0, 0.93), (0.15, 0.15, 0.0005), over(0x8a6a3c, 0.35, PORCELAIN), 2)]
    if kind == "board":  # board(): juice stains where things were cut, on its 2.2 cm top (dirty)
        return [(CYLINDER, (x * 100, z * 100, 2.27), (2 * r, 2 * r, 0.0005), over(0x7a8a4a, 0.35, WOOD), 2)
                for x, z, r in ((-0.05, -0.06, 0.05), (0.06, 0.03, 0.035), (-0.12, 0.05, 0.03))]
    if kind == "glass":  # glass(): a milky film just inside (INNER, r 2.7-3.3 cm, 0.9-10.6 cm up), white at 0.22
        return [(CYLINDER, (0, 0, 5.75), (0.0615, 0.0615, 0.097), srgb(0xffffff, 0.22), 2)]
    blades = {"knife": (0.15, 0.03, 0x9fbf6a, 0.06, 0.0103), "butterKnife": (0.06, 0.016, 0xf2dc86, 0.04, 0.0078),
              "cheeseSlicer": (0.07, 0.05, 0xf0d070, 0.08, 0.0063)}  # bladeSmear(w, d, colour, x, y), opacity 0.55
    if kind in blades:
        w, d, colour, x, y = blades[kind]
        return [(PLANE, (x * 100, 0, y * 100 + 0.02), (w, d, 1), over(colour, 0.55, STEEL), 2)]
    return []


# #3161: asset_reuse.fresh_material (the shared form of this file's first fix, which also resets the material's settings)
fresh_material = asset_reuse.fresh_material


def dirt_material():
    """M_LundenDishDirt: translucent, two-sided, lit as the surface under it (Colour as base colour, Opacity per overlay).
    The web's MeshBasicMaterial is unlit, but an unlit brown at 0.35 over Unreal's lit white plate read as a pale disc,
    not a smear (#2910), so the dirt takes the plate's light (deviation)."""
    m = fresh_material(DIRT)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    mel = u.MaterialEditingLibrary
    colour = mel.create_material_expression(m, u.MaterialExpressionVectorParameter, -400, 0)
    colour.set_editor_property("parameter_name", "Colour")
    colour.set_editor_property("default_value", u.LinearColor(1, 1, 1, 1))
    opacity = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -400, 200)
    opacity.set_editor_property("parameter_name", "Opacity")
    opacity.set_editor_property("default_value", 0.35)
    rough = mel.create_material_expression(m, u.MaterialExpressionConstant, -400, 300)
    rough.set_editor_property("r", 0.6)
    mel.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(opacity, "", u.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    if not pp.ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + DIRT)
    return m


def solid_material():
    """M_LundenDishDirtSolid: opaque, lit; Colour as base colour (the crumbs and the pre-blended smears)."""
    m = fresh_material(SOLID)
    mel = u.MaterialEditingLibrary
    colour = mel.create_material_expression(m, u.MaterialExpressionVectorParameter, -400, 0)
    colour.set_editor_property("parameter_name", "Colour")
    colour.set_editor_property("default_value", u.LinearColor(1, 1, 1, 1))
    rough = mel.create_material_expression(m, u.MaterialExpressionConstant, -400, 300)
    rough.set_editor_property("r", 0.6)
    mel.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    if not pp.ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + SOLID)
    return m


def read_spec(path):
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract["formatVersion"] != 1 or contract["levels"] != ["clean", "used", "dirty"]:
        raise RuntimeError("Invalid dishes contract")
    interaction = json.loads(path.read_text(encoding="utf-8"))["interaction"]
    # (a type that starts dirty is no dish: the laundry's garments, #2891, are washed in the machine)
    types = {w["type"]: w for w in contract["washable"] if w["start"] == "clean"}
    def kind(item):  # (the board's rack is no store in the export: no front, so no `store` row; its id names it)
        if item["id"].startswith("furn_living_glass_"):
            return "glass"  # #2341: the living room's glasses (no store: their home is in BESTÅ)
        return "board" if item["id"].startswith("furn_life_boardRack_") else item.get("store", {}).get("type")

    items = [{"id": i["id"], "name": i["name"], "type": kind(i)} for i in interaction["carry"]["items"] if kind(i) in types]
    if not items:
        raise RuntimeError("No washable carry item in the export")
    for item in items:
        if types[item["type"]]["start"] != "clean":
            raise RuntimeError(f"{item['id']} would not start clean: Levels' missing value is clean")
    cups = interaction.get("coffee", {}).get("cups", [])
    cup_indices = list(range(len(items), len(items) + len(cups)))
    items.extend({"id": cup["id"], "name": "koppen", "type": "coffeeCup"} for cup in cups)
    taps = [t["id"] for t in interaction["taps"] if t["name"] in contract["taps"] and not t["shower"]]
    if len(taps) != len(contract["taps"]):
        raise RuntimeError(f"The export does not name the wash taps {contract['taps']}")
    flat, _ = hand_stores.slots_of(interaction["carry"])
    clean_only = set(contract["cleanOnly"])
    if not clean_only & {store["id"] for store, _ in flat}:  # (the board's rack is no store in the export yet)
        raise RuntimeError(f"The export has none of the cleanOnly stores {sorted(clean_only)}")
    return {"items": items, "taps": taps, "seconds": contract["washSeconds"], "goals": contract["goals"],
            "slotCleanOnly": [store["id"] in clean_only for store, _ in flat], "cupIndices": cup_indices,
            "cupRingBelowFill": contract["cupRingBelowFill"],
            "overlays": [[i, list(o[1]), list(o[2]), list(o[3]), o[4], o[0]] for i, item in enumerate(items)
                         # (the web's things.js Glass shows no dirt: the life glass's film would not fit a stemmed one)
                         if not item["id"].startswith("furn_living_glass_") for o in dirt(item["type"])]}


def is_valid(g, obj):
    return g.pure(K + "IsValid", Object=obj)


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def build_functions(bp):
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump
    g, p = pp.function(bp, "Key", [("Index", pp.INT)], [("Key", pp.STRING)], pure=True)
    ident = g.pure(S + "Conv_NameToString", InName=g.item(g.get("ItemTags"), p["Index"]))
    g.ret(Key=g.pure(S + "Concat_StrStr", A=KEY, B=ident))

    # Find(Thing) -> Index: the washable thing the actor is (its export id is an actor tag), or -1
    g, p = pp.function(bp, "Find", [("Thing", ACTOR)], [("Index", pp.INT)])
    g.set("Found", -1)
    invalid = g.branch(is_valid(g, p["Thing"]))
    tag, i, done = g.loop(g.get("ItemTags"))
    g.branch(g.pure("Actor:ActorHasTag", target=p["Thing"], Tag=tag))
    g.set("Found", i)
    end = merge(g, [done, invalid], 500)
    end.ret(Index=end.get("Found"))

    # Refuse(Text): the web's refusal (its prompt text) on the badge line (#2874), kept for tests and logged
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # #2874: on the badge line, as the web's life.say

    # CollectLooks(): lifemodels.js's dirt as hidden overlays on each washable thing's actor (once)
    g, _ = pp.function(bp, "CollectLooks")
    for var in ("Overlays", "OverlayOf", "CupRings", "CupRingOf"):
        g.run(A + "Array_Clear", TargetArray=g.get(var))
    _, k, done = g.loop(g.get("OvItem"))
    tag = g.item(g.get("ItemTags"), g.item(g.get("OvItem"), k))
    root, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    place = g.op("MakeTransform", Location=g.item(g.get("OvLocation"), k), Scale=g.item(g.get("OvScale"), k))
    added = g.run("Actor:AddComponentByClass", target=root, Class="/Script/Engine.StaticMeshComponent",
                  bManualAttachment=False, RelativeTransform=place)
    mesh = g.cast(pp.out(added, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    g.run("StaticMeshComponent:SetStaticMesh", target=mesh, NewMesh=g.item(g.get("OvMesh"), k))
    g.run("PrimitiveComponent:SetCollisionEnabled", target=mesh, NewType="NoCollision")
    g.run("PrimitiveComponent:SetCastShadow", target=mesh, NewCastShadow=False)
    g.run("SceneComponent:SetVisibility", target=mesh, bNewVisibility=False, bPropagateToChildren=False)
    made = g.node_of("PrimitiveComponent:CreateDynamicMaterialInstance", target=mesh, ElementIndex=0,
                     SourceMaterial=g.item(g.get("OvMaterial"), k), OptionalName="None")
    material = pp.out(made, "ReturnValue")
    colour = g.item(g.get("OvColour"), k)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=material, ParameterName="Colour", Value=colour)
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=material, ParameterName="Opacity",
          Value=pp.out(g.node_of("KismetMathLibrary:BreakColor", InColor=colour), "A"))
    g.run(A + "Array_Add", TargetArray=g.get("Overlays"), NewItem=mesh)
    g.run(A + "Array_Add", TargetArray=g.get("OverlayOf"), NewItem=k)
    g = g.fork(done, 700)
    cup, _, _ = g.loop(g.get("CupIndices"))
    cup_id = g.pure(S + "Conv_NameToString", InName=g.item(g.get("ItemTags"), cup))
    ring_tag = g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="dishRing:", B=cup_id))
    ring, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=ring_tag))
    g.run(A + "Array_Add", TargetArray=g.get("CupRings"), NewItem=ring)
    g.run(A + "Array_Add", TargetArray=g.get("CupRingOf"), NewItem=cup)

    # Component visibility combines dirt and drink. The hand owns the actor's hidden flag while pocketed.
    g, _ = pp.function(bp, "ApplyCupRings")
    ring, i, _ = g.loop(g.get("CupRings"))
    item = g.item(g.get("CupRingOf"), i)
    used = g.op("Greater_IntInt", A=g.item(g.get("Levels"), item), B=0)
    exposed = g.op("Not_PreBool", A=g.item(g.get("CupCovered"), item))
    g.run("SceneComponent:SetVisibility", target=g.pure("Actor:K2_GetRootComponent", target=ring),
          bNewVisibility=g.op("BooleanAND", A=used, B=exposed), bPropagateToChildren=False)

    g, p = pp.function(bp, "CoverCupRing", [("Cup", ACTOR), ("Fill", pp.REAL)])
    item = pp.out(g.run(ME + "Find", Thing=p["Cup"]), "Index")
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    covered = g.op("GreaterEqual_DoubleDouble", A=p["Fill"], B=g.get("CupRingBelowFill"))
    g.run(A + "Array_Set", TargetArray=g.get("CupCovered"), Index=item, Item=covered, bSizeToFit=False)
    g.run(ME + "ApplyCupRings")

    # ApplyLooks(): an overlay shows while its thing is at its level (crumbs: used, the smears and the film: dirty)
    g, _ = pp.function(bp, "ApplyLooks")
    part, i, done = g.loop(g.get("Overlays"))
    o = g.item(g.get("OverlayOf"), i)
    level = g.item(g.get("Levels"), g.item(g.get("OvItem"), o))
    g.run("SceneComponent:SetVisibility", target=part, bPropagateToChildren=False,
          bNewVisibility=g.op("EqualEqual_IntInt", A=level, B=g.item(g.get("OvShow"), o)))
    g.fork(done, 500).run(ME + "ApplyCupRings")

    # Restore(): the active player's levels once the kitchen is loaded (a looping timer until then)
    g, _ = pp.function(bp, "Restore")
    level = g.pure(G + "GetStreamingLevel", PackageName=INTERACTION)
    g.branch(is_valid(g, level))
    g.branch(g.pure("LevelStreaming:IsLevelVisible", target=level))
    coffee = g.pure(G + "GetStreamingLevel", PackageName=COFFEE)
    no_coffee = g.branch(is_valid(g, coffee))
    g.branch(g.pure("LevelStreaming:IsLevelVisible", target=coffee))
    g = merge(g, [g.exec, no_coffee], 350)
    loaded = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(is_valid(g, loaded))
    g.set("Profile", g.get("PlayerId", DATA, loaded))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Restore")
    values = g.get(SAVE_MAP, DATA, loaded)
    _, i, done = g.loop(g.get("ItemTags"))
    mark = g.node_of(MAP + "Map_Find", TargetMap=values, Key=g.pure(ME + "Key", result="Key", Index=i))
    saved = g.op("Clamp", Value=g.op("Round", A=pp.out(mark, "Value")), Min=0, Max=2)
    g.run(A + "Array_Set", TargetArray=g.get("Levels"), Index=i, Item=saved, bSizeToFit=False)
    g = g.fork(done, 650)
    cup, cup_number, done = g.loop(g.get("CupIndices"))
    fill_key = g.pure(S + "Concat_StrStr", A="l1007.coffee.cup.",
                      B=g.pure(S + "Conv_IntToString", InInt=cup_number))
    fill = pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=fill_key), "Value")
    covered = g.op("GreaterEqual_DoubleDouble", A=fill, B=g.get("CupRingBelowFill"))
    g.run(A + "Array_Set", TargetArray=g.get("CupCovered"), Index=cup, Item=covered, bSizeToFit=False)
    g = g.fork(done, 950)
    g.run(ME + "CollectLooks")
    g.run(ME + "ApplyLooks")
    g.set("Ready", True)

    # Commit(Index, Level): read the profile right before writing, so its other keys survive
    g, p = pp.function(bp, "Commit", [("Index", pp.INT), ("Level", pp.INT)])
    saved = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(is_valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", DATA, saved), B=g.get("Profile")))
    g.run(MAP + "Map_Add", TargetMap=g.get(SAVE_MAP, DATA, saved), Key=g.pure(ME + "Key", result="Key", Index=p["Index"]),
          Value=g.op("Conv_IntToDouble", InInt=p["Level"]))
    written = g.run(PROFILE + ":WriteSave", Save=saved)
    g.branch(pp.out(written, "Success"))
    g.run(A + "Array_Set", TargetArray=g.get("Levels"), Index=p["Index"], Item=p["Level"], bSizeToFit=False)
    g.run(ME + "ApplyLooks")

    # Soil(Id, Level) -> Changed: used (1) or dirty (2), never cleaner than it is
    g, p = pp.function(bp, "Soil", [("Id", pp.STRING), ("Level", pp.INT)], [("Changed", pp.BOOL)])
    g.set("Found", -1)
    tag, i, done = g.loop(g.get("ItemTags"))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.pure(S + "Conv_NameToString", InName=tag), B=p["Id"]))
    g.set("Found", i)
    g = g.fork(done, 500)
    found = g.get("Found")
    known = g.op("BooleanAND", A=g.get("Ready"), B=g.op("GreaterEqual_IntInt", A=found, B=0))
    no = g.branch(g.op("BooleanAND", A=known, B=g.op("InRange_IntInt", Value=p["Level"], Min=1, Max=2,
                                                     InclusiveMin=True, InclusiveMax=True)))
    same = g.branch(g.op("Greater_IntInt", A=p["Level"], B=g.item(g.get("Levels"), g.get("Found"))))
    g.run(ME + "Commit", Index=g.get("Found"), Level=p["Level"])
    g.ret(Changed=True)
    merge(g, [no, same], 800).ret(Changed=False)

    # Unscrub(): the scrub's pose ends; a thing still in the hand is back at its held pose
    g, _ = pp.function(bp, "Unscrub")
    g.run(K + "K2_ClearTimer", FunctionName="Scrub")
    thing = g.get("JobActor")
    camera = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.op("BooleanAND", A=g.get("Scrubbing"), B=is_valid(g, thing)))
    g.set("Scrubbing", False)
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=thing), B=camera))
    g.run("Actor:K2_SetActorRelativeLocation", target=thing, NewRelativeLocation=g.get("ScrubBase"), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=thing, NewRelativeRotation=g.get("ScrubTurn"), bSweep=False, bTeleport=True)

    # Scrub(), every SCRUB_TICK: dishes.js wash animate, round and round under the stream (web metres -> cm; its x right,
    # y up and rotation.z about the view are the camera frame's Y, Z and roll)
    g, _ = pp.function(bp, "Scrub")
    thing = g.get("JobActor")
    camera = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    gone = g.branch(g.op("BooleanAND", A=is_valid(g, thing), B=g.op(
        "EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=thing), B=camera)))
    k = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("ScrubStart")),
             B=g.get("WashSeconds"))
    a = g.op("Sin", A=g.op("Multiply_DoubleDouble", A=3.14159265, B=g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=k, B=1.2))))
    w = g.op("Multiply_DoubleDouble", A=k, B=31.4159265)
    sin_a = g.op("Multiply_DoubleDouble", A=g.op("Sin", A=w), B=a)
    right = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.op("Cos", A=w), B=a), B=2.5)
    up = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=a, B=-7.0), B=g.op("Multiply_DoubleDouble", A=sin_a, B=1.2))
    g.run("Actor:K2_SetActorRelativeLocation", target=thing, bSweep=False, bTeleport=True, NewRelativeLocation=g.op(
        "Add_VectorVector", A=g.get("ScrubBase"), B=g.op("MakeVector", X=0.0, Y=right, Z=up)))
    roll = g.op("Multiply_DoubleDouble", A=sin_a, B=0.25 * 57.2957795)
    g.run("Actor:K2_SetActorRelativeRotation", target=thing, bSweep=False, bTeleport=True, NewRelativeRotation=g.op(
        "ComposeRotators", A=g.get("ScrubTurn"), B=g.op("MakeRotator", Roll=roll, Pitch=0.0, Yaw=0.0)))
    g.fork(gone, 500).run(K + "K2_ClearTimer", FunctionName="Scrub")

    # Finish(): the scrub is over (dishes.js wash commit + emit 'washed')
    g, _ = pp.function(bp, "Finish")
    g.run(ME + "Unscrub")
    thing = g.get("JobActor")
    g.branch(is_valid(g, thing))
    camera = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=thing), B=camera))
    tap = g.get("JobTap")
    g.branch(is_valid(g, tap))
    g.branch(g.get("TargetOpen", TAP, tap))
    g.run(ME + "Commit", Index=g.get("JobItem"), Level=0)
    g.set("Washed", g.op("Add_IntInt", A=g.get("Washed"), B=1))
    g.run(ME + "CountStat", Key="washed", Amount=1)  # dishes.js commit: life.bump('washed', 1) (#2876)
    pawn = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPawn"], u.Pawn.static_class())
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure("Pawn:GetController", target=pawn), ComponentClass=TASKS)
    g.branch(is_valid(g, tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    task, i, _ = g.loop(g.get("GoalTasks"))
    g.run(TASKS + ":CompleteGoal", target=typed, Task=task, Goal=g.item(g.get("GoalIds"), i))

    # TryUse(Held, HitActor) -> Used
    hand_class = pp.class_path(HAND)
    g, p = pp.function(bp, "TryUse", [("Held", ACTOR), ("HitActor", ACTOR)], [("Used", pp.BOOL)])
    unready = g.branch(g.get("Ready"))
    index = pp.out(g.run(ME + "Find", Thing=p["Held"]), "Index")
    other = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
    g.set("Aimed", index)
    # #2910: a used or dirty thing at an open cleanOnly store's free slot (the hand's AimSlot, as its stores would take
    # it next) is refused: life.js "Diska den först". A shut front stays the hand's to open.
    clean_now = g.branch(g.op("Greater_IntInt", A=g.item(g.get("Levels"), g.get("Aimed")), B=0))
    hand = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=hand_class)
    no_hand = g.branch(is_valid(g, hand))
    typed_hand = pp.cast_component(g, hand, HAND)
    slot = pp.out(g.node_of(hand_class + ":AimSlot", target=typed_hand), "Slot")
    g.set("AimedSlot", slot)
    no_slot = g.branch(g.op("GreaterEqual_IntInt", A=g.get("AimedSlot"), B=0))
    g.set("AimedOpen", g.pure(hand_class + ":FrontOpen", target=typed_hand, result="Open", Slot=g.get("AimedSlot")))
    allowed = g.branch(g.op("BooleanAND", A=g.get("AimedOpen"), B=g.item(g.get("SlotCleanOnly"), g.get("AimedSlot"))))
    g.run(ME + "Refuse", Text=WASH_FIRST)
    g.ret(Used=True)
    g = merge(g, [clean_now, no_hand, no_slot, allowed], 400)
    missed = g.branch(is_valid(g, p["HitActor"]))
    parent = g.pure("Actor:GetAttachParentActor", target=p["HitActor"])
    cast = g.at(g.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(), []))
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), u.load_class(None, TAP)):
        raise RuntimeError("Could not cast to the kitchen tap")
    g.step(cast)
    pp.link(parent, pp.inp(cast, "Object"))
    tap = pp.cast_out(cast)
    elsewhere = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("TapIds"), ItemToFind=g.get("Id", TAP, tap)))
    idle = g.branch(g.pure(K + "K2_IsTimerActive", FunctionName="Finish"))
    g.ret(Used=True)  # (scrubbing: the press is taken, nothing more)
    g = g.fork(idle, 1300)
    closed = g.branch(g.get("TargetOpen", TAP, tap))
    clean = g.branch(g.op("Greater_IntInt", A=g.item(g.get("Levels"), g.get("Aimed")), B=0))
    # #2910: a glass with milk in it (build_drinks.py's l1007.drinks.<id>) is emptied first
    saved = g.pure(PROFILE + ":LoadSave", result="Save")
    unsaved = g.branch(is_valid(g, saved))
    milk = g.node_of(MAP + "Map_Find", TargetMap=g.get(SAVE_MAP, DATA, saved), Key=g.pure(
        S + "Concat_StrStr", A=MILK_KEY, B=g.pure(S + "Conv_NameToString", InName=g.item(g.get("ItemTags"), g.get("Aimed")))))
    empty = g.branch(g.op("BooleanAND", A=pp.out(milk, "ReturnValue"), B=g.op("Greater_DoubleDouble", A=pp.out(milk, "Value"), B=0.5)))
    g.run(ME + "Refuse", Text=MILK_FIRST)
    g.ret(Used=True)
    g = merge(g, [unsaved, empty], 1450)
    g.set("JobItem", g.get("Aimed"))
    g.set("JobActor", p["Held"])
    g.set("JobTap", tap)
    view = g.pure("Actor:GetTransform", target=g.pure(G + "GetPlayerCameraManager", PlayerIndex=0))
    g.set("ScrubBase", g.op("InverseTransformLocation", T=view, Location=g.pure("Actor:K2_GetActorLocation", target=p["Held"])))
    g.set("ScrubTurn", g.op("InverseTransformRotation", T=view, Rotation=g.pure("Actor:K2_GetActorRotation", target=p["Held"])))
    g.set("ScrubStart", g.pure(G + "GetTimeSeconds"))
    g.set("Scrubbing", True)
    g.run(K + "K2_SetTimer", FunctionName="Scrub", Time=SCRUB_TICK, bLooping=True)
    at = g.pure("Actor:K2_GetActorLocation", target=p["Held"])
    g.run(room_audio.PLAY, Sound=g.get("ScrubSound"), Location=at)
    g.run(A + "Array_Add", TargetArray=g.get("Heard"), NewItem="handwash")
    g.run(K + "K2_SetTimer", FunctionName="Finish", Time=g.get("WashSeconds"), bLooping=False)
    g.ret(Used=True)
    on = g.fork(closed, 1600)
    on.run(TAP + ":OpenDoor", target=tap)
    on.ret(Used=True)
    off = g.fork(clean, 1850)
    off.run(TAP + ":CloseDoor", target=tap)
    off.ret(Used=True)
    merge(g, [unready, other, missed, pp.out(cast, "CastFailed"), elsewhere], 2100).ret(Used=False)


def clean_up(bp):
    """#2837: CleanUp(Everything): the chat's cleaning codes (src/cheatclean.js cleanHome): every used or dirty thing
    clean, saved (Commit), and sent back to its own free slot (BPC_LundenHand.SendHome; #3354: the web's dirtyDishes go
    home). A glass that kept its drink (build_drinks.py's CleanUp, before this one, empties every other) stays where it
    is, as the web's full glass; the cups keep their place."""
    hand_class = pp.class_path(HAND)
    g, _ = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(g.get("Ready"))
    hand = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=hand_class)
    g.branch(is_valid(g, hand))
    typed_hand = pp.cast_component(g, hand, HAND)
    saved = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(is_valid(g, saved))
    level, i, _ = g.loop(g.get("Levels"))
    g.branch(g.op("Greater_IntInt", A=level, B=0))
    g.run(ME + "Commit", Index=i, Level=0)
    g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("CupIndices"), ItemToFind=i)))
    tag = g.item(g.get("ItemTags"), i)
    drink = g.node_of(MAP + "Map_Find", TargetMap=g.get(SAVE_MAP, DATA, saved),
                      Key=g.pure(S + "Concat_StrStr", A=MILK_KEY, B=g.pure(S + "Conv_NameToString", InName=tag)))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=pp.out(drink, "ReturnValue"),
                                         B=g.op("Greater_DoubleDouble", A=pp.out(drink, "Value"), B=0.5))))
    g.run(hand_class + ":SendHome", target=typed_hand, Item=tag)


def build(spec):
    if SAVE_MAP not in {str(n) for n in pp.BP.list_member_variable_names(pp.ASSETS.load_asset(DATA.split(".")[0]))}:
        raise RuntimeError("The profile must provide KitchenValues first (build_save.py)")
    if not u.load_class(None, TASKS):
        raise RuntimeError("Build the tasks first (build_tasks.py)")
    if not u.load_class(None, pp.class_path(HAND)):
        raise RuntimeError("Build the hand first (build_hand.py): the cleanOnly refusal asks its AimSlot")
    see_through = pp.ASSETS.load_asset(DIRT) if tracked_assets.locked_out(DIRT) else dirt_material()
    solid = pp.ASSETS.load_asset(SOLID) if tracked_assets.locked_out(SOLID) else solid_material()
    sound = dishes_audio.build(PROJECT, float(spec["seconds"]))
    bp = pp.fresh_component(COMPONENT, FUNCTIONS)
    pp.variables(bp, {"ItemTags": pp.array(pp.NAME), "ItemNames": STRINGS, "Levels": pp.array(pp.INT), "TapIds": STRINGS,
                      "WashSeconds": pp.REAL, "GoalTasks": STRINGS, "GoalIds": STRINGS,
                      "Profile": pp.STRING, "Ready": pp.BOOL, "Found": pp.INT, "Aimed": pp.INT,
                      "OvItem": pp.array(pp.INT), "OvLocation": pp.array(pp.VEC), "OvScale": pp.array(pp.VEC),
                      "OvColour": pp.array(COLOUR), "OvShow": pp.array(pp.INT), "OvMesh": pp.array(MESH),
                      "OvMaterial": pp.array(pp.BP.get_object_reference_type(u.MaterialInterface.static_class())),
                      "Overlays": pp.array(PART), "OverlayOf": pp.array(pp.INT), "SlotCleanOnly": pp.array(pp.BOOL),
                      "CupIndices": pp.array(pp.INT), "CupRings": pp.array(ACTOR), "CupRingOf": pp.array(pp.INT),
                      "CupCovered": pp.array(pp.BOOL), "CupRingBelowFill": pp.REAL,
                      "AimedSlot": pp.INT, "AimedOpen": pp.BOOL, "LastRefusal": pp.STRING, "Heard": STRINGS,
                      "ScrubSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()), "Scrubbing": pp.BOOL,
                      "ScrubStart": pp.REAL, "ScrubBase": pp.VEC, "ScrubTurn": pp.ROT, "JobItem": pp.INT, "JobActor": ACTOR,
                      "JobTap": pp.BP.get_object_reference_type(u.load_class(None, TAP)), "Washed": pp.INT})
    build_functions(bp)
    clean_up(bp)  # #2837
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Restore", Time=.25, bLooping=True)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    items = spec["items"]
    for name, value in {
        "ItemTags": [u.Name(i["id"]) for i in items], "ItemNames": [i["name"] for i in items], "Levels": [0] * len(items),
        "TapIds": spec["taps"], "WashSeconds": float(spec["seconds"]),
        "GoalTasks": [g["task"] for g in spec["goals"]], "GoalIds": [g["goal"] for g in spec["goals"]],
        "OvItem": [o[0] for o in spec["overlays"]], "OvLocation": [u.Vector(*o[1]) for o in spec["overlays"]],
        "OvScale": [u.Vector(*o[2]) for o in spec["overlays"]], "OvColour": [u.LinearColor(*o[3]) for o in spec["overlays"]],
        "OvShow": [o[4] for o in spec["overlays"]], "OvMesh": [u.load_asset(o[5]) for o in spec["overlays"]],
        "OvMaterial": [see_through if o[3][3] < 1 else solid for o in spec["overlays"]],
        "SlotCleanOnly": spec["slotCleanOnly"], "CupIndices": spec["cupIndices"], "CupCovered": [False] * len(items),
        "CupRingBelowFill": spec["cupRingBelowFill"],
        "ScrubSound": sound, "Found": -1, "Aimed": -1, "AimedSlot": -1, "JobItem": -1,
    }.items():
        defaults.set_editor_property(name, value)
    return bp


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    spec = read_spec(Path(args[0]) if args else PROJECT / "Import/measurements.json")
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + Path(__file__).with_name("say_hud.py").read_bytes().replace(b"\r\n", b"\n")
                           + json.dumps(spec, sort_keys=True).encode()).hexdigest()
    asset = pp.ASSETS.load_asset(COMPONENT) if pp.ASSETS.does_asset_exist(COMPONENT) else None
    if asset and pp.ASSETS.get_metadata_tag(asset, SPEC_TAG) == stamp and "--force" not in argv:
        pp.compiled(asset)
    elif "--check" in argv:
        raise RuntimeError(f"Rebuild the dishes component from the current export and contract ({stamp[:16]})")
    else:
        asset = build(spec)
        pp.ASSETS.set_metadata_tag(asset, SPEC_TAG, stamp)
        pp.compiled(asset)
        if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + COMPONENT)
    u.log(f"LUNDEN_DISHES_OK items={len(spec['items'])} taps={spec['taps']} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
