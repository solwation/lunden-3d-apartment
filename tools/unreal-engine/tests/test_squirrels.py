"""#2663: the squirrels' baked day by the sky hour: a squirrel running over the ground to a trunk, climbing it nose up
and sitting up in the crown, a player joining mid-climb, the night in the drey, with PIE pictures."""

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

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Squirrels2663"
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


def picture(world, location, yaw, name, lift=0.0):
    """A side view of the squirrel: 170 cm off to its side and a little behind, looking at it (up when it is high)."""
    view = one(world, "test:2663-camera")
    heading = math.radians(yaw)
    forward = u.Vector(math.cos(heading), math.sin(heading), 0)
    side = u.Vector(-forward.y, forward.x, 0)
    eye = location - forward * 60 + side * 170 + u.Vector(0, 0, 40 - lift)
    angle = u.MathLibrary.find_look_at_rotation(eye, location + u.Vector(0, 0, 8))
    view.set_actor_location_and_rotation(eye, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": 40,
                                     "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)
    return {"eyeCm": [eye.x, eye.y, eye.z], "yaw": angle.yaw, "pitch": angle.pitch, "horizontalFov": 40}


def baked(day, clock):
    """The exported pose at `clock` s: (key, location, yaw), as BP_LundenSquirrel interpolates it."""
    times = day["times"]
    key = max(i for i, t in enumerate(times) if t <= clock)
    after = min(key + 1, len(times) - 1)
    alpha = 0 if after == key else min(1, max(0, (clock - times[key]) / (times[after] - times[key])))
    a, b = u.Vector(*day["cm"][key]), u.Vector(*day["cm"][after])
    turn = (day["yaw"][after] - day["yaw"][key] + 540) % 360 - 180
    return key, a + (b - a) * alpha, day["yaw"][key] + turn * alpha


def real_of(day, clock, laps=0):
    """The sky clock (s) that plays the compressed day's `clock` (export-squirrels.js loopDay), `laps` loops later."""
    loop = day.get("loop")
    if not loop:
        return clock
    if clock < loop["start"]:
        return clock
    if clock < loop["start"] + loop["length"]:
        return clock + laps * loop["length"]
    return clock + loop["until"] - loop["start"] - loop["length"]


def source_of(day, clock):
    """The web day's own time of the compressed day's `clock`, for the web side of the comparison."""
    loop = day.get("loop")
    if not loop or clock < loop["start"]:
        return clock
    if clock < loop["start"] + loop["length"]:
        return loop["source"] + clock - loop["start"]
    return loop["eveningSource"] + clock - loop["start"] - loop["length"]


def climbs(day, climb, run):
    """Each climb up a trunk after 07:00: (first run key before it, first climb key, last climb key), rising >= 2 m."""
    out, i, n = [], 0, len(day["times"])
    while i < n - 1:
        if day["clip"][i] != climb or day["times"][i] < 7 * 3600:
            i += 1
            continue
        j = i
        while j + 1 < n and day["clip"][j + 1] == climb:
            j += 1
        r = i - 1
        while r > 0 and day["clip"][r] != run and day["times"][i] - day["times"][r] < 4:
            r -= 1
        if (r > 0 and day["clip"][r] == run and day["cm"][j][2] - day["cm"][i][2] > 200
                and day["times"][j] - day["times"][i] > 1.5):
            out.append((r, i, j))
        i = j + 1
    return out


def bone(figure, suffix):
    names = [figure.get_bone_name(i) for i in range(figure.get_num_bones())]
    return figure.get_socket_location(next(n for n in names if str(n).endswith(suffix)))


u.AutomationScheduler.set_latent_command_timeout(300)


def set_hour(world, hour):
    sky = one(world, "lunden:sky")
    sky.set_editor_properties({"Hour": hour})
    sky.call_method("UpdateSky")


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["squirrels"]
    names = spec["clipNames"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2663-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "date": [2026, 7, 15], "animals": [], "scenes": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        for row in spec["animals"]:
            name = row["name"]
            animal = yield from await_value(lambda: one(world, f"squirrel:{name}"), 30, f"Squirrel {name} did not stream")
            day_actor = one(world, f"squirrel-day:{name}")
            need(day_actor and day_actor.get_editor_property("Animal") == animal, f"Squirrel {name} is missing its day controller")
            rig = animal.skeletal_mesh_component.get_editor_property("skeletal_mesh_asset")
            need(rig and row["zone"] in rig.get_path_name(), f"Squirrel {name} carries another look's rig")
            days = [row["day"]] + list(row.get("seasonDays") or [])  # (#3350: a day per season, one after the other)
            need(len(day_actor.get_editor_property("Times")) == sum(len(d["times"]) for d in days), f"Squirrel {name} lost day keys")
            for d in days:
                need(len(d["times"]) < 25000, f"Squirrel {name} carries {len(d['times'])} keys in a day: the loop is missing")
            animal.skeletal_mesh_component.set_editor_property(
                "visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            result["animals"].append({"name": name, "rig": rig.get_name(), "keys": len(row["day"]["times"]),
                                      "scale": animal.skeletal_mesh_component.get_editor_property("relative_scale3d").x})
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        control = u.GameplayStatics.get_player_controller(world, 0)

        def look_at(where):
            """The player stands near and looks at the squirrel, so its clip and bones advance as the view renders it."""
            pawn.set_actor_location(where + u.Vector(-400, 0, 300), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(world, .1)
            eye = control.player_camera_manager.get_camera_location()
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, where))
            yield from seconds(world, .15)

        def scene(row, clock, clip, label, picture_too=True, lift=0.0, laps=0):
            """The squirrel at `clock` as a player joining then sees it: baked place, clip and clip time."""
            name = row["name"]
            day_actor, animal = one(world, f"squirrel-day:{name}"), one(world, f"squirrel:{name}")
            figure = animal.skeletal_mesh_component
            key, where, yaw = baked(row["day"], clock)
            yield from look_at(where)
            day_actor.set_editor_property("ActiveClip", -1)  # as BeginPlay leaves it for a player who joins now
            real = real_of(row["day"], clock, laps)
            set_hour(world, real / 3600)
            yield from seconds(world, .25)
            here = animal.get_actor_location()
            need(day_actor.get_editor_property("Key") == key, f"{label}: key {day_actor.get_editor_property('Key')} not {key}")
            need((here - where).length() < 4, f"{label}: {(here - where).length():.1f} cm from the baked day")
            out = {"scene": label, "squirrel": name, "hour": round(real / 3600, 4),
                   "dayClock": round(clock, 2), "sourceHour": round(source_of(row["day"], clock) / 3600, 5), "key": key, "clip": clip,
                   "offBakedCm": round((here - where).length(), 2), "hidden": animal.get_editor_property("hidden"), "cm": [here.x, here.y, here.z]}
            if clip is None:
                need(animal.get_editor_property("hidden"), f"{label}: the squirrel shows outside its drey")
            else:
                need(not animal.get_editor_property("hidden"), f"{label}: the squirrel is hidden")
                active = day_actor.get_editor_property("ActiveClip")
                need(names[active] == clip, f"{label}: plays {names[active]}, not {clip}")
                rate = row["day"]["rate"][key]
                length = day_actor.get_editor_property("Lengths")[active]
                expected = ((clock - row["day"]["times"][key]) * rate + .25 * rate) % length
                phase = day_actor.get_editor_property("ClipTimes")[active]  # (#2954: the controller's clip time)
                drift = min(abs(phase - expected), length - abs(phase - expected))
                out.update({"rate": rate, "clipTime": round(phase, 3), "expectedClipTime": round(expected, 3),
                            "head": list(bone(figure, "Joint_Head").to_tuple()), "tail": list(bone(figure, "Joint_Tail_0").to_tuple())})
                anim = figure.get_anim_instance()
                out["anim"] = anim.get_class().get_name() if anim else None
                need(anim and anim.get_class().get_name().startswith("ABP_LundenSquirrel_"), f"{label}: no squirrel AnimBlueprint")
                need(drift < .12 * rate + .05, f"{label}: clip time {phase:.2f} s, not {expected:.2f} s")
                if RHI and picture_too:
                    out["camera"] = picture(world, here, yaw, label, lift)
            u.log("LUNDEN_SQUIRRELS_SCENE " + json.dumps(out))
            result["scenes"].append(out)
            return out

        climb, run_clip = names.index("climb"), names.index("run")
        def in_loop(day, r, j):
            loop = day.get("loop")
            return bool(loop) and loop["start"] <= day["times"][r] and day["times"][j] + 1 < loop["start"] + loop["length"]

        # Prefer a climb inside the repeated stretch, so the next loop can be checked too (#2952).
        found = [(row, c) for row in spec["animals"] for c in climbs(row["day"], climb, run_clip)]
        need(found, "No squirrel climbs a trunk after 07:00")
        focal, (r, i, j) = next(((row, c) for row, c in found if in_loop(row["day"], c[0], c[2])), found[0])
        day = focal["day"]
        t = day["times"]
        # Over the ground to the trunk, up it nose first, and up in the crown (#2132's spiral climb on the drawn trunk).
        ground = yield from scene(focal, t[r] + .05, "run", "1-ground")
        mid = (t[i] + t[j]) / 2
        up = yield from scene(focal, mid, "climb", "2-climbing", lift=0)
        need(up["head"][2] > up["tail"][2] + 3, f"The climbing squirrel is not nose up: head {up['head'][2]:.1f}, tail {up['tail'][2]:.1f}")
        need(up["cm"][2] > ground["cm"][2] + 50, "The climbing squirrel is not above the ground it ran on")
        loop = day.get("loop")
        need(loop and loop["start"] <= mid < loop["start"] + loop["length"], "The climb is not inside the repeated stretch")
        if True:
            # The same moment one loop later (#2952): the repeated stretch puts it on the same trunk.
            again = yield from scene(focal, mid, "climb", "2b-climbing-next-loop", False, laps=1)
            need(abs(again["cm"][2] - up["cm"][2]) < 4, "The next loop does not repeat the climb")
            result["loop"] = {"squirrel": focal["name"], **loop}
        after = t[j] + .2
        k = baked(day, after)[0]
        top = yield from scene(focal, after, names[day["clip"][k]] if day["clip"][k] >= 0 else None, "3-in-the-crown", lift=0)
        need(top["cm"][2] > ground["cm"][2] + 200, "The squirrel did not end up in the crown")
        result["climb"] = {"squirrel": focal["name"], "fromHour": round(t[r] / 3600, 4), "toHour": round(t[j] / 3600, 4),
                           "riseCm": round(top["cm"][2] - ground["cm"][2], 1)}
        # #3350: the sky's month picks the season's own baked day: in each other season's repeated stretch the focal squirrel is where
        # that day puts it (its keys follow the summer's in the arrays), and back in July where the summer day does.
        seasons = spec.get("seasons") or []
        result["seasons"] = []
        offset = len(day["times"])
        for k, (season, sday) in enumerate(zip(seasons[1:], focal.get("seasonDays") or []), start=1):
            # (a key out of the drey inside the repeated stretch: the compressed day's clock is not the hour)
            # (eating on the ground first, for a clear picture; at about noon, laps of the stretch later)
            sloop = sday.get("loop") or {"start": 13 * 3600, "length": 0}
            start = sloop["start"]
            keys = [(t, c) for t, c in zip(sday["times"], sday["clip"]) if start + 60 <= t < start + sloop["length"]]
            clock = next((t + .05 for t, c in keys if c == names.index("eat")), None) or next((t + .05 for t, c in keys if c >= 0), None)
            need(clock is not None, f"{focal['name']} is never out in {season['name']}'s repeated stretch")
            laps = max(0, int((12 * 3600 - clock) // sloop["length"])) if sloop["length"] else 0
            key, where, yaw = baked(sday, clock)
            sky_now = one(world, "lunden:sky")
            sky_now.set_editor_properties({"Month": season["month"]})
            yield from look_at(where)
            set_hour(world, real_of(sday, clock, laps) / 3600)
            yield from seconds(world, .25)
            actor = one(world, f"squirrel-day:{focal['name']}")
            here = one(world, f"squirrel:{focal['name']}").get_actor_location()
            got = actor.get_editor_property("Key")
            out = {"season": season["name"], "month": season["month"], "seasonIndex": actor.get_editor_property("Season"),
                   "key": got, "expectedKey": offset + key, "offBakedCm": round((here - where).length(), 2), "cm": [here.x, here.y, here.z]}
            hit = u.SystemLibrary.line_trace_single(world, here + u.Vector(0, 0, 3000), here - u.Vector(0, 0, 3000),
                                                    u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
            out["groundZ"] = hit.to_tuple()[4].z if hit and hit.to_tuple()[0] else None  # (the first surface from 30 m up)
            result["seasons"].append(out)
            u.log("LUNDEN_SQUIRRELS_SEASON " + json.dumps(out))
            need(actor.get_editor_property("Season") == k, f"{season['name']}: the month {season['month']} plays season {out['seasonIndex']}")
            need(got == offset + key, f"{season['name']}: key {got}, not {offset + key}")
            need((here - where).length() < 4, f"{season['name']}: {(here - where).length():.1f} cm from its baked day")
            if RHI:
                out["camera"] = picture(world, here, yaw, f"4-season-{season['name']}", -100)  # (1.4 m up: a bank beside it)
            offset += len(sday["times"])
        one(world, "lunden:sky").set_editor_properties({"Month": 7})
        # The night: every squirrel is in its drey at 03:00 (SQUIRRELS.day sleep to wake), hidden.
        for row in spec["animals"]:
            yield from scene(row, 3 * 3600, None, f"nest-{row['name']}", False)
        # Snow lying keeps them in (winterMonth): the controller hides a squirrel in the middle of its day.
        vegetation = u.load_object(None, "/Game/Lunden/Seasons/MPC_LundenVegetation.MPC_LundenVegetation")
        set_hour(world, mid / 3600)
        yield from seconds(world, .2)
        need(not one(world, f"squirrel:{focal['name']}").get_editor_property("hidden"), "The squirrel is hidden by day without snow")
        # BP_LundenRealWeather publishes SnowLies itself (test_outdoor_cats.py): force its cover, else set the value.
        weather_class = u.load_class(None, "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C")
        weathers = u.GameplayStatics.get_all_actors_of_class(world, weather_class) if weather_class else []

        def lying(cover):
            if weathers:
                weathers[0].set_editor_property("ForceCover", cover)
            else:
                u.MaterialLibrary.set_scalar_parameter_value(world, vegetation, "SnowLies", 1.0 if cover >= 0.3 else 0.0)

        lying(1.0)
        snow = False
        for _ in range(40):
            yield from seconds(world, .5)
            snow = one(world, f"squirrel:{focal['name']}").get_editor_property("hidden")
            if snow:
                break
        lying(0.0)
        need(snow, "The squirrel stays out while snow lies")
        result["snowHides"] = snow
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_SQUIRRELS_PIE_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
