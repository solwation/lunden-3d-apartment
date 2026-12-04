"""Play the generated fishing station through real local E and mouse input."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
OUT = PROJECT / "Saved/RiverFishing2355"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
HOME, ROD, FLIGHT, WAIT, BITE, FISH = range(6)
u.AutomationScheduler.set_latent_command_timeout(180)


def until(get, wait, name):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {name}")


def at_time(world, seconds):
    deadline = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 10, "game time")


def press(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 2, key + " down")
    yield
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 2, key + " up")
    yield


def measure_ground(world, pawn, point):
    # The rod is about two metres below the underside of the road bridge.
    top, bottom = point + u.Vector(0, 0, 120), point - u.Vector(0, 0, 400)
    hit = u.SystemLibrary.line_trace_single(world, top, bottom, u.TraceTypeQuery.ECC_VISIBILITY,
                                          True, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    assert parts and parts[0], f"No ordinary bank collision at {point}"
    return parts[5]


def place(world, pawn, point):
    floor = measure_ground(world, pawn, point)
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(floor.x, floor.y, floor.z + half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from at_time(world, .28)


def look(world, pc, point):
    origin = pc.player_camera_manager.get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(origin, point))
    yield from at_time(world, .12)


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
    return viewport_capture.verify(picture, None)


def actor(world, role):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, "river-fishing:" + role)
    return actors[0] if len(actors) == 1 else None


@u.AutomationScheduler.add_latent_command
def run():
    assert '-d3d12' in u.SystemLibrary.get_command_line().lower()
    assert not list((PROJECT / "Saved/SaveGames").glob("Lunden*")), "Use a private save directory"
    OUT.mkdir(parents=True, exist_ok=True)
    scoped = PROJECT / "FishingStage/measurements.json"
    source = scoped if scoped.is_file() else PROJECT / "Import/measurements.json"
    spec = json.loads(source.read_text(encoding="utf-8"))["interaction"]["riverFishing"]
    home, spot = u.Vector(*spec["homeCm"]), u.Vector(*spec["bite"]["spotCm"])
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    LEVELS.editor_request_begin_play()
    world = None
    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "local player")
        pc = pawn.get_controller()
        station = yield from until(lambda: actor(world, "station"), 8, "stock fishing level")
        rod, bobber, fish = (actor(world, role) for role in ("rod", "float", "catch"))
        assert all(prop and not prop.get_actor_enable_collision() for prop in (rod, bobber, fish))
        assert (rod.get_actor_location() - home).length() < 1

        def phase():
            return station.get_editor_property("Phase")

        under_bridge = home + u.Vector(0, 110, 0)
        ground = measure_ground(world, pawn, under_bridge)
        assert abs(ground.z - home.z) < 12, f"Expected the path below the bridge, got {ground}"
        yield from place(world, pawn, under_bridge)
        yield from look(world, pc, rod.get_actor_bounds(False)[0])
        menus = pc.get_component_by_class(u.load_class(None, UI))
        menus.call_method("SetMeasuring", (True,))
        yield from press(world, pc, "E")
        assert phase() == HOME, "Measuring must keep the ordinary E priority"
        menus.call_method("SetMeasuring", (False,))
        rod_shot = yield from shot(world, pc, "rod-under-the-bridge")
        yield from press(world, pc, "E")
        assert phase() == ROD, f"Ordinary E did not take the rod (phase {phase()})"

        stance = spot - u.Vector(0, 435, -65)
        yield from place(world, pawn, stance)
        yield from look(world, pc, spot)
        yield from press(world, pc, "LeftMouseButton")
        assert phase() == FLIGHT, f"Ordinary click did not cast into the actual water (phase {phase()})"
        cast_at = station.get_editor_property("CastTime")
        yield from until(lambda: phase() == WAIT, 5, "float reaches the river")
        landed_at = station.get_editor_property("StateSince")
        point = station.get_editor_property("WaterPoint")
        assert spec["cast"]["flightSeconds"] <= landed_at - cast_at < spec["cast"]["flightSeconds"] + .18
        assert (point - spot).length() < 15, (point, spot)
        assert (bobber.get_actor_location() - point).length() < 2
        due = station.get_editor_property("BiteAt")
        assert due - landed_at >= spec["bite"]["minSeconds"]

        # Accelerate waiting without setting a bite, touching the RNG or bypassing any ordinary transition.
        u.GameplayStatics.set_global_time_dilation(world, 4.)
        yield from until(lambda: phase() == BITE, 65, "a real local bite")
        first_bite = station.get_editor_property("StateSince")
        yield from until(lambda: station.get_editor_property("Misses") == 1, 6, "an unstruck bite escapes")
        miss_at = station.get_editor_property("StateSince")
        assert phase() == WAIT and station.get_editor_property("Catches") == 0
        assert spec["bite"]["windowSeconds"] <= miss_at - first_bite < spec["bite"]["windowSeconds"] + .3
        assert station.get_editor_property("BiteAt") >= miss_at + spec["bite"]["shySeconds"] - .1

        yield from until(lambda: phase() == BITE, 65, "a second real local bite")
        u.GameplayStatics.set_global_time_dilation(world, 1.)
        yield from press(world, pc, "E")
        assert phase() == FISH and station.get_editor_property("Catches") == 1
        assert (fish.get_actor_location() - pc.player_camera_manager.get_camera_location()).length() < 70
        caught_shot = yield from shot(world, pc, "local-catch")
        yield from press(world, pc, "E")
        assert phase() == HOME and (fish.get_actor_location() - pawn.get_actor_location()).length() < 180
        yield from look(world, pc, fish.get_actor_bounds(False)[0])
        yield from press(world, pc, "E")
        assert phase() == FISH and station.get_editor_property("Catches") == 1
        result = {"engine": u.SystemLibrary.get_engine_version(), "species": spec["catch"]["species"],
                  "lengthCm": spec["catch"]["lengthCm"], "flightSeconds": landed_at - cast_at,
                  "firstBiteSeconds": first_bite - landed_at, "missSeconds": miss_at - first_bite,
                  "landedAtCm": [point.x, point.y, point.z], "measuringGate": True,
                  "approachGroundCm": [ground.x, ground.y, ground.z],
                  "catchAndPutDown": True, "takeAgain": True, "rodViewport": rod_shot, "catchViewport": caught_shot}
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_FISHING_TEST_OK " + json.dumps(result))
    finally:
        if world:
            u.GameplayStatics.set_global_time_dilation(world, 1.)
        LEVELS.editor_request_end_play()
        yield from until(lambda: WORLDS.get_game_world() is None, 15, "PIE completion")
