"""Verify the shipped mallard routes and take two daylight PIE pictures on Höje å."""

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
from png_export import export_png
import save_isolation

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "RiverDucks2345"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
GAIT = {"idle": 0, "swim": 1, "waddle": 2}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(actors) == 1:
        return actors[0]
    return None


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
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 30, "The PIE world clock stalled")


def picture(world, location, yaw, name):
    view = one(world, "test:2345-camera")
    heading = math.radians(yaw)
    forward = u.Vector(math.cos(heading), math.sin(heading), 0)
    side = u.Vector(-forward.y, forward.x, 0)
    eye = location + forward * 200 + side * 180 + u.Vector(0, 0, 132)
    angle = u.MathLibrary.find_look_at_rotation(eye, location + u.Vector(0, 0, 33))
    view.set_actor_location_and_rotation(eye, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": 50,
                                     "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)
    return {"eyeCm": [eye.x, eye.y, eye.z], "yaw": angle.yaw, "pitch": angle.pitch, "horizontalFov": 50}


def continuous_frame(patrol):
    cursor = patrol.get_editor_property("Cursor")
    points = patrol.get_editor_property("Positions")
    i = math.floor(cursor)
    return points[i] + (points[(i + 1) % len(points)] - points[i]) * (cursor - i)


def nose_alignment(figure, yaw):
    bones = [figure.get_bone_name(i) for i in range(figure.get_num_bones())]
    head = next(name for name in bones if str(name).endswith("Joint_Head"))
    tail = next(name for name in bones if str(name).endswith("Joint_Tail"))
    direction = figure.get_socket_location(head) - figure.get_socket_location(tail)
    desired = math.radians(yaw)
    return (direction.x * math.cos(desired) + direction.y * math.sin(desired)) / math.hypot(direction.x, direction.y)


u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverDucks"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2345-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "site": "Höje å", "date": [2026, 6, 15],
              "hour": 13, "birds": [], "pictures": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        for row in spec["birds"]:
            ident = row["id"]
            bird = yield from await_value(lambda: one(world, f"river-duck:{ident}"), 30, f"Mallard {ident} did not stream")
            patrol = one(world, f"river-duck-patrol:{ident}")
            need(patrol and patrol.get_editor_property("Bird") == bird, f"Mallard {ident} is missing the actual patrol")
            rig = bird.skeletal_mesh_component.get_editor_property("skeletal_mesh_asset")
            want = "female" if row["female"] else "male"
            need(rig and f"river-duck-{want}" in rig.get_path_name(), f"Mallard {ident} carries the wrong sex-specific rig")
            need(bird.actor_has_tag(f"river-duck-pair:{row['pair']}"), f"Mallard {ident} lacks its stable web pair")
            result["birds"].append({"id": ident, "mate": row["mate"], "sex": want, "rig": rig.get_name()})

        one(world, "lunden:sky").call_method("UpdateSky")
        focal = spec["birds"][0]
        patrol = one(world, f"river-duck-patrol:{focal['id']}")
        bird = one(world, f"river-duck:{focal['id']}")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        approach = u.Vector(*focal["frames"][0]["cm"]) + u.Vector(0, 0, 150)
        pawn.set_actor_location(approach, False, True)
        figure = bird.skeletal_mesh_component
        for gait in ("waddle", "swim"):
            frames = focal["frames"]
            index = next(i for i in range(2, len(frames) - 7) if all(f["gait"] == gait for f in frames[i:i + 7]))
            patrol.set_editor_property("Cursor", float(index))
            yield from seconds(world, .12)
            first = bird.get_actor_location()
            yield from seconds(world, .52)
            last = bird.get_actor_location()
            cursor = patrol.get_editor_property("Cursor")
            need(cursor > index + 2, f"The mallard did not advance through its {gait} route")
            need((last - first).length() > 15, f"The mallard did not move while in {gait}")
            need((last - continuous_frame(patrol)).length() < 2, f"The mallard left its exported {gait} route")
            need(patrol.get_editor_property("ActiveGait") == GAIT[gait], f"The {gait} animation was not selected")
            phase = figure.get_position()
            need(figure.is_playing() and phase > .03, f"The skeletal clip did not play during {gait}")
            row = frames[math.floor(cursor)]
            aim = nose_alignment(figure, row["yaw"])
            need(aim > .85, f"The visible duck faces away from the exported heading during {gait}: dot {aim}")
            if gait == "swim":
                need(abs(last.z - (row["waterCm"] - 12)) < 3, "Mallard swimming height differs from the exported submerged hull")
            motion = {"gait": gait, "duck": focal["id"], "cursor": cursor, "cm": [last.x, last.y, last.z],
                      "heading": row["yaw"], "movedCm": (last - first).length(), "waterCm": row["waterCm"],
                      "animationPhase": phase, "headingDot": aim}
            if RHI:
                motion["camera"] = picture(world, last, row["yaw"], gait)
            result["pictures"].append(motion)
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_DUCKS_PIE_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
