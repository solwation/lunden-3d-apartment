"""Use the web's rigged mallards and sampled daytime routes in the derived river level."""

import hashlib
import json

import unreal as u

import player_parts as pp

ZONES = ("river-duck-female", "river-duck-male")
GAITS = ("idle", "swim", "waddle")
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
PLUMAGE = "M_MallardPlumage"
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
CLIP = BP.get_object_reference_type(u.AnimationAsset.static_class())
VARS = {
    "Bird": BP.get_object_reference_type(u.Actor.static_class()),
    "Figure": FIGURE, "Positions": pp.array(pp.VEC), "Yaws": pp.array(pp.ROT),
    "Gaits": pp.array(pp.INT), "Clips": pp.array(CLIP), "Rate": pp.REAL,
    "Cursor": pp.REAL, "ActiveGait": pp.INT,
}


def clips_in(folder):
    assets = [ASSETS.load_asset(path) for path in ASSETS.list_assets(folder, recursive=True)]
    rigs = [asset for asset in assets if isinstance(asset, u.SkeletalMesh)]
    if len(rigs) != 1:
        raise RuntimeError(f"Expected one mallard skeletal mesh in {folder}, got {len(rigs)}")
    clips = {}
    for name in GAITS:
        candidates = [asset for asset in assets if isinstance(asset, u.AnimSequence) and asset.get_name().endswith(name)]
        if len(candidates) != 1:
            raise RuntimeError(f"Expected one mallard {name} clip in {folder}, got {len(candidates)}")
        clips[name] = candidates[0]
    return rigs[0], clips


def fingerprint(folder, spec):
    rig, clips = clips_in(folder)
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
    rig, clips = clips_in(folder)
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


def patrol_frames(frames, turn_frames):
    """Close the observed route by retracing it, with stationary turns at the two ends."""
    turn = lambda frame, start: [
        {**frame, "yaw": frame["yaw"] + start + 180 * i / turn_frames, "gait": "idle"}
        for i in range(1, turn_frames + 1)
    ]
    return (frames + turn(frames[-1], 0) +
            [{**frame, "yaw": frame["yaw"] + 180} for frame in reversed(frames[:-1])] +
            turn(frames[0], 180)[:-1])


def install_tick(bp):
    graph, parameters = pp.function(bp, "AdvancePatrol", [("Delta", pp.REAL)])
    dt = parameters["Delta"]
    cursor = graph.op("Add_DoubleDouble", A=graph.get("Cursor"),
                      B=graph.op("Multiply_DoubleDouble", A=dt, B=graph.get("Rate")))
    count = graph.pure("KismetArrayLibrary:Array_Length", TargetArray=graph.get("Positions"))
    length = graph.op("Conv_IntToDouble", InInt=count)
    cycles = graph.op("FFloor", A=graph.op("Divide_DoubleDouble", A=cursor, B=length))
    removed = graph.op("Multiply_DoubleDouble", A=length, B=graph.op("Conv_IntToDouble", InInt=cycles))
    graph.set("Cursor", graph.op("Subtract_DoubleDouble", A=cursor, B=removed))
    index = graph.op("FFloor", A=graph.get("Cursor"))
    advance = graph.op("Add_IntInt", A=index, B=1)
    following = graph.op("Percent_IntInt", A=advance, B=count)
    alpha = graph.op("Subtract_DoubleDouble", A=graph.get("Cursor"), B=graph.op("Conv_IntToDouble", InInt=index))
    positions = graph.get("Positions")
    yaws = graph.get("Yaws")
    pos = graph.op("VLerp", A=graph.item(positions, index), B=graph.item(positions, following), Alpha=alpha)
    rota = graph.op("RLerp", A=graph.item(yaws, index), B=graph.item(yaws, following), Alpha=alpha, bShortestPath=True)
    bird = graph.get("Bird")
    graph.run("Actor:K2_SetActorLocation", target=bird, NewLocation=pos, bSweep=False, bTeleport=True)
    graph.run("Actor:K2_SetActorRotation", target=bird, NewRotation=rota, bTeleportPhysics=True)
    gait = graph.item(graph.get("Gaits"), index)
    graph.branch(graph.op("NotEqual_IntInt", A=graph.get("ActiveGait"), B=gait))
    graph.set("ActiveGait", gait)
    clip = graph.item(graph.get("Clips"), gait)
    graph.run("SkeletalMeshComponent:PlayAnimation", target=graph.get("Figure"), NewAnimToPlay=clip, bLooping=True)


def patrol_class(folder):
    name = "BP_LundenRiverDuck"
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor.static_class())
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the mallard patrol")
    pp.variables(bp, VARS)
    for prop in VARS:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    install_tick(bp)
    graph = pp.events(bp)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    graph.run(pp.class_path(folder + "/" + name) + ":AdvancePatrol", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the mallard patrol")
    return bp.generated_class()


def build(spec, folder, spawner):
    if not spec:
        return
    control = patrol_class(folder)
    rigs = {zone: clips_in("/Game/Lunden/Generated/" + zone) for zone in ZONES}
    for row in spec["birds"]:
        rig, clips = rigs[ZONES[0 if row["female"] else 1]]
        samples = patrol_frames(row["frames"], spec["turnFrames"])
        points = [u.Vector(*frame["cm"]) for frame in samples]
        # Interchange points the web's source nose (+z) along local Unreal +Y.
        yaws = [u.Rotator(yaw=frame["yaw"] - 90) for frame in samples]
        bird = spawner.spawn_actor_from_class(u.SkeletalMeshActor, points[0], yaws[0])
        bird.set_actor_label(f"Mallard {row['id']}")
        bird.tags = [u.Name(f"river-duck:{row['id']}"), u.Name(f"river-duck-pair:{row['pair']}")]
        figure = bird.skeletal_mesh_component
        figure.set_skeletal_mesh_asset(rig)
        figure.set_mobility(u.ComponentMobility.MOVABLE)
        figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        figure.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        figure.set_cull_distance(spec["drawDistanceCm"])
        figure.play_animation(clips["idle"], True)
        patrol = spawner.spawn_actor_from_class(control, points[0], u.Rotator())
        patrol.set_actor_label(f"Mallard patrol {row['id']}")
        patrol.tags = [u.Name(f"river-duck-patrol:{row['id']}")]
        patrol.set_editor_properties({"Bird": bird, "Figure": figure, "Positions": points, "Yaws": yaws,
                                      "Gaits": [GAITS.index(frame["gait"]) for frame in samples],
                                      "Clips": [clips[name] for name in GAITS], "Rate": spec["sampleHz"],
                                      "ActiveGait": -1})
    u.log(f"LUNDEN_RIVER_DUCKS_OK {len(spec['birds'])} mallards at {spec['sampleHz']} samples per second")
