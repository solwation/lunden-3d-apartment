"""Build L1007's laundry chain (#2891, part of #2651): basket → washer → dryer → fold → wardrobe, with real garments.

    run-python.ps1 tools/unreal-engine/python/build_laundry.py [<measurements.json>] [--force | --check]

measurements.json interaction.laundry (export-laundry.js) carries each machine's door (a storage row, opened and shut with E
like a cupboard), store, programme seconds and panel, the three garments (carry items whose home is the basket; parts
<id>__1 body, __2 dirt spot, __3 folded stack), the wardrobes' laundry shelves and the web's texts; interaction.carry.stores
the basket's, the drums' and the shelves' slots. This builder makes Generated/Laundry/Level_l1007_laundry with one
BP_LundenLaundry actor that owns the rules of src/laundryprogramme.js and src/laundry.js for the active local player:
  UseLaundry(Hit, Held, HasHeld, Slot) -> Used
      called by BPC_LundenHand.TryUse after the microwave (laundry_hand.py). E on a panel starts the programme (refused
      without power, with the door open, an empty drum, a washer with only clean clothes, a dryer with an unwashed garment or
      nothing wet) or, while it runs, shows its status. A garment in the hand aimed at a slot: not into the kitchen's stores
      ("Här lägger du bara kläder"), not into an open running machine, and at a wardrobe shelf it must be clean and dry and is
      folded first (the web's laundryFold); the hand then puts it in.
  TickLaundry(Delta)
      a running programme pauses while its door is open (or still swinging) and goes on when it is shut; it stands still in a
      power cut (MPC PowerAvailable) and goes on with the time left; at 0 only the garments that were inside at the start and
      still are become clean and wet (washer) or dry (dryer, clean wet ones only).
  State   each garment's bits (1 clean, 2 wet, 4 folded; missing = dirty, dry, loose as the web's ITEMS.laundryClothes) and
      each machine's phase (0 idle, 1 running, 2 paused, 3 done), time left and the garments it started with, in the active
      player's KitchenValues as l1007.laundry.<garment id> and l1007.laundry.<washer|dryer>.<phase|left|ids>. Written at
      every change and every SAVE_EVERY s while a programme runs; Återställ hemmet clears KitchenValues and restarts the map,
      so everything starts over as the web's reset. Where the garments lie is the hand's save (store slots, HomeTransforms).
  Looks   a dirty garment shows its dirt spot, a wet one its colour times interaction.laundry.wet, a folded one the stack
      instead of the crumpled body; each panel shows the web's label (no ▶: the sign font has no such glyph).
CleanUp(Everything) (#2837): the larger chat cleaning code's laundry: the machines idle, every garment clean, dry and folded.
Deviations: no sounds (sfx.dishwasher / fan / pling) (refusals show on the badge line, #2874), the wardrobe shelf is reachable without sliding its door aside first, and the panel text stays white (the web
colours "Paus" orange and "Klart" green). Build after build_save.py and before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import river_material  # noqa: E402  #3097: the locked exposure's display gain
import say_hud  # noqa: E402  #2874
import sign_font  # noqa: E402
from build_pilot_doors import DOOR, attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_microwave import text_material  # noqa: E402

PATH = "/Game/Lunden/Laundry/BP_LundenLaundry"
LEVEL = "/Game/Lunden/Generated/Laundry/Level_l1007_laundry"
FOLDER = "/Game/Lunden/Laundry"
STAMP = "Lunden.SpecHash"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
PROFILE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
DATA = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
INTERACTION = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
SAVE_MAP = "KitchenValues"
KEY = "l1007.laundry."
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
TEXT = pp.BP.get_object_reference_type(u.TextRenderComponent.static_class())
COLOUR = pp.BP.get_struct_type(u.LinearColor.static_struct())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
STRINGS = pp.array(pp.STRING)
IN_DRUM = 2.0  # cm: a garment this close to a drum slot's pose lies in that drum (the slots do not ride with the door)
SAVE_EVERY = 3.0  # s: how often a running programme's time left is written (the web saves on every change; *guess*)
TEXT_SIZE = 2.6  # cm: the panel's letters (the web's 30 px font on a 64 px canvas of the panel's 6.5 cm height, a bit smaller)
CLEAN, WET, FOLDED = 1, 2, 4
KINDS = {"laundryBasket": 1, "laundryWasher": 2, "laundryDryer": 3}  # the hand's slot → laundry store kind (4: a shelf)
VARIABLES = {
    "GarmentTags": pp.array(pp.NAME), "CarryTags": pp.array(pp.NAME), "BodyTags": pp.array(pp.NAME),
    "DirtTags": pp.array(pp.NAME), "FoldTags": pp.array(pp.NAME), "Garments": pp.array(ACTOR), "Bodies": pp.array(ACTOR),
    "Dirts": pp.array(ACTOR), "Folds": pp.array(ACTOR), "State": pp.array(pp.INT), "Looks": pp.array(MID),
    "LookGarment": pp.array(pp.INT), "LookColour": pp.array(COLOUR), "WetTint": pp.REAL,
    "DoorTags": pp.array(pp.NAME), "Doors": pp.array(ACTOR), "Phase": pp.array(pp.INT), "Left": pp.array(pp.REAL),
    "Ids": pp.array(pp.INT), "Seconds": pp.array(pp.REAL), "ShutFor": pp.array(pp.REAL), "DoorSeconds": pp.array(pp.REAL),
    "MachineKeys": STRINGS, "Panels": pp.array(ACTOR), "Digits": pp.array(TEXT), "Labels": pp.array(ACTOR),
    "DrumSpots": pp.array(pp.VEC), "DrumMachine": pp.array(pp.INT), "SlotKinds": pp.array(pp.INT),
    "TextStart": STRINGS, "TextRun": STRINGS, "TextDone": STRINGS, "TextEmpty": STRINGS, "TextBusy": STRINGS,
    "TextFinished": STRINGS, "TextPause": pp.STRING, "TextPower": pp.STRING, "TextShut": pp.STRING, "TextClean": pp.STRING,
    "TextDry": pp.STRING, "TextWashFirst": pp.STRING, "TextOnlyClothes": pp.STRING, "TextWashGarment": pp.STRING,
    "TextDryGarment": pp.STRING, "Profile": pp.STRING, "Ready": pp.BOOL, "LastRefusal": pp.STRING, "Said": pp.STRING,
    "Shown": STRINGS, "SaveClock": pp.REAL, "Count": pp.INT, "AnyDirty": pp.BOOL, "AnyWet": pp.BOOL, "Found": pp.INT,
    "Mask": pp.INT, "Washed": pp.INT, "Dried": pp.INT, "Folded": pp.INT,
}
FUNCTIONS = ("FindFixtures", "Powered", "DoorOpen", "Busy", "Bit", "Inside", "Scan", "StartReason", "Refuse", "Key",
             "Commit", "ApplyLooks", "Restore", "Start", "Finish", "Display", "TickMachine", "TickLaundry", "GarmentIndex",
             "Fold", "UseLaundry", "CleanUp")


def join(g, *pins):
    """One exec line again from several (a Branch on true that every pin enters)."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def put(g, array, index, source):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=source, bSizeToFit=True)


def first_tagged(g, tag):
    """The first actor with `tag` (None when there is none): GetAllActorsWithTag's element 0."""
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    return g.item(found, 0)


def camera(g):
    return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)


def fixtures(bp, me):
    # FindFixtures(): the doors, the garments (the parent of each carry box) and their parts, and a dynamic material on
    # every body and stack, with its own base colour remembered
    g, _ = pp.function(bp, "FindFixtures")
    for var in ("Looks", "LookGarment", "LookColour"):
        g.run(A + "Array_Clear", TargetArray=g.get(var))
    tag, m, done = g.loop(g.get("DoorTags"))
    put(g, "Doors", m, first_tagged(g, tag))
    g = g.fork(done, 300)
    tag, i, done = g.loop(g.get("GarmentTags"))
    put(g, "Garments", i, g.pure("Actor:GetAttachParentActor", target=first_tagged(g, g.item(g.get("CarryTags"), i))))
    put(g, "Bodies", i, first_tagged(g, g.item(g.get("BodyTags"), i)))
    put(g, "Dirts", i, first_tagged(g, g.item(g.get("DirtTags"), i)))
    put(g, "Folds", i, first_tagged(g, g.item(g.get("FoldTags"), i)))
    for parts in ("Bodies", "Folds"):
        part = g.item(g.get(parts), i)
        mesh = g.pure("Actor:GetComponentByClass", target=part, ComponentClass="/Script/Engine.StaticMeshComponent")
        typed = g.cast(mesh, ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
        material = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=typed, ElementIndex=0)
        skip = g.branch(valid(g, material))
        g.run(A + "Array_Add", TargetArray=g.get("Looks"), NewItem=material)
        g.run(A + "Array_Add", TargetArray=g.get("LookGarment"), NewItem=i)
        g.run(A + "Array_Add", TargetArray=g.get("LookColour"), NewItem=g.pure(
            "MaterialInstanceDynamic:K2_GetVectorParameterValue", target=material, ParameterName="BaseColorFactor"))
        join(g, g.exec, skip)
    _ = tag


def helpers(bp, me):
    # Powered: the mains (main.js POWERED; laundryprogramme.js mains)
    g, _ = pp.function(bp, "Powered", [], [("Yes", pp.BOOL)], pure=True)
    power = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    g.ret(Yes=g.op("Greater_DoubleDouble", A=power, B=0.5))

    # DoorOpen(M): the door is open or still swinging (the web's door.isOpen || door.t > 0); no door counts as shut
    door_cls = u.load_class(None, DOOR)
    g, p = pp.function(bp, "DoorOpen", [("M", pp.INT)], [("Yes", pp.BOOL)])
    door = g.item(g.get("Doors"), p["M"])
    missing = g.branch(valid(g, door))
    typed = g.cast(door, ["CastToActor"], u.Actor.static_class(), door_cls)
    swinging = g.op("Less_DoubleDouble", A=g.item(g.get("ShutFor"), p["M"]), B=g.item(g.get("DoorSeconds"), p["M"]))
    g.ret(Yes=g.op("BooleanOR", A=g.get("TargetOpen", door_cls.get_path_name(), typed), B=swinging))
    g.fork(missing, 300).ret(Yes=False)

    g, p = pp.function(bp, "Busy", [("M", pp.INT)], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=g.op("InRange_IntInt", Value=g.item(g.get("Phase"), p["M"]), Min=1, Max=2, InclusiveMin=True, InclusiveMax=True))

    g, p = pp.function(bp, "Bit", [("G", pp.INT), ("B", pp.INT)], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=g.op("NotEqual_IntInt", A=g.op("And_IntInt", A=g.item(g.get("State"), p["G"]), B=p["B"]), B=0))

    # Inside(M, G): the garment lies on one of machine M's drum slots (not in the hand)
    g, p = pp.function(bp, "Inside", [("M", pp.INT), ("G", pp.INT)], [("Yes", pp.BOOL)])
    thing = g.item(g.get("Garments"), p["G"])
    g.branch(both(g, valid(g, thing), g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=thing), B=camera(g))))
    spot, k, done = g.loop(g.get("DrumSpots"))
    g.branch(both(g, g.op("EqualEqual_IntInt", A=g.item(g.get("DrumMachine"), k), B=p["M"]),
                  g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing), V2=spot), B=IN_DRUM)))
    g.ret(Yes=True)
    g.fork(done, 400).ret(Yes=False)

    # Scan(M): Count, AnyDirty, AnyWet and Mask (bit per garment) of what lies in machine M
    g, p = pp.function(bp, "Scan", [("M", pp.INT)])
    g.set("Count", 0)
    g.set("AnyDirty", False)
    g.set("AnyWet", False)
    g.set("Mask", 0)
    _, i, _ = g.loop(g.get("GarmentTags"))
    g.branch(g.pure(me + ":Inside", result="Yes", M=p["M"], G=i))
    g.set("Count", g.op("Add_IntInt", A=g.get("Count"), B=1))
    g.set("Mask", g.op("Or_IntInt", A=g.get("Mask"), B=g.op("Multiply_IntInt", A=1, B=g.op("Round", A=g.op(
        "MultiplyMultiply_FloatFloat", Base=2.0, Exp=g.op("Conv_IntToDouble", InInt=i))))))
    g.set("AnyDirty", g.op("BooleanOR", A=g.get("AnyDirty"), B=g.op("Not_PreBool", A=g.pure(me + ":Bit", result="Yes", G=i, B=CLEAN))))
    g.set("AnyWet", g.op("BooleanOR", A=g.get("AnyWet"), B=g.pure(me + ":Bit", result="Yes", G=i, B=WET)))

    # Refuse(Text): the web's blocked text or say() line on the badge line (#2874), kept for tests and the log
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # #2874: on the badge line, as the web's life.say

    # StartReason(M) -> Text: laundryprogramme.js startReason ('' = it may start)
    g, p = pp.function(bp, "StartReason", [("M", pp.INT)], [("Text", pp.STRING)])
    m = p["M"]
    lit = g.branch(g.pure(me + ":Powered", result="Yes"))
    idle = g.branch(g.op("Not_PreBool", A=g.pure(me + ":Busy", result="Yes", M=m)))
    shut = g.branch(g.op("Not_PreBool", A=g.pure(me + ":DoorOpen", result="Yes", M=m)))
    g.run(me + ":Scan", M=m)
    empty = g.branch(g.op("Greater_IntInt", A=g.get("Count"), B=0))
    washer = g.branch(g.op("EqualEqual_IntInt", A=m, B=0))
    g.ret(Text=g.op("SelectString", A="", B=g.get("TextClean"), bPickA=g.get("AnyDirty")))
    d = g.fork(washer, 400)
    unwashed = d.branch(d.op("Not_PreBool", A=d.get("AnyDirty")))
    d.ret(Text=d.op("SelectString", A="", B=d.get("TextDry"), bPickA=d.get("AnyWet")))
    d.fork(unwashed, 550).ret(Text=d.get("TextWashFirst"))
    g.fork(empty, 700).ret(Text=g.item(g.get("TextEmpty"), m))
    g.fork(shut, 850).ret(Text=g.get("TextShut"))
    g.fork(idle, 1000).ret(Text=g.item(g.get("TextBusy"), m))
    g.fork(lit, 1150).ret(Text=g.get("TextPower"))

    # GarmentIndex(Thing) -> Index (-1: not a garment)
    g, p = pp.function(bp, "GarmentIndex", [("Thing", ACTOR)], [("Index", pp.INT)])
    g.set("Found", -1)
    thing, i, done = g.loop(g.get("Garments"))
    g.branch(both(g, valid(g, p["Thing"]), g.op("EqualEqual_ObjectObject", A=thing, B=p["Thing"])))
    g.set("Found", i)
    g = g.fork(done, 300)
    g.ret(Index=g.get("Found"))


def saving(bp, me):
    g, p = pp.function(bp, "Key", [("Name", pp.STRING)], [("Key", pp.STRING)], pure=True)
    g.ret(Key=g.pure(S + "Concat_StrStr", A=KEY, B=p["Name"]))

    def machine_key(h, m, what):
        return h.pure(me + ":Key", result="Key", Name=h.pure(S + "Concat_StrStr", A=h.item(h.get("MachineKeys"), m), B=what))

    def garment_key(h, i):
        return h.pure(me + ":Key", result="Key", Name=h.pure(S + "Conv_NameToString", InName=h.item(h.get("GarmentTags"), i)))

    # Commit(): read the profile right before writing, so its other keys (coffee, dishes, watering …) survive
    g, _ = pp.function(bp, "Commit")
    g.branch(g.get("Ready"))
    saved = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", DATA, saved), B=g.get("Profile")))
    values = g.get(SAVE_MAP, DATA, saved)
    _, i, done = g.loop(g.get("GarmentTags"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=garment_key(g, i), Value=g.op("Conv_IntToDouble", InInt=g.item(g.get("State"), i)))
    g = g.fork(done, 300)
    _, m, done = g.loop(g.get("MachineKeys"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=machine_key(g, m, ".phase"), Value=g.op("Conv_IntToDouble", InInt=g.item(g.get("Phase"), m)))
    g.run(MAP + "Map_Add", TargetMap=values, Key=machine_key(g, m, ".left"), Value=g.item(g.get("Left"), m))
    g.run(MAP + "Map_Add", TargetMap=values, Key=machine_key(g, m, ".ids"), Value=g.op("Conv_IntToDouble", InInt=g.item(g.get("Ids"), m)))
    g = g.fork(done, 600)
    g.run(PROFILE + ":WriteSave", Save=saved)
    g.set("SaveClock", 0.0)

    # ApplyLooks(): dirt spot while not clean, the stack instead of the body while folded, darker while wet
    g, _ = pp.function(bp, "ApplyLooks")
    _, i, done = g.loop(g.get("GarmentTags"))
    folded = g.pure(me + ":Bit", result="Yes", G=i, B=FOLDED)
    for parts, hidden in (("Bodies", folded), ("Folds", g.op("Not_PreBool", A=folded)),
                          ("Dirts", g.pure(me + ":Bit", result="Yes", G=i, B=CLEAN))):
        part = g.item(g.get(parts), i)
        skip = g.branch(valid(g, part))
        g.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=hidden)
        join(g, g.exec, skip)
    g = g.fork(done, 400)
    look, k, _ = g.loop(g.get("Looks"))
    wet = g.pure(me + ":Bit", result="Yes", G=g.item(g.get("LookGarment"), k), B=WET)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=look, ParameterName="BaseColorFactor",
          Value=g.op("Multiply_LinearColorFloat", A=g.item(g.get("LookColour"), k),
                     B=g.op("SelectFloat", A=g.get("WetTint"), B=1.0, bPickA=wet)))

    # Restore(): the active player's laundry once the home is loaded (a looping timer until then)
    g, _ = pp.function(bp, "Restore")
    level = g.pure("GameplayStatics:GetStreamingLevel", PackageName=INTERACTION)
    g.branch(valid(g, level))
    g.branch(g.pure("LevelStreaming:IsLevelVisible", target=level))
    loaded = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(valid(g, loaded))
    g.set("Profile", g.get("PlayerId", DATA, loaded))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Restore")
    g.run(me + ":FindFixtures")
    values = g.get(SAVE_MAP, DATA, loaded)
    _, i, done = g.loop(g.get("GarmentTags"))
    mark = g.node_of(MAP + "Map_Find", TargetMap=values, Key=garment_key(g, i))
    put(g, "State", i, g.op("Clamp", Value=g.op("Round", A=pp.out(mark, "Value")), Min=0, Max=7))
    g = g.fork(done, 300)
    _, m, done = g.loop(g.get("MachineKeys"))
    phase = g.op("Clamp", Value=g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=machine_key(g, m, ".phase")), "Value")), Min=0, Max=3)
    put(g, "Phase", m, phase)
    left = pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=machine_key(g, m, ".left")), "Value")
    busy = g.pure(me + ":Busy", result="Yes", M=m)
    # laundryprogramme.js load: a busy programme keeps its time (at least 0.01 s, at most its length); else none
    put(g, "Left", m, g.op("SelectFloat", A=g.op("FClamp", Value=left, Min=0.01, Max=g.item(g.get("Seconds"), m)), B=0.0, bPickA=busy))
    ids = g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=machine_key(g, m, ".ids")), "Value"))
    put(g, "Ids", m, g.op("SelectInt", A=ids, B=0, bPickA=busy))
    g = g.fork(done, 600)
    g.set("Ready", True)
    g.run(me + ":ApplyLooks")


def programme(bp, me):
    # Start(M): only the garments inside now are washed or dried at the end (laundryprogramme.js start: ids)
    g, p = pp.function(bp, "Start", [("M", pp.INT)])
    g.run(me + ":Scan", M=p["M"])
    put(g, "Ids", p["M"], g.get("Mask"))
    put(g, "Left", p["M"], g.item(g.get("Seconds"), p["M"]))
    put(g, "Phase", p["M"], 1)
    g.run(me + ":Commit")

    # Finish(M): laundryprogramme.js finish
    g, p = pp.function(bp, "Finish", [("M", pp.INT)])
    m = p["M"]
    washer = g.op("EqualEqual_IntInt", A=m, B=0)
    _, i, done = g.loop(g.get("GarmentTags"))
    bit = g.op("Round", A=g.op("MultiplyMultiply_FloatFloat", Base=2.0, Exp=g.op("Conv_IntToDouble", InInt=i)))
    g.branch(g.op("NotEqual_IntInt", A=g.op("And_IntInt", A=g.item(g.get("Ids"), m), B=bit), B=0))
    g.branch(g.pure(me + ":Inside", result="Yes", M=m, G=i))
    dryer = g.branch(washer)
    put(g, "State", i, CLEAN | WET)  # clean, wet, not folded
    g.set("Washed", g.op("Add_IntInt", A=g.get("Washed"), B=1))
    d = g.fork(dryer, 300)
    d.branch(both(d, d.pure(me + ":Bit", result="Yes", G=i, B=CLEAN), d.pure(me + ":Bit", result="Yes", G=i, B=WET)))
    put(d, "State", i, d.op("Subtract_IntInt", A=d.item(d.get("State"), i), B=WET))
    d.set("Dried", d.op("Add_IntInt", A=d.get("Dried"), B=1))
    g = g.fork(done, 600)
    put(g, "Phase", m, 3)
    put(g, "Left", m, 0.0)
    put(g, "Ids", m, 0)
    g.set("Said", g.item(g.get("TextFinished"), m))
    g.run(K + "PrintString", InString=g.get("Said"), bPrintToScreen=False, bPrintToLog=True)
    g.run(me + ":ApplyLooks")
    g.run(me + ":Commit")

    # Fold(G): laundry.js laundryFold
    g, p = pp.function(bp, "Fold", [("G", pp.INT)])
    put(g, "State", p["G"], g.op("Or_IntInt", A=g.item(g.get("State"), p["G"]), B=FOLDED))
    g.set("Folded", g.op("Add_IntInt", A=g.get("Folded"), B=1))
    g.run(me + ":ApplyLooks")
    g.run(me + ":Commit")

    # Display(M): laundryprogramme.js draw ("Tvätt 35 s", "Paus 12 s", "Klart · vått", the start label); dark without power
    g, p = pp.function(bp, "Display", [("M", pp.INT)])
    m = p["M"]
    phase = g.item(g.get("Phase"), m)
    secs = g.pure(S + "Conv_IntToString", InInt=g.op("FCeil", A=g.item(g.get("Left"), m)))
    word = g.op("SelectString", A=g.get("TextPause"), B=g.item(g.get("TextRun"), m), bPickA=g.op("EqualEqual_IntInt", A=phase, B=2))
    running = g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=word, B=" "), B=g.pure(S + "Concat_StrStr", A=secs, B=" s"))
    rest = g.op("SelectString", A=g.item(g.get("TextDone"), m), B=g.item(g.get("TextStart"), m), bPickA=g.op("EqualEqual_IntInt", A=phase, B=3))
    label = g.op("SelectString", A=running, B=rest, bPickA=g.pure(me + ":Busy", result="Yes", M=m))
    put(g, "Shown", m, label)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Labels"), m), bNewHidden=g.op("Not_PreBool", A=g.pure(me + ":Powered", result="Yes")))
    g.run("TextRenderComponent:K2_SetText", target=g.item(g.get("Digits"), m),
          Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=g.item(g.get("Shown"), m)))

    # TickMachine(M, Delta): laundryprogramme.js update (pause on an open door, stand still in a power cut, finish at 0)
    g, p = pp.function(bp, "TickMachine", [("M", pp.INT), ("Delta", pp.REAL)])
    m = p["M"]
    door_cls = u.load_class(None, DOOR)
    door = g.item(g.get("Doors"), m)
    nodoor = g.branch(valid(g, door))
    typed = g.cast(door, ["CastToActor"], u.Actor.static_class(), door_cls)
    opened = g.get("TargetOpen", door_cls.get_path_name(), typed)
    put(g, "ShutFor", m, g.op("SelectFloat", A=0.0, B=g.op("Add_DoubleDouble", A=g.item(g.get("ShutFor"), m), B=p["Delta"]), bPickA=opened))
    join(g, g.exec, nodoor)
    phase = g.item(g.get("Phase"), m)
    is_open = g.pure(me + ":DoorOpen", result="Yes", M=m)
    a = g.branch(both(g, g.op("EqualEqual_IntInt", A=phase, B=1), is_open))
    put(g, "Phase", m, 2)
    g.run(me + ":Commit")
    after_a = g.exec
    b = g.fork(a, 300)
    resume = b.branch(both(b, b.op("EqualEqual_IntInt", A=b.item(b.get("Phase"), m), B=2),
                           b.op("Not_PreBool", A=b.pure(me + ":DoorOpen", result="Yes", M=m))))
    put(b, "Phase", m, 1)
    b.run(me + ":Commit")
    join(g, after_a, b.exec, resume)
    live = g.branch(both(g, g.op("EqualEqual_IntInt", A=g.item(g.get("Phase"), m), B=1), g.pure(me + ":Powered", result="Yes"),
                         g.op("Greater_DoubleDouble", A=p["Delta"], B=0)))
    put(g, "Left", m, g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.item(g.get("Left"), m), B=p["Delta"])))
    later = g.branch(g.op("LessEqual_DoubleDouble", A=g.item(g.get("Left"), m), B=0))
    g.run(me + ":Finish", M=m)
    join(g, g.exec, live, later)
    g.run(me + ":Display", M=m)

    g, p = pp.function(bp, "TickLaundry", [("Delta", pp.REAL)])
    g.branch(g.get("Ready"))
    g.run(me + ":TickMachine", M=0, Delta=p["Delta"])
    g.run(me + ":TickMachine", M=1, Delta=p["Delta"])
    g.set("SaveClock", g.op("Add_DoubleDouble", A=g.get("SaveClock"), B=p["Delta"]))
    running = g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=g.item(g.get("Phase"), 0), B=1),
                   B=g.op("EqualEqual_IntInt", A=g.item(g.get("Phase"), 1), B=1))
    g.branch(both(g, running, g.op("GreaterEqual_DoubleDouble", A=g.get("SaveClock"), B=SAVE_EVERY)))
    g.run(me + ":Commit")


def use(bp, me):
    g, p = pp.function(bp, "UseLaundry", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL), ("Slot", pp.INT)],
                       [("Used", pp.BOOL)])
    unready = g.branch(g.get("Ready"))
    y = 300
    # 1. a panel: start, or the status while the programme runs (laundryWashStart / laundryWashStatus)
    for m in (0, 1):
        on = g.branch(both(g, valid(g, p["Hit"]), g.op("EqualEqual_ObjectObject", A=p["Hit"], B=g.item(g.get("Panels"), m))))
        idle = g.branch(g.op("Not_PreBool", A=g.pure(me + ":Busy", result="Yes", M=m)))
        reason = pp.out(g.run(me + ":StartReason", M=m), "Text")
        refuse = g.branch(g.pure(S + "IsEmpty", InString=reason))
        g.run(me + ":Start", M=m)
        g.ret(Used=True)
        r = g.fork(refuse, y + 150)
        r.run(me + ":Refuse", Text=reason)
        r.ret(Used=True)
        s = g.fork(idle, y + 300)
        status = s.op("SelectString", A=s.get("TextPower"), B=s.op("SelectString", A=s.get("TextShut"), B=s.item(s.get("Shown"), m),
                                                                          bPickA=s.pure(me + ":DoorOpen", result="Yes", M=m)),
                      bPickA=s.op("Not_PreBool", A=s.pure(me + ":Powered", result="Yes")))
        s.run(me + ":Refuse", Text=status)
        s.ret(Used=True)
        y += 500
        g = g.fork(on, y)
    # 2. a garment in the hand aimed at a store slot
    empty = g.branch(p["HasHeld"])
    index = pp.out(g.run(me + ":GarmentIndex", Thing=p["Held"]), "Index")
    g.set("Found", index)
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    noslot = g.branch(g.op("GreaterEqual_IntInt", A=p["Slot"], B=0))
    inside = g.op("Less_IntInt", A=p["Slot"], B=g.pure(A + "Array_Length", TargetArray=g.get("SlotKinds")))
    kind = g.op("SelectInt", A=g.item(g.get("SlotKinds"), g.op("Min", A=p["Slot"], B=g.op("Max", A=0, B=g.op(
        "Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("SlotKinds")), B=1)))), B=0, bPickA=inside)
    laundry = g.branch(g.op("Greater_IntInt", A=kind, B=0))
    drum = g.branch(g.op("InRange_IntInt", Value=kind, Min=2, Max=3, InclusiveMin=True, InclusiveMax=True))
    machine = g.op("Subtract_IntInt", A=kind, B=2)
    free = g.branch(both(g, g.pure(me + ":Busy", result="Yes", M=machine), g.pure(me + ":DoorOpen", result="Yes", M=machine)))
    g.run(me + ":Refuse", Text=g.item(g.get("TextBusy"), machine))
    g.ret(Used=True)
    w = g.fork(drum, y + 200)
    shelf = w.branch(w.op("EqualEqual_IntInt", A=kind, B=4))
    g_ = w.get("Found")
    dirty = w.branch(w.pure(me + ":Bit", result="Yes", G=g_, B=CLEAN))
    wet = w.branch(w.op("Not_PreBool", A=w.pure(me + ":Bit", result="Yes", G=g_, B=WET)))
    loose = w.branch(w.pure(me + ":Bit", result="Yes", G=g_, B=FOLDED))
    w.ret(Used=False)  # clean, dry and folded: the hand puts it on the shelf
    f = w.fork(loose, y + 350)
    f.run(me + ":Fold", G=f.get("Found"))
    f.ret(Used=True)
    q = w.fork(wet, y + 500)
    q.run(me + ":Refuse", Text=q.get("TextDryGarment"))
    q.ret(Used=True)
    q = w.fork(dirty, y + 650)
    q.run(me + ":Refuse", Text=q.get("TextWashGarment"))
    q.ret(Used=True)
    k = g.fork(laundry, y + 800)
    k.run(me + ":Refuse", Text=k.get("TextOnlyClothes"))
    k.ret(Used=True)
    n = g.fork(unready, y + 1000)
    join(n, n.exec, empty, other, noslot, free, shelf)
    n.ret(Used=False)


def clean_up(bp, me):
    """#2837: CleanUp(Everything): the larger cleaning code's laundry (src/cheatclean.js cleanEverything: laundry.cancel,
    every garment clean, dry and folded); the smaller code leaves the laundry. The web also moves the garments onto a free
    wardrobe shelf: not here yet, they are folded where they lie. Saved."""
    g, p = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(both(g, g.get("Ready"), p["Everything"]))
    _, m, done = g.loop(g.get("MachineKeys"))
    put(g, "Phase", m, 0)
    put(g, "Left", m, 0.0)
    put(g, "Ids", m, 0)
    g.run(me + ":Display", M=m)
    g = g.fork(done, 300)
    _, i, done = g.loop(g.get("GarmentTags"))
    put(g, "State", i, CLEAN | FOLDED)
    g = g.fork(done, 600)
    g.run(me + ":ApplyLooks")
    g.run(me + ":Commit")


def screen_material(signature):
    """The panel's dark face (the web fills its canvas #263238 before the label): unlit."""
    path = f"{FOLDER}/M_LundenLaundryScreen"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        if assets.get_metadata_tag(material, STAMP) == signature:
            return material
    else:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenLaundryScreen", FOLDER, u.Material, u.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("Could not make " + path)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    node = edit.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionConstant3Vector):
        node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -350, -300)
    rgb = [int("263238"[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    node.set_editor_property("constant", u.LinearColor(*[river_material.display_gain() * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
                                                      for c in rgb], 1))
    if not edit.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the laundry screen colour")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, STAMP, signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"))
    signature = hashlib.sha256(b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if "--check" in sys.argv:
        raise RuntimeError(f"{PATH} is not built from this builder")
    if SAVE_MAP not in {str(n) for n in pp.BP.list_member_variable_names(pp.ASSETS.load_asset(DATA.split(".")[0]))}:
        raise RuntimeError("The profile must provide KitchenValues first (build_save.py)")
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
    me = pp.class_path(PATH)
    fixtures(bp, me)
    helpers(bp, me)
    saving(bp, me)
    programme(bp, me)
    use(bp, me)
    clean_up(bp, me)  # #2837
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Restore", Time=.25, bLooping=True)
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickLaundry", Delta=pp.out(tick_event, "DeltaSeconds"))
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def read_spec(measurements):
    interaction = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]
    spec = dict(interaction["laundry"])
    stores = interaction["carry"]["stores"]
    shelves = set(spec["wardrobes"])
    kinds, drums = [], []
    for store in stores:
        kind = KINDS.get(store["id"], 4 if store["id"] in shelves else 0)
        for slot in store["slots"]:
            kinds.append(kind)
            if kind in (2, 3):
                drums.append([slot["location"]["unreal"], kind - 2])  # a list, as the JSON stamp reads it back
    if sorted({k for k in kinds}) != [0, 1, 2, 3, 4]:
        raise RuntimeError(f"measurements.json lacks a laundry store kind: {sorted(set(kinds))}")
    rows = {row["id"]: row for row in interaction["storage"]}
    for machine in spec["machines"]:
        if machine["door"] not in rows:
            raise RuntimeError("measurements.json has no storage row for the door " + machine["door"])
        machine["doorSeconds"] = rows[machine["door"]]["seconds"]
    spec.update(slotKinds=kinds, drums=drums)
    return spec


def build_level(cls, spec, signature):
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
    machines = spec["machines"]
    actor = actors.spawn_actor_from_class(cls, u.Vector(*machines[0]["panel"]["location"]))
    actor.set_actor_label("L1007 laundry")
    actor.tags = [u.Name("lunden:laundry")]
    if actor.root_component:
        actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    screen_mat = screen_material(signature)
    text_mat = text_material("M_LundenLaundryText", "#edf3f6", signature, 1.0)
    panels, digits, labels = [], [], []
    for machine in machines:
        p = machine["panel"]
        centre, half = list(p["pick"]["centre"]), [max(1.0, h) for h in p["pick"]["halfCm"]]
        centre[0] += 0.5  # (reaches 1 cm out of the panel, so the view trace meets it before the machine's front)
        half[0] += 0.5
        panels.append(visibility_pick(actors, actor, f"Laundry panel {machine['kind']}", f"laundry:panel:{machine['kind']}", centre, half))
        normal = u.Vector(*p["normal"])
        screen = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*p["location"]) + normal * 0.05,
                                               u.MathLibrary.make_rotation_from_axes(u.Vector(-normal.y, normal.x, 0), u.Vector(0, 0, 1), normal))
        screen.set_actor_label(f"Laundry screen {machine['kind']}")
        mesh = screen.static_mesh_component
        mesh.set_mobility(u.ComponentMobility.MOVABLE)
        mesh.set_static_mesh(u.load_asset("/Engine/BasicShapes/Plane"))
        mesh.set_material(0, screen_mat)
        mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        mesh.set_editor_property("cast_shadow", False)
        screen.set_actor_scale3d(u.Vector(p["widthCm"] / 100, p["heightCm"] / 100, 1))
        attach(screen, actor)
        text_actor = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*p["location"]) + normal * 0.12, u.MathLibrary.make_rot_from_x(normal))
        text_actor.set_actor_label(f"Laundry label {machine['kind']}")
        text_actor.set_actor_enable_collision(False)
        text_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        component = text_actor.get_component_by_class(u.TextRenderComponent)
        component.set_text_material(text_mat)
        sign_font.use(component)
        component.set_editor_properties({"world_size": TEXT_SIZE, "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                         "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER,
                                         "text": u.Text(spec["texts"]["start"][machine["kind"]])})
        component.set_mobility(u.ComponentMobility.MOVABLE)
        attach(text_actor, actor)
        digits.append(component)
        labels.append(text_actor)
    T, kinds = spec["texts"], [m["kind"] for m in machines]
    garments, parts = spec["garments"], spec["parts"]
    values = {
        "GarmentTags": [u.Name(g) for g in garments], "CarryTags": [u.Name("carry:" + g) for g in garments],
        "BodyTags": [u.Name(f"{g}__{parts['body']}") for g in garments], "DirtTags": [u.Name(f"{g}__{parts['dirt']}") for g in garments],
        "FoldTags": [u.Name(f"{g}__{parts['folded']}") for g in garments], "State": [0] * len(garments),
        "WetTint": float(spec["wet"]), "DoorTags": [u.Name("interact:" + m["door"]) for m in machines],
        "Phase": [0, 0], "Left": [0.0, 0.0], "Ids": [0, 0], "Seconds": [float(m["seconds"]) for m in machines],
        "ShutFor": [100.0, 100.0], "DoorSeconds": [float(m["doorSeconds"]) for m in machines], "MachineKeys": kinds,
        "Panels": panels, "Digits": digits, "Labels": labels,
        "DrumSpots": [u.Vector(*at) for at, _ in spec["drums"]], "DrumMachine": [m for _, m in spec["drums"]],
        "SlotKinds": spec["slotKinds"],
        "TextStart": [T["start"][k] for k in kinds], "TextRun": [T["run"][k] for k in kinds], "TextDone": [T["done"][k] for k in kinds],
        "TextEmpty": [T["empty"][k] for k in kinds], "TextBusy": [T["busy"][k] for k in kinds],
        "TextFinished": [T["washerDone"], T["dryerDone"]], "TextPause": T["pause"], "TextPower": T["power"], "TextShut": T["shut"],
        "TextClean": T["clean"], "TextDry": T["dry"], "TextWashFirst": T["washFirst"], "TextOnlyClothes": T["onlyClothes"],
        "TextWashGarment": T["washGarment"], "TextDryGarment": T["dryGarment"],
        "Shown": [T["start"][k] for k in kinds], "Found": -1,
    }
    for name, value in values.items():
        actor.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    spec = read_spec(measurements)
    cls = build_blueprint()
    level = PROJECT / "Content/Lunden/Generated/Laundry/Level_l1007_laundry.umap"
    stamp = level.with_name("build-stamp-laundry.json")
    signature = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP)
    inputs = {"blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_LAUNDRY_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_LAUNDRY_BUILD_OK (unchanged)")
            return
    build_level(cls, spec, signature)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_LAUNDRY_BUILD_OK garments={len(spec['garments'])} drums={len(spec['drums'])} slots={len(spec['slotKinds'])}")


if __name__ == "__main__":
    main(sys.argv[1:])
