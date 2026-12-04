"""#2614: fill five places with real E presses, select, place, take again, and restart in Unreal."""
import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/Inventory2614"
OUT.mkdir(parents=True, exist_ok=True)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
LEVEL = "L_Lunden"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/" + LEVEL)

carry = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["carry"]
ball = next(i["id"] for i in carry["items"] if i["id"].startswith("furn_basketball_"))
remote = next(i["id"] for i in carry["items"] if i["id"].startswith("furn_remote_"))
fruits = [i["id"] for i in carry["items"] if i["id"].startswith("furn_fruit_")]
u.AutomationScheduler.set_latent_command_timeout(540)


def disk():
    return u.GameplayStatics.load_game_from_slot("LundenSave", 0)


def saved_rows(save):
    return {int(i): str(item) for i, item in save.get_editor_property("InventorySlots").items()}


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "keys": carry["keys"], "checks": []}
    slots = save_isolation.isolate()
    deadline = time.monotonic() + 420
    state = {}

    def check(label, assertion, **details):
        result["checks"].append({"check": label, "ok": bool(assertion), **details})
        if not assertion:
            raise RuntimeError(f"{label}: {details}")

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Inventory test timed out")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
                if hand and hand.get_editor_property("HomeReady") and hand.get_editor_property("InventoryHud"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, camera=pc.player_camera_manager)
        if RHI:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", pc)
            sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                       "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky.call_method("UpdateSky")
        yield from settle(1.0)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def actor(tag):
        found, = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        return found

    def completely_hidden(tag, hidden):
        root, grab = actor(tag), actor("carry:" + tag)
        parts = root.get_attached_actors(recursively_include_attached_actors=True)
        return all(a.get_editor_property("hidden") == hidden for a in [root, *parts] if a != grab)

    def active():
        return state["hand"].get_editor_property("ActiveSlot")

    def snapshot():
        hand = state["hand"]
        names = hand.get_editor_property("ItemTags")
        return [str(names[n]) if n >= 0 else None for n in hand.get_editor_property("SlotItems")]

    def aim(x, y, target, floor=1.4):
        pawn, pc = state["pawn"], state["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(x, y, floor + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.5)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(state["camera"].get_camera_location(), target))
        yield from settle(0.3)

    def aimed_item():
        state["hand"].call_method("Look")
        target = state["hand"].get_editor_property("HitActor")
        return next((str(tag).removeprefix("carry:") for tag in target.tags
                     if str(tag).startswith("carry:")), None) if target else None

    def aim_at_fruit(candidates):
        for x, y in ((365, 1000), (445, 1050), (365, 1135)):
            for tag in candidates:
                yield from aim(x, y, actor("carry:" + tag).get_actor_location())
                hit = aimed_item()
                if hit in candidates:
                    return hit
        return None

    def press(key):
        game, pc = state["game"], state["pc"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from settle(0.3)

    def shot(name):
        if not RHI:
            return
        screenshots = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(screenshots.rglob("*.png"))
        u.SystemLibrary.execute_console_command(state["game"], "shot showui", state["pc"])
        while not (added := set(screenshots.rglob("*.png")) - before):
            yield from wait()
        captured = max(added, key=lambda p: p.stat().st_mtime)
        yield from settle(0.2)
        shutil.copyfile(captured, OUT / (name + ".png"))

    try:
        fixture = (TESTS / "save-v2.sav").read_bytes()
        save_isolation.slot_file().write_bytes(fixture)
        check("old file uses version 2 without an inventory", disk().get_editor_property("SaveVersion") == 2
              and not saved_rows(disk()) and b"InventorySlots" not in fixture)
        yield from play()
        initial = snapshot()
        check("a v2 held item migrates into the first place and stays held",
              initial == [ball, None, None, None, None] and active() == 0
              and disk().get_editor_property("SaveVersion") == 3 and saved_rows(disk()) == {0: ball}
              and actor(ball).get_attach_parent_actor() == state["camera"])
        moved_remote = actor(remote).get_actor_location()
        check("a v2 moved item retains its placement", (moved_remote - u.Vector(370, 1060, 48.5)).length() < 0.3)

        # Prefer banana, apple, orange and pear in the screenshot. The real trace decides which exposed
        # fruit can be taken from the bowl after each previous pickup.
        preferred = [f"furn_fruit_{index}" for index in (6, 5, 1, 3)]
        ordered = preferred + [tag for tag in fruits if tag not in preferred]
        for _ in range(4):
            candidate = yield from aim_at_fruit([tag for tag in ordered if tag not in snapshot()])
            if not candidate:
                break
            yield from press("E")
        full = snapshot()
        check("actual E presses fill all five places with distinct items",
              all(full) and len(set(full)) == 5 and full[0] == ball and all(f in fruits for f in full[1:]),
              inventory=full)
        hud = state["hand"].get_editor_property("InventoryHud")
        check("native inventory row is visible", hud.get_visibility() == u.SlateVisibility.HIT_TEST_INVISIBLE)
        yield from press("F1")
        check("F1 takes the basketball and stows the other four",
              active() == 0 and actor(ball).get_attach_parent_actor() == state["camera"]
              and all(not actor(tag).get_attach_parent_actor() for tag in full[1:]))
        yield from press("MouseScrollDown")
        check("wheel selects the next occupied place", active() == 1)
        yield from press("F3")
        check("F3 selects the third place", active() == 2)
        yield from press("F6")
        check("F6 selects the last place and its item", active() == 4
              and state["hand"].get_editor_property("HeldActor") == actor(full[4]))
        ball_parts = actor(ball).get_attached_actors(recursively_include_attached_actors=True)
        check("all meshes of stowed items are hidden while the active item is visible",
              any(part != actor("carry:" + ball) for part in ball_parts)
              and all(completely_hidden(tag, True) for tag in full[:4])
              and completely_hidden(full[4], False), basketballParts=len(ball_parts) - 1)
        yield from shot("five-places-f6")

        remaining = [tag for tag in fruits if tag not in full]
        target = yield from aim_at_fruit(remaining)
        check("the capacity check aims at another carry box", target in remaining, target=target)
        yield from press("E")
        check("targeting another carry box cannot add a sixth item", snapshot() == full, active=active())

        yield from aim(398, 985, u.Vector(460, 925, 0))
        yield from press("E")
        dropped = full[4]
        check("putting an item down clears only the active place and keeps its mesh and grab box usable",
              snapshot() == full[:4] + [None] and actor(dropped).get_attach_parent_actor() is None
              and completely_hidden(dropped, False) and actor("carry:" + dropped).get_actor_enable_collision())
        yield from press("F4")
        yield from press("MouseScrollDown")
        check("wheel wraps past the empty fifth place", active() == 0)
        yield from press("F6")
        check("the empty fifth place leaves the hand free",
              active() == 4 and state["hand"].get_editor_property("Held") == -1)
        yield from aim(398, 985, actor("carry:" + dropped).get_actor_location())
        yield from press("E")
        check("a dropped item can be taken again into the same empty place",
              snapshot() == full and completely_hidden(dropped, False)
              and not actor("carry:" + dropped).get_actor_enable_collision())
        yield from press("F2")
        check("slot order and active index reach the save", active() == 1 and
              saved_rows(disk()) == dict(enumerate(full)) and disk().get_editor_property("ActiveInventorySlot") == 1)
        yield from stop()

        yield from play()
        check("a new PIE session restores all five places and the active item", snapshot() == full and active() == 1
              and actor(full[1]).get_attach_parent_actor() == state["camera"], inventory=snapshot())
        check("all stowed meshes stay hidden after restart",
              completely_hidden(full[1], False)
              and all(completely_hidden(tag, True) for index, tag in enumerate(full) if index != 1))
        yield from shot("five-places-restart")
        u.log("LUNDEN_INVENTORY_TEST_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
