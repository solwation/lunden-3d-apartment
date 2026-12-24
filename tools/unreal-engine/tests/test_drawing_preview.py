"""PIE test of #2340: the preview of the sheet in the hand and the hand holding it, without the launcher.

test_drawings.py needs the launcher's bridge and a loopback Worker. The spot rules and the preview do not: this runs
its rules_phase and preview_phase on the game alone (no bridge argument, so nothing is sent). Run with -WithRhi (the
drawing mode draws into a render target). LUNDEN_DRAWING_PREVIEW_CAPTURE=<path ending .png> writes the player's view
with the preview; LUNDEN_DRAWING_HAND_CAPTURE=<path> a viewport
picture of the refusal with the sheet in the hand.
"""
import json
import os
from pathlib import Path
import shutil
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
os.environ.setdefault("LUNDEN_DRAWINGS_TEST_URL", "http://127.0.0.1:9/")  # test_drawings wants one; nothing asks it
os.environ["LUNDEN_DRAWINGS_PHASES_ONLY"] = "1"
import test_drawings as d  # noqa: E402
del os.environ["LUNDEN_DRAWINGS_PHASES_ONLY"]
import save_isolation  # noqa: E402

PAPER = PROJECT / "Saved" / "LundenDeskPaper.png"  # the desk sheet of a game without the launcher


def hand_phase(world, viewer, picture_file):
    """#2340: the drawing fills the hand as the web's HeldDrawing: not pocketable, so nothing else is taken or selected
    until it is put back on the desk (E) or taped up."""
    pawn = u.GameplayStatics.get_player_character(world, 0)
    controller = u.GameplayStatics.get_player_controller(world, 0)
    hand = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
    tasks = controller.get_component_by_class(u.load_class(None, "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"))
    yield from d.wait_for(lambda: hand.get_editor_property("HomeReady"), 30, "the hand")

    def said(text):
        return sum(1 for line in tasks.get_editor_property("Said") if str(line) == text)

    def state():
        return {"sheet": hand.get_editor_property("SheetHeld"), "held": hand.get_editor_property("Held"),
                "slot": hand.get_editor_property("ActiveSlot")}

    def answer(value):
        return bool(value[0] if isinstance(value, tuple) else value)

    def check(label, ok):
        if not ok:
            raise RuntimeError(f"{label}: {state()}")

    fruits = [a for a in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
              if any(str(tag).startswith("carry:furn_fruit_") for tag in a.tags)]

    def at_fruit():
        """Stand at the fruit bowl with a fruit under the crosshair (test_inventory.py's spots)."""
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        for x, y in ((365, 1000), (445, 1050), (365, 1135)):
            pawn.set_actor_location(u.Vector(x, y, 1.4 + half + 4), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from d.seconds(.5)
            for fruit in fruits:
                camera = u.GameplayStatics.get_player_camera_manager(world, 0)  # (d.aim_at would stand at the desk)
                controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(),
                                                                                    fruit.get_actor_location()))
                yield from d.frames()
                hand.call_method("Look")
                if hand.get_editor_property("HitActor") in fruits:
                    return
        raise RuntimeError("No fruit under the crosshair")

    def only(name):
        found, = [a for a in u.GameplayStatics.get_all_actors_of_class(world, u.Actor) if a.get_class().get_name() == name]
        return found

    billiards, santa, cat = only("BP_LundenBilliards_C"), only("BP_LundenSanta_C"), only("BP_LundenIndoorCat_C")

    def tools_answer():
        """The fixed things that hand something out: does each of them see the hand as full (main.js heldItem())?"""
        billiards.call_method("ToggleCue")
        cue = billiards.get_editor_property("HasCue")
        if cue:
            billiards.call_method("ToggleCue")  # back into the rack
        santa.call_method("Give")
        return {"cue": cue, "parcel": santa.get_editor_property("Held") >= 0, "catRefused": answer(cat.call_method("HandBusy"))}

    out = {}
    d.aim_at(world, d.DESK)
    yield from d.frames()
    check("an empty hand at the start", not state()["sheet"] and state()["held"] < 0)
    yield from d.take_sheet(viewer, "hand sheet")
    check("the hand does not know the sheet is in it", state()["sheet"])
    yield from at_fruit()
    before = state()
    check("a thing was taken with the drawing in the hand",
          answer(hand.call_method("TryTake")) and state() == before and said("Lägg ifrån dig det du håller först") == 1)
    check("another place was selected with the drawing in the hand",
          not answer(hand.call_method("SelectSlot", (1,))) and state() == before and said("Lägg ned det du håller först") == 1)
    check("the wheel changed place with the drawing in the hand",
          not answer(hand.call_method("CycleSlot", (1,))) and state() == before)
    d.aim_at(world, d.DESK)  # (stands upright on the floor again, as InputAllowed wants)
    yield from d.seconds(.5)
    out["toolsWithSheet"] = tools_answer()
    check(f"a fixed thing was taken with the drawing in the hand: {out['toolsWithSheet']}",
          out["toolsWithSheet"] == {"cue": False, "parcel": False, "catRefused": True} and state() == before)
    yield from at_fruit()
    answer(hand.call_method("SelectSlot", (1,)))  # the refusals on the badge line again, for the picture
    yield from d.frames(20)
    if picture_file:
        shots = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        old = set(shots.rglob("*.png"))
        u.SystemLibrary.execute_console_command(world, "shot showui", controller)
        added = yield from d.wait_for(lambda: set(shots.rglob("*.png")) - old, 30, "the screenshot")
        yield from d.seconds(1)
        shutil.copyfile(max(added, key=lambda path: path.stat().st_mtime), picture_file)
    out["refused"] = before
    # back on the desk: the hand is free again and takes the thing
    d.aim_at(world, d.DESK)  # (stands at the desk again; the look is computed from where the camera was)
    yield from d.seconds(.5)
    d.aim_at(world, d.DESK)
    yield from d.frames()
    d.use(viewer)
    yield from d.frames()
    check("the sheet did not leave the hand at the desk", not state()["sheet"] and not viewer.get_editor_property("Holding"))
    out["toolsFree"] = tools_answer()
    check(f"a free hand got nothing from a fixed thing: {out['toolsFree']}",
          out["toolsFree"] == {"cue": True, "parcel": True, "catRefused": False})
    # a cue in the hand, then a drawing taken at the desk: the cue goes back to the rack (holdable.js setHeld)
    billiards.call_method("ToggleCue")
    check("no cue to hold at the desk", billiards.get_editor_property("HasCue"))
    d.aim_at(world, d.DESK)
    yield from d.frames()
    yield from d.take_sheet(viewer, "cue sheet")
    yield from d.frames()
    check("the cue did not go back when the drawing was taken",
          state()["sheet"] and not billiards.get_editor_property("HasCue") and not hand.get_editor_property("CueHeld"))
    out["cueBack"] = True
    d.aim_at(world, d.DESK)
    yield from d.frames()
    d.use(viewer)
    yield from d.frames()
    check("the second sheet did not leave the hand", not state()["sheet"])
    yield from at_fruit()
    check("a free hand did not take the thing", answer(hand.call_method("TryTake")) and state()["held"] >= 0)
    out["taken"] = state()
    return out


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    source_world = u.EditorLoadingAndSavingUtils.load_map(d.MAP)
    if not source_world:
        raise RuntimeError("Compose L_Lunden first")
    viewer_class = u.load_class(None, d.VIEWER)
    capture_file = os.environ.get("LUNDEN_DRAWING_PREVIEW_CAPTURE")
    if capture_file:
        sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
        for field, value in {"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0}.items():
            sky.set_editor_property(field, value)
        camera = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        camera.tags = [u.Name("test:2340-camera")]
        camera.capture_component2d.set_editor_property("capture_every_frame", False)
        camera.capture_component2d.set_editor_property("capture_on_movement", False)
    isolated = save_isolation.isolate()
    kept = PAPER.with_suffix(".png.before-test")
    if PAPER.is_file():
        shutil.move(PAPER, kept)
    try:
        levels.editor_request_begin_play()
        world = yield from d.wait_for(editor.get_game_world, 35, "the native PIE world")
        controller = yield from d.wait_for(lambda: u.GameplayStatics.get_player_controller(world, 0), 35, "the player")
        viewer = yield from d.wait_for(lambda: controller.get_component_by_class(viewer_class), 30, "the drawing viewer")
        yield from d.seconds(5)
        d.aim(world, -90, 0)  # to Sovrum 3 before the first look at the desk (as player_phase does)
        yield from d.frames(10)
        d.aim_at(world, d.DESK)  # again, now that the pawn has settled on the floor
        yield from d.frames(10)
        evidence = {"rules": (yield from d.rules_phase(world, viewer))}
        # rules_phase leaves the sheet on the desk
        evidence["preview"] = yield from d.preview_phase(world, viewer, capture_file)
        picture = os.environ.get("LUNDEN_DRAWING_HAND_CAPTURE")
        evidence["hand"] = yield from hand_phase(world, viewer, picture)
        u.log("LUNDEN_DRAWING_PREVIEW_OK " + json.dumps(evidence, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
        PAPER.unlink(missing_ok=True)
        if kept.is_file():
            shutil.move(kept, PAPER)
