"""#2348: how another player's figure aims a weapon (the web's `h`, src/avataraim.js), on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver (BPC_LundenNetworkPeers.ApplyPeers with the launcher's "i" rows):
for each weapon the wrists go to the web's aim targets (avatar-aim.json) at a level, raised and lowered gaze, the prop sits
in the right hand and follows the gaze pitch, the torso leans with it, the saber keeps the forward hand and its cut turns
the blade, and an empty hand lets the arms fall. Pictures from the figure's right side. Logs LUNDEN_PEER_AIM_OK.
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
ITEMS = {i["key"]: i for i in json.loads((REPO / "tools/unreal-engine/avatar-aim.json").read_text(encoding="utf-8"))["items"]}
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerAim2348"
HOLDERS = {key: "Blaster" if key == "nerf" else key.capitalize() for key in ITEMS}
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_AIM {name}: {'ok' if ok else 'FAILED'} {detail}")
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
        state = {"key": "", "pitch": 0.0}

        def packet():
            row = ["p-held", "Siktare", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z)], "0.00", f"{state['pitch']:.2f}", "0", "0", "0", "0.00"]
            return "1\tself\n" + "\t".join(row) + "\ni\tp-held\t" + state["key"]

        peer_class = u.load_class(None, PEER)

        def feed():
            receiver.call_method("ApplyPeers", (packet(),))
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-held"]
            return found[0] if found else None

        def read(key):
            actor = feed()
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            figure = look.get_editor_property("Figure")
            # (no idle gesture in the middle of a sample: a stretch would lift both hands over the head)
            look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
            at, turn = avatar.get_actor_location(), avatar.get_actor_rotation()

            def local(where):  # forward, right, up from the feet, cm
                v = u.MathLibrary.inverse_transform_location(u.Transform(at, turn), where)
                return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

            parts = {c.get_name(): c for c in actor.get_components_by_class(u.SceneComponent)}
            item = parts["HeldItem"]
            s = {"item": local(item.get_world_location()), "lean": round(look.get_editor_property("AimLeanDeg"), 2),
                 "shown": [n for n in HOLDERS.values() if parts[n].is_visible()],
                 "scale": round(figure.get_world_scale().z, 3),
                 "handR": local(figure.get_socket_location("handR")), "handL": local(figure.get_socket_location("handL")),
                 "head": local(figure.get_socket_location("head"))}
            if key:
                prop = parts[HOLDERS[key]]
                rotation = prop.get_world_rotation()
                s.update(prop=local(prop.get_world_location()), pitch=round(rotation.pitch, 1),
                         yaw=round(rotation.yaw - turn.yaw, 1))
            return s

        def hold(key, pitch=0.0, seconds=1.4):
            state["key"], state["pitch"] = key, pitch
            finish = now() + seconds
            while now() < finish:
                feed()
                yield
            s = read(key)
            result["samples"][f"{key or 'empty'}@{pitch:g}"] = s
            return s

        def want(sample, key, side, pitch):
            i = ITEMS[key]
            row = next((r for r in i["samples"] if r["pitch"] == pitch), i)
            x, y, z = row[side]["at"]  # web: left, up, ahead (m)
            return [round(v * 100 * sample["scale"], 1) for v in (z, -x, y)]

        def shot(name):
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)

        empty = yield from hold("")
        check("empty_hand_shows_nothing", not empty["shown"] and empty["lean"] == 0, **empty)
        # from its right side, so that the aim shows
        side = ground(feet + u.Vector(40, 200, 0))
        pawn.set_actor_location(u.Vector(side.x, side.y, side.z + half + 3), False, True)
        yield from wait(0.5)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    feet + u.Vector(25, 0, 115)))
        for key, item in ITEMS.items():
            aims = item["kind"] != "swing"
            for pitch in (0, -35, 35):
                s = yield from hold(key, pitch)
                off_r = round(math.dist(s["handR"], want(s, key, "R", pitch)), 1)
                off_l = round(math.dist(s["handL"], want(s, key, "L", pitch)), 1) if item["L"] else None
                grip = [s["handR"][0] + 7, s["handR"][1], s["handR"][2]]
                lean = item["lean"] * pitch
                ok = s["shown"] == [HOLDERS[key]] and off_r < 13 and math.dist(s["item"], grip) < 4
                ok = ok and math.dist(s["prop"], s["item"]) < 1 and abs(s["pitch"] - (pitch if aims else 0)) < 2
                ok = ok and abs(s["lean"] - lean) < 0.3
                ok = ok and (off_l < 18 if item["L"] else math.dist(s["handL"], empty["handL"]) < 8)
                check(f"aims_{key}_{pitch}", ok, offR=off_r, offL=off_l, **s)
            yield from shot("unreal-aim-" + key)  # (at +35 degrees)

        peer = feed()
        level = yield from hold("saber", 0)
        peer.call_method("SwingProp")
        yield from wait(0.14)
        u.GameplayStatics.set_global_time_dilation(game, 0.001)
        for _ in range(12):
            feed()
            yield
        cut = read("saber")
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        result["samples"]["cut"] = cut
        check("the_cut_sweeps_across", cut["yaw"] < -30 and cut["handR"][1] < level["handR"][1] - 12, level=level, **cut)
        after = yield from hold("", 0, 2.0)
        check("arms_fall_when_put_away", not after["shown"] and math.dist(after["handR"], empty["handR"]) < 8
              and math.dist(after["handL"], empty["handL"]) < 8 and after["lean"] == 0, **after)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_AIM_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_AIM_OK")
