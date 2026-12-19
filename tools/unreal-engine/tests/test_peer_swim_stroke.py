"""#3036: another swimmer's stroke with the jump button, its crawl tempo and its diving mask, seen from the ordinary player on
the stock L_Lunden (-WithRhi), and our own stroke as the others see it.

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) as the web sends a swimmer
(test_peer_swim.py's rows, five a second). Checks against tools/unreal-engine/swim-pose.json (src/ghosts.js / avatar.js):
  * the crawl's clock (StrokeTime) runs at clamp(speed through the water / SWIM.speed, rate): 1 at SWIM.speed, the clamp's
    0.6 slowly, 110 / 90 faster; no stroke is seen in ordinary swimming;
  * one row whose step jumps the speed through the water (a web stroke) starts one stroke: KickT from 0, KickAmt to 1
    (kickMix), BP_LundenAvatar gets them; a second jump within kick.again does not restart it; the hands sweep out to the sides as the web's (#3228);
  * crouched in the water the diving mask is shown on the look's head bone, and hidden again at the surface; a stroke
    under the water as well;
  * our own stroke (Space while swimming, #3035) as the web sees it: our pawn's motion over the room's row interval jumps
    by more than kick.jump to over kick.over m/s through the water (ghosts.js), plain swimming does not.
Writes Saved/PeerSwimStroke3036/result.json and pictures; logs LUNDEN_PEER_SWIM_STROKE_OK.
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

POSE = json.loads((REPO / "tools/unreal-engine/swim-pose.json").read_text(encoding="utf-8"))
K = POSE["kick"]
MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerSwimStroke3036"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
DRY, SURFACE = 0, 1
STROKE_S = {c["name"]: c["seconds"] for c in POSE["clips"]}["stroke"]

u.AutomationScheduler.set_latent_command_timeout(300)
editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
sky, = u.GameplayStatics.get_all_actors_of_class(editor_world, u.load_class(None, SKY))
sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []
original = save_isolation.isolate()


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_SWIM_STROKE {name}: {'ok' if ok else 'FAILED'} {detail}")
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


@u.AutomationScheduler.add_latent_command
def run():
    game = pc = None
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverSwim"]
        start, end = u.Vector(*spec["startCm"]), u.Vector(*spec["endCm"])
        down, cross = u.Vector(*spec["downstream"]), u.Vector(*spec["crossStream"])
        cur = float(spec["currentCmPerSec"])
        span = (end - start).dot(down)
        middle = start + (end - start) * .45
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS))
        station = yield from wait_for(lambda: (u.GameplayStatics.get_all_actors_with_tag(game, "river-swim:local") or [None])[0], "No swim reach")

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        warm = now() + 2.0
        yield from wait_for(lambda: now() >= warm, "The game did not warm up", 240)

        def water_at(p):
            return start.z + ((p - start).dot(down) / span) * (end.z - start.z)

        def floor(point, ignore=()):
            hit = u.SystemLibrary.line_trace_single_by_profile(game, point + u.Vector(0, 0, 300), point - u.Vector(0, 0, 600), "Pawn", False,
                                                               [pawn, *ignore], u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
            parts = hit.to_tuple() if hit else None
            if not parts or not parts[0]:
                raise RuntimeError(f"No floor at {point}")
            return parts[5]

        def look(at_point):
            d = at_point - pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(d.y, d.x)),
                                              pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), roll=0))

        def key(name, down_):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1" if down_ else f"Input.-key {name}", pc)

        def shot(name, frames=14):
            for _ in range(frames):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from wait_for(lambda: picture.is_file() and picture.stat().st_size > 32, name, 15)
            result["shots"][name] = viewport_capture.verify(picture, None)

        bank = middle + cross * (spec["bankOffsetCm"][1] + 45)
        ground = floor(bank)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(ground.x, ground.y, ground.z + half + 3), False, True)
        yield from wait(0.6)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")[:11]
        frame[2] = LOOK

        def row(pid, feet, yaw, crouch):
            f = list(frame)
            f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
            f[6] = f"{yaw:.2f}"
            f[8] = "1" if crouch else "0"
            return "\t".join([pid, "Simmare", *f[2:9], "0", *f[9:]])

        peer_class = u.load_class(None, PEER)
        figure = {"actor": None}
        state = {"feet": None, "crouch": False, "through": None}  # through: cm/s upstream through the water
        upstream_yaw = math.degrees(math.atan2(-down.y, -down.x))

        def bed_at(p):
            return floor(u.Vector(p.x, p.y, water_at(p)), [figure["actor"]] if figure["actor"] else []).z + 2.0

        def feed(extra=0.0):
            if state["through"] is not None and state["feet"] is not None:  # the feet move upstream at `through` less the current
                p = state["feet"] - down * ((state["through"] - cur) * 0.2 + extra)
                state["feet"] = u.Vector(p.x, p.y, bed_at(p))
            packet = "1\tself\n" + row("p-swim", state["feet"], upstream_yaw, state["crouch"]) if state["feet"] else "1\tself"
            receiver.call_method("ApplyPeers", (packet,))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-swim"]
            figure["actor"] = found[0] if found else None

        def peer(name):
            return figure["actor"].get_editor_property(name)

        def avatar():
            return figure["actor"].get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")

        def spread():
            """The hands' distance across the figure (the look's Figure: web rig, +X its left), cm."""
            fig = avatar().get_editor_property("Look").get_editor_property("Figure")
            x = [fig.get_socket_transform(h, u.RelativeTransformSpace.RTS_COMPONENT).translation.x for h in ("handL", "handR")]
            return abs(x[0] - x[1])

        def head():
            body = [c for c in avatar().get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body"][0]
            return body.get_socket_location("head")

        kicked = {"seen": False}

        def run_for(seconds, watch_kick=False):
            finish = now() + seconds
            while now() < finish:
                feed()
                t = now() + 0.2
                while now() < t:
                    if watch_kick and peer("Kicked"):
                        kicked["seen"] = True
                    yield
            yield

        def clock_rate(seconds):
            """StrokeTime's rate against game time (unwrapped over the clip's length)."""
            a, t0, total = peer("StrokeTime"), now(), 0.0
            finish = t0 + seconds
            while now() < finish:
                feed()
                t = now() + 0.2
                while now() < t:
                    yield
                    b = peer("StrokeTime")
                    total += (b - a) % STROKE_S
                    a = b
            return total / (now() - t0)

        # 1. into the water, swimming upstream at SWIM.speed through the water: the crawl at its own pace, no stroke seen
        spot = middle + cross * 60 - down * 150
        state["feet"] = u.Vector(spot.x, spot.y, bed_at(spot))
        state["through"] = POSE["speed"] * 100
        yield from run_for(2.4, True)
        rate = yield from clock_rate(1.6)
        av = avatar()
        check("crawl_at_speed", peer("Wet") and abs(rate - 1.0) < 0.08 and not kicked["seen"] and peer("KickAmt") == 0
              and abs(av.get_editor_property("StrokeTime") - peer("StrokeTime")) < 0.2, rate=rate, through=peer("ThroughCm"),
              swimSpeed=peer("SwimSpeed"), kicked=kicked["seen"])
        state["feet"] = u.Vector(spot.x, spot.y, bed_at(spot))  # (back downstream, so it stays in the reach)
        state["through"] = 40.0
        yield from run_for(1.4, True)
        slow = yield from clock_rate(1.6)
        state["feet"] = u.Vector(spot.x, spot.y, bed_at(spot))  # (back downstream, so it stays in the reach)
        state["through"] = 110.0
        yield from run_for(1.4, True)
        fast = yield from clock_rate(1.6)
        check("crawl_tempo_follows_speed", peer("Wet") and abs(slow - POSE["rate"][0]) < 0.06 and abs(fast - 110 / (POSE["speed"] * 100)) < 0.08
              and not kicked["seen"], slow=slow, fast=fast, kicked=kicked["seen"])

        # 2. one row with a stroke: the speed through the water jumps (one web stroke carries ~0.5 m in its first 0.2 s)
        near = middle + cross * 90 + down * 200
        state["feet"] = u.Vector(near.x, near.y, bed_at(near))  # (back downstream, near our bank, swimming towards us)
        state["through"] = POSE["speed"] * 100
        yield from run_for(1.6)
        crawl = []
        for _ in range(20):  # (the crawl's widest over a second)
            yield
            crawl.append(spread())
        look(head() + u.Vector(0, 0, -20))
        feed(50.0)
        yield from wait_for(lambda: peer("Kicked"), "the stroke was not seen", 5)
        yield from wait(0.2)
        av = avatar()
        mid = {"spread": spread(), "crawlSpread": max(crawl), "KickT": peer("KickT"), "KickAmt": peer("KickAmt"), "rigKickAmt": av.get_editor_property("KickAmt"),
               "rigKickT": av.get_editor_property("KickT"), "through": peer("ThroughCm")}
        yield from shot("unreal-sees-web-stroke", 1)
        feed(50.0)  # a second jump inside kick.again: the stroke goes on
        yield
        yield
        again = peer("KickT")
        # (#3228: the hands sweep out to the sides, the web's ~1 m apart 0.25 s in against the crawl's 50 cm)
        check("stroke_starts", mid["KickAmt"] > .9 and abs(mid["rigKickAmt"] - mid["KickAmt"]) < .15 and mid["KickT"] < .4
              and mid["spread"] > 80 and mid["crawlSpread"] < 65 and again > mid["KickT"], again=again, **mid)
        yield from run_for(1.0)
        check("stroke_ends", peer("KickAmt") == 0 and peer("KickT") > K["time"], KickT=peer("KickT"), KickAmt=peer("KickAmt"))

        # 3. crouched: diving with the mask on the look's head bone; our player dives beside it (Left Ctrl)
        deep = middle + cross * 60 + down * 100
        state["feet"] = u.Vector(deep.x, deep.y, bed_at(deep))
        state["crouch"] = True
        state["through"] = 30.0
        yield from run_for(2.0)
        mask = figure["actor"].get_editor_property("DiveMask")
        fig = av.get_editor_property("Look").get_editor_property("Figure")
        parent = mask.get_attach_parent()
        gap = (mask.get_world_location() - fig.get_socket_location("head")).length()
        check("mask_on_diving", peer("Masked") and mask.is_visible() and parent == fig and str(mask.get_attach_socket_name()) == "head"
              and gap < 1.0 and peer("DiveAmt") > .97, parent=str(parent.get_name() if parent else None),
              socket=str(mask.get_attach_socket_name()), gap=gap, masked=peer("Masked"), wet=peer("Wet"), visible=mask.is_visible(),
              dive=peer("DiveAmt"), crouch=peer("Crouch"))
        look(u.Vector(bank.x, bank.y, ground.z) - cross * 300)
        key("W", True)
        yield from wait_for(lambda: station.get_editor_property("Phase") == SURFACE, "W enters the river", 20)
        yield from wait_for(lambda: abs(station.get_editor_property("LastAcross")) < 140, "out into the river", 20)
        yield from wait_for(lambda: station.get_editor_property("MaxDepth") > 60, "out where it is deep enough to dive", 20)
        key("W", False)
        key("LeftControl", True)
        try:
            yield from wait_for(lambda: station.get_editor_property("Diving") and station.get_editor_property("LookWeight") > .99, "under the surface", 30)
        except RuntimeError:
            raise RuntimeError("under the surface: " + str({k: station.get_editor_property(k) for k in ("Phase", "Depth", "MaxDepth", "Diving", "DiveWant", "LookWeight", "LastAcross")}))
        yield from run_for(0.6)
        look(head() + u.Vector(0, 0, -15))
        yield from run_for(0.4)
        yield from shot("unreal-sees-web-diving")
        feed(50.0)
        yield from wait_for(lambda: peer("Kicked") and peer("KickT") < .3, "the stroke under the water was not seen", 5)
        yield from wait(0.12)
        check("dive_stroke", peer("KickAmt") > .9 and peer("DiveAmt") > .97, KickT=peer("KickT"), KickAmt=peer("KickAmt"))
        yield from shot("unreal-sees-web-dive-stroke", 1)

        # 4. up again: the mask off
        state["crouch"] = False
        yield from run_for(1.6)
        check("mask_off_at_surface", not peer("Masked") and not mask.is_visible(), masked=peer("Masked"))
        key("LeftControl", False)

        # 5. our own stroke as the others see it: our pawn's motion over the room's row interval through the water (ghosts.js)
        yield from wait(1.5)

        def through_samples(seconds, press_at=None):
            out_, last, t_last, pressed = [], pawn.get_actor_location(), now(), False
            finish = now() + seconds
            while now() < finish:
                if press_at is not None and not pressed and now() >= finish - seconds + press_at:
                    key("SpaceBar", True)
                    pressed = True
                yield
                if pressed:
                    key("SpaceBar", False)
                if now() - t_last >= 1 / 6:
                    p = pawn.get_actor_location()
                    v = (p - last) * (1 / (now() - t_last)) - down * cur
                    out_.append(math.hypot(v.x, v.y))
                    last, t_last = p, now()
            return out_

        still = yield from through_samples(1.0)
        kick = yield from through_samples(1.2, 0.2)

        def seen(samples):
            eased, hits = samples[0] if samples else 0.0, 0
            for sp in samples:
                if sp <= K["far"] * 100 and sp > K["over"] * 100 and sp - eased > K["jump"] * 100:
                    hits += 1
                eased += (sp - eased) * min(1, (1 / 6) * K["ease"])
            return hits
        check("own_stroke_seen_by_others", seen(kick) >= 1 and seen(still) == 0 and station.get_editor_property("Kicks") >= 1,
              still=[round(v) for v in still], kick=[round(v) for v in kick], kicks=station.get_editor_property("Kicks"))
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if game and pc:
            for name in ("W", "LeftControl", "SpaceBar"):
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_SWIM_STROKE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_SWIM_STROKE_OK")
