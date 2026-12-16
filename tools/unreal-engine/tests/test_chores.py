"""#2646: the day's chores shared with the other players (build_tasks.py; the web's #1976), with "Bädda efter vilan".

Play In Editor on L_Lunden, every Lunden slot moved aside first (save_isolation). The launcher's Shared rows are fed to
BPC_LundenTasks.StepShared (Manual), as the launcher's SharedRoom writes them (SharedChoresTests checks that side):
1. A welcome (`ch 3`): the game says who it is (`hi` with its 16-hex helper key, kept in the record) and has no goals.
2. A real rest (E) in the L1007 bed registers makeBed.rest as our own goal and tells the room at once.
3. The room says another player (Åsa) made the bed: "Bädda efter vilan" is done and paid once (+15, our rest counted),
   the bed goal is kept as somebody else's (Shared).
4. Repeated events change nothing: the same rows again, the same goal from a third player, and a real E on the rumpled
   bed (BedCare makes it, CompleteGoal refuses: no second reward, nothing told).
5. A new connection (`ch 4`): `hi` and our own goal (the rest) again, not Åsa's bed; the room's list then changes nothing.
6. A task done wholly by others is done for nothing (Points 0, not counted); with it the day's bonus is not paid.
   #2919: the badges of the room's word, as main.js shows them: "<name> hjälpte till med ett uppdrag" for another
   player's new goal (Åsa, Bo; "En annan spelare" without a name) and "\"<title>\" blev klart av de andra – inga poäng
   den här gången" first when the others finished a task alone; nothing for repeats or our own goals.
7. After a restart of the map the helper key and the record (Shared) are the same.
8. Rows of another day are skipped; a new day starts empty and a welcome then sends `hi` alone.
Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_chores [-WithRhi for the window pictures]
Writes Saved/Chores2646/result.json (+ chores-*.png with a GPU); logs LUNDEN_CHORES_TEST_OK.
"""
import json
from pathlib import Path
import re
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/Chores2646"
OUT.mkdir(parents=True, exist_ok=True)
WINDOW = u.load_class(None, "/Game/Lunden/Tasks/WBP_LundenTasks.WBP_LundenTasks_C")
SPOTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["rest"]["spots"]
CONTRACT = json.loads((TESTS.parent / "tasks-contract.json").read_text(encoding="utf-8"))
REWARD = {t["id"]: t["first"] for t in CONTRACT["tasks"]}
TITLE = {t["id"]: t["title"] for t in CONTRACT["tasks"]}
SHARED = CONTRACT["shared"]
HELPED = lambda name: (name or SHARED["anyone"]) + SHARED["helped"]  # main.js ghosts.onChores (#2919)
OTHERS = lambda task: SHARED["doneBefore"] + TITLE[task] + SHARED["doneAfter"]  # main.js tasks.onDoneByOthers
PICK = ["makeBed", "washDish", "snackClean"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(label, ok, **more):
    result.setdefault("checks", []).append({"check": label, "ok": bool(ok), **more})
    if not ok:
        problems.append(f"{label}: {more}")


slots = save_isolation.isolate()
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
            get = tasks.call_method("LoadTasks").get_editor_property
            return {"day": str(get("Day")), "goals": sorted(str(x) for x in get("Goals")), "done": sorted(str(x) for x in get("Done")),
                    "shared": sorted(str(x) for x in get("Shared")), "points": {str(k): int(v) for k, v in get("Points").items()},
                    "counts": {str(k): int(v) for k, v in get("Counts").items()},
                    "bonusDays": {str(k): int(v) for k, v in get("BonusDays").items()}, "key": str(get("HelperKey"))}

        def sent(tasks):
            return [str(x) for x in tasks.get_editor_property("SentShared")]

        def stats_tasks(pc):
            saved = component(pc, "BPC_LundenStats_C").call_method("LoadStats")
            return int(saved.get_editor_property("Counters").get("tasks", 0))

        def press_e(game, pc):
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)

        def approach_bed(game, pawn, pc, rest):
            """A walkable side of the ordinary L1007 bed that sees one of its lie spots (test_tasks.py)."""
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
            yield from wait(game, .5)
            yield from press_e(game, pc)
            yield from until(lambda: rest.get_editor_property("Spot") == -1, "E did not get up")
            yield from wait(game, .5)

        def make_bed(game, pc):
            pawn = pc.get_controlled_pawn()
            rest, care = component(pawn, "BPC_LundenRest_C"), component(pawn, "BPC_LundenBedCare_C")
            made = care.get_editor_property("Made")
            yield from approach_bed(game, pawn, pc, rest)
            yield from press_e(game, pc)
            yield from until(lambda: care.get_editor_property("Made") == made + 1, "E did not make the bed", 10)
            yield from wait(game, .3)

        def said(tasks):
            return [str(x) for x in tasks.get_editor_property("Said")]

        def badge(tasks):
            w = tasks.get_editor_property("Badge")
            if not w or not w.is_in_viewport() or w.get_visibility() != u.SlateVisibility.HIT_TEST_INVISIBLE:
                return None
            return str(tasks.get_editor_property("BadgeText"))

        def shot(game, name):
            if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
                return
            shots = PROJECT / "Saved/Screenshots/WindowsEditor"
            before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
            u.SystemLibrary.execute_console_command(game, "shot showui")
            yield from frames(20)
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                (OUT / name).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

        def view(game, pc, name):
            menu = component(pc, "BPC_LundenUI_C").get_editor_property("Menu")
            menu.call_method("Open", (False,))
            yield
            menu.get_editor_property("ExtTasks").get_editor_property("on_clicked").broadcast()
            yield from frames(3)
            made = [w for w in u.ObjectIterator(WINDOW) if w.get_world() == game and w.is_in_viewport()]
            if len(made) != 1:
                raise RuntimeError(f"the tasks window made {len(made)} windows")
            w = made[0]
            shown = {k: str(w.get_editor_property(k).get_content().get_text()) for k in ("Heading", "Bonus", "List")}
            if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
                yield from frames(30)
                shots = PROJECT / "Saved/Screenshots/WindowsEditor"
                before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
                u.SystemLibrary.execute_console_command(game, "shot showui")
                yield from frames(60)
                new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
                if new:
                    (OUT / name).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())
            w.remove_from_parent()
            menu.call_method("Close")
            yield from frames(2)
            return shown

        # 1. a welcome: who we are
        game, pc = yield from pawn_in()
        tasks = component(pc, "BPC_LundenTasks_C")
        if not tasks.call_method("Choose", (PICK,)):
            raise RuntimeError("Choose refused the day's set")
        tasks.call_method("SetManual", (True,))
        today = str(tasks.call_method("Today"))
        r = record(tasks)
        key = r["key"]
        check("the helper key: 16 hex digits in the record", re.fullmatch(r"[0-9a-f]{16}", key) is not None, key=key)
        tasks.call_method("StepShared", ("ch\t3",))
        check("a welcome says hi with the key, no goals yet", sent(tasks) == [f"shared\tch\thi\t{key}"], sent=sent(tasks))
        base_stats = stats_tasks(pc)

        # 2. a real rest: our own goal, told at once
        yield from lie_and_rise(game, pc)
        r = record(tasks)
        check("a real rest registers makeBed.rest as our own", r["goals"] == ["makeBed.rest"] and not r["shared"], record=r)
        check("and tells the room", sent(tasks)[-1:] == [f"shared\tch\tg\t{key}\t{today}\tmakeBed\trest"], sent=sent(tasks))
        result["view-rest"] = yield from view(game, pc, "chores-1-rest.png")

        # 3. Åsa made the bed: the task is done and paid once
        packet = f"ch\t3\ncg\t1\t{today}\tmakeBed\tbed\t0\tÅsa"
        tasks.call_method("StepShared", (packet,))
        r = record(tasks)
        check("Åsa's bed finishes Bädda efter vilan, paid once for our rest",
              r["goals"] == ["makeBed.bed", "makeBed.rest"] and r["done"] == ["makeBed"] and r["shared"] == ["makeBed.bed"]
              and r["points"].get("makeBed") == REWARD["makeBed"] and r["counts"].get("makeBed") == 1, record=r)
        check("counted once in the statistics", stats_tasks(pc) == base_stats + 1, stats=stats_tasks(pc), base=base_stats)
        check("Åsa is noted as a helper", "Åsa" in [str(x) for x in tasks.get_editor_property("HelpedBy")])
        check("#2919: the badge says Åsa helped", said(tasks) == [HELPED("Åsa")] and badge(tasks) == HELPED("Åsa"),
              said=said(tasks), badge=badge(tasks))
        result["view-done"] = yield from view(game, pc, "chores-2-done.png")
        told = len(sent(tasks))
        heard = len(said(tasks))

        # 4. repeated events
        tasks.call_method("StepShared", (packet,))
        tasks.call_method("StepShared", (packet + f"\ncg\t2\t{today}\tmakeBed\tbed\t0\tBo",))
        check("CompleteShared of a done goal is refused", not tasks.call_method("CompleteShared", ("makeBed", "bed", False, "Bo")))
        yield from make_bed(game, pc)
        r2 = record(tasks)
        check("repeated rows and a real E on the rumpled bed pay nothing more",
              r2["counts"] == r["counts"] and r2["points"] == r["points"] and stats_tasks(pc) == base_stats + 1, record=r2)
        check("and tell the room nothing", len(sent(tasks)) == told, sent=sent(tasks)[told:])
        check("#2919: and show no new badge", len(said(tasks)) == heard, said=said(tasks)[heard:])

        # 5. a new connection: hi and our own goals again; the room's list changes nothing
        tasks.call_method("StepShared", ("ch\t4",))
        check("a reconnect says hi and re-sends our rest, not Åsa's bed",
              sent(tasks)[told:] == [f"shared\tch\thi\t{key}", f"shared\tch\tg\t{key}\t{today}\tmakeBed\trest"], sent=sent(tasks)[told:])
        tasks.call_method("StepShared", (f"ch\t4\ncg\t1\t{today}\tmakeBed\trest\t1\t\ncg\t2\t{today}\tmakeBed\tbed\t0\tÅsa",))
        check("the room's list after the reconnect changes nothing", record(tasks) == r2, record=record(tasks))
        check("#2919: nor any badge (our own rest, Åsa's known bed)", len(said(tasks)) == heard, said=said(tasks)[heard:])

        # 6. a task done wholly by the others: done for nothing, and no day bonus
        tasks.call_method("StepShared", (f"ch\t4\ncg\t3\t{today}\twashDish\twash\t0\tBo",))
        r = record(tasks)
        check("washDish done by Bo alone: done, 0 points, not counted",
              "washDish" in r["done"] and r["points"].get("washDish") == 0 and "washDish" not in r["counts"]
              and stats_tasks(pc) == base_stats + 1, record=r)
        check("#2919: the badges say the others finished it, for nothing, then that Bo helped",
              said(tasks)[heard:] == [OTHERS("washDish"), HELPED("Bo")]
              and (badge(tasks) or "").split("\n")[-2:] == [OTHERS("washDish"), HELPED("Bo")],
              said=said(tasks)[heard:], badge=badge(tasks))
        result["badge"] = badge(tasks)
        yield from frames(10)
        yield from shot(game, "chores-badge-2919.png")
        mark = len(said(tasks))
        tasks.call_method("CompleteGoal", ("snackClean", "crumbs"))
        r = record(tasks)
        check("the third task of our own is paid, but the day's bonus is not (washDish unpaid)",
              r["done"] == sorted(PICK) and r["counts"].get("snackClean") == 1 and today not in r["bonusDays"], record=r)
        check("#2919: our own goal shows no helper badge", len(said(tasks)) == mark, said=said(tasks)[mark:])
        result["view-others"] = yield from view(game, pc, "chores-3-others.png")
        yield from until(lambda: badge(tasks) is None, "#2919: the badge did not go away", SHARED["badgeSeconds"] + 10)

        # 7. a restart keeps the key and the record
        before = record(tasks)
        levels.editor_request_end_play()
        yield from until(lambda: editor.get_game_world() is None, "PIE did not stop", 60)
        levels.editor_request_begin_play()
        game, pc = yield from pawn_in(game)
        tasks = component(pc, "BPC_LundenTasks_C")
        after = record(tasks)
        check("after a restart: the same helper key and record", after == before, before=before, after=after)
        result["final"] = after

        # 8. another day
        tasks.call_method("SetManual", (True,))
        yesterday = f"ch\t4\ncg\t9\t2000-01-01\tsnackClean\tcrumbs\t0\tBo"
        tasks.call_method("ShiftDay", (1,))
        tomorrow = str(tasks.call_method("Today"))
        r = record(tasks)
        check("a new day starts empty", r["day"] == tomorrow and not r["goals"] and not r["shared"] and not r["done"], record=r)
        tasks.call_method("StepShared", (yesterday + f"\ncg\t10\t{today}\tmakeBed\trest\t0\tBo",))
        check("rows of another day are skipped", not record(tasks)["goals"], record=record(tasks))
        mark = len(sent(tasks))
        tasks.call_method("StepShared", ("ch\t5",))
        check("a welcome on the new day says hi alone", sent(tasks)[mark:] == [f"shared\tch\thi\t{key}"], sent=sent(tasks)[mark:])
        tasks.call_method("Choose", (PICK,))
        tasks.call_method("StepShared", (f"ch\t5\ncg\t1\t{tomorrow}\tmakeBed\trest\t0\t",))
        check("#2919: a helper without a name is En annan spelare", said(tasks)[-1:] == [HELPED("")] and badge(tasks) == HELPED(""),
              said=said(tasks)[-2:], badge=badge(tasks))

    except Exception as e:
        problems.append("PIE part: " + repr(e))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_CHORES_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_CHORES_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_CHORES_TEST_OK")
