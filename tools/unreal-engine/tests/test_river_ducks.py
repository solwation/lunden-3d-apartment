"""#2662: the mallards' baked day by the sky hour (swim, dabble, preen, shake, the night roost), a player joining
mid-behaviour, and the live take-off from a running player, with PIE pictures on Höje å. #2943: the swim stroke's bob,
a baked call and a greeting's hearts when the hour passes them, and the wing sound at the take-off and its landing."""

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


def picture(world, location, yaw, name, behind=False):
    view = one(world, "test:2345-camera")
    heading = math.radians(yaw)
    forward = u.Vector(math.cos(heading), math.sin(heading), 0)
    side = u.Vector(-forward.y, forward.x, 0)
    if behind:  # #2940: over the wake, from behind and above the bird
        eye = location - forward * 330 + side * 170 + u.Vector(0, 0, 230)
        angle = u.MathLibrary.find_look_at_rotation(eye, location - forward * 90)
    else:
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


def baked(day, clock):
    """The exported pose at `clock` s: (key, location, yaw), as BP_LundenRiverDuck interpolates it."""
    times = day["times"]
    key = max(i for i, t in enumerate(times) if t <= clock)
    after = min(key + 1, len(times) - 1)
    alpha = 0 if after == key else min(1, max(0, (clock - times[key]) / (times[after] - times[key])))
    a, b = u.Vector(*day["cm"][key]), u.Vector(*day["cm"][after])
    turn = (day["yaw"][after] - day["yaw"][key] + 540) % 360 - 180
    return key, a + (b - a) * alpha, day["yaw"][key] + turn * alpha


def span_of(day, clip, least):
    """The first key of `clip` lasting at least `least` s, after 06:00 (the morning's own keys)."""
    times = day["times"]
    return next(i for i in range(len(times) - 1)
                if day["clip"][i] == clip and times[i] > 6 * 3600 and times[i + 1] - times[i] >= least)


def bone(figure, suffix):
    names = [figure.get_bone_name(i) for i in range(figure.get_num_bones())]
    return figure.get_socket_location(next(n for n in names if str(n).endswith(suffix)))


def nose_alignment(figure, yaw):
    bones = [figure.get_bone_name(i) for i in range(figure.get_num_bones())]
    head = next(name for name in bones if str(name).endswith("Joint_Head"))
    tail = next(name for name in bones if str(name).endswith("Joint_Tail"))
    direction = figure.get_socket_location(head) - figure.get_socket_location(tail)
    desired = math.radians(yaw)
    return (direction.x * math.cos(desired) + direction.y * math.sin(desired)) / math.hypot(direction.x, direction.y)


u.AutomationScheduler.set_latent_command_timeout(300)


def set_hour(world, hour):
    sky = one(world, "lunden:sky")
    sky.set_editor_properties({"Hour": hour})
    sky.call_method("UpdateSky")


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverDucks"]
    names = spec["clipNames"]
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
    result = {"engine": u.SystemLibrary.get_engine_version(), "site": "Höje å", "date": [2026, 6, 15], "birds": [],
              "scenes": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        for row in spec["birds"]:
            ident = row["id"]
            bird = yield from await_value(lambda: one(world, f"river-duck:{ident}"), 30, f"Mallard {ident} did not stream")
            patrol = one(world, f"river-duck-patrol:{ident}")
            need(patrol and patrol.get_editor_property("Bird") == bird, f"Mallard {ident} is missing its day controller")
            rig = bird.skeletal_mesh_component.get_editor_property("skeletal_mesh_asset")
            want = "female" if row["female"] else "male"
            need(rig and f"river-duck-{want}" in rig.get_path_name(), f"Mallard {ident} carries the wrong sex-specific rig")
            need(bird.actor_has_tag(f"river-duck-pair:{row['pair']}"), f"Mallard {ident} lacks its stable web pair")
            need(len(patrol.get_editor_property("Times")) == len(row["day"]["times"]), f"Mallard {ident} lost day keys")
            # The bones refresh only while the main view renders the bird; the test reads them and captures offscreen.
            bird.skeletal_mesh_component.set_editor_property(
                "visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            result["birds"].append({"id": ident, "mate": row["mate"], "sex": want, "rig": rig.get_name(),
                                    "keys": len(row["day"]["times"])})
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")

        control = u.GameplayStatics.get_player_controller(world, 0)

        def look_at(where, offset=u.Vector(-320, 0, 160)):
            """The player stands near and looks at the bird: its bones and clip advance while the main view renders it."""
            pawn.set_actor_location(where + offset, False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(world, .1)
            eye = control.player_camera_manager.get_camera_location()
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, where + u.Vector(0, 0, 25)))
            yield from seconds(world, .15)

        def scene(row, clock, clip, label, picture_too=True):
            """The bird at `clock` as a player joining then sees it: baked place, clip and clip time."""
            ident = row["id"]
            patrol, bird = one(world, f"river-duck-patrol:{ident}"), one(world, f"river-duck:{ident}")
            figure = bird.skeletal_mesh_component
            key, where, yaw = baked(row["day"], clock)
            yield from look_at(where)
            patrol.set_editor_property("ActiveClip", -1)  # as BeginPlay leaves it for a player who joins now
            set_hour(world, clock / 3600)
            # #3181: the clip restarts in the first PIE frame after this, and that frame can be a long hitch (0.4 s on
            # OLW-B-W11 after the move and the new hour) that the world clock counts but the restarted clip never plays:
            # time the .25 s from the frame that restarted it
            yield from await_value(lambda: patrol.get_editor_property("ActiveClip") >= 0, 10, f"{label}: no clip restarted")
            restarted = u.GameplayStatics.get_time_seconds(world)
            yield from seconds(world, .25)
            played = u.GameplayStatics.get_time_seconds(world) - restarted
            here = bird.get_actor_location()
            need(patrol.get_editor_property("Key") == key, f"{label}: key {patrol.get_editor_property('Key')} not {key}")
            need((here - where).length() < 4, f"{label}: {(here - where).length():.1f} cm from the baked day")  # (Hour is a float)
            active = patrol.get_editor_property("ActiveClip")
            need(names[active] == clip, f"{label}: plays {names[active]}, not {clip}")
            rate = row["day"]["rate"][key]
            length = patrol.get_editor_property("Lengths")[active]
            # The hour stands still (TimeScale 0): the clip started where the hour put it and has played on since.
            expected = ((clock - row["day"]["times"][key]) * rate + played * rate) % length
            phase = patrol.get_editor_property("ClipTimes")[active]  # (#3194: the controller's clip time, river_ducks.py)
            drift = min(abs(phase - expected), length - abs(phase - expected))
            out = {"scene": label, "duck": ident, "hour": round(clock / 3600, 4), "key": key, "clip": clip,
                   "rate": rate, "offBakedCm": round((here - where).length(), 2), "clipTime": round(phase, 3),
                   "expectedClipTime": round(expected, 3), "playedS": round(played, 3), "headingDot": round(nose_alignment(figure, yaw), 3),
                   "head": list(bone(figure, "Joint_Head").to_tuple()), "tail": list(bone(figure, "Joint_Tail").to_tuple()),
                   "cm": [here.x, here.y, here.z]}
            anim = figure.get_anim_instance()
            out["anim"] = anim.get_class().get_name() if anim else None
            out["show"] = names[patrol.get_editor_property("ShowClip")]
            out["playRate"] = patrol.get_editor_property("ClipRates")[active]
            need(out["anim"] and out["anim"].startswith("ABP_LundenRiverDuck_"), f"{label}: no mallard AnimBlueprint ({out['anim']})")
            if clip == "sleep":
                # #3194: the sleep pose eases in (DUCK_LIFE.poseEase) over the idle clip, as the web's sleepWeight
                out["sleepWeightAtJoin"] = round(patrol.get_editor_property("OverlayWeight"), 3)
                yield from await_value(lambda: patrol.get_editor_property("OverlayWeight") > .95, 8, f"{label}: the sleep pose did not settle")
                out.update({"head": list(bone(figure, "Joint_Head").to_tuple()), "tail": list(bone(figure, "Joint_Tail").to_tuple())})
            u.log("LUNDEN_RIVER_DUCKS_SCENE " + json.dumps(out))
            need(drift < .12 * rate + .05, f"{label}: clip time {phase:.2f} s, not {expected:.2f} s")
            if RHI and picture_too:
                out["camera"] = picture(world, here, yaw, label)
            result["scenes"].append(out)
            return out

        focal = spec["birds"][0]
        day = focal["day"]
        clip = names.index
        # The focal bird's clip plays on by itself (also after the level's streaming re-registered the figure).
        p0 = one(world, f"river-duck-patrol:{focal['id']}")

        def clip_time():
            return p0.get_editor_property("ClipTimes")[max(0, p0.get_editor_property("ActiveClip"))]
        yield from look_at(one(world, f"river-duck:{focal['id']}").get_actor_location())

        def advancing():
            start = clip_time()
            yield from seconds(world, .3)
            return abs(clip_time() - start) > .05
        for _ in range(20):
            if (yield from advancing()):
                break
        else:
            raise RuntimeError("The mallard's clip does not advance in PIE")
        i = span_of(day, clip("stroke"), 6)
        swim = yield from scene(focal, (day["times"][i] + day["times"][i + 1]) / 2, "stroke", "swim")
        # #2943: the stroke bobs the body (DUCKS.bob 1.5 cm, the surge and the roll) on the swimming bird
        figure0 = one(world, f"river-duck:{focal['id']}").skeletal_mesh_component
        heights = []
        for _ in range(16):
            yield from seconds(world, .1)
            heights.append(bone(figure0, "Joint_Body").z - figure0.get_owner().get_actor_location().z)
        bob = max(heights) - min(heights)
        result["scenes"].append({"scene": "stroke-bob", "duck": focal["id"], "bodyBobCm": round(bob, 2)})
        need(bob > 1.5, f"The swimming mallard does not bob: {bob:.2f} cm")
        need(swim["headingDot"] > .85, f"The swimming mallard faces away from its heading: {swim['headingDot']}")
        # #3194: the stroke to the eat clip fades over 0.18 s (src/ducks.js fadeOut / fadeIn), not in one frame (slow motion,
        # so the fade spans many frames whatever the editor's frame time)
        fp, ff = one(world, f"river-duck-patrol:{focal['id']}"), one(world, f"river-duck:{focal['id']}").skeletal_mesh_component

        def head_local():
            return u.MathLibrary.inverse_transform_location(ff.get_world_transform(), bone(ff, "Joint_Head"))
        u.GameplayStatics.set_global_time_dilation(world, .1)
        yield from seconds(world, .03)
        start = head_local()
        fp.set_editor_property("Eating", .6)
        track = []
        t0 = u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world) - t0 < .35:
            yield
            track.append((u.GameplayStatics.get_time_seconds(world) - t0, head_local()))
        u.GameplayStatics.set_global_time_dilation(world, 1.0)
        total = (track[-1][1] - start).length()
        steps = [(b[1] - a[1]).length() for a, b in zip([(0, start)] + track, track)]
        # the time from a tenth to nine tenths of the way: about nothing for a snap, whatever the frame rate
        passed = [next((t for t, p in track if (p - start).length() >= k * total), 9.0) for k in (.1, .9)]
        spread = passed[1] - passed[0]
        fade = {"scene": "fade-to-eat", "duck": focal["id"], "totalCm": round(total, 2), "biggestStepCm": round(max(steps), 2),
                "spreadSeconds": round(spread, 3), "frames": len(track), "show": names[fp.get_editor_property("ShowClip")],
                "track": [[round(t, 3), round((p - start).length(), 2)] for t, p in track[:40:2]]}
        u.log("LUNDEN_RIVER_DUCKS_SCENE " + json.dumps(fade))
        result["scenes"].append(fade)
        need(fade["show"] == "eat" and total > 1.0 and max(steps) < .6 * total and spread >= .05, f"The clips do not fade: {fade}")
        yield from await_value(lambda: fp.get_editor_property("Eating") <= 0, 5, "The test's eating did not end")
        # #2940: the swimming bird draws its V wake (src/duckmotion.js wakeVertices), eased in, `liftCm` over the water
        focal_patrol, focal_bird = one(world, f"river-duck-patrol:{focal['id']}"), one(world, f"river-duck:{focal['id']}")
        wake = focal_patrol.get_editor_property("Wake")
        need(wake, "The mallard has no wake")
        yield from await_value(lambda: focal_patrol.get_editor_property("WakeStrength") > .95, 6,
                               "The swimming mallard's wake did not ease in")
        lift = wake.get_world_location().z - focal_bird.get_actor_location().z
        trail = wake.get_world_location() - focal_bird.get_actor_location()
        wake_row = {"scene": "wake", "duck": focal["id"], "strength": round(focal_patrol.get_editor_property("WakeStrength"), 3),
                    "visible": wake.is_visible(), "liftCm": round(lift, 2), "offsetCm": round(math.hypot(trail.x, trail.y), 2),
                    "mesh": wake.static_mesh.get_name() if wake.static_mesh else None}
        need(wake.is_visible(), "The swimming mallard's wake is hidden")
        need(abs(lift - spec["wake"]["sinkCm"] - spec["wake"]["liftCm"]) < .05 and wake_row["offsetCm"] < .05, f"The wake is not on the water at the bird: {wake_row}")
        if RHI:
            wake_row["camera"] = picture(world, focal_bird.get_actor_location(), baked(day, swim["hour"] * 3600)[2],
                                         "swim-wake", behind=True)
        result["scenes"].append(wake_row)
        # Dabbling (#2126 "dyk"): joined mid-behaviour, at the clip time the hour gives, head under and tail up.
        i = span_of(day, clip("dabble"), 2)
        t = day["times"][i] + .45 * (day["times"][i + 1] - day["times"][i])
        dabble = yield from scene(focal, t, "dabble", "dabble")
        need(dabble["show"] == "dabble", f"The dabble clip is not shown on the mallard: {dabble['show']}")
        need(dabble["head"][2] < dabble["tail"][2] - 5, "The dabbling mallard did not tip its head under its tail")
        for kind in ("preen", "shake"):
            i = span_of(day, clip(kind), .5)
            yield from scene(focal, day["times"][i] + .5 * (day["times"][i + 1] - day["times"][i]), kind, kind, kind == "preen")
        # Night rest (#2202): before dawn every bird sleeps on its roost with the neck tucked.
        for row in spec["birds"]:
            yield from scene(row, 4.9 * 3600, "sleep", f"sleep-{row['id']}", row is focal)
        sleep = result["scenes"][-len(spec["birds"])]
        # #2940: a still (sleeping) bird leaves no wake: it eases out and the ribbon is not drawn
        yield from await_value(lambda: focal_patrol.get_editor_property("WakeStrength") == 0, 6,
                               "The sleeping mallard's wake did not ease out")
        need(not wake.is_visible(), "The sleeping mallard still draws a wake")
        result["scenes"].append({"scene": "no-wake", "duck": focal["id"], "strength": 0, "visible": wake.is_visible()})
        need(sleep["head"][2] < swim["head"][2] - swim["cm"][2] + sleep["cm"][2] - 3, "The sleeping mallard did not lower its head")
        # #3194: the sleep pose eases out (DUCK_LIFE.poseEase 1.8/s), not in one frame: wake the focal bird's day (slow motion)
        sp = one(world, f"river-duck-patrol:{focal['id']}")
        u.GameplayStatics.set_global_time_dilation(world, .1)
        set_hour(world, swim["hour"])
        weights, t0 = [], u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world) - t0 < .3:
            yield
            weights.append((round(u.GameplayStatics.get_time_seconds(world) - t0, 3), round(sp.get_editor_property("OverlayWeight"), 3)))
        u.GameplayStatics.set_global_time_dilation(world, 1.0)
        ease = {"scene": "sleep-ease-out", "duck": focal["id"], "weights": weights[::3]}
        u.log("LUNDEN_RIVER_DUCKS_SCENE " + json.dumps(ease))
        result["scenes"].append(ease)
        between = [w for _, w in weights if .3 < w < .95]
        need(weights[-1][1] < weights[0][1] and len(between) >= 3 and weights[-1][1] > .3, f"The sleep pose did not ease out: {ease}")

        # #2345: a rush wakes a roosting bird even while no take-off can start (ducks.js restAlert on every disturbance):
        # at 04:54 the focal bird sleeps on its roost ashore; with the take-off held back by its cooldown, running at it
        # keeps it awake (idle) for alertSeconds and starts no take-off
        take = spec["takeoff"]
        patrol, bird = one(world, f"river-duck-patrol:{focal['id']}"), one(world, f"river-duck:{focal['id']}")
        set_hour(world, 4.9)
        patrol.set_editor_property("Alert", 0.0)
        patrol.set_editor_property("Cooldown", 20.0)
        yield from await_value(lambda: names[patrol.get_editor_property("ActiveClip")] == "sleep", 3, "The mallard did not roost at 04:54")
        here = bird.get_actor_location()
        for side in ((-160, 0), (0, 160), (0, -160), (160, 0)):  # from the dry side: a land rush (the swimmer is below, #3349)
            pawn.set_actor_location(here + u.Vector(side[0], side[1], 90), False, True)
            yield from seconds(world, .2)
            if pawn.character_movement.movement_mode != u.MovementMode.MOVE_NONE:
                break
        need(pawn.character_movement.movement_mode != u.MovementMode.MOVE_NONE, "No dry place beside the roosting mallard")
        control.set_control_rotation(u.Rotator(pitch=-20, yaw=0))
        patrol.set_editor_property("Alert", 0.0)
        pawn.launch_character(u.Vector(-side[0], -side[1], 0) * (take["disturbCmPerSec"] * 1.8 / 160), True, True)
        yield from await_value(lambda: patrol.get_editor_property("Alert") > 0, 2, "Running at the roosting mallard did not wake it")
        yield from seconds(world, .3)
        takeoffs = patrol.get_editor_property("Takeoffs")
        woke = {"scene": "rush-wakes", "duck": focal["id"], "clip": names[patrol.get_editor_property("ActiveClip")],
                "alert": round(patrol.get_editor_property("Alert"), 2), "takeoffs": takeoffs}
        u.log("LUNDEN_RIVER_DUCKS_SCENE " + json.dumps(woke))
        need(woke["clip"] != "sleep" and takeoffs == 0, f"The rush during the cooldown did not wake the mallard, or took off: {woke}")
        result["scenes"].append(woke)
        patrol.set_editor_property("Alert", 0.0)
        patrol.set_editor_property("Cooldown", 0.0)

        # The take-off: run at a swimming duck (DUCK_MOTION.takeoff): slow does nothing, fast starts the clip and lift.
        i = span_of(day, clip("stroke"), 8)
        clock = day["times"][i] + 1
        yield from scene(focal, clock, "stroke", "before-takeoff", False)
        patrol, bird = one(world, f"river-duck-patrol:{focal['id']}"), one(world, f"river-duck:{focal['id']}")
        need(patrol.get_editor_property("Takeoffs") == 0, "A take-off happened before the rush")
        take = spec["takeoff"]

        # #3349: the rush is the eye's displacement per tick (ducks.js lastPlayer): a swimmer is moved by the river swim with
        # MOVE_NONE and no velocity. Swim at the swimming bird from upstream: the plain stroke (SWIM.speed with the current)
        # is too slow, the jump button's stroke (SWIM.kick) on top of it is a rush. The land rush is the roost scene above.
        swim = one(world, "river-swim:local")
        need(swim, "The river swim is missing")

        def key(name, down):
            u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1" if down else f"Input.-key {name}", control)

        def swim_at(fast, back=150):
            here = bird.get_actor_location()
            lift = pawn.get_actor_location().z - here.z if swim.get_editor_property("Phase") == 1 else 90
            pawn.set_actor_location(here + u.Vector(-back, 0, lift), False, True)
            yield from await_value(lambda: swim.get_editor_property("Phase") == 1, 3, "The player did not swim beside the mallard")
            down = swim.get_editor_property("Down")
            here = bird.get_actor_location()
            spot = here - u.Vector(down.x, down.y, 0) * back
            pawn.set_actor_location(u.Vector(spot.x, spot.y, pawn.get_actor_location().z), False, True)
            control.set_control_rotation(u.Rotator(pitch=0, yaw=math.degrees(math.atan2(here.y - spot.y, here.x - spot.x)), roll=0))
            yield from seconds(world, .15)
            gap = bird.get_actor_location() - pawn.get_actor_location()
            row = {"phase": swim.get_editor_property("Phase"), "mode": str(pawn.character_movement.movement_mode),
                   "gapCm": [round(gap.x), round(gap.y), round(gap.z)], "fast": fast}
            start = pawn.get_actor_location()
            key("W", True)
            if fast:
                key("SpaceBar", True)
            yield from seconds(world, .1)
            key("SpaceBar", False)
            yield from seconds(world, .25)
            key("W", False)
            row["cmIn.35s"] = round((pawn.get_actor_location() - start).length())
            u.log("LUNDEN_RIVER_DUCKS_SCENE " + json.dumps({"scene": "swim-rush", **row}))
            return row
        slow = yield from swim_at(False)
        need(slow["phase"] == 1 and abs(slow["gapCm"][2]) < take["heightCm"], f"The player did not swim beside the mallard: {slow}")
        need(patrol.get_editor_property("Takeoffs") == 0, f"A swimmer's plain stroke startled the mallard: {slow}")
        fast = yield from swim_at(True)
        yield from await_value(lambda: patrol.get_editor_property("Takeoffs") == 1, 3, f"Swimming at the mallard did not startle it: {fast}")
        result["scenes"].append({"scene": "swim-rush", "slow": slow, "fast": fast})
        yield from await_value(lambda: patrol.get_editor_property("Wingbeats") == 1, 2, "The take-off made no wing sound")  # #2943
        need(names[patrol.get_editor_property("ActiveClip")] == "takeoff", "The startled mallard did not play its take-off")
        yield from seconds(world, .9)
        lifted = bone(bird.skeletal_mesh_component, "Joint_Body").z - bird.get_actor_location().z
        flight = {"scene": "takeoff", "duck": focal["id"], "bodyAboveFeetCm": round(lifted, 1)}
        need(lifted > 29 + 40, f"The startled mallard did not lift off: body {lifted:.1f} cm over its feet")
        if RHI:
            flight["camera"] = picture(world, bird.get_actor_location(), baked(day, clock)[2], "takeoff")
        yield from swim_at(True)
        need(patrol.get_editor_property("Takeoffs") == 1, "The cooldown did not hold a second take-off back")
        yield from seconds(world, take["seconds"])
        need(names[patrol.get_editor_property("ActiveClip")] != "takeoff", "The take-off did not end")
        flight["resumed"] = names[patrol.get_editor_property("ActiveClip")]
        need(patrol.get_editor_property("Wingbeats") == 2, "The landing made no wing sound")  # #2943
        flight["wingSounds"] = 2
        result["scenes"].append(flight)

        # #2943: a baked call quacks when the hour passes it (and a jump of the hour quacks none)
        call = next(t for t in focal["calls"] if t > 10 * 3600)
        yield from look_at(baked(day, call)[1])
        before = patrol.get_editor_property("Called")
        set_hour(world, (call - 1.0) / 3600)
        yield from seconds(world, .2)
        need(patrol.get_editor_property("Called") == before, "Setting the hour before a call quacked")
        set_hour(world, (call + .05) / 3600)
        yield from await_value(lambda: patrol.get_editor_property("Called") == before + 1, 2, "The baked call did not quack")
        result["scenes"].append({"scene": "call", "duck": focal["id"], "hour": round(call / 3600, 5), "called": before + 1})

        # #2943: the mates' greeting: the pair bill to bill at the female's heart time, and its hearts burst
        female = next(row for row in spec["birds"] if row["hearts"])
        mate = next(row for row in spec["birds"] if row["id"] == female["mate"])
        h = next(k for k, t in enumerate(female["hearts"]) if t > 9 * 3600)
        when, point = female["hearts"][h], u.Vector(*female["heartCm"][h])
        greet_patrol, she, he = (one(world, f"river-duck-patrol:{female['id']}"), one(world, f"river-duck:{female['id']}"),
                                 one(world, f"river-duck:{mate['id']}"))
        yield from look_at(point, u.Vector(-260, 120, 140))
        set_hour(world, (when - .5) / 3600)
        yield from seconds(world, .2)
        greeted = greet_patrol.get_editor_property("Greetings")
        set_hour(world, (when + .02) / 3600)
        yield from await_value(lambda: greet_patrol.get_editor_property("Greetings") == greeted + 1, 2, "The greeting burst no hearts")
        need(greet_patrol.get_editor_property("HeartsLive"), "The greeting's hearts are not shown")
        apart = (she.get_actor_location() - he.get_actor_location())

        def facing(bird, other):
            """How straight the bird's nose (tail to head) points at the other bird (1 = straight at it)."""
            f = bird.skeletal_mesh_component
            nose, to = bone(f, "Joint_Head") - bone(f, "Joint_Tail"), other.get_actor_location() - bird.get_actor_location()
            return (nose.x * to.x + nose.y * to.y) / max(1e-3, math.hypot(nose.x, nose.y) * math.hypot(to.x, to.y))
        # (the web's bills meet: the feet stay 2 x duckBill z apart, about 1.1 m)
        greeting = {"scene": "greeting", "female": female["id"], "male": mate["id"], "hour": round(when / 3600, 5),
                    "apartCm": round(math.hypot(apart.x, apart.y), 1), "greetings": len(female["hearts"]),
                    "facing": [round(facing(she, he), 3), round(facing(he, she), 3)]}
        need(80 < greeting["apartCm"] < 130 and min(greeting["facing"]) > .95, f"The greeting pair is not bill to bill: {greeting}")
        yield from seconds(world, .45)
        if RHI:
            heading = math.degrees(math.atan2(apart.y, apart.x)) + 90
            greeting["camera"] = picture(world, (she.get_actor_location() + he.get_actor_location()) * .5, heading, "greeting")
        result["scenes"].append(greeting)
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_DUCKS_PIE_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
