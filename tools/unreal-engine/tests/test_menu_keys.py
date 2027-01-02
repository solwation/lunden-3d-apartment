"""#3125: every view the menu opens takes the keyboard's and the pad's focus, and gives it back to the button it was opened from.

In PIE on L_Lunden: each menuButtons row of ui-extensions.json with a widget is opened by its button; its first control has the
focus; closing it puts the focus back on that button. Felanmälan is opened without the launcher (its ×). The keys themselves (arrows, Tab, Enter, Esc) are played by hand with
packaged-furniture/KeyShot.cs against the running game, docs/verification/3125/README.md.

Run: copy to unreal/Lunden/Content/Python/ (untracked) and run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_menu_keys.
#3408: also presses the HUD button via OnClicked and uses virtual Slate users for the keyboard and D-pad
(as test_gamepad_play.py). Captures the HUD and the two settings sections in Saved/Pause3408.
#3426: open Byt spelare with Enter and gamepad A, close with Esc and B, and capture the first focused row.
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
FIRST = {"Look": "BtnNext", "Players": "BtnPick0", "ResetHome": "BtnNo", "Boards": "BtnCross", "Medals": "BtnCross", "Stats": "CloseButton", "Tasks": "BtnCross",
         "Bestiary": "CloseButton", "Report": "OfflineClose"}
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden first")
# The helper actor exists only in this unsaved editor world and the PIE copy.
host = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.Actor, u.Vector(0, 0, -20000))
host.tags = [u.Name("test:menu-keys")]
subobjects = u.get_engine_subsystem(u.SubobjectDataSubsystem)
_, failure = subobjects.add_new_subobject(u.AddNewSubobjectParams(
    parent_handle=subobjects.k2_gather_subobject_data_for_instance(host)[0], new_class=u.WidgetInteractionComponent))
if str(failure):
    raise RuntimeError(f"Could not add the WidgetInteractionComponent: {failure}")
saved = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(300)
u.SystemLibrary.execute_console_command(editor.get_editor_world(), "LevelEditor.ToggleImmersive")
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
        hud = ui.get_editor_property("Hud")
        pause = hud.get_editor_property("BtnPause")
        w = menu.get_editor_property
        pages = w("Pages")
        helper, = u.GameplayStatics.get_all_actors_with_tag(game, "test:menu-keys")
        pad = helper.get_component_by_class(u.WidgetInteractionComponent)
        pad.activate(True)
        pad.set_editor_property("enable_hit_testing", False)
        pad.set_editor_property("interaction_source", u.WidgetInteractionSource.CUSTOM)
        out = PROJECT / "Saved/Pause3408"
        out.mkdir(parents=True, exist_ok=True)
        save = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))

        def press(name):
            key = u.Key()
            key.import_text(name)
            assert key.export_text() == name
            pad.press_key(key, False)
            pad.release_key(key)
            yield from frames(5)

        def click(button):
            button.get_editor_property("on_clicked").broadcast()

        def shot(name):
            yield from frames(15)
            path = out / (name + ".png")
            path.unlink(missing_ok=True)
            shot_deadline = min(deadline, time.monotonic() + 20)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            while not path.exists() or path.stat().st_size < 1000:
                if time.monotonic() > shot_deadline:
                    raise RuntimeError("No picture " + name)
                yield
            yield from frames(4)

        def levels_and_label():
            return [round(w(f"VolumeSlider{i}").get_value(), 3) for i in range(3)], str(w("BtnMuteLabel").get_content().get_text())

        def muted():
            return save.call_method("GetSetting", ("audio.muted", "false", game))[0] == "true"

        menu.call_method("Open", (True,))
        assert pause.get_visibility() == u.SlateVisibility.COLLAPSED
        click(w("BtnPlay"))
        yield from frames(8)
        assert pause.get_visibility() == u.SlateVisibility.VISIBLE
        assert not u.GameplayStatics.is_game_paused(game)
        yield from shot("hud")
        ui.call_method("SetMeasuring", (True,))
        pc.set_editor_property("show_mouse_cursor", True)
        click(pause)
        yield from frames(6)
        assert not hud.get_editor_property("MeasureActive")
        assert w("IsOpen") and not w("IsStart") and u.GameplayStatics.is_game_paused(game)
        assert pause.get_visibility() == u.SlateVisibility.COLLAPSED
        click(w("BtnSettings"))
        yield from frames(5)
        assert pages.get_active_widget_index() == 1
        yield from shot("settings")
        click(w("ExtStats"))
        yield from frames(5)
        stats = w("Extension")
        assert stats and stats.is_in_viewport()
        yield from shot("stats")
        click(stats.get_editor_property("CloseButton"))
        yield from frames(6)
        assert not w("Extension") and pages.get_active_widget_index() == 1 and w("IsOpen")
        for key, level in zip(("audio.master", "audio.music", "audio.effects"), (0.4, 0.65, 0.8)):
            menu.call_method("SetVolume", (key, level))
        before, label = levels_and_label()
        assert before == [0.4, 0.65, 0.8] and label == "Ljud: PÅ" and not muted(), (before, label)
        click(w("BtnMute"))
        assert muted() and levels_and_label() == (before, "Ljud: AV")
        click(w("BtnMute"))
        assert not muted() and levels_and_label() == (before, label)

        # Slate user 0 receives the focus on each page. Move the virtual user there too, as in test_gamepad_play.
        for up, down, accept, back in (("Up", "Down", "Enter", "Escape"),
                                       ("Gamepad_DPad_Up", "Gamepad_DPad_Down", "Gamepad_FaceButton_Bottom", "Gamepad_FaceButton_Right")):
            menu.call_method("ShowSettings")
            yield from frames(5)
            pad.set_focus(w("BtnQuality0"))
            yield from frames(3)
            for _ in range(4):
                yield from press(up)
                if w("ExtStats").has_any_user_focus():
                    break
            assert w("ExtStats").has_any_user_focus(), up
            w("ExtStats").set_keyboard_focus()
            yield from frames(3)
            yield from press(accept)
            view = w("Extension")
            assert view and view.is_in_viewport(), accept
            close = view.get_editor_property("CloseButton")
            assert close.has_keyboard_focus()
            pad.set_focus(close)
            yield from press(accept)
            assert pages.get_active_widget_index() == 1 and w("ExtStats").has_keyboard_focus()
            pad.set_focus(w("ExtStats"))
            for _ in range(15):
                if w("BtnMute").has_any_user_focus():
                    break
                yield from press(down)
            assert w("BtnMute").has_any_user_focus(), down
            yield from press(accept)
            assert muted() and levels_and_label() == (before, "Ljud: AV")
            if up == "Up":
                # Match Slate user 0 to the virtual user so the focus ring follows the same button.
                w("BtnMute").set_keyboard_focus()
                w("SettingsScrollHolder").get_content().scroll_widget_into_view(w("BtnMute"), False, u.DescendantScrollDestination.TOP_OR_LEFT)
                yield from shot("sound")
            yield from press(accept)
            assert not muted() and levels_and_label() == (before, label)
            yield from press(back)
            assert pages.get_active_widget_index() == 0 and w("IsOpen"), back
            pad.set_focus(w("BtnSettings"))
            yield from press(back)
            assert not w("IsOpen") and not u.GameplayStatics.is_game_paused(game)
            assert pause.get_visibility() == u.SlateVisibility.VISIBLE
            click(pause)
            yield from frames(5)
            u.log("LUNDEN_PAUSE_PATH_OK " + accept)
        u.log("LUNDEN_PAUSE_OK")
        yield from frames(5)
        menu.call_method("UseKeys", (True,))
        players = w("ExtPlayers")
        for accept, back in (("Enter", "Escape"), ("Gamepad_FaceButton_Bottom", "Gamepad_FaceButton_Right")):
            players.set_keyboard_focus()
            pad.set_focus(players)
            yield from frames(3)
            yield from press(accept)
            view = w("Extension")
            assert view and view.is_in_viewport(), accept
            first = view.get_editor_property("BtnPick0")
            assert first.has_keyboard_focus(), accept
            if accept == "Enter":
                yield from shot("players")
            pad.set_focus(first)
            yield from press(back)
            assert not w("Extension") and players.has_keyboard_focus(), back
            u.log("LUNDEN_PLAYERS_FOCUS_OK " + accept + " " + back)
        seen = {}
        for row in sorted(ROWS, key=lambda row: row["place"] == "settings"):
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
            if row["name"] == "Look":
                yield from shot("look")
            view.remove_from_parent()
            yield from frames(4)
            seen[row["name"] + " back"] = button.has_keyboard_focus()
        u.log("LUNDEN_MENU_KEYS " + json.dumps(seen))
        assert all(seen.values()), seen
        u.log("LUNDEN_MENU_KEYS_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
