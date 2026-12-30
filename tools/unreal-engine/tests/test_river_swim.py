"""Ordinary land, surface and dry-bank movement in the real water on the stock map.

Run with run-tests.ps1 -WithRhi -FixedFps 20 -ExtraArgs -d3d12 (#3290). At real time a whole-map frame (0.24-0.4 s) is
longer than the landing's 1 / eyeEase, so the bank's landing dip (#2719) is gone within one frame and the standing eye
after the climb would pass even when the swim kept the dip; the test stops at once on such a frame. The game's save
slots are moved aside and put back (save_isolation, #2311), so Saved/SaveGames need not be empty and keeps no test file.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
SPAWNER = u.get_editor_subsystem(u.EditorActorSubsystem)
OUT = PROJECT / "Saved/RiverSwim2358"
REPO = PROJECT.parents[1]
EYE_EASE = json.loads((REPO / "tools/unreal-engine/landing-params.json").read_text(encoding="utf-8"))["eyeEase"]
DRY, SURFACE, CLIMB = range(3)
u.AutomationScheduler.set_latent_command_timeout(300)


def game_time():
    world = WORLDS.get_game_world()
    return u.GameplayStatics.get_time_seconds(world) if world else None


def until(get, wait, what):
    # #3289, #3290: with -FixedFps the game clock runs slower than the wall clock on a slow GPU, so a wait times out
    # only once `wait` seconds have passed on both clocks (the wall clock alone outside the game).
    deadline, started = time.monotonic() + wait, game_time()
    while True:
        value = get()
        if value:
            return value
        played = game_time()
        if time.monotonic() >= deadline and (started is None or played is None or played - started >= wait):
            break
        yield
    raise RuntimeError(f"Timed out: {what}")


def move_key(world, pc, down):
    event = "+key W 1" if down else "-key W"
    u.SystemLibrary.execute_console_command(world, "Input." + event, pc)


def release(world, pc, pawn):
    # #3290: the released key still strokes for a frame or two, so wait until the pawn's input is empty (then one more
    # frame for the station's tick) instead of trusting a short game-time span: one long frame covers that span.
    move_key(world, pc, False)
    yield from until(lambda: pawn.get_last_movement_input_vector().length() == 0, 5, "the released W ends the stroke")
    yield


def advance(world, span):
    target = u.GameplayStatics.get_time_seconds(world) + span
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= target, span + 8, "gameplay frames")


def floor(world, pawn, point, ceiling=220):
    top, bottom = point + u.Vector(0, 0, ceiling), point - u.Vector(0, 0, 400)
    hit = u.SystemLibrary.line_trace_single_by_profile(world, top, bottom, "Pawn", False, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    assert parts and parts[0], f"No ordinary pawn floor at {point}"
    return parts[5]


def place(world, pawn, point, ceiling=220):
    contact = floor(world, pawn, point, ceiling)
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(contact.x, contact.y, contact.z + half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from advance(world, .32)
    assert pawn.character_movement.is_moving_on_ground(), f"No ordinary walking at {contact}"
    return contact.z


def camera_direction(pc, heading, pitch=0):
    rotation = u.Rotator(yaw=math.degrees(math.atan2(heading.y, heading.x)), pitch=pitch, roll=0)
    pc.set_control_rotation(rotation)


def opposite(vector):
    # Unreal Python's unary minus updates the source Vector in place.
    return u.Vector(-vector.x, -vector.y, -vector.z)


def shot(world, pc, name):
    for _ in range(12):
        yield
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
    return viewport_capture.verify(picture, None)


def actor_with_tag(world, tag):
    matches = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return matches[0] if len(matches) == 1 else None


def obstacle(centre, direction):
    # A test-only collision primitive in memory before PIE. The authored map is never saved.
    yaw = math.degrees(math.atan2(direction.y, direction.x))
    item = SPAWNER.spawn_actor_from_class(u.StaticMeshActor, centre, u.Rotator(yaw=yaw))
    item.tags = [u.Name("river-swim:fixture-barrier")]
    mesh = item.static_mesh_component
    mesh.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube"))
    mesh.set_collision_profile_name("BlockAll")
    item.set_actor_scale3d(u.Vector(3.2, .14, 3.2))
    item.set_actor_hidden_in_game(True)
    return item


@u.AutomationScheduler.add_latent_command
def run():
    assert "-d3d12" in u.SystemLibrary.get_command_line().lower(), "run with run-tests.ps1 -ExtraArgs -d3d12"
    OUT.mkdir(parents=True, exist_ok=True)
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["site"]["riverSwim"]
    start, end = [u.Vector(*spec[key]) for key in ("startCm", "endCm")]
    down, cross = [u.Vector(*spec[key]) for key in ("downstream", "crossStream")]
    middle = start + (end - start) * .38
    fixture = measurements["interaction"]["riverFishing"]
    river_span = (end - start).dot(down)
    editor = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(editor, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0.,
                               "Rain": 0., "Snow": 0., "Wet": 0.})
    wall = obstacle(middle + cross * 96 + u.Vector(0, 0, -26), down)
    isolation = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
    world = pc = None
    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the ordinary player")
        pc = pawn.get_controller()
        station = yield from until(lambda: actor_with_tag(world, "river-swim:local"), 8, "the stock site level")
        solid_wall = yield from until(lambda: actor_with_tag(world, "river-swim:fixture-barrier"), 6, "swept obstacle fixture")
        # (a cold start compiles pipeline states for a while, the dive's look among them (#2706): wait for a steady pace)
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 120, "the game warmed up")
        frame = u.GameplayStatics.get_world_delta_seconds(world)
        if frame > 1 / EYE_EASE:
            raise RuntimeError(f"A frame of {frame:.3f} s eases the landing dip in one frame (1/eyeEase {1 / EYE_EASE:.3f} s): "
                               "run with -FixedFps 20")

        def phase():
            return station.get_editor_property("Phase")

        base = pawn.get_editor_property("base_eye_height")
        road_z = yield from place(world, pawn, u.Vector(2380, 10940, -300))
        assert road_z > -340 and phase() == DRY
        shore = u.Vector(*fixture["homeCm"]) + u.Vector(0, 110, 0)
        fish_z = yield from place(world, pawn, shore, 120)
        assert abs(fish_z - shore.z) < 12 and phase() == DRY
        assert abs(pawn.get_editor_property("base_eye_height") - base) < .01

        north = middle + cross * (spec["bankOffsetCm"][1] + 45)
        entry_z = yield from place(world, pawn, north)
        land = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenLanding_C")
        heard = len(land.get_editor_property("Heard"))
        camera_direction(pc, opposite(cross))
        move_key(world, pc, True)
        yield from until(lambda: phase() == SURFACE, 12, "normal W enters the river from the bank")
        yield from advance(world, .3)
        assert len(land.get_editor_property("Heard")) == heard, "going into the river must not thud (the web's swimCheck)"
        # #3290: the standing eye kept for the climb out is the eye without the bank's landing dip
        standing = station.get_editor_property("StandingEye")
        assert abs(standing - base) < .01, ("the swim kept a dipped standing eye", standing, base)
        yield from release(world, pc, pawn)
        yield from advance(world, .18)
        first = pawn.get_actor_location()
        t0 = u.GameplayStatics.get_time_seconds(world)
        yield from advance(world, 1.15)
        drift = (pawn.get_actor_location() - first).dot(down)
        elapsed = u.GameplayStatics.get_time_seconds(world) - t0
        assert abs(drift / elapsed - spec["currentCmPerSec"]) < 4, (drift, elapsed)
        sideways = (pawn.get_actor_location() - first).dot(cross)
        assert abs(sideways) < 3, ("the passive current drifted across the stream", sideways)
        current_point = pawn.get_actor_location()
        local_water = start.z + ((current_point - start).dot(down) / river_span) * (end.z - start.z)
        float_eye = pc.player_camera_manager.get_camera_location().z - local_water
        assert abs(float_eye - spec["eyeCm"]) <= spec["bobCm"] + 2, float_eye

        capsule = pawn.capsule_component
        radius = capsule.get_scaled_capsule_radius()
        half = capsule.get_scaled_capsule_half_height()
        # Verify the test-only barrier blocks the ordinary capsule in PIE. This
        # trace starts above the bed so the barrier is the first contact.
        above = middle + u.Vector(0, 0, 100)
        hit = u.SystemLibrary.capsule_trace_single_by_profile(world, above + cross * 165, above + cross * 35,
                                                               radius, half, "Pawn", False, [pawn],
                                                               u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        parts = hit.to_tuple() if hit else None
        assert parts and parts[0] and parts[9] == solid_wall, "The PIE capsule did not hit the fixture barrier"

        move_key(world, pc, True)
        yield from advance(world, 2.4)
        move_key(world, pc, False)
        at_wall = (pawn.get_actor_location() - start).dot(cross)
        assert phase() == SURFACE and 96 + radius + 4 <= at_wall < 96 + radius + 26, at_wall
        solid_wall.destroy_actor()
        yield from until(lambda: actor_with_tag(world, "river-swim:fixture-barrier") is None, 2, "temporary obstacle removed")
        camera_direction(pc, opposite(down), -6)
        water_image = yield from shot(world, pc, "surface-swim")

        camera_direction(pc, opposite(cross))
        move_key(world, pc, True)
        yield from until(lambda: phase() == CLIMB, 12, "pushing into the opposite bank starts the climb")
        yield from until(lambda: phase() == DRY, 8, "climbing reaches the ordinary opposite bank")
        move_key(world, pc, False)
        yield from advance(world, .32)
        assert pawn.character_movement.is_moving_on_ground()
        eye_after = pawn.get_editor_property("base_eye_height")
        assert abs(eye_after - base) < .01, ("the standing eye after the climb", eye_after, base)
        landing = pawn.get_actor_location()
        bank_floor = floor(world, pawn, landing).z
        assert bank_floor >= local_water + spec["bankDryCm"]
        assert (landing - start).dot(cross) <= -spec["bankOffsetCm"][0] + 15
        actual_eye = pc.player_camera_manager.get_camera_location().z - landing.z
        assert abs(actual_eye - base) < .2, (actual_eye, base)
        camera_direction(pc, cross, -9)
        bank_image = yield from shot(world, pc, "opposite-bank")
        result = {"entryGroundCm": entry_z, "roadDeckCm": road_z, "fishingPathCm": fish_z,
                  "currentCmPerSec": drift / elapsed, "floatingEyeCm": float_eye, "blockedAcrossCm": at_wall,
                  "exitGroundCm": bank_floor, "standingEyeBeforeCm": base, "standingEyeAfterCm": actual_eye,
                  "surfaceImage": water_image, "bankImage": bank_image}
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_SWIM_TEST_OK " + json.dumps(result))
    finally:
        if world and pc:
            move_key(world, pc, False)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, WORLDS)
        if wall:
            SPAWNER.destroy_actor(wall)
