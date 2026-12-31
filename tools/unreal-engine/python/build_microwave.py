"""Build L1007's microwave (#2640): the panel starts and stops it, the time button picks the time, a plate goes in.

    run-python.ps1 tools/unreal-engine/python/build_microwave.py [<measurements.json>] [--force | --check]

measurements.json interaction.microwave (export-microwave.js) carries the panel's and the time button's boxes, the
display, the turntable's spot, the cavity box, the presets and the web's texts. The door is a storage row (the
interaction level's swing door, `interact:<door>`), opened and shut with E like a cupboard. This builder makes the level
Generated/Kitchen/Level_l1007_microwave with one BP_LundenMicrowave actor that owns the rules of src/microwave.js: start
(the door shut, the mains on, a plate inside) and stop on the panel, the time button cycling MICROWAVE.presets, the
countdown at MICROWAVE.clock display seconds per real second, paused while the door is open, stopped by a power cut,
"End" at 0:00 until the door is opened. The hand (build_hand.py) calls UseMicrowave after the drinks' use: with a plate
in the hand and the door open, E on the cavity puts it on the turntable. Like the web, the microwave itself is not kept
(src/keep.js NOT_OPENABLE): a restart finds it off at the default time; the plate stays where the hand's save put it.
#2934 (micro_audio.py): sfx.microHum while it runs live (faded in and out), sfx.microDing at 0:00 and sfx.click on the panel
and the time button; the plate on the turntable turns 1.2 rad/s while it runs. The cavity lamp (src/ovens.js microLamp) glows
while the door is open or it runs and the mains are on: the web's emissive lamp housing plus a real, shadowless point light
in the cavity (#2952), so the plate and the liner are lit. While it heats (#3175, src/microwave.js litPane) the door's black pane
glows through its mesh: an additive plane just in front of the pane with the web's dotted warm gradient.
#2341 (HeatEgg): the fried egg on a plate on the turntable warms while it runs live (src/microwave.js heatables / heatOne:
ITEMS.friedEgg heat, only once fried): BP_LundenHob's EggHeat gathers MICROWAVE.clock display seconds per second up to
heat.burn + 30, a 'microwaved' at each of warm, hot and burn (EggMicrowaved), and from burn its cooking time is at least
EGG.burnAt (cookBurn: "det brända ägget"). The egg's names ("(varm)", "(het)") are not shown in Unreal.
Build after build_hob.py, before build_hand.py.
"""

import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import river_material  # noqa: E402  #3097: the locked exposure's display gain
import say_hud  # noqa: E402  #2874
import micro_audio  # noqa: E402  #2934
from build_pilot_doors import DOOR, attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenMicrowave"
HOB = "/Game/Lunden/Kitchen/BP_LundenHob"  # #2341: the fried egg (build_hob.py, built before this)
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_microwave"
FOLDER = "/Game/Lunden/Kitchen"
STAMP = "Lunden.SpecHash"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
KL = "KismetStringLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
TEXT = pp.BP.get_object_reference_type(u.TextRenderComponent.static_class())
ON_TURNTABLE = 4.0  # cm: a plate this close to the turntable's spot stands in the microwave (*guess*)
TEXT_SIZE = 2.6  # cm: the display's digits (the web's 34 px font on a 48 px high canvas of the display's height)
REFS = ("Door", "PanelBox", "TimeBox", "CavityBox", "IdleText", "RunText", "Lamp", "LampLight", "Pane")
VARIABLES = {**{name: ACTOR for name in REFS}, "Plates": pp.array(ACTOR), "PlateTags": pp.array(pp.NAME),
             "IdleDigits": TEXT, "RunDigits": TEXT, "DoorTag": pp.NAME, "Turntable": pp.VEC, "Presets": pp.array(pp.INT),
             "Clock": pp.REAL, "Preset": pp.INT, "DefaultPreset": pp.INT, "Running": pp.BOOL, "Done": pp.BOOL,
             "Left": pp.REAL, "ShutFor": pp.REAL, "DoorSeconds": pp.REAL, "LastRefusal": pp.STRING, "Shown": pp.STRING,
             "TextShut": pp.STRING, "TextPower": pp.STRING, "TextEmpty": pp.STRING, "TextFull": pp.STRING,
             "TextRunning": pp.STRING, "TextStopFirst": pp.STRING, "TextDone": pp.STRING,
             # #2934: sfx.microHum (Humming the state, HumPlaying the loop: None with -nosound), sfx.microDing, sfx.click;
             # Spin the turntable's turn in degrees (src/microwave.js spin)
             "HumSound": pp.BP.get_object_reference_type(u.SoundBase), "DingSound": pp.BP.get_object_reference_type(u.SoundBase),
             "ClickSound": pp.BP.get_object_reference_type(u.SoundBase),
             "HumPlaying": pp.BP.get_object_reference_type(u.AudioComponent), "Humming": pp.BOOL, "Live": pp.BOOL,
             "Dings": pp.INT, "Clicks": pp.INT, "Spin": pp.REAL,
             "LampOn": pp.BOOL, "LampCandela": pp.REAL,  # #2934: the cavity lamp (src/ovens.js ApplianceDoor update)
             # #2341: MICROWAVE.heat (display seconds), the egg's heat before this frame and its 'microwaved' count
             "Warm": pp.REAL, "Hot": pp.REAL, "Burn": pp.REAL, "EggWas": pp.REAL, "EggMicrowaved": pp.INT}
# #2934: the cavity lamp's light. A real microwave lamp is a 20-25 W bulb (~200 lm, ~16 cd) a hand's breadth from the liner;
# half of that keeps the open cavity bright without blowing out the kitchen's exposure (*guess*). The range just covers the
# cavity from the lamp's corner; shadowless (one shadow-casting light, as the web), and the carcass's outer faces turn away
# from it, so it lights the liner, the turntable and the food.
LAMP_CANDELA = 8.0
LAMP_RANGE = 40.0  # cm (*guess*)
LAMP_INSET = 6.0  # cm: the light sits this far into the cavity from the lamp housing, no hot spot on the back (*guess*)
# The housing's glow over the web's emissiveIntensity, in the scene's luminance: a lamp cover is far brighter than the
# liner it lights (a few hundred cd/m2 at least); x2 and x6 still read as a dull tan patch beside the lit liner (*guess*).
LAMP_GLOW = 200.0
# #3175: the pane's glow through the door mesh (the web's emissiveMap at the lamp's emissiveIntensity 1.1), additive over the
# black pane, scaled to the scene's luminance like the lamp's (*guess*)
PANE_GLOW = 12.0
PANE_OUT = 0.1  # cm in front of the pane
SPIN_DEG = math.degrees(1.2)  # deg/s: src/microwave.js update, spin += dt * 1.2 (radians)
FUNCTIONS = ("Click", "Sounds", "SpinPlate", "FindFixtures", "Powered", "DoorOpen", "PlateIn", "PlateHeld", "Seconds", "Refuse", "Stop", "Display",
             "TickMicrowave", "UseMicrowave", "HeatEgg")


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


def same(g, a, b):
    return g.op("EqualEqual_ObjectObject", A=a, B=b)


def camera(g):
    return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)


def door_open(g):
    door = g.cast(g.get("Door"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, DOOR))
    return g.get("TargetOpen", u.load_class(None, DOOR).get_path_name(), door)


def find_fixtures(bp):
    g, _ = pp.function(bp, "FindFixtures")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get("DoorTag"))
    skip = g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.set("Door", g.item(found, 0))
    join(g, g.exec, skip)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Plates"))
    tag, _, done = g.loop(g.get("PlateTags"))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    box, _, inner = g.loop(boxes)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Plates"),
          NewItem=g.pure("Actor:GetAttachParentActor", target=box))
    g.exec = done
    _ = inner
    g.set("Preset", g.get("DefaultPreset"))


def helpers(bp, me):
    # Powered: the mains (main.js POWERED: the microwave's panel needs them)
    g, _ = pp.function(bp, "Powered", [], [("Yes", pp.BOOL)], pure=True)
    power = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    g.ret(Yes=g.op("Greater_DoubleDouble", A=power, B=0.5))

    # DoorOpen: the door's swing target (src/ovens.js ApplianceDoor isOpen); no door found counts as shut
    g, _ = pp.function(bp, "DoorOpen", [], [("Yes", pp.BOOL)])
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Door")))
    g.ret(Yes=door_open(g))
    g.fork(missing, 300).ret(Yes=False)

    # PlateIn: a plate stands on the turntable (the web's store slot 'microwave'), not one in the hand
    g, _ = pp.function(bp, "PlateIn", [], [("Yes", pp.BOOL)])
    plate, _, done = g.loop(g.get("Plates"))
    valid = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=plate))
    near = g.op("Less_DoubleDouble", B=ON_TURNTABLE, A=g.op(
        "Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=plate), V2=g.get("Turntable")))
    g.branch(both(g, near, g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=plate), B=camera(g))))
    g.ret(Yes=True)
    _ = valid
    g.fork(done, 400).ret(Yes=False)

    # PlateHeld: a plate is in the hand (the web's cavity pick box only answers then)
    g, _ = pp.function(bp, "PlateHeld", [], [("Yes", pp.BOOL)])
    plate, _, done = g.loop(g.get("Plates"))
    g.branch(both(g, g.pure("KismetSystemLibrary:IsValid", Object=plate),
                  same(g, g.pure("Actor:GetAttachParentActor", target=plate), camera(g))))
    g.ret(Yes=True)
    g.fork(done, 400).ret(Yes=False)

    # Seconds: the chosen time in display seconds (src/microwave.js seconds)
    g, _ = pp.function(bp, "Seconds", [], [("Value", pp.INT)], pure=True)
    g.ret(Value=g.item(g.get("Presets"), g.get("Preset")))

    # Refuse(Text): the web's blocked text on the badge line (#2874), kept for tests and the log
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run("KismetSystemLibrary:PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # #2874: on the badge line, as the web's life.say

    # Stop(): off; the plate stays where it is (src/microwave.js stop)
    g, _ = pp.function(bp, "Stop")
    g.set("Running", False)

    # Click(): sfx.click at the panel (the panel and the time button, src/microwave.js press / cycle)
    g, _ = pp.function(bp, "Click")
    g.set("Clicks", g.op("Add_IntInt", A=g.get("Clicks"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClickSound"),
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("PanelBox")))

    # Sounds(): the hum while it runs live (src/microwave.js update: hum started, or stopped while paused or off)
    g, _ = pp.function(bp, "Sounds")
    quiet = g.branch(both(g, g.get("Live"), g.op("Not_PreBool", A=g.get("Humming"))))
    g.set("Humming", True)
    spawned = g.node_of("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("HumSound"),
                        Location=g.get("Turntable"), bAutoDestroy=False)
    g.set("HumPlaying", pp.out(spawned, "ReturnValue"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HumPlaying")))
    g.run("AudioComponent:FadeIn", target=g.get("HumPlaying"), FadeInDuration=micro_audio.FADE_IN, FadeVolumeLevel=1.0)
    stop = g.fork(quiet, 500)
    stop.branch(both(stop, stop.op("Not_PreBool", A=stop.get("Live")), stop.get("Humming")))
    stop.set("Humming", False)
    stop.branch(stop.pure("KismetSystemLibrary:IsValid", Object=stop.get("HumPlaying")))
    stop.run("AudioComponent:FadeOut", target=stop.get("HumPlaying"), FadeOutDuration=micro_audio.FADE_OUT, FadeVolumeLevel=0.0)
    stop.set("HumPlaying", None)

    # SpinPlate(Delta): the plate on the turntable turns with it while it runs (src/microwave.js turntable.rotation.y)
    g, p = pp.function(bp, "SpinPlate", [("Delta", pp.REAL)])
    turn = g.op("Multiply_DoubleDouble", A=p["Delta"], B=SPIN_DEG)
    g.set("Spin", g.op("Add_DoubleDouble", A=g.get("Spin"), B=turn))
    plate, _, done = g.loop(g.get("Plates"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=plate))
    near = g.op("Less_DoubleDouble", B=ON_TURNTABLE, A=g.op(
        "Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=plate), V2=g.get("Turntable")))
    g.branch(both(g, near, g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=plate), B=camera(g))))
    parent = g.pure("Actor:GetAttachParentActor", target=plate)
    loose = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=parent))
    g.run("Actor:K2_AddActorWorldRotation", target=parent, DeltaRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=turn),
          bSweep=False, bTeleport=True)
    f = g.fork(loose, 400)
    f.run("Actor:K2_AddActorWorldRotation", target=plate, DeltaRotation=f.op("MakeRotator", Roll=0, Pitch=0, Yaw=turn),
          bSweep=False, bTeleport=True)


def hob_class():
    cls = u.load_class(None, pp.class_path(HOB))
    if not cls:
        raise RuntimeError("Build BP_LundenHob (build_hob.py) before the microwave")
    return cls


def heat_egg(bp, me):
    """#2341: HeatEgg(Delta), while it runs live: the fried egg on a plate on the turntable (src/microwave.js heatOne)."""
    hob_cls = hob_class()
    hp = hob_cls.get_path_name()
    g, p = pp.function(bp, "HeatEgg", [("Delta", pp.REAL)])
    # the hob is found once (the levels stream in their own order)
    known = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")))
    f = g.fork(known, 300)
    f.set("Hob", f.cast(f.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(HOB)), ["CastToActor"],
                        u.Actor.static_class(), hob_cls))
    join(g, g.exec, f.exec)
    hob = g.get("Hob")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hob))
    # out of the pan, lying on a plate (EggPlate is 1-based), fried (heatables: needsCooking and machine.cooked)
    g.branch(both(g, g.op("EqualEqual_IntInt", A=g.get("EggState", hp, hob), B=2),
                  g.op("Greater_IntInt", A=g.get("EggPlate", hp, hob), B=0)))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Cook", hp, hob), B=g.get("EggSeconds", hp, hob)))
    index = g.op("Subtract_IntInt", A=g.get("EggPlate", hp, hob), B=1)
    g.branch(g.op("Less_IntInt", A=index, B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("PlateBoxes", hp, hob))))
    box = g.item(g.get("PlateBoxes", hp, hob), index)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=box))
    plate = g.pure("Actor:GetAttachParentActor", target=box)
    g.branch(g.op("Less_DoubleDouble", B=ON_TURNTABLE, A=g.op(
        "Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=plate), V2=g.get("Turntable"))))
    g.set("EggWas", g.get("EggHeat", hp, hob))
    g.set("EggHeat", g.op("FMin", A=g.op("Add_DoubleDouble", A=g.get("Burn"), B=30), B=g.op(
        "Add_DoubleDouble", A=g.get("EggWas"), B=g.op("Multiply_DoubleDouble", A=p["Delta"], B=g.get("Clock")))), hp, hob)
    now = g.get("EggHeat", hp, hob)
    crossed = [g.op("SelectInt", A=1, B=0, bPickA=both(g, g.op("Less_DoubleDouble", A=g.get("EggWas"), B=g.get(t)),
                                                         g.op("GreaterEqual_DoubleDouble", A=now, B=g.get(t))))
               for t in ("Warm", "Hot", "Burn")]
    g.set("EggMicrowaved", g.op("Add_IntInt", A=g.get("EggMicrowaved"), B=g.op("Add_IntInt", A=crossed[0], B=g.op(
        "Add_IntInt", A=crossed[1], B=crossed[2]))))
    # burnt (cookBurn: EGG.burnAt): its cooking time at least burnAt
    burnt = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("EggHeat", hp, hob), B=g.get("Burn")))
    g.set("Cook", g.op("FMax", A=g.get("Cook", hp, hob), B=g.get("BurnAt", hp, hob)), hp, hob)
    join(g, g.exec, burnt)
    g.run(hp + ":CheckpointHob", target=hob)


def display(bp, me):
    """Display(): the digits (src/microwave.js draw): m:ss of the time left while running, else of the chosen time, or "End"
    after a finished programme; green while running, blue otherwise, dark in a power cut."""
    g, _ = pp.function(bp, "Display")
    running = g.get("Running")
    left = g.op("FCeil", A=g.op("Multiply_DoubleDouble", A=g.get("Left"), B=g.get("Clock")))
    secs = g.op("SelectInt", A=left, B=g.pure(me + ":Seconds", result="Value"), bPickA=running)
    minutes = g.op("Divide_IntInt", A=secs, B=60)
    rest = g.op("Percent_IntInt", A=secs, B=60)
    two = g.pure(KL + "Concat_StrStr", A=g.op("SelectString", A="0", B="", bPickA=g.op("Less_IntInt", A=rest, B=10)),
                 B=g.pure(KL + "Conv_IntToString", InInt=rest))
    clock = g.pure(KL + "Concat_StrStr", A=g.pure(KL + "Concat_StrStr", A=g.pure(KL + "Conv_IntToString", InInt=minutes), B=":"), B=two)
    shown = g.op("SelectString", A=clock, B=g.get("TextDone"),
                 bPickA=g.op("BooleanOR", A=running, B=g.op("Not_PreBool", A=g.get("Done"))))
    g.set("Shown", shown)
    lit = g.pure(me + ":Powered", result="Yes")
    g.run("Actor:SetActorHiddenInGame", target=g.get("RunText"), bNewHidden=g.op("Not_PreBool", A=both(g, lit, g.get("Running"))))
    g.run("Actor:SetActorHiddenInGame", target=g.get("IdleText"),
          bNewHidden=g.op("Not_PreBool", A=both(g, lit, g.op("Not_PreBool", A=g.get("Running")))))
    text = g.pure("KismetTextLibrary:Conv_StringToText", InString=g.get("Shown"))
    g.run("TextRenderComponent:K2_SetText", target=g.get("RunDigits"), Value=text)
    g.run("TextRenderComponent:K2_SetText", target=g.get("IdleDigits"), Value=text)


def tick(bp, me):
    g, p = pp.function(bp, "TickMicrowave", [("Delta", pp.REAL)])
    opened = g.pure(me + ":DoorOpen", result="Yes")
    # how long the door has stood shut (src/microwave.js live: door.t < 0.02, the swing's end)
    g.set("ShutFor", g.op("SelectFloat", A=0, B=g.op("Add_DoubleDouble", A=g.get("ShutFor"), B=p["Delta"]), bPickA=opened))
    # a power cut stops it (src/microwave.js update)
    cut = g.branch(both(g, g.get("Running"), g.op("Not_PreBool", A=g.pure(me + ":Powered", result="Yes"))))
    g.run(me + ":Stop")
    join(g, g.exec, cut)
    live = both(g, g.get("Running"), g.op("Not_PreBool", A=g.pure(me + ":DoorOpen", result="Yes")),
                g.op("GreaterEqual_DoubleDouble", A=g.get("ShutFor"), B=g.get("DoorSeconds")), g.pure(me + ":Powered", result="Yes"))
    g.set("Live", live)
    idle = g.branch(g.get("Live"))
    g.set("Left", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("Left"), B=p["Delta"])))
    g.run(me + ":SpinPlate", Delta=p["Delta"])  # #2934
    g.run(me + ":HeatEgg", Delta=p["Delta"])  # #2341
    running = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Left"), B=0))
    g.run(me + ":Stop")
    g.set("Done", True)  # 0:00: the ding (src/microwave.js: sfx.microDing(pos, MICROWAVE.beeps), #2934)
    g.set("Live", False)
    g.set("Dings", g.op("Add_IntInt", A=g.get("Dings"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("DingSound"), Location=g.get("Turntable"))
    join(g, g.exec, idle, running)
    g.run(me + ":Sounds")  # #2934
    # opening the door after a finished programme clears "End"
    end = g.branch(both(g, g.pure(me + ":DoorOpen", result="Yes"), g.get("Done")))
    g.set("Done", False)
    join(g, g.exec, end)
    g.run(me + ":Display")
    # #3175: the door's pane glows while it heats behind the shut door (src/microwave.js update: live && running)
    # #3184: each optional fixture behind its own IsValid branch (an AND would read every pin), so a placed microwave
    # without them (a level built before #2934/#3175) logs no Accessed None every frame
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Pane")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Pane"), bNewHidden=g.op("Not_PreBool", A=g.get("Live")))
    join(g, g.exec, missing)
    # #2934: the lamp (src/ovens.js ApplianceDoor update: the door open or heating, and the mains on; src/microwave.js:
    # "Running: ... the lamp on")
    g.set("LampOn", both(g, g.pure(me + ":Powered", result="Yes"),
                         g.op("BooleanOR", A=g.pure(me + ":DoorOpen", result="Yes"), B=g.get("Running"))))
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Lamp")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Lamp"), bNewHidden=g.op("Not_PreBool", A=g.get("LampOn")))
    join(g, g.exec, missing)
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("LampLight")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("LampLight"), bNewHidden=g.op("Not_PreBool", A=g.get("LampOn")))
    light = g.pure("Actor:GetComponentByClass", target=g.get("LampLight"), ComponentClass="/Script/Engine.PointLightComponent")
    g.run("LightComponent:SetIntensity", target=light,
          NewIntensity=g.op("SelectFloat", A=g.get("LampCandela"), B=0, bPickA=g.get("LampOn")))
    join(g, g.exec, missing)
    # the cavity's box answers only with a plate in the hand and the door open (src/microwave.js pick.raycast)
    g.run("Actor:SetActorEnableCollision", target=g.get("CavityBox"),
          bNewActorEnableCollision=both(g, g.pure(me + ":PlateHeld", result="Yes"), g.pure(me + ":DoorOpen", result="Yes")))
    for root in ("PanelBox", "TimeBox", "CavityBox"):
        g.run("Actor:SetActorHiddenInGame", target=g.get(root), bNewHidden=True)


def use(bp, me):
    g, p = pp.function(bp, "UseMicrowave", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT)])
    hit, held, has = p["Hit"], p["Held"], p["HasHeld"]
    landed = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hit))
    g.fork(landed, 300).ret(Used=False)

    def refuse(h, text):
        h.run(me + ":Refuse", Text=h.get(text))
        h.ret(Used=True)

    y = 500
    # 1. a plate in the hand, E on the open microwave's cavity: onto the turntable (the web's store 'microwave': accepts a
    #    plate, refuse() "Mikron är igång", one slot "Det står redan en tallrik i mikron")
    a = g.branch(both(g, has, same(g, hit, g.get("CavityBox")),
                      g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("Plates"), ItemToFind=held)))
    busy = g.branch(g.op("Not_PreBool", A=g.get("Running")))
    full = g.branch(g.op("Not_PreBool", A=g.pure(me + ":PlateIn", result="Yes")))
    g.ret(Place=True, PlaceLocation=g.get("Turntable"), PlaceRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0))
    refuse(g.fork(full, y + 150), "TextFull")
    refuse(g.fork(busy, y + 300), "TextRunning")
    y += 500
    g = g.fork(a, y)
    # 2. the panel: stop while running, else start when the door is shut, the mains are on and a plate stands inside
    #    (src/microwave.js press / why)
    b = g.branch(same(g, hit, g.get("PanelBox")))
    idle = g.branch(g.op("Not_PreBool", A=g.get("Running")))
    shut = g.branch(g.op("Not_PreBool", A=g.pure(me + ":DoorOpen", result="Yes")))
    dark = g.branch(g.pure(me + ":Powered", result="Yes"))
    empty = g.branch(g.pure(me + ":PlateIn", result="Yes"))
    g.set("Running", True)
    g.set("Done", False)
    g.set("Left", g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.pure(me + ":Seconds", result="Value")),
                       B=g.get("Clock")))
    g.run(me + ":Click")  # #2934
    g.ret(Used=True)
    refuse(g.fork(empty, y + 150), "TextEmpty")
    refuse(g.fork(dark, y + 300), "TextPower")
    refuse(g.fork(shut, y + 450), "TextShut")
    s = g.fork(idle, y + 600)
    s.run(me + ":Stop")
    s.run(me + ":Click")  # #2934
    s.ret(Used=True)
    y += 800
    g = g.fork(b, y)
    # 3. the time button: the next preset (src/microwave.js cycle), not while running ("Stoppa mikron först")
    c = g.branch(same(g, hit, g.get("TimeBox")))
    running = g.branch(g.op("Not_PreBool", A=g.get("Running")))
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Presets"))
    g.set("Preset", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("Preset"), B=1), B=count))
    g.run(me + ":Click")  # #2934
    g.ret(Used=True)
    refuse(g.fork(running, y + 150), "TextStopFirst")
    g.fork(c, y + 300).ret(Used=False)


def text_material(name, colour, signature, strength=0.8):
    """An unlit copy of the engine's text material whose letters glow in `colour` (the display's canvas colours) at
    `strength` (the web's emissiveIntensity; 1 for a MeshBasicMaterial), as bright as on the web at the locked exposure."""
    path = f"{FOLDER}/{name}"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        if assets.get_metadata_tag(material, STAMP) == signature:
            return material
    else:
        material = assets.duplicate_asset("/Engine/EngineMaterials/DefaultTextMaterialOpaque", path)
        if material is None:
            raise RuntimeError("Could not duplicate the engine text material")
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    node = edit.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionConstant3Vector):
        node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -350, -300)
    rgb = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    node.set_editor_property("constant", u.LinearColor(*[strength * river_material.display_gain() * c for c in linear], 1))
    if not edit.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the microwave display colour")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, STAMP, signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def screen_material(signature):
    """The display's dark glass (the web's canvas is filled #050606 before the digits are drawn): unlit, near black."""
    path = f"{FOLDER}/M_LundenMicrowaveScreen"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        if assets.get_metadata_tag(material, STAMP) == signature:
            return material
    else:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenMicrowaveScreen", FOLDER, u.Material,
                                                                       u.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("Could not make " + path)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    node = edit.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionConstant3Vector):
        node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -350, -300)
    linear = 0.0018  # #050606 in linear light
    node.set_editor_property("constant", u.LinearColor(linear, linear * 1.1, linear * 1.1, 1))
    if not edit.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the microwave screen colour")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, STAMP, signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def lamp_material(colour, intensity, signature):
    """The lit lamp housing: unlit, glowing in the web's emissive colour (emissiveIntensity x LAMP_GLOW)."""
    path = f"{FOLDER}/M_LundenMicrowaveLamp"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        if assets.get_metadata_tag(material, STAMP) == signature:
            return material
    else:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenMicrowaveLamp", FOLDER, u.Material,
                                                                       u.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("Could not make " + path)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    node = edit.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionConstant3Vector):
        node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -350, -300)
    rgb = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    node.set_editor_property("constant", u.LinearColor(*[LAMP_GLOW * intensity * c for c in linear], 1))
    if not edit.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the microwave lamp colour")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, STAMP, signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def pane_png(path):
    """src/microwave.js litPane: a 256 x 192 canvas of dots (r 1.5 px every 4 px) filled with a radial gradient from
    (182, 62) r 0 to (144, 90) r 146, #ffdc96 / 0.55 #b57438 / #28180b; black between the dots (the canvas is clear)."""
    width, height, stops = 256, 192, ((0.0, (0xff, 0xdc, 0x96)), (0.55, (0xb5, 0x74, 0x38)), (1.0, (0x28, 0x18, 0x0b)))
    c0, c1, r1 = (182.0, 62.0), (144.0, 90.0), 146.0
    dx, dy = c1[0] - c0[0], c1[1] - c0[1]
    a = dx * dx + dy * dy - r1 * r1

    def colour(x, y):  # the canvas's two-circle gradient: the largest w with |p - c(w)| = w r1
        qx, qy = x - c0[0], y - c0[1]
        b, c = -2 * (qx * dx + qy * dy), qx * qx + qy * qy
        w = min(1.0, max(0.0, (-b - math.sqrt(max(0.0, b * b - 4 * a * c))) / (2 * a)))
        for (t0, k0), (t1, k1) in zip(stops, stops[1:]):
            if w <= t1:
                f = (w - t0) / (t1 - t0)
                return [k0[i] + (k1[i] - k0[i]) * f for i in range(3)]
        return list(stops[-1][1])

    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            ex, ey = (x + 0.5) % 4 - 2, (y + 0.5) % 4 - 2
            cover = min(1.0, max(0.0, 1.5 + 0.5 - math.hypot(ex, ey)))  # the arc's antialiased edge
            row += bytes(int(round(v * cover)) for v in colour(x + 0.5, y + 0.5))
        rows.append(bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def pane_material(signature):
    """#3175: the dotted glow, unlit and additive, emissive = the web's map x the lamp's 1.1 x PANE_GLOW."""
    path = f"{FOLDER}/M_LundenMicrowavePane"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    material = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if material and assets.get_metadata_tag(material, STAMP) == signature:
        return material
    staging = PROJECT / "Saved" / "LundenMicrowave"
    staging.mkdir(parents=True, exist_ok=True)
    png = staging / "T_LundenMicrowavePane.png"
    pane_png(png)
    task = u.AssetImportTask()
    for field, value in {"filename": str(png), "destination_path": FOLDER, "destination_name": "T_LundenMicrowavePane",
                         "automated": True, "replace_existing": True, "save": False}.items():
        task.set_editor_property(field, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = assets.load_asset(f"{FOLDER}/T_LundenMicrowavePane")
    if not texture:
        raise RuntimeError("Could not import the microwave pane's glow")
    texture.set_editor_property("srgb", True)
    assets.set_metadata_tag(texture, STAMP, signature)
    if not assets.save_loaded_asset(texture, only_if_is_dirty=False):
        raise RuntimeError("Could not save the microwave pane's glow")
    if material is None:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenMicrowavePane", FOLDER, u.Material,
                                                                       u.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("Could not make " + path)
    else:
        edit.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    sample = edit.create_material_expression(material, u.MaterialExpressionTextureSample, -600, -300)
    sample.set_editor_property("texture", texture)
    scale = edit.create_material_expression(material, u.MaterialExpressionMultiply, -300, -300)
    scale.set_editor_property("const_b", 1.1 * PANE_GLOW)
    edit.connect_material_expressions(sample, "RGB", scale, "A")
    if not edit.connect_material_property(scale, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the microwave pane's glow")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, STAMP, signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"), Path(__file__).with_name("micro_audio.py"))
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)
    signature = hashlib.sha256(code).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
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
    wanted = {**VARIABLES, "Hob": pp.BP.get_object_reference_type(hob_class())}  # #2341
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    find_fixtures(bp)
    helpers(bp, me)
    display(bp, me)
    heat_egg(bp, me)  # #2341 (before the tick calls it)
    tick(bp, me)
    use(bp, me)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":FindFixtures")
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickMicrowave", Delta=pp.out(tick_event, "DeltaSeconds"))
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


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
    oven = actors.spawn_actor_from_class(cls, u.Vector(*spec["turntable"]))
    oven.set_actor_label("L1007 microwave")
    oven.tags = [u.Name("lunden:microwave")]
    oven.root_component.set_mobility(u.ComponentMobility.MOVABLE) if oven.root_component else None

    def pick(label, tag, row, front=None):
        centre, half = list(row["centre"]), [max(1.0, h) for h in row["halfCm"]]
        if front is not None:  # a button: a box reaching `front` cm out of the panel (the trace meets it first)
            centre[0] -= front / 2
            half[0] += front / 2
        return visibility_pick(actors, oven, label, tag, centre, half)

    panel = pick("Microwave panel", "microwave:panel", spec["panel"])
    time = pick("Microwave time", "microwave:time", spec["time"], front=1.0)
    cavity = pick("Microwave cavity", "microwave:cavity", spec["cavity"])
    cavity.set_actor_enable_collision(False)
    d = spec["display"]
    normal = u.Vector(*d["normal"])
    # the display's dark face just in front of the exported display plane (whose canvas does not reach Unreal)
    screen = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*d["location"]) + normal * 0.08,
                                           u.MathLibrary.make_rotation_from_axes(u.Vector(-normal.y, normal.x, 0),
                                                                                 u.Vector(0, 0, 1), normal))
    screen.set_actor_label("Microwave screen")
    mesh = screen.static_mesh_component
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_static_mesh(u.load_asset("/Engine/BasicShapes/Plane"))
    mesh.set_material(0, screen_material(signature))
    mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    mesh.set_editor_property("cast_shadow", False)
    screen.set_actor_scale3d(u.Vector(d["widthCm"] / 100, d["heightCm"] / 100, 1))
    attach(screen, oven)
    texts = {}
    for name, colour in (("IdleText", d["idle"]), ("RunText", d["running"])):
        text_actor = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*d["location"]) + normal * 0.15,
                                                   u.MathLibrary.make_rot_from_x(normal))
        text_actor.set_actor_label("Microwave display " + ("running" if name == "RunText" else "idle"))
        text_actor.set_actor_enable_collision(False)
        text_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        component = text_actor.get_component_by_class(u.TextRenderComponent)
        component.set_text_material(text_material("M_LundenMicrowave" + name, colour, signature))
        component.set_editor_properties({"world_size": TEXT_SIZE, "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                         "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER, "text": u.Text("1:00")})
        component.set_mobility(u.ComponentMobility.MOVABLE)
        text_actor.set_actor_hidden_in_game(name == "RunText")
        attach(text_actor, oven)
        texts[name] = (text_actor, component)
    # #2934: the lamp housing's glow just over the dark housing, and the real light a little into the cavity from it
    row = spec["lamp"]
    lamp = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*row["centre"]))
    lamp.set_actor_label("Microwave lamp")
    mesh = lamp.static_mesh_component
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))  # 100 cm
    mesh.set_material(0, lamp_material(row["colour"], row["intensity"], signature))
    mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    mesh.set_editor_property("cast_shadow", False)
    lamp.set_actor_scale3d(u.Vector(*[(2 * h + 0.2) / 100 for h in row["halfCm"]]))
    lamp.set_actor_hidden_in_game(True)
    attach(lamp, oven)
    centre, inside = u.Vector(*row["centre"]), u.Vector(*spec["cavity"]["centre"])
    light_actor = actors.spawn_actor_from_class(u.PointLight, centre + (inside - centre).normal() * LAMP_INSET)
    light_actor.set_actor_label("Microwave lamp light")
    light = light_actor.point_light_component
    light.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    light.set_editor_property("attenuation_radius", LAMP_RANGE)
    light.set_editor_property("source_radius", 1.0)
    light.set_editor_property("cast_shadows", False)
    rgb = [int(row["colour"][i:i + 2], 16) for i in (1, 3, 5)]
    light.set_editor_property("light_color", u.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    light.set_intensity(0.0)
    light_actor.set_actor_hidden_in_game(True)
    attach(light_actor, oven)
    # #3175: the pane's glow, a plane facing out of the shut door (-x) just in front of the pane: the texture's columns run
    # along the web's +z (Unreal +Y), its rows from the top down, as the canvas on the pane's front face
    row = spec["pane"]
    centre, half = u.Vector(*row["centre"]), row["halfCm"]
    pane = actors.spawn_actor_from_class(u.StaticMeshActor, centre - u.Vector(half[0] + PANE_OUT, 0, 0),
                                         u.MathLibrary.make_rotation_from_axes(u.Vector(0, 1, 0), u.Vector(0, 0, -1), u.Vector(-1, 0, 0)))
    pane.set_actor_label("Microwave pane glow")
    mesh = pane.static_mesh_component
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_static_mesh(u.load_asset("/Engine/BasicShapes/Plane"))  # 100 x 100 cm, facing local +Z
    mesh.set_material(0, pane_material(signature))
    mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    mesh.set_editor_property("cast_shadow", False)
    pane.set_actor_scale3d(u.Vector(2 * half[1] / 100, 2 * half[2] / 100, 1))
    mesh.set_collision_profile_name("NoCollision")
    pane.set_actor_enable_collision(False)  # it stands in the open doorway: never the hand's target
    pane.set_actor_hidden_in_game(True)
    attach(pane, oven)
    values = {
        "PanelBox": panel, "TimeBox": time, "CavityBox": cavity,
        "IdleText": texts["IdleText"][0], "RunText": texts["RunText"][0],
        "IdleDigits": texts["IdleText"][1], "RunDigits": texts["RunText"][1],
        "Lamp": lamp, "LampLight": light_actor, "LampCandela": LAMP_CANDELA, "Pane": pane,
        "DoorTag": u.Name("interact:" + spec["door"]), "PlateTags": [u.Name("carry:" + p) for p in spec["plates"]],
        "Turntable": u.Vector(*spec["turntable"]), "Presets": [int(s) for s in spec["presets"]],
        "Clock": float(spec["clock"]), "Preset": int(spec["preset"]), "DefaultPreset": int(spec["preset"]),
        "DoorSeconds": float(spec["doorSeconds"]),
        "Warm": float(spec["heat"]["warm"]), "Hot": float(spec["heat"]["hot"]), "Burn": float(spec["heat"]["burn"]),  # #2341
        "TextShut": spec["texts"]["shut"], "TextPower": spec["texts"]["power"], "TextEmpty": spec["texts"]["empty"],
        "TextFull": spec["texts"]["full"], "TextRunning": spec["texts"]["running"],
        "TextStopFirst": spec["texts"]["stopFirst"], "TextDone": spec["texts"]["done"],
        **{effect + "Sound": sound for effect, sound in micro_audio.build(PROJECT).items()},  # #2934
    }
    for name, value in values.items():
        oven.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    interaction = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]
    spec = dict(interaction["microwave"])
    door = next((row for row in interaction["storage"] if row["id"] == spec["door"]), None)
    if not door:
        raise RuntimeError("measurements.json has no storage row for the microwave's door " + spec["door"])
    spec["doorSeconds"] = door["seconds"]
    cls = build_blueprint()
    level = PROJECT / "Content/Lunden/Generated/Kitchen/Level_l1007_microwave.umap"
    stamp = level.with_name("build-stamp-microwave.json")
    signature = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP)
    inputs = {"blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_MICROWAVE_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_MICROWAVE_BUILD_OK (unchanged)")
            return
    build_level(cls, spec, signature)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_MICROWAVE_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
