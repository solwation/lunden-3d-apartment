"""#2699: the web's hidden fishing quest (src/fishquest.js) on the ordinary L_Lunden (-WithRhi).

Against tools/unreal-engine/fishquest-contract.json (the web's steps, texts and its own FishQuest.step on step orders):
1. A new profile: nothing about the quest anywhere (no card in Vardagsuppdrag; the web shows nothing until it is completed).
   The web's refusals: `cook` and `catch` before the rod count nothing.
2. E takes the rod: `rod`. A struck bite lands a roach (LandCatch, the station's own moment): `catch`; still nothing shown.
   The catch put back into the river with E (released): the progress stays.
3. A second catch kept (stowed in a place), cooked in the pan on the hob and taken out cooked and not burnt (with E:
   the real pan on the real hob, as #2697's test_river_catch): `cook` completes the quest; the badge "Hemligt uppdrag klart:
   Fiskelycka! +150" once, on the tasks' badge line with the quest's pling (#3055, not the station's notice line); the card on
   top of Vardagsuppdrag with the web's texts, drawn green with 🎣, "✓ Utfört" and its reached steps struck through (#3055).
4. Four bites with E: the last one is the optional `eat`; no second completion.
   #2355 (main.js onCatch / onCooked / fishQuest.pay): each landed fish is counted on its Djurbok card `fish:mört` with the
   longest length ("Längsta fångst: N cm" on the card's page), cooking it counts `fishCooked` once, and completing the quest
   counts `fishQuest` once: together +154 on the score total (fishCooked 4, the quest 150).
   (A PIE restart half-way, before the kitchen, reads rod and catch back.)
5. PIE again on the same profile: the same steps and day, the same card; no step counts twice.
Writes Saved/FishQuest2699/result.json and pictures; logs LUNDEN_FISH_QUEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
import task_cards  # noqa: E402  (#3055)

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/FishQuest2699"
WINDOW = u.load_class(None, "/Game/Lunden/Tasks/WBP_LundenTasks.WBP_LundenTasks_C")
QUEST = json.loads((REPO / "tools/unreal-engine/fishquest-contract.json").read_text(encoding="utf-8"))
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
HOME, ROD = 0, 1
SLOT_KEYS = ("F1", "F2", "F3", "F4", "F6")  # (test_river_catch.py)
FLOOR = 0.0  # L1007's floor (test_hob.py)
u.AutomationScheduler.set_latent_command_timeout(780)


def card():
    """src/tasks.js renderUI's secret-quest card as BPC_LundenTasks.QuestCard writes it (no emoji, [x] / [  ])."""
    def lines(done):
        return "".join(f"   {'[x]' if s['id'] in done else '[  ]'}  {s['label']}{QUEST['texts']['optional'] if s['optional'] else ''}\n"
                       for s in QUEST["steps"])
    return lambda done: f"{QUEST['texts']['card']}      {QUEST['texts']['done']}\n{lines(done)}\n"


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    OUT.mkdir(parents=True, exist_ok=True)
    m = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec, HOB = m["interaction"]["riverFishing"], m["interaction"]["hob"]
    contract = json.loads((REPO / "tools/unreal-engine/fishing-contract.json").read_text(encoding="utf-8"))
    fish_ids = [f["id"] for f in contract["fish"] if f["species"] == "mört"][:2]
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "texts": {}}
    state = {}
    deadline = time.monotonic() + 740
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    original = save_isolation.isolate()

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Fish quest test timed out")
        yield

    def seconds(duration):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + duration
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        u.log(f"LUNDEN_FISH_QUEST_CHECK {label}: {bool(ok)} {details}")
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def component(actor, name):
        return next((x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name), None)

    def tagged(tag):
        found = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        return found[0] if len(found) == 1 else None

    def st(name):
        return state["station"].get_editor_property(name)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def counters():
        saved = state["stats"].call_method("LoadStats")
        return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items() if str(k).startswith("fishQuest.")}

    def steps():
        c = counters()
        return [s["id"] for s in QUEST["steps"] if c.get("fishQuest." + s["id"], 0) > 0]

    def stat(key):
        saved = state["stats"].call_method("LoadStats")
        return int(dict((str(k), v) for k, v in saved.get_editor_property("Counters").items()).get(key, 0))

    def score():
        out = state["stats"].call_method("TotalScore")
        return int(out[0] if isinstance(out, tuple) else out)

    def book():
        """The controller's Djurbok: the mört card's (seen and found, catches counted, longest cm)."""
        saved = component(state["pc"], "BPC_LundenBestiary_C").get_editor_property("Book")
        keys = [str(k) for k in saved.get_editor_property("ActionKeys")]
        ids = [str(k) for k in saved.get_editor_property("BestIds")]
        card_id = "fish:mört"
        return (card_id in [str(k) for k in saved.get_editor_property("FoundIds")],
                int(saved.get_editor_property("ActionCounts")[keys.index(card_id + "|catch")]) if card_id + "|catch" in keys else 0,
                int(saved.get_editor_property("BestCm")[ids.index(card_id)]) if card_id in ids else 0)

    def book_page(name):
        """Meny → Djurbok → the mört card's page: its "Dina möten" text and a picture."""
        menu = component(state["pc"], "BPC_LundenUI_C").get_editor_property("Menu")
        menu.call_method("Open", (False,))
        yield
        menu.get_editor_property("ExtBestiary").get_editor_property("on_clicked").broadcast()
        for _ in range(8):
            yield
        cls = u.load_class(None, "/Game/Lunden/Bestiary/WBP_LundenBestiary.WBP_LundenBestiary_C")
        panel = next(w for w in u.ObjectIterator(cls) if w.get_world() == state["game"] and w.is_in_viewport())
        panel.call_method("ShowDetail", ([str(k) for k in panel.get_editor_property("CardIds")].index("fish:mört"),))
        for _ in range(30):
            yield
        words = str(panel.get_editor_property("StatsBox").get_content().get_text())
        for _ in range(3):
            yield
        next(b for b in u.ObjectIterator(u.ScrollBox) if b.get_name() == "DetailScroll" and b.get_world() == state["game"]).scroll_to_end()  # ("Dina möten" is at the page's end)
        for _ in range(10):
            yield
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{path.as_posix()}" -nosuffix', state["pc"])
        for _ in range(90):
            yield
        panel.remove_from_parent()
        menu.call_method("Close")
        for _ in range(3):
            yield
        yield from seconds(.3)
        return words

    def body():
        return str(state["tasks"].call_method("Describe")[2])

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = WORLDS.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            station = u.GameplayStatics.get_all_actors_with_tag(game, "river-fishing:station") if game else []
            if pawn and station:
                hand = component(pawn, "BPC_LundenHand_C")
                if hand and hand.get_editor_property("HomeReady") and station[0].get_editor_property("KeepLoaded"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, station=station[0], tasks=component(pc, "BPC_LundenTasks_C"),
                     stats=component(pc, "BPC_LundenStats_C"))
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Hour": 13.0, "Rain": 0.0, "Snow": 0.0})
            sky[0].call_method("UpdateSky")
        yield from seconds(.5)

    def stop():
        LEVELS.editor_request_end_play()
        while WORLDS.get_game_world():
            yield from wait()

    def press(key="E", short=False):
        """Down until the controller sees it, as test_river_fishing.py (the station reads IsInputKeyDown); short: one frame
        down, as test_river_catch.py does in the kitchen."""
        pc, game = state["pc"], state["game"]
        bound = u.Key()
        bound.import_text(key)
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        if short:
            yield
        else:
            while not pc.is_input_key_down(bound):
                yield from wait()
            yield
            yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        if not short:
            while pc.is_input_key_down(bound):
                yield from wait()
        yield from seconds(.5)

    def look(point):
        pc = state["pc"]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(.2)

    def ground(where, top=120):
        hit = u.SystemLibrary.line_trace_single(state["game"], where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                              u.TraceTypeQuery.ECC_VISIBILITY, True, [state["pawn"]], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) else hit
        return hit.to_tuple()[5]

    def stand(where, top=120, z=None):
        pawn = state["pawn"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        floor = ground(where, top).z if z is None else z  # (indoors on the known floor, as test_river_catch.py)
        pawn.set_actor_location(u.Vector(where.x, where.y, floor + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(.4)

    def picture(name):
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def window(name):
        """Meny → Vardagsuppdrag (as test_tasks.py), its list text and a picture. (The menu stops the game clock: frames, and
        the console's shot showui, as test_tasks.py.)"""
        menu = component(state["pc"], "BPC_LundenUI_C").get_editor_property("Menu")
        menu.call_method("Open", (False,))
        yield
        menu.get_editor_property("ExtTasks").get_editor_property("on_clicked").broadcast()
        for _ in range(3):
            yield
        made = [w for w in u.ObjectIterator(WINDOW) if w.get_world() == state["game"] and w.is_in_viewport()]
        shown = str(made[0].get_editor_property("List").get_content().get_text()) if made else None
        state["cards"] = task_cards.read(made[0]) if made else []  # (#3055: the cards as drawn)
        for _ in range(30):
            yield
        shots = PROJECT / "Saved/Screenshots/WindowsEditor"
        before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
        u.SystemLibrary.execute_console_command(state["game"], "shot showui")
        for _ in range(60):
            yield
        new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
        if new:
            (OUT / (name + ".png")).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())
        for w in made:
            w.remove_from_parent()
        menu.call_method("Close")
        for _ in range(3):
            yield
        yield from seconds(.3)
        return shown

    def shot(name):
        """#3055: the editor's own `shot showui` (the viewport capture leaves the UI out), as window() takes it."""
        shots = PROJECT / "Saved/Screenshots/WindowsEditor"
        before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
        u.SystemLibrary.execute_console_command(state["game"], "shot showui")
        for _ in range(20):
            yield
        new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
        if new:
            (OUT / (name + ".png")).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

    def land(fish_id):
        """A struck bite (the station's LandCatch, as UseFishing calls it in BITE): the fish into the hand."""
        state["station"].set_editor_property("Hooked", fish_id)
        state["station"].call_method("LandCatch")
        yield from seconds(.8)

    expect = card()
    try:
        yield from play()
        check("the controller has the tasks and the statistics", state["tasks"] is not None and state["stats"] is not None)
        # 1. nothing yet; the web's refusals
        check("a new profile: no quest record and no card", not counters() and QUEST["texts"]["card"] not in body(), counters=counters())
        for fixture in QUEST["fixtures"][:2]:
            got = [bool(state["tasks"].call_method("QuestStep", (s,))[0]) for s in fixture["order"]]
            check(f"as the web: {fixture['order']} counts nothing", got == fixture["steps"] and steps() == fixture["s"], got=got, steps=steps())
        # 2. the rod with E, then a catch; released into the river
        home = u.Vector(*spec["homeCm"])
        yield from stand(home + u.Vector(0, 110, 0))
        rod = state["station"].get_editor_property("Rod")
        for aim in (rod.get_actor_bounds(False)[0], rod.get_actor_location()):
            yield from look(aim)
            yield from press()
            if st("Phase") == ROD:
                break
        check("E takes the rod: the step rod", st("Phase") == ROD and steps() == ["rod"], phase=st("Phase"), steps=steps())
        check("still nothing shown", QUEST["texts"]["card"] not in body())
        spot = u.Vector(*spec["castSpotCm"])
        yield from stand(spot - u.Vector(0, 435, -65), 150)
        yield from land(fish_ids[0])
        first = held()
        check("a landed catch: the step catch, in the hand", first is not None and steps() == ["rod", "catch"], steps=steps())
        cm = next(x["cm"] for x in contract["fish"] if x["id"] == fish_ids[0])
        check("the catch is on its Djurbok card: found, one catch, its length", book() == (True, 1, cm), book=book(), cm=cm)
        check("not completed: no card", QUEST["texts"]["card"] not in body() and "fishQuest.t" not in counters(), counters=counters())
        yield from look(spot)
        yield from press()
        check("released into the river: the progress stays", held() is None and steps() == ["rod", "catch"], steps=steps(),
              notice=st("Notice"))
        # 3. a second catch kept, stowed, cooked in the pan on the hob and taken out cooked (test_river_catch.py's way): complete
        state["station"].call_method("PutRod")
        yield from seconds(.4)
        yield from land(fish_ids[1])
        second = held()
        i = list(st("Kept")).index(second)
        slots = list(state["hand"].get_editor_property("SlotItems"))
        own = state["hand"].get_editor_property("ActiveSlot")
        yield from press(SLOT_KEYS[next(k for k, v in enumerate(slots) if v < 0 and k != own)])
        longest = max(x["cm"] for x in contract["fish"] if x["id"] in fish_ids)
        check("a second catch: two on the card, the longest kept", book() == (True, 2, longest), book=book(), longest=longest)
        result["texts"]["book"] = words = yield from book_page("unreal-bestiary-catch")
        check("the card's page: Fångster and Längsta fångst", "Fångster: 2" in words and f"Längsta fångst: {longest} cm" in words,
              words=words)
        check("the second catch is kept: stowed in a place", held() is None and st("KeptUsed")[i])
        # a restart half-way (as test_river_catch.py, which reaches the kitchen in a new world): the progress is read back
        yield from stop()
        yield from play()
        second = st("Kept")[i]
        check("after a restart half-way: rod and catch, nothing shown", steps() == ["rod", "catch"] and QUEST["texts"]["card"] not in body()
              and st("KeptUsed")[i], steps=steps())
        hob = tagged("lunden:hob")
        h = lambda name: hob.get_editor_property(name)  # noqa: E731
        pan = h("Pan")

        def use(at, x=430):
            yield from stand(u.Vector(x, at.y, FLOOR), z=FLOOR)
            yield from look(at)
            yield from press(short=True)
        yield from use(tagged("storage-use:" + HOB["pan"]["drawer"]).get_actor_location(), 400)
        yield from seconds(.8)
        yield from use(pan.get_actor_location() + u.Vector(0, 0, 2), 400)
        check("the pan is taken out of its drawer", held() == pan, held=str(held()))
        glass = h("HobBox").get_actor_location() + u.Vector(18, 14, 0)
        yield from use(glass)
        yield from use(glass)
        check("the pan on the hob, switched on", held() is None and h("HobOn")
              and (pan.get_actor_location() - h("PanOnHobLocation")).length() < 1, held=str(held()), on=h("HobOn"))
        slots = state["hand"].get_editor_property("SlotItems")
        slot = next(k for k, x in enumerate(state["hand"].get_editor_property("SlotActors")) if x == second and slots[k] >= 0)
        yield from press(SLOT_KEYS[slot])
        check("the catch taken out of its place", held() == second)
        yield from seconds(.6)
        yield from use(h("PanBox").get_actor_location())
        check("E on the pan lays it in", held() is None and st("KeptPan")[i])
        check("cooking is not the step: nothing yet", steps() == ["rod", "catch"] and "fishQuest.t" not in counters())
        check("raw: not yet counted as cooked", stat("fishCooked") == 0, cooked=stat("fishCooked"))
        before_score = score()
        u.GameplayStatics.set_global_time_dilation(state["game"], 4)
        while st("KeptCook")[i] < st("CookDone") + 2:
            yield from wait()
        u.GameplayStatics.set_global_time_dilation(state["game"], 1)
        yield from use(second.get_actor_location())
        yield from seconds(.5)
        c = counters()
        check("taken out of the pan cooked, not burnt: the step cook completes the quest", held() == second and not st("KeptPan")[i]
              and steps() == ["rod", "catch", "cook"] and c.get("fishQuest.t", 0) > 20260000, counters=c, cook=st("KeptCook")[i])
        tasks = component(state["pc"], "BPC_LundenTasks_C")
        said = [str(x) for x in tasks.get_editor_property("Said")]
        check("#3055: the web's badge on the badge line (not the station's line) with the pling at 1.4, once",
              said.count(QUEST["texts"]["badge"]) == 1 and st("Notice") != QUEST["texts"]["badge"]
              and tasks.get_editor_property("QuestPlings") == 1
              and tasks.get_editor_property("QuestPlingSound").get_name() == "SW_LundenQuestPling",
              said=said, notice=st("Notice"), plings=tasks.get_editor_property("QuestPlings"))
        result["texts"]["badge"] = said[-1] if said else None
        yield from shot("unreal-quest-badge")
        shown = yield from window("unreal-quest-card")
        result["texts"]["card"] = shown
        check("the card on top of Vardagsuppdrag", shown is not None and shown.startswith(expect({"rod", "catch", "cook"})), shown=shown)
        top = state["cards"][0] if state["cards"] else {}
        result["cards"] = state["cards"]
        check("#3055: the quest's card drawn on top: 🎣, green, ✓ Utfört, three steps ☑ struck, the optional one ☐",
              top.get("title") == QUEST["texts"]["card"] and top["fish"] and top["green"] and top["badge"] and not top["hint"]
              and [(x["ticked"], x["struck"]) for x in top["goals"]] == [(True, True)] * 3 + [(False, False)]
              and top["goals"][3]["label"].endswith(QUEST["texts"]["optional"]), cards=state["cards"])
        check("cooked and the quest paid once each: +4 and +150 on the score",
              stat("fishCooked") == 1 and stat("fishQuest") == 1 and score() - before_score == 154,
              cooked=stat("fishCooked"), quest=stat("fishQuest"), gained=score() - before_score)
        day = c["fishQuest.t"]
        # 4. eaten: the optional step, no second completion
        for _ in range(8):
            if held() != second:
                break
            yield from look(state["pawn"].get_actor_location() + u.Vector(0, 0, 900))
            yield from press()
        check("eaten in four bites: the optional step eat", held() is None and steps() == ["rod", "catch", "cook", "eat"]
              and counters().get("fishQuest.t") == day, counters=counters())
        # 5. the same profile after a restart
        before = counters()
        yield from stop()
        yield from play()
        after = counters()
        check("after a restart: the same record", after == before, before=before, after=after)
        check("and the same counts and card", stat("fishCooked") == 1 and stat("fishQuest") == 1 and book()[1:] == (2, longest),
              cooked=stat("fishCooked"), quest=stat("fishQuest"), book=book())
        again = [bool(state["tasks"].call_method("QuestStep", (s["id"],))[0]) for s in QUEST["steps"]]
        check("no step counts twice", not any(again) and counters() == before, again=again)
        shown = yield from window("unreal-quest-card-after-restart")
        result["texts"]["cardAfterRestart"] = shown
        check("the same card after the restart, eat ticked", shown is not None and shown.startswith(expect({"rod", "catch", "cook", "eat"})), shown=shown)
        result["counters"] = after
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_FISH_QUEST_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, WORLDS)
