"""#2680: the courtyard boule lectern's "Ny omgång" and "Nytt parti", with the keyboard's own E, on the ordinary map.

1. A whole end from the throwing circle with E (the contract's web throws): 3-0, E collects (round 2).
2. Round 2: the jack and a boule thrown; while that boule is still in the air the player is at the lectern and presses E
   on "Ny omgång": the court clears at once (nothing busy, every ball hidden), the score stays 3-0 and the round stays 2,
   Lag 1 throws the jack again (boule-contract.json lectern.cases, from src/boulerules.js restartMene).
3. The jack and a boule thrown and at rest: E on "Nytt parti" clears the court, 0-0, round 1.
4. A won game (13-0): "Ny omgång" changes nothing; "Nytt parti" starts again.
5. E from the throwing circle still throws the jack afterwards; E at the lectern but off the buttons does nothing.
With an RHI the views of the board (balls out, after "Ny omgång", after "Nytt parti") are written for the web comparison
(capture-boule-lectern.cjs takes the same three states).
Run:  copy tools\\unreal-engine\\tests\\test_boule_lectern.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_boule_lectern
Writes Saved/BouleLectern2680/result.json and pictures; logs LUNDEN_BOULE_LECTERN_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
CONTRACT = json.loads((TOOLS / "boule-contract.json").read_text(encoding="utf-8"))
LECTERN = CONTRACT["lectern"]
OUT = PROJECT / "Saved/BouleLectern2680"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
PHASES = ("jack", "ball", "done", "over")
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_BOULE_LECTERN {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def wait_for(predicate, reason, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(reason)


def wait(world, seconds):
    end = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(world) >= end, "The PIE clock stalled", seconds + 30)


def press_e(world, controller):
    u.SystemLibrary.execute_console_command(world, "Input.+key E 1", controller)
    yield
    u.SystemLibrary.execute_console_command(world, "Input.-key E", controller)
    yield


def prop(court, key):
    return court.get_editor_property(key)


def state(court):
    return {"phase": PHASES[prop(court, "Phase")], "turn": prop(court, "Turn"), "left": list(prop(court, "Left")),
            "scores": list(prop(court, "Score")), "mene": prop(court, "EndNumber"), "over": prop(court, "Phase") == 3}


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    require(len(found) == 1, f"Expected one actor tagged {tag}, found {len(found)}")
    return found[0]


def put_player(world, pawn, x, y):
    hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, 150), u.Vector(x, y, -30),
                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
    hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
    fields = hit.to_tuple() if hit else None
    floor = fields[5] if fields and fields[0] else u.Vector(x, y, CONTRACT["circle"][2])
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(floor + u.Vector(0, 0, half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from wait(world, .2)


def aim(world, controller, point):
    camera = u.GameplayStatics.get_player_camera_manager(world, 0)
    controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
    yield from wait(world, .12)


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    require(u.EditorLoadingAndSavingUtils.load_map(MAP), "Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        LEVELS.editor_request_begin_play()
        world = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), "No ordinary pawn")
        controller = pawn.get_controller()
        court = one(world, "boule:court")
        if sky := u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                           "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")
        balls = prop(court, "BallActors")
        buttons = prop(court, "ButtonActors")
        check("buttons_built", len(buttons) == 2 and all(not b.get_editor_property("hidden") for b in buttons),
              f"{len(buttons)} buttons")
        centre, up, right = prop(court, "DeskCentre"), prop(court, "DeskUp"), prop(court, "DeskRight")
        width, height = LECTERN["boardCm"]
        button_at = [centre + right * (side * width / 4) - up * (height * LECTERN["buttonY"]) for side in (-1, 1)]
        dx, dy, dz = CONTRACT["desk"]
        cx, cy, _ = CONTRACT["circle"]
        cases = {c["action"] + ":" + c["before"]["phase"]: c for c in LECTERN["cases"]}

        def expect(case, after):
            want = dict(case["after"])
            return {k: want[k] for k in after} == after

        def throw(row):
            yield from aim(world, controller, u.Vector(*row["aim"]))
            yield from press_e(world, controller)
            yield from wait_for(lambda: prop(court, "Busy"), "E did not throw")

        def at_lectern():
            yield from put_player(world, pawn, dx - 65, dy)

        def press_button(index):
            yield from aim(world, controller, button_at[index])
            yield from press_e(world, controller)
            yield from wait(world, .1)

        def shot(name):
            if not RHI:
                return
            yield from at_lectern()
            yield from aim(world, controller, centre)
            yield from wait(world, .6)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'HighResShot 1000x650 filename="{path.as_posix()}"', controller)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        # 1. a whole end from the circle, then E collects
        court.call_method("ResetCourt", (True,))
        yield from put_player(world, pawn, cx, cy)
        for row in CONTRACT["end"]:
            yield from throw(row)
            yield from wait_for(lambda: not prop(court, "Busy"), "A ball did not come to rest", 40)
        yield from press_e(world, controller)
        yield from wait(world, .15)
        st = state(court)
        check("end_played_and_collected", st["scores"] == [3, 0] and st["mene"] == 2 and st["phase"] == "jack", json.dumps(st))

        # 2. round 2: the jack, then a boule; while it flies, "Ny omgång" at the lectern
        for tries in range(4):
            yield from throw(CONTRACT["end"][1])
            yield from wait_for(lambda: not prop(court, "Busy"), "The jack did not come to rest", 40)
            if state(court)["phase"] == "ball":
                break
        yield from throw(CONTRACT["end"][2])
        before = state(court)
        out = sum(1 for b in balls if not b.get_editor_property("hidden"))
        yield from at_lectern()
        busy = bool(prop(court, "Busy"))
        yield from press_button(0)
        after = state(court)
        hidden = all(b.get_editor_property("hidden") for b in balls)
        result["cancel"] = {"before": before, "after": after, "ballsOutBefore": out, "busyWhenPressed": busy}
        want = {"phase": "jack", "turn": 0, "left": [3, 3], "scores": [3, 0], "mene": 2, "over": False}
        check("new_round_cancels_mid_throw", busy and out >= 2 and hidden and not prop(court, "Busy")
              and not prop(court, "Flying") and after == want, json.dumps(result["cancel"]))
        check("new_round_matches_web_rules", expect(cases["round:ball"], {k: after[k] for k in ("phase", "left")}),
              json.dumps(cases["round:ball"]["after"]))
        yield from wait(world, 1.0)
        check("cancelled_ball_stays_away", all(b.get_editor_property("hidden") for b in balls) and not prop(court, "Busy"), "")

        # 3. balls at rest, then "Nytt parti"
        yield from put_player(world, pawn, cx, cy)
        for tries in range(4):
            yield from throw(CONTRACT["end"][1])
            yield from wait_for(lambda: not prop(court, "Busy"), "The jack did not come to rest", 40)
            if state(court)["phase"] == "ball":
                break
        yield from throw(CONTRACT["end"][2])
        yield from wait_for(lambda: not prop(court, "Busy"), "The boule did not come to rest", 40)
        yield from shot("unreal-lectern-balls-out")
        result["ballsOut"] = state(court)
        yield from at_lectern()
        yield from press_button(0)
        result["newRound"] = state(court)
        check("new_round_keeps_score", result["newRound"] == want and all(b.get_editor_property("hidden") for b in balls),
              json.dumps(result["newRound"]))
        yield from shot("unreal-lectern-new-round")
        yield from put_player(world, pawn, cx, cy)
        yield from throw(CONTRACT["end"][1])
        yield from wait_for(lambda: not prop(court, "Busy"), "The jack did not come to rest", 40)
        yield from at_lectern()
        yield from press_button(1)
        result["newGame"] = state(court)
        fresh = {"phase": "jack", "turn": 0, "left": [3, 3], "scores": [0, 0], "mene": 1, "over": False}
        check("new_game_resets", result["newGame"] == fresh and all(b.get_editor_property("hidden") for b in balls),
              json.dumps(result["newGame"]))
        check("new_game_matches_web_rules", expect(cases["game:ball"], {k: result["newGame"][k] for k in ("phase", "scores", "mene", "left")}), "")
        yield from shot("unreal-lectern-new-game")

        # 4. a won game: only "Nytt parti" goes
        never = u.PropertyAccessChangeNotifyMode.NEVER  # (no construction script rerun on the live actor)
        court.set_editor_property("Score", [13, 0], never)
        court.set_editor_property("Phase", 3, never)
        yield from at_lectern()
        yield from press_button(0)
        check("finished_game_ignores_new_round", state(court)["phase"] == "over" and state(court)["scores"] == [13, 0], json.dumps(state(court)))
        yield from press_button(1)
        check("finished_game_takes_new_game", state(court) == fresh, json.dumps(state(court)))

        # 5. E off the buttons at the lectern does nothing; E from the circle still throws
        yield from aim(world, controller, centre + up * (height * .3))
        yield from press_e(world, controller)
        yield from wait(world, .1)
        check("board_off_buttons_ignored", state(court) == fresh and not prop(court, "Busy"), json.dumps(state(court)))
        yield from put_player(world, pawn, cx, cy)
        yield from throw(CONTRACT["end"][1])
        check("circle_e_still_throws", prop(court, "Busy") and prop(court, "FlightIndex") == 0, "")
        yield from wait_for(lambda: not prop(court, "Busy"), "The jack did not come to rest", 40)
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if failures:
            u.log_error("LUNDEN_BOULE_LECTERN_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_BOULE_LECTERN_OK")
