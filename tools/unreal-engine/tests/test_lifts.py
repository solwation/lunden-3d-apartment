"""#2329: the lifts of Hus L, A, B and C in Play In Editor on L_Lunden, with the player's own capsule and keys.

For each house: call the lift with E at a landing's call button where the lift is not, wait outside shut doors that hold
the capsule, walk in with W, press a car button with E, ride, walk out and stand on the landing's floor. Both directions
are ridden. On the way: a second press keeps the button lit, the ring clears on arrival, the car's buttons ride along, the
doors wait for a visitor in the doorway, and a power cut lowers the car to the stop below and opens its doors.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_lifts
Writes Saved/Lifts2329/result.json; logs LUNDEN_LIFTS_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation  # noqa: E402  #2311: start without the player's save file

MAP = "/Game/Lunden/Maps/L_Lunden"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
OUT = PROJECT / "Saved/Lifts2329"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
LIFTS = M["interaction"]["lifts"]
BUTTONS = M["interaction"]["liftButtons"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:lift-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
u.AutomationScheduler.set_latent_command_timeout(900)  # four rides take about five minutes
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def one(game, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
    if len(found) != 1:
        raise RuntimeError(f"{tag}: {len(found)} actors")
    return found[0]


def picture(game, name):
    """The player's own view to Saved/Lifts2329/<name>.png (1280x720)."""
    camera = u.GameplayStatics.get_player_camera_manager(game, 0)
    actor = one(game, "test:lift-capture")
    actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = actor.capture_component2d
    pawn = u.GameplayStatics.get_player_character(game, 0)
    target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    for field, value in {"hidden_actors": [pawn, *pawn.get_attached_actors(True, True)], "texture_target": target,
                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": player_view.capture_fov(camera, target),
                         "always_persist_rendering_state": True, "override_custom_near_clipping_plane": True,
                         "custom_near_clipping_plane": 28.0}.items():
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")
    at, rot = camera.get_camera_location(), camera.get_camera_rotation()
    return {"unreal": [round(v, 1) for v in (at.x, at.y, at.z)], "yaw": round(rot.yaw, 2), "pitch": round(rot.pitch, 2),
            "fov": round(camera.get_fov_angle(), 2)}


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "lifts": {}}, []
    try:
        deadline = time.monotonic() + 1200
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("Lift test timed out")
                yield

        def until(test, limit, what):
            end = now() + limit
            while not test():
                if now() > end or time.monotonic() > deadline:
                    problems.append("timed out: " + what)
                    return
                yield

        def key(name, down):
            u.SystemLibrary.execute_console_command(game, "Input." + ("+key " if down else "-key ") + name + (" 1" if down else ""), pc)

        def feet():
            p = pawn.get_actor_location()
            return [p.x, p.y, p.z - half]

        def look(at):
            view, _ = pawn.get_actor_eyes_view_point()
            to = [b - a for a, b in zip((view.x, view.y, view.z), at)]
            pc.set_control_rotation(u.Rotator(roll=0, pitch=math.degrees(math.atan2(to[2], math.hypot(to[0], to[1]))),
                                              yaw=math.degrees(math.atan2(to[1], to[0]))))

        def put(x, y, z):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()

        def walk(x, y, limit=2.5):
            end = now() + limit
            key("W", True)
            best = 1e9
            while now() < end:
                p = feet()
                pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=math.degrees(math.atan2(y - p[1], x - p[0]))))
                d = math.hypot(x - p[0], y - p[1])
                if d < 12 or d > best + 8:
                    break
                best = min(best, d)
                yield
            key("W", False)
            yield from seconds(0.25)

        def press(ident, target):
            """E aimed at the button; False when the player's own trace did not reach it."""
            before = buttons[ident].get_editor_property("ChangeCount")
            look(target())
            yield from seconds(0.2)
            key("E", True)
            yield
            key("E", False)
            yield
            if buttons[ident].get_editor_property("ChangeCount") == before:
                problems.append(f"E did not reach {ident} from {[round(v) for v in feet()]}")
                buttons[ident].call_method("ToggleDoor")

        yield from seconds(1.5)
        buttons = {b["id"]: one(game, "interact:" + b["id"]) for b in BUTTONS}
        collection = u.load_asset(MPC)

        for row in LIFTS:
            house = row["house"]
            lift = one(game, "lift-control:" + house)
            get = lift.get_editor_property
            mine = [b for b in BUTTONS if b["house"] == house]
            stops = [p["unreal"][2] for p in row["stops"]]
            start, other = row["start"], len(stops) - 1
            low = [min(a, b) for a, b in zip(row["doorway"]["min"]["unreal"], row["doorway"]["max"]["unreal"])]
            high = [max(a, b) for a, b in zip(row["doorway"]["min"]["unreal"], row["doorway"]["max"]["unreal"])]
            door = [(low[0] + high[0]) / 2, (low[1] + high[1]) / 2]
            here = lift.get_actor_location()
            # from the door towards the car, along the doorway's normal
            axis = 0 if abs(here.x - door[0]) > abs(here.y - door[1]) else 1
            sign = math.copysign(1, (here.x - door[0]) if axis == 0 else (here.y - door[1]))
            inward = [sign if axis == 0 else 0, sign if axis == 1 else 0]
            spot = lambda d: (door[0] + inward[0] * d, door[1] + inward[1] * d)
            log = result["lifts"][house] = {"stops": stops, "start": start}

            def button(kind, stop):
                return next(b for b in mine if b["kind"] == kind and b["stop"] == stop)["id"]

            def centre(ident):
                def at():
                    p = buttons[ident].get_actor_location()
                    return [p.x, p.y, p.z]
                return at

            if get("Linked") != get("CarButtons") or get("CarButtons") != len(stops):
                problems.append(f"{house}: {get('Linked')} of {get('CarButtons')} car buttons attached")
            # 1. shut doors hold the player where the car is not
            put(*spot(-110), stops[other])
            yield from seconds(0.8)
            log["landingFloor"] = round(feet()[2] - stops[other], 2)
            yield from walk(*spot(60), 1.6)
            p = feet()
            into = (p[axis] - door[axis]) * sign
            log["heldAtCm"] = round(into, 1)
            if into > 0 or abs(p[2] - stops[other]) > 12:
                problems.append(f"{house}: shut landing doors let the player to {into:.0f} cm, feet {p[2] - stops[other]:.0f} cm off")
            # 2. call it here with E; a second press keeps it lit
            put(*spot(-110), stops[other])
            yield from seconds(0.4)
            call = button("call", other)
            yield from press(call, centre(call))
            yield from seconds(0.4)
            buttons[call].call_method("ToggleDoor")
            yield from seconds(0.3)
            log["relit"] = buttons[call].get_editor_property("TargetOpen")
            yield from until(lambda: get("At") == other and get("DoorOpen") >= 0.99, 40, f"{house}: the called lift at {other}")
            log["clearedOnArrival"] = not buttons[call].get_editor_property("TargetOpen")
            if house in "lc":
                look([*spot(60), stops[other] + 130])
                yield from seconds(0.3)
                log.setdefault("pictures", {})["called"] = picture(game, f"{house}-called")
            # 3. walk in and stand in the doorway first: the doors wait
            yield from walk(*spot(0))
            yield from seconds(row["wait"] + 1)
            log["waitsForVisitor"] = get("DoorOpen") >= 0.99
            yield from walk(*spot(120))
            log["inCarFeet"] = round(feet()[2] - get("Height"), 2)
            # 4. ride down to the start with the car's own button and E
            ident = button("car", start)
            yield from press(ident, centre(ident))
            if house in "lc":
                yield from until(lambda: get("DoorOpen") <= 0 and get("Height") < stops[other] - 100, 20, f"{house}: riding")
                look([*spot(-60), get("Height") + 120])
                yield
                log.setdefault("pictures", {})["riding"] = picture(game, f"{house}-riding")
            worst, frame = [0.0], [0.0]

            def riding():
                frame[0] = max(frame[0], u.GameplayStatics.get_world_delta_seconds(game))
                worst[0] = max(worst[0], abs(feet()[2] - get("Height") - log["inCarFeet"]))
                return get("At") == start and get("DoorOpen") >= 0.99
            yield from until(riding, 40, f"{house}: the ride to {start}")
            log["longestFrame"] = round(frame[0], 3)
            ride = centre(ident)()[2] - get("Height")
            log["feetDriftWhileRiding"] = round(worst[0], 2)
            log["buttonRodeAlong"] = round(ride - (next(b for b in mine if b["id"] == ident)["position"]["unreal"][2] - stops[start]), 2)
            # 5. out onto the landing
            yield from walk(*spot(-110))
            if house in "lc":
                look([*spot(60), stops[start] + 130])
                yield from seconds(0.2)
                log.setdefault("pictures", {})["stepped-out"] = picture(game, f"{house}-stepped-out")
            p = feet()
            log["steppedOut"] = {"cm": round((p[axis] - door[axis]) * sign, 1), "height": round(p[2] - stops[start], 2)}
            # 6. power cut on the way: down to the stop below, doors open
            lift_to = button("call", other)
            yield from until(lambda: get("DoorOpen") <= 0, 20, f"{house}: the doors shut")
            buttons[lift_to].call_method("OpenDoor")
            yield from until(lambda: get("Height") > stops[start] + 60, 20, f"{house}: leaving {start}")
            u.MaterialLibrary.set_scalar_parameter_value(game, collection, "PowerAvailable", 0)
            yield from until(lambda: get("At") == start and get("DoorOpen") >= 0.99, 40, f"{house}: the rescue")
            yield from seconds(row["wait"] + 2)
            log["rescue"] = {"at": get("At"), "doors": round(get("DoorOpen"), 2), "target": get("Target"),
                             "lit": buttons[lift_to].get_editor_property("TargetOpen")}
            u.MaterialLibrary.set_scalar_parameter_value(game, collection, "PowerAvailable", 1)
            yield from seconds(0.5)
            ok = (log["relit"] and log["clearedOnArrival"] and log["waitsForVisitor"] and abs(log["buttonRodeAlong"]) < 0.5
                  and log["feetDriftWhileRiding"] < 2 and log["steppedOut"]["cm"] < -60 and abs(log["steppedOut"]["height"]) < 6
                  and log["rescue"] == {"at": start, "doors": 1.0, "target": -1, "lit": False})
            u.log(f"LUNDEN_LIFT {house} {'ok' if ok else 'FAILED'} {json.dumps(log)}")
            if not ok:
                problems.append(f"{house}: {json.dumps(log)}")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError("LUNDEN_LIFTS failed: " + "; ".join(problems[:12]))
        u.log(f"LUNDEN_LIFTS_OK {len(LIFTS)} lifts")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
