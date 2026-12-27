"""#3239: Santa's living figure (src/santa.js update/updateHead/updateBlush, src/santalife.js) on the ordinary map (-WithRhi),
through the shared Sky clock as test_santa.py (#2349's world-time bridge, the same santa-2710-fixture marker).

  sitting (15:30): his belly breathes as the web's breathing(t) (the same curve at the same T), the head turns towards the
      living-room TV (headYawToward / headPitchToward of the TV point in his torso's frame, within the drift);
  a sip: within SANTA.sip.every the right arm lifts the glass to the mouth, the sip counts once and the cheeks redden one step;
  E on him: the left arm waves, the head turns to the visitor, the words stand in a white bubble 42 cm over his moving head;
  asleep (18:00): the torso leans back into the corner (sleepPose), the head hangs and nods, the glass is put away;
  the game restarted asleep: the sips of the evening are kept (keepState / loadState).
Pictures of each phase (Saved/SantaMotion3239). Writes result.json; logs LUNDEN_SANTA_MOTION_OK.
"""
from datetime import datetime, timezone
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

C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/santa-contract.json").read_text(encoding="utf-8"))
L = C["life"]
VISITS = {v["label"]: v for v in C["visits"]}
MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/SantaMotion3239"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(1200)
SOFA = ((377, 905, 150), 90, -12)       # test_santa.py's view from the TV's side
CLOSE = ((377, 1010, 150), 90, -20)     # a step in front of him (test_santa.py GREET)


def ms(value):
    return round(value.timestamp() * 1000)


def civil(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def breathing(t, asleep, laugh=0.0):
    """src/santalife.js breathing."""
    b = L["breath"]["asleep" if asleep else "awake"]
    p = math.pi * 2 * b["hz"] * t
    wave = 0.5 + 0.5 * (math.sin(p) + 0.22 * math.sin(2 * p - 0.6)) / 1.22
    return b["rest"] + b["amp"] * wave + laugh * L["laugh"]["bellyAmp"]


def web_local(torso, point):
    """A world point in the torso's frame, in web metres (x → X, y → Z, z → Y)."""
    v = u.MathLibrary.inverse_transform_location(torso.get_actor_transform(), point)
    return v.x / 100, v.z / 100, v.y / 100


def toward(local):
    x, y, z = local
    H = L["head"]
    yaw = max(-H["maxYaw"], min(H["maxYaw"], math.atan2(x, z)))
    pitch = max(-H["maxPitch"], min(H["maxPitch"], -math.atan2(y - 0.84, max(math.hypot(x, z), 0.05))))
    return yaw, pitch


@u.AutomationScheduler.add_latent_command
def santa_motion_test():
    bridge = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not bridge:
        raise RuntimeError("The test needs a dedicated -LundenPlayersBridge directory")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        bridge = bridge.replace(encoded, decoded)
    bridge = Path(bridge)
    if not (bridge / "santa-2710-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the santa-2710-fixture marker")
    packet = bridge / "world-time.csv"
    packet.unlink(missing_ok=True)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The ordinary composed world is required")
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}, "samples": []}
    failures = []
    deadline = time.monotonic() + 1100
    revision = 0
    state = {}

    def check(name, ok, **detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_SANTA_MOTION {name}: {'ok' if ok else 'FAILED'} {detail}")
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

    def get(name):
        return state["santa"].get_editor_property(name)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                santa = u.GameplayStatics.get_all_actors_with_tag(game, "santa:l1007")
                if len(santa) == 1:
                    state.update(game=game, pawn=pawn, santa=santa[0], pc=pawn.get_controller())
                    yield from seconds(2.0)
                    u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", state["pc"])
                    return
            yield from wait("opening the ordinary map")

    def reach(label):
        v = VISITS[label]
        target = civil(v["civil"])
        write(target)
        key = target.year * 10000 + target.month * 100 + target.day
        hour = target.hour + target.minute / 60 + target.second / 3600
        while not (get("CivilDate") == key and abs(get("CivilHour") - hour) * 3600 < .05):
            yield from wait(f"the clock at {target}")
        yield from frames(4)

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

    def blush():
        mat = get("BodyMat")
        c = mat.get_vector_parameter_value("Blush") if mat else None
        return [round(c.r, 4), round(c.g, 4), round(c.b, 4)] if c else None

    try:
        write(civil(VISITS["before"]["civil"]))
        yield from play()
        yield from reach("sitting")
        view(SOFA)
        yield from seconds(2.0)
        # the breathing: the web's curve at the same T (the parameter is set from this frame's T)
        bellies, worst = [], 0.0
        for _ in range(8):
            t, belly = get("T"), get("Belly")
            bellies.append(belly)
            worst = max(worst, abs(belly - breathing(t, False)))
            yield from seconds(.25)
        B = L["breath"]["awake"]
        check("breathing", worst < 2e-3 and max(bellies) - min(bellies) > B["amp"] * .2 and B["rest"] - 1e-4 <= min(bellies) <= max(bellies) <= B["rest"] + B["amp"] + 1e-4,
              worst=round(worst, 5), bellies=[round(b, 4) for b in bellies])
        mat = get("BodyMat")
        check("body_material", mat is not None and abs(mat.get_scalar_parameter_value("Belly") - get("Belly")) < 1e-6, mat=str(mat))
        # the head towards the TV
        want = toward(web_local(get("Torso"), get("TvGaze")))
        drift = L["head"]["drift"]
        check("looks_at_tv", abs(get("HeadYaw") - want[0]) <= drift + .03 and abs(get("HeadPitch") - want[1]) <= drift * .5 + .03,
              yaw=round(get("HeadYaw"), 3), pitch=round(get("HeadPitch"), 3), want=[round(w, 3) for w in want])
        yield from photo("unreal-sitting", SOFA)
        # a sip
        S = L["sip"]
        sips0, taken0, glass0 = get("Sips"), get("SipsTaken"), get("Glass").get_actor_location()
        top, high, arm, t0 = 0.0, 0.0, 0.0, time.monotonic()
        shot = False
        while get("SipsTaken") == taken0 and time.monotonic() - t0 < 150:
            top = max(top, get("Sip"))
            arm = min(arm, get("RightX"))
            high = max(high, get("Glass").get_actor_location().z - glass0.z)
            if get("Sip") > .9 and not shot:
                shot = True
                yield from photo("unreal-sip")
            yield from frames(1)
        check("sip", top > .9 and get("SipsTaken") == taken0 + 1 and get("Sips") == min(sips0 + 1, L["blush"]["fullAfterSips"])
              and high > 30 and arm < L["armRest"] - S["arm"] * .9, top=round(top, 3), sips=get("Sips"), rise=round(high, 1), arm=round(arm, 3))
        K = L["blush"]
        frac = min(1, get("Sips") / K["fullAfterSips"])
        want_blush = [round(K["base"][i] + (K["red"][i] - K["base"][i]) * frac, 4) for i in range(3)]
        got = blush()
        check("blush", got is not None and all(abs(a - b) < 2e-3 for a, b in zip(got, want_blush)), blush=got, want=want_blush)
        # the greeting: the wave, the head to the visitor, the bubble
        view(CLOSE)
        yield from frames(3)
        look_at(get("SitCentre"))
        yield from frames(10)
        yield from key("E")
        yield from seconds(.6)
        eye = state["pc"].player_camera_manager.get_camera_location()
        want = toward(web_local(get("Torso"), eye))
        bubble = get("Bubble")
        above = bubble.get_actor_location() - get("Head")
        check("wave", get("Greeting") > 0 and abs(get("LeftX") - L["wave"]["x"]) < 1e-3 and abs(get("LeftZ")) <= L["wave"]["swing"] + 1e-3,
              greeting=round(get("Greeting"), 2), left=[round(get("LeftX"), 3), round(get("LeftZ"), 3)])
        check("looks_at_visitor", abs(get("HeadYaw") - want[0]) <= drift + .15, yaw=round(get("HeadYaw"), 3), want=round(want[0], 3))
        check("bubble", not bubble.get_editor_property("hidden") and abs(above.z - 42) < 1 and math.hypot(above.x, above.y) < 1
              and str(get("Speech").get_editor_property("text")) in C["greeting"]["words"], above=str(above),
              words=str(get("Speech").get_editor_property("text")))
        yield from photo("unreal-greeting")
        yield from seconds(3.0)
        check("bubble_gone", bubble.get_editor_property("hidden") and get("Greeting") == 0)
        # put the gift down (test_santa.py covers it), then asleep
        view(((330, 1000, 150), 90, -55))
        yield from frames(3)
        yield from key("LeftMouseButton")
        sips = get("Sips")
        yield from reach("sleeping")
        view(SOFA)
        yield from seconds(3.0)
        Z = L["sleep"]
        pitches = []
        for _ in range(12):
            pitches.append(get("HeadPitch"))
            yield from seconds(1.0)
        check("asleep_pose", abs(get("TorsoX") + Z["lean"]) < .03 and abs(get("TorsoZ") - Z["roll"]) < 1e-3
              and get("GlassParts")[0].get_editor_property("hidden") and max(pitches) > Z["headDown"] + .1 and min(pitches) < max(pitches) - .1,
              torso=[round(get("TorsoX"), 3), round(get("TorsoZ"), 3)], pitches=[round(p, 3) for p in pitches])
        result["samples"].append({"T": get("T"), "belly": get("Belly"), "web": breathing(get("T"), True)})
        yield from photo("unreal-sleeping", SOFA)
        # the game restarted asleep: the evening's sips are kept
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the first game")
        yield from play()
        yield from reach("sleeping")
        yield from frames(10)
        check("sips_kept", get("Sips") == sips and sips >= 1 and blush() is not None, sips=get("Sips"), before=sips, blush=blush())
        # a late joiner (#3239): the room's clock as a second launcher got it on joining (SantaLateJoinTests writes
        # late-join.csv, the bridge's world-time.csv), a fresh game started from it alone
        late = bridge / "late-join.csv"
        if late.is_file():
            LEVELS.editor_request_end_play()
            while EDITOR.get_game_world():
                yield from wait("closing the second game")
            packet.write_bytes(late.read_bytes())
            yield from play()
            t0 = time.monotonic()
            while get("State") != 2 and time.monotonic() - t0 < 60:
                yield from wait("the late joiner's clock")
            yield from seconds(1.0)
            fields = late.read_text(encoding="utf-8-sig").split('"')[3].split("\\t")
            stamp = datetime.fromtimestamp(int(fields[2]) / 1000, timezone.utc)
            check("late_join", get("State") == 2 and get("CivilDate") == 20261224 and 16 <= get("CivilHour") < 21 and get("TvLocked")
                  and not get("Parts")[0].get_editor_property("hidden") and get("GlassParts")[0].get_editor_property("hidden")
                  and abs(get("TorsoX") + Z["lean"]) < .03, state=get("State"), civil=[get("CivilDate"), round(get("CivilHour"), 3)],
                  room=stamp.isoformat(), packet=fields)
            yield from photo("unreal-late-join", SOFA)
        else:
            result["lateJoin"] = "no late-join.csv in the bridge directory (SantaLateJoinTests writes it)"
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
            u.log_error("LUNDEN_SANTA_MOTION_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SANTA_MOTION_OK")
