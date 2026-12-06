"""#2719: what a landing looks and sounds like (BPC_LundenLanding), in Play In Editor on L_Lunden, with a silent mixer.

At START (the street in front of L1007, open ground) the player first makes an ordinary jump with the Space key, then
drops from 0.5, 0.9, 1.5, 2.5, 4.5 and 6.5 m (held in the air and let go, so CharacterMovement falls from that height as
from a ledge). Each landing is compared with the web's own answer for the same drop (landing-params.json `cases`,
export-landing.mjs runs src/fall.js land / resolve / update):

- the drop #2284 measured (BP_LundenPlayer.LastFallDrop) and the component's kind (none, dip, soft, hurt);
- the eye: the lowest eye over the feet in the real view (GetActorEyesViewPoint) is the web's dip below the standing
  eye (cameraDip for drop <= soft, FALL.dip for a soft landing, FALL.jolt for a hurt) and it is back at the standing
  height 1.5 s later;
- the sounds played (Heard): the nearest baked sfx.landing(k) for a soft landing, sfx.landing(1) and sfx.ouch() for a hurt;
- a survived hurt paints the red cover to hurtCover.alpha (the camera fade), a death leaves the fade to the blackout.
Lives and deaths follow #2284's rule; afterwards W still walks at the walking speed and Space still jumps.

The 2.5 m soft landing and the 4.5 m hurt are recorded from the main submix (soft.wav, hurt.wav). Like test_lift_audio,
it needs an audio device and refuses to start unless au.LinearGainScalarForFinalOutut is 0, so nothing reaches the
speakers. Three game-viewport shots: standing, the soft landing's lowest eye and the hurt's red cover. Run (copy to
Content/Python, untracked):

    UnrealEditor-Cmd.exe <uproject> -EnablePlugins=PythonAutomationTest "-ExecCmds=Automation RunTests
    Editor.Python.Lunden.test_landing; Quit" "-TestExit=Automation Test Queue Empty" -unattended -nosplash -nop4
    -RenderOffScreen -dpcvars=au.LinearGainScalarForFinalOutut=0 -ini:Engine:[Audio]:UnfocusedVolumeMultiplier=1.0
    -ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorMiscSettings]:bAllowBackgroundAudio=True

Writes Saved/Landing2719/result.json, the WAVs and PNGs; logs LUNDEN_LANDING_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

GAIN_CVAR = "au.LinearGainScalarForFinalOutut"
if u.SystemLibrary.get_console_variable_float_value(GAIN_CVAR) != 0.0:
    raise RuntimeError(f"{GAIN_CVAR} is not 0: refusing to play anything (start with -dpcvars={GAIN_CVAR}=0)")

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Landing2719"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
L = json.loads((REPO / "tools/unreal-engine/landing-params.json").read_text(encoding="utf-8"))
CASES = {c["drop"]: c for c in L["cases"]}
DROPS = [0.5, 0.9, 1.5, 2.5, 4.5, 6.5]
EYE = 100 * M["spawn"]["player"]["eye"]
FLOOR_CLEARANCE = 2.15  # cm the walking capsule floats over the floor (build_player.py FLOOR_CLEARANCE)
START = M["spawn"]["start"]["unreal"]
SPOT = (START[0], START[1] - 300.0)  # three metres along the street from START, clear of the entrance canopy
K_STEP = 0.1  # landing_audio.K_STEPS spacing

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


def want_sounds(case):
    """The web's sounds for the drop, as the baked waves the component picks."""
    heard = case["sounds"] + case.get("onConfirm", {}).get("sounds", [])
    names = []
    for s in heard:
        if s[0] == "ouch":
            names.append("SW_LundenOuch")
        else:
            k = 1.0 if s[1] > 0.5 else round(s[1] / K_STEP) * K_STEP
            names.append(f"SW_LundenLanding{round(k * 100):03d}")
    return names


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "landings": []}, []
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
        pc = pawn.get_controller()
        movement = pawn.character_movement
        landing = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenLanding.BPC_LundenLanding_C"))
        if not landing:
            raise RuntimeError("BP_LundenPlayer has no BPC_LundenLanding (player-extensions.json row Landing)")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        now = lambda: u.GameplayStatics.get_time_seconds(game)  # noqa: E731

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("Landing test timed out")
                yield

        def key(name, down):
            u.SystemLibrary.execute_console_command(game, "Input." + ("+key " if down else "-key ") + name + (" 1" if down else ""), pc)

        def feet():
            return pawn.get_actor_location().z - half - FLOOR_CLEARANCE

        def eye_over_feet():
            eye, _ = pawn.get_actor_eyes_view_point()
            return eye.z - feet()

        def heard():
            return [s.get_name() for s in landing.get_editor_property("Heard")]

        def shot(name):
            """The game viewport now: the game pauses until the PNG is written (an off-screen editor viewport draws
            only now and then, so without the pause the shot showed the view a second later)."""
            image = OUT / (name + ".png")
            if image.exists():
                image.unlink()
            u.GameplayStatics.set_game_paused(game, True)
            expected = viewport_capture.request(game, image, pc)
            wait = time.monotonic() + 60
            while not (image.is_file() and image.stat().st_size > 32):
                if time.monotonic() > wait:
                    raise RuntimeError("No game viewport PNG for " + name)
                yield
            u.GameplayStatics.set_game_paused(game, False)
            return image, expected

        def stand_at_spot():
            pawn.set_actor_location(u.Vector(SPOT[0], SPOT[1], START[2] + half + 5), False, True)
            movement.stop_movement_immediately()
            pc.set_control_rotation(u.Rotator(roll=0, pitch=-8, yaw=90))

        stand_at_spot()
        yield from seconds(2.0)
        ground = feet()
        standing = eye_over_feet()
        result["standingEyeCm"] = round(standing, 2)
        if abs(standing - EYE) > 1.5:
            problems.append(f"standing eye {standing:.2f} cm over the feet, web {EYE}")
        image, expected = yield from shot("standing")
        yield from seconds(0.5)
        result["shots"] = {"standing": list(viewport_capture.verify(image, expected))}

        def watch(label, release, until_after=1.5, record=None, red_shot=None, low_shot=None):
            """Frames from `release()` to `until_after` s after the landing; returns the row."""
            mark, hurts = len(heard()), landing.get_editor_property("HurtCount")
            lives, deaths = pawn.get_editor_property("Lives"), pawn.get_editor_property("Deaths")
            base_drop = landing.get_editor_property("LastDrop")
            if record:
                lib.start_recording_output(game, 8.0)
            release()
            landed_at, frames, shots, first = None, [], {}, None
            end, last = now() + 12, now()
            while now() < end:
                if first is None and landing.get_editor_property("LastDrop") != base_drop:
                    # the landing's own log, before a wake teleport's small fall can overwrite it
                    first = {"measuredDropCm": round(pawn.get_editor_property("LastFallDrop"), 2),
                             "componentDropCm": round(landing.get_editor_property("LastDrop"), 2),
                             "kind": landing.get_editor_property("LastKind"), "lastDipCm": round(landing.get_editor_property("LastDip"), 2)}
                cam = u.GameplayStatics.get_player_camera_manager(game, 0)
                frames.append({"t": round(now(), 4), "dt": round(now() - last, 4), "eye": round(eye_over_feet(), 2),
                               "camera": round(cam.get_camera_location().z - feet(), 2),
                               "fade": round(landing.get_editor_property("CoverNow"), 3),
                               "falling": movement.is_falling(), "offset": round(landing.get_editor_property("Offset"), 2),
                               "coverT": round(landing.get_editor_property("CoverT"), 3),
                               "cover": round(landing.get_editor_property("MaxCover"), 3), "logged": first is not None})
                last = now()
                if landed_at is None and not movement.is_falling() and len(frames) > 2:
                    landed_at = now()
                if red_shot and landed_at is not None and red_shot not in shots and landing.get_editor_property("CoverT") >= 0.28:
                    shots[red_shot] = yield from shot(red_shot)
                if low_shot and landed_at is not None and low_shot not in shots and landing.get_editor_property("Offset") <= -15:
                    shots[low_shot] = yield from shot(low_shot)
                if landed_at is not None and now() - landed_at > until_after and pawn.get_editor_property("BlackoutT") < 0:
                    break
                yield
            if record:
                lib.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, record, str(OUT))
            yield from seconds(0.3)
            for name, (img, exp) in shots.items():
                result["shots"][name] = list(viewport_capture.verify(img, exp))
            if first is None:
                first = {"measuredDropCm": round(pawn.get_editor_property("LastFallDrop"), 2),
                         "componentDropCm": round(landing.get_editor_property("LastDrop"), 2),
                         "kind": 0, "lastDipCm": 0.0}
            # the eye in the first 0.6 s after the landing (a death's wake teleport comes later)
            near = [f for f in frames if landed_at is not None and landed_at - 0.05 <= f["t"] <= landed_at + 0.6]
            row = {"label": label, **first,
                   "lowestOffsetCm": min([f["offset"] for f in near] or [0.0]),
                   "lowestEyeBelowStandingCm": round(standing - min(f["eye"] for f in near), 2) if near else None,
                   "frameDtMax": max([f["dt"] for f in near] or [0.0]),
                   "lowestCameraBelowStandingCm": round(standing - min(f["camera"] for f in near), 2) if near else None,
                   "maxFade": max([f["fade"] for f in frames if f["logged"] and landed_at is not None and f["t"] <= landed_at + 2.0] or [0.0]),
                   "eyeAfterCm": round(eye_over_feet(), 2), "heard": heard()[mark:],
                   "hurt": landing.get_editor_property("HurtCount") - hurts, "fatal": landing.get_editor_property("LastFatal"),
                   "maxCover": max([f["cover"] for f in frames if f["logged"] and landed_at is not None and f["t"] <= landed_at + 2.0] or [0.0]),
                   "lives": [lives, pawn.get_editor_property("Lives")], "deaths": pawn.get_editor_property("Deaths") - deaths,
                   "frames": frames}
            return row

        # 1. An ordinary jump on the street: no drop, so nothing (the web counts a jump from where it left the ground)
        row = yield from watch("jump", lambda: key("SpaceBar", True), 1.0)
        key("SpaceBar", False)
        row["webCase"] = CASES[0]
        result["landings"].append(row)
        if row["kind"] != 0 or row["heard"] or row["lowestOffsetCm"] < -0.01 or row["lives"][0] != row["lives"][1] or row["componentDropCm"] > 5:
            problems.append(f"an ordinary jump gave feedback: {({k: v for k, v in row.items() if k != 'frames'})}")

        # 2. Drops
        for drop in DROPS:
            case = CASES[drop]
            stand_at_spot()
            yield from seconds(1.0)

            def release(h=drop):
                pawn.set_actor_location(u.Vector(SPOT[0], SPOT[1], ground + half + FLOOR_CLEARANCE + 100 * h), False, True)
                movement.stop_movement_immediately()
            rec = {2.5: "soft", 4.5: "hurt"}.get(drop)
            row = yield from watch(f"drop {drop} m", release, 1.5, rec,
                                   red_shot="hurt-red" if drop == 4.5 else None, low_shot="soft-dip" if drop == 2.5 else None)
            row["webCase"] = case
            result["landings"].append(row)
            brief = {k: v for k, v in row.items() if k != "frames"}
            u.log("LUNDEN_LANDING_TEST " + json.dumps(brief))
            want_kind = {None: 1 if case["eyeDip"] > 0 else 0, "soft": 2, "hurt": 3}[case["result"]]
            if abs(row["measuredDropCm"] - 100 * drop) > 3 or abs(row["componentDropCm"] - 100 * drop) > 3:
                problems.append(f"{drop} m: measured drop {row['measuredDropCm']} / component {row['componentDropCm']}")
            if row["kind"] != want_kind:
                problems.append(f"{drop} m: kind {row['kind']}, web {case['result']} (want {want_kind})")
            if case["result"] == "hurt":  # the jolt sets the eye: exact
                web_low = -100 * case["onConfirm"]["joltEye"]
                if abs(row["lowestEyeBelowStandingCm"] - web_low) > 1.5:
                    problems.append(f"{drop} m: lowest eye {row['lowestEyeBelowStandingCm']} cm below standing, web jolt {web_low}")
            else:
                # the web's dip; like the web (land, then settleEye in the same update) the first drawn frame has
                # already eased once by min(1, eyeEase x dt)
                web_dip = 100 * case["eyeDip"]
                if want_kind and abs(row["lastDipCm"] - web_dip) > 0.3:
                    problems.append(f"{drop} m: dip {row['lastDipCm']} cm, web {web_dip}")
                low, keep = row["lowestEyeBelowStandingCm"], 1 - min(1, L["eyeEase"] * row["frameDtMax"])
                if not (web_dip * keep - 0.5 <= low <= web_dip + 0.5):
                    problems.append(f"{drop} m: lowest eye {low} cm below standing, web dip {web_dip} (first frame x{keep:.2f})")
            # the camera the player sees through follows the eye; CoverNow is the alpha given to SetManualCameraFade
            if abs(row["lowestCameraBelowStandingCm"] - row["lowestEyeBelowStandingCm"]) > 0.5:
                problems.append(f"{drop} m: camera {row['lowestCameraBelowStandingCm']} cm, eye {row['lowestEyeBelowStandingCm']} cm below standing")
            if case["result"] == "hurt" and row["deaths"] == 0 and abs(row["maxFade"] - L["hurtCover"]["alpha"]) > 0.03:
                problems.append(f"{drop} m: fade alpha {row['maxFade']}, web cover {L['hurtCover']['alpha']}")
            if abs(row["eyeAfterCm"] - standing) > 0.5:
                problems.append(f"{drop} m: eye {row['eyeAfterCm']} 1.5 s after the landing, standing {standing}")
            if row["heard"] != want_sounds(case):
                problems.append(f"{drop} m: heard {row['heard']}, web {want_sounds(case)}")
            dead = row["deaths"] > 0
            if case["result"] == "hurt":
                if row["hurt"] != 1 or row["fatal"] != dead:
                    problems.append(f"{drop} m: hurt {row['hurt']}, fatal {row['fatal']}, dead {dead}")
                if not dead and abs(row["maxCover"] - L["hurtCover"]["alpha"]) > 0.03:
                    problems.append(f"{drop} m: red cover {row['maxCover']}, web {L['hurtCover']['alpha']}")
                if dead and row["maxCover"] > 0:
                    problems.append(f"{drop} m: the hurt cover ran during the death's blackout")
            elif row["hurt"] or row["maxCover"] > 0 or row["lives"][0] != row["lives"][1]:
                problems.append(f"{drop} m: hurt without damage {brief}")
        if not any(r["deaths"] for r in result["landings"]):
            problems.append("no landing was fatal")

        # 3. Input after it all: W walks at the walking speed, Space jumps
        stand_at_spot()
        yield from seconds(1.0)
        key("W", True)
        yield from seconds(0.8)
        v = pawn.get_velocity()
        walk = math.hypot(v.x, v.y)
        key("W", False)
        z0, top = pawn.get_actor_location().z, 0.0
        key("SpaceBar", True)
        for tick in seconds(0.8):
            top = max(top, pawn.get_actor_location().z - z0)
            yield tick
        key("SpaceBar", False)
        result["after"] = {"walkCmS": round(walk, 1), "jumpCm": round(top, 1), "lives": pawn.get_editor_property("Lives"),
                           "maxLives": pawn.get_editor_property("MaxLives"), "eye": round(eye_over_feet(), 2)}
        if abs(walk - 100 * M["spawn"]["player"]["walk"]) > 2 or top < 60:
            problems.append(f"input after the landings: {result['after']}")
    except Exception as e:  # noqa: BLE001
        problems.append(f"{type(e).__name__}: {e}")
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            u.log_error("LUNDEN_LANDING_TEST_FAILED " + "; ".join(problems))
        else:
            u.log(f"LUNDEN_LANDING_TEST_OK {len(result['landings'])} landings")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
