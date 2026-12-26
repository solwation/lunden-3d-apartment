"""#2713: the flashlight's click and the lamp other players see, in the ordinary L_Lunden (-WithRhi -WithSound).

Our own lamp through the real hand and the ordinary mouse (as test_flashlight.py): E takes it (switched on: one click), each
left mouse press toggles it (one click per press), pocketing it with the second inventory key and taking it out again clicks
not and leaves the beam's switch as it was (src/holdable.js detach runs no hooks), and the presence frame's fifteenth row is
"flashlight" in the hand and empty in the pocket (main.js `hi`). The clicks are recorded from the main submix (Saved/
FlashlightShared2713/click-*.wav): the Ljudeffekter slider at 1 hears one click per press, at 0 none, through the menu's real
slider (BPC_LundenUI's VolumeSlider, SetVolume, ApplyVolumes).
The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers with the launcher's "i" rows,
unreal/Launcher/PlayerRoom.cs PeerHeld, checked live against the local Worker and the web's own state by
FlashlightPresenceTests): an older launcher without "i" rows shows no lamp; "flashlight" shows the lamp, lit lens and beam in
the right hand, pointing with the look pitch; "" (pocketed) and another category hide it; a disconnect drops the figure and
the reconnect shows the lamp at once.
Writes Saved/FlashlightShared2713/result.json and pictures; logs LUNDEN_FLASHLIGHT_SHARED_OK.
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
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
LAMP = MEASURE["flashlight"]
VOLUMES = [r["key"] for r in json.loads((REPO / "tools/unreal-engine/ui-extensions.json").read_text(encoding="utf-8"))["volumes"]]
LOOK = "012340100177"
OUT = PROJECT / "Saved/FlashlightShared2713"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "frames": {}, "samples": {}, "audio": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_FLASHLIGHT_SHARED {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(action, reason, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


def clicks_in(path):
    """Onsets in a recording: 5 ms windows whose peak passes a quarter of the loudest, at least 80 ms apart."""
    with wave.open(str(path), "rb") as w:
        rate, channels, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if width == 2:
        values = struct.unpack(f"<{len(raw) // 2}h", raw)
        scale = 32768.0
    else:
        values = struct.unpack(f"<{len(raw) // 4}f", raw)
        scale = 1.0
    mono = [max(abs(v) for v in values[i:i + channels]) / scale for i in range(0, len(values), channels)]
    window = max(1, rate // 200)
    peaks = [max(mono[i:i + window]) for i in range(0, len(mono), window)]
    loudest = max(peaks) if peaks else 0.0
    onsets, last = [], -1e9
    if loudest > 1e-4:
        for i, p in enumerate(peaks):
            t = i * window / rate
            if p >= loudest / 4 and t - last > 0.08:
                onsets.append(round(t, 3))
                last = t
            elif p >= loudest / 4:
                last = t
    return {"peak": round(loudest, 5), "onsets": onsets, "seconds": round(len(mono) / rate, 3), "_peaks": peaks, "_step": window / rate}


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    game = pc = None
    editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_with_tag(editor_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 23.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    original = save_isolation.isolate()
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        for old in OUT.glob("*.wav"):
            old.unlink()
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        network, receiver = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS))
        yield from wait_for(lambda: hand.get_editor_property("HomeReady") and hand.get_editor_property("InventoryHud"), "The hand", 120)

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        def actor(tag):
            found, = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            return found

        beam_actor = actor("flashlight:l1007")

        def press(name):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
            yield from wait(0.35)

        def aim(target):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
            yield from wait(0.2)

        def lamp():
            return {"held": hand.get_editor_property("Held") == hand.get_editor_property("FlashlightIndex"),
                    "on": hand.get_editor_property("FlashlightOn"), "beam": beam_actor.get_editor_property("Emitting"),
                    "clicks": beam_actor.get_editor_property("Clicks"), "row": network.call_method("LocalFrame").split("\n")[14:15]}  # the held row (later rows were added after it)

        def shot(name):
            yield from wait(0.3)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)

        def record(name, presses):
            u.AudioMixerLibrary.start_recording_output(game, 6.0)
            start, at = now(), []
            yield from wait(0.3)
            for _ in range(presses):
                at.append(round(now() - start, 3))
                yield from press("LeftMouseButton")
                yield from wait(0.4)
            yield from wait(0.4)
            u.AudioMixerLibrary.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
            path = OUT / (name + ".wav")
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 44, name + ".wav", 20)
            yield from wait(0.2)
            heard = clicks_in(path)
            # The recording's clock does not follow the editor's game clock (the mixer renders ahead and behind by a few
            # hundred ms while the editor hitches), so the clicks are matched by count: after the recording's first 0.25 s
            # (its start), exactly one onset per press and nothing else
            heard["presses"] = at
            after = [o for o in heard["onsets"] if o >= 0.25]
            heard["clickOnsets"] = after
            heard["matched"] = len(after) == len(at)
            peaks, step = heard.pop("_peaks"), heard.pop("_step")
            heard["peakAfterStart"] = round(max(peaks[int(0.25 / step):] or [0]), 5)
            result["audio"][name] = heard
            return heard

        # 1. take the lamp from the hall cabinet, as test_flashlight.py
        power = MEASURE["power"]
        centre = u.Vector(*power["pick"]["centre"]["unreal"])
        approach = centre + u.Vector(*power["normal"]) * 95
        approach.z = pawn.capsule_component.get_scaled_capsule_half_height() + 4
        pawn.set_actor_location(approach, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(0.6)
        yield from aim(centre)
        yield from press("E")
        box = actor("carry:" + LAMP["id"])
        yield from aim(box.get_actor_location())
        before = lamp()
        result["frames"]["empty_hand"] = network.call_method("LocalFrame").split("\n")
        check("frame_has_held_row", len(result["frames"]["empty_hand"]) >= 15 and before["row"] == [""], **before)
        yield from press("E")
        took = lamp()
        check("take_switches_on_with_one_click", took["held"] and took["on"] and took["beam"] and took["clicks"] == before["clicks"] + 1
              and took["row"] == ["flashlight"], before=before, **took)

        # 2. each press one click, heard with Ljudeffekter at 1
        yield from aim(u.Vector(250, 169, 147))
        heard = yield from record("click-effects-1", 2)
        after = lamp()
        check("two_presses_two_clicks", after["clicks"] == took["clicks"] + 2 and after["on"] == took["on"]
              and heard["matched"], **after, audio=heard)
        check("the_wire_carries_no_switch_state", after["row"] == ["flashlight"], **after)

        # 3. the Ljudeffekter slider at 0 (the menu's real slider): presses still toggle and count, nothing is heard
        menu = pawn.get_controller().get_component_by_class(u.load_class(None, MENU)).get_editor_property("Menu")
        effects = VOLUMES.index("audio.effects")

        def real(seconds):  # (the open menu pauses the game clock)
            finish = time.monotonic() + seconds
            while time.monotonic() < finish:
                yield

        def slider(value):
            # the menu's real slider and its handler (SetVolume -> ApplyVolumes); the menu stays closed, so the game and its
            # sound are not paused while recording
            menu.get_editor_property(f"VolumeSlider{effects}").get_editor_property("on_value_changed").broadcast(value)
            yield from real(0.3)
            yield from wait(0.3)
            result["audio"].setdefault("paused", []).append(u.GameplayStatics.is_game_paused(game))

        yield from slider(0.0)
        quiet = yield from record("click-effects-0", 2)
        muted = lamp()
        check("effects_slider_silences_the_click", muted["clicks"] == after["clicks"] + 2 and quiet["peakAfterStart"] < heard["peakAfterStart"] / 20,
              **muted, audio=quiet, loud=heard["peak"])
        yield from slider(1.0)

        # 4. pocket and back: no click, the switch kept, the wire row empty while pocketed
        first, second = MEASURE["carry"]["keys"][:2]
        yield from press(second)
        pocket = lamp()
        check("pocket_no_click_empty_row", not pocket["held"] and pocket["clicks"] == muted["clicks"] and pocket["row"] == [""]
              and not pocket["beam"], **pocket)
        yield from press(first)
        back = lamp()
        check("out_of_the_pocket_no_click", back["held"] and back["clicks"] == muted["clicks"] and back["on"] == muted["on"]
              and back["row"] == ["flashlight"], **back)
        yield from press(second)  # (our own lamp in the pocket for the pictures of the other player's lamp)

        def trace(a, b):
            hit = u.SystemLibrary.line_trace_single(game, a, b, u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
            data = hit.to_tuple() if not isinstance(hit, tuple) else (hit[-1].to_tuple() if hit[0] else None)
            return data if data and data[0] else None

        # 5. the other player 2.6 m away, in the direction with the most free room from where we stand (12 directions,
        # traced at chest height), standing across our view and looking a little down
        eye = pc.player_camera_manager.get_camera_location()
        best = None
        for step in range(12):
            d = u.MathLibrary.get_forward_vector(u.Rotator(roll=0, pitch=0, yaw=step * 30.0))
            chest = eye - u.Vector(0, 0, 50)
            hit = trace(chest, chest + d * 600)
            free = (hit[5] - chest).length() if hit else 600.0
            if best is None or free > best[0]:
                best = (free, step * 30.0, d)
        result["free"] = {"cm": best[0], "yaw": best[1]}
        pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=best[1]))
        spot = eye + best[2] * min(260.0, best[0] - 60)
        down = trace(spot, spot - u.Vector(0, 0, 400))
        feet = down[5] if down else u.Vector(spot.x, spot.y, eye.z - 165)
        face = best[1] + 90
        result["spot"] = {"eye": list(eye.to_tuple()), "feet": list(feet.to_tuple()), "face": face}
        state = {"feet": feet, "i": None, "pitch": -15.0}
        frame = network.call_method("LocalFrame").split("\n")
        base = frame[:11]
        base[2] = LOOK

        def packet():
            if state["feet"] is None:
                return "1\tself"
            f = list(base)
            f[3:6] = [f"{v:.2f}" for v in (state["feet"].x, state["feet"].y, state["feet"].z)]
            f[6] = f"{face:.2f}"
            f[7] = f"{state['pitch']:.2f}"
            lines = ["1\tself", "\t".join(["p-lamp", "Lampa", *f[2:9], "0", *f[9:11]])]
            if state["i"] is not None:
                lines.append("i\tp-lamp\t" + state["i"])
            return "\n".join(lines)

        peer_class = u.load_class(None, PEER)
        figure = {"actor": None}

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-lamp"]
            figure["actor"] = found[0] if found else None

        def run_for(seconds):
            finish = now() + seconds
            while now() < finish:
                feed()
                yield from wait(0.2)

        def sample(name):
            parts = {c.get_name(): c for c in figure["actor"].get_components_by_class(u.SceneComponent)}
            torch, light = parts["Torch"], parts["TorchBeam"]
            body = figure["actor"].get_actor_rotation()
            s = {"visible": {n: parts[n].is_visible() for n in ("Torch", "TorchBody", "TorchHead", "TorchLens", "TorchBeam")},
                 "at": [round(v, 1) for v in torch.get_world_location().to_tuple()],
                 "pitch": round(torch.get_world_rotation().pitch, 2), "yawOff": round(((torch.get_world_rotation().yaw - body.yaw + 540) % 360) - 180, 2),
                 "beam": {"cd": light.get_editor_property("intensity"), "rangeCm": light.get_editor_property("attenuation_radius"),
                          "outer": light.get_editor_property("outer_cone_angle"), "shadows": light.get_editor_property("cast_shadows")}}
            result["samples"][name] = s
            return s

        yield from run_for(1.0)
        s = sample("old_launcher")
        check("old_launcher_no_lamp", not any(s["visible"].values()), **s)
        state["i"] = "flashlight"
        yield from run_for(0.8)
        s = sample("lamp")
        check("lamp_lens_and_beam_in_the_hand", all(s["visible"].values()) and abs(s["pitch"] - state["pitch"]) < 0.5 and abs(s["yawOff"]) < 0.5
              and abs(s["beam"]["cd"] - LAMP["intensityCd"]) < .01 and abs(s["beam"]["rangeCm"] - LAMP["rangeCm"]) < .01
              and s["beam"]["shadows"], **s)
        yield from aim(figure["actor"].get_actor_location() + u.Vector(0, 0, 90))
        yield from shot("unreal-sees-web-lamp")
        state["i"] = ""
        yield from run_for(0.6)
        s = sample("pocket")
        check("pocketed_no_lamp", not any(s["visible"].values()), **s)
        yield from shot("unreal-sees-web-pocket")
        state["i"] = "cup"
        yield from run_for(0.6)
        s = sample("cup")
        check("other_category_no_lamp", not any(s["visible"].values()), **s)
        state["i"], state["pitch"] = "flashlight", 10.0
        yield from run_for(0.6)
        s = sample("look_up")
        check("beam_follows_the_look_pitch", s["visible"]["TorchBeam"] and abs(s["pitch"] - 10.0) < 0.5, **s)
        kept, state["feet"] = state["feet"], None
        feed()
        yield from wait(0.4)
        gone = figure["actor"] is None
        state["feet"], state["pitch"] = kept, -15.0
        feed()  # (the first rows of the new connection)
        yield from wait(0.1)
        s = sample("reconnect")
        check("reconnect_shows_the_lamp_at_once", gone and all(s["visible"].values()), gone=gone, **s)
        state["feet"] = None
        feed()
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if game and pc:
            for name in ("E", "LeftMouseButton"):
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_FLASHLIGHT_SHARED_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_FLASHLIGHT_SHARED_OK")
