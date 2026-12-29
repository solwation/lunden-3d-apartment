"""#3137: the hall mirrors' sharpness and cost, with the player's own figure in the glass. Copy to
unreal/Lunden/Content/Python/test_mirror_sharpness.py and run with a GPU (off screen):

    run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_mirror_sharpness \\
        -ExtraArgs '-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False'

For the hall NISSEDAL and the round LINDBYN: the eye about 1 m in front of the glass, the figure shown, one picture as
the game draws it, and one after the capture's target was shrunk to 64 x 64 px, the size a packaged game's BeginPlay gave
it while the viewport was still 0 x 0 (BP_LundenMirror FitTarget must take it back to the viewport's size). The frame
rate is counted at Medel with the mirror rendering, with its tick switched off, and with the camera looking away
while the normal controller keeps running. The label in
Saved/Mirror3137/label.txt (before/after) names the pictures; results in Saved/Mirror3137/<label>.json."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path[:0] = [str(TOOLS / "tests"), str(TOOLS / "python")]
import mirror_glass  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
OUT = PROJECT / "Saved/Mirror3137"
LABEL = (OUT / "label.txt").read_text(encoding="utf-8").strip() if (OUT / "label.txt").is_file() else "run"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
HALL = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))["mirror"]
AWAY = 100.0  # cm from the glass to the eye
ROUND = "mesh_l0_x118_z783_y150"  # LINDBYN, the round glass between hall and living room
FRAMES_SECONDS = 4.0
LEVEL = 2  # Medel (build_ui.QUALITY_NAMES)


def wait_for(action, reason, timeout=240):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        outcome = action()
        if outcome:
            return outcome
        yield
    raise RuntimeError(reason)


def wait(game, seconds):
    until = u.GameplayStatics.get_time_seconds(game) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(game) >= until, "PIE stopped advancing")


def picture(game, controller, name):
    path = OUT / f"{LABEL}-{name}.png"
    path.unlink(missing_ok=True)
    expected = viewport_capture.request(game, path, controller)
    yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, f"No picture {name}")
    viewport_capture.verify(path, expected)
    return path


def fps(game):
    """Frames per real second over FRAMES_SECONDS (the editor's own frame counter)."""
    start, frames = time.monotonic(), u.SystemLibrary.get_frame_count()
    yield from wait_for(lambda: time.monotonic() - start >= FRAMES_SECONDS, "PIE stopped", FRAMES_SECONDS + 30)
    return round((u.SystemLibrary.get_frame_count() - frames) / (time.monotonic() - start), 1)


@u.AutomationScheduler.add_latent_command
def sharpness():
    rows = [{"id": "hall", "centre": HALL["centre"], "facing": HALL["normal"]}] + [
        r for r in mirror_glass.rows(PROJECT / "Import/l1007.glb", HALL["centre"]) if r["id"] == ROUND]
    OUT.mkdir(parents=True, exist_ok=True)
    result = {"label": LABEL, "engine": u.SystemLibrary.get_engine_version(), "mirrors": []}
    settings = u.GameUserSettings.get_game_user_settings()
    settings.set_overall_scalability_level(LEVEL)  # (the editor's own default is Lägsta)
    settings.apply_non_resolution_settings()
    LEVELS.load_level(MAP)
    original = save_isolation.isolate()
    try:
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No player")
        controller = pawn.get_controller()
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The mirror did not stream")
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
        sky.call_method("UpdateSky")
        u.SystemLibrary.execute_console_command(game, "t.MaxFPS 0")
        yield from wait(game, 2)
        pawn.character_movement.disable_movement()
        pawn.set_actor_enable_collision(False)
        yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "No player's figure")
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        result["viewport"] = list(u.WidgetLayoutLibrary.get_viewport_size(game).to_tuple())
        result["overallScalability"] = settings.get_overall_scalability_level()
        with viewport_capture.scripted_look(controller):
            for row in rows:
                centre, normal = u.Vector(*row["centre"]), u.Vector(*row["facing"])
                controller.set_control_rotation(u.MathLibrary.conv_vector_to_rotator(normal * -1))
                for _ in range(2):
                    pawn.set_actor_location(pawn.get_actor_location() + (centre + normal * AWAY - camera.get_camera_location()), False, True)
                    yield from wait(game, .2)
                yield from wait(game, 1.5)
                capture = mirror.get_editor_property("Capture")
                target = capture.get_editor_property("texture_target")
                glass = mirror.get_editor_property("ActiveGlass")
                info = {"id": row["id"], "picked": mirror.get_editor_property("BestIndex"),
                        "recent": glass.was_recently_rendered(.25),
                        "target": [target.size_x, target.size_y]}
                yield from picture(game, controller, row["id"])
                # GPU time: ProfileGPU writes the frame's passes (the scene capture's among them) to the log
                u.SystemLibrary.execute_console_command(game, "ProfileGPU")
                u.log(f"LUNDEN_MIRROR_PROFILE {LABEL} {row['id']}")
                yield from wait(game, .5)
                info["fps"] = yield from fps(game)
                mirror.set_actor_tick_enabled(False)
                info["fpsNoCapture"] = yield from fps(game)
                mirror.set_actor_tick_enabled(True)
                # the packaged game's BeginPlay size (viewport 0 x 0): FitTarget takes it back before the next capture
                u.RenderingLibrary.resize_render_target2d(target, 64, 64)
                yield from wait(game, .5)
                info["targetAfter64"] = [target.size_x, target.size_y]
                yield from picture(game, controller, row["id"] + "-from64")
                # #2536: measure the real out-of-view case, keeping the runtime controller enabled.
                controller.set_control_rotation(u.MathLibrary.conv_vector_to_rotator(normal))
                yield from wait(game, 1)
                info["awayPicked"] = mirror.get_editor_property("BestIndex")
                info["awayGlassRecentlyRendered"] = glass.was_recently_rendered(.25)
                yield from picture(game, controller, row["id"] + "-away")
                u.log(f"LUNDEN_MIRROR_PROFILE {LABEL} {row['id']} looking away")
                u.SystemLibrary.execute_console_command(game, "ProfileGPU")
                yield from wait(game, .5)
                info["fpsLookingAway"] = yield from fps(game)
                info["awayPickedAfter"] = mirror.get_editor_property("BestIndex")
                result["mirrors"].append(info)
                u.log("LUNDEN_MIRROR_SHARPNESS " + json.dumps(info))
    finally:
        LEVELS.editor_request_end_play()
        (OUT / f"{LABEL}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(original, EDITOR)
    u.log("LUNDEN_MIRROR_SHARPNESS_OK " + json.dumps(result))
