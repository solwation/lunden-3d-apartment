"""#2927: the player stops at the web's outer wall (src/config.js WALK), before the ground without collision.

- Every 10 m along the four sides the standing capsule is swept from 3 m inside to 3 m outside, at the ground and 50 m up
  (the bicycles and scooters move the same capsule with a sweep): something stops it at the edge at the latest.
- At one free spot on each side the player walks outwards: stopped inside the edge, on the ground and unhurt.
- The edge stops neither the view ray nor the camera.

Copy to Content/Python and run run-tests.ps1 -Filter Editor.Python.Lunden.test_walk_edge. Logs LUNDEN_WALK_EDGE_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

EDGE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["vegetation"]["trunkCollision"]["walk"]
X0, X1, Y0, Y1 = (100.0 * EDGE[k] for k in ("x0", "x1", "z0", "z1"))
SIDES = {"west": (X0, None, -1, 0), "east": (X1, None, 1, 0), "north": (None, Y0, 0, -1), "south": (None, Y1, 0, 1)}
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
NONE = u.DrawDebugTrace.NONE
u.AutomationScheduler.set_latent_command_timeout(300)


def parts(hit):
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    values = hit.to_tuple() if hit else None
    return values if values and values[0] else None


def spots(side):
    """The points on a side's line, every 10 m, and the direction out."""
    x, y, dx, dy = SIDES[side]
    low, high = (Y0, Y1) if x is not None else (X0, X1)
    for i in range(int((high - low) // 1000)):
        along = low + 500 + 1000 * i
        yield (x, along, dx, dy) if x is not None else (along, y, dx, dy)


@u.AutomationScheduler.add_latent_command
def run():
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 270

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("The walk edge test timed out")
        yield

    try:
        if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
            raise RuntimeError("Could not load L_Lunden")
        LEVELS.editor_request_begin_play()
        pawn = None
        while not pawn:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield from frame()
        move = pawn.character_movement
        half, radius = pawn.capsule_component.get_scaled_capsule_half_height(), pawn.capsule_component.get_scaled_capsule_radius()

        def settle(seconds):
            until = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < until:
                yield from frame()

        def ground(x, y):
            return parts(u.SystemLibrary.line_trace_single_by_profile(
                game, u.Vector(x, y, 6000), u.Vector(x, y, -3000), "Pawn", False, [pawn], NONE, True))

        def sweep(x, y, z, dx, dy):
            return parts(u.SystemLibrary.capsule_trace_single_by_profile(
                game, u.Vector(x - 300 * dx, y - 300 * dy, z), u.Vector(x + 300 * dx, y + 300 * dy, z), radius, half,
                "Pawn", False, [pawn], NONE, True))

        yield from settle(1)
        report = {}
        for side in SIDES:
            count, leaks, free = 0, [], []
            for x, y, dx, dy in spots(side):
                floor = ground(x - 300 * dx, y - 300 * dy)
                for z in ([floor[5].z + half + 60] if floor else []) + [5000.0]:
                    hit = sweep(x, y, z, dx, dy)
                    count += 1
                    out = hit and (hit[4].x - x) * dx + (hit[4].y - y) * dy
                    if not hit or out > 0.5:
                        leaks.append((round(x), round(y), round(z), out))
                    elif z < 5000 and abs(out + radius) < 2 and floor[7].z > 0.95:
                        free.append((x, y, dx, dy, floor[5].z))
            assert not leaks, (side, len(leaks), leaks[:5])
            assert free, (side, "no free spot to walk from")
            x, y, dx, dy, z = free[len(free) // 2]
            seen = u.SystemLibrary.line_trace_single(game, u.Vector(x - 300 * dx, y - 300 * dy, 5000), u.Vector(x + 300 * dx, y + 300 * dy, 5000),
                                                     u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], NONE, True)
            assert not parts(seen), (side, "the edge stops the view ray")
            pawn.set_actor_location(u.Vector(x - 250 * dx, y - 250 * dy, z + half + 20), False, True)
            move.stop_movement_immediately()
            yield from settle(0.8)
            lives, start = pawn.get_editor_property("Lives"), pawn.get_actor_location()
            until = u.GameplayStatics.get_time_seconds(game) + 4
            while u.GameplayStatics.get_time_seconds(game) < until:
                pawn.add_movement_input(u.Vector(dx, dy, 0), 1.0, False)
                yield from frame()
            end = pawn.get_actor_location()
            out = (end.x - x) * dx + (end.y - y) * dy
            walked = (end.x - start.x) * dx + (end.y - start.y) * dy
            report[side] = {"sweeps": count, "walkedCm": round(walked), "outsideCm": round(out), "ground": move.is_moving_on_ground()}
            assert walked > 100 and -radius - 5 < out < 0, (side, report[side])
            assert move.is_moving_on_ground() and pawn.get_editor_property("Lives") == lives, (side, report[side])
        u.log("LUNDEN_WALK_EDGE_OK " + json.dumps(report))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, EDITOR)
