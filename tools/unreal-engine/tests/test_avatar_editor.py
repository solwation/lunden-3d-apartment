"""#3425. Exercise the full-screen look menu in PIE, including keyboard and gamepad events via Slate.

Run with -WithRhi. The reference look and edits match tools/avatareditor3424browser.cjs.
The WidgetInteractionComponent exists in the unsaved test map only, as in test_menu_keys.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation
import viewport_capture

OUT = PROJECT / "Saved/AvatarEditor3425"
OUT.mkdir(parents=True, exist_ok=True)
REFERENCE = "045361100175"  # avatarLook('3424'), style 1, hairLength 4, height 175
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
MENU = "/Game/Lunden/Avatar/Looks/WBP_LundenLookMenu.WBP_LundenLookMenu_C"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden first")
host = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.Actor, u.Vector(0, 0, -20000))
host.tags = [u.Name("test:avatar-editor")]
subobjects = u.get_engine_subsystem(u.SubobjectDataSubsystem)
_, failure = subobjects.add_new_subobject(u.AddNewSubobjectParams(
    parent_handle=subobjects.k2_gather_subobject_data_for_instance(host)[0], new_class=u.WidgetInteractionComponent))
if str(failure):
    raise RuntimeError(str(failure))
saved = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(360)
u.SystemLibrary.execute_console_command(editor.get_editor_world(), "LevelEditor.ToggleImmersive")
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    deadline = time.monotonic() + 335
    checks = []

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("PIE timeout")
            yield

    def check(label, ok, detail=None):
        row = dict(check=label, ok=bool(ok), detail=detail)
        u.log("LUNDEN_EDITOR " + json.dumps(row))
        checks.append(row)
        if not ok:
            raise RuntimeError(f"{label}: {detail}")

    try:
        while True:
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            if pc and pc.get_controlled_pawn() and u.GameplayStatics.get_time_seconds(game) >= 1.5:
                break
            yield from frames(1)
        helper, = u.GameplayStatics.get_all_actors_with_tag(game, "test:avatar-editor")
        pad = helper.get_component_by_class(u.WidgetInteractionComponent)
        pad.activate(True)
        pad.set_editor_property("enable_hit_testing", False)
        pad.set_editor_property("interaction_source", u.WidgetInteractionSource.CUSTOM)
        ui = next(c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C")
        menu = ui.get_editor_property("Menu")
        store = u.get_default_object(u.load_class(None, SAVE))

        def code():
            return store.call_method("GetLookCode", (game,))

        def press(name):
            key = u.Key()
            key.import_text(name)
            if key.export_text() != name:
                raise RuntimeError("Invalid key " + name)
            pad.press_key(key, False)
            pad.release_key(key)
            yield from frames(4)

        def click(action):
            w("Btn" + action).get_editor_property("on_clicked").broadcast()

        def shot(name):
            settle = time.monotonic() + .35
            while time.monotonic() < settle:
                yield from frames(1)
            yield from frames(15)
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            while not path.exists() or path.stat().st_size < 1000:
                yield from frames(1)
            yield from frames(4)
            viewport_capture.verify(path, None)

        def open_editor():
            menu.call_method("OpenExtension", (u.load_class(None, MENU),))
            yield from frames(8)
            extension = menu.get_editor_property("Extension")
            check("look menu opens", extension and extension.is_in_viewport())
            return extension.get_editor_property

        menu.get_editor_property("NameBox").set_text(u.Text("Liv"))
        menu.get_editor_property("BtnPlay").get_editor_property("on_clicked").broadcast()
        yield from frames(10)
        name = store.call_method("GetPlayerName", (game,))
        check("entered the name Liv", name == "Liv", name)
        check("reference code", store.call_method("SetLookCode", (REFERENCE, game)) and code() == REFERENCE, code())
        yield from frames(12)
        menu.call_method("Open", (False,))
        menu.call_method("UseKeys", (True,))
        w = yield from open_editor()
        check("starts in body view", w("Tab") == 0 and w("View") == "body" and not w("History"), code())
        check("preview uses the saved look", w("Shown") == REFERENCE, w("Shown"))
        build = w("Slide_bodyBuild").get_value()
        check("legacy build follows the player name", build == 2 and code() == REFERENCE, build)
        check("paused", u.GameplayStatics.is_game_paused(game))
        # A cold start can capture grey fallback materials. The first still must
        # recover on its own, without turning the figure or changing tabs.
        colour_deadline = time.monotonic() + 9
        while w("PreviewRetry") < 7 and time.monotonic() < colour_deadline:
            yield from frames(1)
        yield from shot("body")
        target = w("AlbedoTarget")
        shirt = u.RenderingLibrary.read_render_target_pixel(game, target, w("PreviewWidth") // 2, int(w("PreviewHeight") * .40))
        check("purple shirt before any input", shirt.b > shirt.g + 10 and shirt.r > shirt.g + 10,
              [shirt.r, shirt.g, shirt.b])
        check("idle captures stopped", w("PreviewRetry") >= 7 and w("PreviewFrames") == 0, w("PreviewRetry"))
        body = w("PreviewFrame").z
        check("body framing", body > 0, body)
        pad.set_focus(w("BtnNext"))
        yield from frames(4)
        for key, tab in (("R", 1), ("Gamepad_RightShoulder", 2), ("Q", 1), ("Gamepad_LeftShoulder", 0)):
            yield from press(key)
            check(key, w("Tab") == tab, w("Tab"))
        click("Tab2")
        check("face view", w("View") == "face" and not w("ManualView"), w("View"))
        check("portrait hidden for Liv", w("BtnFace9").get_visibility() == u.SlateVisibility.COLLAPSED)
        yield from shot("face")
        face = w("PreviewFrame").z
        check("head close-up", 0 < face < body * .3, [body, face])
        start = code()
        slider = w("Slide_noseSize")
        slider.get_editor_property("on_mouse_capture_begin").broadcast()
        for value in (5, 6, 7):
            slider.get_editor_property("on_value_changed").broadcast(float(value))
        slider.get_editor_property("on_mouse_capture_end").broadcast()
        drag = code()
        check("one drag, one undo", drag != start and len(w("History")) == 1, list(w("History")))
        number = w("Number_noseSize")  # #3480
        check("the number follows the slider", number.get_value() == 88, number.get_value())
        number.get_editor_property("on_value_committed").broadcast(40., u.TextCommit.ON_ENTER)
        check("a typed number goes to the nearest step", number.get_value() == 38 and w("Slide_noseSize").get_value() == 3, number.get_value())
        number.get_editor_property("on_value_committed").broadcast(38., u.TextCommit.ON_USER_MOVED_FOCUS)
        check("one undo for a typed number", len(w("History")) == 2, list(w("History")))
        click("Undo")
        check("undo the typed number", code() == drag and number.get_value() == 88, number.get_value())
        click("Random")
        random_look = code()
        click("Reset")
        check("reset changes the look", code() != random_look)
        click("Undo")
        check("undo reset", code() == random_look)
        click("Undo")
        check("undo random", code() == drag)
        pad.set_focus(w("BtnTab2"))
        yield from frames(4)
        yield from press("Gamepad_FaceButton_Left")
        check("gamepad undoes the entire drag", code() == start and not w("History"), code())
        click("RandomFace")
        check("random face", code() != start)
        click("Undo")
        check("undo restores the reference", code() == start)
        avatar = w("PreviewAvatar")
        extension = menu.get_editor_property("Extension")
        for delta, drag, stick, angle in ((.25, 0., 1., 40.), (.016, .2, 0., 79.2)):
            extension.call_method("TurnPreview", (0.,))
            extension.call_method("PreviewInput", (delta, drag, stick))
            check("stick" if stick else "drag", abs(w("PreviewYaw") - angle) < .3, w("PreviewYaw"))
        extension.call_method("TurnPreview", (0.,))
        initial = w("PreviewYaw")
        w("TurnSlider").set_value(.72)
        yield from frames(10)
        check("turn without rebuilding", avatar and w("PreviewAvatar") == avatar and abs(w("PreviewYaw") - initial) > 60, w("PreviewYaw"))
        click("Tab1")
        yield from shot("hair-side")
        click("Tab4")
        for key, value, view in (("watch", 2, "handL"), ("ring", 8, "handR"), ("necklace", 3, "bust"), ("glasses", 2, "face")):
            w("Select_" + key).set_selected_index(value)
            yield from frames(5)
            check(key, w("PreviewView") == view, w("PreviewView"))
            if key == "watch":
                yield from shot("watch")
        yield from shot("accessories")
        click("Tab3")
        click("_shoeModel_1")
        check("shoes", w("View") == "feet", w("View"))
        yield from shot("feet")
        click("_top_2")
        check("top", w("View") == "body", w("View"))
        yield from shot("clothes")
        click("Near")
        click("_shoeModel_2")
        check("manual view stays", w("View") == "face" and w("ManualView"))
        kept = code()
        closing = menu.get_editor_property("Extension")
        click("Close")
        yield from frames(8)
        check("done keeps edits", kept != start and kept == code() and not closing.is_in_viewport(), kept)
        w = yield from open_editor()
        check("new visit clears history", not w("History") and code() == kept)
        click("Exit")
        yield from frames(5)
        u.log(f"LUNDEN_EDITOR_OK {len(checks)} checks")
    finally:
        (OUT / "checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
