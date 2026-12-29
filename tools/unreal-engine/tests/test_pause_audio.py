"""#3408: run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_pause_audio.

Test the pause button's hit area and record the silent mixer's output before, during and after mute.
Like test_audio_render, refuse to play unless the output to the speakers is zero.
"""
from array import array
import json
from pathlib import Path
import sys
import time
import wave

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

GAIN = "au.LinearGainScalarForFinalOutut"
if u.SystemLibrary.get_console_variable_float_value(GAIN) != 0:
    raise RuntimeError("Run with -WithSound for the silent mixer")
OUT = PROJECT / "Saved/Pause3408"
OUT.mkdir(parents=True, exist_ok=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
mode = json.loads((TOOLS / "world-levels.json").read_text(encoding="utf-8"))["gameMode"]
world.get_world_settings().set_editor_property("default_game_mode", u.load_class(None, mode))
ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -50))
ground.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
ground.set_actor_scale3d(u.Vector(40, 40, 1))
actors.spawn_actor_from_class(u.PlayerStart, u.Vector(0, 0, 100))
u.SystemLibrary.execute_console_command(world, "LevelEditor.ToggleImmersive")
saved = save_isolation.isolate()
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    deadline = time.monotonic() + 60

    def wait(t):
        end = time.monotonic() + t
        while time.monotonic() < end:
            assert time.monotonic() < deadline
            yield

    def click(button):
        button.get_editor_property("on_clicked").broadcast()

    try:
        pawn = None
        while not pawn:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield from wait(0.1)
        yield from wait(0.7)
        assert u.SystemLibrary.get_console_variable_float_value(GAIN) == 0
        pc = pawn.get_controller()
        ui = next(c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C")
        menu = ui.get_editor_property("Menu")
        hud = ui.get_editor_property("Hud")
        pause = hud.get_editor_property("BtnPause")
        menu.call_method("Open", (True,))
        yield from wait(0.2)
        click(menu.get_editor_property("BtnPlay"))
        yield from wait(0.5)
        audio = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C"))
        sound = audio.get_editor_property("StepSounds")[0]
        lib = u.AudioMixerLibrary
        peaks = {}
        for name in ("before", "muted", "after"):
            if name != "before":
                pc.set_editor_property("show_mouse_cursor", True)
                click(pause)
                click(menu.get_editor_property("BtnSettings"))
                click(menu.get_editor_property("BtnMute"))
                menu.call_method("Close")
                yield from wait(0.7)
            path = OUT / (name + ".wav")
            path.unlink(missing_ok=True)
            lib.start_recording_output(game, 1.5)
            u.GameplayStatics.play_sound2d(game, sound, 1.0)
            yield from wait(0.8)
            lib.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
            yield from wait(0.5)
            with wave.open(str(path), "rb") as wav:
                assert wav.getsampwidth() == 2 and wav.getnframes() > 10000
                peaks[name] = max(map(abs, array("h", wav.readframes(wav.getnframes()))))
        u.log("LUNDEN_PAUSE_PEAKS " + json.dumps(peaks))
        assert min(peaks["before"], peaks["after"]) > 100 and peaks["muted"] <= 1, peaks
        pc.set_editor_property("show_mouse_cursor", True)
        # In a hidden editor a blank map can have no cached Slate geometry. Resolve the canvas
        # slots in local coordinates relative to the upper-right anchor, as on the HUD.
        def rect(widget):
            slot = widget.get_editor_property("slot")
            anchors = slot.get_anchors()
            for point in (anchors.minimum, anchors.maximum):
                assert point.x == 1 and point.y == 0
            pos, size, align = slot.get_position(), slot.get_size(), slot.get_alignment()
            return (pos.x - align.x * size.x, pos.y - align.y * size.y, size.x, size.y)

        assert pause.get_visibility() == u.SlateVisibility.VISIBLE and pause.get_is_enabled()
        assert pause.get_content().get_visibility() == u.SlateVisibility.HIT_TEST_INVISIBLE
        assert pause.get_parent().get_visibility() == u.SlateVisibility.SELF_HIT_TEST_INVISIBLE
        button = rect(pause)
        compass = rect(hud.get_editor_property("Rose").get_parent())
        assert button[2:] == (44, 44) and button[0] + button[2] < compass[0], (button, compass)
        assert button[1] + button[3] / 2 == compass[1] + compass[3] / 2
        u.log(f"LUNDEN_PAUSE_HIT_OK button={button} compass={compass}")
        u.log("LUNDEN_PAUSE_AUDIO_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
