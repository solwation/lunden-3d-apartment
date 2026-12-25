"""#2348: another player's figure reaching for a door handle or a thing, on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers, the launcher's figure, "i"
and "rc" rows): the nearer free hand goes to the web's wrist target (src/avatarreach.js reachPose samples), a low one
with a squat and a bowed head, the other hand when the nearer one holds a cup, nothing while seated or out of range;
a door and a thing at home are looked up in the game. Writes Saved/PeerReach2348/result.json and pictures; logs
LUNDEN_PEER_REACH_OK.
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
DATA = json.loads((REPO / "tools/unreal-engine/avatar-reach.json").read_text(encoding="utf-8"))
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerReach2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_REACH {name}: {'ok' if ok else 'FAILED'} {detail}")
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

        # on the river bank: open ground in the sun, the other player facing us
        stance = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)
        feet = ground(stance)
        eye = ground(stance + u.Vector(185, 0, 0))
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(eye.x, eye.y, eye.z + half + 3), False, True)
        yield from wait(1.0)
        state = {"pose": "0", "held": "", "seq": 0, "reach": None, "feet": feet}

        def packet():
            at = state["feet"]
            row = ["p-reach", "Sträckare", LOOK, *[f"{v:.2f}" for v in (at.x, at.y, at.z)], "0.00", "0.00", "0", "0",
                   state["pose"], "0.00"]
            rows = ["1\tself", "\t".join(row), "i\tp-reach\t" + state["held"]]
            if state["reach"]:
                kind, key, where = state["reach"]
                rows.append("\t".join(["rc", "p-reach", str(state["seq"]), kind, key, *[f"{v:.2f}" for v in where]]))
            return "\n".join(rows)

        peer_class = u.load_class(None, PEER)

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-reach"]
            return found[0] if found else None

        def run_for(seconds):
            finish = now() + seconds
            while now() < finish:
                feed()
                yield

        def read(name):
            actor = feed()
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            figure = look.get_editor_property("Figure")
            look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
            at, turn = avatar.get_actor_location(), avatar.get_actor_rotation()

            def local(where):  # forward, right, up from the feet, cm
                v = u.MathLibrary.inverse_transform_location(u.Transform(at, turn), where)
                return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

            s = {"handR": local(figure.get_socket_location("handR")), "handL": local(figure.get_socket_location("handL")),
                 "head": local(figure.get_socket_location("head")), "scale": round(figure.get_world_scale().z, 3),
                 **{k: round(look.get_editor_property(k), 3) for k in
                    ("ReachT", "ReachW", "ReachSide", "ReachCrouch", "ReachHeadDeg")}}
            result["samples"][name] = s
            return s

        def place(local, scale=1.0):  # web figure frame (left, up, ahead m) -> world; the figure faces +X
            x, y, z = local
            return [state["feet"].x + z * 100, state["feet"].y - x * 100, state["feet"].z + y * 100]

        def reach(name, kind, key, where, seconds=0.55, shot_name=None, **changes):
            state.update(changes)
            state["reach"] = None
            yield from run_for(1.3)
            state["seq"] += 1
            state["reach"] = (kind, key, where)
            yield from run_for(seconds)
            s = read(name)
            if shot_name:  # held mid-reach while the picture is taken
                u.GameplayStatics.set_global_time_dilation(game, 0.001)
                path = OUT / (shot_name + ".png")
                path.unlink(missing_ok=True)
                requested = viewport_capture.request(game, path, pc, (1280, 720))
                yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, shot_name, 20)
                result["shots"][shot_name] = viewport_capture.verify(path, requested)
                u.GameplayStatics.set_global_time_dilation(game, 1.0)
            return s

        def wrist_off(s, hand, sample, mirrored=False):
            x, y, z = sample["at"]
            x = -x if mirrored else x
            want = [z * 100 * s["scale"], -x * 100 * s["scale"], y * 100 * s["scale"]]
            return round(math.dist(s["hand" + hand], want), 1), [round(v, 1) for v in want]

        yield from run_for(1.0)
        rest = read("rest")
        # from its right side, so that the reach forward shows
        side = ground(feet + u.Vector(50, 190, 0))
        pawn.set_actor_location(u.Vector(side.x, side.y, side.z + half + 3), False, True)
        yield from run_for(0.5)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    feet + u.Vector(20, 0, 90)))
        # (the Unreal arm is shorter than the web's: the wrist stops about 12 cm short of a target at full stretch)
        samples = {s["name"]: s for s in DATA["samples"]}
        handle = yield from reach("handle", "at", "", place(samples["handle"]["local"]), shot_name="unreal-reach-handle")
        off, want = wrist_off(handle, "R", samples["handle"])
        check("right_hand_to_the_handle", handle["ReachSide"] == -1 and handle["ReachW"] == 1 and off < 13
              and math.dist(handle["handL"], rest["handL"]) < 8 and handle["ReachCrouch"] == 0, off=off, want=want, **handle)
        low = yield from reach("low", "at", "", place(samples["low"]["local"]), shot_name="unreal-reach-low")
        off, want = wrist_off(low, "L", samples["low"])
        check("left_hand_down_to_a_low_thing", low["ReachSide"] == 1 and off < 15 and low["head"][2] < rest["head"][2] - 25
              and abs(low["ReachCrouch"] - samples["low"]["crouch"]) < 0.02, off=off, want=want, **low)
        after = yield from reach("after", "at", "", place(samples["handle"]["local"]), seconds=1.4)
        check("back_to_rest", after["ReachT"] < 0 and after["ReachW"] == 0 and math.dist(after["handR"], rest["handR"]) < 8
              and abs(after["head"][2] - rest["head"][2]) < 4, **after)
        cup = yield from reach("cup", "at", "", place(samples["handle"]["local"]), held="cup")
        check("other_hand_when_the_near_one_is_full", cup["ReachSide"] == 1 and cup["handL"][2] > rest["handL"][2] + 8, **cup)
        seated = yield from reach("seated", "at", "", place(samples["handle"]["local"]), held="", pose="1")
        check("seated_does_not_reach", seated["ReachW"] == 0, **seated)
        far = yield from reach("far", "at", "", place([0.0, 1.0, 3.0]), pose="0")
        check("out_of_range_does_not_reach", far["ReachW"] == 0 and math.dist(far["handR"], rest["handR"]) < 8, **far)
        # a door and a thing the launcher only names
        net = receiver.get_editor_property("DoorCentres")
        wire, centre = "w0", net["w0"]
        state["feet"] = u.Vector(centre.x - 55, centre.y - 25, 0)
        door = yield from reach("door", "door", wire, [0, 0, 0])
        check("door_by_its_wire_id", door["ReachW"] == 1 and door["ReachSide"] != 0, **door)
        tags = receiver.get_editor_property("ThingTags")
        found = None
        for key, tag in tags.items():
            boxes = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            if boxes:
                found = (key, boxes[0].get_actor_location())
                break
        if found:
            key, where = found
            state["feet"] = u.Vector(where.x - 55, where.y, where.z - 90)
            thing = yield from reach("thing", "thing", key, [0, 0, 0])
            check("thing_at_home_by_its_wire_id", thing["ReachW"] == 1 and thing["ReachSide"] != 0, wire=key, **thing)
        else:
            check("thing_at_home_by_its_wire_id", False, reason="no shared thing is streamed in")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_REACH_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_REACH_OK")
