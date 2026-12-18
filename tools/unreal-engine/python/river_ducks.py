"""The web's rigged mallards on Höje å in the derived river level, with their whole baked day (#2345, #2662).

export-river-ducks.js bakes a day of the web's local flock (DuckFlock, each bird's seeded DuckActivity, duckNight's dusk
roost) and the body language of duckmotion.js / ducklife.js into clips (sleep, dabble, preen, shake, take-off).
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
pålägg". The lure (#3179) is not ported: a fed bird keeps to its baked day, so it eats where the hour puts it.
"""
from pathlib import Path

import hashlib
import json

import unreal as u

import duck_audio
import duck_wake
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
SOURCES = (Path(__file__), Path(pp.__file__), Path(say_hud.__file__), Path(duck_audio.__file__), Path(duck_wake.__file__))
ARRAY = "KismetArrayLibrary:"
SEARCH_STEPS = 18  # 2^18 keys: far above a bird's baked day
VARS = {
    "Bird": ACTOR, "Figure": FIGURE, "Sky": ACTOR, "Clips": pp.array(CLIP),
    "Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC), "Yaws": pp.array(pp.ROT), "ClipIds": pp.array(pp.INT),
    "Rates": pp.array(pp.REAL), "Lengths": pp.array(pp.REAL), "ActiveClip": pp.INT, "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT,
    "Hit": pp.BOOL, "Key": pp.INT, "Want": pp.INT, "WantRate": pp.REAL,
    "TakeoffClip": pp.INT, "SleepClip": pp.INT, "IdleClip": pp.INT, "FirstPoseClip": pp.INT,
    "Disturb": pp.REAL, "DisturbSpeed": pp.REAL, "MaxSpeed": pp.REAL, "Height": pp.REAL,
    "CooldownSeconds": pp.REAL, "TakeoffSeconds": pp.REAL, "AlertSeconds": pp.REAL,
    "Takeoff": pp.REAL, "Cooldown": pp.REAL, "Alert": pp.REAL, "Takeoffs": pp.INT,
    "LastPosition": pp.REAL, "Replays": pp.INT,
    # #2939: feeding (src/ducks.js feed, DuckBrain.feed)
    "EatClip": pp.INT, "Eating": pp.REAL, "FeedCooldown": pp.REAL, "QuackCooldown": pp.REAL, "Feeds": pp.INT, "Quacks": pp.INT,
    "FeedReach": pp.REAL, "FeedHeight": pp.REAL, "FeedCooldownSeconds": pp.REAL, "EatSeconds": pp.REAL,
    "QuackCooldownSeconds": pp.REAL, "QuackSound": BP.get_object_reference_type(u.SoundBase.static_class()),
    "PickHalf": pp.VEC, "PickLift": pp.REAL, "DiscoveryId": pp.STRING, "LastRefusal": pp.STRING,
    "TextFed": pp.STRING, "TextChewing": pp.STRING, "TextBread": pp.STRING,
    # #2940: the V wake (duck_wake.py)
    "Wake": duck_wake.COMPONENT, "WakeStrength": pp.REAL, "WakeEase": pp.REAL, "SwimClip": pp.INT, "WakePhaseRate": pp.REAL,
}
FUNCTIONS = ("FindKey", "AdvanceDay", "Startle", "Say", "CountStat", "Refuse", "Feed")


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
            raise RuntimeError(f"The mallard {material.get_name()} lost its vertex-colour plumage")
        materials.append(material.get_path_name())
    if not materials:
        raise RuntimeError("The mallard skeletal mesh has no material slots")
    paths = sorted(ASSETS.list_assets(folder, recursive=True))
    data = {"packages": paths, "plumage": materials, "rig": rig.get_path_name(),
            "clips": [(name, asset.get_path_name(), round(asset.get_play_length(), 4)) for name, asset in clips.items()]}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(paths)


def import_model(glb, folder, model, overrides):
    """Keep glTF COLOR_0 on the skeletal renderer, including both sex-specific plumages."""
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
        raise RuntimeError("The Lunden glTF vertex colour material is required for mallards")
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


def find_key(bp, me):
    """FindKey: Key = the last key whose time is at most Clock (fixed-step binary search, as build_outdoor_cats.py)."""
    g, _ = pp.function(bp, "FindKey")
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times"))
    g.set("Lo", 0)
    g.set("Hi", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=count, B=1)))
    _, done = g.count(1, SEARCH_STEPS)
    g.set("Mid", g.op("Divide_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("Lo"), B=g.get("Hi")), B=1), B=2))
    g.set("Hit", g.op("LessEqual_DoubleDouble", A=g.item(g.get("Times"), g.get("Mid")), B=g.get("Clock")))
    g.set("Lo", g.op("SelectInt", A=g.get("Mid"), B=g.get("Lo"), bPickA=g.get("Hit")))
    g.set("Hi", g.op("SelectInt", A=g.get("Hi"), B=g.op("Subtract_IntInt", A=g.get("Mid"), B=1), bPickA=g.get("Hit")))
    end = g.fork(done, 400)
    end.set("Key", end.get("Lo"))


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
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Bird"), NewLocation=where, NewRotation=turn, bSweep=False, bTeleport=True)
    # #2939: the controller (its Pick box) follows its bird, as the web's pick box (ducks.js update)
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=where, NewRotation=turn, bSweep=False, bTeleport=True)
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
                                                            B=alert), B=eating)))
    duck_wake.graph(g, join, dt)  # #2940
    # Again when the clip stands still: a clip started in the first moments after BeginPlay (the level still streaming
    # in) reports playing but never advances, so a clip time equal to the last tick's plays it again.
    now = g.pure("SkeletalMeshComponent:GetPosition", target=g.get("Figure"))
    stuck = g.op("BooleanOR", A=g.op("EqualEqual_DoubleDouble", A=now, B=g.get("LastPosition")),
                 B=g.op("Not_PreBool", A=g.pure("SkeletalMeshComponent:IsPlaying", target=g.get("Figure"))))
    g.set("Replays", g.op("Add_IntInt", A=g.get("Replays"), B=g.op("SelectInt", A=1, B=0, bPickA=stuck)))
    g.set("ActiveClip", g.op("SelectInt", A=-1, B=g.get("ActiveClip"), bPickA=stuck))
    g.set("LastPosition", g.pure("SkeletalMeshComponent:GetPosition", target=g.get("Figure")))
    g.branch(g.op("NotEqual_IntInt", A=g.get("Want"), B=g.get("ActiveClip")))
    g.set("ActiveClip", g.get("Want"))
    figure = g.get("Figure")
    looping = g.op("NotEqual_IntInt", A=g.get("ActiveClip"), B=g.get("TakeoffClip"))
    g.run("SkeletalMeshComponent:PlayAnimation", figure, NewAnimToPlay=g.item(g.get("Clips"), g.get("ActiveClip")), bLooping=looping)
    g.run("SkeletalMeshComponent:SetPlayRate", g.get("Figure"), Rate=g.get("WantRate"))
    # The take-off plays from its own start; the day's clips start where the hour is inside the key (a late joiner).
    raw = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=g.item(g.get("Times"), g.get("Key"))),
               B=g.get("WantRate"))
    length = g.op("FMax", A=g.item(g.get("Lengths"), g.get("ActiveClip")), B=0.001)
    cycles = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=raw, B=length)))
    into = g.op("Subtract_DoubleDouble", A=raw, B=g.op("Multiply_DoubleDouble", A=cycles, B=length))
    g.run("SkeletalMeshComponent:SetPosition", g.get("Figure"),
          InPos=g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.get("TakeoffSeconds"), B=g.get("Takeoff")), B=into,
                     bPickA=g.op("Greater_DoubleDouble", A=g.get("Takeoff"), B=0.0)), bFireNotifies=False)
    g.set("LastPosition", -1.0)


def startle_graph(bp):
    """Startle: ducks.js update's rush test against the player pawn, then DuckActivity's take-off (none while a resting
    behaviour or the last take-off's cooldown runs)."""
    g, _ = pp.function(bp, "Startle")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    idle = g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=g.get("Cooldown"), B=0.0),
                B=g.op("LessEqual_DoubleDouble", A=g.get("Takeoff"), B=0.0))
    base = g.item(g.get("ClipIds"), g.get("Key"))
    resting = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=base, B=g.get("FirstPoseClip")),
                   B=g.op("NotEqual_IntInt", A=base, B=g.get("SleepClip")))
    g.branch(g.op("BooleanAND", A=idle, B=g.op("Not_PreBool", A=resting)))
    player = g.pure("Actor:K2_GetActorLocation", target=pawn)
    bird = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    d = g.node_of("KismetMathLibrary:BreakVector", InVec=g.op("Subtract_VectorVector", A=bird, B=player))
    v = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:GetVelocity", target=pawn))
    flat = g.op("FMax", A=g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(d, "X"), B=pp.out(d, "X")),
                                                B=g.op("Multiply_DoubleDouble", A=pp.out(d, "Y"), B=pp.out(d, "Y")))), B=0.001)
    dot = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(v, "X"), B=pp.out(d, "X")),
               B=g.op("Multiply_DoubleDouble", A=pp.out(v, "Y"), B=pp.out(d, "Y")))
    toward = g.op("Divide_DoubleDouble", A=dot, B=flat)
    near = g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=flat, B=g.get("Disturb")),
                B=g.op("Less_DoubleDouble", A=g.op("Abs", A=pp.out(d, "Z")), B=g.get("Height")))
    rush = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=toward, B=g.get("DisturbSpeed")),
                B=g.op("Less_DoubleDouble", A=toward, B=g.get("MaxSpeed")))
    g.branch(g.op("BooleanAND", A=near, B=rush))
    g.set("Takeoff", g.get("TakeoffSeconds"))
    g.set("Cooldown", g.get("CooldownSeconds"))
    g.set("Alert", g.op("Add_DoubleDouble", A=g.get("TakeoffSeconds"), B=g.get("AlertSeconds")))
    g.set("Takeoffs", g.op("Add_IntInt", A=g.get("Takeoffs"), B=1))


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
    signature = hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in SOURCES)).hexdigest()
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and ASSETS.get_metadata_tag(existing, GRAPH_TAG) == signature:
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
    startle_graph(bp)
    advance_graph(bp, me, sky_class)
    feed_graph(bp, me)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.set("Sky", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    pick = graph.get("Pick")
    graph.run("BoxComponent:SetBoxExtent", target=pick, InBoxExtent=graph.get("PickHalf"), bUpdateOverlaps=False)
    graph.run("SceneComponent:K2_SetRelativeLocation", target=pick,
              NewLocation=graph.op("MakeVector", X=0.0, Y=0.0, Z=graph.get("PickLift")), bSweep=False, bTeleport=True)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(me + "Startle")
    graph.run(me + "AdvanceDay", Delta=pp.out(tick, "DeltaSeconds"))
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
    control = patrol_class()
    feed = spec["feed"]
    quacks = duck_audio.build(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())), feed["quack"])
    rigs = {zone: clips_in("/Game/Lunden/Generated/" + zone, names) for zone in ZONES}
    take = spec["takeoff"]
    wake = spec["wake"]
    wake_mesh = duck_wake.build_assets(wake)  # #2940
    keys = 0
    for row in spec["birds"]:
        rig, clips = rigs[ZONES[0 if row["female"] else 1]]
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
        figure.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        figure.set_cull_distance(spec["drawDistanceCm"])
        figure.play_animation(clips["sleep"], True)
        patrol = spawner.spawn_actor_from_class(control, points[0], u.Rotator())
        patrol.set_actor_label(f"Mallard day {row['id']}")
        patrol.tags = [u.Name(f"river-duck-patrol:{row['id']}")]
        patrol.set_editor_properties({
            "Bird": bird, "Figure": figure, "Clips": [clips[name] for name in names],
            "Lengths": [clips[name].get_play_length() for name in names],
            "Times": [float(t) for t in day["times"]], "Positions": points, "Yaws": yaws,
            "ClipIds": [int(c) for c in day["clip"]], "Rates": [float(r) for r in day["rate"]], "ActiveClip": -1,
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
            "SwimClip": names.index("swim"), "WakePhaseRate": float(wake["phasePerSecond"])})
        keys += len(day["times"])
    u.log(f"LUNDEN_RIVER_DUCKS_OK {len(spec['birds'])} mallards, {keys} day keys, {len(names)} clips")
