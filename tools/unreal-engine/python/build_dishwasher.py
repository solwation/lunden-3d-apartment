"""Build L1007's dishwasher programme (#2892, part of #2651): the web's src/dishwasher.js DishProgramme with real dishes.

    run-python.ps1 tools/unreal-engine/python/build_dishwasher.py [<measurements.json>] [--force | --check]

measurements.json interaction.dishwasher (export-dishwasher.js) carries the door's and the racks' storage ids (the door
folds down with E and does not fold up over a rack that is out; a rack rolls out with E once the door is down: storage rows
of build_interaction.py), the racks' stores (interaction.carry.stores: their slots ride with their rack), the programme's
seconds, the panel on the door's top band, the LED, the red spot on the floor, the types the racks take and the web's texts.
This builder makes Generated/Dishwasher/Level_l1007_dishwasher with one BP_LundenDishwasher actor that owns the rules of
DishProgramme for the active local player:
  UseDishwasher(Hit, Held, HasHeld, Slot) -> Used
      called by BPC_LundenHand.TryUse after the laundry (dishwasher_hand.py). E on the panel starts the programme (refused
      without power, with the door open, an empty machine or only clean things in it) or, while it runs or is paused, shows
      its status (the time left). A thing in the hand aimed at a rack's slot while the programme runs or is paused is refused
      ("Diskmaskinen är igång – vänta tills den är klar"), and anything but cutlery at the cutlery tray.
  TickDishwasher(Delta)
      a running programme pauses while the door is open (or still swinging) and goes on when it is shut; it stands still in a
      power cut (MPC PowerAvailable) and goes on with the time left; at 0 only the things that were in the racks at the start
      and still are become clean (BPC_LundenDishes.Commit), and when something got clean the task goal
      resetKitchen.dishes is completed (the web's 'dishwasher' event).
  State   phase (0 idle, 1 running, 2 paused, 3 done), time left and the things it started with (a bit per washable thing),
      in the active player's KitchenValues as l1007.dishwasher.<phase|left|ids>. Written at every change and every SAVE_EVERY
      s while it runs; Återställ hemmet clears KitchenValues, so the machine is idle again. Where the dishes lie is the
      hand's save (the racks' riding slots); their cleanliness is BPC_LundenDishes'.
  Looks   the LED on the door (dark in a power cut, red running, orange paused, green done, dim idle) and the red spot on the
      floor in front while it runs with power (the web's "time on floor").
  Sounds  (#2892, dishwasher_audio.py) sfx.dishwasher's hum while it runs with power, sfx.click at the start and sfx.pling
      with "Disken är klar" on the badge line when it is done, at the panel. Refusals show on the badge line (#2874).
  CleanUp(Everything)
      #2892: the chat's cleaning codes (src/cheatclean.js cleanHome: dishProg.cancel(), both codes; shared_commands.py
      CLEANERS): a running or paused programme stops, nothing washed, idle and saved; a finished one stays done.
Deviations: coffee cups are washed by hand; no F to stop it (Unreal has no F
furniture toggle; the cleaning codes are its other way to stop it); #2876: a finished programme counts `dishwasher` in the
statistics. Build after build_save.py and build_dishes.py, before build_hand.py.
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
from build_pilot_doors import DOOR, attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_stats import count_function  # noqa: E402  #2876
import versioned_guard  # noqa: E402  #3273
import dishwasher_audio  # noqa: E402  #2892
from dishwasher_audio import HUM_FADE_IN, HUM_FADE_OUT  # noqa: E402

PATH = "/Game/Lunden/Dishwasher/BP_LundenDishwasher"
LEVEL = "/Game/Lunden/Generated/Dishwasher/Level_l1007_dishwasher"
FOLDER = "/Game/Lunden/Dishwasher"
STAMP = "Lunden.SpecHash"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
PROFILE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
DRINKS = pp.class_path("/Game/Lunden/Kitchen/BP_LundenDrinks")  # #2341
FILLED_TEXT = "Häll ut det som är i koppen först"
DATA = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
DISHES = "/Game/Lunden/Dishes/BPC_LundenDishes"
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")
INTERACTION = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
SAVE_MAP = "KitchenValues"
KEY = "l1007.dishwasher."
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COLOUR = pp.BP.get_struct_type(u.LinearColor.static_struct())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
PROUD = 1.0  # cm: the panel's pick box stands out of the door's use box (as the laundry panel's, *guess*)
SAVE_EVERY = 3.0  # s: how often a running programme's time left is written (the web saves on every change; *guess*, as the laundry)
KINDS = {"lower": 1, "upper": 2, "tray": 3}  # the hand's slot → rack kind (0: not the dishwasher)
GOAL = ("resetKitchen", "dishes")  # src/tasks.js: the 'dishwasher' event with something washed
VARIABLES = {
    "ItemTags": pp.array(pp.NAME), "CarryTags": pp.array(pp.NAME), "Things": pp.array(ACTOR), "ItemKinds": pp.array(pp.INT),
    "DoorTag": pp.NAME, "Door": ACTOR, "RackTags": pp.array(pp.NAME), "Racks": pp.array(ACTOR), "DoorSeconds": pp.REAL,
    "ShutFor": pp.REAL, "DoorPose": pp.BP.get_struct_type(u.Transform.static_struct()), "Phase": pp.INT, "Left": pp.REAL, "Ids": pp.INT, "Seconds": pp.REAL,
    "Panel": ACTOR, "Led": ACTOR, "Spot": ACTOR, "LedLook": MID, "SlotKinds": pp.array(pp.INT),
    "ColourOff": COLOUR, "ColourRunning": COLOUR, "ColourPaused": COLOUR, "ColourDone": COLOUR, "ColourIdle": COLOUR,
    "TextPower": pp.STRING, "TextShut": pp.STRING, "TextClean": pp.STRING, "TextEmpty": pp.STRING, "TextBusy": pp.STRING,
    "TextDone": pp.STRING, "TextRunning": pp.STRING, "TextPaused": pp.STRING, "TextLeft": pp.STRING, "TextTray": pp.STRING,
    "Profile": pp.STRING, "Ready": pp.BOOL, "LastRefusal": pp.STRING, "Said": pp.STRING, "Shown": pp.STRING,
    "SaveClock": pp.REAL, "Count": pp.INT, "Dirty": pp.INT, "Mask": pp.INT, "Found": pp.INT, "Washed": pp.INT,
    "LastWashed": pp.INT, "Runs": pp.INT,
    # #2892: sfx.dishwasher (Hum, the playing loop in HumPlaying), sfx.pling when done, sfx.click at the start
    "HumSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()),
    "PlingSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()),
    "ClickSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()),
    "HumPlaying": pp.BP.get_object_reference_type(u.AudioComponent.static_class()), "Humming": pp.BOOL, "Plings": pp.INT,
}
FUNCTIONS = ("SayDone", "CountStat", "FindFixtures", "Powered", "DoorOpen", "Busy", "Bit", "DishLevel", "Wash", "Inside", "Scan", "Refuse",
             "StartReason", "Key", "Commit", "ApplyLooks", "Restore", "Start", "Goal", "Finish", "Display", "TickDishwasher",
             "ThingIndex", "UseDishwasher", "CleanUp")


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
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    return g.item(found, 0)


def bit_of(g, i):
    return g.op("Round", A=g.op("MultiplyMultiply_FloatFloat", Base=2.0, Exp=g.op("Conv_IntToDouble", InInt=i)))


def cat(g, *parts):
    text = parts[0]
    for part in parts[1:]:
        text = g.pure(S + "Concat_StrStr", A=text, B=part)
    return text


def dishes_of(g, dishes):
    """The player's BPC_LundenDishes (in the chain); returns (typed pin, exec pin taken when there is none)."""
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    comp = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=dishes.get_path_name())
    none = g.branch(valid(g, comp))
    typed = g.cast(comp, ["CastToActorComponent"], u.ActorComponent.static_class(), dishes)
    return typed, none


def fixtures(bp, me):
    # FindFixtures(): the door, the racks and the washable things (the parent of each carry box); the panel and the LED
    # ride with the door from now on. They were placed on the shut door; BP_LundenHomeKeep (#2840) may already have posed
    # the door down after a restart, so the door is put to its shut pose for the attachment and back (#2892: else they
    # kept their shut-door place on the open door and landed under the counter once it was shut).
    g, _ = pp.function(bp, "FindFixtures")
    g.set("Door", first_tagged(g, g.get("DoorTag")))
    door_cls = u.load_class(None, DOOR)
    nodoor = g.branch(valid(g, g.get("Door")))
    typed = g.cast(g.get("Door"), ["CastToActor"], u.Actor.static_class(), door_cls)
    root = g.pure("Actor:K2_GetRootComponent", target=typed)
    g.set("DoorPose", g.pure("SceneComponent:GetRelativeTransform", target=root))
    g.run("SceneComponent:K2_SetRelativeLocationAndRotation", target=root,
          NewLocation=g.get("ClosedLocation", door_cls.get_path_name(), typed),
          NewRotation=g.get("ClosedRotation", door_cls.get_path_name(), typed), bSweep=False, bTeleport=True)
    for part in ("Panel", "Led"):
        g.run("Actor:K2_AttachToActor", target=g.get(part), ParentActor=g.get("Door"), LocationRule="KeepWorld",
              RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("SceneComponent:K2_SetRelativeTransform", target=root, NewTransform=g.get("DoorPose"), bSweep=False, bTeleport=True)
    join(g, g.exec, nodoor)
    tag, k, done = g.loop(g.get("RackTags"))
    put(g, "Racks", k, first_tagged(g, tag))
    g = g.fork(done, 300)
    _, i, done = g.loop(g.get("ItemTags"))
    put(g, "Things", i, g.pure("Actor:GetAttachParentActor", target=first_tagged(g, g.item(g.get("CarryTags"), i))))
    g = g.fork(done, 600)
    mesh = g.pure("Actor:GetComponentByClass", target=g.get("Led"), ComponentClass="/Script/Engine.StaticMeshComponent")
    typed = g.cast(mesh, ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    g.set("LedLook", g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=typed, ElementIndex=0))


def helpers(bp, me, dishes):
    g, _ = pp.function(bp, "Powered", [], [("Yes", pp.BOOL)], pure=True)
    power = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    g.ret(Yes=g.op("Greater_DoubleDouble", A=power, B=0.5))

    # DoorOpen(): the door is open or still swinging (the web's door.isOpen, and door.t === 0 before it goes on)
    door_cls = u.load_class(None, DOOR)
    g, _ = pp.function(bp, "DoorOpen", [], [("Yes", pp.BOOL)])
    missing = g.branch(valid(g, g.get("Door")))
    typed = g.cast(g.get("Door"), ["CastToActor"], u.Actor.static_class(), door_cls)
    swinging = g.op("Less_DoubleDouble", A=g.get("ShutFor"), B=g.get("DoorSeconds"))
    g.ret(Yes=g.op("BooleanOR", A=g.get("TargetOpen", door_cls.get_path_name(), typed), B=swinging))
    g.fork(missing, 300).ret(Yes=False)

    g, _ = pp.function(bp, "Busy", [], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=g.op("InRange_IntInt", Value=g.get("Phase"), Min=1, Max=2, InclusiveMin=True, InclusiveMax=True))

    g, p = pp.function(bp, "Bit", [("Mask", pp.INT), ("I", pp.INT)], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=g.op("NotEqual_IntInt", A=g.op("And_IntInt", A=p["Mask"], B=bit_of(g, p["I"])), B=0))

    # DishLevel(I) -> Level: the thing's cleanliness in BPC_LundenDishes (0 clean, 1 used, 2 dirty; unknown = clean)
    g, p = pp.function(bp, "DishLevel", [("I", pp.INT)], [("Level", pp.INT)])
    typed, none = dishes_of(g, dishes)
    path = pp.class_path(DISHES)
    found = pp.out(g.run(path + ":Find", target=typed, Thing=g.item(g.get("Things"), p["I"])), "Index")
    g.set("Found", found)
    unknown = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    g.ret(Level=g.item(g.get("Levels", path, typed), g.get("Found")))
    n = g.fork(none, 300)
    join(n, n.exec, unknown)
    n.ret(Level=0)

    # Wash(I): the thing is clean now (BPC_LundenDishes.Commit saves it and updates its look)
    g, p = pp.function(bp, "Wash", [("I", pp.INT)])
    typed, _ = dishes_of(g, dishes)
    g.set("Found", pp.out(g.run(path + ":Find", target=typed, Thing=g.item(g.get("Things"), p["I"])), "Index"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    g.run(path + ":Commit", target=typed, Index=g.get("Found"), Level=0)

    # Inside(I): the thing rides in one of the racks (the hand attaches a thing in a riding slot to its rack)
    g, p = pp.function(bp, "Inside", [("I", pp.INT)], [("Yes", pp.BOOL)])
    thing = g.item(g.get("Things"), p["I"])
    no = g.branch(valid(g, thing))
    g.ret(Yes=g.pure(A + "Array_Contains", TargetArray=g.get("Racks"), ItemToFind=g.pure("Actor:GetAttachParentActor", target=thing)))
    g.fork(no, 300).ret(Yes=False)

    # Scan(): Count, Dirty (used or dirty ones) and Mask (a bit per thing) of what is in the racks (DishProgramme.inside)
    g, _ = pp.function(bp, "Scan")
    g.set("Count", 0)
    g.set("Dirty", 0)
    g.set("Mask", 0)
    _, i, _ = g.loop(g.get("ItemTags"))
    g.branch(g.pure(me + ":Inside", result="Yes", I=i))
    g.set("Count", g.op("Add_IntInt", A=g.get("Count"), B=1))
    g.set("Mask", g.op("Or_IntInt", A=g.get("Mask"), B=bit_of(g, i)))
    level = g.pure(me + ":DishLevel", result="Level", I=i)
    g.set("Dirty", g.op("Add_IntInt", A=g.get("Dirty"), B=g.op("SelectInt", A=1, B=0, bPickA=g.op("Greater_IntInt", A=level, B=0))))

    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # #2874: on the badge line, as the web's life.say

    # StartReason() -> Text: the dwStart action's check ('' = it may start)
    g, _ = pp.function(bp, "StartReason", [], [("Text", pp.STRING)])
    lit = g.branch(g.pure(me + ":Powered", result="Yes"))
    shut = g.branch(g.op("Not_PreBool", A=g.pure(me + ":DoorOpen", result="Yes")))
    g.run(me + ":Scan")
    dirty = g.branch(g.op("Greater_IntInt", A=g.get("Dirty"), B=0))
    g.ret(Text="")
    g.fork(dirty, 400).ret(Text=g.op("SelectString", A=g.get("TextClean"), B=g.get("TextEmpty"),
                                      bPickA=g.op("Greater_IntInt", A=g.get("Count"), B=0)))
    g.fork(shut, 600).ret(Text=g.get("TextShut"))
    g.fork(lit, 800).ret(Text=g.get("TextPower"))

    # ThingIndex(Thing) -> Index (-1: not one of the washable things)
    g, p = pp.function(bp, "ThingIndex", [("Thing", ACTOR)], [("Index", pp.INT)])
    g.set("Found", -1)
    thing, i, done = g.loop(g.get("Things"))
    g.branch(both(g, valid(g, p["Thing"]), g.op("EqualEqual_ObjectObject", A=thing, B=p["Thing"])))
    g.set("Found", i)
    g = g.fork(done, 300)
    g.ret(Index=g.get("Found"))


def saving(bp, me):
    g, p = pp.function(bp, "Key", [("Name", pp.STRING)], [("Key", pp.STRING)], pure=True)
    g.ret(Key=g.pure(S + "Concat_StrStr", A=KEY, B=p["Name"]))

    def key(h, what):
        return h.pure(me + ":Key", result="Key", Name=what)

    # Commit(): read the profile right before writing, so its other keys (dishes, laundry, coffee …) survive
    g, _ = pp.function(bp, "Commit")
    g.branch(g.get("Ready"))
    saved = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", DATA, saved), B=g.get("Profile")))
    values = g.get(SAVE_MAP, DATA, saved)
    g.run(MAP + "Map_Add", TargetMap=values, Key=key(g, "phase"), Value=g.op("Conv_IntToDouble", InInt=g.get("Phase")))
    g.run(MAP + "Map_Add", TargetMap=values, Key=key(g, "left"), Value=g.get("Left"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=key(g, "ids"), Value=g.op("Conv_IntToDouble", InInt=g.get("Ids")))
    g.run(PROFILE + ":WriteSave", Save=saved)
    g.set("SaveClock", 0.0)

    # ApplyLooks(): DishProgramme.sounds: the LED's colour and the spot on the floor while it runs with power
    g, _ = pp.function(bp, "ApplyLooks")
    powered = g.pure(me + ":Powered", result="Yes")
    phase = g.get("Phase")
    on = both(g, g.op("EqualEqual_IntInt", A=phase, B=1), powered)
    colour = g.op("SelectColor", A=g.get("ColourDone"), B=g.get("ColourIdle"), bPickA=g.op("EqualEqual_IntInt", A=phase, B=3))
    colour = g.op("SelectColor", A=g.get("ColourPaused"), B=colour, bPickA=g.op("EqualEqual_IntInt", A=phase, B=2))
    colour = g.op("SelectColor", A=g.get("ColourRunning"), B=colour, bPickA=on)
    colour = g.op("SelectColor", A=colour, B=g.get("ColourOff"), bPickA=powered)
    skip = g.branch(valid(g, g.get("LedLook")))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("LedLook"), ParameterName="Colour", Value=colour)
    join(g, g.exec, skip)
    g.run("Actor:SetActorHiddenInGame", target=g.get("Spot"), bNewHidden=g.op("Not_PreBool", A=on))
    # #2892: DishProgramme.sounds: the hum plays while it runs with power (faded out over 0.5 s when it stops)
    # (Humming is the state; HumPlaying the sound, None without an audio device, as in the tests' -nosound)
    quiet = g.branch(both(g, on, g.op("Not_PreBool", A=g.get("Humming"))))
    g.set("Humming", True)
    spawned = g.node_of("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("HumSound"),
                        Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Panel")), bAutoDestroy=False)
    g.set("HumPlaying", pp.out(spawned, "ReturnValue"))
    g.branch(valid(g, g.get("HumPlaying")))
    g.run("AudioComponent:FadeIn", target=g.get("HumPlaying"), FadeInDuration=HUM_FADE_IN, FadeVolumeLevel=1.0)
    stop = g.fork(quiet, 500)
    stop.branch(both(stop, stop.op("Not_PreBool", A=on), stop.get("Humming")))
    stop.set("Humming", False)
    stop.branch(valid(stop, stop.get("HumPlaying")))
    stop.run("AudioComponent:FadeOut", target=stop.get("HumPlaying"), FadeOutDuration=HUM_FADE_OUT, FadeVolumeLevel=0.0)
    stop.set("HumPlaying", None)

    # Restore(): the active player's programme once the kitchen is loaded (a looping timer until then)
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
    g.set("Phase", g.op("Clamp", Value=g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=key(g, "phase")), "Value")), Min=0, Max=3))
    left = pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=key(g, "left")), "Value")
    busy = g.pure(me + ":Busy", result="Yes")
    # DishProgramme.load: a busy programme keeps its time (at least 0.01 s, at most its length); else none
    g.set("Left", g.op("SelectFloat", A=g.op("FClamp", Value=left, Min=0.01, Max=g.get("Seconds")), B=0.0, bPickA=busy))
    ids = g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=key(g, "ids")), "Value"))
    g.set("Ids", g.op("SelectInt", A=ids, B=0, bPickA=g.pure(me + ":Busy", result="Yes")))
    g.set("Ready", True)
    g.run(me + ":ApplyLooks")


def programme(bp, me):
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump
    # SayDone(): DishProgramme.finish's say('Disken är klar') on the badge line (#2892; a function of its own: say_hud stops
    # its chain without a controller)
    g, _ = pp.function(bp, "SayDone")
    say_hud.notice(g, g.get("TextDone"))
    # Start(): only what is in the racks now is washed at the end (DishProgramme.start: ids)
    g, _ = pp.function(bp, "Start")
    g.run(me + ":Scan")
    g.set("Ids", g.get("Mask"))
    g.set("Left", g.get("Seconds"))
    g.set("Phase", 1)
    g.set("Runs", g.op("Add_IntInt", A=g.get("Runs"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClickSound"),  # #2892: DishProgramme.start's sfx.click
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Panel")))
    g.run(me + ":Commit")
    g.run(me + ":ApplyLooks")

    # Goal(): the web's 'dishwasher' event with something washed completes resetKitchen.dishes (src/tasks.js)
    g, _ = pp.function(bp, "Goal")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure("Pawn:GetController", target=pawn), ComponentClass=TASKS)
    g.branch(valid(g, tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    g.run(TASKS + ":CompleteGoal", target=typed, Task=GOAL[0], Goal=GOAL[1])

    # Finish(): DishProgramme.finish
    g, _ = pp.function(bp, "Finish")
    g.set("LastWashed", 0)
    _, i, done = g.loop(g.get("ItemTags"))
    g.branch(g.pure(me + ":Bit", result="Yes", Mask=g.get("Ids"), I=i))
    g.branch(g.pure(me + ":Inside", result="Yes", I=i))
    level = g.pure(me + ":DishLevel", result="Level", I=i)
    g.branch(g.op("Greater_IntInt", A=level, B=0))
    g.run(me + ":Wash", I=i)
    g.set("LastWashed", g.op("Add_IntInt", A=g.get("LastWashed"), B=1))
    g = g.fork(done, 600)
    g.set("Washed", g.op("Add_IntInt", A=g.get("Washed"), B=g.get("LastWashed")))
    g.set("Phase", 3)
    g.set("Left", 0.0)
    g.set("Ids", 0)
    g.set("Said", g.get("TextDone"))
    g.run(K + "PrintString", InString=g.get("Said"), bPrintToScreen=False, bPrintToLog=True)
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("PlingSound"),  # #2892: sfx.pling(where, 0.8)
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Panel")))
    g.set("Plings", g.op("Add_IntInt", A=g.get("Plings"), B=1))
    g.run(me + ":SayDone")
    g.run(me + ":CountStat", Key="dishwasher", Amount=1)  # DishProgramme.finish: life.bump('dishwasher', 1) (#2876)
    g.run(me + ":Commit")
    g.run(me + ":ApplyLooks")
    g.branch(g.op("Greater_IntInt", A=g.get("LastWashed"), B=0))
    g.run(me + ":Goal")

    # CleanUp(Everything): #2892, src/cheatclean.js cleanHome's dishProg.cancel() (both cleaning codes): a running or paused
    # programme stops, nothing washed (DishProgramme.cancel: idle, no time, no ids), saved; the hum and the spot go with
    # ApplyLooks. A finished programme stays done.
    g, _ = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(both(g, g.get("Ready"), g.pure(me + ":Busy", result="Yes")))
    g.set("Phase", 0)
    g.set("Left", 0.0)
    g.set("Ids", 0)
    g.run(me + ":Commit")
    g.run(me + ":ApplyLooks")

    # Display(): the dwStatus text ("Diskar – 0:42 kvar", "Pausad – stäng luckan (0:42 kvar)", "Strömmen är borta – 0:42 kvar")
    g, _ = pp.function(bp, "Display")
    secs = g.op("FCeil", A=g.op("FMax", A=0.0, B=g.get("Left")))
    sec = g.op("Percent_IntInt", A=secs, B=60)
    two = g.op("SelectString", A=cat(g, "0", g.pure(S + "Conv_IntToString", InInt=sec)), B=g.pure(S + "Conv_IntToString", InInt=sec),
               bPickA=g.op("Less_IntInt", A=sec, B=10))
    mmss = cat(g, g.pure(S + "Conv_IntToString", InInt=g.op("Divide_IntInt", A=secs, B=60)), ":", two)
    tail = cat(g, mmss, " ", g.get("TextLeft"))
    running = cat(g, g.get("TextRunning"), " – ", tail)
    paused = cat(g, g.get("TextPaused"), " (", tail, ")")
    dark = cat(g, g.get("TextPower"), " – ", tail)
    text = g.op("SelectString", A=paused, B=running, bPickA=g.op("EqualEqual_IntInt", A=g.get("Phase"), B=2))
    g.set("Shown", g.op("SelectString", A=text, B=dark, bPickA=g.pure(me + ":Powered", result="Yes")))

    # TickDishwasher(Delta): DishProgramme.update (pause on an open door, stand still in a power cut, finish at 0)
    g, p = pp.function(bp, "TickDishwasher", [("Delta", pp.REAL)])
    g.branch(g.get("Ready"))
    door_cls = u.load_class(None, DOOR)
    nodoor = g.branch(valid(g, g.get("Door")))
    typed = g.cast(g.get("Door"), ["CastToActor"], u.Actor.static_class(), door_cls)
    opened = g.get("TargetOpen", door_cls.get_path_name(), typed)
    g.set("ShutFor", g.op("SelectFloat", A=0.0, B=g.op("Add_DoubleDouble", A=g.get("ShutFor"), B=p["Delta"]), bPickA=opened))
    join(g, g.exec, nodoor)
    is_open = g.pure(me + ":DoorOpen", result="Yes")
    a = g.branch(both(g, g.op("EqualEqual_IntInt", A=g.get("Phase"), B=1), is_open))
    g.set("Phase", 2)
    g.run(me + ":Commit")
    after_a = g.exec
    b = g.fork(a, 300)
    resume = b.branch(both(b, b.op("EqualEqual_IntInt", A=b.get("Phase"), B=2), b.op("Not_PreBool", A=b.pure(me + ":DoorOpen", result="Yes"))))
    b.set("Phase", 1)
    b.run(me + ":Commit")
    join(g, after_a, b.exec, resume)
    live = g.branch(both(g, g.op("EqualEqual_IntInt", A=g.get("Phase"), B=1), g.pure(me + ":Powered", result="Yes"),
                         g.op("Greater_DoubleDouble", A=p["Delta"], B=0)))
    g.set("Left", g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("Left"), B=p["Delta"])))
    g.set("SaveClock", g.op("Add_DoubleDouble", A=g.get("SaveClock"), B=p["Delta"]))
    later = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Left"), B=0))
    g.run(me + ":Finish")
    join(g, g.exec, live, later)
    g.run(me + ":Display")
    g.run(me + ":ApplyLooks")
    g.branch(both(g, g.op("EqualEqual_IntInt", A=g.get("Phase"), B=1), g.op("GreaterEqual_DoubleDouble", A=g.get("SaveClock"), B=SAVE_EVERY)))
    g.run(me + ":Commit")


def use(bp, me):
    g, p = pp.function(bp, "UseDishwasher", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL), ("Slot", pp.INT)],
                       [("Used", pp.BOOL)])
    unready = g.branch(g.get("Ready"))
    # 1. the panel: start (dwStart), or the status while it runs or is paused (dwStatus)
    on = g.branch(both(g, valid(g, p["Hit"]), g.op("EqualEqual_ObjectObject", A=p["Hit"], B=g.get("Panel"))))
    idle = g.branch(g.op("Not_PreBool", A=g.pure(me + ":Busy", result="Yes")))
    reason = pp.out(g.run(me + ":StartReason"), "Text")
    refuse = g.branch(g.pure(S + "IsEmpty", InString=reason))
    g.run(me + ":Start")
    g.ret(Used=True)
    r = g.fork(refuse, 450)
    r.run(me + ":Refuse", Text=reason)
    r.ret(Used=True)
    s = g.fork(idle, 600)
    s.run(me + ":Display")
    s.run(me + ":Refuse", Text=s.get("Shown"))
    s.ret(Used=True)
    # 2. a thing in the hand aimed at a rack's slot: nothing goes in while it runs or is paused; the tray takes cutlery only
    g = g.fork(on, 800)
    empty = g.branch(both(g, p["HasHeld"], g.op("GreaterEqual_IntInt", A=p["Slot"], B=0),
                          g.op("Less_IntInt", A=p["Slot"], B=g.pure(A + "Array_Length", TargetArray=g.get("SlotKinds")))))
    kind = g.item(g.get("SlotKinds"), p["Slot"])
    other = g.branch(g.op("Greater_IntInt", A=kind, B=0))
    # #2341: a living room glass goes in empty (life.js: "Häll ut det som är i koppen först")
    drinks_cls = u.load_class(None, DRINKS)
    if not drinks_cls:
        raise RuntimeError("Build the drinks first (build_drinks.py): the racks ask it about the living glasses")
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=DRINKS)
    none = g.branch(valid(g, found))
    drinks = g.cast(found, ["CastToActor"], u.Actor.static_class(), drinks_cls)
    full = pp.out(g.run(DRINKS + ":LivingFilled", target=drinks, Thing=p["Held"]), "Yes")
    empty_glass = g.branch(full)
    g.run(me + ":Refuse", Text=FILLED_TEXT)
    g.ret(Used=True)
    g = g.fork(empty_glass, 950)
    join(g, g.exec, none)
    free = g.branch(g.pure(me + ":Busy", result="Yes"))
    g.run(me + ":Refuse", Text=g.get("TextBusy"))
    g.ret(Used=True)
    t = g.fork(free, 1000)
    rack = t.branch(t.op("EqualEqual_IntInt", A=kind, B=KINDS["tray"]))
    t.set("Found", pp.out(t.run(me + ":ThingIndex", Thing=p["Held"]), "Index"))
    tool = t.branch(t.op("BooleanOR", A=t.op("Less_IntInt", A=t.get("Found"), B=0),
                         B=t.op("NotEqual_IntInt", A=t.item(t.get("ItemKinds"), t.op("Max", A=t.get("Found"), B=0)), B=KINDS["tray"])))
    t.run(me + ":Refuse", Text=t.get("TextTray"))
    t.ret(Used=True)
    n = g.fork(unready, 1200)
    join(n, n.exec, empty, other, rack, tool)
    n.ret(Used=False)


def light_material(signature):
    """An unlit material whose emissive colour is the parameter Colour (the web's MeshBasicMaterial LED and spot)."""
    path = f"{FOLDER}/M_LundenDishwasherLight"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        if assets.get_metadata_tag(material, STAMP) == signature:
            return material
        versioned_guard.require_writable(path, Path(__file__).name, assets.get_metadata_tag(material, STAMP), signature)
        edit.delete_all_material_expressions(material)
    else:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenDishwasherLight", FOLDER, u.Material, u.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("Could not make " + path)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    node = edit.create_material_expression(material, u.MaterialExpressionVectorParameter, -350, -300)
    node.set_editor_property("parameter_name", "Colour")
    node.set_editor_property("default_value", u.LinearColor(1, 0.1, 0.05, 1))
    shown = edit.create_material_expression(material, u.MaterialExpressionMultiply, -150, -300)
    shown.set_editor_property("const_b", river_material.display_gain())
    if not (edit.connect_material_expressions(node, "", shown, "A")
            and edit.connect_material_property(shown, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not wire the dishwasher light colour")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, STAMP, signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def linear(hex_colour):
    rgb = [int(hex_colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return u.LinearColor(*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb], 1)


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"),
               Path(__file__).with_name("dishwasher_audio.py"))
    signature = hashlib.sha256(b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if "--check" in sys.argv:
        raise RuntimeError(f"{PATH} is not built from this builder")
    versioned_guard.require_writable(PATH, Path(__file__).name, bp and pp.ASSETS.get_metadata_tag(bp, STAMP), signature)
    if SAVE_MAP not in {str(n) for n in pp.BP.list_member_variable_names(pp.ASSETS.load_asset(DATA.split(".")[0]))}:
        raise RuntimeError("The profile must provide KitchenValues first (build_save.py)")
    dishes = u.load_class(None, pp.class_path(DISHES))
    if not dishes:
        raise RuntimeError("Build BPC_LundenDishes (build_dishes.py) before the dishwasher")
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
    # (every function is defined before the first one that calls it: pp.function compiles what exists so far)
    fixtures(bp, me)
    helpers(bp, me, dishes)
    saving(bp, me)
    programme(bp, me)
    use(bp, me)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Restore", Time=.25, bLooping=True)
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickDishwasher", Delta=pp.out(tick_event, "DeltaSeconds"))
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def read_spec(measurements):
    interaction = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]
    spec = dict(interaction["dishwasher"])
    kinds_of = {spec["stores"][k]: v for k, v in KINDS.items()}
    kinds = [kinds_of.get(store["id"], 0) for store in interaction["carry"]["stores"] for _ in store["slots"]]
    if sorted(set(kinds)) != [0, 1, 2, 3]:
        raise RuntimeError(f"measurements.json lacks a dishwasher rack store: {sorted(set(kinds))}")
    rows = {row["id"]: row for row in interaction["storage"]}
    for front in [spec["door"], *spec["racks"]]:
        if front not in rows:
            raise RuntimeError("measurements.json has no storage row for " + front)
    if sorted(rows[spec["door"]].get("blockedBy") or []) != sorted(spec["racks"]):
        raise RuntimeError("The dishwasher's door row does not name its racks as blockers")
    type_kind = {**{t: 1 for t in spec["plates"]}, **{t: 2 for t in spec["glasses"]}, **{t: 3 for t in spec["tools"]}}
    def rack(i):  # #2341: the living room's glasses stand in the upper rack too (they have no store)
        return KINDS["upper"] if i["id"].startswith("furn_living_glass_") else type_kind.get(i.get("store", {}).get("type"))
    items = [[i["id"], rack(i)] for i in interaction["carry"]["items"] if rack(i)]  # lists, as the JSON stamp reads back
    if not items or len(items) > 30:
        raise RuntimeError(f"Expected the kitchen's washable things (a bit each), got {len(items)}")
    pick = rows[spec["door"]]["pick"]
    spec.update(slotKinds=kinds, items=items, doorSeconds=rows[spec["door"]]["seconds"],
                doorFace=[list(pick["centre"]["unreal"]), list(pick["halfCm"])])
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
    panel = spec["panel"]
    actor = actors.spawn_actor_from_class(cls, u.Vector(*panel["centre"]))
    actor.set_actor_label("L1007 dishwasher")
    actor.tags = [u.Name("lunden:dishwasher")]
    if actor.root_component:
        actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    normal = spec["normal"]
    axis = max(range(3), key=lambda k: abs(normal[k]))
    centre, half = list(panel["centre"]), [max(1.0, h) for h in panel["halfCm"]]
    # the box reaches PROUD cm out of both faces of the door's own use box (the door is shut at the level start), so the view
    # trace meets the panel before the door, also from above while the door is down (its outer face then looks at the floor)
    sign = 1 if normal[axis] > 0 else -1
    (door_centre, door_half) = spec["doorFace"]
    back, front = (door_centre[axis] + k * sign * (door_half[axis] + PROUD) for k in (-1, 1))
    centre[axis], half[axis] = (back + front) / 2, abs(front - back) / 2
    # and PROUD cm over the door's top edge (the panel is the door's top band: a view from above meets it before the door)
    bottom, top = centre[2] - half[2], max(centre[2] + half[2], door_centre[2] + door_half[2] + PROUD)
    centre[2], half[2] = (bottom + top) / 2, (top - bottom) / 2
    pick = visibility_pick(actors, actor, "Dishwasher panel", "dishwasher:panel", centre, half)
    light = light_material(signature)

    def lamp(label, mesh, location, scale):
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*location))
        a.set_actor_label(label)
        m = a.static_mesh_component
        m.set_mobility(u.ComponentMobility.MOVABLE)
        m.set_static_mesh(u.load_asset(mesh))
        m.set_material(0, light)
        m.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        m.set_editor_property("cast_shadow", False)
        a.set_actor_scale3d(u.Vector(*scale))
        attach(a, actor)
        return a, m

    r = spec["ledRadiusCm"] * 2 / 100  # (the engine's sphere is 100 cm across)
    # the web puts its LED 3 mm in front of the cabinet plane, which lies inside the door's front panel; here it sits on the
    # door's face, where it can be seen (Unreal-only placement)
    at = list(spec["led"])
    at[axis] = front - sign * (PROUD - spec["ledRadiusCm"] / 2)
    led, _ = lamp("Dishwasher LED", "/Engine/BasicShapes/Sphere", at, (r, r, r))
    d = spec["spotRadiusCm"] * 2 / 100
    floor = list(spec["floor"])
    floor[2] += 0.15  # (just above the floor, the web's spot lies on it with depthWrite off)
    spot, spot_mesh = lamp("Dishwasher floor spot", "/Engine/BasicShapes/Cylinder", floor, (d, d, 0.002))
    # the spot's own colour: a constant instance of the light material
    spot_look = spot_material(light, spec["colours"]["spot"], signature)
    spot_mesh.set_material(0, spot_look)
    spot.set_actor_hidden_in_game(True)
    T, C = spec["texts"], spec["colours"]
    values = {
        "ItemTags": [u.Name(i) for i, _ in spec["items"]], "CarryTags": [u.Name("carry:" + i) for i, _ in spec["items"]],
        "ItemKinds": [k for _, k in spec["items"]], "DoorTag": u.Name("interact:" + spec["door"]),
        "RackTags": [u.Name("interact:" + r) for r in spec["racks"]], "DoorSeconds": float(spec["doorSeconds"]),
        "ShutFor": 100.0, "Phase": 0, "Left": 0.0, "Ids": 0, "Seconds": float(spec["seconds"]),
        "Panel": pick, "Led": led, "Spot": spot, "SlotKinds": spec["slotKinds"],
        "ColourOff": linear(C["off"]), "ColourRunning": linear(C["running"]), "ColourPaused": linear(C["paused"]),
        "ColourDone": linear(C["done"]), "ColourIdle": linear(C["idle"]),
        "TextPower": T["power"], "TextShut": T["shut"], "TextClean": T["clean"], "TextEmpty": T["empty"], "TextBusy": T["busy"],
        "TextDone": T["done"], "TextRunning": T["running"], "TextPaused": T["paused"], "TextLeft": T["left"], "TextTray": T["tray"],
        "Found": -1, **{effect + "Sound": sound for effect, sound in dishwasher_audio.build(PROJECT).items()},
    }
    for name, value in values.items():
        actor.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def spot_material(parent, colour, signature):
    path = f"{FOLDER}/MI_LundenDishwasherSpot"
    assets = pp.ASSETS
    if assets.does_asset_exist(path):
        mi = assets.load_asset(path)
        if assets.get_metadata_tag(mi, STAMP) == signature:
            return mi
        versioned_guard.require_writable(path, Path(__file__).name, assets.get_metadata_tag(mi, STAMP), signature)
    else:
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset("MI_LundenDishwasherSpot", FOLDER, u.MaterialInstanceConstant,
                                                                u.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    u.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, "Colour", linear(colour))
    u.MaterialEditingLibrary.update_material_instance(mi)
    assets.set_metadata_tag(mi, STAMP, signature)
    if not assets.save_loaded_asset(mi, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return mi


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    spec = read_spec(measurements)
    cls = build_blueprint()
    level = PROJECT / "Content/Lunden/Generated/Dishwasher/Level_l1007_dishwasher.umap"
    stamp = level.with_name("build-stamp-dishwasher.json")
    signature = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP)
    inputs = {"blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_DISHWASHER_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_DISHWASHER_BUILD_OK (unchanged)")
            return
    build_level(cls, spec, signature)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_DISHWASHER_BUILD_OK things={len(spec['items'])} slots={len(spec['slotKinds'])}")


if __name__ == "__main__":
    main(sys.argv[1:])
