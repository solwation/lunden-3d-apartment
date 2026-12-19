"""#2707: another player swimming and diving in Höje å, seen from the ordinary player on the stock L_Lunden (-WithRhi).

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers, the launcher's peers table) as
the web sends a swimmer: its feet on the bed of the local swim reach (export-river-swim.js), moving upstream, then still,
then crouched (the web's `c` while diving), up again and ashore on the far bank; a reconnect while it dives (the receiver
drops it and spawns it again). Checks against tools/unreal-engine/swim-pose.json (the web's src/ghosts.js / avatar.js):
  * on land: not wet, standing (SwimAmt 0, the figure at its feet);
  * swimming: Wet, SwimAmt and StrokeAmt to 1 at the web's eases, BP_LundenAvatar gets them, the figure sunk by the web's
    sink (the clips' water line at the surface, within 2 cm), its head just over the water;
  * treading water when it stops; diving when crouched: DiveAmt 1, sunk to SWIM.dive.eyeOverBed, its head under water;
  * after the reconnect diving at once; ashore standing again (SwimAmt 0, the figure back at its feet).
Our own player watches from the bank, then swims out and dives with Left Ctrl to see the diver under the water, and climbs
out again (river_swim.py / river_dive.py), with pictures from each place.
Writes Saved/PeerSwim2707/result.json and pictures; logs LUNDEN_PEER_SWIM_OK.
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
MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerSwim2707"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
DRY, SURFACE = 0, 1
CLIPS = {c["name"]: c["line"] * 100 for c in POSE["clips"]}

u.AutomationScheduler.set_latent_command_timeout(300)
editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
sky, = u.GameplayStatics.get_all_actors_of_class(editor_world, u.load_class(None, SKY))
sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []
original = save_isolation.isolate()


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_SWIM {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def opposite(v):
    return u.Vector(-v.x, -v.y, -v.z)


def lerp(a, b, t):
    return a + (b - a) * t


@u.AutomationScheduler.add_latent_command
def run():
    game = pc = None
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverSwim"]
        start, end = u.Vector(*spec["startCm"]), u.Vector(*spec["endCm"])
        down, cross = u.Vector(*spec["downstream"]), u.Vector(*spec["crossStream"])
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

        warm = now() + 2.0  # (a cold start compiles pipeline states first)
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

        def shot(name):
            for _ in range(14):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from wait_for(lambda: picture.is_file() and picture.stat().st_size > 32, name, 15)
            result["shots"][name] = viewport_capture.verify(picture, None)

        # our player on the north bank of the reach, looking at the river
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
        state = {"feet": None, "crouch": False, "move": None}  # move: cm/s of feet (upstream swimming)
        upstream_yaw = math.degrees(math.atan2(-down.y, -down.x))

        def feed():
            packet = "1\tself\n" + row("p-swim", state["feet"], upstream_yaw, state["crouch"]) if state["feet"] else "1\tself"
            receiver.call_method("ApplyPeers", (packet,))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-swim"]
            figure["actor"] = found[0] if found else None

        def run_for(seconds):
            """Five rows a second (the web's rate), the feet moving as `state` says, as the launcher writes them."""
            finish = now() + seconds
            while now() < finish:
                if state["move"] is not None and state["feet"] is not None:
                    p = state["feet"] + state["move"] * 0.2
                    state["feet"] = u.Vector(p.x, p.y, bed_at(p))
                feed()
                yield from wait(0.2)

        def bed_at(p):
            return floor(u.Vector(p.x, p.y, water_at(p)), [figure["actor"]] if figure["actor"] else []).z + 2.0

        def peer(name):
            return figure["actor"].get_editor_property(name)

        def avatar():
            return figure["actor"].get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")

        def head():
            body = [c for c in avatar().get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body"][0]
            return body.get_socket_location("head")

        def sample(name):
            a = avatar()
            s = {k: peer(k) for k in ("Wet", "SwimAmt", "StrokeAmt", "DiveAmt", "SwimDy", "SwimWater", "ThroughCm")}
            s.update({"rig": {k: a.get_editor_property(k) for k in ("SwimAmt", "StrokeAmt", "DiveAmt", "HeightScale")},
                      "feetZ": figure["actor"].get_actor_location().z, "headOverWater": head().z - water_at(figure["actor"].get_actor_location())})
            st, dv, sa, scale = s["StrokeAmt"], s["DiveAmt"], s["SwimAmt"], s["rig"]["HeightScale"]
            line = lerp(lerp(CLIPS["tread"], CLIPS["stroke"], st), lerp(CLIPS["diveTread"], CLIPS["diveStroke"], st), dv) * scale
            top = s["SwimWater"] - s["feetZ"] - line
            deep = min(top, POSE["probe"]["eyeOverBed"] * 100 - line)
            s["expectedDy"] = sa * lerp(top, deep, dv) if sa > 1e-3 else 0.0
            result["samples"][name] = s
            return s

        # 1. the other player on the north bank, beside us
        side = bank - down * 220
        state["feet"] = floor(side)
        yield from run_for(1.5)
        s = sample("bank")
        check("bank_standing", not s["Wet"] and s["SwimAmt"] < .01 and abs(s["SwimDy"]) < .5, **s)

        # 2. into the water: swimming upstream in the middle third of the river
        water_spot = middle + cross * 60 - down * 150
        state["feet"] = u.Vector(water_spot.x, water_spot.y, bed_at(water_spot))
        state["move"] = opposite(down) * 50.0
        yield from run_for(2.4)
        s = sample("swim")
        check("swimming", s["Wet"] and s["SwimAmt"] > .99 and s["StrokeAmt"] > .95 and s["DiveAmt"] < .01
              and abs(s["rig"]["SwimAmt"] - s["SwimAmt"]) < .05 and abs(s["SwimDy"] - s["expectedDy"]) < 2
              and -5 < s["headOverWater"] < 45, **s)
        look(head())
        yield from shot("unreal-sees-web-swimming")

        # 3. not stroking: treading water, drifting with the current as a web swimmer does (src/swim.js current)
        state["move"] = down * float(spec["currentCmPerSec"])
        yield from run_for(1.6)
        s = sample("tread")
        check("treading", s["Wet"] and s["StrokeAmt"] < .05 and peer("ThroughCm") < 10 and abs(s["SwimDy"] - s["expectedDy"]) < 2, **s)

        # 4. crouched in the water: diving
        state["crouch"] = True
        yield from run_for(2.0)
        s = sample("dive")
        check("diving", s["Wet"] and s["DiveAmt"] > .97 and abs(s["SwimDy"] - s["expectedDy"]) < 2 and s["headOverWater"] < -30, **s)

        # our player swims out beside the diver and dives too, to see it under the water (W, Left Ctrl)
        look(u.Vector(bank.x, bank.y, ground.z) - cross * 300)
        key("W", True)
        yield from wait_for(lambda: station.get_editor_property("Phase") == SURFACE, "W enters the river", 20)
        yield from wait_for(lambda: abs(station.get_editor_property("LastAcross")) < 140, "out into the river", 20)
        # #3230: on until the water is deep enough to dive (the first metre from the bank is too shallow)
        yield from wait_for(lambda: station.get_editor_property("MaxDepth") > 60, "out where it is deep enough to dive", 20)
        key("W", False)
        key("LeftControl", True)
        yield from wait_for(lambda: station.get_editor_property("Diving") and station.get_editor_property("LookWeight") > .99, "under the surface", 10)
        yield from run_for(0.6)
        look(head() + u.Vector(0, 0, -25))
        yield from run_for(0.4)
        s = sample("dive_seen")
        yield from shot("unreal-sees-web-diving")

        # 5. a reconnect while diving: the receiver drops the player and spawns it again from the next row
        kept = state["feet"]
        state["feet"] = None
        feed()
        yield from wait(0.4)
        gone = figure["actor"] is None
        state["feet"] = kept
        yield from run_for(2.0)
        s = sample("reconnect_dive")
        check("reconnect_dives_again", gone and s["Wet"] and s["DiveAmt"] > .97 and s["headOverWater"] < -30, gone=gone, **s)

        # 6. up again, then ashore on the far bank: standing
        state["crouch"] = False
        yield from run_for(1.6)
        s = sample("surface")
        check("surfaced", s["Wet"] and s["DiveAmt"] < .05 and -5 < s["headOverWater"] < 45, **s)
        key("LeftControl", False)
        far = middle - cross * (spec["bankOffsetCm"][0] + 60) - down * 150
        state["feet"] = floor(far)
        yield from run_for(2.0)
        s = sample("ashore")
        check("ashore_standing", not s["Wet"] and s["SwimAmt"] < .01 and abs(s["SwimDy"]) < .5 and s["headOverWater"] > 120, **s)
        # our player back up the north bank and looking at the other one standing on the far bank
        look(u.Vector(bank.x, bank.y, ground.z + 100))
        key("W", True)
        yield from wait_for(lambda: station.get_editor_property("Phase") == DRY, "back up the bank", 25)
        key("W", False)
        yield from run_for(0.6)
        look(figure["actor"].get_actor_location() + u.Vector(0, 0, 120))
        yield from run_for(0.4)
        yield from shot("unreal-sees-web-ashore")
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if game and pc:
            for name in ("W", "LeftControl"):
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_SWIM_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_SWIM_OK")
