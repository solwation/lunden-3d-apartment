"""Stock L1007 flashlight and light captures in hidden D3D12 PIE.

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_flashlight.
"""

import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Flashlight2356"
OUT.mkdir(parents=True, exist_ok=True)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
LAMP = MEASURE["flashlight"]
HAND = u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C")
u.AutomationScheduler.set_latent_command_timeout(240)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "profile": LAMP, "checks": []}
    deadline = time.monotonic() + 210
    isolation = save_isolation.isolate()
    session = {}

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("The flashlight PIE test timed out")
        yield

    def settle(seconds):
        now = lambda: u.GameplayStatics.get_time_seconds(session["game"])
        until, frames = now() + seconds, 0
        while now() < until or frames < 3:  # #3009: a slow frame is longer than the wait, and a key acts on the second frame
            yield from frame()
            frames += 1

    def actor(tag):
        found, = u.GameplayStatics.get_all_actors_with_tag(session["game"], tag)
        return found

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            hand = pawn.get_component_by_class(HAND) if pawn else None
            if hand and hand.get_editor_property("HomeReady") and hand.get_editor_property("InventoryHud"):
                break
            yield from frame()
        pc = pawn.get_controller()
        session.update(game=game, pawn=pawn, hand=hand, pc=pc, camera=pc.player_camera_manager)
        sky = actor("lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 23.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        yield from settle(1.0)

    def press(key):
        game, pc = session["game"], session["pc"]
        for _ in range(3):  # now and then the console's key never reaches the controller: press E again if it counted no use
            uses = pc.get_editor_property("HandUses")
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
            yield from frame()
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
            yield from settle(0.35)
            if key != "E" or pc.get_editor_property("HandUses") != uses:
                return
            u.log_warning("LUNDEN_FLASHLIGHT the E press was lost")

    def aim(target):
        eye = session["camera"].get_camera_location()
        session["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from settle(0.2)

    def sight():
        hand = session["hand"]
        hand.call_method("Look")
        return hand.get_editor_property("HitActor")

    def snapshot():
        hand = session["hand"]
        beam = actor("flashlight:l1007")
        light = beam.get_component_by_class(u.SpotLightComponent)
        lens = beam.get_editor_property("Lens")
        slot = beam.get_editor_property("LensSlot")
        return {"held": hand.get_editor_property("Held") == hand.get_editor_property("FlashlightIndex"),
                "switch": hand.get_editor_property("FlashlightOn"), "emitting": beam.get_editor_property("Emitting"),
                "visible": light.is_visible(), "litLens": lens.get_material(slot) == beam.get_editor_property("LitMaterial")}

    def capture(name, show_ui=False):
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        game, pc = session["game"], session["pc"]
        if show_ui:
            directory = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
            previous = set(directory.rglob("*.png"))
            u.SystemLibrary.execute_console_command(game, "shot showui", pc)
            while not (added := set(directory.rglob("*.png")) - previous):
                yield from frame()
            yield from settle(0.25)
            shutil.copyfile(max(added, key=lambda path: path.stat().st_mtime), target)
            expected = None
        else:
            expected = viewport_capture.request(game, target, pc)
            while not target.exists():
                yield from frame()
            yield from settle(0.15)
        viewport_capture.verify(target, expected)

    def check_beam(name, held, switch, emitted):
        actual = snapshot()
        expected = {"held": held, "switch": switch, "emitting": emitted, "visible": emitted, "litLens": emitted}
        check(name, actual == expected, **actual)

    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        yield from play()
        pawn, hand = session["pawn"], session["hand"]
        box = actor("carry:" + LAMP["id"])
        lamp = box.get_attach_parent_actor()
        home = lamp.get_actor_location()
        power = MEASURE["power"]
        centre = u.Vector(*power["pick"]["centre"]["unreal"])
        approach = centre + u.Vector(*power["normal"]) * 95
        approach.z = pawn.capsule_component.get_scaled_capsule_half_height() + 4
        pawn.set_actor_location(approach, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.55)
        yield from aim(centre)
        cabinet = actor("interact:" + power["cabinet"])
        check("cabinet starts shut", not cabinet.get_editor_property("TargetOpen"))
        yield from press("E")
        yield from settle(0.35)
        check("stock E opens the actual hall electrical cabinet", cabinet.get_editor_property("TargetOpen"))
        yield from aim(box.get_actor_location())
        hit = sight()
        check("stock Hand trace reaches the real flashlight grab box", hit == box,
              actual=hit.get_name() if hit else None, home=home.to_tuple(), eye=session["camera"].get_camera_location().to_tuple())
        yield from press("E")
        check_beam("E takes the flashlight and lights the lens and beam", True, True, True)
        check("flashlight icon uses the cooked texture", hand.get_editor_property("ItemIconTextures")
              [hand.get_editor_property("Held") + 1].get_name() == "T_Inventory_1f526")
        yield from capture("held-in-hall", show_ui=True)

        # Establish comparable lit/unlit pixels on the hall as the camera stays at the same spot.
        yield from aim(u.Vector(250, 169, 147))
        camera = session["camera"]
        beam = actor("flashlight:l1007")
        light = beam.get_component_by_class(u.SpotLightComponent)
        eye = camera.get_camera_location()
        forward = u.MathLibrary.get_forward_vector(camera.get_camera_rotation())
        start = eye + forward * LAMP["forwardCm"] - u.Vector(0, 0, LAMP["downCm"])
        aim_at = eye + forward * LAMP["aimCm"]
        vector = u.MathLibrary.get_forward_vector(beam.get_actor_rotation())
        expected = u.MathLibrary.get_forward_vector(u.MathLibrary.find_look_at_rotation(start, aim_at))
        check("real spotlight follows the web camera ray and cm offsets", (beam.get_actor_location() - start).length() < 1
              and (vector - expected).length() < 0.01, origin=beam.get_actor_location().to_tuple(), direction=vector.to_tuple())
        check("actual spotlight recreates source cone, colour, range and intensity",
              abs(light.get_editor_property("attenuation_radius") - LAMP["rangeCm"]) < 0.01
              and abs(light.get_editor_property("inner_cone_angle") - LAMP["innerDeg"]) < 0.01
              and abs(light.get_editor_property("outer_cone_angle") - LAMP["outerDeg"]) < 0.01
              and abs(light.get_editor_property("intensity") - LAMP["intensityCd"]) < 0.01
              and light.get_editor_property("intensity_units") == u.LightUnits.CANDELAS
              and not light.get_editor_property("cast_shadows"))
        yield from capture("beam-on")
        game, pc = session["game"], session["pc"]
        u.SystemLibrary.execute_console_command(game, "Input.+key LeftMouseButton 1", pc)
        yield from settle(0.1)
        first_click = hand.get_editor_property("LastFlashlightClick")
        check_beam("the initial left mouse down turns off the beam immediately", True, False, False)
        yield from settle(0.35)
        check("a held press past the source cooldown does not update the click time",
              first_click > 0 and hand.get_editor_property("LastFlashlightClick") == first_click)
        u.SystemLibrary.execute_console_command(game, "Input.-key LeftMouseButton", pc)
        yield from settle(0.35)
        check_beam("one held left mouse press toggles off once and leaves the lamp in hand", True, False, False)
        yield from capture("beam-off")

        first, second = MEASURE["carry"]["keys"][:2]
        yield from press(second)
        check_beam("off lamp stows in inactive inventory place", False, False, False)
        yield from press(first)
        check_beam("off bit survives taking the lamp out again", True, False, False)
        yield from press("LeftMouseButton")
        check_beam("the next left mouse press turns the lamp back on", True, True, True)
        yield from press(second)
        check_beam("on bit is retained but beam and lens are dark in the pocket", False, True, False)
        check("pocket hides the model and preserves the disabled pickup box", lamp.get_editor_property("hidden")
              and not box.get_actor_enable_collision())
        yield from press(first)
        check_beam("on bit and beam resume when the lamp is selected", True, True, True)

        # Aim at the real home target. Left mouse remains the lamp's own action at this valid E target.
        yield from aim(home)
        yield from press("LeftMouseButton")
        check_beam("left mouse over the original E target never puts the item back", True, False, False)
        yield from press("LeftMouseButton")
        check_beam("a new click over the same E target relights it", True, True, True)

        for point in (u.Vector(200, 145, 0), u.Vector(168, 128, 0), u.Vector(155, 110, 0)):
            yield from aim(point)
            hand.call_method("Look")
            hand.call_method("FindSpot")
            if 0 < hand.get_editor_property("SpotDistance") < hand.get_editor_property("HitDistance") + 5:
                break
        yield from press("E")
        check_beam("normal E can put the flashlight down away from the electrical cabinet", False, False, False)
        check("placement moves the actual lamp and enables its normal pickup collider",
              (lamp.get_actor_location() - home).length() > 20 and box.get_actor_enable_collision(),
              position=lamp.get_actor_location().to_tuple())
        yield from aim(box.get_actor_location())
        hit = sight()
        check("the placed lamp is reachable again through the stock trace", hit == box,
              actual=hit.get_name() if hit else None)
        yield from press("E")
        check_beam("picking up the placed lamp starts it lit again", True, True, True)

        # A stock E puts the lamp back. The open cabinet exposes the existing breaker target.
        yield from aim(home)
        yield from press("E")
        check_beam("E returns the flashlight to its normal home and switches it off", False, False, False)
        check("home pose and stock pickup collider are restored", (lamp.get_actor_location() - home).length() < 0.2
              and box.get_actor_enable_collision() and not lamp.get_editor_property("hidden"))
        breaker = actor("lunden:power")
        yield from aim(centre)
        hit = sight()
        check("open cabinet exposes the existing breaker to the hand trace", hit == breaker.get_editor_property("Pick"),
              actual=hit.get_name() if hit else None)
        before = breaker.get_editor_property("Phase")
        yield from press("LeftMouseButton")
        after = breaker.get_editor_property("Phase")
        check("ordinary left mouse still operates the existing breaker after return", before == 0 and after > before,
              before=before, after=after)

        yield from aim(box.get_actor_location())
        yield from press("E")
        check_beam("the returned item can be taken again", True, True, True)
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from frame()
        yield from play()
        check_beam("fresh local PIE restores the saved selected flashlight through the stock inventory", True, True, True)
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


u.log("LUNDEN_FLASHLIGHT_PIE_RUNNING")
