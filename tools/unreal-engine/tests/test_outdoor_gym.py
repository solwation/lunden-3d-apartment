"""#2686: the outdoor gym's stations through real keyboard input in the ordinary game map (build_outdoor_gym.py).

Play In Editor on L_Lunden with the player's save slots moved aside (save_isolation):
1. the effort rules: every frame sequence of tools/unreal-engine/gym-contract.json (played by src/gymeffort.js itself)
   replayed through the actor's Push and Decay gives the same level, top and repetitions after every frame;
2. ordinary walking still works at the gym (W moves the player) and a station's collision stops a walk into it;
3. räckhäv: aimed at, the prompt "Träna – Räckhäv · E"; E starts (no walking, the eye at the station after the glide,
   the HUD with its meter and hint); quick F presses reach the top ("Toppen nådd!"), letting go completes one
   repetition (the HUD says "1 repetition", the statistics counter gymReps rises by one); E ends: back where you stood,
   walking again, the HUD gone;
4. step-up: the eye rises and moves along the board with the effort, two repetitions, Space ends;
5. bänkpress, interrupted: lying down, F lifts the log part of the way, C ends before the top: no repetition is
   counted, the log is back down; then walking away hides the prompt.
Writes Saved/OutdoorGym2686/result.json and pictures (with -WithRhi); logs LUNDEN_OUTDOOR_GYM_TEST_OK.
"""
import json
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
OUT = PROJECT / "Saved/OutdoorGym2686"
CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/gym-contract.json").read_text(encoding="utf-8"))
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["outdoorGym"]
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_OUTDOOR_GYM_PROBLEM " + what)
    return ok


def until(get, wait, name):
    deadline = time.monotonic() + wait * 6  # (real seconds: a slow GPU renders a few frames per second at the fixed step, #3216)
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {name}")


def at_time(world, seconds):
    deadline = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 20, "game time")


def key_down(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 2, key + " down")


def key_up(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 2, key + " up")


def press(world, pc, key):
    yield from key_down(world, pc, key)
    yield
    yield from key_up(world, pc, key)
    yield


def ground_at(world, pawn, point):
    hit = u.SystemLibrary.line_trace_single(world, point + u.Vector(0, 0, 300), point - u.Vector(0, 0, 400),
                                          u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    if not parts or not parts[0]:
        raise RuntimeError(f"No ground at {point}")
    return parts[5]


def place(world, pawn, point):
    floor = ground_at(world, pawn, point)
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(floor.x, floor.y, floor.z + half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from at_time(world, .35)


def look(world, pc, point):
    origin = pc.player_camera_manager.get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(origin, point))
    yield from at_time(world, .15)


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    # (with the HUD: the gym's panel is part of the evidence)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 15, name)
    viewport_capture.verify(picture, None)
    result.setdefault("pictures", []).append(picture.name)


def effort_parity(gym):
    """The contract's frame sequences through the actor's own Push and Decay."""
    worst = 0.0
    for seq in CONTRACT["sequences"]:
        gym.set_editor_properties({"Level": 0.0, "Peaked": False, "Cooldown": 0.0})
        reps = 0
        presses = set(seq["presses"])
        for row in seq["rows"]:
            if row["k"] in presses:
                pushed = gym.call_method("Push")
                if bool(pushed) != row["pushed"]:
                    check(False, f"{seq['name']} frame {row['k']}: push {pushed} (web {row['pushed']})")
                    return
            reps += int(gym.call_method("Decay", (seq["dt"],)))
            level, peaked = gym.get_editor_property("Level"), gym.get_editor_property("Peaked")
            worst = max(worst, abs(level - row["level"]))
            if abs(level - row["level"]) > 1e-6 or bool(peaked) != row["peaked"] or reps != row["reps"]:
                check(False, f"{seq['name']} frame {row['k']}: level {level} top {peaked} reps {reps}, web {row}")
                return
    gym.set_editor_properties({"Level": 0.0, "Peaked": False, "Cooldown": 0.0})
    result["effortParity"] = {"sequences": len(CONTRACT["sequences"]), "worstLevel": worst}


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    slots = save_isolation.isolate()
    stations = {s["id"]: (i, s) for i, s in enumerate(SPEC["stations"])}
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    LEVELS.editor_request_begin_play()
    try:
        world = yield from until(WORLDS.get_game_world, 40, "game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
        pc = pawn.get_controller()
        gym = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:outdoor-gym") or [None])[0],
                               20, "outdoor gym actor")
        stats = pc.get_component_by_class(u.load_class(None, STATS))

        def gym_reps():
            saved = stats.call_method("LoadStats")
            return int({str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}.get("gymReps", 0))

        def line():
            return str(gym.get_editor_property("LastLine"))

        def eye():
            return pc.player_camera_manager.get_camera_location()

        effort_parity(gym)

        # 2. ordinary walking at the gym, and the step-up's collision
        i, step = stations["step"]
        entry = u.Vector(*step["entry"])
        pick = u.Vector(*step["pick"]["centre"])
        yield from place(world, pawn, entry)
        yield from look(world, pc, u.Vector(pick.x, pick.y, entry.z + 120))
        start = pawn.get_actor_location()
        yield from key_down(world, pc, "W")
        yield from at_time(world, 2.5)
        yield from key_up(world, pc, "W")
        walked = pawn.get_actor_location()
        moved = (u.Vector(walked.x, walked.y, 0) - u.Vector(start.x, start.y, 0)).length()
        left = (u.Vector(walked.x, walked.y, 0) - u.Vector(pick.x, pick.y, 0)).length()
        result["walk"] = {"moved": round(moved, 1), "toStepCentre": round(left, 1)}
        check(moved > 60, f"W should walk at the gym, moved {moved:.0f} cm")
        check(left > 100, f"the step-up should stop a walk into it ({left:.0f} cm from its centre)")

        # 3. räckhäv: aim, start with E, F to the top, let go: one repetition, E ends
        i, pull = stations["pullup"]
        entry = u.Vector(*pull["entry"])
        pick = u.Vector(*pull["pick"]["centre"])
        yield from place(world, pawn, entry)
        stood = pawn.get_actor_location()
        yield from look(world, pc, pick)
        yield from at_time(world, .2)
        check(line().startswith(CONTRACT["texts"]["aim"] + pull["label"] + " · E"), f"aim prompt: {line()!r}")
        yield from shot(world, pc, "pullup-aim")
        before = gym_reps()
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == i, 3, "räckhäv started")
        check(pawn.character_movement.movement_mode == u.MovementMode.MOVE_NONE, "no walking while exercising")
        yield from until(lambda: gym.get_editor_property("Alpha") >= 1, 3, "glide")
        low = u.Vector(*pull["eyes"][0])
        result["pullupEyeError"] = round((eye() - low).length(), 2)
        check((eye() - low).length() < 3, f"the eye should be at the bar, off by {(eye() - low).length():.1f} cm")
        check(CONTRACT["texts"]["press"] in line(), f"HUD hint: {line()!r}")
        top_eye = None
        for _ in range(30):
            yield from press(world, pc, "F")
            if gym.get_editor_property("Peaked"):
                top_eye = eye()
                break
        check(gym.get_editor_property("Peaked"), "quick F presses should reach the top")
        yield
        check(CONTRACT["texts"]["top"] in line(), f"HUD at the top: {line()!r}")
        yield from shot(world, pc, "pullup-top")
        if top_eye:
            result["pullupRise"] = round(top_eye.z - low.z, 1)
            check(top_eye.z - low.z > 30, f"the eye should rise with the pull-up ({top_eye.z - low.z:.0f} cm)")
        yield from until(lambda: gym.get_editor_property("Reps") == 1, 6, "one repetition after letting go")
        yield
        check("1 repetition" in line() and "repetitioner" not in line(), f"HUD after one: {line()!r}")
        yield from shot(world, pc, "pullup-one-rep")
        result["statsAfterPullup"] = gym_reps() - before
        check(gym_reps() == before + 1, f"gymReps should rise by one, {before} -> {gym_reps()}")
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 3, "E ends")
        yield
        check(pawn.character_movement.movement_mode == u.MovementMode.MOVE_WALKING, "walking again after E")
        back = (pawn.get_actor_location() - stood).length()
        result["pullupBack"] = round(back, 1)
        check(back < 5, f"back where you stood, off by {back:.1f} cm")

        # 4. step-up: the eye moves along the board, two repetitions, Space ends
        i, step = stations["step"]
        entry = u.Vector(*step["entry"])
        yield from place(world, pawn, entry)
        yield from look(world, pc, u.Vector(*step["pick"]["centre"]))
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == i and gym.get_editor_property("Alpha") >= 1, 4, "step-up")
        low = eye()
        for rep in (1, 2):
            for _ in range(30):
                yield from press(world, pc, "F")
                if gym.get_editor_property("Peaked"):
                    break
            if rep == 1:
                high = eye()
                result["stepMove"] = [round(v, 1) for v in (high - low).to_tuple()]
                expected = u.Vector(*step["eyes"][-1]) - u.Vector(*step["eyes"][0])
                check((high - low - expected * gym.get_editor_property("Level")).length() < 4,
                      f"the step-up eye should follow its board: {result['stepMove']}")
                yield from shot(world, pc, "step-top")
            yield from until(lambda: gym.get_editor_property("Reps") == rep, 6, f"step-up repetition {rep}")
        check("2 repetitioner" in line(), f"HUD after two: {line()!r}")
        yield from press(world, pc, "SpaceBar")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 3, "Space ends")

        # 5. bänkpress interrupted: part of a lift, C ends, nothing counted, the log down; then walk away
        i, bench = stations["press"]
        entry = u.Vector(*bench["entry"])
        yield from place(world, pawn, entry)
        yield from look(world, pc, u.Vector(*bench["pick"]["centre"]))
        log = gym.get_editor_property("Log")
        base = log.get_actor_location()
        counted = gym.get_editor_property("Counted")
        result["pressPrompt"] = line()
        result["pressBefore"] = {"at": [round(v) for v in pawn.get_actor_location().to_tuple()],
                                 "rot": [round(v) for v in pc.get_control_rotation().to_tuple()]}
        yield from shot(world, pc, "press-aim")
        check(line().startswith(CONTRACT["texts"]["aim"] + bench["label"]), f"bänkpress prompt: {line()!r}")
        yield from press(world, pc, "E")
        yield from at_time(world, .2)
        yield from shot(world, pc, "press-after-e")
        result["pressAfterE"] = {"station": gym.get_editor_property("Station"), "alpha": gym.get_editor_property("Alpha"),
                                 "at": [round(v) for v in pawn.get_actor_location().to_tuple()],
                                 "rot": [round(v) for v in pc.get_control_rotation().to_tuple()],
                                 "sessions": gym.get_editor_property("Sessions"),
                                 "mode": str(pawn.character_movement.movement_mode), "line": line()}
        yield from until(lambda: gym.get_editor_property("Station") == i and gym.get_editor_property("Alpha") >= 1, 4, "bänkpress")
        for _ in range(3):
            yield from press(world, pc, "F")
        lifted = log.get_actor_location().z - base.z
        result["pressLift"] = round(lifted, 1)
        check(0 < lifted < bench["log"]["lift"], f"the log should be part of the way up ({lifted:.1f} cm)")
        yield from shot(world, pc, "press-lifting")
        yield from press(world, pc, "C")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 3, "C ends")
        yield
        check(gym.get_editor_property("Counted") == counted, "an interrupted lift must count nothing")
        check(abs(log.get_actor_location().z - base.z) < .1, "the log should be back down")
        stats_total = gym_reps()
        result["statsTotal"] = stats_total - before
        check(stats_total == before + 3, f"gymReps should be 3 more in all, got {stats_total - before}")
        yield from look(world, pc, u.Vector(*bench["pick"]["centre"]))
        prompt = line()
        check(prompt.startswith(CONTRACT["texts"]["aim"] + bench["label"]), f"prompt again after ending: {prompt!r}")
        turned = pc.get_control_rotation()
        pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=turned.yaw + 180))
        yield from key_down(world, pc, "W")
        yield from at_time(world, 2.0)
        yield from key_up(world, pc, "W")
        yield
        result["afterWalkingAway"] = line()
        check(line() == "", f"walking away should hide the prompt: {line()!r}")
        yield from shot(world, pc, "walked-away")
        result["sessions"] = gym.get_editor_property("Sessions")
    except Exception as error:  # noqa: BLE001
        problems.append(f"{type(error).__name__}: {error}")
        try:
            result["atFailure"] = {name: str(gym.get_editor_property(name)) for name in
                                   ("Station", "Alpha", "Sessions", "Reps", "Level", "LastLine")}
        except Exception:  # noqa: BLE001
            pass
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
    if problems:
        u.log_error("LUNDEN_OUTDOOR_GYM_TEST_FAILED " + json.dumps(problems, ensure_ascii=False))
        raise RuntimeError("; ".join(problems))
    u.log("LUNDEN_OUTDOOR_GYM_TEST_OK " + json.dumps(result, ensure_ascii=False))
