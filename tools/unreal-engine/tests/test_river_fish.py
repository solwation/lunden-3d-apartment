"""#2664: the fish in Höje å by the sky hour: the web's 18 fish with their species, at the loop's place under the water
surface and inside the banks, seen from a park path (the picture with the fish against the same view without them), the
same places one loop later and for a player who joins later (PIE started again), and the rings of a rise; #2967: the same
fish from the same eye near the surface, halfway down and at the bed, fading with depth at least as the web's."""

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
import capture_warm  # noqa: E402
import save_isolation

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "RiverFish2664"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
W, H, FOV = 960, 600, 30
BASE_HOUR = 13.0
# #3326: the fish's cull distance (site.riverFish.drawDistanceCm, the web's RIVER_FISH.drawDist) is scaled by the engine's
# r.ViewDistanceScale. The editor's scalability is shared by every checkout on the PC and is often Lägsta (0.4: 4500 cm
# becomes 1800 cm, short of the bridge pike's 20.7 m), so the test pins the overall level at Medel (view distance 0.8, as
# capture_mirror_sharpness.py) and puts the previous level back afterwards, as test_ui.py does.
LEVEL = 2  # Medel (build_ui.QUALITY_NAMES)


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


def baked(keys, clock):
    """The loop's place, yaw and water line at `clock`, as BP_LundenRiverFish interpolates them."""
    times = keys["times"]
    lo, hi = 0, len(times) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if times[mid] <= clock else (lo, mid - 1)
    after = min(lo + 1, len(times) - 1)
    a = 0 if after == lo else min(1, max(0, (clock - times[lo]) / (times[after] - times[lo])))
    p = u.Vector(*keys["cm"][lo]) + (u.Vector(*keys["cm"][after]) - u.Vector(*keys["cm"][lo])) * a
    water = keys["waterCm"][lo] + (keys["waterCm"][after] - keys["waterCm"][lo]) * a
    return lo, p, water


def hour_of(clock, length, laps=0):
    """A sky hour near BASE_HOUR whose loop clock is `clock`, `laps` loops later."""
    base = math.floor(BASE_HOUR * 3600 / length) * length
    return (base + clock + laps * length) / 3600


def set_hour(world, hour):
    sky = one(world, "lunden:sky")
    sky.set_editor_properties({"Hour": hour})
    sky.call_method("UpdateSky")


IGNORE = []  # the fish and the player: a sight or ground trace looks past them


def trace(world, start, end, who=False):
    hit = u.SystemLibrary.line_trace_single(world, start, end, u.TraceTypeQuery.ECC_VISIBILITY, True, IGNORE, u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    if not parts or not parts[0]:
        return None
    if who:
        actor = parts[9]
        return parts[5], (actor.get_actor_label() if actor else None), (parts[10].get_name() if len(parts) > 10 and parts[10] else None)
    return parts[5]


def capture(world, eye, look, name):
    view = one(world, "test:2664-camera")
    angle = u.MathLibrary.find_look_at_rotation(eye, look)
    view.set_actor_location_and_rotation(eye, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": FOV,
                                     "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn] + list(pawn.get_attached_actors()), "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    yield from capture_warm.capture(component)  # #3372: a new view streams its Nanite pages first
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, W, H)
    pixels = u.RenderingLibrary.read_render_target(world, target)
    sample = [(c.r, c.g, c.b) for c in list(pixels)] if pixels else []
    return {"eyeCm": [eye.x, eye.y, eye.z], "yaw": angle.yaw, "pitch": angle.pitch, "horizontalFov": FOV}, sample


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverFish"]
    length = spec["length"]
    nodes = {row["name"]: row["node"] for row in spec["species"]}
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": BASE_HOUR,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2664-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "loopSeconds": length, "fish": [], "views": [], "joins": []}
    settings = u.GameUserSettings.get_game_user_settings()
    level_before = settings.get_overall_scalability_level()
    view_before = u.SystemLibrary.get_console_variable_int_value("sg.ViewDistanceQuality")
    settings.set_overall_scalability_level(LEVEL)
    settings.apply_non_resolution_settings()
    result["scalability"] = {"levelBefore": level_before, "viewDistanceBefore": view_before, "level": LEVEL,
                             "viewDistanceScale": u.SystemLibrary.get_console_variable_float_value("r.ViewDistanceScale")}
    try:
        def start():
            LEVELS.editor_request_begin_play()
            world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
            pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
            return world, pawn

        def stand(world, pawn, eye, look=None):
            """The player near the eye (its camera drives the fish's gate), 1.5 m behind it so its figure is not in the picture."""
            back = u.Vector(0, 0, 0)
            if look is not None:
                d = u.Vector(eye.x - look.x, eye.y - look.y, 0)
                back = d * (150 / max(d.length(), 1))
            pawn.set_actor_location(eye + back - u.Vector(0, 0, 60), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(world, .15)

        def places(world, ids, clock, label):
            """Each fish of `ids` where the loop has it at `clock`: under its water line, ground under it and none over it."""
            out = []
            for i in ids:
                row = spec["fish"][i]
                fish = one(world, f"river-fish:{i}")
                key, where, water = baked(row["keys"], clock)
                here = fish.get_actor_location()
                off = (here - where).length()
                need(off < 4, f"{label}: fish {i} {off:.1f} cm from the loop")
                need(here.z < water, f"{label}: fish {i} at {here.z:.0f} cm is over the water line {water:.0f} cm")
                bed = trace(world, here, here - u.Vector(0, 0, 600))
                need(bed is not None, f"{label}: fish {i} has no river bed under it")
                over = trace(world, u.Vector(here.x, here.y, water - 1), here, True)
                u.log(f"LUNDEN_RIVER_FISH_PLACE {label} fish {i} z {here.z:.1f} water {water:.1f} bed {bed.z:.1f} over {over and (round(over[0].z, 1), over[1], over[2])}")
                need(over is None or over[0].z < here.z + 5, f"{label}: fish {i} is inside the ground (bank) under the water line: {over and over[1:]}")
                body = fish.static_mesh_component
                out.append({"fish": i, "species": row["species"], "key": key, "cm": [here.x, here.y, here.z], "offCm": round(off, 2),
                            "underWaterCm": round(water - here.z, 1), "overBedCm": round(here.z - bed.z, 1),
                            "waterData": round(body.get_custom_primitive_data_float(0) if hasattr(body, "get_custom_primitive_data_float") else water, 1)})
            return out

        world, pawn = yield from start()
        for row in spec["fish"]:
            fish = yield from await_value(lambda: one(world, f"river-fish:{row['id']}"), 30, f"Fish {row['id']} did not stream")
            loop = one(world, f"river-fish-loop:{row['id']}")
            need(loop and loop.get_editor_property("Fish") == fish, f"Fish {row['id']} is missing its loop controller")
            mesh = fish.static_mesh_component.static_mesh
            need(mesh and mesh.get_name().lower().replace("_", "-").endswith(nodes[row["species"]]),
                 f"Fish {row['id']} ({row['species']}) carries {mesh.get_name() if mesh else None}")
            need(len(loop.get_editor_property("Times")) == len(row["keys"]["times"]), f"Fish {row['id']} lost loop keys")
            material = mesh.get_material(0)
            need(material and material.get_name() == "M_LundenRiverFish", f"Fish {row['id']} lost its under-water material")
            result["fish"].append({"id": row["id"], "species": row["species"], "mesh": mesh.get_name(), "keys": len(row["keys"]["times"])})
        need(len(result["fish"]) == spec["count"], "Not every web fish is in the river")
        IGNORE[:] = [one(world, f"river-fish:{row['id']}") for row in spec["fish"]] + [pawn]
        rings = one(world, "river-fish-rings")
        need(rings, "The rings controller is missing")

        # #2965: pick the largest changed hold. Jump between seasons at exactly the same clock.
        distance, fish_id, index, winter = max(
            (math.dist(row["keys"]["cm"][i], cm), row["id"], i, cm)
            for row in spec["fish"] for i, cm, *_ in row["winter"])
        need(distance > 10, "No distinct winter fish position in the bake")
        summer = spec["fish"][fish_id]["keys"]
        clock = summer["times"][index]
        sky = one(world, "lunden:sky")
        eye = min((v["eyeCm"] for v in spec["views"]), key=lambda p: math.dist(p, winter))
        yield from stand(world, pawn, u.Vector(*eye))
        fish = one(world, f"river-fish:{fish_id}")
        day = one(world, f"river-fish-loop:{fish_id}")
        for month, expected in ((1, winter), (7, summer["cm"][index])):
            sky.set_editor_properties({"Month": month})
            set_hour(world, hour_of(clock, length))
            yield from seconds(world, .3)
            need(day.get_editor_property("Offset") == (len(summer["times"]) if month == 1 else 0),
                 f"Fish {fish_id} uses the wrong season in month {month}")
            need(rings.get_editor_property("Offset") == (len(rings.get_editor_property("Times")) if month == 1 else 0),
                 f"Wrong ring season in month {month}")
            need((fish.get_actor_location() - u.Vector(*expected)).length() < 4, f"Fish {fish_id} missed its month {month} hold")
        result["winter"] = {"fish": fish_id, "clock": clock, "differenceCm": distance}

        for n, v in enumerate(spec["views"]):
            label = f"{n + 1}-{'school' if len(v['fish']) > 1 else spec['fish'][v['fish'][0]]['species']}{'-bridge' if v.get('bridge') else '-bank' if v.get('bank') else ''}"
            look = u.Vector(*v["lookCm"])
            # the first exported path point with a clear sight line in the game (its trees and ground)
            eyes = [u.Vector(*e) for e in v.get("eyes", [v["eyeCm"]])]
            blocked = [trace(world, e, look + u.Vector(0, 0, 25), True) for e in eyes]
            clear = [e for e, b in zip(eyes, blocked) if b is None]
            if not clear:
                u.log(f"LUNDEN_RIVER_FISH_BLOCKED {label}: " + json.dumps([[round(b[0].x), round(b[0].y), round(b[0].z), b[1]] for b in blocked]))
                result["views"].append({"view": label, "blocked": [b[1] for b in blocked]})
                continue
            eye = clear[0]
            yield from stand(world, pawn, eye)
            hour = hour_of(v["clock"], length)
            set_hour(world, hour)
            yield from seconds(world, .3)
            row = {"view": label, "hour": round(hour, 5), "clock": v["clock"], "eyeCm": [eye.x, eye.y, eye.z], "bridge": v.get("bridge", False), "bank": v.get("bank", False),
                   "places": places(world, v["fish"], v["clock"], label)}
            # one loop later: the same places
            set_hour(world, hour_of(v["clock"], length, 1))
            yield from seconds(world, .3)
            again = places(world, v["fish"], v["clock"], label + " next loop")
            row["nextLoopCm"] = max((u.Vector(*a["cm"]) - u.Vector(*b["cm"])).length() for a, b in zip(row["places"], again))
            need(row["nextLoopCm"] < 4, f"{label}: one loop later the fish are elsewhere")
            set_hour(world, hour)
            yield from seconds(world, .3)
            if RHI:
                # of the first clear eyes, the one where the fish change the picture most (a plant without collision can
                # stand in front of an eye the trace passes), then that picture with and without the fish
                hidden_fish = [one(world, f"river-fish:{i}") for i in v["fish"]]

                def pair(at, name):
                    yield from stand(world, pawn, at, look)
                    camera, shown = yield from capture(world, at, look, name)
                    for f in hidden_fish:
                        f.set_actor_hidden_in_game(True)
                    _, bare = yield from capture(world, at, look, name + "-without-fish")
                    for f in hidden_fish:
                        f.set_actor_hidden_in_game(False)
                    return camera, sum(1 for a, b in zip(shown, bare) if max(abs(a[c] - b[c]) for c in range(3)) > 6), bool(shown)

                tried = []
                for at in clear[:6]:
                    _, changed, _ = yield from pair(at, "trial")
                    tried.append((changed, at))
                changed, eye = max(tried, key=lambda t: t[0])
                row["eyeCm"], row["eyesTried"] = [eye.x, eye.y, eye.z], [t[0] for t in tried]
                # #3326: a fish past its scaled cull distance is not drawn at all, whatever the water does
                reach = spec["drawDistanceCm"] * u.SystemLibrary.get_console_variable_float_value("r.ViewDistanceScale")
                away = max((f.get_actor_location() - eye).length() for f in hidden_fish)
                need(away < reach, f"{label}: the fish are {away:.0f} cm away, past their {reach:.0f} cm cull distance")
                row["camera"], changed, read = yield from pair(eye, label)
                row["fishPixels"] = changed
                need(not read or changed >= 12, f"{label}: the fish do not show from the footpath ({changed} pixels change)")
            u.log("LUNDEN_RIVER_FISH_VIEW " + json.dumps(row))
            result["views"].append(row)

        seen = [r for r in result["views"] if "places" in r]
        need(len(seen) >= 2, f"Only {len(seen)} footpath views see the fish's water")
        if RHI:
            # #2967: a fish deep in the swim column is harder to see than one near the surface, from the same eye. The fish of
            # the best seen view is held (its loop controller paused) at shares of the column under its water line; each
            # picture is compared with the same view without it (summed channel difference). The web's riverfish.js keeps
            # 1 - (1 - deepOpacity) * smoothstep(clearDepth, 1, deep) of the opacity; Unreal also loses light along the
            # slanted path through the water (#2952), so its curve must fall at least as fast (with a little slack).
            fade = spec["depthFade"]
            best = max((r for r in seen if r.get("fishPixels")), key=lambda r: r["fishPixels"])
            i = best["places"][0]["fish"]
            fish, loop = one(world, f"river-fish:{i}"), one(world, f"river-fish-loop:{i}")
            here = u.Vector(*best["places"][0]["cm"])
            water = here.z + best["places"][0]["underWaterCm"]
            eye = u.Vector(*best["eyeCm"])
            yield from stand(world, pawn, eye, here)
            set_hour(world, best["hour"])
            yield from seconds(world, .3)
            loop.set_actor_tick_enabled(False)
            # paused: the wind in the leaves' shadows, the water and the other fish stand still between the pictures
            u.GameplayStatics.set_game_paused(world, True)
            body = fish.static_mesh_component
            curve = []
            others = [one(world, f"river-fish:{p['fish']}") for p in best["places"][1:]]
            for f in others:
                f.set_actor_hidden_in_game(True)
            try:
                fish.set_actor_hidden_in_game(True)
                _, bare = yield from capture(world, eye, here, "depth-without-fish")
                fish.set_actor_hidden_in_game(False)
                for share in (0.1, 0.5, 0.95):
                    at = u.Vector(here.x, here.y, water - share * fade["columnCm"])
                    fish.set_actor_location(at, False, True)
                    body.set_custom_primitive_data_float(0, water)
                    for _ in range(3):
                        yield
                    _, shown = yield from capture(world, eye, here, f"depth-{round(share * 100)}")
                    diff = sum(abs(a[c] - b[c]) for a, b in zip(shown, bare) for c in range(3))
                    x = min(1, max(0, (share - fade["clearDepth"]) / (1 - fade["clearDepth"])))
                    web = 1 - (1 - fade["deepOpacity"]) * x * x * (3 - 2 * x)
                    curve.append({"share": share, "zCm": round(at.z, 1), "difference": diff, "webOpacity": round(web, 4)})
            finally:
                u.GameplayStatics.set_game_paused(world, False)
                loop.set_actor_tick_enabled(True)
                for f in others:
                    f.set_actor_hidden_in_game(False)
            top = max(curve[0]["difference"], 1)
            for c in curve:
                c["relative"] = round(c["difference"] / top, 4)
                c["webRelative"] = round(c["webOpacity"] / curve[0]["webOpacity"], 4)
            u.log("LUNDEN_RIVER_FISH_DEPTH " + json.dumps(curve))
            result["depth"] = {"view": best["view"], "fish": i, "species": best["places"][0]["species"], "curve": curve}
            need(curve[0]["difference"] > 0, "#2967: the shallow fish does not show")
            need(curve[0]["difference"] > curve[1]["difference"] > curve[2]["difference"],
                 f"#2967: the fish does not fade with depth: {[c['difference'] for c in curve]}")
            need(curve[2]["relative"] <= curve[2]["webRelative"] + 0.05,
                 f"#2967: the fish at the bed keeps {curve[2]['relative']:.3f} of the shallow fish's contrast (web {curve[2]['webRelative']:.3f})")
        first = next(i for i, r in enumerate(result["views"]) if "places" in r)
        # a ring of the loop alive near the first view that sees the water
        v = spec["views"][first]
        eye = u.Vector(*result["views"][first]["eyeCm"])
        near = [r for r in spec["rings"] if math.hypot(r["cm"][0] - eye.x, r["cm"][1] - eye.y) < spec["drawDistanceCm"] - 500 and 30 < r["born"] < length - 30]
        need(near, "No ring of the loop near the first view")
        ring = near[0]
        yield from stand(world, pawn, eye)
        set_hour(world, hour_of(ring["born"] + ring["life"] * .3, length))
        yield from seconds(world, .3)
        shown = rings.get_editor_property("Shown")
        pool = rings.get_editor_property("Pool")
        u.log("LUNDEN_RIVER_FISH_RINGS " + json.dumps({"ring": ring, "clock": rings.get_editor_property("Clock"), "key": rings.get_editor_property("Key"),
              "slot": rings.get_editor_property("Slot"), "shown": shown, "pool": len(pool), "valid": sum(1 for c in pool if c),
              "keyTime": rings.get_editor_property("Times")[rings.get_editor_property("Key")], "eye": [eye.x, eye.y, eye.z],
              "camera": list(u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_location().to_tuple())}))
        need(shown >= 1, f"The ring at loop {ring['born']:.1f} s does not show ({shown})")
        result["ring"] = {"born": ring["born"], "take": ring["take"], "shown": shown}

        # a player who joins later: PIE again at the first view's hour sees the same places
        LEVELS.editor_request_end_play()
        yield from await_value(lambda: not EDITOR.get_game_world(), 30, "PIE did not stop")
        world, pawn = yield from start()
        v = spec["views"][first]
        yield from await_value(lambda: one(world, f"river-fish:{v['fish'][0]}"), 30, "The fish did not stream after the rejoin")
        IGNORE[:] = [one(world, f"river-fish:{row['id']}") for row in spec["fish"]] + [pawn]
        yield from stand(world, pawn, u.Vector(*result["views"][first]["eyeCm"]))
        set_hour(world, hour_of(v["clock"], length))
        yield from seconds(world, .3)
        joined = places(world, v["fish"], v["clock"], "rejoin")
        moved = max((u.Vector(*a["cm"]) - u.Vector(*b["cm"])).length() for a, b in zip(result["views"][first]["places"], joined))
        need(moved < 4, f"A player who joins later sees the fish {moved:.1f} cm elsewhere")
        result["joins"].append({"hour": round(hour_of(v["clock"], length), 5), "movedCm": round(moved, 2)})
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_FISH_PIE_OK " + json.dumps({k: result[k] for k in ("loopSeconds", "ring", "joins")}))
    finally:
        LEVELS.editor_request_end_play()
        settings.set_overall_scalability_level(level_before)
        settings.apply_non_resolution_settings()
        yield from save_isolation.restore_after_play(original, EDITOR)
