"""PIE on L_Lunden with real UseDoor input, power-dependent lights and restart (#2531)."""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
TAG = "lunden:power"
OUT = PROJECT / "Saved/Power2531"
OUT.mkdir(exist_ok=True)
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
SPEC = MEASUREMENTS["interaction"]["power"]
ON, BUZZ, OFF = range(3)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)


def open_map():
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError("Could not load L_Lunden")
    sky_class = u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")
    sky, = u.GameplayStatics.get_all_actors_of_class(world, sky_class)
    for name, value in {"UseClock": False, "Hour": 22, "TimeScale": 0}.items():
        sky.set_editor_property(name, value)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    capture = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    capture.tags = [u.Name("test:power-capture")]
    comp = capture.capture_component2d
    comp.set_editor_property("capture_every_frame", False)
    comp.set_editor_property("capture_on_movement", False)


def camera_capture(game, camera, name):
    capture, = u.GameplayStatics.get_all_actors_with_tag(game, "test:power-capture")
    capture.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = capture.capture_component2d
    pawn = u.GameplayStatics.get_player_character(game, 0)
    comp.set_editor_property("hidden_actors", [pawn, *pawn.get_attached_actors(True, True)])
    comp.set_editor_property("override_custom_near_clipping_plane", True)
    comp.set_editor_property("custom_near_clipping_plane", 28.0)
    target = u.RenderingLibrary.create_render_target2d(game, 960, 540, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    comp.set_editor_property("texture_target", target)
    comp.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    comp.set_editor_property("fov_angle", player_view.capture_fov(camera, target))
    comp.set_editor_property("always_persist_rendering_state", True)
    flags = comp.get_editor_property("show_flag_settings")
    flags.append(u.EngineShowFlagsSetting(show_flag_name="SeparateTranslucency", enabled=True))
    comp.set_editor_property("show_flag_settings", flags)
    settings = comp.get_editor_property("post_process_settings")
    settings.set_editor_property("override_dynamic_global_illumination_method", True)
    settings.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.LUMEN)
    settings.set_editor_property("override_reflection_method", True)
    settings.set_editor_property("reflection_method", u.ReflectionMethod.LUMEN)
    comp.set_editor_property("post_process_settings", settings)
    comp.set_editor_property("post_process_blend_weight", 1.0)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")


def get_player():
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        world = editor.get_game_world()
        pc = u.GameplayStatics.get_player_controller(world, 0) if world else None
        if pc and pc.get_controlled_pawn():
            controllers = u.GameplayStatics.get_all_actors_with_tag(world, TAG)
            if len(controllers) == 1:
                return world, pc, controllers[0]
        yield
    raise RuntimeError("No possessed player or unique power controller")


@u.AutomationScheduler.add_latent_command
def power_game():
    save_slot = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "spec": SPEC}
    try:
        open_map()
        levels.editor_request_begin_play()
        game, pc, power = yield from get_player()
        pawn = pc.get_controlled_pawn()
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        mpc = u.load_asset(MPC)
        read = power.get_editor_property
        normal = u.Vector(*SPEC["normal"])
        centre = u.Vector(*SPEC["pick"]["centre"]["unreal"])
        pick = read("Pick")
        cabinet = read("Cabinet")
        fuse = read("Fuse")
        light_id = next(row["id"] for row in MEASUREMENTS["lights"] if row["kind"] == "room"
                        and row["room"] == "Hall" and row["level"] == 0)
        hall, = u.GameplayStatics.get_all_actors_with_tag(game, "lamp:" + light_id)
        hall_light = hall.get_component_by_class(u.PointLightComponent)
        now = lambda: u.GameplayStatics.get_time_seconds(game)
        deadline = time.monotonic() + 320
        # run-tests.ps1 defaults to -nosound. Always check the assets, but only
        # route and record them when the editor starts with the mixer (#2932).
        record_audio = "-nosound" not in u.SystemLibrary.get_command_line().lower().split()
        result["recordingEnabled"] = record_audio
        if record_audio:
            mixer = u.AudioMixerLibrary
            submix = u.new_object(u.SoundSubmix)
            submix.set_editor_property("auto_disable", False)
        for effect in ("Buzz", "Bang", "Restore", "Tinker"):
            sound = u.load_asset("/Game/Lunden/Generated/Interaction/PowerAudio/SW_LundenPower" + effect)
            assert sound and sound.get_editor_property("attenuation_settings")
            assert sound.get_editor_property("sound_class_object").get_name() == "SC_LundenEffects"
            if record_audio:
                sound.set_editor_property("sound_submix_object", submix)
        if record_audio:
            u.SystemLibrary.execute_console_command(game, "au.DisableAppVolume 1")
        result["audio"] = ["Buzz", "Bang", "Restore", "Tinker"]

        def wait(seconds):
            stop = now() + seconds
            while now() < stop:
                if time.monotonic() > deadline:
                    raise RuntimeError("Power test timed out")
                yield

        def key(name, down):
            command = "Input." + ("+key " if down else "-key ") + name + (" 1" if down else "")
            u.SystemLibrary.execute_console_command(game, command, pc)

        def press(name="E"):
            key(name, True)
            yield
            key(name, False)
            yield

        def aim(turn=0):
            eyes = camera.get_camera_location()
            direction = centre - eyes
            yaw = math.degrees(math.atan2(direction.y, direction.x)) + turn
            pitch = math.degrees(math.atan2(direction.z, math.hypot(direction.x, direction.y)))
            pc.set_control_rotation(u.Rotator(pitch=pitch, yaw=yaw, roll=0))
            yield from wait(0.1)

        def stair_capture(name):
            # #2431's known view through Hus L's entrance glass. Return to the apartment before the next input.
            old_location, old_rotation = pawn.get_actor_location(), pc.get_control_rotation()
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(-1440, 1200, half + 4), False, True)
            pawn.character_movement.stop_movement_immediately()
            pc.set_control_rotation(u.Rotator(pitch=2, yaw=-120, roll=0))
            yield from wait(0.6)
            camera_capture(game, camera, name)
            pawn.set_actor_location(old_location, False, True)
            pawn.character_movement.stop_movement_immediately()
            pc.set_control_rotation(old_rotation)
            yield from wait(0.3)

        def state(label):
            row = {"phase": read("Phase"), "supply": u.MaterialLibrary.get_scalar_parameter_value(game, mpc, "PowerAvailable"),
                   "elapsed": read("Elapsed"), "progress": read("Progress"), "holding": read("Holding"),
                   "cabinetOpen": cabinet.get_editor_property("TargetOpen"), "pickEnabled": pick.get_actor_enable_collision(),
                   "ledHidden": read("Leds").get_editor_property("hidden"),
                   "flash": read("Flash"), "sparkHidden": read("Spark").get_editor_property("hidden"),
                   "lampCandela": hall_light.intensity, "lampVisible": hall_light.is_visible(),
                   "lampSupply": hall.get_editor_property("Supply"), "lampOn": hall.get_editor_property("IsOn")}
            # #2819: the backing must disappear with the prompt and never get in the way of the use trace.
            feedback, plate = read("Feedback"), read("FeedbackPlate")
            hidden = not (row["cabinetOpen"] and row["phase"] == OFF)
            row["repairHidden"] = feedback.get_editor_property("hidden")
            row["plateHidden"] = plate.get_editor_property("hidden")
            assert row["repairHidden"] == row["plateHidden"] == hidden, row
            assert not plate.get_actor_enable_collision()
            if not hidden:
                text = feedback.get_component_by_class(u.TextRenderComponent)
                bounds, scale = text.get_text_local_size(), plate.get_actor_scale3d()
                row["repairSize"] = text.get_editor_property("world_size")
                assert row["repairSize"] > 3.5, row
                assert 0 < bounds.y < scale.y * 100 and 0 < bounds.z < scale.z * 100, (bounds, scale)
            result[label] = row
            u.log("LUNDEN_POWER " + label + " " + json.dumps(row))
            return row

        def buzz_and_cut(capture_spark):
            if capture_spark and record_audio:
                mixer.start_recording_output(game, 4.0, submix)
            yield from press()
            assert read("Phase") == BUZZ, state("startFailure")
            samples = set()
            while read("Phase") == BUZZ:
                samples.add(round(u.MaterialLibrary.get_scalar_parameter_value(game, mpc, "PowerAvailable"), 5))
                if time.monotonic() > deadline:
                    raise RuntimeError("Fuse did not cut the power")
                yield
            if capture_spark:
                spark = state("bang")
                assert spark["flash"] > 0.65 and not spark["sparkHidden"]
                camera_capture(game, camera, "unreal-spark")
            assert any(0 < x < 0.25 for x in samples) and 1 in samples, samples
            assert SPEC["buzz"] <= read("Elapsed") <= SPEC["buzz"] + 0.15, state("buzzTimingFailure")
            assert math.dist(pick.get_actor_location().to_tuple(), centre.to_tuple()) < 0.1, "Breaker pick box moved on use"
            result["flicker"] = sorted(samples)
            yield from wait(SPEC["spark"]["time"] + 0.2)
            if capture_spark and record_audio:
                mixer.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE,
                                            "unreal-buzz-and-bang", str(OUT), submix)

        yield from wait(1.2)
        hall.call_method("TurnOn")
        ground = centre + normal * 95
        ground.z = pawn.capsule_component.get_scaled_capsule_half_height() + 4
        pawn.set_actor_location(ground, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(0.55)
        yield from aim()
        initial = state("initial")
        assert initial["phase"] == ON and initial["supply"] == 1 and not initial["pickEnabled"], initial
        assert initial["lampOn"] and initial["lampCandela"] > 0, initial
        yield from press()
        yield from wait(0.7)
        opened = state("opened")
        assert opened["phase"] == ON and opened["cabinetOpen"] and opened["pickEnabled"], opened
        assert fuse.get_editor_property("ChangeCount") == 0
        camera_capture(game, camera, "unreal-powered")
        yield from stair_capture("unreal-stair-powered")
        yield from buzz_and_cut(True)
        outage = state("outage")
        assert outage["supply"] == 0 and outage["lampCandela"] == 0 and outage["lampOn"], outage
        assert outage["ledHidden"] and outage["flash"] == 0 and outage["sparkHidden"], outage
        camera_capture(game, camera, "unreal-outage")
        yield from stair_capture("unreal-stair-outage")

        before = fuse.get_editor_property("ChangeCount")
        key("E", True)
        yield from wait(3)
        assert fuse.get_editor_property("ChangeCount") >= before + 1, "Held E did not reach the breakers"
        first = state("partial")
        assert first["holding"] and 2.8 <= first["progress"] < 3.15, first
        yield from aim(90)
        away = state("away")
        yield from wait(0.8)
        assert read("Progress") == away["progress"] and away["holding"], away
        key("E", False)
        yield from aim()
        yield from wait(0.85)
        released = state("released")
        assert released["progress"] == away["progress"] and not released["holding"], released

        key("LeftMouseButton", True)
        yield from wait(1.0)
        resumed = state("resumed")
        assert resumed["progress"] > released["progress"] + 0.7, resumed
        camera_capture(game, camera, "unreal-repairing")
        while read("Phase") == OFF and read("Progress") < SPEC["repair"] - 0.15:
            if time.monotonic() > deadline:
                raise RuntimeError("Repair stalled")
            yield
        almost = state("almost")
        assert almost["phase"] == OFF and almost["supply"] == 0, almost
        if record_audio:
            mixer.start_recording_output(game, 0.65, submix)
        while read("Phase") == OFF:
            if time.monotonic() > deadline:
                raise RuntimeError("Repair did not restore the power")
            yield
        yield from wait(0.35)  # continuing to hold cannot trip it again
        if record_audio:
            mixer.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, "unreal-restore", str(OUT), submix)
        key("LeftMouseButton", False)
        yield from wait(0.5)
        repaired = state("repaired")
        assert repaired["phase"] == ON and repaired["supply"] == 1 and repaired["progress"] == 0, repaired
        assert not repaired["ledHidden"] and abs(repaired["lampCandela"] - initial["lampCandela"]) < 0.01, repaired
        camera_capture(game, camera, "unreal-repaired")

        yield from buzz_and_cut(False)
        assert state("beforeReload")["phase"] == OFF
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield
        open_map()
        levels.editor_request_begin_play()
        game, pc, power = yield from get_player()
        for _ in range(5):
            yield
        reload = {"phase": power.get_editor_property("Phase"), "progress": power.get_editor_property("Progress"),
                  "supply": u.MaterialLibrary.get_scalar_parameter_value(game, mpc, "PowerAvailable")}
        result["reload"] = reload
        assert reload == {"phase": ON, "progress": 0, "supply": 1}, reload
        u.log("LUNDEN_POWER_GAME_OK")
    finally:
        (OUT / "unreal-power.json").write_text(json.dumps(result, indent=2) + "\n")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(save_slot, editor)
