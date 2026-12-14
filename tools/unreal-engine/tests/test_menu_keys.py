"""#3125: every view the menu opens takes the keyboard's and the pad's focus, and gives it back to the button it was opened from.

In PIE on L_Lunden: each menuButtons row of ui-extensions.json with a widget is opened by its button; its first control has the
focus; closing it puts the focus back on that button. Felanmälan is opened without the launcher (its Stäng). The keys themselves (arrows, Tab, Enter, Esc) are played by hand with
packaged-furniture/KeyShot.cs against the running game, docs/verification/3125/README.md.

Run: copy to unreal/Lunden/Content/Python/ (untracked) and run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_menu_keys.
Logs LUNDEN_MENU_KEYS_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

ROWS = [r for r in json.loads((TOOLS / "ui-extensions.json").read_text(encoding="utf-8"))["menuButtons"] if r.get("widget")]
FIRST = {"Look": "BtnNext", "Players": "BtnPick0", "ResetHome": "BtnNo", "Boards": "CloseButton", "Stats": "CloseButton", "Tasks": "CloseButton",
         "Bestiary": "CloseButton", "Report": "OfflineClose"}
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden first")
saved = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(300)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    deadline = time.monotonic() + 280
    try:
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("no pawn")
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            pawn = pc.get_controlled_pawn() if pc else None
            yield

        def frames(n):
            for _ in range(n):
                yield

        yield from frames(20)
        ui = next(c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C")
        menu = ui.get_editor_property("Menu")
        menu.call_method("Open", (False,))
        yield from frames(5)
        menu.call_method("UseKeys", (True,))
        seen = {}
        for row in ROWS:
            if row["place"] == "settings":
                menu.call_method("ShowSettings")
            yield from frames(3)
            button = menu.get_editor_property("Ext" + row["name"])
            button.set_keyboard_focus()
            yield from frames(3)
            assert button.has_keyboard_focus(), row["name"] + ": the menu's button does not take the focus"
            button.get_editor_property("on_clicked").broadcast()
            yield from frames(6)
            view = menu.get_editor_property("Extension")
            assert view and view.is_in_viewport(), row["name"]
            first = view.get_editor_property(FIRST[row["name"]])
            seen[row["name"]] = first.has_keyboard_focus()
            view.remove_from_parent()
            yield from frames(4)
            seen[row["name"] + " back"] = button.has_keyboard_focus()
        u.log("LUNDEN_MENU_KEYS " + json.dumps(seen))
        assert all(seen.values()), seen
        u.log("LUNDEN_MENU_KEYS_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
