"""#3095: capture the imported wake on Höje å at noon and 03:17, with the same mesh and camera.

Copy into Content/Python and run with run-tests.ps1 -WithRhi. To compare the preceding
import, duplicate its original M_LundenRiverSharkWake to REF before reimporting river-fish.
-LundenWakeBefore then records both materials against the same water in a single PIE frame.
"""
import json
from pathlib import Path
import sys
import time
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path[:0] = [str(PROJECT.parents[1] / "tools/unreal-engine" / d) for d in ("tests", "python")]
from png_export import export_png
import river_shark
import save_isolation

OUT = PROJECT / "Saved/RiverWake3095"
REF = "/Game/Lunden/Generated/Verification3095/M_WakeBefore"
COMPARE = "LundenWakeBefore" in u.SystemLibrary.get_command_line()
TAG = "test:3095-water-camera"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WIDTH, HEIGHT = 640, 400
u.AutomationScheduler.set_latent_command_timeout(540)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverFish"]
    # The same ordinary window and river position as #2965's established summer reference.
    case = next(c for c in spec["shark"]["checks"] if c["month"] in (5, 6, 7, 8))
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 500

    def frame():
        if time.monotonic() > deadline:
            raise TimeoutError("Waiting for the summer wake on Höje å")
        yield

    try:
        source_world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
        assert source_world
        sky_values = {"UseClock": False, "TimeScale": 0.0, "Year": case["year"], "Month": case["month"],
                      "Day": case["day"], "Hour": case["hour"], "Rain": 0.0, "Snow": 0.0, "Mist": 0.0,
                      "Wet": 0.0, "WeatherOvercast": 0.0}
        one(source_world, "lunden:sky").set_editor_properties(sky_values)
        weather_class = u.load_class(None, "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C")
        cam = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        cam.tags = [u.Name(TAG)]
        cam.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
        LEVELS.editor_request_begin_play()
        while True:
            world = EDITOR.get_game_world()
            if world:
                shark, sky, camera = (one(world, tag) for tag in ("river-shark:controller", "lunden:sky", TAG))
                pawn = u.GameplayStatics.get_player_character(world, 0)
                weather = u.GameplayStatics.get_actor_of_class(world, weather_class)
                if shark and sky and camera and pawn and weather:
                    break
            yield from frame()
        weather.set_actor_tick_enabled(False)
        for key, value in sky_values.items():
            sky.set_editor_property(key, value, u.PropertyAccessChangeNotifyMode.NEVER)
        sky.call_method("UpdateSky")
        centre = u.Vector(*case["centreCm"])
        pawn.set_actor_location(centre + u.Vector(0, 0, 900), False, True)
        pawn.character_movement.stop_movement_immediately()
        fin, wake = (shark.get_editor_property(key) for key in ("Fin", "Wake"))
        while not wake.is_visible() or (fin.get_world_location() - u.Vector(*case["cm"])).length() > 5:
            yield from frame()
        shark.set_actor_tick_enabled(False)
        current = wake.get_material(0)
        imported = wake.static_mesh.get_material(0)
        base = current.get_base_material() if current else None
        assert base and imported and base.get_path_name() == imported.get_path_name()
        assert base.get_name() == river_shark.WAKE_MATERIAL, base.get_path_name()
        original = u.load_asset(REF) if COMPARE else None
        if COMPARE:
            assert original and not u.MaterialEditingLibrary.get_material_property_input_node(original, u.MaterialProperty.MP_OPACITY)

        at = fin.get_world_location()
        water = shark.get_editor_property("Water")
        heading = u.MathLibrary.get_forward_vector(u.Rotator(yaw=case["headingDeg"]))
        look = u.Vector(at.x, at.y, water)
        eye = look + heading * 700 + u.Vector(-heading.y * 250, heading.x * 250, 160)
        camera.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, look), False, True)
        cap = camera.capture_component2d
        target = u.RenderingLibrary.create_render_target2d(world, WIDTH, HEIGHT, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        cap.set_editor_properties({"texture_target": target, "fov_angle": 40.0, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                   "hidden_actors": [camera, pawn, *pawn.get_attached_actors()], "always_persist_rendering_state": True})
        u.AutomationLibrary.finish_loading_before_screenshot()
        # Nanite streams the water camera's surroundings between game frames (#2970).
        for _ in range(90):
            cap.capture_scene()
            yield from frame()
        collection = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
        report = {"material": base.get_path_name(), "visibleInterface": current.get_class().get_name(),
                  "eyeCm": [eye.x, eye.y, eye.z], "lookCm": [look.x, look.y, look.z], "cases": {}}
        for name, hour in (("day", 12.0), ("night", 3 + 17 / 60)):
            sky.set_editor_property("Hour", hour, u.PropertyAccessChangeNotifyMode.NEVER)
            sky.call_method("UpdateSky")
            for _ in range(12):
                yield from frame()
            daylight = u.MaterialLibrary.get_scalar_parameter_value(world, collection, "Daylight")
            assert 0.99 <= daylight <= 1 if name == "day" else 0 <= daylight < 0.25, (name, daylight)
            night = spec["ring"]["night"]
            report["cases"][name] = {"hour": hour, "daylight": daylight, "nightShare": night,
                                   "opacity": night + (1 - night) * daylight}
            assert wake.is_visible() and (fin.get_world_location() - at).length() < 0.1
            cases = [("hidden", None), ("after", current)]
            if original:
                cases.append(("before", original))
            for variant, material in cases:
                wake.set_visibility(bool(material), False)
                if material:
                    wake.set_material(0, material)
                for _ in range(24):
                    cap.capture_scene()
                filename = name + "-" + variant
                (OUT / (filename + ".png")).unlink(missing_ok=True)
                export_png(u.RenderingLibrary.export_render_target, world, target, OUT, filename, WIDTH, HEIGHT)
            wake.set_material(0, current)
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_WAKE_LIGHT_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
