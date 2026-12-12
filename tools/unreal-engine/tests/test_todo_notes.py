"""#2717: the fridge's issue post-its in the ordinary game, against the launcher's real tables (-WithRhi).

The bridge directory (-LundenTodoBridge=, run-tests.ps1 -ExtraArgs) holds the tables the launcher's own code wrote for the
fixtures of tools/unreal-engine/todo-contract.json (TodoBridgeTests.WritesTheGameFixture: cached.csv = the sample list
as an offline start with a copy, published.csv = 15 issues, updated.csv = 4) and expected.json (TodoBridge.Project).
1. No table (an offline start with nothing fetched): no notes, the pick box is off and E at the notes' place opens the
   fridge as before.
2. The cached table appears during the visit: the door shows its notes (number, text, order, pågår, colour) within the
   poll; E on the notes opens the list (source "Senast hämtade ärenden", the rows, the issue links).
3. The published table replaces it while the list is open: list and door follow (12 notes: 11 + "+ 4 till …"); a row's
   button gives its issue link (NoBrowser: no browser in the test).
4. Stäng gives the game back (no cursor, W walks); the updated table (4 notes, right-aligned at the hinge) reaches the
   door; with the table gone the door is empty again.
Writes Saved/TodoNotes2717/result.json and pictures; logs LUNDEN_TODO_NOTES_PIE_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
DOOR = "/Game/Lunden/Generated/TodoNotes/WBP_LundenTodoDoor.WBP_LundenTodoDoor_C"
LIST = "/Game/Lunden/Generated/TodoNotes/WBP_LundenTodoList.WBP_LundenTodoList_C"
RESULTS = PROJECT / "Saved/TodoNotes2717"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(400)


@u.AutomationScheduler.add_latent_command
def todo_notes():
    path = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenTodoBridge=")
    if not path:
        raise RuntimeError("The test needs a dedicated -LundenTodoBridge directory (run-tests.ps1 -ExtraArgs)")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = path.replace(encoded, decoded)
    fixture = Path(path)
    if not (fixture / "todo-notes-2717-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the todo-notes-2717-fixture marker")
    current = fixture / "todo.csv"
    current.unlink(missing_ok=True)
    expected = json.loads((fixture / "expected.json").read_text(encoding="utf-8"))
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 380
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": []}
    door_cls, list_cls = u.load_class(None, DOOR), u.load_class(None, LIST)
    if not door_cls or not list_cls:
        raise RuntimeError("Build the fridge notes (build_todo_notes.py)")
    state = {}

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("letting the game run")

    def seconds(duration):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + duration
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait("letting the game time run")

    def check(label, ok, **details):
        report["checks"].append({"check": label, "ok": bool(ok), **details})
        u.log(f"LUNDEN_TODO_CHECK {label}: {bool(ok)} {json.dumps(details, ensure_ascii=False, default=str)[:700]}")
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def install(name):
        pending = current.with_suffix(".tmp")
        pending.write_bytes((fixture / (name + ".csv")).read_bytes())
        pending.replace(current)

    def label(widget, box):
        return str(widget.get_editor_property(box).get_content().get_text())

    def door_view():
        return state["holder"].get_component_by_class(u.WidgetComponent).get_user_widget_object()

    def door_notes():
        view = door_view()
        notes = []
        for i in range(12):
            note = view.get_editor_property(f"Note{i}")
            if note.get_visibility() == u.SlateVisibility.COLLAPSED:
                continue
            notes.append({"num": label(view, f"Num{i}"), "text": label(view, f"Text{i}"),
                          "progress": view.get_editor_property(f"Progress{i}").get_visibility() != u.SlateVisibility.COLLAPSED,
                          "bug": view.get_editor_property(f"Bug{i}").get_visibility() != u.SlateVisibility.COLLAPSED,
                          "star": view.get_editor_property(f"Star{i}").get_visibility() != u.SlateVisibility.COLLAPSED,
                          "angle": round(note.get_render_transform_angle(), 3)})
        return notes

    def want_door(name):
        return [{"num": f"#{n['n']}" if n["n"] else "", "text": n["text"], "progress": n["inProgress"],
                 "bug": n["kind"] == "bugg", "star": n["kind"] == "nytt", "angle": round(n["tilt"], 3)} for n in expected[name]]

    def lists():
        return [view for view in u.ObjectIterator(list_cls) if view.get_world() == state["game"] and view.is_in_viewport()]

    def list_rows(view):
        rows = []
        for i in range(12):
            if view.get_editor_property(f"Row{i}").get_visibility() == u.SlateVisibility.COLLAPSED:
                continue
            rows.append(label(view, f"RowLabel{i}"))
        return rows, list(view.get_editor_property("Links"))[:len(rows)]

    def want_rows(name):
        return ([(f"#{n['n']}   " if n["n"] else "") + n["text"] + ("   ✓ pågår" if n["inProgress"] else "") for n in expected[name]],
                [n["url"] for n in expected[name]])

    def until(condition, reason, limit=8.0):
        end = time.monotonic() + limit
        while not condition():
            if time.monotonic() > end:
                raise RuntimeError(f"{reason}: {report}")
            yield from wait(reason)

    def stand(distance=95):
        target = state["holder"].get_actor_location()  # the notes' centre (rides on the fridge door)
        report.setdefault("pickPlaces", []).append(str(state["pick"].get_actor_location()))
        pawn = state["pawn"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(u.Vector(target.x, target.y - distance, height + 5), False, True):
            raise RuntimeError("Could not stand in front of the fridge")
        pawn.character_movement.stop_movement_immediately()
        yield from frames(20)
        camera = state["pc"].player_camera_manager
        state["aim"] = u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target)
        state["pc"].set_control_rotation(state["aim"])
        yield from frames(10)

    def press_e():
        """E at the notes; the view is held on them (the desktop's real mouse can turn a -WithRhi PIE view)."""
        game, pc = state["game"], state["pc"]
        for _ in range(3):
            pc.set_control_rotation(state["aim"])
            yield from frames(1)
        pc.set_control_rotation(state["aim"])
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield from frames(1)
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from frames(4)

    def photo(name):
        """The game view alone at 1280 x 720 (HighResShot), from 60 cm in front of the notes."""
        yield from stand(60)
        output = RESULTS / (name + ".png")
        output.unlink(missing_ok=True)
        pc = state["pc"]
        view = pc.get_control_rotation()  # (held each frame: after the list the mouse may still move the view)
        report.setdefault("photoViews", {})[name] = [round(view.pitch, 2), round(view.yaw, 2)]
        u.SystemLibrary.execute_console_command(state["game"], f'HighResShot 1280x720 filename="{output.as_posix()}"', pc)
        for _ in range(240):
            pc.set_control_rotation(view)
            if output.is_file() and output.stat().st_size > 1000:
                break
            yield from wait("taking a photo")
        yield from frames(10)
        report["shots"].append(name)
        yield from stand()

    def picture(name):
        shots = PROJECT / "Saved/Screenshots/WindowsEditor"
        before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
        yield from frames(15)
        u.SystemLibrary.execute_console_command(state["game"], "shot showui")
        for _ in range(90):
            yield from wait("taking a picture")
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                break
        yield from frames(10)
        new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
        if new:
            (RESULTS / (name + ".png")).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())
            report["shots"].append(name)

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            holders = u.GameplayStatics.get_all_actors_with_tag(game, "todo-notes:notes") if pawn else []
            picks = u.GameplayStatics.get_all_actors_with_tag(game, "todo-notes:pick") if pawn else []
            if pawn and len(holders) == 1 and len(picks) == 1:
                break
            yield from wait("starting L1007 with its fridge notes")
        state.update(game=game, pawn=pawn, pc=pawn.get_controller(), holder=holders[0], pick=picks[0])
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Hour": 13.0, "Rain": 0.0, "Snow": 0.0})
            sky[0].call_method("UpdateSky")
        yield from stand()
        holder = state["holder"]
        # 1. no table: no notes, no pick, E opens the fridge door as before
        yield from seconds(1.5)
        check("no table: no notes on the door", door_notes() == [] and holder.get_editor_property("Count") == 0)
        check("no table: the pick box and its use target are off", not state["pick"].get_actor_enable_collision()
              and not state["pick"].get_attach_parent_actor().get_actor_enable_collision())
        camera = state["pc"].player_camera_manager
        eye = camera.get_camera_location()
        aim = state["pick"].get_actor_location()
        beyond = eye + (aim - eye) * 1.3  # (past the notes: what E reaches at the door)
        trace = u.SystemLibrary.line_trace_single(game, eye, beyond, u.TraceTypeQuery.ECC_VISIBILITY,
                                                 False, [state["pawn"]], u.DrawDebugTrace.NONE, True)
        if isinstance(trace, tuple):
            trace = trace[-1] if trace[0] else None
        fields = trace.to_tuple() if trace else None
        hit = fields[9] if fields and fields[0] else None
        report["emptyTrace"] = {"actor": hit.get_actor_label() if hit else None, "parent": hit.get_attach_parent_actor().get_actor_label() if hit and hit.get_attach_parent_actor() else None,
                               "fridge": holder.get_attach_parent_actor().get_actor_label(), "eye": str(eye), "aim": str(aim), "component": str(fields[10].get_name()) if fields and fields[0] else None}
        u.log(f"LUNDEN_TODO_TRACE {report['emptyTrace']}")
        fridge = holder.get_attach_parent_actor()
        opened = fridge.get_editor_property("TargetOpen") if fridge else None
        uses, changes = state["pc"].get_editor_property("HandUses"), fridge.get_editor_property("ChangeCount")
        presses = 0
        for presses in range(1, 4):  # (a press can be lost; each one is counted in the report)
            yield from press_e()
            yield from seconds(1.0)
            if fridge.get_editor_property("TargetOpen") != opened:
                break
        report["fridgePresses"] = presses
        hand = next((c for c in state["pawn"].get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"), None)
        if hand:
            held = hand.get_editor_property("HeldActor")
            report["hand"] = {"held": hand.get_editor_property("Held"), "actor": held.get_actor_label() if held else None}
        report["pawnAt"] = str(state["pawn"].get_actor_location())
        report["view"] = str(state["pc"].get_control_rotation())
        now_open = fridge.get_editor_property("TargetOpen")
        check("no table: E there opens the fridge as before, no list", now_open != opened and not lists(), before=opened, after=now_open,
              uses=state["pc"].get_editor_property("HandUses") - uses, changes=fridge.get_editor_property("ChangeCount") - changes,
              presses=presses, hand=report.get("hand"), at=report["pawnAt"], view=report["view"])
        fridge.call_method("ToggleDoor")  # (the open door swung out of the aim; shut it as the game would)
        yield from seconds(1.2)
        check("the fridge is shut again", fridge.get_editor_property("TargetOpen") == opened)
        yield from photo("unreal-fridge-empty")
        # 2. the cached table appears during the visit
        install("cached")
        yield from until(lambda: holder.get_editor_property("Count") == len(expected["cached"]), "the cached table to reach the door")
        yield from frames(5)
        shown = door_notes()
        report["doorCached"] = shown
        check("cached: the door shows the web's notes in its order", shown == want_door("cached"), shown=shown)
        check("cached: the pick box is on", state["pick"].get_actor_enable_collision())
        yield from photo("unreal-fridge-cached")
        yield from press_e()
        yield from until(lambda: len(lists()) == 1, "E to open the notes")
        view = lists()[0]
        check("the list takes the mouse", state["pc"].get_editor_property("show_mouse_cursor"))
        rows = list_rows(view)
        check("cached: the list rows and issue links", rows == want_rows("cached") and label(view, "Source").startswith("Senast hämtade ärenden"),
              rows=rows, source=label(view, "Source"))
        yield from picture("unreal-list-cached")
        # 3. a publication while the list is open
        install("published")
        yield from until(lambda: holder.get_editor_property("Count") == 12, "the published table to reach the door")
        yield from frames(5)
        rows = list_rows(view)
        check("published: the open list follows (11 + '+ 4 till …')", rows == want_rows("published")
              and label(view, "Source").startswith("Publicerade ärenden"), rows=rows, source=label(view, "Source"))
        view.set_editor_property("NoBrowser", True)
        view.get_editor_property("Row1").get_editor_property("on_clicked").broadcast()
        yield from frames(3)
        check("a row opens its issue", view.get_editor_property("LastLink") == expected["published"][1]["url"],
              link=view.get_editor_property("LastLink"))
        yield from picture("unreal-list-published")
        view.get_editor_property("Close").get_editor_property("on_clicked").broadcast()
        yield from frames(6)
        check("Stäng gives the game back", not lists() and not state["pc"].get_editor_property("show_mouse_cursor"))
        shown = door_notes()
        report["doorPublished"] = shown
        check("published: the door shows 11 notes and '+ 4 till …'", shown == want_door("published"), shown=shown)
        yield from photo("unreal-fridge-published")
        # 4. control is back; the next publication; the table gone
        start = state["pawn"].get_actor_location()
        u.SystemLibrary.execute_console_command(game, "Input.+key S 1", state["pc"])
        yield from seconds(.6)
        u.SystemLibrary.execute_console_command(game, "Input.-key S", state["pc"])
        yield from seconds(.3)
        moved = (state["pawn"].get_actor_location() - start).length()
        check("S walks after closing", moved > 20, moved=moved)
        install("updated")
        yield from until(lambda: holder.get_editor_property("Count") == len(expected["updated"]), "the updated table")
        yield from frames(5)
        shown = door_notes()
        check("updated: four notes", shown == want_door("updated"), shown=shown)
        yield from photo("unreal-fridge-updated")
        current.unlink()
        yield from until(lambda: holder.get_editor_property("Count") == 0, "the door to empty without a table")
        check("without a table the door is empty and E opens the fridge again", door_notes() == []
              and not state["pick"].get_actor_enable_collision())
        (RESULTS / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_TODO_NOTES_PIE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        current.unlink(missing_ok=True)
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
