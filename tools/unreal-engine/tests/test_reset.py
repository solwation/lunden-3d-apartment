"""#2625: "Återställ hemmet" empties only the active player's home (BFL_LundenSave.ResetHome, WBP_LundenReset).

1. In the editor, two players with a home each (place, moved things, inventory, kitchen values, a look, a Lime best score
   slot and a bestiary slot): ResetHome on the test player keeps its name, id and look, empties the rest of its save and
   deletes its Lime slot; the other player's save and Lime slot, every bestiary slot and the player list (shared
   settings) stay byte for byte.
2. Play In Editor on L_Lunden as the test player: the menu's Återställ hemmet asks first; Avbryt changes nothing; with a
   shared thing the room has as ours, Återställ sends it home, the map restarts at START (the place is not saved on the
   way out) with an empty home, and the other player's save is still untouched.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_reset      (-WithRhi, with -RenderOffScreen, also saves a picture)
Writes Saved/Reset2625/result.json; logs LUNDEN_RESET_TEST_OK. Every Lunden slot is moved aside and restored.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/Reset2625"
OUT.mkdir(parents=True, exist_ok=True)
FOLDER = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SaveGames"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
KLOSSAR = u.load_class(None, "/Game/Lunden/Generated/ClubhouseBlocks/SG_LundenKlossar.SG_LundenKlossar_C")
BESTIARY = u.load_class(None, "/Game/Lunden/Bestiary/SG_LundenBestiary.SG_LundenBestiary_C")
WIDGET = u.load_class(None, "/Game/Lunden/Save/WBP_LundenReset.WBP_LundenReset_C")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []
slots = save_isolation.isolate()


def call(name, *args):
    world = editor.get_game_world() or editor.get_editor_world()
    return LIBRARY.call_method(name, (*args, world))


def check(label, ok, **more):
    result.setdefault("checks", []).append({"check": label, "ok": bool(ok), **more})
    if not ok:
        problems.append(f"{label}: {more}")


def files():
    return sorted(f.name for f in FOLDER.glob("Lunden*.sav"))


def canon(ident):
    """bestiary_store.canonical_profile: Conv_GuidToString of the parsed id (32 upper-case hex digits)."""
    return ident.replace("-", "").upper()


def slot_file(ident, legacy):
    return FOLDER / ("LundenSave.sav" if ident == legacy else f"LundenSave-{ident}.sav")


FURNISHED_KITCHEN = {"l1007.window-covering.k-1": 0.4, "coffee.beans": 12.0}


def furnish(name, look, x):
    """A lived-in home for the active player: everything RESET_KEEP does not keep is set."""
    save = call("LoadSave")
    save.set_editor_property("LookCode", look)
    save.set_editor_property("PlaceMap", "L_Lunden")
    save.set_editor_property("PlaceLocation", u.Vector(x, 200.0, 100.0))
    save.set_editor_property("PlaceRotation", u.Rotator(roll=0.0, pitch=-5.0, yaw=30.0))
    save.set_editor_property("HomeTransforms", {"L_Lunden|o0": u.Transform(location=[x, 1.0, 2.0])})
    save.set_editor_property("HandItems", {"L_Lunden": "e0"})
    save.set_editor_property("InventorySlots", {0: "o0", 2: "q1"})
    save.set_editor_property("ActiveInventorySlot", 2)
    save.set_editor_property("KitchenValues", FURNISHED_KITCHEN)
    call("WriteSave", save)
    ident = call("GetPlayerId")
    # real SaveGames: the game reads both slots at BeginPlay, and an unreadable file stops it
    best = u.GameplayStatics.create_save_game_object(KLOSSAR)
    u.GameplayStatics.save_game_to_slot(best, f"LundenKlossar-{canon(ident)}", 0)
    u.GameplayStatics.save_game_to_slot(u.GameplayStatics.create_save_game_object(BESTIARY), f"LundenBestiary-{canon(ident)}", 0)
    return ident


def emptied(save):
    return {"PlaceMap": save.get_editor_property("PlaceMap"),
            "HomeTransforms": len(save.get_editor_property("HomeTransforms")),
            "HandItems": len(save.get_editor_property("HandItems")),
            "InventorySlots": len(save.get_editor_property("InventorySlots")),
            "ActiveInventorySlot": save.get_editor_property("ActiveInventorySlot"),
            "KitchenValues": len(save.get_editor_property("KitchenValues"))}


EMPTY = {"PlaceMap": "", "HomeTransforms": 0, "HandItems": 0, "InventorySlots": 0, "ActiveInventorySlot": 0, "KitchenValues": 0}
ids = {}
try:
    first = call("ListPlayers")[2]
    call("SetPlayerName", "Andra")
    ids["other"] = first
    call("SetSetting", "mouse.sensitivity", "0.7")
    furnish("Andra", "look-andra", 300.0)
    ids["test"] = call("CreatePlayer", "Testspelare")
    call("SelectPlayer", ids["test"])
    furnish("Testspelare", "look-test", 500.0)
    legacy = first  # the first player keeps the slot LundenSave
    other_slot = slot_file(ids["other"], legacy)
    kept = {f: (FOLDER / f).read_bytes() for f in [other_slot.name, "LundenPlayers.sav", f"LundenKlossar-{canon(ids['other'])}.sav",
                                                   f"LundenBestiary-{canon(ids['other'])}.sav", f"LundenBestiary-{canon(ids['test'])}.sav"]}
    before = files()
    check("reset succeeds", call("ResetHome"))
    save = call("LoadSave")
    check("name, id and look kept", (save.get_editor_property("PlayerName"), save.get_editor_property("PlayerId"),
                                     save.get_editor_property("LookCode")) == ("Testspelare", ids["test"], "look-test"),
          name=save.get_editor_property("PlayerName"), look=save.get_editor_property("LookCode"))
    check("home emptied", emptied(save) == EMPTY, home=emptied(save))
    check("version kept", save.get_editor_property("SaveVersion") == call("CurrentVersion"))
    check("the test player's Lime best score is gone", f"LundenKlossar-{canon(ids['test'])}.sav" not in files(), files=files())
    changed = [f for f, data in kept.items() if not (FOLDER / f).exists() or (FOLDER / f).read_bytes() != data]
    check("other player, bestiaries and player list untouched", not changed, changed=changed)
    check("setting still shared", tuple(call("GetSetting", "mouse.sensitivity", "x")) == ("0.7", True))
    check("still the active player", call("ListPlayers")[2] == ids["test"] and list(call("ListPlayers")[1]) == ["Andra", "Testspelare"],
          names=list(call("ListPlayers")[1]))
    call("SelectPlayer", ids["other"])
    other = call("LoadSave")
    check("the other player's home is still there", emptied(other) == {
        "PlaceMap": "L_Lunden", "HomeTransforms": 1, "HandItems": 1, "InventorySlots": 2, "ActiveInventorySlot": 2, "KitchenValues": 2}
        and other.get_editor_property("LookCode") == "look-andra", home=emptied(other))
    call("SelectPlayer", ids["test"])
    furnish("Testspelare", "look-test", 500.0)  # lived in again for the menu part
    result["editor"] = {"ids": ids, "filesBefore": before, "filesAfter": files()}
except Exception as e:
    problems.append("editor part: " + repr(e))

world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
u.AutomationScheduler.set_latent_command_timeout(600)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        deadline = time.monotonic() + 420

        def pawn_in(old=None):
            while True:
                if time.monotonic() > deadline:
                    raise RuntimeError("no pawn")
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                pawn = pc.get_controlled_pawn() if pc else None
                if pawn and game != old:
                    for _ in range(20):
                        yield
                    return game, pc, pawn
                yield

        def component(actor, name):
            return next(x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name)

        def dialog(game, pc):
            """Opens the pause menu and clicks Återställ hemmet, as a player does; returns the dialog it made."""
            menu = component(pc, "BPC_LundenUI_C").get_editor_property("Menu")
            menu.call_method("Open", (False,))
            yield
            menu.get_editor_property("ExtResetHome").get_editor_property("on_clicked").broadcast()
            for _ in range(3):
                yield
            made = [w for w in u.ObjectIterator(WIDGET) if w.get_world() == game and w.is_in_viewport()]
            if len(made) != 1:
                raise RuntimeError(f"Återställ hemmet made {len(made)} dialogs")
            return made[0]

        def picture(game, name):
            if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
                return
            for _ in range(30):
                yield
            shots = PROJECT / "Saved/Screenshots/WindowsEditor"
            before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
            u.SystemLibrary.execute_console_command(game, "shot showui")  # with the UI, as capture_ui.py
            for _ in range(60):
                yield
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                (OUT / name).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

        game, pc, pawn = yield from pawn_in()
        check("PIE plays as the test player", call("GetPlayerId") == ids.get("test"))
        start = component(pc, "BPC_LundenSave_C")
        for _ in range(200):  # the saved place is applied (or refused) once the pawn is possessed
            if start.get_editor_property("Restored"):
                break
            yield
        starts = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.PlayerStart)]
        home = starts[0].get_actor_location() if starts else None
        # stand somewhere else and save that place: the reset must not keep it
        pawn.teleport(pawn.get_actor_location() + u.Vector(120.0, 0.0, 0.0), pawn.get_actor_rotation())
        start.call_method("SavePlace")
        moved = pawn.get_actor_location()
        other_slot = FOLDER / "LundenSave.sav"  # the other player is the first one: it keeps the slot LundenSave
        other_bytes = other_slot.read_bytes()
        things = component(pawn, "BPC_LundenSharedThings_C")
        for _ in range(600):  # Sync (5 Hz, not while the menu pauses) resolves the shared things after the hand's restore
            if things.get_editor_property("Ready"):
                break
            yield
        check("shared things ready", things.get_editor_property("Ready"))
        w = yield from dialog(game, pc)
        yield from picture(game, "reset-dialog.png")
        before = (FOLDER / f"LundenSave-{ids['test']}.sav").read_bytes()
        w.call_method("Cancel")
        for _ in range(3):
            yield
        check("Avbryt closes and changes nothing", not w.is_in_viewport()
              and (FOLDER / f"LundenSave-{ids['test']}.sav").read_bytes() == before)
        w = yield from dialog(game, pc)
        wire = list(things.get_editor_property("WireIds"))
        # the room's rows (as test_shared_things): the first thing is in our hand, the second in somebody else's
        things.call_method("Apply", (["th", wire[0], "99", "held", "1", "0"],))
        if len(wire) > 1:
            things.call_method("Apply", (["th", wire[1], "99", "held", "0", "0"],))
        before_sent = len(things.get_editor_property("Sent"))
        w.call_method("Confirm")
        sent = list(things.get_editor_property("Sent"))[before_sent:]
        check("our shared thing is sent home, nothing else", sent == [f"shared\tth\t{wire[0]}\thome"], sent=sent)
        game2, pc2, pawn2 = yield from pawn_in(game)
        for _ in range(60):
            yield
        where = pawn2.get_actor_location()
        result["pie"] = {"start": str(home), "moved": str(moved), "after": str(where)}
        stepped = home is not None and (moved - home).length() > 60.0  # the teleport may be refused by a wall
        near_start = home is not None and (where - home).length() < 150.0 and (not stepped or (where - moved).length() > 60.0)
        result["pie"]["stepped"] = stepped
        check("restarted at START, not at the place before the reset", near_start, where=str(where), start=str(home), moved=str(moved))
        save = call("LoadSave")
        home_now = emptied(save)
        home_now["PlaceMap"] = ""  # the new map saves its own place (START) every 2 s
        kitchen = {str(k): v for k, v in save.get_editor_property("KitchenValues").items()}
        result["pie"]["kitchenAfter"] = kitchen
        # the new map writes its own start values (plants, curtains, coffee) at once; none of the old home is left
        home_now["KitchenValues"] = 0 if all(kitchen.get(k) != v for k, v in FURNISHED_KITCHEN.items()) else -1
        check("the restarted home is empty", home_now == EMPTY and save.get_editor_property("PlayerName") == "Testspelare"
              and save.get_editor_property("LookCode") == "look-test", home=emptied(save))
        check("the other player's save is untouched by the menu reset", other_slot.read_bytes() == other_bytes)
        result["files"] = files()
    except Exception as e:
        problems.append("PIE part: " + repr(e))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_RESET_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_RESET_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_RESET_TEST_OK")
