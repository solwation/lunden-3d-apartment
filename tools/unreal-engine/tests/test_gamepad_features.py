"""#2818: the gamepad plays football, boule, fishing, the lounge TV and the blocks game, in Play In Editor on L_Lunden.

The features read their own keys (pad_input.py): X is E, RT the left and LT the right mouse button, A the space bar,
the left stick the arrow keys and D-pad down a wheel notch. Their prompts name the pad's buttons while the pad was used
last (the Lunden.Pad tag, #2816) and the keyboard's again after a keyboard key.
1. Lounge TV: X turns it on and off, D-pad down switches the programme.
2. Blocks (Lime monitor): X opens it, A starts and drops, the left stick moves and turns, X leaves; its help names A,
   the stick and X while the pad was used last.
3. Boule: X throws; the board says "X kasta lillen" with the pad and "E kasta lillen" after a keyboard key.
4. Fishing: X takes the rod, RT casts, X reels in; the prompt says X, and E after a keyboard key.
5. Football: X takes the ball, LT passes, RT kicks; the hint names X, RT and LT, and E and the clicks after a key.
6. Flashlight (#2827): with the lamp in the hand RT turns it off and on, a held RT toggles once, and the inventory hint
   says "RT · Tänd/släck" while the pad was used last and "Vänsterklick · Tänd/släck" after a keyboard key; the left
   mouse button still toggles it. Shot at night (as test_flashlight.py) so the beam shows.

Keys go in with the console's Input.+key (as test_gamepad_play.py, #2617). A held console key counts as just pressed on
every frame, so X is tapped for one frame where it acts through a just-pressed read or the controller's UseDoor
(football, boule, Lime). The TV and fishing read X as held (IsInputKeyDown with a latch): there X is held for a few
frames, which keeps BPC_LundenGamepad.Press restarting its 1 ms UseDoor timer, and the timer is cleared after letting go
(test_gamepad_play.py release_x), so the ordinary use does not also fire.
The switching keys are harmless: the unbound D-pad left for the pad and Left Shift (run) for the keyboard.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and, hidden with RHI,
    run-tests.ps1 -Filter Editor.Python.Lunden.test_gamepad_features
LUNDEN_GAMEPAD_FEATURES=flashlight,tv (environment) runs only the named sections.
Writes Saved/Gamepad2818/result.json and PNGs; logs LUNDEN_GAMEPAD_FEATURES_OK.
"""
import json
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Gamepad2818"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
CONTRACT = json.loads((TOOLS / "boule-contract.json").read_text(encoding="utf-8"))
X, A, RT, LT = "Gamepad_FaceButton_Left", "Gamepad_FaceButton_Bottom", "Gamepad_RightTrigger", "Gamepad_LeftTrigger"
PAD_KEY, KEYBOARD_KEY = "Gamepad_DPad_Left", "LeftShift"
GAMEPAD = u.load_class(None, "/Game/Lunden/Player/BPC_LundenGamepad.BPC_LundenGamepad_C")
FOOTBALL = u.load_class(None, "/Game/Lunden/Football/BPC_LundenFootball.BPC_LundenFootball_C")
HOME, ROD, FLIGHT, WAIT, BITE, FISH = range(6)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
saved_slot = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(600)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}}, []
    try:
        deadline = time.monotonic() + 560
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        camera = pc.player_camera_manager
        now = lambda: u.GameplayStatics.get_time_seconds(game)
        pad_component = pawn.get_component_by_class(GAMEPAD)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        clear = getattr(u.SystemLibrary, "clear_timer", None) or getattr(u.SystemLibrary, "k2_clear_timer", None)

        def tick():
            if time.monotonic() > deadline:
                raise RuntimeError("Gamepad feature test timed out")
            yield

        def seconds(t):
            end = now() + t
            while now() < end:
                yield from tick()

        def frames(n):
            for _ in range(n):
                yield from tick()

        def until(test, limit, name):
            end = now() + limit
            while not test():
                if now() > end:
                    raise RuntimeError("Timed out: " + name)
                yield from tick()

        def key(name, value=1):
            command = f"Input.+key {name} {value}" if value else f"Input.-key {name}"
            u.SystemLibrary.execute_console_command(game, command, pc)

        def drop_use():
            # the held console key keeps setting Press's 1 ms UseDoor timer (test_gamepad_play.py release_x)
            for _ in range(4):
                clear(pc, "UseDoor")
                yield from tick()

        def tap(name):
            key(name)
            yield
            key(name, 0)
            yield
            yield from frames(2)

        def hold(name, t):
            # the key held for `t` seconds (read as held); for X the UseDoor timer it kept setting is dropped after
            # (#3004: at least two frames, or a short press at a low frame rate can pass unseen)
            key(name)
            yield from frames(2)
            yield from seconds(max(0, t - 2 * u.GameplayStatics.get_world_delta_seconds(game)))
            key(name, 0)
            if name == X:
                yield from drop_use()
            yield from frames(2)

        def pad_tagged():
            return pad_component.component_has_tag(u.Name("Lunden.Pad"))

        def to_pad():
            yield from tap(PAD_KEY)
            yield from frames(3)
            if not pad_tagged():
                problems.append("the pad key did not tag the gamepad component")

        def to_keyboard():
            yield from tap(KEYBOARD_KEY)
            yield from frames(3)
            if pad_tagged():
                problems.append("the keyboard key did not drop the pad tag")

        shots_dir = PROJECT / "Saved/Screenshots"

        def shot(name):
            before = set(shots_dir.rglob("*.png")) if shots_dir.exists() else set()
            u.SystemLibrary.execute_console_command(game, "Shot showui", pc)
            for _ in range(40):
                yield from tick()
                new = (set(shots_dir.rglob("*.png")) if shots_dir.exists() else set()) - before
                if new:
                    yield from frames(5)
                    target = OUT / (name + ".png")
                    target.unlink(missing_ok=True)
                    max(new, key=lambda f: f.stat().st_mtime).replace(target)
                    result["shots"][name] = str(target)
                    return

        def look(point):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))

        def place(point, lift=6):
            pawn.set_actor_location(u.Vector(point.x, point.y, point.z + half + lift), False, True)
            movement.stop_movement_immediately()

        def ground(point):
            hit = u.SystemLibrary.line_trace_single(game, point + u.Vector(0, 0, 120), point - u.Vector(0, 0, 400),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            parts = hit.to_tuple() if hit else None
            if not parts or not parts[0]:
                raise RuntimeError(f"No ground at {point}")
            return parts[5]

        def tagged(tag):
            found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            return found[0] if len(found) == 1 else None

        only = {name for name in os.environ.get("LUNDEN_GAMEPAD_FEATURES", "").split(",") if name}

        def section(name, body):
            if only and name not in only:
                return
            try:
                yield from body()
            except Exception as error:  # one feature failing must not hide the others
                problems.append(f"{name}: {error}")
                u.log_warning(f"LUNDEN_GAMEPAD_FEATURES {name} failed: {error}")
            for k in (X, A, RT, LT, "Gamepad_LeftStick_Left", "Gamepad_LeftStick_Right", "Gamepad_LeftStick_Up"):
                key(k, 0)
            yield from drop_use()

        yield from seconds(1.5)
        started_frames, started_at = u.SystemLibrary.get_frame_count(), time.monotonic()

        # 1. the lounge TV ---------------------------------------------------------------------------------------------
        def tv_part():
            hand = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
            yield from until(lambda: hand.get_editor_property("HomeReady"), 20, "hand ready")
            tv = tagged("tv:lounge")
            panel = tv.get_editor_property("Screen")
            aim, _ = panel.get_owner().get_actor_bounds(False)
            place(u.Vector(aim.x, aim.y + 175, 0))  # test_lounge_tv.py: the screen faces +Y, a clear approach
            yield from frames(35)
            look(aim)
            yield from frames(8)
            yield from to_pad()
            row = {"start": [tv.get_editor_property("Powered"), tv.get_editor_property("Channel")]}
            yield from hold(X, .4)
            row["afterHeldX"] = [tv.get_editor_property("Powered"), tv.get_editor_property("Channel")]
            yield from tap("Gamepad_DPad_Down")
            yield from frames(4)
            row["afterDpadDown"] = [tv.get_editor_property("Powered"), tv.get_editor_property("Channel")]
            yield from shot("tv-dpad-down")
            yield from tap("Gamepad_DPad_Down")
            yield from frames(4)
            row["afterDpadDownAgain"] = [tv.get_editor_property("Powered"), tv.get_editor_property("Channel")]
            yield from hold(X, .1)
            yield from frames(4)
            row["afterX"] = [tv.get_editor_property("Powered"), tv.get_editor_property("Channel")]
            result["tv"] = row
            # #2687: switching on tunes a random one of the seven programmes; D-pad down steps to the next
            on = row["afterHeldX"][1]
            if not (row["start"][0] is False and row["afterHeldX"][0] is True and row["afterDpadDown"] == [True, (on + 1) % 7]
                    and row["afterDpadDownAgain"] == [True, (on + 2) % 7] and row["afterX"][0] is False):
                problems.append(f"tv: {row}")
        yield from section("tv", tv_part)

        # 2. the blocks game on the Lime monitor ----------------------------------------------------------------------
        def blocks_part():
            spec = M["interaction"]["clubhouseBlocks"]
            centre, approach = u.Vector(*spec["screen"]["centre"]), u.Vector(*spec["screen"]["approach"])
            pawn.set_actor_location(approach + u.Vector(45, 0, half + 20), False, True)  # test_clubhouse_blocks.py
            movement.stop_movement_immediately()
            yield from until(lambda: tagged("clubhouse-blocks:receiver"), 20, "Lime monitor")
            lime = tagged("clubhouse-blocks:receiver")
            get = lime.get_editor_property
            yield from seconds(.7)
            look(centre)
            yield from seconds(.15)
            yield from to_pad()
            row = {}
            yield from tap(X)
            yield from until(lambda: get("Session"), 3, "X opening Lime")
            yield from frames(4)
            row["session"], row["shownPad"] = get("Session"), get("ShownPad")
            # close up for the pictures, aimed at the monitor's lower edge so the help lines sit above the use prompt
            standing = pawn.get_actor_location()
            out = u.Vector(approach.x - centre.x, approach.y - centre.y, 0)
            out = out * (1 / max(out.length(), 1))
            pawn.set_actor_location(u.Vector(centre.x + out.x * 85, centre.y + out.y * 85, standing.z), False, True)
            yield from frames(3)  # the camera follows a frame later
            surface = tagged("clubhouse-blocks:surface")
            middle, extent = surface.get_actor_bounds(False)
            look(middle - u.Vector(0, 0, extent.z * .85))
            yield from frames(6)
            yield from shot("blocks-help-pad")
            yield from to_keyboard()
            yield from frames(3)
            row["shownPadAfterKey"] = get("ShownPad")
            yield from shot("blocks-help-keyboard")
            pawn.set_actor_location(standing, False, True)
            yield from frames(3)
            look(centre)
            yield from frames(4)
            yield from to_pad()
            yield from hold(A, .1)
            yield from until(lambda: get("Running"), 3, "A starting a round")
            spawn = get("PieceX")
            yield from hold("Gamepad_LeftStick_Left", .075)
            row["left"] = get("PieceX") - spawn
            yield from hold("Gamepad_LeftStick_Right", .075)
            row["back"] = get("PieceX") - spawn
            piece = M["interaction"]["clubhouseBlocks"]["rules"]["pieces"][get("Piece")]["id"]
            turn = get("Turn")
            yield from hold("Gamepad_LeftStick_Up", .1)
            row["turned"] = get("Turn") != turn or piece == "O"
            pieces = get("Pieces")
            yield from hold(A, .1)
            row["dropped"] = get("Pieces") - pieces
            row["jumpZ"] = movement.get_editor_property("jump_z_velocity")
            look(centre)
            yield from frames(4)
            try:
                yield from tap(X)
                yield from until(lambda: not get("Session"), 3, "X leaving Lime")
            finally:
                if get("Session"):  # leave the player free for the other features
                    lime.call_method("EndSession")
            row["left Lime"] = not get("Session") and not pc.is_move_input_ignored()
            result["blocks"] = row
            if not (row["session"] and row["shownPad"] and not row["shownPadAfterKey"] and row["left"] == -1
                    and row["back"] == 0 and row["turned"] and row["dropped"] == 1 and row["left Lime"]):
                problems.append(f"blocks: {row}")
        yield from section("blocks", blocks_part)

        # 3. boule ---------------------------------------------------------------------------------------------------
        def boule_part():
            x, y, z = CONTRACT["circle"]
            desk_x, desk_y, desk_z = CONTRACT["desk"]
            place(ground(u.Vector(desk_x - 100, desk_y, z)), 3)  # test_courtyard_boule.py: the scoreboard view
            yield from until(lambda: tagged("boule:court") and tagged("boule:score"), 20, "boule court")
            court = tagged("boule:court")
            board = tagged("boule:score").get_component_by_class(u.TextRenderComponent)
            court.call_method("ResetCourt", (True,))
            text = lambda: str(board.get_editor_property("text"))
            yield from seconds(.3)
            look(u.Vector(desk_x, desk_y, desk_z))
            yield from to_pad()
            yield from frames(6)
            row = {"padBoard": text()}
            yield from shot("boule-board-pad")
            yield from to_keyboard()
            yield from frames(6)
            row["keyboardBoard"] = text()
            yield from shot("boule-board-keyboard")
            place(ground(u.Vector(x, y, z)), 3)
            yield from seconds(.2)
            look(u.Vector(*CONTRACT["end"][0]["aim"]))
            yield from seconds(.15)
            yield from to_pad()
            yield from frames(3)
            row["padBoardAgain"] = text()
            yield from tap(X)
            yield from until(lambda: court.get_editor_property("Busy"), 2, "X throwing the jack")
            row["thrown"] = True
            yield from until(lambda: not court.get_editor_property("Busy"), 15, "the jack at rest")
            row["afterThrow"] = text()
            result["boule"] = row
            if not ("X kasta lillen" in row["padBoard"] and "E kasta lillen" in row["keyboardBoard"]
                    and "X kasta lillen" in row["padBoardAgain"]):
                problems.append(f"boule: {row}")
        yield from section("boule", boule_part)

        # 4. fishing -------------------------------------------------------------------------------------------------
        def fishing_part():
            spec = M["interaction"]["riverFishing"]
            home, spot = u.Vector(*spec["homeCm"]), u.Vector(*spec["castSpotCm"])
            place(ground(home + u.Vector(0, 110, 0)), 3)  # test_river_fishing.py: the path under the bridge
            yield from until(lambda: tagged("river-fishing:station"), 20, "fishing station")
            station, rod = tagged("river-fishing:station"), tagged("river-fishing:rod")
            get = station.get_editor_property
            yield from seconds(.3)
            look(rod.get_actor_bounds(False)[0])
            yield from seconds(.12)
            yield from to_pad()
            yield from frames(3)
            row = {"padPrompt": get("LastPrompt")}
            yield from hold(X, .05)
            row["afterX"] = get("Phase")
            row["rodPrompt"] = get("LastPrompt")
            place(ground(spot - u.Vector(0, 435, -65)), 3)
            yield from seconds(.3)
            look(spot)
            yield from seconds(.12)
            yield from hold(RT, .05)
            row["afterRT"] = get("Phase")
            yield from until(lambda: get("Phase") == WAIT, 5, "the float in the river")
            yield from frames(3)
            row["waitPrompt"] = get("LastPrompt")
            yield from shot("fishing-wait-pad")
            yield from to_keyboard()
            yield from frames(3)
            row["keyboardPrompt"] = get("LastPrompt")
            yield from to_pad()
            yield from hold(X, .05)
            row["afterReel"] = get("Phase")
            result["fishing"] = row
            if not (row["afterX"] == ROD and "kasta med X" in row["rodPrompt"] and row["afterRT"] == FLIGHT
                    and "X Veva in" in row["waitPrompt"] and "E Veva in" in row["keyboardPrompt"]
                    and row["afterReel"] not in (WAIT, BITE)):
                problems.append(f"fishing: {row}")
        yield from section("fishing", fishing_part)

        # 5. football ------------------------------------------------------------------------------------------------
        def football_part():
            spec = M["interaction"]["football"]
            centre = u.Vector(*spec["pitch"]["centreCm"])
            forward, side = (u.Vector(*spec["pitch"][k]) for k in ("forward", "side"))
            football = pawn.get_component_by_class(FOOTBALL)
            get = football.get_editor_property
            pawn.set_actor_location(centre - forward * 180 + u.Vector(0, 0, 120), False, True)  # test_football.py
            yield from until(lambda: tagged("football:campus-ball"), 20, "campus ball")
            ball = tagged("football:campus-ball")
            yield from until(lambda: get("Board"), 10, "scoreboard")
            yield from seconds(.6)
            home = ball.get_actor_location()

            def take_position():
                point = ball.get_actor_location() - forward * 100
                place(point, 0)
                look(ball.get_actor_location())
            take_position()
            yield from seconds(.3)
            look(ball.get_actor_location())
            yield from to_pad()
            yield from frames(3)
            row = {"aimLabel": get("LastLabel")}
            yield from tap(X)
            row["dribbling"] = get("Dribbling")
            yield from frames(3)
            row["dribbleLabel"] = get("LastLabel")
            yield from shot("football-pad")
            yield from to_keyboard()
            yield from frames(3)
            row["keyboardLabel"] = get("LastLabel")
            yield from to_pad()
            look(home - side * 2000)
            yield from frames(6)
            yield from tap(LT)
            row["passSpeed"] = round(get("Velocity").length(), 1)
            row["afterPass"] = get("Dribbling")
            yield from until(lambda: get("ResetAt") > 0, 10, "out of play")
            yield from until(lambda: (ball.get_actor_location() - home).length() < 1, 10, "ball home")
            take_position()
            yield from seconds(.3)
            look(ball.get_actor_location())
            yield from tap(X)
            row["dribblingAgain"] = get("Dribbling")
            look(centre + forward * spec["pitch"]["halfLengthCm"])
            yield from frames(6)
            yield from tap(RT)
            row["kickSpeed"] = round(get("Velocity").length(), 1)
            row["afterKick"] = get("Dribbling")
            result["football"] = row
            if not (row["dribbling"] and "tryck X" in row["aimLabel"] and "X Släpp · RT Sparka · LT Passa" in row["dribbleLabel"]
                    and "E Släpp · Vänsterklick Sparka" in row["keyboardLabel"] and 510 < row["passSpeed"] <= 700
                    and not row["afterPass"] and row["dribblingAgain"] and row["kickSpeed"] > 900 and not row["afterKick"]):
                problems.append(f"football: {row}")
        yield from section("football", football_part)

        # 6. the flashlight (#2827) ----------------------------------------------------------------------------------
        def flashlight_part():
            hand = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
            yield from until(lambda: hand.get_editor_property("HomeReady") and hand.get_editor_property("InventoryHud"), 20, "hand ready")
            spec, power = M["interaction"]["flashlight"], M["interaction"]["power"]
            sky = tagged("lunden:sky")
            sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                       "Hour": 23.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky.call_method("UpdateSky")
            box = tagged("carry:" + spec["id"])
            centre = u.Vector(*power["pick"]["centre"]["unreal"])
            approach = centre + u.Vector(*power["normal"]) * 95  # test_flashlight.py: in front of the hall cabinet
            approach.z = half + 4
            pawn.set_actor_location(approach, False, True)
            movement.stop_movement_immediately()
            yield from seconds(.55)
            look(centre)
            yield from seconds(.2)
            yield from tap("E")
            yield from seconds(.35)
            look(box.get_actor_location())
            yield from seconds(.2)
            yield from tap("E")
            yield from seconds(.35)
            on = lambda: hand.get_editor_property("FlashlightOn")
            held = lambda: hand.get_editor_property("Held") == hand.get_editor_property("FlashlightIndex")
            hud = hand.get_editor_property("InventoryHud")
            names = {u.SlateVisibility.HIT_TEST_INVISIBLE: "shown", u.SlateVisibility.COLLAPSED: "hidden"}

            def hints():  # [mouse hint, pad hint]
                return [names.get(hud.get_editor_property(n).get_visibility(), "other")
                        for n in ("FlashlightHint", "FlashlightPadHint")]
            cooldown = max(spec.get("cooldown", 0.0), 0.0) + .1
            row = {"taken": held(), "takenOn": on()}
            look(u.Vector(250, 169, 147))  # test_flashlight.py: the hall wall the beam lights
            yield from to_pad()
            yield from frames(3)
            row["padHints"] = hints()
            yield from tap(RT)
            row["afterRT"] = on()
            yield from seconds(cooldown)
            yield from hold(RT, .4)  # past the 0.2 s cooldown, and its release frame must not toggle again
            row["afterHeldRT"] = on()
            row["heldAfterRT"] = held()
            yield from frames(3)
            yield from shot("flashlight-pad")
            yield from to_keyboard()
            yield from frames(3)
            row["keyboardHints"] = hints()
            yield from shot("flashlight-keyboard")
            yield from seconds(cooldown)
            yield from tap("LeftMouseButton")
            row["afterClick"] = on()
            yield from seconds(cooldown)
            yield from to_pad()
            yield from frames(3)
            row["padHintsAgain"] = hints()
            yield from tap(RT)
            row["afterRTAgain"] = on()
            result["flashlight"] = row
            pad, mouse = ["hidden", "shown"], ["shown", "hidden"]
            if not (row["taken"] and row["takenOn"] and not row["afterRT"] and row["afterHeldRT"] and row["heldAfterRT"]
                    and not row["afterClick"] and row["afterRTAgain"]
                    and row["padHints"] == pad and row["keyboardHints"] == mouse and row["padHintsAgain"] == pad):
                problems.append(f"flashlight: {row}")
        yield from section("flashlight", flashlight_part)

        result["fps"] = round((u.SystemLibrary.get_frame_count() - started_frames) / max(time.monotonic() - started_at, 1), 1) if "started_at" in locals() else None
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_GAMEPAD_FEATURES " + json.dumps(result, ensure_ascii=False, default=str))
        if problems:
            raise RuntimeError("LUNDEN_GAMEPAD_FEATURES failed: " + "; ".join(problems))
        u.log("LUNDEN_GAMEPAD_FEATURES_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
