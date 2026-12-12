"""#2698: another player's rod, float and line, and our own on the wire, on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers, the launcher's peers table with
its "fl" rows, unreal/Launcher/PlayerRoom.cs PeerFloat, checked live against the local Worker and the web's own state by
SharedFishTests) as the web sends an angler (`hi: 'rod'`, `fb` [x, y, z, bite]):
  * an older launcher without "fl" rows: nothing in the hand, nothing on the water;
  * the rod in the hand (rod 1, no float): the river's rod model in the figure's hand, no float, no line;
  * the float out: the float on the water at their spot (within the bob) and the line from the rod's tip to it;
  * a bite: the float pulled under (the web's dip × (0.6 + 0.4 sin 22 t));
  * further than the web's remoteDist (60 m) from the camera: neither float nor line;
  * a disconnect drops the figure, the reconnect shows rod and float at once.
Our own player, through the real station: E takes the rod ("r", the web's `hi: 'rod'`), a click casts, the float on the water
is "r,x,y,z,0" at the station's WaterPoint (`fb`), a bite ",1", E reels in ("r") and the rod put down empties the row; the
game's packets on the bridge carry it.
Writes Saved/PeerFishing2698/result.json and pictures; logs LUNDEN_PEER_FISHING_OK.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["riverFishing"]
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerFishing2698"
BRIDGE = OUT / "bridge"
HOME, ROD, FLIGHT, WAIT, BITE = range(5)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}, "frames": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_FISHING {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def hit_of(response):
    if isinstance(response, tuple):
        response = response[-1] if response[0] else None
    data = response.to_tuple() if response else None
    return data if data and data[0] else None


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    game = pc = None
    editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_with_tag(editor_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    original = save_isolation.isolate()
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in BRIDGE.glob("*.csv"):
            old.unlink()
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        station = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "river-fishing:station"), "No fishing station", 60))[0]
        pc = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS))

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        warm = now() + 2.0
        yield from wait_for(lambda: now() >= warm, "The game did not warm up", 240)
        hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
        yield from wait_for(lambda: hands[0].get_editor_property("HomeReady") and station.get_editor_property("KeepLoaded"),
                            "The hand and the kept catches", 120)

        def press(name):
            bound = u.Key()
            bound.import_text(name)
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
            yield from wait_for(lambda: pc.is_input_key_down(bound), name + " down", 10)
            yield
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
            yield from wait_for(lambda: not pc.is_input_key_down(bound), name + " up", 10)
            yield from wait(0.4)

        def look(at_point):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at_point))

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        def stand(where, top=150):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(where.x, where.y, ground(where, top).z + half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from wait(0.4)

        def shot(name):
            yield from wait(0.3)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)

        home, spot = u.Vector(*SPEC["homeCm"]), u.Vector(*SPEC["castSpotCm"])
        stance = spot - u.Vector(0, 435, -65)
        yield from stand(stance)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").split("\n")
        result["frames"]["empty_hand"] = frame
        check("frame_has_fishing_row", len(frame) == 15 and frame[13] == "", rows=len(frame), fishing=frame[13:])
        base = frame[:11]
        base[2] = LOOK

        # the web angler three metres along the bank from us, facing the river
        along = u.Vector(1, 0, 0)
        peer_feet = ground(stance + along * 300)
        water = u.Vector(spot.x + 300, spot.y, spot.z)
        state = {"feet": peer_feet, "fl": None}
        towards = water - peer_feet
        face = math.degrees(math.atan2(towards.y, towards.x))

        def packet():
            if state["feet"] is None:
                return "1\tself"
            f = list(base)
            f[3:6] = [f"{v:.2f}" for v in (state["feet"].x, state["feet"].y, state["feet"].z)]
            f[6] = f"{face:.2f}"
            lines = ["1\tself", "\t".join(["p-fish", "Fiskare", *f[2:9], "0", *f[9:11]])]
            if state["fl"] is not None:
                lines.append("fl\tp-fish\t" + state["fl"])
            return "\n".join(lines)

        peer_class = u.load_class(None, PEER)
        figure = {"actor": None}

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-fish"]
            figure["actor"] = found[0] if found else None

        def run_for(seconds):
            finish = now() + seconds
            while now() < finish:
                feed()
                yield from wait(0.2)

        def component(name):
            return next(c for c in figure["actor"].get_components_by_class(u.SceneComponent) if c.get_name() == name)

        def sample(name):
            s = {}
            for part in ("FishRod", "FishFloat", "FishLine"):
                c = component(part)
                mesh = c.get_editor_property("static_mesh")
                loc = c.get_world_location()
                s[part] = {"visible": c.is_visible(), "mesh": mesh.get_name() if mesh else None, "at": [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)],
                           "scaleZ": round(c.get_world_scale().z, 3)}
            result["samples"][name] = s
            return s

        def fl(shown, at, bite, rod):
            return f"{1 if shown else 0}\t{at.x:.1f}\t{at.y:.1f}\t{at.z:.1f}\t{1 if bite else 0}\t{1 if rod else 0}"

        # 1. an older launcher without "fl" rows
        yield from run_for(1.0)
        s = sample("old_launcher")
        check("old_launcher_empty_handed", not any(s[p]["visible"] for p in s), **s)

        # 2. the rod in the hand, nothing on the water
        state["fl"] = fl(False, u.Vector(0, 0, 0), False, True)
        yield from run_for(0.8)
        s = sample("rod")
        rod_mesh = station.get_editor_property("Rod").static_mesh_component.static_mesh.get_name()
        check("rod_in_hand", s["FishRod"]["visible"] and s["FishRod"]["mesh"] == rod_mesh and not s["FishFloat"]["visible"]
              and not s["FishLine"]["visible"], rod_mesh=rod_mesh, **s)

        # 3. the float out on the water
        state["fl"] = fl(True, water, False, True)
        yield from run_for(0.8)
        s = sample("float")
        fz = s["FishFloat"]["at"][2]
        float_mesh = station.get_editor_property("Float").static_mesh_component.static_mesh.get_name()
        check("float_on_the_water", s["FishFloat"]["visible"] and s["FishFloat"]["mesh"] == float_mesh
              and math.hypot(s["FishFloat"]["at"][0] - water.x, s["FishFloat"]["at"][1] - water.y) < 1
              and abs(fz - water.z) <= SPEC["bite"]["bobCm"] + .1, water=[water.x, water.y, water.z], **s)
        rod_c = component("FishRod")
        tip = rod_c.get_world_location() + rod_c.get_forward_vector() * SPEC["rodTipCm"]
        line_len = (u.Vector(*s["FishFloat"]["at"]) - tip).length()
        check("line_from_tip_to_float", s["FishLine"]["visible"] and abs(s["FishLine"]["scaleZ"] * 100 - line_len) < 3,
              expected=line_len, **s)
        # (the picture: from the bank two metres up-stream of the float, the rod, the line and the float in view)
        yield from stand(water + u.Vector(-150, -330, 0))
        look(water * 0.7 + tip * 0.3)
        yield from wait(0.3)
        yield from shot("unreal-sees-web-float")

        # 4. a bite: pulled under
        state["fl"] = fl(True, water, True, True)
        lowest = 1e9
        finish = now() + 1.2
        while now() < finish:
            feed()
            lowest = min(lowest, component("FishFloat").get_world_location().z)
            yield
        dip = SPEC["bite"]["dipCm"]
        check("bite_pulls_under", lowest <= water.z - 0.6 * dip + SPEC["bite"]["bobCm"] + .1, lowest=lowest, water=water.z, dip=dip)
        look(water)
        yield from shot("unreal-sees-web-bite")
        yield from stand(stance)

        # 5. further than 60 m from the camera: neither float nor line
        state["fl"] = fl(True, water, False, True)
        yield from stand(water + u.Vector(0, -7000, 200))
        yield from run_for(0.6)
        s = sample("far")
        check("far_float_hidden", not s["FishFloat"]["visible"] and not s["FishLine"]["visible"], **s)
        yield from stand(stance)

        # 6. a disconnect drops the figure; the reconnect shows rod and float at once
        kept, state["feet"] = state["feet"], None
        feed()
        yield from wait(0.4)
        gone = figure["actor"] is None
        state["feet"] = kept
        yield from run_for(0.6)
        s = sample("reconnect")
        check("reconnect_fishes_again", gone and s["FishRod"]["visible"] and s["FishFloat"]["visible"] and s["FishLine"]["visible"], gone=gone, **s)
        state["feet"] = None
        feed()

        # 7. our own: E takes the rod
        under = ground(home + u.Vector(0, 110, 0), 120)  # (below the road bridge's deck, as test_river_fishing)
        yield from stand(under, 20)
        look(station.get_editor_property("Rod").get_actor_bounds(False)[0])
        yield from wait(0.2)
        yield from press("E")
        if station.get_editor_property("Phase") != ROD:  # (as test_river_fishing: aim at the rod's origin once more)
            look(station.get_editor_property("Rod").get_actor_location())
            yield from wait(0.2)
            yield from press("E")
        frame = network.call_method("LocalFrame").split("\n")
        result["frames"]["rod"] = frame
        check("own_rod_on_the_wire", station.get_editor_property("Phase") == ROD and len(frame) == 15 and frame[13] == "r",
              phase=station.get_editor_property("Phase"), fishing=frame[13:])
        # a click casts: on the water "r,x,y,z,0"
        yield from stand(stance)
        look(spot)
        yield from wait(0.2)
        yield from press("LeftMouseButton")
        yield from wait_for(lambda: station.get_editor_property("Phase") == WAIT, "The float did not land", 10)
        yield from wait(0.3)
        point = station.get_editor_property("WaterPoint")
        frame = network.call_method("LocalFrame").split("\n")
        result["frames"]["float"] = frame
        sent = frame[13].split(",") if len(frame) == 15 else []
        check("own_float_on_the_wire", len(sent) == 5 and sent[0] == "r" and sent[4] == "0"
              and all(abs(float(a) - b) < .01 for a, b in zip(sent[1:4], (point.x, point.y, point.z))), sent=sent, point=[point.x, point.y, point.z])
        # the packet the game writes to the bridge carries it: consumed as the launcher does (PlayerBridge deletes each
        # game-*.csv it reads), the game writes its next presence frame (SyncPresence, which BeginPlay's timer runs when the
        # game starts with a bridge; this PIE configured it later, so it is called here)
        seen_packets = []
        finish = now() + 4.0
        while now() < finish and not any(("r," + sent[1]) in p for p in seen_packets):
            for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
                try:
                    raw = f.read_bytes()
                    f.unlink()
                except OSError:
                    continue
                seen_packets.append(raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace"))
            network.call_method("SyncPresence")
            yield
        written = [p for p in seen_packets if sent and ("r," + sent[1]) in p]
        result["frames"]["packet"] = written[-1] if written else None
        check("own_float_in_the_bridge_packet", bool(written), packets=len(seen_packets))
        # a bite: ",1"
        station.call_method("SetPhase", (BITE,))
        yield from wait(0.2)  # (ShareFloat sets the row on the station's next tick)
        frame = network.call_method("LocalFrame").split("\n")
        check("own_bite_on_the_wire", len(frame) == 15 and frame[13].endswith(",1"), fishing=frame[13:])
        station.call_method("SetPhase", (WAIT,))
        # E reels in: "r"; the rod put down: ""
        yield from press("E")
        frame = network.call_method("LocalFrame").split("\n")
        check("own_reel_on_the_wire", station.get_editor_property("Phase") == ROD and frame[13] == "r", fishing=frame[13:])
        station.call_method("PutRod")
        yield from wait(0.3)
        frame = network.call_method("LocalFrame").split("\n")
        check("own_rod_down_on_the_wire", frame[13] == "", fishing=frame[13:])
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
            u.log_error("LUNDEN_PEER_FISHING_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_FISHING_OK")
