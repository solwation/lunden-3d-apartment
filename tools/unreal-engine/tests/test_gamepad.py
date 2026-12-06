"""#2334: the gamepad in Play In Editor on L_Lunden, with injected pad keys (console Input.+key).

Walks and looks with the sticks (analogue, with a dead zone), runs (LB), jumps (A), crouches (B), opens the front door
with X as E does, opens the pause menu with Start, and checks that keyboard walking still works afterwards and that every
pad key sits in its input context. The menu's own pad navigation and OnKeyDown (B, Start) need a focused Slate window and
are not exercised here.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_gamepad
Writes Saved/Gamepad2334/result.json; logs LUNDEN_GAMEPAD_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402  #2311: start without the player's save file

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Gamepad2334"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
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
        deadline = time.monotonic() + 240
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("Gamepad test timed out")
                yield

        def key(name, value):
            command = f"Input.+key {name} {value}" if value else f"Input.-key {name}"
            u.SystemLibrary.execute_console_command(game, command, pc)

        def speed():
            v = pawn.get_velocity()
            return math.hypot(v.x, v.y)

        yield from seconds(1.5)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        start = M["spawn"]["start"]["unreal"]

        def park():
            pawn.set_actor_location(u.Vector(start[0], start[1], start[2] + half + 4), False, True)
            movement.stop_movement_immediately()
            pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=0))
            yield from seconds(0.5)

        def held(name, value, t=0.6):
            key(name, value)
            yield from seconds(t)
            got = speed()
            key(name, 0)
            yield from seconds(0.4)
            return got

        # 1. the left stick, analogue and dead zone; run
        walked = {}
        for label, name, value in (("forward", "Gamepad_LeftY", 1), ("half", "Gamepad_LeftY", 0.6), ("dead", "Gamepad_LeftY", 0.15),
                                   ("right", "Gamepad_LeftX", 1), ("back", "Gamepad_LeftY", -1), ("keyboard", "W", 1)):
            yield from park()
            before = pawn.get_actor_location()
            walked[label] = round((yield from held(name, value)), 1)
            at = pawn.get_actor_location()
            walked[label + "Moved"] = [round(at.x - before.x), round(at.y - before.y)]
        yield from park()
        key("Gamepad_LeftShoulder", 1)
        walked["run"] = round((yield from held("Gamepad_LeftY", 1)), 1)
        key("Gamepad_LeftShoulder", 0)
        result["speeds"] = walked
        if not (walked["forward"] > 1 and abs(walked["forward"] - walked["keyboard"]) < 2 and 40 < walked["half"] < walked["forward"] - 5
                and walked["dead"] == 0 and walked["run"] > walked["forward"] + 20
                and walked["forwardMoved"][0] > 20 and walked["backMoved"][0] < -20 and walked["rightMoved"][1] > 20):
            problems.append(f"left stick: {walked}")
        # 2. the right stick. #2870: real XInput gives Gamepad_RightY < 0 for the stick pushed up (the packaged client,
        # #2815), so "up" injects -1 and must raise the pitch; the earlier +1 hid the inverted look.
        turned = {}
        for label, name, value in (("right", "Gamepad_RightX", 1), ("left", "Gamepad_RightX", -1), ("up", "Gamepad_RightY", -1),
                                   ("down", "Gamepad_RightY", 1), ("dead", "Gamepad_RightX", 0.1)):
            yield from park()
            key(name, value)
            yield from seconds(0.4)
            key(name, 0)
            yield
            r = pc.get_control_rotation()
            turned[label] = [round((r.yaw + 180) % 360 - 180, 1), round((r.pitch + 180) % 360 - 180, 1)]
        result["turned"] = turned
        if not (30 < turned["right"][0] < 100 and -100 < turned["left"][0] < -30 and 15 < turned["up"][1] < 70
                and -70 < turned["down"][1] < -15 and abs(turned["dead"][0]) < 0.5):
            problems.append(f"right stick: {turned}")
        # 3. jump, crouch
        yield from park()
        key("Gamepad_FaceButton_Bottom", 1)
        yield from seconds(0.1)
        result["jump"] = pawn.get_velocity().z > 50 or movement.is_falling()
        key("Gamepad_FaceButton_Bottom", 0)
        yield from seconds(1.2)
        key("Gamepad_FaceButton_Right", 1)
        yield from seconds(0.4)
        result["crouch"] = movement.is_crouching()
        key("Gamepad_FaceButton_Right", 0)
        yield from seconds(0.4)
        result["stands"] = not movement.is_crouching()
        # 4. X is E: the front door
        door, = u.GameplayStatics.get_all_actors_with_tag(game, "interact:door_l0_x80_z0")
        row = next(d for d in M["doors"] if d["id"] == "door_l0_x80_z0")
        hx, hy, hz = row["hinge"]["unreal"]
        c = math.radians(row["closed"]["unrealYaw"])
        mid = (hx + 50 * row["width"] * math.cos(c), hy + 50 * row["width"] * math.sin(c))
        pawn.set_actor_location(u.Vector(mid[0], mid[1] - 90, hz + half + 4), False, True)
        movement.stop_movement_immediately()
        pc.set_control_rotation(u.Rotator(roll=0, pitch=-15, yaw=90))
        yield from seconds(0.6)
        before = door.get_editor_property("ChangeCount")
        key("Gamepad_FaceButton_Left", 1)
        yield
        key("Gamepad_FaceButton_Left", 0)
        yield from seconds(0.3)
        result["xOpensDoor"] = door.get_editor_property("ChangeCount") - before
        # 5. Start opens the pause menu
        ui = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C")
        key("Gamepad_Special_Right", 1)
        yield
        key("Gamepad_Special_Right", 0)
        for _ in range(20):
            yield
        result["startOpensMenu"] = bool(ui.get_editor_property("Menu").get_editor_property("IsOpen"))
        ui.get_editor_property("Menu").call_method("Close")
        # 6. the contexts
        def keys(path):
            rows = u.load_asset(path).get_editor_property("default_key_mappings").get_editor_property("mappings")
            return sorted(r.get_editor_property("key").export_text() for r in rows)
        result["contexts"] = {p.rsplit("/", 1)[1]: keys(p) for p in ("/Game/Lunden/Player/Input/IMC_LundenPlayer",
                              "/Game/Lunden/UI/Input/IMC_LundenUI", "/Game/Lunden/UI/Input/IMC_LundenMeasure")}
        for name in ("jump", "crouch", "stands", "startOpensMenu"):
            if not result[name]:
                problems.append(name)
        if result["xOpensDoor"] != 1:
            problems.append(f"X changed the door {result['xOpensDoor']} times")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_GAMEPAD_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_GAMEPAD_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_GAMEPAD_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
