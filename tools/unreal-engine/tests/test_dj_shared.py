"""#2690: the clubhouse DJ booth, local and shared through the room, in normal PIE on L_Lunden (-WithRhi [-WithSound]).

The booth (BP_LundenDj, build_dj.py) on BILJARD's podium:
1. Local: E on a deck's PLAY through the ordinary interactable starts that deck in the four corner speakers; the booth's
   own applyDJ against tools/unreal-engine/dj-contract.json's fixture (every action, the decks, faders, crossfader,
   master and shuffle the web's applyDJ gives); ←/→ on the crossfader is PlayroomDJ.step.
2. Shared, through the real receiver (the players bridge's peers.csv that BPC_LundenNetwork imports): the room's fresh booth
   after the welcome; the room's playing decks (a web player's) start at the room's time positions with the faders'
   levels; E and ← / → are sent to the room (`shared dj ...`) and change nothing here; the next state with the positions
   in step keeps the decks playing (no restart), one a deck far off starts again at the room's position; a paused deck
   stops; rows without the booth (a dropped connection) leave it local, the next connection's state is applied at once;
   STOP from the room stops both decks.
Writes Saved/DjShared2690/result.json and pictures; logs LUNDEN_DJ_SHARED_OK.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/DjShared2690"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
C = json.loads((REPO / "tools/unreal-engine/dj-contract.json").read_text(encoding="utf-8"))
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def row(rev, ix=(0, 1), on=(0, 0), pos=(0, 0), gain=(1, 1), cross=0, volume=5, shuffle=0, mode=1):
    """SharedDj.Rows: dj rev mode ix0 ix1 on0 on1 pos0 pos1 gain0 gain1 cross volume shuffle"""
    return "\t".join(str(v) for v in ("dj", rev, mode, *ix, *on, *pos, *gain, cross, volume, shuffle))


def expected_level(side, gain, cross, volume, room=1.0):
    fader = math.sin(cross * math.pi / 2) if side else math.cos(cross * math.pi / 2)
    return C["masterGain"] * C["gain"] * C["speakers"]["share"] * (volume / C["steps"]) ** 1.5 * room * gain * fader


@u.AutomationScheduler.add_latent_command
def dj_shared():
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 380
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}}
    OUT.mkdir(parents=True, exist_ok=True)

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details} state={state()}")

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {state()}")
        yield

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def prop(name):
        return booth.get_editor_property(name)

    def state():
        try:
            return {k: (list(prop(k)) if k in ("Ix", "On", "Pos", "Gain", "PlayIx", "SentDj") else prop(k))
                    for k in ("Shared", "Rev", "Ix", "On", "Pos", "Gain", "Cross", "Volume", "Shuffle", "PlayIx", "Starts", "Acts", "SentDj")}
        except Exception:  # noqa: BLE001  (before the booth exists)
            return {}

    def tap(key):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", player)
        yield from frames(.06)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", player)
        yield from frames(.3)

    def face(target):
        camera = player.player_camera_manager
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.2)

    def control(ident):
        return prop("CtlAt")[[c["id"] for c in C["controls"]].index(ident)]

    def aim(ident):
        yield from face(control(ident))
        index, _ = booth.call_method("Aim")
        check(f"the view picks {ident}", index == [c["id"] for c in C["controls"]].index(ident), picked=index)

    def until(condition, reason, seconds=4):
        end = elapsed() + seconds
        while not condition():
            if elapsed() > end:
                raise RuntimeError(f"{reason}: {state()}")
            yield from wait(reason)

    def room(*rows):
        """The launcher's peers table as PlayerBridge writes it: our frame and the Shared rows (header first)."""
        def esc(text):
            return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace('"', '""')
        shared_rows = "\n".join(["1\tself\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        frame, table_rows = esc("1\tself"), esc(shared_rows)
        tmp.write_text(f'Key,SourceString\n"Packet","{frame}"\n"Shared","{table_rows}"\n', encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")  # (a bridge set at play time has no SyncPresence timer)

    def packets():
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\tdj" in text:
                out.append(text[text.index("shared\tdj"):].split('"')[0])
        return out

    def voices():
        return [v for v in prop("Voices") if v is not None and u.SystemLibrary.is_valid(v)]

    def started(side):
        """The deck's own position now, s."""
        return elapsed() - prop("DeckStarted")[side]

    def photo(name, target=None):
        if not RHI:
            return
        if target is not None:
            yield from face(target)
        yield from frames(.8)
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        requested = viewport_capture.request(game, path, player, (1280, 720))
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, requested)
        camera = player.player_camera_manager
        result.setdefault("cameras", {})[name] = {"eye": [camera.get_camera_location().x, camera.get_camera_location().y, camera.get_camera_location().z],
                                                  "aim": [target.x, target.y, target.z] if target is not None else None}

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in list(BRIDGE.glob("game-*.csv")) + list(BRIDGE.glob("peers.*")):
            old.unlink()
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            booths = u.GameplayStatics.get_all_actors_with_tag(game, "dj:booth") if game else []
            if pawn and booths:
                break
            yield from wait("starting normal PIE")
        booth, = booths
        player = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15, "Hour": 21.0,
                                   "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        origin = prop("Origin")
        check("without the launcher the booth is local", not prop("Shared"))
        # the DJ on the podium behind the booth (north of it), facing the panel
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(origin.x + 30, origin.y - 55, 20 + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.8)
        yield from photo("unreal-dj-booth-local", origin)

        # 1. local: E on deck A's PLAY through the ordinary interactable
        yield from aim("play0")
        yield from tap("E")
        yield from until(lambda: prop("On")[0] and prop("PlayIx")[0] == 0, "E on PLAY must start deck A")
        check("deck A plays in the four speakers", len(voices()) == 4 and prop("Starts") == 1,
              voices=len(voices()), playing=[v.is_playing() for v in voices()])
        result["localLevels"] = [v.get_editor_property("volume_multiplier") for v in voices()]
        check("deck A's level is the web's", abs(result["localLevels"][0] - expected_level(0, 1, 0, C["start"], prop("RoomLevel"))) < 1e-4,
              level=result["localLevels"][0], room=prop("RoomLevel"))
        # #3026: deck A's record turns at the web's ~33 RPM (198 deg/s) while B's, not playing, stands still; every wave is
        # the booth's own (its submix, not the Sonos speakers')
        a0, b0, t0 = list(prop("PlatterAngle")), None, u.GameplayStatics.get_time_seconds(game)
        b0 = prop("PlatterAngle")[1]
        yield from frames(.5)
        dt = u.GameplayStatics.get_time_seconds(game) - t0
        turned = (prop("PlatterAngle")[0] - a0[0]) % 360
        platters = prop("Platters")
        result["spin"] = {"turnedDeg": round(turned, 1), "seconds": round(dt, 3), "yaw": round(platters[0].get_actor_rotation().yaw, 1),
                          "angles": [round(v, 1) for v in prop("PlatterAngle")], "b0": b0}
        check("deck A's record turns at the web's speed, B's stands", abs(turned - 198 * dt) < 12 and prop("PlatterAngle")[1] == b0
              and abs(((-prop("PlatterAngle")[0] - platters[0].get_actor_rotation().yaw) + 180) % 360 - 180) < 12, **result["spin"])
        # (the pivot's yaw is the angle's negative within one frame's turn: the two are read a tick apart)
        submixes = {w.get_editor_property("sound_submix_object").get_name() for w in prop("Waves")}
        check("every DJ track is in the booth's own submix", submixes == {"SM_LundenDj"}, submixes=sorted(submixes))
        # ←/→ on the aimed crossfader (Arrows → Adjust): PlayroomDJ.step, one step per press however long it is held
        yield from aim("cross")
        yield from tap("Right")
        yield from until(lambda: abs(prop("Cross") - C["step"]) < 1e-6, "→ on the crossfader must step it")
        yield from tap("Right")
        check("a second → steps once more", abs(prop("Cross") - 2 * C["step"]) < 1e-6, cross=prop("Cross"))
        yield from tap("Left")
        yield from tap("Left")
        check("← steps back", abs(prop("Cross")) < 1e-6, cross=prop("Cross"))
        # the booth's applyDJ against the web's, action by action (positions follow the game's own clock)
        booth.set_editor_properties({"Ix": [0, 1], "On": [False, False], "Pos": [0.0, 0.0], "At": [0.0, 0.0], "Gain": [1.0, 1.0],
                                     "Cross": 0.0, "Volume": C["start"], "Shuffle": False})
        for i, step in enumerate(C["fixtures"]["sequence"]):
            a = step["action"]
            booth.call_method("ApplyLocal", (a["c"], a.get("s", 0), float(a.get("v", 0))))
            want = step["after"]
            got = {"ix": list(prop("Ix")), "on": list(prop("On")), "gain": [round(v, 6) for v in prop("Gain")], "cross": round(prop("Cross"), 6),
                   "volume": prop("Volume"), "shuffle": prop("Shuffle")}
            web = {"ix": want["ix"], "on": want["on"], "gain": [round(v, 6) for v in want["gain"]], "cross": round(want["cross"], 6),
                   "volume": want["volume"], "shuffle": want["shuffle"]}
            check(f"applyDJ {i} {a['c']}", got == web, got=got, want=web)
        booth.call_method("Refresh")
        yield from frames(.3)
        check("the fixture ends stopped", not any(prop("On")) and prop("PlayIx") == [-1, -1] and not voices())

        # 2. shared: the welcome's fresh booth, then a web player's two playing decks
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        room(row(1))
        yield from until(lambda: prop("Shared") and prop("Rev") == "1", "the room's booth was not taken")
        check("the room's fresh booth replaces the local one", list(prop("Ix")) == [0, 1] and prop("Volume") == C["start"]
              and prop("Cross") == 0 and not prop("Shuffle"))
        room(row(2, ix=(0, 5), on=(1, 1), pos=(30000, 12000), gain=(0.4, 1), cross=0.7, volume=7))
        yield from until(lambda: prop("PlayIx") == [0, 5], "the room's decks did not start")
        result["playing"] = {"A": started(0), "B": started(1)}
        check("both decks at the room's time positions", abs(started(0) - 30) < .3 and abs(started(1) - 12) < .3, **result["playing"])
        levels_now = [v.get_editor_property("volume_multiplier") for v in voices()]
        want = [expected_level(s, (0.4, 1)[s], 0.7, 7, prop("RoomLevel")) for s in (0, 1)]
        check("the faders, crossfader and master as the web's", abs(levels_now[0] - want[0]) < 1e-4 and abs(levels_now[4] - want[1]) < 1e-4,
              got=[levels_now[0], levels_now[4]], want=want)
        yield from photo("unreal-dj-shared-playing", origin)
        starts = prop("Starts")
        # E and → are the room's: sent, nothing changes here until the room says so
        yield from aim("play1")
        yield from tap("E")
        yield from aim("cross")
        yield from tap("Right")
        yield from until(lambda: len(packets()) == 2, "E and → must be sent to the room")
        result["packets"] = packets()
        check("E on PLAY B and → on the crossfader go to the room", packets()[0] == "shared\tdj\tplay\t1"
              and packets()[1].startswith("shared\tdj\tcross\t0.8"), packets=packets())
        check("nothing changes before the room answers", prop("On")[1] and abs(prop("Cross") - 0.7) < 1e-6 and prop("Starts") == starts)
        # the room's next state, positions in step: the decks keep playing
        yield from frames(1.0)
        room(row(3, ix=(0, 5), on=(1, 1), pos=(round(started(0) * 1000) + 150, round(started(1) * 1000) - 150), gain=(0.4, 1), cross=0.8, volume=7))
        yield from until(lambda: prop("Rev") == "3", "the room's next state was not applied")
        check("in step: no restart", prop("Starts") == starts and abs(prop("Cross") - 0.8) < 1e-6)
        # a late state: deck A far ahead (a late join or a reconnect), deck B paused by the web player
        room(row(4, ix=(0, 5), on=(1, 0), pos=(90000, 20000), gain=(0.4, 1), cross=0.8, volume=7))
        yield from until(lambda: prop("Rev") == "4", "the late state was not applied")
        check("deck A starts again at the room's position, deck B stops", prop("Starts") == starts + 1 and abs(started(0) - 90) < .3
              and prop("PlayIx")[1] == -1 and len(voices()) == 4, A=started(0))
        # 3. a dropped connection, then the next connection's booth at once
        room()
        yield from until(lambda: not prop("Shared"), "rows without the booth must leave it local")
        room(row(6, ix=(3, 5), on=(1, 0), pos=(45000, 20000), gain=(1, 1), cross=0.2, volume=9, shuffle=1))
        yield from until(lambda: prop("Shared") and prop("Rev") == "6", "the next connection's booth was not applied")
        check("after the reconnect: the room's booth", prop("PlayIx") == [3, -1] and abs(started(0) - 45) < .3 and prop("Volume") == 9
              and prop("Shuffle"), A=started(0))
        yield from photo("unreal-dj-shared-reconnect", origin)
        # #3026: the web music menu's crossfade: the launcher's rows `<rev>.<step>` move the crossfader, neither deck starts again
        room(row("6.10", mode=0, ix=(3, 7), on=(1, 1), pos=(round(started(0) * 1000), 1000), gain=(1, 1), cross=1 / 6, volume=-1))
        yield from until(lambda: prop("PlayIx") == [3, 7], "the crossfade's new track did not start")
        fade, heard = prop("Starts"), []
        for step in (20, 30, 45):
            room(row(f"6.{step}", mode=0, ix=(3, 7), on=(1, 1), pos=(round(started(0) * 1000), round(started(1) * 1000)), gain=(1, 1), cross=step / 60, volume=-1))
            yield from until(lambda: prop("Rev") == f"6.{step}", "a crossfade step was not applied")
            yield from frames(.1)
            got = [v.get_editor_property("volume_multiplier") for v in voices()]
            heard.append([round(got[0], 5), round(got[4], 5)] + [round(expected_level(s, 1, step / 60, 9, prop("RoomLevel")), 5) for s in (0, 1)])
        check("the menu's crossfade is the web's equal-power fade", prop("Starts") == fade and prop("Volume") == 9
              and all(abs(h[0] - h[2]) < 1e-3 and abs(h[1] - h[3]) < 1e-3 for h in heard), heard=heard)
        room(row("6.60", mode=0, ix=(3, 7), on=(0, 1), pos=(0, round(started(1) * 1000)), gain=(1, 1), cross=1, volume=-1))
        yield from until(lambda: prop("PlayIx") == [-1, 7], "the old track must stop at the end")
        check("the new track plays on alone", prop("Starts") == fade and len(voices()) == 4)
        # 4. STOP from the room
        room(row(7, ix=(3, 5), on=(0, 0), pos=(0, 0), gain=(1, 1), cross=0.2, volume=9, shuffle=1))
        yield from until(lambda: prop("PlayIx") == [-1, -1], "the room's STOP must stop both decks")
        check("stopped: no voices", not voices())
        yield from photo("unreal-dj-shared-stopped", origin)
        result["final"] = state()
        u.log("LUNDEN_DJ_SHARED_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
