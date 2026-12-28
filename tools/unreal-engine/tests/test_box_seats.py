"""#3359: both seats on the cushion box by Hus C, its lid and the blocked HUD prompt, with real E input in PIE."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
from pie_input import press_counted
import save_isolation
import viewport_capture

OUT = PROJECT / "Saved/BoxSeats3359"
MAP = "/Game/Lunden/Maps/L_Lunden"
BOX = "furn_bow_box"
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
UI = u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(480)


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spots = [(i, s) for i, s in enumerate(data["spawn"]["rest"]["spots"]) if s["item"] == BOX]
    assert len(spots) == 2, spots
    gate = spots[0][1]["blocked"]
    assert spots[1][1]["blocked"] == gate and gate["text"] == "Stäng locket först", spots
    deadline = time.monotonic() + 450
    saved = save_isolation.isolate()

    def frame():
        if time.monotonic() >= deadline:
            raise RuntimeError("Cushion-box seat test timed out")
        yield

    try:
        assert u.EditorLoadingAndSavingUtils.load_map(MAP), MAP
        LEVELS.editor_request_begin_play()
        pawn = None
        while not pawn:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield from frame()
        pc = pawn.get_controller()
        rest = pawn.get_component_by_class(REST)
        while True:
            hud = pc.get_component_by_class(UI).get_editor_property("Hud")
            lids = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + gate["by"])
            picks = u.GameplayStatics.get_all_actors_with_tag(game, "storage-use:" + gate["by"])
            if hud and lids and picks:
                break
            yield from frame()
        lid, = lids
        pick, = picks

        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6,
                                   "Day": 15, "Hour": 14.0, "Wet": 0.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")

        def answer(method, args=()):
            value = rest.call_method(method, args)
            return value[0] if isinstance(value, tuple) else value

        def settle(seconds):
            end = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < end:
                yield from frame()

        def aim(at):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pawn.get_actor_eyes_view_point()[0], at))
            yield from settle(.25)

        def stand_at_face(spot):
            at = u.Vector(*spot["aim"]["unreal"])
            # This box faces west. Approach its vertical front on the ground, below the lid's pick volume.
            start = at - u.Vector(131, 0, 0)  # same approach as the web reference at x = -72.43 m
            hit = u.SystemLibrary.line_trace_single_by_profile(
                game, start + u.Vector(0, 0, 90), start - u.Vector(0, 0, 160), "Pawn", False, [pawn],
                u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            assert hit and hit.to_tuple()[0], ("missing ground", start)
            floor = hit.to_tuple()[5]
            pawn.set_actor_location(floor + u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height() + 2), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from settle(.5)
            yield from aim(at)

        def hits_box_wall():
            cam = pc.player_camera_manager
            eye = cam.get_camera_location()
            end = eye + u.MathLibrary.get_forward_vector(cam.get_camera_rotation()) * 220
            hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                   [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            actor = hit.to_tuple()[9] if hit and hit.to_tuple()[0] else None
            return actor and "seat-wall:" + gate["by"] in map(str, actor.tags)

        def press():
            yield from press_counted(game, pc)
            yield from settle(.9)

        def capture(name):
            if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            while not path.exists() or path.stat().st_size < 24:
                yield from frame()
            viewport_capture.verify(path, None)

        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", pc)
        yield from settle(1)
        assert not lid.get_editor_property("TargetOpen")
        for index, spot in spots:
            yield from stand_at_face(spot)
            found = answer("PickSpot")
            assert found == index, ("closed box", found, index)
            if spot["index"] == 0:
                yield from capture("unreal-closed")
            assert hits_box_wall(), ("use ray missed closed box wall", index)
            yield from press()
            assert rest.get_editor_property("Spot") == index, ("sitting", index)
            eye = pawn.get_actor_eyes_view_point()[0]
            target = u.Vector(*spot["eye"]["unreal"])
            assert (eye - target).length() < 3, ("seated eye in cm", eye, target)
            if spot["index"] == 0:
                yield from capture("unreal-seated")
            assert answer("IgnoresSeatLid", (lid,)) and not answer("IgnoresSeatLid", (pawn,))
            yield from aim(pick.get_actor_location())
            yield from press_counted(game, pc, "LeftMouseButton")
            assert rest.get_editor_property("Spot") == index and not lid.get_editor_property("TargetOpen")
            yield from press()
            assert rest.get_editor_property("Spot") == -1, "E should stand up"
            assert not answer("IgnoresSeatLid", (lid,)), "lid must regain focus when standing"
            assert not lid.get_editor_property("TargetOpen"), "lid opened under a seated player"

        yield from stand_at_face(spots[0][1])
        yield from aim(pick.get_actor_location())
        yield from press()
        assert lid.get_editor_property("TargetOpen"), "E on the lid should open it"
        for index, spot in spots:
            yield from stand_at_face(spot)
            assert hits_box_wall(), ("use ray missed open box wall", index)
            assert answer("PickBlocked") == index, ("open box", index)
            hud.call_method("UpdateUsePrompt", (.1,))
            label = str(hud.get_editor_property("UsePromptLabel").get_content().get_text())
            assert hud.get_editor_property("UsePromptVisible") and label == gate["text"], ("HUD", label)
            yield from press()
            assert rest.get_editor_property("Spot") == -1 and lid.get_editor_property("TargetOpen")
            if spot["index"] == 0:
                yield from capture("unreal-open")
        yield from aim(pick.get_actor_location())
        yield from press()
        assert not lid.get_editor_property("TargetOpen")
        yield from stand_at_face(spots[0][1])
        yield from press()
        assert rest.get_editor_property("Spot") == spots[0][0], "seats must unlock after closing"
        u.log("LUNDEN_BOX_SEATS_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
