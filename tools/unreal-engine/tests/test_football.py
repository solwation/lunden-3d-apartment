"""Play the actual campus pitch with the normal keyboard and mouse controls in private PIE.

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_football. Saves are isolated
(save_isolation.py). Writes Saved/Football2351/result.json; logs LUNDEN_FOOTBALL_TEST_OK.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

OUT = PROJECT / "Saved/Football2351"
DYNAMIC = PROJECT / "Import/measurements.json"
MAP = "/Game/Lunden/Maps/L_Lunden"
PLAY = "/Game/Lunden/Football/BPC_LundenFootball.BPC_LundenFootball_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
REST = "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C"
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)


def until(get, wait, name):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {name}")


def advance(world, value):
    target = u.GameplayStatics.get_time_seconds(world) + value
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= target, value + 15, "gameplay frames")


def command(world, pc, line):
    u.SystemLibrary.execute_console_command(world, line, pc)


def press(world, pc, key):
    command(world, pc, f"Input.+key {key} 1")
    yield
    command(world, pc, f"Input.-key {key}")
    yield from advance(world, .08)


def look(pc, at):
    position = pc.player_camera_manager.get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(position, at))


def from_cm(values):
    return u.Vector(*values)


def take_position(pawn, pc, ball, forward):
    point = ball.get_actor_location() - forward * 100
    pawn.set_actor_location(u.Vector(point.x, point.y, point.z + pawn.capsule_component.get_scaled_capsule_half_height()),
                            False, True)
    pawn.character_movement.stop_movement_immediately()
    look(pc, ball.get_actor_location())


def capture(world, pc, name):
    for _ in range(8):
        yield
    path = OUT / (name + ".png")
    path.unlink(missing_ok=True)
    command(world, pc, f'shot showui filename="{path.as_posix()}" -nosuffix')
    yield from until(lambda: path.is_file() and path.stat().st_size > 32, 12, name)
    return viewport_capture.verify(path, None)


def read(actor, member):
    return actor.get_editor_property(member)


def at_home(ball, home, tolerance=1):
    return (ball.get_actor_location() - home).length() < tolerance


def follow_shot(world, football, ball, centre, forward, side):
    samples = []
    start = u.GameplayStatics.get_time_seconds(world)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        age = u.GameplayStatics.get_time_seconds(world) - start
        score = [read(football, "First"), read(football, "Second")]
        if not samples or age - samples[-1]["seconds"] >= .35 or score == [0, 1]:
            pos = ball.get_actor_location() - centre
            velocity = read(football, "Velocity")
            samples.append({"seconds": age, "forwardCm": pos.dot(forward), "sideCm": pos.dot(side),
                            "forwardCms": velocity.dot(forward), "sideCms": velocity.dot(side),
                            "accumulator": read(football, "Accumulator"), "resetAt": read(football, "ResetAt"),
                            "score": score})
        if score == [0, 1]:
            return samples
        yield
    raise RuntimeError(f"Goal did not count on the actual campus pitch: {json.dumps(samples)}")


def take_apartment_item(world, pawn, pc, hand):
    carry = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["carry"]
    fruits = {row["id"] for row in carry["items"] if row["id"].startswith("furn_fruit_")}
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    for x, y in ((365, 1000), (445, 1050), (365, 1135)):
        pawn.set_actor_location(u.Vector(x, y, 5.4 + half), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from advance(world, .3)
        for tag in sorted(fruits):
            target, = u.GameplayStatics.get_all_actors_with_tag(world, "carry:" + tag)
            look(pc, target.get_actor_location())
            yield from advance(world, .08)
            hand.call_method("Look")
            if read(hand, "HitActor") == target:
                yield from press(world, pc, "E")
                assert read(hand, "Held") >= 0 and read(hand, "HeldActor"), "Ordinary E no longer takes an apartment item"
                return
    raise RuntimeError("Could not find a visible fruit in the ordinary bowl")


def find_ball(world):
    matches = u.GameplayStatics.get_all_actors_with_tag(world, "football:campus-ball")
    return matches[0] if len(matches) == 1 else None


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi: the test takes pictures"
    OUT.mkdir(parents=True, exist_ok=True)
    spec = json.loads(DYNAMIC.read_text(encoding="utf-8"))["interaction"]["football"]
    centre = from_cm(spec["pitch"]["centreCm"])
    forward, side = (from_cm(spec["pitch"][key]) for key in ("forward", "side"))
    half = spec["pitch"]["halfLengthCm"]
    line = centre + forward * half
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    saves = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
    try:
        world = yield from until(WORLDS.get_game_world, 35, "normal map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "local player")
        pc = pawn.get_controller()
        football = pawn.get_component_by_class(u.load_class(None, PLAY))
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        menus = pc.get_component_by_class(u.load_class(None, UI))
        menu = yield from until(lambda: read(menus, "Menu"), 8, "normal menu")
        assert football and hand
        assert not find_ball(world), "The pitch actors should not load in the apartment"
        yield from until(lambda: read(hand, "HomeReady"), 60, "ordinary hand ready")
        yield from take_apartment_item(world, pawn, pc, hand)
        pawn.set_actor_location(centre - forward * 180 + u.Vector(0, 0, 120), False, True)
        ball = yield from until(lambda: find_ball(world), 10, "stock pitch ball")
        yield from until(lambda: read(football, "Board"), 10, "scoreboard")
        yield from advance(world, .6)
        original = ball.get_actor_location()
        take_position(pawn, pc, ball, forward)
        yield from advance(world, .3)
        look(pc, ball.get_actor_location())
        fruit = read(hand, "HeldActor")
        yield from press(world, pc, "E")
        assert not read(football, "Dribbling"), "Football took over E with an occupied hand"
        # #3003: E put the fruit down on the grass beside the ball (#2623), where the empty hand's click would take it again
        assert read(hand, "Held") == -1 and fruit, "E with an occupied hand did not put the thing down outdoors"
        fruit.set_actor_location(centre + side * 1500 + u.Vector(0, 0, 20), False, True)
        yield from press(world, pc, "F2")
        assert read(hand, "ActiveSlot") == 1 and read(hand, "Held") == -1, "Could not select the empty second inventory place"
        look(pc, ball.get_actor_location())
        menus.call_method("SetMeasuring", (True,))
        yield from press(world, pc, "E")
        assert not read(football, "Dribbling"), "Measuring seized football input"
        menus.call_method("SetMeasuring", (False,))
        assert read(hand, "Held") == -1, "An ordinary unrelated E took a hand item on the pitch"
        yield from press(world, pc, "LeftMouseButton")
        assert not read(football, "Dribbling") and at_home(ball, original, .5)

        look(pc, ball.get_actor_location())
        ball_picture = yield from capture(world, pc, "campus-ball")
        rest = pawn.get_component_by_class(u.load_class(None, REST))
        before_use = read(hand, "LastUse")
        eye = pc.player_camera_manager.get_camera_location()
        target = ball.get_actor_location()
        blocker = u.SystemLibrary.line_trace_single(world, eye, target, u.TraceTypeQuery.ECC_VISIBILITY,
                                                    True, [pawn], u.DrawDebugTrace.NONE, True)
        if isinstance(blocker, tuple):
            blocker = blocker[-1] if blocker[0] else None
        fields = blocker.to_tuple() if blocker else None
        blocking_actor = fields[9] if fields and fields[0] else None
        ready = {
            "canPlay": football.call_method("CanPlay"),
            "canTake": football.call_method("CanTake", (0,)),  # (#2683: the first ball)
            "movement": str(pawn.character_movement.movement_mode),
            "inputIgnored": pc.is_move_input_ignored(),
            "mouseCursor": pc.get_editor_property("show_mouse_cursor"),
            "restSpot": read(rest, "Spot"),
            "measuring": read(read(menus, "Hud"), "MeasureActive"),
            "held": read(hand, "Held"),
            "ballCollisionEnabled": ball.get_actor_enable_collision(),
            "camera": [eye.x, eye.y, eye.z],
            "target": [target.x, target.y, target.z],
            "blockingActor": blocking_actor.get_name() if blocking_actor else None,
            "lastHandUse": before_use,
            "gameTime": u.GameplayStatics.get_time_seconds(world),
        }
        u.log("LUNDEN_FOOTBALL_INPUT " + json.dumps(ready))
        assert ready["canPlay"] and ready["canTake"] and not ready["ballCollisionEnabled"] and not blocking_actor, ready
        yield from press(world, pc, "E")
        assert read(football, "Dribbling"), ("Normal E did not take the focused football", before_use, read(hand, "LastUse"))
        look(pc, line)
        yield from advance(world, .12)
        moving_from = ball.get_actor_location()
        command(world, pc, "Input.+key W 1")
        yield from advance(world, .22)
        command(world, pc, "Input.-key W")
        yield from advance(world, .12)
        dribble_cm = (ball.get_actor_location() - moving_from).length()
        assert dribble_cm >= 20, dribble_cm
        look(pc, line)
        yield from advance(world, .07)
        contact = ball.get_actor_location()
        yield from press(world, pc, "LeftMouseButton")
        assert not read(football, "Dribbling")
        assert read(football, "Velocity").length() > 900, "Normal click did not impart the exported full kick"
        first_travel = (ball.get_actor_location() - contact).dot(forward)
        u.log(f"LUNDEN_FOOTBALL_FIRST_TRAVEL {first_travel:.3f} cm")
        assert first_travel > 10, "The ball did not advance after the first shot steps"
        shot_samples = yield from follow_shot(world, football, ball, centre, forward, side)
        in_goal = ball.get_actor_location()
        assert (in_goal - centre).dot(forward) >= half + spec["ball"]["radiusCm"]
        assert abs((in_goal - centre).dot(side)) <= spec["pitch"]["goalHalfOpeningCm"]
        assert read(football, "First") == 0
        goal_picture = yield from capture(world, pc, "campus-goal")
        yield from until(lambda: at_home(ball, original), 8, "goal reset")
        assert read(football, "Second") == 1

        take_position(pawn, pc, ball, forward)
        yield from advance(world, .3)
        look(pc, ball.get_actor_location())
        yield from press(world, pc, "E")
        assert read(football, "Dribbling")
        look(pc, original - side * 2000)
        yield from advance(world, .12)
        yield from press(world, pc, "RightMouseButton")
        pass_speed = read(football, "Velocity").length()
        assert 510 < pass_speed <= 700, pass_speed
        yield from until(lambda: read(football, "ResetAt") > 0, 8, "out of play reset")
        assert read(football, "First") == 0 and read(football, "Second") == 1
        yield from until(lambda: at_home(ball, original), 8, "out ball home")
        menu.call_method("Open", (False,))
        assert u.GameplayStatics.is_game_paused(world)
        result = {"engine": u.SystemLibrary.get_engine_version(), "measuringGate": True, "ordinaryCarryE": True,
                  "occupiedHandGate": True, "goal": [0, 1],
                  "dribbleCm": dribble_cm, "normalEAndClick": True, "weakerPassSpeedCms": pass_speed,
                  "firstShotTravelCm": first_travel, "goalTravelCm": (in_goal - contact).length(), "goalTrace": shot_samples,
                  "goalReset": True, "outReset": True,
                  "ballViewport": ball_picture, "goalViewport": goal_picture}
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_FOOTBALL_TEST_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, WORLDS)
