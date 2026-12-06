"""#2643: the coffee's sounds in Play In Editor on L_Lunden, through ordinary input, with a live but silent mixer.

The player uses E as test_coffee.py does: the switch of an empty brewer (a click, nothing starts), the jug filled at the
running tap (a click at the brewer, as the web's fillJug), poured into the tank (a pour at the tank), a scoop filled at
the jar and tipped into the filter (scoop-fill, scoop), the empty scoop refilled and hung back (scoop-fill, click at the
jar). Then the brew: the switch starts it (a click and the brew voice from the wave's start); 4 s later a power cut
(the voice fades within stop()'s 0.3 s), 1.5 s later the mains return (the voice resumes at the brew's elapsed time with
the 1.5 s fade-in), and 2.5 s later PIE stops. The restarted PIE resumes the restored pot's voice the same way; at the
end the brewer clicks off and the voice plays its own fall out (no stop, as the web's update()). Serving: the cupboard click, a cup on the worktop, the brewed jug poured
into it (a pour at the cup), and once more into the full cup (a click at the cup).

Every one-shot is checked against the coffee actor's log (Heard/HeardAt/HeardTime) for its kind and place. The brew
period before the restart, the restart to the end, and each one-shot played on its own as a 2D sound are recorded from
the main submix (brew_pause.wav, brew_restart.wav, oneshot_<name>.wav) for tests/coffee-audio-compare.py. Like
test_lift_audio.py it refuses to start unless au.LinearGainScalarForFinalOutut is 0, so nothing reaches the speakers.
Run (copy to Content/Python, and save_isolation.py's folder stays importable from the repository):

    UnrealEditor-Cmd.exe <uproject> -EnablePlugins=PythonAutomationTest "-ExecCmds=Automation RunTests
    Editor.Python.Lunden.test_coffee_audio; Quit" "-TestExit=Automation Test Queue Empty" -unattended -nosplash -nop4
    -RenderOffScreen -dpcvars=au.LinearGainScalarForFinalOutut=0 -ini:Engine:[Audio]:UnfocusedVolumeMultiplier=1.0
    -ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorMiscSettings]:bAllowBackgroundAudio=True

Writes Saved/CoffeeAudio2643/result.json and the WAVs; logs LUNDEN_COFFEE_AUDIO_OK.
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

GAIN_CVAR = "au.LinearGainScalarForFinalOutut"
if u.SystemLibrary.get_console_variable_float_value(GAIN_CVAR) != 0.0:
    raise RuntimeError(f"{GAIN_CVAR} is not 0: refusing to play anything (start with -dpcvars={GAIN_CVAR}=0)")

OUT = PROJECT / "Saved" / "CoffeeAudio2643"
OUT.mkdir(parents=True, exist_ok=True)
measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["coffee"]
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the kitchen before testing the coffee's sounds")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)
CUT_AFTER, CUT_FOR, RUN_AFTER = 4.0, 1.5, 2.5   # s: brewing, without mains, with mains again before PIE stops
PLACE_CM = 2.0


def vec(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": [],
              "brewSeconds": spec["brewSeconds"], "takes": {}}
    lib = u.AudioMixerLibrary
    original = save_isolation.isolate()
    deadline = time.monotonic() + 360
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Coffee audio test timed out")
        yield

    def now():
        return u.GameplayStatics.get_time_seconds(state["game"])

    def seconds(duration):
        end = now() + duration
        while now() < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def actor(tag):
        found = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(found) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(found)}")
        return found[0]

    def brew(name):
        return state["kitchen"].get_editor_property(name)

    def heard(since=0):
        names = [str(n) for n in brew("Heard")]
        return [{"sound": n, "at": vec(a), "t": round(t, 3)}
                for n, a, t in zip(names, brew("HeardAt"), brew("HeardTime"))][since:]

    def mark():
        return len(brew("Heard"))

    def near(a, b, tol=PLACE_CM):
        return all(abs(x - y) <= tol for x, y in zip(a, b))

    def expect(label, since, want):
        """The sounds since `since` are `want` [(name, place or None)], in order."""
        got = heard(since)
        names = [e["sound"] for e in got]
        ok = names == [w for w, _ in want] and all(at is None or near(e["at"], at) for e, (_, at) in zip(got, want))
        check(label, ok, heard=got, want=[[w, at] for w, at in want])
        return got

    def voice():
        v = brew("BrewVoice")
        return bool(v) and v.is_playing()

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent)
                         if c.get_class().get_name() == "BPC_LundenHand_C"]
                kitchens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:coffee")
                if hands and kitchens and hands[0].get_editor_property("HomeReady"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), kitchen=kitchens[0])

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(430, target.y, 1.4 + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def use(at):
        yield from stand(at)
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.35)

    def pressed(tag):
        yield from use(actor(tag).get_actor_location())

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1 if on else 0)

    def picture(file):
        if not capture_enabled:
            return
        target = OUT / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def take(name, start):
        result["takes"][name] = {"start": round(start, 4)}

    try:
        yield from play()
        power(True)
        machine = vec(brew("MachineSpot"))
        jar = vec(brew("JarBox").get_attach_parent_actor().get_actor_location())
        result["places"] = {"machine": machine, "jar": jar, "tank": vec(brew("TankWaterMesh").get_actor_location()),
                            "filter": vec(brew("FilterGrounds").get_actor_location()),
                            "cupboard": vec(brew("CabinetDoor").get_actor_location()),
                            "listener": vec(state["pc"].player_camera_manager.get_camera_location())}
        places = result["places"]
        m = mark()
        yield from pressed("coffee:switch")
        expect("an empty brewer's switch clicks and nothing starts", m, [("click-switch", machine)])
        check("no brew voice for a refused start", not brew("Brewing") and not voice())
        yield from pressed("carry:coffee-jug")
        m = mark()
        yield from pressed("tap-use:" + spec["tap"])
        yield from pressed("tap-use:" + spec["tap"])
        yield from pressed("tap-use:" + spec["tap"])
        expect("the jug filled at the running tap clicks at the brewer", m, [("click-fill", machine)])
        m = mark()
        yield from pressed("coffee:maker")
        expect("the jug's water pours into the tank", m, [("pour", places["tank"])])
        yield from use(u.Vector(*spec["jug"]["position"]))
        m = mark()
        yield from pressed("coffee:jar")
        expect("the scoop is filled at the jar", m, [("scoop-fill", jar)])
        yield from pressed("coffee:maker")
        yield from pressed("coffee:jar")
        yield from pressed("coffee:jar")
        expect("into the filter, refilled, hung back", m, [("scoop-fill", jar), ("scoop", places["filter"]),
                                                          ("scoop-fill", jar), ("click-jar", jar)])
        check("one scoop in the filter, the scoop back home", brew("Grounds") == 1 and held() is None)

        # the brew period, a power pause and PIE stopping mid-brew, recorded from the main submix
        yield from stand(u.Vector(*spec["machine"]["switch"]["position"]))
        result["places"]["listenerBrew"] = vec(state["pc"].player_camera_manager.get_camera_location())
        lib.start_recording_output(state["game"], 30.0)
        rec0 = now()
        m = mark()
        yield from pressed("coffee:switch")
        start = heard(m)
        check("the switch clicks and the brew voice starts from the wave's start",
              [e["sound"] for e in start] == ["click-switch", "brew"] and voice() and brew("BrewOffset") == 0,
              heard=start, offset=brew("BrewOffset"))
        t_start = start[-1]["t"]
        while now() < t_start + CUT_AFTER:
            yield from wait()
        m = mark()
        power(False)
        t_cut = now()
        yield from seconds(0.5)
        cut = heard(m)
        check("a power cut fades the brew voice and pauses the pot",
              [e["sound"] for e in cut] == ["brew-stop"] and not voice() and brew("Brewing"), heard=cut)
        paused = brew("Elapsed")
        yield from seconds(CUT_FOR - 0.5)
        m = mark()
        power(True)
        yield from seconds(0.2)
        back = heard(m)
        check("the mains back resume the voice at the elapsed time",
              [e["sound"] for e in back] == ["brew-resume"] and voice() and abs(brew("BrewOffset") - paused) < 0.05,
              heard=back, offset=brew("BrewOffset"), paused=paused)
        offset_resume = brew("BrewOffset")
        yield from picture("brewing")
        yield from seconds(RUN_AFTER - 0.2)
        lib.stop_recording_output(state["game"], u.AudioRecordingExportType.WAV_FILE, "brew_pause", str(OUT))
        result["takes"]["brew_pause"] = {"recordStart": round(rec0, 4), "start": t_start, "cut": round(t_cut, 4),
                                         "resume": back[0]["t"], "offsetResume": round(offset_resume, 4),
                                         "end": round(now(), 4)}
        elapsed_before = brew("Elapsed")
        yield from stop()

        yield from play()
        power(True)
        lib.start_recording_output(state["game"], 30.0)
        rec1 = now()
        yield from seconds(0.3)
        resumed = heard()
        check("the restored pot's voice resumes at its saved time",
              [e["sound"] for e in resumed][:1] == ["brew-resume"] and voice() and
              abs(brew("BrewOffset") - elapsed_before) < 0.3,
              heard=resumed, offset=brew("BrewOffset"), savedElapsed=elapsed_before)
        offset_restart = brew("BrewOffset")
        t_restart = resumed[0]["t"]
        while brew("Brewing"):
            yield from wait()
        done = now()
        yield from seconds(2.0)  # the voice's own fall after the click (the fresh PIE's mixer starts ~0.5 s late)
        lib.stop_recording_output(state["game"], u.AudioRecordingExportType.WAV_FILE, "brew_restart", str(OUT))
        tail = heard()
        check("the pot finishes with a click, the voice let go to play out, nothing restarts",
              [e["sound"] for e in tail][-1:] == ["click-done"] and not brew("BrewOn") and not voice() and
              near(tail[-1]["at"], machine), heard=tail)
        result["takes"]["brew_restart"] = {"recordStart": round(rec1, 4), "resume": t_restart,
                                           "offsetResume": round(offset_restart, 4), "done": round(done, 4)}

        # serving
        m = mark()
        yield from pressed("coffee:cabinet")
        expect("the cupboard door clicks", m, [("click-cupboard", vec(brew("CabinetDoor").get_actor_location()))])
        cup_id = spec["cups"][0]["id"]
        yield from pressed("carry:" + cup_id)
        cup = held()
        yield from use(u.Vector(*spec["counter"]))
        check("cup on the worktop", cup is not None and held() is None)
        yield from pressed("carry:coffee-jug")
        m = mark()
        yield from pressed("carry:" + cup_id)
        at_cup = vec(cup.get_actor_location())
        yield from pressed("carry:" + cup_id)
        expect("the jug pours into the cup, then the full cup only clicks", m,
               [("pour-cup", at_cup), ("click-cup", at_cup)])
        check("serving amounts unchanged by the sounds", abs(brew("CupAmounts")[0] - 1) < 0.001 and
              abs(brew("JugCoffee") - 0.75) < 0.001)
        yield from picture("served")

        # each wave on its own, 2D, for the waveform comparison
        for var, name in (("ClickSound", "click"), ("PourSound", "pour"), ("ScoopSound", "scoop"),
                          ("ScoopFillSound", "scoop_fill")):
            lib.start_recording_output(state["game"], 3.0)
            u.GameplayStatics.play_sound2d(state["game"], brew(var))
            yield from seconds(2.0)
            lib.stop_recording_output(state["game"], u.AudioRecordingExportType.WAV_FILE, "oneshot_" + name, str(OUT))
            yield from seconds(0.3)
        result["heard"] = heard()
        u.log("LUNDEN_COFFEE_AUDIO_OK")
    except Exception as e:  # noqa: BLE001
        result["error"] = f"{type(e).__name__}: {e}"
        u.log_error("LUNDEN_COFFEE_AUDIO_FAILED " + result["error"])
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
