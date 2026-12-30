"""#2790: record the actual lift voices inside Hus L in the silent PIE mixer.

Copy to Content/Python and run run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_lift_room.
Compare Saved/LiftRoom2790 with lift-room-browser.cjs and lift-room-compare.py.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/LiftRoom2790"
OUT.mkdir(parents=True, exist_ok=True)
AUDIO = u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if "-nosound" in u.SystemLibrary.get_command_line().lower() or u.SystemLibrary.get_console_variable_float_value(
        "au.LinearGainScalarForFinalOutut") != 0:
    raise RuntimeError("Run with -WithSound (the silent mixer)")
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden first")
saves = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(300)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    deadline = time.monotonic() + 280
    volumes = {}
    motor = settings = None

    def check_time():
        if time.monotonic() > deadline:
            raise TimeoutError("Recording the lift")

    def wait(seconds, world=False):
        # Wait for the game during startup and positioning. The audio device then runs on real time.
        clock = (lambda: u.GameplayStatics.get_time_seconds(game)) if world else time.monotonic
        end = clock() + seconds
        while clock() < end:
            check_time()
            yield

    try:
        pawn = None
        while not pawn:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            check_time()
            yield
        audio = pawn.get_component_by_class(AUDIO)
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        never = u.PropertyAccessChangeNotifyMode.NEVER
        for name in ("StepsOn", "UseSky"):
            audio.set_editor_property(name, False, never)
        yield from wait(2, world=True)
        for name in ("WindAudio", "BedAudio"):
            loop = audio.get_editor_property(name)
            if loop:
                loop.stop()
        lift, = u.GameplayStatics.get_all_actors_with_tag(game, "lift-control:l")
        here = lift.get_actor_location()
        z = lift.get_editor_property("Height")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(here.x, here.y, z + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(.6, world=True)
        door = lift.get_editor_property("DoorSpot")
        at = u.Vector(door.x, door.y, z + 110)
        pawn.get_controller().set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), at))
        yield from wait(1.5, world=True)
        zone = str(audio.get_editor_property("ReverbZone"))
        eye = camera.get_camera_location()
        result = {"listenerCm": eye.to_tuple(), "yaw": camera.get_camera_rotation().yaw, "zone": zone,
                  "sourceCm": at.to_tuple(), "floorCm": z}
        u.log("LUNDEN_LIFT_ROOM " + json.dumps(result))
        assert zone == "concrete" and abs(eye.x - here.x) < 30 and abs(eye.y - here.y) < 30 and 110 < eye.z - z < 200
        button = u.Vector(-1751.5, 1023, z + 107.5)  # lift_l_car_0, relative to the starting stop
        result["buttonCm"] = button.to_tuple()
        mixer = u.AudioMixerLibrary
        # Run the old engine-default send on the same output device and voices.
        motor = lift.get_editor_property("HumSound").get_editor_property("attenuation_settings")
        settings = motor.get_editor_property("attenuation").copy()
        baseline = u.SoundAttenuationSettings()
        for key in ("distance_algorithm", "attenuation_shape_extents", "falloff_distance"):
            baseline.set_editor_property(key, settings.get_editor_property(key))
        for mode in ("baseline", "room", "dry"):
            motor.set_editor_property("attenuation", baseline if mode == "baseline" else settings, never)
            if mode == "dry":
                u.GameplayStatics.deactivate_reverb_effect(game, "LundenRoom")
            # Let the mixer finish fading the previous reverb before the first short click.
            yield from wait(4)
            for name, length in (("ClickSound", .04), ("DoorSound", 1.46), ("ChimeUp", .92), ("drive", 1.5)):
                drive = name == "drive"
                if mode == "baseline" and not drive:
                    continue
                sounds = [lift.get_editor_property(k) for k in (("HumSound", "WhirrSound") if drive else (name,))]
                for sound in sounds:
                    # Raise both takes equally above the 16-bit export floor. Never saved.
                    original = volumes.setdefault(sound, sound.get_editor_property("volume"))
                    sound.set_editor_property("volume", original * (16 if drive else 4), never)
                mixer.start_recording_output(game, length + 4)
                yield from wait(.5)
                if drive:
                    voices = [u.GameplayStatics.spawn_sound_attached(s, lift.root_component, location=u.Vector(0, 0, 100))
                              for s in sounds]
                    for voice in voices:
                        voice.fade_in(.6, 1)
                    yield from wait(1)
                    for voice in voices:
                        voice.fade_out(.5, 0)
                    yield from wait(.5)
                else:
                    audio.call_method("PlayRoomSound", (sounds[0], button if name == "ClickSound" else at))
                    yield from wait(length)
                yield from wait(2.5)
                mixer.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, f"{mode}_{name}", str(OUT))
                yield from wait(.3)
        (OUT / "render.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_LIFT_ROOM_OK")
    finally:
        if settings is not None:
            motor.set_editor_property("attenuation", settings, u.PropertyAccessChangeNotifyMode.NEVER)
        for sound, volume in volumes.items():
            sound.set_editor_property("volume", volume, u.PropertyAccessChangeNotifyMode.NEVER)
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, editor)
