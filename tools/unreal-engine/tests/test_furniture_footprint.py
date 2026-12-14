"""#3121: a moved piece is checked where it would stand, with its own footprint (furniture_layout.py base_box).

With the game's own BeginPiece and FloorSpot, in Play In Editor on L_Lunden: the wardrobe plant is accepted on open living
room floor in all eight turns and refused when its pot or leaves would cross the outer wall; the home place of the plant
and the TV bench is free. Copy to Content/Python and run run-tests.ps1 -Filter Editor.Python.Lunden.test_furniture_footprint.
Logs LUNDEN_FURNITURE_FOOTPRINT_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 160
    report = {}

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("The furniture footprint test timed out")
        yield

    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        LEVELS.editor_request_begin_play()
        pawn = None
        while not pawn:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield from frame()
        pc, move = pawn.get_controller(), pawn.character_movement
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def settle(seconds):
            until = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < until:
                yield from frame()

        def aim(stand, x, y):
            pawn.set_actor_location(u.Vector(*stand, half + 3), False, True)
            move.stop_movement_immediately()
            yield from settle(0.5)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pawn.get_actor_eyes_view_point()[0], u.Vector(x, y, 0)))
            yield from settle(0.3)

        yield from settle(1)
        pieces = {str(a.get_editor_property("PieceName")): a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor)
                  if a.get_class().get_name().startswith("BP_LundenFurnitureLayout")}
        for name, piece in pieces.items():
            size = piece.get_editor_property("Footprint")
            assert max(size.x, size.y) > 10, (name, "no footprint of its own", size.to_tuple())
        for name in ("garderobsblomman", "TV-bänken"):
            piece = pieces[name]
            model = piece.get_editor_property("FurnitureActor")
            rot = model.get_actor_rotation()
            at = model.get_actor_location() + u.MathLibrary.greater_greater_vector_rotator(piece.get_editor_property("FootprintOffset"), rot)
            ignored = [pawn, *(p for other in pieces.values() for p in other.get_editor_property("FurnitureParts"))]
            hit = u.SystemLibrary.box_trace_single(game, at, at + u.Vector(0, 0, .2), piece.get_editor_property("Footprint"), rot,
                                                   u.TraceTypeQuery.ECC_VISIBILITY, False, ignored, u.DrawDebugTrace.NONE, True)
            hit = (hit[-1] if hit[0] else None) if isinstance(hit, tuple) else hit
            values = hit.to_tuple() if hit else None
            assert not values or not values[0], (name, "its home place is taken", values[9] and [str(t) for t in values[9].tags])
        plant = pieces["garderobsblomman"]

        def spots(where, stand, x, y, want):
            yield from aim(stand, x, y)
            got = []
            for _ in range(8):  # (45 degrees each: after eight it stands as before)
                got.append(bool(plant.call_method("FloorSpot")))
                plant.call_method("RotatePreview")
            report[where] = got
            assert got == want, (where, got, want)

        plant.call_method("BeginPiece")
        yield from settle(0.3)
        assert plant.get_editor_property("Previewing"), "BeginPiece did not start a preview"
        yield from spots("open floor", (250, 950), 140, 1010, [True] * 8)
        yield from spots("open floor nearer the window", (300, 980), 200, 1060, [True] * 8)
        # 15 cm from the west wall's face (x 20): the 35-41 cm wide plant would stand through it in every turn
        yield from spots("in the west wall", (200, 1000), 35, 1000, [False] * 8)
        u.log("LUNDEN_FURNITURE_FOOTPRINT_OK " + json.dumps(report))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, EDITOR)
