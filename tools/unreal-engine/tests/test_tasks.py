"""#2645: the daily everyday tasks (build_tasks.py) for the active local player.

Play In Editor on L_Lunden, every Lunden slot moved aside first (save_isolation):
1. Player A: the controller has BPC_LundenTasks; today's record holds three unique visible tasks for today's local day.
   The day's selection is then fixed to makeBed, washDish and snackClean (the web picks at random; a fixed set makes the
   web and Unreal pictures comparable). Real E on the ordinary L1007 bed lies down: makeBed's "Vila i en säng" is
   registered once. The window shows 0 of 3 done.
2. #2652: real E on the rumpled bed makes it (BPC_LundenBedCare, the web's bedMade): "Bädda en säng efteråt" finishes
   makeBed, which pays 15 (first). Lying down again and making the bed again register nothing more. washDish and
   snackClean (flows not ported) are completed through CompleteGoal: each task once, the statistics counter `tasks` is
   3 and the whole-set bonus 15 is paid once; repeating any goal changes nothing.
3. Byt spelare → B (the map restarts as B): B has its own fresh day; → A again: A's record is as it was.
4. ShiftDay(1): a new day, no goals, three tasks; Counts stay; makeBed again pays 3 (repeat) after a real rest and a
   real E bed making.
5. #2888, the note in the cup cabinet: it rides on the cabinet door and shows the day's set; shut, E aimed at it reaches the
   door (real E opens the cabinet); open, real E on the note opens Vardagsuppdrag over the game with the cursor. Reading made
   the hidden hall task known (not the chicken, which waits for its own discovery); Tips På shows the hints, the button
   turns them Av (kept when the window opens again from the menu) and back På; Stäng gives the game back. Discover makes
   the chicken known once; later days may then pick the hidden tasks.
#3055: the window's cards as drawn (task_cards.py): ☑ struck through and faded, ☐ plain, the tip with 💡, the done cards
   green with "✓ Utfört"; awardTask's badges "Uppdrag klart: title · +points" and "Alla uppdrag avklarade · +15" once
   (tasks-badge.png); the web half is task-cards-web.cjs.
Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_tasks [-WithRhi for pictures]
Writes Saved/Tasks2645/result.json (+ tasks-*.png with a GPU); logs LUNDEN_TASKS_TEST_OK.
"""
import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import task_cards  # noqa: E402  (#3055)

OUT = PROJECT / "Saved/Tasks2645"
OUT.mkdir(parents=True, exist_ok=True)
FOLDER = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SaveGames"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
PLAYERS = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
WINDOW = u.load_class(None, "/Game/Lunden/Tasks/WBP_LundenTasks.WBP_LundenTasks_C")
TRACE = u.TraceTypeQuery.ECC_VISIBILITY if hasattr(u.TraceTypeQuery, "ECC_VISIBILITY") else u.TraceTypeQuery.TRACE_TYPE_QUERY1
CONTRACT = json.loads((TESTS.parent / "tasks-contract.json").read_text(encoding="utf-8"))
SPOTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["rest"]["spots"]
PICK = ["makeBed", "washDish", "snackClean"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def call(name, *args):
    world = editor.get_game_world() or editor.get_editor_world()
    return LIBRARY.call_method(name, (*args, world))


def check(label, ok, **more):
    result.setdefault("checks", []).append({"check": label, "ok": bool(ok), **more})
    if not ok:
        problems.append(f"{label}: {more}")


slots = save_isolation.isolate()
first = call("ListPlayers")[2]
call("SetPlayerName", "Spelare A")
second = call("CreatePlayer", "Spelare B")
call("SelectPlayer", first)
result["players"] = {"A": first, "B": second}

world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
u.AutomationScheduler.set_latent_command_timeout(900)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        deadline = time.monotonic() + 780

        def frames(n):
            for _ in range(n):
                yield

        def until(action, reason, timeout=30):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if action():
                    return
                yield
            raise RuntimeError(reason)

        def wait(game, seconds):
            finish = u.GameplayStatics.get_time_seconds(game) + seconds
            yield from until(lambda: u.GameplayStatics.get_time_seconds(game) >= finish, "PIE stopped advancing")

        def pawn_in(old=None):
            while True:
                if time.monotonic() > deadline:
                    raise RuntimeError("no pawn")
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                pawn = pc.get_controlled_pawn() if pc else None
                if pawn and game != old:
                    yield from frames(10)
                    return game, pc
                yield

        def component(actor, name):
            return next((x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name), None)

        def record(tasks):
            saved = tasks.call_method("LoadTasks")
            get = saved.get_editor_property
            return {"day": str(get("Day")), "selected": [str(x) for x in get("Selected")], "goals": [str(x) for x in get("Goals")],
                    "done": [str(x) for x in get("Done")], "points": {str(k): int(v) for k, v in get("Points").items()},
                    "counts": {str(k): int(v) for k, v in get("Counts").items()},
                    "bonusDays": {str(k): int(v) for k, v in get("BonusDays").items()}, "bonusPoints": int(get("BonusPoints")),
                    "shown": [str(x) for x in get("Shown")], "hintsOff": bool(get("HintsOff"))}

        def fix_selection(tasks):
            """Today's selection becomes PICK through Choose (the web picks at random)."""
            if not tasks.call_method("Choose", (PICK,)):
                raise RuntimeError("Choose refused the day's set")

        def tasks_counter(pc):
            saved = component(pc, "BPC_LundenStats_C").call_method("LoadStats")
            return int(saved.get_editor_property("Counters").get("tasks", 0))

        def press_e(game, pc):
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)

        def approach_bed(game, pawn, pc, rest):
            """A walkable side of the ordinary L1007 bed that sees one of its lie spots (test_avatar_lie.py)."""
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            probed = []
            for index, spot in enumerate(SPOTS):
                if spot["kind"] != "lie" or not spot["item"].startswith("furn_bed_l1_"):
                    continue
                aim = u.Vector(*spot["aim"]["unreal"])
                for dx, dy in ((-140, 0), (0, -135), (0, 135), (-105, -70)):
                    above = aim + u.Vector(dx, dy, 0)
                    hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 130),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
                    if isinstance(hit, tuple):
                        hit = hit[-1] if hit[0] else None
                    hit = hit.to_tuple() if hit else None
                    if not hit or not hit[0] or not 310 <= hit[5].z <= 345:
                        probed.append((index, dx, dy))
                        continue
                    pawn.set_actor_location(hit[5] + u.Vector(0, 0, half + 3), False, True)
                    pawn.character_movement.stop_movement_immediately()
                    yield from wait(game, .15)
                    eye, _ = pawn.get_actor_eyes_view_point()
                    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
                    yield from wait(game, .15)
                    if rest.call_method("PickSpot") == index and not pawn.character_movement.is_falling():
                        return index
                    probed.append((index, dx, dy, "picked other"))
            raise RuntimeError(f"no approach to the L1007 bed: {probed}")

        def lie_and_rise(game, pc):
            pawn = pc.get_controlled_pawn()
            rest = component(pawn, "BPC_LundenRest_C")
            index = yield from approach_bed(game, pawn, pc, rest)
            yield from press_e(game, pc)
            yield from until(lambda: rest.get_editor_property("Spot") == index and rest.get_editor_property("Alpha") >= 1,
                             "E did not lie down in the bed")
            yield from wait(game, .5)  # two Watch periods
            yield from press_e(game, pc)
            yield from until(lambda: rest.get_editor_property("Spot") == -1, "E did not get up")
            yield from wait(game, .5)

        def make_bed(game, pc):
            """#2652: E on the rumpled bed makes it (BED_CARE.seconds) instead of lying down."""
            pawn = pc.get_controlled_pawn()
            rest, care = component(pawn, "BPC_LundenRest_C"), component(pawn, "BPC_LundenBedCare_C")
            made = care.get_editor_property("Made")
            yield from approach_bed(game, pawn, pc, rest)
            yield from press_e(game, pc)
            yield from until(lambda: care.get_editor_property("Made") == made + 1, "E did not make the bed", 10)
            if rest.get_editor_property("Spot") != -1:
                raise RuntimeError("E on the rumpled bed lay down")
            yield from wait(game, .3)

        def menu_button(pc, name):
            menu = component(pc, "BPC_LundenUI_C").get_editor_property("Menu")
            menu.call_method("Open", (False,))
            yield
            menu.get_editor_property("Ext" + name).get_editor_property("on_clicked").broadcast()
            yield from frames(3)

        def window(game, pc, cls, name):
            yield from menu_button(pc, name)
            made = [w for w in u.ObjectIterator(cls) if w.get_world() == game and w.is_in_viewport()]
            if len(made) != 1:
                raise RuntimeError(f"{name} made {len(made)} windows")
            return made[0]

        def text(w, key):
            return str(w.get_editor_property(key).get_content().get_text())

        def view(game, pc, name):
            w = yield from window(game, pc, WINDOW, "Tasks")
            shown = {"heading": text(w, "Heading"), "bonus": text(w, "Bonus"), "list": text(w, "List"),
                     "cards": task_cards.read(w)}  # (#3055: the cards as drawn)
            yield from picture(game, name)
            w.remove_from_parent()
            component(pc, "BPC_LundenUI_C").get_editor_property("Menu").call_method("Close")  # (#2652: play goes on)
            yield from frames(2)
            return shown

        def picture(game, name, wait=30):
            if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
                return
            yield from frames(wait)
            shots = PROJECT / "Saved/Screenshots/WindowsEditor"
            before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
            u.SystemLibrary.execute_console_command(game, "shot showui")
            yield from frames(60)
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                (OUT / name).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

        def switch_to(game, pc, index):
            w = yield from window(game, pc, PLAYERS, "Players")
            w.call_method("Pick", (index,))
            return (yield from pawn_in(game))

        visible = {t["id"] for t in CONTRACT["tasks"] if not t["hidden"]}

        def first_hit(game, pawn, eye, aim):
            hit = u.SystemLibrary.line_trace_single(game, eye, eye + (aim - eye) * 1.3, TRACE, False, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            fields = hit.to_tuple() if hit else None
            return fields[9] if fields and fields[0] else None

        def stand_before(game, pc, point, normal, want):
            """A floor spot in front of `point` (along `normal`) from which the view ray first meets `want`."""
            pawn = pc.get_controlled_pawn()
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            side = u.Vector(-normal.y, normal.x, 0)
            tried = []
            for far in (75, 95, 120):
                for across in (0, -35, 35, -60, 60):
                    spot = point + normal * far + side * across
                    down = u.SystemLibrary.line_trace_single(game, u.Vector(spot.x, spot.y, point.z), u.Vector(spot.x, spot.y, point.z - 260),
                                                             TRACE, False, [pawn], u.DrawDebugTrace.NONE, True)
                    if isinstance(down, tuple):
                        down = down[-1] if down[0] else None
                    down = down.to_tuple() if down else None
                    if not down or not down[0]:
                        tried.append((far, across, "no floor"))
                        continue
                    if not pawn.set_actor_location(down[5] + u.Vector(0, 0, half + 3), False, True):
                        tried.append((far, across, "blocked"))
                        continue
                    pawn.character_movement.stop_movement_immediately()
                    yield from frames(8)
                    eye = pc.player_camera_manager.get_camera_location()
                    aim = u.MathLibrary.find_look_at_rotation(eye, point)
                    pc.set_control_rotation(aim)
                    yield from frames(4)
                    hit = first_hit(game, pawn, eye, point)
                    if hit == want:
                        return aim
                    tried.append((far, across, hit.get_actor_label() if hit else None))
            raise RuntimeError(f"no place in front of {want.get_actor_label()}: {tried}")

        def photo(game, pc, name):
            if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
                return
            output = OUT / name
            output.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'HighResShot 1280x720 filename="{output.as_posix()}"', pc)
            for _ in range(240):
                if output.is_file() and output.stat().st_size > 1000:
                    break
                yield
            yield from frames(10)

        def tasks_window(game):
            made = [w for w in u.ObjectIterator(WINDOW) if w.get_world() == game and w.is_in_viewport()]
            return made[0] if len(made) == 1 else None

        def window_state(w):
            return {"heading": text(w, "Heading"), "list": text(w, "List"), "hints": text(w, "HintsState"),
                    "fromNote": bool(w.get_editor_property("FromNote"))}

        def task_note(game, pc, tasks, day):
            """5. #2888: the note in the cup cabinet, read with real E."""
            report = result.setdefault("note", {})
            note = u.GameplayStatics.get_all_actors_with_tag(game, "task-note:note")
            pick = u.GameplayStatics.get_all_actors_with_tag(game, "task-note:pick")
            grip = u.GameplayStatics.get_all_actors_with_tag(game, "coffee:cabinet")
            kitchen = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:coffee")
            check("one note, pick, cabinet grip and coffee kitchen", len(note) == len(pick) == len(grip) == len(kitchen) == 1,
                  counts=[len(note), len(pick), len(grip), len(kitchen)])
            note, pick, grip, kitchen = note[0], pick[0], grip[0], kitchen[0]
            door = note.get_attach_parent_actor()
            check("the note rides on the cup cabinet door", door is not None and door == grip.get_attach_parent_actor(),
                  door=door.get_actor_label() if door else None)
            yield from wait(game, .8)
            card = note.get_component_by_class(u.WidgetComponent).get_user_widget_object()
            lines = {"top": text(card, "Top"), "body": text(card, "Body")}
            report["card"] = lines
            # (#3158: drawCard's lines: the bold task line with ✓ when done, its goals ☑ / ☐)
            check("the card shows the day's set", lines["top"] == day and "<Task>✓ Bädda efter vilan · +3</>" in lines["body"]
                  and "☑ Vila i en säng" in lines["body"] and lines["body"].count(" · +") == 3, card=lines)
            paper = note.get_component_by_class(u.WidgetComponent)
            check("the card is lit by the room in the web's font (#3158)",
                  paper.get_material(0).get_path_name().startswith("/Game/Lunden/Tasks/M_LundenTaskPaper")
                  and paper.get_material(0).get_editor_property("shading_model") == u.MaterialShadingModel.MSM_DEFAULT_LIT
                  and card.get_editor_property("Title").get_content().get_editor_property("font").get_editor_property("font_object").get_name() == "F_LundenTaskCard",
                  material=paper.get_material(0).get_path_name())
            pawn = pc.get_controlled_pawn()
            if kitchen.get_editor_property("CabinetOpen"):
                raise RuntimeError("the cup cabinet is open at the start")
            # shut: the note lies behind the door, whose grip takes E
            centre = note.get_actor_location()
            aim = yield from stand_before(game, pc, centre, note.get_actor_forward_vector() * -1, grip)
            yield from press_e(game, pc)
            yield from frames(6)
            check("shut: real E at the note opens the cabinet", kitchen.get_editor_property("CabinetOpen")
                  and tasks_window(game) is None)
            # open: the note faces the room
            centre = note.get_actor_location()
            aim = yield from stand_before(game, pc, centre, note.get_actor_forward_vector(), pick)
            report["stand"] = str(pawn.get_actor_location())
            yield from frames(20)
            yield from photo(game, pc, "tasks-note-open-cabinet.png")
            pc.set_control_rotation(aim)
            yield from frames(3)
            yield from press_e(game, pc)
            yield from frames(8)
            w = tasks_window(game)
            check("open: real E on the note opens Vardagsuppdrag", w is not None)
            check("reading the note rustles its paper (#2888: sfx.paper)", note.get_editor_property("Papers") == 1
                  and note.get_editor_property("PaperSound").get_name() == "SW_LundenTaskPaper", papers=note.get_editor_property("Papers"))
            if w is None:
                return
            shown = window_state(w)
            r = record(tasks)
            report["opened"], report["openedRecord"] = shown, r
            check("from the note, over the game, with the cursor", shown["fromNote"] and pc.get_editor_property("show_mouse_cursor")
                  and not u.GameplayStatics.is_game_paused(game), shown=shown)
            check("reading made the hall task known, not the chicken", "tidyHall" in r["shown"] and "grillChicken" not in r["shown"]
                  and r["selected"] == PICK, record=r)
            check("tips På: the hints are shown", shown["hints"] == "På" and shown["list"].count("Tips:") == 2, shown=shown)
            yield from picture(game, "tasks-note-window.png")
            w.get_editor_property("HintsButton").get_editor_property("on_clicked").broadcast()
            yield from frames(3)
            off = window_state(w)
            report["off"] = off
            check("the button turns tips Av", off["hints"] == "Av" and "Tips:" not in off["list"] and record(tasks)["hintsOff"]
                  and not tasks.call_method("HintsOn"), shown=off)
            yield from picture(game, "tasks-note-tips-off.png")
            w.call_method("CloseTasks")
            yield from frames(3)
            check("Stäng gives the game back", tasks_window(game) is None and not pc.get_editor_property("show_mouse_cursor"))
            again = yield from window(game, pc, WINDOW, "Tasks")
            kept = window_state(again)
            report["menu"] = kept
            check("tips Av kept when the window opens from the menu", kept["hints"] == "Av" and "Tips:" not in kept["list"]
                  and not kept["fromNote"], shown=kept)
            again.get_editor_property("HintsButton").get_editor_property("on_clicked").broadcast()
            yield from frames(3)
            check("and back På", window_state(again)["hints"] == "På" and tasks.call_method("HintsOn"))
            again.remove_from_parent()
            component(pc, "BPC_LundenUI_C").get_editor_property("Menu").call_method("Close")
            yield from frames(2)
            found = [tasks.call_method("Discover", (x,)) for x in ("grillChicken", "grillChicken", "makeBed", "nothing")]
            check("Discover makes the chicken known once", found == [True, False, False, False]
                  and "grillChicken" in record(tasks)["shown"], found=found)
            picked = []
            for _ in range(20):
                tasks.call_method("ShiftDay", (1,))
                picked.append(record(tasks)["selected"])
                if any(t in sel for sel in picked for t in ("tidyHall", "grillChicken")):
                    break
            report["laterDays"] = picked
            check("a later day may pick a hidden task once known", any(t in sel for sel in picked for t in ("tidyHall", "grillChicken"))
                  and all(len(set(sel)) == 3 for sel in picked), days=picked)

        # 1. player A: today's selection, a real rest
        game, pc = yield from pawn_in()
        tasks = component(pc, "BPC_LundenTasks_C")
        check("controller has the tasks component", tasks is not None)
        today = tasks.call_method("Today")
        r = record(tasks)
        result["A-start"] = r
        check("today's record: three unique visible tasks", r["day"] == today and len(set(r["selected"])) == 3
              and set(r["selected"]) <= visible and not r["goals"] and not r["done"], record=r)
        fix_selection(tasks)
        yield from lie_and_rise(game, pc)
        r = record(tasks)
        check("a real rest in the bed registers makeBed.rest", r["goals"] == ["makeBed.rest"] and not r["done"], record=r)
        check("the same goal again is refused", not tasks.call_method("CompleteGoal", ("makeBed", "rest")))
        shown = yield from view(game, pc, "tasks-a-rest.png")
        result["A-rest-window"] = shown
        check("window after the rest", shown["heading"] == f"Dagens uppdrag · {today}" and shown["bonus"] == ""
              and "Bädda efter vilan · +15" in shown["list"] and "[x]  Vila i en säng" in shown["list"]
              and "[  ]  Bädda en säng efteråt" in shown["list"] and "Utfört" not in shown["list"], shown=shown)
        bed = next((c for c in shown["cards"] if c["title"] == "Bädda efter vilan · +15"), None)
        check("#3055: the card: ☑ struck through and faded, ☐ plain, not green, no Utfört, the tip with its bulb",
              len(shown["cards"]) == 3 and bed is not None and not bed["green"] and not bed["badge"] and not bed["fish"]
              and bed["goals"] == [{"label": "Vila i en säng", "ticked": True, "struck": True, "faded": True},
                                   {"label": "Bädda en säng efteråt", "ticked": False, "struck": False, "faded": False}]
              and bed["hint"].startswith("Tips: "), cards=shown["cards"])

        # 2. #2652: a real E bed making finishes makeBed; the other goals through CompleteGoal (flows not ported)
        yield from make_bed(game, pc)
        r = record(tasks)
        check("real E bed making finishes makeBed", sorted(r["goals"]) == ["makeBed.bed", "makeBed.rest"], record=r)
        check("makeBed paid 15 once, statistics tasks 1", r["done"] == ["makeBed"] and r["points"] == {"makeBed": 15}
              and r["counts"] == {"makeBed": 1} and tasks_counter(pc) == 1 and not r["bonusDays"], record=r)
        check("the finished task plays its pling (#2888)", tasks.get_editor_property("Plings") == 1
              and tasks.get_editor_property("PlingSound").get_name() == "SW_LundenTaskPling", plings=tasks.get_editor_property("Plings"))
        said = [str(x) for x in tasks.get_editor_property("Said")]
        check("#3055: the badge says the web's words (awardTask)", said.count("Uppdrag klart: Bädda efter vilan · +15") == 1, said=said)
        yield from picture(game, "tasks-badge.png", wait=2)  # (the badge shows 2.6 s; PIE off screen may run at 8 fps)
        yield from lie_and_rise(game, pc)
        yield from make_bed(game, pc)
        r = record(tasks)
        check("lying down and making the bed again register nothing more", len(r["goals"]) == 2 and r["done"] == ["makeBed"]
              and r["points"] == {"makeBed": 15} and tasks_counter(pc) == 1, record=r)
        check("a goal of an unselected task is refused", not tasks.call_method("CompleteGoal", ("makeSandwich", "prep")))
        check("an unknown goal is refused", not tasks.call_method("CompleteGoal", ("makeBed", "nap")))
        tasks.call_method("CompleteGoal", ("washDish", "wash"))
        tasks.call_method("CompleteGoal", ("snackClean", "crumbs"))
        again = [tasks.call_method("CompleteGoal", (t, g)) for t, g in (("washDish", "wash"), ("makeBed", "bed"))]
        r = record(tasks)
        result["A-done"] = r
        check("all three done, bonus 15 once, repeats refused", sorted(r["done"]) == sorted(PICK) and not any(again)
              and r["points"] == {"makeBed": 15, "washDish": 10, "snackClean": 10} and r["bonusDays"] == {today: 15}
              and r["bonusPoints"] == 15 and tasks_counter(pc) == 3, record=r, again=again)
        check("one pling per finished task, none for a repeat (#2888)", tasks.get_editor_property("Plings") == 3,
              plings=tasks.get_editor_property("Plings"))
        said = [str(x) for x in tasks.get_editor_property("Said")]
        check("#3055: each task's badge once, then the whole set's bonus", said[-3:] == [
            "Uppdrag klart: Diska efter dig · +10", "Uppdrag klart: Städa efter mellanmålet · +10", "Alla uppdrag avklarade · +15"]
              and said.count("Alla uppdrag avklarade · +15") == 1, said=said)
        shown = yield from view(game, pc, "tasks-a-done.png")
        result["A-done-window"] = shown
        check("window when all are done", shown["bonus"] == "Alla uppdrag avklarade · +15"
              and shown["list"].count("Utfört") == 3 and "Tips:" not in shown["list"], shown=shown)
        check("#3055: all three cards green with ✓ Utfört, every goal ☑ struck through, no tips",
              len(shown["cards"]) == 3 and all(c["green"] and c["badge"] and not c["hint"] and c["goals"]
                                               and all(x["ticked"] and x["struck"] for x in c["goals"]) for c in shown["cards"]),
              cards=shown["cards"])

        # 3. B has its own record; A's is kept across the restart
        game, pc = yield from switch_to(game, pc, 1)
        tasks = component(pc, "BPC_LundenTasks_C")
        r = record(tasks)
        check("player B: own fresh day", call("GetPlayerId") == second and r["day"] == today and len(r["selected"]) == 3
              and not r["done"] and not r["counts"], record=r)
        game, pc = yield from switch_to(game, pc, 0)
        tasks = component(pc, "BPC_LundenTasks_C")
        r = record(tasks)
        check("player A's record kept after the restart", call("GetPlayerId") == first and sorted(r["done"]) == sorted(PICK)
              and r["selected"] == PICK and r["bonusDays"] == {today: 15} and len(r["goals"]) == 4, record=r)

        # 4. the next day
        tasks.call_method("ShiftDay", (1,))
        tomorrow = tasks.call_method("Today")
        r = record(tasks)
        result["A-next-day"] = r
        check("a new day: fresh selection, no goals, counts kept", r["day"] == tomorrow != today and len(set(r["selected"])) == 3
              and not r["goals"] and not r["done"] and not r["points"] and r["counts"] == {"makeBed": 1, "washDish": 1, "snackClean": 1}
              and r["bonusDays"] == {today: 15}, record=r)
        fix_selection(tasks)
        yield from lie_and_rise(game, pc)
        yield from make_bed(game, pc)
        r = record(tasks)
        check("next day: makeBed again after a real rest pays 3", r["done"] == ["makeBed"] and r["points"] == {"makeBed": 3}
              and r["counts"]["makeBed"] == 2 and tasks_counter(pc) == 4, record=r)
        shown = yield from view(game, pc, "tasks-a-next-day.png")
        result["A-next-day-window"] = shown
        check("next day window: one of three done", shown["heading"] == f"Dagens uppdrag · {tomorrow}"
              and shown["list"].count("Utfört") == 1 and "Bädda efter vilan · +3" in shown["list"], shown=shown)
        yield from task_note(game, pc, tasks, tomorrow)

        files = sorted(f.name for f in FOLDER.glob("LundenTasks-*.sav"))
        guids = sorted(f"LundenTasks-{x.replace('-', '').upper()}.sav" for x in (first, second))
        check("one tasks slot per player", files == guids, files=files, want=guids)
        result["files"] = files
    except Exception as e:
        problems.append("PIE part: " + repr(e))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_TASKS_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_TASKS_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_TASKS_TEST_OK")
