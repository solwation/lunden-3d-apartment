"""#2348: our own held things, on the ordinary L_Lunden (-WithRhi).

  * The wire: for every carry id BPC_LundenHand knows, the presence frame's held row (BPC_LundenNetwork.LocalFrame, the
    web's `hi` / `h`) is what held_kinds.py says; the flashlight off is "flashlightoff", the drawing "paper".
  * The hall mirror: a thing really taken (BPC_LundenHand.Take) shows in our mirror figure's hand with the web's carry pose,
    only to captures; the one in front of the camera is hidden from the mirror; an empty hand lets go.
Writes Saved/OwnHeld2348/result.json and pictures; logs LUNDEN_OWN_HELD_OK.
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
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import held_kinds  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOKS = json.loads((REPO / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))
MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
NAMES = {i["id"]: i["name"] for i in MEASURE["interaction"]["carry"]["items"]}
LOOK = "012340100177"
HELD = {i["key"]: i for i in json.loads((REPO / "tools/unreal-engine/avatar-held.json").read_text(encoding="utf-8"))["items"]}
OUT = PROJECT / "Saved/OwnHeld2348"
THINGS = ("coffee-cup-1", "furn_life_glasses_0", "furn_book_l0_x157_z817", "furn_fruit_0")
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
NEVER = u.PropertyAccessChangeNotifyMode.NEVER

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_OWN_HELD {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def expected(ident):
    """main.js's `h` or `hi` of that thing, as the game sends it in one row."""
    for prefix, weapon in (("furn_nerf_blaster_", "nerf"), ("furn_wand_", "wand"), ("furn_saber", "saber"), ("furn_bow", "bow"),
                           ("furn_rifle", "rifle"), ("furn_basketball_", "ball"), ("furn_flashlight", "flashlight")):
        if ident.startswith(prefix):
            return weapon
    return held_kinds.kind(ident, NAMES.get(ident))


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
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    original = save_isolation.isolate()
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        network, hand = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, HAND))

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            finish = now() + seconds
            yield from wait_for(lambda: now() >= finish, "PIE stopped advancing", seconds + 30)

        u.get_default_object(u.load_class(None, SAVE)).call_method("SetLookCode", (LOOK, game))
        v = LOOKS["mirror"]["view"]  # the hall in front of the mirror
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(0, 0, half + 3), False, True)
        pc.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=-12))
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The mirror did not stream", 90)
        yield from wait(6.0)  # (Take needs no HomeReady: a clone whose generated levels lag the hand never gets it)
        result["homeReady"] = bool(hand.get_editor_property("HomeReady"))
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]

        def row():
            f = network.call_method("LocalFrame").split("\n")
            return f[14] if len(f) > 14 else None

        # (the hand's variables are not editable from outside: Take changes what is held, any actor stands for the thing)
        ident, thing = next((t, found[0]) for t in THINGS
                            for found in [u.GameplayStatics.get_all_actors_with_tag(game, t)] if found and t in tags)

        box = next((a for a in thing.get_attached_actors() if isinstance(a, u.TriggerBox)), thing)  # its grab box

        def take(which):
            hand.call_method("Take", (tags.index(which), thing, box))

        def release():
            hand.call_method("Release", (thing.get_actor_location(), thing.get_actor_rotation(), False))

        def press(name):
            bound = u.Key()
            bound.import_text(name)
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
            yield from wait_for(lambda: pc.is_input_key_down(bound), name + " down", 10)
            yield
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
            yield from wait(0.4)

        # 1. the wire, every id (taken and read in one frame)
        empty_row = row()
        wrong = {}
        for which in tags:
            take(which)
            sent = row()
            if sent != expected(which):
                wrong[which] = [sent, expected(which)]
        check("every_thing_on_the_wire", not wrong and len(tags) > 100, count=len(tags), wrong=wrong)
        # (the lamp's switch needs HomeReady, as every click of the hand does: without it only the lit lamp is checked)
        take(next(t for t in tags if t.startswith("furn_flashlight")))
        yield from wait(0.6)
        lit = row()
        yield from press("LeftMouseButton")
        off = row()
        release()
        yield from wait(0.3)
        check("lamp_on_off_and_empty", (lit, off, empty_row, row()) == ("flashlight", "flashlightoff" if result["homeReady"] else "flashlight", "", ""), lit=lit, off=off, empty=empty_row)

        # 2. the mirror
        avatar = mirror.get_editor_property("Avatar")
        look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
        item = next(c for c in mirror.get_components_by_class(u.StaticMeshComponent) if c.get_name() == "HeldItem")
        capture = mirror.get_editor_property("Capture")
        put_look = lambda n, x: look.set_editor_property(n, x, NEVER)  # noqa: E731

        def sample(name):
            figure = look.get_editor_property("Figure")
            mesh = item.get_editor_property("static_mesh")
            def off_cm(key):  # noqa: E306
                target = figure.get_world_transform().transform_location(look.get_editor_property(f"Hand{key}Target"))
                return round((figure.get_socket_location("hand" + key) - target).length(), 1)
            s = {"visible": item.is_visible(), "mesh": mesh.get_name() if mesh else None, "captureOnly": item.get_editor_property("visible_in_scene_capture_only"),
                 "alphaR": float(look.get_editor_property("HandRAlpha")), "alphaL": float(look.get_editor_property("HandLAlpha")),
                 "offR": off_cm("R"), "offL": off_cm("L"), "hidden": [a.get_name() for a in capture.get_editor_property("hidden_actors")],
                 "atWrist": round((item.get_world_location() - figure.get_socket_location("handR")).length(), 1),
                 "fromWrist": [round(v, 1) for v in u.MathLibrary.inverse_transform_direction(
                     u.Transform(u.Vector(), avatar.get_actor_rotation()), item.get_world_location() - figure.get_socket_location("handR")).to_tuple()],
                 "wantFromWrist": HELD[mesh.get_name()[len("SM_LundenHeld_"):]]["offsetCm"] if mesh else None,
                 "grip": {n: round(figure.get_morph_target("grip_" + n), 2) for n in ("cylinder", "pistol", "pinch", "flat")},
                 "carryLean": round(look.get_editor_property("CarryLeanDeg"), 2)}
            result["samples"][name] = s
            return s

        def shot(name):
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)

        put_look("IdleAfter", 1000.0)
        yield from wait(1.0)
        s = sample("empty")
        check("empty_hand", not s["visible"] and not s["hidden"] and s["alphaR"] < 0.01, **s)
        take(ident)
        yield from wait(1.5)
        s = sample("cup")
        check("mirror_holds_the_cup", s["visible"] and s["mesh"] == "SM_LundenHeld_" + expected(ident) and s["captureOnly"]
              and s["alphaR"] > 0.95 and s["offR"] < 6 and math.dist(s["fromWrist"], s["wantFromWrist"]) < 2 and thing.get_name() in s["hidden"]
              and s["grip"]["cylinder"] > 0.95, thing=ident, **s)
        yield from shot("unreal-mirror-cup")
        for which, two in (("furn_life_fridge_2", True), ("waste-bag-rest", False)):  # (the same actor in hand, another kind)
            take(which)
            yield from wait(1.5)
            s = sample(expected(which))
            ok = s["visible"] and s["mesh"] == "SM_LundenHeld_" + expected(which) and s["alphaR"] > 0.95 and s["offR"] < 14
            ok = ok and math.dist(s["fromWrist"], s["wantFromWrist"]) < 2
            ok = ok and (s["alphaL"] > 0.95 and s["offL"] < 6 if two else s["alphaL"] < 0.01)
            check("mirror_holds_" + expected(which), ok, **s)
            yield from shot("unreal-mirror-" + expected(which))
        # armed: the weapon's prop in the figure's hand, both arms on a long one, the thing itself hidden from the mirror
        take(next(t for t in tags if t.startswith("furn_nerf_blaster_")))
        yield from wait(1.5)
        props = {c.get_name(): c for c in mirror.get_components_by_class(u.StaticMeshComponent)}
        offs = {key: round((look.get_editor_property("Figure").get_world_transform().transform_location(
            look.get_editor_property(f"Hand{key}Target")) - look.get_editor_property("Figure").get_socket_location("hand" + key)).length(), 1)
            for key in "RL"}
        armed = {"body": props["BlasterBody"].is_visible(), "saber": props["SaberBlade"].is_visible(),
                 "captureOnly": props["BlasterBody"].get_editor_property("visible_in_scene_capture_only"),
                 "alphaR": float(look.get_editor_property("HandRAlpha")), "alphaL": float(look.get_editor_property("HandLAlpha")),
                 "off": offs, "atHand": round((props["BlasterGrip"].get_world_location() - item.get_world_location()).length(), 1),
                 "hidden": [a.get_name() for a in capture.get_editor_property("hidden_actors")]}
        result["samples"]["nerf"] = armed
        check("mirror_aims_the_blaster", armed["body"] and not armed["saber"] and armed["captureOnly"] and armed["alphaR"] > 0.95
              and armed["alphaL"] > 0.95 and offs["R"] < 13 and offs["L"] < 18 and armed["atHand"] < 1 and thing.get_name() in armed["hidden"], **armed)
        yield from shot("unreal-mirror-nerf")
        # again from the side: end-on the barrel hides behind itself
        aside = u.MathLibrary.get_forward_vector(u.Rotator(yaw=v["unrealYaw"] + 90))
        ahead = u.MathLibrary.get_forward_vector(u.Rotator(yaw=v["unrealYaw"]))
        depth = abs(u.MathLibrary.dot_vector_vector(item.get_owner().get_actor_location() - u.Vector(*v["unreal"]), ahead))
        pawn.set_actor_location(u.Vector(*v["unreal"]) + aside * (depth * math.tan(math.radians(16))) + u.Vector(0, 0, half + 3), False, True)
        pc.set_control_rotation(u.Rotator(yaw=v["unrealYaw"] - 16, pitch=-8))
        yield from wait(1.5)
        result["mirrorDepth"] = depth
        yield from shot("unreal-mirror-nerf-side")
        release()
        yield from wait(1.5)
        s = sample("released")
        check("mirror_lets_go", not s["visible"] and not s["hidden"] and s["alphaR"] < 0.01 and s["alphaL"] < 0.01, **s)
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if game and pc:
            for name in ():
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_OWN_HELD_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_OWN_HELD_OK")
