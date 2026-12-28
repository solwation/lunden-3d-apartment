"""#2816: the on-screen prompts name the keys of the last input device, in Play In Editor on L_Lunden.

BPC_LundenGamepad.Device (build_gamepad.py) tags the component Lunden.Pad after a pad button or stick and drops the tag
after a bound keyboard key, a mouse button or mouse movement. The prompts read it:
1. the use prompt (WBP_LundenHud UsePromptLabel): hidden at the closed fuse box with either device (#3154: a simple
   action leaves the crosshair clear), while the device tag still follows the pad and the keyboard;
2. the fuse box repair (BP_LundenPower's Feedback text): "Håll E för att laga" / "Håll X för att laga";
3. measuring (WBP_LundenHud MeasureLabel): "Klicka på ... · Q avslutar" / "Tryck RT på ... · Styrkors höger avslutar",
   also when the device changes while measuring;
4. #2866: R (the turn before putting down) and the other keys features read on their own drop the pad tag.
Each prompt is read with the keyboard, after a pad key and again after a keyboard key. The switching keys are harmless:
the unbound D-pad left for the pad and Left Shift (run) for the keyboard; the actions use X, D-pad right, RT and Q.

Keys go in with the console's Input.+key (as test_gamepad_play.py, #2617), one frame down: a held console key counts as
just pressed on every frame. The mouse cannot be moved from here, so the mouse path is only shown not to switch back
on its own (a still mouse keeps the pad's prompts).

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_gamepad_prompts -WithRhi
Writes Saved/Gamepad2816/result.json and PNGs (with RHI); logs LUNDEN_GAMEPAD_PROMPTS_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Gamepad2816"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
POWER = M["interaction"]["power"]
ON, BUZZ, OFF = range(3)
PAD_TAG = "Lunden.Pad"
GAMEPAD = u.load_class(None, "/Game/Lunden/Player/BPC_LundenGamepad.BPC_LundenGamepad_C")
PAD_KEY, KEYBOARD_KEY = "Gamepad_DPad_Left", "LeftShift"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []
    try:
        deadline = time.monotonic() + 270  # under the automation's 300 s latent limit
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        now = lambda: u.GameplayStatics.get_time_seconds(game)
        pad_component = pawn.get_component_by_class(GAMEPAD)

        def tick():
            if time.monotonic() > deadline:
                raise RuntimeError("Gamepad prompt test timed out")
            yield

        def seconds(t):
            end = now() + t
            while now() < end:
                yield from tick()

        def frames(n):
            for _ in range(n):
                yield from tick()

        def key(name, value=1):
            command = f"Input.+key {name} {value}" if value else f"Input.-key {name}"
            u.SystemLibrary.execute_console_command(game, command, pc)

        def tap(name):
            key(name)
            yield
            key(name, 0)
            yield

        def pad_tagged():
            return PAD_TAG in [str(t) for t in pad_component.get_editor_property("component_tags")]

        shots_dir = PROJECT / "Saved/Screenshots"
        result["shots"] = {}

        def shot(name):
            before = set(shots_dir.rglob("*.png")) if shots_dir.exists() else set()
            u.SystemLibrary.execute_console_command(game, "Shot showui", pc)
            for _ in range(30):
                yield from tick()
                new = (set(shots_dir.rglob("*.png")) if shots_dir.exists() else set()) - before
                if new:
                    yield from frames(5)
                    target = OUT / (name + ".png")
                    target.unlink(missing_ok=True)
                    max(new, key=lambda f: f.stat().st_mtime).replace(target)
                    result["shots"][name] = str(target)
                    return

        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def put(x, y, z):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()

        def look_at(point):
            view, _ = pawn.get_actor_eyes_view_point()
            to = u.Vector(point[0] - view.x, point[1] - view.y, point[2] - view.z)
            pc.set_control_rotation(u.Rotator(roll=0, pitch=math.degrees(math.atan2(to.z, math.hypot(to.x, to.y))),
                                              yaw=math.degrees(math.atan2(to.y, to.x))))

        ui = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C")
        hud = ui.get_editor_property("Hud")

        def label(box):
            return str(hud.get_editor_property(box).get_content().get_text())

        def expect(row, name, got, want):
            row[name] = got
            if want not in got:
                problems.append(f"{name}: {got!r} has no {want!r}")

        yield from seconds(1.5)
        result["startTagged"] = pad_tagged()
        if result["startTagged"]:
            problems.append("the pad tag is set before any pad input")

        # 1. the use prompt at the closed fuse box ------------------------------------------------------------------
        power, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:power")
        read = power.get_editor_property
        centre = u.Vector(*POWER["pick"]["centre"]["unreal"])
        ground = centre + u.Vector(*POWER["normal"]) * 95
        put(ground.x, ground.y, 0)
        yield from seconds(0.6)
        look_at(centre.to_tuple())
        yield from seconds(0.4)
        def shown():
            return bool(hud.get_editor_property("UsePromptVisible"))

        use = {"keyboard": shown()}
        yield from tap(PAD_KEY)
        yield from seconds(0.3)
        use["taggedAfterPad"] = pad_tagged()
        use["pad"] = shown()
        yield from shot("use-prompt-pad")
        yield from seconds(1.0)
        use["padStill"] = shown()
        yield from tap(KEYBOARD_KEY)
        yield from seconds(0.3)
        use["taggedAfterKeyboard"] = pad_tagged()
        use["keyboardAgain"] = shown()
        yield from shot("use-prompt-keyboard")
        if (any(use[k] for k in ("keyboard", "pad", "padStill", "keyboardAgain")) or not use["taggedAfterPad"]
                or use["taggedAfterKeyboard"]):
            problems.append(f"use prompt: {use}")
        result["use"] = use
        u.log("LUNDEN_GAMEPAD_PROMPTS use " + json.dumps(use, ensure_ascii=False))

        # 2. the fuse box repair prompt -------------------------------------------------------------------------------
        repair = {}
        yield from tap("Gamepad_FaceButton_Left")  # open the cabinet
        yield from seconds(0.7)
        yield from tap("Gamepad_FaceButton_Left")  # trip the breaker
        end = now() + POWER["buzz"] + 2
        while read("Phase") != OFF and now() < end:  # ON until the 1 ms UseDoor timer fires, then BUZZ, then OFF
            yield from tick()
        yield from seconds(POWER["spark"]["time"] + 0.2)
        repair["phase"] = read("Phase")
        feedback = read("Feedback").get_component_by_class(u.TextRenderComponent)
        text = lambda: str(feedback.get_editor_property("text"))
        expect(repair, "pad", text(), "Håll X för att laga")
        yield from shot("power-repair-pad")
        yield from tap(KEYBOARD_KEY)
        yield from frames(3)
        expect(repair, "keyboard", text(), "Håll E för att laga")
        yield from shot("power-repair-keyboard")
        yield from tap(PAD_KEY)
        yield from frames(3)
        expect(repair, "padAgain", text(), "Håll X för att laga")
        if repair["phase"] != OFF:
            problems.append(f"the fuse box did not go out: {repair}")
        result["repair"] = repair
        u.log("LUNDEN_GAMEPAD_PROMPTS repair " + json.dumps(repair, ensure_ascii=False))

        # 3. measuring ------------------------------------------------------------------------------------------------
        measure = {}
        start = M["spawn"]["start"]["unreal"]
        put(start[0], start[1], start[2])
        yield from seconds(0.5)
        yield from tap("Gamepad_DPad_Right")
        yield from frames(3)
        measure["active"] = bool(hud.get_editor_property("MeasureActive"))
        expect(measure, "padFirst", label("MeasureLabel"), "Tryck RT på första mätpunkten · Styrkors höger avslutar")
        pc.set_control_rotation(u.Rotator(roll=0, pitch=-40, yaw=0))
        yield from frames(3)
        yield from tap("Gamepad_RightTrigger")
        yield from frames(3)
        expect(measure, "padSecond", label("MeasureLabel"), "Tryck RT på andra mätpunkten · Styrkors höger avslutar")
        yield from shot("measure-pad")
        yield from tap(KEYBOARD_KEY)
        yield from frames(3)
        expect(measure, "keyboardSecond", label("MeasureLabel"), "Klicka på andra mätpunkten · Q avslutar")
        pc.set_control_rotation(u.Rotator(roll=0, pitch=-40, yaw=40))
        yield from frames(3)
        yield from tap("LeftMouseButton")
        yield from frames(5)
        expect(measure, "keyboardDone", label("MeasureLabel"), " m · Q avslutar")
        yield from shot("measure-keyboard")
        yield from tap(PAD_KEY)
        yield from frames(3)
        expect(measure, "padDone", label("MeasureLabel"), " m · Styrkors höger avslutar")
        measure["points"] = hud.get_editor_property("MeasurePoints")
        yield from tap("Q")
        yield from frames(3)
        measure["activeAfterQ"] = bool(hud.get_editor_property("MeasureActive"))
        if not (measure["active"] and measure["points"] == 2 and not measure["activeAfterQ"]):
            problems.append(f"measuring: {measure}")
        result["measure"] = measure
        u.log("LUNDEN_GAMEPAD_PROMPTS measure " + json.dumps(measure, ensure_ascii=False))

        # 4. #2866: the keys features read on their own switch back to the keyboard too (R turns a held thing) -----
        switch = {}
        for name in ("R", "F", "G", "T", "BackSpace", "One", "MouseScrollUp"):
            yield from tap(PAD_KEY)
            yield from frames(2)
            padded = pad_tagged()
            yield from tap(name)
            yield from frames(2)
            switch[name] = {"padBefore": padded, "padAfter": pad_tagged()}
            if not padded or switch[name]["padAfter"]:
                problems.append(f"{name} after the pad: {switch[name]}")
        result["switch"] = switch
        u.log("LUNDEN_GAMEPAD_PROMPTS switch " + json.dumps(switch))

        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError("LUNDEN_GAMEPAD_PROMPTS failed: " + "; ".join(problems))
        u.log("LUNDEN_GAMEPAD_PROMPTS_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
