"""#2839: a cupboard's sound beside the player and through a closed door, recorded from the running game.

Plays the laundry cupboard's opening sound through BPC_LundenAudio.PlayRoomSound (what its E does, test_room_sound.py)
from the laundry and from the hall with the door shut, plus the near take without the room effect, and writes the takes
and render-params.json to Saved/room-sound for room-sound-render-browser.cjs; peer-occlusion-compare.py measures both.
Copy to Content/Python and run run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_room_sound_render.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

GAIN_CVAR = "au.LinearGainScalarForFinalOutut"
OUT = PROJECT / "Saved/room-sound"
WEB = json.loads((TOOLS / "room-sound.json").read_text(encoding="utf-8"))
SOURCE = next(s for s in WEB["sources"] if s["id"] == "int_skapet_l0_x57_z343")
AUDIO = u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C")
CASES = {"near": ("0:Tvätt", ""), "door": ("0:Hall", "door"), "near_tail": ("0:Tvätt", ""), "near_dry": ("0:Tvätt", "")}  # dry last: it turns the room effect off
TAIL_BOOST = 64.0  # the near_tail takes only: the export is 16-bit and the tail lies far under a -63 dB sound; ratios only
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if "-nosound" in u.SystemLibrary.get_command_line().lower() or u.SystemLibrary.get_console_variable_float_value(GAIN_CVAR) != 0:
    raise RuntimeError("Run with -WithSound (the silent mixer)")
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden first")
sound = u.load_asset("/Game/Lunden/Generated/Interaction/StorageAudio/SW_LundenCupboardOpen")
volume = sound.get_editor_property("volume")
saves = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(300)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    until = time.monotonic() + 280
    try:
        pawn = None
        while not pawn:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if time.monotonic() > until:
                raise RuntimeError("No player")
            yield
        audio, pc = pawn.get_component_by_class(AUDIO), pawn.get_controller()
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        for name in ("StepsOn", "UseSky"):
            audio.set_editor_property(name, False, u.PropertyAccessChangeNotifyMode.NEVER)

        def wait(seconds):
            end = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < end:
                if time.monotonic() > until:
                    raise RuntimeError("The room sound render timed out")
                yield

        OUT.mkdir(parents=True, exist_ok=True)
        yield from wait(1.5)
        for name in ("WindAudio", "BedAudio"):
            loop = audio.get_editor_property(name)
            if loop:
                loop.stop()
        at = u.Vector(100 * SOURCE["at"][0], 100 * SOURCE["at"][2], 100 * SOURCE["at"][1])
        rows = {}
        for case, (room, want) in CASES.items():
            column = WEB["sources"].index(SOURCE)  # (the hall has two labels; only one hears it through the door)
            listener = next(x for x, row in zip(WEB["listeners"], WEB["closed"]) if x["room"] == room and row[column] == want)["at"]
            pawn.set_actor_location(u.Vector(100 * listener[0], 100 * listener[2], half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from wait(.6)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), at))
            yield from wait(1.2)
            zone = str(audio.get_editor_property("ReverbZone"))
            if case.endswith("_dry"):
                u.GameplayStatics.deactivate_reverb_effect(game, "LundenRoom")
                yield from wait(.6)
                zone = "open"
            boost = TAIL_BOOST if case.endswith("_tail") else 1.0
            sound.set_editor_property("volume", volume * boost, u.PropertyAccessChangeNotifyMode.NEVER)  # (never saved)
            for n in range(1, 4):
                u.AudioMixerLibrary.start_recording_output(game, 1.4)
                audio.call_method("PlayRoomSound", (sound, at))
                yield from wait(1.4)
                u.AudioMixerLibrary.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, f"{case}_{n}", str(OUT))
                yield from wait(.25)
            parts = str(audio.get_editor_property("LastRoomSoundParts"))
            rows[case] = {"listenerCm": camera.get_camera_location().to_tuple(), "sourceCm": at.to_tuple(),
                          "yaw": camera.get_camera_rotation().yaw, "zone": zone, "parts": parts,
                          "boost": TAIL_BOOST if boost != 1 else None}
            assert parts == want, (case, parts)
        (OUT / "render-params.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_ROOM_SOUND_RENDER_OK " + json.dumps({k: (v["zone"], v["parts"]) for k, v in rows.items()}))
    finally:
        sound.set_editor_property("volume", volume, u.PropertyAccessChangeNotifyMode.NEVER)
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, editor)
