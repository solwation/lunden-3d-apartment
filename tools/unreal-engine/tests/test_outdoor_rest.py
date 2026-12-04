"""#2604: test outdoor seating, the approach collision and eye heights in the composed L_Lunden map.

Copy to Content/Python and run run-tests.ps1 -Filter Editor.Python.Lunden.test_outdoor_rest.
For native PNGs, set LUNDEN_OUTDOOR_REST_SHOTS to an output directory and pass -WithRhi.
The numeric report is always saved as Saved/outdoor-rest-result.json.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
CAMPUS = "/Game/Lunden/Generated/campus/Level_campus"
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["rest"]
FOOTBALL_SPOTS = [s for s in M["spots"] if s.get("outdoor", {}).get("type") == "football-bench"]
SHOT_DIR = os.environ.get("LUNDEN_OUTDOOR_REST_SHOTS")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map(MAP):
    raise RuntimeError(f"Could not load {MAP}")
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def components(v):
    return [v.x, v.y, v.z]


def tags(actor):
    return {str(t) for t in actor.tags} if actor else set()


@u.AutomationScheduler.add_latent_command
def test_outdoor_rest():
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "cases": [], "collision": []}
    try:
        until = time.monotonic() + 60
        pawn = None
        while pawn is None:
            if time.monotonic() > until:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc = pawn.get_controller()
        movement = pawn.character_movement
        rest = pawn.get_component_by_class(REST)
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def wait(seconds):
            start = u.GameplayStatics.get_time_seconds(game)
            while u.GameplayStatics.get_time_seconds(game) - start < seconds:
                if time.monotonic() > until + 240:
                    raise RuntimeError("PIE timed out")
                yield

        def trace(start, end, complex_collision=True):
            hit = u.SystemLibrary.line_trace_single(game, start, end, u.TraceTypeQuery.ECC_VISIBILITY,
                                                    complex_collision, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            hit = hit.to_tuple() if hit else None
            return (hit[5], hit[9]) if hit and hit[0] else (None, None)

        def press_e():
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)

        def capture(name):
            if not SHOT_DIR:
                return
            target = Path(SHOT_DIR) / (name + ".png")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)
            expected = viewport_capture.request(game, target, pc)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                yield
                if target.exists() and target.stat().st_size > 32:
                    viewport_capture.verify(target, expected)
                    return
            raise RuntimeError(f"No native PIE screenshot at {target}")

        yield from wait(1)
        if SHOT_DIR:
            sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            lighting = {"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0,
                        "Rain": 0.0, "Snow": 0.0, "Wet": 0.0}
            for name, value in lighting.items():
                sky.set_editor_property(name, value)
            sky.call_method("UpdateSky")
            result["captureLighting"] = lighting
            yield from wait(0.75)
        boxes = {b["id"]: b for b in M["outdoorBlockers"]}
        for id in ("courtyard-swing-frame--1", "south-bus-wall-0", "school-wall-2"):
            box = boxes[id]
            centre = u.Vector(*box["centre"]["unreal"])
            yaw = math.radians(box["yaw"])
            depth = box["extentCm"][1] + 30
            # Cross the blocker centre at mid-height, away from the ground.
            across = u.Vector(-math.sin(yaw) * depth, math.cos(yaw) * depth, 0)
            _, actor = trace(centre - across, centre + across, False)
            hit = "source:" + id in tags(actor)
            result["collision"].append({"box": id, "hit": hit})
            if not hit:
                raise RuntimeError(f"No blocking collision at {id}: {tags(actor)}")

        examples = [("courtyard-bench", "courtyard-bench-", 1), ("courtyard-swing", "courtyard-swing-", 0),
                    ("south-bus-bench", "south-bus-bench", 1), ("school-wall-bench", "school-wall-bench", 1)]
        if FOOTBALL_SPOTS:
            if len(FOOTBALL_SPOTS) != 4:
                raise RuntimeError(f"Expected four football bench spots, got {len(FOOTBALL_SPOTS)}")
            campus_level = u.GameplayStatics.get_streaming_level(game, CAMPUS)
            if not campus_level or not campus_level.is_level_loaded() or not campus_level.is_level_visible():
                raise RuntimeError(f"{CAMPUS} did not stream to PIE")
            examples.append(("football-bench", "football-bench-", 0))
        for label, prefix, slot in examples:
            index, spot = next((i, s) for i, s in enumerate(M["spots"])
                               if s.get("outdoor", {}).get("id", "").startswith(prefix) and s["index"] == slot)
            aim = u.Vector(*spot["aim"]["unreal"])
            eye = spot["eye"]["unreal"]
            yaw = math.radians(spot["yaw"])
            approach = u.Vector(aim.x + 120 * math.cos(yaw), aim.y + 120 * math.sin(yaw), aim.z)
            floor, actor = trace(approach + u.Vector(0, 0, 80), approach - u.Vector(0, 0, 200), False)
            if floor is None or "derived:site-collision" not in tags(actor):
                raise RuntimeError(f"{label}: approach does not stand on the site floor: {tags(actor)}")
            pawn.set_actor_location(floor + u.Vector(0, 0, half + 5), False, True)
            movement.stop_movement_immediately()
            yield from wait(0.65)
            here = pawn.get_actor_location()
            if movement.is_falling() or abs(here.z - half - floor.z) > 5:
                raise RuntimeError(f"{label}: walking capsule did not settle on the approach floor")
            view, _ = pawn.get_actor_eyes_view_point()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(view, aim))
            yield from wait(0.2)
            count = rest.get_editor_property("Count")
            yield from capture(label + "-approach")
            yield from press_e()
            yield from wait(M["move"] + 0.4)
            view, rot = pawn.get_actor_eyes_view_point()
            sat = rest.get_editor_property("Spot")
            row = {"id": spot["outdoor"]["id"], "spot": index, "sat": sat, "webEyeM": spot["eye"]["web"],
                   "expectedEyeCm": eye, "actualEyeCm": components(view), "eyeErrorCm": math.dist(components(view), eye),
                   "yawErrorDeg": abs((rot.yaw - spot["startYaw"] + 180) % 360 - 180),
                   "pitchErrorDeg": abs(rot.pitch - spot["startPitch"])}
            result["cases"].append(row)
            if (sat != index or rest.get_editor_property("Count") != count + 1 or row["eyeErrorCm"] > 1
                    or row["yawErrorDeg"] > 0.5 or row["pitchErrorDeg"] > 0.5):
                raise RuntimeError(f"{label}: E did not reach the web seat pose: {row}")
            yield from capture(label + "-seated")
            yield from press_e()
            yield from wait(0.5)
            row["standErrorCm"] = math.dist(components(here), components(pawn.get_actor_location()))
            row["standMovement"] = str(movement.movement_mode)
            if (rest.get_editor_property("Spot") != -1 or "WALKING" not in row["standMovement"].upper()
                    or row["standErrorCm"] > 5):
                raise RuntimeError(f"{label}: E did not return to standing: {row}")
            u.log("LUNDEN_OUTDOOR_REST " + json.dumps(row))
        u.log("LUNDEN_OUTDOOR_REST_OK")
    except Exception as error:
        result["failure"] = str(error)
        raise
    finally:
        (PROJECT / "Saved/outdoor-rest-result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
