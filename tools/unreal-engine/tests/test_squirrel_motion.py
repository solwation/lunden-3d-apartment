"""#2954: the squirrels' life on top of their clips (squirrel_motion.py): the tail's S-wave, the head's jerks, the flick, the
paws while eating and the cross-fade between clips, on a squirrel the test places in front of the player as a web
leader's pose (the `sq` row of test_squirrel_share.py), standing still, running and climbing. With RHI: pictures."""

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

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SquirrelMotion2954"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
HEADER = "1\tX\t10\t10\t7\t"

u.AutomationScheduler.set_latent_command_timeout(300)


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
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 30, "The PIE world clock stalled")


GROUND = (0, 1, 2, 4)  # idle, run, flick, eat


def ground_stretch(day):
    """The middle of the longest stretch (>= 12 s) of ground keys inside the loop (test_squirrel_scare.py)."""
    loop, t, c = day.get("loop"), day["times"], day["clip"]
    best, i = None, 0
    while i < len(t) - 1:
        if c[i] not in GROUND:
            i += 1
            continue
        j = i
        while j + 1 < len(t) and c[j + 1] in GROUND:
            j += 1
        inside = loop and loop["start"] <= t[i] and t[j] < loop["start"] + loop["length"]
        if inside and t[j] - t[i] >= 12 and (not best or t[j] - t[i] > best[1] - best[0]):
            best = (t[i], t[j])
        i = j + 1
    return best


def row(poses, follow=1):
    cells = ["sq", str(follow), "0", "1"]
    for i in range(10):
        cells += [f"{v:g}" for v in poses[i]] if i in poses else ["-"] * 7
    return "\t".join(cells)


def joint(figure, suffix):
    """The bone name the importer gave the rig's joint (it prefixes the zone)."""
    return next(n for n in (figure.get_bone_name(i) for i in range(figure.get_num_bones())) if str(n).endswith(suffix))


def local(figure, name):
    """A joint's place in the figure's own frame (cm, before the component's scale)."""
    world = figure.get_socket_location(joint(figure, name))
    return u.MathLibrary.inverse_transform_location(figure.get_world_transform(), world)


def head_dir(figure):
    snout, head = figure.get_socket_location(joint(figure, "Joint_Snout")), figure.get_socket_location(joint(figure, "Joint_Head"))
    d = u.MathLibrary.inverse_transform_direction(figure.get_world_transform(), snout - head)
    return math.degrees(math.atan2(d.x, d.y))


def picture(world, location, yaw, name, side_cm=150, up=35):
    view = one(world, "test:2954-camera")
    heading = math.radians(yaw)
    forward = u.Vector(math.cos(heading), math.sin(heading), 0)
    side = u.Vector(-forward.y, forward.x, 0)
    eye = location + forward * 30 + side * side_cm + u.Vector(0, 0, up)
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, location + u.Vector(0, 0, 8)), False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": 35, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)
    return {"eyeCm": [eye.x, eye.y, eye.z]}


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["squirrels"]
    names = spec["clipNames"]
    # a squirrel out on the ground in the park at the hour of its longest ground stretch, shown there as a leader's pose
    found = [(i, r, ground_stretch(r["day"])) for i, r in enumerate(spec["animals"]) if r["home"] != "south"]
    index, focal, (g0, g1) = max(((i, r, st) for i, r, st in found if st), key=lambda x: x[2][1] - x[2][0])
    clock = (g0 + g1) / 2
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": clock / 3600,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2954-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    problems = []

    def say(name, ok, **extra):
        result["checks"].append({"check": name, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_SQUIRREL_MOTION {'ok' if ok else 'FAIL'} {name} {json.dumps(extra)}")
        if not ok:
            problems.append(name)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        first = focal["name"]
        result["squirrel"] = first
        animal = yield from await_value(lambda: one(world, f"squirrel:{first}"), 30, "The squirrel did not stream")
        day = one(world, f"squirrel-day:{first}")
        figure = animal.skeletal_mesh_component
        figure.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        figure.set_editor_property("enable_update_rate_optimizations", False)  # (every frame evaluated for the measurements)
        anim = figure.get_anim_instance()
        say("plays through its look's AnimBlueprint", anim and anim.get_class().get_name().startswith("ABP_LundenSquirrel_"),
            anim=anim.get_class().get_name() if anim else None)
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
        room = comps["BPC_LundenSharedRoom_C"]
        u.SystemLibrary.clear_timer(room, "RefreshShared")  # this script is the launcher's table now
        control = u.GameplayStatics.get_player_controller(world, 0)

        def pose(clip, rate=1.0, roll=0.0, yaw=90.0):
            room.call_method("ReceiveShared", (HEADER + "\n" + row({index: [here.x, here.y, here.z, yaw, roll, names.index(clip), rate]}),))

        # (on the open court in front of the player start, as test_squirrel_share.py)
        feet = pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())
        here = feet + u.Vector(300, 0, 0)
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(pawn.get_actor_location(), here))

        ahead = local(figure, "Joint_Root").y
        say("the body sits HAUNCH ahead of the haunch", abs(ahead - spec["haunchCm"]) < 1.0, rootAheadCm=round(ahead, 2))
        # 1. Standing still: the tail's wave and the head's jerks, and now and then the flick
        pose("idle")
        yield from seconds(world, 1.0)
        tips, heads, shown, t0 = [], [], set(), u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world) - t0 < 9.0:
            tips.append(local(figure, "Joint_Tail_Tip"))
            heads.append(head_dir(figure))
            shown.add(day.get_editor_property("ShowClip"))
            yield
        spread = max((a - b).length() for a in tips[::5] for b in tips[::5])
        say("the tail waves while it stands still", spread > 1.0, tipSpreadCm=round(spread, 2), samples=len(tips))
        turns = sum(1 for a, b in zip(heads, heads[1:]) if abs(b - a) > 2.0)
        say("the head turns in jerks", max(heads) - min(heads) > 15 and turns >= 3, headRangeDeg=round(max(heads) - min(heads), 1), jerks=turns)
        say("it flicks its tail now and then", names.index("flick") in shown and names.index("idle") in shown, shown=sorted(shown))
        # 2. Idle to eat: the clips cross-fade and the paws fold in over several frames, not in one
        # (slow motion, so the 0.15 s fade spans many frames whatever the editor's frame time)
        pose("idle")
        yield from seconds(world, 1.0)
        u.GameplayStatics.set_global_time_dilation(world, .1)
        yield from seconds(world, .05)
        start = local(figure, "Joint_Paw_L")
        pose("eat")
        track = []
        t0 = u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world) - t0 < .4:
            yield
            track.append((u.GameplayStatics.get_time_seconds(world) - t0, local(figure, "Joint_Paw_L")))
        u.GameplayStatics.set_global_time_dilation(world, 1.0)
        result["eatState"] = {k: day.get_editor_property(k) for k in ("ActiveClip", "ShowClip", "EatK", "Life", "Shared")}
        end = track[-1][1]
        total = (end - start).length()
        steps = [(b[1] - a[1]).length() for a, b in zip([(0, start)] + track, track)]
        moving = sum(1 for s in steps if s > .05 * total)
        say("idle to eat fades over frames", total > 1.0 and max(steps) < .6 * total and moving >= 3,
            totalCm=round(total, 2), biggestStepCm=round(max(steps), 2), movingFrames=moving, frames=len(track),
            track=[[round(t, 3), round((p - start).length(), 2)] for t, p in track[:40:2]], state=str(result["eatState"]))
        paw, snout = local(figure, "Joint_Paw_L"), local(figure, "Joint_Snout")
        elbow = local(figure, "Joint_Forearm_L")
        say("the paws come up to the mouth while eating", (paw - snout).length() < 8.0 and paw.z > elbow.z,
            pawToSnoutCm=round((paw - snout).length(), 2), pawAboveElbowCm=round(paw.z - elbow.z, 2))
        if RHI:
            yield from seconds(world, .5)
            result["eat"] = picture(world, animal.get_actor_location(), 0, "2-eating")
        if RHI:
            pose("idle")
            for k in range(2):
                yield from seconds(world, .7)
                result[f"still{k}"] = picture(world, animal.get_actor_location(), 0, f"1-still-{k}")

        # 3. Running: the hop bounces the figure and the tail swings against it
        pose("run", rate=2.0)
        lifts, rolls = [], []
        t0 = u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world) - t0 < 1.0:
            yield
            lifts.append(local(figure, "Joint_Root").z)
            rolls.append(day.get_editor_property("RootRot").roll)
        say("the run bounces", max(lifts) - min(lifts) > .5 and max(rolls) - min(rolls) > 5,
            liftCm=round(max(lifts) - min(lifts), 2), wobbleDeg=round(max(rolls) - min(rolls), 2))
        if RHI:
            result["run"] = picture(world, animal.get_actor_location(), 0, "3-running")

        # 4. Climbing (nose up on a trunk): the tail still waves
        pose("climb", roll=-85.0)
        yield from seconds(world, .5)
        tips = []
        t0 = u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world) - t0 < 2.0:
            yield
            tips.append(local(figure, "Joint_Tail_Tip"))
        spread = max((a - b).length() for a in tips[::4] for b in tips[::4])
        say("the tail waves while it climbs", spread > 1.0, tipSpreadCm=round(spread, 2))
        if RHI:
            result["climb"] = picture(world, animal.get_actor_location(), 0, "4-climbing")
        room.call_method("ReceiveShared", ("1\t\t-1\t-1\t7\t",))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_SQUIRREL_MOTION_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_SQUIRREL_MOTION_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_SQUIRREL_MOTION_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
