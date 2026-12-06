"""#2645 (part of #2343): the web's daily everyday tasks (src/tasks.js) for the active local player.

    run-python.ps1 tools/unreal-engine/python/build_tasks.py [<measurements.json>] [--force | --check]

Builds under /Game/Lunden/Tasks/:
  SG_LundenTasks   SaveGame in the per-player slot LundenTasks-<player id> (the web keeps the same record in
                   lunden.stats: taskDay, taskCounts, taskRewardDays, taskBonusDays, taskBonusPoints; Återställ hemmet
                   keeps it, as RESET_KEEP keeps lunden.stats). Day (local YYYY-MM-DD), Selected (today's task ids),
                   Goals ("task.goal" done today), Done (tasks done today), Points (today's paid reward per task),
                   Counts (completions per task, ever), BonusDays (day -> whole-set bonus paid) and BonusPoints.
  BPC_LundenTasks  controller component (player-extensions.json row Tasks).
                   LoadTasks(): the slot, and on a new local calendar day a fresh selection: the visible (not hidden)
                     tasks shuffled, the first Active kept (TasksManager.ensureDay), saved at once.
                   CompleteGoal(Task, Goal) -> Changed: registers a goal of a selected, unfinished task once; the last
                     goal finishes the task, pays SCORE.tasks first / again (by Counts, as taskReward), raises Counts
                     and the statistics counter `tasks` (BPC_LundenStats.Bump, the medal Städhjälte), and when all
                     Active selected tasks are done the day's bonus once (addTaskDayBonus).
                   Watch(): every 0.2 s, a rest that begins on a bed's lie spot (BPC_LundenRest.Spot) completes
                     makeBed.rest, as src/bedcare.js emits bedRumpled.
                   Describe(): the window's heading, bonus line and task list. Choose(Ids): today's set given from
                     outside before any goal (a test; the hook for the shared room's set, #2646). ShiftDay(Days): moves
                     the component's day (test only; 0 in play).
  WBP_LundenTasks  the menu's "Vardagsuppdrag" window (ui-extensions.json row Tasks).
Titles, goals, hints, rewards, the bonus, Active and the ported signals come from tools/unreal-engine/tasks-contract.json
(src/tasks.js, src/config.js, index.html). The bed lie spots come from measurements.json spawn.rest.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bestiary_store as store
import player_parts as pp
from build_drawings import ensure_asset, save

ROOT = "/Game/Lunden/Tasks"
SAVE = ROOT + "/SG_LundenTasks"
COMPONENT = ROOT + "/BPC_LundenTasks"
WIDGET = ROOT + "/WBP_LundenTasks"
STATS = "/Game/Lunden/Stats/BPC_LundenStats"
REST = "/Game/Lunden/Player/BPC_LundenRest"
ME = pp.class_path(COMPONENT) + ":"
WME = pp.class_path(WIDGET) + ":"
PREFIX = "LundenTasks-"
SPEC_TAG = "Lunden.TasksSpec"
REPO = Path(__file__).resolve().parents[3]
PROJECT = REPO / "unreal/Lunden"
CONTRACT = REPO / "tools/unreal-engine/tasks-contract.json"
S, A, MAP, GAME, SYS, M = ("KismetStringLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:", "GameplayStatics:",
                           "KismetSystemLibrary:", "KismetMathLibrary:")
UMG = "/Script/UMG."
STRINGS = pp.array(pp.STRING)
COUNTS = pp.BP.get_map_type(pp.STRING, pp.INT)
METHODS = ("Slot", "Today", "OpenSlot", "Store", "NewDay", "LoadTasks", "CountInStats", "CompleteGoal", "Describe",
           "Watch", "Start", "Choose", "ShiftDay")
WATCH_SECONDS = 0.2  # how often the rest is looked at (assumption; a rest's entry glide takes REST.move = 0.45 s)
BEDS = ("furn_bed_", "furn_bunk_", "furn_daybed_")  # src/bedcare.js: the movable pieces with bedCareCount
INK = u.LinearColor(.05, .09, .12, 1)
SEP = " · "


def bed_items(m):
    """The export's pieces whose lie spots are beds (BedCare units); every lie spot must be one of them."""
    spots = [s for s in m["spawn"]["rest"]["spots"] if s["kind"] == "lie"]
    other = sorted({s["item"] for s in spots if not s["item"].startswith(BEDS)})
    if other:
        raise RuntimeError(f"Lie spots on pieces that are no bed (decide whether they rumple): {other}")
    return sorted({s["item"] for s in spots})


def new_blueprint(path, parent):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    return ensure_asset(path, u.Blueprint, factory)


def local(g, name, kind, default=""):
    if not g.g.add_local_variable(name, kind, default):
        raise RuntimeError("Could not add the local " + name)


def lset(g, name, source):
    node = g.g.add_set_local_variable_node(name)
    g.step(node)
    pp.feed(node, name, source)


def lget(g, name):
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def cat(g, *parts):
    result = parts[0]
    for part in parts[1:]:
        result = g.pure(S + "Concat_StrStr", A=result, B=part)
    return result


def num(g, value, digits=1):
    text = g.pure("KismetTextLibrary:Conv_IntToText", Value=value, bUseGrouping=False, MinimumIntegralDigits=digits)
    return g.pure("KismetTextLibrary:Conv_TextToString", InText=text)


def has(g, array_pin, item):
    return g.pure(A + "Array_Contains", TargetArray=array_pin, ItemToFind=item)


def found(g, map_pin, key):
    return pp.out(g.node_of(MAP + "Map_Find", TargetMap=map_pin, Key=key), "Value")


def create_save():
    bp = new_blueprint(SAVE, u.SaveGame)
    pp.variables(bp, {"Day": pp.STRING, "Selected": STRINGS, "Goals": STRINGS, "Done": STRINGS, "Points": COUNTS,
                      "Counts": COUNTS, "BonusDays": COUNTS, "BonusPoints": pp.INT})
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def component_functions(bp, save_class):
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)

    def field(g, name, saved):
        return g.get(name, sg, saved)

    g, _ = pp.function(bp, "Slot", outputs=[("Slot", pp.STRING), ("Valid", pp.BOOL)])
    profile, valid = store.active_profile(g)
    g.ret(Slot=cat(g, PREFIX, profile), Valid=valid)

    # TasksManager.localDay: the local calendar day, YYYY-MM-DD (moved by DayOffset days for a test)
    g, _ = pp.function(bp, "Today", outputs=[("Day", pp.STRING)])
    when = g.op("Add_DateTimeTimespan", A=g.pure(M + "Now"), B=g.op("FromDays", Days=g.op("Conv_IntToDouble", InInt=g.get("DayOffset"))))
    parts = g.node_of(M + "BreakDateTime", InDateTime=when)
    g.ret(Day=cat(g, num(g, pp.out(parts, "Year"), 4), "-", num(g, pp.out(parts, "Month"), 2), "-", num(g, pp.out(parts, "Day"), 2)))

    # The slot's record when it exists, else a fresh one (written by NewDay)
    g, _ = pp.function(bp, "OpenSlot", outputs=[("Tasks", ref)])
    slot = g.node_of(ME + "Slot")
    name = pp.out(slot, "Slot")
    fresh = g.fork(g.branch(g.op("BooleanAND", A=pp.out(slot, "Valid"),
                                 B=g.pure(GAME + "DoesSaveGameExist", SlotName=name, UserIndex=0))), 600)
    made = fresh.cast(fresh.pure(GAME + "CreateSaveGameObject", SaveGameClass=sg), ["CastToSaveGame"],
                      u.SaveGame.static_class(), save_class)
    fresh.ret(Tasks=made)
    loaded = g.cast(g.pure(GAME + "LoadGameFromSlot", SlotName=name, UserIndex=0), ["CastToSaveGame"],
                    u.SaveGame.static_class(), save_class)
    g.ret(Tasks=loaded)

    g, p = pp.function(bp, "Store", [("Tasks", ref)])
    slot = g.node_of(ME + "Slot")
    g.branch(pp.out(slot, "Valid"))
    g.run(GAME + "SaveGameToSlot", SaveGameObject=p["Tasks"], SlotName=pp.out(slot, "Slot"), UserIndex=0)

    # TasksManager.ensureDay: today's goals cleared; the visible tasks shuffled (Fisher-Yates), the first Active kept
    g, p = pp.function(bp, "NewDay", [("Tasks", ref)])
    t = p["Tasks"]
    g.set("Day", g.pure(ME + "Today", result="Day"), sg, t)
    for key in ("Goals", "Done"):
        g.run(A + "Array_Clear", TargetArray=field(g, key, t))
    g.run(MAP + "Map_Clear", TargetMap=field(g, "Points", t))
    g.run(A + "Array_Clear", TargetArray=g.get("Pool"))
    task, index, done = g.loop(g.get("TaskIds"))
    after = g.fork(done, 500)
    g.branch(g.op("Not_PreBool", A=g.item(g.get("TaskHidden"), index)))
    g.run(A + "Array_Add", TargetArray=g.get("Pool"), NewItem=task)
    g = after
    last = g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Pool")), B=1)
    step, done = g.count(0, g.op("Subtract_IntInt", A=last, B=1))
    after = g.fork(done, 800)
    n = g.op("Subtract_IntInt", A=last, B=step)
    g.run(A + "Array_Swap", TargetArray=g.get("Pool"), FirstIndex=n, SecondIndex=g.op("RandomIntegerInRange", Min=0, Max=n))
    g = after
    g.run(A + "Array_Resize", TargetArray=g.get("Pool"),
          Size=g.op("Min", A=g.pure(A + "Array_Length", TargetArray=g.get("Pool")), B=g.get("Active")))
    g.set("Selected", g.get("Pool"), sg, t)
    g.run(ME + "Store", Tasks=t)

    g, _ = pp.function(bp, "LoadTasks", outputs=[("Tasks", ref)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "OpenSlot"), "Tasks"))
    same = g.fork(g.branch(g.pure(S + "NotEqual_StrStr", A=field(g, "Day", lget(g, "Record")), B=g.pure(ME + "Today", result="Day"))), 500)
    g.run(ME + "NewDay", Tasks=lget(g, "Record"))
    g.ret(Tasks=lget(g, "Record"))
    same.ret(Tasks=lget(same, "Record"))

    # stats.tasks++ (src/stats.js awardTask): the shared counter of the statistics and the medal Städhjälte
    g, _ = pp.function(bp, "CountInStats")
    stats = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                        ComponentClass=pp.class_path(STATS)), STATS)
    g.run(pp.class_path(STATS) + ":Bump", stats, Key="tasks", Amount=1)

    # TasksManager.completeGoal + triggerTaskComplete + awardTask + addTaskDayBonus
    g, p = pp.function(bp, "CompleteGoal", [("Task", pp.STRING), ("Goal", pp.STRING)], [("Changed", pp.BOOL)])
    key = cat(g, p["Task"], ".", p["Goal"])
    g.branch(has(g, g.get("GoalKeys"), key))
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))

    def tasks(chain):
        return lget(chain, "Record")

    g.branch(has(g, field(g, "Selected", tasks(g)), p["Task"]))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Done", tasks(g)), p["Task"])))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Goals", tasks(g)), key)))
    g.run(A + "Array_Add", TargetArray=field(g, "Goals", tasks(g)), NewItem=key)
    local(g, "Missing", pp.BOOL, "false")
    goal, index, done = g.loop(g.get("GoalKeys"))
    after = g.fork(done, 600)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("GoalTasks"), index), B=p["Task"]))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Goals", tasks(g)), goal)))
    lset(g, "Missing", True)
    g = after
    finish = g.fork(g.branch(lget(g, "Missing")), 900)
    g.run(ME + "Store", Tasks=tasks(g))
    g.ret(Changed=True)
    g = finish
    i = g.pure(A + "Array_Find", TargetArray=g.get("TaskIds"), ItemToFind=p["Task"])
    local(g, "Count", pp.INT, "0")
    lset(g, "Count", found(g, field(g, "Counts", tasks(g)), p["Task"]))
    reward = g.op("SelectInt", A=g.item(g.get("TaskAgain"), i), B=g.item(g.get("TaskFirst"), i),
                  bPickA=g.op("Greater_IntInt", A=lget(g, "Count"), B=0))
    g.run(A + "Array_Add", TargetArray=field(g, "Done", tasks(g)), NewItem=p["Task"])
    g.run(MAP + "Map_Add", TargetMap=field(g, "Points", tasks(g)), Key=p["Task"], Value=reward)
    g.run(MAP + "Map_Add", TargetMap=field(g, "Counts", tasks(g)), Key=p["Task"],
          Value=g.op("Add_IntInt", A=lget(g, "Count"), B=1))
    g.run(ME + "CountInStats")
    local(g, "All", pp.BOOL, "true")
    picked, _, done = g.loop(field(g, "Selected", tasks(g)))
    after = g.fork(done, 1200)
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Done", tasks(g)), picked)))
    lset(g, "All", False)
    g = after
    day = field(g, "Day", tasks(g))
    full = g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=field(g, "Selected", tasks(g))), B=g.get("Active"))
    fresh = g.op("Not_PreBool", A=g.pure(MAP + "Map_Contains", TargetMap=field(g, "BonusDays", tasks(g)), Key=day))
    paid = g.fork(g.branch(g.op("BooleanAND", A=lget(g, "All"), B=g.op("BooleanAND", A=full, B=fresh))), 1500)
    g.run(MAP + "Map_Add", TargetMap=field(g, "BonusDays", tasks(g)), Key=day, Value=g.get("DayBonus"))
    g.set("BonusPoints", g.op("Add_IntInt", A=field(g, "BonusPoints", tasks(g)), B=g.get("DayBonus")), sg, tasks(g))
    g.run(ME + "Store", Tasks=tasks(g))
    g.ret(Changed=True)
    paid.run(ME + "Store", Tasks=tasks(paid))
    paid.ret(Changed=True)

    # TasksManager.renderUI: heading, bonus line and the cards (title · +points, Utfört, goals, the hint)
    g, _ = pp.function(bp, "Describe", outputs=[("Heading", pp.STRING), ("Bonus", pp.STRING), ("Body", pp.STRING)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    local(g, "Text", pp.STRING, "")
    picked, i, done = g.loop(g.get("TaskIds"))  # renderUI walks the definitions, not the selection order
    after = g.fork(done, 2000)
    g.branch(has(g, field(g, "Selected", tasks(g)), picked))
    finished = has(g, field(g, "Done", tasks(g)), picked)
    count = found(g, field(g, "Counts", tasks(g)), picked)
    due = g.op("SelectInt", A=g.item(g.get("TaskAgain"), i), B=g.item(g.get("TaskFirst"), i),
               bPickA=g.op("Greater_IntInt", A=count, B=0))
    points = g.op("SelectInt", A=found(g, field(g, "Points", tasks(g)), picked), B=due, bPickA=finished)
    badge = g.op("SelectString", A="      Utfört", B="", bPickA=finished)
    lset(g, "Text", cat(g, lget(g, "Text"), g.item(g.get("TaskTitles"), i), SEP, "+", num(g, points), badge, "\n"))
    goal, j, inner = g.loop(g.get("GoalKeys"))
    card_end = g.fork(inner, 1000)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("GoalTasks"), j), B=picked))
    box = g.op("SelectString", A="   [x]  ", B="   [  ]  ", bPickA=has(g, field(g, "Goals", tasks(g)), goal))
    lset(g, "Text", cat(g, lget(g, "Text"), box, g.item(g.get("GoalLabels"), j), "\n"))
    g = card_end
    hint = g.op("SelectString", A="", B=cat(g, "   Tips: ", g.item(g.get("TaskHints"), i), "\n"),
                bPickA=has(g, field(g, "Done", tasks(g)), picked))
    lset(g, "Text", cat(g, lget(g, "Text"), hint, "\n"))
    g = after
    t = tasks(g)
    chosen = g.pure(A + "Array_Length", TargetArray=field(g, "Selected", t))
    fewer = g.op("SelectString", A=cat(g, SEP, num(g, chosen), " tillgängliga"), B="",
                 bPickA=g.op("Less_IntInt", A=chosen, B=g.get("Active")))
    bonus = g.node_of(MAP + "Map_Find", TargetMap=field(g, "BonusDays", t), Key=field(g, "Day", t))
    line = g.op("SelectString", A=cat(g, "Alla uppdrag avklarade", SEP, "+", num(g, pp.out(bonus, "Value"))), B="",
                bPickA=pp.out(bonus, "ReturnValue"))
    g.ret(Heading=cat(g, "Dagens uppdrag", SEP, field(g, "Day", t), fewer), Bonus=line, Body=lget(g, "Text"))

    # src/bedcare.js rest.onBegin: lying down in a bed rumples it, which completes makeBed.rest
    g, _ = pp.function(bp, "Watch")
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    rest = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("Controller:K2_GetPawn", pc),
                                       ComponentClass=pp.class_path(REST)), REST)
    spot = g.get("Spot", pp.class_path(REST), rest)
    g.branch(g.op("NotEqual_IntInt", A=spot, B=g.get("LastSpot")))
    g.set("LastSpot", spot)
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("LastSpot"), B=0))
    g.branch(g.item(g.get("SpotLie", pp.class_path(REST), rest), g.get("LastSpot")))
    g.branch(has(g, g.get("BedItems"), g.item(g.get("SpotItem", pp.class_path(REST), rest), g.get("LastSpot"))))
    g.run(ME + "CompleteGoal", Task=g.get("RestTask"), Goal=g.get("RestGoal"))

    g, _ = pp.function(bp, "Start")
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    g.branch(g.pure("Controller:IsLocalController", pc))
    g.run(ME + "LoadTasks")  # today's selection is kept at once, as the web persists it before the home save
    g.run(SYS + "K2_SetTimer", FunctionName="Watch", Time=WATCH_SECONDS, bLooping=True)

    # Today's set given from outside (a test; later the shared room, #2646): only before any goal of the day, only
    # known visible tasks, each once, at most Active.
    g, p = pp.function(bp, "Choose", [("Ids", STRINGS)], [("Chosen", pp.BOOL)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=field(g, "Goals", tasks(g))), B=0))
    g.run(A + "Array_Clear", TargetArray=g.get("Pool"))
    wanted, _, done = g.loop(p["Ids"])
    after = g.fork(done, 600)
    i = g.pure(A + "Array_Find", TargetArray=g.get("TaskIds"), ItemToFind=wanted)
    g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    g.branch(g.op("Not_PreBool", A=g.item(g.get("TaskHidden"), i)))
    g.branch(g.op("Less_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Pool")), B=g.get("Active")))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Pool"), NewItem=wanted)
    g = after
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Pool")), B=0))
    g.set("Selected", g.get("Pool"), sg, tasks(g))
    g.run(ME + "Store", Tasks=tasks(g))
    g.ret(Chosen=True)

    g, p = pp.function(bp, "ShiftDay", [("Days", pp.INT)])
    g.set("DayOffset", g.op("Add_IntInt", A=g.get("DayOffset"), B=p["Days"]))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "Start")


def build_component(save_class, contract, beds):
    bp = pp.fresh_component(COMPONENT, METHODS)
    pp.variables(bp, {"TaskIds": STRINGS, "TaskTitles": STRINGS, "TaskHints": STRINGS, "TaskHidden": pp.array(pp.BOOL),
                      "TaskFirst": pp.array(pp.INT), "TaskAgain": pp.array(pp.INT), "GoalKeys": STRINGS,
                      "GoalTasks": STRINGS, "GoalLabels": STRINGS, "Active": pp.INT, "DayBonus": pp.INT,
                      "RestTask": pp.STRING, "RestGoal": pp.STRING, "BedItems": STRINGS, "Pool": STRINGS,
                      "DayOffset": pp.INT, "LastSpot": pp.INT})
    component_functions(bp, save_class)
    pp.compiled(bp)
    tasks = contract["tasks"]
    rest, = [s for s in contract["signals"] if s["event"] == "bedRumpled"]
    goals = [(t["id"], g) for t in tasks for g in t["goals"]]
    defaults = u.get_default_object(bp.generated_class())
    for key, value in (("TaskIds", [t["id"] for t in tasks]), ("TaskTitles", [t["title"] for t in tasks]),
                       ("TaskHints", [t["hint"] for t in tasks]), ("TaskHidden", [t["hidden"] for t in tasks]),
                       ("TaskFirst", [t["first"] for t in tasks]), ("TaskAgain", [t["again"] for t in tasks]),
                       ("GoalKeys", [f"{task}.{g['id']}" for task, g in goals]), ("GoalTasks", [task for task, _ in goals]),
                       ("GoalLabels", [g["label"] for _, g in goals]), ("Active", contract["active"]),
                       ("DayBonus", contract["dayBonus"]), ("RestTask", rest["task"]), ("RestGoal", rest["goal"]),
                       ("BedItems", beds), ("DayOffset", 0), ("LastSpot", -1)):
        defaults.set_editor_property(key, value)
    return bp


def build_widget(panel):
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())

    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def pad(widget, left, top, right, bottom):
        widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))

    def text(key, parent, words, size, bold=False, live=False):
        if live:
            holder = add(u.InvalidationBox, key, parent)
            holder.set_editor_property("can_cache", False)
            parent, key = key, key + "Text"
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        if not live:
            block.set_editor_property("auto_wrap_text", True)
        return holder if live else block

    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root"):
        add(u.CanvasPanel, "Root")
        dim = add(u.Image, "Dim", "Root")
        slot = dim.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
        slot.set_offsets(u.Margin(0, 0, 0, 0))
        dim.set_color_and_opacity(u.LinearColor(.015, .027, .04, .72))
        frame = add(u.Border, "Card", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
        slot.set_alignment(u.Vector2D(.5, .5))
        slot.set_position(u.Vector2D(0, 0))
        slot.set_auto_size(True)
        frame.set_brush_color(u.LinearColor(1, .992, .941, 1))  # the paper, #fffdf0 (src/tasks.js card)
        frame.set_padding(u.Margin(26, 22, 26, 22))
        size = add(u.SizeBox, "Size", "Card")
        size.set_width_override(620)
        size.set_height_override(520)
        add(u.VerticalBox, "Body", "Size")
        pad(text("Title", "Body", panel["title"], 27, bold=True), 0, 0, 0, 6)
        pad(text("Intro", "Body", panel["intro"], 15), 0, 0, 0, 4)
        pad(text("Hints", "Body", "Tips: På", 15, bold=True), 0, 0, 0, 10)
        pad(text("Heading", "Body", "", 16, bold=True, live=True), 0, 0, 0, 2)
        pad(text("Bonus", "Body", "", 16, bold=True, live=True), 0, 0, 0, 8)
        scroll = add(u.ScrollBox, "ListScroll", "Body")
        scroll.get_editor_property("slot").set_size(u.SlateChildSize(1, u.SlateSizeRule.FILL))
        text("List", "ListScroll", "", 16, live=True)
        add(u.HorizontalBox, "Actions", "Body")
        button = add(u.Button, "CloseButton", "Actions")
        pad(button, 0, 12, 0, 0)
        text("CloseText", "CloseButton", "Stäng", 16, bold=True)
        block = u.EditorUtilityLibrary.find_source_widget_by_name(bp, "ListText")
        block.set_editor_property("auto_wrap_text", True)

    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for method in ("OnPreviewKeyDown", "ShowTasks"):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    g, _ = pp.function(bp, "ShowTasks")
    pc = g.pure(UMG + "Widget:GetOwningPlayer")
    tasks = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)
    view = g.node_of(ME + "Describe", tasks)
    for key, pin in (("Heading", "Heading"), ("Bonus", "Bonus"), ("List", "Body")):
        block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=pp.out(view, pin)))

    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventConstruct", "Construct", 0)
    button = events.get("CloseButton")
    action = next(str(c) for c in events.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
    before = {n.get_name() for n in events.g.list_all_nodes()}
    node = events.g.create_node_from_name(action, u.Vector2D(events.x, 0), [button])
    events.step(node)
    pp.link(button, pp.inp(node, "self"))
    handler, = [n for n in events.g.list_all_nodes()
                if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
    events.fork(pp.out(handler, "then"), 400).run(UMG + "Widget:RemoveFromParent")
    events.run(UMG + "Widget:SetKeyboardFocus", button)
    events.run(WME + "ShowTasks")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 450)
    g.run(UMG + "Widget:RemoveFromParent")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))
    pp.compiled(bp)
    return bp


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    beds = bed_items(json.loads(path.read_text(encoding="utf-8")))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract["formatVersion"] != 1 or not contract["tasks"] or contract["active"] < 1:
        raise RuntimeError("Invalid tasks contract")
    digest = hashlib.sha256(json.dumps({"beds": beds, "contract": contract}, sort_keys=True).encode())
    for name in ("build_tasks.py", "bestiary_store.py"):
        digest.update(Path(__file__).with_name(name).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    stamp = digest.hexdigest()
    paths = (SAVE, COMPONENT, WIDGET)
    present = all(pp.ASSETS.does_asset_exist(p) for p in paths)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
    if stored == stamp and "--force" not in argv:
        for p in paths:
            pp.compiled(pp.ASSETS.load_asset(p))
    elif "--check" in argv:
        raise RuntimeError(f"Rebuild the tasks (stored {stored[:16]}, want {stamp[:16]})")
    else:
        for p in (STATS, REST):
            if not pp.ASSETS.does_asset_exist(p):
                raise RuntimeError("Missing tasks dependency " + p)
        save_class = create_save()
        bp = build_component(save_class, contract, beds)
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, stamp)
        save(bp)
        widget = build_widget(contract["panel"])
        save(widget)
    u.log(f"LUNDEN_TASKS_OK {len(contract['tasks'])} tasks {len(contract['signals'])} signals beds {len(beds)} {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
