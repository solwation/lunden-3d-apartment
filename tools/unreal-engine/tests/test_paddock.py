"""#2346: walk through the streamed paddock with the normal Unreal pawn and keyboard.

Register in Content/Python for run-tests.ps1. Set LUNDEN_PADDOCK_SHOTS to save native
daylight viewport PNGs with -WithRhi. LUNDEN_PADDOCK_TRANSIENT=1 loads the new
sublevel into the private stage's editor world without saving the persistent map.
"""
import json
import math
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

WORLD = json.loads((PROJECT.parents[1] / "tools/unreal-engine/world-levels.json").read_text(encoding="utf-8"))
PADDOCK = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["paddock"]
PADDOCK_LEVEL = next(level["package"] for level in WORLD["levels"] if level["owner"] == "#2346")
LEVELS = ("Level_paddock", "Level_omgivning", "Level_site_collision")
TRANSIENT = os.environ.get("LUNDEN_PADDOCK_TRANSIENT") == "1"
SHOT_DIR = os.environ.get("LUNDEN_PADDOCK_SHOTS")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor_world = u.EditorLoadingAndSavingUtils.load_map(WORLD["map"])
if not editor_world:
    raise RuntimeError(f"Could not load {WORLD['map']}")
if TRANSIENT and not u.GameplayStatics.get_streaming_level(editor_world, "Level_paddock"):
    if not u.EditorLevelUtils.add_level_to_world(editor_world, PADDOCK_LEVEL, u.LevelStreamingAlwaysLoaded):
        raise RuntimeError(f"Could not stream {PADDOCK_LEVEL} in the test editor world")
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def wait(world, seconds):
    end = u.GameplayStatics.get_time_seconds(world) + seconds
    while u.GameplayStatics.get_time_seconds(world) < end:
        yield


def trace(world, start, end, pawn):
    result = u.SystemLibrary.line_trace_single(
        world, u.Vector(*start), u.Vector(*end), u.TraceTypeQuery.ECC_VISIBILITY, False,
        [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(result, tuple):
        result = result[-1] if result[0] else None
    parts = result.to_tuple() if result else None
    return (parts[9], parts[5].z) if parts and parts[0] else (None, None)


def check_blockers(world, actors, pawn):
    checks = []
    for row in PADDOCK["blockers"]:
        actor = actors[row["id"]]
        comp = actor.static_mesh_component
        response = comp.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)
        hidden = actor.get_editor_property("hidden")
        if not getattr(response, "name", str(response)).upper().endswith("BLOCK") or not hidden:
            raise RuntimeError(f"{row['id']} should be hidden and block Pawn: {response}, hidden={hidden}")
        (x0, y0), _, (x1, y1), _ = row["foot"]
        x, y = 50 * (x0 + x1), 50 * (y0 + y1)
        top = row["top"] * 100
        hit, height = trace(world, [x, y, top + 5], [x, y, top - 8], pawn)
        if hit != actor or height is None or abs(height - top) > 1:
            raise RuntimeError(f"{row['id']} did not block at expected top {top:.2f} cm: {hit}, {height}")
        checks.append(row["id"])
    return checks


def capture(world, pc, name, look_at=None):
    if not SHOT_DIR:
        return
    if look_at is not None:
        eye = pc.player_camera_manager.get_camera_location()
        point = u.Vector(*look_at)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, point))
        yield from wait(world, 0.3)
    target = Path(SHOT_DIR) / (name + ".png")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    expected = viewport_capture.request(world, target, pc)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        yield
        if target.exists() and target.stat().st_size > 32:
            viewport_capture.verify(target, expected)
            return
    raise RuntimeError(f"No native PIE screenshot at {target}")


@u.AutomationScheduler.add_latent_command
def paddock_test():
    try:
        deadline = time.monotonic() + 60
        pawn = None
        while pawn is None:
            if time.monotonic() > deadline:
                raise RuntimeError("The production character did not spawn")
            world = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(world, 0) if world else None
            yield
        pc = pawn.get_controller()
        movement = pawn.character_movement
        capsule = pawn.capsule_component
        half = capsule.get_scaled_capsule_half_height()
        radius = capsule.get_scaled_capsule_radius()
        yield from wait(world, 0.5)
        for name in LEVELS:
            level = u.GameplayStatics.get_streaming_level(world, name)
            if not level or not level.is_level_loaded() or not level.is_level_visible():
                raise RuntimeError(f"{name} must stream in PIE")

        actors = {a.get_name(): a for a in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)}
        render = actors[PADDOCK["mesh"]]
        material = render.static_mesh_component.get_material(0)
        if (render.get_actor_enable_collision()
                or material.get_editor_property("parent").get_name() != "M_LundenGltfVertexColor"):
            raise RuntimeError(f"The render mesh must use vertex colors and the explicit blockers: {material}")
        blockers = check_blockers(world, actors, pawn)

        if SHOT_DIR:
            sky, = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky")
            lighting = {"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0,
                        "Rain": 0.0, "Snow": 0.0, "Wet": 0.0}
            for name, value in lighting.items():
                sky.set_editor_property(name, value)
            sky.call_method("UpdateSky")
            yield from wait(world, 0.75)

        route = {row["name"]: row["unreal"] for row in PADDOCK["route"]}
        x, y, z = route["north path"]
        pawn.set_actor_location(u.Vector(x, y, z + half + 20), False, True)
        yield from wait(world, 0.4)
        checks = []

        def feet():
            p = pawn.get_actor_location()
            return [round(p.x, 2), round(p.y, 2), round(p.z - half, 2)]

        def face(x, y):
            p = pawn.get_actor_location()
            pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(y - p.y, x - p.x))))

        def walk(name, target, tolerance=25):
            x, y, z = target
            stop = u.GameplayStatics.get_time_seconds(world) + 10
            highest = feet()[2]
            face(x, y)
            u.SystemLibrary.execute_console_command(world, "Input.+key W 1", pc)
            try:
                while math.dist(feet()[:2], [x, y]) > tolerance:
                    p = feet()
                    highest = max(highest, p[2])
                    if p[2] < -700 or u.GameplayStatics.get_time_seconds(world) > stop:
                        raise RuntimeError(f"Ordinary walking to {name} {target} stalled or fell at {p}")
                    face(x, y)
                    yield
            finally:
                u.SystemLibrary.execute_console_command(world, "Input.-key W", pc)
            yield from wait(world, 0.15)
            p = feet()
            if math.dist(p[:2], [x, y]) > tolerance + 15 or abs(p[2] - z) > 25:
                raise RuntimeError(f"Walking checkpoint {name} expected {target}, measured {p}")
            checks.append({"name": name, "targetCm": target, "feetCm": p, "highestFeetCm": max(highest, p[2])})
            u.log(f"LUNDEN_PADDOCK_WALK {json.dumps(checks[-1])}")

        for name, target in route.items():
            # The five boxes are measured by their own traces. The running capsule can overlap adjacent short treads.
            if name in ("north path", "stile tread 1", "stile tread 2", "stile tread 4", "stile tread 5"):
                continue
            yield from walk(name, target, 12 if name == "stile tread 3" else 25)
            if name == "north ramp":
                yield from capture(world, pc, "01-bridge", route["south bridge deck"])
            if name == "south path approach":
                gate = PADDOCK["gate"]["unreal"]
                stile = route["stile tread 3"]
                focus = [(gate[0] + stile[0]) / 2, (gate[1] + stile[1]) / 2, stile[2]]
                yield from capture(world, pc, "02-gate-and-stile", focus)
            if name == "stile approach":
                yield from capture(world, pc, "03-stile-approach", route["stile tread 3"])
            if name == "inside paddock":
                yield from capture(world, pc, "04-inside-and-shelter", PADDOCK["shelter"]["unreal"])

        # Test the closed gate with the same held W input, approaching from inside the paddock.
        gx, gy, gz = PADDOCK["gate"]["unreal"]
        nx, ny = PADDOCK["gate"]["nx"], PADDOCK["gate"]["nz"]
        sx, sy = gx + 120 * nx, gy + 120 * ny
        floor, z = trace(world, [sx, sy, gz + 60], [sx, sy, gz - 100], pawn)
        if floor is None or z is None or "derived:site-collision" not in {str(tag) for tag in floor.tags}:
            raise RuntimeError(f"No walkable site ground on the inside gate approach at {(sx, sy)}: {floor}")
        yield from walk("inside approach to closed gate", [sx, sy, z])
        held_until = u.GameplayStatics.get_time_seconds(world) + 1.0
        face(gx, gy)
        u.SystemLibrary.execute_console_command(world, "Input.+key W 1", pc)
        try:
            while u.GameplayStatics.get_time_seconds(world) < held_until:
                yield
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key W", pc)
        x, y, z = feet()
        gate_gap = (x - gx) * nx + (y - gy) * ny
        if not radius - 5 <= gate_gap <= radius + 25 or movement.is_falling():
            raise RuntimeError(f"The closed gate did not stop the normal pawn: {gate_gap:.2f} cm, foot Z {z:.2f}")

        report = {"engine": u.SystemLibrary.get_engine_version(), "transientStream": TRANSIENT,
                  "levels": LEVELS, "material": material.get_path_name(), "blockers": blockers,
                  "checkpoints": checks, "capsuleRadiusCm": radius, "closedGateGapCm": gate_gap,
                  "closedGateFeetCm": [x, y, z]}
        out = Path(u.Paths.project_saved_dir()) / "paddock-result.json"
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log(f"LUNDEN_PADDOCK_OK {len(blockers)} blockers, {len(checks)} walking checkpoints, gate gap {gate_gap:.2f} cm, {out}")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
