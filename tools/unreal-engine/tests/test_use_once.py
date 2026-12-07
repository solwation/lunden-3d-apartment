"""#2917: one use press reaches BPC_LundenHand.TryUse exactly once, in Play In Editor on L_Lunden.

Before #2917 both the controller's UseDoor and BPC_LundenRest's own E read called the hand's TryUse, so one press could
act twice (at a shut tap with the dirty pan: the tap opened and the pan was washed). Now the controller's UseDoor is the
one dispatcher (the hand, then the door, then Rest.Use) and BP_LundenPlayerController.HandUses counts its TryUse calls.

1. BPC_LundenRest.Use called on its own (what its old E read did) takes nothing aimed at and counts no TryUse.
2. E on the TV remote takes it and E on its home puts it back, one TryUse each; E at the ceiling uses nothing, one TryUse.
3. E on the aimed sofa spot sits down, E while seated stands up; the pad's X does the same; one TryUse per press.
4. With the remote in the hand, E on the sofa still sits down (a full hand rests), one TryUse.
5. The left mouse on the sofa spot calls TryUse once and does not sit down (UseClick has no rest, as before #2917).

Keys go in with the console's Input.+key for one frame (it reports "just pressed" on every frame it is held).
Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_use_once
Writes Saved/UseOnce2917/result.json; logs LUNDEN_USE_ONCE_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402  #2311: start without the player's save file

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/UseOnce2917"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
R = M["spawn"]["rest"]
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
HAND = u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C")
TAKE_REMOTE = (398, 985, 1.4)  # test_hand.py: where the remote on the coffee table is in reach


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
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "steps": []}, []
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

        def tick():
            if time.monotonic() > deadline:
                raise RuntimeError("Use-once test timed out")
            yield

        def seconds(t):
            end = now() + t
            while now() < end:
                yield from tick()

        def key(name, value=1):
            command = f"Input.+key {name} {value}" if value else f"Input.-key {name}"
            u.SystemLibrary.execute_console_command(game, command, pc)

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
        rest = pawn.get_component_by_class(REST)
        hand = pawn.get_component_by_class(HAND)
        if not rest or not hand:
            raise RuntimeError(f"the player lacks its rest ({rest}) or hand ({hand})")
        try:
            pc.get_editor_property("HandUses")
        except Exception as error:
            raise RuntimeError(f"BP_LundenPlayerController has no HandUses counter: rebuild with build_player.py ({error})")

        def press(label, name="E", settle=0.5, **want):
            """One frame of `name`; returns the TryUse calls it made. `want` are checks on the state afterwards."""
            before = pc.get_editor_property("HandUses")
            key(name)
            yield from tick()
            key(name, 0)
            yield from seconds(settle)
            calls = pc.get_editor_property("HandUses") - before
            row = {"step": label, "key": name, "tryUse": calls, "held": hand.get_editor_property("Held"),
                   "spot": rest.get_editor_property("Spot")}
            ok = calls == 1
            for field, value in want.items():
                ok = ok and row[field] == value
            row["ok"] = ok
            result["steps"].append(row)
            if not ok:
                problems.append(f"{label}: {row} want tryUse 1 and {want}")

        # 2. the remote: taken and put home, one TryUse each; E at the ceiling uses nothing
        remote_n, remote_item = next((n, i) for n, i in enumerate(M["interaction"]["carry"]["items"])
                                     if i["id"].startswith("furn_remote_"))
        remote = u.GameplayStatics.get_all_actors_with_tag(game, remote_item["id"])[0]
        home = remote.get_actor_location()
        put(*TAKE_REMOTE)
        yield from seconds(0.5)
        look_at(home.to_tuple())
        yield from seconds(0.3)
        yield from press("E takes the remote", held=remote_n)
        look_at(home.to_tuple())
        yield from seconds(0.3)
        yield from press("E puts the remote home", held=-1)
        # 1. BPC_LundenRest.Use alone (what its old E read did) no longer asks the hand: aimed at the remote, nothing is taken
        look_at(home.to_tuple())
        yield from seconds(0.6)  # past the hand's repeat guard
        before = pc.get_editor_property("HandUses")
        rest.call_method("Use")
        yield from seconds(R["move"] + 0.4)
        row = {"step": "Rest.Use alone leaves the hand alone", "tryUse": pc.get_editor_property("HandUses") - before,
               "held": hand.get_editor_property("Held"), "spot": rest.get_editor_property("Spot")}
        row["ok"] = row["tryUse"] == 0 and row["held"] == -1
        result["steps"].append(row)
        if not row["ok"]:
            problems.append(f"Rest.Use asked the hand: {row}")
        if rest.get_editor_property("Spot") >= 0:
            rest.call_method("StandUp")
            yield from seconds(0.6)
        put(*TAKE_REMOTE)
        yield from seconds(0.5)
        pc.set_control_rotation(u.Rotator(roll=0, pitch=89, yaw=0))
        yield from seconds(0.3)
        yield from press("E at the ceiling", held=-1, spot=-1)
        # Not a check: the console's Input.+key held for 0.12 s (as test_furniture_rearrange.py presses) reports E as
        # pressed on several frames, so UseDoor runs more than once. A real key presses once; the hand's REPEAT and the
        # furniture hub's USE_REPEAT (#2647) absorb these injected repeats, so both guards stay.
        before = pc.get_editor_property("HandUses")
        key("E")
        yield from seconds(0.12)
        key("E", 0)
        yield from seconds(0.4)
        result["heldConsoleE"] = {"seconds": 0.12, "useDoorCalls": pc.get_editor_property("HandUses") - before,
                                  "held": hand.get_editor_property("Held")}

        # 3. the sofa with E and X; 5. the left mouse does not sit
        spots = R["spots"]
        index = next(i for i, s in enumerate(spots) if s["kind"] == "sit" and s["name"] == "soffan")
        spot = spots[index]
        aim, eye = spot["aim"]["unreal"], spot["eye"]["unreal"]
        fx, fy = math.cos(math.radians(spot["yaw"])), math.sin(math.radians(spot["yaw"]))
        floor_z = max(lv["unreal"]["floorZ"] for lv in M["plan"]["levels"] if lv["unreal"]["floorZ"] <= eye[2] - R["sitEye"])

        def before_sofa():
            put(aim[0] + fx * 120, aim[1] + fy * 120, floor_z + 6)
            yield from seconds(0.8)
            look_at(aim)
            yield from seconds(0.2)

        def look_up():
            # seated, the start view faces the coffee table; the hand comes first (src/main.js: a focused thing within
            # reach, #184, then standUp), so look up and away from the remote before getting up
            pc.set_control_rotation(u.Rotator(roll=0, pitch=80, yaw=pc.get_control_rotation().yaw))
            yield from seconds(0.3)

        for name in ("E", "Gamepad_FaceButton_Left"):
            yield from before_sofa()
            yield from press(f"{name} on the sofa sits", name, settle=R["move"] + 0.4, spot=index)
            yield from look_up()
            yield from press(f"{name} while seated stands up", name, settle=0.6, spot=-1)
        yield from before_sofa()
        yield from press("the left mouse on the sofa does not sit", "LeftMouseButton", spot=-1)

        # 4. a full hand rests: take the remote, then E on the sofa
        put(*TAKE_REMOTE)
        yield from seconds(0.5)
        look_at(home.to_tuple())
        yield from seconds(0.3)
        yield from press("E takes the remote again", held=remote_n)
        yield from before_sofa()
        yield from press("E on the sofa with the remote sits", settle=R["move"] + 0.4, spot=index, held=remote_n)
        yield from look_up()
        yield from press("E while seated with the remote stands up", settle=0.6, spot=-1, held=remote_n)

        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_USE_ONCE_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_USE_ONCE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_USE_ONCE_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
