"""Air fryer sound in Windows PIE (run-tests.ps1 -WithRhi -WithSound).

Record the real game mix before final output attenuation. E drives the panel and basket;
the usual save is isolated and restored after three PIE sessions.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

if u.SystemLibrary.get_console_variable_float_value("au.LinearGainScalarForFinalOutut") != 0.0:
    raise RuntimeError("Run fryer audio with -WithSound to record the mixer without using the speakers")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing the fryer")
manifest = json.loads((PROJECT / "Import/export-manifest.json").read_text(encoding="utf-8"))
u.AutomationScheduler.set_latent_command_timeout(440)


@u.AutomationScheduler.add_latent_command
def run():
    out = PROJECT / "Saved/FryerAudio2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 390
    result = {"source": manifest["sourceCommit"], "exportHash": manifest["sourceHash"],
              "engine": u.SystemLibrary.get_engine_version(), "checks": [], "recordings": {}}
    state = {}
    audio = u.AudioMixerLibrary
    recording = None

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The fryer audio test timed out")
        yield

    def elapsed():
        return u.GameplayStatics.get_time_seconds(state["game"])

    def seconds(duration):
        end = elapsed() + duration
        while elapsed() < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}; aim {result.get('lastAim')}")

    def get(name):
        return state["oven"].get_editor_property(name)

    def fan():
        voice = get("FryerFanVoice")
        return get("FryerFanOn") and bool(voice) and voice.is_playing()

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", float(on))

    def saved_left():
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        return save.get_editor_property("KitchenValues").get("l1007.airfryer.FryerLeft")

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent)
                         if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                if hands and ovens and hands[0].get_editor_property("HomeReady") and ovens[0].get_editor_property("FryerBasket"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=ovens[0])
        skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if skies:
            skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                            "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            skies[0].call_method("UpdateSky")
        power(True)
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(422, 435, height + 3.4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.6)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def panel():
        return get("FryerPanel").get_actor_location()

    def aim(target):
        pc = state["pc"]
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def use(target, event):
        yield from aim(target)
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": str(target), "hit": hit.get_actor_label() if hit else None}
        mark(event)
        u.SystemLibrary.execute_console_command(state["game"], "Input.+key E 1", state["pc"])
        yield
        u.SystemLibrary.execute_console_command(state["game"], "Input.-key E", state["pc"])
        yield from seconds(0.4)

    def picture(name):
        pawn = state["pawn"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(487, 451, height + 3.4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        yield from aim(panel() + u.Vector(0, 0, -6))
        target = out / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def start(name):
        nonlocal recording
        (out / (name + ".wav")).unlink(missing_ok=True)
        audio.start_recording_output(state["game"], 32.0)
        recording = name
        state["recordedAt"] = time.monotonic()
        result["recordings"][name] = {}

    def mark(event):
        result["recordings"][recording][event] = round(time.monotonic() - state["recordedAt"], 3)

    def finish():
        nonlocal recording
        mark("end of recording")
        audio.stop_recording_output(state["game"], u.AudioRecordingExportType.WAV_FILE, recording, str(out))
        recording = None

    try:
        yield from play()
        yield from aim(panel())
        start("pauses")
        yield from seconds(1.3)
        check("shut idle fryer has no fan", not fan() and not get("FryerRunning"))
        yield from use(panel(), "E start")
        yield from seconds(1.65)
        check("E panel starts the audible fan and counts down",
              fan() and 0 < get("FryerLeft") < get("FryerCycle"), left=get("FryerLeft"))
        yield from use(get("FryerHandle").get_actor_location(), "E open basket")
        mark("basket open")
        paused = get("FryerLeft")
        yield from seconds(1.55)
        check("E basket pauses the timer and releases the fan",
              get("FryerOpen") and not fan() and get("FryerLeft") == paused, left=paused)
        yield from use(get("FryerHandle").get_actor_location(), "E shut basket")
        mark("basket shut")
        yield from seconds(1.65)
        check("closing the basket resumes heating and the fan",
              not get("FryerOpen") and fan() and get("FryerLeft") < paused, left=get("FryerLeft"))
        mark("power off")
        power(False)
        yield from seconds(0.2)
        paused = get("FryerLeft")
        yield from seconds(1.55)
        check("mains loss pauses the timer and the fan",
              not fan() and get("FryerRunning") and get("FryerLeft") == paused, left=paused)
        mark("power on")
        power(True)
        yield from seconds(1.65)
        check("mains restored resumes the fan and timer", fan() and get("FryerLeft") < paused, left=get("FryerLeft"))
        check("running fryer persisted before restart", 0 < saved_left() < paused, saved=saved_left())
        finish()
        yield from stop()

        yield from play()
        yield from aim(panel())
        start("natural-finish")
        check("reload of a running fryer resumes its timer and fan",
              fan() and 0 < get("FryerLeft") < paused and not get("FryerDone"), left=get("FryerLeft"))
        while not get("FryerDone"):
            yield from wait()
        mark("natural finish")
        check("natural finish shows End and releases the fan",
              not fan() and not get("FryerRunning") and get("FryerLeft") == 0 and get("FryerShown") == "End")
        yield from seconds(2.2)
        check("finished fryer stays idle", get("FryerDone") and not fan())
        finish()
        yield from picture("fryer-finished")
        yield from stop()

        yield from play()
        yield from aim(panel())
        start("reload-and-cancel")
        check("finished state persists without restarting its fan", get("FryerDone") and not fan())
        yield from seconds(1.6)
        yield from use(panel(), "E restart")
        yield from seconds(1.45)
        check("another normal E start runs the fan", fan() and not get("FryerDone"))
        yield from use(panel(), "E cancel")
        mark("manual stop")
        yield from seconds(1.6)
        check("manual E stop releases the fan without the End state",
              not get("FryerRunning") and not fan() and not get("FryerDone"))
        finish()
        yield from stop()
    finally:
        try:
            if recording:
                finish()
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    u.log("LUNDEN_FRYER_AUDIO_OK")
