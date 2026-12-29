"""#3430: open, navigate, cancel and commit a resolution in the real Slate menu, without desktop input.

Copy to unreal/Lunden/Content/Python and run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_resolution_menu.
Add -LundenResolutionPointer to click the same menu on an offscreen widget surface with a Slate mouse.
Uses the world's GameMode on an unsaved level and an isolated save. See Saved/Resolution3430.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
OUT = PROJECT / "Saved/Resolution3430"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
u.EditorLoadingAndSavingUtils.new_blank_map(False)
world = editor.get_editor_world()
mode = json.loads((TOOLS / "world-levels.json").read_text(encoding="utf-8"))["gameMode"]
world.get_world_settings().set_editor_property("default_game_mode", u.load_class(None, mode))
ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -10))
ground.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
ground.static_mesh_component.set_collision_profile_name("BlockAll")
ground.set_actor_scale3d(u.Vector(40, 40, 0.2))
actors.spawn_actor_from_class(u.PlayerStart, u.Vector(0, 0, 100))
host = actors.spawn_actor_from_class(u.Actor, u.Vector(0, 0, -20000))
host.tags = [u.Name("test:resolution")]
subobjects = u.get_engine_subsystem(u.SubobjectDataSubsystem)
_, failure = subobjects.add_new_subobject(u.AddNewSubobjectParams(
    parent_handle=subobjects.k2_gather_subobject_data_for_instance(host)[0], new_class=u.WidgetInteractionComponent))
if str(failure):
    raise RuntimeError(str(failure))
POINTER = "-lundenresolutionpointer" in u.SystemLibrary.get_command_line().lower()
if POINTER:
    surface = actors.spawn_actor_from_class(u.Actor, u.Vector(0, 0, 10000))
    surface.tags = [u.Name("test:resolution-surface")]
    _, failure = subobjects.add_new_subobject(u.AddNewSubobjectParams(
        parent_handle=subobjects.k2_gather_subobject_data_for_instance(surface)[0], new_class=u.WidgetComponent))
    if str(failure):
        raise RuntimeError(str(failure))
settings = u.GameUserSettings.get_game_user_settings()
original = settings.get_screen_resolution(), settings.get_fullscreen_mode(), settings.get_overall_scalability_level(), settings.is_v_sync_enabled()
saved = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(240)
u.SystemLibrary.execute_console_command(world, "LevelEditor.ToggleImmersive")
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        deadline = time.monotonic() + 120
        while True:
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            if pc and pc.get_controlled_pawn():
                break
            if time.monotonic() > deadline:
                raise RuntimeError("No PIE pawn")
            yield

        def frames(count):
            for _ in range(count):
                yield

        yield from frames(30)
        ui = next(c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C")
        menu = ui.get_editor_property("Menu")
        combo = menu.get_editor_property("ResolutionCombo")
        pages = menu.get_editor_property("Pages")
        save = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
        helper, = u.GameplayStatics.get_all_actors_with_tag(game, "test:resolution")
        pad = helper.get_component_by_class(u.WidgetInteractionComponent)
        pad.activate(True)
        pad.set_editor_property("enable_hit_testing", False)
        pad.set_editor_property("interaction_source", u.WidgetInteractionSource.CUSTOM)
        result = {}

        def shot(name):
            yield from frames(12)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            until = time.monotonic() + 20
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            while not path.exists() or path.stat().st_size < 1000:
                if time.monotonic() > until:
                    raise RuntimeError("No picture " + name)
                yield
            yield from frames(4)

        def sample(step):
            size = settings.get_screen_resolution()
            stored = [save.call_method("GetSetting", (key, "missing", game))[0] for key in ("graphics.resolution", "graphics.window")]
            row = [f"{size.x}x{size.y}", combo.get_selected_option(), str(settings.get_fullscreen_mode()), *stored]
            result[step] = {"open": combo.is_open(), "page": pages.get_active_widget_index(), "state": row}
            u.log("LUNDEN_RESOLUTION " + step + " " + json.dumps(result[step], ensure_ascii=False))
            assert pages.get_active_widget_index() == 1 and menu.get_editor_property("IsOpen"), step
            return row

        def press(name):
            key = u.Key()
            key.import_text(name)
            assert key.export_text() == name
            pad.press_key(key, False)
            pad.release_key(key)
            yield from frames(6)

        # Set the virtual desktop once. The offscreen Windows driver otherwise starts at 1280x720
        # and reports every applied size as the new desktop while playing in exclusive fullscreen.
        if "-renderoffscreen" in u.SystemLibrary.get_command_line().lower():
            u.SystemLibrary.execute_console_command(game, "r.SetRes 1920x1080w", pc)
            yield from frames(10)
        def click_button(name):
            menu.get_editor_property(name).get_editor_property("on_clicked").broadcast()

        def settings_page(start):
            if start:
                menu.call_method("OpenStart")
                if pages.get_active_widget_index() == 3:
                    click_button("BtnControlsBack")
            else:
                menu.call_method("Open", (False,))
            assert pages.get_active_widget_index() == 0
            yield from frames(5)
            assert menu.get_editor_property("IsStart") == start
            assert str(menu.get_editor_property("BtnPlayLabel").get_content().get_text()) == ("Spela" if start else "Fortsätt")
            if start:
                yield from shot("start")
            click_button("BtnSettings")
            menu.call_method("UseKeys", (True,))
            yield from frames(6)

        # The very first settings page, before Spela, must use the same list and retain the selection in pause.
        yield from settings_page(True)
        click_button("BtnWindow0")
        yield from frames(6)
        start = sample("start")
        combo.set_keyboard_focus()
        pad.set_focus(combo)
        yield from frames(6)
        yield from press("Enter")
        assert combo.is_open() and sample("start-open") == start
        yield from shot("start-open")
        yield from press("Down")
        yield from press("Enter")
        chosen = sample("start-chosen")
        assert not combo.is_open() and chosen[0] == chosen[3] == "1280x720" and chosen[1] == "1280x720  (samma format)", chosen
        click_button("BtnBack")
        yield from frames(4)
        click_button("BtnPlay")
        yield from frames(12)
        assert not menu.get_editor_property("IsOpen") and not u.GameplayStatics.is_game_paused(game)
        size = settings.get_screen_resolution()
        assert (size.x, size.y) == (1280, 720), size
        yield from settings_page(False)
        assert sample("pause-after-start") == chosen
        combo.set_keyboard_focus()
        pad.set_focus(combo)
        yield from frames(6)
        yield from press("Enter")
        yield from press("Up")
        yield from press("Enter")
        assert not combo.is_open() and sample("pause-restored") == start

        for tag, accept, up, down, cancel in (("keyboard", "Enter", "Up", "Down", "Escape"),
                                              ("pad", "Gamepad_FaceButton_Bottom", "Gamepad_DPad_Up", "Gamepad_DPad_Down", "Gamepad_FaceButton_Right")):
            menu.get_editor_property("SettingsScrollHolder").get_content().scroll_widget_into_view(
                combo, False, u.DescendantScrollDestination.CENTER)
            yield from frames(8)
            before = sample(tag)
            options = [combo.get_option_at_index(i) for i in range(combo.get_option_count())]
            result[tag]["options"] = options
            u.log("LUNDEN_RESOLUTION_OPTIONS " + json.dumps(options, ensure_ascii=False))
            assert before[1].split("  ")[0] == before[0] and len(set(options)) == len(options), before
            assert options[0] == before[1] == "1920x1080  (rekommenderad)", before
            assert "2560x1440  (samma format)" not in options
            assert options[1] == "1280x720  (samma format)", options
            for commit in (False, True):
                action = tag + ("-choose" if commit else "-cancel")
                combo.set_keyboard_focus()
                pad.set_focus(combo)
                yield from frames(4)
                yield from press(accept)
                assert sample(action + "-open") == before and combo.is_open()
                if not commit and tag == "keyboard":
                    yield from shot("open")
                yield from press(down)
                assert sample(action + "-move") == before and combo.is_open()
                yield from press(accept if commit else cancel)
                after = sample(action)
                assert not combo.is_open(), action
                if commit:
                    assert after[0] == after[3] == options[1].split("  ")[0] and after[1].split("  ")[0] == after[0], after
                else:
                    assert after == before, after
            if tag == "keyboard":
                yield from shot("selected")

            # The smaller exclusive mode must still allow returning to the desktop via the same list.
            menu.call_method("RefreshLabels")
            yield from frames(6)
            reduced = sample(tag + "-reduced")
            assert reduced[1] == "1280x720  (samma format)" and combo.get_option_at_index(0) == before[1], reduced
            combo.set_keyboard_focus()
            pad.set_focus(combo)
            yield from frames(4)
            yield from press(accept)
            assert combo.is_open()
            if tag == "keyboard":
                yield from shot("reopen")
            yield from press(up)
            assert sample(tag + "-return-move") == reduced
            yield from press(accept)
            assert sample(tag + "-restored") == before and not combo.is_open()
        if POINTER:
            # PressPointerKey routes only to WidgetComponents. Mirror the live viewport menu on a
            # 1920x1080 Slate surface; require a real hit on the original control and its OnOpening.
            before = sample("pointer")
            openings = []

            def opening():
                openings.append(True)

            event = combo.get_editor_property("on_opening")
            event.add_callable(opening)
            actor, = u.GameplayStatics.get_all_actors_with_tag(game, "test:resolution-surface")
            surface = actor.get_component_by_class(u.WidgetComponent)
            u.GameplayStatics.set_game_paused(game, False)
            actor.set_actor_hidden_in_game(False)
            actor.set_actor_location(u.Vector(0, 0, 10000), False, True)
            surface.set_visibility(True)
            surface.set_draw_size(u.Vector2D(1920, 1080))
            surface.set_tick_when_offscreen(True)
            surface.set_tickable_when_paused(True)
            surface.set_collision_profile_name("BlockAll")
            menu.get_editor_property("SettingsScrollHolder").get_content().scroll_to_start()
            surface.set_widget(menu)
            surface.set_component_tick_enabled(True)
            surface.request_render_update()
            yield from frames(10)
            pad.set_tickable_when_paused(True)
            pad.set_editor_property("enable_hit_testing", True)
            mouse = u.Key()
            mouse.import_text("LeftMouseButton")

            # Plane-local Y points left, Z up. Centre of the 456x42 box shown in start-open.png.
            def click(y):
                dest = surface.get_world_location() + u.Vector(0, 0, 540 - y)
                normal = u.Vector(100, 0, 0)
                hit = u.SystemLibrary.line_trace_single(game, dest + normal, dest - normal, u.TraceTypeQuery.ECC_VISIBILITY,
                                                       False, [], u.DrawDebugTrace.NONE, True)
                if isinstance(hit, tuple):
                    hit = hit[-1]
                assert hit and hit.to_tuple()[9] == actor, hit
                pad.set_custom_hit_result(hit)
                yield from frames(5)
                if not openings:
                    assert combo.is_hovered() and pad.is_over_interactable_widget()
                pad.press_pointer_key(mouse)
                pad.release_pointer_key(mouse)
                yield from frames(5)

            yield from click(581)
            assert sample("pointer-open") == before and combo.is_open() and openings == [True], openings
            result["pointer-open"]["openingEvents"] = len(openings)
            event.remove_callable(opening)
            # Bottom of the 42 px control, then 6 px padding and the middle of the second 29 px row.
            yield from click(581 + 21 + 49)
            after = sample("pointer-choose")
            assert not combo.is_open() and after[0] == after[3] == "1280x720" and after[1] == "1280x720  (samma format)", after
            u.log("LUNDEN_RESOLUTION_POINTER_OK")
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_RESOLUTION_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
        settings.set_screen_resolution(original[0])
        settings.set_fullscreen_mode(original[1])
        settings.set_overall_scalability_level(original[2])
        settings.set_v_sync_enabled(original[3])
