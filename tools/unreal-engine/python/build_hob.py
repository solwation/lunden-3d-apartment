"""Build L1007's hob chain (#2642): the induction hob, the frying pan in its drawer and an egg fried and eaten.

    run-python.ps1 tools/unreal-engine/python/build_hob.py [<measurements.json>] [--force]

measurements.json interaction.hob (export-hob.js) carries the web's glow ring and "9", the pan with its smear, a raw egg
and the fried egg's four looks. This builder copies the imported l1007-hob level to Generated/Kitchen/Level_l1007_hob and
gives it one BP_LundenHob actor that owns the rules (src/hob.js, src/pan.js, src/eggs.js, src/cooking.js dispense / eat,
src/dishes.js wash, src/keep.js on.hob). The hand (build_hand.py) calls UseHob before its own uses, RefreshMovedHob when
it takes or lets go of a thing and EatHeld when E finds no place for the held thing. The pan is a stored thing whose only
slot rides in its drawer (hand_stores.py), so E puts it back into the open drawer and it slides with the drawer.
Build before build_hand.py when installing the class dependencies.
"""

import hashlib
import math
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import shared_mouth  # #3224
import say_hud  # noqa: E402  #2874: refusals on the badge line
import tracked_assets  # noqa: E402  #3059
from build_stats import count_function, penalize_function, SCORE_CONTRACT  # noqa: E402  #2876, #3129
import storage_audio  # noqa: E402  #2848
import hob_audio  # noqa: E402  #2874
from build_pilot_doors import DOOR, attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenHob"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_hob"
STAMP = "Lunden.SpecHash"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
KL = "KismetStringLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
ON_HOB = 5.0  # cm: src/pan.js onHob (0.05 m from the zone)
IN_PAN = 6.0
PLATE_LIFT = 0.7  # cm: src/lifemodels.js plate anchors[0] (the middle spot over the plate's foot)
PLATE_AIM = 7.0  # cm: the view ray this close to the egg on a plate takes the egg (*guess*, the egg white's 5 cm and a margin)
ON_PLATE = 3.0  # cm: an egg let go this close to a plate's middle spot lies on it (*guess*, as the oven's ON_TRAY)
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
SLOT_AIM = 20.0  # cm round the pan's slot in its open drawer across the view ray (*guess*; hand_stores.py STORE_RADIUS + the pan)  # cm: an egg let go this close to the pan's anchor lies in the pan
LOOKS = ("EggRaw", "EggHalf", "EggCooked", "EggBurnt")
HAND = "/Game/Lunden/Player/BPC_LundenHand"
GLOW_RATE = 1.2  # per second: src/hob.js update, the glow comes and goes over a second
CRACK, EAT = 1, 2  # Action: src/eggs.js crackEgg (EGG.crack s), src/cooking.js eat (LIFE.eat.seconds, the bite half-way)
SOUND = pp.BP.get_object_reference_type(u.SoundBase)


def fridge_alarm_config():
    """src/config.js FRIDGE_ALARM (#288), read from the web's source: {after, every} in seconds."""
    import re
    text = (PROJECT.parents[1] / "src/config.js").read_text(encoding="utf-8")
    found = re.search(r"export const FRIDGE_ALARM = \{ after: ([0-9.]+), every: ([0-9.]+) \}", text)
    if not found:
        raise RuntimeError("src/config.js FRIDGE_ALARM changed shape: update build_hob.py fridge_alarm_config")
    fridge = (PROJECT.parents[1] / "src/fridge.js").read_text(encoding="utf-8")
    led = re.search(r"this\.ledMat\.color\.setHex\(ring && this\.beepT > AL\.every / 2 \? 0x([0-9a-f]{6}) : 0x([0-9a-f]{6})\)", fridge)
    if not led:
        raise RuntimeError("src/fridge.js's LED changed shape: update build_hob.py fridge_alarm_config")
    return {"after": float(found.group(1)), "every": float(found.group(2)), "led": [led.group(1), led.group(2)]}


def eat_seconds():
    """src/config.js LIFE.eat.seconds (#377): a bite, to the mouth and back."""
    import re
    text = (PROJECT.parents[1] / "src/config.js").read_text(encoding="utf-8")
    found = re.search(r"\n  eat: \{ seconds: ([0-9.]+) \}", text)
    if not found:
        raise RuntimeError("src/config.js LIFE.eat changed shape: update build_hob.py eat_seconds")
    return float(found.group(1))


def linear(hex_):
    """An sRGB hex colour as the linear colour a glTF BaseColorFactor holds."""
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return u.LinearColor(*(channel(int(hex_[i:i + 2], 16)) for i in (0, 2, 4)), 1.0)
STATE = {"HobOn": pp.BOOL, "EggState": pp.INT, "Cook": pp.REAL, "Bitten": pp.INT, "Dirty": pp.BOOL, "EggsTaken": pp.INT,
         "RawOut": pp.BOOL, "FishTaken": pp.INT, "FishOut": pp.BOOL, "CartonOpen": pp.BOOL, "EggPlate": pp.INT,
         "EggFromPlate": pp.INT, "EggHeat": pp.REAL}
# EggState 0: no egg, 1: in the pan, 2: out of the pan (hand, inventory or put down). #2847: FishTaken counts the fish fingers
# out of the pack (src/fishfingers.js FishPack left = FISH.n − FishTaken), FishOut: the one finger is out of it. #2874: CartonOpen
# is the egg carton's pkg (closed / open, src/life.js open). EggPlate: the plate (1-based, 0 none) the egg lies on
# (src/life.js putOn); EggFromPlate: the plate the egg in the hand was taken from (cooking.js eat: crumbs on it).
# #2341: EggHeat: the fried egg's microwave heat (src/microwave.js heatOne, machine.heat in display seconds), which
# BP_LundenMicrowave (build_microwave.py HeatEgg, built after this) gathers while the egg's plate turns in it.
REFS = ("HobBox", "Glow", "Digit", "Pan", "PanBox", "Smear", "RawEgg", "RawEggBox", "Egg", "EggBox", "TapBox", "Carton",
        "CartonBox", "Drawer", "Fish", "FishBox", "PackBox")
VARIABLES = {**{name: ACTOR for name in REFS}, **{name: pp.array(ACTOR) for name in LOOKS + ("RawParts", "FishParts")}, **STATE,
             "PanOnHobLocation": pp.VEC, "PanOnHobRotation": pp.ROT, "AnchorLocal": pp.VEC, "FridgeMin": pp.VEC,
             "FridgeMax": pp.VEC, "EggSeconds": pp.REAL, "BurnAt": pp.REAL, "Bites": pp.INT, "EggCount": pp.INT, "FishCount": pp.INT,
             "WashFirst": pp.BOOL, "TapTag": pp.NAME, "CartonTag": pp.NAME, "DrawerTag": pp.NAME, "DrawerUseTag": pp.NAME, "PanHomeWorld": pp.VEC, "PanTag": pp.NAME, "PanSlotLocal": pp.VEC, "SlotRel": pp.VEC, "LastRefusal": pp.STRING,
             "Profile": pp.STRING, "NextSave": pp.REAL, "HobLoaded": pp.BOOL, "Placed": pp.BOOL,
             # #2848: the fridge's and freezer's door alarm (src/fridge.js update, FRIDGE_ALARM)
             "FridgeTags": pp.array(pp.NAME), "FridgeDoors": pp.array(ACTOR), "FridgeOpenFor": pp.array(pp.REAL),
             "FridgeBeepT": pp.array(pp.REAL), "FridgeRinging": pp.array(pp.BOOL), "AlarmAfter": pp.REAL, "AlarmEvery": pp.REAL,
             "FridgeBeep": pp.BP.get_object_reference_type(u.SoundBase), "Beeps": pp.INT,
             "FridgeLeds": pp.array(pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())),
             "FridgeLedDoors": pp.array(ACTOR), "LedKey": pp.STRING, "LedOn": COLOR, "LedOff": COLOR,
             # #3129: the score's deductions (main.js l.onAlarm -> penalize): each door's key prefix ("fridge" / "freezer", by
             # FridgeTags' order), its "still open" deductions this opening (at most AlarmLongerMax) and the alarm starting
             "FridgePrefixes": pp.array(pp.STRING), "FridgeKeys": pp.array(pp.STRING), "FridgeLonger": pp.array(pp.INT),
             "AlarmLongerMax": pp.INT, "FridgeStart": pp.BOOL,
             # #2874: the hob's sounds (hob_audio.py), the glow's fade and the timed crack and bite
             "ClickSound": SOUND, "SizzleSound": SOUND, "ChewSound": SOUND, "HumSound": SOUND,
             "Hum": pp.BP.get_object_reference_type(u.AudioComponent), "HumOn": pp.BOOL, "SizzleT": pp.REAL,
             "Clicks": pp.INT, "Sizzles": pp.INT, "Chews": pp.INT, "HumFadeIn": pp.REAL, "HumFadeOut": pp.REAL,
             "SizzleEvery": pp.REAL, "ChewK": pp.REAL,
             "GlowK": pp.REAL, "GlowColor": COLOR,
             "GlowMat": pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class()),
             "Action": pp.INT, "ActionT": pp.REAL, "ActionBase": pp.VEC, "Bit": pp.BOOL, "CrackSeconds": pp.REAL,
             "EatSeconds": pp.REAL, "PanBusy": pp.BOOL,
             # #2874: the kitchen's plates (carry items named "tallriken"): their grab boxes and dish ids
             "PlateTags": pp.array(pp.NAME), "PlateIds": pp.array(pp.STRING), "PlateBoxes": pp.array(ACTOR),  # #2874: BP_LundenOven sets it while the fish finger lies in the pan
             # #2874: the egg carton's eggs (every part of each, with its index) and its lid (src/eggmodels.js eggCarton show)
             "CartonEggTags": pp.array(pp.NAME), "CartonLidTag": pp.NAME, "CartonEggParts": pp.array(ACTOR),
             "CartonEggOf": pp.array(pp.INT), "CartonLid": ACTOR, "LidClosed": pp.ROT, "LidOpenDeg": pp.REAL}
FUNCTIONS = ("Say", "CountStat", "PenalizeScore", "FindFixtures", "PanOnHob", "Powered", "EggHeld", "AnchorWorld", "ParkEgg", "EggIntoPan", "UpdateHob", "TickHob",
             "RefreshMovedHob", "Refuse", "UseHob", "EatHeld", "RestoreHob", "SaveHob", "CheckpointHob", "TickFridges",
             "HandHome", "BiteEgg", "CrackEgg", "TickAction", "TickSound", "PlateTop", "SoilPlate", "RefreshEggPlate",
             "CleanUp")


def key(name):
    return "l1007.hob." + name


def join(g, *pins):
    """One exec line again from several (a Branch on true that every pin enters)."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def find_fixtures(bp):
    g, _ = pp.function(bp, "FindFixtures")
    for var, tag in (("TapBox", "TapTag"), ("CartonBox", "CartonTag"), ("Drawer", "DrawerTag")):
        found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get(tag))
        skip = g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
        g.set(var, g.item(found, 0))
        join(g, g.exec, skip)
    g.set("Carton", g.pure("Actor:GetAttachParentActor", target=g.get("CartonBox")))
    # #2848: the fridge's and freezer's doors (their storage pivots), each with its alarm clock
    tag, tag_index, done = g.loop(g.get("FridgeTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeDoors"), NewItem=g.item(found, 0))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeOpenFor"), NewItem=0.0)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeBeepT"), NewItem=0.0)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeRinging"), NewItem=False)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeKeys"), NewItem=g.item(g.get("FridgePrefixes"), tag_index))  # #3129
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeLonger"), NewItem=0)
    # its alarm LED: the door's part with the web's dark LED material (src/fridge.js ledMat), given a material of its own
    door = g.item(found, 0)
    part, _, _ = g.loop(g.pure("Actor:GetAttachedActors", target=door, result="OutActors", bResetArray=True,
                               bRecursivelyIncludeAttachedActors=True))
    mesh = g.cast(part, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh)
    material = g.pure("PrimitiveComponent:GetMaterial", target=component, ElementIndex=0)
    g.branch(g.pure(KL + "Contains", SearchIn=g.pure("KismetSystemLibrary:GetObjectName", Object=material), Substring=g.get("LedKey")))
    made = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeLeds"), NewItem=made)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FridgeLedDoors"), NewItem=door)
    g.exec = done
    # #2874: the carton's eggs, each with every part under it, and its lid at its closed pose
    tag, index, done = g.loop(g.get("CartonEggTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    part, _, _ = g.loop(g.pure("Actor:GetAttachedActors", target=g.item(found, 0), result="OutActors", bResetArray=True,
                               bRecursivelyIncludeAttachedActors=True))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("CartonEggParts"), NewItem=part)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("CartonEggOf"), NewItem=index)
    g.exec = done
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get("CartonLidTag"))
    skip = g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.set("CartonLid", g.item(found, 0))
    relative = g.node_of("KismetMathLibrary:BreakTransform",
                         InTransform=g.pure("SceneComponent:GetRelativeTransform",
                                            target=g.pure("Actor:K2_GetRootComponent", target=g.get("CartonLid"))))
    g.set("LidClosed", pp.out(relative, "Rotation"))
    join(g, g.exec, skip)
    # #2874: the plates' grab boxes, one per PlateIds row (an unfound one stays None, so the rows keep their places)
    tag, _, done = g.loop(g.get("PlateTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("PlateBoxes"), NewItem=g.item(found, 0))
    g.exec = done
    # the pan's slot in its drawer's frame (the current pose: a fallback; the shut frame below replaces it)
    g.set("PanSlotLocal", g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Drawer")),
                                Location=g.get("PanHomeWorld")))
    # #2874: the glow ring's own material, its colour scaled by GlowK as it fades (src/hob.js glowMat.opacity, additive)
    glow = g.cast(g.get("Glow"), ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", glow)
    g.set("GlowMat", g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0))
    g.set("GlowColor", g.pure("MaterialInstanceDynamic:K2_GetVectorParameterValue", target=g.get("GlowMat"),
                              ParameterName="BaseColorFactor"))
    # #3257: the save may already have opened the drawer when this runs (a PIE restart with it left open), so the slot is
    # taken in the drawer's shut frame (its pivot's ClosedLocation / ClosedRotation, in its parent's frame when attached),
    # not its current one; otherwise the slot lay the drawer's travel off and the dirty pan was not refused
    door_class = u.load_class(None, DOOR)
    door = g.cast(g.get("Drawer"), ["CastToActor"], u.Actor.static_class(), door_class)
    path = door_class.get_path_name()
    shut = g.op("MakeTransform", Location=g.get("ClosedLocation", path, door), Rotation=g.get("ClosedRotation", path, door),
                Scale=g.op("MakeVector", X=1.0, Y=1.0, Z=1.0))
    parent = g.pure("Actor:GetAttachParentActor", target=door)
    world = g.op("SelectTransform", A=g.op("ComposeTransforms", A=shut, B=g.pure("Actor:GetTransform", target=parent)), B=shut,
                 bPickA=g.pure("KismetSystemLibrary:IsValid", Object=parent))
    g.set("PanSlotLocal", g.op("InverseTransformLocation", T=world, Location=g.get("PanHomeWorld")))


def pure_bool(bp, name, body):
    g, _ = pp.function(bp, name, [], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=body(g))


def powered(g):
    power = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    return g.op("Greater_DoubleDouble", A=power, B=0.5)


def anchor_world(g):
    frame = g.pure("Actor:GetTransform", target=g.get("Pan"))
    return g.op("TransformLocation", T=frame, Location=g.get("AnchorLocal"))


def camera(g):
    return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)


def same(g, a, b):
    return g.op("EqualEqual_ObjectObject", A=a, B=b)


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


def relative(g, thing):
    """Where a held thing sits in its parent's (the camera's) frame: the hand's HeldLocation, attached SnapToTarget."""
    frame = g.pure("Actor:GetTransform", target=g.pure("Actor:GetAttachParentActor", target=thing))
    return g.op("InverseTransformLocation", T=frame, Location=g.pure("Actor:K2_GetActorLocation", target=thing))


def hidden(g, actor, hide):
    g.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=hide)


def hide_all(g, array, hide):
    part, _, done = g.loop(g.get(array))
    hidden(g, part, hide)
    g.exec = done


def helpers(bp, me):
    pure_bool(bp, "PanOnHob", lambda g: g.op("Less_DoubleDouble", B=ON_HOB, A=g.op(
        "Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.get("Pan")), V2=g.get("PanOnHobLocation"))))
    pure_bool(bp, "Powered", powered)
    pure_bool(bp, "EggHeld", lambda g: same(g, g.pure("Actor:GetAttachParentActor", target=g.get("Egg")), camera(g)))
    g, _ = pp.function(bp, "AnchorWorld", [], [("Location", pp.VEC)], pure=True)
    g.ret(Location=anchor_world(g))

    # EggIntoPan(): the egg lies on the pan's anchor and rides with the pan
    g, _ = pp.function(bp, "EggIntoPan")
    g.run("Actor:K2_DetachFromActor", target=g.get("Egg"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Egg"), NewLocation=anchor_world(g),
          NewRotation=g.pure("Actor:K2_GetActorRotation", target=g.get("Pan")), bSweep=False, bTeleport=True)
    g.run("Actor:K2_AttachToActor", target=g.get("Egg"), ParentActor=g.get("Pan"), LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)

    # ParkEgg(): no egg: the fried egg's actor waits hidden on the pan's anchor, whole again (src/eggs.js: one slot)
    g, _ = pp.function(bp, "ParkEgg")
    g.run("Actor:K2_DetachFromActor", target=g.get("Egg"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:SetActorScale3D", target=g.get("Egg"), NewScale3D=g.op("MakeVector", X=1, Y=1, Z=1))
    g.run(me + ":EggIntoPan")

    # HandHome(): the hand lets its held thing go home (build_hand.py return_home: Release at HomeLocation[Held], Returned)
    g, _ = pp.function(bp, "HandHome")
    found = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0),
                   ComponentClass=pp.class_path(HAND))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    hand = pp.cast_component(g, found, HAND)
    held = g.get("Held", pp.class_path(HAND), hand)
    g.branch(g.op("GreaterEqual_IntInt", A=held, B=0))
    g.run(pp.class_path(HAND) + ":Release", target=hand, Location=g.item(g.get("HomeLocation", pp.class_path(HAND), hand), held),
          Rotation=g.item(g.get("HomeRotation", pp.class_path(HAND), hand), held), Returned=True)

    # Refuse(Text): the web's blocked text on the badge line (say_hud.py, #2874), kept for tests and the log
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run("KismetSystemLibrary:PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    g.run(me + ":Say", Text=p["Text"])


def timed(bp, me):
    """#2874: the crack and the bite take their time, the hum and the glow come and go (src/hob.js, src/eggs.js, life.js)."""
    # BiteEgg(): src/cooking.js eat's commit, half-way through the bite: a bite off with sfx.chew(where, 0.7); the last one
    # eats it up and the egg leaves the hand (it waits parked on the pan's anchor)
    g, _ = pp.function(bp, "BiteEgg")
    g.set("Bit", True)
    g.set("Bitten", g.op("Add_IntInt", A=g.get("Bitten"), B=1))
    g.set("Chews", g.op("Add_IntInt", A=g.get("Chews"), B=1))
    g = shared_mouth.send(g, "bite")  # #3224: src/cooking.js eat: sfx.mouth('bite')
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ChewSound"),
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Egg")), VolumeMultiplier=g.get("ChewK"))
    # #2874: eaten off a plate: crumbs on it, dirty (src/cooking.js eat, #380 / #383)
    plated = g.branch(g.op("Greater_IntInt", A=g.get("EggFromPlate"), B=0))
    g.run(me + ":SoilPlate", Index=g.op("Subtract_IntInt", A=g.get("EggFromPlate"), B=1), Level=2)
    join(g, g.exec, plated)
    left = g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Bitten")),
                                                     B=g.op("Conv_IntToDouble", InInt=g.get("Bites"))))
    k = g.op("Sqrt", A=g.op("FMax", A=0.1, B=left))  # src/eggmodels.js: scale sqrt(max(.1, amount))
    g.run("Actor:SetActorScale3D", target=g.get("Egg"), NewScale3D=g.op("MakeVector", X=k, Y=k, Z=k))
    some = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Bitten"), B=g.get("Bites")))
    g.set("Action", 0)
    g.set("EggState", 0)
    g.set("EggFromPlate", 0)
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Egg"), NewRelativeLocation=g.get("ActionBase"), bSweep=False,
          bTeleport=True)
    g.run(me + ":HandHome")  # the hand's Release calls RefreshMovedHob, which parks the eaten egg
    g.run(me + ":SaveHob")
    g.fork(some, 500).run(me + ":SaveHob")

    # CrackEgg(): src/eggs.js crackEgg's commit after EGG.crack s: the raw egg leaves the hand (home, hidden) and the
    # fried egg lies in the pan, which gets dirty; sfx.click at the pan
    g, _ = pp.function(bp, "CrackEgg")
    g.set("Action", 0)
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("RawEgg"), NewRelativeLocation=g.get("ActionBase"), bSweep=False,
          bTeleport=True)
    g.run(me + ":HandHome")
    g.set("RawOut", False)
    g.set("EggState", 1)
    g.set("Cook", 0)
    g.set("EggHeat", 0)  # #2341: a new egg, not yet microwaved
    g.set("Bitten", 0)
    g.set("Dirty", True)
    g.set("SizzleT", 0)
    g.run("Actor:SetActorScale3D", target=g.get("Egg"), NewScale3D=g.op("MakeVector", X=1, Y=1, Z=1))
    g.run(me + ":EggIntoPan")
    g.set("Clicks", g.op("Add_IntInt", A=g.get("Clicks"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClickSound"), Location=anchor_world(g))
    g.run(me + ":SaveHob")

    # TickAction(Delta): a running crack (EGG.crack s: the egg bobs twice, src/eggs.js animate) or bite (LIFE.eat.seconds: to
    # the mouth and back, src/cooking.js animate; the bite comes off half-way). Let go of the thing, and it stops (the web's
    # timed action stops when the thing leaves the hand).
    g, p = pp.function(bp, "TickAction", [("Delta", pp.REAL)])
    g.branch(g.op("NotEqual_IntInt", A=g.get("Action"), B=0))
    g.set("ActionT", g.op("Add_DoubleDouble", A=g.get("ActionT"), B=p["Delta"]))
    eating = g.branch(g.op("EqualEqual_IntInt", A=g.get("Action"), B=CRACK))

    def progress(h, thing, seconds):
        """Continues while `thing` is still in the hand (else the action stops); returns k = 0..1."""
        gone = h.branch(same(h, h.pure("Actor:GetAttachParentActor", target=h.get(thing)), camera(h)))
        h.fork(gone, h.y + 200).set("Action", 0)
        return h.op("FClamp", Value=h.op("Divide_DoubleDouble", A=h.get("ActionT"), B=h.get(seconds)), Min=0, Max=1)

    def place(h, thing, offset):
        h.run("Actor:K2_SetActorRelativeLocation", target=h.get(thing), NewRelativeLocation=h.op(
            "Add_VectorVector", A=h.get("ActionBase"), B=offset), bSweep=False, bTeleport=True)

    # the crack: the raw egg bobs twice (3.5 cm), then CrackEgg
    k = progress(g, "RawEgg", "CrackSeconds")
    bob = g.op("Multiply_DoubleDouble", A=3.5, B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=k, B=12.566370614359172)))
    place(g, "RawEgg", g.op("MakeVector", X=0, Y=0, Z=bob))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=k, B=1))
    g.run(me + ":CrackEgg")
    # the bite: to the mouth and back; three.js camera space (x right, y up, z back) -> the camera's Unreal frame (X ahead,
    # Y right, Z up): -0.12, .13, .2 m at the top
    e = g.fork(eating, 600)
    k = progress(e, "Egg", "EatSeconds")
    a = e.op("Sin", A=e.op("Multiply_DoubleDouble", A=k, B=3.141592653589793))
    place(e, "Egg", e.op("MakeVector", X=e.op("Multiply_DoubleDouble", A=a, B=-20), Y=e.op("Multiply_DoubleDouble", A=a, B=-12),
                         Z=e.op("Multiply_DoubleDouble", A=a, B=13)))
    half = e.branch(both(e, e.op("Not_PreBool", A=e.get("Bit")), e.op("GreaterEqual_DoubleDouble", A=k, B=0.5)))
    e.run(me + ":BiteEgg")
    join(e, e.exec, half)
    e.branch(both(e, e.op("NotEqual_IntInt", A=e.get("Action"), B=0), e.op("GreaterEqual_DoubleDouble", A=k, B=1)))
    e.set("Action", 0)
    place(e, "Egg", e.op("MakeVector", X=0, Y=0, Z=0))

    # TickSound(Delta): the glow fades towards on / off at GLOW_RATE (src/hob.js update); a change of on / off clicks and
    # starts the hum with its 0.8 s fade-in, or fades it out over 0.3 s (src/hob.js set, sfx.hobHum, its stop()).
    g, p = pp.function(bp, "TickSound", [("Delta", pp.REAL)])
    goal = g.op("SelectFloat", A=1, B=0, bPickA=g.get("HobOn"))
    step = g.op("Multiply_DoubleDouble", A=p["Delta"], B=GLOW_RATE)
    g.set("GlowK", g.op("Add_DoubleDouble", A=g.get("GlowK"), B=g.op(
        "FClamp", Value=g.op("Subtract_DoubleDouble", A=goal, B=g.get("GlowK")), Min=g.op("Multiply_DoubleDouble", A=step, B=-1), Max=step)))
    g.branch(g.op("NotEqual_BoolBool", A=g.get("HobOn"), B=g.get("HumOn")))
    g.set("HumOn", g.get("HobOn"))
    zone = g.pure("Actor:K2_GetActorLocation", target=g.get("Glow"))
    g.set("Clicks", g.op("Add_IntInt", A=g.get("Clicks"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClickSound"), Location=zone)
    off = g.branch(g.get("HumOn"))
    g.set("Hum", g.pure("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("HumSound"), Location=zone, bAutoDestroy=True))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hum")))  # none without an audio device (-nosound)
    g.run("AudioComponent:FadeIn", target=g.get("Hum"), FadeInDuration=g.get("HumFadeIn"), FadeVolumeLevel=1.0,
          StartTime=0.0, FadeCurve="Linear")
    o = g.fork(off, 500)
    o.branch(o.pure("KismetSystemLibrary:IsValid", Object=o.get("Hum")))
    o.run("AudioComponent:FadeOut", target=o.get("Hum"), FadeOutDuration=o.get("HumFadeOut"), FadeVolumeLevel=0.0,
          FadeCurve="Linear")
    o.step(o.g.add_set_member_variable_node("Hum"))  # cleared: the faded voice destroys itself


def update(bp, me):
    """UpdateHob(): every frame, what shows follows the state (the hand's carry code shows every part of a thing it shows)."""
    g, _ = pp.function(bp, "UpdateHob")
    # #2874: the glow fades (TickSound's GlowK); its colour scaled as the web's additive opacity. The "9" switches at once.
    hidden(g, g.get("Glow"), g.op("LessEqual_DoubleDouble", A=g.get("GlowK"), B=0.001))
    lit = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("GlowMat")))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("GlowMat"), ParameterName="BaseColorFactor",
          Value=g.op("Multiply_LinearColorFloat", A=g.get("GlowColor"), B=g.get("GlowK")))
    join(g, g.exec, lit)
    hidden(g, g.get("Digit"), g.op("Not_PreBool", A=g.get("HobOn")))
    hidden(g, g.get("Smear"), g.op("Not_PreBool", A=g.get("Dirty")))
    # the pan's and eggs' TargetPoint roots and E boxes: the hand's SetCarryHidden(False) shows a root and everything
    # attached to it (the egg's box rides on the pan), and a shown TriggerBox draws its icon and outline; only the attached
    # parts carry what shows (#2906). Hiding leaves the boxes' collision alone.
    for root in ("Pan", "Egg", "RawEgg", "PanBox", "EggBox", "RawEggBox", "HobBox", "Fish", "FishBox", "PackBox"):
        hidden(g, g.get(root), True)
    # the raw egg exists only while it is out of the carton; its box only while it lies somewhere (the hand switches it
    # off while held; a restart restores a put-down egg without a Release)
    part, _, done = g.loop(g.get("RawParts"))
    hidden(g, part, g.op("Not_PreBool", A=g.get("RawOut")))
    g.exec = done
    lying = both(g, g.get("RawOut"),
                 g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("RawEgg")), B=camera(g)))
    g.run("Actor:SetActorEnableCollision", target=g.get("RawEggBox"), bNewActorEnableCollision=lying)
    # #2874: the carton shows the eggs still in it (src/eggmodels.js: egg i while i < amount) and its lid open or shut
    left = g.op("Subtract_IntInt", A=g.get("EggCount"), B=g.get("EggsTaken"))
    part, index, done = g.loop(g.get("CartonEggParts"))
    hidden(g, part, g.op("GreaterEqual_IntInt", A=g.item(g.get("CartonEggOf"), index), B=left))
    g.exec = done
    lid = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("CartonLid")))
    opened = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=g.get("LidOpenDeg"), Pitch=0, Yaw=0), B=g.get("LidClosed"))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("CartonLid"),
          NewRelativeRotation=g.op("SelectRotator", A=opened, B=g.get("LidClosed"), bPickA=g.get("CartonOpen")),
          bSweep=False, bTeleport=True)
    join(g, g.exec, lid)
    # #2847: the fish finger likewise, out of the pack only
    part, _, done = g.loop(g.get("FishParts"))
    hidden(g, part, g.op("Not_PreBool", A=g.get("FishOut")))
    g.exec = done
    lying = both(g, g.get("FishOut"),
                 g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Fish")), B=camera(g)))
    g.run("Actor:SetActorEnableCollision", target=g.get("FishBox"), bNewActorEnableCollision=lying)
    # the egg: none = parked hidden on the pan; in the pan = on its anchor (E on the pan takes it, UseHob)
    parent = g.pure("Actor:GetAttachParentActor", target=g.get("Egg"))
    park = g.branch(both(g, g.op("EqualEqual_IntInt", A=g.get("EggState"), B=0),
                         g.op("NotEqual_ObjectObject", A=parent, B=g.get("Pan"))))
    g.run(me + ":ParkEgg")
    join(g, g.exec, park)
    parent = g.pure("Actor:GetAttachParentActor", target=g.get("Egg"))
    into = g.branch(both(g, g.op("EqualEqual_IntInt", A=g.get("EggState"), B=1), g.op("NotEqual_ObjectObject", A=parent, B=g.get("Pan"))))
    g.run(me + ":EggIntoPan")
    join(g, g.exec, into)
    loose = both(g, g.op("EqualEqual_IntInt", A=g.get("EggState"), B=2),
                 g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Egg")), B=camera(g)))
    g.run("Actor:SetActorEnableCollision", target=g.get("EggBox"), bNewActorEnableCollision=loose)
    # #2874: an egg saved on a plate lies on it again after a restart (riding the plate)
    # (one branch after another: a Blueprint AND reads every pin, and an unset plate's box would be read as None)
    lying = g.branch(both(g, g.op("InRange_IntInt", Value=g.get("EggPlate"), Min=1,
                                  Max=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("PlateBoxes")),
                                  InclusiveMin=True, InclusiveMax=True),
                          g.op("EqualEqual_IntInt", A=g.get("EggState"), B=2)))
    on = g.op("Subtract_IntInt", A=g.get("EggPlate"), B=1)
    box = g.item(g.get("PlateBoxes"), on)
    known = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=box))
    lost = g.branch(both(g, g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Egg")), B=camera(g)),
                         g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Egg")),
                              B=g.pure("Actor:GetAttachParentActor", target=box))))
    g.run("Actor:K2_SetActorLocation", target=g.get("Egg"), NewLocation=g.pure(me + ":PlateTop", result="Location", Index=on),
          bSweep=False, bTeleport=True)
    g.run("Actor:K2_AttachToActor", target=g.get("Egg"), ParentActor=g.pure("Actor:GetAttachParentActor", target=box),
          LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    join(g, g.exec, lying, known, lost)
    # one look by the cooking time (src/eggmodels.js lerps raw → cooked over EGG.seconds and → burnt from EGG.burnAt)
    cook = g.get("Cook")
    seconds = g.get("EggSeconds")
    show = g.op("Not_PreBool", A=g.op("EqualEqual_IntInt", A=g.get("EggState"), B=0))
    half = g.op("Multiply_DoubleDouble", A=seconds, B=0.5)
    burnt_from = g.op("Add_DoubleDouble", A=g.get("BurnAt"), B=half)
    which = {
        "EggRaw": g.op("Less_DoubleDouble", A=cook, B=half),
        "EggHalf": g.op("InRange_FloatFloat", Value=cook, Min=half, Max=seconds, InclusiveMin=True, InclusiveMax=False),
        "EggCooked": g.op("InRange_FloatFloat", Value=cook, Min=seconds, Max=burnt_from, InclusiveMin=True, InclusiveMax=False),
        "EggBurnt": g.op("GreaterEqual_DoubleDouble", A=cook, B=burnt_from),
    }
    for look, condition in which.items():
        part, _, done = g.loop(g.get(look))
        hidden(g, part, g.op("Not_PreBool", A=g.op("BooleanAND", A=show, B=condition)))
        g.exec = done


def fridge_alarm(bp, me, door_class):
    """TickFridges(Delta): src/fridge.js update's door alarm. A door open (and the mains on: #612) counts its seconds; past
    FRIDGE_ALARM.after it beeps twice every FRIDGE_ALARM.every s at the top of the door (sfx.fridgeBeep). Shut, or no mains,
    the count starts again. #3129: the alarm starting deducts `<fridge|freezer>Open` from the score (l.onAlarm(false)), and
    while it rings, each time the door has been open AlarmAfter x (longer + 2) s, `...Longer`, at most AlarmLongerMax times
    (SCORE.penalties.fridgeMax) per opening (l.onAlarm(true))."""
    g, p = pp.function(bp, "TickFridges", [("Delta", pp.REAL)])
    door, i, doors_done = g.loop(g.get("FridgeDoors"))
    leds = g.fork(doors_done, 1400)
    # the LED: red in the first half of each beep period while it rings (fridge.js: ring && beepT > every / 2)
    led, k, _ = leds.loop(leds.get("FridgeLeds"))
    j = leds.pure("KismetArrayLibrary:Array_Find", TargetArray=leds.get("FridgeDoors"), ItemToFind=leds.item(leds.get("FridgeLedDoors"), k))
    lit = both(leds, leds.item(leds.get("FridgeRinging"), j),
               leds.op("Greater_DoubleDouble", A=leds.item(leds.get("FridgeBeepT"), j), B=leds.op("Multiply_DoubleDouble", A=leds.get("AlarmEvery"), B=0.5)))
    leds.run("MaterialInstanceDynamic:SetVectorParameterValue", target=led, ParameterName="BaseColorFactor",
             Value=leds.op("SelectColor", A=leds.get("LedOn"), B=leds.get("LedOff"), bPickA=lit))
    typed = g.cast(door, ["CastToActor"], u.Actor.static_class(), door_class)
    open_ = g.op("BooleanAND", A=g.get("TargetOpen", door_class.get_path_name(), typed), B=g.pure(me + ":Powered", result="Yes"))
    counted = g.op("SelectFloat", A=g.op("Add_DoubleDouble", A=g.item(g.get("FridgeOpenFor"), i), B=p["Delta"]), B=0.0, bPickA=open_)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FridgeOpenFor"), Index=i, Item=counted, bSizeToFit=False)
    ring = g.op("Greater_DoubleDouble", A=g.item(g.get("FridgeOpenFor"), i), B=g.get("AlarmAfter"))
    # #3129: (read before FridgeRinging is set: pure nodes are evaluated when used)
    g.set("FridgeStart", both(g, ring, g.op("Not_PreBool", A=g.item(g.get("FridgeRinging"), i))))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FridgeRinging"), Index=i, Item=ring, bSizeToFit=False)
    # #3129: src/fridge.js update: the alarm starting (onAlarm(false)), then a longer opening (onAlarm(true))
    key = g.item(g.get("FridgeKeys"), i)
    start = g.branch(g.get("FridgeStart"))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FridgeLonger"), Index=i, Item=0, bSizeToFit=False)
    g.run(me + ":PenalizeScore", Key=g.pure("KismetStringLibrary:Concat_StrStr", A=key, B="Open"))
    join(g, g.exec, start)
    longer = g.item(g.get("FridgeLonger"), i)
    due = g.op("Multiply_DoubleDouble", A=g.get("AlarmAfter"), B=g.op("Conv_IntToDouble", InInt=g.op("Add_IntInt", A=longer, B=2)))
    more = g.branch(both(g, g.item(g.get("FridgeRinging"), i), g.op("Less_IntInt", A=longer, B=g.get("AlarmLongerMax")),
                         g.op("Greater_DoubleDouble", A=g.item(g.get("FridgeOpenFor"), i), B=due)))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FridgeLonger"), Index=i,
          Item=g.op("Add_IntInt", A=g.item(g.get("FridgeLonger"), i), B=1), bSizeToFit=False)
    g.run(me + ":PenalizeScore", Key=g.pure("KismetStringLibrary:Concat_StrStr", A=key, B="Longer"))
    join(g, g.exec, more)
    left = g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.item(g.get("FridgeBeepT"), i), B=p["Delta"]), B=0.0, bPickA=ring)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FridgeBeepT"), Index=i, Item=left, bSizeToFit=False)
    g.branch(both(g, g.item(g.get("FridgeRinging"), i), g.op("LessEqual_DoubleDouble", A=g.item(g.get("FridgeBeepT"), i), B=0.0)))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FridgeBeepT"), Index=i, Item=g.get("AlarmEvery"), bSizeToFit=False)
    g.set("Beeps", g.op("Add_IntInt", A=g.get("Beeps"), B=1))
    top = g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=door), B=g.op("MakeVector", X=0, Y=0, Z=170))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("FridgeBeep"), Location=top)


def tick(bp, me):
    g, p = pp.function(bp, "TickHob", [("Delta", pp.REAL)])
    # a power cut switches the hob off and it stays off (main.js power.onCut)
    lost = g.branch(g.op("BooleanAND", A=g.get("HobOn"), B=g.op("Not_PreBool", A=g.pure(me + ":Powered", result="Yes"))))
    g.set("HobOn", False)
    g.run(me + ":SaveHob")
    join(g, g.exec, lost)
    g.run(me + ":TickAction", Delta=p["Delta"])
    g.run(me + ":TickSound", Delta=p["Delta"])
    h = g
    # src/eggs.js update: the egg in the pan cooks only on the lit hob, up to EGG.burnAt + EGG.seconds
    h.branch(both(h, h.op("EqualEqual_IntInt", A=h.get("EggState"), B=1), h.get("HobOn"), h.pure(me + ":PanOnHob", result="Yes")))
    limit = h.op("Add_DoubleDouble", A=h.get("BurnAt"), B=h.get("EggSeconds"))
    h.set("Cook", h.op("FMin", A=limit, B=h.op("Add_DoubleDouble", A=h.get("Cook"), B=p["Delta"])))
    h.run(me + ":CheckpointHob")
    # #2874: sfx.sizzle at the pan every 0.8 s while it fries (src/eggs.js update)
    h.set("SizzleT", h.op("Subtract_DoubleDouble", A=h.get("SizzleT"), B=p["Delta"]))
    h.branch(h.op("LessEqual_DoubleDouble", A=h.get("SizzleT"), B=0))
    h.set("SizzleT", h.get("SizzleEvery"))
    h.set("Sizzles", h.op("Add_IntInt", A=h.get("Sizzles"), B=1))
    h.run("GameplayStatics:PlaySoundAtLocation", Sound=h.get("SizzleSound"), Location=h.pure(me + ":AnchorWorld", result="Location"))


def plates(bp, me):
    """#2874: serving the egg on a plate (src/life.js putOn: the plate's middle spot; src/dishes.js #383: food on a plate makes
    it used, food eaten off it dirty with crumbs)."""
    # PlateTop(Index) -> Location: the plate's middle spot (src/lifemodels.js plate anchors[0], 0.7 cm over its foot)
    g, p = pp.function(bp, "PlateTop", [("Index", pp.INT)], [("Location", pp.VEC)], pure=True)
    plate = g.pure("Actor:GetAttachParentActor", target=g.item(g.get("PlateBoxes"), p["Index"]))
    g.ret(Location=g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=plate), Location=g.op("MakeVector", X=0, Y=0, Z=PLATE_LIFT)))
    # SoilPlate(Index, Level): BPC_LundenDishes on the player's pawn (its Soil: used 1, dirty 2, never cleaner)
    g, p = pp.function(bp, "SoilPlate", [("Index", pp.INT), ("Level", pp.INT)])
    dishes = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), ComponentClass=DISHES)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=dishes))
    typed = pp.cast_component(g, dishes, DISHES.rsplit(".", 1)[0])
    g.run(DISHES + ":Soil", target=typed, Id=g.item(g.get("PlateIds"), p["Index"]), Level=p["Level"])
    # RefreshEggPlate(Thing): the egg let go on a plate's middle lies on that plate (riding it) and makes it used; taken
    # into the hand, it remembers the plate it came from
    g, p = pp.function(bp, "RefreshEggPlate", [("Thing", ACTOR)])
    thing = p["Thing"]
    g.branch(same(g, thing, g.get("Egg")))
    taken = g.branch(g.op("Not_PreBool", A=g.pure(me + ":EggHeld", result="Yes")))
    g.set("EggPlate", 0)
    box, i, done = g.loop(g.get("PlateBoxes"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=box))
    near = g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing),
                V2=g.pure(me + ":PlateTop", result="Location", Index=i))
    g.branch(g.op("Less_DoubleDouble", A=near, B=ON_PLATE))
    g.set("EggPlate", g.op("Add_IntInt", A=i, B=1))
    g.run("Actor:K2_AttachToActor", target=thing, ParentActor=g.pure("Actor:GetAttachParentActor", target=box),
          LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run(me + ":SoilPlate", Index=i, Level=1)
    g.exec = done
    g.run(me + ":SaveHob")
    t = g.fork(taken, 900)
    t.set("EggFromPlate", t.get("EggPlate"))
    t.set("EggPlate", 0)
    t.run(me + ":SaveHob")


def refresh(bp, me):
    """RefreshMovedHob(Thing): the hand took or let go of a thing."""
    g, p = pp.function(bp, "RefreshMovedHob", [("Thing", ACTOR)])
    thing = p["Thing"]
    g.run(me + ":RefreshEggPlate", Thing=thing)
    other = g.branch(same(g, thing, g.get("Egg")))
    held = g.branch(g.op("Not_PreBool", A=g.pure(me + ":EggHeld", result="Yes")))
    # let go: eaten up (EggState 0) parks it; at the pan's anchor it lies in the pan; anywhere else it is out
    eaten = g.branch(g.op("Not_PreBool", A=g.op("EqualEqual_IntInt", A=g.get("EggState"), B=0)))
    near = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.get("Egg")),
                                               V2=g.pure(me + ":AnchorWorld", result="Location")), B=IN_PAN)
    g.set("EggState", g.pure("KismetMathLibrary:SelectInt", A=1, B=2, bPickA=near))
    g.run(me + ":SaveHob")
    e = g.fork(eaten, 400)
    e.run(me + ":ParkEgg")
    e.run(me + ":SaveHob")
    t = g.fork(held, 700)
    t.set("EggState", 2)  # taken out of the pan into the hand (src/life.js take)
    t.run(me + ":SaveHob")
    o = g.fork(other, 1000)
    o.run(me + ":SaveHob")


def use(bp, me, tap_class):
    g, p = pp.function(bp, "UseHob", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("GrabOverride", ACTOR), ("PutBack", pp.BOOL), ("Place", pp.BOOL),
                        ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT)])
    hit, held, has = p["Hit"], p["Held"], p["HasHeld"]
    # #2874: a crack or a bite under way keeps the hand busy (the web's timed action)
    idle = g.branch(g.op("EqualEqual_IntInt", A=g.get("Action"), B=0))
    g.fork(idle, 150).ret(Used=True)
    landed = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hit))
    g.fork(landed, 300).ret(Used=False)

    def refuse(h, text):
        h.run(me + ":Refuse", Text=text)
        h.ret(Used=True)

    def holding(h, var):
        return h.op("BooleanAND", A=has, B=same(h, held, h.get(var)))

    y = 500
    # 1. the pan in the hand, aimed at the hob: stand it on the big front zone (main.js #159)
    a = g.branch(both(g, holding(g, "Pan"), same(g, hit, g.get("HobBox"))))
    g.ret(Place=True, PlaceLocation=g.get("PanOnHobLocation"), PlaceRotation=g.get("PanOnHobRotation"))
    g = g.fork(a, y)
    # 1b. #2874: the egg in the hand aimed at a plate: onto its middle spot (src/life.js putOn); RefreshEggPlate lays it there
    index = g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("PlateBoxes"), ItemToFind=hit)
    q = g.branch(both(g, holding(g, "Egg"), g.op("GreaterEqual_IntInt", A=index, B=0)))
    plate = g.pure("Actor:GetAttachParentActor", target=hit)
    g.ret(Place=True, PlaceLocation=g.pure(me + ":PlateTop", result="Location", Index=index),
          PlaceRotation=g.pure("Actor:K2_GetActorRotation", target=plate))
    g = g.fork(q, y + 150)
    # 1c. #2874: an empty hand aimed within PLATE_AIM of the egg on its plate takes the egg, not the plate (on the web the ray
    #     meets the egg's own mesh first; in Unreal the plate's grab box holds the egg's)
    cam = camera(g)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    rel = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=g.get("Egg")),
               B=g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    across = g.op("VSize", A=g.op("Subtract_VectorVector", A=rel, B=g.op("Multiply_VectorFloat", A=ahead,
                                                                         B=g.op("Dot_VectorVector", A=rel, B=ahead))))
    r = g.branch(both(g, g.op("Not_PreBool", A=has), g.op("Greater_IntInt", A=g.get("EggPlate"), B=0),
                      g.op("EqualEqual_IntInt", A=g.op("Add_IntInt", A=index, B=1), B=g.get("EggPlate")),
                      g.op("Less_DoubleDouble", A=across, B=PLATE_AIM)))
    g.ret(Used=False, GrabOverride=g.get("EggBox"))
    g = g.fork(r, y + 300)
    # 2. the pan back into its drawer: not with food in it, not dirty (src/pan.js backTarget)
    #    The slot is a target only while the drawer is open (the web's backTarget); its front's own box opens and shuts it.
    #    The view aims at the slot when the ray passes within SLOT_AIM of it (the empty drawer's floor does not stop a trace;
    #    hand_stores.py AimSlot measures the same way).
    frame = g.pure("Actor:GetTransform", target=g.get("Drawer"))
    cam = camera(g)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=cam)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    g.set("SlotRel", g.op("Subtract_VectorVector", A=g.op("TransformLocation", T=frame, Location=g.get("PanSlotLocal")), B=eye))
    along = g.op("Dot_VectorVector", A=g.get("SlotRel"), B=ahead)
    across = g.op("VSize", A=g.op("Subtract_VectorVector", A=g.get("SlotRel"), B=g.op("Multiply_VectorFloat", A=ahead, B=along)))
    inside = both(g, g.op("InRange_FloatFloat", Value=along, Min=0, Max=250, InclusiveMin=True, InclusiveMax=True),
                  g.op("Less_DoubleDouble", A=across, B=SLOT_AIM),
                  g.op("Not_PreBool", A=g.pure("Actor:ActorHasTag", target=hit, Tag=g.get("DrawerUseTag"))))
    b = g.branch(both(g, holding(g, "Pan"), inside))
    door = g.cast(g.get("Drawer"), ["CastToActor"], u.Actor.static_class(), tap_class)
    shut = g.branch(g.get("TargetOpen", tap_class.get_path_name(), door))
    g.fork(shut, y + 450).ret(Used=False)
    food = g.branch(either(g, g.op("EqualEqual_IntInt", A=g.get("EggState"), B=1), g.get("PanBusy")))  # (#2874: or a fish finger)
    refuse(g, "Ta ur maten först")
    f = g.fork(food, y + 150)
    clean = f.branch(f.op("BooleanAND", A=f.get("WashFirst"), B=f.get("Dirty")))
    refuse(f, "Diska stekpannan först")
    f.fork(clean, y + 300).ret(Used=False)
    y += 500
    g = g.fork(b, y)
    # 3. the dirty pan at the running kitchen tap: washed (src/dishes.js wash)
    c = g.branch(both(g, holding(g, "Pan"), same(g, hit, g.get("TapBox"))))
    tap_actor = g.pure("Actor:GetAttachParentActor", target=hit)
    typed = g.cast(tap_actor, ["CastToActor"], u.Actor.static_class(), tap_class)
    running = g.branch(g.get("TargetOpen", tap_class.get_path_name(), typed))
    dirty = g.branch(g.get("Dirty"))
    food = g.branch(g.op("Not_PreBool", A=either(g, g.op("EqualEqual_IntInt", A=g.get("EggState"), B=1), g.get("PanBusy"))))
    g.set("Dirty", False)
    g.run(me + ":SaveHob")
    g.ret(Used=True)
    refuse(g.fork(food, y + 150), "Ta ur maten först")
    # src/dishes.js wash is `quiet` at a shut tap or with a clean pan: E goes on to the tap's own use (on / off)
    g.fork(dirty, y + 300).ret(Used=False)
    g.fork(running, y + 450).ret(Used=False)
    y += 700
    g = g.fork(c, y)
    # 4. a raw egg in the hand, aimed at the pan or the hob: crack it into the pan (src/eggs.js crackEgg)
    d = g.branch(both(g, holding(g, "RawEgg"), either(g, same(g, hit, g.get("PanBox")), same(g, hit, g.get("HobBox")))))
    not_on = g.branch(g.pure(me + ":PanOnHob", result="Yes"))
    busy = g.branch(g.op("Not_PreBool", A=either(g, g.op("EqualEqual_IntInt", A=g.get("EggState"), B=1), g.get("PanBusy"))))
    dirty = g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.get("WashFirst"), B=g.get("Dirty"))))
    # #2874: the crack takes EGG.crack s with the egg in the hand (TickAction); CrackEgg then sends it home, hidden
    g.set("Action", CRACK)
    g.set("ActionT", 0)
    g.set("ActionBase", relative(g, held))
    g.ret(Used=True)
    refuse(g.fork(dirty, y + 150), "Diska stekpannan först")
    refuse(g.fork(busy, y + 300), "Stekpannan är upptagen")
    refuse(g.fork(not_on, y + 450), "Ställ stekpannan på hällen först")
    y += 700
    g = g.fork(d, y)
    # 5. an empty hand on the pan with the egg in it: take the egg (serving; src/life.js take)
    e = g.branch(both(g, g.op("Not_PreBool", A=has), same(g, hit, g.get("PanBox")), g.op("EqualEqual_IntInt", A=g.get("EggState"), B=1)))
    g.ret(Used=False, GrabOverride=g.get("EggBox"))
    g = g.fork(e, y)
    y += 300
    # 6. an empty hand on the egg carton out of the fridge: a shut carton opens (#2874: src/life.js open, a click), an open one
    #    gives one egg into the hand (src/cooking.js dispense). (The web's E takes a shut carton and opens it from the menu;
    #    Unreal has the one E, so E opens it where it stands.)
    spot = g.pure("Actor:K2_GetActorLocation", target=g.get("Carton"))
    sx = g.node_of("KismetMathLibrary:BreakVector", InVec=spot)
    lo = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("FridgeMin"))
    hi = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("FridgeMax"))
    in_fridge = both(g, *[g.op("InRange_FloatFloat", Value=pp.out(sx, k), Min=pp.out(lo, k), Max=pp.out(hi, k), InclusiveMin=True,
                                InclusiveMax=True) for k in "XYZ"])
    f = g.branch(both(g, g.op("Not_PreBool", A=has), same(g, hit, g.get("CartonBox")), g.op("Not_PreBool", A=in_fridge)))
    shut = g.branch(g.get("CartonOpen"))
    out = g.branch(g.op("Not_PreBool", A=g.get("RawOut")))
    empty = g.branch(g.op("Less_IntInt", A=g.get("EggsTaken"), B=g.get("EggCount")))
    g.set("EggsTaken", g.op("Add_IntInt", A=g.get("EggsTaken"), B=1))
    g.set("RawOut", True)
    g.run("Actor:K2_SetActorLocation", target=g.get("RawEgg"),
          NewLocation=g.op("Add_VectorVector", A=spot, B=g.op("MakeVector", X=0, Y=0, Z=8)), bSweep=False, bTeleport=True)
    g.run(me + ":SaveHob")
    g.ret(Used=False, GrabOverride=g.get("RawEggBox"))
    refuse(g.fork(empty, y + 150), "Äggkartongen är tom")
    refuse(g.fork(out, y + 300), "Stek ägget du har tagit först")
    h = g.fork(shut, y + 450)
    h.set("CartonOpen", True)
    h.set("Clicks", h.op("Add_IntInt", A=h.get("Clicks"), B=1))
    h.run("GameplayStatics:PlaySoundAtLocation", Sound=h.get("ClickSound"), Location=spot)
    h.run(me + ":SaveHob")
    h.ret(Used=True)
    y += 650
    g = g.fork(f, y)
    # 6b. #2847: the fish finger in the hand, aimed at its pack: back in (src/fishfingers.js press → putIn); the hand lets it go
    #     home, where it waits hidden in the pack
    i = g.branch(both(g, holding(g, "Fish"), same(g, hit, g.get("PackBox"))))
    g.set("FishOut", False)
    g.set("FishTaken", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.get("FishTaken"), B=1)))
    g.run(me + ":SaveHob")
    g.ret(Used=False, PutBack=True)
    g = g.fork(i, y)
    y += 300
    # 6c. an empty hand on the pack: one fish finger into the hand (press: `left` counts down; the web makes another finger
    #     while one is out, Unreal has the one: the deviation is documented in unreal.md)
    j = g.branch(both(g, g.op("Not_PreBool", A=has), same(g, hit, g.get("PackBox"))))
    out = g.branch(g.op("Not_PreBool", A=g.get("FishOut")))
    empty = g.branch(g.op("Less_IntInt", A=g.get("FishTaken"), B=g.get("FishCount")))
    g.set("FishTaken", g.op("Add_IntInt", A=g.get("FishTaken"), B=1))
    g.set("FishOut", True)
    g.run(me + ":SaveHob")
    g.ret(Used=False, GrabOverride=g.get("FishBox"))
    refuse(g.fork(empty, y + 150), "Paketet är tomt")
    refuse(g.fork(out, y + 300), "Lägg tillbaka fiskpinnen du har tagit först")
    y += 500
    g = g.fork(j, y)
    # 7. the hob itself: E switches it on and off (src/hob.js), not in a power cut (main.js POWERED)
    h = g.branch(same(g, hit, g.get("HobBox")))
    dark = g.branch(g.op("BooleanOR", A=g.get("HobOn"), B=g.pure(me + ":Powered", result="Yes")))
    g.set("HobOn", g.op("Not_PreBool", A=g.get("HobOn")))
    g.run(me + ":SaveHob")
    on = g.branch(g.get("HobOn"))
    g.run(me + ":CountStat", Key="appliances", Amount=1)  # main.js: if (thing.on) bump('appliances', 1, 'hob') (#2876)
    g.ret(Used=True)
    g.fork(on, y + 450).ret(Used=True)
    refuse(g.fork(dark, y + 150), "Strömmen är borta")
    g.fork(h, y + 300).ret(Used=False)


def eat(bp, me):
    """EatHeld(Held) -> Used, Gone: a bite of the fried egg in the hand (src/cooking.js eat; the last bite eats it up)."""
    g, p = pp.function(bp, "EatHeld", [("Held", ACTOR)], [("Used", pp.BOOL), ("Gone", pp.BOOL)])
    other = g.branch(same(g, p["Held"], g.get("Egg")))
    busy = g.branch(g.op("EqualEqual_IntInt", A=g.get("Action"), B=0))
    raw = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Cook"), B=g.get("EggSeconds")))
    # #2874: the bite takes LIFE.eat.seconds (TickAction); it comes off half-way (BiteEgg), the last one sends the egg away
    g.set("Action", EAT)
    g.set("ActionT", 0)
    g.set("Bit", False)
    g.set("ActionBase", relative(g, p["Held"]))
    g.ret(Used=True)
    g.fork(busy, 650).ret(Used=True)
    q = g.fork(raw, 800)
    q.run(me + ":Refuse", Text="Stek ägget först")
    q.ret(Used=True)
    g.fork(other, 1100).ret(Used=False)


def from_save(g, number, kind):
    if kind == pp.BOOL:
        return g.op("Greater_DoubleDouble", A=number, B=0.5)
    if kind == pp.INT:
        return g.op("Round", A=number)
    return number


def to_save(g, value, kind):
    if kind == pp.BOOL:
        return g.op("SelectFloat", A=1, B=0, bPickA=value)
    if kind == pp.INT:
        return g.op("Conv_IntToDouble", InInt=value)
    return value


def save_functions(bp, me):
    g, _ = pp.function(bp, "RestoreHob")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    for name, kind in STATE.items():
        found = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(name))
        g.set(name, from_save(g, pp.out(found, "Value"), kind))
    left = g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Bitten")),
                                                     B=g.op("Conv_IntToDouble", InInt=g.get("Bites"))))
    k = g.op("Sqrt", A=g.op("FMax", A=0.1, B=left))
    g.run("Actor:SetActorScale3D", target=g.get("Egg"), NewScale3D=g.op("MakeVector", X=k, Y=k, Z=k))
    g.set("HobLoaded", True)

    g, _ = pp.function(bp, "SaveHob")
    g.branch(g.get("HobLoaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(KL + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    row = g.get("KitchenValues", SAVE, saved)
    for name, kind in STATE.items():
        g.run(MAP + "Map_Add", TargetMap=row, Key=key(name), Value=to_save(g, g.get(name), kind))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    g, _ = pp.function(bp, "CheckpointHob")
    elapsed = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=elapsed, B=g.get("NextSave")))
    g.set("NextSave", g.op("Add_DoubleDouble", A=elapsed, B=1))
    g.run(me + ":SaveHob")


def clean_up(bp, me):
    g, _ = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(both(g, g.get("HobLoaded"), g.get("Dirty")))
    g.set("Dirty", False)
    g.run(me + ":SaveHob")
    g.branch(both(g, g.op("NotEqual_IntInt", A=g.get("EggState"), B=1),
                  g.op("Not_PreBool", A=g.get("PanBusy")), g.op("NotEqual_IntInt", A=g.get("Action"), B=CRACK)))

    hand_path = pp.class_path(HAND)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=hand_path)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    hand = pp.cast_component(g, found, HAND)

    def hand_var(name):
        return g.get(name, hand_path, hand)

    g.branch(both(g, hand_var("HomeReady"), hand_var("StoresReady")))
    pan = g.get("Pan")
    box = g.get("PanBox")
    index = g.pure("KismetArrayLibrary:Array_Find", TargetArray=hand_var("ItemTags"), ItemToFind=g.get("PanTag"))
    g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
    slot = g.item(hand_var("ItemHomeSlots"), index)
    g.branch(g.op("GreaterEqual_IntInt", A=slot, B=0))
    g.branch(g.pure(hand_path + ":Fits", target=hand, result="Ok", Index=index, Slot=slot))

    # Remove this item from the inventory before returning it, including when it is pocketed.
    move = g.named("Utilities|FlowControl|Sequence")
    g.step(move, exec_out="then_1")
    pocket = g.fork(pp.out(move, "then_0"), g.y + 250)
    slots = hand_var("SlotItems")
    pocket_index = pocket.pure("KismetArrayLibrary:Array_Find", TargetArray=slots, ItemToFind=index)
    pocket.branch(pocket.op("GreaterEqual_IntInt", A=pocket_index, B=0))
    pocket.run("KismetArrayLibrary:Array_Set", TargetArray=slots, Index=pocket_index, Item=-1, bSizeToFit=False)
    pocket.set("InventoryDirty", True, hand_path, hand)
    pocket.branch(pocket.op("EqualEqual_IntInt", A=hand_var("Held"), B=index))
    pocket.set("Held", -1, hand_path, hand)

    pose = g.node_of(hand_path + ":SlotPose", target=hand, Slot=slot)
    g.run(hand_path + ":Unsettle", target=hand, Index=index)
    g.run("Actor:K2_DetachFromActor", target=pan, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=pan, NewLocation=pp.out(pose, "Location"),
          NewRotation=pp.out(pose, "Rotation"), bSweep=False, bTeleport=True)
    g.run(hand_path + ":SetCarryHidden", target=hand, Thing=pan, GrabBox=box, Hidden=False)
    g.run("Actor:SetActorHiddenInGame", target=g.get("Smear"), bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=True)
    g.run(hand_path + ":Settle", target=hand, Index=index, Thing=pan, Slot=slot)
    g.run(hand_path + ":RememberHome", target=hand, Placed=True, Index=index, Thing=pan, Returned=True)


def build_blueprint(spec):
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"))
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)
    signature = hashlib.sha256(code).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if bp and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature, "hob"):  # #3059
        return bp.generated_class()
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
    find_fixtures(bp)
    say_hud.build(bp)  # (#2874: before Refuse and UseOven call it)
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump
    penalize_function(bp)  # #3129: PenalizeScore(Key), main.js penalize (the fridge's and freezer's door alarm)
    helpers(bp, me)
    save_functions(bp, me)
    plates(bp, me)  # (#2874: before the bite, the update and the refresh call them)
    timed(bp, me)
    update(bp, me)
    tick(bp, me)
    fridge_alarm(bp, me, u.load_class(None, DOOR))
    refresh(bp, me)
    use(bp, me, u.load_class(None, DOOR))
    eat(bp, me)
    clean_up(bp, me)  # #2837
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":FindFixtures")
    g.run(me + ":RestoreHob")
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickHob", Delta=pp.out(tick_event, "DeltaSeconds"))
    g.run(me + ":TickFridges", Delta=pp.out(tick_event, "DeltaSeconds"))
    g.run(me + ":UpdateHob")
    pp.event(g, bp, "Add Event|Event EndPlay", "ReceiveEndPlay", 1000)
    g.run(me + ":SaveHob")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def build_level(cls, spec, tap):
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
    hob = actors.spawn_actor_from_class(cls, u.Vector())
    hob.set_actor_label("L1007 hob")
    hob.tags = [u.Name("lunden:hob")]

    def root(name, row, turned=True):
        anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*row["location"]),
                                               rotator(row["axes"]) if turned else u.Rotator())
        anchor.set_actor_label(name)
        anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        return anchor

    def parts(anchor, ids, hide=False):
        found = []
        for id_ in ids:
            actor = by_id[id_]
            attach(actor, anchor)
            actor.set_actor_hidden_in_game(hide)
            found.append(actor)
        return found

    def grab(anchor, id_, pick):
        return visibility_pick(actors, anchor, id_ + " grab", "carry:" + id_, pick["centre"], [max(2.0, a) for a in pick["halfCm"]])

    h = spec["hob"]
    pick = h["pick"]
    # the glass only (a thin box): the pan's own box above it is hit first
    top = pick["centre"][2] + pick["halfCm"][2]
    hob_box = visibility_pick(actors, by_id[h["glow"]], "Hob use", "hob:use", [*pick["centre"][:2], top - 0.5],
                              [*pick["halfCm"][:2], 1.0])
    glow, digit = by_id[h["glow"]], by_id[h["digit"]]
    glow.set_actor_hidden_in_game(True)
    digit.set_actor_hidden_in_game(True)
    pan_row = spec["pan"]
    pan = root(pan_row["id"], pan_row)
    parts(pan, pan_row["parts"])
    smear = parts(pan, [pan_row["smear"]], hide=True)[0]
    pan_box = grab(pan, pan_row["id"], pan_row["pick"])
    raw_row = spec["rawEgg"]
    raw = root(raw_row["id"], raw_row, turned=False)
    raw_parts = parts(raw, raw_row["parts"], hide=True)
    raw_box = grab(raw, raw_row["id"], raw_row["pick"])
    raw_box.set_actor_enable_collision(False)
    egg_row = spec["egg"]
    egg = root(egg_row["id"], egg_row, turned=False)
    looks = {look: parts(egg, egg_row["looks"][name], hide=True)
             for look, name in zip(LOOKS, ("raw", "half", "cooked", "burnt"))}
    egg_box = grab(egg, egg_row["id"], egg_row["pick"])
    egg_box.set_actor_enable_collision(False)
    fish_row = spec["fish"]  # #2847
    fish = root(fish_row["id"], fish_row)
    fish_parts = parts(fish, fish_row["parts"], hide=True)
    fish_box = grab(fish, fish_row["id"], fish_row["pick"])
    fish_box.set_actor_enable_collision(False)
    pack = fish_row["packPick"]
    pack_box = visibility_pick(actors, hob, "Fish pack use", "fish-pack:use", pack["centre"], [max(2.0, a) for a in pack["halfCm"]])
    on = pan_row["onHob"]
    baked = hob_audio.build(PROJECT)
    sounds = {k + "Sound": baked[k] for k in ("Click", "Sizzle", "Chew", "Hum")}
    values = {
        "HobBox": hob_box, "Glow": glow, "Digit": digit, "Pan": pan, "PanBox": pan_box, "Smear": smear, "RawEgg": raw,
        "RawEggBox": raw_box, "RawParts": raw_parts, "Fish": fish, "FishBox": fish_box, "FishParts": fish_parts,
        "PackBox": pack_box, "FishCount": int(fish_row["count"]), "Egg": egg, "EggBox": egg_box, **looks,
        "PanOnHobLocation": u.Vector(*on["location"]), "PanOnHobRotation": rotator(on["axes"]),
        "AnchorLocal": u.Vector(*pan_row["anchorCm"]), "FridgeMin": u.Vector(*spec["fridge"]["min"]),
        "FridgeMax": u.Vector(*spec["fridge"]["max"]), "EggSeconds": float(spec["eggs"]["seconds"]),
        "BurnAt": float(spec["eggs"]["burnAt"]), "Bites": int(spec["eggs"]["bites"]), "EggCount": int(spec["eggs"]["count"]),
        "WashFirst": bool(spec["washFirst"]), "TapTag": u.Name("tap-use:" + tap), "CartonTag": u.Name("carry:" + spec["carton"]),
        "DrawerTag": u.Name("interact:" + pan_row["drawer"]), "DrawerUseTag": u.Name("storage-use:" + pan_row["drawer"]),
        "PanHomeWorld": u.Vector(*pan_row["location"]), "PanTag": u.Name(pan_row["id"]),
        "FridgeTags": [u.Name("interact:" + d) for d in spec["fridgeDoors"]], "AlarmAfter": float(spec["alarm"]["after"]),
        "FridgePrefixes": spec["fridgePrefixes"], "AlarmLongerMax": int(spec["alarm"]["longerMax"]),  # #3129
        "AlarmEvery": float(spec["alarm"]["every"]), "FridgeBeep": storage_audio.build(PROJECT)["FridgeBeep"],
        **sounds, "HumFadeIn": hob_audio.HUM_FADE_IN, "HumFadeOut": hob_audio.HUM_FADE_OUT,
        "SizzleEvery": hob_audio.SIZZLE_EVERY, "ChewK": hob_audio.CHEW_K, "CrackSeconds": float(spec["eggs"]["crackSeconds"]),
        "EatSeconds": float(spec["eatSeconds"]),
        "PlateTags": [u.Name("carry:" + i) for i in spec["plates"]], "PlateIds": spec["plates"],
        "CartonEggTags": [u.Name(t) for t in spec["cartonParts"]["eggs"]], "CartonLidTag": u.Name(spec["cartonParts"]["lid"]),
        "LidOpenDeg": -math.degrees(float(spec["cartonParts"]["lidOpen"])),  # (the web's −x turn is Unreal's −roll)
        "LedKey": "bas_" + spec["alarm"]["led"][1] + "_", "LedOn": linear(spec["alarm"]["led"][0]), "LedOff": linear(spec["alarm"]["led"][1]),
    }
    for name, value in values.items():
        hob.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    interaction = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]
    spec = interaction["hob"]
    # #2848: the fridge's and freezer's main doors (storage rows) and src/config.js FRIDGE_ALARM
    fridges = [r for r in interaction["storage"] if r["name"] in ("kylskåpet", "frysen")]
    spec = {**spec, "fridgeDoors": [r["id"] for r in fridges],
            # #3129: penalize's key prefix per door (main.js: l.freezer ? 'freezer' : 'fridge') and SCORE.penalties.fridgeMax
            "fridgePrefixes": ["freezer" if r["name"] == "frysen" else "fridge" for r in fridges],
            "alarm": {**fridge_alarm_config(), "longerMax": json.loads(SCORE_CONTRACT.read_text(encoding="utf-8"))["fridgeMax"]},
            "eatSeconds": eat_seconds(),
            # #2874: the plates an egg is served on (the carry items the web names "tallriken", LIFE_FOOD.stock plates)
            "plates": [i["id"] for i in interaction["carry"]["items"] if i["name"] == "tallriken"]}
    cls = build_blueprint(spec)
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_hob.umap"
    stamp = level.with_name("build-stamp-hob.json")
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP),
              "engine": u.SystemLibrary.get_engine_version(), "recipe": spec, "audio": hob_audio.SPEC}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_HOB_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_HOB_BUILD_OK (unchanged)")
            return
    build_level(cls, spec, spec["tap"])
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_HOB_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
