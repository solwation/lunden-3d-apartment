"""#2837: read the east bike room's wall writing with stock E in the composed world (build_wall_writing.py).

1. The level has the writing: the title, the stroke, one line per public code of src/cheats.js and the closing hint, on the
   wall at CHEAT_NOTE (x, z, floor + heightAt), facing the room.
2. Standing in the bike room facing it, the ordinary Visibility trace picks it.
3. E opens the panel with the codes' lines (cheats.js cheatList) and frees the mouse; "Stäng" closes it and W walks again.
Run with -WithRhi for the pictures (Saved/WallWriting2837, not committed: #2837 publishes no picture of it)."""

import json
from pathlib import Path
import re
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
TESTS = REPO / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
WIDGET = "/Game/Lunden/Generated/WallWriting/WBP_LundenWallWriting.WBP_LundenWallWriting_C"
RESULTS = PROJECT / "Saved/WallWriting2837"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(125)


def expected():
    config = (REPO / "src/config.js").read_text(encoding="utf-8")
    note = dict((k, float(v)) for k, v in re.findall(r"(\w+):\s*(-?[\d.]+)", re.search(r"export const CHEAT_NOTE = \{([^}]*)\}", config).group(1)))
    floor = float(re.search(r"export const GARAGE = \{\s*floor:\s*(-?[\d.]+)", config).group(1))
    block = re.search(r"export const CHEATS = \[(.*?)\n\];", (REPO / "src/cheats.js").read_text(encoding="utf-8"), re.S).group(1)
    rows = [(c, t) for c, t, s in re.findall(r"\{ code: '([^']+)', text: '([^']+)'(, secret: true)? \}", block) if not s]
    return note, floor, rows


@u.AutomationScheduler.add_latent_command
def wall_writing():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 110
    note, floor, rows = expected()
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "shots": {}, "rows": len(rows)}
    cls = u.load_class(None, WIDGET)
    if not cls:
        raise RuntimeError("Build the wall writing (build_wall_writing.py)")

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("allowing the ordinary game to process input")

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                picks = u.GameplayStatics.get_all_actors_with_tag(game, "wall-writing:pick")
                if len(picks) == 1:
                    return game, pawn, picks[0]
            yield from wait("opening the world and finding its only wall writing")

    def trace(game, start, end, ignore):
        hit = u.SystemLibrary.line_trace_single(game, start, end, u.TraceTypeQuery.ECC_VISIBILITY, False, ignore,
                                                u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        fields = hit.to_tuple() if hit else None
        return fields if fields and fields[0] else None

    def photo(label, with_ui=False):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        output = RESULTS / (label + ".png")
        output.unlink(missing_ok=True)
        if with_ui:
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{output.as_posix()}" -nosuffix', controller)
            wanted = None
        else:
            wanted = viewport_capture.request(game, output, controller, (1280, 720))
        while not output.is_file() or output.stat().st_size < 24:
            yield from wait(f"capturing {label}")
        report["shots"][label] = viewport_capture.verify(output, wanted)
        yield from frames(7)

    def views():
        return [view for view in u.ObjectIterator(cls) if view.get_world() == game and view.is_in_viewport()]

    try:
        game, pawn, pick = yield from play()
        controller = pawn.get_controller()
        # 1. what is on the wall
        parts = u.GameplayStatics.get_all_actors_with_tag(game, "wall-writing")
        texts = [str(a.get_component_by_class(u.TextRenderComponent).get_editor_property("text"))
                 for a in parts if a.actor_has_tag("wall-writing:row")]
        wanted = [f"{c}  –>  {t}" for c, t in rows]  # (build_wall_writing.py ARROW)
        centre = pick.get_actor_location()
        place = {"centre": [round(centre.x, 1), round(centre.y, 1), round(centre.z, 1)],
                 "web": [note["x"] * 100, note["z"] * 100, (floor + note["heightAt"]) * 100]}
        report["wall"] = {"rows": sorted(texts) == sorted(wanted), "title": len([a for a in parts if a.actor_has_tag("wall-writing:title")]),
                          "hint": len([a for a in parts if a.actor_has_tag("wall-writing:hint")]), **place}
        off = [abs(a - b) for a, b in zip(place["centre"], place["web"])]
        if not report["wall"]["rows"] or report["wall"]["title"] != 1 or report["wall"]["hint"] != 1 or off[0] > 3 or off[1] > 1 or off[2] > 1:
            raise RuntimeError(f"The wall must carry the web's lines at CHEAT_NOTE: {report['wall']} {texts}")
        wall = trace(game, centre + u.Vector(20, 0, 0), centre - u.Vector(30, 0, 0), [pick])
        report["wallBehindCm"] = round(centre.x - wall[4].x, 2) if wall else None
        if not wall or not -0.5 < report["wallBehindCm"] < 4:
            raise RuntimeError(f"The writing must sit on the bike room's wall: {report}")

        # 2. stand in the bike room facing it
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Hour": 14.0})
            sky[0].call_method("UpdateSky")
        stand = u.Vector(centre.x + 140, centre.y, centre.z)
        ground = trace(game, stand, stand - u.Vector(0, 0, 400), [pawn])
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(u.Vector(stand.x, stand.y, (ground[4].z if ground else floor * 100) + height + 3), False, True):
            raise RuntimeError("Could not stand in the bike room")
        pawn.character_movement.stop_movement_immediately()
        camera = controller.player_camera_manager
        while (camera.get_camera_location() - pawn.get_actor_location()).length() > 150:
            yield from wait("the camera following the player into the bike room")
        yield from frames(20)
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), centre))
        yield from frames(8)
        eye = camera.get_camera_location()
        seen = trace(game, eye, centre - u.Vector(5, 0, 0), [pawn])
        actor = next((x for x in (seen or ()) if isinstance(x, u.Actor)), None)
        report["picked"] = actor.get_actor_label() if actor else None
        report["stand"] = {"pawn": [round(c, 1) for c in (pawn.get_actor_location().x, pawn.get_actor_location().y, pawn.get_actor_location().z)],
                           "eye": [round(c, 1) for c in (eye.x, eye.y, eye.z)], "ground": round(ground[4].z, 1) if ground else None,
                           "groundActor": next((x.get_actor_label() for x in (ground or ()) if isinstance(x, u.Actor)), None),
                           "startInside": bool(seen[1]) if seen else None, "hitCm": round(seen[3], 1) if seen else None}
        if actor != pick:
            yield from photo("wall-miss")
            raise RuntimeError(f"The ordinary Visibility trace should pick the writing, hit {report['picked']}: {report['stand']}")
        yield from photo("wall")

        # 3. E opens it, Stäng closes it
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
        try:
            yield from frames(1)
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)
        until = time.monotonic() + 8
        while len(views()) != 1:
            if time.monotonic() > until:
                raise RuntimeError("Stock E must open the writing's panel")
            yield from wait("opening the panel")
        view, = views()
        shown = str(view.get_editor_property("Lines").get_content().get_text())
        report["panel"] = {"lines": shown.split("\n") == [f"{c} — {t}" for c, t in rows],
                           "cursor": controller.get_editor_property("show_mouse_cursor")}
        if not report["panel"]["lines"] or not report["panel"]["cursor"]:
            raise RuntimeError(f"The panel must show cheats.js cheatList and free the mouse: {report['panel']} {shown!r}")
        yield from frames(6)
        yield from photo("panel", with_ui=True)
        clicked = view.get_editor_property("Close").get_editor_property("on_clicked")
        if not clicked.is_bound():
            raise RuntimeError("The panel's close button has no click handler")
        clicked.broadcast()
        yield from frames(6)
        if views() or controller.get_editor_property("show_mouse_cursor"):
            raise RuntimeError("Stäng must close the panel and give the controls back")
        before = pawn.get_actor_location()
        controller.set_control_rotation(u.Rotator(yaw=0, pitch=0, roll=0))  # (back into the room)
        u.SystemLibrary.execute_console_command(game, "Input.+key W 1", controller)
        try:
            yield from frames(15)
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key W", controller)
        report["walkedCm"] = round((pawn.get_actor_location() - before).length(), 2)
        if report["walkedCm"] < 10:
            raise RuntimeError(f"W must walk again after reading: {report}")
        (RESULTS / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_WALL_WRITING_PIE_OK " + json.dumps(report, ensure_ascii=False))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
