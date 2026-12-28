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
                   Describe(): the window's heading, bonus line and task list (#2699: the completed hidden fishing
                     quest's card on top; QuestStep / QuestHas / QuestCard, fish_quest.py). Choose(Ids): today's set given from
                     outside before any goal (a test). ShiftDay(Days): moves the component's day (test only; 0 in play).
                   #2646, the day's chores shared with the other players in the room (#1976: src/choresync.js,
                     cloudflare/chores.js, main.js ghosts.onChores, TasksManager.completeGoal(task, goal, by)):
                     Register(Task, Goal, Mine, Name, Tell) is completeGoal: CompleteGoal(Task, Goal) is our own hands
                     (by null: told to the room), CompleteShared(Task, Goal, Mine, Name) the room's word (Mine: by true,
                     the room remembers that it was ours; else by the helper's name). A goal of somebody else is kept in
                     Shared; when the last goal falls into place we are paid only if one goal was our own, otherwise the
                     task is done for nothing (Points 0, not counted, no day bonus: taskPaid). Key(): the helper key
                     (lunden.helperKey), 16 random hex digits kept in the record. SyncShared() (0.2 s) reads the
                     launcher's Shared rows from BPC_LundenSharedRoom: a new `ch <welcomes>` is a new connection, so
                     Hello() says `hi` and re-sends today's own goals; each new `cg rev day task goal mine name` row of
                     today goes to CompleteShared. SetManual/StepShared/SentShared: the PIE test feeds the rows itself.
                   #2919, the badges of the room's word (main.js tasks.onDoneByOthers and ghosts.onChores, stats.js badge):
                     Notice(Words) puts a line on the badge (WBP_LundenBasketBadge, at most BadgeMax lines, each for
                     BadgeSeconds; the same text again restarts its time) and keeps it in Said for the tests; ShowBadge()
                     redraws it and drops the lines whose time is up. CompleteShared with another player's new goal says
                     "<name> hjälpte till med ett uppdrag"; a task finished wholly by the others says
                     "\"<title>\" blev klart av de andra – inga poäng den här gången" first, as on the web.
  WBP_LundenTasks  the menu's "Vardagsuppdrag" window (ui-extensions.json row Tasks), also opened by the note (FromNote:
                   the cursor while it is open, E or Escape give the game back). #2888: "Tips: På/Av" (SetHints), and
                   showing it reads the list (Read).
  #2888, the note in the cup cabinet (src/tasks.js build3DCard, read, setHints, discover):
                   HintsOn() / SetHints(On): lunden.taskHints, kept in the record (HintsOff; a record from before is on).
                   Read(): reading the list makes the hidden tasks without a discovery event (tidyHall) known (Shown, kept
                     across days), so a later day's selection may pick them; today's set never changes.
                   Discover(Id): a hidden task's own discovery (grillChicken: chickenPanRefused / chickenPlaced on the
                     grill), for the flow that ports it. #3157: RestartTask(Task) -> Restarted: a selected, unfinished task
                     starts over with no goal (failChickenCycle; BP_LundenOven lays out the new raw chicken). NoteCard(): the note's lines. Revision: raised by every Store, so the
                     note redraws only when the record changed.
  BP_LundenTaskNote / WBP_LundenTaskCard  the note's actor (an interaction listener; E on its use target opens the window
                   with FromNote) and its paper, placed on the cup cabinet door by build_task_note.py.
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
import fish_quest  # #2699
import build_task_note as note_place  # #2888
import tasks_audio  # #2888: the pling
import asset_reuse  # #3158: the note's lit paper
import build_task_card_font as font_maker  # #3158: the note's font (made in the whole editor)
from menu_look import box_brush, css, picture_brush, texture_settings  # #3055: the cards' look (the web's CSS colours)
import player_parts as pp
from build_drawings import ensure_asset, save
from build_network_peers import split, string_eq

ROOT = "/Game/Lunden/Tasks"
SAVE = ROOT + "/SG_LundenTasks"
COMPONENT = ROOT + "/BPC_LundenTasks"
WIDGET = ROOT + "/WBP_LundenTasks"
STATS = "/Game/Lunden/Stats/BPC_LundenStats"
REST = "/Game/Lunden/Player/BPC_LundenRest"
BADGE = "/Game/Lunden/Basketball/WBP_LundenBasketBadge"  # #2919: the web's stats.js badge line (build_basketball.py)
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"  # the launcher's Shared rows and SendShared (#2293)
RC = pp.class_path(ROOM)
ME = pp.class_path(COMPONENT) + ":"
WME = pp.class_path(WIDGET) + ":"
PREFIX = "LundenTasks-"
HALL_TASK = "tidyHall"  # #2899: src/tasks.js, the hall task (available only while the hall is not already tidy)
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
           "Watch", "Start", "Choose", "ShiftDay", "Register", "CompleteShared", "NoteOther", "TellGoal", "Key", "Tell",
           "SetManual", "Hello", "ReadRow", "StepShared", "OfflineShared", "SyncShared", "Read", "Discover", "HintsOn",
           "SetHints", "NoteCard", "IsShown", "SetHallTidy", "Notice", "ShowBadge", "RestartTask", "PadCard", "QuestCards", "Cards", "QuestDone") + fish_quest.METHODS
SYNC_SECONDS = 0.2  # how often the launcher's Shared rows are read (bedcare and watering read them as often)
HEX = "0123456789abcdef"  # src/choresync.js newHelperKey: 8 random bytes as 16 hex digits
WATCH_SECONDS = 0.2  # how often the rest is looked at (assumption; a rest's entry glide takes REST.move = 0.45 s)
BEDS = ("furn_bed_", "furn_bunk_", "furn_daybed_")  # src/bedcare.js: the movable pieces with bedCareCount
INK = u.LinearColor(.05, .09, .12, 1)
HINT_ON = "(R=0.330000,G=0.580000,B=1.000000,A=1.000000)"  # the web's .hints-toggle button.on #2a7ad2, lightened: it tints the button's grey (*assumption*)
HINT_OFF = "(R=1.000000,G=0.950000,B=0.820000,A=1.000000)"  # its off colour #f0ebd8 (*assumption*, as above)
SEP = " · "
BADGE_TICK = 0.2  # how often a shown badge looks at its lines' time (*assumption*; the web removes each at its own timeout)
NOTE_REDRAW_SECONDS = 0.5  # how often the note looks at the record's revision (*assumption*; the web redraws on change)
# #3055: the window's cards (index.html #task-note .task-card, src/tasks.js renderUI). The web writes ☑ / ☐ / ✓ as text and
# 🎣 / 💡 as emoji, which the Unreal UI fonts cannot draw: they are pictures here (ui-art/marks drawn by task-marks.py, the
# emoji from Noto Emoji as the menu's icons).
ART = REPO / "tools/unreal-engine/ui-art"
ART_TAG = "Lunden.TaskArtHash"
ART_FOLDER = "/Game/Lunden/Generated/Tasks/Art"  # (generated, like the pling: not versioned)
MARKS = {"BoxOff": "marks/box-off.png", "BoxOn": "marks/box-on.png", "Tick": "marks/tick.png",
         "Fishing": "icons/fishing.png", "Hint": "icons/hint.png",
         "Clipboard": "icons/tasks.png"}  # #3158: the note's 📋 (the menu's tasks icon, Noto Emoji)
STRIKE = "/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"  # the strike-through's brush (tinted by the text)
CARD_FILL, CARD_EDGE = "#fffdf5", "#e2dac2"  # .task-card background and border
DONE_FILL, DONE_EDGE = "#edf7ed", "#c3e6cb"  # .task-card.done
DONE_INK = "#2e7d32"  # .task-badge
HINT_FILL, HINT_INK = "#fff4d1", "#6a5837"  # .task-hint
DONE_OPACITY = 0.65  # .task-goals li.goal-done opacity
# #3158: the note's paper (src/tasks.js build3DCard drawCard): the canvas's ink, fill and edge, its fonts in canvas pixels turned
# to Slate points (x 72/96), a lit material (the web's MeshStandardMaterial, roughness 0.8) and the rich text styles of its lines
NOTE_INK, NOTE_FILL, NOTE_EDGE = "#23324a", "#fffdf0", "#c2baa2"
NOTE_SIZES = {"title": 36 * .75, "top": 20 * .75, "task": 27 * .75, "goal": 22 * .75}  # bold 36px, 20px, bold 27px, 22px
NOTE_ROUGHNESS = 0.8
PAPER_MATERIAL = ROOT + "/M_LundenTaskPaper"
NOTE_STYLES = ROOT + "/DT_LundenTaskCardStyles"
CARD_TREE = "Lunden.TaskCardTree"
CARD_TREE_VERSION = "2"  # #3158: the paper's edge, 📋 and the rich text lines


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
    # (#2646: Shared, today's goals of other players, so a record from before keeps every goal its own, as the web leaves
    # `own` out while every goal is ours; HelperKey, the room's key for this player, lunden.helperKey)
    pp.variables(bp, {"Day": pp.STRING, "Selected": STRINGS, "Goals": STRINGS, "Done": STRINGS, "Points": COUNTS,
                      "Counts": COUNTS, "BonusDays": COUNTS, "BonusPoints": pp.INT, "Shared": STRINGS, "HelperKey": pp.STRING,
                      "HintsOff": pp.BOOL, "Shown": STRINGS,  # (#2888: the tips toggle and the hidden tasks made known)
                      "HallTidy": pp.BOOL})  # (#2899: the jacket and the shoes are both put away, BPC_LundenHand HallWatch)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def component_functions(bp, save_class):
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)
    badge_functions(bp)  # #2919 (first: Register and CompleteShared call Notice)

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
    g.set("Revision", g.op("Add_IntInt", A=g.get("Revision"), B=1))  # (#2888: the note redraws when it changes)
    slot = g.node_of(ME + "Slot")
    g.branch(pp.out(slot, "Valid"))
    g.run(GAME + "SaveGameToSlot", SaveGameObject=p["Tasks"], SlotName=pp.out(slot, "Slot"), UserIndex=0)

    # TasksManager.ensureDay: today's goals cleared; the visible tasks shuffled (Fisher-Yates), the first Active kept
    g, p = pp.function(bp, "NewDay", [("Tasks", ref)])
    t = p["Tasks"]
    g.set("Day", g.pure(ME + "Today", result="Day"), sg, t)
    for key in ("Goals", "Done", "Shared"):
        g.run(A + "Array_Clear", TargetArray=field(g, key, t))
    g.run(MAP + "Map_Clear", TargetMap=field(g, "Points", t))
    g.run(A + "Array_Clear", TargetArray=g.get("Pool"))
    task, index, done = g.loop(g.get("TaskIds"))
    after = g.fork(done, 500)
    # (#2888: a hidden task joins once it is known, TasksManager.available: shown)
    g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.item(g.get("TaskHidden"), index)), B=has(g, field(g, "Shown", t), task)))
    # (#2899: TasksManager.available: no hall work while the jacket and the shoes are both already put away)
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.pure(S + "EqualEqual_StrStr", A=task, B=HALL_TASK), B=field(g, "HallTidy", t))))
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

    def tasks(chain):
        return lget(chain, "Record")

    g, p = pp.function(bp, "Tell", [("Command", pp.STRING)], [("Sent", pp.BOOL)])
    keep = g.fork(g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("SentShared")), B=63)), 300)
    g.run(A + "Array_Clear", TargetArray=g.get("SentShared"))
    join = g.at(g.g.add_branch_node())  # (both paths go on through one always-true branch)
    pp.feed(join, "Condition", True)
    pp.link(g.exec, pp.inp(join, "execute"))
    pp.link(keep.exec, pp.inp(join, "execute"))
    g = g.fork(pp.out(join, "then"), 0)
    g.run(A + "Array_Add", TargetArray=g.get("SentShared"), NewItem=p["Command"])
    real = g.branch(g.get("Manual"))
    g.ret(Sent=True)
    g = g.fork(real, 450)
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Room")))
    g.ret(Sent=g.pure(RC + ":SendShared", g.get("Room"), result="Sent", Command=p["Command"]))

    g, p = pp.function(bp, "SetManual", [("On", pp.BOOL)])
    g.set("Manual", p["On"])

    # lunden.helperKey: made once (16 random hex digits) and kept with the player's own record
    g, _ = pp.function(bp, "Key", outputs=[("Key", pp.STRING)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    known = g.fork(g.branch(g.pure(S + "IsEmpty", InString=field(g, "HelperKey", tasks(g)))), 1000)
    local(g, "Made", pp.STRING, "")
    _, done = g.count(0, 15)
    after = g.fork(done, 400)
    lset(g, "Made", cat(g, lget(g, "Made"), g.pure(S + "GetSubstring", SourceString=HEX,
                                                    StartIndex=g.op("RandomIntegerInRange", Min=0, Max=15), Length=1)))
    g = after
    g.set("HelperKey", lget(g, "Made"), sg, tasks(g))
    g.run(ME + "Store", Tasks=tasks(g))
    g.ret(Key=lget(g, "Made"))
    known.ret(Key=field(known, "HelperKey", tasks(known)))

    g, p = pp.function(bp, "NoteOther", [("Tasks", ref), ("Key", pp.STRING), ("Name", pp.STRING), ("Other", pp.BOOL)])
    g.branch(p["Other"])
    g.run(A + "Array_AddUnique", TargetArray=field(g, "Shared", p["Tasks"]), NewItem=p["Key"])
    g.run(A + "Array_AddUnique", TargetArray=g.get("HelpedBy"), NewItem=p["Name"])

    # tasks.onGoal (main.js): our goal is told to the room while connected; offline, the next welcome re-sends it
    g, p = pp.function(bp, "TellGoal", [("Task", pp.STRING), ("Goal", pp.STRING), ("Send", pp.BOOL)])
    g.branch(g.op("BooleanAND", A=p["Send"], B=g.get("Live")))
    g.run(ME + "Tell", Command=cat(g, "shared\tch\tg\t", g.pure(ME + "Key", result="Key"), "\t", g.pure(ME + "Today", result="Day"),
                                   "\t", p["Task"], "\t", p["Goal"]))

    # TasksManager.completeGoal + triggerTaskComplete + awardTask + addTaskDayBonus
    # (#2646: Mine false is another player's goal, by = name; Tell: our own new goal is told to the room, by = null)
    g, p = pp.function(bp, "Register", [("Task", pp.STRING), ("Goal", pp.STRING), ("Mine", pp.BOOL), ("Name", pp.STRING),
                                        ("Tell", pp.BOOL)], [("Changed", pp.BOOL)])
    key = cat(g, p["Task"], ".", p["Goal"])
    g.branch(has(g, g.get("GoalKeys"), key))
    g.run(ME + "Key")  # (made and saved before the record below is read, so writing that record back keeps it)
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))

    g.branch(has(g, field(g, "Selected", tasks(g)), p["Task"]))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Done", tasks(g)), p["Task"])))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Goals", tasks(g)), key)))
    g.run(A + "Array_Add", TargetArray=field(g, "Goals", tasks(g)), NewItem=key)
    g.run(ME + "NoteOther", Tasks=tasks(g), Key=key, Name=p["Name"], Other=g.op("Not_PreBool", A=p["Mine"]))
    g.run(ME + "TellGoal", Task=p["Task"], Goal=p["Goal"], Send=g.op("BooleanAND", A=p["Mine"], B=p["Tell"]))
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
    # (#1976: paid only when at least one goal was our own; done wholly by the others it is done, for nothing)
    local(g, "Own", pp.BOOL, "false")
    goal, index, done = g.loop(g.get("GoalKeys"))
    after = g.fork(done, 1000)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("GoalTasks"), index), B=p["Task"]))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Shared", tasks(g)), goal)))
    lset(g, "Own", True)
    g = after
    others = g.fork(g.branch(lget(g, "Own")), 1150)
    others.run(A + "Array_Add", TargetArray=field(others, "Done", tasks(others)), NewItem=p["Task"])
    others.run(MAP + "Map_Add", TargetMap=field(others, "Points", tasks(others)), Key=p["Task"], Value=0)
    others.run(ME + "Store", Tasks=tasks(others))
    title = others.item(others.get("TaskTitles"), others.pure(A + "Array_Find", TargetArray=others.get("TaskIds"), ItemToFind=p["Task"]))
    others.run(ME + "Notice", Words=cat(others, others.get("DoneBefore"), title, others.get("DoneAfter")))  # (tasks.onDoneByOthers)
    others.ret(Changed=True)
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
    # #2888: one of our own tasks done: the pling, without a position (src/tasks.js triggerTaskComplete)
    g.set("Plings", g.op("Add_IntInt", A=g.get("Plings"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("PlingSound"))
    # #3055: src/stats.js awardTask: badge(`📋 Uppdrag klart: ${title} · +${points}`) (the badge line has no emoji)
    g.run(ME + "Notice", Words=cat(g, g.get("PaidWords"), g.item(g.get("TaskTitles"), i), SEP, "+", num(g, reward)))
    local(g, "All", pp.BOOL, "true")
    picked, _, done = g.loop(field(g, "Selected", tasks(g)))
    after = g.fork(done, 1200)
    # (addTaskDayBonus: every selected task done and paid, taskPaid; one done by the others for nothing was not paid)
    g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=has(g, field(g, "Done", tasks(g)), picked)),
                  B=g.op("LessEqual_IntInt", A=found(g, field(g, "Points", tasks(g)), picked), B=0)))
    lset(g, "All", False)
    g = after
    day = field(g, "Day", tasks(g))
    full = g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=field(g, "Selected", tasks(g))), B=g.get("Active"))
    fresh = g.op("Not_PreBool", A=g.pure(MAP + "Map_Contains", TargetMap=field(g, "BonusDays", tasks(g)), Key=day))
    paid = g.fork(g.branch(g.op("BooleanAND", A=lget(g, "All"), B=g.op("BooleanAND", A=full, B=fresh))), 1500)
    g.run(MAP + "Map_Add", TargetMap=field(g, "BonusDays", tasks(g)), Key=day, Value=g.get("DayBonus"))
    g.set("BonusPoints", g.op("Add_IntInt", A=field(g, "BonusPoints", tasks(g)), B=g.get("DayBonus")), sg, tasks(g))
    g.run(ME + "Store", Tasks=tasks(g))
    # #3055: awardTask: badge(`Alla uppdrag avklarade · +${dailyBonus}`) after the task's own
    g.run(ME + "Notice", Words=cat(g, "Alla uppdrag avklarade", SEP, "+", num(g, g.get("DayBonus"))))
    g.ret(Changed=True)
    paid.run(ME + "Store", Tasks=tasks(paid))
    paid.ret(Changed=True)

    # CompleteGoal: a goal our own hands completed (completeGoal(task, goal), by null: told to the room)
    g, p = pp.function(bp, "CompleteGoal", [("Task", pp.STRING), ("Goal", pp.STRING)], [("Changed", pp.BOOL)])
    g.ret(Changed=g.pure(ME + "Register", result="Changed", Task=p["Task"], Goal=p["Goal"], Mine=True, Name="", Tell=True))

    # #3157: RestartTask(Task) -> Restarted: src/tasks.js failChickenCycle and update's renewal: a selected, unfinished task
    # starts over, today's goals of it (our own and the others') cleared; a done or unchosen task is left alone (no reward)
    g, p = pp.function(bp, "RestartTask", [("Task", pp.STRING)], [("Restarted", pp.BOOL)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    chosen = g.branch(has(g, field(g, "Selected", tasks(g)), p["Task"]))
    g.fork(chosen, g.y + 200).ret(Restarted=False)
    done = g.branch(g.op("Not_PreBool", A=has(g, field(g, "Done", tasks(g)), p["Task"])))
    g.fork(done, g.y + 200).ret(Restarted=False)
    goal, index, over = g.loop(g.get("GoalKeys"))
    after = g.fork(over, 600)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("GoalTasks"), index), B=p["Task"]))
    g.run(A + "Array_RemoveItem", TargetArray=field(g, "Goals", tasks(g)), Item=goal)
    g.run(A + "Array_RemoveItem", TargetArray=field(g, "Shared", tasks(g)), Item=goal)
    g = after
    g.run(ME + "Store", Tasks=tasks(g))
    g.ret(Restarted=True)

    # CompleteShared: the room's word on a goal (main.js ghosts.onChores: by true when it was ours, else the helper's name)
    g, p = pp.function(bp, "CompleteShared", [("Task", pp.STRING), ("Goal", pp.STRING), ("Mine", pp.BOOL), ("Name", pp.STRING)],
                       [("Changed", pp.BOOL)])
    local(g, "Took", pp.BOOL, "false")
    lset(g, "Took", g.pure(ME + "Register", result="Changed", Task=p["Task"], Goal=p["Goal"], Mine=p["Mine"], Name=p["Name"], Tell=False))
    # (#2919, main.js: `if (tasks.completeGoal(…) && !r.mine) badge(`${r.name || 'En annan spelare'} hjälpte till med ett uppdrag`)`)
    quiet = g.branch(g.op("BooleanAND", A=lget(g, "Took"), B=g.op("Not_PreBool", A=p["Mine"])))
    name = g.op("SelectString", A=g.get("Anyone"), B=p["Name"], bPickA=g.pure(S + "IsEmpty", InString=p["Name"]))
    g.run(ME + "Notice", Words=cat(g, name, g.get("Helped")))
    g.ret(Changed=True)
    g.fork(quiet, g.y + 300).ret(Changed=lget(g, "Took"))

    # main.js ghosts.onChores on a welcome: who we are, then the goals our own hands completed today
    g, _ = pp.function(bp, "Hello")
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    g.run(ME + "Tell", Command=cat(g, "shared\tch\thi\t", g.pure(ME + "Key", result="Key")))
    goal, _, _ = g.loop(field(g, "Goals", tasks(g)))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Shared", tasks(g)), goal)))
    g.run(ME + "Tell", Command=cat(g, "shared\tch\tg\t", g.pure(ME + "Key", result="Key"), "\t", field(g, "Day", tasks(g)), "\t",
                                   g.pure(S + "Replace", SourceString=goal, From=".", To="\t")))

    # One Shared row: `ch welcomes` (a new connection) or `cg rev day task goal mine name` (a goal the room told of)
    g, p = pp.function(bp, "ReadRow", [("Fields", STRINGS)])
    f = p["Fields"]
    size = g.pure(A + "Array_Length", TargetArray=f)
    goal_row = g.fork(g.branch(g.op("BooleanAND", A=string_eq(g, g.item(f, 0), "ch"), B=g.op("GreaterEqual_IntInt", A=size, B=2))), 700)
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(f, 1), B=g.get("RoomSeen")))
    g.set("RoomSeen", g.item(f, 1))
    g.set("SeenRev", 0)
    g.set("TopRev", 0)
    g.set("Live", True)
    g.run(ME + "Hello")
    g = goal_row
    g.branch(g.op("BooleanAND", A=string_eq(g, g.item(f, 0), "cg"),
                  B=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=size, B=7), B=g.get("Live"))))
    rev = g.pure(S + "Conv_StringToInt", InString=g.item(f, 1))
    g.branch(g.op("Greater_IntInt", A=rev, B=g.get("SeenRev")))
    g.set("TopRev", g.op("Max", A=g.get("TopRev"), B=g.pure(S + "Conv_StringToInt", InString=g.item(f, 1))))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(f, 2), B=g.pure(ME + "Today", result="Day")))  # (r.d !== tasks.day: skipped)
    g.run(ME + "CompleteShared", Task=g.item(f, 3), Goal=g.item(f, 4), Mine=string_eq(g, g.item(f, 5), "1"), Name=g.item(f, 6))

    g, p = pp.function(bp, "StepShared", [("Packet", pp.STRING)])
    g.set("TopRev", g.get("SeenRev"))
    row, _, done = g.loop(split(g, p["Packet"], "\n"))
    g.run(ME + "ReadRow", Fields=split(g, row, "\t"))
    g = g.fork(done, 400)
    g.set("SeenRev", g.op("Max", A=g.get("SeenRev"), B=g.get("TopRev")))

    g, _ = pp.function(bp, "OfflineShared")
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("RoomSeen"), B=""))
    g.set("RoomSeen", "")
    g.set("Live", False)

    g, _ = pp.function(bp, "SyncShared")
    g.branch(g.op("Not_PreBool", A=g.get("Manual")))  # (the PIE test feeds StepShared itself)
    known = g.branch(g.op("Not_PreBool", A=g.pure(SYS + "IsValid", Object=g.get("Room"))))
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    pawn = g.pure("Controller:K2_GetPawn", pc)
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=RC), ROOM))
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(known, pp.inp(after, "execute"))
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Room")))
    offline = g.branch(g.get("Joined", RC, g.get("Room")))
    g.run(ME + "StepShared", Packet=g.get("Previous", RC, g.get("Room")))
    g.fork(offline, 600).run(ME + "OfflineShared")

    # TasksManager.renderUI: heading, bonus line and the cards (title · +points, Utfört, goals, the hint)
    # #2699: the hidden fishing quest (fish_quest.py), whose card Describe puts on top once it is completed
    fish_quest.build(bp, ME, local, lset, lget, cat, found)

    g, _ = pp.function(bp, "Describe", outputs=[("Heading", pp.STRING), ("Bonus", pp.STRING), ("Body", pp.STRING)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    local(g, "Text", pp.STRING, "")
    lset(g, "Text", g.pure(ME + "QuestCard", result="Text"))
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
                bPickA=g.op("BooleanOR", A=has(g, field(g, "Done", tasks(g)), picked), B=field(g, "HintsOff", tasks(g))))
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

    card_functions(bp, sg, ref, field, tasks)  # #3055
    note_functions(g, bp, sg, ref, field, tasks)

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
    # (#2646: the helper key is made before any goal, so a record a goal writes back already carries it)
    g.run(ME + "Key")
    g.run(SYS + "K2_SetTimer", FunctionName="Watch", Time=WATCH_SECONDS, bLooping=True)
    g.run(SYS + "K2_SetTimer", FunctionName="SyncShared", Time=SYNC_SECONDS, bLooping=True)

    # Today's set given from outside (a test): only before any goal of the day, only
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
    g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.item(g.get("TaskHidden"), i)), B=has(g, field(g, "Shown", tasks(g)), wanted)))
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


def badge_functions(bp):
    """#2919: stats.js badge(text, false): a line for BadgeSeconds, the same text again restarts it, at most BadgeMax."""
    now = lambda g: g.pure(GAME + "GetRealTimeSeconds")  # (the web's setTimeout runs on while the menu pauses the game)
    g, _ = pp.function(bp, "ShowBadge")
    local(g, "Lines", STRINGS)
    local(g, "Until", pp.array(pp.REAL))
    until, i, done = g.loop(g.get("BadgeUntil"))
    after = g.fork(done, 500)
    g.branch(g.op("Greater_DoubleDouble", A=until, B=now(g)))
    g.run(A + "Array_Add", TargetArray=lget(g, "Lines"), NewItem=g.item(g.get("BadgeLines"), i))
    g.run(A + "Array_Add", TargetArray=lget(g, "Until"), NewItem=until)
    g = after
    g.set("BadgeLines", lget(g, "Lines"))
    g.set("BadgeUntil", lget(g, "Until"))
    made = g.branch(g.op("Not_PreBool", A=g.pure(SYS + "IsValid", Object=g.get("Badge"))))
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(BADGE))
    pp.feed(widget, "OwningPlayer", pc)
    g.step(widget)
    g.set("Badge", pp.out(widget, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("Badge"), ZOrder=3)
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(made, pp.inp(join, "execute"))
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Badge")))
    empty = g.fork(g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("BadgeLines")), B=0)), g.y + 500)
    g.set("BadgeText", g.pure(S + "JoinStringArray", SourceArray=g.get("BadgeLines"), Separator="\n"))
    g.run(pp.class_path(BADGE) + ":ShowLine", g.get("Badge"), Text=g.get("BadgeText"))
    g.run(UMG + "Widget:SetVisibility", g.get("Badge"), InVisibility="HitTestInvisible")
    g.run(SYS + "K2_SetTimer", FunctionName="ShowBadge", Time=BADGE_TICK, bLooping=False)
    empty.set("BadgeText", "")
    empty.run(UMG + "Widget:SetVisibility", empty.get("Badge"), InVisibility="Collapsed")


    g, p = pp.function(bp, "Notice", [("Words", pp.STRING)])
    g.run(A + "Array_Add", TargetArray=g.get("Said"), NewItem=p["Words"])
    local(g, "At", pp.INT, "-1")  # (kept: a pure Find would be asked again after the first removal)
    lset(g, "At", g.pure(A + "Array_Find", TargetArray=g.get("BadgeLines"), ItemToFind=p["Words"]))
    at = lget(g, "At")
    fresh = g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    g.run(A + "Array_Remove", TargetArray=g.get("BadgeLines"), IndexToRemove=at)
    g.run(A + "Array_Remove", TargetArray=g.get("BadgeUntil"), IndexToRemove=at)
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(fresh, pp.inp(join, "execute"))
    g.run(A + "Array_Add", TargetArray=g.get("BadgeLines"), NewItem=p["Words"])
    g.run(A + "Array_Add", TargetArray=g.get("BadgeUntil"), NewItem=g.op("Add_DoubleDouble", A=now(g), B=g.get("BadgeSeconds")))
    full = g.fork(g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("BadgeLines")), B=g.get("BadgeMax"))), g.y + 400)
    g.run(A + "Array_Remove", TargetArray=g.get("BadgeLines"), IndexToRemove=0)
    g.run(A + "Array_Remove", TargetArray=g.get("BadgeUntil"), IndexToRemove=0)
    g.run(ME + "ShowBadge")
    full.run(ME + "ShowBadge")

def merge(g, *others):
    """Continue `g` after its own chain and the exec pins `others` (an always-true branch both run into)."""
    join = g.at(g.g.add_branch_node())
    pp.feed(join, "Condition", True)
    if g.exec is not None:
        pp.link(g.exec, pp.inp(join, "execute"))
    for pin in others:
        pp.link(pin, pp.inp(join, "execute"))
    g.exec = pp.out(join, "then")
    return g


def card_functions(bp, sg, ref, field, tasks):
    """#3055: the window's cards as data (renderUI): Cards() fills CardTitles, CardDone, CardQuest, CardHints (one per card,
    padded to MaxCards with empty titles) and CardGoals, CardTicks (MaxGoals per card, padded with empty labels)."""
    def pad_goals(g):
        last = g.op("Subtract_IntInt", A=g.op("Multiply_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("CardTitles")),
                                              B=g.get("MaxGoals")), B=1)
        _, done = g.count(g.pure(A + "Array_Length", TargetArray=g.get("CardGoals")), last)
        after = g.fork(done, g.y + 300)
        g.run(A + "Array_Add", TargetArray=g.get("CardGoals"), NewItem="")
        g.run(A + "Array_Add", TargetArray=g.get("CardTicks"), NewItem=False)
        return after

    def card(g, title, done, quest, hint):
        g.run(A + "Array_Add", TargetArray=g.get("CardTitles"), NewItem=title)
        g.run(A + "Array_Add", TargetArray=g.get("CardDone"), NewItem=done)
        g.run(A + "Array_Add", TargetArray=g.get("CardQuest"), NewItem=quest)
        g.run(A + "Array_Add", TargetArray=g.get("CardHints"), NewItem=hint)

    def goal(g, label, ticked):
        g.run(A + "Array_Add", TargetArray=g.get("CardGoals"), NewItem=label)
        g.run(A + "Array_Add", TargetArray=g.get("CardTicks"), NewItem=ticked)

    g, _ = pp.function(bp, "PadCard")
    pad_goals(g)

    # renderUI secretQuests: the completed hidden quest's card on top (🎣, done, its steps, "(frivilligt)")
    g, _ = pp.function(bp, "QuestCards")
    g.branch(g.pure(ME + "QuestHas", result="Has", Step="t"))
    card(g, g.get("QuestCardTitle"), True, True, "")
    step, i, done = g.loop(g.get("QuestSteps"))
    after = g.fork(done, 700)
    extra = g.op("SelectString", A=g.get("QuestOptionalWord"), B="", bPickA=g.item(g.get("QuestOptional"), i))
    goal(g, cat(g, g.item(g.get("QuestLabels"), i), extra), g.pure(ME + "QuestHas", result="Has", Step=step))
    after.run(ME + "PadCard")

    g, _ = pp.function(bp, "Cards")
    for key in ("CardTitles", "CardDone", "CardQuest", "CardHints", "CardGoals", "CardTicks"):
        g.run(A + "Array_Clear", TargetArray=g.get(key))
    g.run(ME + "QuestCards")
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    picked, i, done = g.loop(g.get("TaskIds"))  # (the definitions' order, as Describe)
    after = g.fork(done, 2400)
    g.branch(has(g, field(g, "Selected", tasks(g)), picked))
    finished = has(g, field(g, "Done", tasks(g)), picked)
    count = found(g, field(g, "Counts", tasks(g)), picked)
    due = g.op("SelectInt", A=g.item(g.get("TaskAgain"), i), B=g.item(g.get("TaskFirst"), i),
               bPickA=g.op("Greater_IntInt", A=count, B=0))
    points = g.op("SelectInt", A=found(g, field(g, "Points", tasks(g)), picked), B=due, bPickA=finished)
    hint = g.op("SelectString", A="", B=cat(g, "Tips: ", g.item(g.get("TaskHints"), i)),
                bPickA=g.op("BooleanOR", A=finished, B=field(g, "HintsOff", tasks(g))))
    card(g, cat(g, g.item(g.get("TaskTitles"), i), SEP, "+", num(g, points)), finished, False, hint)
    key, j, inner = g.loop(g.get("GoalKeys"))
    card_end = g.fork(inner, 1200)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("GoalTasks"), j), B=picked))
    goal(g, g.item(g.get("GoalLabels"), j), has(g, field(g, "Goals", tasks(g)), key))
    card_end.run(ME + "PadCard")
    g = after
    _, filled = g.count(g.pure(A + "Array_Length", TargetArray=g.get("CardTitles")), g.op("Subtract_IntInt", A=g.get("MaxCards"), B=1))
    end = g.fork(filled, 1800)
    card(g, "", False, False, "")
    end.run(ME + "PadCard")

    # main.js fishQuest onDone: badge(`🎣 Hemligt uppdrag klart: Fiskelycka! +150`) and sfx.pling(null, 1.4)
    g, _ = pp.function(bp, "QuestDone")
    g.run(ME + "Notice", Words=g.get("QuestBadge"))
    g.set("QuestPlings", g.op("Add_IntInt", A=g.get("QuestPlings"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("QuestPlingSound"))


def note_functions(g, bp, sg, ref, field, tasks):
    """#2888: reading the list, a hidden task's discovery, the tips toggle and the note's lines."""
    # TasksManager.read: the hidden tasks without a discovery event join the known ones (kept across days)
    g, _ = pp.function(bp, "Read", outputs=[("Added", pp.INT)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    local(g, "Count", pp.INT, "0")
    task, i, done = g.loop(g.get("TaskIds"))
    after = g.fork(done, 700)
    g.branch(g.item(g.get("TaskHidden"), i))
    g.branch(g.pure(S + "IsEmpty", InString=g.item(g.get("TaskDiscovery"), i)))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Shown", tasks(g)), task)))
    g.run(A + "Array_Add", TargetArray=field(g, "Shown", tasks(g)), NewItem=task)
    lset(g, "Count", g.op("Add_IntInt", A=lget(g, "Count"), B=1))
    g = after
    none = g.branch(g.op("Greater_IntInt", A=lget(g, "Count"), B=0))
    g.run(ME + "Store", Tasks=tasks(g))
    g.ret(Added=lget(g, "Count"))
    g.fork(none, 900).ret(Added=0)

    # TasksManager.discover(id): one hidden task made known by its own event
    g, p = pp.function(bp, "Discover", [("Id", pp.STRING)], [("Changed", pp.BOOL)])
    i = g.pure(A + "Array_Find", TargetArray=g.get("TaskIds"), ItemToFind=p["Id"])
    g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    g.branch(g.item(g.get("TaskHidden"), i))
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    g.branch(g.op("Not_PreBool", A=has(g, field(g, "Shown", tasks(g)), p["Id"])))
    g.run(A + "Array_Add", TargetArray=field(g, "Shown", tasks(g)), NewItem=p["Id"])
    g.run(ME + "Store", Tasks=tasks(g))
    g.ret(Changed=True)

    # #2899: the hall's jacket and shoes (BPC_LundenHand HallWatch): they lie in the hall once tidyHall is known (the web's
    # tasksShown), and a hall that is already tidy keeps the task out of a later day's selection (TasksManager.available)
    g, p = pp.function(bp, "IsShown", [("Id", pp.STRING)], [("Shown", pp.BOOL)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    g.ret(Shown=has(g, field(g, "Shown", tasks(g)), p["Id"]))

    g, p = pp.function(bp, "SetHallTidy", [("Tidy", pp.BOOL)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    g.branch(g.op("NotEqual_BoolBool", A=field(g, "HallTidy", tasks(g)), B=p["Tidy"]))
    g.set("HallTidy", p["Tidy"], sg, tasks(g))
    g.run(ME + "Store", Tasks=tasks(g))

    # lunden.taskHints (loadHints: on unless 'false'), per player as playerLocalStorage
    g, _ = pp.function(bp, "HintsOn", outputs=[("On", pp.BOOL)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    g.ret(On=g.op("Not_PreBool", A=field(g, "HintsOff", tasks(g))))

    g, p = pp.function(bp, "SetHints", [("On", pp.BOOL)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    g.set("HintsOff", g.op("Not_PreBool", A=p["On"]), sg, tasks(g))
    g.run(ME + "Store", Tasks=tasks(g))

    # build3DCard's drawCard: the day (or the bonus line), then each task (title · +points, Utfört) and its goals
    g, _ = pp.function(bp, "NoteCard", outputs=[("Top", pp.STRING), ("Body", pp.STRING)])
    local(g, "Record", ref)
    lset(g, "Record", pp.out(g.node_of(ME + "LoadTasks"), "Tasks"))
    local(g, "Text", pp.STRING, "")
    picked, i, done = g.loop(g.get("TaskIds"))
    after = g.fork(done, 1800)
    g.branch(has(g, field(g, "Selected", tasks(g)), picked))
    finished = has(g, field(g, "Done", tasks(g)), picked)
    count = found(g, field(g, "Counts", tasks(g)), picked)
    due = g.op("SelectInt", A=g.item(g.get("TaskAgain"), i), B=g.item(g.get("TaskFirst"), i),
               bPickA=g.op("Greater_IntInt", A=count, B=0))
    points = g.op("SelectInt", A=found(g, field(g, "Points", tasks(g)), picked), B=due, bPickA=finished)
    # (#3158: drawCard's bold task line, "✓ " before a done one; the card's rich text draws <Task> bold and larger)
    tick = g.op("SelectString", A="✓ ", B="", bPickA=finished)
    lset(g, "Text", cat(g, lget(g, "Text"), "<Task>", tick, g.item(g.get("TaskTitles"), i), SEP, "+", num(g, points), "</>\n"))
    goal, j, inner = g.loop(g.get("GoalKeys"))
    card_end = g.fork(inner, 900)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("GoalTasks"), j), B=picked))
    box = g.op("SelectString", A="☑ ", B="☐ ", bPickA=has(g, field(g, "Goals", tasks(g)), goal))  # (#3158: as drawn)
    lset(g, "Text", cat(g, lget(g, "Text"), box, g.item(g.get("GoalLabels"), j), "\n"))
    g = card_end
    lset(g, "Text", cat(g, lget(g, "Text"), "\n"))
    g = after
    t = tasks(g)
    bonus = g.node_of(MAP + "Map_Find", TargetMap=field(g, "BonusDays", t), Key=field(g, "Day", t))
    top = g.op("SelectString", A=cat(g, "Alla uppdrag avklarade", SEP, "+", num(g, pp.out(bonus, "Value"))), B=field(g, "Day", t),
               bPickA=pp.out(bonus, "ReturnValue"))
    g.ret(Top=top, Body=lget(g, "Text"))


def card_counts(contract, quest):
    """#3055: the window's card slots: the day's tasks and the hidden quest's card; goal rows for the longest card."""
    return contract["active"] + 1, max(len(quest["steps"]), *(len(t["goals"]) for t in contract["tasks"]))


def build_component(save_class, contract, beds, quest):
    bp = pp.fresh_component(COMPONENT, METHODS)
    pp.variables(bp, {"TaskIds": STRINGS, "TaskTitles": STRINGS, "TaskHints": STRINGS, "TaskHidden": pp.array(pp.BOOL),
                      "TaskFirst": pp.array(pp.INT), "TaskAgain": pp.array(pp.INT), "GoalKeys": STRINGS,
                      "GoalTasks": STRINGS, "GoalLabels": STRINGS, "Active": pp.INT, "DayBonus": pp.INT,
                      "RestTask": pp.STRING, "RestGoal": pp.STRING, "BedItems": STRINGS, "Pool": STRINGS,
                      "DayOffset": pp.INT, "LastSpot": pp.INT,
                      "Room": pp.BP.get_object_reference_type(u.load_class(None, RC)), "RoomSeen": pp.STRING,
                      "SeenRev": pp.INT, "TopRev": pp.INT, "Live": pp.BOOL, "Manual": pp.BOOL, "SentShared": STRINGS,
                      "HelpedBy": STRINGS, "TaskDiscovery": STRINGS, "Revision": pp.INT,
                      # #2888: src/tasks.js triggerTaskComplete's sfx.pling(null, 1.2), and how often it played
                      "PlingSound": pp.BP.get_object_reference_type(u.SoundBase), "Plings": pp.INT,
                      # #2919: the badge (stats.js) and its words (main.js, tasks-contract.json shared)
                      "Badge": pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(BADGE))),
                      "BadgeLines": STRINGS, "BadgeText": pp.STRING, "BadgeUntil": pp.array(pp.REAL), "Said": STRINGS, "BadgeSeconds": pp.REAL,
                      "BadgeMax": pp.INT, "Helped": pp.STRING, "Anyone": pp.STRING, "DoneBefore": pp.STRING,
                      "DoneAfter": pp.STRING,
                      # #3055: the window's cards (Cards), the task's badge words and the quest's own pling (1.4)
                      "CardTitles": STRINGS, "CardDone": pp.array(pp.BOOL), "CardQuest": pp.array(pp.BOOL),
                      "CardHints": STRINGS, "CardGoals": STRINGS, "CardTicks": pp.array(pp.BOOL), "MaxCards": pp.INT,
                      "MaxGoals": pp.INT, "PaidWords": pp.STRING,
                      "QuestPlingSound": pp.BP.get_object_reference_type(u.SoundBase), "QuestPlings": pp.INT})
    component_functions(bp, save_class)
    pp.compiled(bp)
    tasks = contract["tasks"]
    rest, = [s for s in contract["signals"] if s["event"] == "bedRumpled"]
    goals = [(t["id"], g) for t in tasks for g in t["goals"]]
    defaults = u.get_default_object(bp.generated_class())
    for key, value in (("TaskIds", [t["id"] for t in tasks]), ("TaskTitles", [t["title"] for t in tasks]),
                       ("TaskHints", [t["hint"] for t in tasks]), ("TaskHidden", [t["hidden"] for t in tasks]),
                       ("TaskDiscovery", [t["discovery"] or "" for t in tasks]),
                       ("TaskFirst", [t["first"] for t in tasks]), ("TaskAgain", [t["again"] for t in tasks]),
                       ("GoalKeys", [f"{task}.{g['id']}" for task, g in goals]), ("GoalTasks", [task for task, _ in goals]),
                       ("GoalLabels", [g["label"] for _, g in goals]), ("Active", contract["active"]),
                       ("DayBonus", contract["dayBonus"]), ("RestTask", rest["task"]), ("RestGoal", rest["goal"]),
                       ("BedItems", beds), ("DayOffset", 0), ("LastSpot", -1),
                       ("BadgeSeconds", contract["shared"]["badgeSeconds"]), ("BadgeMax", contract["shared"]["badgeLines"]),
                       ("Helped", contract["shared"]["helped"]), ("Anyone", contract["shared"]["anyone"]),
                       ("DoneBefore", contract["shared"]["doneBefore"]), ("DoneAfter", contract["shared"]["doneAfter"])):
        defaults.set_editor_property(key, value)
    defaults.set_editor_property("PlingSound", tasks_audio.build(PROJECT))  # #2888
    defaults.set_editor_property("QuestPlingSound", tasks_audio.build(PROJECT, tasks_audio.QUEST))  # #3055
    max_cards, max_goals = card_counts(contract, quest)
    for key, value in (("MaxCards", max_cards), ("MaxGoals", max_goals), ("PaidWords", "Uppdrag klart: ")):
        defaults.set_editor_property(key, value)
    fish_quest.defaults(defaults, quest)  # #2699
    return bp


def mark_textures():
    """#3055: the cards' pictures as UI textures under ART_FOLDER, imported again only when their file changed."""
    assets, made = u.EditorAssetLibrary, {}
    for key, file in MARKS.items():
        source, name = ART / file, "T_LundenTask" + key
        path = f"{ART_FOLDER}/{name}"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        old = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not old or assets.get_metadata_tag(old, ART_TAG) != digest:
            task = u.AssetImportTask()
            for k, v in {"filename": str(source), "destination_path": ART_FOLDER, "destination_name": name, "automated": True,
                         "replace_existing": True, "save": False}.items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            old = assets.load_asset(path)
            if not isinstance(old, u.Texture2D):
                raise RuntimeError(f"{file} did not import as a texture at {path}")
            texture_settings(old)
            assets.set_metadata_tag(old, ART_TAG, digest)
            if not assets.save_loaded_asset(old, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + path)
        made[key] = old
    return made


def colour_text(hex_colour):
    c = css(hex_colour)
    return f"(R={c.r:.6f},G={c.g:.6f},B={c.b:.6f},A=1.000000)"


def card_tree(add, text, marks, max_cards, max_goals):
    """#3055: index.html #task-note .task-card, max_cards times under ListScroll: an edge (the border) around the fill, the
    title row (🎣 on the quest's card, the title, "✓ Utfört" on the right), max_goals goal rows (☑ / ☐ and the label) and
    the hint (💡 Tips: …). Filled by ShowCard<n>. Panels and texts are no Blueprint variables (UMG makes only images,
    buttons and the like variables), so each one ShowCard<n> touches sits in its own InvalidationBox (never cached), as
    the window's live texts do: the box is the variable, its content the panel or text."""
    def image(key, parent, mark, size, tint=None):
        img = add(u.Image, key, parent)
        img.set_editor_property("brush", picture_brush(marks[mark], size, size, tint=css(tint) if tint else None))
        return img

    def held(cls, key, parent):
        holder = add(u.InvalidationBox, key, parent)
        holder.set_editor_property("can_cache", False)
        return holder, add(cls, key + "In", key)

    def slot(widget, left=0, top=0, right=0, bottom=0, fill=False, centre=True):
        s = widget.get_editor_property("slot")
        s.set_padding(u.Margin(left, top, right, bottom))
        if fill:
            s.set_size(u.SlateChildSize(1, u.SlateSizeRule.FILL))
        if centre and hasattr(s, "set_vertical_alignment"):
            s.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)

    def ink(block, colour):
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=css(colour)))

    held(u.VerticalBox, "Cards", "ListScroll")
    for c in range(max_cards):
        holder, edge = held(u.Border, f"Card{c}", "CardsIn")
        edge.set_editor_property("background", box_brush(u.LinearColor(1, 1, 1, 1), 6))
        edge.set_brush_color(css(CARD_EDGE))
        edge.set_padding(u.Margin(1, 1, 1, 1))
        slot(holder, bottom=12, centre=False)
        fill = add(u.Border, f"CardFill{c}", f"Card{c}In")
        fill.set_editor_property("background", box_brush(u.LinearColor(1, 1, 1, 1), 5))
        fill.set_brush_color(css(CARD_FILL))
        fill.set_padding(u.Margin(14, 12, 14, 12))
        add(u.VerticalBox, f"CardBody{c}", f"CardFill{c}")
        head = add(u.HorizontalBox, f"CardHead{c}", f"CardBody{c}")
        slot(head, bottom=6, centre=False)
        slot(image(f"CardFish{c}", f"CardHead{c}", "Fishing", 20), right=6)
        slot(text(f"CardTitle{c}", f"CardHead{c}", "", 18, bold=True, live=True), fill=True)
        badge, row = held(u.HorizontalBox, f"CardBadge{c}", f"CardHead{c}")
        slot(badge, left=8)
        slot(image(f"CardTick{c}", f"CardBadge{c}In", "Tick", 13, DONE_INK), right=4)
        done = text(f"CardDone{c}", f"CardBadge{c}In", "Utfört", 13, bold=True)
        ink(done, DONE_INK)
        done.set_editor_property("auto_wrap_text", False)
        slot(done)
        for j in range(max_goals):
            goal, row = held(u.HorizontalBox, f"Goal{c}_{j}", f"CardBody{c}")
            slot(goal, top=4, bottom=4 if j == max_goals - 1 else 0, centre=False)
            slot(image(f"GoalOn{c}_{j}", f"Goal{c}_{j}In", "BoxOn", 17, "#23324a"), right=8)
            slot(image(f"GoalOff{c}_{j}", f"Goal{c}_{j}In", "BoxOff", 17, "#23324a"), right=8)
            slot(text(f"GoalText{c}_{j}", f"Goal{c}_{j}In", "", 15, live=True), fill=True)
        holder, hint = held(u.Border, f"CardHint{c}", f"CardBody{c}")
        hint.set_editor_property("background", box_brush(u.LinearColor(1, 1, 1, 1), 4))
        hint.set_brush_color(css(HINT_FILL))
        hint.set_padding(u.Margin(10, 6, 10, 6))
        slot(holder, top=6, centre=False)
        add(u.HorizontalBox, f"CardHintRow{c}", f"CardHint{c}In")
        slot(image(f"CardHintIcon{c}", f"CardHintRow{c}", "Hint", 14), right=5)
        slot(text(f"CardHintText{c}", f"CardHintRow{c}", "", 13, live=True), fill=True)
    return [f"CardHintText{c}Text" for c in range(max_cards)]  # (tinted by the caller, which can find them)


def card_functions_widget(bp, max_cards, max_goals, component_of):
    """#3055: ShowCard<n>() puts BPC_LundenTasks' card n (Cards) into its slot: hidden without a title; the done card green
    with "✓ Utfört"; 🎣 on the quest's; each goal ☑ struck through and faded (.goal-done) or ☐; the hint row."""
    tc = pp.class_path(COMPONENT)

    def named(g, widget, cls=None):
        """The holder `widget` (an InvalidationBox or an image: a variable), or its content cast to `cls`."""
        if cls is None:
            return g.get(widget)
        return g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(widget)), ["CastTo" + cls.__name__], cls.static_class())

    def visibility(g, widget, condition):
        hidden = g.branch(condition)
        g.run(UMG + "Widget:SetVisibility", named(g, widget), InVisibility="SelfHitTestInvisible")
        other = g.fork(hidden, g.y + 160)
        node = other.run(UMG + "Widget:SetVisibility", named(other, widget), InVisibility="Collapsed")
        merge(g, pp.out(node, "then"))

    def say(g, widget, words):
        g.run(UMG + "TextBlock:SetText", named(g, widget, u.TextBlock), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))

    for c in range(max_cards):
        g, _ = pp.function(bp, f"ShowCard{c}")
        t = component_of(g)
        title = g.item(g.get("CardTitles", tc, t), c)
        hidden = g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=title)))
        side = g.fork(hidden, g.y + 200)
        side.run(UMG + "Widget:SetVisibility", named(side, f"Card{c}"), InVisibility="Collapsed")
        g.run(UMG + "Widget:SetVisibility", named(g, f"Card{c}"), InVisibility="SelfHitTestInvisible")
        done = g.item(g.get("CardDone", tc, t), c)
        edge = named(g, f"Card{c}", u.Border)
        g.run(UMG + "Border:SetBrushColor", edge,
              InBrushColor=g.op("SelectColor", A=colour_text(DONE_EDGE), B=colour_text(CARD_EDGE), bPickA=done))
        fill = g.cast(g.pure(UMG + "ContentWidget:GetContent", edge), ["CastToBorder"], u.Border.static_class())
        g.run(UMG + "Border:SetBrushColor", fill,
              InBrushColor=g.op("SelectColor", A=colour_text(DONE_FILL), B=colour_text(CARD_FILL), bPickA=done))
        say(g, f"CardTitle{c}", title)
        visibility(g, f"CardFish{c}", g.item(g.get("CardQuest", tc, t), c))
        visibility(g, f"CardBadge{c}", g.item(g.get("CardDone", tc, t), c))
        hint = g.item(g.get("CardHints", tc, t), c)
        visibility(g, f"CardHint{c}", g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=hint)))
        say(g, f"CardHintText{c}", g.item(g.get("CardHints", tc, t), c))
        for j in range(max_goals):
            k = c * max_goals + j
            label = g.item(g.get("CardGoals", tc, t), k)
            visibility(g, f"Goal{c}_{j}", g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=label)))
            say(g, f"GoalText{c}_{j}", g.item(g.get("CardGoals", tc, t), k))
            ticked = lambda: g.item(g.get("CardTicks", tc, t), k)
            visibility(g, f"GoalOn{c}_{j}", ticked())
            visibility(g, f"GoalOff{c}_{j}", g.op("Not_PreBool", A=ticked()))
            g.run(UMG + "Widget:SetRenderOpacity", named(g, f"Goal{c}_{j}"),
                  InOpacity=g.op("SelectFloat", A=DONE_OPACITY, B=1.0, bPickA=ticked()))
            # (.goal-done text-decoration: line-through: the text's strike brush, drawn in the text's colour)
            plain = g.branch(ticked())
            g.run(UMG + "TextBlock:SetStrikeBrush", named(g, f"GoalText{c}_{j}", u.TextBlock),
                  InStrikeBrush=g.pure(UMG + "WidgetBlueprintLibrary:MakeBrushFromTexture", Texture=g.get("Strike"), Width=0, Height=0))
            other = g.fork(plain, g.y + 160)
            node = other.run(UMG + "TextBlock:SetStrikeBrush", named(other, f"GoalText{c}_{j}", u.TextBlock),
                             InStrikeBrush=other.pure(UMG + "WidgetBlueprintLibrary:NoResourceBrush"))
            merge(g, pp.out(node, "then"))


def build_widget(panel, note, max_cards, max_goals):
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    marks = mark_textures()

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

    if u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root") and \
            not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "HintsButton"):
        # (a widget tree cannot be cleared from Python: an older window is deleted first, then this builds it anew)
        raise RuntimeError("WBP_LundenTasks predates the tips button (#2888): delete Content/Lunden/Tasks/WBP_LundenTasks.uasset "
                           "and run build_tasks.py again")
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
        # #2888: the web's hints-toggle row, "Tips:" and its På / Av button
        row = add(u.HorizontalBox, "HintsRow", "Body")
        pad(row, 0, 0, 0, 10)
        label = text("HintsLabel", "HintsRow", note["hintsLabel"], 15, bold=True)
        label.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        pad(label, 0, 0, 8, 0)
        add(u.Button, "HintsButton", "HintsRow")
        text("HintsState", "HintsButton", note["hintsOn"], 15, bold=True, live=True)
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
    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Cards"):
        for key in card_tree(add, text, marks, max_cards, max_goals):  # #3055 (added to an older window as it stands)
            block = u.EditorUtilityLibrary.find_source_widget_by_name(bp, key)
            block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=css(HINT_INK)))
        for c in range(max_cards):  # (the live texts wrap at the card's width, as the web's do)
            for key in (f"CardTitle{c}Text", f"CardHintText{c}Text", *(f"GoalText{c}_{j}Text" for j in range(max_goals))):
                u.EditorUtilityLibrary.find_source_widget_by_name(bp, key).set_editor_property("auto_wrap_text", True)
    # #3055: the cards show the list; ListText keeps Describe's plain text (hidden; the tests read it)
    u.EditorUtilityLibrary.find_source_widget_by_name(bp, "List").set_visibility(u.SlateVisibility.COLLAPSED)

    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for method in ("OnPreviewKeyDown", "ShowTasks", "CloseTasks", "ToggleHints", *(f"ShowCard{c}" for c in range(max_cards))):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    pp.variables(bp, {"FromNote": pp.BOOL,  # (#2888: opened by the note in the cup cabinet, not from the menu)
                      "Strike": pp.BP.get_object_reference_type(u.Texture2D)})  # (#3055: the strike-through's brush)

    def component_of(g):
        pc = g.pure(UMG + "Widget:GetOwningPlayer")
        return pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)

    def show(g, key, words):
        block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))

    card_functions_widget(bp, max_cards, max_goals, component_of)  # #3055

    g, _ = pp.function(bp, "ShowTasks")
    tasks = component_of(g)
    g.run(ME + "Read", tasks)  # (#2888: TasksManager.showUI reads the list: the hidden hall task becomes known)
    view = g.node_of(ME + "Describe", tasks)
    for key, pin in (("Heading", "Heading"), ("Bonus", "Bonus"), ("List", "Body")):
        show(g, key, pp.out(view, pin))
    g.run(ME + "Cards", tasks)  # #3055
    for c in range(max_cards):
        g.run(WME + f"ShowCard{c}")
    # the tips button: På (blue, as the web's .on) or Av (the paper's own button colour)
    on = g.pure(ME + "HintsOn", tasks, result="On")
    show(g, "HintsState", g.op("SelectString", A=note["hintsOn"], B=note["hintsOff"], bPickA=on))
    g.run(UMG + "Button:SetBackgroundColor", g.get("HintsButton"),
          InBackgroundColor=g.op("SelectColor", A=HINT_ON, B=HINT_OFF, bPickA=on))

    g, _ = pp.function(bp, "ToggleHints")
    tasks = component_of(g)
    g.run(ME + "SetHints", tasks, On=g.op("Not_PreBool", A=g.pure(ME + "HintsOn", tasks, result="On")))
    g.run(WME + "ShowTasks")

    # Stäng / Escape / E: from the note, the game gets its input back (from the menu, the menu is still open)
    g, _ = pp.function(bp, "CloseTasks")
    menu = g.branch(g.get("FromNote"))
    pc = g.pure(UMG + "Widget:GetOwningPlayer")
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=pc, bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", pc)
    g.run(UMG + "Widget:RemoveFromParent")
    g.fork(menu, 300).run(UMG + "Widget:RemoveFromParent")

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
    events.fork(pp.out(handler, "then"), 400).run(WME + "CloseTasks")
    pp.BP.compile_blueprint(bp)  # (each handler gets its own name)
    hints = events.get("HintsButton")
    action = next(str(c) for c in events.g.list_available_nodes([hints]) if str(c).endswith("|AssignOnClicked"))
    before = {n.get_name() for n in events.g.list_all_nodes()}
    node = events.g.create_node_from_name(action, u.Vector2D(events.x, 0), [hints])
    events.step(node)
    pp.link(hints, pp.inp(node, "self"))
    handler, = [n for n in events.g.list_all_nodes()
                if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
    events.fork(pp.out(handler, "then"), 700).run(WME + "ToggleHints")
    # (#2888: opened by the note, the window takes the mouse and the keys, as the web frees the pointer)
    played = events.branch(events.get("FromNote"))
    pc = events.pure(UMG + "Widget:GetOwningPlayer")
    events.run(UMG + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=pc, InWidgetToFocus=button,
               InMouseLockMode="DoNotLock", bFlushInput=True)
    events.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", pc)
    after = events.named("Utilities|FlowControl|Sequence")
    events.step(after, exec_out="then_0")
    pp.link(played, pp.inp(after, "execute"))
    events.run(UMG + "Widget:SetKeyboardFocus", button)
    events.run(WME + "ShowTasks")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent"))
    # (#2888: E closes as on the web's note, Escape as before; a held E's repeats do not close what it just opened)
    first = g.op("Not_PreBool", A=g.pure("KismetInputLibrary:InputEvent_IsRepeat", Input=pp.out(start, "InKeyEvent")))
    close = g.op("BooleanOR", A=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape"),
                 B=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="E"))
    other = g.fork(g.branch(g.op("BooleanAND", A=close, B=first)), 450)
    g.run(WME + "CloseTasks")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))
    pp.compiled(bp)
    strike = u.load_asset(STRIKE)
    if not isinstance(strike, u.Texture2D):
        raise RuntimeError("Missing " + STRIKE)
    u.get_default_object(bp.generated_class()).set_editor_property("Strike", strike)  # #3055
    return bp


def subobjects(bp, tree):
    """SCS components {name: (class, parent name or None)}; returns their templates (as build_todo_notes.components)."""
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {}
    for handle in handles:
        data = subsystem.k2_find_subobject_data_from_handle(handle)
        if data is not None:
            by_name[str(lib.get_variable_name(data))] = handle
    root = by_name.get("DefaultSceneRoot", handles[0])
    templates = {}
    for name, (cls, parent) in tree.items():
        handle = by_name.get(name)
        if handle is None:
            params = u.AddNewSubobjectParams(parent_handle=by_name[parent] if parent else root, new_class=cls, blueprint_context=bp)
            handle, reason = subsystem.add_new_subobject(params)
            if not lib.is_handle_valid(handle):
                raise RuntimeError(f"Could not add {name} to {bp.get_name()}: {reason}")
            if not subsystem.rename_subobject(handle, u.Text(name)):
                raise RuntimeError(f"Could not name the component {name}")
            by_name[name] = handle
        templates[name] = lib.get_object(subsystem.k2_find_subobject_data_from_handle(handle))
    return templates


def card_font():
    """#3158: F_LundenTaskCard (build_task_card_font.py, run in the whole editor: importing a font needs Slate)."""
    font = pp.ASSETS.load_asset(font_maker.PATH) if pp.ASSETS.does_asset_exist(font_maker.PATH) else None
    if not isinstance(font, u.Font) or pp.ASSETS.get_metadata_tag(font, font_maker.TAG) != font_maker.signature():
        raise RuntimeError(f"{font_maker.PATH} is missing or made from other fonts: run build_task_card_font.py")
    return font


def note_styles(font):
    """#3158: the card's rich text styles: Default (a goal line, drawCard's 22px) and Task (a task line, bold 27px)."""
    table = pp.ASSETS.load_asset(NOTE_STYLES) if pp.ASSETS.does_asset_exist(NOTE_STYLES) else None
    if not isinstance(table, u.DataTable):
        if table:
            pp.ASSETS.delete_asset(NOTE_STYLES)
        factory = u.DataTableFactory()
        factory.set_editor_property("struct", u.RichTextStyleRow.static_struct())
        table = u.AssetToolsHelpers.get_asset_tools().create_asset(NOTE_STYLES.rsplit("/", 1)[1], ROOT, u.DataTable, factory)
    ink = css(NOTE_INK)
    colour = {"SpecifiedColor": {"R": ink.r, "G": ink.g, "B": ink.b, "A": 1.0}, "ColorUseRule": "UseColor_Specified"}
    rows = [{"Name": name, "TextStyle": {"Font": {"FontObject": font.get_path_name(), "TypefaceFontName": face, "Size": NOTE_SIZES[size]},
                                         "ColorAndOpacity": colour}}
            for name, face, size in (("Default", "Regular", "goal"), ("Task", "Bold", "task"))]
    if not u.DataTableFunctionLibrary.fill_data_table_from_json_string(table, json.dumps(rows)):
        raise RuntimeError("Could not fill " + NOTE_STYLES)
    got = [str(n) for n in u.DataTableFunctionLibrary.get_data_table_row_names(table)]
    if got != ["Default", "Task"]:
        raise RuntimeError(f"{NOTE_STYLES} has the rows {got}")
    save(table)
    return table


def paper_material():
    """#3158: the note's paper lit by the room, as the web's MeshStandardMaterial({ map, roughness: 0.8 }): the widget's picture
    (UWidgetComponent puts it in SlateUI) as the base colour of an opaque default-lit surface, not the engine's unlit pass-through."""
    m = asset_reuse.fresh_material(PAPER_MATERIAL)
    lib = u.MaterialEditingLibrary
    picture = lib.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -500, 0)
    picture.set_editor_property("parameter_name", "SlateUI")
    picture.set_editor_property("texture", u.load_asset("/Engine/EngineResources/DefaultTexture"))
    lib.connect_material_property(picture, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    rough = lib.create_material_expression(m, u.MaterialExpressionConstant, -300, 200)
    rough.set_editor_property("r", NOTE_ROUGHNESS)
    lib.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    lib.recompile_material(m)
    save(m)
    return m


def build_card(note):
    """#2888: WBP_LundenTaskCard, the note's paper (build3DCard's canvas): 📋 and the title, the day or bonus line, the tasks.
    #3158: in the web's sans-serif (F_LundenTaskCard, with ☐ / ☑ / ✓), the edge drawCard strokes, the task lines bold."""
    font = card_font()
    styles = note_styles(font)
    marks = mark_textures()
    if pp.ASSETS.does_asset_exist(note_place.CARD):
        old = pp.ASSETS.load_asset(note_place.CARD)
        if pp.ASSETS.get_metadata_tag(old, CARD_TREE) != CARD_TREE_VERSION:
            # (a widget tree cannot be cleared from Python: the older card goes; build_note gives the note the new class)
            if not pp.ASSETS.delete_asset(note_place.CARD):
                raise RuntimeError("Could not replace " + note_place.CARD)
    bp = ensure_asset(note_place.CARD, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    ink = u.SlateColor(specified_color=css(NOTE_INK))

    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def text(key, parent, words, size, bold):
        holder = add(u.InvalidationBox, key, parent)
        holder.set_editor_property("can_cache", False)
        block = add(u.TextBlock, key + "Text", key)
        block.set_text(u.Text(words))
        look = block.get_editor_property("font")
        look.set_editor_property("font_object", font)
        look.set_editor_property("size", size)
        look.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", look)
        block.set_editor_property("color_and_opacity", ink)
        block.set_editor_property("auto_wrap_text", True)
        return holder

    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root"):
        add(u.SizeBox, "Root")
        root = u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root")
        root.set_width_override(note_place.CARD_PX[0])
        root.set_height_override(note_place.CARD_PX[1])
        # drawCard: the fill, then a 4 px #c2baa2 stroke centred 4 px in (2 to 6 px from the edge)
        outer = add(u.Border, "Sheet", "Root")
        outer.set_brush_color(css(NOTE_FILL))
        outer.set_padding(u.Margin(2, 2, 2, 2))
        edge = add(u.Border, "Edge", "Sheet")
        edge.set_brush_color(css(NOTE_EDGE))
        edge.set_padding(u.Margin(4, 4, 4, 4))
        paper = add(u.Border, "Paper", "Edge")
        paper.set_brush_color(css(NOTE_FILL))
        paper.set_padding(u.Margin(18, 14, 18, 14))  # (the canvas's text starts 24 px in)
        add(u.VerticalBox, "Lines", "Paper")
        row = add(u.HorizontalBox, "TitleRow", "Lines")
        row.get_editor_property("slot").set_padding(u.Margin(0, 0, 0, 2))
        clip = add(u.Image, "Clipboard", "TitleRow")
        clip.set_editor_property("brush", picture_brush(marks["Clipboard"], 36, 36))
        clip.get_editor_property("slot").set_padding(u.Margin(0, 0, 10, 0))
        clip.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        title = text("Title", "TitleRow", note["title"], NOTE_SIZES["title"], True)
        title.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        text("Top", "Lines", "", NOTE_SIZES["top"], False).get_editor_property("slot").set_padding(u.Margin(0, 0, 0, 8))
        holder = add(u.InvalidationBox, "Body", "Lines")
        holder.set_editor_property("can_cache", False)
        body = add(u.RichTextBlock, "BodyText", "Body")
        body.set_editor_property("text_style_set", styles)
        body.set_editor_property("auto_wrap_text", True)
        pp.ASSETS.set_metadata_tag(bp, CARD_TREE, CARD_TREE_VERSION)
    for method in ("Show",):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    g, p = pp.function(bp, "Show", [("Top", pp.STRING), ("Body", pp.STRING)])
    block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Top")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Top"]))
    rich = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Body")), ["CastToRichTextBlock"], u.RichTextBlock.static_class())
    g.run(UMG + "RichTextBlock:SetText", rich, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Body"]))
    pp.compiled(bp)
    return bp


def build_note(card, note):
    """#2888: BP_LundenTaskNote, the paper on the cup cabinet door; E on its use target opens the window (FromNote)."""
    from build_interaction import LISTENER
    path = note_place.ACTOR
    old = pp.ASSETS.load_asset(path) if pp.ASSETS.does_asset_exist(path) else None
    if old:
        bp = old
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in ("Redraw", "OpenTasks"):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    else:
        bp = new_blueprint(path, u.load_class(None, pp.class_path(LISTENER)))
    paper = subobjects(bp, {"Paper": (u.WidgetComponent, None)})["Paper"]
    card_cls = card.generated_class()
    paper.set_editor_property("widget_class", card_cls)
    paper.set_editor_property("space", u.WidgetSpace.WORLD)
    paper.set_editor_property("draw_size", u.IntPoint(*note_place.CARD_PX))
    paper.set_editor_property("pivot", u.Vector2D(.5, .5))
    scale = 100 * note["w"] / note_place.CARD_PX[0]  # TASK_NOTE.w; the height follows the card's pixels
    paper.set_editor_property("relative_scale3d", u.Vector(1, scale, scale))
    paper.set_collision_profile_name("NoCollision")
    paper.set_editor_property("cast_shadow", False)
    paper.set_editor_property("blend_mode", u.WidgetBlendMode.OPAQUE)  # #3158: lit by the room (paper_material)
    paper.set_editor_property("override_materials", [paper_material()])
    pp.variables(bp, {"Seen": pp.INT, "PaperSound": pp.BP.get_object_reference_type(u.SoundBase), "Papers": pp.INT})
    me = pp.class_path(path) + ":"
    cp = pp.class_path(note_place.CARD)
    wp = pp.class_path(WIDGET)

    # Redraw(): the card follows the active player's record (only when it changed: BPC_LundenTasks.Revision)
    g, _ = pp.function(bp, "Redraw")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(SYS + "IsValid", Object=pc))
    tasks = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)
    revision = g.get("Revision", pp.class_path(COMPONENT), tasks)
    g.branch(g.op("NotEqual_IntInt", A=revision, B=g.get("Seen")))
    lines = g.node_of(ME + "NoteCard", tasks)
    g.set("Seen", g.get("Revision", pp.class_path(COMPONENT), tasks))  # (NoteCard may have started the day: its new revision)
    shown = g.pure(UMG + "WidgetComponent:GetUserWidgetObject", target=g.get("Paper"))
    view = g.cast(shown, ["CastToUserWidget"], u.UserWidget.static_class(), card_cls)
    g.run(cp + ":Show", view, Top=pp.out(lines, "Top"), Body=pp.out(lines, "Body"))

    # OpenTasks(): the window over the game, as the web's showTaskNote (only while nothing else holds the cursor)
    g, _ = pp.function(bp, "OpenTasks")
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(SYS + "IsValid", Object=player))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", player)))
    g.branch(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    made = g.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", wp)
    pp.feed(made, "OwningPlayer", player)
    g.step(made)
    view = pp.out(made, "ReturnValue")
    g.branch(g.pure(SYS + "IsValid", Object=view))
    typed = g.cast(view, ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, wp))
    g.set("FromNote", True, owner=wp, target=typed)
    g.run(UMG + "UserWidget:AddToViewport", typed, ZOrder=8)
    # #2888: the paper's rustle at the note (src/main.js showTaskNote: sfx.paper at taskCard)
    g.set("Papers", g.op("Add_IntInt", A=g.get("Papers"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("PaperSound"),
          Location=g.pure("SceneComponent:K2_GetComponentLocation", target=g.get("Paper")))

    event = "OnInteractableChanged"
    pp.BP.compile_blueprint(bp)
    graph = (pp.GRAPH.get_graph_editor_by_name(bp, event) if event in {str(n) for n in pp.BP.list_graph_names(bp)}
             else pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, event)))
    entry = next(node for node in graph.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    graph.remove_nodes([node for node in graph.list_all_nodes() if node != entry])
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    source = pp.out(entry, "Source")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=pp.out(entry, "Id"), B=note_place.USE))
    g.branch(g.pure(SYS + "IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=note_place.TAG + ":use"))
    g.run(me + "OpenTasks")

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run("PrimitiveComponent:SetCollisionEnabled", g.get("Paper"), NewType="NoCollision")
    g.set("Seen", -1)
    g.run(me + "Redraw")
    g.run(SYS + "K2_SetTimer", FunctionName="Redraw", Time=NOTE_REDRAW_SECONDS, bLooping=True, bMaxOncePerFrame=True)
    pp.compiled(bp)
    u.get_default_object(bp.generated_class()).set_editor_property("PaperSound", tasks_audio.build(PROJECT, tasks_audio.PAPER))
    return bp


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    beds = bed_items(json.loads(path.read_text(encoding="utf-8")))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract["formatVersion"] != 1 or not contract["tasks"] or contract["active"] < 1:
        raise RuntimeError("Invalid tasks contract")
    quest = fish_quest.contract()  # #2699
    digest = hashlib.sha256(json.dumps({"beds": beds, "contract": contract, "quest": quest}, sort_keys=True).encode())
    for name in ("build_tasks.py", "bestiary_store.py", "fish_quest.py", "build_task_note.py", "tasks_audio.py"):
        digest.update(Path(__file__).with_name(name).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    for file in MARKS.values():  # #3055: the cards' pictures
        digest.update((ART / file).read_bytes())
    stamp = digest.hexdigest()
    paths = (SAVE, COMPONENT, WIDGET, note_place.CARD, note_place.ACTOR)
    present = all(pp.ASSETS.does_asset_exist(p) for p in paths)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
    if stored == stamp and "--force" not in argv:
        for p in paths:
            pp.compiled(pp.ASSETS.load_asset(p))
    elif "--check" in argv:
        raise RuntimeError(f"Rebuild the tasks (stored {stored[:16]}, want {stamp[:16]})")
    else:
        for p in (STATS, REST, ROOM, fish_quest.STATS_SAVE, BADGE):
            if not pp.ASSETS.does_asset_exist(p):
                raise RuntimeError("Missing tasks dependency " + p)
        save_class = create_save()
        bp = build_component(save_class, contract, beds, quest)
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, stamp)
        save(bp)
        widget = build_widget(contract["panel"], contract["note"], *card_counts(contract, quest))
        save(widget)
        card = build_card(contract["note"])
        save(card)
        note = build_note(card, contract["note"])
        save(note)
    u.log(f"LUNDEN_TASKS_OK {len(contract['tasks'])} tasks {len(contract['signals'])} signals beds {len(beds)} {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
