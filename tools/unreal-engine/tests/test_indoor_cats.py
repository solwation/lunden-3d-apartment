"""Verify the indoor cat behind L1007's doors in the composed game world (#2655).

The player character stands on one side of a real door and the door's own interactable opens it (the use the E key
runs), so BP_LundenIndoorCat hears the change as the game does. For each scene in indoor-cats-scenes.json (shared with
the web capture, indoor-cats-web.cjs) the draws are pinned to the scene's set and spot: the cat must stand on the spot the
web's placement gave for that door and side, with the clip that goes with it, and is photographed from the player's eye.
A sleeper wakes with a stretch when the player comes within CAT_REST.wake and then sits and washes; a cat left alone walks
off (on furniture it turns away where it is) and is gone. Unpinned, the rest plan follows the sky (evening: the bed,
overcast day: a radiator, sun: the month and hour's sun patch, no rest: the floor) and a reopened door moves or loses it.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import player_view  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
import cat_fur_check  # noqa: E402

SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/IndoorCats2655"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(900)
WALK, LOOK, WASH, SLEEP = range(4)


def xyz(p):
    return [round(p.x, 2), round(p.y, 2), round(p.z, 2)]


@u.AutomationScheduler.add_latent_command
def indoor_cats():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["indoorCats"]
    scenes = json.loads((TESTS / "indoor-cats-scenes.json").read_text(encoding="utf-8"))
    doors = {d["id"]: (i, d) for i, d in enumerate(spec["doors"])}
    result = {"engine": u.SystemLibrary.get_engine_version(), "models": len(spec["cats"]), "doors": len(spec["doors"]),
              "spots": len(spec["spots"]["cm"]), "scenes": {}}
    start_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not start_world:
        raise RuntimeError("The composed world is required")
    authored_sky, = u.GameplayStatics.get_all_actors_of_class(start_world, u.load_class(None, SKY))
    authored_sky.set_editor_properties({"UseClock": False, "Hour": 12.0, "Month": 7, "Day": 15, "TimeScale": 0.0,
                                       "Rain": 0.0, "Snow": 0.0, "Wet": 0.0, "WeatherOvercast": 0.0})
    saved = save_isolation.isolate()
    until = time.monotonic() + 780

    def wait():
        if time.monotonic() > until:
            raise RuntimeError("Timed out in the indoor cat game test")
        yield

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat"):
                break
            yield from wait()
        sky, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        control = pawn.get_controller()
        cat, = u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat")
        figures = cat.get_editor_property("FigureActors")
        if len(figures) != len(spec["cats"]) or len(cat.get_editor_property("AllClips")) != len(spec["cats"]) * len(spec["clipNames"]):
            raise RuntimeError("Every breed and coat needs its model and clips")
        for f, row in zip(figures, spec["cats"], strict=True):
            mesh = f.skeletal_mesh_component
            if not all(mesh.get_material(i).get_base_material().get_name() == "M_OutdoorCatCoat" for i in range(mesh.get_num_materials())):
                raise RuntimeError(f"{row['name']}'s mesh must draw the exported coat colours")
            result.setdefault("fur", {})[row["name"]] = cat_fur_check.check(mesh, row["fur"], row["name"])  # #2921
            if not f.actor_has_tag("cat-coat:" + row["coat"]):
                raise RuntimeError(f"{row['name']} must keep its breed and coat")

        def game_time():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = game_time() + seconds
            while game_time() < end:
                yield from wait()

        def get(name):
            return cat.get_editor_property(name)

        def door_actor(door_id):
            found = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + door_id)
            if len(found) != 1:
                raise RuntimeError(f"Expected one interactable for {door_id}, found {len(found)}")
            return found[0]

        def stand(at, look_at=None):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(at.x, at.y, at.z + half + 5), False, True)
            pawn.character_movement.stop_movement_immediately()
            if look_at is not None:
                camera = control.player_camera_manager
                control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), look_at))

        def door_side(door_id, side, cm=90):
            _, d = doors[door_id]
            c, n = d["centreCm"], d["normal"]
            sign = 1 if side == 0 else -1
            return u.Vector(c[0] + n[0] * cm * sign, c[1] + n[1] * cm * sign, c[2])

        def open_from(door_id, side, **force):
            """Close the door, stand on `side`, then open it with its own interactable (as E does)."""
            leaf = door_actor(door_id)
            leaf.call_method("CloseDoor")
            yield from frames(0.2)
            stand(door_side(door_id, side))
            yield from frames(0.3)
            cat.set_editor_properties({"ForceRoll": force.get("roll", -1.0), "ForceSet": force.get("set", -1),
                                       "ForceSpot": force.get("spot", -1), "ForceFigure": force.get("figure", -1)})
            leaf.call_method("OpenDoor")
            yield from frames(0.4)

        def set_sky(hour, month, overcast=0.0):
            sky.set_editor_properties({"Hour": hour, "Month": month, "Day": 15, "Rain": 0.0, "Snow": 0.0, "WeatherOvercast": overcast})

        def reset():
            if get("Visible"):
                cat.call_method("HideCat")
            cat.set_editor_properties({"ForceRoll": -1.0, "ForceSet": -1, "ForceSpot": -1, "ForceFigure": -1})

        def figure():
            return figures[get("Figure")]

        def photograph(name, target):
            camera = control.player_camera_manager
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
            yield from frames(0.4)
            if not RHI:
                return None
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            expected_shot = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait()
            view = camera.get_camera_rotation()
            size = viewport_capture.verify(path, expected_shot)
            return {"size": size, "eyeCm": xyz(camera.get_camera_location()), "yaw": view.yaw, "pitch": view.pitch,
                    "horizontalFov": player_view.horizontal_fov(camera, *size[:2])}

        sets = spec["sets"]
        for scene in scenes["scenes"]:
            reset()
            set_sky(scene["hour"], scene["month"])
            index, _ = doors[scene["door"]]
            base = (index * 2 + scene["side"]) * sets + scene["set"]
            count = spec["setCount"][base]
            if count <= scene["spot"]:
                raise RuntimeError(f"{scene['label']}: the set has {count} spots")
            spot = spec["setSpots"][spec["setStart"][base] + scene["spot"]]
            yield from open_from(scene["door"], scene["side"], roll=0.0, set=scene["set"], spot=scene["spot"], figure=scene["figure"])
            want = spec["spots"]["cm"][spot]
            if not get("Visible") or get("LastSpot") != spot or get("Figure") != scene["figure"]:
                raise RuntimeError(f"{scene['label']}: visible {get('Visible')} spot {get('LastSpot')} (want {spot}) figure {get('Figure')}")
            got = figure().get_actor_location()
            miss = max(abs(a - b) for a, b in zip(xyz(got), want, strict=True))
            yaw_miss = abs((figure().get_actor_rotation().yaw - spec["spots"]["yaw"][spot] + 540) % 360 - 180)
            sleep = spec["spots"]["sleep"][spot]
            clip = get("Clip")
            if miss > 1 or yaw_miss > 1 or figure().get_editor_property("hidden") or clip != (SLEEP if sleep else WASH):
                raise RuntimeError(f"{scene['label']}: at {xyz(got)} (want {want}), yaw off {yaw_miss}, clip {clip}, sleep {sleep}")
            row = {"door": scene["door"], "side": scene["side"], "set": scene["set"], "spot": spot, "cat": spec["cats"][scene["figure"]]["name"],
                   "atCm": xyz(got), "missCm": round(miss, 2), "on": spec["spots"]["on"][spot], "sleep": sleep,
                   "clip": spec["clipNames"][clip], "name": get("CatName")}
            stand(door_side(scene["door"], scene["side"], scenes["eyeFromDoorCm"]))  # in the doorway: the web's spot is seen from there
            yield from frames(0.3)
            shot = yield from photograph(scene["file"], got + u.Vector(0, 0, 12))
            if shot:
                row["shot"] = shot
            if scene.get("wake"):
                wakes = get("Wakes")
                door_at = door_side(scene["door"], scene["side"])
                towards = u.Vector(door_at.x - got.x, door_at.y - got.y, 0)
                gap = max(towards.length(), 1.0)
                near_cm = min(100.0, gap)  # within CAT_REST.wake (1.5 m), on the line back to the doorway
                stand(u.Vector(got.x + towards.x / gap * near_cm, got.y + towards.y / gap * near_cm, door_at.z))
                yield from frames(0.3)
                if get("Wakes") != wakes + 1 or get("Clip") != LOOK or not get("Waking"):
                    raise RuntimeError(f"{scene['label']}: the sleeper must wake with a stretch when the player comes near")
                yield from frames(spec["rest"]["stretchSeconds"] + 0.4)
                if get("Rest") != 0 or get("Clip") != WASH:
                    raise RuntimeError(f"{scene['label']}: after the stretch it must sit and wash (rest {get('Rest')}, clip {get('Clip')})")
                row["woke"] = True
            if scene.get("leave"):
                stand(door_side(scene["door"], scene["side"]))
                yield from frames(0.2)
                before = figure().get_actor_location()
                cat.set_editor_property("Ignored", spec["ignoredSeconds"])
                yield from frames(0.2)
                if not get("Leaving"):
                    raise RuntimeError(f"{scene['label']}: left alone it must walk off")
                leave_d = get("LeaveD")
                lv = spec["leave"]
                limit = max(0.5, leave_d / lv["speedCm"] + 0.5 + lv["riseSeconds"] - lv["fadeSeconds"]) + lv["fadeSeconds"] + 1.0
                end = game_time() + limit
                walked = 0.0
                while game_time() < end and get("Visible"):
                    walked = max(walked, (figure().get_actor_location() - before).length())
                    yield from frames(0.1)
                if get("Visible") or not figure().get_editor_property("hidden"):
                    raise RuntimeError(f"{scene['label']}: it must be gone after walking off (leave {leave_d} cm)")
                if row["on"] == 0 and (leave_d <= 0 or walked < min(leave_d, 30) * 0.8):
                    raise RuntimeError(f"{scene['label']}: on the floor it must walk away ({walked} of {leave_d} cm)")
                row["leave"] = {"plannedCm": round(leave_d, 1), "walkedCm": round(walked, 1)}
            result["scenes"][scene["file"]] = row

        # the rest plan, unpinned: the sky decides the set (src/catrest.js restPlan), no rest gives the floor
        plan = []
        for case in scenes["plan"]:
            reset()
            set_sky(case["hour"], case["month"], case.get("overcast", 0.0))
            cat.set_editor_properties({"RestChance": case["restChance"], "FurnitureChance": 0.0})
            yield from frames(0.3)
            yield from open_from(case["door"], case["side"], roll=0.0)
            got = get("LastSet")
            plan.append({**case, "got": got, "sunY": round(sky.get_editor_property("SunDirection").z, 4)})
            if got != case["want"] or not get("Visible"):
                raise RuntimeError(f"rest plan {case}: set {got}")
        cat.set_editor_properties({"RestChance": spec["chances"]["rest"], "FurnitureChance": spec["chances"]["furniture"]})
        result["plan"] = plan

        # reopening the cat's own door after closing it: it moves (a roll at or above CAT vanish) or is gone (below)
        reset()
        first = scenes["scenes"][0]
        yield from open_from(first["door"], first["side"], roll=0.0, set=0)
        encounters = get("Encounters")
        yield from open_from(first["door"], first["side"], roll=0.9, set=0)
        if not get("Visible") or get("Encounters") != encounters:
            raise RuntimeError("Reopened with a high roll, the same cat must have moved")
        vanished = get("Vanished")
        yield from open_from(first["door"], first["side"], roll=0.1, set=0)
        if get("Visible") or get("Vanished") != vanished + 1:
            raise RuntimeError("Reopened with a low roll, the cat must be gone")
        # an empty door: no cat on a roll above CHANCE_APPEAR
        yield from open_from(first["door"], first["side"], roll=0.5)
        if get("Visible"):
            raise RuntimeError("Above the appear chance no cat may turn up")
        result["reopen"] = {"moved": True, "vanished": True, "noAppearAbove": spec["chances"]["appear"]}
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_INDOOR_CATS_PIE_OK " + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "shot"}
                                                         for k, v in result["scenes"].items()}, ensure_ascii=False)
              + " plan " + json.dumps(plan))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
