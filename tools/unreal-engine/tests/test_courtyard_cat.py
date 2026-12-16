"""Verify Kanel's real patrol and pose changes in the composed game world (#2344)."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation
import viewport_capture
import cat_fur_check  # noqa: E402  #2921

SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/CourtyardCat2344"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(120)


def xyz(p):
    return [p.x, p.y, p.z]


def tagged(world, tag):
    return u.GameplayStatics.get_all_actors_with_tag(world, tag)


@u.AutomationScheduler.add_latent_command
def courtyard_cat():
    accepted = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["courtyardCat"]
    route = [u.Vector(*row["unreal"]) for row in accepted["route"]]
    result = {"engine": u.SystemLibrary.get_engine_version(), "identity": accepted["name"], "rig": {}, "shots": {}}
    start_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not start_world:
        raise RuntimeError("The composed world is required")
    authored_sky, = u.GameplayStatics.get_all_actors_of_class(start_world, u.load_class(None, SKY))
    authored_sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                                       "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    saved = save_isolation.isolate()
    until = time.monotonic() + 80

    def wait():
        if time.monotonic() > until:
            raise RuntimeError("Timed out waiting for Kanel in the composed game map")
        yield

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            cats = tagged(game, "courtyard-cat:Kanel") if pawn else []
            if cats:
                break
            yield from wait()
        cat, = cats
        patrol, = tagged(game, "cat-patrol:Kanel")
        weather, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        figure = cat.skeletal_mesh_component
        control = pawn.get_controller()
        if not (cat.actor_has_tag("cat-breed:maine coon") and cat.actor_has_tag("cat-coat:rödrandig")):
            raise RuntimeError("Kanel must retain the named catalogue breed and coat")
        if list(patrol.get_editor_property("Waypoints")) != route:
            raise RuntimeError("The game does not use all of Kanel's source waypoints")
        rest_times = [row["restSeconds"] for row in accepted["route"]]
        if list(patrol.get_editor_property("RestTimes")) != rest_times:
            raise RuntimeError("The game does not use Kanel's source rest durations")
        bones = []
        for index in range(1, 24):
            options = (f"kanel-bone-{index}", f"kanel_bone_{index}")
            bones.extend(name for name in options if figure.does_socket_exist(name))
        if len(set(bones)) < 18:
            raise RuntimeError("The expected articulated source bones did not survive Unreal import")
        result["rig"]["checkedBones"] = len(set(bones))

        def reference(part):
            return next(name for name in (f"kanel-{part}", f"kanel_{part}") if figure.does_socket_exist(name))

        nose, body = reference("nose"), reference("body")
        if not all(figure.get_material(i).get_base_material().get_name() == "M_KanelCoat"
                   for i in range(figure.get_num_materials())):
            raise RuntimeError("The game mesh must draw the exported coat colours")
        result["fur"] = cat_fur_check.check(figure, accepted["fur"], "Kanel")  # #2921

        def game_time():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = game_time() + seconds
            while game_time() < end:
                yield from wait()

        def pose():
            position = cat.get_actor_location()
            return [figure.get_socket_location(name) - position for name in bones]

        def approach(offset):
            feet = cat.get_actor_location() + offset
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + half + 4), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(0.35)
            camera = control.player_camera_manager
            target = cat.get_actor_location() + u.Vector(0, 0, 25)
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
            yield from frames(0.22)
            return camera

        def photograph(name, offset):
            camera = yield from approach(offset)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            expected = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait()
            view = camera.get_camera_rotation()
            size = viewport_capture.verify(path, expected)
            result["shots"][name] = {"size": size,
                                     "eyeCm": xyz(camera.get_camera_location()), "yaw": view.yaw, "pitch": view.pitch,
                                     "horizontalFov": player_view.horizontal_fov(camera, *size[:2]), "catCm": xyz(cat.get_actor_location()),
                                     "catYaw": cat.get_actor_rotation().yaw}

        walk_view = u.Vector(-30, 190, 0)
        yield from approach(walk_view)
        began, here = game_time(), cat.get_actor_location()
        before = pose()
        yield from frames(0.67)
        duration, moved = game_time() - began, cat.get_actor_location() - here
        stride = max((a - b).length() for a, b in zip(before, pose(), strict=True))
        if abs(moved.length() / duration - accepted["speedCm"]) > 4 or stride < 1:
            raise RuntimeError(f"Expected a moving, animated patrol. {moved.length() / duration} cm/s and {stride} cm of bone motion")
        direction = figure.get_socket_location(nose) - figure.get_socket_location(body)
        heading = (direction.x * moved.x + direction.y * moved.y) / (u.Vector(direction.x, direction.y, 0).length() * moved.length())
        if heading < 0.8:
            raise RuntimeError(f"Kanel's imported rig must face the way it walks, heading dot {heading:.3f}")
        result["walk"] = {"speedCmPerSec": moved.length() / duration, "boneMotionCm": stride, "start": xyz(here),
                          "headingDot": heading}
        if RHI:
            RESULTS.mkdir(parents=True, exist_ok=True)
            yield from photograph("kanel-walking", walk_view)
        # Skip the long approach while keeping arrival, stop and animation in the ordinary graph.
        direction = route[1] - route[0]
        direction = direction / direction.length()
        near_stop = route[1] - direction * 8
        if not cat.set_actor_location(near_stop, False, True) or (cat.get_actor_location() - near_stop).length() > 0.05:
            raise RuntimeError(f"Could not put the cat just before its first stop: {xyz(cat.get_actor_location())} vs {xyz(near_stop)}")
        arrival = game_time() + 1.25
        trace = []
        while patrol.get_editor_property("RestLeft") <= 0:
            trace.append({"point": patrol.get_editor_property("NextPoint"), "at": xyz(cat.get_actor_location()),
                          "left": patrol.get_editor_property("RestLeft")})
            if game_time() > arrival:
                raise RuntimeError("Kanel was not resting after reaching its first stop: "
                                   + json.dumps({"goal": xyz(route[1]), "samples": trace}, separators=(",", ":")))
            yield from frames(0.1)
        if abs(patrol.get_editor_property("RestLeft") - accepted["route"][1]["restSeconds"]) > 0.15:
            raise RuntimeError("The ordinary patrol did not adopt the first authentic rest duration")
        rest_start, resting = cat.get_actor_location(), pose()
        yield from frames(0.8)
        rest_motion = max((a - b).length() for a, b in zip(resting, pose(), strict=True))
        if (rest_start - route[1]).length() > 0.1 or (cat.get_actor_location() - rest_start).length() > 0.1 or rest_motion < 0.1:
            raise RuntimeError("Kanel's first scheduled rest did not hold position with a live pose")
        result["rest"] = {"position": xyz(rest_start), "boneMotionCm": rest_motion,
                          "sourceSeconds": accepted["route"][1]["restSeconds"]}
        if RHI:
            yield from photograph("kanel-resting", u.Vector(-35, 185, 0))
            yield from photograph("kanel-resting-clear", u.Vector(100, -155, 0))
        weather.set_editor_property("Rain", 0.8)
        yield from frames(1.2)
        if not cat.get_editor_property("hidden"):
            raise RuntimeError("Kanel must hide in rain above the web encounter limit")
        weather.set_editor_property("Rain", 0.0)
        yield from frames(1.2)
        if cat.get_editor_property("hidden"):
            raise RuntimeError("Kanel must reappear in dry weather")
        # Skip the long countdown and verify that the ordinary graph resumes the next route leg.
        patrol.set_editor_property("RestLeft", 0.15)
        yield from frames(0.65)
        if patrol.get_editor_property("RestLeft") > 0 or (cat.get_actor_location() - rest_start).length() < 5:
            raise RuntimeError("The ordinary patrol did not resume after Kanel's rest elapsed")
        result["rest"]["resumedAt"] = xyz(cat.get_actor_location())
        result["rainLimit"] = accepted["dryWeatherMax"]
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_COURTYARD_CAT_PIE_OK " + json.dumps({k: result[k] for k in ("walk", "rest", "rainLimit")}))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
