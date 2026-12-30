"""#2362: Unreal pictures of the exported surfaces from the web camera's own eyes.

Reads Saved/SurfaceViews2362/poses.json, written by tests/surface-views-web.cjs for tests/surface-views.json (copy its
output folder there first), and takes the same ten clear July afternoon views on the normal map in Play In Editor as
<name>-unreal.png beside the web's <name>-web.png. The pictures are compared by eye; the test only fails when a view
comes out empty. Needs -WithRhi.

A scene capture has the SeparateTranslucency show flag off by default, unlike the game: the window light's post process
(BL_SCENE_COLOR_BEFORE_DOF) then lights the wall through translucent cloth, and the curtains came out bleached to the
wall (#3096). Turned on here, so the pictures show what the player sees."""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png  # noqa: E402
import capture_warm  # noqa: E402
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SurfaceViews2362"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()

u.AutomationScheduler.set_latent_command_timeout(600)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def await_value(action, timeout, message):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = action()
        if value:
            return value
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 60, "The PIE world clock stalled")


@u.AutomationScheduler.add_latent_command
def run():
    if not RHI:
        u.log_warning("LUNDEN_SURFACE_VIEWS skipped: needs -WithRhi")
        return
    data = json.loads((OUT / "poses.json").read_text(encoding="utf-8"))
    width, height = data["size"]
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    one(world, "lunden:sky").set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": float(data.get("hour", 13)),
                                                    "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    view.tags = [u.Name("test:2362-camera")]
    view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    original = save_isolation.isolate()
    try:
        LEVELS.editor_request_begin_play()
        game = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        yield from seconds(game, 8.0)
        camera, pawn = one(game, "test:2362-camera"), u.GameplayStatics.get_player_character(game, 0)
        component = camera.capture_component2d
        flags = [f for f in component.get_editor_property("show_flag_settings") if f.show_flag_name != "SeparateTranslucency"]
        flags.append(u.EngineShowFlagsSetting(show_flag_name="SeparateTranslucency", enabled=True))
        component.set_editor_property("show_flag_settings", flags, u.PropertyAccessChangeNotifyMode.ALWAYS)
        target = u.RenderingLibrary.create_render_target2d(game, width, height, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        if data.get("copperRack"):
            import copper_rack
            copper_rack.bottle_materials(game, one, data["copperRack"] != "before")
        for pose in data["poses"]:
            if data.get("copperRack"):
                copper_rack.switch(game, one, pose["lit"])
                yield from seconds(game, 0.6)
                if data["copperRack"] != "before":
                    copper_rack.reflections(game, one, pose["lit"])
                    if pose.get("original"):
                        copper_rack.originals(game, one, pose["original"])
            (x, y, z), yaw, pitch = pose["eye"], pose["yaw"], pose["pitch"]
            # web: x east, y up, z south; yaw 0 looks along -z. Unreal: X = x, Y = z, Z = y (cm)
            turn = u.Rotator(roll=0, pitch=math.degrees(pitch), yaw=math.degrees(math.atan2(-math.cos(yaw), -math.sin(yaw))))
            camera.set_actor_location_and_rotation(u.Vector(x * 100, z * 100, y * 100), turn, False, True)
            fov = 2 * math.degrees(math.atan(math.tan(math.radians(pose["fov"] / 2)) * width / height))
            component.set_editor_properties({"texture_target": target, "fov_angle": fov, "always_persist_rendering_state": True,
                                             "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "hidden_actors": [camera, pawn]})
            u.AutomationLibrary.finish_loading_before_screenshot()
            yield from capture_warm.capture(component)
            name = pose["name"] + "-unreal"
            (OUT / (name + ".png")).unlink(missing_ok=True)
            export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, width, height)
            pixels = u.RenderingLibrary.read_render_target(game, target) or []
            shades = {(p.r // 16, p.g // 16, p.b // 16) for p in (pixels[i] for i in range(0, len(pixels), 997))}
            if len(shades) < 4:
                raise RuntimeError(f"{pose['name']}: the picture is empty ({len(shades)} shades)")
            u.log(f"LUNDEN_SURFACE_VIEW {pose['name']}")
        u.log("LUNDEN_SURFACE_VIEWS_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
