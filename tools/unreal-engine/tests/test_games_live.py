"""#2350: the Windows player in the live billiard and boule acceptance (tools/unreal-engine/tests/games-live.cjs).

PIE on L_Lunden with the launcher's real bridge (`-LundenPlayersBridge=<dir>`, a private local room). The driver asks for
one thing at a time in <dir>/games-cmd.json {n, cmd, ...}; this script does it with ordinary E and the ordinary view and
answers in <dir>/games-state.json {n, boule, billiards, shots}. Commands: info, boule-throw {aim: [x, y] cm},
cue (walk to the rack and take one), stroke {dir: [tx, tz], hold: s}, away (the launcher's away and back), shot {name},
done. Pictures under Saved/GamesLive2350.
"""
import json
from pathlib import Path
import re
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
BILLIARD = json.loads((TOOLS / "billiard-contract.json").read_text(encoding="utf-8"))
BOULE = json.loads((TOOLS / "boule-contract.json").read_text(encoding="utf-8"))
BRIDGE = Path(re.search(r"-LundenPlayersBridge=(\S+)", u.SystemLibrary.get_command_line()).group(1).strip('"').replace("%20", " "))
OUT = PROJECT / "Saved/GamesLive2350"
PHASES = ("jack", "ball", "done", "over")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(1500)


@u.AutomationScheduler.add_latent_command
def games_live():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 1400
    shots = {}

    def tick(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError("Timed out while " + reason)
        yield

    def frames(seconds):
        end = u.GameplayStatics.get_time_seconds(game) + seconds
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from tick("waiting for frames")

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(game, tag)

    def press_e():
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", player)
        yield from frames(.3)

    def face(target):
        camera = player.player_camera_manager
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.2)

    def stand(x, y, z):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(x, y, z + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.5)

    def boule():
        return {"q": court.get_editor_property("SharedQ"), "shared": court.get_editor_property("Shared"),
                "phase": PHASES[court.get_editor_property("Phase")], "turn": court.get_editor_property("Turn"),
                "scores": list(court.get_editor_property("Score")), "mene": court.get_editor_property("EndNumber"),
                "balls": [[bool(a), round(p.x, 2), round(p.y, 2)] for a, p in
                          zip(court.get_editor_property("Active"), court.get_editor_property("Positions"))]}

    def billiards():
        get = ctrl.get_editor_property
        return {"shared": get("Shared"), "q": get("Seq"), "mode": get("Mode"), "turn": get("Turn"), "over": get("Over"),
                "winner": get("Winner"), "message": str(get("Message")), "seats": list(get("Seats")), "rolling": get("InShot"),
                "hasCue": get("HasCue"), "cue": get("CueIndex"), "taken": [bool(x) for x in get("CueTaken")],
                "active": [bool(x) for x in get("Active")], "positions": [[p.x, p.y] for p in get("Positions")],
                "board": "\n".join(str(row.get_editor_property("text")) for row in get("BoardRows"))}

    def photo(name):
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from tick("capturing " + name)
        shots[name] = viewport_capture.verify(target, requested)

    def answer(n):
        out = BRIDGE / "games-state.json"
        tmp = BRIDGE / "games-state.tmp"
        tmp.write_text(json.dumps({"n": n, "boule": boule(), "billiards": billiards(), "shots": shots}), encoding="utf-8")
        for _ in range(100):
            try:
                tmp.replace(out)
                return
            except OSError:  # (the driver reads it this moment)
                time.sleep(.05)
        raise RuntimeError("Could not answer the driver")

    def table_world(tx, tz, height=0):
        c, ax, az = (u.Vector(*BILLIARD["table"][k]) for k in ("centre", "axisX", "axisZ"))
        return c + ax * tx + az * tz + u.Vector(0, 0, height)

    try:
        levels.editor_request_begin_play()
        game = pawn = None
        while not pawn:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield from tick("starting PIE")
        player = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        yield from frames(3)
        court, ctrl = tagged("boule:court")[0], tagged("billiards:controller")[0]
        if sky := tagged("lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14, "TimeScale": 0})
            sky[0].call_method("UpdateSky")
        picks = {key: tagged("billiards:pick:" + key)[0] for key in ("table", "cues")}
        cx, cy, cz = BOULE["circle"]
        answer(0)
        seen = 0
        while True:
            yield from tick("waiting for the driver")
            try:
                command = json.loads((BRIDGE / "games-cmd.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if command["n"] <= seen:
                continue
            seen, name = command["n"], command["cmd"]
            if name == "done":
                answer(seen)
                break
            if name == "boule-throw":
                yield from stand(cx, cy - 10, cz)
                yield from face(u.Vector(command["aim"][0], command["aim"][1], cz))
                yield from press_e()
            elif name == "cue":
                entrance = picks["cues"].get_actor_location()
                yield from stand(entrance.x - 80, entrance.y + 20, 0)
                yield from face(entrance)
                yield from press_e()
            elif name == "stroke":
                tx, tz = command["dir"]
                ax, az = (u.Vector(*BILLIARD["table"][k]) / 100 for k in ("axisX", "axisZ"))
                along = ax * tx + az * tz
                along.normalize()
                p = ctrl.get_editor_property("Positions")[0]
                ball = table_world(p.x, p.y, BILLIARD["table"]["heightCm"] + 3)
                at = ball - along * 120
                yield from stand(at.x, at.y, 0)
                yield from face(ball)
                yield from press_e()
                yield from frames(command.get("hold", .6))
                yield from press_e()
            elif name == "away":
                network.call_method("SetPresenceAway", (True,))
                yield from frames(1.5)
                network.call_method("SetPresenceAway", (False,))
                yield from frames(1.5)
            elif name == "shot":
                if command["name"].startswith("boule"):
                    yield from stand(cx, cy - 10, cz)
                    yield from face(u.Vector(cx, cy + 520, cz))
                else:
                    yield from stand(table_world(0, 0).x + 190, table_world(0, 0).y + 40, 0)
                    yield from face(table_world(-.3, 0, 80))
                yield from frames(1.5)
                yield from photo(command["name"])
            yield from frames(.3)
            answer(seen)
        u.log("LUNDEN_GAMES_LIVE_OK")
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
