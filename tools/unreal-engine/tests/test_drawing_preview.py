"""PIE test of #2340: the preview of the sheet in the hand, without the launcher.

test_drawings.py needs the launcher's bridge and a loopback Worker. The spot rules and the preview do not: this runs
its rules_phase and preview_phase on the game alone (no bridge argument, so nothing is sent). Run with -WithRhi (the
drawing mode draws into a render target). LUNDEN_DRAWING_PREVIEW_CAPTURE=<path ending .png> writes the player's view
with the preview.
"""
import json
import os
from pathlib import Path
import shutil
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
os.environ.setdefault("LUNDEN_DRAWINGS_TEST_URL", "http://127.0.0.1:9/")  # test_drawings wants one; nothing asks it
os.environ["LUNDEN_DRAWINGS_PHASES_ONLY"] = "1"
import test_drawings as d  # noqa: E402
del os.environ["LUNDEN_DRAWINGS_PHASES_ONLY"]
import save_isolation  # noqa: E402

PAPER = PROJECT / "Saved" / "LundenDeskPaper.png"  # the desk sheet of a game without the launcher


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    source_world = u.EditorLoadingAndSavingUtils.load_map(d.MAP)
    if not source_world:
        raise RuntimeError("Compose L_Lunden first")
    viewer_class = u.load_class(None, d.VIEWER)
    capture_file = os.environ.get("LUNDEN_DRAWING_PREVIEW_CAPTURE")
    if capture_file:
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
        d.aim(world, -90, 0)  # to Sovrum 3 before the first look at the desk (as player_phase does)
        yield from d.frames(10)
        d.aim_at(world, d.DESK)  # again, now that the pawn has settled on the floor
        yield from d.frames(10)
        evidence = {"rules": (yield from d.rules_phase(world, viewer))}
        # rules_phase leaves the sheet on the desk
        evidence["preview"] = yield from d.preview_phase(world, viewer, capture_file)
        u.log("LUNDEN_DRAWING_PREVIEW_OK " + json.dumps(evidence, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
        PAPER.unlink(missing_ok=True)
        if kept.is_file():
            shutil.move(kept, PAPER)
