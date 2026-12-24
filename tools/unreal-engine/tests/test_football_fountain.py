"""#2351: the drinking fountain beside the campus pitch (python/football_fountain.py, src/footballlife.js), on L_Lunden.

Aiming at the fountain shows "E · Drick direkt ur fontänen"; E shows the stream, after 1.2 s the `water` statistic is one
higher and the stream is gone; at once again is refused ("Vänta lite mellan klunkarna", no count), after 5 s allowed. A full
hand is refused with the web's line, and walking out of reach stops a sip with nothing counted. With an RHI a picture of the
running stream is written for the web comparison.
Run:  copy tools\\unreal-engine\\tests\\test_football_fountain.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_football_fountain
Writes Saved/FootballFountain2351/result.json and pictures; logs LUNDEN_FOOTBALL_FOUNTAIN_OK.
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
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
F = json.loads((TOOLS / "football-contract.json").read_text(encoding="utf-8"))["fountain"]
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["football"]
OUT = PROJECT / "Saved/FootballFountain2351"
VIEW = (-30, -90)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
SIDE, FORWARD = u.Vector(*SPEC["pitch"]["side"]), u.Vector(*SPEC["pitch"]["forward"])


def take_apartment_item(world, pawn, pc, hand):
    carry = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["carry"]
    fruits = sorted({row["id"] for row in carry["items"] if row["id"].startswith("furn_fruit_")})
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    for x, y in ((365, 1000), (445, 1050), (365, 1135)):
        pawn.set_actor_location(u.Vector(x, y, 5.4 + half), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(world, .3)
        for tag in fruits:
            target, = u.GameplayStatics.get_all_actors_with_tag(world, "carry:" + tag)
            eye = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target.get_actor_location()))
            yield from wait(world, .08)
            hand.call_method("Look")
            if hand.get_editor_property("HitActor") == target:
                yield from press(world, pc, "E")
                if hand.get_editor_property("Held") >= 0:
                    return
    raise RuntimeError("Could not take a fruit from the ordinary bowl")


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_FOOTBALL_FOUNTAIN {name}: {'ok' if ok else 'FAILED'} {detail}")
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


u.AutomationScheduler.set_latent_command_timeout(240)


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
        stats = pc.get_component_by_class(u.load_class(None, STATS))
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        if sky := u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                           "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        centre = u.Vector(*SPEC["pitch"]["centreCm"])
        spot = centre + SIDE * F["at"][0] + FORWARD * F["at"][1]
        never = u.PropertyAccessChangeNotifyMode.NEVER

        def water():
            saved_stats = stats.call_method("LoadStats")
            return int({str(k): int(v) for k, v in saved_stats.get_editor_property("Counters").items()}.get("water", 0))

        def get(name):
            return play.get_editor_property(name)

        def hint():
            return str(get("FountainHint"))

        def stream():
            return [not a.get_editor_property("hidden") for a in get("Stream")]

        def stand(back):
            """`back` cm from the fountain on the pitch's side, looking at its bowl."""
            place = spot - SIDE * back
            pawn.set_actor_location(u.Vector(place.x, place.y, centre.z + half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)

        def aim():
            foot = get("FountainAt")
            eye = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, foot + u.Vector(0, 0, 70)))

        stand(90)
        yield from wait_for(lambda: len(get("Stream")) == 10, "The fountain did not appear", 20)
        yield from wait(world, .5)
        aim()
        yield from wait(world, .2)
        foot = get("FountainAt")
        check("foot_on_ground", abs(foot.x - spot.x) < .5 and abs(foot.y - spot.y) < .5 and abs(foot.z - centre.z) < 60,
              f"foot {foot.x:.0f} {foot.y:.0f} {foot.z:.1f}, pitch centre z {centre.z:.1f}")
        check("prompt", hint() == "E · Drick direkt ur fontänen" and not any(stream()), repr(hint()))

        before = water()
        yield from press(world, pc, "E")
        start = u.GameplayStatics.get_time_seconds(world)
        check("stream_shows", all(stream()) and hint() == "Dricker ur fontänen …" and water() == before,
              f"{sum(stream())} pieces, {hint()!r}, water {water()}")
        if RHI:
            # beside the fountain (VIEW, cm in the pitch's frame from it), as capture-football-fountain.cjs
            beside = spot + SIDE * VIEW[0] + FORWARD * VIEW[1]
            foot = get("FountainAt")
            pawn.set_actor_location(u.Vector(beside.x, beside.y, foot.z + half + 2), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from wait(world, .08)
            eye = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, foot + SIDE * -9 + u.Vector(0, 0, 88)))
            yield from wait(world, .08)
            result["eyeAboveFootCm"] = pc.player_camera_manager.get_camera_location().z - foot.z
            path = OUT / "unreal-fountain.png"
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'HighResShot 1000x650 filename="{path.as_posix()}"', pc)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture")
            result["shots"]["fountain"] = str(path)
        yield from wait_for(lambda: get("Sips") == 1, "The sip was never counted", 10)
        took = u.GameplayStatics.get_time_seconds(world) - start
        yield from wait(world, .2)
        check("one_water_after_sip", water() == before + 1 and not any(stream()),
              f"water {before} -> {water()} after about {took:.2f} s")
        yield from press(world, pc, "E")
        check("cooldown", hint() == "Vänta lite mellan klunkarna" and not any(stream()) and get("SipEnds") == 0, repr(hint()))
        yield from wait(world, F["every"])
        check("after_cooldown", hint() == "E · Drick direkt ur fontänen" and water() == before + 1, repr(hint()))

        # walking off stops a sip
        yield from press(world, pc, "E")
        check("second_sip_started", all(stream()), repr(hint()))
        stand(450)
        yield from wait(world, 1.6)
        check("walked_off", not any(stream()) and get("Sips") == 1 and water() == before + 1 and hint() == "",
              f"sips {get('Sips')}, water {water()}, {hint()!r}")

        # a full hand: a fruit from the flat's bowl, taken with the ordinary E, then the fountain
        yield from take_apartment_item(world, pawn, pc, hand)
        stand(90)
        yield from wait(world, .5)
        aim()
        yield from wait(world, .2)
        refused = hint()
        yield from press(world, pc, "E")
        started = get("SipEnds")
        check("full_hand", refused == "Lägg ifrån dig det du håller först" and started == 0 and water() == before + 1,
              f"{refused!r}, SipEnds {started}, held {hand.get_editor_property('Held')}")

        # the reach: too far from the fountain nothing is offered
        stand(450)
        yield from wait(world, .2)
        aim()
        yield from wait(world, .2)
        check("out_of_reach", hint() == "", repr(hint()))
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if failures:
            u.log_error("LUNDEN_FOOTBALL_FOUNTAIN_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_FOOTBALL_FOUNTAIN_OK")
