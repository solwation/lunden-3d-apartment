"""#3347: reading the book on L_Lunden (BPC_LundenBook / WBP_LundenBook, build_book.py; src/book.js, main.js showBook),
with the book taken into the production hand and the real right mouse button.

1. BPC_LundenBook on the player; nothing shown while the hand is empty.
2. The book into the hand: a rustle (onTake) and the prompt "Högerklick: läs".
3. The right mouse button opens the spread on the title page (left the title page, right page 1, "Uppslag 1 av 7"),
   with UI-only input and the mouse shown; `read` +1 and a rustle.
4. ▶ / the keys' action turns on (pages 2 and 3), past the last spread nothing changes (no rustle); ◀ turns back.
5. × closes it: the game's input back, the prompt again. The right mouse button opens it at the same spread (`read` +2).
6. Put down, the prompt goes and the right mouse button opens nothing.

Copy to Content/Python and run with run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_book.
Pictures (shot showui) and book-report.json go to Saved/Book3347. The save profile is temporary.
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
import viewport_capture  # noqa: E402

CONTRACT = json.loads((TOOLS / "book-contract.json").read_text(encoding="utf-8"))
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Book3347"
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("Compose L_Lunden first")
    isolated = save_isolation.isolate()
    state, report = {}, {"checks": [], "pictures": []}
    deadline = time.monotonic() + 420
    OUT.mkdir(parents=True, exist_ok=True)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The book test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end, frames = u.GameplayStatics.get_time_seconds(game) + duration, 0
        while u.GameplayStatics.get_time_seconds(game) < end or frames < 4:
            frames += 1
            yield from wait()

    def check(label, ok, **details):
        report["checks"].append({"label": label, "ok": bool(ok), **{k: str(v) for k, v in details.items()}})
        if not ok:
            raise RuntimeError(f"{label}: {details}")
        u.log("LUNDEN_BOOK_CHECK " + label)

    def cv(name):
        return state["comp"].get_editor_property(name)

    def counters():
        saved = state["stats"].call_method("LoadStats")
        return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}

    def press(name):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
        yield
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        yield from seconds(0.4)

    def act(action):
        cv("Panel").set_editor_property("Action", action)
        yield from seconds(0.3)

    def shown(widget):
        return cv("Panel").get_editor_property(widget).get_visibility() not in (u.SlateVisibility.COLLAPSED, u.SlateVisibility.HIDDEN)

    def sides():
        panel = cv("Panel")
        return tuple(panel.get_editor_property(side + "Box").get_content().get_active_widget_index() for side in ("Left", "Right"))

    def info():
        return str(cv("Panel").get_editor_property("Info").get_content().get_text())

    def picture(name):
        if not RHI:
            return
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{target.as_posix()}" -nosuffix', state["pc"])
        while not (target.is_file() and target.stat().st_size > 32):
            yield from wait()
        yield from seconds(0.3)
        viewport_capture.verify(target, None)
        report["pictures"].append({"name": name, "file": str(target)})

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                comps = pawn.get_components_by_class(u.ActorComponent)
                hands = [c for c in comps if c.get_class().get_name() == "BPC_LundenHand_C"]
                books = [c for c in comps if c.get_class().get_name() == "BPC_LundenBook_C"]
                if hands and books and books[0].get_editor_property("Ready"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pc, comp=books[0],
                     stats=pc.get_component_by_class(u.load_class(None, STATS)))
        hand = hands[0]
        yield from seconds(1.0)
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                          "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky[0].call_method("UpdateSky")
        before = counters()

        # 1. nothing while the hand is empty
        check("BPC_LundenBook on the player, not reading, no prompt", not cv("Reading") and str(cv("Shown")) == "",
              reading=cv("Reading"), shown=cv("Shown"))
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        ident = next(t for t in tags if t.startswith("furn_book_"))
        book = u.GameplayStatics.get_all_actors_with_tag(game, ident)
        check("the export's book is a carry item in the level", len(book) >= 1, ident=ident, found=len(book))
        book = book[0]
        box = next((a for a in book.get_attached_actors() if isinstance(a, u.TriggerBox)), book)
        home = book.get_actor_location()
        # stand by the tray table, looking at the book (for the pictures: the room behind the panel)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(home.x + 20, home.y + 110, half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.5)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), home))
        yield from seconds(0.3)
        yield from press("RightMouseButton")
        check("the right mouse button with an empty hand opens nothing", not cv("Reading") and cv("Opens") == 0)

        # 2. into the hand
        rustles = cv("Rustles")
        hand.call_method("Take", (tags.index(ident), book, box))
        yield from seconds(0.4)
        check("taking the book rustles and shows the prompt", cv("Rustles") == rustles + 1 and str(cv("Shown")) == CONTRACT["texts"]["prompt"]
              and shown("Prompt") and not shown("PanelBox"), rustles=cv("Rustles"), shown=cv("Shown"))
        yield from picture("held")

        # 3. the right mouse button opens it on the title page
        yield from press("RightMouseButton")
        c = counters()
        check("the right mouse button opens the title page and counts read", cv("Reading") and cv("Opens") == 1
              and sides() == (0, 1) and info() == f"Uppslag 1 av {CONTRACT['spreads']}" and shown("PanelBox") and not shown("Prompt")
              and pc.get_editor_property("bShowMouseCursor") and c.get("read", 0) == before.get("read", 0) + 1
              and cv("Rustles") == rustles + 2, sides=sides(), info=info(), read=c.get("read"), rustles=cv("Rustles"))
        yield from picture("open-title")

        # 4. turning
        yield from act(2)
        check("▶ turns to pages 2 and 3", cv("Spread") == 1 and sides() == (2, 3) and info() == f"Uppslag 2 av {CONTRACT['spreads']}"
              and cv("Rustles") == rustles + 3 and cv("Reading"), spread=cv("Spread"), sides=sides())
        yield from picture("open-pages-2-3")
        for _ in range(CONTRACT["spreads"] + 1):
            yield from act(2)
        last = CONTRACT["spreads"] - 1
        blank = len(CONTRACT["pages"]) + 1
        check("past the last spread nothing turns", cv("Spread") == last and sides() == (2 * last, min(2 * last + 1, blank))
              and cv("Rustles") == rustles + 2 + last, spread=cv("Spread"), sides=sides(), rustles=cv("Rustles"))
        yield from picture("open-last")
        yield from act(1)
        check("◀ turns back", cv("Spread") == last - 1 and sides() == (2 * last - 2, 2 * last - 1), spread=cv("Spread"))

        # 5. × closes; opened again at the same spread
        yield from act(3)
        check("× closes: the game's input and the prompt back", not cv("Reading") and not pc.get_editor_property("bShowMouseCursor")
              and shown("Prompt") and not shown("PanelBox"), reading=cv("Reading"))
        yield from press("RightMouseButton")
        c = counters()
        check("opened again at the same spread, read counted again", cv("Reading") and cv("Spread") == last - 1 and cv("Opens") == 2
              and c.get("read", 0) == before.get("read", 0) + 2, spread=cv("Spread"), read=c.get("read"))
        yield from act(3)

        # 6. put down
        hand.call_method("Release", (home, book.get_actor_rotation(), True))
        yield from seconds(0.4)
        yield from press("RightMouseButton")
        check("put down: no prompt, the right mouse button opens nothing", not cv("Reading") and cv("Opens") == 2
              and str(cv("Shown")) == "" and not shown("Prompt"), opens=cv("Opens"), shown=cv("Shown"))
        report["counters"] = {k: v for k, v in counters().items() if k in ("read",)}
        u.log("LUNDEN_BOOK_OK")
    finally:
        (OUT / "book-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
