"""#2689: the SYMFONISK music in the ordinary game map, heard through an isolated recording of the speakers' own submix.

Run with the silent mixer (the mixer runs, nothing reaches the loudspeakers):
    run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_sonos
Play In Editor on L_Lunden, the player's save slots moved aside (save_isolation):
1. the rules: every volume step's mix gain (Gain) and, with the listener placed at each room of
   tools/unreal-engine/sonos-contract.json, every speaker's room factor (UpdateRooms: floor, wall and slab) equal the
   web's (sonos-contract.mjs: src/sonos.js, main.js behindWall / throughSlab);
2. real input in the living room by the lamp speaker: aimed at, the aim line; E plays (the first channel, its first
   recording in all three speakers) and opens the panel; walking keys are taken by the panel. D changes channel to Jazz:
   the voices play Bossa Antigua. S S S lowers the volume to 2, then W x 6 raises it to 8: each voice's level follows
   (contract gain x room factor), and the recorded SM_LundenSonos level rises by about the web's 20 log10((8/2)^1.5)
   = 18 dB. E closes the panel and the music plays on;
3. the level between rooms: the same music recorded in Sovrum 2 upstairs is far quieter than in the living room, within
   3 dB of the spatialised Unreal recording in #2689; Space pauses (opened again by E) and the recording is silent.
Writes Saved/Sonos2689/result.json, the recordings (*.wav) and pictures; logs LUNDEN_SONOS_TEST_OK.
"""
import array
import json
import math
from pathlib import Path
import sys
import time
import wave

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
HUD = "/Game/Lunden/UI/WBP_LundenHud.WBP_LundenHud_C"
SUBMIX = "/Game/Lunden/Generated/Sonos/SM_LundenSonos"
OUT = PROJECT / "Saved/Sonos2689"
C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/sonos-contract.json").read_text(encoding="utf-8"))
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(400)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_SONOS_PROBLEM " + what)
    return ok


def until(get, wait, name):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {name}")


def aim_line(world, sonos, starts=""):
    """#3292: the speaker's aim line once it shows (starting with `starts`), else whatever it is after 3 s on both the game's
    and the wall clock: at real time a whole-map frame is 0.24-0.4 s, so a fixed wait can end before the line is updated.
    (No -FixedFps here: the test records sound in real time.)"""
    now = lambda: u.GameplayStatics.get_time_seconds(world)  # noqa: E731
    line = lambda: str(sonos.get_editor_property("Line"))  # noqa: E731
    game_end, wall_end = now() + 3, time.monotonic() + 3
    while not (line() and line().startswith(starts)) and (now() < game_end or time.monotonic() < wall_end):
        yield
    return line()


def at_time(world, seconds):
    deadline = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 30, "game time")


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


def stand_with_eye_at(world, pawn, eye):
    """The pawn standing on the floor under `eye` (Unreal cm), walking stopped; the eye is then the player's own."""
    top = u.Vector(eye.x, eye.y, eye.z - 100)  # (from knee height: a shelf or wardrobe top is not the floor)
    hit = u.SystemLibrary.line_trace_single(world, top, top - u.Vector(0, 0, 400), u.TraceTypeQuery.ECC_VISIBILITY, True,
                                          [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    if not parts or not parts[0]:
        raise RuntimeError(f"No floor under {eye}")
    floor = parts[5]
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    target = u.Vector(floor.x, floor.y, floor.z + half + 2)
    for _ in range(3):
        pawn.set_actor_location(target, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from at_time(world, .4)
        if abs(pawn.get_actor_location().z - target.z) < 60 and pawn.character_movement.is_moving_on_ground():
            return
    raise RuntimeError(f"could not stand at {target}: at {pawn.get_actor_location()}, mode {pawn.character_movement.movement_mode}")


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 15, name)


def rms_db(path):
    with wave.open(str(path), "rb") as w:
        width, frames = w.getsampwidth(), w.readframes(w.getnframes())
    if width != 2:
        raise RuntimeError(f"{path.name}: {8 * width}-bit, expected 16-bit")
    samples = array.array("h", frames)
    if not samples:
        return -200.0
    mean = sum(s * s for s in samples) / len(samples)
    return 10 * math.log10(max(mean, 1e-12) / 32768.0 ** 2)


def record(world, submix, name, seconds):
    """seconds of SM_LundenSonos alone (the speakers' own submix: no steps, wind or other sound), as a WAV."""
    target = OUT / (name + ".wav")
    target.unlink(missing_ok=True)
    u.AudioMixerLibrary.start_recording_output(world, seconds, submix)
    yield from at_time(world, seconds)
    u.AudioMixerLibrary.stop_recording_output(world, u.AudioRecordingExportType.WAV_FILE, name, str(OUT), submix)
    yield from until(lambda: target.is_file() and target.stat().st_size > 44, 15, name + ".wav")
    yield from at_time(world, .1)
    level = rms_db(target)
    result.setdefault("recordings", {})[name] = round(level, 2)
    return level


def eye_of(fixture):
    x, y, z = fixture["eye"]  # web metres (x, up, z)
    return u.Vector(100 * x, 100 * z, 100 * y)


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    slots = save_isolation.isolate()
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    LEVELS.editor_request_begin_play()
    try:
        world = yield from until(WORLDS.get_game_world, 40, "game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
        pc = pawn.get_controller()
        sonos = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sonos") or [None])[0],
                                 20, "Sonos actor")
        submix = u.load_asset(SUBMIX)
        # a submix with no sound switches itself off and then records nothing (the pause below must still be heard)
        u.SystemLibrary.execute_console_command(world, "au.NeverDisableSubmixes 1", pc)
        # the silent mixer (run-tests.ps1 -WithSound): the device gets nothing, the submix recordings everything
        result["finalOutputGain"] = u.SystemLibrary.get_console_variable_float_value("au.LinearGainScalarForFinalOutut")
        if result["finalOutputGain"] != 0:
            raise RuntimeError("run with run-tests.ps1 -WithSound: au.LinearGainScalarForFinalOutut must be 0")
        yield from at_time(world, .5)

        # 1. the rules against the web's numbers
        worst_gain = 0.0
        for row in C["volumes"]:
            sonos.set_editor_properties({"Volume": row["volume"], "Playing": True})
            got = sonos.call_method("Gain")
            worst_gain = max(worst_gain, abs(got - C["masterGain"] * row["gain"]))
        sonos.set_editor_properties({"Volume": C["start"], "Playing": False})
        check(worst_gain < 1e-9, f"volume gains differ from the web by {worst_gain}")
        result["gainParity"] = worst_gain
        rooms = {}
        for fixture in C["fixtures"]:
            yield from stand_with_eye_at(world, pawn, eye_of(fixture))
            sonos.call_method("UpdateRooms")
            got = [round(k, 4) for k in sonos.get_editor_property("K")]
            # (the player's own eye stands on the room's floor; the web's fixture eye is 1.62 m over it)
            want = [round(s["room"], 4) for s in fixture["speakers"]]
            rooms[fixture["room"]] = {"unreal": got, "web": want, "level": sonos.get_editor_property("Level")}
            check(got == want, f"{fixture['room']}: room factors {got}, web {want}")
        result["rooms"] = rooms
        at = [list(map(lambda v: round(v, 1), p.to_tuple())) for p in sonos.get_editor_property("SpeakerAt")]
        result["speakers"] = at

        # 2. real input in the living room by the lamp speaker
        living = next(f for f in C["fixtures"] if f["room"] == "vardagsrum")
        yield from stand_with_eye_at(world, pawn, eye_of(living))
        lamp = sonos.get_editor_property("SpeakerAt")[2]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), lamp))
        yield from at_time(world, .3)
        wanted = C["texts"]["play"] + " · E"
        line = yield from aim_line(world, sonos, wanted)
        check(line.startswith(wanted), f"aim line: {line!r}")
        yield from shot(world, pc, "aim")
        # #3018: the speaker's E is its own: no use prompt beside its line, and the blind behind it stays (also at its glass)
        hud = next(w for w in u.ObjectIterator(u.load_class(None, HUD)) if w.get_world() == world and w.is_in_viewport())
        check(not hud.get_editor_property("UsePromptVisible"), "a second prompt shows at the speaker")
        doors = [a for a in u.GameplayStatics.get_all_actors_of_class(world, u.Actor) if a.get_class().get_name() == "BP_LundenSwingDoor_C"]
        moved = lambda: [d.get_editor_property("ChangeCount") for d in doors]  # noqa: E731
        still = moved()
        yield from press(world, pc, "E")
        yield from until(lambda: sonos.get_editor_property("Playing") and sonos.get_editor_property("Open"), 3, "E plays")
        check(moved() == still, "E at the speaker also moved a blind or a door")
        voices = sonos.get_editor_property("Voices")
        check(len(voices) == 3 and all(v.get_editor_property("sound").get_name() == "SW_morning_blue" for v in voices),
              "E should play Morning Blue in all three speakers")
        yield from at_time(world, 1.5)
        result["afterPlay"] = {"playing": [v.is_playing() for v in sonos.get_editor_property("Voices")],
                               "multipliers": [v.get_editor_property("volume_multiplier") for v in sonos.get_editor_property("Voices")],
                               "rooms": sonos.get_editor_property("RoomUpdates"), "starts": sonos.get_editor_property("Starts"),
                               "nextRoom": sonos.get_editor_property("NextRoom"), "now": u.GameplayStatics.get_time_seconds(world)}
        result["afterPlay"]["submixOfWave"] = str(sonos.get_editor_property("Voices")[2].get_editor_property("sound").get_editor_property("sound_submix_object"))
        start = pawn.get_actor_location()
        yield from press(world, pc, "D")
        yield from until(lambda: sonos.get_editor_property("Channel") == 1, 2, "D: next channel")
        yield from at_time(world, .3)
        voices = sonos.get_editor_property("Voices")
        names = [v.get_editor_property("sound").get_name() for v in voices]
        check(names == ["SW_bossa_antigua"] * 3, f"Jazz should play Bossa Antigua: {names}")
        check((pawn.get_actor_location() - start).length() < 2, "the panel takes the walking keys")
        result["channel"] = {"name": C["channels"][1]["name"], "voices": names}
        yield from shot(world, pc, "panel-jazz")
        for _ in range(3):
            yield from press(world, pc, "S")
        yield from until(lambda: sonos.get_editor_property("Volume") == 2, 2, "volume 2")
        yield from at_time(world, .5)
        quiet = yield from record(world, submix, "living-volume-2", 4.0)
        levels_2 = list(sonos.get_editor_property("Levels"))
        for _ in range(6):
            yield from press(world, pc, "W")
        yield from until(lambda: sonos.get_editor_property("Volume") == 8, 2, "volume 8")
        yield from at_time(world, .5)
        loud = yield from record(world, submix, "living-volume-8", 4.0)
        levels_8 = list(sonos.get_editor_property("Levels"))
        k = [s["room"] for s in living["speakers"]]
        for v, got in ((2, levels_2), (8, levels_8)):
            want = [C["masterGain"] * C["volumes"][v]["gain"] * f for f in k]
            check(all(abs(a - b) < 1e-6 for a, b in zip(got, want)), f"volume {v}: voice levels {got}, web {want}")
        step = loud - quiet
        result["volumeStepDb"] = {"recorded": round(step, 2), "web": round(20 * math.log10((8 / 2) ** 1.5), 2)}
        check(12 < step < 24, f"volume 2 -> 8 should be about 18 dB louder, recorded {step:.1f} dB")
        yield from press(world, pc, "E")
        yield from until(lambda: not sonos.get_editor_property("Open"), 2, "E closes")
        check(sonos.get_editor_property("Playing"), "closing the panel keeps the music playing")
        check(pawn.character_movement.movement_mode == u.MovementMode.MOVE_WALKING,
              "E at the speaker must not also sit the player on the sofa beside it")

        # 3. the level between rooms: Sovrum 2 upstairs, the same channel and volume
        upstairs = next(f for f in C["fixtures"] if f["room"] == "sovrum-2")
        yield from stand_with_eye_at(world, pawn, eye_of(upstairs))
        pc.set_control_rotation(u.Rotator(0, 0, 90))
        yield from at_time(world, .5)
        result["upstairs"] = {"camera": [round(v) for v in pc.player_camera_manager.get_camera_location().to_tuple()],
                              "level": sonos.get_editor_property("Level"),
                              "speakers": [[round(v) for v in p.to_tuple()] for p in sonos.get_editor_property("SpeakerAt")],
                              "onGround": pawn.character_movement.is_moving_on_ground()}
        far = yield from record(world, submix, "sovrum-2-volume-8", 4.0)
        web_db = lambda f: 10 * math.log10(sum(s["level"] ** 2 for s in f["speakers"]))  # noqa: E731
        # #3219: the web sum omits Unreal's spatialisation. Compare the mix to the recorded #2689
        # contrast, allowing 1.3 dB per four-second music window (#3017), rounded up to 3 dB total.
        reference, tolerance = 28.0, 3.0
        contrast = loud - far
        result["roomsDb"] = {"recorded": round(contrast, 2), "web": round(web_db(living) - web_db(upstairs), 2),
                             "unrealReference": reference, "tolerance": tolerance,
                             "upstairsFactors": list(sonos.get_editor_property("K"))}
        check(abs(contrast - reference) <= tolerance,
              f"living room vs Sovrum 2: recorded {contrast:.1f} dB, expected {reference} ± {tolerance} dB in Unreal")
        yield from shot(world, pc, "sovrum-2")

        # Space pauses (the panel opened again with E at the lamp speaker)
        yield from stand_with_eye_at(world, pawn, eye_of(living))
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), lamp))
        yield from at_time(world, .3)
        yield from aim_line(world, sonos)  # (the player is back at the speaker: E goes to it)
        yield from press(world, pc, "E")
        yield from until(lambda: sonos.get_editor_property("Open"), 5, "panel again")
        yield from press(world, pc, "SpaceBar")
        yield from until(lambda: not sonos.get_editor_property("Playing"), 2, "Space pauses")
        paused = yield from record(world, submix, "paused", 1.0)
        check(paused < -80, f"paused should be silent ({paused:.1f} dB)")
        yield from press(world, pc, "E")
        result["plays"] = sonos.get_editor_property("Plays")
    except Exception as error:  # noqa: BLE001
        problems.append(f"{type(error).__name__}: {error}")
        try:
            result["atFailure"] = {n: str(sonos.get_editor_property(n)) for n in ("Playing", "Open", "Channel", "Volume", "Wave", "Line")}
        except Exception:  # noqa: BLE001
            pass
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
    if problems:
        u.log_error("LUNDEN_SONOS_TEST_FAILED " + json.dumps(problems, ensure_ascii=False))
        raise RuntimeError("; ".join(problems))
    u.log("LUNDEN_SONOS_TEST_OK " + json.dumps(result, ensure_ascii=False))
