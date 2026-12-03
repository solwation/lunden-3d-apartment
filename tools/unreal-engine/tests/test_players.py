"""#2624: several players on one computer (BFL_LundenSave's player list, WBP_LundenPlayers).

1. In the editor, from the frozen version-0 save (tests/save-v0.sav) and no list: the list is made from it (one player,
   its slot stays LundenSave), a setting is shared by every player, a second player gets its own slot LundenSave-<id>,
   the same name in other case gives the same player, switching shows each player's own name and look code, a player
   cannot be removed while active, removing the other one deletes only its slot and leaves LundenSave byte for byte, and
   a new name reaches the list.
2. Play In Editor on L_Lunden: the menu's player window makes a new player and restarts the map as it; a new session
   shows the new name; the window lists both, the active one marked; Pick on the first restarts as the first player.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_players
Writes Saved/Players2624/result.json; logs LUNDEN_PLAYERS_TEST_OK. Every Lunden slot is moved aside and restored.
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

OUT = PROJECT / "Saved/Players2624"
OUT.mkdir(parents=True, exist_ok=True)
FOLDER = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SaveGames"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
WIDGET = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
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


try:
    (FOLDER / "LundenSave.sav").write_bytes((TESTS / "save-v0.sav").read_bytes())
    ids, names, active = call("ListPlayers")
    first = active
    check("list made from the old save", list(names) == ["Gammal sparfil"] and list(ids) == [first], ids=list(ids), names=list(names))
    check("first player keeps LundenSave", call("SlotName") == "LundenSave" and "LundenPlayers.sav" in files(), files=files())
    call("SetSetting", "mouse.sensitivity", "0.7")
    second = call("CreatePlayer", "Andra")
    check("second player has its own slot", f"LundenSave-{second}.sav" in files() and second != first, files=files())
    check("same name in other case is the same player", call("CreatePlayer", "ANDRA") == second)
    old_bytes = (FOLDER / "LundenSave.sav").read_bytes()
    check("select second", call("SelectPlayer", second))
    check("second's own name", call("GetPlayerName") == "Andra" and call("GetPlayerId") == second, name=call("GetPlayerName"))
    call("SetLookCode", "look-andra")
    check("setting shared", tuple(call("GetSetting", "mouse.sensitivity", "x")) == ("0.7", True))
    check("first slot untouched while second plays", (FOLDER / "LundenSave.sav").read_bytes() == old_bytes)
    call("SelectPlayer", first)
    check("first's own name and look", call("GetPlayerName") == "Gammal sparfil" and call("GetLookCode") == "v0-look-2288",
          name=call("GetPlayerName"), look=call("GetLookCode"))
    check("active player cannot be removed", not call("RemovePlayer", first))
    call("SelectPlayer", second)
    call("SetPlayerName", "Andra spelaren")
    check("rename reaches the list", list(call("ListPlayers")[1]) == ["Gammal sparfil", "Andra spelaren"], names=list(call("ListPlayers")[1]))
    call("SelectPlayer", first)
    before = (FOLDER / "LundenSave.sav").read_bytes()
    check("remove the other player", call("RemovePlayer", second) and f"LundenSave-{second}.sav" not in files()
          and (FOLDER / "LundenSave.sav").read_bytes() == before and list(call("ListPlayers")[0]) == [first]
          and list(call("ListPlayers")[1]) == ["Gammal sparfil"], files=files(), names=list(call("ListPlayers")[1]))
    result["editor"] = {"first": first, "second": second}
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
                    for _ in range(10):
                        yield
                    return game, pc
                yield

        def window(game, pc):
            """Opens the pause menu and clicks Byt spelare, as a player does; returns the window it made."""
            ui = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C")
            menu = ui.get_editor_property("Menu")
            menu.call_method("Open", (False,))
            yield
            menu.get_editor_property("ExtPlayers").get_editor_property("on_clicked").broadcast()
            for _ in range(3):
                yield
            made = [w for w in u.ObjectIterator(WIDGET) if w.get_world() == game and w.is_in_viewport()]
            if len(made) != 1:
                raise RuntimeError(f"Byt spelare made {len(made)} windows")
            return made[0]

        def labels(w):
            out = []
            for i in range(8):
                if w.get_editor_property(f"BtnPick{i}").get_visibility() == u.SlateVisibility.VISIBLE:
                    out.append(str(w.get_editor_property(f"BtnPick{i}").get_content().get_content().get_text()))
            return out

        game, pc = yield from pawn_in()
        w = yield from window(game, pc)
        check("window lists the first player", labels(w) == ["Gammal sparfil – spelar nu"], labels=labels(w))
        w.get_editor_property("NameBox").set_text(u.Text("Tredje"))
        w.call_method("AddPlayer")
        game2, pc2 = yield from pawn_in(game)
        check("restarted as the new player", call("GetPlayerName") == "Tredje", name=call("GetPlayerName"))
        w = yield from window(game2, pc2)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():  # with a GPU: a picture of the window
            for _ in range(30):
                yield
            shots = PROJECT / "Saved/Screenshots/WindowsEditor"
            before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
            u.SystemLibrary.execute_console_command(game2, "shot showui")  # with the UI, as capture_ui.py
            for _ in range(60):
                yield
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                (OUT / "players-window.png").write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())
        shown = labels(w)
        check("window lists both, the new one active", shown == ["Gammal sparfil", "Tredje – spelar nu"], labels=shown)
        w.call_method("Pick", (0,))
        game3, _ = yield from pawn_in(game2)
        check("picked the first player again", call("GetPlayerName") == "Gammal sparfil", name=call("GetPlayerName"))
        result["files"] = files()
    except Exception as e:
        problems.append("PIE part: " + repr(e))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_PLAYERS_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_PLAYERS_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_PLAYERS_TEST_OK")
