"""#3011: other players see the outdoor gym's training poses (src/remote-pose.js gx, src/gymbodypose.js), in L_Lunden PIE.

1. Sending: training räckhäv (E, F part of the way up), BPC_LundenNetwork.LocalFrame is the frame the launcher reads: 20
   rows, row 20 "6,<the effort level>", the position the web's root (gym-contract.json poses at the level and BodyScale)
   and the yaw the apparatus heading; E ends and the frame is an ordinary one again (no row 20).
2. Receiving: a remote player's row at the räckhäv root with "gx id 6 0.5" (the launcher's row) gets SetGym: kind 6,
   the look's GymAlpha 1 and both hands of the drawn figure on the web's targets (halfway up, gym-contract.json hands);
   "gx id 4 1" moves them to the dips' bars; "gx id 0 0" lets go and the hands drop back.
3. The shared bench-press log (src/outdoorgym.js observe): a remote presser ("gx id 7 phase") at the press's root lifts
   the log to LogBase + phase × LogLift × its height scale (within 0.5 cm). A tall presser lies with their head back
   and feet forward, and a local press with the same profile uses that scale offline. Of two pressers the lower id wins even
   when it came later; phase 0 and kind 0 leave the log at rest, so does a presser 3 m from the log; and the own press
   wins over a remote one.
Writes Saved/GymPose3011/result.json and (with an RHI) pictures; logs LUNDEN_GYM_POSE_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
REST = "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "495374113"
BENCH_LOOK = "444321113200"  # 200 cm, chosen in the profile (avatar-parts.json)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = PROJECT / "Saved/GymPose3011"
CONTRACT = json.loads((TOOLS / "gym-contract.json").read_text(encoding="utf-8"))
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["outdoorGym"]
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(400)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_GYM_POSE_PROBLEM " + what)
    return ok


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


def picture(world, pc, name):
    if not RHI:
        return
    target = OUT / (name + ".png")
    target.unlink(missing_ok=True)
    expected = viewport_capture.request(world, target, pc)
    yield from until(lambda: target.is_file() and target.stat().st_size > 32, 15, name)
    viewport_capture.verify(target, expected)
    result.setdefault("pictures", []).append(name + ".png")


def root_of(pose, level, scale):
    v = [pose["base"][i] + level * pose["cycle"][i] + scale * pose["scale"][i] + level * scale * pose["both"][i] for i in range(3)]
    return u.Vector(*v)


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    slots = save_isolation.isolate()
    try:
        LEVELS.editor_request_begin_play()
        world = yield from until(WORLDS.get_game_world, 40, "game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
        pc = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        receiver = pawn.get_component_by_class(u.load_class(None, PEERS))
        gym = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:outdoor-gym") or [None])[0], 20, "gym")
        store = u.get_default_object(u.load_class(None, SAVE))
        store.call_method("SetLookCode", (LOOK, world))
        sky = (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky") or [None])[0]
        if sky:
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14, "TimeScale": 0,
                                       "Rain": 0, "Snow": 0, "Wet": 0})
            sky.call_method("UpdateSky")

        # 1. sending while training räckhäv
        pull = next(s for s in SPEC["stations"] if s["id"] == "pullup")
        i = SPEC["stations"].index(pull)
        yield from place(world, pawn, u.Vector(*pull["entry"]))
        pick = u.Vector(*pull["pick"]["centre"])
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), pick))
        yield from at_time(world, .3)
        plain = network.call_method("LocalFrame").split("\n")
        result["plainRows"] = len(plain)
        check(len(plain) < 20, f"standing sends an ordinary frame ({len(plain)} rows)")
        resting = pawn.get_component_by_class(u.load_class(None, REST))
        rustles_before = resting.get_editor_property("Rustles")
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == i and gym.get_editor_property("Alpha") >= 1, 4, "räckhäv")
        arrival = resting.get_editor_property("RustleAt")
        entry_eye = u.Vector(*pull["eyes"][0])
        entry_error = (arrival - entry_eye).length()  # RustleAt is a live Unreal property, updated again on exit.
        check(resting.get_editor_property("Rustles") == rustles_before + 1 and entry_error < 1,
              f"entering the gym rustles once at the station eye ({arrival})")
        for _ in range(4):
            yield from press(world, pc, "F")
        sent = network.call_method("LocalFrame").split("\n")
        level = gym.get_editor_property("Level")
        scale = gym.get_editor_property("LifterScale")
        result["sent"] = {"rows": len(sent), "row20": sent[-1] if sent else None, "level": level, "scale": scale,
                          "feet": sent[3:6] if len(sent) > 6 else None, "yaw": sent[6] if len(sent) > 6 else None}
        if check(len(sent) == 20, f"training sends 20 rows ({len(sent)})"):
            kind, phase = sent[19].split(",")
            check(kind == "6" and abs(float(phase) - level) < 0.02, f"row 20 is räckhäv at the level {level:.3f}: {sent[19]!r}")
            want = root_of(CONTRACT["poses"]["pullup"], float(phase), scale)
            got = u.Vector(*(float(v) for v in sent[3:6]))
            result["sent"]["rootError"] = round((got - want).length(), 2)
            check((got - want).length() < 2, f"the position is the web's root {want} (sent {got})")
            check(abs(float(sent[6]) - gym.get_editor_property("CurrentYaw")) < .1 and abs(float(sent[6]) - pull["yaw"]) < .1,
                  f"the yaw is the apparatus heading {pull['yaw']} (sent {sent[6]})")
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 3, "E ends")
        yield
        departure = resting.get_editor_property("RustleAt")
        stand_eye = gym.get_editor_property("StandLocation") + u.Vector(0, 0, pawn.get_editor_property("base_eye_height"))
        result["rustles"] = {"count": resting.get_editor_property("Rustles") - rustles_before,
                             "entryErrorCm": round(entry_error, 2), "exitErrorCm": round((departure - stand_eye).length(), 2)}
        check(result["rustles"]["count"] == 2 and result["rustles"]["exitErrorCm"] < 1,
              f"leaving the gym rustles once at the standing eye: {result['rustles']}")
        after = network.call_method("LocalFrame").split("\n")
        result["afterRows"] = len(after)
        check(len(after) < 20 and network.get_editor_property("GymWire") == "", f"after training an ordinary frame ({len(after)} rows)")

        # 2. a remote player hanging in räckhäv, then on the dips, then letting go
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        hang = root_of(CONTRACT["poses"]["pullup"], .5, 1.0)
        dips = next(s for s in SPEC["stations"] if s["id"] == "dips")

        def packet(at, yaw, gx):
            f = list(frame)
            f[2:7] = [LOOK, *(f"{v:.2f}" for v in (at.x, at.y, at.z)), f"{yaw:.2f}"]
            f[7:11] = ["0", "0", "0", "0"]
            return "\n".join(["1\tself", "\t".join(["p-gym", "Gymmaren", *f[2:9], "0", *f[9:11]]), "gx\tp-gym\t" + gx])

        receiver.call_method("ApplyPeers", (packet(hang, pull["yaw"], "0\t0"),))
        figure = yield from until(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, PEER))), None), 10, "peer")
        avatar = yield from until(lambda: figure.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor"), 10, "peer body")
        yield from until(lambda: avatar.get_editor_property("LookCode") == LOOK, 10, "peer look")
        look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
        body = look.get_editor_property("Figure")
        yield from at_time(world, 1.0)

        def hands():
            space = u.RelativeTransformSpace.RTS_COMPONENT
            return [body.get_socket_transform(b, space).translation for b in ("handL", "handR")]

        rest = hands()

        def posed(kind, phase, label):
            h = CONTRACT["hands"][str(kind)]
            want = [u.Vector(*[a + phase * (b - a) for a, b in zip(h[lo], h[hi])]) for lo, hi in (("left", "leftUp"), ("right", "rightUp"))]
            yield from at_time(world, .8)
            got = hands()
            err = [round((g - w).length(), 2) for g, w in zip(got, want)]
            result[label] = {"kind": figure.get_editor_property("GymKind"), "phase": figure.get_editor_property("GymPhase"),
                             "alpha": look.get_editor_property("GymAlpha"), "handError": err,
                             "hands": [[round(v, 1) for v in g.to_tuple()] for g in got]}
            check(figure.get_editor_property("GymKind") == kind and abs(figure.get_editor_property("GymPhase") - phase) < 1e-3,
                  f"{label}: SetGym took kind {kind} phase {phase}")
            check(look.get_editor_property("GymAlpha") == 1, f"{label}: the look holds the gym hands")
            check(max(err) < 3, f"{label}: the hands reach the web's targets {want} (off by {err})")

        receiver.call_method("ApplyPeers", (packet(hang, pull["yaw"], "6\t0.5"),))
        yield from posed(6, .5, "pullup")
        yield from picture(world, pc, "remote-pullup")
        dip_root = root_of(CONTRACT["poses"]["dips"], 1.0, 1.0)
        receiver.call_method("ApplyPeers", (packet(dip_root, dips["yaw"], "4\t1"),))
        yield from posed(4, 1.0, "dips")
        receiver.call_method("ApplyPeers", (packet(dip_root, dips["yaw"], "0\t0"),))
        yield from at_time(world, .8)
        dropped = hands()
        result["released"] = {"kind": figure.get_editor_property("GymKind"), "alpha": look.get_editor_property("GymAlpha"),
                              "fromRest": [round((d - r).length(), 2) for d, r in zip(dropped, rest)]}
        check(figure.get_editor_property("GymKind") == 0 and look.get_editor_property("GymAlpha") == 0, "gx 0 lets go")
        check(max(result["released"]["fromRest"]) < 5, f"the hands drop back to the plain pose ({result['released']['fromRest']})")

        # 3. the shared bench-press log follows the lowest-id remote presser within reach
        bench = next(s for s in SPEC["stations"] if s["id"] == "press")
        log = gym.get_editor_property("Log")
        base = gym.get_editor_property("LogBase")
        lift = gym.get_editor_property("LogLift")
        reach = CONTRACT["observer"]["reachCm"]
        store.call_method("SetLookCode", (BENCH_LOOK, world))
        local_scale = 200 / 175  # expected from the selected 200 cm profile, without a launcher connection
        lying = root_of(CONTRACT["poses"]["press"], .5, local_scale)
        yield from place(world, pawn, u.Vector(*bench["entry"]))
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), base))

        def many(rows):
            lines = ["1\tself"]
            for pid, at, gx in rows:
                # PlayerRoom and the web send posture 2 in the ordinary row for both lying exercises.
                pose = "2" if gx.split("\t")[0] in ("5", "7") else "0"
                f = list(frame)
                f[2:7] = [BENCH_LOOK, *(f"{v:.2f}" for v in (at.x, at.y, at.z)), f"{bench['yaw']:.2f}"]
                f[7:11] = ["0", "0", pose, "0"]
                lines.append("\t".join([pid, "Gymmare " + pid, *f[2:9], "0", *f[9:11]]))
            lines += ["gx\t" + pid + "\t" + gx for pid, _, gx in rows]
            return "\n".join(lines)

        def figure_of(pid):
            return next((a for a in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, PEER))
                         if a.get_editor_property("PeerId") == pid), None)

        def scale_of(pid):
            body = figure_of(pid).get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
            return body.get_editor_property("HeightScale")

        def log_at(label, rows, want_phase, want_id):
            receiver.call_method("ApplyPeers", (many(rows),))
            yield from at_time(world, 1.0)
            got = log.get_actor_location().z - base.z
            scale = scale_of(want_id) if want_id else 1.0
            want = want_phase * lift * scale
            result.setdefault("log", {})[label] = {"lift": round(got, 2), "want": round(want, 2), "scale": scale,
                                                   "watched": gym.get_editor_property("WatchedId")}
            check(abs(got - want) < .5, f"{label}: the log is {want:.2f} cm up (phase {want_phase} of {want_id or 'nobody'}), not {got:.2f}")
            check(gym.get_editor_property("WatchedId") == (want_id or ""), f"{label}: the log follows {want_id or 'nobody'}")

        yield from log_at("alone", [("p-c", lying, "7\t0.9")], .9, "p-c")
        presser = figure_of("p-c").get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
        mesh = presser.get_editor_property("Look").get_editor_property("Figure")
        hips = mesh.get_socket_location("hips")
        head = mesh.get_socket_location("head") - hips
        foot = mesh.get_socket_location("footL") - hips
        facing = presser.get_actor_forward_vector()
        result["log"]["posture"] = {"pose": presser.get_editor_property("Pose"), "headAlong": round(head.dot(facing), 1),
                                     "footAlong": round(foot.dot(facing), 1), "footRise": round(foot.z, 1)}
        check(presser.get_editor_property("Pose") == 2 and head.dot(facing) < -36 and foot.dot(facing) > 60 and abs(foot.z) < 27,
              f"the remote presser lies along the bench: {result['log']['posture']}")
        # Look across the bench from normal standing height; a view from its end hides the body behind the log.
        yield from place(world, pawn, lying + presser.get_actor_right_vector() * 210 - facing * 45)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), hips))
        yield from at_time(world, .3)
        yield from picture(world, pc, "remote-press")
        yield from log_at("lowerId", [("p-c", lying, "7\t0.9"), ("p-b", lying, "7\t0.5")], .5, "p-b")
        yield from log_at("phaseZero", [("p-c", lying, "0\t0"), ("p-b", lying, "7\t0")], 0, "p-b")
        yield from log_at("kindZero", [("p-c", lying, "0\t0"), ("p-b", lying, "0\t0")], 0, None)
        far = u.Vector(base.x + 300, base.y, lying.z)
        yield from log_at("far", [("p-b", far, "7\t0.5")], 0, None)
        check(300 > reach, f"3 m is outside the web's reach ({reach} cm)")

        # the own press wins over a remote presser
        receiver.call_method("ApplyPeers", (many([("p-b", lying, "7\t0.5")]),))
        yield from at_time(world, 1.0)
        check(log.get_actor_location().z - base.z > .4 * lift * scale_of("p-b"), "the remote presser lifts the log before the own press")
        check(local_scale > 1.10 and abs(local_scale - scale_of("p-b")) < .001,
              f"both lifters use the chosen tall figure ({local_scale:.3f}, {scale_of('p-b'):.3f})")
        yield from place(world, pawn, u.Vector(*bench["entry"]))
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                     u.Vector(*bench["pick"]["centre"])))
        yield from at_time(world, .3)
        press_station = SPEC["stations"].index(bench)
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == press_station and gym.get_editor_property("Alpha") >= 1, 4, "bänkpress")
        for _ in range(5):
            yield from press(world, pc, "F")
        check(abs(gym.get_editor_property("LifterScale") - local_scale) < .001, "the offline gym reads the chosen profile height")
        own = log.get_actor_location().z - base.z
        level = gym.get_editor_property("Level")
        want = level * lift * local_scale
        result["log"]["own"] = {"lift": round(own, 2), "level": level, "want": round(want, 2), "scale": local_scale}
        check(abs(want - level * lift) > 1 and abs(own - want) < .5,
              f"the local log rises {own:.2f} cm, expected {want:.2f} for the lifter's height")
        # Precedence has been measured. Show the local player's view on an otherwise empty bench.
        receiver.call_method("ApplyPeers", ("1\tself",))
        yield from at_time(world, .3)
        yield from press(world, pc, "F")
        yield from picture(world, pc, "own-press")
        yield from press(world, pc, "E")
        yield from until(lambda: gym.get_editor_property("Station") == -1, 3, "E ends the press")
        receiver.call_method("ApplyPeers", ("1\tself",))
        yield from at_time(world, .5)
        check(abs(log.get_actor_location().z - base.z) < .1, "with nobody pressing the log rests")
    except Exception as error:  # noqa: BLE001
        problems.append(f"{type(error).__name__}: {error}")
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
    if problems:
        u.log_error("LUNDEN_GYM_POSE_TEST_FAILED " + json.dumps(problems, ensure_ascii=False))
        raise RuntimeError("; ".join(problems))
    u.log("LUNDEN_GYM_POSE_TEST_OK " + json.dumps(result, ensure_ascii=False))
