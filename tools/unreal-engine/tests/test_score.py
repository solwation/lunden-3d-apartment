"""#3252: the score total on BPC_LundenStats (score_total.py) against the web's own answer (score-contract.json fixture).

1. The fixture's counters (with `things.<key>` for distinct things) in the player's slot and a target day score credited by
   the Nerf's CreditTarget: RawScore and TotalScore give the web's rawScore / totalScore (its fixture answer with this
   target score in place of its own); the HUD line reads "Poäng N".
2. A Nerf hit (`pvpHits` + 1): the total rises by SCORE.each.pvpHits and the line shows "+5" (a picture).
3. Penalize('pvpHurt'): penalties.pvpHurt + 1, penaltyPoints + 2, the total down by 2 and "−2 Träffad!" (a picture).
4. BumpThing on one door twice and another once: doors + 3, things.doors + 2.
5. #3011: the daily ceilings of gym repetitions and duck feeds.
6. #2343: the daily tasks pay into the total through BPC_LundenTasks.CompleteGoal: a day of makeBed, washDish and
   snackClean (first rewards and the whole-set bonus), every goal again (nothing more), the next day makeBed again (again):
   the total rises by the fixture's `tasks.points`, the web's rawScore share for the same counts, and the line shows "+15".
7. #3160: the medal bonus (src/medals.js evaluate, bonusFor from stats-contract.json `bonuses`): a level reached live pays
   its bonus once into `medalPoints` and the total, and the spinning medal reads "+n poäng" (a picture); more of the
   counter (the slot read again at every Bump) pays nothing more; a jump of two levels pays both; a level from the server
   (TakeMedals) pays nothing and does not spin, and only the next level above it pays.
Run:  copy tools\\unreal-engine\\tests\\test_score.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_score
Writes Saved/Score3252/result.json and pictures; logs LUNDEN_SCORE_TEST_OK.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
C = json.loads((TOOLS / "score-contract.json").read_text(encoding="utf-8"))
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
MEDALS = {m["id"]: m for m in json.loads((TOOLS / "stats-contract.json").read_text(encoding="utf-8"))["medals"]}
TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"
GOALS = {t["id"]: [g["id"] for g in t["goals"]] for t in json.loads((TOOLS / "tasks-contract.json").read_text(encoding="utf-8"))["tasks"]}
OUT = PROJECT / "Saved/Score3252"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
u.AutomationScheduler.set_latent_command_timeout(300)


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_SCORE_TEST {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(predicate, reason, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(f"{reason}: {json.dumps(result, default=str)[:2000]}")


@u.AutomationScheduler.add_latent_command
def run():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No ordinary pawn")
        pc = pawn.get_controller()
        if sky := u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")

        def stats():
            return pc.get_component_by_class(u.load_class(None, STATS))

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = now() + seconds
            yield from wait_for(lambda: now() >= end, "The PIE clock stalled", seconds + 30)

        def counters():
            return {str(k): int(v) for k, v in stats().call_method("LoadStats").get_editor_property("Counters").items()}

        def line():
            return stats().get_editor_property("ScoreLine")

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            for _ in range(5):
                yield
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, f"capturing {name}", 30)
            result["shots"][name] = line()

        yield from frames(1.0)
        slot = stats().call_method("Slot")
        slot_name = slot[0] if isinstance(slot, (tuple, list)) else str(slot)
        result["slot"] = slot_name

        # 1. the fixture
        sg = stats().call_method("LoadStats")
        for k, v in C["fixture"]["counters"].items():  # (Counters is not editable on an instance: the component's own ApplyBump)
            stats().call_method("ApplyBump", (k, int(v), sg))
        check("fixture_saved", u.GameplayStatics.save_game_to_slot(sg, slot_name, 0), slot_name)
        # the target's day score through the Nerf's own CreditTarget (it saves SG_LundenNerfTarget), in place of the
        # fixture's: the web's answer less its target score plus this one
        nerf = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller"), "No Nerf controller"))[0]
        nerf.call_method("CreditTarget", (40,))
        credited = nerf.get_editor_property("TargetScore")
        # (the fixture's daily tasks are paid in step 6 through the tasks' own CompleteGoal)
        want = C["fixture"]["raw"] - C["fixture"]["tasks"]["points"] - C["fixture"]["targetScore"] + credited
        raw = stats().call_method("RawScore", (stats().call_method("LoadStats"),))
        total = stats().call_method("TotalScore")
        result.update(raw=raw, total=total, credited=credited, want=want)
        check("raw_matches_web", credited > 0 and abs(raw - want) < 1e-3, f"Unreal {raw}, web {want} (target {credited})")
        check("total_matches_web", total == int(want + 1e-9), f"Unreal {total}, web {int(want + 1e-9)}")
        yield from frames(2.6)  # (the jump from 0 shows as "+N" for 1.8 s first, as the web's first render after a load)
        check("hud_line", line() == f"{C['label']} {total}", repr(line()))

        # 2. a hit on another player
        stats().call_method("Bump", ("pvpHits", 1))
        yield from frames(.7)
        hit = stats().call_method("TotalScore")
        check("hit_adds", hit == total + C["each"]["pvpHits"] and "+5" in line(), f"{hit}, {line()!r}")
        yield from shot("unreal-score-plus")

        # 3. hurt
        take = stats().call_method("Penalize", ("pvpHurt",))
        yield from frames(.7)
        after = counters()
        hurt = stats().call_method("TotalScore")
        check("penalty_taken", take == C["penalties"]["pvpHurt"] and after.get("penalties.pvpHurt") == 1
              and after.get("penaltyPoints") == take and hurt == hit - take
              and line().endswith(f"−{take} {C['penaltyText']['pvpHurt']}"), f"take {take}, total {hurt}, {line()!r}")
        yield from shot("unreal-score-minus")

        # 4. distinct things
        before = counters()
        for ident in ("door-a", "door-a", "door-b"):
            stats().call_method("BumpThing", ("doors", ident))
        after = counters()
        check("distinct_things", after.get("doors", 0) - before.get("doors", 0) == 3
              and after.get("things.doors", 0) - before.get("things.doors", 0) == 2,
              f"doors {after.get('doors')}, things {after.get('things.doors')}")
        # 5. #3011: the day's ceilings: every repetition and feed counts, the score takes `daily` of them per day
        def add(key, n):  # (less a medal level's bonus the feeds reach, #3160: that is not under the ceiling)
            old, bonus = stats().call_method("RawScore", (stats().call_method("LoadStats"),)), counters().get("medalPoints", 0)
            stats().call_method("Bump", (key, n))
            bonus = counters().get("medalPoints", 0) - bonus
            return stats().call_method("RawScore", (stats().call_method("LoadStats"),)) - old - bonus
        before = counters()
        got = [add("gymReps", 5), add("gymReps", C["daily"]["gymReps"]), add("gymReps", 3), add("duckFeeds", 25), add("duckFeeds", 1)]
        sg = stats().call_method("LoadStats")
        stats().call_method("ApplyBump", ("dailyDay.gymReps", 1, sg))  # (as if they were another day's)
        u.GameplayStatics.save_game_to_slot(sg, slot_name, 0)
        got.append(add("gymReps", 4))
        cap = {k: C["daily"][k] * C["each"]["credited." + k] for k in ("gymReps", "duckFeeds")}
        after = counters()
        check("daily_ceilings", [round(v, 3) for v in got] == [5, cap["gymReps"] - 5, 0, cap["duckFeeds"], 0, 4]
              and after["gymReps"] - before.get("gymReps", 0) == 12 + C["daily"]["gymReps"]
              and after["duckFeeds"] - before.get("duckFeeds", 0) == 26, f"{got}")

        # 6. #2343: the daily tasks in the total
        tasks = pc.get_component_by_class(u.load_class(None, TASKS))
        fx = C["fixture"]["tasks"]
        yield from frames(2.6)  # (step 5's "+n" has gone, so the first task's rise shows alone)
        start = stats().call_method("TotalScore")
        first_day = [k for k in fx["counts"]]
        chosen = tasks.call_method("Choose", (first_day,))
        rises = []
        for task in first_day:
            old = stats().call_method("TotalScore")
            for goal in GOALS[task]:
                tasks.call_method("CompleteGoal", (task, goal))
            rises.append(stats().call_method("TotalScore") - old)
            if task == first_day[0]:
                yield from frames(.7)
                result["task_line"] = line()
                yield from shot("unreal-score-task")
        day_one = stats().call_method("TotalScore")
        for task in first_day:
            for goal in GOALS[task]:
                tasks.call_method("CompleteGoal", (task, goal))
        repeat = stats().call_method("TotalScore") - day_one
        tasks.call_method("ShiftDay", (1,))
        tasks.call_method("LoadTasks")
        again = tasks.call_method("Choose", (["makeBed"],))
        for goal in GOALS["makeBed"]:
            tasks.call_method("CompleteGoal", ("makeBed", goal))
        end = stats().call_method("TotalScore")
        yield from frames(.7)
        result["tasks_done_line"] = line()
        yield from shot("unreal-score-tasks-done")  # (the score box once both days' tasks are paid)
        record = tasks.call_method("LoadTasks")
        counts = {str(k): int(v) for k, v in record.get_editor_property("Counts").items()}
        result.update(task_rises=rises, task_repeat=repeat, task_total=end - start, task_counts=counts,
                      task_bonus=int(record.get_editor_property("BonusPoints")))
        firsts = [C["tasks"][t]["first"] for t in first_day]
        check("tasks_pay_into_total", chosen and again and rises[:-1] == firsts[:-1]
              and rises[-1] == firsts[-1] + fx["bonusPoints"] and repeat == 0,
              f"rises {rises}, repeat {repeat}")
        check("tasks_match_web", counts == fx["counts"] and end - start == fx["points"]
              and f"+{firsts[0]}" in result["task_line"], f"{end - start} vs web {fx['points']}, {counts}, {result['task_line']!r}")

        # 7. #3160: the medal bonus
        def levels():
            return {str(k): int(v) for k, v in stats().call_method("LoadStats").get_editor_property("MedalLevels").items()}

        def raw():
            return stats().call_method("RawScore", (stats().call_method("LoadStats"),))

        def bump(counter, n):
            old_points, old_raw = counters().get("medalPoints", 0), raw()
            stats().call_method("Bump", (counter, n))
            return counters().get("medalPoints", 0) - old_points, round(raw() - old_raw, 3)

        falls, burnt, rounds = MEDALS["falls"], MEDALS["burnt"], MEDALS["outdoorcats"]
        yield from frames(2.6)
        start = {k: counters().get(m["counter"], 0) for k, m in (("falls", falls), ("burnt", burnt), ("rounds", rounds))}
        check("medal_start_clean", start == {"falls": 0, "burnt": 0, "rounds": 0} and not levels().get("falls"), f"{start}")
        live = bump("falls", falls["thresholds"][0])
        queued = list(stats().get_editor_property("PopBonuses"))
        result["medal_live"] = {"paid": live, "queued": queued, "levels": levels().get("falls")}
        check("medal_live_pays_once", live == (falls["bonuses"][0], falls["bonuses"][0]) and levels().get("falls") == 1
              and queued[-1:] == [falls["bonuses"][0]], f"{result['medal_live']}")
        pop = yield from wait_for(lambda: stats().get_editor_property("Pop"), "The medal did not spin", 20)
        words = str(pop.get_editor_property("Bonus").get_content().get_text())
        result["medal_pop_bonus"] = words
        check("medal_pop_bonus_line", words == f"+{falls['bonuses'][0]} poäng", repr(words))
        u.SystemLibrary.execute_console_command(game, "slomo 0.05", pc)  # (hold it fully shown for the picture)
        pop.call_method("Animate", (0.6,))
        stats().set_editor_property("PopT", 0.6)
        yield from shot("unreal-medal-bonus")
        u.SystemLibrary.execute_console_command(game, "slomo 1", pc)
        again = [bump("falls", 1), bump("falls", 2)]
        check("medal_no_double_pay", again == [(0, 0), (0, 0)] and levels().get("falls") == 1, f"{again}")
        jump = bump("outdoorCatRounds", 2)
        want = rounds["bonuses"][0] + rounds["bonuses"][1]
        result["medal_jump"] = {"paid": jump, "queued": list(stats().get_editor_property("PopBonuses"))}
        check("medal_two_levels_pay_both", jump == (want, want) and levels().get("outdoorcats") == 2
              and want in result["medal_jump"]["queued"], f"{result['medal_jump']}")
        before, pops = counters().get("medalPoints", 0), len(stats().get_editor_property("PopNames"))
        added = stats().call_method("TakeMedals", ("ok\tburnt:2:1 jan. 2026",))
        server = {"added": added, "level": levels().get("burnt"), "paid": counters().get("medalPoints", 0) - before,
                  "queued": len(stats().get_editor_property("PopNames")) - pops}
        server["reach"] = bump("burnt", burnt["thresholds"][1])  # (the server's level 2: nothing to pay)
        server["next"] = bump("burnt", burnt["thresholds"][2] - burnt["thresholds"][1])  # (level 3: only its own bonus)
        result["medal_server"] = server
        check("medal_server_level_never_pays", added >= 1 and server["level"] == 2 and server["paid"] == 0 and server["queued"] == 0
              and server["reach"] == (0, 0) and server["next"] == (burnt["bonuses"][2], burnt["bonuses"][2]), f"{server}")
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if failures:
            raise RuntimeError("; ".join(failures))
        u.log("LUNDEN_SCORE_TEST_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
