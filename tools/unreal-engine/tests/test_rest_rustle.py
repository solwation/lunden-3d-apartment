"""#2830: sitting down, lying down and getting up rustle, as the web's sfx.rustle (src/main.js sitOrLie and standUp).

In Play In Editor on L_Lunden with a live but silent mixer (run-tests.ps1 -WithSound): from the web's entries of
test_rest_pieces (#2363) the player sits in the L1007 armchair and lies on the upstairs daybed with BPC_LundenRest.BeginRest
(which E's Use() calls once PickSpot has chosen the spot; test_rest_pieces covers the pick), then gets up with Use(). Each of the four must count one rustle
(BPC_LundenRest.Rustles), at the spot's eye when resting begins (the web's spot.pos) and at the standing eye after
getting up (the web's camera.position), with SW_LundenRestRustle as the sound. The main submix is recorded over each
action and over the same time of quiet before it: the action's take must be clearly louder (RISE_DB) in the rustle's
band. Run (copy to Content/Python):

    run-tests.ps1 -WithSound -WithRhi -Filter Editor.Python.Lunden.test_rest_rustle   (a viewport, so the listener follows
    the camera; with -nullrhi a positioned sound is heard from far off)

Writes Saved/RestRustle2830/result.json and the takes; logs LUNDEN_REST_RUSTLE_OK.
"""
import json
import math
from pathlib import Path
import struct
import sys
import time
import wave

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

GAIN_CVAR = "au.LinearGainScalarForFinalOutut"
if u.SystemLibrary.get_console_variable_float_value(GAIN_CVAR) != 0.0:
    raise RuntimeError(f"{GAIN_CVAR} is not 0: refusing to play anything (run-tests.ps1 -WithSound)")

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/RestRustle2830"
MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
WAVE = "/Game/Lunden/Audio/Rest/SW_LundenRestRustle.SW_LundenRestRustle"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
CASES = (("armchair", "furn_armchair_", "sit", (197.91, 865.99)),  # test_rest_pieces.py: the web's entries
         ("daybed", "furn_daybed_", "lie", (143.94, 1131.37)))
TAKE = 0.6        # s recorded per action and per quiet stretch
RISE_DB = 3.0     # the action's loudest 50 ms over the quiet take's in the rustle's band
NEAR = 2.0        # cm
u.AutomationScheduler.set_latent_command_timeout(300)


def band_rms(path, lo=500.0, hi=1500.0, window=0.05):
    """The loudest 50 ms RMS (dBFS) of the take's first channel after a band-pass (2nd-order RBJ at the band's centre)."""
    with wave.open(str(path), "rb") as f:
        rate, channels, width, n = f.getframerate(), f.getnchannels(), f.getsampwidth(), f.getnframes()
        raw = f.readframes(n)
    if width == 2:
        x = [v / 32768 for v in struct.unpack(f"<{n * channels}h", raw)[::channels]]
    elif width == 4:
        x = list(struct.unpack(f"<{n * channels}f", raw)[::channels])
    else:
        raise RuntimeError(f"{path}: {width}-byte samples")
    centre = math.sqrt(lo * hi)
    w0 = math.tau * centre / rate
    alpha = math.sin(w0) / (2 * centre / (hi - lo))
    a0, c = 1 + alpha, math.cos(w0)
    y, x1, x2, y1, y2 = 0.0, 0.0, 0.0, 0.0, 0.0
    power = []
    for v in x:
        y = (alpha * v - alpha * x2 + 2 * c * y1 - (1 - alpha) * y2) / a0
        x2, x1, y2, y1 = x1, v, y1, y
        power.append(y * y)
    n = max(1, round(window * rate))
    loudest = max((sum(power[i:i + n]) / n for i in range(0, max(1, len(power) - n), n // 2)), default=0.0)
    return 10 * math.log10(loudest + 1e-20)


def trace_floor(game, pawn, x, y, z):
    hit = u.SystemLibrary.line_trace_single_by_profile(game, u.Vector(x, y, z + 80), u.Vector(x, y, z - 250), "Pawn", False,
                                                       [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    if not hit:
        return None
    t = hit.to_tuple()
    return t[5] if t[0] else None


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    results = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "actions": []}
    problems = []
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 280
    lib = u.AudioMixerLibrary

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("The rest rustle test timed out")
        yield

    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                break
            yield from frame()
        pc = pawn.get_controller()
        rest = pawn.get_component_by_class(REST)
        if not rest:
            raise RuntimeError("BP_LundenPlayer lacks BPC_LundenRest")
        sound = rest.get_editor_property("RustleSound")
        results["sound"] = sound.get_path_name() if sound else None
        if results["sound"] != WAVE:
            problems.append(f"RustleSound is {results['sound']}, not {WAVE}")
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def settle(seconds):
            until = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < until:
                yield from frame()

        def take(name, action=None):
            lib.start_recording_output(game, TAKE + 1.0)
            if action:
                action()
            yield from settle(TAKE)
            lib.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
            yield from settle(0.3)
            path = OUT / (name + ".wav")
            return band_rms(path) if path.exists() else None

        spots = MEASURE["rest"]["spots"]
        yield from settle(1.0)
        for name, prefix, kind, (x, y) in CASES:
            index = next(i for i, s in enumerate(spots) if s.get("item", "").startswith(prefix) and s["kind"] == kind)
            spot = spots[index]
            aim = u.Vector(*spot["aim"]["unreal"])
            floor = trace_floor(game, pawn, x, y, aim.z)
            if not floor:
                raise RuntimeError(f"{name}: no floor under the web's entry")
            pawn.set_actor_location(floor + u.Vector(0, 0, half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from settle(0.6)
            eye, _ = pawn.get_actor_eyes_view_point()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
            yield from settle(0.3)
            chosen = rest.call_method("PickSpot")
            results.setdefault("picked", {})[name] = chosen[0] if isinstance(chosen, tuple) else chosen
            for verb in ("down", "up"):
                count = rest.get_editor_property("Rustles")
                quiet = yield from take(f"{name}-{verb}-quiet")
                # BeginRest is where E's Use() (and the picnic's seat) seats the player; test_rest_pieces covers the pick
                act = (lambda: rest.call_method("BeginRest", (index,))) if verb == "down" else (lambda: rest.call_method("Use"))
                loud = yield from take(f"{name}-{verb}", act)
                yield from settle(MEASURE["rest"]["move"] + 0.2)
                at = rest.get_editor_property("RustleAt")
                if verb == "down":
                    want = u.Vector(*spot["eye"]["unreal"])
                    resting = rest.get_editor_property("Spot") == index
                else:
                    want, _ = pawn.get_actor_eyes_view_point()
                    resting = rest.get_editor_property("Spot") == -1
                row = {"case": name, "kind": kind, "action": verb, "spot": index, "rustles": rest.get_editor_property("Rustles") - count,
                       "at": [round(v, 1) for v in at.to_tuple()], "want": [round(v, 1) for v in want.to_tuple()],
                       "bandDbQuiet": round(quiet, 1) if quiet is not None else None,
                       "bandDb": round(loud, 1) if loud is not None else None, "stateOk": resting}
                results["actions"].append(row)
                if not resting:
                    problems.append(f"{name} {verb}: Spot {rest.get_editor_property('Spot')}")
                if row["rustles"] != 1:
                    problems.append(f"{name} {verb}: {row['rustles']} rustles")
                if (at - want).length() > NEAR:
                    problems.append(f"{name} {verb}: rustle at {row['at']}, want {row['want']}")
                if quiet is None or loud is None or loud - quiet < RISE_DB:
                    problems.append(f"{name} {verb}: the take is {loud} dB against {quiet} dB quiet in the rustle's band")
                yield from settle(0.5)
        # the wave alone, 2D at the listener, as the reference level of a rustle in this mixer
        reference = yield from take("reference-2d", lambda: u.GameplayStatics.play_sound2d(game, sound))
        results["bandDbReference2d"] = round(reference, 1) if reference is not None else None
        ear = u.GameplayStatics.get_player_camera_manager(game, 0).get_camera_location()
        reference = yield from take("reference-3d", lambda: u.GameplayStatics.play_sound_at_location(game, sound, ear, u.Rotator()))
        results["bandDbReference3dAtEar"] = round(reference, 1) if reference is not None else None
    except Exception as e:  # noqa: BLE001
        problems.append(f"{type(e).__name__}: {e}")
    finally:
        results["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
        if problems:
            u.log_error("LUNDEN_REST_RUSTLE_FAILED " + "; ".join(problems))
        else:
            u.log(f"LUNDEN_REST_RUSTLE_OK {len(results['actions'])} rustles")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, EDITOR)
