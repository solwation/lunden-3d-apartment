"""Place the web's other outdoor cats with a baked day of their own routines on the courtyard interaction level (#2654).

export-outdoor-cats.js bakes each cat's day from the web brain (src/outdoorcatbrain.js schedulePose: its loop, rests and
outings - exploring, stalking with the pounce, chasing a butterfly, climbing a tree, sleeping, washing) for a butterfly
month and a month without butterflies. BP_LundenOutdoorCat plays that day by the shared world clock's hour on the
sky: a fixed-step binary search for the key, then straight interpolation of the position and rotation and the key's clip.
It hides the cat in rain above OUTDOOR_CATS.rain and while snow lies (MPC_LundenVegetation SnowLies, the web's snowLies).
Kanel keeps its own patrol (build_courtyard_cat.py). Logs LUNDEN_OUTDOOR_CATS_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import snow_cover
from import_world import GENERATED_ROOT, read_stamp, sha256_file
from import_courtyard_cat import model_assets

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
DEST = "/Game/Lunden/Generated/OutdoorCats"
CONTROL = DEST + "/BP_LundenOutdoorCat"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
ME = pp.class_path(CONTROL) + ":"
ARRAY = "KismetArrayLibrary:"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
ANIMATION = BP.get_object_reference_type(u.AnimationAsset.static_class())
SEASONS = ("summer", "spring")
DAY_VARS = {"Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC), "Rotations": pp.array(pp.ROT), "ClipIds": pp.array(pp.INT)}
VARIABLES = {
    "Cat": ACTOR, "Figure": FIGURE, "Clips": pp.array(ANIMATION), "Sky": ACTOR,
    **DAY_VARS, **{season.capitalize() + name: kind for season in SEASONS for name, kind in DAY_VARS.items()},
    "SummerMonths": pp.array(pp.INT), "MaxRain": pp.REAL, "UseSummer": pp.BOOL, "DayLoaded": pp.BOOL,
    "ActiveClip": pp.INT, "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT,
    "Out": pp.BOOL,
}
FUNCTIONS = ("LoadDay", "UpdateWeather", "FindKey", "AdvanceDay")
SEARCH_STEPS = 18  # 2^18 keys: far above the densest baked day


def op(g, name, **args):
    return g.op(name, **args)


def load_day(bp):
    """LoadDay: the active day's arrays become the summer or the spring day (a copy, only when the season changes)."""
    g, _ = pp.function(bp, "LoadDay")
    rest = g.branch(g.get("UseSummer"))
    for name in DAY_VARS:
        g.set(name, g.get("Summer" + name))
    other = g.fork(rest, 300)
    for name in DAY_VARS:
        other.set(name, other.get("Spring" + name))
    for chain in (g, other):
        chain.set("DayLoaded", True)
        chain.set("ActiveClip", -1)


def weather_graph(bp, sky_class):
    """UpdateWeather (every second): the season's day, and out only when dry and no snow lies (outdoorcats.js isOut)."""
    g, _ = pp.function(bp, "UpdateWeather")
    find = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    g.set("Sky", find)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    summer = g.pure(ARRAY + "Array_Contains", TargetArray=g.get("SummerMonths"), ItemToFind=g.get("Month", SKY, sky))
    changed = op(g, "BooleanOR", A=op(g, "Not_PreBool", A=g.get("DayLoaded")),
                 B=op(g, "NotEqual_BoolBool", A=summer, B=g.get("UseSummer")))
    snow = g.pure("KismetMaterialLibrary:GetScalarParameterValue",
                  Collection=snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1], ParameterName="SnowLies")
    dry = op(g, "LessEqual_DoubleDouble", A=g.get("Rain", SKY, sky), B=g.get("MaxRain"))
    g.set("Out", op(g, "BooleanAND", A=dry, B=op(g, "Less_DoubleDouble", A=snow, B=0.5)))
    g.run("Actor:SetActorHiddenInGame", g.get("Cat"), bNewHidden=op(g, "Not_PreBool", A=g.get("Out")))
    g.branch(changed)
    g.set("UseSummer", summer)
    g.run(ME + "LoadDay")


def find_key(bp):
    """FindKey: Key = the last key whose time is at most Clock (fixed-step binary search, no branch inside the loop)."""
    g, _ = pp.function(bp, "FindKey")
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times"))
    g.set("Lo", 0)
    g.set("Hi", op(g, "Max", A=0, B=op(g, "Subtract_IntInt", A=count, B=1)))
    _, done = g.count(1, SEARCH_STEPS)
    g.set("Mid", op(g, "Divide_IntInt", A=op(g, "Add_IntInt", A=op(g, "Add_IntInt", A=g.get("Lo"), B=g.get("Hi")), B=1), B=2))
    g.set("Hit", op(g, "LessEqual_DoubleDouble", A=g.item(g.get("Times"), g.get("Mid")), B=g.get("Clock")))
    g.set("Lo", op(g, "SelectInt", A=g.get("Mid"), B=g.get("Lo"), bPickA=g.get("Hit")))
    g.set("Hi", op(g, "SelectInt", A=g.get("Hi"), B=op(g, "Subtract_IntInt", A=g.get("Mid"), B=1), bPickA=g.get("Hit")))
    end = g.fork(done, 400)
    end.set("Key", end.get("Lo"))


def advance_graph(bp, sky_class):
    """AdvanceDay: the pose at the sky's hour between the key and the next one, and the key's clip."""
    g, _ = pp.function(bp, "AdvanceDay")
    g.branch(op(g, "BooleanAND", A=g.get("DayLoaded"), B=g.get("Out")))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    hour = op(g, "FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999)
    g.set("Clock", op(g, "Multiply_DoubleDouble", A=hour, B=3600.0))
    g.branch(op(g, "Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1))
    g.run(ME + "FindKey")
    last = op(g, "Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1)
    key = g.get("Key")
    after = op(g, "Min", A=op(g, "Add_IntInt", A=key, B=1), B=last)
    times = g.get("Times")
    t0 = g.item(times, key)
    span = op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.item(times, after), B=t0), B=0.001)
    alpha = op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=g.get("Clock"), B=t0), B=span),
               Min=0.0, Max=1.0)
    positions, rotations = g.get("Positions"), g.get("Rotations")
    where = op(g, "VLerp", A=g.item(positions, key), B=g.item(positions, after), Alpha=alpha)
    turn = op(g, "RLerp", A=g.item(rotations, key), B=g.item(rotations, after), Alpha=alpha, bShortestPath=True)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cat"), NewLocation=where, NewRotation=turn, bSweep=False, bTeleport=True)
    clip = g.item(g.get("ClipIds"), g.get("Key"))
    g.branch(op(g, "NotEqual_IntInt", A=clip, B=g.get("ActiveClip")))
    g.set("ActiveClip", g.item(g.get("ClipIds"), g.get("Key")))
    g.run("SkeletalMeshComponent:PlayAnimation", g.get("Figure"),
          NewAnimToPlay=g.item(g.get("Clips"), g.get("ActiveClip")), bLooping=True)


def control_class():
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and ASSETS.get_metadata_tag(existing, "Lunden.OutdoorCatGraph") == signature:
        return existing.generated_class()
    if existing:
        pp.events(existing)
        for name in FUNCTIONS:
            BP.remove_function_graph(existing, name)
        bp = existing
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], DEST, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the outdoor cat controller")
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the outdoor cats' clock and weather")
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    load_day(bp)
    weather_graph(bp, sky_class)
    find_key(bp)
    advance_graph(bp, sky_class)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.run(ME + "UpdateWeather")
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="UpdateWeather", Time=1.0, bLooping=True)
    pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    graph.run(ME + "AdvanceDay")
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, "Lunden.OutdoorCatGraph", signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the outdoor cat controller")
    return bp.generated_class()


def day_values(day):
    return {"Times": [float(t) for t in day["times"]], "Positions": [u.Vector(*p) for p in day["cm"]],
            "Rotations": [u.Rotator(roll=r, pitch=0.0, yaw=y) for y, r in zip(day["yaw"], day["roll"], strict=True)],
            "ClipIds": [int(c) for c in day["clip"]]}


def build(import_dir):
    spec = json.loads((import_dir / "measurements.json").read_text(encoding="utf-8"))["interaction"].get("outdoorCats")
    if not spec:
        u.log("LUNDEN_OUTDOOR_CATS skipped, not part of this export")
        return
    rigs = {}
    for cat in spec["cats"]:
        stamp = read_stamp(cat["zone"])
        glb = import_dir / (cat["zone"] + ".glb")
        if not stamp or not glb.is_file() or stamp["export"]["sha256"] != sha256_file(glb):
            raise RuntimeError(f"Import the exact stamped {cat['zone']} assets before placing {cat['name']}")
        rig, clips, _ = model_assets(f"{GENERATED_ROOT}/{cat['zone']}", cat)
        rigs[cat["name"]] = (rig, clips)
    controller_class = control_class()
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the courtyard interaction level before adding the outdoor cats")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if any(str(tag).startswith(("outdoor-cat:", "outdoor-cat-day:")) for tag in actor.tags):
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace a previous outdoor cat actor")
    keys = 0
    for cat in spec["cats"]:
        rig, clips = rigs[cat["name"]]
        days = {season: day_values(cat["days"][season]) for season in SEASONS}
        start, turn = days["summer"]["Positions"][0], days["summer"]["Rotations"][0]
        figure_actor = actors.spawn_actor_from_class(u.SkeletalMeshActor, start, turn)
        figure_actor.set_actor_label(cat["name"])
        figure_actor.tags = [u.Name(f"outdoor-cat:{cat['name']}"), u.Name(f"cat-breed:{cat['breed']}"),
                             u.Name(f"cat-coat:{cat['coat']}"), u.Name(f"cat-area:{cat['area']}")]
        figure = figure_actor.skeletal_mesh_component
        figure.set_skeletal_mesh_asset(rig)
        figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        figure.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        figure.set_mobility(u.ComponentMobility.MOVABLE)
        figure.set_cull_distance(spec["drawDistanceCm"])
        figure.play_animation(clips[spec["clipNames"].index("Look")], True)
        controller = actors.spawn_actor_from_class(controller_class, start, u.Rotator())
        controller.set_actor_label(f"{cat['name']} day")
        controller.tags = [u.Name(f"outdoor-cat-day:{cat['name']}")]
        values = {"Cat": figure_actor, "Figure": figure, "Clips": clips, "SummerMonths": spec["summerMonths"],
                  "MaxRain": spec["dryWeatherMax"], "ActiveClip": -1}
        for season in SEASONS:
            values.update({season.capitalize() + name: value for name, value in days[season].items()})
        controller.set_editor_properties(values)
        keys += sum(len(days[s]["Times"]) for s in SEASONS)
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated courtyard interaction level")
    u.log(f"LUNDEN_OUTDOOR_CATS_OK {len(spec['cats'])} cats, {keys} schedule keys")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Import")
