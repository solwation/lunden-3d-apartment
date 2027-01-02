"""#3122: pictures of the whole menu in Play In Editor, for the side-by-side comparison with menu-web.cjs. Nothing is saved.
Runs in the hidden whole editor (it needs a GPU), on an empty level with the world's GameMode and an isolated save:
    UnrealEditor-Cmd.exe <uproject> -ExecCmds="py <this file> [out dir]" -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=<log>
The viewport fills the editor's window (LevelEditor.ToggleImmersive); its size is in result.json, for menu-web.cjs.
For another size, the uncooked game itself on L_Lunden (it opens its start menu as a player meets it):
    UnrealEditor-Cmd.exe <uproject> -game -ForceEnablePython -ExecCmds="py <this file>" -ResX=1920 -ResY=1080 -windowed -ForceRes -RenderOffScreen …
A second argument `board` stops after the start page's full top list (#3186). Logs LUNDEN_MENU_CAPTURE <name>, then LUNDEN_MENU_CAPTURE_OK, and quits."""
import json
import re
from pathlib import Path
import sys
import time
import traceback

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Saved/MenuCapture"
OUT.mkdir(parents=True, exist_ok=True)
WORLD = json.loads((REPO / "tools/unreal-engine/world-levels.json").read_text(encoding="utf-8"))
GAME = " -game " in u.SystemLibrary.get_command_line()
EDITOR = None if GAME else u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = None if GAME else u.get_editor_subsystem(u.LevelEditorSubsystem)
BOARD = "\n".join(f"{i + 1}. {name}  ·  {value}" for i, (name, value) in enumerate((("Testspelare 1", 26), ("Testspelare 2", 21), ("Testspelare 3", 9))))
FULL_BOARD = "\n".join(f"{i + 1}. Testspelare {i + 1}  ·  {48 - 4 * i}" for i in range(10))  # #3186: more rows than 310 px hold
ONLY_BOARD = len(sys.argv) > 2 and sys.argv[2] == "board"  # [out dir] board: only the start page's top list, full and scrolled
result = {"views": []}


def frames(n):
    for _ in range(n):
        yield


def in_editor():
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    EDITOR.get_editor_world().get_world_settings().set_editor_property("default_game_mode", u.load_class(None, WORLD["gameMode"]))
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -10))
    ground.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
    ground.set_actor_scale3d(u.Vector(60, 60, 0.2))
    actors.spawn_actor_from_class(u.PlayerStart, u.Vector(0, 0, 100))
    u.SystemLibrary.execute_console_command(EDITOR.get_editor_world(), "LevelEditor.ToggleImmersive")
    yield from frames(30)
    LEVELS.editor_request_begin_play()
    until = time.monotonic() + 120
    menu = None
    while not menu:
        if time.monotonic() > until:
            raise RuntimeError("PIE gave no menu")
        yield
        game = EDITOR.get_game_world()
        pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
        ui = pc.get_component_by_class(u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")) if pc else None
        menu = ui.get_editor_property("Menu") if ui else None
    return game, pc, menu


def in_game():
    until = time.monotonic() + 240
    while time.monotonic() < until:
        yield
        found = [m for m in u.ObjectIterator(u.UserWidget) if m.get_class().get_name() == "WBP_LundenMenu_C" and m.is_in_viewport()]
        if found and found[0].get_editor_property("IsOpen"):
            yield from frames(60)
            return found[0].get_world(), found[0].get_owning_player(), found[0]
    raise RuntimeError("The game opened no start menu")


def run():
    game, pc, menu = yield from (in_game() if GAME else in_editor())
    if GAME:  # (the hidden window starts at the saved size, whatever -ResX says)
        line = u.SystemLibrary.get_command_line().lower()
        size = re.search(r"-resx=(\d+) -resy=(\d+)", line)
        u.SystemLibrary.execute_console_command(game, f"r.SetRes {size[1]}x{size[2]}w" if size else "", pc)
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", pc)
        yield from frames(60)

    def get(name):
        return menu.get_editor_property(name)

    def click(name):
        get(name).get_editor_property("on_clicked").broadcast()

    def shot(name):
        yield from frames(25)
        file = OUT / f"unreal-{name}.png"
        file.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(game, f'shot showui filename="{file.as_posix()}" -nosuffix', pc)
        end = time.monotonic() + 30
        while not file.exists() or file.stat().st_size < 1000:
            if time.monotonic() > end:
                raise RuntimeError("No picture " + name)
            yield
        yield from frames(10)
        result["views"].append(name)
        u.log(f"LUNDEN_MENU_CAPTURE {name}")

    def scrolled(holder, name):
        scroll = get(holder).get_content()
        end = scroll.get_scroll_offset_of_end()
        result[name + "ScrollEnd"] = end
        if end > 1:
            scroll.scroll_to_end()
            yield from shot(name)

    if GAME:
        yield from shot("first-time")  # a new player's: the controls over the start page
        click("BtnControlsBack")
    menu.call_method("Open", (True,))
    yield from frames(20)
    size = u.WidgetLayoutLibrary.get_viewport_size(game)
    result["viewport"] = [size.x, size.y]
    result["uiScale"] = u.WidgetLayoutLibrary.get_viewport_scale(game)
    result["startScrollEnd"] = get("MainScrollHolder").get_content().get_scroll_offset_of_end()
    yield from shot("start")
    menu.call_method("ShowBoards", ("", BOARD, ""))
    get("NameBox").set_text(u.Text("Olof"))
    yield from shot("start-online")
    menu.call_method("ShowBoards", ("", FULL_BOARD, ""))
    yield from shot("start-board")
    yield from scrolled("BoardScrollHolder", "start-board-end")
    if ONLY_BOARD:
        u.log("LUNDEN_MENU_CAPTURE_OK " + json.dumps(result))
        return
    menu.call_method("ShowBoards", ("", BOARD, ""))
    get("NameBox").set_text(u.Text(""))
    menu.call_method("UseKeys", (True,))
    get("BtnSettings").set_keyboard_focus()
    yield from shot("start-focus")
    menu.call_method("UseKeys", (False,))
    click("BtnSettings")
    yield from shot("settings")
    yield from scrolled("SettingsScrollHolder", "settings-end")
    click("BtnControls")
    yield from shot("instructions")
    yield from scrolled("ControlsScrollHolder", "instructions-end")
    click("BtnControlsBack")
    click("ExtPrivacy")
    yield from shot("privacy")
    click("BtnPrivacyBack")
    click("BtnBack")
    menu.call_method("Close")
    yield from frames(5)
    menu.call_method("Open", (False,))
    yield from shot("pause")
    yield from scrolled("MainScrollHolder", "pause-end")
    for name in ("Look", "Players", "Boards", "Stats", "Tasks", "Bestiary", "ResetHome", "Report"):
        click("Ext" + name)
        yield from shot("extension-" + name.lower())
        if get("Front").get_visibility() != u.SlateVisibility.HIDDEN:
            raise RuntimeError("The menu shows behind " + name)
        if name == "Report":  # its signed-in form, which needs the launcher
            get("Extension").get_editor_property("OfflineBox").set_visibility(u.SlateVisibility.COLLAPSED)
            get("Extension").get_editor_property("ReportBox").set_visibility(u.SlateVisibility.VISIBLE)
            yield from shot("extension-report-form")
        get("Extension").remove_from_parent()
        yield from frames(5)
        if get("Front").get_visibility() == u.SlateVisibility.HIDDEN:
            raise RuntimeError("The menu did not come back after " + name)
    u.log("LUNDEN_MENU_CAPTURE_OK " + json.dumps(result))


def start():
    saved = None if GAME else save_isolation.isolate()
    steps = run()
    state = {"ending": None, "busy": False}

    def tick(_delta):
        if state["busy"]:  # (loading a map ticks Slate from inside a step)
            return
        state["busy"] = True
        try:
            advance()
        finally:
            state["busy"] = False

    def advance():
        try:
            if state["ending"] is None:
                next(steps)
            else:
                next(state["ending"])
        except StopIteration:
            if state["ending"] is not None:
                u.unregister_slate_post_tick_callback(handle)
                (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
                leave()
                return
            finish()
        except Exception:
            u.log_error("LUNDEN_MENU_CAPTURE failed: " + traceback.format_exc())
            if state["ending"] is not None:
                u.unregister_slate_post_tick_callback(handle)
                leave()
                return
            finish()

    def leave():
        if GAME:
            u.SystemLibrary.execute_console_command(None, "quit")
        else:
            u.SystemLibrary.quit_editor()

    def finish():
        if GAME:
            state["ending"] = frames(5)
            return
        LEVELS.editor_request_end_play()
        state["ending"] = save_isolation.restore_after_play(saved, EDITOR)

    handle = u.register_slate_post_tick_callback(tick)


start()
