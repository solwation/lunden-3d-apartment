"""#3011: the outdoor gym's arm pump (src/gympump.js) in the ordinary L_Lunden PIE (gym_pump.py, build_avatar_looks.py).

With the player's save slots moved aside (save_isolation):
1. a fresh save has no pump, and the player's own figure (the hall mirror's) has its plain upper arms;
2. one real räckhäv repetition (E, F to the top, let go) raises the saved pump by 1 / repsToFull (main.js onRep ->
   growGymPump);
3. GrowGymPump(49) makes 0.50; on a loaded copy of the save a GymPumpAt in the future grants nothing, 18 hours
   back 0.50 has decayed to 0.25 and 72 hours back to nothing (decayHours 72);
4. the mirror gives the sampled 0.50 to both own figures, and the figure's upper-arm bones widen (in their local X/Y) by
   the volume-equal width while the elbow, forearm and hand keep their size and place; at a full pump likewise;
5. the wire (the launcher's frame and peer rows, PlayerRoom.cs `bp`): with no pump BPC_LundenNetwork.LocalFrame has its
   ordinary 16 rows, at 0.50 a 21st row "0.5" after rows 17-20 written out empty; a remote player's row with
   "bp <id> 0.73" gives that figure's look Pump 0.73 and widens its upper arms the same way (forearm unchanged), and
   "bp <id> 0" gives back the plain arms;
6. after a restart of play the saved pump is still there and the figure wears it.
Writes Saved/GymPump3011/result.json and (with an RHI) close-ups of the arm; logs LUNDEN_GYM_PUMP_TEST_OK.
"""
import json
import math
from pathlib import Path
import re
import sys
import time
import traceback

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
TOOLS = REPO / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation  # noqa: E402
from png_export import export_png  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
PEER_LOOK = "495374113"  # (test_gym_pose's remote look)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = PROJECT / "Saved/GymPump3011"
CONTRACT = json.loads((TOOLS / "gym-contract.json").read_text(encoding="utf-8"))
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["outdoorGym"]
VIEW = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))["mirror"]["view"]
_found = re.search(r"export const GYM_PUMP = \{([^}]*)\}", (REPO / "src/config.js").read_text(encoding="utf-8"))
C = {k.strip(): float(v) for k, v in (p.split(":") for p in _found.group(1).split(","))}
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(400)
result, problems = {"engine": u.SystemLibrary.get_engine_version(), "pump": C}, []


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_GYM_PUMP_PROBLEM " + what)
    return ok


def width(p):
    c = C["circumference"]
    return math.sqrt(1 + c * p + .375 * c * c * p * p)


def until(get, wait, name):
    deadline = time.monotonic() + wait * 6  # (real seconds: a slow GPU renders few frames at the fixed step, #3216)
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {name}")


def at_time(world, seconds):
    deadline = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 20, "game time")


def press(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 2, key + " down")
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 2, key + " up")
    yield


def place(world, pawn, point):
    hit = u.SystemLibrary.line_trace_single(world, point + u.Vector(0, 0, 300), point - u.Vector(0, 0, 400),
                                          u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    if not parts or not parts[0]:
        raise RuntimeError(f"No ground at {point}")
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(parts[5] + u.Vector(0, 0, half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from at_time(world, .35)


def arm(figure):
    """Component-space scales of the left upper arm and elbow, and the upper and lower arm's lengths (cm)."""
    space = u.RelativeTransformSpace.RTS_COMPONENT
    sh, el, ha = (figure.get_socket_transform(b, space) for b in ("shoulderL", "elbowL", "handL"))
    return {"shoulder": [round(v, 4) for v in sh.scale3d.to_tuple()], "elbow": [round(v, 4) for v in el.scale3d.to_tuple()],
            "upper": round((el.translation - sh.translation).length(), 3), "fore": round((ha.translation - el.translation).length(), 3)}


def close_up(world, view, figure, name):
    if not RHI:
        return
    capture = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(world, 640, 480, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                   "capture_every_frame": False, "capture_on_movement": False,
                                   "always_persist_rendering_state": True, "fov_angle": 50,
                                   # (only the figure: in the narrow hall a camera in front of it stands in the wall)
                                   "primitive_render_mode": u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST,
                                   "show_only_actors": [figure.get_owner()]})
    left, right, elbow = (figure.get_socket_location(b) for b in ("shoulderL", "shoulderR", "elbowL"))
    out = u.Vector(left.x - right.x, left.y - right.y, 0)
    out = out * (1.0 / max(out.length(), 1e-3))
    facing = figure.get_owner().get_actor_forward_vector()
    aim = (left + elbow) * .5
    eye = aim + out * 55 + facing * 75 + u.Vector(0, 0, 5)  # (from the front and the side: both widened axes show)
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, aim), False, True)
    (OUT / (name + ".png")).unlink(missing_ok=True)
    for _ in range(8):
        capture.capture_scene()
        yield
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 640, 480)
    result.setdefault("pictures", []).append(name + ".png")


def start(world_wait=40):
    LEVELS.editor_request_begin_play()
    world = yield from until(WORLDS.get_game_world, world_wait, "game world")
    pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
    pc = pawn.get_controller()
    stats = pc.get_component_by_class(u.load_class(None, STATS))
    mirror = yield from until(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, MIRROR))), None), 20, "mirror")
    avatar = yield from until(lambda: mirror.get_editor_property("Avatar"), 20, "own figure")
    sky = (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky") or [None])[0]
    if sky:
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14, "TimeScale": 0,
                                   "Rain": 0, "Snow": 0, "Wet": 0})
        sky.call_method("UpdateSky")
    return world, pawn, pc, stats, mirror, avatar


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    view = None
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.set_editor_property("tags", ["test:3011-camera"])
    slots = save_isolation.isolate()
    try:
        world, pawn, pc, stats, mirror, avatar = yield from start()
        cam = (u.GameplayStatics.get_all_actors_with_tag(world, "test:3011-camera") or [None])[0] if RHI else None

        def pump():
            return float(stats.call_method("PumpOf", (stats.call_method("LoadStats"),)))

        def resample():
            # (without the editor's change notification, which would rebuild the controller's components)
            stats.set_editor_property("PumpNext", -1.0, u.PropertyAccessChangeNotifyMode.NEVER)

        def look_pump(figure_avatar):
            return float(figure_avatar.get_editor_property("Look").get_editor_property("Pump"))

        def at_mirror():
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(*VIEW["unreal"]) + u.Vector(0, 0, half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            pc.set_control_rotation(u.Rotator(yaw=VIEW["unrealYaw"], pitch=-5))
            yield from at_time(world, .8)

        figure = avatar.get_editor_property("Look").get_editor_property("Figure")

        # 1. a fresh save: no pump, plain arms
        check(abs(pump()) < 1e-9, f"a fresh save has no pump ({pump()})")
        yield from at_mirror()
        base = arm(figure)
        result["plain"] = base
        check(look_pump(avatar) == 0, f"the own figure starts without a pump ({look_pump(avatar)})")
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        plain_frame = network.call_method("LocalFrame").split("\n")
        result["plainFrameRows"] = len(plain_frame)
        check(len(plain_frame) == 16, f"without a pump the frame has its 16 rows ({len(plain_frame)})")
        yield from close_up(world, cam, figure, "arm-plain")

        # 2. one real räckhäv repetition
        pull = next(s for s in SPEC["stations"] if s["id"] == "pullup")
        i = SPEC["stations"].index(pull)
        gym = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:outdoor-gym") or [None])[0], 20, "gym")
        yield from place(world, pawn, u.Vector(*pull["entry"]))
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                     u.Vector(*pull["pick"]["centre"])))
        yield from at_time(world, .3)
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == i and gym.get_editor_property("Alpha") >= 1, 4, "räckhäv")
        for _ in range(30):
            yield from press(world, pc, "F")
            if gym.get_editor_property("Peaked"):
                break
        yield from until(lambda: gym.get_editor_property("Reps") == 1, 6, "one repetition")
        yield
        result["afterOneRep"] = pump()
        check(abs(pump() - 1 / C["repsToFull"]) < 1e-4, f"one repetition gives {1 / C['repsToFull']} ({pump()})")
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 3, "E ends")

        # 3. more repetitions, the future and the decay
        stats.call_method("GrowGymPump", (49,))
        result["after50"] = pump()
        check(abs(pump() - .5) < 1e-4, f"50 repetitions give 0.50 ({pump()})")
        # (the decay on a loaded copy of the save: the slot itself is written only by the game)
        own = stats.call_method("LoadStats")  # (a loaded copy of the slot at 0.50, never saved)
        at = own.get_editor_property("GymPumpAt")
        ahead, back18, back72 = (u.MathLibrary.add_date_time_timespan(at, u.MathLibrary.from_hours(1)),
                                 u.MathLibrary.subtract_date_time_timespan(at, u.MathLibrary.from_hours(18)),
                                 u.MathLibrary.subtract_date_time_timespan(at, u.MathLibrary.from_hours(72)))

        def aged(when):
            own.set_editor_property("GymPumpAt", when, u.PropertyAccessChangeNotifyMode.NEVER)
            return float(stats.call_method("PumpOf", (own,)))

        result["future"] = aged(ahead)
        check(result["future"] == 0, f"a time in the future grants nothing ({result['future']})")
        result["after18h"] = aged(back18)
        check(abs(result["after18h"] - (.5 - 18 / C["decayHours"])) < 1e-4, f"18 hours later 0.25 is left ({result['after18h']})")
        result["after72h"] = aged(back72)
        check(result["after72h"] == 0, f"never below nothing ({result['after72h']})")

        # 4. the own figures wear the sampled pump: wider upper arms, the same forearm
        yield from at_mirror()
        resample()
        yield from until(lambda: look_pump(avatar) > 0, 5, "the mirror gives the pump")
        yield from at_time(world, .3)
        first = mirror.get_editor_property("FirstPersonRest")
        quarter = arm(figure)
        result["half"] = {"look": look_pump(avatar), "firstPerson": look_pump(first) if first else None, **quarter}
        check(abs(look_pump(avatar) - .5) < 1e-6, f"the figure wears 0.50 ({look_pump(avatar)})")
        check(first is not None and abs(look_pump(first) - .5) < 1e-6, "the first-person body wears it too")

        def arms_ok(now, p, label, base=base):
            want = width(p)
            ok = all(abs(now["shoulder"][k] / base["shoulder"][k] - want) < 2e-3 for k in (0, 1)) and \
                abs(now["shoulder"][2] / base["shoulder"][2] - 1) < 2e-3
            check(ok, f"{label}: the upper arm should widen by {want:.4f} in X/Y: {now['shoulder']} (plain {base['shoulder']})")
            check(all(abs(now["elbow"][k] / base["elbow"][k] - 1) < 2e-3 for k in range(3)),
                  f"{label}: the elbow keeps its size: {now['elbow']} (plain {base['elbow']})")
            check(abs(now["fore"] - base["fore"]) < .05 and abs(now["upper"] - base["upper"]) < .05,
                  f"{label}: the arm's lengths stay: {now} (plain {base})")
        arms_ok(quarter, .5, "pump 0.50")
        sent = network.call_method("LocalFrame").split("\n")
        result["halfFrame"] = {"rows": len(sent), "tail": sent[16:]}
        check(len(sent) == 21 and sent[16:] == ["", "", "", "", "0.5"], f"at 0.50 row 21 is 0.5 ({len(sent)} rows, {sent[16:]})")

        def raw():
            saved_ = stats.call_method("LoadStats")
            return {"value": saved_.get_editor_property("GymPump"), "at": str(saved_.get_editor_property("GymPumpAt")),
                    "now": str(u.MathLibrary.utc_now()), "pumpOf": pump()}
        result["beforeFull"] = raw()
        stats.call_method("GrowGymPump", (100,))
        result["afterFull"] = raw()
        check(abs(pump() - 1) < 1e-6, f"the pump stops at 1 ({pump()})")
        resample()
        yield from until(lambda: look_pump(avatar) >= 1, 5, "the full pump")
        yield from at_time(world, .3)
        full = arm(figure)
        result["full"] = full
        arms_ok(full, 1.0, "pump 1")
        yield from close_up(world, cam, figure, "arm-pumped")

        # 5b. another player's pump from the launcher's "bp" row, on a remote figure in front of us
        receiver = pawn.get_component_by_class(u.load_class(None, PEERS))
        feet = pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())
        at = feet + u.MathLibrary.get_forward_vector(u.Rotator(yaw=VIEW["unrealYaw"])) * 140

        def peer_packet(bp):
            row = ["p-pump", "Pumparen", PEER_LOOK, *(f"{v:.2f}" for v in (at.x, at.y, at.z)), f"{VIEW['unrealYaw'] + 180:.2f}",
                   "0", "0", "0", "0", "0"]
            return "\n".join(["1\tself", "\t".join(row), "bp\tp-pump\t" + bp])

        receiver.call_method("ApplyPeers", (peer_packet("0"),))
        peer = yield from until(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, PEER))), None), 10, "peer")
        peer_avatar = yield from until(lambda: peer.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor"), 10, "peer body")
        yield from until(lambda: peer_avatar.get_editor_property("LookCode") == PEER_LOOK, 10, "peer look")
        peer_look = next(c for c in peer_avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
        peer_body = peer_look.get_editor_property("Figure")
        yield from at_time(world, 1.0)
        peer_base = arm(peer_body)
        result["peerPlain"] = {"look": peer_look.get_editor_property("Pump"), **peer_base}
        check(peer_look.get_editor_property("Pump") == 0, "bp 0: the remote figure has no pump")
        yield from close_up(world, cam, peer_body, "peer-plain")
        receiver.call_method("ApplyPeers", (peer_packet("0.73"),))
        yield from at_time(world, .5)
        pumped_peer = arm(peer_body)
        result["peerPumped"] = {"figure": peer.get_editor_property("GymPump"), "look": peer_look.get_editor_property("Pump"), **pumped_peer}
        check(abs(peer_look.get_editor_property("Pump") - .73) < 1e-6 and abs(peer.get_editor_property("GymPump") - .73) < 1e-6,
              f"bp 0.73 sets the remote figure's pump ({result['peerPumped']})")
        arms_ok(pumped_peer, .73, "remote pump 0.73", peer_base)
        yield from close_up(world, cam, peer_body, "peer-pumped")
        receiver.call_method("ApplyPeers", (peer_packet("0"),))
        yield from at_time(world, .5)
        back = arm(peer_body)
        result["peerBack"] = {"look": peer_look.get_editor_property("Pump"), **back}
        check(peer_look.get_editor_property("Pump") == 0, "bp 0 takes the remote pump away")
        arms_ok(back, 0.0, "remote pump back to 0", peer_base)
        receiver.call_method("ApplyPeers", ("1\tself",))

        # 6. a restart of play keeps it
        LEVELS.editor_request_end_play()
        yield from until(lambda: WORLDS.get_game_world() is None, 30, "play ended")
        world, pawn, pc, stats, mirror, avatar = yield from start()
        result["afterRestart"] = pump()
        check(abs(pump() - 1) < 1e-3, f"the saved pump survives a restart ({pump()})")
        yield from until(lambda: look_pump(avatar) >= .99, 5, "the figure wears the saved pump")
        result["afterRestartLook"] = look_pump(avatar)
    except Exception as error:  # noqa: BLE001
        problems.append(f"{type(error).__name__}: {error}")
        result["trace"] = traceback.format_exc()
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
        if view:
            u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(view)
    if problems:
        u.log_error("LUNDEN_GYM_PUMP_TEST_FAILED " + json.dumps(problems, ensure_ascii=False))
        raise RuntimeError("; ".join(problems))
    u.log("LUNDEN_GYM_PUMP_TEST_OK " + json.dumps(result, ensure_ascii=False))
