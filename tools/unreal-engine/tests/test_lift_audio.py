"""#2598: the lifts' sounds in Play In Editor on L_Lunden, with a live but silent mixer.

For Hus L, A and C: the player stands in the car at the bottom stop and presses the top stop's car button (the
interactable's ToggleDoor, as the player's E). The lift's log (Heard/HeardAt/HeardTime) must then hold, in this order:
a click at the pressed button, a quiet up-tick at each stop passed, the up-chime at the top, and the doors' slide at the
top landing's doorway; the hum and whirr voices exist only while the car drives, and every frame's HumHz/WhirrGain is
recorded with the car's V for the comparison with the web's move() (tests/lift-audio-compare.py). Then the doors close
(a slide), a press on the bottom stop rides down (down-ticks, the down-chime), and a power cut half-way up stops the hum
at once and lowers the car without a tick or chime but with the doors' slide when they open. #2789: on every ride up the
player must stay on the car's floor (feet within RIDE_TOLERANCE of it), past the ground floor where the ground's collision
once closed Hus L's and C's shafts.

Hus A's ride up is recorded from the main submix (ride_up.wav), and each one-shot is played on its own as a 2D sound
(oneshot_<name>.wav) for the waveform comparison. Like test_audio_render.py, it needs an audio device and refuses to
start unless au.LinearGainScalarForFinalOutut is 0, so nothing reaches the speakers. Run (copy to Content/Python):

    UnrealEditor-Cmd.exe <uproject> -EnablePlugins=PythonAutomationTest "-ExecCmds=Automation RunTests
    Editor.Python.Lunden.test_lift_audio; Quit" "-TestExit=Automation Test Queue Empty" -unattended -nosplash -nop4
    -RenderOffScreen -dpcvars=au.LinearGainScalarForFinalOutut=0 -ini:Engine:[Audio]:UnfocusedVolumeMultiplier=1.0
    -ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorMiscSettings]:bAllowBackgroundAudio=True

Writes Saved/LiftAudio2598/result.json and the WAVs; logs LUNDEN_LIFT_AUDIO_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

GAIN_CVAR = "au.LinearGainScalarForFinalOutut"
if u.SystemLibrary.get_console_variable_float_value(GAIN_CVAR) != 0.0:
    raise RuntimeError(f"{GAIN_CVAR} is not 0: refusing to play anything (start with -dpcvars={GAIN_CVAR}=0)")

MAP = "/Game/Lunden/Maps/L_Lunden"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
OUT = PROJECT / "Saved/LiftAudio2598"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
LIFTS = {r["house"]: r for r in M["interaction"]["lifts"]}
BUTTONS = M["interaction"]["liftButtons"]
EAR = 110.0
RIDE_TOLERANCE = 15.0  # cm the feet may part from the car's floor while it drives (#2789)
RECORD = "a"  # the ride recorded from the submix (the player rides in Hus A's car; see docs/verification/2598)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
u.AutomationScheduler.set_latent_command_timeout(900)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def one(game, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
    if len(found) != 1:
        raise RuntimeError(f"{tag}: {len(found)} actors")
    return found[0]


def vec(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "houses": {}}, []
    lib = u.AudioMixerLibrary
    try:
        deadline = time.monotonic() + 800
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        collection = u.load_asset(MPC)
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("Lift audio test timed out")
                yield

        def heard(lift, since=0):
            names = [str(n) for n in lift.get_editor_property("Heard")]
            at = lift.get_editor_property("HeardAt")
            when = lift.get_editor_property("HeardTime")
            return [{"sound": n, "at": vec(a), "t": round(t, 3)} for n, a, t in zip(names, at, when)][since:]

        def press(house, kind, stop):
            ident = next(b for b in BUTTONS if b["house"] == house and b["kind"] == kind and b["stop"] == stop)
            one(game, "interact:" + ident["id"]).call_method("ToggleDoor")
            return ident

        def ride(lift, track, until):
            """Frames until `until()`; each frame's state for the hum comparison."""
            end = now() + 40
            while not until() and now() < end:
                hum = lift.get_editor_property("Hum")
                track.append({"t": round(now(), 4), "height": lift.get_editor_property("Height"), "v": lift.get_editor_property("V"),
                              "at": lift.get_editor_property("At"), "humHz": lift.get_editor_property("HumHz"),
                              "whirr": lift.get_editor_property("WhirrGain"), "hum": bool(hum),
                              "pitch": hum.get_editor_property("pitch_multiplier") if hum else None,
                              "earToCar": round(pawn.get_actor_location().distance(lift.get_actor_location()), 1),
                              "feet": round(pawn.get_actor_location().z - half - lift.get_editor_property("Height"), 1)})
                yield

        def doorway(row, z):
            lo, hi = row["doorway"]["min"]["unreal"], row["doorway"]["max"]["unreal"]
            return [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, z + EAR]

        def near(a, b, tol=2.0):
            return all(abs(x - y) <= tol for x, y in zip(a, b))

        for house in ("l", "a", "c"):
            row = LIFTS[house]
            lift = one(game, "lift-control:" + house)
            stops = [p["unreal"][2] for p in row["stops"]]
            top = len(stops) - 1
            u.MaterialLibrary.set_scalar_parameter_value(game, collection, "PowerAvailable", 1)
            for k, v in {"At": 0, "Target": -1, "Height": stops[0]}.items():
                lift.set_editor_property(k, v)
            yield from seconds(0.5)
            here = lift.get_actor_location()
            pawn.set_actor_location(u.Vector(here.x, here.y, stops[0] + half + 4), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(1.5)
            h = result["houses"][house] = {"stops": stops, "doorMin": vec(lift.get_editor_property("DoorMin")),
                                           "doorMax": vec(lift.get_editor_property("DoorMax")),
                                           "doorSpot": vec(lift.get_editor_property("DoorSpot"))}
            mark = len(lift.get_editor_property("Heard"))
            if house == RECORD:
                lib.start_recording_output(game, 30.0)
            t0 = now()
            button = press(house, "car", top)
            track = []
            yield from ride(lift, track, lambda: lift.get_editor_property("At") == top)
            tail = []
            yield from ride(lift, tail, lambda: lift.get_editor_property("DoorOpen") >= 1)
            yield from seconds(1.0)
            if house == RECORD:
                lib.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, "ride_up", str(OUT))
                yield from seconds(0.2)
            up = heard(lift, mark)
            h["up"] = {"t0": round(t0, 3), "heard": up, "track": track + tail,
                       "humAfterArrival": bool(lift.get_editor_property("Hum"))}
            want = ["click"] + ["tick-up"] * (top - 1) + ["chime-up", "door"]
            if [e["sound"] for e in up] != want:
                problems.append(f"{house} up: {[e['sound'] for e in up]} != {want}")
            else:
                # a car button rides with the car: exported where the car starts, heard where it is now
                carried = stops[0] - stops[row["start"]]
                b = button["position"]["unreal"]
                if not near(up[0]["at"], [b[0], b[1], b[2] + carried], 1.0):
                    problems.append(f"{house}: click at {up[0]['at']}, button {button['position']['unreal']}")
                for e, k in zip(up[1:top], range(1, top)):
                    # the nearest stop changes half-way between two stops
                    if abs(e["at"][2] - EAR - (stops[k - 1] + stops[k]) / 2) > 30 or not near(e["at"][:2], doorway(row, 0)[:2]):
                        problems.append(f"{house}: tick {e} not near stop {k}")
                if not near(up[top]["at"], doorway(row, stops[top])) or not near(up[top + 1]["at"], doorway(row, stops[top])):
                    problems.append(f"{house}: chime/door {up[top:]} not at {doorway(row, stops[top])}")
            moving = [f for f in track if f["at"] < 0]
            off = max((abs(f["feet"]) for f in track), default=None)
            h["up"]["feetOffCar"] = off
            if off is None or off > RIDE_TOLERANCE:
                problems.append(f"{house}: the player left the car's floor on the ride up ({off} cm)")
            if not moving or not all(f["hum"] for f in moving[1:]):
                problems.append(f"{house}: no hum voice while driving")
            if h["up"]["humAfterArrival"]:
                problems.append(f"{house}: the hum still runs after arrival")
            # the doors close by themselves (a slide), then down to the bottom
            mark = len(lift.get_editor_property("Heard"))
            yield from seconds(row["wait"] + row["doorTime"] + 0.5)
            closed = heard(lift, mark)
            mark = len(lift.get_editor_property("Heard"))
            press(house, "car", 0)
            down_track = []
            yield from ride(lift, down_track, lambda: lift.get_editor_property("At") == 0)
            yield from seconds(0.5)
            down = heard(lift, mark)
            h["down"] = {"closing": closed, "heard": down}
            want = ["click"] + ["tick-down"] * (top - 1) + ["chime-down", "door"]
            if [e["sound"] for e in closed] != ["door"] or [e["sound"] for e in down] != want:
                problems.append(f"{house} down: {[e['sound'] for e in closed]} / {[e['sound'] for e in down]} != ['door'] / {want}")
            # a power cut half-way up: the hum stops, the car sinks to the stop below without a chime, the doors slide open
            yield from seconds(row["wait"] + row["doorTime"] + 0.5)
            mark = len(lift.get_editor_property("Heard"))
            press(house, "car", top)
            yield from ride(lift, [], lambda: lift.get_editor_property("Height") > (stops[1] + stops[2]) / 2)
            u.MaterialLibrary.set_scalar_parameter_value(game, collection, "PowerAvailable", 0)
            yield from seconds(0.2)
            hum_cut = bool(lift.get_editor_property("Hum"))
            yield from ride(lift, [], lambda: lift.get_editor_property("At") >= 0 and lift.get_editor_property("DoorOpen") >= 1)
            cut = heard(lift, mark)
            h["cut"] = {"heard": cut, "humAfterCut": hum_cut, "at": lift.get_editor_property("At")}
            names = [e["sound"] for e in cut]
            if hum_cut or "chime-up" in names or "chime-down" in names or names[-1:] != ["door"]:
                problems.append(f"{house} cut: hum {hum_cut}, {names}")
            u.MaterialLibrary.set_scalar_parameter_value(game, collection, "PowerAvailable", 1)
            yield from seconds(1.0)
        # each one-shot alone, 2D, for the waveform comparison
        lift = one(game, "lift-control:l")
        for var, name in (("ClickSound", "click"), ("DoorSound", "door"), ("ChimeUp", "chime_up"), ("ChimeDown", "chime_down"),
                          ("TickUp", "tick_up"), ("TickDown", "tick_down")):
            lib.start_recording_output(game, 3.0)
            u.GameplayStatics.play_sound2d(game, lift.get_editor_property(var))
            yield from seconds(2.0)
            lib.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, "oneshot_" + name, str(OUT))
            yield from seconds(0.3)
    except Exception as e:  # noqa: BLE001
        problems.append(f"{type(e).__name__}: {e}")
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            u.log_error("LUNDEN_LIFT_AUDIO_FAILED " + "; ".join(problems))
        else:
            u.log(f"LUNDEN_LIFT_AUDIO_OK {len(result['houses'])} lifts")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
