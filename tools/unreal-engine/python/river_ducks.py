"""The web's rigged mallards on Höje å in the derived river level, with their whole baked day (#2345, #2662).

export-river-ducks.js bakes a day of the web's local flock (DuckFlock, each bird's seeded DuckActivity, duckNight's dusk
roost) and every movement of duckfigure.js into clips (sleep, dabble, upend, preen, shake, take-off). #3554: the birds are
Realism Foundry 3D's mallards, with their plumage in pictures (colour, relief, shine) on the glTF material instance.
BP_LundenRiverDuck plays the day by the shared sky hour (BP_LundenSky.Hour): a fixed-step binary search for the key,
straight interpolation of position and yaw, the key's clip at its play rate and at the clip time the hour gives, so a
player who joins later sees the same bird at the same moment of the same behaviour. The take-off runs live: the player
pawn within takeoff.disturbCm moving toward the bird faster than disturbCmPerSec (below maxCmPerSec, within heightCm)
starts the take-off clip (lift, wing beats) unless a resting behaviour is under way (DuckActivity starts nothing while
one runs), with the web's cooldown; the bird then stays awake for alertSeconds (ducks.js restAlert).

#2939: feeding. BP_LundenRiverDuck is versioned (/Game/Lunden/Outdoor, not Generated) because BPC_LundenHand.TryUse names
it (duck_hand.py). The controller follows its bird, and its Pick box (the web's pick box, DUCKS.pick: blocking only the view
ray) is the hand's target: E on a bird calls Feed(From = the eye), src/ducks.js feed. Within feed.reachCm (across) and
feed.heightCm (up), with a plain slice of bread in the hand (BP_LundenSandwich.FeedBite: the sandwich in the hand without
anything on it, one of its bites), the bird eats for feed.eatSeconds (the eat clip), is not fed again for
feed.cooldownSeconds ("Ankan tuggar"), quacks (duck_audio.py, at most every quackCooldownSeconds), says "Ankan åt en bit
bröd", counts Feeds (the bestiary's `feed`) and bumps the duckFeeds statistic. Without bread: "Håll en brödskiva utan
pålägg". #3179: a slice of bread in the hand lures the birds off their baked day and they come back to it (duck_lure.py).

#2943: the swim stroke is the baked `stroke` clip (the day's swimming, moving bird; a greeting bird's approach keeps the
plain swim clip). The mates' greeting (src/duckkiss.js) is in the baked day: the pair turns, swims bill to bill and parts;
when the hour passes one of the female's `hearts` times, StepGreet bursts the web's five hearts at its point (the ponies'
Burst/StepHearts, paddock_ponies.py, at DUCKS.kiss.heartScale). When the hour passes one of the bird's baked `calls`,
StepCalls quacks (duck_audio.py; no faster than the bird's quack cooldown). StepWings plays sfx.duckWings when the
take-off starts and when it ends (on water with the splash, from the key's `water` flag).
"""
from pathlib import Path

import hashlib
import math
import json

import unreal as u

import clip_fade
import duck_audio
import duck_lure
import duck_wake
import source_parts  # noqa: E402  #3334
import tracked_assets  # noqa: E402
import paddock_ponies
import player_parts as pp
import say_hud
from build_stats import count_function

ZONES = ("river-duck-female", "river-duck-male")
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
PLUMAGE = "M_MallardPlumage"
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
CLIP = BP.get_object_reference_type(u.AnimationAsset.static_class())
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
NAME = "BP_LundenRiverDuck"
DEST = "/Game/Lunden/Outdoor"  # #2939: versioned, the hand names it
CONTROL = DEST + "/" + NAME
GRAPH_TAG = "Lunden.RiverDuckGraph"
SANDWICH = "/Game/Lunden/Kitchen/BP_LundenSandwich"  # build_sandwich.py: the slice of bread in the hand (FeedBite)
OWN = (Path(__file__), Path(duck_audio.__file__), Path(duck_wake.__file__), Path(duck_lure.__file__))
SHARED = (Path(paddock_ponies.__file__), Path(clip_fade.__file__), Path(say_hud.__file__), Path(pp.__file__))  # #3334: the used parts
ARRAY = "KismetArrayLibrary:"
SEARCH_STEPS = 18  # 2^18 keys: far above a bird's baked day
FADE = 0.18  # src/ducks.js update: fadeOut(0.18) / fadeIn(0.18) between the clips (#3194)
SLEEP_EASE = 1.8  # src/config.js DUCK_LIFE.poseEase: the sleep pose's weight eases at dt x 1.8 (#3194)
CLIP_COUNT = 13  # river-duck-day.mjs DUCK_CLIPS (build() checks it)
VARS = {
    "Bird": ACTOR, "Figure": FIGURE, "Sky": ACTOR, "Clips": pp.array(CLIP),
    "Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC), "Yaws": pp.array(pp.ROT), "ClipIds": pp.array(pp.INT),
    "Rates": pp.array(pp.REAL), "Lengths": pp.array(pp.REAL), "ActiveClip": pp.INT, "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT,
    "Hit": pp.BOOL, "Key": pp.INT, "Want": pp.INT, "WantRate": pp.REAL,
    "TakeoffClip": pp.INT, "SleepClip": pp.INT, "IdleClip": pp.INT, "FirstPoseClip": pp.INT,
    "Disturb": pp.REAL, "DisturbSpeed": pp.REAL, "MaxSpeed": pp.REAL, "Height": pp.REAL,
    "CooldownSeconds": pp.REAL, "TakeoffSeconds": pp.REAL, "AlertSeconds": pp.REAL,
    "Takeoff": pp.REAL, "Cooldown": pp.REAL, "Alert": pp.REAL, "Takeoffs": pp.INT,
    "LastPlayer": pp.VEC, "PlayerVel": pp.VEC,  # #3349: the rush measured on the eye's displacement per tick
    **clip_fade.VARS,  # #3194: the clips' times, the shown clip and the sleep overlay for the AnimBlueprint
    # #2939: feeding (src/ducks.js feed, DuckBrain.feed)
    "EatClip": pp.INT, "Eating": pp.REAL, "FeedCooldown": pp.REAL, "QuackCooldown": pp.REAL, "Feeds": pp.INT, "Quacks": pp.INT,
    "FeedReach": pp.REAL, "FeedHeight": pp.REAL, "FeedCooldownSeconds": pp.REAL, "EatSeconds": pp.REAL,
    "QuackCooldownSeconds": pp.REAL, "QuackSound": BP.get_object_reference_type(u.SoundBase.static_class()),
    "PickHalf": pp.VEC, "PickLift": pp.REAL, "DiscoveryId": pp.STRING, "LastRefusal": pp.STRING,
    "TextFed": pp.STRING, "TextChewing": pp.STRING, "TextBread": pp.STRING,
    # #2940: the V wake (duck_wake.py)
    "Wake": duck_wake.COMPONENT, "WakeStrength": pp.REAL, "WakeEase": pp.REAL, "SwimClip": pp.INT, "WakePhaseRate": pp.REAL,
    # #2943: the stroke, the baked calls and greetings, the wing sound
    "StrokeClip": pp.INT, "Water": pp.array(pp.BOOL), "Calls": pp.array(pp.REAL), "CallKey": pp.INT, "LastCall": pp.INT,
    "Called": pp.INT, "HeartTimes": pp.array(pp.REAL), "HeartPoints": pp.array(pp.VEC), "HeartKey": pp.INT, "LastHeart": pp.INT,
    "Greetings": pp.INT, "WingsWater": BP.get_object_reference_type(u.SoundBase.static_class()),
    "WingsLand": BP.get_object_reference_type(u.SoundBase.static_class()), "WasFlying": pp.BOOL, "Wingbeats": pp.INT,
    **duck_lure.VARS,  # #3179
    "Hearts": pp.array(ACTOR), "HeartDir": pp.array(pp.VEC), "HeartFrom": pp.array(pp.VEC), "HeartVel": pp.array(pp.VEC),
    "HeartStart": pp.REAL, "HeartLife": pp.REAL, "HeartStagger": pp.REAL, "HeartCm": pp.REAL, "HeartScale": pp.REAL,
    "HeartsLive": pp.BOOL, "HeartNow": pp.REAL, "HeartDelay": pp.array(pp.REAL), "HeartPhase": pp.array(pp.REAL),
    "HeartFade": pp.REAL, "HeartT": pp.REAL, "HeartWobble": pp.REAL, "HeartOut": pp.REAL, "HeartDrift": pp.REAL,
}
FUNCTIONS = ("FindKey", "AdvanceDay", "Startle", "Say", "CountStat", "Refuse", "Feed", "FindCall", "FindHeart", "StepCalls",
             "StepGreet", "StepWings", "Burst", "StepHearts") + duck_lure.FUNCTIONS


def clips_in(folder, names):
    assets = [ASSETS.load_asset(path) for path in ASSETS.list_assets(folder, recursive=True)]
    rigs = [asset for asset in assets if isinstance(asset, u.SkeletalMesh)]
    if len(rigs) != 1:
        raise RuntimeError(f"Expected one mallard skeletal mesh in {folder}, got {len(rigs)}")
    clips = {}
    zone = folder.rsplit("/", 1)[1]  # Interchange names a clip <zone><clip>, e.g. river-duck-femaleidle
    for name in names:
        candidates = [asset for asset in assets if isinstance(asset, u.AnimSequence) and asset.get_name() == zone + name]
        if len(candidates) != 1:
            raise RuntimeError(f"Expected one mallard {name} clip in {folder}, got {len(candidates)}")
        clips[name] = candidates[0]
    return rigs[0], clips


def plumage_picture(material):
    """#3554: the plumage's colour picture (glTF baseColorTexture) on an imported instance, or None."""
    names = u.MaterialEditingLibrary.get_texture_parameter_names(material.get_base_material())
    for name in names:
        if "basecolor" in str(name).lower().replace("_", "").replace(" ", ""):
            picture = u.MaterialEditingLibrary.get_material_instance_texture_parameter_value(material, name)
            if picture and picture.get_path_name().startswith("/Game/"):
                return picture
    return None


def fingerprint(folder, spec):
    rig, clips = clips_in(folder, [row["name"] for row in spec["clips"]])
    for row in spec["clips"]:
        if abs(clips[row["name"]].get_play_length() - row["seconds"]) > .1:
            raise RuntimeError(f"Imported mallard clip changed duration: {row}")
    materials = []
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant):
            raise RuntimeError("The mallard has a slot without a glTF material instance")
        master = material.get_base_material()
        if not master or master.get_path_name() != f"{folder}/{PLUMAGE}.{PLUMAGE}":
            raise RuntimeError(f"The mallard {material.get_name()} lost its plumage master")
        if not plumage_picture(material):
            raise RuntimeError(f"The mallard {material.get_name()} has no picture of its plumage")
        materials.append(material.get_path_name())
    if not materials:
        raise RuntimeError("The mallard skeletal mesh has no material slots")
    paths = sorted(ASSETS.list_assets(folder, recursive=True))
    data = {"packages": paths, "plumage": materials, "rig": rig.get_path_name(),
            "clips": [(name, asset.get_path_name(), round(asset.get_play_length(), 4)) for name, asset in clips.items()]}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(paths)


def import_model(glb, folder, model, overrides):
    """Import one bird. Its instance keeps the plumage pictures; the Lunden master it shares with the other animals multiplies
    in a vertex colour, which these birds do not have (white)."""
    task = u.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = folder
    task.automated = True
    task.save = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    rig, clips = clips_in(folder, [row["name"] for row in model["clips"]])
    for row in model["clips"]:
        if abs(clips[row["name"]].get_play_length() - row["seconds"]) > .1:
            raise RuntimeError(f"Imported mallard clip changed duration: {row}")
    master = ASSETS.duplicate_asset("/Game/Lunden/Materials/M_LundenGltfVertexColor", folder + "/" + PLUMAGE)
    if not master:
        raise RuntimeError("The Lunden glTF material is required for mallards")
    edit = u.MaterialEditingLibrary
    usage = u.MaterialUsage.MATUSAGE_SKELETAL_MESH
    if not edit.has_material_usage(master, usage):
        edit.set_base_material_usage(master, usage, True)
        edit.recompile_material(master)
    if not ASSETS.save_loaded_asset(master, only_if_is_dirty=False):
        raise RuntimeError("Could not save the mallard plumage master")
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant) or not material.get_path_name().startswith(folder + "/"):
            raise RuntimeError("Expected a zone-local mallard glTF material instance")
        settings = overrides(material)
        edit.set_material_instance_parent(material, master)
        material.set_editor_property("base_property_overrides", settings)
        edit.set_material_usage_override(material, usage, True, True)
        edit.update_material_instance(material)
        if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
            raise RuntimeError("Could not save the mallard plumage")


def find_key(bp, me, name="FindKey", times="Times", key="Key"):
    """FindKey: Key = the last key whose time is at most Clock (fixed-step binary search, as build_outdoor_cats.py).
    #2943: also FindCall (CallKey in Calls) and FindHeart (HeartKey in HeartTimes); 0 when none is due yet."""
    g, _ = pp.function(bp, name)
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get(times))
    g.set("Lo", 0)
    g.set("Hi", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=count, B=1)))
    _, done = g.count(1, SEARCH_STEPS)
    g.set("Mid", g.op("Divide_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("Lo"), B=g.get("Hi")), B=1), B=2))
    g.set("Hit", g.op("LessEqual_DoubleDouble", A=g.item(g.get(times), g.get("Mid")), B=g.get("Clock")))
    g.set("Lo", g.op("SelectInt", A=g.get("Mid"), B=g.get("Lo"), bPickA=g.get("Hit")))
    g.set("Hi", g.op("SelectInt", A=g.get("Hi"), B=g.op("Subtract_IntInt", A=g.get("Mid"), B=1), bPickA=g.get("Hit")))
    end = g.fork(done, 400)
    end.set(key, end.get("Lo"))


def join(g, *pins):
    """One exec line again from several (a Branch on true that every pin enters)."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def advance_graph(bp, me, sky_class):
    """AdvanceDay(Delta): the pose at the sky's hour, and the clip: the take-off while it lasts, idle instead of the
    roost's sleep while the bird is alert, else the key's clip at its rate, positioned where the hour puts it."""
    g, parameters = pp.function(bp, "AdvanceDay", [("Delta", pp.REAL)])
    dt = parameters["Delta"]
    for name in ("Takeoff", "Cooldown", "Alert", "Eating", "FeedCooldown", "QuackCooldown"):
        g.set(name, g.op("FMax", A=g.op("Subtract_DoubleDouble", A=g.get(name), B=dt), B=0.0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    hour = g.op("FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999)
    g.set("Clock", g.op("Multiply_DoubleDouble", A=hour, B=3600.0))
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1))
    g.run(me + "FindKey")
    last = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1)
    key = g.get("Key")
    after = g.op("Min", A=g.op("Add_IntInt", A=key, B=1), B=last)
    times = g.get("Times")
    t0 = g.item(times, key)
    span = g.op("FMax", A=g.op("Subtract_DoubleDouble", A=g.item(times, after), B=t0), B=0.001)
    alpha = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=t0), B=span),
                 Min=0.0, Max=1.0)
    where = g.op("VLerp", A=g.item(g.get("Positions"), key), B=g.item(g.get("Positions"), after), Alpha=alpha)
    turn = g.op("RLerp", A=g.item(g.get("Yaws"), key), B=g.item(g.get("Yaws"), after), Alpha=alpha, bShortestPath=True)
    # #3179: the lure (or the way back to the day) may put the bird elsewhere (duck_lure.py LureStep: At, Yaw)
    g.set("BakedAt", where)
    g.set("BakedYaw", turn)
    g.run(me + "LureStep", Delta=dt)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Bird"), NewLocation=g.get("At"), NewRotation=g.get("Yaw"), bSweep=False, bTeleport=True)
    # #2939: the controller (its Pick box) follows its bird, as the web's pick box (ducks.js update)
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=g.get("At"), NewRotation=g.get("Yaw"), bSweep=False, bTeleport=True)
    base = g.item(g.get("ClipIds"), g.get("Key"))
    alert = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("Alert"), B=0.0),
                 B=g.op("EqualEqual_IntInt", A=base, B=g.get("SleepClip")))
    calm = g.op("SelectInt", A=g.get("IdleClip"), B=base, bPickA=alert)
    flying = g.op("Greater_DoubleDouble", A=g.get("Takeoff"), B=0.0)
    eating = g.op("Greater_DoubleDouble", A=g.get("Eating"), B=0.0)  # #2939: the eat clip while it eats the bread
    fed = g.op("SelectInt", A=g.get("EatClip"), B=calm, bPickA=eating)
    g.set("Want", g.op("SelectInt", A=g.get("TakeoffClip"), B=fed, bPickA=flying))
    g.set("WantRate", g.op("SelectFloat", A=1.0, B=g.item(g.get("Rates"), g.get("Key")),
                           bPickA=g.op("BooleanOR", A=g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("Takeoff"), B=0.0),
                                                            B=alert), B=g.op("BooleanOR", A=eating, B=g.get("Off")))))
    # #3179: off its day the bird shows its own gait (LureWant), the take-off still first
    g.set("Want", g.op("SelectInt", A=g.get("LureWant"), B=g.get("Want"),
                       bPickA=g.op("BooleanAND", A=g.get("Off"), B=g.op("LessEqual_DoubleDouble", A=g.get("Takeoff"), B=0.0))))
    duck_wake.graph(g, join, dt)  # #2940
    # #3194: every clip's time on (the take-off stops at its end), the sleep overlay eased as src/ducks.js sleepWeight
    # (at once to 0 while the bird flies, eats or follows the bread), the shown clip under it (idle while it sleeps)
    clip_fade.advance(g, CLIP_COUNT, dt, once="TakeoffClip")
    busy = g.op("BooleanOR", A=g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("Takeoff"), B=0.0),
                                    B=g.op("Greater_DoubleDouble", A=g.get("Eating"), B=0.0)), B=g.get("Off"))
    sleep = g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.op("EqualEqual_IntInt", A=g.get("Want"), B=g.get("SleepClip")))
    eased = g.op("Add_DoubleDouble", A=g.get("OverlayWeight"), B=g.op("Multiply_DoubleDouble", A=g.op(
        "Subtract_DoubleDouble", A=sleep, B=g.get("OverlayWeight")), B=g.op("FMin", A=g.op("Multiply_DoubleDouble", A=dt, B=SLEEP_EASE), B=1.0)))
    g.set("OverlayWeight", g.op("SelectFloat", A=0.0, B=eased, bPickA=busy))
    g.set("ShowClip", g.op("SelectInt", A=g.get("IdleClip"), B=g.get("Want"),
                           bPickA=g.op("EqualEqual_IntInt", A=g.get("Want"), B=g.get("SleepClip"))))
    g.branch(g.op("NotEqual_IntInt", A=g.get("Want"), B=g.get("ActiveClip")))
    g.set("ActiveClip", g.get("Want"))
    # The take-off plays from its own start; the day's clips start where the hour is inside the key (a late joiner).
    raw = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=g.item(g.get("Times"), g.get("Key"))),
               B=g.get("WantRate"))
    length = g.op("FMax", A=g.item(g.get("Lengths"), g.get("ActiveClip")), B=0.001)
    cycles = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=raw, B=length)))
    into = g.op("Subtract_DoubleDouble", A=raw, B=g.op("Multiply_DoubleDouble", A=cycles, B=length))
    clip_fade.start(g, g.get("ActiveClip"), g.get("WantRate"),
                    g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.get("TakeoffSeconds"), B=g.get("Takeoff")), B=into,
                         bPickA=g.op("Greater_DoubleDouble", A=g.get("Takeoff"), B=0.0)))


def startle_graph(bp):
    """Startle: ducks.js update's rush test against the player pawn: the bird is alert (awake) for alertSeconds, then
    DuckActivity's take-off (none while a resting behaviour or the last take-off's cooldown runs)."""
    g, _ = pp.function(bp, "Startle")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    idle = g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=g.get("Cooldown"), B=0.0),
                B=g.op("LessEqual_DoubleDouble", A=g.get("Takeoff"), B=0.0))
    base = g.item(g.get("ClipIds"), g.get("Key"))
    resting = g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=base, B=g.get("FirstPoseClip")),
                                        B=g.op("NotEqual_IntInt", A=base, B=g.get("SleepClip"))),
                   B=g.op("NotEqual_IntInt", A=base, B=g.get("StrokeClip")))  # #2943: the stroke is swimming
    player = g.pure("Actor:K2_GetActorLocation", target=pawn)
    # #3349: the eye's own displacement per tick, as ducks.js (lastPlayer), not the pawn's velocity: a swimmer is moved by
    # the river swim with MOVE_NONE and no velocity. The first tick (from the origin) and a teleport exceed MaxSpeed.
    step = g.op("Subtract_VectorVector", A=player, B=g.get("LastPlayer"))
    g.set("PlayerVel", g.op("Divide_VectorFloat", A=step, B=g.op("FMax", A=g.pure("GameplayStatics:GetWorldDeltaSeconds"), B=0.0001)))
    g.set("LastPlayer", player)
    bird = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    d = g.node_of("KismetMathLibrary:BreakVector", InVec=g.op("Subtract_VectorVector", A=bird, B=player))
    v = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("PlayerVel"))
    flat = g.op("FMax", A=g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(d, "X"), B=pp.out(d, "X")),
                                                B=g.op("Multiply_DoubleDouble", A=pp.out(d, "Y"), B=pp.out(d, "Y")))), B=0.001)
    dot = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(v, "X"), B=pp.out(d, "X")),
               B=g.op("Multiply_DoubleDouble", A=pp.out(v, "Y"), B=pp.out(d, "Y")))
    toward = g.op("Divide_DoubleDouble", A=dot, B=flat)
    near = g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=flat, B=g.get("Disturb")),
                B=g.op("Less_DoubleDouble", A=g.op("Abs", A=pp.out(d, "Z")), B=g.get("Height")))
    rush = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=toward, B=g.get("DisturbSpeed")),
                B=g.op("Less_DoubleDouble", A=toward, B=g.get("MaxSpeed")))
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=near, B=rush),
                  B=g.op("Not_PreBool", A=g.get("Luring"))))  # #3179: the web's rush needs no bread (`!food`)
    # #2345: a rush wakes the bird even when no take-off can start (ducks.js: restAlert = DUCK_LIFE.alert on every
    # disturbance, before DuckActivity decides on the take-off), so a roosting bird stays up for alertSeconds
    g.set("Alert", g.op("FMax", A=g.get("Alert"), B=g.get("AlertSeconds")))
    g.branch(g.op("BooleanAND", A=idle, B=g.op("Not_PreBool", A=resting)))
    g.set("Takeoff", g.get("TakeoffSeconds"))
    g.set("Cooldown", g.get("CooldownSeconds"))
    g.set("Alert", g.op("Add_DoubleDouble", A=g.get("TakeoffSeconds"), B=g.get("AlertSeconds")))
    g.set("Takeoffs", g.op("Add_IntInt", A=g.get("Takeoffs"), B=1))


def due(g, find, times, key, last, me):
    """#2943: after Find<times>: the index of the last event at most Clock (-1 before the first), and whether the hour
    has just passed the next one (one step on from the last tick's; a jump of the hour or midnight passes none)."""
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get(times)), B=0))
    g.run(me + find)
    passed = g.op("LessEqual_DoubleDouble", A=g.item(g.get(times), g.get(key)), B=g.get("Clock"))
    g.set(key, g.op("SelectInt", A=g.get(key), B=-1, bPickA=passed))
    fresh = g.op("EqualEqual_IntInt", A=g.get(key), B=g.op("Add_IntInt", A=g.get(last), B=1))
    g.set("Hit", g.op("BooleanAND", A=fresh, B=g.op("GreaterEqual_IntInt", A=g.get(key), B=0)))
    g.set(last, g.get(key))
    g.branch(g.get("Hit"))


def voices_graph(bp, me):
    """#2943: StepCalls (a baked call: the quack), StepGreet (a greeting's hearts) and StepWings (sfx.duckWings when the
    take-off starts and ends), after AdvanceDay has set Clock and Key."""
    g, _ = pp.function(bp, "StepCalls")
    due(g, "FindCall", "Calls", "CallKey", "LastCall", me)
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("QuackCooldown"), B=0.0))
    g.set("QuackCooldown", g.get("QuackCooldownSeconds"))
    g.set("Called", g.op("Add_IntInt", A=g.get("Called"), B=1))
    bird = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("QuackSound"),
          Location=g.op("Add_VectorVector", A=bird, B=g.op("MakeVector", X=0, Y=0, Z=50)))

    g, _ = pp.function(bp, "StepGreet")
    due(g, "FindHeart", "HeartTimes", "HeartKey", "LastHeart", me)
    g.set("Greetings", g.op("Add_IntInt", A=g.get("Greetings"), B=1))
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Hearts")), B=0))
    g.run(me + "Burst", At=g.item(g.get("HeartPoints"), g.get("HeartKey")))

    g, _ = pp.function(bp, "StepWings")
    flying = g.op("Greater_DoubleDouble", A=g.get("Takeoff"), B=0.0)
    g.branch(g.op("NotEqual_BoolBool", A=flying, B=g.get("WasFlying")))  # (before the Set: a pure node reads it late)
    g.set("WasFlying", g.op("Greater_DoubleDouble", A=g.get("Takeoff"), B=0.0))
    g.set("Wingbeats", g.op("Add_IntInt", A=g.get("Wingbeats"), B=1))
    wet = g.op("BooleanAND", A=g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Water")), B=g.get("Key")),
               B=g.item(g.get("Water"), g.op("Min", A=g.get("Key"),
                                             B=g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Water")), B=1)))))
    land = g.branch(wet)
    for h, sound in ((g, "WingsWater"), (g.fork(land, 300), "WingsLand")):
        bird = h.pure("Actor:K2_GetActorLocation", target=h.get("Bird"))
        h.run("GameplayStatics:PlaySoundAtLocation", Sound=h.get(sound),
              Location=h.op("Add_VectorVector", A=bird, B=h.op("MakeVector", X=0, Y=0, Z=30)))


def feed_graph(bp, me):
    """Feed(From): src/ducks.js feed from the eye at From (the hand's E on the Pick box)."""
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(me + "Say", Text=p["Text"])

    g, p = pp.function(bp, "Feed", [("From", pp.VEC)], [("Fed", pp.BOOL)])
    g.set("LastRefusal", "")
    chewing = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("FeedCooldown"), B=0.0))
    bird = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    d = g.node_of("KismetMathLibrary:BreakVector", InVec=g.op("Subtract_VectorVector", A=bird, B=p["From"]))
    across = g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(d, "X"), B=pp.out(d, "X")),
                                 B=g.op("Multiply_DoubleDouble", A=pp.out(d, "Y"), B=pp.out(d, "Y"))))
    near = g.branch(g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=across, B=g.get("FeedReach")),
                         B=g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=pp.out(d, "Z")), B=g.get("FeedHeight"))))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(SANDWICH))
    none = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    sandwich = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(SANDWICH)))
    bite = g.run(pp.class_path(SANDWICH) + ":FeedBite", target=sandwich)
    bread = g.branch(pp.out(bite, "Given"))
    g.set("Eating", g.get("EatSeconds"))
    g.set("FeedCooldown", g.get("FeedCooldownSeconds"))
    g.set("Feeds", g.op("Add_IntInt", A=g.get("Feeds"), B=1))
    g.run(me + "CountStat", Key="duckFeeds", Amount=1)  # src/main.js ducks.onFeed: bump('duckFeeds')
    g.run(me + "Say", Text=g.get("TextFed"))
    quiet = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("QuackCooldown"), B=0.0))
    g.set("QuackCooldown", g.get("QuackCooldownSeconds"))
    g.set("Quacks", g.op("Add_IntInt", A=g.get("Quacks"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("QuackSound"),
          Location=g.op("Add_VectorVector", A=bird, B=g.op("MakeVector", X=0, Y=0, Z=50)))
    g.ret(Fed=True)
    g.fork(quiet, 300).ret(Fed=True)
    for branch, y in ((bread, 600), (none, 750)):
        h = g.fork(branch, y)
        h.run(me + "Refuse", Text=h.get("TextBread"))
        h.ret(Fed=False)
    g.fork(near, 900).ret(Fed=False)
    h = g.fork(chewing, 1050)
    h.run(me + "Refuse", Text=h.get("TextChewing"))
    h.ret(Fed=False)


def pick_box(bp):
    """The Pick BoxComponent: query only, blocks the Visibility channel (the hand's view ray) and nothing else."""
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get("Pick")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=u.BoxComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Pick")):
            raise RuntimeError(f"Could not add the mallard's Pick box: {reason}")
    box = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    box.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    box.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    box.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
    box.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
    box.set_editor_property("hidden_in_game", True)
    root = lib.get_object(sub.k2_find_subobject_data_from_handle(by_name.get("DefaultSceneRoot", handles[0])))
    root.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    box.set_editor_property("mobility", u.ComponentMobility.MOVABLE)


def patrol_class():
    signature = source_parts.signature(OWN, SHARED)
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and source_parts.matches(CONTROL, ASSETS.get_metadata_tag(existing, GRAPH_TAG), signature):
        return existing.generated_class()
    if existing and tracked_assets.keep_committed(CONTROL, ASSETS.get_metadata_tag(existing, GRAPH_TAG), signature, "river ducks"):  # #3198
        return existing.generated_class()
    if existing:
        pp.events(existing)
        for name in FUNCTIONS:
            if BP.find_graph(existing, name):
                BP.remove_function_graph(existing, name)
        bp = existing
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DEST, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the mallard day controller")
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the mallards' clock")
    if not u.load_class(None, pp.class_path(SANDWICH)):
        raise RuntimeError("Build the sandwich (build_sandwich.py) before the mallards: they eat its bread (#2939)")
    me = pp.class_path(CONTROL) + ":"
    pick_box(bp)
    pp.variables(bp, VARS)
    for prop in VARS:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    pp.compiled(bp)
    say_hud.build(bp)
    count_function(bp)
    find_key(bp, me)
    duck_lure.grid_functions(bp, me)  # #3179
    duck_lure.try_step(bp, me)
    duck_lure.lure_step(bp, me, SANDWICH)
    find_key(bp, me, "FindCall", "Calls", "CallKey")  # #2943
    find_key(bp, me, "FindHeart", "HeartTimes", "HeartKey")
    paddock_ponies.burst(bp)
    paddock_ponies.step_hearts(bp)
    voices_graph(bp, me)
    startle_graph(bp)
    advance_graph(bp, me, sky_class)
    feed_graph(bp, me)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.set("Sky", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    clip_fade.own(graph, graph.get("Bird"))  # #3194: the bird's AnimBlueprint reads this controller
    pick = graph.get("Pick")
    graph.run("BoxComponent:SetBoxExtent", target=pick, InBoxExtent=graph.get("PickHalf"), bUpdateOverlaps=False)
    graph.run("SceneComponent:K2_SetRelativeLocation", target=pick,
              NewLocation=graph.op("MakeVector", X=0.0, Y=0.0, Z=graph.get("PickLift")), bSweep=False, bTeleport=True)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(me + "Startle")
    graph.run(me + "AdvanceDay", Delta=pp.out(tick, "DeltaSeconds"))
    for step in ("StepCalls", "StepGreet", "StepWings", "StepHearts"):  # #2943
        graph.run(me + step)
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, GRAPH_TAG, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the mallard day controller")
    return bp.generated_class()


def build(spec, folder, spawner):
    if not spec:
        return
    if spec.get("version") != 2:
        raise RuntimeError("measurements.json site.riverDucks predates the baked day (#2662): export again")
    names = spec["clipNames"]
    if len(names) != CLIP_COUNT:
        raise RuntimeError(f"measurements.json site.riverDucks has {len(names)} clips, river_ducks.py CLIP_COUNT {CLIP_COUNT}")
    control = patrol_class()
    feed = spec["feed"]
    if "greet" not in spec or "wings" not in spec or any("calls" not in row for row in spec["birds"]):
        raise RuntimeError("measurements.json site.riverDucks predates the calls and greetings (#2943): export again")
    quacks = duck_audio.build(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())), feed["quack"], spec["wings"])
    greet = spec["greet"]
    lure = spec.get("lure")
    if not lure:
        raise RuntimeError("measurements.json site.riverDucks predates the lure (#3179): export again")
    heart, plane = paddock_ponies.heart_material(), ASSETS.load_asset(paddock_ponies.PLANE)
    directions = [u.Vector(math.sin(i * 2.39996), math.cos(i * 2.39996), 0) for i in range(greet["hearts"])]
    rigs = {zone: clips_in("/Game/Lunden/Generated/" + zone, names) for zone in ZONES}
    # #3194: one AnimBlueprint per skeleton (clip_fade.py): the clips cross-faded in FADE s, the sleep eased over them
    looks = {zone: clip_fade.anim_blueprint(f"{folder}/ABP_LundenRiverDuck_{zone.replace('-', '_')}", rig,
                                            [clips[n] for n in names], CONTROL, FADE, overlay=names.index("sleep"))
             for zone, (rig, clips) in rigs.items()}
    take = spec["takeoff"]
    wake = spec["wake"]
    wake_mesh = duck_wake.build_assets(wake)  # #2940
    keys = 0
    for row in spec["birds"]:
        zone = ZONES[0 if row["female"] else 1]
        rig, clips = rigs[zone]
        day = row["day"]
        points = [u.Vector(*cm) for cm in day["cm"]]
        # Interchange points the web's source nose (+z) along local Unreal +Y.
        yaws = [u.Rotator(yaw=yaw - 90) for yaw in day["yaw"]]
        bird = spawner.spawn_actor_from_class(u.SkeletalMeshActor, points[0], yaws[0])
        bird.set_actor_label(f"Mallard {row['id']}")
        bird.tags = [u.Name(f"river-duck:{row['id']}"), u.Name(f"river-duck-pair:{row['pair']}")]
        figure = bird.skeletal_mesh_component
        figure.set_skeletal_mesh_asset(rig)
        figure.set_mobility(u.ComponentMobility.MOVABLE)
        figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        figure.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
        figure.set_anim_instance_class(looks[zone])
        figure.set_cull_distance(spec["drawDistanceCm"])
        hearts = []
        for i in range(greet["hearts"] if row["hearts"] else 0):  # #2943: the female bursts the pair's hearts
            h = spawner.spawn_actor_from_class(u.StaticMeshActor, points[0], u.Rotator())
            h.set_actor_label(f"Mallard hearts {row['id']} {i}")
            h.tags = [u.Name(f"river-duck-heart:{row['id']}")]
            c = h.static_mesh_component
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_static_mesh(plane)
            c.set_material(0, heart)
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_editor_property("cast_shadow", False)
            h.set_actor_scale3d(u.Vector(.001, .001, .001))
            h.set_actor_hidden_in_game(True)
            hearts.append(h)
        count = len(hearts)
        patrol = spawner.spawn_actor_from_class(control, points[0], u.Rotator())
        patrol.set_actor_label(f"Mallard day {row['id']}")
        patrol.tags = [u.Name(f"river-duck-patrol:{row['id']}")]
        patrol.set_editor_properties({
            "Bird": bird, "Figure": figure, "Clips": [clips[name] for name in names],
            "Lengths": [clips[name].get_play_length() for name in names],
            "Times": [float(t) for t in day["times"]], "Positions": points, "Yaws": yaws,
            "ClipIds": [int(c) for c in day["clip"]], "Rates": [float(r) for r in day["rate"]], "ActiveClip": -1,
            "ClipTimes": [0.0] * len(names), "ClipRates": [1.0] * len(names), "ShowClip": names.index("idle"),
            "TakeoffClip": names.index("takeoff"), "SleepClip": names.index("sleep"), "IdleClip": names.index("idle"),
            "FirstPoseClip": names.index("sleep"), "Disturb": take["disturbCm"], "DisturbSpeed": take["disturbCmPerSec"],
            "MaxSpeed": take["maxCmPerSec"], "Height": take["heightCm"], "CooldownSeconds": take["cooldownSeconds"],
            "TakeoffSeconds": take["seconds"], "AlertSeconds": take["alertSeconds"],
            # #2939: feeding
            "EatClip": names.index("eat"), "FeedReach": float(feed["reachCm"]), "FeedHeight": float(feed["heightCm"]),
            "FeedCooldownSeconds": float(feed["cooldownSeconds"]), "EatSeconds": float(feed["eatSeconds"]),
            "QuackCooldownSeconds": float(feed["quackCooldownSeconds"]), "QuackSound": quacks[bool(row["female"])],
            "PickHalf": u.Vector(*[c / 2 for c in feed["pickCm"]]), "PickLift": float(feed["pickLiftCm"]),
            "DiscoveryId": "duck:female" if row["female"] else "duck:male", "TextFed": feed["texts"]["fed"],
            "TextChewing": feed["texts"]["chewing"], "TextBread": feed["texts"]["bread"],
            # #2940: the V wake
            "Wake": duck_wake.attach(spawner, bird, wake_mesh, wake, spec["drawDistanceCm"]), "WakeEase": float(wake["ease"]),
            "SwimClip": names.index("swim"), "WakePhaseRate": float(wake["phasePerSecond"]),
            # #2943: the stroke, calls, greetings and wings
            "StrokeClip": names.index("stroke"), "Water": [bool(w) for w in day["water"]],
            "Calls": [float(t) for t in row["calls"]], "LastCall": -2, "HeartTimes": [float(t) for t in row["hearts"]],
            "HeartPoints": [u.Vector(*cm) for cm in row["heartCm"]], "LastHeart": -2,
            "WingsWater": quacks[("wings", True)], "WingsLand": quacks[("wings", False)],
            "Hearts": hearts, "HeartDir": directions[:count], "HeartFrom": [u.Vector() for _ in range(count)],
            "HeartVel": [u.Vector() for _ in range(count)], "HeartLife": float(greet["lifeSeconds"]),
            "HeartStagger": float(greet["staggerSeconds"]), "HeartDelay": [i * greet["staggerSeconds"] for i in range(count)],
            "HeartPhase": [float(i) for i in range(count)], "HeartCm": float(greet["heartCm"]),
            "HeartScale": float(greet["heartScale"]), "HeartsLive": False,
            # #3179: the lure
            **duck_lure.properties(lure, names, points[0], yaws[0])})
        keys += len(day["times"])
    u.log(f"LUNDEN_RIVER_DUCKS_OK {len(spec['birds'])} mallards, {keys} day keys, {len(names)} clips")
