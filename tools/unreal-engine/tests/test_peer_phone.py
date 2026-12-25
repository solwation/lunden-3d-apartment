"""#2348: the phone another player holds while typing in the chat or away, on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers, the launcher's figure, "i"
and "ty" rows): typing and away bring the right wrist to the web's target (src/avatartype.js) with the phone and its light
in the hand and the head bowed; stopping, or holding a thing, puts it away. Writes Saved/PeerPhone2348/result.json and
pictures; logs LUNDEN_PEER_PHONE_OK.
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
DATA = json.loads((REPO / "tools/unreal-engine/avatar-phone.json").read_text(encoding="utf-8"))
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerPhone2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_PHONE {name}: {'ok' if ok else 'FAILED'} {detail}")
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
    hour = {"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
            "Rain": 0.0, "Snow": 0.0, "Wet": 0.0}
    sky.set_editor_properties(hour)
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
        state = {"typing": "0", "away": "0", "held": ""}

        def packet():
            row = ["p-phone", "Skrivare", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z)], "0.00", "0.00", "0",
                   state["away"], "0", "0.00"]
            return "\n".join(("1\tself", "\t".join(row), "i\tp-phone\t" + state["held"], "ty\tp-phone\t" + state["typing"]))

        peer_class = u.load_class(None, PEER)

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-phone"]
            return found[0] if found else None

        def sample(name, seconds=1.5, **changes):
            state.update(changes)
            finish = now() + seconds
            while now() < finish:
                feed()
                yield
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

            parts = {c.get_name(): c for c in actor.get_components_by_class(u.SceneComponent)}
            s = {"body": parts["PhoneBody"].is_visible(), "screen": parts["PhoneScreen"].is_visible(),
                 "light": parts["PhoneLight"].is_visible(), "phone": local(parts["PhoneBody"].get_world_location()),
                 "lightAhead": round(math.dist(local(parts["PhoneLight"].get_world_location()),
                                               local(parts["PhoneBody"].get_world_location())), 2),
                 "handR": local(figure.get_socket_location("handR")), "handL": local(figure.get_socket_location("handL")),
                 "head": local(figure.get_socket_location("head")), "scale": round(figure.get_world_scale().z, 3),
                 "w": round(look.get_editor_property("PhoneW"), 3), "headDeg": round(look.get_editor_property("PhoneHeadDeg"), 1)}
            result["samples"][name] = s
            return s

        def shot(name, height=115, from_side=None):
            yield from wait(0.2)
            if from_side:
                spot = ground(feet + from_side)
                pawn.set_actor_location(u.Vector(spot.x, spot.y, spot.z + half + 3), False, True)
                yield from wait(0.3)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), feet + u.Vector(0, 0, height)))
            for _ in range(20):
                feed()
                yield from wait(0.05)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)

        def at_target(s):
            x, y, z = DATA["typing"]["at"]  # web: left, up, ahead (m)
            want = [z * 100 * s["scale"], -x * 100 * s["scale"], y * 100 * s["scale"]]
            off = math.dist(s["handR"], want)
            offset = math.dist(s["phone"], [a + b for a, b in zip(s["handR"], DATA["phone"]["offsetCm"])])
            return off, offset

        idle = yield from sample("idle")
        check("no_phone_at_rest", not (idle["body"] or idle["screen"] or idle["light"]) and idle["w"] == 0, **idle)
        typing = yield from sample("typing", typing="1")
        off, offset = at_target(typing)
        check("typing_takes_out_the_phone", typing["body"] and typing["screen"] and typing["light"] and off < 8 and offset < 4
              and typing["w"] == 1 and 0.5 < typing["lightAhead"] < 1.5,  # #3311: the light 1 cm in front, not inside
              off=round(off, 1), offset=round(offset, 1), **typing)
        check("head_bows_and_left_arm_rests", typing["headDeg"] > 25 and typing["head"][2] < idle["head"][2] - 0.3
              and math.dist(typing["handL"], idle["handL"]) < 8, **typing)
        yield from shot("unreal-phone-typing")
        yield from shot("unreal-phone-typing-side", from_side=u.Vector(90, -110, 0))
        # over the shoulder: the screen with its chat, then the glow after dark
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(feet + u.Vector(-22, 38, 130), False, True)
        yield from shot("unreal-phone-screen", height=128)
        live, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        live.set_editor_property("Hour", 0.5)
        yield from wait(4.0)
        pawn.set_actor_location(feet + u.Vector(150, -70, 70), False, True)
        yield from shot("unreal-phone-night", height=125)
        live.set_editor_property("Hour", 13.0)
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        pawn.set_actor_location(u.Vector(eye.x, eye.y, eye.z + half + 3), False, True)
        stopped = yield from sample("stopped", typing="0")
        check("phone_put_away", not (stopped["body"] or stopped["light"]) and math.dist(stopped["handR"], idle["handR"]) < 8, **stopped)
        away = yield from sample("away", away="1")
        off, offset = at_target(away)
        check("away_looks_down_at_the_phone", away["body"] and off < 8 and offset < 4, off=round(off, 1), **away)
        cup = yield from sample("holding_a_cup", held="cup", typing="1")
        check("a_held_thing_keeps_the_phone_away", not (cup["body"] or cup["light"]) and cup["w"] == 0, **cup)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_PHONE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_PHONE_OK")
