"""#2858: the drawing sheet in the hand, as the web's HeldDrawing: its pose in the view and its own picture.

PIE in L_Lunden without the launcher (as test_drawing_preview.py): at the Sovrum 3 desk a crayon house is drawn and T
takes it into the view. Checks the held figure against src/posters.js HeldDrawing (position DRAWING.held, rotation
(-0.35, 0, 0.06), the 0.62 plane showing paintPoster(img, 1): the taped canvas with tape seed 1 and the drawn
picture), then writes the player's view looking north as the web pair (capture-held-drawing-web.cjs) to
LUNDEN_HELD_DRAWING_CAPTURE (a .png path). Run with -WithRhi.
"""
import json
import math
import os
from pathlib import Path
import shutil
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/python"))
os.environ.setdefault("LUNDEN_DRAWINGS_TEST_URL", "http://127.0.0.1:9/")
os.environ["LUNDEN_DRAWINGS_PHASES_ONLY"] = "1"
import test_drawings as d  # noqa: E402
del os.environ["LUNDEN_DRAWINGS_PHASES_ONLY"]
import save_isolation  # noqa: E402

PAPER = PROJECT / "Saved" / "LundenDeskPaper.png"
CAPTURE = os.environ.get("LUNDEN_HELD_DRAWING_CAPTURE", "")
HELD = (42.0, 5.0, -17.0)  # drawing_hand.HELD
TURN = (-0.35, 0.06)  # drawing_hand.HELD_TURN
CANVAS = (0.62 * 600 / 652, 0.62 * 424 / 476, 0.62)  # drawing_hand.HELD_CANVAS


def axes():
    tilt, roll = TURN
    width = (math.cos(roll), math.sin(roll) * math.cos(tilt), math.sin(roll) * math.sin(tilt))
    normal = (0.0, -math.sin(tilt), math.cos(tilt))
    return (-width[2], width[0], width[1]), (-normal[2], normal[0], normal[1])


def picture(figure):
    shown = figure.call_method("Picture")
    return shown[0] if isinstance(shown, tuple) else shown


def near(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    source_world = u.EditorLoadingAndSavingUtils.load_map(d.MAP)
    if not source_world:
        raise RuntimeError("Compose L_Lunden first")
    viewer_class = u.load_class(None, d.VIEWER)
    if CAPTURE:
        sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
        for field, value in {"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0}.items():
            sky.set_editor_property(field, value)
        camera = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        camera.tags = [u.Name("test:2340-camera")]
        camera.capture_component2d.set_editor_property("capture_every_frame", False)
        camera.capture_component2d.set_editor_property("capture_on_movement", False)
    isolated = save_isolation.isolate()
    kept = PAPER.with_suffix(".png.before-test")
    if PAPER.is_file():
        shutil.move(PAPER, kept)
    try:
        levels.editor_request_begin_play()
        world = yield from d.wait_for(editor.get_game_world, 35, "the native PIE world")
        controller = yield from d.wait_for(lambda: u.GameplayStatics.get_player_controller(world, 0), 35, "the player")
        viewer = yield from d.wait_for(lambda: controller.get_component_by_class(viewer_class), 30, "the drawing viewer")
        yield from d.seconds(5)
        d.aim(world, -90, 0)
        yield from d.frames(10)
        for attempt in range(6):  # (the pawn settles on the floor first, as test_drawing_preview's second aim)
            d.aim_at(world, d.DESK)
            yield from d.frames(10)
            try:
                yield from d.take_sheet(viewer, "held sheet")
                break
            except RuntimeError:
                if attempt == 5:
                    raise
                yield from d.seconds(1)
        d.aim(world, -90, 0)  # north, as the web pair (?at=1.5,2.0,0,0,3.25)
        yield from d.frames(12)
        figure = viewer.get_editor_property("HeldFigure")
        manager = u.GameplayStatics.get_player_camera_manager(world, 0)
        if figure.get_attach_parent_actor() != manager:
            raise RuntimeError("The held sheet must ride on the view")
        rel = figure.root_component.get_editor_property("relative_location")
        rot = figure.root_component.get_editor_property("relative_rotation")
        width, normal = axes()
        got_x, got_z = rot.get_forward_vector(), rot.get_up_vector()
        scale = figure.get_actor_scale3d()
        evidence = {"location": [rel.x, rel.y, rel.z], "width": [got_x.x, got_x.y, got_x.z], "normal": [got_z.x, got_z.y, got_z.z],
                    "scale": [scale.x, scale.y, scale.z], "tapeSeed": figure.get_editor_property("TapeSeed")}
        checks = {
            "position": near((rel.x, rel.y, rel.z), HELD, 0.01),
            "width": near((got_x.x, got_x.y, got_x.z), width, 1e-3),
            "normal": near((got_z.x, got_z.y, got_z.z), normal, 1e-3),
            "scale": near((scale.x, scale.y, scale.z), CANVAS, 1e-3),
            "tape seed 1": abs(evidence["tapeSeed"] - 1.0) < 1e-6,
            "own picture": picture(figure) == viewer.get_editor_property("Sheet"),
        }
        failed = [k for k, ok in checks.items() if not ok]
        if failed:
            raise RuntimeError(f"The held sheet differs from the web's HeldDrawing in {failed}: {evidence}")
        if CAPTURE:
            path = Path(CAPTURE)
            d.capture(world, manager.get_camera_rotation(), manager.get_camera_location(), path, size=(1280, 720))
            (path.with_suffix(".json")).write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_HELD_DRAWING_OK " + json.dumps(evidence))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
        PAPER.unlink(missing_ok=True)
        if kept.is_file():
            shutil.move(kept, PAPER)
