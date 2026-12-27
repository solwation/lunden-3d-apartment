"""The web's ten squirrels in the derived site level, each with its whole baked summer day (#2345, #2663).

export-squirrels.js runs the web's own Squirrels (src/squirrels.js) on the export's site: the tree graph with every
tree's climbing frame (src/squirrelclimb.js, the trunk and main limbs as foliage.js draws them), the NutField and each
animal's SquirrelBrain, with nobody near. Its day holds the climbs up and down the trunks in a spiral, the runs along the
limbs and the hops between crowns, the ground trips (foraging, fetching and eating nuts, burying and digging, chases),
the journeys through the valley and the night in the drey. The export keeps the drey, the morning and the evening and
repeats one 15-30 min stretch of the squirrel's own day in between (loopDay, ~20x fewer keys than the whole day; #2952).
BP_LundenSquirrel plays that day by the shared sky hour
(BP_LundenSky.Hour): a fixed-step binary search for the key, straight interpolation of the haunch's place and the body's
turn, the key's clip at its rate and at the clip time the hour gives, so a player who joins later sees the same
squirrel on the same trunk. In the drey and while snow lies (MPC_LundenVegetation SnowLies, the web's winterMonth) the
squirrel is hidden. #2946: near a web player who leads the room's shared squirrels the actor follows that player's
squirrels instead (squirrel_share.py). #2947: a player who runs or rises near one on the ground frightens it up a trunk
(squirrel_scare.py); a crouched, still player with a nut lures one to the hand and it takes the nut
(squirrel_feed.py); a squirrel carrying a nut shows it in its mouth or paws (squirrel_carry.py).
#3350: one baked day per season (site.squirrels.seasons: summer's `day`, then each animal's seasonDays), one after the
other in the same arrays, season k's times shifted by k x DAY; AdvanceDay picks the season of the sky's month
(SeasonOfMonth), adds its DayBase to the hour's clock and takes its loop (LoopStarts / LoopLengths / LoopUntils, shifted
as the times). The scare's and the lure's trunks are the season's own climbs (squirrel_scare.py InSeason).
Logs LUNDEN_SQUIRRELS_OK.
"""

import hashlib
import json
from pathlib import Path

import unreal as u

import player_parts as pp
import snow_cover
import squirrel_carry
import squirrel_feed
import squirrel_motion
import squirrel_scare
import squirrel_share
from river_ducks import clips_in

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
COAT = "M_SquirrelCoat"
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
CLIP = BP.get_object_reference_type(u.AnimationAsset.static_class())
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
NAME = "BP_LundenSquirrel"
ARRAY = "KismetArrayLibrary:"
DAY = 86400.0  # s: export-squirrels.js DAY; season k's keys start at k x DAY (#3350)
SEARCH_STEPS = 18  # 2^18 keys: far above a squirrel's baked day
VARS = {
    "Animal": ACTOR, "Figure": FIGURE, "Sky": ACTOR, "Clips": pp.array(CLIP),
    "Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC), "Rotations": pp.array(pp.ROT), "ClipIds": pp.array(pp.INT),
    "Rates": pp.array(pp.REAL), "Lengths": pp.array(pp.REAL), "ActiveClip": pp.INT, "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT,
    "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT, "Want": pp.INT, "Out": pp.BOOL, "Snow": pp.BOOL,
    "LoopStart": pp.REAL, "LoopLength": pp.REAL, "LoopUntil": pp.REAL,
    "LoopStarts": pp.array(pp.REAL), "LoopLengths": pp.array(pp.REAL), "LoopUntils": pp.array(pp.REAL),
    "SeasonOfMonth": pp.array(pp.INT), "Season": pp.INT, "DayBase": pp.REAL,
}
FUNCTIONS = ("FindKey", "AdvanceDay", "UpdateWeather") + squirrel_scare.FUNCTIONS + squirrel_feed.FUNCTIONS + squirrel_share.FUNCTIONS + \
    squirrel_motion.FUNCTIONS + squirrel_carry.FUNCTIONS


def zones(spec):
    return [row["zone"] for row in (spec or {}).get("animals", [])]


def fingerprint(folder, spec):
    rig, clips = clips_in(folder, [row["name"] for row in spec["clips"]])
    for row in spec["clips"]:
        if abs(clips[row["name"]].get_play_length() - row["seconds"]) > .1:
            raise RuntimeError(f"Imported squirrel clip changed duration: {row}")
    materials = []
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant):
            raise RuntimeError("The squirrel has a slot without a glTF material instance")
        master = material.get_base_material()
        if not master or master.get_path_name() != f"{folder}/{COAT}.{COAT}":
            raise RuntimeError(f"The squirrel {material.get_name()} lost its vertex-colour coat")
        materials.append(material.get_path_name())
    if not materials:
        raise RuntimeError("The squirrel skeletal mesh has no material slots")
    paths = sorted(ASSETS.list_assets(folder, recursive=True))
    data = {"packages": paths, "coat": materials, "rig": rig.get_path_name(),
            "clips": [(name, asset.get_path_name(), round(asset.get_play_length(), 4)) for name, asset in clips.items()]}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(paths)


def import_model(glb, folder, model, overrides):
    """Keep glTF COLOR_0 (the look's coat, belly, tail tip, eyes) on the skeletal renderer."""
    task = u.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = folder
    task.automated = True
    task.save = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    rig, clips = clips_in(folder, [row["name"] for row in model["clips"]])
    for row in model["clips"]:
        if abs(clips[row["name"]].get_play_length() - row["seconds"]) > .1:
            raise RuntimeError(f"Imported squirrel clip changed duration: {row}")
    master = ASSETS.duplicate_asset("/Game/Lunden/Materials/M_LundenGltfVertexColor", folder + "/" + COAT)
    if not master:
        raise RuntimeError("The Lunden glTF vertex colour material is required for the squirrels")
    edit = u.MaterialEditingLibrary
    usage = u.MaterialUsage.MATUSAGE_SKELETAL_MESH
    if not edit.has_material_usage(master, usage):
        edit.set_base_material_usage(master, usage, True)
        edit.recompile_material(master)
    if not ASSETS.save_loaded_asset(master, only_if_is_dirty=False):
        raise RuntimeError("Could not save the squirrel coat master")
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant) or not material.get_path_name().startswith(folder + "/"):
            raise RuntimeError("Expected a zone-local squirrel glTF material instance")
        settings = overrides(material)
        edit.set_material_instance_parent(material, master)
        material.set_editor_property("base_property_overrides", settings)
        edit.set_material_usage_override(material, usage, True, True)
        edit.update_material_instance(material)
        if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
            raise RuntimeError("Could not save the squirrel coat")


def find_key(bp):
    """FindKey: Key = the last key whose time is at most Clock (fixed-step binary search, as river_ducks.py)."""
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


def weather_graph(bp):
    """UpdateWeather (every second): snow lying on the ground keeps the squirrels in (squirrelbrain.js winterMonth)."""
    g, _ = pp.function(bp, "UpdateWeather")
    snow = g.pure("KismetMaterialLibrary:GetScalarParameterValue",
                  Collection=snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1], ParameterName="SnowLies")
    g.set("Snow", g.op("GreaterEqual_DoubleDouble", A=snow, B=0.5))


def loop_clock(g):
    """The day's clock (export-squirrels.js loopDay): before LoopStart as is, until LoopUntil LoopStart + the time since it
    modulo LoopLength (the repeated stretch), after it shifted back by LoopUntil - LoopStart - LoopLength (the evening)."""
    clock, start, length, until = g.get("Clock"), g.get("LoopStart"), g.get("LoopLength"), g.get("LoopUntil")
    looped = g.op("Greater_DoubleDouble", A=length, B=0.0)
    span = g.op("FMax", A=length, B=0.001)
    since = g.op("Subtract_DoubleDouble", A=clock, B=start)
    whole = g.op("Multiply_DoubleDouble", A=span,
                 B=g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=since, B=span))))
    wrapped = g.op("Add_DoubleDouble", A=start, B=g.op("Subtract_DoubleDouble", A=since, B=whole))
    evening = g.op("Subtract_DoubleDouble", A=clock,
                   B=g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=until, B=start), B=length))
    late = g.op("BooleanAND", A=looped, B=g.op("GreaterEqual_DoubleDouble", A=clock, B=until))
    inside = g.op("BooleanAND", A=looped, B=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=clock, B=start),
                                                          B=g.op("Less_DoubleDouble", A=clock, B=until)))
    g.set("Clock", g.op("SelectFloat", A=wrapped, B=g.op("SelectFloat", A=evening, B=clock, bPickA=late), bPickA=inside))


def advance_graph(bp, me, sky_class):
    """AdvanceDay: the pose at the sky's hour between the key and the next, hidden in the drey (clip -1) or in snow,
    else the key's clip at its rate, started where the hour is inside the key (a late joiner sees the same moment)."""
    g, _ = pp.function(bp, "AdvanceDay")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    hour = g.op("FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999)
    # #3350: the season of the sky's month, its day's place in the arrays and its loop
    month = g.op("Clamp", Value=g.op("Subtract_IntInt", A=g.get("Month", SKY, sky), B=1), Min=0, Max=11)
    g.set("Season", g.op("Clamp", Value=g.item(g.get("SeasonOfMonth"), month), Min=0,
                         Max=g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("LoopStarts")), B=1)))
    g.set("DayBase", g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Season")), B=DAY))
    g.set("LoopStart", g.item(g.get("LoopStarts"), g.get("Season")))
    g.set("LoopLength", g.item(g.get("LoopLengths"), g.get("Season")))
    g.set("LoopUntil", g.item(g.get("LoopUntils"), g.get("Season")))
    g.set("Clock", g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=hour, B=3600.0), B=g.get("DayBase")))
    loop_clock(g)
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
    turn = g.op("RLerp", A=g.item(g.get("Rotations"), key), B=g.item(g.get("Rotations"), after), Alpha=alpha, bShortestPath=True)
    # #2947: the baked pose is kept for the scare layer (squirrel_scare.py), which places the squirrel itself while Off
    g.set("BakedAt", where)
    g.set("BakedRot", turn)
    g.set("Want", g.item(g.get("ClipIds"), g.get("Key")))
    g.set("BakedOut", g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Want"), B=0), B=g.op("Not_PreBool", A=g.get("Snow"))))
    g.branch(g.op("Not_PreBool", A=g.get("Off")))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Animal"), NewLocation=g.get("BakedAt"), NewRotation=g.get("BakedRot"),
          bSweep=False, bTeleport=True)
    g.set("Out", g.get("BakedOut"))
    g.run("Actor:SetActorHiddenInGame", g.get("Animal"), bNewHidden=g.op("Not_PreBool", A=g.get("Out")))
    g.branch(g.get("Out"))
    # #2954: a new clip starts at the clip time the hour gives (the look's AnimBlueprint fades to it, squirrel_motion.py)
    g.branch(g.op("NotEqual_IntInt", A=g.get("Want"), B=g.get("ActiveClip")))
    g.set("ActiveClip", g.get("Want"))
    raw = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=g.item(g.get("Times"), g.get("Key"))),
               B=g.item(g.get("Rates"), g.get("Key")))
    length = g.op("FMax", A=g.item(g.get("Lengths"), g.get("ActiveClip")), B=0.001)
    cycles = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=raw, B=length)))
    into = g.op("Subtract_DoubleDouble", A=raw, B=g.op("Multiply_DoubleDouble", A=cycles, B=length))
    squirrel_motion.start_at(g, g.get("ActiveClip"), g.item(g.get("Rates"), g.get("Key")), into)


def control_class(folder):
    path = folder + "/" + NAME
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor.static_class())
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the squirrel day controller")
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the squirrels' clock")
    me = pp.class_path(path) + ":"
    wanted = {**VARS, **squirrel_scare.VARS, **squirrel_feed.VARS, **squirrel_share.variables(), **squirrel_motion.VARS,
              **squirrel_carry.VARS}  # #2947, #2946, #2954
    pp.variables(bp, wanted)
    for prop in wanted:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    find_key(bp)
    weather_graph(bp)
    advance_graph(bp, me, sky_class)
    squirrel_scare.install(bp, me)  # #2947
    squirrel_feed.install(bp, me)  # #2947: the lure and the feeding
    squirrel_carry.install(bp, me)  # #2947: the carried nut (Step reads its row)
    squirrel_share.install(bp, me)  # #2946
    squirrel_motion.install(bp, me)  # #2954
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.set("Sky", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    graph.run(me + "UpdateWeather")
    squirrel_motion.begin_play(graph)  # #2954: the look's AnimBlueprint reads its owner
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="UpdateWeather", Time=1.0, bLooping=True)
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="TellNear", Time=squirrel_share.TELL_EVERY, bLooping=True)
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="ReportLead", Time=squirrel_share.REPORT_EVERY, bLooping=True)  # #3350
    pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(me + "Step")  # #2946: the web leader's pose or the baked day
    graph.run(me + "Motion")  # #2954: the clips' times, the blends' clip and the life layer
    graph.run(me + "CarryNut")  # #2947: the nut in its mouth or paws (after the life layer's root)
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the squirrel day controller")
    return bp.generated_class()


def nuts_text(spec):
    """#3350: `preferred x y z ...` (Unreal cm, whole) of site.squirrels.nuts for the launcher's SquirrelNutField; empty
    without it (an older export: no own nuts)."""
    nuts = spec.get("nuts")
    if not nuts:
        return ""
    cells = [str(len(nuts["preferred"]))] + [str(round(v)) for p in nuts["preferred"] + nuts["spots"] for v in p]
    return "\t".join(cells)


def season_days(spec, row):
    """#3350: the animal's days one after the other (summer's `day`, then seasonDays in site.squirrels.seasons' order),
    season k's times shifted by k x DAY, and each season's loop shifted as its times; SeasonOfMonth maps a month (1-12) to
    its season's index. An export without seasons: the summer day alone, every month on it."""
    days = [row["day"]] + list(row.get("seasonDays") or [])
    seasons = spec.get("seasons") or [{"months": list(range(1, 13))}]
    if len(days) != len(seasons):
        raise RuntimeError(f"Squirrel {row['name']} has {len(days)} baked days for {len(seasons)} seasons: export again")
    merged = {k: [] for k in ("times", "cm", "yaw", "roll", "clip", "rate")}
    loops = []
    for k, day in enumerate(days):
        base = k * DAY
        if day["times"][-1] >= DAY:
            raise RuntimeError(f"Squirrel {row['name']}'s day {k} runs past {DAY} s")
        merged["times"] += [base + t for t in day["times"]]
        for key in ("cm", "yaw", "roll", "clip", "rate"):
            merged[key] += day[key]
        loop = day.get("loop")
        loops.append((base + loop["start"], loop["length"], base + loop["until"]) if loop else (base, 0.0, base))
    of_month = [0] * 12
    for k, season in enumerate(seasons):
        for m in season["months"]:
            of_month[m - 1] = k
    return merged, loops, of_month


def ground_trace():
    """#3350: whether a baked place stands on the site's ground (the collision build_site.py spawned before the animals):
    the first surface from 60 cm above to 400 cm below within squirrel_scare.GROUND_CM; no surface at all: None, unknown
    (the home block has no ground collision; squirrel_scare.on_ground_at then asks the day's eating keys)."""
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    def grounded(cm):
        x, y, z = cm
        hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, z + 60), u.Vector(x, y, z - 400),
                                                u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], u.DrawDebugTrace.NONE, True)
        if hit is None or not hit.to_tuple()[0]:
            return None
        return abs(hit.to_tuple()[4].z - z) < squirrel_scare.GROUND_CM
    return grounded


def build(spec, folder, spawner):
    if not spec:
        return
    if spec.get("version") != 2:
        raise RuntimeError("measurements.json site.squirrels has an unknown version: export again")
    names = spec["clipNames"]
    control = control_class(folder)
    lure = spec["scare"].get("lure")  # #2947: each squirrel's chirp at its pitch (squirrel_feed.py)
    sounds = squirrel_feed.chirp_sounds(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())), lure["chirp"], len(spec["animals"])) if lure else None
    control_path = folder + "/" + NAME
    keys = 0
    grounded = ground_trace()  # #3350
    for index, row in enumerate(spec["animals"]):
        rig, clips = clips_in("/Game/Lunden/Generated/" + row["zone"], names)
        day, loops, of_month = season_days(spec, row)  # #3350
        row = {**row, "day": day}
        points = [u.Vector(*cm) for cm in day["cm"]]
        # Interchange points the web's source nose (+z) along local Unreal +Y (river_ducks.py); the body's nose-up turn
        # is roll about that axis.
        turns = [u.Rotator(roll=roll, pitch=0.0, yaw=yaw - 90) for yaw, roll in zip(day["yaw"], day["roll"], strict=True)]
        animal = spawner.spawn_actor_from_class(u.SkeletalMeshActor, points[0], turns[0])
        animal.set_actor_label(f"Squirrel {row['name']}")
        animal.tags = [u.Name(f"squirrel:{row['name']}"), u.Name(f"squirrel-home:{row['home']}"), u.Name(squirrel_share.TAG)]
        figure = animal.skeletal_mesh_component
        figure.set_skeletal_mesh_asset(rig)
        figure.set_mobility(u.ComponentMobility.MOVABLE)
        figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        # #2954: the look's AnimBlueprint (squirrel_motion.py): the clips at the controller's times, cross-faded, and the
        # life layer's joint turns; update-rate optimisation thins it with distance (the far LOD)
        figure.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
        figure.set_anim_instance_class(squirrel_motion.anim_blueprint(folder, row["zone"], rig, clips, names, control_path))
        figure.set_editor_property("enable_update_rate_optimizations", True)
        figure.set_cull_distance(spec["drawDistanceCm"])
        # squirrels.js: the rig is scaled by the look and sits HAUNCH ahead of the group's origin (the haunch) along the body:
        # the figure is the actor's root, so the AnimBlueprint moves the rig's root ahead (#2954, squirrel_motion.py)
        figure.set_editor_property("relative_scale3d", u.Vector(row["scale"], row["scale"], row["scale"]))
        figure.set_cast_shadow(False)  # (squirrels.js: no shadow caster)
        day_actor = spawner.spawn_actor_from_class(control, points[0], u.Rotator())
        day_actor.set_actor_label(f"Squirrel day {row['name']}")
        day_actor.tags = [u.Name(f"squirrel-day:{row['name']}")]
        day_actor.set_editor_properties({
            "Animal": animal, "Figure": figure, "Clips": [clips[name] for name in names],
            "Lengths": [clips[name].get_play_length() for name in names],
            "Times": [float(t) for t in day["times"]], "Positions": points, "Rotations": turns,
            "ClipIds": [int(c) for c in day["clip"]], "Rates": [float(r) for r in day["rate"]], "ActiveClip": -1,
            "LoopStart": loops[0][0], "LoopLength": loops[0][1], "LoopUntil": loops[0][2],
            "LoopStarts": [float(a) for a, _, _ in loops], "LoopLengths": [float(b) for _, b, _ in loops],
            "LoopUntils": [float(c) for _, _, c in loops], "SeasonOfMonth": of_month, "Index": index, **squirrel_scare.defaults(spec, row, index, grounded),
            **squirrel_feed.defaults(spec, row, index, sounds),
            **squirrel_motion.defaults(spec, row, index), **squirrel_carry.defaults(row, index),
            "NutsText": nuts_text(spec) if index == 0 else ""})  # #3350: the own nuts' places (squirrel_share.py TellNear)
        keys += len(day["times"])
    u.log(f"LUNDEN_SQUIRRELS_OK {len(spec['animals'])} squirrels, {keys} day keys, {len(names)} clips")
