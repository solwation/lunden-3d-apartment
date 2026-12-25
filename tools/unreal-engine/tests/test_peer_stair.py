"""#2348: another player on a stair and on a slope (src/avatarstairs.js, src/avatarfootik.js), on the ordinary L_Lunden
(-WithRhi).

The other player comes through the production receiver at five positions per second up and down the flat's own stair.
Climbing, the figure leans forwards, descending backwards, and the hand on the rail's side slides along the handrail and
lets go on the floor; on a slope the soles follow the ground, on the floor and the treads they stay level. Logs
LUNDEN_PEER_STAIR_OK.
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
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["riverFishing"]
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerStair2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_STAIR {name}: {'ok' if ok else 'FAILED'} {detail}")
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
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        receiver = pawn.get_component_by_class(u.load_class(None, PEERS))

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        yield from wait(3.0)

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        half = pawn.capsule_component.get_scaled_capsule_half_height()
        peer_class = u.load_class(None, PEER)
        # the flat's own winder stair (test_avatar_selfbody.py STAIR_PATH), Unreal cm
        PATH = [(250, 713), (300, 713), (440, 712), (500, 695), (512, 662), (500, 628), (455, 618), (395, 618), (330, 618), (260, 618)]
        state = {"at": u.Vector(250, 713, 0), "yaw": 0.0}

        def own():
            peers = [p for p in u.GameplayStatics.get_all_actors_of_class(game, peer_class)]
            return peers + [c.get_editor_property("child_actor") for p in peers for c in p.get_components_by_class(u.ChildActorComponent)
                            if c.get_editor_property("child_actor")]

        def floor(x, y, near):  # the tread or floor under (x, y), at most a step above `near`
            data = hit_of(u.SystemLibrary.line_trace_single(game, u.Vector(x, y, near + 45), u.Vector(x, y, near - 80),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn, *own()], u.DrawDebugTrace.NONE, True))
            return data[5].z if data else near

        def walk_points(path, z):  # every 4 cm along the path, on the treads
            points = []
            for (ax, ay), (bx, by) in zip(path, path[1:]):
                n = max(1, int(math.hypot(bx - ax, by - ay) / 4))
                for i in range(n):
                    x, y = ax + (bx - ax) * i / n, ay + (by - ay) * i / n
                    z = floor(x, y, z)
                    points.append((u.Vector(x, y, z), math.degrees(math.atan2(by - ay, bx - ax))))
            return points

        def send():
            at = state["at"]
            row = ["p-stair", "Klattrare", LOOK, *[f"{v:.2f}" for v in (at.x, at.y, at.z)], f"{state['yaw']:.2f}", "0.00", "0", "0", "0", "0.00"]
            receiver.call_method("ApplyPeers", ("1\tself\n" + "\t".join(row),))

        def peer():
            return next((a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-stair"), None)

        def read():
            child = next(c for c in peer().get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            body = next(c for c in avatar.get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body")
            a = body.get_anim_instance()
            at, forward = avatar.get_actor_location(), avatar.get_actor_forward_vector()
            s = {"z": round(at.z), "x": round(at.x), "y": round(at.y)}
            head, hips = body.get_socket_location("head"), body.get_socket_location("pelvis")
            s["headAhead"] = round((head - hips).dot(forward), 1)
            s.update({k: round(a.get_editor_property(k), 3) for k in ("StairC", "StairRoll", "RailW", "RailAlphaL", "RailAlphaR", "SoleL", "SoleR")})
            target = u.MathLibrary.transform_location(body.get_world_transform(), a.get_editor_property("RailAt"))
            for side in "lr":
                s["gap_" + side] = round(body.get_socket_location("hand_" + side).distance(target), 1)
                s["hand_" + side] = round(body.get_socket_location("hand_" + side).z - at.z, 1)
            return s

        def go(points, samples, speed=110.0, until=None):
            start, sent = now(), -1.0
            while True:
                t = now() - start
                if sent < 0 or t >= sent + 0.2:
                    sent = 0.0 if sent < 0 else sent + 0.2
                    index = min(len(points) - 1, int(sent * speed / 4))
                    state["at"], state["yaw"] = points[index]
                    send()
                if peer():
                    s = read()
                    samples.append(s)
                    if until and until(s):
                        return
                if int(t * speed / 4) > len(points) + 8:
                    return
                yield

        def stay(seconds, samples=None):
            finish, sent = now() + seconds, -1.0
            while now() < finish:
                if now() >= sent + 0.2:
                    sent = now()
                    send()
                if samples is not None and peer():
                    samples.append(read())
                yield

        def shot(name, offset):
            u.GameplayStatics.set_global_time_dilation(game, 0.001)
            at = peer().get_actor_location()
            pawn.set_actor_location(at + offset, False, True)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(at + offset + u.Vector(0, 0, 70), at + u.Vector(0, 0, 90)))
            yield
            yield
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)

        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(u.Vector(200, 660, half + 120), False, True)
        yield from wait(1.0)
        ground0 = floor(250, 713, 20)
        up = walk_points(PATH, ground0)
        state["at"], state["yaw"] = up[0]
        yield from stay(2.0)
        flat = read()
        check("on_the_floor_no_hand_on_a_rail_and_level_soles", flat["RailW"] < 0.01 and abs(flat["SoleL"]) < 1 and abs(flat["SoleR"]) < 1, **flat)
        climbing = []
        yield from go(up, climbing)
        top = up[-1][0].z
        held = [s for s in climbing if s["RailW"] > 0.6]
        best = min(held, key=lambda s: min(s["gap_l"] if s["RailAlphaL"] > 0.6 else 999, s["gap_r"] if s["RailAlphaR"] > 0.6 else 999), default=None)
        reached = [s["gap_l"] if s["RailAlphaL"] > s["RailAlphaR"] else s["gap_r"] for s in held]
        check("the_walk_climbs_the_stair", top - ground0 > 200, rise=round(top - ground0))
        check("a_hand_slides_along_the_handrail", len(held) > 10 and sorted(reached)[len(reached) // 2] < 14,
              samples=len(held), median=round(sorted(reached)[len(reached) // 2], 1) if reached else None, best=best)
        steep = max(climbing, key=lambda s: s["StairC"])
        check("climbing_leans_forwards", steep["StairRoll"] > 8 and steep["headAhead"] > flat["headAhead"] + 4,
              flat=flat["headAhead"], **steep)
        check("soles_stay_level_on_the_treads", sum(1 for s in climbing if max(abs(s["SoleL"]), abs(s["SoleR"])) > 6) < len(climbing) * 0.15,
              tilted=sum(1 for s in climbing if max(abs(s["SoleL"]), abs(s["SoleR"])) > 6), samples=len(climbing))
        yield from stay(1.5)
        above = read()
        check("and_lets_go_on_the_floor", above["RailW"] < 0.05, **above)
        down = walk_points(list(reversed(PATH)), top)
        state["at"], state["yaw"] = down[0]
        yield from stay(1.5)
        descending = []
        yield from go(down, descending)
        back = min(descending, key=lambda s: s["StairC"])
        check("descending_leans_back_with_a_hand_on_the_rail", back["StairRoll"] < -5 and back["headAhead"] < flat["headAhead"] - 1
              and sum(1 for s in descending if s["RailW"] > 0.6) > 10, flat=flat["headAhead"],
              held=sum(1 for s in descending if s["RailW"] > 0.6), **back)
        # a picture on the way up, hand on the rail, from the foot of the flight
        yield from stay(1.0)
        state["at"], state["yaw"] = up[0]
        yield from stay(1.5)
        yield from go(up, [], until=lambda s: s["RailW"] > 0.9 and s["x"] > 370 and s["y"] > 690)
        yield from shot("unreal-stair-rail", u.Vector(-150, -5, 20))
        yield from stay(1.5)

        # the soles on a slope: the river bank
        spot = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)

        def ground_at(x, y):
            data = hit_of(u.SystemLibrary.line_trace_single(game, u.Vector(x, y, spot.z + 150), u.Vector(x, y, spot.z - 500),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn, *own()], u.DrawDebugTrace.NONE, True))
            return data[5].z if data else None

        found = None
        for dy in range(-200, 500, 25):
            x, y = spot.x, spot.y + dy
            z, ahead, behind = ground_at(x, y), ground_at(x, y + 19), ground_at(x, y - 9)
            if None not in (z, ahead, behind):
                slope = math.degrees(math.atan2(ahead - behind, 28))
                if 8 < abs(slope) < 20 and abs(z - (behind + (ahead - behind) * 9 / 28)) < 0.8:
                    found = (u.Vector(x, y, z), slope)
                    break
        if not found:
            check("a_slope_was_found", False)
        else:
            state["at"], state["yaw"] = found[0], 90.0  # facing +Y, up or down the bank
            pawn.set_actor_location(found[0] + u.Vector(200, 0, 150), False, True)
            yield from stay(3.0)
            slope = read()
            # (each foot has its own ground; one on a kink stays level)
            check("the_soles_follow_a_slope", min(abs(slope[k] - found[1]) for k in ("SoleL", "SoleR")) < 5, ground=round(found[1], 1), **slope)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_STAIR_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_STAIR_OK")
