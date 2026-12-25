"""#2354: the three smart speakers in the ordinary game map.

    run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_nest
Play In Editor on L_Lunden, the player's save slots moved aside (save_isolation):
1. the words: TimeWords equals the web's timePhrase (nest-contract.json times); the date line, the Christmas countdown;
2. real E on the smart display in the kitchen: the aim line (its menu's first row, Prata), the chime, the answer as the display's caption, the dots; a
   forced `time`, `weather` and `fanfare`; twelve answers never the same twice in a row;
3. real E on the living room's round speaker: the words over it, the display falls silent; the SYMFONISK music ducks to
   0.45 while it talks and comes back after;
4. a power cut hushes and blacks the display.
Writes Saved/Nest2354/result.json and pictures; logs LUNDEN_NEST_TEST_OK.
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

C = json.loads((TESTS.parent / "nest-contract.json").read_text(encoding="utf-8"))
OUT = PROJECT / "Saved/Nest2354"
MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(400)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_NEST_PROBLEM " + what)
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
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 60, "game time")


def press(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 2, key + " down")
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 2, key + " up")
    yield
    yield


def stand(world, pawn, x, y, level):
    """The pawn standing on level `level`'s floor at (x, y) cm."""
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    target = u.Vector(x, y, (325 if level else 0) + half + 3)
    for _ in range(3):
        pawn.set_actor_location(target, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from at_time(world, .5)
        if abs(pawn.get_actor_location().z - target.z) < 40 and pawn.character_movement.is_moving_on_ground():
            return
    raise RuntimeError(f"could not stand at {target}: at {pawn.get_actor_location()}")


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 30, name)


def close(world, pc, name):
    """A picture with a 40 degree view, so the 15 cm display and the dots can be read."""
    u.SystemLibrary.execute_console_command(world, "fov 40", pc)
    yield from at_time(world, .5)
    yield from shot(world, pc, name)
    u.SystemLibrary.execute_console_command(world, "fov 0", pc)


def look(pc, at):
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))


def get(actor, name):
    return actor.get_editor_property(name)


def line_of(actor):
    """The aim line's text, or '' while it is hidden."""
    widget = get(actor, "AimLine")
    if not widget or not get(actor, "Aimed"):
        return ""
    box = next(w for w in u.ObjectIterator(u.TextBlock) if w.get_outer() and w.get_outer().get_outer() == widget)
    return str(box.get_text())


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    slots = save_isolation.isolate()
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 7.25, "Year": 2026, "Month": 12, "Day": 20, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    sky.set_editor_properties({"Hour": 14.3})
    LEVELS.editor_request_begin_play()
    try:
        world = yield from until(WORLDS.get_game_world, 40, "game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
        pc = pawn.get_controller()

        def speakers():
            found = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:nest")
            if len(found) == 3 and all(get(a, "Ready") for a in found):
                return sorted(found, key=lambda a: str(get(a, "BodyTag")))
        nests = yield from until(speakers, 40, "three speakers ready")
        hub, living, hall = nests
        yield from at_time(world, .5)
        for actor, spec in zip(nests, C["speakers"]):
            parent = actor.get_attach_parent_actor()
            check(parent and str(get(actor, "SpeakerId")) in [str(t) for t in parent.tags],
                  f"{spec['webId']} is not on its speaker: {parent}")
            screen = next(k for k in actor.get_components_by_class(u.WidgetComponent) if k.get_name().startswith("Screen"))
            size, scale = screen.get_editor_property("draw_size"), screen.get_world_scale()
            wide = size.x * scale.y  # cm: the exported screen is 15.2 cm, the four dots' picture 4.4 cm
            want = 15.2 if spec["kind"] == "hub" else 4.4
            check(abs(wide - want) < .1, f"{spec['webId']}: its picture is {wide:.1f} cm wide, {want} wanted")

        # 1. the words
        for row in C["times"]:
            got = hub.call_method("TimeWords", args=(row["hour"],))
            check(got == row["words"], f"time {row['hour']}: {got!r}, web {row['words']!r}")
        dates = {"eve": hub.call_method("DateLine", args=(2026, 12, 24)), "soon": hub.call_method("DateLine", args=(2026, 12, 20)),
                 "june": hub.call_method("DateLine", args=(2027, 6, 6))}
        result["dates"] = {k: list(v) for k, v in dates.items()}
        check(dates["eve"][0] == "I dag är det torsdag den 24 december. Det är julafton!", f"eve: {dates['eve']}")
        check(dates["soon"][0] == "I dag är det söndag den 20 december. 4 dagar kvar till julafton.", f"soon: {dates['soon']}")
        check(dates["june"][0] == "I dag är det söndag den 6 juni.", f"june: {dates['june']}")

        # 2. the smart display: real aim and E
        spec = C["speakers"][0]
        face = u.Vector(100 * spec["face"][0], 100 * spec["face"][2], 100 * spec["face"][1])
        yield from stand(world, pawn, face.x + 100 * spec["normal"][0] * .55, face.y + 100 * spec["normal"][2] * .55, 0)
        look(pc, face)
        yield from at_time(world, .5)
        result["aimLine"] = line_of(hub)
        check(result["aimLine"].startswith("1  Prata  ◀ E\n"), f"aim line: {result['aimLine']!r}")  # (the menu, test_nest_modes)
        yield from close(world, pc, "hub-idle")
        yield from press(world, pc, "E")
        check(get(hub, "Presses") == 1, f"E gave {get(hub, 'Presses')} presses")
        first = str(get(hub, "Answer"))
        yield from at_time(world, .2)
        check(get(hub, "ChimeT") > 0 and get(hub, "TalkT") == 0 and get(hub, "Wake") > 0, "no chime before the words")
        check(first and get(hub, "Talking"), f"no answer after E: {first!r}")
        hub.set_editor_property("Force", "time")
        yield from press(world, pc, "E")
        result["timeAnswer"] = str(get(hub, "Answer"))
        check(result["timeAnswer"].startswith("Klockan är ") and result["timeAnswer"].endswith("."), result["timeAnswer"])
        yield from at_time(world, 1.2)
        check(get(hub, "TalkT") > 0 and get(hub, "Wake") > .9, f"not talking: {get(hub, 'TalkT')}, {get(hub, 'Wake')}")
        yield from close(world, pc, "hub-talk")
        yield from until(lambda: not get(hub, "Talking"), 90, "the talk ends")
        yield from at_time(world, 1.0)
        check(get(hub, "Wake") < .05, f"dots still lit: {get(hub, 'Wake')}")
        hub.set_editor_property("Force", "weather")
        hub.call_method("Press")
        result["weatherAnswer"] = str(get(hub, "Answer"))
        check(result["weatherAnswer"].startswith("Uppeh"), result["weatherAnswer"])
        hub.set_editor_property("Force", "fanfare")
        hub.call_method("Press")
        yield from at_time(world, 1.0)
        check(abs(get(hub, "TalkT") - 1.6) < .35, f"fanfare talks {get(hub, 'TalkT')} s after 0.3 s")
        answers = []
        for _ in range(12):
            hub.call_method("Press")
            answers.append(str(get(hub, "Answer")))
        result["answers"] = answers
        check(not any(x.startswith("Kaffet") for x in answers), "a coffee line with the Moccamaster idle and empty")
        check(all(a and a != b for a, b in zip(answers, answers[1:] + [""])), f"repeated or empty answers: {answers}")

        # 3. the living room's round speaker, with the music playing
        sonos, = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sonos")
        sonos.set_editor_property("Volume", 4)
        sonos.call_method("Play", args=(True,))
        spec = C["speakers"][1]
        face = u.Vector(100 * spec["face"][0], 100 * spec["face"][2], 100 * spec["face"][1])
        yield from stand(world, pawn, face.x + 70, face.y, 0)
        look(pc, face)
        yield from at_time(world, 1.0)
        check(line_of(living).startswith("1  Prata  ◀ E\n"), f"aim line: {line_of(living)!r}")
        check(abs(sonos.get_editor_property("Duck") - 1) < 1e-6, f"ducked before: {sonos.get_editor_property('Duck')}")
        hub.call_method("Press")
        living.set_editor_property("Force", "cat-purr")
        yield from press(world, pc, "E")
        check(str(get(living, "Answer")).startswith("När en katt spinner"), str(get(living, "Answer")))
        check(not get(hub, "Talking"), "the display did not fall silent")
        yield from at_time(world, 1.5)
        result["duckTalking"] = sonos.get_editor_property("Duck")
        check(abs(result["duckTalking"] - .45) < 1e-6, f"music not ducked: {result['duckTalking']}")
        yield from close(world, pc, "living-talk")
        yield from until(lambda: not get(living, "Talking"), 90, "the talk ends")
        yield from at_time(world, .5)
        result["duckAfter"] = sonos.get_editor_property("Duck")
        check(abs(result["duckAfter"] - 1) < 1e-6, f"still ducked: {result['duckAfter']}")
        sonos.call_method("Pause")

        # the hall's speaker says where it is
        hall.set_editor_property("Force", "where")
        hall.call_method("Press")
        check(str(get(hall, "Answer")) == "Hej från hallen! Här händer det grejer.", str(get(hall, "Answer")))

        # 4. a power cut
        mpc = u.load_asset(MPC)
        u.MaterialLibrary.set_scalar_parameter_value(world, mpc, "PowerAvailable", 0.0)
        yield from at_time(world, .5)
        check(not get(hall, "Talking") and get(hub, "Dim") == 0, f"power cut: {get(hall, 'Talking')}, {get(hub, 'Dim')}")
        u.MaterialLibrary.set_scalar_parameter_value(world, mpc, "PowerAvailable", 1.0)
        yield from at_time(world, .5)
        check(get(hub, "Dim") > .3, f"no picture after the cut: {get(hub, 'Dim')}")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if not problems:
            u.log("LUNDEN_NEST_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
    if problems:
        raise RuntimeError("; ".join(problems))
