"""#3017: the SYMFONISK speakers' status light, the Kaffeturbo duck, the statistics counter, the roof's muffling, the
load-failure line and a restored session, in the ordinary game map with an isolated recording of the speakers' submix.

    run-tests.ps1 -WithRhi -WithSound -FixedFps 20 -Filter Editor.Python.Lunden.test_sonos_life
Play In Editor on L_Lunden, the player's save slots moved aside (save_isolation):
1. the status light: every speaker's LED is the web's dim 0x4a4a4a while the music is off and white while it plays;
2. the counter: E on the lamp speaker plays and bumps the statistics counter `songs` by one, D (next channel while
   playing) by one more (main.js sonos.onPlay);
3. Kaffeturbo: the turbo starts, the music ducks to 0.3 (each voice's level x 0.3, the recording about 10.5 dB lower),
   the turbo ends and the music comes back;
3b. the vacuum (#3218): the running vacuum in the hand ducks the music to 0.45 when its model origin is less than
   600 cm from a speaker's (599 cm), not at 600 or 601 cm and not when it stops; with Kaffeturbo too the turbo's 0.3 wins
   and the vacuum's 0.45 is back when the turbo ends;
4. the roof: up over our flat every speaker counts as on another level and behind the roof (floor x wall);
4b. the visited flats (L1004, L1201): on each storey the listener is on level 0 and the flat's slabs, ours and its walls
   muffle as main.js behindWall with player.unit (the contract's unitFixtures);
4c. the other roofs (the contract's roofFixtures): standing on an Å-hus's hip roof the listener is aloft (level -1, the
   web's factors), on the grass beside it not (level 0, the ground's factors, the ground found within 30 cm of groundY);
   flying over that grass the feet 10 cm under ROOFS.aloft over the ground are not aloft, 10 cm over it they are;
5. a channel whose recordings cannot be loaded stays quiet and the panel says "Spelas nu: Musiken kunde inte laddas";
6. a restart: the session ends while the music plays on channel 1 at volume 5; a new session plays it again with the
   same channel and volume, and the restored play counts nothing.
Writes Saved/Sonos3017/result.json, recordings and pictures; logs LUNDEN_SONOS_LIFE_TEST_OK.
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
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SUBMIX = "/Game/Lunden/Generated/Sonos/SM_LundenSonos"
OUT = PROJECT / "Saved/Sonos3017"
C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/sonos-contract.json").read_text(encoding="utf-8"))
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_SONOS_LIFE_PROBLEM " + what)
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
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds * 10 + 30, "game time")


def press(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 10, key + " down")
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 10, key + " up")
    yield
    yield


def stand_with_eye_at(world, pawn, eye):
    top = u.Vector(eye.x, eye.y, eye.z - 100)
    hit = u.SystemLibrary.line_trace_single(world, top, top - u.Vector(0, 0, 400), u.TraceTypeQuery.ECC_VISIBILITY, True,
                                          [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    if not parts or not parts[0]:
        raise RuntimeError(f"No floor under {eye}")
    floor = parts[5]
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
    pawn.set_actor_location(u.Vector(floor.x, floor.y, floor.z + half + 2), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from at_time(world, .5)


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 30, name)
    result.setdefault("pictures", []).append(picture.name)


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
    target = OUT / (name + ".wav")
    target.unlink(missing_ok=True)
    u.AudioMixerLibrary.start_recording_output(world, seconds, submix)
    yield from at_time(world, seconds)
    u.AudioMixerLibrary.stop_recording_output(world, u.AudioRecordingExportType.WAV_FILE, name, str(OUT), submix)
    yield from until(lambda: target.is_file() and target.stat().st_size > 44, 30, name + ".wav")
    yield from at_time(world, .1)
    level = rms_db(target)
    result.setdefault("recordings", {})[name] = round(level, 2)
    return level


def eye_of(fixture):
    x, y, z = fixture["eye"]
    return u.Vector(100 * x, 100 * z, 100 * y)


def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def led_colours(world, sonos):
    """Each status light's BaseColorFactor (its LED actor's material), as (r, g, b)."""
    out = []
    for ident in sonos.get_editor_property("LedIds"):
        actors = u.GameplayStatics.get_all_actors_with_tag(world, u.Name(str(ident)))
        if not actors:
            out.append(None)
            continue
        mesh = actors[0].get_component_by_class(u.StaticMeshComponent)
        material = mesh.get_material(0)
        if isinstance(material, u.MaterialInstanceDynamic):
            read = getattr(material, "get_vector_parameter_value", None) or getattr(material, "k2_get_vector_parameter_value")
            c = read("BaseColorFactor")
        else:
            c = u.MaterialEditingLibrary.get_material_instance_vector_parameter_value(material, "BaseColorFactor")
        out.append((round(c.r, 4), round(c.g, 4), round(c.b, 4)))
    return out


def fly_to(world, pawn, at):
    pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
    pawn.set_actor_location(at, False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from at_time(world, .3)


def nearest_speaker(world, sonos, at):
    out = []
    for ident in sonos.get_editor_property("SpeakerIds"):
        actor = u.GameplayStatics.get_all_actors_with_tag(world, u.Name(str(ident)))[0]
        out.append((actor.get_actor_location() - at).length())
    return min(out)


def vacuum_at(world, pawn, sonos, vacuum, lamp, want):
    """Fly so that the held vacuum's origin is `want` cm from the lamp speaker's (along the line it is on now, from the
    north-west, away from the other two); returns the measured distance to the nearest speaker."""
    for _ in range(4):
        v = vacuum.get_actor_location()
        d = (v - lamp).length()
        if abs(d - want) < .02:
            break
        goal = lamp + (v - lamp) * (want / d)
        yield from fly_to(world, pawn, pawn.get_actor_location() + (goal - v))
    yield from at_time(world, .4)  # (DuckNow runs a tenth of a second at a time)
    return nearest_speaker(world, sonos, vacuum.get_actor_location())


def stats_count(pc, key):
    stats = pc.get_component_by_class(u.load_class(None, STATS))
    saved = stats.call_method("LoadStats")
    return int({str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}.get(key, 0))


def session(name):
    """Generator: a PIE session on L_Lunden; returns (world, pawn, pc, sonos) once the Sonos actor is there."""
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    LEVELS.editor_request_begin_play()
    world = yield from until(WORLDS.get_game_world, 60, name + ": game world")
    pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 60, name + ": player")
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) > 2, 240, name + ": the game clock")
    pc = pawn.get_controller()
    sonos = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sonos") or [None])[0],
                             30, name + ": Sonos actor")
    u.SystemLibrary.execute_console_command(world, "au.NeverDisableSubmixes 1", pc)
    return world, pawn, pc, sonos


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    slots = save_isolation.isolate()
    sonos = None
    dim = tuple(round(srgb(C["led"]["off"] >> s & 255), 4) for s in (16, 8, 0))
    white = tuple(round(srgb(C["led"]["on"] >> s & 255), 4) for s in (16, 8, 0))
    try:
        world, pawn, pc, sonos = yield from session("first")
        submix = u.load_asset(SUBMIX)
        result["finalOutputGain"] = u.SystemLibrary.get_console_variable_float_value("au.LinearGainScalarForFinalOutut")
        if result["finalOutputGain"] != 0:
            raise RuntimeError("run with run-tests.ps1 -WithSound")
        yield from at_time(world, .5)

        # 1. the status light while off
        off = led_colours(world, sonos)
        result["ledOff"] = off
        check(len(off) == 3 and all(c == dim for c in off), f"the status lights should be dim while off: {off}, want {dim}")

        # 2. E plays and counts one song; D counts another
        living = next(f for f in C["fixtures"] if f["room"] == "vardagsrum")
        yield from stand_with_eye_at(world, pawn, eye_of(living))
        lamp = sonos.get_editor_property("SpeakerAt")[2]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), lamp))
        yield from at_time(world, .3)
        songs0 = stats_count(pc, C["counter"])
        yield from press(world, pc, "E")
        yield from until(lambda: sonos.get_editor_property("Playing") and sonos.get_editor_property("Open"), 10, "E plays")
        yield from at_time(world, .3)
        on = led_colours(world, sonos)
        result["ledOn"] = on
        check(all(c == white for c in on), f"the status lights should be white while playing: {on}")
        songs1 = stats_count(pc, C["counter"])
        yield from press(world, pc, "D")
        yield from until(lambda: sonos.get_editor_property("Channel") == 1, 10, "D: next channel")
        yield from at_time(world, .2)
        songs2 = stats_count(pc, C["counter"])
        result["songs"] = [songs0, songs1, songs2]
        check(songs1 == songs0 + 1 and songs2 == songs0 + 2, f"songs should count E and D: {result['songs']}")

        # 3. Kaffeturbo ducks the music
        for _ in range(3):
            yield from press(world, pc, "W")
        yield from until(lambda: sonos.get_editor_property("Volume") == C["start"] + 3, 10, "volume up")
        yield from at_time(world, .5)
        full_levels = list(sonos.get_editor_property("Levels"))
        full = yield from record(world, submix, "before-turbo", 3.0)
        turbo = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:turbo")[0]
        turbo.call_method("Drink", (float(turbo.get_editor_property("CupsNeeded")),))
        yield from until(lambda: turbo.get_editor_property("Active"), 10, "turbo on")
        yield from until(lambda: abs(sonos.get_editor_property("Duck") - C["duck"]["turbo"]) < 1e-6, 10, "duck")
        yield from at_time(world, .6)
        ducked_levels = list(sonos.get_editor_property("Levels"))
        ducked = yield from record(world, submix, "turbo", 3.0)
        yield from shot(world, pc, "turbo-ducked")
        turbo.call_method("StopTurbo")
        yield from until(lambda: abs(sonos.get_editor_property("Duck") - 1) < 1e-6, 10, "duck back")
        want = [v * C["duck"]["turbo"] for v in full_levels]
        result["turbo"] = {"levels": [full_levels, ducked_levels], "db": round(full - ducked, 2),
                           "webDb": round(-20 * math.log10(C["duck"]["turbo"]), 2)}
        check(all(abs(a - b) < 1e-6 for a, b in zip(ducked_levels, want)), f"turbo: voice levels {ducked_levels}, want {want}")
        check(abs((full - ducked) + 20 * math.log10(C["duck"]["turbo"])) < 3, f"turbo duck recorded {full - ducked:.1f} dB")

        # 3b. the running vacuum near a speaker (#3218)
        mess = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:mess")[0]
        vacuum = mess.get_editor_property("Vacuum")
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        tag = str(mess.get_editor_property("VacuumId"))
        box = u.GameplayStatics.get_all_actors_with_tag(world, u.Name("carry:" + tag))[0]
        hand.call_method("Take", ([str(t) for t in hand.get_editor_property("ItemTags")].index(tag), vacuum, box))
        yield from at_time(world, .3)
        check(hand.get_editor_property("HeldActor") == vacuum, "the vacuum should be in the hand")
        mess.set_editor_property("Running", True)
        lamp_actor = u.GameplayStatics.get_all_actors_with_tag(world, u.Name(str(sonos.get_editor_property("SpeakerIds")[2])))[0]
        lamp_at = lamp_actor.get_actor_location()
        # from the north-west and low (x 100, z 100 cm), so the kitchen and bedroom speakers stay over 7 m away
        start = lamp_at + u.Vector(-355, -472, 100)
        yield from fly_to(world, pawn, pawn.get_actor_location() + (start - vacuum.get_actor_location()))
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                     lamp_at + u.Vector(0, 0, 30)))
        yield from at_time(world, .2)
        gain = C["masterGain"] * C["gain"] * (sonos.get_editor_property("Volume") / C["steps"]) ** 1.5
        rows = {}
        def duck_row(name, distance):
            levels, k = list(sonos.get_editor_property("Levels")), list(sonos.get_editor_property("K"))
            rows[name] = {"distance": round(distance, 3), "running": mess.get_editor_property("Running"),
                          "near": sonos.get_editor_property("VacuumClose"), "duck": round(sonos.get_editor_property("Duck"), 6),
                          "share": [round(a / (b * gain), 6) for a, b in zip(levels, k) if b]}
            return rows[name]
        for want in (599.0, 600.05, 601.0):
            d = yield from vacuum_at(world, pawn, sonos, vacuum, lamp_at, want)
            row = duck_row(f"{want:g}", d)
            duck = C["duck"]["vacuum"] if d < C["duck"]["vacuumRadiusCm"] else 1.0
            check(abs(d - want) < .5 and row["running"], f"vacuum at {want}: measured {d:.3f} cm, running {row['running']}")
            check(row["near"] == (d < C["duck"]["vacuumRadiusCm"]) and abs(row["duck"] - duck) < 1e-6
                  and all(abs(x - duck) < 1e-5 for x in row["share"]), f"vacuum at {d:.3f} cm: {row}, want duck {duck}")
        check(rows["599"]["duck"] == C["duck"]["vacuum"] and rows["600.05"]["duck"] == 1 and rows["601"]["duck"] == 1,
              f"the vacuum's duck at 599 / 600 / 601 cm: {rows}")
        d = yield from vacuum_at(world, pawn, sonos, vacuum, lamp_at, 599.0)
        mess.set_editor_property("Running", False)
        yield from at_time(world, .4)
        row = duck_row("stopped", d)
        check(not row["near"] and row["duck"] == 1, f"a stopped vacuum does not duck: {row}")
        mess.set_editor_property("Running", True)
        yield from at_time(world, .4)
        check(duck_row("again", d)["duck"] == C["duck"]["vacuum"], f"running again it ducks: {rows['again']}")
        turbo.call_method("Drink", (float(turbo.get_editor_property("CupsNeeded")),))
        yield from until(lambda: turbo.get_editor_property("Active"), 10, "turbo on with the vacuum")
        yield from at_time(world, .4)
        row = duck_row("turbo+vacuum", d)
        check(row["near"] and abs(row["duck"] - C["duck"]["turbo"]) < 1e-6, f"Kaffeturbo goes before the vacuum: {row}")
        turbo.call_method("StopTurbo")
        yield from at_time(world, .4)
        row = duck_row("turbo over", d)
        check(abs(row["duck"] - C["duck"]["vacuum"]) < 1e-6, f"after the turbo the vacuum's duck is back: {row}")
        mess.set_editor_property("Running", False)
        yield from at_time(world, .4)
        check(duck_row("off", d)["duck"] == 1, f"the vacuum off: the music is back: {rows['off']}")
        # (the picture: the running vacuum in the hand by the lamp speaker, its light white, the music ducked)
        yield from stand_with_eye_at(world, pawn, eye_of(living))
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                     lamp_at + u.Vector(0, 0, 25)))
        mess.set_editor_property("Running", True)
        yield from at_time(world, .5)
        row = duck_row("by the lamp", nearest_speaker(world, sonos, vacuum.get_actor_location()))
        check(row["near"] and abs(row["duck"] - C["duck"]["vacuum"]) < 1e-6, f"the vacuum by the lamp ducks: {row}")
        yield from shot(world, pc, "vacuum-by-lamp")
        mess.set_editor_property("Running", False)
        yield from at_time(world, .4)
        result["vacuum"] = rows
        hand.call_method("Release", (box.get_actor_location(), box.get_actor_rotation(), True))
        yield from stand_with_eye_at(world, pawn, eye_of(living))

        # 4. up on our flat's roof
        roof = u.Vector(50 * C["size"]["x"], 50 * C["size"]["z"], 100 * C["roof"]["unitTop"] + 100)
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(roof, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from at_time(world, .5)
        sonos.call_method("UpdateRooms")
        k = list(sonos.get_editor_property("K"))
        result["roof"] = {"level": sonos.get_editor_property("Level"), "k": k,
                          "eye": [round(v) for v in pc.player_camera_manager.get_camera_location().to_tuple()]}
        check(sonos.get_editor_property("Level") == -1, "up on the roof the listener's level should be -1")
        check(all(abs(f - C["floor"] * C["wall"]) < 1e-9 for f in k), f"roof room factors {k}, web {C['floor'] * C['wall']}")
        # 4b. the visited flats
        flats = []
        for f in C["unitFixtures"]:
            yield from stand_with_eye_at(world, pawn, eye_of(f))
            sonos.call_method("UpdateRooms")
            k = list(sonos.get_editor_property("K"))
            row = {"unit": f["unit"], "storey": f["unitLevel"], "index": sonos.get_editor_property("Unit"),
                   "unitLevel": sonos.get_editor_property("UnitLevel"), "level": sonos.get_editor_property("Level"), "k": k,
                   "web": [s["room"] for s in f["speakers"]],
                   "eye": [round(v) for v in pc.player_camera_manager.get_camera_location().to_tuple()]}
            flats.append(row)
            check(row["index"] == f["index"] and row["unitLevel"] == f["unitLevel"] and row["level"] == 0,
                  f"{f['unit']} storey {f['unitLevel']}: in flat {row['index']} storey {row['unitLevel']} level {row['level']}")
            check(all(abs(a - b) < 1e-9 for a, b in zip(k, row["web"])), f"{f['unit']} storey {f['unitLevel']}: room factors {k}, web {row['web']}")
        result["visitedFlats"] = flats
        # 4c. the other roofs
        spots = {f["spot"]: f for f in C["roofFixtures"]}

        def rooms(name):
            sonos.call_method("UpdateRooms")
            row = {"where": name, "level": sonos.get_editor_property("Level"), "aloft": sonos.get_editor_property("Aloft"),
                   "groundCm": round(sonos.get_editor_property("GroundCm"), 1), "groundHit": sonos.get_editor_property("GroundHit"),
                   "k": list(sonos.get_editor_property("K")),
                   "eye": [round(v) for v in pc.player_camera_manager.get_camera_location().to_tuple()]}
            return row

        roofs = []
        f = spots["a-hus-roof"]
        x, y = 100 * f["at"][0], 100 * f["at"][1]
        top = u.Vector(x, y, 100 * f["ground"] + 3000)
        hit = u.SystemLibrary.line_trace_single(world, top, top - u.Vector(0, 0, 3000), u.TraceTypeQuery.ECC_VISIBILITY, True,
                                              [pawn], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
        parts = hit.to_tuple() if hit else None
        check(parts and parts[0] and parts[5].z > 100 * (f["ground"] + C["roof"]["aloft"]), f"no Å-hus roof under {top}: {parts and parts[5]}")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        pawn.set_actor_location(u.Vector(x, y, parts[5].z + half + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from at_time(world, .8)
        row = rooms("a-hus-roof")
        row["web"] = [s_["aloft"] for s_ in f["speakers"]]
        row["roofCm"] = round(parts[5].z, 1)
        roofs.append(row)
        check(row["aloft"] and row["level"] == -1, f"on the Å-hus roof the listener should be aloft: {row}")
        check(all(abs(a - b) < 1e-9 for a, b in zip(row["k"], row["web"])), f"Å-hus roof: room factors {row['k']}, web {row['web']}")
        yield from shot(world, pc, "a-hus-roof")
        g = spots["a-hus-grass"]
        gx, gy = 100 * g["at"][0], 100 * g["at"][1]
        yield from stand_with_eye_at(world, pawn, u.Vector(gx, gy, 100 * g["ground"] + 162))
        row = rooms("a-hus-grass")
        row["web"] = [s_["ground"] for s_ in g["speakers"]]
        roofs.append(row)
        check(not row["aloft"] and row["level"] == 0, f"on the grass beside the Å-hus the listener is not aloft: {row}")
        check(row["groundHit"] and abs(row["groundCm"] - 100 * g["ground"]) < 30, f"the grass's ground {row['groundCm']}, web {100 * g['ground']}")
        check(all(abs(a - b) < 1e-9 for a, b in zip(row["k"], row["web"])), f"grass: room factors {row['k']}, web {row['web']}")
        for over, want in ((-10, False), (10, True)):
            feet = 100 * (g["ground"] + C["roof"]["aloft"]) + over
            yield from fly_to(world, pawn, u.Vector(gx, gy, feet + 300))
            cam = pc.player_camera_manager.get_camera_location().z
            yield from fly_to(world, pawn, u.Vector(gx, gy, feet + 300 + (feet + 162 - cam)))
            row = rooms(f"grass, feet {over:+d} cm round ROOFS.aloft")
            row["feetCm"] = round(row["eye"][2] - 162, 1)
            roofs.append(row)
            check(row["aloft"] == want and row["level"] == (-1 if want else 0), f"flying over the grass: {row}")
        result["otherRoofs"] = roofs
        yield from stand_with_eye_at(world, pawn, eye_of(living))

        # 5. a channel that cannot be loaded
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), lamp))
        waves = list(sonos.get_editor_property("Waves"))
        ch = 2
        start = sum(len(c["tracks"]) for c in C["channels"][:ch])
        count = len(C["channels"][ch]["tracks"])
        broken = list(waves)
        for i in range(start, start + count):
            broken[i] = None
        sonos.set_editor_property("Waves", broken)
        yield from press(world, pc, "D")
        yield from until(lambda: sonos.get_editor_property("Channel") == ch, 10, "D: the broken channel")
        yield from at_time(world, .3)
        line = str(sonos.get_editor_property("Line"))
        result["failed"] = {"unavailable": sonos.get_editor_property("Unavailable"), "voices": len(sonos.get_editor_property("Voices")),
                            "line": line}
        check(sonos.get_editor_property("Unavailable"), "a channel with no loadable recording should be unavailable")
        check(len(sonos.get_editor_property("Voices")) == 0, "an unavailable channel plays nothing")
        check(C["texts"]["now"] + C["texts"]["failed"] in line, f"the panel should say the music could not be loaded: {line!r}")
        yield from shot(world, pc, "load-failed")
        sonos.set_editor_property("Waves", waves)
        for _ in range(5):  # (round to channel 1 again)
            yield from press(world, pc, "D")
        yield from until(lambda: sonos.get_editor_property("Channel") == 1, 10, "channel 1 again")
        check(not sonos.get_editor_property("Unavailable"), "a loadable channel plays again")
        for _ in range(3):
            yield from press(world, pc, "S")
        yield from until(lambda: sonos.get_editor_property("Volume") == 5, 10, "volume 5")
        yield from press(world, pc, "E")
        yield from until(lambda: not sonos.get_editor_property("Open"), 10, "E closes")
        before_restart = stats_count(pc, C["counter"])
        result["beforeRestart"] = {"channel": sonos.get_editor_property("Channel"), "volume": sonos.get_editor_property("Volume"),
                                   "playing": sonos.get_editor_property("Playing"), "songs": before_restart}

        # 6. a restart
        LEVELS.editor_request_end_play()
        yield from until(lambda: not WORLDS.get_game_world(), 60, "the first session ends")
        yield from at_time_wall(2)
        world, pawn, pc, sonos = yield from session("second")
        yield from until(lambda: sonos.get_editor_property("Playing"), 20, "the music plays again")
        yield from at_time(world, .5)
        after = {"channel": sonos.get_editor_property("Channel"), "volume": sonos.get_editor_property("Volume"),
                 "playing": sonos.get_editor_property("Playing"), "songs": stats_count(pc, C["counter"]),
                 "voices": len(sonos.get_editor_property("Voices")), "led": led_colours(world, sonos)}
        result["afterRestart"] = after
        check(after["channel"] == 1 and after["volume"] == 5, f"the restart should keep channel 1 and volume 5: {after}")
        check(after["voices"] == 3, "the restored music plays in all three speakers")
        check(after["songs"] == before_restart, f"a restored play counts nothing: {before_restart} -> {after['songs']}")
        check(all(c == white for c in after["led"]), f"the lights are white again: {after['led']}")
    except Exception as error:  # noqa: BLE001
        problems.append(f"{type(error).__name__}: {error}")
        try:
            result["atFailure"] = {n: str(sonos.get_editor_property(n)) for n in
                                   ("Playing", "Open", "Channel", "Volume", "Wave", "Line", "Duck", "Unavailable", "LedSets")}
        except Exception:  # noqa: BLE001
            pass
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if WORLDS.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
    if problems:
        u.log_error("LUNDEN_SONOS_LIFE_TEST_FAILED " + json.dumps(problems, ensure_ascii=False))
        raise RuntimeError("; ".join(problems))
    u.log("LUNDEN_SONOS_LIFE_TEST_OK " + json.dumps(result, ensure_ascii=False))


def at_time_wall(seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        yield
