"""#2601: the flats one can visit, L1004 and L1201, in Play In Editor on L_Lunden with the player's capsule and keys.

The way in from outside is walked (START along the street to L1004; the stairwell's landing along the loftgång to L1201)
and the front door opened with E. For each flat: its front door holds the player while shut, opens with E and lets the player in; every swing and sliding
door inside is walked through by the player (shut it holds, open it lets through, the floor on both sides is the web's);
wardrobe panels open and close their partner; and the stair is climbed from the entrance floor to the upper floor.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_visits
Writes Saved/Visits2601/result.json; logs LUNDEN_VISITS_OK.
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
OUT = PROJECT / "Saved/Visits2601"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
DOORS = [d for d in M["doors"] if "visitFlatParts" in d["source"]]
HOME = next(d for d in M["doors"] if d["id"] == "door_l0_x80_z0")["hinge"]["unreal"]
# the tops of L1007's treads, foot to head, and a point on the floor before and after (src/stairs.js; x, y in cm)
TREADS = [(335, 713), (364, 713), (393, 713), (422, 713), (450, 713), (483, 710), (507, 690), (507, 648), (507, 622),
          (483, 619), (451, 618), (425, 618), (399, 618), (330, 618)]


def stairs(flat, rows):
    """The flat's stair: L1004's is ours at its slot; L1201's is ours mapped (src/world.js stairMap, config.js L1201.stair)."""
    front = next(d for d in rows if d["name"] == "ytterdörren" and d["level"] == 0 and abs(d["open"]["unrealYaw"] + 90) < 1)["hinge"]["unreal"]
    if flat == "L1004":
        return [(x + front[0] - HOME[0], y) for x, y in TREADS], front[2]
    ox, oz = front[0] - 86, 157
    return [(ox + 175 - (x - 386) * 148.4 / 163, oz + 620.5 + (y - 577) * 188.6 / 177) for x, y in TREADS], front[2]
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
eye.tags = [u.Name("test:visit-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
u.AutomationScheduler.set_latent_command_timeout(900)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def one(game, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
    if len(found) != 1:
        raise RuntimeError(f"{tag}: {len(found)} actors")
    return found[0]


def picture(game, name):
    """The player's own view to Saved/Visits2601/<name>.png (1280x720)."""
    camera = u.GameplayStatics.get_player_camera_manager(game, 0)
    actor = one(game, "test:visit-capture")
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
    settings = comp.get_editor_property("post_process_settings")
    for field, value in {"dynamic_global_illumination_method": u.DynamicGlobalIlluminationMethod.LUMEN,
                        "reflection_method": u.ReflectionMethod.LUMEN}.items():
        settings.set_editor_property("override_" + field, True)
        settings.set_editor_property(field, value)
    comp.set_editor_property("post_process_settings", settings)
    comp.set_editor_property("post_process_blend_weight", 1.0)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")
    at, rot = camera.get_camera_location(), camera.get_camera_rotation()
    return {"unreal": [round(v, 1) for v in (at.x, at.y, at.z)], "yaw": round(rot.yaw, 2), "pitch": round(rot.pitch, 2),
            "fov": round(camera.get_fov_angle(), 2)}


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "flats": {}}, []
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

        yield from seconds(1.5)
        act = {d["id"]: one(game, "interact:" + d["id"]) for d in DOORS}

        def sides(d, near):
            """Points `near` cm before and behind the shut leaf, and the floor there."""
            if d["kind"] == "swing":
                hx, hy, floor = d["hinge"]["unreal"]
                c, o = (math.radians(d[k]["unrealYaw"]) for k in ("closed", "open"))
                mid = (hx + 50 * d["width"] * math.cos(c), hy + 50 * d["width"] * math.sin(c))
                normal = (math.cos(o), math.sin(o))
            else:
                x, y, z = d["closedCentre"]["unreal"]
                mid, floor = (x, y), z - 50 * d["size"][1]
                normal = (0, 1) if d["size"][0] > d["size"][2] else (1, 0)
            return [(mid[0] + s * near * normal[0], mid[1] + s * near * normal[1]) for s in (1, -1)], mid, normal, floor

        def across(p, mid, normal):
            return (p[0] - mid[0]) * normal[0] + (p[1] - mid[1]) * normal[1]

        # the way in from outside: START along the street to L1004, the stairwell's landing along the loftgång to L1201
        loft = one(game, "interact:door_husl_l1_xm1707_z158")
        result["routes"] = {}
        for flat, start, way in (("L1004", None, [(287, -300), (-2350, -300)]), ("L1201", (-1757, 240, 640), [(-1757, 80), (-4015, 70)])):
            front = next(d for d in DOORS if f"({flat})" in d["source"] and d["name"] == "ytterdörren" and d["level"] == 0
                         and abs(d["open"]["unrealYaw"] + 90) < 1)
            if start:
                put(*start)
                loft.call_method("OpenDoor")
                yield from seconds(2)
            for x, y in way:
                yield from walk(x, y, 25)
            points, mid, normal, floor = sides(front, 100)
            yield from walk(points[0][0], points[0][1], 5)
            reached = [round(v) for v in feet()]
            look([mid[0], mid[1], floor + 110])
            yield from seconds(0.2)
            before = act[front["id"]].get_editor_property("ChangeCount")
            key("E", True)
            yield
            key("E", False)
            yield from seconds(front["seconds"] + 0.4)
            row = result["routes"][flat] = {"atDoor": reached, "eOpens": act[front["id"]].get_editor_property("ChangeCount") == before + 1}
            yield from walk(points[1][0], points[1][1], 3)
            row["insideCm"] = round(-across(feet(), mid, normal), 1)
            row["floor"] = round(feet()[2] - floor, 1)
            act[front["id"]].call_method("CloseDoor")
            yield from seconds(front["seconds"] + 0.3)
            if not row["eOpens"] or row["insideCm"] < 40 or abs(row["floor"]) > 12:
                problems.append(f"{flat} from outside: {json.dumps(row)}")

        for flat in ("L1004", "L1201"):
            rows = [d for d in DOORS if f"({flat})" in d["source"]]
            log = result["flats"][flat] = {"doors": {}, "wardrobes": {}}
            for d in rows:
                a = act[d["id"]]
                if d["kind"] == "wardrobe":
                    a.call_method("OpenDoor")
                    yield from seconds(d["seconds"] + 0.3)
                    c1 = d["openCentre"]["unreal"]
                    off = math.dist((a.get_actor_location().x, a.get_actor_location().y, a.get_actor_location().z), c1)
                    other = act.get(d["partner"]) if d["partner"] else None
                    log["wardrobes"][d["id"]] = {"openOffCm": round(off, 2), "partnerShut": other is None or not other.get_editor_property("TargetOpen")}
                    if off > 1 or not log["wardrobes"][d["id"]]["partnerShut"]:
                        problems.append(f"{d['id']}: {log['wardrobes'][d['id']]}")
                    a.call_method("CloseDoor")
                    yield from seconds(d["seconds"] + 0.2)
                    continue
                outer = d["name"] == "ytterdörren"
                points, mid, normal, floor = sides(d, 60)
                row = log["doors"][d["id"]] = {}
                for label, at in (("openSide", points[0]), ("farSide", points[1])):
                    put(at[0], at[1], floor + 2)
                    yield from seconds(0.5)
                    row[label + "Floor"] = round(feet()[2] - floor, 1)
                # from the side the leaf does not swing to: shut it holds, open it lets through
                start, goal = points[1], points[0]
                put(start[0], start[1], floor + 2)
                yield from seconds(0.3)
                yield from walk(goal[0], goal[1], 1.4)
                row["heldShut"] = across(feet(), mid, normal) < 0
                put(start[0], start[1], floor + 2)
                yield from seconds(0.3)
                if outer and d["level"] == 0:
                    look([mid[0], mid[1], floor + 110])
                    yield from seconds(0.2)
                    before = a.get_editor_property("ChangeCount")
                    key("E", True)
                    yield
                    key("E", False)
                    yield
                    row["eOpens"] = a.get_editor_property("ChangeCount") == before + 1
                    if not row["eOpens"]:
                        a.call_method("OpenDoor")
                else:
                    a.call_method("OpenDoor")
                yield from seconds(d["seconds"] + 0.4)
                yield from walk(goal[0], goal[1], 2)
                row["throughOpen"] = round(across(feet(), mid, normal), 1)
                a.call_method("CloseDoor")
                yield from seconds(d["seconds"] + 0.2)
                bad = [k for k in ("openSideFloor", "farSideFloor") if abs(row[k]) > 12]
                if bad or not row["heldShut"] or row["throughOpen"] < 20 or row.get("eOpens") is False:
                    problems.append(f"{d['id']}: {json.dumps(row)}")
            path, floor = stairs(flat, rows)
            put(*path[0], floor + 2)
            yield from seconds(0.5)
            climb = [round(feet()[2] - floor, 1)]
            for x, y in path[1:]:
                yield from walk(x, y, 2)
                climb.append(round(feet()[2] - floor, 1))
            upper = next(d for d in rows if d["level"] == 1 and d["kind"] == "swing")["hinge"]["unreal"][2] - floor
            log["climb"] = climb
            log["upperFloor"] = upper
            if abs(climb[-1] - upper) > 12:
                problems.append(f"{flat}: the stair ends {climb[-1]} cm over the entrance floor, the upper floor is at {upper}")
            picture(game, f"{flat}-stair-top")
            # the living room, looking north at the kitchen
            x, y = (path[0][0] + 55, 900) if flat == "L1004" else (path[0][0] + 180, 1057)
            put(x, y, floor + 2)
            yield from seconds(0.4)
            look([x, y - 600, floor + 130])
            yield from seconds(0.3)
            log["picture"] = picture(game, f"{flat}-living")
            u.log(f"LUNDEN_VISIT {flat} {json.dumps(log)}")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError("LUNDEN_VISITS failed: " + "; ".join(problems[:12]))
        u.log(f"LUNDEN_VISITS_OK {len(DOORS)} doors")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
