"""#2348: another player lying down, sleeping and getting up (src/avatarsleep.js, src/avatarmotion.js), on the ordinary
L_Lunden (-WithRhi).

The other player comes through the production receiver with pose 0 -> 2 -> 0: the get-down sequence passes sitting and
legs-up before lying, the eyes shut and the breath slows after a while (the wait is shortened here), the sleeper turns on
the side about the hips, and getting up stays by the bed until the last leg glides to where they stand. Pictures from the
figure's right side. Logs LUNDEN_PEER_SLEEP_OK.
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
OUT = PROJECT / "Saved/PeerSleep2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_SLEEP {name}: {'ok' if ok else 'FAILED'} {detail}")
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
        # the bed: 70 cm below the ground's eye level, so that the lying hips (0.9 m over the anchor) sit low over the grass
        bed = feet + u.Vector(0, 0, -62)
        stand = feet + u.Vector(0, 75, 0)
        state = {"pose": "0", "at": stand}

        def packet():
            at = state["at"]
            row = ["p-sleep", "Sovare", LOOK, *[f"{v:.2f}" for v in (at.x, at.y, at.z)], "0.00", "0.00", "0", "0", state["pose"], "0.00"]
            return "1\tself\n" + "\t".join(row)

        peer_class = u.load_class(None, PEER)

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-sleep"]
            return found[0] if found else None

        def parts_of():
            child = next(c for c in feed().get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            return avatar, look

        def read(name):
            avatar, look = parts_of()
            figure = look.get_editor_property("Figure")
            body = next(c for c in avatar.get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body")

            def local(where):  # forward, right, up from the lying anchor, cm
                v = where - bed
                return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

            s = {n: local(figure.get_socket_location(n)) for n in ("head", "hips", "handR", "handL", "footR", "footL")}
            mat = figure.get_material(0)
            s.update({k: round(look.get_editor_property(k), 3) for k in ("SleepEyes", "SleepDepth", "SleepRoll", "BlinkValue")})
            s.update(lieOn=bool(avatar.get_editor_property("LieOn")), lieT=round(avatar.get_editor_property("LieT"), 2),
                     blink=round(mat.get_scalar_parameter_value("Blink"), 3),
                     body=[round(v, 1) for v in (body.relative_location.x, body.relative_location.y, body.relative_location.z)])
            result["samples"][name] = s
            return s

        def run_for(seconds):
            finish = now() + seconds
            while now() < finish:
                feed()
                yield

        def shot(name):
            u.GameplayStatics.set_global_time_dilation(game, 0.001)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)

        # level with the lying figure (the ground falls away beside the spot): flying, so that the view stays there
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(feet + u.Vector(0, 230, 0), False, True)
        yield from run_for(1.0)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    feet + u.Vector(0, 0, 45)))
        standing = read("standing")
        check("standing_has_no_sequence", not standing["lieOn"] and standing["body"] == [0, 0, 0], **standing)
        _, look = parts_of()
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)

        state.update(pose="2", at=bed)
        yield from run_for(0.6)
        sit = read("down_sit")
        check("sits_up_on_the_bed_first", sit["lieOn"] and sit["head"][2] > sit["hips"][2] + 45
              and sit["footR"][0] > sit["hips"][0] + 25, **sit)
        yield from shot("unreal-sleep-sit")
        yield from run_for(0.8)
        legs = read("down_legs")
        check("then_swings_the_legs_up", legs["lieOn"] and legs["footR"][0] > sit["footR"][0] + 20
              and legs["head"][2] < sit["head"][2] - 5, **legs)
        yield from shot("unreal-sleep-legs")
        yield from run_for(1.8)
        lie = read("lying")
        check("and_lies_back", not lie["lieOn"] and lie["head"][0] < lie["hips"][0] - 45 and lie["head"][2] < sit["head"][2] - 30
              and lie["SleepEyes"] == 0 and lie["body"] == [0, 0, 0], **lie)

        # asleep: the wait shortened (the web: 10 ... 16 s), the eyes close in 2.5 s
        _, look = parts_of()
        never = u.PropertyAccessChangeNotifyMode.NEVER
        look.set_editor_property("SleepAfter", 4.0, never)
        look.set_editor_property("SleepWait", 1.0, never)
        yield from run_for(1.5 + 2.6)
        shut = read("asleep")
        check("eyes_shut_asleep", shut["SleepEyes"] == 1 and shut["blink"] == 1 and shut["SleepDepth"] > 0.2, **shut)
        yield from shot("unreal-sleep-lie")
        yield from run_for(1.0 + 2.4)
        turned = read("on_the_side")
        away = math.dist(turned["handR"], shut["handR"])
        check("turns_on_the_side_about_the_hips", abs(abs(turned["SleepRoll"]) - 0.5) < 0.01 and away > 6
              and math.dist(turned["hips"], shut["hips"]) < 4, moved=round(away, 1), **turned)
        yield from shot("unreal-sleep-side")

        state.update(pose="0", at=stand)
        yield from run_for(0.5)
        rising = read("up_start")
        check("gets_up_by_the_bed", rising["lieOn"] and abs(rising["hips"][1] - lie["hips"][1]) < 12 and rising["SleepEyes"] < 0.2, **rising)
        yield from run_for(0.9)
        knees = read("up_knees")
        check("pulls_the_knees_up", knees["lieOn"] and knees["head"][2] > knees["hips"][2] + 30 and abs(knees["hips"][1]) < 12, **knees)
        yield from run_for(1.6)
        stood = read("stood")
        check("stands_where_the_player_is", not stood["lieOn"] and stood["body"] == [0, 0, 0] and stood["blink"] < 0.99
              and abs(stood["hips"][1] - 75) < 10 and stood["head"][2] - stood["footR"][2] > 120, **stood)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_SLEEP_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_SLEEP_OK")
