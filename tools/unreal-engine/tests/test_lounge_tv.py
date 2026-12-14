"""PIE E and wheel on the original living-room television; requires D3D12 for captures.

#2687: switching on tunes a random programme (src/screens.js Screen.tune) and the wheel steps to the next / previous of
the seven programmes (Channel), where #2354 had two."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
DEST = PROJECT / "Saved/LoungeTV2354"
DEST.mkdir(parents=True, exist_ok=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "map": MAP, "checks": []}
    deadline = time.monotonic() + 150
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The TV PIE test timed out")
            yield

    def press(key, hold=3):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(hold)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from frames(8)

    def capture(name):
        target = DEST / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc)
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)

    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
        pawn = None
        hand = None
        while not hand or not hand.get_editor_property("HomeReady"):
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((component for component in pawn.get_components_by_class(u.ActorComponent)
                             if component.get_class().get_name() == "BPC_LundenHand_C"), None)
            yield from frames(1)
        pc = pawn.get_controller()
        camera = pc.player_camera_manager
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 14.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        tv, = u.GameplayStatics.get_all_actors_with_tag(game, "tv:lounge")
        panel = tv.get_editor_property("Screen")
        slot = tv.get_editor_property("ScreenSlot")
        original = tv.get_editor_property("OffMaterial")
        aim, _ = panel.get_owner().get_actor_bounds(False)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        # The exported furniture root has yaw zero after the web furniture transform.
        # The original screen faces plan south (+Y), with a clear approach before the sofa table.
        pawn.set_actor_location(u.Vector(aim.x, aim.y + 175, half + 6), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(35)
        eye = camera.get_camera_location()
        facing = u.MathLibrary.find_look_at_rotation(eye, aim)
        pc.set_control_rotation(facing)
        yield from frames(8)
        check("standby", panel.get_material(slot) == original and not tv.get_editor_property("Powered"))
        yield from capture("standby")

        hit = u.SystemLibrary.line_trace_single(game, camera.get_camera_location(), aim - u.Vector(0, 3, 0),
                                                u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn],
                                                u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        data = hit.to_tuple() if hit else None
        check("visible screen hit", data and data[10] == panel,
              distanceCm=data[3] if data else None, actor=data[9].get_name() if data and data[9] else None)

        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield from frames(10)
        powered, assigned = tv.get_editor_property("Powered"), panel.get_material(slot)
        check("held E turns display on once", powered and assigned != original,
              powered=powered, material=assigned.get_path_name())
        yield from frames(15)
        check("holding E keeps the display on", tv.get_editor_property("Powered")
              and panel.get_material(slot) == assigned)
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from frames(8)
        first = tv.get_editor_property("Channel")
        check("switching on tunes a programme", 0 <= first < 7, channel=first)
        yield from frames(30)  # past the channel snow (0.35 s)
        yield from capture("fargvirvlar")
        # Give the first programme enough time to move visibly at the same camera.
        start = u.GameplayStatics.get_time_seconds(game)
        while u.GameplayStatics.get_time_seconds(game) < start + 1.2:
            yield from frames(1)
        yield from capture("fargvirvlar-later")

        # Open the actual stock pause menu, let it take the mouse, then return to the same camera.
        ui_class = u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")
        menu = pc.get_component_by_class(ui_class).get_editor_property("Menu")
        menu.call_method("Open", (False,))
        check("stock menu owns the mouse", u.GameplayStatics.is_game_paused(game)
              and pc.get_editor_property("show_mouse_cursor"))
        yield from press("MouseScrollUp")
        check("menu wheel leaves the TV alone", tv.get_editor_property("Channel") == first)
        menu.call_method("Close")
        yield from frames(5)

        pc.set_control_rotation(u.Rotator(pitch=facing.pitch, yaw=facing.yaw + 45, roll=0))
        yield from frames(5)
        yield from press("MouseScrollUp")
        check("wheel away from display does not tune", tv.get_editor_property("Channel") == first)
        pc.set_control_rotation(facing)
        yield from frames(5)
        yield from press("MouseScrollUp")
        check("ordinary wheel picks the next programme", tv.get_editor_property("Channel") == (first + 1) % 7)
        yield from frames(30)
        yield from capture("next-programme")
        yield from press("MouseScrollDown")
        check("ordinary wheel returns to the first programme", tv.get_editor_property("Channel") == first)
        yield from press("E")
        check("new E after release restores exact standby material", not tv.get_editor_property("Powered")
              and panel.get_material(slot) == original)
        yield from capture("standby-restored")

        # Take an existing fruit with E, then select an empty place through the stock input.
        # The wheel must go to the pocketed fruit while the lit TV is under the crosshair.
        yield from press("E")
        return_to_screen = pawn.get_actor_location()
        found = None
        for position in ((365, 1000), (445, 1050), (365, 1135)):
            if found:
                break
            pawn.set_actor_location(u.Vector(*position, half + 6), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(10)
            for tag in ("furn_fruit_6", "furn_fruit_5", "furn_fruit_1", "furn_fruit_3"):
                fruit_box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + tag)
                fruit_aim = u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), fruit_box.get_actor_location())
                pc.set_control_rotation(fruit_aim)
                yield from frames(6)
                hand.call_method("Look")
                if hand.get_editor_property("HitActor") == fruit_box:
                    found = tag
                    break
        check("reachable stock fruit", bool(found))
        active = hand.get_editor_property("ActiveSlot")
        yield from press("E", hold=1)  # #3015: a held console key is a new press every frame; on slow frames the next E put it back
        check("ordinary E picks up the stock item", hand.get_editor_property("Held") >= 0)
        yield from press("F2")
        check("stock empty slot leaves the item pocketed", hand.get_editor_property("Held") < 0
              and hand.get_editor_property("ActiveSlot") != active)
        pawn.set_actor_location(return_to_screen, False, True)
        pawn.character_movement.stop_movement_immediately()
        pc.set_control_rotation(facing)
        yield from frames(10)
        before = tv.get_editor_property("Channel")
        yield from press("MouseScrollDown")
        check("inventory receives wheel without tuning", hand.get_editor_property("ActiveSlot") == active
              and hand.get_editor_property("Held") >= 0 and tv.get_editor_property("Channel") == before
              and tv.get_editor_property("Powered"))
        u.log("LUNDEN_LOUNGE_TV_PIE_OK")
    finally:
        (DEST / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
