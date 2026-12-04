"""Import the web's named cat and bind its patrol to the generated courtyard world (#2344)."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from import_world import GENERATED_ROOT, read_stamp, sha256_file
from import_courtyard_cat import ZONE, model_assets

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
DEST = "/Game/Lunden/Generated/CourtyardCat"
CONTROL = DEST + "/BP_LundenCourtyardCat"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
ME = pp.class_path(CONTROL) + ":"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
ANIMATION = BP.get_object_reference_type(u.AnimationAsset.static_class())
VARIABLES = {
    "Cat": ACTOR, "Figure": FIGURE, "Walk": ANIMATION, "Rest": ANIMATION,
    "Waypoints": pp.array(pp.VEC), "RestTimes": pp.array(pp.REAL),
    "Speed": pp.REAL, "MaxRain": pp.REAL, "NextPoint": pp.INT, "RestLeft": pp.REAL,
}
FUNCTIONS = ("AdvancePatrol", "UpdateWeather")


def animation(graph, name):
    graph.run("SkeletalMeshComponent:PlayAnimation", graph.get("Figure"), NewAnimToPlay=graph.get(name), bLooping=True)


def patrol_graph(bp):
    graph, parameters = pp.function(bp, "AdvancePatrol", [("Delta", pp.REAL)])
    dt = parameters["Delta"]
    walking = graph.branch(graph.op("Greater_DoubleDouble", A=graph.get("RestLeft"), B=0))
    graph.set("RestLeft", graph.op("Subtract_DoubleDouble", A=graph.get("RestLeft"), B=dt))
    graph.branch(graph.op("LessEqual_DoubleDouble", A=graph.get("RestLeft"), B=0))
    graph.set("RestLeft", 0)
    animation(graph, "Walk")

    graph = graph.fork(walking, 400)
    cat = graph.get("Cat")
    point = graph.get("NextPoint")
    waypoints = graph.get("Waypoints")
    here = graph.pure("Actor:K2_GetActorLocation", target=cat)
    goal = graph.item(waypoints, point)
    # The source cat's nose is +Z in the web's axes, which is +Y on the Unreal asset.
    facing = graph.op("FindLookAtRotation", Start=here, Target=goal)
    angles = graph.call("KismetMathLibrary:BreakRotator")
    pp.feed(angles, "InRot", facing)
    rotation = graph.op("MakeRotator", Roll=0, Pitch=0,
                        Yaw=graph.op("Subtract_DoubleDouble", A=pp.out(angles, "Yaw"), B=90))
    graph.run("Actor:K2_SetActorRotation", cat, NewRotation=rotation, bTeleportPhysics=True)
    target = graph.op("VInterpTo_Constant", Current=here, Target=goal, DeltaTime=dt, InterpSpeed=graph.get("Speed"))
    graph.run("Actor:K2_SetActorLocation", cat, NewLocation=target, bSweep=False, bTeleport=True)
    arrived = graph.pure("Actor:K2_GetActorLocation", target=cat)
    graph.branch(graph.op("EqualEqual_VectorVector", A=arrived, B=goal, ErrorTolerance=0.01))
    graph.set("RestLeft", graph.item(graph.get("RestTimes"), point))
    count = graph.pure("KismetArrayLibrary:Array_Length", TargetArray=waypoints)
    next_point = graph.op("Add_IntInt", A=point, B=1)
    graph.set("NextPoint", graph.op("Percent_IntInt", A=next_point, B=count))
    graph.branch(graph.op("Greater_DoubleDouble", A=graph.get("RestLeft"), B=0))
    animation(graph, "Rest")


def weather_graph(bp):
    graph, _ = pp.function(bp, "UpdateWeather")
    sky_class = u.load_class(None, SKY)
    if sky_class:
        find = graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
        sky = graph.cast(find, ("CastToActor",), u.Actor.static_class(), sky_class)
        rain = graph.get("Rain", SKY, sky)
        hide = graph.op("Greater_DoubleDouble", A=rain, B=graph.get("MaxRain"))
        graph.run("Actor:SetActorHiddenInGame", graph.get("Cat"), bNewHidden=hide)


def control_class():
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and ASSETS.get_metadata_tag(existing, "Lunden.CourtyardCatGraph") == signature:
        return existing.generated_class()
    if existing:
        pp.events(existing)  # Clear calls before compiling the replacement functions one at a time.
        for name in FUNCTIONS:
            BP.remove_function_graph(existing, name)
        bp = existing
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], DEST, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create Kanel's patrol controller")
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    patrol_graph(bp)
    weather_graph(bp)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    animation(graph, "Walk")
    graph.run(ME + "UpdateWeather")
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="UpdateWeather", Time=1.0, bLooping=True)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    graph.run(ME + "AdvancePatrol", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, "Lunden.CourtyardCatGraph", signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save Kanel's patrol controller")
    return bp.generated_class()


def build(import_dir):
    requested = json.loads((import_dir / "measurements.json").read_text(encoding="utf-8"))["interaction"].get("courtyardCat")
    if not requested:
        u.log("LUNDEN_COURTYARD_CAT skipped, not part of this export")
        return
    stamp = read_stamp(ZONE)
    glb = import_dir / (ZONE + ".glb")
    if not stamp or not glb.is_file() or stamp["export"]["sha256"] != sha256_file(glb):
        raise RuntimeError("Import the exact stamped courtyard cat assets before placing Kanel")
    rig, (walk, rest), _ = model_assets(f"{GENERATED_ROOT}/{ZONE}", requested)
    controller_class = control_class()
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the courtyard interaction level before adding Kanel")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag("courtyard-cat:Kanel") or actor.actor_has_tag("cat-patrol:Kanel"):
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the previous Kanel actor")
    route = [u.Vector(*row["unreal"]) for row in requested["route"]]
    cat = actors.spawn_actor_from_class(u.SkeletalMeshActor, route[0], u.Rotator())
    cat.set_actor_label(requested["name"])
    cat.tags = [u.Name(f"courtyard-cat:{requested['name']}"), u.Name(f"cat-breed:{requested['breed']}"), u.Name(f"cat-coat:{requested['coat']}")]
    figure = cat.skeletal_mesh_component
    figure.set_skeletal_mesh_asset(rig)
    figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    figure.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    figure.set_mobility(u.ComponentMobility.MOVABLE)
    controller = actors.spawn_actor_from_class(controller_class, route[0], u.Rotator())
    controller.set_actor_label("Kanel patrol")
    controller.tags = [u.Name("cat-patrol:Kanel")]
    controller.set_editor_properties({"Cat": cat, "Figure": figure, "Walk": walk, "Rest": rest,
                                      "Waypoints": route, "RestTimes": [row["restSeconds"] for row in requested["route"]],
                                      "Speed": requested["speedCm"], "MaxRain": requested["dryWeatherMax"], "NextPoint": 1})
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated courtyard interaction level")
    u.log(f"LUNDEN_COURTYARD_CAT_OK {requested['name']} ({requested['breed']}/{requested['coat']}), {len(route)} waypoints")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Import")
