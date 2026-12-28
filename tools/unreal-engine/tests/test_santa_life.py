"""#3057: Christmas Eve's sofa, the player in Santa's place, the gifts kept over a restart and the recorded laugh
(-WithRhi; -WithSound for the recording, real time), through the shared Sky clock as test_santa.py (#2349's world-time
bridge, the same santa-2710-fixture marker).

  before (14:59:50): his seat (the rest spot in his sitting pick box) and the sofa (its item) are known, nothing taken;
  sitting (15:30) with the player resting on his seat: he stays away (Santa.update's rest rule), the TV is not his;
  the player up again: he sits, his seat alone is taken;
  the player on another seat of the sofa: he still sits; asleep (18:00) with the player there: away again;
  the player up: he sleeps and every seat of the sofa is taken (Santa.reserves);
  with sound: the mixer recorded with the ambience class at 0, quiet, then over a greeting: his laugh is heard;
  the gift opened and put down on the floor, a second gift kept wrapped in the hand;
  the game restarted asleep: both gifts back (the opened toy where it lay, the parcel in the hand);
  leaves (21:00:05): the sofa free again.
Writes Saved/SantaLife3057/result.json (and the WAVs); logs LUNDEN_SANTA_LIFE_OK.
"""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import struct
import sys
import time
import wave

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/santa-contract.json").read_text(encoding="utf-8"))
VISITS = {v["label"]: v for v in C["visits"]}
MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/SantaLife3057"
AMBIENCE = "/Game/Lunden/Audio/SC_LundenAmbience"
VOLUMES = "/Game/Lunden/UI/SM_LundenVolumes"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(1600)
SOFA = ((377, 905, 150), 90, -12)       # from the TV's side: the sofa, Santa and the coffee table (test_santa.py)
GREET = ((377, 1010, 150), 90, -20)     # a step in front of him (test_santa.py)
FLOOR = ((330, 1000, 150), 90, -55)     # the floor in front of the coffee table (test_santa.py)


def ms(value):
    return round(value.timestamp() * 1000)


def civil(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def energy(path):
    with wave.open(str(path), "rb") as w:
        n, width, channels = w.getnframes(), w.getsampwidth(), w.getnchannels()
        raw = w.readframes(n)
    if width != 2:
        values = struct.unpack(f"<{len(raw) // 4}f", raw) if width == 4 else []
    else:
        values = [v / 32768 for v in struct.unpack(f"<{len(raw) // 2}h", raw)]
    peak = max((abs(v) for v in values), default=0.0)
    return {"rms": math.sqrt(sum(v * v for v in values) / max(1, len(values))), "peak": peak, "frames": n, "channels": channels}


@u.AutomationScheduler.add_latent_command
def santa_life_test():
    bridge = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not bridge:
        raise RuntimeError("The test needs a dedicated -LundenPlayersBridge directory")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        bridge = bridge.replace(encoded, decoded)
    bridge = Path(bridge)
    if not (bridge / "santa-2710-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the santa-2710-fixture marker")
    sound = "-nosound" not in u.SystemLibrary.get_command_line().lower()
    packet = bridge / "world-time.csv"
    packet.unlink(missing_ok=True)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The ordinary composed world is required")
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "sound": sound, "checks": {}, "shots": {}, "recordings": {}}
    failures = []
    deadline = time.monotonic() + 1500
    revision = 0
    state = {}

    def check(name, ok, **detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_SANTA_LIFE {name}: {'ok' if ok else 'FAILED'} {detail}")
        if not ok:
            failures.append(f"{name}: {detail}")

    def write(target):
        nonlocal revision
        revision += 1
        payload = r"\t".join(map(str, (1, revision, ms(target), ms(datetime.now(timezone.utc)), 1, 0)))
        pending = packet.with_suffix(".tmp")
        pending.write_text(f'Key,SourceString\n"Packet","{payload}"\n', encoding="utf-8-sig")
        pending.replace(packet)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}")
        yield

    def frames(n):
        for _ in range(n):
            yield from wait("frames")

    def seconds(s):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait("game time")

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                santa = u.GameplayStatics.get_all_actors_with_tag(game, "santa:l1007")
                if len(santa) == 1:
                    parts = {c.get_class().get_name(): c for c in pawn.get_components_by_class(u.ActorComponent)}
                    state.update(game=game, pawn=pawn, santa=santa[0], pc=pawn.get_controller(), rest=parts["BPC_LundenRest_C"])
                    yield from seconds(2.0)
                    u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", state["pc"])
                    return
            yield from wait("opening the ordinary map")

    def restart():
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the game")
        yield from play()

    def get(name):
        return state["santa"].get_editor_property(name)

    def at(label):
        target = civil(VISITS[label]["civil"])
        write(target)
        key = target.year * 10000 + target.month * 100 + target.day
        hour = target.hour + target.minute / 60 + target.second / 3600
        while not (get("CivilDate") == key and abs(get("CivilHour") - hour) * 3600 < .05):
            yield from wait(f"the clock at {label}")
        yield from frames(6)

    def view(where):
        (x, y, z), yaw, pitch = where
        pawn, pc = state["pawn"], state["pc"]
        eye = pc.player_camera_manager.get_camera_location()
        pawn.set_actor_location(pawn.get_actor_location() + u.Vector(x, y, z) - eye, False, True)
        pc.set_control_rotation(u.Rotator(yaw=yaw, pitch=pitch, roll=0))

    def look_at(point):
        pc = state["pc"]
        d = point - pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(d.y, d.x)), pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), roll=0))

    def key(name):
        game, pc = state["game"], state["pc"]
        bound = u.Key()
        bound.import_text(name)
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
        while not pc.is_input_key_down(bound):
            yield from wait(name + " down")
        # (#3239: released at once, as test_use_once.py: a console key held over several frames reaches the hand's
        # use more than once, so a gift put down was taken straight up again)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        while pc.is_input_key_down(bound):
            yield from wait(name + " up")
        yield from seconds(.3)

    def photo(label, where=None):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        if where:
            view(where)
        yield from frames(10)
        img = OUT / (label + ".png")
        for _ in range(4):
            img.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{img.as_posix()}" -nosuffix', state["pc"])
            while not img.is_file() or img.stat().st_size < 24:
                yield from wait(f"capturing {label}")
            yield from frames(2)
            size = viewport_capture.verify(img, None)
            if tuple(size) == (1280, 720):
                break
            yield from frames(10)
        result["shots"][label] = size

    def record(name, span, during=None):
        lib = u.AudioMixerLibrary
        lib.start_recording_output(state["game"], span + 1.0)
        if during:
            yield from during()
        yield from seconds(span)
        target = OUT / (name + ".wav")
        target.unlink(missing_ok=True)
        lib.stop_recording_output(state["game"], u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
        end = time.monotonic() + 8
        while not (target.is_file() and target.stat().st_size > 1000) and time.monotonic() < end:
            yield from wait(name + ".wav")
        yield from frames(4)
        result["recordings"][name] = energy(target) if target.is_file() else {"rms": 0.0, "peak": 0.0, "noData": True}
        return result["recordings"][name]

    def rest_spot():
        return state["rest"].get_editor_property("Spot")

    def sit(index):
        state["rest"].call_method("BeginRest", (index,))
        t0 = time.monotonic()
        while rest_spot() != index and time.monotonic() - t0 < 10:
            yield from wait("sitting down")
        yield from seconds(1.0)

    def stand():
        state["rest"].call_method("StandUp")
        t0 = time.monotonic()
        while rest_spot() >= 0 and time.monotonic() - t0 < 10:
            yield from wait("standing up")
        yield from seconds(1.0)

    def sofa_spots():
        items = list(state["rest"].get_editor_property("SpotItem"))
        return [i for i, item in enumerate(items) if item == get("SofaItem")]

    def aims_moved():
        """The sofa's spots someone else has (#3116: BPC_LundenRest.TakenSpots, rest.js `taken`)."""
        sofa = set(sofa_spots())
        return sorted(i for i in state["rest"].get_editor_property("TakenSpots") if i in sofa)

    def pick(name):
        """BPC_LundenRest.PickSpot / PickBlocked (#3116) where the view points."""
        found = state["rest"].call_method(name)
        return found[0] if isinstance(found, tuple) else found

    def rest_prompt():
        """#3116: the HUD's RestPrompt (Words, Resting, Blocked) where the view points."""
        ui = next(c for c in state["pc"].get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C")
        words, resting, blocked = ui.get_editor_property("Hud").call_method("RestPrompt", (None, 220.0))
        return str(words), bool(resting), bool(blocked)

    def greet(centre):
        view(GREET)
        yield from frames(3)
        look_at(centre)
        yield from frames(6)
        yield from key("E")

    try:
        write(civil(VISITS["before"]["civil"]))
        yield from play()
        yield from at("before")
        seat, sofa = get("SeatSpot"), get("SofaItem")
        spots = sofa_spots()
        check("sofa_known", seat >= 0 and sofa and seat in spots and len(spots) >= 2 and get("SeatsMoved") == 0 and not aims_moved(),
              seat=seat, sofa=sofa, spots=spots, moved=aims_moved())

        # the player rests on his seat: he stays away
        yield from sit(seat)
        yield from at("sitting")
        lounge = get("Tv")
        check("away_while_on_his_seat", get("State") == 0 and get("PlayerBlocked") and not get("TvLocked") and rest_spot() == seat,
              state=get("State"), blocked=get("PlayerBlocked"), locked=get("TvLocked"), spot=rest_spot())
        yield from photo("unreal-his-seat")
        yield from stand()
        yield from frames(6)
        check("sits_when_free", get("State") == 1 and not get("PlayerBlocked") and get("TvLocked") and aims_moved() == [seat],
              state=get("State"), moved=aims_moved(), tvOn=lounge.get_editor_property("Powered"))
        # #3116: only his seat is taken, so the sofa is not blocked (restTarget `blocked` needs every spot taken)
        view(GREET)
        yield from frames(3)
        look_at(state["rest"].get_editor_property("SpotAim")[seat])
        yield from frames(4)
        partial = pick("PickBlocked"), pick("PickSpot"), rest_prompt()
        check("sofa_not_blocked_while_he_sits", partial[0] == -1 and partial[1] != seat and not partial[2][2], partial=partial)

        # another seat of the sofa: he still sits; asleep with the player there: away
        other = next(i for i in spots if i != seat)
        yield from sit(other)
        check("sits_beside_player", get("State") == 1 and not get("PlayerBlocked") and rest_spot() == other, state=get("State"), spot=rest_spot())
        yield from photo("unreal-beside")
        yield from at("sleeping")
        check("away_while_on_the_sofa", get("State") == 0 and get("PlayerBlocked") and not aims_moved(), state=get("State"), moved=aims_moved())
        yield from stand()
        yield from frames(6)
        check("whole_sofa_taken", get("State") == 2 and sorted(aims_moved()) == sorted(spots) and get("SeatsMoved") == len(spots),
              state=get("State"), moved=aims_moved(), spots=spots, seatsMoved=get("SeatsMoved"))
        # E on a free-looking sofa seat while he sleeps does not sit down (#3116: PickSpot skips taken seats), and the HUD
        # says the sofa is taken (src/rest.js restTarget blocked / blockedText "Upptaget")
        view(GREET)
        yield from frames(3)
        look_at(u.Vector(505, 1169.5, 116))
        yield from frames(4)
        picked, blocked = pick("PickSpot"), pick("PickBlocked")
        prompt = rest_prompt()
        check("sofa_upptaget_while_asleep", picked == -1 and blocked in spots and prompt == ("Upptaget", False, True),
              picked=picked, blocked=blocked, prompt=prompt)
        yield from key("E")
        check("no_seat_while_asleep", rest_spot() < 0, spot=rest_spot())
        yield from photo("unreal-asleep", SOFA)

        # the laugh, recorded from the mixer (ambience at 0): quiet, then over the greeting
        if sound:
            mix = u.load_asset(VOLUMES)
            u.GameplayStatics.set_sound_mix_class_override(state["game"], mix, u.load_asset(AMBIENCE), 0.0, 1.0, 0.0, True)
            u.GameplayStatics.push_sound_mix_modifier(state["game"], mix)
            view(GREET)
            yield from seconds(1.0)
            quiet = yield from record("quiet", 2.5)
            laughs = get("Laughs")
            loud = yield from record("laugh", 3.5, lambda: greet(get("SleepCentre")))
            check("recorded_laugh", get("Laughs") == laughs + 1 and loud["peak"] > 0.02 and loud["rms"] > max(10 * quiet["rms"], 1e-4),
                  quiet=quiet, laugh=loud, laughs=get("Laughs"))
        else:
            yield from greet(get("SleepCentre"))
        t0 = time.monotonic()
        while get("Given") < 1 and time.monotonic() - t0 < 20:
            yield from wait("the first gift")
        first = get("Held")
        state["pc"].set_control_rotation(u.Rotator(yaw=0, pitch=10, roll=0))
        yield from frames(3)
        yield from key("E")  # (open it)
        view(FLOOR)
        yield from frames(3)
        yield from key("LeftMouseButton")
        anchor = get("GiftAnchors")[first]
        placed = anchor.get_actor_location()
        kept = {"first": first, "kind": get("SlotKind")[first], "at": [placed.x, placed.y, placed.z], "yaw": anchor.get_actor_rotation().yaw}
        check("first_gift_down", first >= 0 and get("SlotOpened")[first] and get("SlotPlaced")[first] and get("Held") == -1 and get("Saves") >= 3,
              saves=get("Saves"), **kept)
        yield from greet(get("SleepCentre"))
        t0 = time.monotonic()
        while get("Given") < 2 and time.monotonic() - t0 < 20:
            yield from wait("the second gift")
        second = get("Held")
        kept.update(second=second, secondKind=get("SlotKind")[second] if second >= 0 else None)
        check("second_gift_held", second >= 0 and second != first and not get("SlotOpened")[second], saves=get("Saves"), held=second)
        yield from photo("unreal-before-restart", FLOOR)

        # the game restarted asleep: both gifts are back
        yield from restart()
        yield from at("sleeping")
        anchor = get("GiftAnchors")[first]
        back = anchor.get_actor_location()
        check("gifts_restored", get("Restored") == 2 and get("SlotUsed")[first] and get("SlotOpened")[first] and get("SlotPlaced")[first]
              and get("SlotKind")[first] == kept["kind"] and (back - u.Vector(*kept["at"])).length() < 1.0
              and abs(((anchor.get_actor_rotation().yaw - kept["yaw"]) + 180) % 360 - 180) < 0.5
              and get("Held") == second and get("SlotUsed")[second] and not get("SlotOpened")[second] and get("SlotKind")[second] == kept["secondKind"],
              restored=get("Restored"), back=[back.x, back.y, back.z], held=get("Held"), kept=kept)
        check("whole_sofa_after_restart", get("State") == 2 and sorted(aims_moved()) == sorted(spots), moved=aims_moved())
        yield from photo("unreal-restored", FLOOR)
        yield from at("leaves")
        check("sofa_free_after", get("State") == 0 and not aims_moved() and get("SeatsMoved") == 0, moved=aims_moved(), seatsMoved=get("SeatsMoved"))
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
        packet.unlink(missing_ok=True)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_SANTA_LIFE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SANTA_LIFE_OK")
