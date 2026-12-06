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

OUT = PROJECT / "Saved/Tasks2645"
OUT.mkdir(parents=True, exist_ok=True)
FOLDER = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SaveGames"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
PLAYERS = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
WINDOW = u.load_class(None, "/Game/Lunden/Tasks/WBP_LundenTasks.WBP_LundenTasks_C")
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
                    "bonusDays": {str(k): int(v) for k, v in get("BonusDays").items()}, "bonusPoints": int(get("BonusPoints"))}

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
            shown = {"heading": text(w, "Heading"), "bonus": text(w, "Bonus"), "list": text(w, "List")}
            yield from picture(game, name)
            w.remove_from_parent()
            component(pc, "BPC_LundenUI_C").get_editor_property("Menu").call_method("Close")  # (#2652: play goes on)
            yield from frames(2)
            return shown

        def picture(game, name):
            if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
                return
            yield from frames(30)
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

        # 2. #2652: a real E bed making finishes makeBed; the other goals through CompleteGoal (flows not ported)
        yield from make_bed(game, pc)
        r = record(tasks)
        check("real E bed making finishes makeBed", sorted(r["goals"]) == ["makeBed.bed", "makeBed.rest"], record=r)
        check("makeBed paid 15 once, statistics tasks 1", r["done"] == ["makeBed"] and r["points"] == {"makeBed": 15}
              and r["counts"] == {"makeBed": 1} and tasks_counter(pc) == 1 and not r["bonusDays"], record=r)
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
        shown = yield from view(game, pc, "tasks-a-done.png")
        result["A-done-window"] = shown
        check("window when all are done", shown["bonus"] == "Alla uppdrag avklarade · +15"
              and shown["list"].count("Utfört") == 3 and "Tips:" not in shown["list"], shown=shown)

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
