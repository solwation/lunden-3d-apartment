"""#2340. Enter the ordinary drawing mode, drag a crayon, and record only the crayon through the silent mixer."""
from array import array
import json
from pathlib import Path
import sys
import time
import wave

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

OUT = PROJECT / "Saved" / "LundenCrayonTest"
DESK = u.Vector(193, 85.5, 401.2)
VIEWER = "/Game/Lunden/Drawings/BPC_LundenDrawings.BPC_LundenDrawings_C"


def until(check, label):
    end = time.monotonic() + 40
    while time.monotonic() < end:
        value = check()
        if value:
            return value
        yield
    raise RuntimeError(label)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    level = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    assert level
    sky, = u.GameplayStatics.get_all_actors_with_tag(level, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0})
    OUT.mkdir(exist_ok=True, parents=True)
    isolation = save_isolation.isolate()
    original = []
    try:
        levels.editor_request_begin_play()
        world = yield from until(editor.get_game_world, "no game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), "no player")
        pc = pawn.get_controller()
        viewer = pc.get_component_by_class(u.load_class(None, VIEWER))
        assert viewer and not viewer.get_editor_property("BridgePath")
        now = lambda: u.GameplayStatics.get_time_seconds(world)

        def wait(seconds):
            end = now() + seconds
            yield from until(lambda: now() >= end, "game clock stopped")

        # PIE registers asset submixes on its own mixer. The turbo bus is otherwise silent while drawing at the desk.
        submix = u.load_asset("/Game/Lunden/Generated/Turbo/SM_LundenTurbo")
        assert submix
        sounds = viewer.get_editor_property("CrayonSounds")
        assert len(set(s.get_name() for s in sounds)) == 5
        for sound in sounds:
            assert abs(sound.get_editor_property("duration") - .12) < .001
            assert sound.get_editor_property("sound_class_object").get_name() == "SC_LundenEffects"
            assert sound.get_editor_property("attenuation_settings") == viewer.get_editor_property("PaperAttenuation")
            original.append((sound, sound.get_editor_property("sound_submix_object")))
            sound.set_editor_property("sound_submix_object", submix)
        for setting in ("au.NeverDisableSubmixes 1", "au.DisableAppVolume 1"):
            u.SystemLibrary.execute_console_command(world, setting, pc)
        assert u.SystemLibrary.get_console_variable_float_value("au.LinearGainScalarForFinalOutut") == 0
        pawn.set_actor_location(u.Vector(150, 200, 425), False, True)
        yield from wait(.4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), DESK))
        yield from wait(.3)
        u.SystemLibrary.execute_console_command(world, "Input.+key E 1", pc)
        try:
            yield from until(lambda: viewer.get_editor_property("Drawing"), "E did not open the desk")
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key E", pc)
        yield from wait(.7)
        panel = viewer.get_editor_property("DrawPanel")
        assert panel and panel.is_in_viewport()

        def move(x, y):
            where = u.Vector(DESK.x - 21 + x / 20, DESK.y - 14.85 + y / 20, DESK.z)
            screen = pc.project_world_location_to_screen(where, False)
            point = screen[1] if isinstance(screen, tuple) else screen
            pc.set_mouse_location(round(point.x), round(point.y))
            def at():
                hit, p = viewer.call_method("PixelAt")
                return hit and abs(p.x-x) < 3 and abs(p.y-y) < 3
            yield from until(at, f"mouse did not arrive at canvas {x}, {y}")
            yield

        def record(name, actions):
            wav = OUT / (name + ".wav")
            wav.unlink(missing_ok=True)
            u.AudioMixerLibrary.start_recording_output(world, 2, submix)
            yield from wait(.2)
            yield from actions
            yield from wait(.35)
            u.AudioMixerLibrary.stop_recording_output(world, u.AudioRecordingExportType.WAV_FILE, name, str(OUT), submix)
            yield from until(lambda: wav.exists() and wav.stat().st_size > 44, "no mixer recording")
            with wave.open(str(wav)) as stream:
                assert stream.getsampwidth() == 2
                return max(abs(v) for v in array("h", stream.readframes(stream.getnframes())))

        yield from move(350, 240)
        def dot():
            panel.set_editor_property("MouseDown", True)
            yield from wait(.25)
            assert viewer.get_editor_property("Down") and viewer.get_editor_property("HasLast")
        quiet = yield from record("dot", dot())
        slow = yield from record("short-stroke", move(356, 240))
        fast = yield from record("long-stroke", move(510, 390))
        panel.set_editor_property("MouseDown", False)
        assert quiet == 0 and fast > slow > 0, f"Unexpected mixer peaks {quiet}, {slow}, {fast}"
        result = {"dotPeak": quiet, "shortStrokePeak": slow, "longStrokePeak": fast}
        (OUT / "peaks.json").write_text(json.dumps(result, indent=2) + "\n")
        target = OUT / "crayon.png"
        target.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(world, f'shot showui filename="{target.as_posix()}" -nosuffix', pc)
        yield from until(target.exists, "no desk screenshot")
        viewport_capture.verify(target, None)
        u.log("LUNDEN_CRAYON_OK " + json.dumps(result))
    finally:
        for sound, submix in original:
            sound.set_editor_property("sound_submix_object", submix)
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
