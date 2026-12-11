"""#2684: the campus football in a room, over the game's real receiver, on the ordinary map.

The room's rows come from tools/unreal-engine/wire/football-shared.json: messages played by the real room code
(cloudflare/football.js RoomFootball) turned into the launcher's rows by unreal/Launcher/SharedFootball.cs
(SharedFootballTests checks them). They reach the game the way the launcher writes them: the bridge's peers.csv, which
the network component imports and BPC_LundenSharedRoom reads; BPC_LundenFootball takes its row from there.
1. The welcome's match: both balls home, 0-0, the board says "Delat spel".
2. Another player (webb) takes the second ball: it is at webb's feet and E cannot take it.
3. webb's kick arrives: the ball flies on the game's own physics into the far goal, but the game counts no goal; it asks
   the room (`shared ft q`).
4. The room's goal: 0-1, once. The same state again, a later state and a reconnect's welcome keep 0-1.
5. E takes the first ball (`shared ft take 0`) and a click kicks it (`shared ft kick 0 ...`).
6. Out of the room the pitch plays locally again.
With an RHI the peer's shot in the air and the goal are written as pictures.
Run:  copy tools\\unreal-engine\\tests\\test_football_shared.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_football_shared
Writes Saved/FootballShared2684/result.json and pictures; logs LUNDEN_FOOTBALL_SHARED_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
WIRE = json.loads((TOOLS / "wire/football-shared.json").read_text(encoding="utf-8"))
K = json.loads((TOOLS / "football-contract.json").read_text(encoding="utf-8"))["constants"]
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["football"]
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
PLAY = "/Game/Lunden/Football/BPC_LundenFootball.BPC_LundenFootball_C"
OUT = PROJECT / "Saved/FootballShared2684"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
CENTRE = u.Vector(*SPEC["pitch"]["centreCm"])
SIDE, FORWARD = u.Vector(*SPEC["pitch"]["side"]), u.Vector(*SPEC["pitch"]["forward"])
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
RECEIVER = {}


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_FOOTBALL_SHARED {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def escape(text):  # unreal/Launcher/PlayerBridge.cs PresencePacket.Row
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def write_room(own, rows):
    """The launcher's peers.csv (UTF-8 with a BOM): the peers packet and the Shared table (header `1 own lives max rev doors`)."""
    shared = "\n".join([f"1\t{own}\t3\t3\t\t", *rows])
    text = "Key,SourceString\n" + "".join(f'"{k}","{escape(v)}"\n' for k, v in (("Packet", "1\t" + own), ("Shared", shared)))
    temp = BRIDGE / "peers.tmp"
    temp.write_text(text, encoding="utf-8-sig")
    temp.replace(BRIDGE / "peers.csv")
    RECEIVER["network"].call_method("ReadPeers")  # the imported table (as test_network_shared.py)
    RECEIVER["room"].call_method("RefreshShared")  # BPC_LundenSharedRoom's own read of its Shared rows


def sent(text):
    found = [f.read_text(encoding="utf-8-sig", errors="replace") for f in BRIDGE.glob("game-*.csv")]
    return [w for w in found if text in w or text.replace("\t", "\\t") in w]


def world_at(u_cm, v_cm, z=None):
    p = CENTRE + SIDE * u_cm + FORWARD * v_cm
    return u.Vector(p.x, p.y, CENTRE.z if z is None else z)


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    BRIDGE.mkdir(parents=True, exist_ok=True)
    for old in [*BRIDGE.glob("game-*.csv"), *BRIDGE.glob("peers.*")]:
        old.unlink()
    try:
        LEVELS.editor_request_begin_play()
        world = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), "No ordinary pawn")
        pc = pawn.get_controller()
        network, room, play = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, SHARED, PLAY))
        RECEIVER.update(network=network, room=room)
        if sky := u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                           "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def stand(u_cm, v_cm, yaw=90.0, pitch=0.0):
            pawn.set_actor_location(world_at(u_cm, v_cm, CENTRE.z + half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
            pc.set_control_rotation(u.Rotator(pitch=pitch, yaw=yaw, roll=0))

        def spots():
            return [(round(s.x, 1), round(s.y, 1)) for s in play.get_editor_property("Spots")]

        def score():
            return [play.get_editor_property("First"), play.get_editor_property("Second")]

        stand(-150, -200)
        yield from wait_for(lambda: len(play.get_editor_property("Balls")) == 2, "The two balls did not appear", 20)
        balls = list(play.get_editor_property("Balls"))
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        welcome, held, kicked, goal = WIRE["rows"]
        check("local_before_room", not play.get_editor_property("Shared"), "")

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'HighResShot 1000x650 filename="{path.as_posix()}"', pc)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        # 1. the welcome's match
        write_room("self", [welcome])
        yield from wait_for(lambda: play.get_editor_property("Shared"), "The room's match did not arrive", 20)
        yield from wait(world, .2)
        check("welcome_match", spots() == [(-150.0, 0.0), (150.0, 0.0)] and score() == [0, 0]
              and str(play.get_editor_property("SharedKey")) == welcome.split("\t")[1], f"{spots()} {score()}")
        check("board_says_shared", "Delat spel" in str(play.get_editor_property("LastLabel")), str(play.get_editor_property("LastLabel")))

        # 2. webb holds the second ball
        write_room("self", [held])
        yield from wait_for(lambda: list(play.get_editor_property("Held")) == [False, True], "The held ball did not arrive", 10)
        stand(150, -120)
        yield from wait(world, .3)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), balls[1].get_actor_location()))
        yield from wait(world, .1)
        check("held_ball_at_their_feet", spots()[1] == (150.0, 0.0) and not play.call_method("CanTake", (1,)), str(spots()))
        yield from press(world, pc, "E")
        check("held_ball_not_taken", play.get_editor_property("Dribble") == -1 and not sent("shared\tft\ttake\t1"), "")

        # 3. webb's kick: the ball flies into the far goal on the game's own physics, no goal counted here
        stand(650, 1000, 140.0, 4.0)
        yield from wait(world, .2)
        write_room("self", [kicked])
        yield from wait_for(lambda: str(play.get_editor_property("SharedKey")) == kicked.split("\t")[1], "The kick did not arrive", 10)
        flying = spots()[1]
        yield from wait_for(lambda: spots()[1][1] > 1100, "The kicked ball did not fly", 5)
        yield from shot("unreal-peer-kick")
        yield from wait_for(lambda: play.get_editor_property("ResetAts")[1] > 0, "The predicted goal did not happen", 5)
        check("peer_kick_flies_no_local_goal", flying[1] >= 945 and spots()[1][1] > K["length"] / 2 + K["ballR"] and score() == [0, 0],
              f"from {flying} to {spots()[1]}, score {score()}")
        asked = yield from wait_for(lambda: sent("shared\tft\tq\t"), "The game did not ask the room", 5)
        check("asks_the_room", len(asked) >= 1, asked[0][-80:])

        # 4. the room's goal, once
        write_room("self", [goal])
        yield from wait_for(lambda: score() == [0, 1], "The room's goal did not arrive", 10)
        yield from wait(world, .4)
        yield from shot("unreal-room-goal")
        write_room("self", [goal])  # the same state again
        yield from wait(world, .3)
        same = score()
        later = goal.split("\t")
        later[1] = later[1].rsplit(":", 1)[0] + ":1796990404500"
        write_room("self", ["\t".join(later)])
        yield from wait(world, .3)
        write_room("", [])  # dropped …
        yield from wait_for(lambda: not play.get_editor_property("Shared"), "The pitch stayed shared", 10)
        offline_score = score()
        write_room("self", [goal])  # … and back: the reconnect's welcome
        yield from wait_for(lambda: play.get_editor_property("Shared"), "The reconnect did not arrive", 10)
        yield from wait(world, .3)
        check("goal_once", same == [0, 1] and score() == [0, 1] and offline_score == [0, 1], f"{same} {offline_score} {score()}")
        yield from wait(world, 1.2)  # (the ball comes home after the room's reset time)
        check("ball_home_after_goal", spots()[1] == (150.0, 0.0) and score() == [0, 1], f"{spots()} {score()}")

        # 5. E and a click are told to the room
        stand(-150, -120)
        yield from wait(world, .3)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), balls[0].get_actor_location()))
        yield from wait(world, .1)
        yield from press(world, pc, "E")
        took = yield from wait_for(lambda: sent("shared\tft\ttake\t0"), "E sent no take", 5)
        pc.set_control_rotation(u.Rotator(pitch=-5, yaw=90.0, roll=0))
        yield from wait(world, .1)
        yield from press(world, pc, "LeftMouseButton")
        kick = yield from wait_for(lambda: sent("shared\tft\tkick\t0\t"), "The click sent no kick", 5)
        check("commands_to_room", len(took) == 1 and len(kick) == 1, kick[0][-120:])

        # 6. out of the room
        write_room("", [])
        yield from wait_for(lambda: not play.get_editor_property("Shared"), "The pitch stayed shared", 10)
        check("offline_local", list(play.get_editor_property("Held")) == [False, False], "")
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if failures:
            u.log_error("LUNDEN_FOOTBALL_SHARED_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_FOOTBALL_SHARED_OK")
