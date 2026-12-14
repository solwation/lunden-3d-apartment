"""Use E on the L1007 sofa and bed, with a blocking test object on the bed entry.

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_rest_exit.
"""

import json
from math import atan2, cos, degrees, radians, sin
from pathlib import Path
import sys
import time
from typing import NamedTuple

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/RestExit2363"
MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
BED_CARE = u.load_class(None, "/Game/Lunden/BedCare/BPC_LundenBedCare.BPC_LundenBedCare_C")
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(180)


def aim_angle(source, destination):
    return degrees(atan2(destination.y - source.y, destination.x - source.x))


def angle_delta(a, b):
    return abs((a - b + 180) % 360 - 180)


class Contact(NamedTuple):
    initial_overlap: bool
    location: u.Vector
    impact_point: u.Vector
    impact_normal: u.Vector
    actor: u.Actor


def trace_result(hit):
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    if not hit:
        return None
    # UE HitResult.to_tuple follows GameplayStatics::BreakHitResult's output order.
    blocking, initial_overlap, _, _, location, impact_point, _, impact_normal, _, actor, *_ = hit.to_tuple()
    return Contact(initial_overlap, location, impact_point, impact_normal, actor) if blocking else None


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    results = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "cases": []}
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 150
    obstacle_actor = None

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("The rest exit test timed out")
        yield

    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        parked = u.Vector(90000, 90000, -2000)
        obstacle_actor = ACTORS.spawn_actor_from_class(u.StaticMeshActor, parked)
        obstacle_actor.tags = [u.Name("test:rest-exit-blocker")]
        mesh = obstacle_actor.static_mesh_component
        mesh.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube.Cube"))
        mesh.set_mobility(u.ComponentMobility.MOVABLE)
        mesh.set_collision_profile_name("BlockAll")
        obstacle_actor.set_actor_scale3d(u.Vector(0.36, 0.36, 0.45))
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                break
            yield from frame()
        pc = pawn.get_controller()
        move = pawn.character_movement
        rest = pawn.get_component_by_class(REST)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        radius = pawn.capsule_component.get_scaled_capsule_radius()
        blocker, = u.GameplayStatics.get_all_actors_with_tag(game, "test:rest-exit-blocker")
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6,
                                   "Day": 15, "Hour": 14.0, "Wet": 0.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")

        def settle(seconds):
            until = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < until:
                yield from frame()

        def press_e():
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield from frame()
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
            yield from settle(MEASURE["rest"]["move"] + 0.2)

        def capture(name):
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            expected = viewport_capture.request(game, path, pc)
            while not path.exists():
                yield from frame()
            yield from settle(0.2)
            viewport_capture.verify(path, expected)

        def approach(spot_index, approaches, above=30, below=30, can_turn=None):
            spot = MEASURE["rest"]["spots"][spot_index]
            aim = u.Vector(*spot["aim"]["unreal"])
            for point in approaches:
                contact = trace_result(u.SystemLibrary.line_trace_single_by_profile(
                    game, point + u.Vector(0, 0, above), point - u.Vector(0, 0, below), "Pawn", False, [pawn],
                    u.DrawDebugTrace.NONE, True))
                if not contact:
                    continue
                pawn.set_actor_location(contact.impact_point + u.Vector(0, 0, half + 3), False, True)
                move.stop_movement_immediately()
                yield from settle(0.4)
                eye, _ = pawn.get_actor_eyes_view_point()
                pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
                yield from settle(0.2)
                chosen = rest.call_method("PickSpot")
                if isinstance(chosen, tuple):
                    chosen = chosen[0]
                position = pawn.get_actor_location()
                if move.is_moving_on_ground() and chosen == spot_index and (not can_turn or can_turn(position) is not None):
                    return position
            raise RuntimeError(f"No reachable, walkable approach to spot {spot_index}")

        def expect_exit(name, expected, entry):
            actual = pawn.get_actor_location()
            assert rest.get_editor_property("Spot") == -1 and pawn.get_actor_enable_collision(), name
            assert move.is_moving_on_ground(), name
            contact = trace_result(u.SystemLibrary.capsule_trace_single_by_profile(
                game, actual + u.Vector(0, 0, 10), actual - u.Vector(0, 0, 10), radius, half, "Pawn", False,
                [pawn], u.DrawDebugTrace.NONE, True))
            assert contact and not contact.initial_overlap and contact.impact_normal.z > 0.7, name
            assert (actual - expected).length() < 5, (name, actual, expected)
            results["cases"].append({"case": name, "entryCm": entry.to_tuple(), "expectedCm": expected.to_tuple(),
                                     "actualCm": actual.to_tuple(), "floorActor": contact.actor.get_name(),
                                     "clearanceCm": actual.z - contact.location.z, "mode": str(move.movement_mode)})

        spots = MEASURE["rest"]["spots"]
        exits = MEASURE["restExit"]["rows"]
        sofa = next(row for row in exits if row["item"].startswith("furn_sofa_"))
        bed = next(row for row in exits if row["item"].startswith("furn_bed_") and spots[row["spot"]]["kind"] == "lie")
        yield from settle(1)
        for row, name in ((sofa, "sofa"), (bed, "bed"), (bed, "blocked-bed")):
            spot = spots[row["spot"]]
            eye = u.Vector(*row["eye"])
            points = [u.Vector(*candidate) for candidate in row["candidates"]]
            headings = [spot["yaw"] + offset for offset in range(-88, 89, 4)]
            bearings = [aim_angle(eye, p) for p in points]

            def heading_from(entry):
                angle = aim_angle(eye, entry)
                return next((heading for heading in headings if angle_delta(heading, angle) > 90
                             and any(angle_delta(heading, bearing) < 48 for bearing in bearings)), None)

            entry = yield from approach(row["spot"], sorted(points, key=lambda p: angle_delta(aim_angle(eye, p), spot["yaw"])),
                                        can_turn=heading_from if name == "sofa" else None)
            if name == "blocked-bed":  # #2929: the bed is rumpled since it was lain in (#2652), so the first E makes it
                care = pawn.get_component_by_class(BED_CARE)
                assert len(care.get_editor_property("Rumpled")) == 1, "The bed was not rumpled"
                yield from press_e()
                assert rest.get_editor_property("Spot") == -1, "E lay down in a rumpled bed"
                yield from settle(care.get_editor_property("Seconds") + 0.2)
                assert not list(care.get_editor_property("Rumpled")), "E did not make the bed"
            yield from press_e()
            assert rest.get_editor_property("Spot") == row["spot"], (name, rest.get_editor_property("Spot"))
            if name == "sofa":
                pc.set_control_rotation(u.Rotator(yaw=heading_from(entry)))
                yield from settle(0.2)
                yield from capture("sofa-seated")
            if name == "blocked-bed":
                blocker.set_actor_location(entry - u.Vector(0, 0, half - 23), False, True)
                yield from settle(0.2)
                hit = trace_result(u.SystemLibrary.capsule_trace_single_by_profile(
                    game, entry + u.Vector(0, 0, 12), entry - u.Vector(0, 0, 12), radius, half, "Pawn", False, [pawn],
                    u.DrawDebugTrace.NONE, True))
                assert hit and hit.actor == blocker, "Fixture obstacle did not block the normal capsule"
                yield from capture("bed-occupied-entry")
            found, location = rest.call_method("ChooseStandingLocation", (pc.get_control_rotation().yaw,))
            assert found, name
            if name == "bed":
                assert (location - entry).length() < 0.1, (name, entry, location)
            else:
                assert (location - entry).length() > 25, (name, entry, location)
                assert min(u.Vector(location.x - p.x, location.y - p.y, 0).length() for p in points) < 0.1, name
                if name == "sofa":
                    assert angle_delta(aim_angle(eye, location), pc.get_control_rotation().yaw) < 53, name
            yield from press_e()
            expect_exit(name, location, entry)
            if name != "bed":
                yield from capture(name + "-standing")

        outdoor_i, outdoor = next((i, item) for i, item in enumerate(spots)
                                  if item.get("outdoor", {}).get("id", "").startswith("courtyard-bench-") and item["index"] == 1)
        facing = radians(outdoor["yaw"])
        outdoor_approach = u.Vector(*outdoor["aim"]["unreal"]) + u.Vector(120 * cos(facing), 120 * sin(facing), 0)
        entry = yield from approach(outdoor_i, [outdoor_approach], above=80, below=200)
        yield from press_e()
        assert rest.get_editor_property("Spot") == outdoor_i, "outdoor rest"
        yield from press_e()
        expect_exit("courtyard-bench", entry, entry)
        u.log("LUNDEN_REST_EXIT_PIE_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, EDITOR)
        if obstacle_actor is not None:
            ACTORS.destroy_actor(obstacle_actor)
        (OUT / "result.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
