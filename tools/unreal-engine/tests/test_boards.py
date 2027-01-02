"""Open the real Topplistor menu in paused L_Lunden PIE through the launcher bridge."""
import json
import os
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
BOARDS = "/Game/Lunden/UI/Boards/WBP_LundenBoards.WBP_LundenBoards_C"
MODE = os.environ.get("LUNDEN_TEST_BOARDS_MODE", "")
EVIDENCE = os.environ.get("LUNDEN_TEST_BOARDS_EVIDENCE", "")


def wait_for(predicate, seconds, description):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        result = predicate()
        if result:
            return result
        yield
    raise RuntimeError("Timed out waiting for " + description)


def read(panel, field):
    return str(panel.get_editor_property(field).get_content().get_text())


def click(panel, field):
    clicked = panel.get_editor_property(field).get_editor_property("on_clicked")
    if not clicked.is_bound():
        raise RuntimeError(field + " has no menu click handler")
    clicked.broadcast()


u.AutomationScheduler.set_latent_command_timeout(90)


@u.AutomationScheduler.add_latent_command
def run():
    if MODE not in ("online", "offline") or not EVIDENCE:
        raise RuntimeError("Use the launcher's loopback boards fixture.")
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("The composed world is required.")
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    component_class = u.load_class(None, MENU)
    panel_class = u.load_class(None, BOARDS)
    isolated = save_isolation.isolate()
    try:
        levels.editor_request_begin_play()
        world = yield from wait_for(editor.get_game_world, 35, "the native PIE world")
        controller = yield from wait_for(lambda: u.GameplayStatics.get_player_controller(world, 0), 15, "the player")
        component = controller.get_component_by_class(component_class)
        menu = yield from wait_for(lambda: component.get_editor_property("Menu"), 10, "the stock menu")
        menu.call_method("Open", (False,))

        def find():
            return [widget for widget in u.ObjectIterator(panel_class)
                    if widget.get_world() == world and widget.is_in_viewport()]

        def open_panel():
            click(menu, "ExtBoards")
            row = yield from wait_for(find, 6, "Topplistor")
            panel, = row
            return panel

        # #3122: the start and pause page has the first list itself, as the web's "Lundens topplista"
        front = lambda: ([[read(menu, f"Board{part}{i}") for part in ("Name", "Value")] for i in range(2)]  # noqa: E731
                         if MODE == "online" else read(menu, "BoardStatus"))
        listed = [["1. Åva", "26"], ["2. Bosse", "21"]] if MODE == "online" else "Topplistan är avstängd för det här besöket."
        yield from wait_for(lambda: front() == listed, 10, f"the menu's own top list (now {front()!r})")

        panel = yield from open_panel()
        # the picker's first list (nobody has points here), then the one chosen, which the view remembers
        first = [("Inga resultat ännu", "")] if MODE == "online" else [("Topplistor är inte tillgängliga offline.", "")]
        expected = [("1. Åva", "26 uppdrag"), ("2. Bosse", "21 uppdrag")] if MODE == "online" else first

        def rendered():
            shown = [i for i in range(10) if "COLLAPSED" not in str(panel.get_editor_property(f"Row{i}").get_visibility()).upper()]
            return [(read(panel, f"Name{i}"), read(panel, f"Value{i}")) for i in shown]

        def wait_for_result(description):
            try:
                yield from wait_for(lambda: rendered() == expected, 10, description)
            except RuntimeError as err:
                raise RuntimeError(f"{err}: visible labels {rendered()!r}") from err

        yield from wait_for(lambda: rendered() == first, 10, f"{MODE} Totalpoäng (now {rendered()!r})")
        picker = panel.get_editor_property("Picker")
        if MODE == "online":
            if picker.get_option_count() < 25:
                raise RuntimeError(f"The picker has {picker.get_option_count()} lists")
            picker.set_selected_option("Flest klara vardagsuppdrag")
        yield from wait_for_result(MODE + " topplistor")
        if not u.GameplayStatics.is_game_paused(world):
            raise RuntimeError("The boards extension released the underlying menu pause.")
        click(panel, "BtnCross")
        yield from wait_for(lambda: not find(), 5, "closed Topplistor")
        if not menu.get_editor_property("IsOpen") or not u.GameplayStatics.is_game_paused(world):
            raise RuntimeError("Close must return the player to the pause menu.")
        panel = yield from open_panel()
        yield from wait_for_result(MODE + " reopened topplistor")

        files = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(files.rglob("*.png"))
        u.SystemLibrary.execute_console_command(world, "shot showui", controller)
        capture = yield from wait_for(
            lambda: next((path for path in set(files.rglob("*.png")) - before if path.stat().st_size), None),
            10, "native menu screenshot")
        yield
        output = Path(EVIDENCE)
        shutil.copyfile(capture, output / f"topplistor-{MODE}.png")
        (output / f"topplistor-{MODE}.json").write_text(json.dumps({
            "mode": MODE, "first": first, "rows": expected,
            "openedFromPause": True, "closedToPause": True, "reopened": True,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_BOARDS_PIE_OK " + MODE)
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
