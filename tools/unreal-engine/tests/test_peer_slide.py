"""#3044: another player on the courtyard slide (src/slidemovement.js #1414; the web sends nothing new for a ride: its
feet `p` follow slideSample, and src/ghosts.js draws the figure there) on the stock L_Lunden (-WithRhi -FixedFps 20).

Web -> Unreal: the other player's rows come through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) five a
second along tools/unreal-engine/slide-contract.json's ride from the ladder (the web's slideSample), facing east as the
web rider looks. The feed stops at the web's picture times (1.8 s on the deck, 2.2 s in the chute) and the figure must
stand at the last row's feet, shown; our player watches from south of the slide, as tests/peer-slide-web.cjs's camera.
Unreal -> web: our own ride (BP_LundenSlideRide.Begin from beside the ladder) sends its feet in BPC_LundenNetwork's
LocalFrame along the same path: up to the deck's height and back down at the exit.
Writes Saved/PeerSlide3044/result.json; logs LUNDEN_PEER_SLIDE_OK.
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

C = json.loads((REPO / "tools/unreal-engine/slide-contract.json").read_text(encoding="utf-8"))
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerSlide3044"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)
result = {"engine": u.SystemLibrary.get_engine_version(), "checks": {}, "stops": {}, "own": [], "shots": {}}
failures = []
RIDE = C["rides"][0]  # from the ladder's foot
S = C["slide"]
# the watcher (tests/peer-slide-web.cjs uses the same): 0.5 m east of the deck and 4.5 m south of it, eye on the deck
WATCH = (S["x"] + 0.5, S["z"] + 4.5)
TARGET = (S["x"], S["h"] + 0.5, S["z"])  # web x, y, z


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_SLIDE {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def cm(at):
    """web [x, y, z] m -> Unreal (X, Y, Z) cm"""
    return u.Vector(at[0] * 100, at[2] * 100, at[1] * 100)


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_with_tag(editor_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    original = save_isolation.isolate()
    game = pc = None
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS))
        slide = yield from wait_for(lambda: (u.GameplayStatics.get_all_actors_with_tag(game, "slide-ride:courtyard") or [None])[0], "the slide ride")
        peer_class = u.load_class(None, PEER)

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        def half():
            return pawn.capsule_component.get_scaled_capsule_half_height()

        def look_at(point):
            d = point - pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(d.y, d.x)), pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), roll=0))

        def shot(name):
            for _ in range(10):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from wait_for(lambda: picture.is_file() and picture.stat().st_size > 32, name, 15)
            result["shots"][name] = viewport_capture.verify(picture, None)

        yield from wait(2.5)
        watch = cm((WATCH[0], 0.0, WATCH[1]))
        pawn.set_actor_location(u.Vector(watch.x, watch.y, 3 + half()), False, True)
        yield from wait(0.6)
        look_at(cm(TARGET))
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")[:11]
        frame[2] = LOOK

        def row(feet, yaw):
            f = list(frame)
            f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
            f[6] = f"{yaw:.2f}"
            f[8] = "0"
            return "\t".join(["p-slide", "Åkare", *f[2:9], "0", *f[9:]])

        def peer():
            return next((a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-slide"), None)

        def sample(t):
            s = RIDE["samples"]
            return s[min(len(s) - 1, int(round(t / 0.05)))]

        def feed_until(stop):
            """Five rows a second along the web's ride (east: Unreal yaw 0, as the web rider looks), up to `stop` s."""
            t = 0.0
            while t <= stop + 1e-6:
                receiver.call_method("ApplyPeers", ("1\tself\n" + row(cm(sample(t)["at"]), 0.0),))
                yield from wait(0.2)
                t = round(t + 0.2, 3)
            return cm(sample(t - 0.2)["at"])

        # 1. web -> Unreal: the other player rides; stops at the web's picture times
        for name, stop in (("deck", 1.8), ("chute", 2.2)):
            last = yield from feed_until(stop)
            yield from wait(0.5)  # (the figure reaches the last row)
            figure = peer()
            at = figure.get_actor_location() if figure else None
            child = next((c for c in figure.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure"), None) if figure else None
            avatar = child.get_editor_property("child_actor") if child else None
            body = next((c for c in avatar.get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body"), None) if avatar else None
            seen = {"figureHidden": figure.get_editor_property("hidden") if figure else None,
                    "avatarHidden": avatar.get_editor_property("hidden") if avatar else None,
                    "bodyVisible": body.get_editor_property("visible") if body else None,
                    "bodyHiddenInGame": body.get_editor_property("hidden_in_game") if body else None}
            shown = bool(body) and not seen["figureHidden"] and not seen["avatarHidden"] and not seen["bodyHiddenInGame"]
            miss = (at - last).length() if at else None
            anim = {}
            if avatar:
                a = body.get_anim_instance() if body else None
                for k in ("JumpAir", "JumpUp", "JumpTuck"):
                    try:
                        anim[k] = round(float(a.get_editor_property(k)), 3)
                    except Exception:
                        pass
            result["stops"][name] = {"t": stop, "phase": sample(stop)["phase"], "sent": [last.x, last.y, last.z],
                                     "figure": [at.x, at.y, at.z] if at else None, "missCm": miss and round(miss, 2), "anim": anim}
            check(f"peer_{name}", shown and miss is not None and miss < 2, missCm=miss and round(miss, 2), shown=shown, **seen,
                  overGroundCm=at and round(at.z, 1), phase=sample(stop)["phase"])
            yield from shot(f"unreal-sees-web-{name}")
            receiver.call_method("ApplyPeers", ("1\tself",))  # (gone: the next stop starts from the ladder again)
            yield from wait(0.4)

        # the timber (#3044: the web's wood grain), from where tests/peer-slide-web.cjs takes its picture
        ladder = u.Vector(*C["layout"]["ladder"]["unreal"])
        L = C["layout"]["ladder"]["web"]
        spot = cm((L[0] - 1.2, 0.0, L[2] + 1.0))
        pawn.set_actor_location(u.Vector(spot.x, spot.y, 3 + half()), False, True)
        yield from wait(0.6)
        look_at(cm((L[0] + 0.3, S["h"] * 0.7, L[2])))
        yield from shot("unreal-slide-wood")

        # 2. Unreal -> web: our own ride sends its feet along the path
        pawn.set_actor_location(u.Vector(ladder.x - 60, ladder.y, 3 + half()), False, True)
        yield from wait(0.6)
        started = slide.call_method("Begin")
        check("own_ride_starts", bool(started) and slide.get_editor_property("Active"), started=started)
        top = -1e9
        while slide.get_editor_property("Active"):
            rows = network.call_method("LocalFrame").rstrip("\n").split("\n")
            feet = [float(v) for v in rows[3:6]] if len(rows) > 5 else None
            if feet:
                top = max(top, feet[2])
                p = pawn.get_actor_location()
                result["own"].append({"t": round(slide.get_editor_property("Elapsed"), 2), "phase": slide.get_editor_property("Phase"),
                                      "sent": [round(v, 1) for v in feet], "feet": [round(p.x, 1), round(p.y, 1), round(p.z - half(), 1)]})
            yield
        worst = max((math.dist(o["sent"], o["feet"]) for o in result["own"]), default=99)
        check("own_frames_follow", len(result["own"]) > 20 and worst < 1 and top > S["h"] * 100 - 5,
              frames=len(result["own"]), worstCm=round(worst, 2), topCm=round(top, 1), deckCm=S["h"] * 100)
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_SLIDE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_SLIDE_OK")
