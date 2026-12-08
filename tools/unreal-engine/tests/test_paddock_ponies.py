"""#2658: the paddock's two ponies in the normal map: their own coats, the web's clips and their sampled day.

Plays PIE on L_Lunden at a fixed summer noon, finds both ponies and their patrols, follows a walking and a grazing
stretch of the exported web simulation, measures speed, heading, gait, clip and ground contact, and (with an RHI)
saves a picture of each from a recorded camera so the same view can be taken in the web.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png  # noqa: E402
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "PaddockPonies2658"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
GAIT = {"idle": 0, "walk": 1, "graze": 2}
# (pony, gait, how many seconds of that gait in a row the stretch needs, the measured seconds)
STRETCHES = (("Zoey", "walk", 4, 2.0), ("Princess", "walk", 4, 2.0), ("Princess", "graze", 4, 2.0), ("Zoey", "idle", 3, 1.5))
WIDTH, HEIGHT, FOV = 960, 600, 50


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def await_value(action, timeout, message):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = action()
        if value:
            return value
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 60, "The PIE world clock stalled")


def ground(world, at, ignore):
    hit = u.SystemLibrary.line_trace_single(world, at + u.Vector(0, 0, 300), at - u.Vector(0, 0, 300),
                                            u.TraceTypeQuery.ECC_VISIBILITY, False, ignore, u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    return parts[5].z if parts and parts[0] else None


def picture(world, location, yaw, name, ignore):
    view = one(world, "test:2658-camera")
    heading = math.radians(yaw)
    forward = u.Vector(math.cos(heading), math.sin(heading), 0)
    side = u.Vector(-forward.y, forward.x, 0)
    eye = location + forward * 250 + side * 520 + u.Vector(0, 0, 170)
    eye.z = max(eye.z, (ground(world, eye, ignore) or eye.z) + 160)
    angle = u.MathLibrary.find_look_at_rotation(eye, location + u.Vector(0, 0, 80))
    view.set_actor_location_and_rotation(eye, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, WIDTH, HEIGHT, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    component.set_editor_properties({"texture_target": target, "fov_angle": FOV,
                                     "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view] + ignore, "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, WIDTH, HEIGHT)
    return {"eyeCm": [eye.x, eye.y, eye.z], "yaw": angle.yaw, "pitch": angle.pitch, "horizontalFov": FOV,
            "size": [WIDTH, HEIGHT]}


def nose_alignment(figure, yaw):
    bones = [str(figure.get_bone_name(i)) for i in range(figure.get_num_bones())]
    head = next(name for name in bones if name.endswith("Joint_Head"))
    tail = next(name for name in bones if name.endswith("Joint_Tail_Base"))
    direction = figure.get_socket_location(head) - figure.get_socket_location(tail)
    desired = math.radians(yaw)
    return (direction.x * math.cos(desired) + direction.y * math.sin(desired)) / math.hypot(direction.x, direction.y)


def stretch(frames, gait, run):
    count = run * 5
    return next(i for i in range(2, len(frames) - count) if all(f["gait"] == gait for f in frames[i:i + count]))


def web_speed(frames, start, span):
    a, b = frames[start]["cm"], frames[start + span]["cm"]
    return math.hypot(b[0] - a[0], b[1] - a[1]) / (span / 5)


u.AutomationScheduler.set_latent_command_timeout(240)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["paddockPonies"]
    rows = {row["name"]: row for row in spec["ponies"]}
    models = {model["name"]: model["zone"] for model in spec["models"]}
    need(sorted(rows) == ["Princess", "Zoey"], f"Expected the web's two ponies, got {sorted(rows)}")
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2658-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "site": "hästhagen", "date": [2026, 6, 15], "hour": 13,
              "sampleHz": spec["sampleHz"], "forwardSeconds": spec["forwardSeconds"], "states": spec["states"],
              "ponies": [], "stretches": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        first = rows["Zoey"]["frames"][0]["cm"]
        pawn.set_actor_location(u.Vector(first[0], first[1] - 1500, first[2] + 200), False, True)
        actors = {}
        for name, row in rows.items():
            pony = yield from await_value(lambda: one(world, f"paddock-pony:{name}"), 40, f"Pony {name} did not stream")
            patrol = one(world, f"paddock-pony-patrol:{name}")
            need(patrol and patrol.get_editor_property("Bird") == pony, f"Pony {name} is missing its patrol")
            patrol.set_editor_property("ClockDriven", False)  # #2660: the stretches set the cursor themselves
            rig = pony.skeletal_mesh_component.get_editor_property("skeletal_mesh_asset")
            need(rig and models[name] in rig.get_path_name(), f"Pony {name} carries another pony's rig")
            actors[name] = (pony, patrol)
            result["ponies"].append({"name": name, "rig": rig.get_path_name(), "samples": len(row["frames"]),
                                     "patrolSamples": len(patrol.get_editor_property("Positions"))})
        one(world, "lunden:sky").call_method("UpdateSky")
        hide = [pawn] + [actor for pair in actors.values() for actor in pair]  # (#2659: the patrol carries the pick box)
        for name, gait, run, span in STRETCHES:
            pony, patrol = actors[name]
            frames = rows[name]["frames"]
            index = stretch(frames, gait, run)
            for other, (_, other_patrol) in actors.items():  # the other pony stands still at its own sample
                if other != name:
                    other_patrol.set_editor_property("Rate", 0.0)
            patrol.set_editor_property("Rate", float(spec["sampleHz"]))
            patrol.set_editor_property("Cursor", float(index))
            yield from seconds(world, .2)
            start, t0 = pony.get_actor_location(), u.GameplayStatics.get_time_seconds(world)
            yield from seconds(world, span)
            last, t1 = pony.get_actor_location(), u.GameplayStatics.get_time_seconds(world)
            cursor = patrol.get_editor_property("Cursor")
            frame = frames[math.floor(cursor)]
            figure = pony.skeletal_mesh_component
            need(patrol.get_editor_property("ActiveGait") == GAIT[gait], f"{name}: the {gait} clip was not selected")
            phase = figure.get_position()
            need(figure.is_playing() and phase > .01, f"{name}: the skeletal clip did not play during {gait}")
            moved = math.hypot(last.x - start.x, last.y - start.y)
            speed = moved / (t1 - t0)
            expected = web_speed(frames, index + 1, max(1, round((t1 - t0) * 5)))
            floor = ground(world, last, hide)
            need(floor is not None, f"{name}: no ground under the pony at {last}")
            need(abs(last.z - floor) < 15, f"{name}: hooves {last.z - floor:.1f} cm off the Unreal ground")
            need(abs(last.z - frame["cm"][2]) < 10, f"{name}: height left the exported web route")
            aim = nose_alignment(figure, frame["yaw"])
            need(aim > .85, f"{name}: faces away from the exported heading during {gait}: dot {aim:.3f}")
            if gait == "walk":
                need(moved > 80 and abs(speed - expected) < 0.25 * expected + 5,
                     f"{name}: walked {speed:.1f} cm/s, the web sample {expected:.1f} cm/s")
            else:
                need(speed < 40, f"{name}: moved {speed:.1f} cm/s while it should {gait}")
            row = {"pony": name, "gait": gait, "state": frame["state"], "cursor": cursor, "fromCm": [start.x, start.y, start.z],
                   "cm": [last.x, last.y, last.z], "yaw": frame["yaw"], "actorYaw": pony.get_actor_rotation().yaw,
                   "seconds": t1 - t0, "movedCm": moved, "speedCmS": speed, "webSpeedCmS": expected,
                   "groundCm": floor, "aboveGroundCm": last.z - floor, "headingDot": aim, "clipPhase": phase,
                   "others": {other: [p.get_actor_location().x, p.get_actor_location().y, p.get_actor_location().z,
                                      p.get_actor_rotation().yaw] for other, (p, _) in actors.items() if other != name}}
            if RHI:
                patrol.set_editor_property("Rate", 0.0)
                yield from seconds(world, .1)
                row["camera"] = picture(world, pony.get_actor_location(), frame["yaw"], f"{name.lower()}-{gait}", [pawn])
                row["pictureCursor"] = patrol.get_editor_property("Cursor")
            result["stretches"].append(row)
            u.log(f"LUNDEN_PADDOCK_PONY {json.dumps(row)}")
        for _, patrol in actors.values():
            patrol.set_editor_property("Rate", float(spec["sampleHz"]))
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_PADDOCK_PONIES_PIE_OK " + json.dumps({k: result[k] for k in ("ponies", "states")}))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
