"""#3011: the outdoor gym's course routes through real keyboard input in the ordinary game map (build_outdoor_gym.py).

Play In Editor on L_Lunden with the player's save slots moved aside (save_isolation):
1. armgång: aimed at, the prompt "Träna – Armgång · E"; E starts (no walking, the eye at the route's start after the
   glide, the HUD with "0 % av rundan" and the web's course hint); F presses walk the hanging eye out along the bar and
   back (it reaches the far end), the HUD says "Rundan klar!" at the end; letting go then counts one repetition
   (the statistics counter gymReps rises by one) and a new round starts at 0 %; E ends back where you stood;
2. balansgång: the view turns with the walker (the actor's heading and the view's yaw turn by the same amount, towards
   the leg under the walker), the eye follows the contract's eyes at the walk's distance; Space ends mid-round and
   nothing is counted.
Writes Saved/GymCourse3011/result.json and pictures (with -WithRhi); logs LUNDEN_GYM_COURSE_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
OUT = PROJECT / "Saved/GymCourse3011"
CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/gym-contract.json").read_text(encoding="utf-8"))
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["outdoorGym"]
TEXTS = CONTRACT["texts"]
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_GYM_COURSE_PROBLEM " + what)
    return ok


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
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 20, "game time")


def key(world, pc, name, down):
    bound = u.Key()
    bound.import_text(name)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1" if down else f"Input.-key {name}", pc)
    yield from until(lambda: pc.is_input_key_down(bound) == down, 10, name + (" down" if down else " up"))


def press(world, pc, name, sample=None):
    """One key press; `sample()` is called on every frame it takes (the walk moves on between presses)."""
    for tick in _press(world, pc, name):
        if sample:
            sample()
        yield tick


def _press(world, pc, name):
    yield from key(world, pc, name, True)
    yield
    yield from key(world, pc, name, False)
    yield


def place(world, pawn, point):
    hit = u.SystemLibrary.line_trace_single(world, point + u.Vector(0, 0, 300), point - u.Vector(0, 0, 400),
                                          u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    if not parts or not parts[0]:
        raise RuntimeError(f"No ground at {point}")
    floor = parts[5]
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(floor.x, floor.y, floor.z + half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from at_time(world, .35)


def look(world, pc, point):
    origin = pc.player_camera_manager.get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(origin, point))
    yield from at_time(world, .15)


def light(world, pc, on):
    """A cheap frame between pictures (#3011): fewer wall seconds per game second on a shared GPU. The web ignores frames
    over maxStep (0.25 s), so run this test with run-tests.ps1 -FixedFps (#3216), or a slow frame freezes the walk;
    pictures are taken at the ordinary resolution."""
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage " + ("35" if on else "100"), pc)


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    light(world, pc, False)
    yield from at_time(world, .3)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 15, name)
    light(world, pc, True)
    viewport_capture.verify(picture, None)
    result.setdefault("pictures", []).append(picture.name)


def route_eye(route, distance):
    """The contract's eye at a walk's distance (cm), as BP_LundenOutdoorGym RouteEye."""
    length, eyes = route["lengthCm"], route["eyes"]
    left = 2 * length - distance if distance > length else distance
    x = left / max(length, 1) * (len(eyes) - 1)
    k = min(max(int(math.floor(x)), 0), len(eyes) - 2)
    a, b, t = eyes[k], eyes[k + 1], min(max(x - k, 0), 1)
    return u.Vector(*(p + (q - p) * t for p, q in zip(a, b)))


def norm(angle):
    return (angle + 180) % 360 - 180


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    slots = save_isolation.isolate()
    routes = {r["id"]: (len(SPEC["stations"]) + j, r) for j, r in enumerate(CONTRACT["routes"])}
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    LEVELS.editor_request_begin_play()
    gym = None
    try:
        world = yield from until(WORLDS.get_game_world, 40, "game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
        pc = pawn.get_controller()
        # (the first frames of a cold editor load and compile for a long time: wait for the game clock to run)
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) > 3, 240, "the game clock")
        gym = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:outdoor-gym") or [None])[0],
                               20, "outdoor gym actor")
        stats = pc.get_component_by_class(u.load_class(None, STATS))
        light(world, pc, True)

        def gym_reps():
            saved = stats.call_method("LoadStats")
            return int({str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}.get("gymReps", 0))

        def line():
            return str(gym.get_editor_property("LastLine"))

        def eye():
            return pc.player_camera_manager.get_camera_location()

        # 1. armgång: a full round out and back, then one repetition
        i, monkey = routes["monkey"]
        yield from place(world, pawn, u.Vector(*monkey["entry"]))
        stood = pawn.get_actor_location()
        yield from look(world, pc, u.Vector(*monkey["pick"]["centre"]))
        yield from at_time(world, .2)
        check(line().startswith(TEXTS["aim"] + monkey["label"] + " · E"), f"armgång prompt: {line()!r}")
        yield from shot(world, pc, "monkey-aim")
        before = gym_reps()
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == i, 15, "armgång started")
        check(pawn.character_movement.movement_mode == u.MovementMode.MOVE_NONE, "no walking on the monkey bars")
        yield from until(lambda: gym.get_editor_property("Alpha") >= 1, 15, "glide")
        yield
        start = u.Vector(*monkey["eyes"][0])
        result["monkeyStartError"] = round((eye() - start).length(), 2)
        check((eye() - start).length() < 3, f"the eye should hang at the bar's start, off by {(eye() - start).length():.1f} cm")
        check(f"{monkey['label']} · 0{TEXTS['round']} · 0 repetitioner" in line(), f"HUD at the start: {line()!r}")
        check(TEXTS["routePress"] in line(), f"course hint: {line()!r}")
        far = u.Vector(*monkey["eyes"][-1])
        nearest, mid_shot, round_cm = 1e9, False, 2 * monkey["lengthCm"]
        def closest():
            nonlocal nearest
            nearest = min(nearest, (eye() - far).length())
        for _ in range(60):
            yield from press(world, pc, "F", closest)
            distance = gym.get_editor_property("Distance")
            if not mid_shot and distance >= monkey["lengthCm"] * .8:
                mid_shot = True
                yield from shot(world, pc, "monkey-out")
                error = (eye() - route_eye(monkey, gym.get_editor_property("Distance"))).length()
                result["monkeyPathError"] = round(error, 2)
                check(error < 3, f"the eye should follow the bar, off by {error:.1f} cm")
            if gym.get_editor_property("Intent") >= round_cm - 1e-3:
                break
        yield from until(lambda: gym.get_editor_property("Distance") >= round_cm - 1e-3, 60, "the round walked")
        result["monkeyFrameSeconds"] = round(u.GameplayStatics.get_world_delta_seconds(world), 4)  # (1/20 with -FixedFps 20)
        result["monkeyFarError"] = round(nearest, 1)
        check(nearest < 12, f"the walk should reach the bar's far end, nearest {nearest:.1f} cm")
        yield
        check(TEXTS["routeDone"] in line() and f"100{TEXTS['round']}" in line(), f"HUD at the round's end: {line()!r}")
        yield from shot(world, pc, "monkey-round-done")
        yield from until(lambda: gym.get_editor_property("Reps") == 1, 60, "one repetition after letting go")
        yield
        check(f"0{TEXTS['round']} · 1 repetition" in line(), f"HUD after one round: {line()!r}")
        result["statsAfterMonkey"] = gym_reps() - before
        check(gym_reps() == before + 1, f"gymReps should rise by one, {before} -> {gym_reps()}")
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 15, "E ends")
        yield
        check(pawn.character_movement.movement_mode == u.MovementMode.MOVE_WALKING, "walking again after E")
        back = (pawn.get_actor_location() - stood).length()
        result["monkeyBack"] = round(back, 1)
        check(back < 5, f"back where you stood, off by {back:.1f} cm")

        # 2. balansgång: the view turns with the walker; Space ends mid-round and nothing counts
        i, beam = routes["balance"]
        yield from place(world, pawn, u.Vector(*beam["entry"]))
        yield from look(world, pc, u.Vector(*beam["pick"]["centre"]))
        yield from at_time(world, .2)
        check(line().startswith(TEXTS["aim"] + beam["label"]), f"balansgång prompt: {line()!r}")
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == i and gym.get_editor_property("Alpha") >= 1, 20, "balansgång")
        yield
        yaw0, view0 = gym.get_editor_property("CurrentYaw"), pc.get_control_rotation().yaw
        check(abs(norm(yaw0 - beam["yaw"])) < .5, f"the walk starts facing along the beam ({yaw0:.1f}, {beam['yaw']})")
        counted = gym.get_editor_property("Counted")
        leg2 = beam["headings"][len(beam["eyes"]) // 2]  # (the beam's middle leg)
        turns = []
        def follow():
            turns.append((round(gym.get_editor_property("Distance"), 1), round(gym.get_editor_property("CurrentYaw"), 2),
                           round(pc.get_control_rotation().yaw, 2), round(pc.player_camera_manager.get_editor_property("view_yaw_min"), 2),
                           round(pc.player_camera_manager.get_editor_property("view_yaw_max"), 2), round(u.GameplayStatics.get_time_seconds(world), 3)))
        for _ in range(80):
            yield from press(world, pc, "F", follow)
            if gym.get_editor_property("Distance") > beam["lengthCm"] * .5:
                break
        yield from at_time(world, .4)
        result["balanceTurns"] = [t for t in turns if 330 < t[0] < 420]
        distance = gym.get_editor_property("Distance")
        yaw1, view1 = gym.get_editor_property("CurrentYaw"), pc.get_control_rotation().yaw
        error = (eye() - route_eye(beam, distance)).length()
        result["balance"] = {"distance": round(distance, 1), "yaw": [round(yaw0, 1), round(yaw1, 1)],
                             "view": [round(view0, 1), round(view1, 1)], "leg2": leg2, "eyeError": round(error, 2), "line": line()}
        check(distance > beam["lengthCm"] * .4, f"the walk should be well along the beam ({distance:.0f} cm)")
        check(error < 3, f"the eye should follow the beam, off by {error:.1f} cm")
        check(abs(norm(yaw1 - yaw0)) > 20, f"the heading should turn onto the next leg ({yaw0:.1f} -> {yaw1:.1f})")
        check(abs(norm(yaw1 - leg2)) < 10, f"the heading should face the middle leg ({yaw1:.1f}, leg {leg2})")
        check(abs(norm((view1 - view0) - (yaw1 - yaw0))) < 2, f"the view should turn with the walker ({view0:.1f} -> {view1:.1f})")
        yield from shot(world, pc, "balance-turned")
        # #3215 / #3011: the heading the walk settles to at every fourth sample of the way out and back, against the web's
        never = u.PropertyAccessChangeNotifyMode.NEVER
        kept = {name: gym.get_editor_property(name) for name in ("Distance", "Intent")}
        worst = []
        for way in ("headings", "back"):
            order = range(len(beam[way]))
            for n in (order if way == "headings" else reversed(order)):
                if n % 4 and not 64 < n < 76 and not 138 < n < 150:  # (every sample round the beams' vertical steps)
                    continue
                left = n * beam["lengthCm"] / (len(beam[way]) - 1)
                distance = left if way == "headings" else min(2 * beam["lengthCm"] - left, 2 * beam["lengthCm"])
                if way == "back" and n == len(beam[way]) - 1:
                    distance += .01  # (at the very end the walk is still on its way out)
                for name in ("Intent", "Distance"):
                    gym.set_editor_property(name, distance, never)
                for _ in range(24):
                    gym.call_method("Course", (.05,))
                worst.append((abs(norm(gym.get_editor_property("CurrentYaw") - beam[way][n])), way, n))
        for name, value in kept.items():
            gym.set_editor_property(name, value, never)
        for _ in range(24):
            gym.call_method("Course", (.05,))
        result["headings"] = {"samples": len(worst), "worst": max(worst)}
        off = [w for w in worst if w[0] > .5]
        check(not off, f"the walk's heading should be the web's out and back, off at {off[:6]}")
        yield from press(world, pc, "SpaceBar")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 15, "Space ends")
        yield
        check(gym.get_editor_property("Counted") == counted, "an unfinished round must count nothing")
        result["statsTotal"] = gym_reps() - before
        check(gym_reps() == before + 1, f"gymReps should be one more in all, got {gym_reps() - before}")
    except Exception as error:  # noqa: BLE001
        problems.append(f"{type(error).__name__}: {error}")
        try:
            result["atFailure"] = {name: str(gym.get_editor_property(name)) for name in
                                   ("Station", "Alpha", "Reps", "Level", "Distance", "Intent", "CurrentYaw", "LastLine")}
        except Exception:  # noqa: BLE001
            pass
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        try:
            light(world, pc, False)
        except Exception:  # noqa: BLE001
            pass
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
    if problems:
        u.log_error("LUNDEN_GYM_COURSE_TEST_FAILED " + json.dumps(problems, ensure_ascii=False))
        raise RuntimeError("; ".join(problems))
    u.log("LUNDEN_GYM_COURSE_TEST_OK " + json.dumps(result, ensure_ascii=False))
