"""#3072: the freezer note's paper itself shows the latest entries before it is opened. PIE on L_Lunden, -WithRhi for the picture."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

OUT = PROJECT / "Saved/ChangelogPaper3072"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(150)


@u.AutomationScheduler.add_latent_command
def paper():
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("The composed world is required")
    OUT.mkdir(parents=True, exist_ok=True)
    saved, deadline = save_isolation.isolate(), time.monotonic() + 130
    try:
        LEVELS.editor_request_begin_play()
        found = []
        while not found:
            if time.monotonic() > deadline:
                raise RuntimeError("L1007 did not show the note's rows")
            yield
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            found = u.GameplayStatics.get_all_actors_with_tag(game, "changelog-note:rows") if pawn else []
        row, = found
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0})
        sky.call_method("UpdateSky")
        sheet, = u.GameplayStatics.get_all_actors_with_tag(game, "changelog-note:paper")
        at, controller = sheet.get_actor_location(), pawn.get_controller()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        for frame in range(150):  # (the start places the player during the first frames: stand there again until it holds)
            if frame < 110:
                pawn.set_actor_location(u.Vector(at.x, at.y - 62, half + 5), False, True)
                pawn.character_movement.stop_movement_immediately()
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(controller.player_camera_manager.get_camera_location(), at))
            yield
        seen = controller.player_camera_manager.get_camera_location()
        assert (seen - at).length() < 110, f"the player stands at {seen}, not at the freezer"
        words = str(row.get_component_by_class(u.TextRenderComponent).text)
        lines = words.split("\n")
        newest = json.loads((PROJECT.parents[1] / "data/changelog.json").read_text(encoding="utf-8"))
        assert len(lines) == 12 and lines[0].startswith("• "), words
        assert any(" ".join(r["text"].split()).startswith(lines[k][2:]) for r in newest[:12] for k in range(12) if lines[k].startswith("• ")), words
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            shot = OUT / "unreal.png"
            shot.unlink(missing_ok=True)
            size = viewport_capture.request(game, shot, controller, (1280, 720))
            while not shot.is_file() or shot.stat().st_size < 24:
                if time.monotonic() > deadline:
                    raise RuntimeError("No picture of the note")
                yield
            viewport_capture.verify(shot, size)
        # (the component alone: the actor also has the editor's sprite)
        mid, extent, _ = u.SystemLibrary.get_component_bounds(row.get_component_by_class(u.TextRenderComponent))
        paper_mid, paper_extent, _ = u.SystemLibrary.get_component_bounds(sheet.static_mesh_component)
        u.log(f"CHANGELOG_PAPER_BOUNDS rows {mid} {extent} paper {paper_mid} {paper_extent}")
        for axis in ("x", "z"):
            off = abs(getattr(mid, axis) - getattr(paper_mid, axis)) + getattr(extent, axis) - getattr(paper_extent, axis)
            assert off < .3, f"the rows leave the paper by {off:.2f} cm along {axis}"
        eye, rot = controller.player_camera_manager.get_camera_location(), controller.player_camera_manager.get_camera_rotation()
        u.log("LUNDEN_CHANGELOG_PAPER_OK " + json.dumps({"eye": [eye.x, eye.y, eye.z], "yaw": rot.yaw, "pitch": rot.pitch, "rows": lines}, ensure_ascii=False))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
