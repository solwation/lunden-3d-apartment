"""#2355: a caught fish and a shark fin in a player's hand, both ways, on the ordinary L_Lunden (-WithRhi).

  * Ours on the wire: with a kept catch (river_fishing_kept_<n>) or a shark fin (river_fishing_fin_<n>) taken into
    BPC_LundenHand, the presence frame's held row (BPC_LundenNetwork.LocalFrame row 14, the web's `hi`) is 'fish' /
    'sharkfin' (held_kinds.py, src/heldcategory.js); put down, it is empty again.
  * Theirs: replayed "i" rows through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) show the web's proxy
    (SM_LundenHeld_fish / _sharkfin, avatar-held.json) at the other player's right wrist plus its offset, and an empty
    row takes it away.
Writes Saved/HeldFish2355/result.json and pictures; logs LUNDEN_HELD_FISH_OK.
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
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["riverFishing"]
ITEMS = {i["key"]: i for i in json.loads((REPO / "tools/unreal-engine/avatar-held.json").read_text(encoding="utf-8"))["items"]}
LOOK = "012340100177"
OUT = PROJECT / "Saved/HeldFish2355"
OWN = (("river_fishing_kept_0", "fish"), ("river_fishing_fin_0", "sharkfin"))
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_HELD_FISH {name}: {'ok' if ok else 'FAILED'} {detail}")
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
        network, hand = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, HAND))

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        # on the river bank (as test_peer_held.py): the other player facing us, the fishing level streamed
        stance = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)
        feet = ground(stance)
        eye = ground(stance + u.Vector(185, 0, 0))
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(eye.x, eye.y, eye.z + half + 3), False, True)
        yield from wait(6.0)
        feet = ground(stance)

        # 1. ours on the wire
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]

        def row():
            f = network.call_method("LocalFrame").split("\n")
            return f[14] if len(f) > 14 else None

        empty_row = row()
        sent = {}
        for ident, want in OWN:
            boxes = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + ident)
            if ident not in tags or not boxes:
                check("own_" + want, False, known=ident in tags, boxes=len(boxes))
                continue
            box = boxes[0]
            thing = box.get_attach_parent_actor() or box
            hand.call_method("Take", (tags.index(ident), thing, box))
            yield from wait(0.3)
            sent[want] = row()
            hand.call_method("Release", (pawn.get_actor_location() + u.Vector(80, 0, -half), u.Rotator(), False))
            yield from wait(0.3)
            sent[want + "-after"] = row()
            check("own_" + want, sent[want] == want and sent[want + "-after"] == "", id=ident, sent=sent[want],
                  after=sent[want + "-after"], empty=empty_row)
        result["samples"]["own"] = sent
        check("own_empty_hand", empty_row == "", empty=empty_row)

        # 2. theirs, from replayed rows
        state = {"key": "", "yaw": 0.0}  # (facing us)

        def packet():
            r = ["p-fish", "Fiskare", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z)], f"{state['yaw']:.2f}", "0.00", "0", "0", "0", "0.00"]
            return "1\tself\n" + "\t".join(r) + "\ni\tp-fish\t" + state["key"]

        peer_class = u.load_class(None, PEER)

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-fish"]
            return found[0] if found else None

        def hold(key, seconds=1.5):
            state["key"] = key
            finish = now() + seconds
            while now() < finish:
                feed()
                yield
            actor = feed()
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
            figure = look.get_editor_property("Figure")
            at, turn = avatar.get_actor_location(), avatar.get_actor_rotation()

            def local(where):
                v = u.MathLibrary.inverse_transform_location(u.Transform(at, turn), where)
                return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

            item = next(c for c in actor.get_components_by_class(u.SceneComponent) if c.get_name() == "HeldItem")
            mesh = item.get_editor_property("static_mesh")
            s = {"visible": item.is_visible(), "mesh": mesh.get_name() if mesh else None, "item": local(item.get_world_location()),
                 "handR": local(figure.get_socket_location("handR"))}
            result["samples"][key or "empty"] = s
            return s

        def shot(name):
            yield from wait(0.2)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                        feet + u.Vector(0, 0, 95)))
            u.SystemLibrary.execute_console_command(game, "fov 65", pc)
            yield from wait(0.5)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.SystemLibrary.execute_console_command(game, "fov 0", pc)

        empty = yield from hold("")
        check("peer_empty_hand", not empty["visible"], **empty)
        for key in ("fish", "sharkfin"):
            s = yield from hold(key)
            want_item = [a + b for a, b in zip(s["handR"], ITEMS[key]["offsetCm"])]
            check("peer_holds_" + key, s["visible"] and s["mesh"] == "SM_LundenHeld_" + key and math.dist(s["item"], want_item) < 6,
                  wantItem=[round(v, 1) for v in want_item], **s)
            yield from shot("unreal-peer-" + key)
        after = yield from hold("")
        check("peer_puts_it_away", not after["visible"], **after)
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_HELD_FISH_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_HELD_FISH_OK")
