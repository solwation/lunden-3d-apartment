"""Read the physical L1007 freezer note with stock E against launcher and installed rows (#2361)."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
WIDGET = "/Game/Lunden/Generated/ChangelogNote/WBP_LundenChangelogNote.WBP_LundenChangelogNote_C"
RESULTS = PROJECT / "Saved/ChangelogNote2361"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(125)


def first_rows(text):
    return [paragraph.splitlines() for paragraph in text.split("\n\n")[:3]]


@u.AutomationScheduler.add_latent_command
def changelog_note():
    path = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenNewsBridge=")
    if not path:
        raise RuntimeError("The test needs a dedicated -LundenNewsBridge directory")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = path.replace(encoded, decoded)
    fixture = Path(path)
    if not (fixture / "changelog-note-2361-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the changelog-note-2361-fixture marker")
    current = fixture / "changelog.csv"
    if current.exists():
        raise RuntimeError("The dedicated bridge must start empty")
    expectation = json.loads((fixture / "expected.json").read_text(encoding="utf-8"))
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 110
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "shots": {}, "samples": []}
    cls = u.load_class(None, WIDGET)
    if not cls:
        raise RuntimeError("Build the normal freezer note")

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("allowing the ordinary game to process input")

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                picks = u.GameplayStatics.get_all_actors_with_tag(game, "changelog-note:pick")
                if len(picks) == 1:
                    return game, pawn, picks[0]
            yield from wait("opening L1007 and finding its only freezer note")

    def position():
        target = pick.get_actor_location()
        # Facing south in the existing kitchen aisle, clear of the freezer collision.
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(u.Vector(target.x, target.y - 115, height + 5), False, True):
            raise RuntimeError("Could not stand at the real freezer")
        pawn.character_movement.stop_movement_immediately()
        yield from frames(22)
        camera = controller.player_camera_manager
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(8)
        eye = camera.get_camera_location()
        trace = u.SystemLibrary.line_trace_single(game, eye, target, u.TraceTypeQuery.ECC_VISIBILITY,
                                                 False, [pawn], u.DrawDebugTrace.NONE, True)
        if isinstance(trace, tuple):
            trace = trace[-1] if trace[0] else None
        fields = trace.to_tuple() if trace else None
        hit = fields[9] if fields and fields[0] else None
        if hit != pick:
            raise RuntimeError(f"The ordinary Visibility trace should pick the freezer note, hit {hit}")

    def widget_instances():
        return [view for view in u.ObjectIterator(cls) if view.get_world() == game and view.is_in_viewport()]

    def open_note(visit):
        target = pick.get_attach_parent_actor()
        before = target.get_editor_property("ChangeCount")
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
        try:
            yield from frames(1)
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)
        input_deadline = time.monotonic() + 8
        while len(widget_instances()) != 1:
            if time.monotonic() > input_deadline:
                after = target.get_editor_property("ChangeCount")
                raise RuntimeError(f"{visit}: stock E could not reopen the note (button events {before} → {after})")
            yield from wait(f"opening the note with stock E for {visit}")
        view, = widget_instances()
        if not controller.get_editor_property("show_mouse_cursor"):
            raise RuntimeError("The note must allow normal mouse reading and close")
        return view

    def read_label(view, name):
        holder = view.get_editor_property(name)
        return str(holder.get_content().get_text())

    def photo(label, with_ui=False):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        output = RESULTS / (label + ".png")
        output.unlink(missing_ok=True)
        if with_ui:
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{output.as_posix()}" -nosuffix', controller)
            wanted = None
        else:
            wanted = viewport_capture.request(game, output, controller, (1280, 720))
        while not output.is_file() or output.stat().st_size < 24:
            yield from wait(f"capturing {label}")
        report["shots"][label] = viewport_capture.verify(output, wanted)
        yield from frames(7)

    def close(view):
        button = view.get_editor_property("Close")
        clicked = button.get_editor_property("on_clicked")
        if not clicked.is_bound():
            raise RuntimeError("The note's close button has no click handler")
        clicked.broadcast()
        yield from frames(6)
        if widget_instances() or controller.get_editor_property("show_mouse_cursor"):
            raise RuntimeError("The note's close button must restore the ordinary game controls")

    def pause_at_freezer():
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 14.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        yield from position()
        yield from frames(12)

    def install(name):
        pending = current.with_suffix(".tmp")
        pending.write_bytes((fixture / (name + ".csv")).read_bytes())
        pending.replace(current)

    def walking():
        before = pawn.get_actor_location()
        u.SystemLibrary.execute_console_command(game, "Input.+key W 1", controller)
        try:
            yield from frames(15)
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key W", controller)
        moved = round((pawn.get_actor_location() - before).length(), 3)
        if moved < 10:
            raise RuntimeError(f"Ordinary W should move the player after reading, got {moved} cm")
        return moved

    def await_launcher(view, visit):
        update_deadline = time.monotonic() + 8
        while not view.get_editor_property("ReadRemote"):
            if time.monotonic() > update_deadline:
                raise RuntimeError(f"{visit}: note did not read the launcher table")
            yield from wait(f"reading launcher rows for {visit}")

    try:
        game, pawn, pick = yield from play()
        controller = pawn.get_controller()
        yield from pause_at_freezer()
        yield from photo("freezer-note")
        view = yield from open_note("cold offline")
        cold = read_label(view, "Entries")
        if read_label(view, "Source") != "Installerad ändringshistorik" or first_rows(cold) != expectation["installed"]:
            raise RuntimeError(f"Cold offline should show the installed history: {first_rows(cold)}")
        report["samples"].append({"visit": "cold-offline", "top": first_rows(cold)})
        yield from photo("installed-offline", with_ui=True)
        # A late response refreshes an already open note without losing the reading controls.
        install("with-new")
        yield from await_launcher(view, "published update")
        online = read_label(view, "Entries")
        if read_label(view, "Source") != "Publicerade ändringar" or first_rows(online) != expectation["withNew"]:
            raise RuntimeError(f"The note should show the public changelog and its new markers: {first_rows(online)}")
        report["samples"].append({"visit": "published-with-new", "top": first_rows(online)})
        rows = view.get_editor_property("Entries").get_parent()
        view.call_method("ScrollRows", (165.0,))
        yield from frames(5)
        if rows.get_scroll_offset() <= 100:
            raise RuntimeError("The note history must scroll")
        view.call_method("ScrollRows", (-165.0,))
        yield from frames(5)
        yield from photo("published-new", with_ui=True)
        yield from close(view)
        report["walkingBeforeReopenCm"] = yield from walking()
        yield from position()
        view = yield from open_note("same visit after closing and walking")
        yield from await_launcher(view, "same visit after reopening")
        if first_rows(read_label(view, "Entries")) != expectation["withNew"]:
            raise RuntimeError("Reopening in the same visit must retain its new indicators")
        report["reopenedSameVisitWithNew"] = True
        yield from close(view)

        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the first visit")
        install("cached-repeat")
        game, pawn, pick = yield from play()
        controller = pawn.get_controller()
        yield from pause_at_freezer()
        view = yield from open_note("offline after reopening the map")
        yield from await_launcher(view, "offline after reopening the map")
        cached = read_label(view, "Entries")
        if read_label(view, "Source") != "Senast hämtade ändringar" or first_rows(cached) != expectation["cachedRepeat"]:
            raise RuntimeError(f"The reopened note should use cache without repeat badges: {first_rows(cached)}")
        report["samples"].append({"visit": "cached-repeat", "top": first_rows(cached)})
        yield from photo("offline-repeat", with_ui=True)
        yield from close(view)

        report["walkingAfterCm"] = yield from walking()
        (RESULTS / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_CHANGELOG_NOTE_PIE_OK " + json.dumps(report, ensure_ascii=False))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
        current.unlink(missing_ok=True)
