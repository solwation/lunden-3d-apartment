"""#2348: another player's turn steps and leans (src/avatarmotion.js groundMotion, src/avatarlean.js), on the ordinary
L_Lunden (-WithRhi).

The other player comes through the production receiver. Standing and turning a little keeps both feet planted; turning
further moves one foot at a time until both stand under the hips again; running in a curve the head leads, the torso
follows and the body leans inwards; setting off leans forwards and stopping leans back. Last the long sit (pose 3). Logs LUNDEN_PEER_TURN_OK.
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
OUT = PROJECT / "Saved/PeerTurn2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_TURN {name}: {'ok' if ok else 'FAILED'} {detail}")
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

        def own():  # the other player and its figure: never the ground under it
            peers = [p for p in u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, PEER))]
            return peers + [c.get_editor_property("child_actor") for p in peers for c in p.get_components_by_class(u.ChildActorComponent)
                            if c.get_editor_property("child_actor")]

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn, *own()], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        # on the river bank: open level ground in the sun
        stance = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)
        feet = ground(stance)
        eye = ground(stance + u.Vector(185, 0, 0))
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(eye.x, eye.y, eye.z + half + 3), False, True)
        yield from wait(1.0)
        # where and which way the other player is (cm, Unreal yaw in degrees); the packet's yaw is the web's (radians)
        state = {"at": feet, "yaw": 0.0, "pose": "0"}
        peer_class = u.load_class(None, PEER)

        def feed():
            at = state["at"]
            row = ["p-turn", "Vandare", LOOK, *[f"{v:.2f}" for v in (at.x, at.y, at.z)], f"{state['yaw']:.2f}", "0.00", "0", "0", state["pose"], "0.00"]
            receiver.call_method("ApplyPeers", ("1\tself\n" + "\t".join(row),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-turn"]
            return found[0] if found else None

        def avatar_of():
            child = next(c for c in feed().get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            return child.get_editor_property("child_actor")

        def read():
            avatar = avatar_of()
            body = next(c for c in avatar.get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body")
            a = body.get_anim_instance()
            at, forward, right = avatar.get_actor_location(), avatar.get_actor_forward_vector(), avatar.get_actor_right_vector()
            s = {}
            for n in ("foot_l", "foot_r", "hand_l", "hand_r", "head", "pelvis"):
                p = body.get_socket_location(n)
                s[n] = [p.x, p.y, p.z - at.z]
                v = p - at
                s[n + "_local"] = [round(v.dot(forward), 1), round(v.dot(right), 1), round(p.z - at.z, 1)]
            s.update({k: a.get_editor_property(k) for k in ("TurnStep", "TurnSteps", "TurnRest", "LeanRate", "LeanHead", "LeanTorso", "LeanRoll", "AccX", "StabPitch", "StabCounter", "JumpUp", "JumpAir", "JumpHeight")})
            s["yaw"] = avatar.get_actor_rotation().yaw
            return s

        def run_for(seconds, samples=None, drive=None):
            start = last = now()
            while now() < start + seconds:
                if drive and now() > last:
                    drive(now() - last, now() - start)
                    last = now()
                feed()
                if samples is not None:
                    samples.append(read())
                yield

        def shot(name):
            u.GameplayStatics.set_global_time_dilation(game, 0.001)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)

        def apart(a, b, bone):
            return math.dist(a[bone][:2], b[bone][:2])

        def view(height=75, side=230):
            pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
            pawn.set_actor_location(feet + u.Vector(side, side * 0.6, height), False, True)
            yield from run_for(0.6)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                        feet + u.Vector(0, 0, 70)))

        yield from view(75, 180)
        yield from run_for(2.0)
        rest = read()
        check("stands_at_rest", rest["TurnRest"] and rest["TurnStep"] == -1 and abs(rest["LeanRoll"]) < 0.005, **rest)

        state["yaw"] = 5.0  # (the feet, 21 cm out, move 1.8 cm: under the web's 2.5 cm and 14 degrees)
        yield from run_for(1.2)
        small = read()
        check("a_small_turn_keeps_the_feet_planted", abs(small["yaw"] - 5) < 1.5 and small["TurnSteps"] == rest["TurnSteps"]
              and apart(small, rest, "foot_l") < 1.5 and apart(small, rest, "foot_r") < 1.5,
              yaw=round(small["yaw"], 1), left=round(apart(small, rest, "foot_l"), 2), right=round(apart(small, rest, "foot_r"), 2))

        state["yaw"] = 80.0
        turning = []
        yield from run_for(1.8, turning)
        done = read()
        lifted = {n: max(s[n][2] for s in turning) - rest[n][2] for n in ("foot_l", "foot_r")}
        both = sum(1 for s in turning if s["foot_l"][2] - rest["foot_l"][2] > 2.5 and s["foot_r"][2] - rest["foot_r"][2] > 2.5)
        order = []
        for s in turning:
            if s["TurnStep"] >= 0 and (not order or order[-1] != s["TurnStep"]):
                order.append(s["TurnStep"])
        under = {n: round(math.dist(done[n + "_local"][:2], rest[n + "_local"][:2]), 2) for n in ("foot_l", "foot_r")}
        check("a_larger_turn_steps_one_foot_at_a_time", min(lifted.values()) > 2.5 and both == 0 and len(order) >= 2
              and done["TurnSteps"] - small["TurnSteps"] >= 2, lifted={k: round(v, 1) for k, v in lifted.items()}, both=both, order=order)
        check("and_the_feet_end_under_the_hips", done["TurnStep"] == -1 and max(under.values()) < 4, under=under)

        # a step caught in the picture
        state["yaw"] = -10.0
        yield from run_for(0.1)
        yield from wait_for(lambda: feed() and read()["TurnStep"] >= 0 and max(read()["foot_l"][2] - rest["foot_l"][2],
                                                                             read()["foot_r"][2] - rest["foot_r"][2]) > 4, "No step", 10)
        yield from shot("unreal-turn-step")
        yield from run_for(1.5)

        # running in a curve to the right (Unreal yaw grows): radius 1.6 m at 2.4 m/s
        speed, radius = 240.0, 160.0
        # (the river lies towards +Y: the run starts further from it, and follows the ground)
        state["yaw"] = 0.0
        state["at"] = ground(feet + u.Vector(0, -340, 0), 60)
        yield from run_for(1.5)

        def circle(dt, t):
            angle = math.radians(state["yaw"])
            state["at"] = ground(state["at"] + u.Vector(math.cos(angle), math.sin(angle), 0) * (speed * dt), 60)
            state["yaw"] += math.degrees(speed / radius) * dt

        start = []
        yield from run_for(0.6, start, circle)
        curve = []
        yield from run_for(1.2, curve, circle)
        mid = curve[-1]
        check("running_on_the_ground_is_no_jump", not any(x["JumpUp"] for x in start + curve), heights=[round(x["JumpHeight"], 2) for x in start[::2]])
        pitched = max(s["AccX"] for s in start)
        def nod(x):  # the head ahead of the hips, cm
            return x["head_local"][0] - x["pelvis_local"][0]

        leaned = max(start, key=lambda x: x["AccX"])
        check("setting_off_leans_forwards", pitched > 0.04 and nod(leaned) > nod(rest) + 2, pitch=round(pitched, 3),
              head=round(nod(leaned) - nod(rest), 1))
        check("in_a_curve_the_head_leads_and_the_body_leans_inwards", mid["LeanHead"] < -0.15 and -0.14 <= mid["LeanTorso"] < -0.05
              and mid["LeanRoll"] < -0.06 and abs(mid["LeanHead"]) > abs(mid["LeanTorso"]),
              head=round(mid["LeanHead"], 3), torso=round(mid["LeanTorso"], 3), roll=round(mid["LeanRoll"], 3),
              head_right_cm=mid["head_local"][1], pelvis_right_cm=mid["pelvis_local"][1])
        # the camera waits ahead of where the runner will be half a second from now
        at, yaw = state["at"], state["yaw"]
        for _ in range(30):
            at = at + u.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0) * (speed / 60)
            yaw += math.degrees(speed / radius) / 60
        ahead = u.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
        pawn.set_actor_location(at + ahead * 260 + u.Vector(0, 0, 90), False, True)
        yield from run_for(0.1, None, circle)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(at + ahead * 260 + u.Vector(0, 0, 160), at + u.Vector(0, 0, 80)))
        yield from run_for(0.4, None, circle)
        yield from shot("unreal-lean-curve")
        stopping = []
        yield from run_for(0.7, stopping)
        braked = min(s["AccX"] for s in stopping)
        backwards = min(stopping, key=lambda x: x["AccX"])
        check("stopping_leans_back", braked < -0.04 and nod(backwards) < nod(rest) - 2, pitch=round(braked, 3),
              head=round(nod(backwards) - nod(rest), 1))
        brace = min(stopping, key=lambda s: s["AccX"])
        ahead = {n: round(brace[n + "_local"][0] - rest[n + "_local"][0], 1) for n in ("hand_l", "hand_r")}
        check("and_throws_the_arms_forward", min(ahead.values()) > 7, ahead=ahead)
        nod = max(abs(s["StabPitch"]) for s in curve)
        counter = max(abs(s["StabCounter"]) for s in curve)
        check("the_head_is_steadied_against_the_stride", 0.004 < nod <= 0.0501 and counter > 0.002, pitch=round(nod, 4), roll=round(counter, 4))
        yield from run_for(2.0)
        still = read()
        check("and_stands_upright_again", abs(still["LeanRoll"]) < 0.01 and abs(still["AccX"]) < 0.02 and still["TurnStep"] == -1,
              roll=round(still["LeanRoll"], 4), pitch=round(still["AccX"], 4))

        # the long sit (pose 3, legs stretched out): the left leg on the left, seen from in front
        state.update(at=feet, yaw=90.0, pose="3")
        yield from view(75, 200)
        yield from run_for(1.5)
        avatar = avatar_of()
        figure = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look").get_editor_property("Figure")
        hips = figure.get_socket_location("hips")

        def seen(bone):  # forward, right, up from the hips, cm
            v = figure.get_socket_location(bone) - hips
            return [round(v.dot(avatar.get_actor_forward_vector()), 1), round(v.dot(avatar.get_actor_right_vector()), 1), round(v.z, 1)]

        legs = {n: seen(n) for n in ("footL", "footR", "handL", "handR", "head")}
        check("the_long_sit_keeps_left_on_the_left", all(legs["foot" + n][0] > 65 and abs(legs["foot" + n][2]) < 25 for n in "LR")
              and legs["footL"][1] < -3 < 3 < legs["footR"][1] and legs["handL"][1] < -10 < 10 < legs["handR"][1], **legs)
        pawn.set_actor_location(state["at"] + u.Vector(90, 210, 80), False, True)
        yield from run_for(0.6)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    state["at"] + u.Vector(0, 30, 60)))
        yield from run_for(0.3)
        yield from shot("unreal-sit-long")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_TURN_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_TURN_OK")
