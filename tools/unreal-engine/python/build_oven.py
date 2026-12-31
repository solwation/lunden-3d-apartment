"""Build L1007's oven (#2872): the tray slid in and out, the lamp, and the chicken and a fish finger cooked on the tray.

    run-python.ps1 tools/unreal-engine/python/build_oven.py [<measurements.json>] [--force | --check]

measurements.json interaction.oven (export-oven.js) carries the cavity box, the lamp, where the chicken and a fish finger
lie in the tray's frame, the cooking numbers and the web's texts. The door is a storage row (the interaction level's swing
door, `interact:<door>`, hinged at its bottom edge), the tray and the chicken are carry items (export-home-things.js) and
the fish finger is BP_LundenHob's (build_hob.py). This builder makes the level Generated/Kitchen/Level_l1007_oven with one
BP_LundenOven actor that owns the rules of src/oventray.js, src/chicken.js and src/fishfingers.js for the oven:

- With the tray in the hand, E into the open oven slides it back onto its rack (OvenTray backTarget); E on the tray takes
  it out (the hand's own take). It is put down like any carried thing.
- Food goes on the tray, never on the bare rack: the chicken or the fish finger in the hand, E on the tray (put down, or in
  the open oven) lays it there; aimed into the open oven without the tray: "Lägg maten på ugnsplåten". One kind of food
  at a time ("Det ligger redan … på ugnsplåten"); an egg is refused by the cooking rule (src/cookrules.js). What lies on
  the tray rides with it.
- What lies on the tray cooks while the tray is in the shut oven with the mains on (OvenTray.cooking), at the food's oven
  rate (COOKING): the chicken browns raw → golden → dark (Chicken.paint), the fish finger pale → golden → dark
  (FishFinger.paint). A power cut stops it. The lamp glows while the door is open or the chicken roasts, not in a cut.
- E with the fish finger in the hand and no place in view takes a bite (FISH.bites; the last eats it, and it goes back to
  wait hidden in its pack); a fried one does not go back into the pack ("Den är stekt nu – ät upp den!").

The hand (build_hand.py) calls UseOven before the hob's use, RefreshMovedOven when it takes or lets go of a thing and
EatOven after the hob's EatHeld. The save keeps l1007.oven.* in KitchenValues (the chicken's cooking and whether it and
the fish finger lie on the tray); the hand's own save keeps the tray's place. Build after build_hob.py, before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import river_material  # noqa: E402  #3097: the locked exposure's display gain
import shared_mouth  # #3224
import tracked_assets  # noqa: E402  #3198: a stale committed asset is kept without its LFS lock
import say_hud  # noqa: E402  #2874: refusals on the badge line
from build_pilot_doors import DOOR, attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from hand_inventory import placement_key  # noqa: E402  #3157: the chicken's saved place in the hand's save
import grill_food_effects  # noqa: E402  #2873: the chicken's smoke and sizzle on a burning grill
import fryer_audio  # noqa: E402
import fryer_fries  # noqa: E402
import fryer_vent  # noqa: E402
import oven_airfryer  # noqa: E402  #2341: shares the fish finger and the oven's existing hand functions
import oven_hood  # noqa: E402  #2341: the cooker hood's fan and the smoke alarm
import fish_share  # noqa: E402  #2341: the fish fingers x<i> in the shared room
from coffee_steam import place as effect_place  # noqa: E402
from build_stats import count_function, penalize_function  # noqa: E402  #3129: bump('burnt') and penalize('burnt')

PATH = "/Game/Lunden/Kitchen/BP_LundenOven"
HOB = "/Game/Lunden/Kitchen/BP_LundenHob"
GRILL = "/Game/Lunden/Outdoor/BP_LundenGrill"  # #2873: build_grill.py, built before this
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_oven"
FOLDER = "/Game/Lunden/Kitchen"
STAMP = "Lunden.SpecHash"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
KL = "KismetStringLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
IN_OVEN = 2.0  # cm: the tray this close to its rack spot is in the oven (*guess*)
ON_TRAY = 3.0  # cm: food let go this close to its spot on the tray lies on it (*guess*)
CATCH_AIM = 10.0  # cm: likewise a caught fish (#2341, *guess*)
FISH_AIM, CHICKEN_AIM = 5.0, 12.0  # cm: the view ray this close to the food on the tray takes the food, not the tray (*guess*)
# ChickenGrill (#2873): the kettle the chicken lies on: 0 none, 1 the courtyard's (its saved grill), 2 the patio's
STATE = {**fryer_fries.TRAY_STATE, "ChickenCook": pp.REAL, "ChickenOnTray": pp.BOOL, "FishCook": pp.REAL, "FishOnTray": pp.BOOL, "FishBitten": pp.INT,
         "ChickenGrill": pp.INT, "FishInPan": pp.BOOL, "ChickenGrillPlaced": pp.BOOL, "HoodOn": pp.BOOL, **oven_airfryer.STATE}
# ChickenGrillPlaced (#2888): the raw chicken was laid on a grill for the chicken task (src/tasks.js placedBird)
# FishInPan (#2874): the fish finger lies in the frying pan's slot 0 (src/fishfingers.js intoPan) and fries on the lit hob
TEXTS = ("tray", "open", "heldTray", "chickenBusy", "fishBusy", "egg", "fried", "closeChicken", "trayChicken", "grillOff",
         "panBusy", "chickenPan", "grillSausages", "grillFish")
# #2873: texts the export does not carry yet, the web's own (src/main.js grillChicken: blocked by a caught fish on the grate)
LOCAL_TEXTS = {"grillFish": "Ta av fisken först – kycklingen behöver hela grillen"}
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")  # #2888: the hidden chicken task's discovery
SIZZLE_EVERY = 0.9  # s: src/fishfingers.js fry, a sizzle every 0.7–1.1 s (random on the web) once it has fried a second
# #2873: the chicken's smoke and sizzle on a burning grill (src/chicken.js update; grill_food_effects.py)
SMOKE_LIFT = 12.0  # cm: the smoke starts this far over the bird's origin (src/chicken.js: where() + 0.12 m)
# an actor shown (build_curtains.py IsLampVisible: an Actor graph's own bHidden getter always means self; built before this)
VISIBILITY = "/Game/Lunden/Generated/Interaction/BFL_LundenCurtainLighting"
AT_HOME = 3.0  # cm: the bird let go this close to its home spot in the fridge is back there (its smoke stops)
FUNCTIONS = ("Say", "CountStat", "PenalizeScore", "FindFixtures", "FindHob", "FindGrills", "GrillOf", "GrillSpot", "RefreshChickenGrill", "RefreshFishPan", "DiscoverChicken", "ChickenGoal", "FailChicken", "RenewChicken", "ChickenBurnt", "CacheChickenHome", "Powered", "DoorOpen", "Held", "TrayInOven", "TrayOpen", "Cooking", "Aimed", "Refuse", "Ride", "Paint",
             "ClearCatch", "TickOven", "RefreshMovedOven", "UseOven", "EatOven", "RestoreOven", "SaveOven", "CheckpointOven", *oven_airfryer.FUNCTIONS,
             *oven_hood.FUNCTIONS, *fish_share.FUNCTIONS)


def text_var(name):
    return "Text" + name[0].upper() + name[1:]


def key(name):
    fryer = name in oven_airfryer.STATE or name.startswith("FriesServed")  # (#2341: the servings' per-slot keys)
    prefix = "l1007.airfryer." if fryer else "l1007.oven."
    return prefix + name


def join(g, *pins):
    """One exec line again from several (a Branch on true that every pin enters)."""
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


def camera(g):
    return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)


def parent(g, actor):
    return g.pure("Actor:GetAttachParentActor", target=actor)


def hidden(g, actor, hide):
    g.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=hide)


class Names:
    """The other Blueprints' classes, for typed references and their members."""

    def __init__(self):
        self.hob = u.load_class(None, pp.class_path(HOB))
        self.door = u.load_class(None, DOOR)
        self.grill = u.load_class(None, pp.class_path(GRILL))
        if not pp.ASSETS.does_asset_exist(VISIBILITY):
            raise RuntimeError("Build the curtains' visibility library before the oven (build_curtains.py)")
        if not self.hob or not self.door or not self.grill:
            raise RuntimeError("Build BP_LundenHob (build_hob.py), BP_LundenGrill (build_grill.py) and the interaction doors before the oven")

    def hob_get(self, g, name):
        return g.get(name, self.hob.get_path_name(), g.get("Hob"))

    def grill_get(self, g, name, grill):
        return g.get(name, self.grill.get_path_name(), grill)


def variables(names):
    return {
        **{n: ACTOR for n in ("Tray", "TrayBox", "Chicken", "ChickenBox", "CavityBox", "Lamp")},
        "Door": ACTOR, "Hob": pp.BP.get_object_reference_type(names.hob),
        "Grills": pp.array(pp.BP.get_object_reference_type(names.grill)), "GrillRate": pp.REAL,
        "Skins": pp.array(MID), "SkinRaw": pp.array(COLOR), "SkinCooked": pp.array(COLOR), "Plates": pp.array(ACTOR),
        "FishMids": pp.array(MID), "SkinKeys": pp.array(pp.STRING), "SkinRawColours": pp.array(COLOR),
        "SkinCookedColours": pp.array(COLOR), "PlateKey": pp.STRING, **STATE,
        "DoorTag": pp.NAME, "TrayTag": pp.NAME, "ChickenTag": pp.NAME, "TrayHome": pp.VEC,
        "ChickenRel": pp.VEC, "ChickenRelRot": pp.ROT, "FishRel": pp.VEC, "FishRelRot": pp.ROT,
        "FishPanRel": pp.VEC, "FishPanRelRot": pp.ROT, "FishPanRate": pp.REAL, "FishSizzleT": pp.REAL, "FishSizzles": pp.INT,
        "CookSeconds": pp.REAL, "BurnSeconds": pp.REAL, "Darken": pp.REAL, "ChickenRate": pp.REAL, "FishRate": pp.REAL,
        "FishSeconds": pp.REAL, "FishBurnAt": pp.REAL, "FishBurnt": pp.REAL, "FishBites": pp.INT,
        "White": COLOR, "Golden": COLOR, "Dark": COLOR, "ShutFor": pp.REAL, "DoorSeconds": pp.REAL,
        "IsCooking": pp.BOOL, "LampOn": pp.BOOL, "LastRefusal": pp.STRING, "LastSay": pp.STRING,
        "Profile": pp.STRING, "NextSave": pp.REAL, "OvenLoaded": pp.BOOL,
        "AnyLit": pp.BOOL, "GrillWasLit": pp.BOOL, "GrillsSeen": pp.BOOL,  # #2888: a grill lit (src/main.js g.onLit)
        # #3157: the chicken task's restart: the bird's home (its place in the fridge, CacheChickenHome), its carry id, the
        # web's line (tasks-contract.json chicken.retry), whether it was burnt before this tick, and how often it was renewed
        "ChickenHome": pp.VEC, "ChickenHomeRot": pp.ROT, "ChickenHomeKnown": pp.BOOL, "ChickenHomeTried": pp.BOOL,
        "ChickenItem": pp.NAME, "TextChickenRetry": pp.STRING, "ChickenWasBurnt": pp.BOOL, "ChickenRenewals": pp.INT,
        "SausageInPan": pp.BOOL,  # #3156: a sausage lies in the frying pan (set by BP_LundenSausages, built after this)
        "SausageOnTray": pp.BOOL, "SausageInFryer": pp.BOOL,  # #2341: likewise on the tray, in the air fryer's basket
        "CatchOnTray": ACTOR, "CatchInFryer": ACTOR,  # #2341: a caught fish's grab box there (set by the river fishing)
        # #2873: the chicken's smoke (its mesh, the clock, CHICKEN.smokeSeconds) and sizzle (the clock, how many played)
        "ChickenSmoke": pp.BP.get_object_reference_type(u.StaticMeshComponent), "SmokeT": pp.REAL, "SmokeSeconds": pp.REAL,
        **oven_hood.variables(),
        "ChickenSizzleT": pp.REAL, "ChickenSizzles": pp.INT, "Grilling": pp.BOOL,
        # #3129: whether the chicken and the fish finger were burnt before this tick's cooking (their onBurnt: a deduction)
        "ChickenBurntBefore": pp.BOOL, "FishBurntBefore": pp.BOOL, "FishFriedBefore": pp.BOOL,  # (#2876: fried)
        "ChickenDoneBefore": pp.BOOL,  # (#2876: grilledChicken)
        **{text_var(t): pp.STRING for t in TEXTS},
        **oven_airfryer.variables(),
        **fish_share.variables(),  # #2341
    }


def find_fixtures(bp, names):
    """FindFixtures(): the door, the tray, the chicken and its skins by their tags; FindHob(): the hob and the fish finger's
    crumbs. The tick calls them until everything is found (the levels stream in their own order)."""
    g, _ = pp.function(bp, "FindFixtures")
    for var, tag in (("Door", "DoorTag"), ("TrayBox", "TrayTag"), ("ChickenBox", "ChickenTag")):
        found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get(tag))
        skip = g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
        g.set(var, g.item(found, 0))
        join(g, g.exec, skip)
    g.set("Tray", parent(g, g.get("TrayBox")))
    g.set("Chicken", parent(g, g.get("ChickenBox")))
    # the chicken's skin parts (their material name holds the raw colour they were exported in, "std_<hex>_…") and its plate, once
    g.branch(both(g, g.pure("KismetSystemLibrary:IsValid", Object=g.get("Chicken")),
                  g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Skins")), B=0)))
    part, _, done = g.loop(g.pure("Actor:GetAttachedActors", target=g.get("Chicken"), result="OutActors", bResetArray=True,
                                  bRecursivelyIncludeAttachedActors=True))
    mesh = g.cast(part, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh)
    name = g.pure("KismetSystemLibrary:GetObjectName",
                  Object=g.pure("PrimitiveComponent:GetMaterial", target=component, ElementIndex=0))
    plate = g.branch(g.op("Not_PreBool", A=g.pure(KL + "Contains", SearchIn=name, Substring=g.get("PlateKey"))))
    skin_key, j, _ = g.loop(g.get("SkinKeys"))
    g.branch(g.pure(KL + "Contains", SearchIn=name, Substring=skin_key))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Skins"),
          NewItem=g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("SkinRaw"), NewItem=g.item(g.get("SkinRawColours"), j))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("SkinCooked"), NewItem=g.item(g.get("SkinCookedColours"), j))
    p = g.fork(plate, 700)
    p.run("KismetArrayLibrary:Array_Add", TargetArray=p.get("Plates"), NewItem=part)
    g.exec = done

    g, _ = pp.function(bp, "FindHob")
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(HOB))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    g.set("Hob", g.cast(found, ["CastToActor"], u.Actor.static_class(), names.hob))
    # the hob's fish finger ticks first, so what the oven sets for it (its box, its place on the tray) holds
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=g.get("Hob"))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("FishMids"))
    part, _, done = g.loop(names.hob_get(g, "FishParts"))
    mesh = g.cast(part, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FishMids"),
          NewItem=g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0))
    g.exec = done

    # #2873: the two kettle grills (their level streams in on its own; the tick asks again until both are there)
    g, _ = pp.function(bp, "FindGrills")
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Grills"))
    found, _, done = g.loop(g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=pp.class_path(GRILL)))
    grill = g.cast(found, ["CastToActor"], u.Actor.static_class(), names.grill)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Grills"), NewItem=grill)
    g.exec = done

    # GrillOf(Index) -> Grill: ChickenGrill's kettle (1 the saved courtyard grill, 2 the patio's), or none
    g, p = pp.function(bp, "GrillOf", [("Index", pp.INT)], [("Grill", pp.BP.get_object_reference_type(names.grill))])
    grill, _, done = g.loop(g.get("Grills"))
    g.branch(both(g, g.op("Greater_IntInt", A=p["Index"], B=0),
                  g.op("EqualEqual_BoolBool", A=names.grill_get(g, "Saved", grill), B=g.op("EqualEqual_IntInt", A=p["Index"], B=1))))
    g.ret(Grill=grill)
    g.exec = done
    g.ret(Grill=None)

    # GrillSpot(Grill) -> Location, Rotation, Index: where the chicken lies on its grate (src/chicken.js intoGrill: at grateTop,
    # turned a quarter, as on the tray) in the world, and the kettle's ChickenGrill index
    g, p = pp.function(bp, "GrillSpot", [("Grill", pp.BP.get_object_reference_type(names.grill))],
                       [("Location", pp.VEC), ("Rotation", pp.ROT), ("Index", pp.INT)])
    grill = p["Grill"]
    frame = g.pure("Actor:GetTransform", target=grill)
    g.ret(Location=g.op("TransformLocation", T=frame, Location=names.grill_get(g, "Grate", grill)),
          Rotation=g.op("ComposeRotators", A=g.get("ChickenRelRot"), B=g.pure("Actor:K2_GetActorRotation", target=grill)),
          Index=g.op("SelectInt", A=1, B=2, bPickA=names.grill_get(g, "Saved", grill)))


def helpers(bp, me):
    g, _ = pp.function(bp, "Powered", [], [("Yes", pp.BOOL)], pure=True)
    power = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    g.ret(Yes=g.op("Greater_DoubleDouble", A=power, B=0.5))

    # DoorOpen: the door's swing target (src/ovens.js ApplianceDoor isOpen); no door counts as shut
    g, _ = pp.function(bp, "DoorOpen", [], [("Yes", pp.BOOL)])
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Door")))
    door_class = u.load_class(None, DOOR)
    door = g.cast(g.get("Door"), ["CastToActor"], u.Actor.static_class(), door_class)
    g.ret(Yes=g.get("TargetOpen", door_class.get_path_name(), door))
    g.fork(missing, 300).ret(Yes=False)

    # Held(Thing): in the hand (attached to the camera)
    g, p = pp.function(bp, "Held", [("Thing", ACTOR)], [("Yes", pp.BOOL)])
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=p["Thing"]))
    g.ret(Yes=same(g, parent(g, p["Thing"]), camera(g)))
    g.fork(missing, 300).ret(Yes=False)

    # TrayInOven: on its rack (OvenTray.inOven: not held, at home)
    g, _ = pp.function(bp, "TrayInOven", [], [("Yes", pp.BOOL)])
    near = g.op("Less_DoubleDouble", B=IN_OVEN, A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.get("Tray")),
                                                       V2=g.get("TrayHome")))
    g.ret(Yes=both(g, near, g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=g.get("Tray")))))

    # TrayOpen: food can go on / come off it (OvenTray.open: put down somewhere, or in the open oven; not in the hand)
    g, _ = pp.function(bp, "TrayOpen", [], [("Yes", pp.BOOL)])
    inside = g.pure(me + ":TrayInOven", result="Yes")
    g.ret(Yes=both(g, g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=g.get("Tray"))),
                   either(g, g.op("Not_PreBool", A=inside), g.pure(me + ":DoorOpen", result="Yes"))))

    # Cooking: in the shut oven, the door's swing done, the mains on (OvenTray.cooking)
    g, _ = pp.function(bp, "Cooking", [], [("Yes", pp.BOOL)])
    g.ret(Yes=both(g, g.pure(me + ":TrayInOven", result="Yes"), g.op("Not_PreBool", A=g.pure(me + ":DoorOpen", result="Yes")),
                   g.op("GreaterEqual_DoubleDouble", A=g.get("ShutFor"), B=g.get("DoorSeconds")),
                   g.pure(me + ":Powered", result="Yes")))

    # Aimed(Target, Radius): the view ray passes within Radius cm of Target, in reach (as build_hob.py aims at the pan's slot)
    g, p = pp.function(bp, "Aimed", [("Target", pp.VEC), ("Radius", pp.REAL)], [("Yes", pp.BOOL)])
    cam = camera(g)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    rel = g.op("Subtract_VectorVector", A=p["Target"], B=g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    along = g.op("Dot_VectorVector", A=rel, B=ahead)
    across = g.op("VSize", A=g.op("Subtract_VectorVector", A=rel, B=g.op("Multiply_VectorFloat", A=ahead, B=along)))
    g.ret(Yes=both(g, g.op("InRange_FloatFloat", Value=along, Min=0, Max=250, InclusiveMin=True, InclusiveMax=True),
                   g.op("Less_DoubleDouble", A=across, B=p["Radius"])))

    # Refuse(Text): the web's blocked text on the badge line (say_hud.py, #2874), kept for tests and the log
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run("KismetSystemLibrary:PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    g.run(me + ":Say", Text=p["Text"])

    # ClearCatch(Tray): no caught fish on the tray (in the basket) any more (#2341; the river fishing calls it)
    g, p = pp.function(bp, "ClearCatch", [("Tray", pp.BOOL)])
    basket = g.branch(p["Tray"])
    g.step(g.g.add_set_member_variable_node("CatchOnTray"))
    g.exec = basket
    g.step(g.g.add_set_member_variable_node("CatchInFryer"))

    # Ride(Thing, Parent, Location, Rotation): lying on the tray (or the chicken on a kettle's grate, #2873): a child of it at
    # its spot, so it rides along (oventray.js `spot`; a rearranged patio kettle takes the bird along)
    g, p = pp.function(bp, "Ride", [("Thing", ACTOR), ("Parent", ACTOR), ("Location", pp.VEC), ("Rotation", pp.ROT)])
    g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=p["Thing"])))
    other = g.branch(g.op("NotEqual_ObjectObject", A=parent(g, p["Thing"]), B=p["Parent"]))
    g.run("Actor:K2_AttachToActor", target=p["Thing"], ParentActor=p["Parent"], LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    join(g, g.exec, other)
    g.run("Actor:K2_SetActorRelativeLocation", target=p["Thing"], NewRelativeLocation=p["Location"], bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=p["Thing"], NewRelativeRotation=p["Rotation"], bSweep=False, bTeleport=True)


def paint(bp, me):
    """Paint(): the chicken's skin by its cooking (src/chicken.js paint: raw → golden over CHICKEN.cookSeconds, then darker by
    CHICKEN.darken towards burnSeconds) and the fish finger's crumbs (src/fishfingers.js paint: pale → golden over
    FISH.fry.seconds, golden → dark from burnAt to burnt). Linear colours, as three.js lerps them."""
    g, _ = pp.function(bp, "Paint")
    cook, seconds, burn = g.get("ChickenCook"), g.get("CookSeconds"), g.get("BurnSeconds")
    k = g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=cook, B=seconds))
    dark = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=seconds),
                                     B=g.op("Subtract_DoubleDouble", A=burn, B=seconds)), Min=0, Max=1)
    shade = g.op("Subtract_DoubleDouble", A=1, B=g.op("Multiply_DoubleDouble", A=g.get("Darken"), B=dark))
    mid, i, done = g.loop(g.get("Skins"))
    colour = g.op("Multiply_LinearColorFloat", A=g.op("LinearColorLerp", A=g.item(g.get("SkinRaw"), i), B=g.item(g.get("SkinCooked"), i),
                                                      Alpha=k), B=shade)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=mid, ParameterName="BaseColorFactor", Value=colour)
    g.exec = done
    fish = g.get("FishCook")
    golden = g.op("LinearColorLerp", A=g.get("White"), B=g.get("Golden"),
                  Alpha=g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=fish, B=g.get("FishSeconds")), Min=0, Max=1))
    burnt = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=fish, B=g.get("FishBurnAt")),
                                      B=g.op("Subtract_DoubleDouble", A=g.get("FishBurnt"), B=g.get("FishBurnAt"))), Min=0, Max=1)
    crumbs = g.op("LinearColorLerp", A=golden, B=g.get("Dark"), Alpha=burnt)
    mid, _, done = g.loop(g.get("FishMids"))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=mid, ParameterName="BaseColorFactor", Value=crumbs)
    g.exec = done


def burn_check(g, me, cook, at, before, fish):
    """#3129: food that has just burnt (cook from below `at` to `at` or past): src/chicken.js update onBurnt (main.js
    penalize('burnt')) or src/fishfingers.js fry onBurnt (main.js bump('burnt') and penalize('burnt')). Checked right after
    each cooking step, before the chicken task can renew a burnt bird; `before` is set so a tick counts it once."""
    if fish:  # #2876: src/fishfingers.js onFried: the same tick may take it past golden, never twice
        done = g.op("GreaterEqual_DoubleDouble", A=g.get("FishCook"), B=g.get("FishSeconds"))
        raw = g.branch(both(g, done, g.op("Not_PreBool", A=g.get("FishFriedBefore"))))
        g.set("FishFriedBefore", True)
        g.run(me + ":CountStat", Key="fried", Amount=1)
        join(g, g.exec, raw)
    else:  # #2876: src/chicken.js update onCooked (main.js bump('grilledChicken')): golden on a grate or in the oven, once
        done = g.op("GreaterEqual_DoubleDouble", A=g.get("ChickenCook"), B=g.get("CookSeconds"))
        raw = g.branch(both(g, done, g.op("Not_PreBool", A=g.get("ChickenDoneBefore"))))
        g.set("ChickenDoneBefore", True)
        g.run(me + ":CountStat", Key="grilledChicken", Amount=1)
        join(g, g.exec, raw)
    now = g.op("GreaterEqual_DoubleDouble", A=g.get(cook), B=g.get(at))
    burnt = g.branch(both(g, now, g.op("Not_PreBool", A=g.get(before))))
    g.set(before, True)
    if fish:
        g.run(me + ":CountStat", Key="burnt", Amount=1)
    g.run(me + ":PenalizeScore", Key="burnt")
    join(g, g.exec, burnt)


def tick(bp, me, names):
    g, p = pp.function(bp, "TickOven", [("Delta", pp.REAL)])
    delta = p["Delta"]
    ready = g.branch(both(g, *(g.pure("KismetSystemLibrary:IsValid", Object=g.get(n)) for n in ("Tray", "Chicken", "Door"))))
    hob = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")))
    m = g.fork(ready, 2400)
    due(m, "FindAt")  # (its skip pin ends this tick, as the finds did)
    m.run(me + ":FindFixtures")
    m.run(me + ":FindTrayFries")
    h = g.fork(hob, 2600)
    due(h, "FindHobAt")
    h.run(me + ":FindHob")
    grills = g.branch(g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Grills")), B=2))
    f = g.fork(grills, 2800)
    later = due(f, "FindGrillsAt")
    f.run(me + ":FindGrills")
    join(g, g.exec, f.exec, later)
    g.run(me + ":CacheChickenHome")  # (#3157: once, when the chicken is first found)
    # #2888: a grill lit (src/main.js g.onLit → grillLit): the chicken task's fire goal. A grill already burning when the
    # grills are first seen (a restart) is no new lighting.
    g.set("AnyLit", False)
    kettle, _, done = g.loop(g.get("Grills"))
    g.branch(names.grill_get(g, "On", kettle))
    g.set("AnyLit", True)
    g.exec = done
    seen = g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Grills")), B=2)
    lit = g.branch(both(g, g.get("AnyLit"), g.op("Not_PreBool", A=g.get("GrillWasLit")), g.get("GrillsSeen")))
    g.run(me + ":ChickenGoal", Goal="fire")
    join(g, g.exec, lit)
    g.set("GrillWasLit", g.get("AnyLit"))
    g.set("GrillsSeen", seen)
    g.set("ShutFor", g.op("SelectFloat", A=0, B=g.op("Add_DoubleDouble", A=g.get("ShutFor"), B=delta),
                          bPickA=g.pure(me + ":DoorOpen", result="Yes")))
    g.set("IsCooking", g.pure(me + ":Cooking", result="Yes"))
    # #3129: burnt before this tick's cooking (a restored or renewed bird, a finger back in its pack, are not news)
    g.set("ChickenBurntBefore", g.op("GreaterEqual_DoubleDouble", A=g.get("ChickenCook"), B=g.get("BurnSeconds")))
    g.set("FishBurntBefore", g.op("GreaterEqual_DoubleDouble", A=g.get("FishCook"), B=g.get("FishBurnAt")))
    g.set("FishFriedBefore", g.op("GreaterEqual_DoubleDouble", A=g.get("FishCook"), B=g.get("FishSeconds")))
    g.set("ChickenDoneBefore", g.op("GreaterEqual_DoubleDouble", A=g.get("ChickenCook"), B=g.get("CookSeconds")))  # (#2876)
    # #2341: eaten stays eaten for the room until a finger is out of the pack again (fishShare.mode clears `usedUp`)
    g.set("FishEaten", both(g, g.get("FishEaten"), g.op("Not_PreBool", A=names.hob_get(g, "FishOut"))))
    # the fish finger back in its pack or eaten (the hob's FishOut): nothing of it lies on the tray (FishFinger.hide)
    gone = g.branch(g.op("Not_PreBool", A=names.hob_get(g, "FishOut")))
    g.set("FishOnTray", False)
    g.set("FishInPan", False)
    g.set("FishInFryer", False)
    g.set("FishCook", 0)
    g.set("FishBitten", 0)
    join(g, g.exec, gone)
    g.run(me + ":TickFryer", Delta=delta)
    g.run(me + ":TickAlarm", Delta=delta)  # #2341
    tray_food = g.branch(g.get("IsCooking"))
    g.run(me + ":TrayTickFries", Elapsed=delta)
    join(g, g.exec, tray_food)
    g.run("Actor:SetActorEnableCollision", target=g.get("TrayFriesBox"), bNewActorEnableCollision=both(
        g, g.op("Greater_IntInt", A=g.get("TrayFriesCount"), B=0), g.pure(me + ":TrayOpen", result="Yes")))
    # src/chicken.js update / src/fishfingers.js fry: what lies on the tray in the cooking oven cooks at its oven rate
    roast = g.branch(both(g, g.get("IsCooking"), g.get("ChickenOnTray")))
    g.set("ChickenCook", g.op("FMin", A=g.get("BurnSeconds"),
                              B=g.op("Add_DoubleDouble", A=g.get("ChickenCook"), B=g.op("Multiply_DoubleDouble", A=delta, B=g.get("ChickenRate")))))
    g.run(me + ":CheckpointOven")
    burn_check(g, me, "ChickenCook", "BurnSeconds", "ChickenBurntBefore", False)
    join(g, g.exec, roast)
    # #2873: the chicken on a burning kettle's grate cooks at its grill rate (src/chicken.js update: inGrill && grill.on);
    # it lies there (riding a moved patio kettle) and its box answers, as on the tray
    g.set("Grilling", False)
    on_grill = g.branch(g.op("Greater_IntInt", A=g.get("ChickenGrill"), B=0))
    kettle = g.pure(me + ":GrillOf", result="Grill", Index=g.get("ChickenGrill"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=kettle))
    g.run(me + ":Ride", Thing=g.get("Chicken"), Parent=kettle, Location=names.grill_get(g, "Grate", kettle), Rotation=g.get("ChickenRelRot"))
    g.run("Actor:SetActorEnableCollision", target=g.get("ChickenBox"), bNewActorEnableCollision=True)
    hidden(g, g.get("ChickenBox"), True)
    lit = g.branch(names.grill_get(g, "On", kettle))
    g.set("ChickenWasBurnt", g.op("GreaterEqual_DoubleDouble", A=g.get("ChickenCook"), B=g.get("BurnSeconds")))
    g.set("ChickenCook", g.op("FMin", A=g.get("BurnSeconds"),
                              B=g.op("Add_DoubleDouble", A=g.get("ChickenCook"), B=g.op("Multiply_DoubleDouble", A=delta, B=g.get("GrillRate")))))
    g.run(me + ":CheckpointOven")
    burn_check(g, me, "ChickenCook", "BurnSeconds", "ChickenBurntBefore", False)
    g.set("Grilling", True)
    # #2873: cooked on the burning grate it smokes (the clock held at CHICKEN.smokeSeconds) and sizzles at the bird every
    # 0.6 + 0.3 random s (src/chicken.js update: done && grilling)
    cooked = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("ChickenCook"), B=g.get("CookSeconds")))
    g.set("SmokeT", g.get("SmokeSeconds"))
    g.set("ChickenSizzleT", g.op("Subtract_DoubleDouble", A=g.get("ChickenSizzleT"), B=delta))
    loud = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("ChickenSizzleT"), B=0))
    low, span = grill_food_effects.CHICKEN_SIZZLE
    g.set("ChickenSizzleT", g.op("Add_DoubleDouble", A=low, B=g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=span)))
    g.set("ChickenSizzles", g.op("Add_IntInt", A=g.get("ChickenSizzles"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=names.hob_get(g, "SizzleSound"),
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Chicken")))
    join(g, g.exec, cooked, loud)
    # #3157: the task's placed bird burns on the grate (src/chicken.js chickenBurnt; src/tasks.js failChickenCycle)
    burnt = g.branch(both(g, g.get("ChickenGrillPlaced"), g.op("Not_PreBool", A=g.get("ChickenWasBurnt")),
                          g.op("GreaterEqual_DoubleDouble", A=g.get("ChickenCook"), B=g.get("BurnSeconds"))))
    g.run(me + ":ChickenBurnt")
    join(g, g.exec, on_grill, lit, burnt)
    # #2873: away from a heat (neither grilling nor roasting) the smoke's clock runs down; the bird let go back at its home
    # spot in the fridge stops it at once (src/chicken.js update)
    bird = g.pure("Actor:K2_GetActorLocation", target=g.get("Chicken"))
    away = g.branch(g.op("Not_PreBool", A=either(g, g.get("Grilling"), both(g, g.get("IsCooking"), g.get("ChickenOnTray")))))
    g.set("SmokeT", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("SmokeT"), B=delta)))
    join(g, g.exec, away)
    home = g.branch(both(g, g.get("ChickenHomeKnown"), g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=g.get("Chicken"))),
                         g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=bird, V2=g.get("ChickenHome")), B=AT_HOME)))
    g.set("SmokeT", 0)
    join(g, g.exec, home)
    # drawn while the clock runs and the bird shows: the mesh at the bird, its fade min(1, clock / 4) as custom data 0
    smoke = g.get("ChickenSmoke")
    has = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=smoke))
    fade = grill_food_effects.spec()["smoke"]["fade"]
    g.run("SceneComponent:K2_SetWorldLocation", target=smoke, NewLocation=g.op("Add_VectorVector", A=bird, B=f"0,0,{SMOKE_LIFT}"),
          bSweep=False, bTeleport=True)
    # #2341: a running hood pulls the smoke of a bird under it in (src/chicken.js `drawn`): data 1, the intake 2..4
    lift = g.op("Add_VectorVector", A=bird, B=f"0,0,{SMOKE_LIFT}")
    g.set("HoodDrawn", both(g, g.op("Greater_DoubleDouble", A=g.get("SmokeT"), B=0),
                            g.pure(me + ":HoodDraws", result="Yes", Point=lift)))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=smoke, DataIndex=1,
          Value=g.op("SelectFloat", A=1, B=0, bPickA=g.get("HoodDrawn")))
    into = g.node_of("KismetMathLibrary:BreakVector", InVec=g.op("Subtract_VectorVector", A=g.get("HoodIntake"), B=lift))
    for index, axis in ((2, "X"), (3, "Y"), (4, "Z")):
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=smoke, DataIndex=index, Value=pp.out(into, axis))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=smoke, DataIndex=0,
          Value=g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=g.get("SmokeT"), B=fade)))
    g.run("SceneComponent:SetVisibility", target=smoke, bPropagateToChildren=False,
          bNewVisibility=both(g, g.op("Greater_DoubleDouble", A=g.get("SmokeT"), B=0),
                              g.pure(pp.class_path(VISIBILITY) + ":IsLampVisible", result="Visible", Lamp=g.get("Chicken"))))
    join(g, g.exec, has)
    # #2874: in the pan on the lit hob it fries at the pan's rate and sizzles (src/fishfingers.js fry)
    hob_class = names.hob.get_path_name()
    fry = g.branch(both(g, g.get("FishInPan"), names.hob_get(g, "HobOn"),
                        g.pure(hob_class + ":PanOnHob", target=g.get("Hob"), result="Yes")))
    g.set("FishCook", g.op("FMin", A=g.get("FishBurnt"),
                           B=g.op("Add_DoubleDouble", A=g.get("FishCook"), B=g.op("Multiply_DoubleDouble", A=delta, B=g.get("FishPanRate")))))
    g.set("FishSizzleT", g.op("Subtract_DoubleDouble", A=g.get("FishSizzleT"), B=delta))
    g.run(me + ":CheckpointOven")
    burn_check(g, me, "FishCook", "FishBurnAt", "FishBurntBefore", True)
    loud = g.branch(both(g, g.op("Greater_DoubleDouble", A=g.get("FishCook"), B=1),
                         g.op("LessEqual_DoubleDouble", A=g.get("FishSizzleT"), B=0)))
    g.set("FishSizzleT", SIZZLE_EVERY)
    g.set("FishSizzles", g.op("Add_IntInt", A=g.get("FishSizzles"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=names.hob_get(g, "SizzleSound"),
          Location=g.pure("Actor:K2_GetActorLocation", target=names.hob_get(g, "Fish")))
    join(g, g.exec, fry, loud)
    # the pan holds the fish finger: no egg cracks into it, it does not go home with food in it (the hob's PanBusy)
    g.set("PanBusy", either(g, g.get("FishInPan"), g.get("SausageInPan")), owner=hob_class, target=g.get("Hob"))  # (#3156: or a sausage)
    # each kettle knows whether the bird lies on its grate (its lid stays open, the sausages are refused: BP_LundenGrill HasChicken)
    kettle, _, done = g.loop(g.get("Grills"))
    g.set("HasChicken", both(g, g.op("Greater_IntInt", A=g.get("ChickenGrill"), B=0),
                          same(g, kettle, g.pure(me + ":GrillOf", result="Grill", Index=g.get("ChickenGrill"))),
                          g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=g.get("Chicken")))),
          names.grill.get_path_name(), kettle)
    g.exec = done
    bake = g.branch(both(g, g.get("IsCooking"), g.get("FishOnTray")))
    g.set("FishCook", g.op("FMin", A=g.get("FishBurnt"),
                           B=g.op("Add_DoubleDouble", A=g.get("FishCook"), B=g.op("Multiply_DoubleDouble", A=delta, B=g.get("FishRate")))))
    g.run(me + ":CheckpointOven")
    burn_check(g, me, "FishCook", "FishBurnAt", "FishBurntBefore", True)
    join(g, g.exec, bake)
    # the lamp (src/ovens.js update): the door open or the chicken roasting behind it, and the mains on
    g.set("LampOn", both(g, g.pure(me + ":Powered", result="Yes"),
                         either(g, g.pure(me + ":DoorOpen", result="Yes"), both(g, g.get("IsCooking"), g.get("ChickenOnTray")))))
    hidden(g, g.get("Lamp"), g.op("Not_PreBool", A=g.get("LampOn")))
    # what lies on the tray stays at its spot (a restored place, the hand's show) and its box answers unless the tray is held
    tray_held = g.pure(me + ":Held", result="Yes", Thing=g.get("Tray"))
    fish, fish_box = names.hob_get(g, "Fish"), names.hob_get(g, "FishBox")
    chicken = g.branch(g.get("ChickenOnTray"))
    g.run(me + ":Ride", Thing=g.get("Chicken"), Parent=g.get("Tray"), Location=g.get("ChickenRel"), Rotation=g.get("ChickenRelRot"))
    g.run("Actor:SetActorEnableCollision", target=g.get("ChickenBox"),
          bNewActorEnableCollision=g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=g.get("Tray"))))
    hidden(g, g.get("ChickenBox"), True)
    join(g, g.exec, chicken)
    # the plate stays in the fridge's picture of it: on the tray the bird lies without it (Chicken.intoOven)
    plate, _, done = g.loop(g.get("Plates"))
    lies = either(g, g.get("ChickenOnTray"), g.op("Greater_IntInt", A=g.get("ChickenGrill"), B=0))  # (on a grate too, #2873)
    hidden(g, plate, both(g, lies, g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=g.get("Chicken")))))
    g.exec = done
    lying = g.branch(g.get("FishOnTray"))
    g.run(me + ":Ride", Thing=fish, Parent=g.get("Tray"), Location=g.get("FishRel"), Rotation=g.get("FishRelRot"))
    g.run("Actor:SetActorEnableCollision", target=fish_box, bNewActorEnableCollision=g.op("Not_PreBool", A=tray_held))
    join(g, g.exec, lying)
    # #2874: in the pan it rides along with the pan (a child of the pan's model on the web) and its box answers unless the
    # pan is in the hand
    pan = names.hob_get(g, "Pan")
    frying = g.branch(g.get("FishInPan"))
    g.run(me + ":Ride", Thing=fish, Parent=pan, Location=g.get("FishPanRel"), Rotation=g.get("FishPanRelRot"))
    g.run("Actor:SetActorEnableCollision", target=fish_box,
          bNewActorEnableCollision=g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=pan)))
    join(g, g.exec, frying)
    # bites off the fish finger's far end (FishFinger.setBites: what is left of it, 1 - bites / (FISH.bites + 0.5))
    left = g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("FishBitten")),
                                                     B=g.op("Add_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("FishBites")), B=0.5)))
    g.run("Actor:SetActorScale3D", target=fish, NewScale3D=g.op("MakeVector", X=left, Y=1, Z=1))
    g.run(me + ":Paint")
    # the open oven's cavity box answers only with the tray or food in the hand (src/main.js aimsIntoOven)
    food = either(g, tray_held, g.pure(me + ":Held", result="Yes", Thing=g.get("Chicken")), g.pure(me + ":Held", result="Yes", Thing=fish),
                  g.pure(me + ":Held", result="Yes", Thing=names.hob_get(g, "RawEgg")),
                  g.pure(me + ":Held", result="Yes", Thing=names.hob_get(g, "Egg")),
                  g.pure(me + ":Held", result="Yes", Thing=g.get("FriesBag")))
    g.run("Actor:SetActorEnableCollision", target=g.get("CavityBox"),
          bNewActorEnableCollision=both(g, food, g.pure(me + ":DoorOpen", result="Yes")))
    hidden(g, g.get("CavityBox"), True)


def task_hooks(bp):
    """#2888: the chicken task's hooks into BPC_LundenTasks (before the tick and the refresh call them)."""
    # #2888: DiscoverChicken(): src/tasks.js handleEvent, chickenPlaced on a grill or chickenPanRefused: the hidden task
    # grillChicken becomes known (BPC_LundenTasks.Discover on the player's controller)
    g, _ = pp.function(bp, "DiscoverChicken")
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0), ComponentClass=TASKS)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    g.run(TASKS + ":Discover", target=typed, Id="grillChicken")

    # ChickenGoal(Goal): BPC_LundenTasks.CompleteGoal('grillChicken', Goal) (it takes a goal only while the task is chosen
    # and not done, as the web's chickenTask.active)
    g, p = pp.function(bp, "ChickenGoal", [("Goal", pp.STRING)])
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0), ComponentClass=TASKS)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    g.run(TASKS + ":CompleteGoal", target=typed, Task="grillChicken", Goal=p["Goal"])


def restart_hooks(bp, me):
    """#3157: the chicken task's restart (after the save functions; before the tick and the use call them)."""
    # FailChicken() -> Failed: src/tasks.js failChickenCycle: a chosen, unfinished chicken task starts over
    # (BPC_LundenTasks.RestartTask) and the web's line is said; else nothing happens
    g, _ = pp.function(bp, "FailChicken", [], [("Failed", pp.BOOL)])
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0), ComponentClass=TASKS)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    again = g.run(TASKS + ":RestartTask", target=typed, Task="grillChicken")
    g.branch(pp.out(again, "Restarted"))
    g.set("LastSay", g.get("TextChickenRetry"))
    g.run(me + ":Say", Text=g.get("TextChickenRetry"))
    g.ret(Failed=True)

    # #3157: RenewChicken(): src/tasks.js update → chickenTaskReady → src/chicken.js renewForTask: a new raw bird at home
    # (loadState place null: on its plate in the fridge). A bird in the hand is sent home by the hand (UseOven PutBack).
    g, _ = pp.function(bp, "RenewChicken")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Chicken")))
    g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=g.get("Chicken"))))
    fresh(g, me)
    g.branch(g.get("ChickenHomeKnown"))
    g.run("Actor:K2_DetachFromActor", target=g.get("Chicken"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Chicken"), NewLocation=g.get("ChickenHome"),
          NewRotation=g.get("ChickenHomeRot"), bSweep=False, bTeleport=True)
    # at home in the hand's save too (BPC_LundenHand.RememberHome with Returned: its placement is forgotten)
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=saved))
    g.branch(g.pure(KL + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    g.run(MAP + "Map_Remove", TargetMap=g.get("HomeTransforms", SAVE, saved), Key=placement_key(g, g.get("ChickenItem")))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # ChickenBurnt(): the placed bird burnt on its grate: the task starts over with a new raw bird
    g, _ = pp.function(bp, "ChickenBurnt")
    failed = g.run(me + ":FailChicken")
    g.branch(pp.out(failed, "Failed"))
    g.run(me + ":RenewChicken")

    # CacheChickenHome(): once, when the chicken is first found: where it lies now is its home unless the hand has already
    # put it at its saved place (BPC_LundenHand.RestoreHome; the oven's level may stream in after that). Then the home stays
    # unknown and a burnt bird is renewed raw where it lies.
    g, _ = pp.function(bp, "CacheChickenHome")
    g.branch(g.op("Not_PreBool", A=g.get("ChickenHomeTried")))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Chicken")))
    g.set("ChickenHomeTried", True)
    here = g.pure("Actor:K2_GetActorLocation", target=g.get("Chicken"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    no_save = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=saved))
    pose = g.node_of(MAP + "Map_Find", TargetMap=g.get("HomeTransforms", SAVE, saved), Key=placement_key(g, g.get("ChickenItem")))
    at = pp.out(g.node_of("KismetMathLibrary:BreakTransform", InTransform=pp.out(pose, "Value")), "Location")
    g.branch(g.op("Not_PreBool", A=both(g, pp.out(pose, "ReturnValue"),
                                                 g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=here, V2=at), B=0.5))))
    join(g, g.exec, no_save)
    g.set("ChickenHome", here)
    g.set("ChickenHomeRot", g.pure("Actor:K2_GetActorRotation", target=g.get("Chicken")))
    g.set("ChickenHomeKnown", True)


def fresh(g, me):
    """#3157: the chicken raw again (renewForTask: cooked 0, off the tray and the grate), saved."""
    g.set("ChickenCook", 0)
    g.set("ChickenOnTray", False)
    g.set("ChickenGrill", 0)
    g.set("ChickenGrillPlaced", False)
    g.set("SmokeT", 0)  # (#2873: loadState stops the smoke)
    g.set("ChickenRenewals", g.op("Add_IntInt", A=g.get("ChickenRenewals"), B=1))
    g.run(me + ":SaveOven")


def refresh(bp, me, names):
    """RefreshMovedOven(Thing): the hand took or let go of a thing. Taken into the hand, food is off the tray; let go at its
    spot on the tray, it lies on it. Let go anywhere else it keeps its flag: it was taken first (the hand's restore puts a
    saved thing down before or after the tray, so a restored place far from the tray must not clear a saved one)."""
    # #2873: the chicken taken into the hand is off its grate; let go at a kettle's grate, it lies on that kettle
    g, p = pp.function(bp, "RefreshChickenGrill", [("Thing", ACTOR)])
    thing = p["Thing"]
    g.branch(same(g, thing, g.get("Chicken")))
    taken = g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=thing)))
    kettle, _, done = g.loop(g.get("Grills"))
    spot = g.node_of(me + ":GrillSpot", Grill=kettle)
    g.branch(g.op("Less_DoubleDouble", B=ON_TRAY, A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing),
                                                         V2=pp.out(spot, "Location"))))
    g.set("ChickenGrill", pp.out(spot, "Index"))
    g.set("ChickenOnTray", False)
    g.run(me + ":SaveOven")
    g.run(me + ":DiscoverChicken")  # (#2888: chickenPlaced on a grill)
    # #2888: a raw bird on the grill lights the task's fire and place goals and becomes its placed bird (src/tasks.js)
    raw = g.branch(g.op("Less_DoubleDouble", A=g.get("ChickenCook"), B=g.get("CookSeconds")))
    g.run(me + ":ChickenGoal", Goal="fire")
    g.run(me + ":ChickenGoal", Goal="place")
    g.set("ChickenGrillPlaced", True)
    g.run(me + ":SaveOven")
    join(g, g.exec, raw)
    t = g.fork(taken, 600)
    # #2888: the placed bird taken off its grill golden (cooked, not burnt) completes the task's last goal (chickenTaken)
    golden = t.branch(both(t, t.op("Greater_IntInt", A=t.get("ChickenGrill"), B=0), t.get("ChickenGrillPlaced"),
                           t.op("GreaterEqual_DoubleDouble", A=t.get("ChickenCook"), B=t.get("CookSeconds")),
                           t.op("Less_DoubleDouble", A=t.get("ChickenCook"), B=t.get("BurnSeconds"))))
    t.run(me + ":ChickenGoal", Goal="golden")
    join(t, t.exec, golden)
    on = t.branch(t.op("Greater_IntInt", A=t.get("ChickenGrill"), B=0))
    t.set("ChickenGrillPlaced", False)
    join(t, t.exec, on)
    t.set("ChickenGrill", 0)
    t.run(me + ":SaveOven")

    # #2874: RefreshFishPan(Thing): the fish finger let go at the pan's slot lies in the pan; taken into the hand it is out
    g, p = pp.function(bp, "RefreshFishPan", [("Thing", ACTOR)])
    thing = p["Thing"]
    fish, pan = names.hob_get(g, "Fish"), names.hob_get(g, "Pan")
    g.branch(same(g, thing, fish))
    taken = g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=thing)))
    spot = g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=pan), Location=g.get("FishPanRel"))
    g.branch(g.op("Less_DoubleDouble", B=ON_TRAY, A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing), V2=spot)))
    g.set("FishInPan", True)
    g.set("FishOnTray", False)
    g.run(me + ":SaveOven")
    t = g.fork(taken, 600)
    t.set("FishInPan", False)
    t.run(me + ":SaveOven")

    g, p = pp.function(bp, "RefreshMovedOven", [("Thing", ACTOR)])
    thing = p["Thing"]
    g.run(me + ":RefreshChickenGrill", Thing=thing)
    g.run(me + ":RefreshFishPan", Thing=thing)
    g.run(me + ":RefreshFryerFish", Thing=thing)
    bunch = g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("FriesBunches"), ItemToFind=thing)
    other = g.branch(g.op("GreaterEqual_IntInt", A=bunch, B=0))
    kept = g.branch(g.op("EqualEqual_IntInt", A=g.item(g.get("FriesServings"), bunch), B=0))
    g.run("Actor:SetActorEnableCollision", target=g.item(g.get("FriesBunchBoxes"), bunch), bNewActorEnableCollision=False)
    join(g, g.exec, other, kept)
    for var, rel, flag, y in (("Chicken", "ChickenRel", "ChickenOnTray", 0), ("Fish", "FishRel", "FishOnTray", 900)):
        food = g.get(var) if var == "Chicken" else names.hob_get(g, var)
        other = g.branch(same(g, thing, food))
        taken = g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=thing)))
        spot = g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Tray")), Location=g.get(rel))
        g.branch(g.op("Less_DoubleDouble", B=ON_TRAY, A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing), V2=spot)))
        g.set(flag, True)
        g.run(me + ":SaveOven")
        t = g.fork(taken, y + 300)
        t.set(flag, False)
        t.run(me + ":SaveOven")
        g = g.fork(other, y + 600)


def use(bp, me, names):
    g, p = pp.function(bp, "UseOven", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("PutBack", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC),
                        ("PlaceRotation", pp.ROT), ("GrabOverride", ACTOR)])
    hit, held, has = p["Hit"], p["Held"], p["HasHeld"]
    landed = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hit))
    g.fork(landed, 300).ret(Used=False)
    # #2341: one kind of food per vessel (src/main.js vesselBusy): sausages there (BP_LundenSausages tells) refuse the rest
    for flag, foods, spots, text in (
            ("SausageOnTray", ("Chicken", "Fish", "FriesBag"), ("TrayBox", "CavityBox", "TrayFriesBox"),
             "Det ligger redan korven på ugnsplåten"),
            ("SausageInFryer", ("Fish", "FriesBag"), ("FryerTray",), "Korgen har korven")):
        food = either(g, *[same(g, held, names.hob_get(g, "Fish") if name == "Fish" else g.get(name)) for name in foods])
        refused = g.branch(both(g, has, g.get(flag), food, either(g, *[same(g, hit, g.get(name)) for name in spots])))
        g.run(me + ":Refuse", Text=text)
        g.ret(Used=True)
        g = g.fork(refused, 150)
    # #2341: a caught fish there (the river fishing tells) refuses the rest, and an empty hand aimed at it takes it
    for var, foods, spots, ready, text in (
            ("CatchOnTray", ("Chicken", "Fish", "FriesBag"), ("TrayBox", "CavityBox", "TrayFriesBox"), "TrayOpen",
             "Det ligger redan en fisk på ugnsplåten"),
            ("CatchInFryer", ("Fish", "FriesBag"), ("FryerTray", "FryerHandle"), "FryerOpen", "Korgen har en fisk")):
        food = either(g, *[same(g, held, names.hob_get(g, "Fish") if name == "Fish" else g.get(name)) for name in foods])
        there = g.pure("KismetSystemLibrary:IsValid", Object=g.get(var))
        aimed_at = either(g, *[same(g, hit, g.get(name)) for name in spots])
        refused = g.branch(both(g, has, there, food, aimed_at))
        g.run(me + ":Refuse", Text=text)
        g.ret(Used=True)
        g = g.fork(refused, 150)
        is_open = g.pure(me + ":TrayOpen", result="Yes") if ready == "TrayOpen" else g.get(ready)
        other = g.branch(both(g, g.op("Not_PreBool", A=has), g.pure("KismetSystemLibrary:IsValid", Object=g.get(var)), is_open,
                              either(g, *[same(g, hit, g.get(name)) for name in spots])))
        near = g.branch(g.pure(me + ":Aimed", result="Yes", Target=g.pure("Actor:K2_GetActorLocation", target=g.get(var)),
                               Radius=CATCH_AIM))
        g.ret(Used=False, GrabOverride=g.get(var))
        join(g, near, other)
    hood = g.run(me + ":UseHood", Hit=hit)  # #2341: the fan, with anything in the hand
    not_hood = g.branch(pp.out(hood, "Used"))
    g.ret(Used=True)
    g = g.fork(not_hood, 500)
    fryer = g.run(me + ":UseFryer", Hit=hit, Held=held, HasHeld=has)
    other_appliance = g.branch(pp.out(fryer, "Handled"))
    g.ret(**{name: pp.out(fryer, name) for name, _ in oven_airfryer.USE_RESULTS})
    g = g.fork(other_appliance, 650)

    def refuse(h, text):
        h.run(me + ":Refuse", Text=h.get(text_var(text)))
        h.ret(Used=True)

    def holding(h, food):
        return both(h, has, same(h, held, food))

    def at_tray(h, other_box, other_on):
        return either(h, same(h, hit, h.get("TrayBox")),
                      both(h, same(h, hit, h.get("CavityBox")), h.pure(me + ":TrayInOven", result="Yes")),
                      both(h, same(h, hit, other_box), other_on))

    def onto_tray(h, rel, rot):
        frame = h.pure("Actor:GetTransform", target=h.get("Tray"))
        h.ret(Place=True, PlaceLocation=h.op("TransformLocation", T=frame, Location=h.get(rel)),
              PlaceRotation=h.op("ComposeRotators", A=h.get(rot), B=h.pure("Actor:K2_GetActorRotation", target=h.get("Tray"))))

    def fries_pick(h):
        box = h.get("TrayFriesBox")
        # In some views the existing tray's grab box answers before the lower fries box.
        aimed = h.pure(me + ":Aimed", result="Yes", Target=h.pure("Actor:K2_GetActorLocation", target=box), Radius=12)
        return either(h, same(h, hit, box), both(h, same(h, hit, h.get("TrayBox")), aimed))

    def refuse_fries(h):
        h.run(me + ":Refuse", Text=h.get("TrayFriesBusy"))
        h.ret(Used=True)

    # The raised pick box leaves the tray edges available to take or to return the tray with its load.
    bare_hand = g.branch(both(g, g.op("Not_PreBool", A=has), fries_pick(g), g.op("Greater_IntInt", A=g.get("TrayFriesCount"), B=0),
                              g.pure(me + ":TrayOpen", result="Yes")))
    serving = pp.out(g.run(me + ":TrayServeFries"), "Grab")
    refused = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=serving))
    g.ret(GrabOverride=serving)
    g.fork(refused, 850).ret(Used=True)
    g = g.fork(bare_hand, 1050)
    y = 1050
    # 0. an empty hand aimed at food on the tray takes the food, not the tray (on the web the ray meets the food's own mesh
    #    first; in Unreal the tray's grab box holds the thin fish finger's): within FOOD_AIM of it
    for food_box, flag, radius in (("FishBox", "FishOnTray", FISH_AIM), ("ChickenBox", "ChickenOnTray", CHICKEN_AIM)):
        box = names.hob_get(g, food_box) if food_box == "FishBox" else g.get(food_box)
        f = g.branch(both(g, g.op("Not_PreBool", A=has), same(g, hit, g.get("TrayBox")), g.get(flag)))
        near = g.branch(g.pure(me + ":Aimed", result="Yes", Target=g.pure("Actor:K2_GetActorLocation", target=box), Radius=radius))
        g.ret(Used=False, GrabOverride=box)
        join(g, near, f)
    # 0b. #2874: likewise the fish finger in the pan, whose thin box lies under the hob's and the pan's own
    box = names.hob_get(g, "FishBox")
    f = g.branch(both(g, g.op("Not_PreBool", A=has), g.get("FishInPan"),
                      either(g, same(g, hit, names.hob_get(g, "PanBox")), same(g, hit, names.hob_get(g, "HobBox")))))
    near = g.branch(g.pure(me + ":Aimed", result="Yes", Target=g.pure("Actor:K2_GetActorLocation", target=box), Radius=FISH_AIM))
    g.ret(Used=False, GrabOverride=box)
    join(g, near, f)
    # 1. the tray in the hand, E into the open oven (the cavity answers only while the door is open): back onto its rack
    #    (OvenTray backTarget, the hand's return home)
    a = g.branch(both(g, holding(g, g.get("Tray")), same(g, hit, g.get("CavityBox"))))
    g.ret(Used=False, PutBack=True)
    g = g.fork(a, y)
    y += 300
    fish, fish_box = names.hob_get(g, "Fish"), names.hob_get(g, "FishBox")
    # 2a. #2873: the chicken in the hand, E on a kettle grill: onto its grate if it burns (Chicken.intoGrill), else
    #     "Tänd grillen först.", or with sausages on that grate (its Food, BP_LundenSausages) "Ta av korvarna först – …"
    kettle, _, done = g.loop(g.get("Grills"))
    k = g.branch(both(g, holding(g, g.get("Chicken")), g.pure(names.grill.get_path_name() + ":Owns", target=kettle, result="Yes", Hit=hit)))
    # #2873: a caught fish on that grate (its HasFish, BP_LundenRiverFishing) blocks the bird first (main.js grillChicken blocked)
    fishless = g.branch(g.op("Not_PreBool", A=names.grill_get(g, "HasFish", kettle)))
    lit = g.branch(names.grill_get(g, "On", kettle))
    free = g.branch(g.op("LessEqual_IntInt", A=names.grill_get(g, "Food", kettle), B=0))
    # #3157: a bird that is not raw laid on the grill (chickenPlaced, state not raw): the chosen chicken task starts over and
    # the hand takes it home as a new raw bird (failChickenCycle, renewForTask); else it lies on the grate as before
    raw = g.branch(g.op("Less_DoubleDouble", A=g.get("ChickenCook"), B=g.get("CookSeconds")))
    spot = g.node_of(me + ":GrillSpot", Grill=kettle)
    g.ret(Place=True, PlaceLocation=pp.out(spot, "Location"), PlaceRotation=pp.out(spot, "Rotation"))
    n = g.fork(raw, y + 450)
    n.run(me + ":DiscoverChicken")
    kept = n.branch(pp.out(n.run(me + ":FailChicken"), "Failed"))
    fresh(n, me)
    n.ret(Used=False, PutBack=True)
    n = n.fork(kept, y + 600)
    spot = n.node_of(me + ":GrillSpot", Grill=kettle)
    n.ret(Place=True, PlaceLocation=pp.out(spot, "Location"), PlaceRotation=pp.out(spot, "Rotation"))
    refuse(g.fork(lit, y + 150), "grillOff")
    refuse(g.fork(free, y + 300), "grillSausages")
    refuse(g.fork(fishless, y + 750), "grillFish")
    g.exec = done
    hob_class = names.hob.get_path_name()

    def at_pan(h):  # #2874: the pan standing on the hob, aimed at it or at the hob (src/main.js fry targets)
        return both(h, either(h, same(h, hit, names.hob_get(h, "PanBox")), same(h, hit, names.hob_get(h, "HobBox"))),
                    h.pure(hob_class + ":PanOnHob", target=h.get("Hob"), result="Yes"))

    # 2b. #2874: the chicken in the hand at the pan on the hob: too big for the pan (src/cookrules.js cookRefusal)
    k = g.branch(both(g, holding(g, g.get("Chicken")), at_pan(g)))
    g.run(me + ":DiscoverChicken")  # (#2888: chickenPanRefused)
    raw = g.branch(g.op("Less_DoubleDouble", A=g.get("ChickenCook"), B=g.get("CookSeconds")))
    refuse(g, "chickenPan")
    # #3157: refused while not raw: the chosen chicken task starts over, the hand takes the bird home raw (failChickenCycle)
    n = g.fork(raw, y + 300)
    n.run(me + ":Refuse", Text=n.get(text_var("chickenPan")))
    kept = n.branch(pp.out(n.run(me + ":FailChicken"), "Failed"))
    fresh(n, me)
    n.ret(Used=False, PutBack=True)
    n.fork(kept, y + 450).ret(Used=True)
    g = g.fork(k, y + 150)
    y += 300
    # The bag stays in hand. A bare oven refuses before the shared bag or either recipe changes.
    on_tray = either(g, at_tray(g, fish_box, g.get("FishOnTray")), fries_pick(g),
                     both(g, same(g, hit, g.get("ChickenBox")), g.get("ChickenOnTray")))
    try_tray = g.branch(both(g, holding(g, g.get("FriesBag")), either(g, on_tray, same(g, hit, g.get("CavityBox")))))
    no_tray = g.branch(on_tray)
    g.run(me + ":TrayPourFries")
    g.ret(Used=True)
    refuse(g.fork(no_tray, y + 100), "tray")
    g = g.fork(try_tray, y + 200)
    y += 300
    # 2. the chicken in the hand: onto the tray (Chicken.intoOven; vesselBusy('oven', 'chicken')), or the bare oven refused
    b = g.branch(holding(g, g.get("Chicken")))
    t = g.branch(either(g, at_tray(g, fish_box, g.get("FishOnTray")), fries_pick(g)))
    fries = g.branch(g.op("EqualEqual_IntInt", A=g.get("TrayFriesCount"), B=0))
    refuse_fries(g.fork(fries, y + 100))
    shut = g.branch(g.pure(me + ":TrayOpen", result="Yes"))
    busy = g.branch(g.op("Not_PreBool", A=g.get("FishOnTray")))
    g.set("LastSay", g.op("SelectString", A=g.get("TextCloseChicken"), B=g.get("TextTrayChicken"),
                          bPickA=g.pure(me + ":TrayInOven", result="Yes")))
    g.run(me + ":Say", Text=g.get("LastSay"))  # (life.say: what to do next, #2874)
    onto_tray(g, "ChickenRel", "ChickenRelRot")
    refuse(g.fork(busy, y + 150), "chickenBusy")
    refuse(g.fork(shut, y + 300), "open")
    n = g.fork(t, y + 450)
    bare = n.branch(same(n, hit, n.get("CavityBox")))
    refuse(n, "tray")
    n.fork(bare, y + 600).ret(Used=False)
    y += 800
    g = g.fork(b, y)
    # 3. the fish finger in the hand: a fried one stays out of its pack (FishPack target blockedText), else onto the tray
    #    (FishPack.ovenHeld, slot 0) or the bare oven refused
    c = g.branch(holding(g, fish))
    pack = g.branch(both(g, same(g, hit, names.hob_get(g, "PackBox")),
                         g.op("GreaterEqual_DoubleDouble", A=g.get("FishCook"), B=g.get("FishSeconds"))))
    refuse(g, "fried")
    g = g.fork(pack, y + 150)
    # 3b. #2874: at the pan on the hob: into its slot 0 (FishPack canFry: not with an egg in the pan); the hand lets it go there
    q = g.branch(at_pan(g))
    free = g.branch(g.op("Not_PreBool", A=either(g, g.op("EqualEqual_IntInt", A=names.hob_get(g, "EggState"), B=1),
                                                 g.get("SausageInPan"))))  # (#3156: not on a sausage either)
    frame = g.pure("Actor:GetTransform", target=names.hob_get(g, "Pan"))
    g.ret(Place=True, PlaceLocation=g.op("TransformLocation", T=frame, Location=g.get("FishPanRel")),
          PlaceRotation=g.op("ComposeRotators", A=g.get("FishPanRelRot"),
                             B=g.pure("Actor:K2_GetActorRotation", target=names.hob_get(g, "Pan"))))
    refuse(g.fork(free, y + 300), "panBusy")
    g = g.fork(q, y + 450)
    y += 600
    t = g.branch(either(g, at_tray(g, g.get("ChickenBox"), g.get("ChickenOnTray")), fries_pick(g)))
    fries = g.branch(g.op("EqualEqual_IntInt", A=g.get("TrayFriesCount"), B=0))
    refuse_fries(g.fork(fries, y + 150))
    shut = g.branch(g.pure(me + ":TrayOpen", result="Yes"))
    busy = g.branch(g.op("Not_PreBool", A=g.get("ChickenOnTray")))
    onto_tray(g, "FishRel", "FishRelRot")
    refuse(g.fork(busy, y + 300), "fishBusy")
    refuse(g.fork(shut, y + 450), "open")
    n = g.fork(t, y + 600)
    bare = n.branch(same(n, hit, n.get("CavityBox")))
    refuse(n, "tray")
    n.fork(bare, y + 750).ret(Used=False)
    y += 1000
    g = g.fork(c, y)
    # 4. an egg (raw or fried) at the tray or into the oven: the cooking rule says where eggs go (src/cookrules.js)
    d = g.branch(either(g, holding(g, names.hob_get(g, "RawEgg")), holding(g, names.hob_get(g, "Egg"))))
    e = g.branch(either(g, same(g, hit, g.get("TrayBox")), same(g, hit, g.get("CavityBox")), fries_pick(g)))
    refuse(g, "egg")
    g.fork(e, y + 150).ret(Used=False)
    g.fork(d, y + 300).ret(Used=False)


def eat(bp, me, names):
    """EatOven(Held) -> Used, Gone: a bite of the fish finger in the hand (FishFinger.use; the last bite eats it: back hidden
    in its pack, FishPack.eaten)."""
    g, p = pp.function(bp, "EatOven", [("Held", ACTOR)], [("Used", pp.BOOL), ("Gone", pp.BOOL), ("Bit", pp.BOOL)])
    other = g.branch(same(g, p["Held"], names.hob_get(g, "Fish")))
    g.set("FishBitten", g.op("Add_IntInt", A=g.get("FishBitten"), B=1))
    g = shared_mouth.send(g, "bite")  # #3224: src/fishfingers.js: sfx.mouth('bite')
    left = g.branch(g.op("GreaterEqual_IntInt", A=g.get("FishBitten"), B=g.get("FishBites")))
    # #2876: eaten in the hand counts `fish`, off the floor (the cat, build_indoor_cats.py) `catFish`
    in_hand = g.pure("KismetSystemLibrary:IsValid", Object=g.pure("Actor:GetAttachParentActor", target=p["Held"]))
    g.run(me + ":CountStat", Key=g.op("SelectString", A="fish", B="catFish", bPickA=in_hand), Amount=1)
    g.set("FishBitten", 0)
    g.set("FishCook", 0)
    g.set("FishOnTray", False)
    g.set("FishInFryer", False)
    g.set("FishOut", False, names.hob.get_path_name(), g.get("Hob"))
    g.set("FishEaten", True)  # #2341: told to the room as used up (fish_share ShareUsed)
    g.run(pp.class_path(HOB) + ":SaveHob", target=g.get("Hob"))
    g.run(me + ":SaveOven")
    g.ret(Used=True, Gone=True)
    r = g.fork(left, 500)
    r.run(me + ":SaveOven")
    r.ret(Used=True, Bit=True)
    h = g.fork(other, 800)
    bunch = h.pure("KismetArrayLibrary:Array_Find", TargetArray=h.get("FriesBunches"), ItemToFind=p["Held"])
    unrelated = h.branch(h.op("GreaterEqual_IntInt", A=bunch, B=0))
    h = shared_mouth.send(h, "bite")  # #3224: src/fries.js: sfx.mouth('bite')
    eaten = h.run(me + ":EatFries", Slot=bunch)
    h.ret(Used=True, Gone=pp.out(eaten, "Gone"), Bit=True)
    h.fork(unrelated, 1100).ret(Used=False)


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
    g, _ = pp.function(bp, "RestoreOven")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    for name, kind in STATE.items():
        found = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(name))
        g.set(name, from_save(g, pp.out(found, "Value"), kind))
    for name, (saved_as, kind) in fryer_fries.SERVINGS.items():  # #2341: a serving per slot
        for slot in range(fryer_fries.SLOTS):
            found = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(fryer_fries.saved_key(saved_as, slot)))
            fryer_fries.array_set(g, name, slot, from_save(g, pp.out(found, "Value"), kind))
    g.set("OvenLoaded", True)

    g, _ = pp.function(bp, "SaveOven")
    g.branch(g.get("OvenLoaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(KL + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    row = g.get("KitchenValues", SAVE, saved)
    for name, kind in STATE.items():
        g.run(MAP + "Map_Add", TargetMap=row, Key=key(name), Value=to_save(g, g.get(name), kind))
    for name, (saved_as, kind) in fryer_fries.SERVINGS.items():
        for slot in range(fryer_fries.SLOTS):
            g.run(MAP + "Map_Add", TargetMap=row, Key=key(fryer_fries.saved_key(saved_as, slot)),
                  Value=to_save(g, g.item(g.get(name), slot), kind))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    g, _ = pp.function(bp, "CheckpointOven")
    elapsed = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=elapsed, B=g.get("NextSave")))
    g.set("NextSave", g.op("Add_DoubleDouble", A=elapsed, B=1))
    g.run(me + ":SaveOven")


def build_blueprint():
    names = Names()
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("build_grill.py"),  # (#2873: reads its variables)
               Path(__file__).with_name("say_hud.py"), Path(grill_food_effects.__file__),  # (#2873: smoke and sizzle)
               Path(__file__).with_name("build_stats.py"), Path(oven_airfryer.__file__), Path(fryer_fries.__file__),
               Path(fryer_audio.__file__), Path(fryer_vent.__file__), Path(oven_hood.__file__), Path(fish_share.__file__))
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)
    signature = hashlib.sha256(code).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if bp and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature, "oven"):  # #3198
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
    wanted = variables(names)
    wanted.update({"FindAt": pp.REAL, "FindHobAt": pp.REAL, "FindGrillsAt": pp.REAL})  # #3318: next retries
    pp.variables(bp, wanted)
    have = {str(n) for n in pp.BP.list_member_variable_names(bp)}
    for name in fryer_fries.RETIRED:  # #2341: the single serving's variables
        if name in have and hasattr(pp.BP, "remove_member_variable"):
            pp.BP.remove_member_variable(bp, name)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    find_fixtures(bp, names)
    say_hud.build(bp)  # (#2874: before Refuse and UseOven call it)
    count_function(bp)  # #3129: CountStat(Key, Amount), the burnt fish finger's bump('burnt')
    penalize_function(bp)  # #3129: PenalizeScore(Key), main.js penalize('burnt')
    helpers(bp, me)
    task_hooks(bp)
    save_functions(bp, me)
    restart_hooks(bp, me)
    paint(bp, me)
    shared = SimpleNamespace(join=join, both=both, either=either, same=same, burn_check=burn_check, ON_TRAY=ON_TRAY)
    oven_hood.build(bp, me, names, shared)
    oven_airfryer.build(bp, me, names, shared)
    tick(bp, me, names)
    refresh(bp, me, names)
    use(bp, me, names)
    eat(bp, me, names)
    fish_share.build(bp, me, names)  # #2341 (after the fries' share functions, which it calls)
    fish_share.take_over(bp, me, names)  # #2341: E takes another player's finger lying somewhere over
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":RestoreOven")
    g.run(me + ":RestoreHood")  # #3381
    # Set the serving's original pick state before the hand may restore it to the camera or a pocket.
    box, slot, _ = g.loop(g.get("FriesBunchBoxes"))
    g.run("Actor:SetActorEnableCollision", target=box,
          bNewActorEnableCollision=g.op("Greater_IntInt", A=g.item(g.get("FriesServings"), slot), B=0))
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickOven", Delta=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "Add Event|Event EndPlay", "ReceiveEndPlay", 1000)
    g.run(me + ":SaveOven")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def linear(hex_, scale=1.0):
    """An sRGB hex colour as the linear colour a glTF BaseColorFactor holds."""
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return u.LinearColor(*(scale * channel(int(hex_.lstrip("#")[i:i + 2], 16)) for i in (0, 2, 4)), 1.0)


LAMP_RECIPE = 2  # raise it when lamp_material makes something else of the same colour and intensity


def lamp_material(colour, intensity):
    """The lit lamp: unlit, glowing in the web's emissive colour (emissiveIntensity) at the locked exposure (#3097)."""
    path = f"{FOLDER}/M_LundenOvenLamp"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    # #3198: stamped with what it is made of, not with the oven's scripts, so an oven change does not write it again
    signature = hashlib.sha256(json.dumps([LAMP_RECIPE, colour, intensity]).encode()).hexdigest()
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        have = assets.get_metadata_tag(material, STAMP)
        if have == signature or tracked_assets.keep_committed(path, have, signature, "oven lamp"):
            return material
    else:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenOvenLamp", FOLDER, u.Material, u.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("Could not make " + path)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    node = edit.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionConstant3Vector):
        node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -350, -300)
    node.set_editor_property("constant", linear(colour, river_material.display_gain() * intensity))
    if not edit.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the oven lamp colour")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, STAMP, signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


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
    oven = actors.spawn_actor_from_class(cls, u.Vector(*spec["home"]))
    oven.set_actor_label("L1007 oven")
    oven.tags = [u.Name("lunden:oven")]
    cavity = spec["cavity"]
    cavity_box = visibility_pick(actors, oven, "Oven cavity", "oven:cavity", cavity["centre"], [max(1.0, h) for h in cavity["halfCm"]])
    cavity_box.set_actor_enable_collision(False)
    lamp_row = spec["lamp"]
    lamp = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*lamp_row["centre"]))
    lamp.set_actor_label("Oven lamp")
    mesh = lamp.static_mesh_component
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))  # 100 cm
    mesh.set_material(0, lamp_material(lamp_row["colour"], lamp_row["intensity"]))
    mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    mesh.set_editor_property("cast_shadow", False)
    lamp.set_actor_scale3d(u.Vector(*[(2 * h + 0.2) / 100 for h in lamp_row["halfCm"]]))  # just over the dark lamp housing
    lamp.set_actor_hidden_in_game(True)
    attach(lamp, oven)
    # #2873: the chicken's smoke (grill_food_effects.py), unattached: the tick moves it to the bird
    smoke = effect_place(actors, grill_food_effects.build_assets(), "Chicken smoke", u.Vector(*spec["home"]), None, lambda *_: None)
    c, f = spec["chicken"], spec["fish"]
    values = {
        "CavityBox": cavity_box, "Lamp": lamp, "ChickenSmoke": smoke,
        "SmokeSeconds": grill_food_effects.spec()["smoke"]["seconds"],
        "DoorTag": u.Name("interact:" + spec["door"]), "TrayTag": u.Name("carry:" + spec["tray"]),
        "ChickenTag": u.Name("carry:" + c["id"]), "ChickenItem": u.Name(c["id"]), "TrayHome": u.Vector(*spec["home"]),
        "ChickenRel": u.Vector(*c["onTray"]["location"]), "ChickenRelRot": rotator(c["onTray"]["axes"]),
        "FishRel": u.Vector(*f["onTray"]["location"]), "FishRelRot": rotator(f["onTray"]["axes"]),
        "FishPanRel": u.Vector(*f["inPan"]["location"]), "FishPanRelRot": rotator(f["inPan"]["axes"]),
        "FishPanRate": float(f["panRate"]),
        "CookSeconds": float(c["cookSeconds"]), "BurnSeconds": float(c["burnSeconds"]), "Darken": float(c["darken"]),
        "ChickenRate": float(c["rate"]), "GrillRate": float(c["grillRate"]), "FishRate": float(f["rate"]), "FishSeconds": float(f["seconds"]),
        "FishBurnAt": float(f["burnAt"]), "FishBurnt": float(f["burnt"]), "FishBites": int(f["bites"]),
        "SkinKeys": ["_" + s["raw"] + "_" for s in c["skins"]], "SkinRawColours": [linear(s["raw"]) for s in c["skins"]],
        "SkinCookedColours": [linear(s["cooked"]) for s in c["skins"]], "PlateKey": "_" + c["plate"] + "_",
        "White": u.LinearColor(1, 1, 1, 1), "Golden": linear(f["golden"]), "Dark": linear(f["dark"]),
        "DoorSeconds": float(spec["doorSeconds"]),
        **{text_var(t): {**LOCAL_TEXTS, **spec["texts"]}[t] for t in TEXTS}, "TextChickenRetry": spec["chickenRetry"],
        **oven_airfryer.place(actors, oven, spec["airFryer"], linear, rotator),
        **(fryer := fryer_audio.build(PROJECT)),
        **oven_hood.place(actors, oven, spec["hood"], spec["smokeAlarm"], fryer["FryerFanSound"], PROJECT),
        **fryer_fries.place_tray(actors, u.Vector(*spec["home"]), spec["fries"], spec["airFryer"]["fries"]["heap"], rotator),
        **fish_share.place(actors, u.Vector(*spec["home"]), spec["fishMesh"]),  # #2341
    }
    for name, value in values.items():
        oven.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    interaction = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]
    spec = dict(interaction["oven"])
    spec["airFryer"] = interaction["airFryer"]
    spec["hood"], spec["smokeAlarm"] = interaction["hood"], interaction["smokeAlarm"]  # #2341
    # #2341: the room's fish fingers wear the hob's fish finger mesh (build_hob.py, imported with its zone)
    hob = interaction["hob"]
    spec["fishMesh"] = f"/Game/Lunden/Generated/{hob['zone']}/StaticMeshes/{hob['fish']['parts'][0]}"
    door = next((row for row in interaction["storage"] if row["id"] == spec["door"]), None)
    if not door:
        raise RuntimeError("measurements.json has no storage row for the oven's door " + spec["door"])
    spec["doorSeconds"] = door["seconds"]
    # #3157: the chicken task's restart line (src/tasks.js failChickenCycle, through tasks-contract.json)
    spec["chickenRetry"] = json.loads((Path(__file__).resolve().parents[1] / "tasks-contract.json").read_text(encoding="utf-8"))["chicken"]["retry"]
    cls = build_blueprint()
    level = PROJECT / "Content/Lunden/Generated/Kitchen/Level_l1007_oven.umap"
    stamp = level.with_name("build-stamp-oven.json")
    signature = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP)
    inputs = {"blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_OVEN_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_OVEN_BUILD_OK (unchanged)")
            return
    build_level(cls, spec, signature)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_OVEN_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
