"""#2348: another player jumping and falling (src/avatarjump.js), on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver at five positions per second along a jump and along a long fall.
Standing has no jump pose; on the way up the legs tuck and the arms go out; on the way down the feet reach forwards; the
landing sinks the hips and springs back; the long fall flails the arms. A figure held a little over the ground without
moving (a rider on a deck) does not jump. Before the feet leave the ground the figure sinks and leans forwards; a
jetpack wearer takes the flying pose instead of the jump's; a jump on the spot ends an idle arm gesture. Logs
LUNDEN_PEER_JUMP_OK.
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
OUT = PROJECT / "Saved/PeerJump2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_JUMP {name}: {'ok' if ok else 'FAILED'} {detail}")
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

        # on the river bank: open level ground in the sun
        stance = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)
        feet = ground(stance)
        eye = ground(stance + u.Vector(185, 0, 0))
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(eye.x, eye.y, eye.z + half + 3), False, True)
        yield from wait(1.0)
        state = {"height": 0.0, "jp": 0, "yaw": 0.0}  # cm over the ground, sent five times a second as a client does
        peer_class = u.load_class(None, PEER)

        def send():
            row = ["p-jump", "Hoppare", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z + state["height"])], f"{state['yaw']:.2f}", "0.00", "0", "0", "0", "0.00"]
            packet = "1\tself\n" + "\t".join(row) + (f"\njp\tp-jump\t{state['jp']}" if state["jp"] else "")
            receiver.call_method("ApplyPeers", (packet,))

        def peer():
            return next((a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-jump"), None)

        def read():
            child = next(c for c in peer().get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            body = next(c for c in avatar.get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body")
            a = body.get_anim_instance()
            at, forward, right = avatar.get_actor_location(), avatar.get_actor_forward_vector(), avatar.get_actor_right_vector()
            s = {"over": round(at.z - feet.z, 1)}
            for n in ("foot_l", "foot_r", "hand_l", "hand_r", "pelvis", "head"):
                v = body.get_socket_location(n) - at
                s[n] = [round(v.dot(forward), 1), round(v.dot(right), 1), round(v.z, 1)]
            s.update({k: a.get_editor_property(k) for k in ("JumpUp", "JumpAir", "JumpTuck", "JumpExtend", "JumpArms", "JumpFlail",
                                                            "JumpDip", "JumpPeak", "JumpVy", "JumpAntic", "FlyAmt")})
            look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            s.update({k: round(float(look.get_editor_property(k)), 2) for k in ("IdleAct", "IdleLive", "IdleArmsOn")})
            return s

        def run_for(seconds, path=None, samples=None):
            start, sent = now(), -1.0
            while now() < start + seconds:
                t = now() - start
                if t >= sent + 0.2 or sent < 0:
                    sent = 0.0 if sent < 0 else sent + 0.2
                    if path:
                        state["height"] = path(sent)
                    send()
                if samples is not None and peer():
                    samples.append(read())
                yield

        def until(path, caught):  # along the path until the figure is where the picture wants it
            start, sent = now(), None
            while not (peer() and caught(read())):
                t = now() - start
                if t > 3.0:
                    raise RuntimeError("The picture's moment never came")
                if sent is None or t >= sent + 0.2:
                    sent = 0.0 if sent is None else sent + 0.2
                    state["height"] = path(sent)
                    send()
                yield

        def shot(name):
            u.GameplayStatics.set_global_time_dilation(game, 0.001)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)

        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(feet + u.Vector(300, 40, 95), False, True)
        yield from run_for(0.6)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    feet + u.Vector(0, 0, 100)))
        yield from run_for(2.0)
        # no idle gestures here (crossed arms after standing a while would hold the hands in the air too: not ported)
        child = next(c for c in peer().get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
        look = next(c for c in child.get_editor_property("child_actor").get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        rest = read()
        check("standing_has_no_jump_pose", not rest["JumpUp"] and rest["JumpAir"] < 0.01 and rest["JumpDip"] == 0, **rest)

        state["height"] = 14.0  # the scooter's deck
        deck = []
        yield from run_for(1.2, None, deck)
        check("standing_a_little_high_does_not_jump", max(s["JumpAir"] for s in deck[len(deck) // 2:]) < 0.3,
              air=round(max(s["JumpAir"] for s in deck[len(deck) // 2:]), 2))
        state["height"] = 0.0
        yield from run_for(1.5)

        def hop(t):
            return max(0.0, 400 * t - 490 * t * t)  # 4 m/s up: 82 cm, 0.8 s

        jumped = []
        yield from run_for(2.2, hop, jumped)
        sunk = [s for s in jumped if s["over"] < 3 and s["JumpAntic"] > 0.3 and s["JumpVy"] <= 0.1]
        low = max(sunk, key=lambda s: s["JumpAntic"], default=rest)
        check("it_sinks_before_leaving_the_ground", bool(sunk) and jumped.index(low) < next(i for i, s in enumerate(jumped) if s["over"] > 30)
              and low["pelvis"][2] < rest["pelvis"][2] - 4 and low["head"][0] > rest["head"][0] + 1,
              frames=len(sunk), sunk=round(rest["pelvis"][2] - low["pelvis"][2], 1),
              ahead=round(low["head"][0] - rest["head"][0], 1), **low)
        up = [s for s in jumped if s["JumpUp"] and s["JumpVy"] > 0]
        down = [s for s in jumped if s["JumpUp"] and s["JumpVy"] < -1]
        top_tuck = max(up, key=lambda s: s["JumpTuck"])
        check("the_legs_tuck_on_the_way_up", top_tuck["JumpTuck"] > 0.6
              and max(top_tuck["foot_l"][2] - rest["foot_l"][2], top_tuck["foot_r"][2] - rest["foot_r"][2]) > 18, **top_tuck)
        arms = max(up + down, key=lambda s: s["JumpArms"])
        check("the_arms_go_out_in_the_air", arms["hand_l"][1] < rest["hand_l"][1] - 25 and arms["hand_r"][1] > rest["hand_r"][1] + 25
              and arms["hand_l"][2] > rest["hand_l"][2] + 25, **arms)
        reach = max(down, key=lambda s: s["JumpExtend"])
        check("and_the_feet_reach_forwards_on_the_way_down", reach["JumpExtend"] > 0.3 and reach["foot_l"][0] > rest["foot_l"][0] + 3,
              **reach)
        dipped = max(jumped, key=lambda s: s["JumpDip"])
        check("the_landing_sinks_the_hips", dipped["JumpDip"] > 0.04 and dipped["pelvis"][2] < rest["pelvis"][2] - 3,
              sunk=round(rest["pelvis"][2] - dipped["pelvis"][2], 1), **dipped)
        yield from run_for(1.0)
        after = read()
        check("and_springs_back", not after["JumpUp"] and after["JumpDip"] < 0.005 and abs(after["pelvis"][2] - rest["pelvis"][2]) < 2
              and abs(after["hand_l"][1] - rest["hand_l"][1]) < 4, **after)

        # a jetpack wearer: up to three metres and hovering, without the jump's pose
        state["jp"] = 2
        flown = []
        yield from run_for(3.0, lambda t: min(300.0, 150.0 * t), flown)
        fly = flown[-1]
        check("the_flyer_takes_the_flying_pose", fly["FlyAmt"] > 0.9 and fly["JumpAir"] < 0.05 and fly["JumpAntic"] < 0.05
              and max(s["JumpUp"] for s in flown) == 0 and fly["foot_l"][0] < rest["foot_l"][0] - 8
              and fly["foot_l"][2] > rest["foot_l"][2] and abs(fly["hand_l"][1] - rest["hand_l"][1]) < 8, **fly)
        state["jp"] = 1
        down_again = []
        yield from run_for(3.5, lambda t: max(0.0, 300.0 - 200.0 * t), down_again)
        landed = down_again[-1]
        check("and_stands_again", landed["FlyAmt"] < 0.05 and abs(landed["foot_l"][0] - rest["foot_l"][0]) < 4, **landed)
        state["jp"] = 0
        yield from run_for(1.0)

        # an idle gesture (crossed arms, hands in pockets or a stretch) ends with a jump on the spot
        for name, value in (("IdleAfter", 0.01), ("IdleStill", 100.0), ("IdleActWait", 0.0)):
            look = next(c for c in child.get_editor_property("child_actor").get_components_by_class(u.ActorComponent)
                        if c.get_name() == "Look")
            look.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        idle = []
        yield from run_for(1.6, None, idle)
        posing = idle[-1]
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        check("a_gesture_runs", posing["IdleAct"] > 0 and posing["IdleLive"] > 0.8, **posing)
        cut = []
        yield from run_for(0.9, hop, cut)
        least = min((s for s in cut if s["JumpUp"]), key=lambda s: s["IdleLive"], default=posing)
        check("and_a_jump_on_the_spot_ends_it", least["IdleLive"] < 0.35, **least)

        # pictures from its right side (the web side: avatar-held.html?key=jump-crouch / jet-fly)
        state["yaw"], state["height"] = -90.0, 0.0
        yield from run_for(2.0)
        yield from until(hop, lambda s: s["JumpAntic"] > 0.6)
        yield from shot("unreal-jump-crouch")
        yield from run_for(2.0, lambda t: 0.0)
        state["jp"] = 2
        yield from run_for(1.5, lambda t: min(60.0, 100.0 * t))
        yield from shot("unreal-jet-fly")
        state["jp"], state["height"] = 0, 0.0

        yield from until(hop, lambda s: s["over"] > 45 and s["JumpTuck"] > 0.8)
        yield from shot("unreal-jump-up")
        yield from run_for(2.0)

        def fall(t):  # off a 5 m ledge: held up a second, then free
            return 500.0 if t < 1.0 else max(0.0, 500 - 490 * (t - 1.0) ** 2)

        falling = []
        yield from run_for(2.6, fall, falling)
        flail = max(falling, key=lambda s: s["JumpFlail"])
        check("a_long_fall_flails_the_arms", flail["JumpFlail"] > 0.3, **flail)
        yield from run_for(1.0, lambda t: 0.0)
        yield from until(fall, lambda s: s["JumpFlail"] > 0.5 and 20 < s["over"] < 150)
        u.GameplayStatics.set_global_time_dilation(game, 0.001)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    peer().get_actor_location() + u.Vector(0, 0, 100)))
        yield from shot("unreal-jump-fall")
        yield from run_for(1.5, lambda t: 0.0)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_JUMP_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_JUMP_OK")
