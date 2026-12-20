"""Render the production drawing mode without a launcher in two editor processes.

Use -UserDir=<new scratch directory> for both runs. Set LUNDEN_LOCAL_PAPER_TEST_DIR
to that directory and LUNDEN_LOCAL_PAPER_TEST_PHASE to write, then restore.
"""
import json
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import viewport_capture

DESK = u.Vector(193, 85.5, 401.2)
VIEWER = "/Game/Lunden/Drawings/BPC_LundenDrawings.BPC_LundenDrawings_C"
MARK = (355, 245)
PLAIN = (675, 440)


def until(check, label):
    end = time.monotonic() + 40
    while time.monotonic() < end:
        value = check()
        if value:
            return value
        yield
    raise RuntimeError(label)


def pixels(world, viewer):
    desk = viewer.get_editor_property("Desk")
    colours = [u.RenderingLibrary.read_render_target_pixel(world, desk, *point) for point in (MARK, PLAIN)]
    return [(colour.r, colour.g, colour.b) for colour in colours]


@u.AutomationScheduler.add_latent_command
def run():
    phase = os.environ.get("LUNDEN_LOCAL_PAPER_TEST_PHASE")
    root = os.environ.get("LUNDEN_LOCAL_PAPER_TEST_DIR")
    if phase not in {"write", "restore"} or not root:
        raise RuntimeError("The test needs a phase and an isolated -UserDir")
    saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
    if saved != (Path(root) / "Saved").resolve():
        raise RuntimeError(f"Refusing to use a save directory outside the test profile: {saved}")
    image = saved / "LundenDeskPaper.png"
    expected = Path(root) / "expected.json"
    assert image.exists() == (phase == "restore")

    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    level = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    assert level
    sky, = u.GameplayStatics.get_all_actors_with_tag(level, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0})

    def begin():
        levels.editor_request_begin_play()
        world = yield from until(editor.get_game_world, "no game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), "no player")
        pc = pawn.get_controller()
        viewer = pc.get_component_by_class(u.load_class(None, VIEWER))
        assert viewer and not viewer.get_editor_property("BridgePath")
        yield from until(lambda: viewer.get_editor_property("DeskSheet"), "no desk paper")
        return world, pawn, pc, viewer

    def stop():
        levels.editor_request_end_play()
        yield from until(lambda: not editor.get_game_world(), "PIE did not end")

    try:
        world, pawn, pc, viewer = yield from begin()
        assert viewer.get_editor_property("DeskBlank") == (phase == "write")
        pawn.set_actor_location(u.Vector(150, 200, 425), False, True)
        now = lambda: u.GameplayStatics.get_time_seconds(world)

        def wait(seconds):
            end = now() + seconds
            yield from until(lambda: now() >= end, "game clock stopped")

        yield from wait(.4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), DESK))
        yield from wait(.3)
        u.SystemLibrary.execute_console_command(world, "Input.+key E 1", pc)
        try:
            yield from until(lambda: viewer.get_editor_property("Drawing"), "E did not open the desk")
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key E", pc)
        yield from wait(.7)
        panel = viewer.get_editor_property("DrawPanel")
        assert panel and panel.is_in_viewport()

        if phase == "write":
            def move(x, y):
                where = u.Vector(DESK.x - 21 + x / 20, DESK.y - 14.85 + y / 20, DESK.z)
                screen = pc.project_world_location_to_screen(where, False)
                point = screen[1] if isinstance(screen, tuple) else screen
                pc.set_mouse_location(round(point.x), round(point.y))

                def reached():
                    hit, pixel = viewer.call_method("PixelAt")
                    return hit and abs(pixel.x - x) < 3 and abs(pixel.y - y) < 3

                yield from until(reached, f"mouse did not reach canvas {x}, {y}")
                yield

            yield from move(250, MARK[1])
            panel.set_editor_property("MouseDown", True)
            yield from until(lambda: viewer.get_editor_property("HasLast"), "no start of the crayon drag")
            yield from move(520, MARK[1])
            yield from wait(.2)
            panel.set_editor_property("MouseDown", False)
            colours = pixels(world, viewer)
            assert colours[0][2] > colours[0][0] + 35 and min(colours[1]) > 220, colours
            panel.set_editor_property("Action", 12)  # Klar
            yield from until(lambda: not viewer.get_editor_property("Drawing"), "Klar did not close the desk")
            yield from until(image.exists, "no local desk PNG after Klar")
            viewport_capture.verify(image, (840, 594))
            expected.write_text(json.dumps(colours), encoding="utf-8")
        else:
            colours = pixels(world, viewer)
            before = json.loads(expected.read_text(encoding="utf-8"))
            assert all(abs(a - b) <= 8 for original, restored in zip(before, colours)
                       for a, b in zip(original, restored)), (before, colours)
            target = Path(root) / "restored-desk.png"
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{target.as_posix()}" -nosuffix', pc)
            yield from until(target.exists, "no restored desk screenshot")
            viewport_capture.verify(target, None)

            panel.set_editor_property("Action", 11)  # Ta teckningen
            yield from until(lambda: viewer.get_editor_property("Holding"), "Ta teckningen did not take the restored sheet")
            yield from stop()
            blank_world, _, _, blank_viewer = yield from begin()
            assert blank_viewer.get_editor_property("DeskBlank")
            assert all(min(colour) > 220 for colour in pixels(blank_world, blank_viewer))

            # Exercise the ordinary shared paper save against an isolated bridge inbox.
            bridge = Path(root) / "bridge"
            bridge.mkdir()
            local_before = image.read_bytes()
            blank_viewer.call_method("Configure", (f"-LundenDrawingsBridge={bridge.as_posix()}",))
            blank_viewer.call_method("ClearDesk", (True,))
            assert blank_viewer.get_editor_property("PaperPuts") == 1
            csv, = bridge.glob("drawing-request-*.csv")
            jpg = bridge / csv.name.replace("request", "input").replace(".csv", ".jpg")
            assert "put-paper" in csv.read_text(encoding="utf-8-sig")
            assert 0 < jpg.stat().st_size <= 300 * 1024 and jpg.read_bytes().startswith(b"\xff\xd8")
            assert image.read_bytes() == local_before
        u.log("LUNDEN_LOCAL_DESK_PAPER_OK " + json.dumps({"phase": phase, "colours": colours}))
    finally:
        if editor.get_game_world():
            yield from stop()
