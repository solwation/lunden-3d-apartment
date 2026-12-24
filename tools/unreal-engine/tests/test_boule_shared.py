"""#2681: the courtyard boule in a room, over the game's real receiver, on the ordinary map.

The room's rows come from tools/unreal-engine/wire/boule-shared.json: messages played by the real room code
(src/boulesync.js) turned into the launcher's rows by unreal/Launcher/SharedBoule.cs (SharedBouleTests checks them).
They reach the game the way the launcher writes them: the bridge's peers.csv (Packet + Shared) that the network component
imports and BPC_LundenSharedRoom reads; BP_LundenBoule takes its rows from there.
1. The welcome's court (the jack out, Lag 1 to throw) is shown as the room has it.
2. E in the throwing circle sends `shared bl t 1 x y` and throws nothing itself; a second E waits for the answer.
3. Another player's boule arrives with its running throw: it flies and rolls on the court, then the court holds exactly
   the room's end state (Lag 2 to throw, 2 : 3 left); E now sends a throw for revision 2.
4. The room's refusal shows its reason in the chat line.
5. A revision that does not follow (a reconnect, a late join) is applied at once, also over a running throw.
6. The lectern's "Ny omgång" sends `shared bl m q` and leaves the court to the room.
7. Out of the room the court plays locally again.
With an RHI the peer's throw in the air and the court after it are written as pictures.
Run:  copy tools\\unreal-engine\\tests\\test_boule_shared.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_boule_shared
Writes Saved/BouleShared2681/result.json and pictures; logs LUNDEN_BOULE_SHARED_OK.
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
CONTRACT = json.loads((TOOLS / "boule-contract.json").read_text(encoding="utf-8"))
WIRE = json.loads((TOOLS / "wire/boule-shared.json").read_text(encoding="utf-8"))
LECTERN = CONTRACT["lectern"]
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
OUT = PROJECT / "Saved/BouleShared2681"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
PHASES = ("jack", "ball", "done", "over")
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
RECEIVER = {}


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_BOULE_SHARED {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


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


def press_e(world, controller):
    u.SystemLibrary.execute_console_command(world, "Input.+key E 1", controller)
    yield
    u.SystemLibrary.execute_console_command(world, "Input.-key E", controller)
    yield


def prop(court, key):
    return court.get_editor_property(key)


def state(court):
    return {"q": prop(court, "SharedQ"), "phase": PHASES[prop(court, "Phase")], "turn": prop(court, "Turn"),
            "left": list(prop(court, "Left")), "scores": list(prop(court, "Score")), "mene": prop(court, "EndNumber")}


def room_state(row):
    f = row.split("\t")
    return {"q": int(f[1]), "phase": PHASES[int(f[2])], "turn": int(f[3]), "left": [int(f[6]), int(f[7])],
            "scores": [int(f[8]), int(f[9])], "mene": int(f[5])}


def room_balls(row):
    f = row.split("\t")[12:]
    return [(f[3 * i] == "1", float(f[3 * i + 1]), float(f[3 * i + 2])) for i in range(len(f) // 3)]


def court_balls(court):
    return [(a, p.x, p.y) for a, p in zip(prop(court, "Active"), prop(court, "Positions"))]


def same_balls(a, b, tolerance=.01):
    return all(x[0] == y[0] and (not x[0] or math.hypot(x[1] - y[1], x[2] - y[2]) <= tolerance) for x, y in zip(a, b))


def escape(text):  # unreal/Launcher/PlayerBridge.cs PresencePacket.Row
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def write_room(own, rows, events=()):
    """The launcher's peers.csv: the peers packet and the Shared table (header `1 own lives max doorRev doors`)."""
    shared = "\n".join([f"1\t{own}\t3\t3\t\t", *events, *rows])
    text = "Key,SourceString\n" + "".join(f'"{k}","{escape(v)}"\n' for k, v in (("Packet", "1\t" + own), ("Shared", shared)))
    path = BRIDGE / "peers.csv"
    temp = BRIDGE / "peers.tmp"
    temp.write_text(text, encoding="utf-8-sig")  # (the launcher: UTF-8 with a BOM)
    temp.replace(path)
    RECEIVER["network"].call_method("ReadPeers")  # the imported table (as test_network_shared.py)
    RECEIVER["room"].call_method("RefreshShared")  # BPC_LundenSharedRoom's own read of its Shared rows


def sent(text):
    found = [f.read_text(encoding="utf-8-sig", errors="replace") for f in BRIDGE.glob("game-*.csv")]
    found += [f.read_text(encoding="utf-16", errors="replace") for f in BRIDGE.glob("game-*.csv") if f.read_bytes()[:2] == b"\xff\xfe"]
    return [w for w in found if text in w or text.replace("\t", "\\t") in w]


def put_player(world, pawn, x, y):
    hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, 150), u.Vector(x, y, -30),
                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
    hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
    fields = hit.to_tuple() if hit else None
    floor = fields[5] if fields and fields[0] else u.Vector(x, y, CONTRACT["circle"][2])
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(floor + u.Vector(0, 0, half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from wait(world, .2)


def aim(world, controller, point):
    camera = u.GameplayStatics.get_player_camera_manager(world, 0)
    controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
    yield from wait(world, .12)


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    require(u.EditorLoadingAndSavingUtils.load_map(MAP), "Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    BRIDGE.mkdir(parents=True, exist_ok=True)
    for old in [*BRIDGE.glob("game-*.csv"), *BRIDGE.glob("peers.*")]:
        old.unlink()
    try:
        LEVELS.editor_request_begin_play()
        world = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), "No ordinary pawn")
        controller = pawn.get_controller()
        court = u.GameplayStatics.get_all_actors_with_tag(world, "boule:court")[0]
        network, room = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, SHARED))
        if sky := u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                           "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")
        balls = prop(court, "BallActors")
        cx, cy, _ = CONTRACT["circle"]
        welcome, throw = WIRE["rows"]
        RECEIVER.update(network=network, room=room)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        check("local_before_room", not prop(court, "Shared"), "")

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'HighResShot 1000x650 filename="{path.as_posix()}"', controller)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        # 1. the welcome's court
        write_room("self", welcome)
        try:
            yield from wait_for(lambda: prop(court, "SharedQ") == 1, "The room's court did not arrive", 20)
        except RuntimeError:
            result["diagnosis"] = {"session": str(network.get_editor_property("SessionPath")), "away": network.get_editor_property("Away"),
                                   "joined": room.get_editor_property("Joined"), "previous": str(room.get_editor_property("Previous"))[:300],
                                   "seen": str(prop(court, "SeenPacket"))[:300], "shared": prop(court, "Shared"),
                                   "room": str(prop(court, "Room")), "files": [f.name for f in BRIDGE.iterdir()]}
            raise
        result["welcome"] = state(court)
        check("welcome_court", prop(court, "Shared") and state(court) == room_state(welcome[0])
              and same_balls(court_balls(court), room_balls(welcome[0])) and not prop(court, "Busy"),
              json.dumps([state(court), court_balls(court)[:2]]))
        check("welcome_drawn", not balls[0].get_editor_property("hidden") and all(b.get_editor_property("hidden") for b in balls[1:]), "")

        # 2. E in the circle asks the room
        yield from put_player(world, pawn, cx, cy - 30)
        target = u.Vector(cx + 10, cy + 560, CONTRACT["circle"][2])
        yield from aim(world, controller, target)
        yield from press_e(world, controller)
        asked = yield from wait_for(lambda: sent("shared\tbl\tt\t1\t"), "E sent no throw", 10)
        yield from wait(world, .3)
        check("circle_sends_throw", len(asked) == 1 and not prop(court, "Busy") and not prop(court, "Active")[1], asked[0][-160:])
        check("waiting_badge", str(prop(court, "BadgeText")) == CONTRACT["texts"]["waiting"], str(prop(court, "BadgeText")))
        yield from press_e(world, controller)
        yield from wait(world, .4)
        check("one_command_at_a_time", len(sent("shared\tbl\tt\t1\t")) == 1, str(len(sent("shared\tbl\tt\t1\t"))))

        # 3. the other player's boule arrives with its running throw
        yield from aim(world, controller, u.Vector(cx, cy + 520, CONTRACT["circle"][2]))
        write_room("self", throw)
        yield from wait_for(lambda: prop(court, "SharedQ") == 2, "The thrown revision did not arrive", 20)
        result["throwStart"] = {"busy": prop(court, "Busy"), "flying": prop(court, "Flying"), "shared": prop(court, "SharedThrow"),
                                "index": prop(court, "FlightIndex")}
        check("peer_throw_flies", prop(court, "Busy") and prop(court, "SharedThrow") and prop(court, "FlightIndex") == 1,
              json.dumps(result["throwStart"]))
        yield from wait(world, .25)
        flying = balls[1].get_actor_location()
        check("peer_ball_in_air", not balls[1].get_editor_property("hidden") and flying.z > CONTRACT["circle"][2] + 20,
              f"z={flying.z:.1f}")
        yield from shot("unreal-peer-throw-in-air")
        track = []
        while prop(court, "SharedThrow"):
            track.append(prop(court, "Positions")[1])
            yield
        end = room_balls(throw[0])
        own = track[-1] if track else None
        drift = math.hypot(own.x - end[1][1], own.y - end[1][2]) if own else -1
        result["ownRollDriftCm"] = round(drift, 2)
        check("room_end_state", state(court) == room_state(throw[0]) and same_balls(court_balls(court), end) and not prop(court, "Busy"),
              json.dumps(state(court)))
        check("verdict_badge", str(prop(court, "BadgeText")) == str(prop(court, "Message")) != "", str(prop(court, "BadgeText")))
        check("own_roll_near_room", 0 <= drift < 25, f"{drift:.2f} cm from the room's resting point before the snap")
        yield from aim(world, controller, u.Vector(cx, cy + 300, CONTRACT["circle"][2]))
        yield from wait(world, .6)
        yield from shot("unreal-peer-throw-landed")
        yield from aim(world, controller, target)
        yield from press_e(world, controller)
        again = yield from wait_for(lambda: sent("shared\tbl\tt\t2\t"), "E after the answer sent nothing", 10)
        check("answer_frees_next_throw", len(again) == 1, again[0][-120:])

        # 4. the room refuses: its reason in the chat line
        write_room("self", throw, ["41\tblw\tturn"])
        yield from wait_for(lambda: prop(court, "LastRefusal") == 41, "The refusal did not arrive", 10)
        notice = room.get_editor_property("ChatNotice")
        check("refusal_shown", notice == "Det andra laget ska kasta" and prop(court, "PendingAt") < 0, notice)

        # 5. a revision that does not follow is applied at once, also over a running throw
        write_room("self", [r.replace("\t2\t", "\t3\t", 1) for r in throw])  # (follows: flies)
        yield from wait_for(lambda: prop(court, "SharedQ") == 3, "The next revision did not arrive", 10)
        flew = prop(court, "Busy") and prop(court, "SharedThrow")
        write_room("self", [r.replace("\t2\t", "\t6\t", 1) for r in throw])  # (3 -> 6: missed revisions)
        yield from wait_for(lambda: prop(court, "SharedQ") == 6, "The later revision did not arrive", 10)
        check("missed_revision_applied_at_once", flew and not prop(court, "Busy") and same_balls(court_balls(court), end),
              json.dumps([flew, state(court)]))
        replay = [throw[0].replace("\t2\t", "\t7\t", 1)]
        write_room("self", replay)  # (a state row alone: the reconnect's welcome)
        yield from wait_for(lambda: prop(court, "SharedQ") == 7, "The reconnect's court did not arrive", 10)
        check("reconnect_court", state(court) == {**room_state(throw[0]), "q": 7} and not prop(court, "Busy"), json.dumps(state(court)))

        # 6. the lectern asks the room for a new round
        dx, dy, _ = CONTRACT["desk"]
        centre, up, right = prop(court, "DeskCentre"), prop(court, "DeskUp"), prop(court, "DeskRight")
        width, height = LECTERN["boardCm"]
        yield from put_player(world, pawn, dx - 65, dy)
        yield from aim(world, controller, centre - right * (width / 4) - up * (height * LECTERN["buttonY"]))
        yield from wait(world, .3)
        yield from press_e(world, controller)
        asked = yield from wait_for(lambda: sent("shared\tbl\tm\t7"), "Ny omgång sent nothing", 10)
        yield from wait(world, .3)
        check("lectern_sends_round", len(asked) == 1 and state(court) == {**room_state(throw[0]), "q": 7}, json.dumps(state(court)))

        # 7. out of the room the court plays locally
        write_room("", [])
        yield from wait_for(lambda: not prop(court, "Shared"), "The court stayed shared", 10)
        court.call_method("ResetCourt", (True,))
        yield from put_player(world, pawn, cx, cy - 30)
        yield from aim(world, controller, target)
        yield from press_e(world, controller)
        yield from wait_for(lambda: prop(court, "Busy"), "E did not throw locally", 10)
        check("offline_local_play", prop(court, "FlightIndex") == 0 and not prop(court, "SharedThrow"), "")
        yield from wait_for(lambda: not prop(court, "Busy"), "The local jack did not come to rest", 40)
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if failures:
            u.log_error("LUNDEN_BOULE_SHARED_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_BOULE_SHARED_OK")
