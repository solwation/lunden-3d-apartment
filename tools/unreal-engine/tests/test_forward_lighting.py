"""#3095: which directional light reaches forward surfaces, water and fog in the loaded game world.

Copy into Content/Python and run with run-tests.ps1 -WithRhi. -LundenLightBaseline records
the old rig without requiring unique priorities. Both runs use the same camera as #2772.
"""
import json
from pathlib import Path
import sys
import time
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

BASELINE = "LundenLightBaseline" in u.SystemLibrary.get_command_line()
OUT = PROJECT / "Saved/ForwardLighting3095" / ("before" if BASELINE else "after")
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
SKY = u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")
WEATHER = u.load_class(None, "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C")
u.AutomationScheduler.set_latent_command_timeout(420)


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 390

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out waiting for the forward lighting capture")
        yield

    try:
        assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
        # A camera authored in the editor world is duplicated into PIE without saving the map.
        cam = ACTORS.spawn_actor_from_class(u.CameraActor, u.Vector(287.5, -1200, 162),
                                            u.Rotator(pitch=2, yaw=180))
        cam.tags = [u.Name("forward-light-view-3095")]
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            if game:
                sky = u.GameplayStatics.get_actor_of_class(game, SKY)
                weather = u.GameplayStatics.get_actor_of_class(game, WEATHER)
                pc = u.GameplayStatics.get_player_controller(game, 0)
                views = u.GameplayStatics.get_all_actors_with_tag(game, "forward-light-view-3095")
                if sky and weather and pc and u.GameplayStatics.get_player_pawn(game, 0) and views:
                    break
            yield from frame()
        camera = views[0]
        camera.camera_component.set_field_of_view(pc.player_camera_manager.get_fov_angle())
        pc.set_view_target_with_blend(camera, 0.0)
        weather.set_actor_tick_enabled(False)
        result = {}
        cases = [("day", 14.0, 0.0, 162), ("fog", 14.0, 1.0, 162),
                 ("fog-top", 14.0, 1.0, 19000), ("fog-middle", 14.0, 1.0, 20500),
                 ("fog-above", 14.0, 1.0, 22000), ("night", 1.0, 0.0, 162),
                 ("moonlit", 1.0, 0.0, 162), ("day-again", 14.0, 0.0, 162)]
        for case, hour, mist, height in cases:
            camera.set_actor_location(u.Vector(287.5, -1200, height), False, True)
            for key, value in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 6), ("Day", 30 if case == "moonlit" else 21),
                               ("Hour", hour), ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0), ("Mist", mist),
                               ("WeatherOvercast", 0.6 if mist else 0.0)):
                sky.set_editor_property(key, value, u.PropertyAccessChangeNotifyMode.NEVER)
            sky.call_method("UpdateSky")
            for _ in range(18):
                yield from frame()
            lights = {}
            for light in sky.get_components_by_class(u.DirectionalLightComponent):
                name = light.get_name()
                lights[name] = {key: light.get_editor_property(key) for key in
                                ("forward_shading_priority", "intensity", "cast_shadows", "volumetric_scattering_intensity")}
            assert set(lights) == {"Sun", "SunAtmosphere", "Moon", "Fill"}, lights
            assert abs(sky.get_editor_property("Hour") - hour) < 0.001
            assert abs(sky.get_editor_property("Mist") - mist) < 0.001
            highest = max(row["forward_shading_priority"] for row in lights.values())
            candidates = [name for name, row in lights.items() if row["forward_shading_priority"] == highest]
            result[case] = {"hour": sky.get_editor_property("Hour"), "mist": sky.get_editor_property("Mist"),
                            "lights": lights, "highestPriority": candidates}
            eye = pc.player_camera_manager.get_camera_location()
            assert abs(eye.x - 287.5) < 1 and abs(eye.y + 1200) < 1 and abs(eye.z - height) < 1, (case, eye)
            fog = sky.get_component_by_class(u.ExponentialHeightFogComponent)
            density = fog.get_editor_property("fog_density")
            start = fog.get_editor_property("start_distance")
            result[case].update({"eyeCm": [eye.x, eye.y, eye.z], "fogDensity": density, "fogStartCm": start})
            if not BASELINE:
                effective = {"fog": 1.0, "fog-top": 1.0, "fog-middle": 0.5}.get(case, 0.0)
                assert abs(start - 600.0 * effective) < 0.01, (case, start)
                clear = sky.get_editor_property("FogClear")
                base = clear + (sky.get_editor_property("FogOvercast") - clear) * (0.6 if mist else 0.0)
                wanted = base * max(sky.get_editor_property("MistFog") / base, 1.0) ** effective
                assert abs(density - wanted) < 1e-5, (case, density, wanted)
                expected = "Moon" if case in ("night", "moonlit") else "Sun"
                if case == "moonlit":
                    assert lights["Moon"]["intensity"] > 0.0, lights
                assert candidates == [expected] and lights[expected]["cast_shadows"], (case, lights)
            if case in ("day", "fog", "fog-above", "night", "moonlit"):
                path = OUT / (case + ".png")
                path.unlink(missing_ok=True)
                size = viewport_capture.request(game, path, pc, (1280, 720))
                while not path.is_file() or path.stat().st_size < 24:
                    yield from frame()
                viewport_capture.verify(path, size)
        (OUT / "lights.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_FORWARD_LIGHT_OK " + str(OUT))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
