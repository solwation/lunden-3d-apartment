"""#3048: the New Year flutes as glasses, the toast, the mains gate and the fireworks' sounds on the ordinary map
(-WithRhi; -WithSound for the recordings), through the shared Sky clock as test_new_year.py (#2349's world-time bridge).

Run with -LundenPlayersBridge=<an empty private directory holding the new-year-2709-fixture marker>. Then:
  the mains gate: the countdown with PowerAvailable 0 switches no set on; the mains back on during it does (`allowed`);
  in the countdown (paused): E on a flute takes it (the claim marker on first), the prompt, a click sips (DRINKS.sip,
      the level mesh, the gulp's SipT), the right button toasts with a TOAST.newYear line; six sips empty it, a seventh
      does nothing; E on the coffee table puts it down there;
  over midnight: every launch and burst queues its sound with soundPos's gain, distance and delay (x 0.45 indoors), and
      the queued sounds play;
  with sound: the silent mixer recorded with the ambience class at 0: nothing before midnight, the fireworks after it,
      and nothing again with the settings' Ljudeffekter at 0 (SC_LundenEffects through SM_LundenVolumes);
  after 04:00: the flutes at home are gone, the one put down stays; taken again, its toast says TOAST.lines.
#3237: the hand's arm round the flute in the hand (flute_hand.py): the hand shown (ActiveHandMode 3) and fixed on the flute
  (its place in the flute's frame the same held, at the top of the sip and of the toast), gone once it is put down.
Pictures: the flute in the hand, the sip, the toast, put down, the flutes after 04:00. Writes
Saved/NewYearGlasses3048/result.json (and the WAVs); logs LUNDEN_NEW_YEAR_GLASSES_OK.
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

C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/newyear-contract.json").read_text(encoding="utf-8"))
MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/NewYearGlasses3048"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)
ROOM = u.Vector(330, 1180, 150)           # test_new_year.py's view of the coffee table (the direction we come from)
YARD = ((-1600, 1400, 162), 90, 35)       # the courtyard, looking up over the fireworks' area
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
AMBIENCE = "/Game/Lunden/Audio/SC_LundenAmbience"
VOLUMES = "/Game/Lunden/UI/SM_LundenVolumes"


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
def new_year_glasses():
    bridge = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not bridge:
        raise RuntimeError("The test needs a dedicated -LundenPlayersBridge directory")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        bridge = bridge.replace(encoded, decoded)
    bridge = Path(bridge)
    if not (bridge / "new-year-2709-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the new-year-2709-fixture marker")
    packet = bridge / "world-time.csv"
    packet.unlink(missing_ok=True)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The ordinary composed world is required")
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    sound = "-nosound" not in u.SystemLibrary.get_command_line().lower()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "sound": sound, "checks": {}, "shots": {}, "recordings": {}}
    failures = []
    deadline = time.monotonic() + 560
    revision = 0
    state = {}

    def check(name, ok, **detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_NEW_YEAR_GLASSES {name}: {'ok' if ok else 'FAILED'} {detail}")
        if not ok:
            failures.append(f"{name}: {detail}")

    def write(target, paused=True):
        nonlocal revision
        revision += 1
        sent = ms(datetime.now(timezone.utc))
        payload = r"\t".join(map(str, (1, revision, ms(target), sent, int(paused), 0)))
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

    def seconds(span):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + span
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait(f"{span} s of play")

    def get(name):
        return state["ny"].get_editor_property(name)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                ny = u.GameplayStatics.get_all_actors_with_tag(game, "new-year:l1007")
                skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
                if len(ny) == 1 and len(skies) == 1:
                    state.update(game=game, pawn=pawn, ny=ny[0], sky=skies[0], pc=pawn.get_controller())
                    yield from seconds(2.0)
                    return
            yield from wait("opening the ordinary map")

    def reach(target):
        key = target.year * 10000 + target.month * 100 + target.day
        hour = target.hour + target.minute / 60 + (target.second + target.microsecond / 1e6) / 3600
        while not (get("CivilDate") == key and abs(get("CivilHour") - hour) * 3600 < .02):
            yield from wait(f"the clock at {target}")
        yield from frames(4)

    def at(text, paused=True):
        write(civil(text), paused)
        yield from reach(civil(text))

    def eye():
        return state["pc"].player_camera_manager.get_camera_location()

    def look(from_, to):
        pawn, pc = state["pawn"], state["pc"]
        pawn.set_actor_location(pawn.get_actor_location() + from_ - eye(), False, True)
        rot = u.MathLibrary.find_look_at_rotation(from_, to)
        pc.set_control_rotation(rot)

    def view(where):
        (x, y, z), yaw, pitch = where
        pawn, pc = state["pawn"], state["pc"]
        pawn.set_actor_location(pawn.get_actor_location() + u.Vector(x, y, z) - eye(), False, True)
        pc.set_control_rotation(u.Rotator(yaw=yaw, pitch=pitch, roll=0))

    def press(key, counter, label):
        """The key for one tick until `counter` moves (at most three presses)."""
        before = get(counter)
        for _ in range(3):
            u.SystemLibrary.execute_console_command(state["game"], f"Input.+key {key} 1", state["pc"])
            yield from frames(2)
            u.SystemLibrary.execute_console_command(state["game"], f"Input.-key {key}", state["pc"])
            end = u.GameplayStatics.get_time_seconds(state["game"]) + 1.0
            while get(counter) == before and u.GameplayStatics.get_time_seconds(state["game"]) < end:
                yield from wait(label)
            if get(counter) != before:
                return True
        return False

    def photo(label):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        img = OUT / (label + ".png")
        for _ in range(4):
            img.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{img.as_posix()}" -nosuffix', state["pc"])
            while not img.is_file() or img.stat().st_size < 24:
                yield from wait(f"capturing {label}")
            yield from frames(2)
            size = viewport_capture.verify(img, None)
            if tuple(size) in ((1280, 720), (1280, 800)):
                break
            yield from frames(10)
        result["shots"][label] = size
        cam = state["pc"].player_camera_manager
        e, r = cam.get_camera_location(), cam.get_camera_rotation()
        result.setdefault("poses", {})[label] = {"eye": [e.x, e.y, e.z], "yaw": r.yaw, "pitch": r.pitch,
                                                 "sipT": get("SipT"), "toastT": get("ToastT"), "fill": list(get("FluteFill"))}

    def record(name, span):
        lib = u.AudioMixerLibrary
        lib.start_recording_output(state["game"], span + 1.0)
        yield from seconds(span)
        target = OUT / (name + ".wav")
        target.unlink(missing_ok=True)
        lib.stop_recording_output(state["game"], u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
        end = time.monotonic() + 8
        while not (target.is_file() and target.stat().st_size > 1000) and time.monotonic() < end:
            yield from wait(name + ".wav")
        yield from frames(4)
        # (no file: the main submix had no data, "No audio data": with nothing playing it auto-disables, i.e. silence)
        result["recordings"][name] = energy(target) if target.is_file() else {"rms": 0.0, "peak": 0.0, "noData": True}
        return result["recordings"][name]

    def frozen(label, name, value):
        """A picture in the middle of a motion: game time stopped (global time dilation), SipT / ToastT at `value`."""
        u.GameplayStatics.set_global_time_dilation(state["game"], 0.0001)
        state["ny"].set_editor_property(name, value)
        yield from frames(4)
        grip(label)
        yield from photo(label)
        u.GameplayStatics.set_global_time_dilation(state["game"], 1.0)

    def grip(label):
        """#3237: where the right hand is in the held flute's frame, and whether it is shown."""
        hand = state.get("hand")
        if not hand:
            return
        part = list(hand.get_editor_property("HandParts"))[0]
        glass = list(get("Glasses"))[0]
        at = glass.get_actor_transform().inverse_transform_location(part.get_world_location())
        result.setdefault("grips", {})[label] = {"inFlute": [round(v, 2) for v in (at.x, at.y, at.z)], "visible": part.is_visible(),
                                                 "mode": hand.get_editor_property("ActiveHandMode")}

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], u.load_asset(MPC), "PowerAvailable", 1.0 if on else 0.0)

    try:
        write(civil("2026-12-31T23:59:40"))
        yield from play()
        u.SystemLibrary.execute_console_command(state["game"], "DisableAllScreenMessages", state["pc"])
        yield from reach(civil("2026-12-31T23:59:40"))
        tvs = list(get("Tvs"))
        for t in tvs:
            if t.get_editor_property("Powered"):
                t.call_method("Toggle")
        yield from frames(4)

        # the mains gate (NewYear's `allowed`): a cut keeps every set off in the countdown; the mains back on, they go on
        power(False)
        yield from frames(4)
        yield from at("2026-12-31T23:59:55")
        yield from frames(10)
        cut = {"powerOk": get("PowerOk"), "engaged": get("Engaged"), "engagements": get("Engagements"),
               "on": [t.get_editor_property("Powered") for t in tvs]}
        check("mains_cut_no_tvs", not cut["powerOk"] and not cut["engaged"] and get("Phase") == 1 and not any(cut["on"]), **cut)
        power(True)
        # #3376: wait for NewYear's tick to see the mains (PowerOk) and switch the sets on, at most 2 s of play, instead of
        # a fixed count of editor frames (with a slow start the actor ticked later than ten frames)
        since = u.GameplayStatics.get_time_seconds(state["game"])
        end = since + 2.0
        while not (get("PowerOk") and get("Engaged") and all(t.get_editor_property("Powered") for t in tvs)) \
                and u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait("the mains back on")
        result["mainsBackAfter"] = round(u.GameplayStatics.get_time_seconds(state["game"]) - since, 3)
        yield from frames(4)
        back = {"powerOk": get("PowerOk"), "engaged": get("Engaged"), "on": [t.get_editor_property("Powered") for t in tvs]}
        check("mains_back_tvs_on", back["powerOk"] and back["engaged"] and all(back["on"]) and get("Engagements") == 1, **back)

        # a flute: take, sip, toast, empty, put down
        glasses, picks = list(get("Glasses")), list(get("Picks"))
        check("flutes_out", get("GlassesOut") and all(not g.get_editor_property("hidden") for g in glasses), out=get("GlassesOut"))
        # #3491: they stand on the coffee table wherever it is, and are not shown while it is hidden for its preview
        table, was = get("Table"), [g.get_actor_location() for g in glasses]
        home = table.get_actor_location()
        step = u.Vector(35, -25, 0)
        table.set_actor_location(home + step, False, True)
        yield from frames(4)
        off = [(g.get_actor_location() - w - step).length() for g, w in zip(glasses, was)]
        check("flutes_follow_table", max(off) < .1, off=off)
        table.set_actor_hidden_in_game(True)
        yield from frames(4)
        check("flutes_hidden_with_table", all(g.get_editor_property("hidden") for g in glasses))
        table.set_actor_hidden_in_game(False)
        table.set_actor_location(home, False, True)
        yield from frames(4)
        target = picks[0].get_actor_location()
        look(ROOM, target)
        yield from frames(8)
        hand = next(c for c in state["pawn"].get_components_by_class(u.ActorComponent) if "LundenHand" in c.get_class().get_name()
                    and "Wash" not in c.get_class().get_name())
        result["aim"] = {"eye": str(eye()), "target": str(target), "reach": hand.get_editor_property("Reach"),
                         "hit": str(hand.get_editor_property("HitActor").get_actor_label()) if hand.get_editor_property("HitActor") else None}
        check("aim_claims", get("Claim") and "ta champagneglaset" in str(get("Hint")), claim=get("Claim"), hint=str(get("Hint")))
        took = yield from press("E", "Takes", "taking a flute")
        check("take", took and get("Holding") == 0 and list(get("FluteState"))[0] == 1, holding=get("Holding"), state=list(get("FluteState")))
        # look a little down at the room, as one stands with a glass
        state["pc"].set_control_rotation(u.Rotator(yaw=state["pc"].get_control_rotation().yaw, pitch=-5, roll=0))
        yield from frames(8)
        check("hint_held", "dricka" in str(get("Hint")) and "skåla" in str(get("Hint")), hint=str(get("Hint")))
        state["hand"] = hand
        grip("unreal-flute-held")
        yield from photo("unreal-flute-held")
        full = list(get("FluteFill"))[0]
        sipped = yield from press("LeftMouseButton", "Sips", "a sip")
        lifted = get("SipT")
        yield from frozen("unreal-flute-sip", "SipT", .5)  # (the top of the sip: sin(pi / 2))
        fill = list(get("FluteFill"))[0]
        check("sip", sipped and abs(full - fill - C["flutes"]["sip"]) < 1e-6 and lifted > .5, full=full, fill=fill, sipT=lifted)
        yield from seconds(1.0)
        toasted = yield from press("RightMouseButton", "Toasts", "a toast")
        yield from frozen("unreal-flute-toast", "ToastT", .5)  # (the top of the raise)
        check("toast_new_year", toasted and str(get("LastToast")) in C["toast"]["newYear"], line=str(get("LastToast")), toasts=get("Toasts"))
        for _ in range(len(C["flutes"]["levels"]) - 1):
            yield from seconds(C["flutes"]["cooldown"] + .1)
            yield from press("LeftMouseButton", "Sips", "sipping it empty")
        fill = list(get("FluteFill"))[0]
        wine = list(get("WineComps"))[0]
        check("emptied", get("Sips") == len(C["flutes"]["levels"]) and fill <= .01 and wine.get_editor_property("hidden_in_game"),
              sips=get("Sips"), fill=fill)
        yield from seconds(C["flutes"]["cooldown"] + .1)
        dry = yield from press("LeftMouseButton", "Sips", "a sip from an empty glass")
        check("empty_no_sip", not dry and get("Sips") == len(C["flutes"]["levels"]), sips=get("Sips"))
        # put it down on the floor in front of the coffee table (towards us from the flutes)
        feet = state["pawn"].get_actor_location().z - state["pawn"].capsule_component.get_scaled_capsule_half_height()
        floor_at = u.Vector(375, 1075, 47)  # (the coffee table's top, between the flutes and us)
        look(ROOM, floor_at)
        yield from frames(8)
        check("aim_floor", get("Claim") and "ställa ner" in str(get("Hint")), claim=get("Claim"), hint=str(get("Hint")))
        put = yield from press("E", "Puts", "putting the flute down")
        placed = list(get("FlutePos"))[0]
        check("put_down", put and get("Holding") == -1 and list(get("FluteState"))[0] == 2, placed=str(placed), feet=feet)
        yield from frames(6)
        grip("unreal-flute-put")
        g3237 = result.get("grips", {})
        held = [g3237.get(k) for k in ("unreal-flute-held", "unreal-flute-sip", "unreal-flute-toast")]
        spread = max((math.dist(a["inFlute"], b["inFlute"]) for a in held for b in held if a and b), default=None)
        check("hand_round_flute", all(h and h["visible"] and h["mode"] == 3 for h in held) and spread is not None and spread < 1.0
              and g3237["unreal-flute-put"]["mode"] != 3, spreadCm=spread, grips=g3237)
        yield from photo("unreal-flute-put")

        # over midnight: the launches and bursts queue their sounds (soundPos) and they play
        if sound:
            amb = u.load_asset(AMBIENCE)
            mix = u.load_asset(VOLUMES)
            u.GameplayStatics.set_sound_mix_class_override(state["game"], mix, amb, 0.0, 1.0, 0.0, True)
            u.GameplayStatics.push_sound_mix_modifier(state["game"], mix)
            view(YARD)
            yield from seconds(1.0)
            result["recordings"]["quiet"] = (yield from record("quiet", 3.0))
        view(YARD) if sound else None
        write(civil("2026-12-31T23:59:58.500000"), paused=False)
        while get("Phase") != 2:
            yield from wait("the greeting")
        t0 = time.monotonic()
        while get("Bursts") < 3 and time.monotonic() - t0 < 60:
            yield from wait("bursts")
        yield from seconds(1.0)
        d, gain, delay, indoors = get("LastSoundDistance"), get("LastSoundGain"), get("LastSoundDelay"), get("Indoors")
        s = C["sound"]
        expected = min(1, s["near"] / (s["near"] + s["perMetre"] * d)) * (s["indoors"] if indoors else 1)
        check("sounds_queued", get("SoundsQueued") >= get("Launches") + get("Bursts") - 2 and get("SoundsPlayed") >= 3
              and abs(gain - expected) < 1e-4 and abs(delay - min(d / s["speed"], s["maxDelay"])) < 1e-4,
              queued=get("SoundsQueued"), played=get("SoundsPlayed"), launches=get("Launches"), bursts=get("Bursts"),
              distance=d, gain=gain, expected=expected, delay=delay, indoors=indoors)
        if sound:
            loud = yield from record("fireworks", 4.0)
            effects = u.load_asset(EFFECTS)
            u.GameplayStatics.set_sound_mix_class_override(state["game"], mix, effects, 0.0, 1.0, 0.0, True)
            u.GameplayStatics.push_sound_mix_modifier(state["game"], mix)
            yield from seconds(.5)
            muted = yield from record("muted", 4.0)
            quiet = result["recordings"]["quiet"]
            check("recorded_fireworks", loud["rms"] > max(10 * quiet["rms"], 1e-4) and muted["rms"] < loud["rms"] / 10,
                  quiet=quiet, loud=loud, muted=muted, burstsWhileMuted=get("Bursts"))
            u.GameplayStatics.set_sound_mix_class_override(state["game"], mix, effects, 1.0, 1.0, 0.0, True)

        # after 04:00: the flutes at home are gone, the one put down stays; its toast now says TOAST.lines
        yield from at("2027-01-01T04:00:05")
        yield from frames(4)
        hidden = [g.get_editor_property("hidden") for g in glasses]
        check("after_four", not get("GlassesOut") and not hidden[0] and all(hidden[1:]), hidden=hidden)
        look(ROOM, placed + u.Vector(0, 0, 10))
        yield from frames(8)
        yield from photo("unreal-flute-after-four")
        again = yield from press("E", "Takes", "taking it again")
        yield from seconds(1.2)
        toasted = yield from press("RightMouseButton", "Toasts", "a plain toast")
        check("toast_plain", again and toasted and str(get("LastToast")) in C["toast"]["lines"], line=str(get("LastToast")))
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
            u.log_error("LUNDEN_NEW_YEAR_GLASSES_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_NEW_YEAR_GLASSES_OK")
