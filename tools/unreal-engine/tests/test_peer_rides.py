"""#2704: other players on bicycles and e-scooters, and our own ride on the wire, on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers, the launcher's peers table with
its "v" rows, unreal/Launcher/PlayerRoom.cs PeerRide) as the web sends a rider (main.js `bk` / `sc`):
  * an older launcher without "v" rows: standing as before, no vehicle;
  * on a bicycle (kind 1): the ghost bike (src/ghostprops.js ghostBike, build_peer_rides.py's template; #3045: its frame
    cut from the turning parts) under it, bike and
    body turned to the bike's heading, not the look; seated (pose 1) with the hips lifted to the saddle (bikeSeat 0.86 m
    over REST.avatarSeat, scaled with the figure); its legs do not walk while it moves;
  * turning: the bike follows the new heading; on an e-scooter (kind 2): the scooter model instead, standing on the deck,
    #3040: the hands toward its grips (ghosts.js poseScooter, scooter-contract.json peerHands, through the look's gym
    hands; the upright body leaves them some 20 cm over the grips until the lowered hips and lean of #3045);
  * off (kind 0): on its feet again, facing its look; a disconnect while riding drops the figure, the reconnect shows it on
    the bike at once.
#3045 (ghosts.js poseBike, bikeride.js stepBikeRide, main.js ringBell): the cyclist's hands on the grips (peer_gym.py row
10), the bike's wheels, crank and pedals turning while it rolls (peer_ride.py RideParts), bike and rider leaning into a
right-hand curve (top toward the right), another player's bell at its head (shared room ReadMouth "snd ... bell" ->
BPC_LundenNetworkPeers.BellPeer) and our own bell on B while riding (RingBell: heard and sent as "bell").
#3040: a standing player holding the screwdriver ("i" row 'tool', held_kinds.py) shows the tool proxy in the hand.
Our own player: the same scooter as a remote rider stands on (the web reserves no seat), E mounts it, the game's frame
carries "s,<heading>" (main.js `sc`), turning changes it, E gets off and the row is empty again.
Writes Saved/PeerRides2704/result.json and pictures; logs LUNDEN_PEER_RIDES_OK.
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
BIKE_HANDS = json.loads((REPO / "tools/unreal-engine/bicycle-contract.json").read_text(encoding="utf-8"))["peer"]["hands"]
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
PIVOTS = ("RidePivotRear", "RidePivotFront", "RidePivotCrank", "RidePivotPedalUp", "RidePivotPedalDown")
SCOOTER_HANDS = json.loads((REPO / "tools/unreal-engine/scooter-contract.json").read_text(encoding="utf-8"))["peerHands"]
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
RIDES = MEASUREMENTS["interaction"]["peerRides"]
SCOOTERS = MEASUREMENTS["interaction"]["scooters"]
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerRides2704"
BRIDGE = OUT / "bridge"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(360)
editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
sky, = u.GameplayStatics.get_all_actors_with_tag(editor_world, "lunden:sky")
sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                           "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}, "frames": {}}
failures = []
original = save_isolation.isolate()


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_RIDES {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def turn(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def hit_of(response):
    if isinstance(response, tuple):
        response = response[-1] if response[0] else None
    data = response.to_tuple() if response else None
    return data if data and data[0] else None


@u.AutomationScheduler.add_latent_command
def run():
    game = pc = None
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        yield from wait_for(lambda: len(u.GameplayStatics.get_all_actors_with_tag(game, "scooter:controller")) == len(SCOOTERS["scooters"]),
                            "No scooters", 60.0)
        pc = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS))
        templates = {tag: u.GameplayStatics.get_all_actors_with_tag(game, tag) for tag in ("peer-ride:bike", "peer-ride:scooter")}
        check("templates_in_level", all(len(v) == 1 and v[0].get_editor_property("hidden") for v in templates.values()),
              found={k: len(v) for k, v in templates.items()})

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        warm = now() + 2.0  # (a cold start compiles pipeline states first)
        yield from wait_for(lambda: now() >= warm, "The game did not warm up", 240)

        def key(name, down_):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1" if down_ else f"Input.-key {name}", pc)

        def press(name, seconds):
            key(name, True)
            try:
                yield from wait(seconds)
            finally:
                key(name, False)

        def look(at_point, pitch_offset=0.0):
            d = at_point - pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(d.y, d.x)),
                                              pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))) + pitch_offset, roll=0))

        def shot(name, tick=None):
            """`tick` (#3045): called every 0.2 s while the picture is taken, so a moving rider keeps moving."""
            if not RHI:
                return
            if tick:
                tick()
            yield from wait(0.2 if tick else 0.3)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            if tick:
                finish = time.monotonic() + 20
                while not (path.is_file() and path.stat().st_size > 24) and time.monotonic() < finish:
                    tick()
                    yield from wait(0.2)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)

        # (#3040: the scooters' E pick boxes round the stem block the visibility channel; they are no obstacle)
        picks = list(u.GameplayStatics.get_all_actors_of_class(game, u.TriggerBox))

        def free(origin, direction, length):
            data = hit_of(u.SystemLibrary.sphere_trace_single(game, origin + u.Vector(0, 0, 50), origin + u.Vector(0, 0, 50) + direction * length,
                                                              32, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn, *picks], u.DrawDebugTrace.NONE, True))
            return data[3] if data else length

        # a scooter with room behind it (to stand and mount) and beside it (to get off): our player behind it
        best = None
        for row in SCOOTERS["scooters"]:
            home = u.Vector(*row["home"])
            ahead = u.Vector(math.cos(math.radians(row["yaw"])), math.sin(math.radians(row["yaw"])), 0)
            behind = free(home - ahead * 60, ahead * -1, 240) + 60
            ahead_run = free(home + ahead * 60, ahead, 600)
            result.setdefault("room", {})[row["id"]] = [round(behind), round(ahead_run)]
            if behind > 200 and (best is None or ahead_run > best[0]):
                best = (ahead_run, row, ahead)
        if best is None:
            raise RuntimeError(f"no scooter with room behind it: {result['room']}")
        _, row, ahead = best
        home = u.Vector(*row["home"])
        result["scooter"] = {"id": row["id"], "home": row["home"], "yaw": row["yaw"]}
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(home - ahead * 130 + u.Vector(0, 0, half + 12), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(0.6)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").split("\n")  # (no rstrip: the last rows may be empty)
        result["frames"]["standing"] = frame
        check("frame_has_ride_row", len(frame) >= 13 and frame[12] == "", rows=len(frame), ride=frame[12:] if len(frame) > 12 else None)
        base = frame[:11]
        base[2] = LOOK

        # the other player beside the scooter, two metres to its right, moving slowly along its heading
        right = u.Vector(-ahead.y, ahead.x, 0)
        state = {"feet": home + right * 200, "look": row["yaw"] + 90.0, "ride": None, "move": u.Vector(0, 0, 0), "v": True, "held": ""}

        def floor(point):
            data = hit_of(u.SystemLibrary.line_trace_single_by_profile(game, point + u.Vector(0, 0, 300), point - u.Vector(0, 0, 600), "Pawn", False,
                                                                       [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else point

        def packet():
            if state["feet"] is None:
                return "1\tself"
            f = list(base)
            feet = floor(state["feet"])
            f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
            f[6] = f"{state['look']:.2f}"
            lines = ["1\tself", "\t".join(["p-ride", "Cyklist", *f[2:9], "0", *f[9:11]])]
            if state["v"]:
                kind, yaw = state["ride"] or (0, 0.0)
                lines.append(f"v\tp-ride\t{kind}\t{yaw:.3f}")
            lines.append(f"i\tp-ride\t{state['held']}")  # (#3040: the launcher writes both rows for every figure)
            lines.append("gx\tp-ride\t0\t0")
            return "\n".join(lines)

        peer_class = u.load_class(None, PEER)
        figure = {"actor": None}

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-ride"]
            figure["actor"] = found[0] if found else None

        def run_for(seconds):
            """Five rows a second (the web's rate), as the launcher writes them."""
            finish = now() + seconds
            while now() < finish:
                if state["feet"] is not None:
                    state["feet"] = state["feet"] + state["move"] * 0.2
                feed()
                yield from wait(0.2)

        def component(name):
            return next(c for c in figure["actor"].get_components_by_class(u.SceneComponent) if c.get_name() == name)

        def avatar():
            return component("Figure").get_editor_property("child_actor")

        def sample(name):
            a, peer = avatar(), figure["actor"]
            s = {k: peer.get_editor_property(k) for k in ("RideKind", "RideYaw", "RideLift", "RideWheel", "RideCrank", "RideCrankRate", "RideRoll")}
            s["pivots"] = {n: round(component(n).get_editor_property("relative_rotation").pitch, 2) for n in PIVOTS}
            s["partsShown"] = all(component(n.replace("Pivot", "Part")).is_visible() for n in PIVOTS)
            bike_up, bike_right = component("RideBike").get_up_vector(), component("RideBike").get_right_vector()
            s["bikeTilt"] = round(bike_up.dot(u.Vector(-math.sin(math.radians(s["RideYaw"])), math.cos(math.radians(s["RideYaw"])), 0)), 4)  # (> 0: the top leans right)
            s["pedalLevel"] = round(math.degrees(component("RidePivotPedalUp").get_world_rotation().quaternion().angular_distance(
                component("RideBike").get_world_rotation().quaternion())), 2)  # (the pedals stay level on the turning crank)
            s["figureRoll"] = round(component("Figure").get_world_rotation().roll, 2)
            s.update({"pose": a.get_editor_property("Pose"), "speed": a.get_editor_property("Speed"), "heightScale": a.get_editor_property("HeightScale"),
                      "figureZ": component("Figure").get_editor_property("relative_location").z,
                      "figureYaw": component("Figure").get_world_rotation().yaw, "actorYaw": peer.get_actor_rotation().yaw})
            for part in ("RideBike", "RideScooter"):
                c = component(part)
                mesh = c.get_editor_property("static_mesh")
                s[part] = {"visible": c.is_visible(), "mesh": mesh.get_name() if mesh else None, "yaw": c.get_world_rotation().yaw}
            look_ = next(c for c in a.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            body = look_.get_editor_property("Figure")
            got = [body.get_socket_transform(b, u.RelativeTransformSpace.RTS_COMPONENT).translation for b in ("handL", "handR")]
            want = [u.Vector(*(BIKE_HANDS if s["RideKind"] == 1 else SCOOTER_HANDS)[k]) for k in ("left", "right")]
            s["gymAlpha"] = look_.get_editor_property("GymAlpha")
            s["gripError"] = [round((g - w).length(), 2) for g, w in zip(got, want)]
            s["hands"] = [[round(v, 1) for v in g.to_tuple()] for g in got]
            held = component("HeldItem")
            mesh = held.get_editor_property("static_mesh")
            s["held"] = {"visible": held.is_visible(), "mesh": mesh.get_name() if mesh else None}
            result["samples"][name] = s
            return s

        def watch(seconds=0.6):
            look(figure["actor"].get_actor_location() + u.Vector(0, 0, 90))
            yield from wait(seconds)

        # 1. an older launcher without "v" rows: just standing
        state["v"] = False
        yield from run_for(1.2)
        s = sample("old_launcher")
        check("old_launcher_standing", s["RideKind"] == 0 and not s["RideBike"]["visible"] and not s["RideScooter"]["visible"] and abs(s["figureZ"]) < .5, **s)

        # 1b. #3040: holding the screwdriver ('tool'): the proxy in the hand, the hands not on any grip
        state["held"] = "tool"
        yield from run_for(1.0)
        s = sample("screwdriver")
        check("screwdriver_in_hand", s["held"]["visible"] and s["held"]["mesh"] == "SM_LundenHeld_tool" and s["gymAlpha"] == 0, **s)
        yield from watch()
        yield from shot("unreal-sees-screwdriver")
        state["held"] = ""

        # 2. on a bicycle heading 30 degrees off the scooter, looking elsewhere, rolling along
        state.update({"v": True, "ride": (1, row["yaw"] + 30.0)})
        bike_dir = u.Vector(math.cos(math.radians(row["yaw"] + 30.0)), math.sin(math.radians(row["yaw"] + 30.0)), 0)
        state["move"] = bike_dir * 120.0
        yield from run_for(1.4)
        s = sample("bike")
        lift = RIDES["bike"]["liftCm"] * s["heightScale"]
        check("bike_shown", s["RideKind"] == 1 and s["RideBike"]["visible"] and s["RideBike"]["mesh"] == "SM_LundenPeerBike_fixed"
              and not s["RideScooter"]["visible"], **s)
        check("bike_heading", turn(s["RideBike"]["yaw"], row["yaw"] + 30.0) < 1 and turn(s["figureYaw"], row["yaw"] + 30.0) < 1, **s)
        check("cyclist_seated", s["pose"] == 1 and abs(s["figureZ"] - lift) < 1 and s["speed"] < 1, expectedLift=lift, **s)
        # #3045: the hands on the grips (row 10), the wheels and crank turning as it rolls
        check("cyclist_hands_on_grips", s["gymAlpha"] == 1 and max(s["gripError"]) < 15, want=BIKE_HANDS, **s)
        yield from run_for(0.6)
        s2 = sample("bike_rolling")
        check("bike_parts_turn", s2["partsShown"] and s2["RideCrankRate"] > 0.5 and s2["RideWheel"] != s["RideWheel"]
              and s2["pivots"]["RidePivotRear"] != s["pivots"]["RidePivotRear"] and s2["pivots"]["RidePivotCrank"] != s["pivots"]["RidePivotCrank"]
              and s2["pedalLevel"] < 1.0, before=s, **s2)
        state["move"] = u.Vector(0, 0, 0)
        yield from run_for(0.4)
        yield from watch()
        yield from shot("unreal-sees-web-cycling")

        # #3045: a closer look from beside and in front of the rider (our player moved there for the picture, then back)
        home_spot = pawn.get_actor_location()

        def stand_near(ahead, side):
            yaw = math.radians(state["ride"][1])
            f, r = u.Vector(math.cos(yaw), math.sin(yaw), 0), u.Vector(-math.sin(yaw), math.cos(yaw), 0)
            spot = floor(figure["actor"].get_actor_location() + f * ahead + r * side)
            pawn.set_actor_location(spot + u.Vector(0, 0, half + 12), False, True)
            pawn.character_movement.stop_movement_immediately()
            look(figure["actor"].get_actor_location() + u.Vector(0, 0, 80))

        stand_near(160.0, 260.0)
        yield from run_for(0.6)
        stand_near(160.0, 260.0)
        yield from shot("unreal-cyclist-close")

        # 3a. #3045: a right-hand curve at 3 m/s: bike and rider lean in, the top toward the right (Unreal's yaw grows);
        # the picture from behind while it goes on curving
        curve = {"heading": row["yaw"] + 30.0}

        def curve_step():
            curve["heading"] += 9.0  # (45 degrees a second at five packets a second)
            state["ride"] = (1, curve["heading"])
            state["move"] = u.Vector(math.cos(math.radians(curve["heading"])), math.sin(math.radians(curve["heading"])), 0) * 300.0
            state["feet"] = state["feet"] + state["move"] * 0.2
            feed()

        finish = now() + 1.6
        while now() < finish:
            curve_step()
            yield from wait(0.2)
        s = sample("bike_curve")
        check("bike_leans_into_curve", 0.05 < s["RideRoll"] < 0.46 and s["bikeTilt"] > 0.05 and abs(s["figureRoll"] - math.degrees(s["RideRoll"])) < 2, **s)

        def curve_from_behind():
            curve_step()
            stand_near(-380.0, 0.0)

        yield from shot("unreal-sees-cyclist-leaning", curve_from_behind)
        state["move"] = u.Vector(0, 0, 0)
        pawn.set_actor_location(home_spot, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from run_for(1.0)

        # 3b. #3045: another player's bell (the launcher's "snd" row through the shared room)
        shared = pawn.get_component_by_class(u.load_class(None, SHARED))
        heard = receiver.get_editor_property("BellsHeard")
        shared.call_method("ReadMouth", (["1", "snd", "p-ride", "bell"],))
        gain, at = receiver.get_editor_property("LastBellGain"), receiver.get_editor_property("LastBellAt")
        near = (at - figure["actor"].get_actor_location()).length()
        check("peer_bell_heard", receiver.get_editor_property("BellsHeard") == heard + 1 and 0.01 < gain <= 1 and 100 < near < 250,
              gain=gain, headAbovePeer=near)

        # 3. turning: the bike follows the heading
        state["ride"] = (1, row["yaw"] - 60.0)
        yield from run_for(0.8)
        s = sample("bike_turned")
        check("bike_turns", turn(s["RideBike"]["yaw"], row["yaw"] - 60.0) < 1 and turn(s["figureYaw"], row["yaw"] - 60.0) < 1, **s)

        # 4. on an e-scooter: the scooter model, standing on the deck
        state["ride"] = (2, row["yaw"] + 90.0)
        yield from run_for(0.8)
        s = sample("scooter")
        check("scooter_shown", s["RideKind"] == 2 and s["RideScooter"]["visible"] and s["RideScooter"]["mesh"] == RIDES["scooter"]["node"]
              and not s["RideBike"]["visible"] and s["pose"] == 0 and abs(s["figureZ"] - RIDES["scooter"]["liftCm"]) < 1
              and turn(s["RideScooter"]["yaw"], row["yaw"] + 90.0) < 1, **s)
        # (the upright figure cannot reach the web's grips: poseScooter also lowers the hips and leans forward, #3045; so the
        # hands must be over the grips, in front of the body, and come down toward them)
        over = [math.hypot(h[0] - w[0], h[1] - w[1]) for h, w in zip(s["hands"], (SCOOTER_HANDS["left"], SCOOTER_HANDS["right"]))]
        gap = [h[2] - w[2] for h, w in zip(s["hands"], (SCOOTER_HANDS["left"], SCOOTER_HANDS["right"]))]
        check("scooter_hands_toward_grips", s["gymAlpha"] == 1 and max(over) < 12 and 0 <= min(gap) and max(gap) < 30,
              over=over, gap=gap, want=SCOOTER_HANDS, **s)
        yield from watch()
        yield from shot("unreal-sees-web-scooter")

        # 5. off: on its feet, facing its look
        state["ride"] = (0, 0.0)
        yield from run_for(0.8)
        s = sample("off")
        check("dismounted", s["RideKind"] == 0 and not s["RideBike"]["visible"] and not s["RideScooter"]["visible"] and abs(s["figureZ"]) < .5
              and s["pose"] == 0 and turn(s["figureYaw"], s["actorYaw"]) < 1 and s["gymAlpha"] == 0, **s)

        # 6. a disconnect while cycling: the figure goes; the reconnect shows it on the bike at once
        state["ride"] = (1, row["yaw"])
        yield from run_for(0.6)
        kept, state["feet"] = state["feet"], None
        feed()
        yield from wait(0.4)
        gone = figure["actor"] is None
        state["feet"] = kept
        yield from run_for(0.6)
        s = sample("reconnect")
        check("reconnect_rides_again", gone and s["RideKind"] == 1 and s["RideBike"]["visible"], gone=gone, **s)

        # 7. the same seat: the remote rider stands on our scooter (the web reserves none); E still mounts it for us
        state.update({"feet": home, "ride": (2, row["yaw"]), "look": row["yaw"]})
        yield from run_for(0.6)
        cycle, = u.GameplayStatics.get_all_actors_with_tag(game, f"scooter:{row['id']}")
        look(u.Vector(*row["pick"]))
        yield from run_for(0.3)
        yield from shot("unreal-seat-shared")
        state["feet"] = home + right * 250  # (the remote rider rolls off to the side so the pick is clear)
        yield from run_for(0.4)
        look(u.Vector(*row["pick"]))
        yield from wait(0.2)
        yield from press("E", .075)
        yield from wait(0.3)
        ridden = cycle.get_editor_property("Active")
        frame = network.call_method("LocalFrame").split("\n")  # (no rstrip: the last rows may be empty)
        result["frames"]["riding"] = frame
        sent = frame[12] if len(frame) >= 13 else ""
        heading = cycle.get_editor_property("Heading")
        check("own_ride_on_the_wire", ridden and sent.startswith("s,") and turn(float(sent[2:]), heading) < .5, sent=sent, heading=heading)
        # #3045: B rings our own bell while riding: heard (BellsRung) and sent to the room as "bell"; a second ring within
        # SOUNDS.every is not
        rung = cycle.get_editor_property("BellsRung")
        shared = pawn.get_component_by_class(u.load_class(None, SHARED))
        sent_before = shared.get_editor_property("MouthsSent")
        yield from press("B", .075)
        yield from wait(0.1)
        yield from press("B", .075)
        yield from wait(0.3)
        check("own_bell_rings", cycle.get_editor_property("BellsRung") == rung + 1 and shared.get_editor_property("MouthsSent") == sent_before + 1
              and shared.get_editor_property("LastMouth") == "bell", rung=cycle.get_editor_property("BellsRung") - rung,
              sent=shared.get_editor_property("MouthsSent") - sent_before, last=shared.get_editor_property("LastMouth"))
        # turning on the scooter changes the heading sent
        pc.set_control_rotation(u.Rotator(pitch=-10, yaw=heading))
        key("W", True)
        key("D", True)
        yield from wait(1.0)
        key("D", False)
        key("W", False)
        yield from wait(1.5)
        frame = network.call_method("LocalFrame").split("\n")  # (no rstrip: the last rows may be empty)
        turned = cycle.get_editor_property("Heading")
        sent2 = frame[12] if len(frame) >= 13 else ""
        check("own_turn_on_the_wire", sent2.startswith("s,") and turn(float(sent2[2:]), turned) < .5 and turn(turned, heading) > 3,
              sent=sent2, heading=turned, before=heading)
        # E: off again, the row empty
        yield from press("E", .075)
        yield from wait(0.4)
        frame = network.call_method("LocalFrame").split("\n")  # (no rstrip: the last rows may be empty)
        result["frames"]["off"] = frame
        check("own_dismount_on_the_wire", not cycle.get_editor_property("Active") and len(frame) >= 13 and frame[12] == "",
              active=cycle.get_editor_property("Active"), ride=frame[12:])
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if game and pc:
            for name in ("W", "D", "E", "B"):
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_RIDES_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_RIDES_OK")
