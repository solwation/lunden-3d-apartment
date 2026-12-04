"""Read-only D3D12 raster and preset controls for the same START loft gallery."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SCENE = json.loads((PROJECT.parents[1] / "RailFixture/scene.json").read_text(encoding="utf-8"))
CAMERA, = SCENE["cameras"]
SIZE = 640, 360
MESH_IDS = {"mesh_loftrails_l0_xm1667_zm25_y375"}
SEASONS = "/Game/Lunden/Seasons/BPC_LundenSeasons.BPC_LundenSeasons_C"
MATERIAL_KEY = "std_8fa396_r58_m30"
QUALITY = 3  # Hög, selected through the ordinary in-game menu.
OUT = PROJECT / "Saved/Rail2483Control"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(150)


@u.AutomationScheduler.add_latent_command
def loft_rail_material():
    assert u.EditorLoadingAndSavingUtils.load_map(MAP), MAP
    camera_template = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(
        u.CameraActor, u.Vector(*CAMERA["xyz"]), u.Rotator(pitch=CAMERA["pitch"], yaw=CAMERA["yaw"]))
    camera_template.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    camera_template.tags = [u.Name("lunden:2483-probe-camera")]
    settings = camera_template.camera_component
    settings.set_field_of_view(SCENE["horizontalFov"])
    settings.set_editor_properties({"aspect_ratio": SIZE[0] / SIZE[1], "constrain_aspect_ratio": True})
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    timeout = time.monotonic() + 120
    gus = u.GameUserSettings.get_game_user_settings()
    previous_quality = gus.get_overall_scalability_level()
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(),
              "resolution": SIZE, "camera": CAMERA, "fov": SCENE["horizontalFov"],
              "shots": {}}

    def wait(reason):
        if time.monotonic() >= timeout:
            raise RuntimeError(f"Timed out while {reason}")
        yield

    def settle(count, seconds):
        end = time.monotonic() + seconds
        while count > 0 or time.monotonic() < end:
            yield from wait("presenting the stock game viewport")
            count -= 1

    sky = None
    sky_was_ticking = None
    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky") if pc else []
            if pc and pc.get_controlled_pawn() and len(skies) == 1:
                break
            yield from wait("loading normal game and sky")

        yield from settle(10, .2)
        ui_class = u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")
        ui, = pc.get_components_by_class(ui_class)
        menu = ui.get_editor_property("Menu")
        library = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))

        def quality(level):
            menu.call_method("Open", (False,))
            menu.get_editor_property("BtnSettings").get_editor_property("on_clicked").broadcast()
            button = menu.get_editor_property("BtnQuality").get_editor_property("on_clicked")
            for _ in range(5):
                if gus.get_overall_scalability_level() == level:
                    break
                button.broadcast()
                yield from wait("selecting a stock quality preset")
            assert gus.get_overall_scalability_level() == level
            assert library.call_method("GetSetting", ("graphics.quality", "missing", game))[0] == str(level)
            menu.call_method("Close")
            assert not u.GameplayStatics.is_game_paused(game)

        def profile():
            keys = ("r.ShadowQuality", "r.Shadow.Virtual.Enable", "r.Nanite", "r.AntiAliasingMethod",
                    "sg.AntiAliasingQuality", "sg.ShadowQuality", "sg.PostProcessQuality",
                    "sg.GlobalIlluminationQuality", "sg.ReflectionQuality", "r.Lumen.DiffuseIndirect.Allow",
                    "sg.FoliageQuality", "sg.ShadingQuality")
            return {"overall": gus.get_overall_scalability_level(),
                    "resolutionPercent": u.SystemLibrary.get_console_variable_float_value("r.ScreenPercentage"),
                    **{key: u.SystemLibrary.get_console_variable_int_value(key) for key in keys}}

        yield from quality(QUALITY)
        report["profile"] = profile()
        assert report["profile"]["r.ShadowQuality"] > 0 and report["profile"]["r.Shadow.Virtual.Enable"] == 1
        assert report["profile"]["r.AntiAliasingMethod"] == 4, report
        u.log("LUNDEN_2483_PROFILE " + json.dumps(report["profile"]))

        sky, = skies
        sky_was_ticking = sky.is_actor_tick_enabled()
        assert sky_was_ticking, "Expected the live stock sky before freezing the pose"
        # Clock rate zero does not stop world-time cloud drift; hold the exact web phase.
        # UpdateSky below still applies the full original lighting graph and weather bindings.
        sky.set_actor_tick_enabled(False)
        camera, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:2483-probe-camera")
        pc.set_view_target_with_blend(camera, 0)
        seasons, = pc.get_components_by_class(u.load_class(None, SEASONS))
        parts = {}
        for actor in u.GameplayStatics.get_all_actors_of_class(game, u.StaticMeshActor):
            c = actor.static_mesh_component
            mesh = c.static_mesh
            if mesh and str(mesh.get_name()) in MESH_IDS:
                mesh_id = str(mesh.get_name())
                assert mesh_id not in parts, mesh_id
                parts[mesh_id] = c
        assert set(parts) == MESH_IDS, sorted(parts)
        report["materials"] = {}
        for mesh_id, c in parts.items():
            inst = c.get_material(0)
            assert c.get_num_materials() == 1 and isinstance(inst, u.MaterialInstanceConstant), mesh_id
            assert str(inst.get_name()) == MATERIAL_KEY, inst.get_path_name()
            assert "/Generated/hus-l/Materials/" in inst.get_path_name(), inst.get_path_name()
            master = inst.get_base_material().get_path_name()
            assert master.startswith(("/InterchangeAssets/gltf/M_Default.", "/Game/Lunden/Materials/M_LundenGltf")), master
            material = u.MaterialEditingLibrary
            rgba = material.get_material_instance_vector_parameter_value(inst, "BaseColorFactor")
            color = [rgba.r, rgba.g, rgba.b]
            factors = {name: material.get_material_instance_scalar_parameter_value(inst, name)
                       for name in ("RoughnessFactor", "MetallicFactor")}
            assert max(abs(a - b) for a, b in zip(color, (.27467731, .36625260, .30498731))) < .001, color
            assert abs(factors["RoughnessFactor"] - .58) < .001, factors
            assert abs(factors["MetallicFactor"] - .30) < .001, factors
            report["materials"][mesh_id] = {"instance": inst.get_path_name(),
                "master": master, "baseColor": color, "pbr": factors,
                "scalars": [value.export_text() for value in inst.get_editor_property("scalar_parameter_values")],
                "vectors": [value.export_text() for value in inst.get_editor_property("vector_parameter_values")]}
        u.log("LUNDEN_2483_ACTUAL_MATERIALS " + json.dumps(report["materials"]))
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", pc)

        collection = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
        calendar = u.load_asset("/Game/Lunden/Seasons/MPC_LundenVegetation")
        sun, = [light for light in sky.get_components_by_class(u.DirectionalLightComponent)
                if str(light.get_name()) == "Sun"]
        year, month, day = 2026, 6, 21
        hour = 14.0
        for prop, val in (("UseClock", False), ("TimeScale", 0.0), ("Year", year), ("Month", month),
                          ("Day", day), ("Hour", hour), ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0),
                          ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
            sky.set_editor_property(prop, val, u.PropertyAccessChangeNotifyMode.NEVER)
        sky.call_method("UpdateSky")
        seasons.call_method("ApplyCalendar", (year, month, day, int(hour)))
        assert u.MaterialLibrary.get_scalar_parameter_value(game, calendar, "Month") == month

        low_profile = None
        variants = (("high-tsr", 3, None), ("low-normal", 1, None), ("high-fxaa", 3, 1),
                    ("high-tsr-restored", 3, 4), ("low-restored", 1, None))
        for label, level, antialias in variants:
            if gus.get_overall_scalability_level() != level:
                yield from quality(level)
            if label == "low-restored":
                antialias = low_profile["r.AntiAliasingMethod"]
            if antialias is not None:
                u.SystemLibrary.execute_console_command(game, f"r.AntiAliasingMethod {antialias}", pc)
            u.AutomationLibrary.finish_loading_before_screenshot()
            yield from settle(45, 1.5)
            now = profile()
            if level == 3:
                expected = {**report["profile"], "r.AntiAliasingMethod": antialias or 4}
                assert now == expected, (label, now, expected)
            elif label == "low-normal":
                assert now["overall"] == 1, now
                low_profile = now
            else:
                assert now == low_profile, (now, low_profile)
            viewport_before = list(pc.get_viewport_size())
            view = pc.player_camera_manager
            eye = view.get_camera_location()
            look = view.get_camera_rotation()
            assert (eye - u.Vector(*CAMERA["xyz"])).length() < .02, str(eye)
            assert abs(look.pitch - CAMERA["pitch"]) < .001 and abs(look.yaw - CAMERA["yaw"]) < .001, str(look)
            assert abs(view.get_fov_angle() - SCENE["horizontalFov"]) < .001
            target = OUT / (label + ".png")
            target.unlink(missing_ok=True)
            size = viewport_capture.request(game, target, pc, SIZE)
            while not target.is_file() or target.stat().st_size < 24:
                yield from wait(f"capturing {label}")
            values = {key: float(u.MaterialLibrary.get_scalar_parameter_value(game, collection, key))
                      for key in ("Rain", "Snow", "Wet", "Overcast", "CloudOffsetX", "CloudOffsetY")}
            actual_time = sky.get_editor_property("Hour")
            assert all(value == 0 for value in values.values()), values
            assert abs(actual_time - hour) < .001, actual_time
            assert max(abs(values[name]) for name in ("CloudOffsetX", "CloudOffsetY")) < .001, values
            sunlight = {prop: sun.get_editor_property(prop)
                        for prop in ("intensity", "specular_scale", "cast_shadows")}
            report["shots"][label] = {"resolution": viewport_capture.verify(target, size),
                    "date": [year, month, day], "hour": actual_time, "weather": values, "sun": sunlight,
                    "profile": now, "viewportBefore": viewport_before, "viewportAfter": list(pc.get_viewport_size())}
        (OUT / "rail-control.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_2483_CONTROL_PIE_OK " + json.dumps(report))
    finally:
        if EDITOR.get_game_world():
            if sky is not None and sky_was_ticking is not None:
                sky.set_actor_tick_enabled(sky_was_ticking)
            u.SystemLibrary.execute_console_command(EDITOR.get_game_world(), "r.AntiAliasingMethod 4")
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if previous_quality >= 0:
            gus.set_overall_scalability_level(previous_quality)
            gus.apply_settings(False)
