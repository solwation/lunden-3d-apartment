"""#2880: L1007's own swing and sliding doors hold the player while shut, from both sides, in Play In Editor on L_Lunden.

Each door is walked at with W while shut as built, after it has been opened and shut again (the patio door with E), and
while open (the positive control: something other than the door may stand in the way, then the side is not judged).
test_visits.py does the same for L1004 and L1201.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_home_doors
Writes Saved/Doors2880/result.json; logs LUNDEN_HOME_DOORS_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402  #2311: start without the player's save file

MAP = "/Game/Lunden/Maps/L_Lunden"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
OUT = PROJECT / "Saved/Doors2880"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
DOORS = [d for d in M["doors"] if d["zone"] == "l1007" and d["kind"] in ("swing", "sliding")]
PATIO = "door_l0_x95_z1270"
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
u.AutomationScheduler.set_latent_command_timeout(900)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def one(game, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
    if len(found) != 1:
        raise RuntimeError(f"{tag}: {len(found)} actors")
    return found[0]


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "doors": {}}, []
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
                    raise RuntimeError("Door test timed out")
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

        def tap(target):
            look(target)
            yield from seconds(0.2)
            key("E", True)
            yield
            key("E", False)

        def attempt(start, goal, mid, normal, floor, limit):
            """Walk from start towards goal; how far past the leaf the player came (cm; negative: still before it)."""
            put(start[0], start[1], floor + 2)
            yield from seconds(0.4)
            side = across(feet(), mid, normal)
            yield from walk(goal[0], goal[1], limit)
            end = across(feet(), mid, normal)
            return round(-end if side > 0 else end, 1)

        def collider(a, d):
            kid, = [k for k in a.get_attached_actors() if k.actor_has_tag("door-leaf:" + d["id"])]
            comp = kid.get_component_by_class(u.BoxComponent)
            p, e = comp.get_world_location(), comp.get_scaled_box_extent()
            return {"at": [round(v, 1) for v in (p.x, p.y, p.z)], "half": [round(v, 1) for v in (e.x, e.y, e.z)],
                    "enabled": str(comp.get_collision_enabled()), "actor": kid.get_actor_enable_collision(),
                    "pawn": str(comp.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN))}

        for d in DOORS:
            a = act[d["id"]]
            points, mid, normal, floor = sides(d, 70)
            row = result["doors"][d["id"]] = {"name": d["name"]}
            if a.get_editor_property("TargetOpen"):
                a.call_method("CloseDoor")
                yield from seconds(d["seconds"] + 0.4)
            row["collider"] = collider(a, d)
            for label, start, goal in (("openSide", points[0], points[1]), ("farSide", points[1], points[0])):
                past = {"asBuilt": (yield from attempt(start, goal, mid, normal, floor, 1.6))}
                put(points[1][0], points[1][1], floor + 2)  # out of the way of the leaf
                yield from seconds(0.4)
                for opens in (True, False):
                    if d["id"] == PATIO:
                        before = a.get_editor_property("TargetOpen")
                        yield from tap([*collider(a, d)["at"][:2], floor + 110])  # the leaf where it is now
                        yield
                        if a.get_editor_property("TargetOpen") == before:
                            problems.append(f"{d['id']}: E did nothing")
                    else:
                        a.call_method("OpenDoor" if opens else "CloseDoor")
                    yield from seconds(d["seconds"] + 0.4)
                    past["open" if opens else "shutAgain"] = yield from attempt(start, goal, mid, normal, floor, 2)
                    put(points[1][0], points[1][1], floor + 2)
                    yield from seconds(0.4)
                row[label] = past
                for shut in ("asBuilt", "shutAgain"):
                    if past[shut] > 0:
                        problems.append(f"{d['id']} ({d['name']}) {label}: walked through {shut}, {past[shut]} cm; {json.dumps(collider(a, d))}")
                past["judged"] = past["open"] > 20
            u.log(f"LUNDEN_HOME_DOOR {d['id']} {json.dumps(row)}")
        # the issue's own steps: from the living room at a slant, E, E, then W
        a, d = act[PATIO], next(d for d in DOORS if d["id"] == PATIO)
        _, mid, normal, floor = sides(d, 70)
        steps = result["report"] = []
        put(140, 1120, floor + 2)
        pc.set_control_rotation(u.Rotator(roll=0, pitch=-14, yaw=102.7))
        yield from seconds(0.5)
        for _ in range(2):
            key("E", True)
            yield
            key("E", False)
            yield from seconds(d["seconds"] + 0.4)
            steps.append({"open": a.get_editor_property("TargetOpen"), "at": collider(a, d)["at"]})
        key("W", True)
        yield from seconds(2)
        key("W", False)
        steps.append({"past": round(across(feet(), mid, normal), 1), "feet": [round(v, 1) for v in feet()]})
        u.log("LUNDEN_HOME_DOOR_REPORT " + json.dumps(steps))
        if not steps[0]["open"] or steps[1]["open"] or steps[2]["past"] > 0:
            problems.append("#2880's steps: " + json.dumps(steps))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError("LUNDEN_HOME_DOORS failed: " + "; ".join(problems[:12]))
        if not any(row[s]["judged"] for s in ("openSide", "farSide") for row in (result["doors"][PATIO],)):
            raise RuntimeError("LUNDEN_HOME_DOORS: nothing got through the open patio door, so the shut one proves nothing")
        u.log(f"LUNDEN_HOME_DOORS_OK {len(DOORS)} doors")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
