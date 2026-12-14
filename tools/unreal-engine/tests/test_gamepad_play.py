"""#2617: the gamepad in the menu, at rest, at the power cabinet and when measuring, in Play In Editor on L_Lunden.

1. Rest: X on an aimed sofa spot sits down (BPC_LundenRest.Use); A and B stand up. The same A press must not also jump
   and the same B press must not also crouch.
2. Power cabinet (power_control.py): X opens the cabinet, X trips the breaker, a held X repairs, releasing pauses it.
3. D-pad up toggles the minimap, D-pad right toggles measuring and RT places measuring points.
4. Menu: Start opens the pause menu; Slate's own pad navigation moves the focus (D-pad), A presses a button, A on a
   slider takes it and the D-pad steps it, B goes back a page and Start resumes play (WBP_LundenMenu.OnKeyDown).

Game keys go in with the console's Input.+key (the player input, as test_gamepad.py). The menu keys go through Slate
itself: a WidgetInteractionComponent's PressKey sends them to FSlateApplication::ProcessKeyDownEvent as a virtual
Slate user, so Slate's navigation config, SButton's accept and the menu's OnKeyDown handle them as for a real pad. The
virtual user is not user 0: its focus is moved to the widget the menu gave user 0 (keyboard) focus after every page
change, and that focus is checked first.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_gamepad_play
Writes Saved/Gamepad2617/result.json; logs LUNDEN_GAMEPAD_PLAY_OK.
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
OUT = PROJECT / "Saved/Gamepad2617"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
R, POWER = M["spawn"]["rest"], M["interaction"]["power"]
ON, BUZZ, OFF = range(3)
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
# The virtual Slate user's component lives on a helper actor placed before PIE (PIE copies it; Python cannot add a
# component to a running actor). The map is not saved.
host = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.Actor, u.Vector(0, 0, -20000))
host.tags = [u.Name("test:gamepad-slate")]
subobjects = u.get_engine_subsystem(u.SubobjectDataSubsystem)
_, failure = subobjects.add_new_subobject(u.AddNewSubobjectParams(
    parent_handle=subobjects.k2_gather_subobject_data_for_instance(host)[0], new_class=u.WidgetInteractionComponent))
if str(failure):
    raise RuntimeError(f"Could not add the WidgetInteractionComponent: {failure}")
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def slate_key(name):
    key = u.Key()
    key.import_text(name)
    if key.export_text() != name:
        raise RuntimeError(f"Could not make the key {name}: {key.export_text()}")
    return key


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []
    try:
        deadline = time.monotonic() + 270  # under the automation's 300 s latent limit, so a stall reports its state
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def tick():
            if time.monotonic() > deadline:
                raise RuntimeError("Gamepad play test timed out")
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
            # one frame: the console's injected key counts as just pressed on every frame it is held
            key(name)
            yield
            key(name, 0)
            yield

        shots_dir = PROJECT / "Saved/Screenshots"
        result["shots"] = {}

        def shot(name):
            # "Shot showui" keeps the HUD and the menu in the picture; it writes nothing under -nullrhi
            before = set(shots_dir.rglob("*.png")) if shots_dir.exists() else set()
            u.SystemLibrary.execute_console_command(game, "Shot showui", pc)
            for _ in range(30):
                yield from tick()
                new = (set(shots_dir.rglob("*.png")) if shots_dir.exists() else set()) - before
                if new:
                    yield from frames(5)  # let the file finish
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

        yield from seconds(1.5)

        # 1. rest: X sits, A / B stand up without a jump or a crouch ---------------------------------------------------------
        rest = pawn.get_component_by_class(REST)
        spots = R["spots"]
        index = next(i for i, s in enumerate(spots) if s["kind"] == "sit" and s["name"] == "soffan")
        spot = spots[index]
        aim, eye = spot["aim"]["unreal"], spot["eye"]["unreal"]
        fx, fy = math.cos(math.radians(spot["yaw"])), math.sin(math.radians(spot["yaw"]))
        floor_z = max(lv["unreal"]["floorZ"] for lv in M["plan"]["levels"] if lv["unreal"]["floorZ"] <= eye[2] - R["sitEye"])
        rest_rows = {}
        for stand_key in ("Gamepad_FaceButton_Bottom", "Gamepad_FaceButton_Right"):
            put(aim[0] + fx * 120, aim[1] + fy * 120, floor_z + 6)
            yield from seconds(0.8)
            look_at(aim)
            yield from seconds(0.2)
            yield from tap("Gamepad_FaceButton_Left")
            yield from seconds(R["move"] + 0.4)
            row = {"sat": rest.get_editor_property("Spot"), "want": index}
            if stand_key.endswith("Bottom"):
                yield from shot("rest-seated-after-x")
            # one frame down (tap): Input.+key repeats "just pressed" on every frame it is held
            key(stand_key)
            yield from tick()
            key(stand_key, 0)
            peak_z, falling, crouched = 0.0, False, False
            stop = now() + 1.0
            while now() < stop:
                yield from tick()
                peak_z = max(peak_z, pawn.get_velocity().z)
                falling = falling or movement.is_falling()
                crouched = crouched or movement.is_crouching()
            row.update({"after": rest.get_editor_property("Spot"), "peakUpVelocity": round(peak_z, 1), "fell": falling,
                        "crouched": crouched, "mode": str(movement.movement_mode)})
            rest_rows[stand_key] = row
            if row["sat"] != index or row["after"] != -1:
                problems.append(f"rest with X / {stand_key}: {row}")
            if stand_key.endswith("Bottom") and peak_z > 100:  # a jump starts at JumpZVelocity; a short settle drop is not one
                problems.append(f"A stood up and jumped: {row}")
            if stand_key.endswith("Right") and crouched:
                problems.append(f"B stood up and crouched: {row}")
        result["rest"] = rest_rows
        u.log("LUNDEN_GAMEPAD_PLAY rest " + json.dumps(rest_rows))

        # 2. the power cabinet with X ------------------------------------------------------------------------------------
        power, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:power")
        read = power.get_editor_property
        centre = u.Vector(*POWER["pick"]["centre"]["unreal"])
        ground = centre + u.Vector(*POWER["normal"]) * 95
        put(ground.x, ground.y, 0)
        yield from seconds(0.6)
        look_at(centre.to_tuple())
        yield from seconds(0.1)
        cabinet = read("Cabinet")
        steps = {}

        def snap(label):
            steps[label] = {"phase": read("Phase"), "progress": round(read("Progress"), 2), "holding": bool(read("Holding")),
                            "latched": bool(read("UseLatched")), "open": bool(cabinet.get_editor_property("TargetOpen")),
                            "spot": rest.get_editor_property("Spot")}

        def hold_x():
            # A real pad reports X as just pressed on its first frame only. The console's Input.+key reports it on every
            # frame it is held, and BPC_LundenGamepad.Press would then restart its 1 ms UseDoor timer each frame before
            # it fires. So: one frame down (UseDoor fires), one frame up, then down and held (IsInputKeyDown keeps the
            # repair going, as the pad's held button does).
            yield from tap("Gamepad_FaceButton_Left")
            key("Gamepad_FaceButton_Left")

        def release_x():
            # The held console key keeps setting Press's UseDoor timer, also on the frame it is let go; a real pad never
            # does (see hold_x). Let go, then drop that timer for a few frames before it can fire.
            clear = getattr(u.SystemLibrary, "clear_timer", None) or getattr(u.SystemLibrary, "k2_clear_timer", None)
            if not clear:
                raise RuntimeError(f"No ClearTimer in Python: {[n for n in dir(u.SystemLibrary) if 'timer' in n]}")
            key("Gamepad_FaceButton_Left", 0)
            clear(pc, "UseDoor")
            for _ in range(4):
                yield from tick()
                clear(pc, "UseDoor")

        def until(test, limit):
            end = now() + limit
            while not test() and now() < end:
                yield from tick()
            return test()

        yield from tap("Gamepad_FaceButton_Left")
        yield from seconds(0.7)
        snap("opened")
        yield from tap("Gamepad_FaceButton_Left")
        yield from frames(2)
        snap("tripped")
        yield from until(lambda: read("Phase") != BUZZ, POWER["buzz"] + 1)
        yield from seconds(POWER["spark"]["time"] + 0.2)
        snap("outage")
        fuse = read("Fuse")
        trace = []
        count0 = fuse.get_editor_property("ChangeCount")
        yield from hold_x()
        started = now()
        progress_at_start = read("Progress")
        longest_frame = 0.0
        x_key = slate_key("Gamepad_FaceButton_Left")
        # Sample the input and repair during the same two game seconds, even at a low frame rate.
        while now() - started < 2.0:
            before_frame = now()
            yield from tick()
            longest_frame = max(longest_frame, now() - before_frame)
            if len(trace) < 8:
                trace.append([read("Phase"), bool(read("UseLatched")), bool(read("Holding")), round(read("Progress"), 3),
                              fuse.get_editor_property("ChangeCount") - count0, bool(pc.is_input_key_down(x_key))])
        steps["holdTrace"] = trace
        snap("held")
        held_seconds = now() - started
        repaired_seconds = read("Progress") - progress_at_start
        tolerance = max(0.2, longest_frame)
        result["powerHoldTiming"] = {"gameSeconds": round(held_seconds, 3), "repairSeconds": round(repaired_seconds, 3),
                                     "longestFrameSeconds": round(longest_frame, 3), "toleranceSeconds": round(tolerance, 3)}
        yield from release_x()
        yield from seconds(0.6)
        snap("released")
        yield from hold_x()
        yield from seconds(0.5)
        yield from shot("power-repair-held-x")
        yield from until(lambda: read("Phase") != OFF, POWER["repair"] + 1)
        snap("repaired")
        yield from seconds(0.35)  # holding on cannot trip it again
        snap("stillHeld")
        yield from release_x()
        yield from seconds(0.3)
        snap("afterRelease")
        if steps["repaired"]["phase"] == OFF:  # control: the same hold with E
            key("E")
            yield from seconds(2.0)
            snap("heldE")
            key("E", 0)
            yield from seconds(0.3)
        o, t, h, r = steps["opened"], steps["tripped"], steps["held"], steps["released"]
        ok = (o["open"] and t["phase"] == BUZZ and steps["outage"]["phase"] == OFF and h["phase"] == OFF and h["holding"]
              and abs(repaired_seconds - held_seconds) <= tolerance
              and abs(r["progress"] - h["progress"]) < 0.05 and not r["holding"] and steps["repaired"]["phase"] == ON
              and steps["stillHeld"]["phase"] == ON and steps["afterRelease"]["phase"] == ON
              and all(v["spot"] == -1 for k, v in steps.items() if k != "holdTrace"))
        result["power"] = steps
        if not ok:
            problems.append(f"power cabinet with X: {steps}")
        u.log("LUNDEN_GAMEPAD_PLAY power " + json.dumps(steps))

        # 3. map and measuring --------------------------------------------------------------------------------------------
        ui = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C")
        hud, menu = ui.get_editor_property("Hud"), ui.get_editor_property("Menu")
        tools = {"map0": bool(hud.get_editor_property("ShowMap"))}
        yield from tap("Gamepad_DPad_Up")
        yield from frames(3)
        tools["mapUp"] = bool(hud.get_editor_property("ShowMap"))
        yield from frames(10)
        yield from shot("map-dpad-up")
        yield from tap("Gamepad_DPad_Up")
        yield from frames(3)
        tools["mapUpAgain"] = bool(hud.get_editor_property("ShowMap"))
        start = M["spawn"]["start"]["unreal"]
        put(start[0], start[1], start[2])
        yield from seconds(0.5)
        yield from tap("Gamepad_DPad_Right")
        yield from frames(3)
        tools["measuring"] = bool(hud.get_editor_property("MeasureActive"))
        for n, yaw in enumerate((0, 40)):
            pc.set_control_rotation(u.Rotator(roll=0, pitch=-40, yaw=yaw))
            yield from frames(3)
            yield from tap("Gamepad_RightTrigger")
            yield from frames(3)
            tools[f"points{n + 1}"] = hud.get_editor_property("MeasurePoints")
        a, b = hud.get_editor_property("MeasureFirst"), hud.get_editor_property("MeasureSecond")
        yield from frames(5)
        yield from shot("measure-two-points-rt")
        tools["distanceCm"] = round(math.dist(a.to_tuple(), b.to_tuple()), 1)
        yield from tap("Gamepad_DPad_Right")
        yield from frames(3)
        tools["measuringAfter"] = bool(hud.get_editor_property("MeasureActive"))
        result["tools"] = tools
        if not (tools["mapUp"] != tools["map0"] and tools["mapUpAgain"] == tools["map0"] and tools["measuring"]
                and tools["points1"] == 1 and tools["points2"] == 2 and tools["distanceCm"] > 5 and not tools["measuringAfter"]):
            problems.append(f"map / measuring: {tools}")
        u.log("LUNDEN_GAMEPAD_PLAY tools " + json.dumps(tools))

        # 4. the menu through Slate ---------------------------------------------------------------------------------------
        yield from tap("Gamepad_Special_Right")
        yield from frames(10)
        nav = {"startOpens": bool(menu.get_editor_property("IsOpen"))}
        helper, = u.GameplayStatics.get_all_actors_with_tag(game, "test:gamepad-slate")
        pad = helper.get_component_by_class(u.WidgetInteractionComponent)
        pad.activate(True)
        pad.set_editor_property("enable_hit_testing", False)
        pad.set_editor_property("interaction_source", u.WidgetInteractionSource.CUSTOM)
        pages = menu.get_editor_property("Pages")

        def w(name):
            try:
                return menu.get_editor_property(name)
            except Exception:
                return None

        def press(name):
            down = pad.press_key(slate_key(name), False)
            pad.release_key(slate_key(name))
            return down

        def focused(names):
            return [n for n in names if w(n).has_any_user_focus()]

        def walk(names, goal, step="Gamepad_DPad_Down", limit=10):
            path = []
            for _ in range(limit):
                if w(goal).has_any_user_focus():
                    break
                press(step)
                yield from frames(2)
                path.append(focused(names))
            return path

        main_names = ["BtnPlay", "NameBox", "BtnSettings", "BtnMore", "BtnQuit"]
        settings_names = [*(f"BtnQuality{i}" for i in range(6)), "BtnTarget30", "BtnTarget60", "BtnResolution", "BtnFps", "BtnMap", "BtnInvert",
                          "SensSlider", "BtnBack"]
        main_names = [n for n in main_names if w(n)]
        nav["userFocusOnOpen"] = bool(w("BtnPlay").has_keyboard_focus())
        pad.set_focus(w("BtnPlay"))
        yield from frames(2)
        nav["virtualOnPlay"] = focused(main_names)
        nav["toSettings"] = yield from walk(main_names, "BtnSettings")
        nav["reachedSettings"] = bool(w("BtnSettings").has_any_user_focus())
        yield from shot("menu-main-dpad-on-settings")
        press("Gamepad_FaceButton_Bottom")
        yield from frames(3)
        nav["pageAfterA"] = pages.get_active_widget_index()
        nav["settingsFocus"] = bool(w("BtnQuality0").has_keyboard_focus())
        nav["leftDialog"] = []  # #3122: the arrows and Tab stay in the open dialog, not on the page under it
        for start, step, times in (("BtnQuality0", "Gamepad_DPad_Left", 3), ("BtnBack", "Gamepad_DPad_Up", 3), ("BtnBack", "Gamepad_DPad_Right", 3),
                                   ("BtnBack", "Tab", 30)):
            pad.set_focus(w(start))
            yield from frames(2)
            for _ in range(times):
                press(step)
                yield from frames(1)
                nav["leftDialog"] += [[start, step, n] for n in focused(main_names)]
        pad.set_focus(w("BtnQuality0"))
        yield from frames(2)
        nav["toFps"] = yield from walk(settings_names, "BtnFps")
        fps0 = bool(hud.get_editor_property("ShowFps"))
        press("Gamepad_FaceButton_Bottom")
        yield from frames(3)
        nav["fpsToggled"] = bool(hud.get_editor_property("ShowFps")) != fps0
        press("Gamepad_FaceButton_Bottom")  # and back, so the run leaves the setting as it was
        yield from frames(3)
        nav["toSlider"] = yield from walk(settings_names, "SensSlider")
        slider = w("SensSlider")
        value0 = slider.get_value()
        press("Gamepad_DPad_Right")
        yield from frames(2)
        nav["sliderUnlocked"] = round(slider.get_value() - value0, 3)
        press("Gamepad_FaceButton_Bottom")  # take the slider (USlider.RequiresControllerLock)
        yield from frames(2)
        press("Gamepad_DPad_Right")
        yield from frames(2)
        press("Gamepad_DPad_Right")
        yield from frames(2)
        nav["sliderStep"] = round(slider.get_value() - value0, 3)
        yield from shot("menu-settings-slider-stepped")
        nav["sensitivitySaved"] = round(pawn.get_editor_property("LookDegrees"), 5)
        press("Gamepad_FaceButton_Bottom")  # let it go
        yield from frames(2)
        nav["sliderReleasedFocus"] = bool(slider.has_any_user_focus())
        press("Gamepad_FaceButton_Right")
        yield from frames(3)
        nav["pageAfterB"] = pages.get_active_widget_index()
        nav["mainFocusAfterB"] = bool(w("BtnSettings").has_keyboard_focus())
        pad.set_focus(w("BtnSettings"))
        yield from frames(2)
        press("Gamepad_Special_Right")
        yield from frames(5)
        nav["openAfterStart"] = bool(menu.get_editor_property("IsOpen"))
        nav["pausedAfterStart"] = u.GameplayStatics.is_game_paused(game)
        result["menu"] = nav
        if not (nav["startOpens"] and nav["userFocusOnOpen"] and nav["virtualOnPlay"] == ["BtnPlay"] and nav["reachedSettings"]
                and nav["pageAfterA"] == 1 and not nav["leftDialog"] and nav["settingsFocus"] and nav["fpsToggled"] and nav["sliderStep"] > 0
                and nav["pageAfterB"] == 0 and nav["mainFocusAfterB"] and not nav["openAfterStart"] and not nav["pausedAfterStart"]):
            problems.append(f"menu: {nav}")
        u.log("LUNDEN_GAMEPAD_PLAY menu " + json.dumps(nav))

        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_GAMEPAD_PLAY " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_GAMEPAD_PLAY failed: " + "; ".join(problems))
        u.log("LUNDEN_GAMEPAD_PLAY_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
