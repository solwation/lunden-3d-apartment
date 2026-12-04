"""#2335. Exercise the native receiver, the walking step, and the composed flat's actual doorway.

Run as Editor.Python.Lunden.test_peer_audio with -nosound for state checks, or with
test_audio_render.py's silent offscreen mixer flags to also capture stereo WAVs.
The receiver gets local fixture packets. No launcher, room or second client is contacted.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

GAIN_CVAR = "au.LinearGainScalarForFinalOutut"
SILENT = "-nosound" in u.SystemLibrary.get_command_line().lower().split()


def guard_audio_endpoint():
    if not SILENT and u.SystemLibrary.get_console_variable_float_value(GAIN_CVAR) != 0.0:
        raise RuntimeError(f"Refusing audio playback unless the device output has {GAIN_CVAR}=0")


guard_audio_endpoint()
A = json.loads((TOOLS / "audio-params.json").read_text(encoding="utf-8"))["peerSteps"]
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
AUDIO = u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C")
STEP = u.load_class(None, "/Game/Lunden/Player/BPC_LundenStepSurface.BPC_LundenStepSurface_C")
RECEIVER = u.load_class(None, "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C")
DOOR = next(d for d in M["doors"] if d["id"] == "door_l0_x85_z305")
ROAD = next(c["unreal"] for c in M["spawn"]["surface"]["control"] if c["road"])
OUT = PROJECT / "Saved/peer-audio"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden before testing remote audio")
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def put(obj, name, value):
    obj.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


@u.AutomationScheduler.add_latent_command
def test_peer_audio():
    try:
        until = time.monotonic() + 180
        while time.monotonic() < until:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                doors = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + DOOR["id"])
                if len(doors) == 1:
                    break
            yield
        else:
            raise RuntimeError("Composed PIE did not yield a player and L1007's interior door")
        guard_audio_endpoint()
        component, receiver = pawn.get_component_by_class(AUDIO), pawn.get_component_by_class(RECEIVER)
        assert component and receiver
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        controller = pawn.get_controller()
        movement = pawn.get_component_by_class(u.CharacterMovementComponent)
        movement.disable_movement()
        put(component, "StepsOn", False)
        put(component, "UseSky", False)
        for name in ("WindAudio", "BedAudio"):
            loop = component.get_editor_property(name)
            if not SILENT:
                assert loop, name
                loop.stop()

        def wait(seconds):
            guard_audio_endpoint()
            end = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < end:
                if time.monotonic() > until:
                    raise RuntimeError("Peer audio test timed out")
                yield

        def stand(location, yaw):
            pawn.set_actor_location(u.Vector(location.x, location.y, location.z + 100), False, True)
            controller.set_control_rotation(u.Rotator(yaw=yaw))
            yield from wait(0.65)

        def send(key=None, feet=None, crouch=False, pose=0, away=False):
            header = "1\ttest-listener"
            row = (key, "", "", *feet.to_tuple(), 0, 0, int(crouch), int(away), pose, 0) if key else None
            receiver.call_method("ApplyPeers", (header + ("\n" + "\t".join(map(str, row)) if row else ""),))

        def count():
            return component.get_editor_property("PeerStepCount")

        def hear(feet):
            before = count()
            voice = component.call_method("PlayPeerStep", (feet,))
            eye = camera.get_camera_location()
            assert count() == before + 1, (feet, eye)
            if not SILENT:
                origin = component.call_method("PeerStepOrigin", (feet + u.Vector(0, 0, 5), eye, camera.get_camera_rotation()))
                assert voice and (voice.get_world_location() - origin).length() < 0.001, (voice, origin)

        def blocked(feet):
            hit = u.SystemLibrary.line_trace_single(game, camera.get_camera_location(), feet + u.Vector(0, 0, 5),
                                                     u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                                     u.DrawDebugTrace.NONE, True)
            return bool(hit)

        def record(case, feet, takes=3):
            assert not SILENT
            for take in range(1, takes + 1):
                name = f"{case}_{take}"
                u.AudioMixerLibrary.start_recording_output(game, 1.0)
                hear(feet)
                yield from wait(0.75)
                u.AudioMixerLibrary.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
                yield from wait(0.2)

        for source, expected_x in ((u.Vector(0, -185, 0), 0.185),
                                   (u.Vector(0, 185, 0), 0), (u.Vector(12, -185, 0), 12)):
            origin = component.call_method("PeerStepOrigin", (source, u.Vector(), u.Rotator()))
            assert (origin - u.Vector(expected_x, source.y, source.z)).length() < 0.001, (source, origin)

        for metres, expected in A["cases"]:
            actual = component.call_method("PeerStepGain", (metres * 100,))
            assert math.isclose(actual, expected, abs_tol=0.000002), (metres, actual, expected)
        for _ in range(A["voices"]):
            assert component.call_method("TakePeerStepVoice", (0.0,))
        assert not component.call_method("TakePeerStepVoice", (0.0,))
        assert component.call_method("TakePeerStepVoice", (A["duration"] + 0.001,))

        # Test the normal receiver -> displayed movement -> step path, including a bounced self row.
        road = u.Vector(*ROAD)
        yield from stand(road, 0)
        start = road + u.Vector(0, -250, 0)
        before = count()
        for key in ("test-listener", "remote-fixture"):
            send(key, start)
            yield from wait(0.30)
            assert count() == before
        # The two positions are 105 cm apart over the receiver's 200 ms interpolation.
        send("remote-fixture", start + u.Vector(105, 0, 0))
        yield from wait(0.30)
        assert count() == before + 1, (before, count())
        last = component.get_editor_property("LastPeerStepLocation")
        assert 94 < last.x - start.x < 106 and abs(last.y - start.y) < 0.1 and abs(last.z - start.z - 5) < 0.1, last
        for offset, state in ((210, {"crouch": True}), (315, {"pose": 1}), (420, {"away": True}), (2400, {})):
            send("remote-fixture", start + u.Vector(offset, 0, 0), **state)
            yield from wait(0.30)
            assert count() == before + 1, (offset, state, count())
        send()
        yield from wait(0.55)
        assert not component.get_editor_property("PeerStepFeet")

        # Three ordinary walking snapshots cover a 62 cm stride despite idle frames between them.
        before = count()
        send("walking-fixture", start)
        yield from wait(0.30)
        for offset in (25, 50, 75):
            send("walking-fixture", start + u.Vector(offset, 0, 0))
            yield from wait(0.30)
            assert count() == before + (offset == 75), (offset, before, count())
        send("walking-fixture", start + u.Vector(100, 0, 0))
        yield from wait(0.75)
        send("walking-fixture", start + u.Vector(145, 0, 0))
        yield from wait(0.30)
        assert count() == before + 1, "an earlier unfinished stride survived a long stop"
        send()
        yield from wait(0.35)

        cases = {}

        def parameters(feet):
            at = feet + u.Vector(0, 0, 5)
            eye = camera.get_camera_location()
            values = pawn.get_component_by_class(STEP).call_method("StepInfo", (feet,))
            profile = component.call_method("PickStep", tuple(values[:4]))
            return {"distanceCm": (at - eye).length(), "listenerCm": eye.to_tuple(), "sourceCm": at.to_tuple(),
                    "yaw": camera.get_camera_rotation().yaw, "profile": str(profile),
                    "zone": str(component.get_editor_property("ReverbZone"))}

        if not SILENT:
            OUT.mkdir(parents=True, exist_ok=True)
            feet = road + u.Vector(0, -185, 0)
            for name, dx, dy in (("near_left", 0, 0), ("near_right", 0, -370), ("far_left", 0, 680),
                                  ("near_front_left", -35, 0)):
                # The exact cross-axis fixtures guard against UE's zero-forward left/right ambiguity.
                yield from stand(road + u.Vector(dx, dy, 0), 0)
                assert not blocked(feet), name
                cases[name] = parameters(feet)
                yield from record(name, feet)

        # The real geometry should block only when this swinging leaf is closed.
        radians = math.radians(DOOR["closed"]["unrealYaw"])
        along = u.Vector(math.cos(radians), math.sin(radians), 0)
        normal = u.Vector(-along.y, along.x, 0)
        centre = u.Vector(*DOOR["hinge"]["unreal"]) + along * (DOOR["width"] * 50)
        listener, source = centre + normal * 105, centre - normal * 105
        yield from stand(listener, -90)
        door = doors[0]
        for opened in (False, True):
            door.call_method("OpenDoor" if opened else "CloseDoor")
            yield from wait(DOOR["seconds"] + 0.4)
            assert door.get_editor_property("TargetOpen") == opened
            assert blocked(source) != opened, "The leaf is not the only geometry in this sightline"
            if not SILENT:
                name = "door_open" if opened else "door_closed"
                cases[name] = {**parameters(source), "door": DOOR["id"]}
                yield from record(name, source)
        if not SILENT:
            assert cases["door_open"]["zone"] in ("soft", "bright")
            u.GameplayStatics.deactivate_reverb_effect(game, "LundenRoom")
            yield from wait(0.8)
            cases["door_open_dry"] = {**cases["door_open"], "zone": "open"}
            yield from record("door_open_dry", source)
            (OUT / "render-params.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
        u.log(f"LUNDEN_PEER_AUDIO_TEST_OK real receiver, walk gating, {A['voices']} voices, movable leaf, silent mixer={not SILENT}")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
