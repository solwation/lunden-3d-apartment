"""#2683: the web's second football, ball-to-ball collisions, flight, bounce and headers on the real campus pitch.

1. Every fixture of tools/unreal-engine/football-contract.json (played by the real src/footballphysics.js) runs through
   the component's own fixed ticks (Manual, RunTicks): positions, velocities, heights, climbs, resets, header times and the
   score at each checkpoint, within 0.05 cm.
2. Live, with the keyboard's E and the mouse:
   - two balls: ball 1 is taken with E and shot with a click into ball 2, which rolls away;
   - a lofted shot under the bar (the view 17.5 degrees up, 9 m out): the whole ball passes under the crossbar, a goal;
   - a lofted shot over the bar (37 degrees up): above the bar at the line, no goal, out of play and home again;
   - a header: a ball dropping onto the standing player leaves along the player's view.
   E, kick, pass and reset of #2351 stay covered by test_football.py.
With an RHI the moments are written as pictures for the web comparison (capture-football-air.cjs).
Run:  copy tools\\unreal-engine\\tests\\test_football_air.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_football_air
Writes Saved/FootballAir2683/result.json and pictures; logs LUNDEN_FOOTBALL_AIR_OK.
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
PLAY = "/Game/Lunden/Football/BPC_LundenFootball.BPC_LundenFootball_C"
CONTRACT = json.loads((TOOLS / "football-contract.json").read_text(encoding="utf-8"))
K = CONTRACT["constants"]
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["football"]
OUT = PROJECT / "Saved/FootballAir2683"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
TOL = .05
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "fixtures": {}, "shots": {}}
failures = []
CENTRE = u.Vector(*SPEC["pitch"]["centreCm"])
SIDE, FORWARD = u.Vector(*SPEC["pitch"]["side"]), u.Vector(*SPEC["pitch"]["forward"])
LINE = K["length"] / 2


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_FOOTBALL_AIR {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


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


def press(world, pc, key):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from wait(world, .06)


def world_at(local, z=None):
    p = CENTRE + SIDE * local[0] + FORWARD * local[1]
    return u.Vector(p.x, p.y, CENTRE.z if z is None else z)


def state(play):
    get = play.get_editor_property
    spots, vel, h, vy, reset, head = (list(get(k)) for k in ("Spots", "Velocities", "Heights", "Climbs", "ResetAts", "HeaderAts"))
    return [{"p": [spots[i].x, spots[i].y], "vel": [vel[i].x, vel[i].y], "h": h[i], "vy": vy[i], "reset": reset[i],
             "headerAt": head[i]} for i in range(2)]


def load(play, fixture):
    never = u.PropertyAccessChangeNotifyMode.NEVER
    s = fixture["start"]
    for key, value in (("Spots", [u.Vector(b["p"][0], b["p"][1], 0) for b in s]),
                       ("Velocities", [u.Vector(b["vel"][0], b["vel"][1], 0) for b in s]),
                       ("Heights", [b["h"] for b in s]), ("Climbs", [b["vy"] for b in s]),
                       ("ResetAts", [0.0, 0.0]), ("HeaderAts", [0.0, 0.0]), ("Clock", 0.0), ("Dribble", -1),
                       ("First", 0), ("Second", 0)):
        play.set_editor_property(key, value, never)
    player = fixture.get("player")
    play.set_editor_property("HeaderOn", bool(player), never)
    if player:
        play.set_editor_property("HeaderFeet", u.Vector(player["at"][0], player["at"][1], 0), never)
        play.set_editor_property("HeaderDir", u.Vector(player["dir"][0], player["dir"][1], 0), never)


def compare(got, want):
    worst = 0.0
    for g, w in zip(got, want):
        for key in ("p", "vel"):
            worst = max(worst, *(abs(a - b) for a, b in zip(g[key], w[key])))
        for key in ("h", "vy"):
            worst = max(worst, abs(g[key] - w[key]))
        for key in ("reset", "headerAt"):
            worst = max(worst, abs(g[key] - w[key]) * 100)  # (seconds against cm: 0.01 s counts as 1)
    return worst


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        LEVELS.editor_request_begin_play()
        world = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), "No ordinary pawn")
        pc = pawn.get_controller()
        play = pawn.get_component_by_class(u.load_class(None, PLAY))
        if sky := u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                           "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def stand(local, yaw=90.0, pitch=0.0):
            pawn.set_actor_location(world_at(local, CENTRE.z + half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)  # (on the ground at once: CanPlay)
            pc.set_control_rotation(u.Rotator(pitch=pitch, yaw=yaw, roll=0))

        stand((-150, -180))
        yield from wait_for(lambda: len(play.get_editor_property("Balls")) == 2, "The two balls did not appear", 20)
        balls = list(play.get_editor_property("Balls"))
        tags = [[str(t) for t in b.tags] for b in balls]
        check("two_balls", tags[0] == ["football:campus-ball"] and tags[1] == ["football:campus-ball-2"]
              and len(u.GameplayStatics.get_all_actors_with_tag(world, "football:campus-ball")) == 1, json.dumps(tags))
        yield from wait(world, .5)
        homes = [b.get_actor_location() for b in balls]
        want_homes = [world_at(h) for h in CONTRACT["homes"]]
        check("homes", all(abs(a.x - b.x) < .5 and abs(a.y - b.y) < .5 for a, b in zip(homes, want_homes)),
              str([(round(h.x), round(h.y)) for h in homes]))

        # 1. the contract's fixtures on the component's own ticks
        never = u.PropertyAccessChangeNotifyMode.NEVER
        play.set_editor_property("Manual", True, never)
        for fixture in CONTRACT["physics"]:
            load(play, fixture)
            done, worst, scores = 0, 0.0, []
            for point in fixture["points"]:
                ticks = round(point["t"] / K["step"])
                play.call_method("RunTicks", (ticks - done,))
                done = ticks
                worst = max(worst, compare(state(play), point["balls"]))
                scores.append([play.get_editor_property("First"), play.get_editor_property("Second")] == point["score"])
            result["fixtures"][fixture["name"]] = {"worst": worst, "scores": all(scores)}
            check("fixture_" + fixture["name"], worst <= TOL and all(scores), f"worst {worst:.6f}, scores {scores}")
        load(play, {"start": [{"p": h + [], "vel": [0, 0], "h": 0, "vy": 0} for h in CONTRACT["homes"]]})
        play.set_editor_property("Clock", u.GameplayStatics.get_time_seconds(world), never)
        play.set_editor_property("Manual", False, never)
        play.call_method("Draw")
        yield from wait(world, .3)

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'HighResShot 1000x650 filename="{path.as_posix()}"', pc)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        def take(i, behind=(0, -100)):
            spot = state(play)[i]["p"]
            stand((spot[0] + behind[0], spot[1] + behind[1]))
            yield from wait(world, .25)
            target = balls[i].get_actor_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
            yield from wait(world, .1)
            yield from press(world, pc, "E")
            yield from wait_for(lambda: play.get_editor_property("Dribble") == i, f"E did not take ball {i + 1}", 5)

        # 2a. ball 1 into ball 2
        yield from take(0, (-100, 0))  # (from the west, looking east at ball 2)
        pc.set_control_rotation(u.Rotator(pitch=-8, yaw=0, roll=0))
        yield from wait(world, .15)
        yield from press(world, pc, "RightMouseButton")
        hit = yield from wait_for(lambda: state(play)[1]["vel"][0] > 50 and state(play), "Ball 2 was not hit", 5)
        result["collision"] = hit
        yield from shot("unreal-two-balls")
        yield from wait_for(lambda: all(math.hypot(*b["vel"]) == 0 for b in state(play)), "The balls did not stop", 15)
        moved = state(play)[1]["p"][0] - CONTRACT["homes"][1][0]
        check("ball_hits_ball", moved > 20 and abs(state(play)[0]["p"][0] - CONTRACT["homes"][1][0]) > 1,
              f"ball 2 rolled {moved:.1f} cm")

        def shoot_from_nine(degrees, picture):
            """Take ball 1 again, dribble it to 9 m in front of the goal (the contract's spot) and shoot up `degrees`."""
            yield from take(0, (0, -100))
            stand((0, LINE - 900 - K["footAhead"]), 90.0, 0.0)
            yield from wait_for(lambda: abs(state(play)[0]["p"][1] - (LINE - 900)) < 2, "The ball did not follow the feet", 5)
            pc.set_control_rotation(u.Rotator(pitch=degrees, yaw=90.0, roll=0))
            yield from wait(world, .05)
            before = [play.get_editor_property("First"), play.get_editor_property("Second")]
            yield from press(world, pc, "LeftMouseButton")
            # watch from beside the goal: the camera only (the player's spot no longer matters to a flying ball)
            stand((650, LINE - 250), 140.0, 4.0)
            track, line_h, taken = [], None, None
            while True:
                b = state(play)[0]
                track.append((b["p"][1], b["h"]))
                if RHI and taken is None and b["p"][1] >= LINE - 60:  # (the picture at the goal line, while the ball flies)
                    taken = OUT / (picture + ".png")
                    taken.unlink(missing_ok=True)
                    u.SystemLibrary.execute_console_command(world, f'HighResShot 1000x650 filename="{taken.as_posix()}"', pc)
                if line_h is None and b["p"][1] >= LINE + K["ballR"] and not b["reset"]:
                    line_h = b["h"]
                if b["reset"] or len(track) > 600:
                    break
                yield
            if taken:
                yield from wait_for(lambda: taken.is_file() and taken.stat().st_size > 32, "no picture " + picture)
                result["shots"][picture] = str(taken)
            return before, track, line_h

        # 2b. lofted under the bar: a goal
        start_t = time.monotonic()
        before, track, line_h = yield from shoot_from_nine(math.degrees(math.asin(.3)), "unreal-under-bar-goal")
        crossing = [h for v, h in track if abs(v - LINE) < 40]
        score = [play.get_editor_property("First"), play.get_editor_property("Second")]
        check("lofted_under_bar_goal", score == [before[0], before[1] + 1] and max(h for _, h in track) > 30
              and (not crossing or max(crossing) < K["goalHeight"] - K["ballR"]),
              f"score {score}, peak {max(h for _, h in track):.0f} cm, at the line {crossing[:3]}")
        result["underBar"] = {"peakCm": max(h for _, h in track), "atLineCm": crossing}
        yield from wait_for(lambda: state(play)[0]["reset"] == 0, "Ball 1 did not come home", 10)

        # 2c. lofted over the bar: no goal, out, home
        before, track, line_h = yield from shoot_from_nine(math.degrees(math.asin(.6)), "unreal-over-bar")
        at_line = [h for v, h in track if abs(v - LINE) < 40]
        score = [play.get_editor_property("First"), play.get_editor_property("Second")]
        check("lofted_over_bar_no_goal", score == before and at_line and min(at_line) > K["goalHeight"] + K["ballR"]
              and track[-1][0] > LINE + K["runoff"] - 50,
              f"score {score}, at the line {[round(h) for h in at_line[:4]]}, out at v {track[-1][0]:.0f}")
        result["overBar"] = {"atLineCm": at_line, "outAtV": track[-1][0]}
        yield from wait_for(lambda: state(play)[0]["reset"] == 0, "Ball 1 did not come home after going out", 10)
        home = state(play)[0]["p"]
        check("over_bar_home_again", abs(home[0] - CONTRACT["homes"][0][0]) < .01 and abs(home[1]) < .01, str(home))

        # 2d. a header: ball 2 drops onto the standing player, who looks north-east
        yaw = math.degrees(math.atan2(.8, .6))
        stand((0, 100), yaw, 0.0)
        yield from wait(world, .3)
        for key, value in (("Spots", [state(play)[0]["p"], [0, 200]]), ("Velocities", [[0, 0], [0, -400]])):
            play.set_editor_property(key, [u.Vector(x, y, 0) for x, y in value], never)
        play.set_editor_property("Heights", [0.0, 160.0], never)
        play.set_editor_property("Climbs", [0.0, 100.0], never)
        play.set_editor_property("HeaderAts", [0.0, 0.0], never)
        headed = yield from wait_for(lambda: state(play)[1]["headerAt"] > 0 and state(play)[1], "No header", 5)
        speed = math.hypot(*headed["vel"])
        along = (headed["vel"][0] * .6 + headed["vel"][1] * .8) / max(speed, 1e-9)
        check("header", speed >= K["headerSpeed"] - 1 and along > .999 and headed["vy"] > 200,
              f"speed {speed:.0f} cm/s along the view {along:.4f}, climb {headed['vy']:.0f}")
        stand((-500, 300), -20.0, 5.0)
        yield from wait(world, .12)
        yield from shot("unreal-header")
        result["header"] = headed
        result["liveSeconds"] = time.monotonic() - start_t
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if failures:
            u.log_error("LUNDEN_FOOTBALL_AIR_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_FOOTBALL_AIR_OK")
