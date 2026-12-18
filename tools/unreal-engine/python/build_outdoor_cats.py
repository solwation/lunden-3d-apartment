"""Place the web's other outdoor cats with a baked day of their own routines on the courtyard interaction level (#2654).

export-outdoor-cats.js bakes each cat's day from the web brain (src/outdoorcatbrain.js schedulePose: its loop, rests and
outings - exploring, stalking with the pounce, chasing a butterfly, climbing a tree, sleeping, washing) for a butterfly
month and a month without butterflies. BP_LundenOutdoorCat plays that day by the shared world clock's hour on the
sky: a fixed-step binary search for the key, then straight interpolation of the position and rotation and the key's clip.
It hides the cat in rain above OUTDOOR_CATS.rain and while snow lies (MPC_LundenVegetation SnowLies, the web's snowLies).
Kanel keeps its own patrol (build_courtyard_cat.py).
#2926: each cat's butterfly (cat_butterflies.py, the zone utekatt-fjarilar) is a static mesh actor the controller flies
along the chases baked with the day (export-outdoor-cats.js flightRows / flightAt: the web brain's own ellipse, height and
heading sums on the day's clock), shown only while a chase has it about and the cat is out, drawn only within the web's
`near` (outdoorcats.js: near only).
Logs LUNDEN_OUTDOOR_CATS_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import snow_cover
import cat_butterflies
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
DAY_VARS = {"Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC), "Rotations": pp.array(pp.ROT), "ClipIds": pp.array(pp.INT),
            "BfStarts": pp.array(pp.REAL), "BfEnds": pp.array(pp.REAL), "BfT0s": pp.array(pp.REAL), "BfT1s": pp.array(pp.REAL),
            "BfCentres": pp.array(pp.VEC), "BfAmps": pp.array(pp.VEC), "BfRates": pp.array(pp.VEC)}
FLIGHT_VARS = ("BfBase", "BfLift", "BfRate", "BfWobble", "BfWobbleRate", "BfRiseIn", "BfRiseOut")  # FLIGHT (cm, rad/s)
VARIABLES = {
    "Cat": ACTOR, "Figure": FIGURE, "Clips": pp.array(ANIMATION), "Sky": ACTOR,
    **DAY_VARS, **{season.capitalize() + name: kind for season in SEASONS for name, kind in DAY_VARS.items()},
    "SummerMonths": pp.array(pp.INT), "MaxRain": pp.REAL, "UseSummer": pp.BOOL, "DayLoaded": pp.BOOL,
    "ActiveClip": pp.INT, "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT,
    "Out": pp.BOOL, "Butterfly": ACTOR, "BfKey": pp.INT, **{name: pp.REAL for name in FLIGHT_VARS},
}
FUNCTIONS = ("LoadDay", "UpdateWeather", "FindKey", "AdvanceDay", "FindBfKey", "AdvanceButterfly")
BUTTERFLY_PHASE = 2.399  # rad between one cat's butterfly and the next (the web's wings follow each cat's own clock)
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


def find_key(bp, name="FindKey", times="Times", result="Key"):
    """FindKey: Key = the last key whose time is at most Clock (fixed-step binary search, no branch inside the loop)."""
    g, _ = pp.function(bp, name)
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get(times))
    g.set("Lo", 0)
    g.set("Hi", op(g, "Max", A=0, B=op(g, "Subtract_IntInt", A=count, B=1)))
    _, done = g.count(1, SEARCH_STEPS)
    g.set("Mid", op(g, "Divide_IntInt", A=op(g, "Add_IntInt", A=op(g, "Add_IntInt", A=g.get("Lo"), B=g.get("Hi")), B=1), B=2))
    g.set("Hit", op(g, "LessEqual_DoubleDouble", A=g.item(g.get(times), g.get("Mid")), B=g.get("Clock")))
    g.set("Lo", op(g, "SelectInt", A=g.get("Mid"), B=g.get("Lo"), bPickA=g.get("Hit")))
    g.set("Hi", op(g, "SelectInt", A=g.get("Hi"), B=op(g, "Subtract_IntInt", A=g.get("Mid"), B=1), bPickA=g.get("Hit")))
    end = g.fork(done, 400)
    end.set(result, end.get("Lo"))


def butterfly_graph(bp):
    """AdvanceButterfly (after AdvanceDay, on its Clock): the butterfly of the chase whose stretch holds the clock, by
    export-outdoor-cats.js flightAt (the ellipse about its centre, the height with its wobble and its rise before and
    after, heading along the ellipse), shown; hidden when no chase has it about or the cat is in (rain, snow)."""
    g, _ = pp.function(bp, "AdvanceButterfly")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Butterfly")))
    hide = [g.branch(g.get("Out")),
            g.branch(op(g, "Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("BfStarts")), B=0))]
    g.run(ME + "FindBfKey")
    key, clock = g.get("BfKey"), g.get("Clock")
    hide.append(g.branch(op(g, "GreaterEqual_DoubleDouble", A=clock, B=g.item(g.get("BfStarts"), key))))
    hide.append(g.branch(op(g, "LessEqual_DoubleDouble", A=clock, B=g.item(g.get("BfEnds"), key))))
    add = lambda a, b: op(g, "Add_DoubleDouble", A=a, B=b)
    mul = lambda a, b: op(g, "Multiply_DoubleDouble", A=a, B=b)
    sub = lambda a, b: op(g, "Subtract_DoubleDouble", A=a, B=b)
    part = lambda v, axis: g.pure("KismetMathLibrary:BreakVector", InVec=v, result=axis)
    t0, t1 = g.item(g.get("BfT0s"), key), g.item(g.get("BfT1s"), key)
    t = sub(op(g, "FClamp", Value=clock, Min=t0, Max=t1), t0)
    centre, amp, rate = (g.item(g.get(name), key) for name in ("BfCentres", "BfAmps", "BfRates"))
    wx, wy = mul(part(rate, "X"), t), mul(part(rate, "Y"), t)
    x = add(part(centre, "X"), mul(part(amp, "X"), op(g, "Sin", A=wx)))
    y = add(part(centre, "Y"), mul(part(amp, "Y"), op(g, "Sin", A=wy)))
    z = add(add(part(centre, "Z"), g.get("BfBase")),
            add(add(mul(g.get("BfLift"), op(g, "Sin", A=add(mul(t, g.get("BfRate")), part(rate, "Z")))),
                    mul(g.get("BfWobble"), op(g, "Sin", A=mul(t, g.get("BfWobbleRate"))))),
                add(mul(g.get("BfRiseIn"), op(g, "FMax", A=sub(t0, clock), B=0.0)),
                    mul(g.get("BfRiseOut"), op(g, "FMax", A=sub(clock, t1), B=0.0)))))
    # its heading: along the ellipse (outdoorcats.js turns bfMesh along its step), the mesh's front toward +X
    yaw = g.pure("KismetMathLibrary:DegAtan2", Y=mul(mul(part(amp, "Y"), part(rate, "Y")), op(g, "Cos", A=wy)),
                 X=mul(mul(part(amp, "X"), part(rate, "X")), op(g, "Cos", A=wx)))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Butterfly"), NewLocation=op(g, "MakeVector", X=x, Y=y, Z=z),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", g.get("Butterfly"), bNewHidden=False)
    for i, pin in enumerate(hide):
        g.fork(pin, 500 + 150 * i).run("Actor:SetActorHiddenInGame", g.get("Butterfly"), bNewHidden=True)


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
    find_key(bp, "FindBfKey", "BfStarts", "BfKey")
    butterfly_graph(bp)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.run(ME + "UpdateWeather")
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="UpdateWeather", Time=1.0, bLooping=True)
    pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    graph.run(ME + "AdvanceDay")
    graph.run(ME + "AdvanceButterfly")
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, "Lunden.OutdoorCatGraph", signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the outdoor cat controller")
    return bp.generated_class()


def day_values(day, flight):
    return {"Times": [float(t) for t in day["times"]], "Positions": [u.Vector(*p) for p in day["cm"]],
            "Rotations": [u.Rotator(roll=r, pitch=0.0, yaw=y) for y, r in zip(day["yaw"], day["roll"], strict=True)],
            "ClipIds": [int(c) for c in day["clip"]],
            "BfStarts": [float(c["start"]) for c in flight], "BfEnds": [float(c["end"]) for c in flight],
            "BfT0s": [float(c["t0"]) for c in flight], "BfT1s": [float(c["t1"]) for c in flight],
            "BfCentres": [u.Vector(*c["centre"]) for c in flight], "BfAmps": [u.Vector(*c["amp"]) for c in flight],
            "BfRates": [u.Vector(*c["rate"]) for c in flight]}


def flight_values(flight):
    """FLIGHT (export-outdoor-cats.js) in cm: the butterfly's height sums."""
    return {"BfBase": 100.0 * flight["base"], "BfLift": 100.0 * flight["lift"], "BfRate": float(flight["rate"]),
            "BfWobble": 100.0 * flight["wobble"], "BfWobbleRate": float(flight["wobbleRate"]),
            "BfRiseIn": 100.0 * flight["riseIn"], "BfRiseOut": 100.0 * flight["riseOut"]}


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
    flights = spec["butterflies"]
    stamp = read_stamp(flights["zone"])
    glb = import_dir / (flights["zone"] + ".glb")
    if not stamp or not glb.is_file() or stamp["export"]["sha256"] != sha256_file(glb):
        raise RuntimeError(f"Import the exact stamped {flights['zone']} assets before placing the butterflies")
    butterflies = cat_butterflies.meshes_in(f"{GENERATED_ROOT}/{flights['zone']}", flights["nodes"])
    controller_class = control_class()
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the courtyard interaction level before adding the outdoor cats")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if any(str(tag).startswith(("outdoor-cat:", "outdoor-cat-day:", "outdoor-cat-butterfly:")) for tag in actor.tags):
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace a previous outdoor cat actor")
    keys = flight_keys = 0
    for n, cat in enumerate(spec["cats"]):
        rig, clips = rigs[cat["name"]]
        days = {season: day_values(cat["days"][season], cat["butterfly"]["days"][season]) for season in SEASONS}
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
        # #2926: its butterfly, hidden until its flight shows it; tiny, so no shadow (the web's mesh casts none)
        butterfly = actors.spawn_actor_from_class(u.StaticMeshActor, start, u.Rotator())
        butterfly.set_actor_label(f"{cat['name']} butterfly")
        butterfly.tags = [u.Name(f"outdoor-cat-butterfly:{cat['name']}")]
        wings = butterfly.static_mesh_component
        wings.set_mobility(u.ComponentMobility.MOVABLE)
        wings.set_static_mesh(butterflies[cat["butterfly"]["node"]])
        wings.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        wings.set_cast_shadow(False)
        wings.set_cull_distance(flights["drawDistanceCm"])
        wings.set_editor_property("bounds_scale", 3.0)  # (the wings hinge out of the mesh's own bounds)
        wings.set_custom_primitive_data_float(0, (n * BUTTERFLY_PHASE) % 6.283)
        butterfly.set_actor_hidden_in_game(True)
        controller = actors.spawn_actor_from_class(controller_class, start, u.Rotator())
        controller.set_actor_label(f"{cat['name']} day")
        controller.tags = [u.Name(f"outdoor-cat-day:{cat['name']}")]
        values = {"Cat": figure_actor, "Figure": figure, "Clips": clips, "SummerMonths": spec["summerMonths"], "Butterfly": butterfly,
                  "MaxRain": spec["dryWeatherMax"], "ActiveClip": -1, **flight_values(flights["flight"])}
        for season in SEASONS:
            values.update({season.capitalize() + name: value for name, value in days[season].items()})
        controller.set_editor_properties(values)
        keys += sum(len(days[s]["Times"]) for s in SEASONS)
        flight_keys += sum(len(days[s]["BfStarts"]) for s in SEASONS)
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated courtyard interaction level")
    u.log(f"LUNDEN_OUTDOOR_CATS_OK {len(spec['cats'])} cats, {keys} schedule keys, {flight_keys} butterfly chases")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Import")
