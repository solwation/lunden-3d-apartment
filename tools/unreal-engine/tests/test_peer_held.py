"""#2348: what another player holds (the web's `hi`), on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers with the launcher's "i" rows):
for each held category the figure shows its proxy (avatar-held.json), the thing sits at the right wrist plus its offset,
the wrists reach the web's carry targets (src/avatarcarry.js) within a few centimetres, two-handed things take both arms,
an aiming thing follows the gaze pitch, the flashlight's lamp follows the wrist, and an empty hand lets the arms fall.
The right hand's fingers take the web's grip (the core piece's morph targets) and a heavy thing leans the torso back.
Writes Saved/PeerHeld2348/result.json and pictures; logs LUNDEN_PEER_HELD_OK.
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
ITEMS = {i["key"]: i for i in json.loads((REPO / "tools/unreal-engine/avatar-held.json").read_text(encoding="utf-8"))["items"]}
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerHeld2348"
GRIPS = ("cylinder", "pistol", "pinch", "flat")
# picture order first (the web side: avatar-held.html), then one of each remaining carry kind
SHOWN = ("cup", "bag", "box", "binoculars")
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def morph_names(figure):
    """The grips the figure's mesh really has as morph targets (a weight alone says nothing about the mesh)."""
    mesh = figure.get_editor_property("skeletal_mesh_asset")
    have = {m.get_name() for m in mesh.get_editor_property("morph_targets")}
    return [n for n in GRIPS if "grip_" + n in have]


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_HELD {name}: {'ok' if ok else 'FAILED'} {detail}")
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
        state = {"key": "", "pitch": 0.0, "yaw": 0.0}

        def packet():
            row = ["p-held", "Bärare", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z)], f"{state['yaw']:.2f}", f"{state['pitch']:.2f}", "0", "0", "0", "0.00"]
            return "1\tself\n" + "\t".join(row) + "\ni\tp-held\t" + state["key"]

        peer_class = u.load_class(None, PEER)

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-held"]
            return found[0] if found else None

        def hold(key, seconds=1.2, pitch=0.0):
            state["key"], state["pitch"] = key, pitch
            finish = now() + seconds
            while now() < finish:
                feed()
                yield
            actor = feed()
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            figure = look.get_editor_property("Figure")
            # (no idle gesture in the middle of a sample: a stretch would lift both hands over the head)
            look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
            at, turn = avatar.get_actor_location(), avatar.get_actor_rotation()

            def local(where):  # forward, right, up from the feet, cm (standard figure: scale taken out)
                v = u.MathLibrary.inverse_transform_location(u.Transform(at, turn), where)
                return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

            parts = {c.get_name(): c for c in actor.get_components_by_class(u.SceneComponent)}
            item = parts["HeldItem"]
            mesh = item.get_editor_property("static_mesh")
            s = {"visible": item.is_visible(), "mesh": mesh.get_name() if mesh else None, "item": local(item.get_world_location()),
                 "torch": local(parts["Torch"].get_world_location()), "torchShown": parts["Torch"].is_visible(),
                 "pitch": round(item.get_world_rotation().pitch, 1), "scale": round(figure.get_world_scale().z, 3),
                 "handR": local(figure.get_socket_location("handR")), "handL": local(figure.get_socket_location("handL")),
                 "head": local(figure.get_socket_location("head")),
                 "grip": {n: round(figure.get_morph_target("grip_" + n), 2) for n in GRIPS},
                 "morphs": morph_names(figure),
                 "carryLean": round(look.get_editor_property("CarryLeanDeg"), 2)}
            result["samples"][f"{key or 'empty'}@{pitch:g}"] = s
            return s

        def target(key, side="R", pitch=0.0):
            i = ITEMS[key]
            x, y, z = i[side]["at"]  # web: left, up, ahead (m)
            p = math.radians(pitch)
            return [z * 100 + i["reachM"] * 100 * (math.cos(p) - 1), -x * 100, y * 100 + i["sinM"] * 100 * math.sin(p)]

        def near(sample, key, side="R", pitch=0.0):
            want = [v * sample["scale"] for v in target(key, side, pitch)]
            off = math.dist(sample["hand" + side], want)
            return off, [round(v, 1) for v in want]

        def shot(name, at=None):
            yield from wait(0.2)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                        at or feet + u.Vector(0, 0, 105)))
            yield from wait(0.5)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)

        empty = yield from hold("")
        check("empty_hand_shows_nothing", not empty["visible"] and not empty["torchShown"], **empty)
        for key in (*SHOWN, "plate", "plush", "fish", "rod", "harpoon", "cue"):
            s = yield from hold(key)
            two = ITEMS[key]["L"] is not None
            off_r, want_r = near(s, key)
            if ITEMS[key]["kind"] == "hang":  # (the web's target lies just beyond the Unreal arm: the arm hangs at full reach)
                off_r = math.dist(s["handR"][:2], want_r[:2])
                off_r = off_r if s["handR"][2] - want_r[2] < 12 else 99.0
            ok = s["visible"] and s["mesh"] == "SM_LundenHeld_" + key and off_r < 8
            detail = dict(s, offR=round(off_r, 1), wantR=want_r)
            if two:
                off_l, want_l = near(s, key, "L")
                ok, detail = ok and off_l < 8, dict(detail, offL=round(off_l, 1), wantL=want_l)
            else:
                ok = ok and math.dist(s["handL"], empty["handL"]) < 8
            want_item = [a + b for a, b in zip(s["handR"], (v * 1.0 for v in ITEMS[key]["offsetCm"]))]
            ok = ok and math.dist(s["item"], want_item) < 6
            check("holds_" + key, ok, wantItem=[round(v, 1) for v in want_item], **detail)
            grip = ITEMS[key]["grip"]
            check("grips_" + key, s["morphs"] == list(GRIPS) and all(abs(v - (n == grip)) < 0.05 for n, v in s["grip"].items()),
                  want=grip, grip=s["grip"], morphs=s["morphs"])
            lean = math.degrees(ITEMS[key]["carryLean"])
            check("leans_" + key, abs(s["carryLean"] - lean) < 0.5, want=round(lean, 1), got=s["carryLean"])
            if ITEMS[key]["kind"] == "heavy":  # (leaning back: the head goes behind where it stands with empty hands)
                check("heavy_head_goes_back", s["head"][0] < empty["head"][0] - 3, head=s["head"], empty=empty["head"])
            if key in SHOWN:
                yield from shot("unreal-held-" + key)

        # the gaze: a harpoon points where they look, the arm with it
        up = yield from hold("harpoon", pitch=35.0)
        off, want = near(up, "harpoon", "R", 35.0)
        check("aim_follows_the_gaze", off < 8 and abs(up["pitch"] - 35) < 2, off=round(off, 1), want=want, **up)
        lamp = yield from hold("flashlight")
        off, want = near(lamp, "flashlight")
        check("lamp_in_the_carried_hand", lamp["torchShown"] and not lamp["visible"] and off < 8 and math.dist(lamp["torch"], lamp["handR"]) < 12,
              off=round(off, 1), **lamp)
        yield from shot("unreal-held-flashlight")
        # pictures (the web side: avatar-held.html&view=side / hand): the lean from its right side, the grip up close
        # without the cup (hidden_in_game is not what HeldStep sets), against the free hand
        state["yaw"] = -90.0
        yield from hold("box", 2.0)
        yield from shot("unreal-box-side")
        for key, name in (("cup", "unreal-hand-grip"), ("", "unreal-hand-free")):
            state["yaw"] = 90.0 if key else -90.0  # (the carried hand from its palm side, the hanging one from outside)
            yield from hold(key, 2.0)
            actor = next(a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-held")
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            look = next(c for c in child.get_editor_property("child_actor").get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            item = next(c for c in actor.get_components_by_class(u.SceneComponent) if c.get_name() == "HeldItem")
            item.set_hidden_in_game(True)
            u.SystemLibrary.execute_console_command(game, "fov 12", pc)
            yield from shot(name, look.get_editor_property("Figure").get_socket_location("handR") - u.Vector(0, 0, 4))
            u.SystemLibrary.execute_console_command(game, "fov 0", pc)
            item.set_hidden_in_game(False)
        state["yaw"] = 0.0
        after = yield from hold("", 2.0)
        check("arms_fall_when_put_away", not after["visible"] and math.dist(after["handR"], empty["handR"]) < 8
              and math.dist(after["handL"], empty["handL"]) < 8 and max(after["grip"].values()) < 0.05
              and abs(after["carryLean"]) < 0.3, **after)
    finally:
        if game and pc:
            for name in ():
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_HELD_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_HELD_OK")
