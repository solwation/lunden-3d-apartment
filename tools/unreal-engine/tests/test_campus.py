"""#2603: check the streamed campus, obstacle collision and the walk into Sankt Thomas in PIE."""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

WORLD = json.loads((PROJECT.parents[1] / "tools/unreal-engine/world-levels.json").read_text(encoding="utf-8"))
CAMPUS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["campus"]
LEVELS = ("Level_campus", "Level_fond", "Level_omgivning", "Level_site_collision")

editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map(WORLD["map"]):
    raise RuntimeError(f"Could not open {WORLD['map']}: run compose_world.py")
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def wait(world, seconds):
    end = u.GameplayStatics.get_time_seconds(world) + seconds
    while u.GameplayStatics.get_time_seconds(world) < end:
        yield


def check_blockers(world, actors):
    checked = []
    for row in CAMPUS["blockers"]:
        actor = actors[row["id"]]
        comp = actor.static_mesh_component
        response = comp.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)
        if not getattr(response, "name", str(response)).upper().endswith("BLOCK") or not actor.get_editor_property("hidden"):
            raise RuntimeError(f"{row['id']} should be hidden and block Pawn")
        (x0, y0), _, (x1, y1), _ = row["foot"]
        x, y = 50 * (x0 + x1), 50 * (y0 + y1)
        top = row["top"] * 100
        hit = u.SystemLibrary.line_trace_single(
            world, u.Vector(x, y, top + 50), u.Vector(x, y, top - 8),
            u.TraceTypeQuery.ECC_VISIBILITY, False, [], u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        parts = hit.to_tuple() if hit else None
        if not parts or not parts[0] or parts[9] != actor or abs(parts[5].z - top) > 1:
            raise RuntimeError(f"{row['id']} did not block at the web footprint top ({top:.2f} cm): {hit}")
        checked.append(row["id"])
    return checked


def check_materials(actors):
    football = [actor for name, actor in actors.items() if name.startswith(("mesh_football-static_", "mesh_football-net-mesh_"))]
    if len(football) != 2:
        raise RuntimeError(f"Expected two visible football meshes, got {len(football)}")
    checked = {}
    for actor in football:
        comp = actor.static_mesh_component
        material = comp.get_material(0)
        if not material or "DefaultMaterial" in material.get_name():
            raise RuntimeError(f"Missing imported material on {actor.get_name()}")
        if actor.get_name().startswith("mesh_football-static_"):
            parent = material.get_editor_property("parent")
            if not parent or parent.get_name() != "M_LundenGltfVertexColor":
                raise RuntimeError(f"Pitch, paint and fixtures lost their vertex colour: {parent}")
        checked[actor.get_name()] = material.get_path_name()
    return checked


@u.AutomationScheduler.add_latent_command
def campus_test():
    try:
        deadline = time.monotonic() + 60
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("The production character did not spawn")
            world = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(world, 0) if world else None
            yield
        pc = pawn.get_controller()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        yield from wait(world, 0.5)
        for name in LEVELS:
            level = u.GameplayStatics.get_streaming_level(world, name)
            if not level or not level.is_level_loaded() or not level.is_level_visible():
                raise RuntimeError(f"{name} must stream from the composed map")
        actors = {actor.get_name(): actor for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)}
        materials = check_materials(actors)
        blockers = check_blockers(world, actors)

        def sample(target):
            p = pawn.get_actor_location()
            feet = p.z - half
            if math.hypot(p.x - target[0], p.y - target[1]) > 50 or abs(feet - target[2]) > 20:
                raise RuntimeError(f"Schoolyard waypoint {target}: got ({p.x:.2f}, {p.y:.2f}, {feet:.2f}) cm")
            u.log(f"LUNDEN_CAMPUS_WALK target {target}, feet ({p.x:.2f}, {p.y:.2f}, {feet:.2f}) cm")
            return {"expectedCm": target, "feetCm": [round(q, 2) for q in (p.x, p.y, feet)]}

        route = [row["unreal"] for row in CAMPUS["route"]]
        x, y, z = route[0]
        pawn.set_actor_location(u.Vector(x, y, z + half + 20), False, True)
        yield from wait(world, 0.4)
        checkpoints = [sample(route[0])]
        lowest = min(point[2] for point in route)
        for x, y, z in route[1:]:
            stop = u.GameplayStatics.get_time_seconds(world) + 10
            u.SystemLibrary.execute_console_command(world, "Input.+key W 1", pc)
            try:
                while True:
                    p = pawn.get_actor_location()
                    if math.hypot(x - p.x, y - p.y) <= 25:
                        break
                    if p.z - half < lowest - 100 or u.GameplayStatics.get_time_seconds(world) > stop:
                        raise RuntimeError(f"Walking to schoolyard waypoint {(x, y, z)} stalled or fell at {p}")
                    yaw = math.degrees(math.atan2(y - p.y, x - p.x))
                    pc.set_control_rotation(u.Rotator(yaw=yaw))
                    yield
            finally:
                u.SystemLibrary.execute_console_command(world, "Input.-key W", pc)
            yield from wait(world, 0.2)
            checkpoints.append(sample([x, y, z]))
        report = {"engine": u.SystemLibrary.get_engine_version(), "levels": LEVELS,
                  "materials": materials, "blockers": blockers, "checkpoints": checkpoints}
        out = Path(u.Paths.project_saved_dir()) / "campus-result.json"
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log(f"LUNDEN_CAMPUS_OK {len(blockers)} blockers, {len(checkpoints)} walking checkpoints, {out}")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
