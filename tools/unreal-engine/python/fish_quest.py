"""#2699 (part of #2355, with #2343's statistics and task list): the web's hidden fishing quest (src/fishquest.js) on
BPC_LundenTasks.

The record is the web's `stats.fishQuestSteps` in the statistics slot (BPC_LundenStats, SG_LundenStats.Counters; kept by
Återställ hemmet as RESET_KEEP keeps lunden.stats): `fishQuest.<step>` = 1 for each step reached and `fishQuest.t` = the day
it was completed as YYYYMMDD (the web keeps a time; only "> 0" is read). Each write goes through BPC_LundenStats.Bump, which
saves the slot at once, so the step and the completion are on disk before the reward is shown, as FishQuest.step saves before
pay().
  QuestStep(Step) -> New, Completed: FishQuest.step: an unknown or reached step, or one whose earlier required steps are
    missing, changes nothing; the last required step completes the quest once (t). Called by the river fishing station
    (river_fishing_quest.py); the station shows the badge on Completed.
  QuestHas(Step) -> Has.
  QuestCard() -> Text: the task list's secret-quest card (src/tasks.js renderUI secretQuests) once completed, else "".
The texts, steps and reward come from tools/unreal-engine/fishquest-contract.json. The Windows game has no score yet: the
reward (SCORE.first.fishQuest) is shown in the badge and on the card, as the tasks keep their Points for it.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTRACT = Path(__file__).resolve().parents[1] / "fishquest-contract.json"
STATS = "/Game/Lunden/Stats/BPC_LundenStats"
STATS_SAVE = "/Game/Lunden/Stats/SG_LundenStats"
PREFIX = "fishQuest."
DONE_KEY = PREFIX + "t"
METHODS = ("QuestStats", "QuestHas", "QuestStep", "QuestCard")
S, A, MAP, M = "KismetStringLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:", "KismetMathLibrary:"
STRINGS = pp.array(pp.STRING)
VARIABLES = {"QuestSteps": STRINGS, "QuestLabels": STRINGS, "QuestOptional": pp.array(pp.BOOL), "QuestCardTitle": pp.STRING,
             "QuestBadge": pp.STRING, "QuestDoneWord": pp.STRING, "QuestOptionalWord": pp.STRING}


def contract():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if data["formatVersion"] != 1 or not data["steps"]:
        raise RuntimeError("Invalid fishing quest contract")
    return data


def defaults(cdo, data):
    for key, value in (("QuestSteps", [s["id"] for s in data["steps"]]), ("QuestLabels", [s["label"] for s in data["steps"]]),
                       ("QuestOptional", [s["optional"] for s in data["steps"]]), ("QuestCardTitle", data["texts"]["card"]),
                       ("QuestBadge", data["texts"]["badge"]), ("QuestDoneWord", data["texts"]["done"]),
                       ("QuestOptionalWord", data["texts"]["optional"])):
        cdo.set_editor_property(key, value)


def build(bp, me, local, lset, lget, cat, found):
    """In component_functions before Describe (which calls QuestCard)."""
    pp.variables(bp, VARIABLES)
    sg_class = u.load_class(None, pp.class_path(STATS_SAVE))
    sg = sg_class.get_path_name()
    ref = pp.BP.get_object_reference_type(sg_class)
    stats_c = pp.class_path(STATS)

    def key(g, step):
        return g.pure(S + "Concat_StrStr", A=PREFIX, B=step)

    def stats_component(g):
        return pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                           ComponentClass=stats_c), STATS)

    g, _ = pp.function(bp, "QuestStats", outputs=[("Stats", ref)])
    st = stats_component(g)
    g.ret(Stats=pp.out(g.node_of(stats_c + ":LoadStats", st), "Stats"))

    g, p = pp.function(bp, "QuestHas", [("Step", pp.STRING)], [("Has", pp.BOOL)])
    local(g, "Record", ref)
    lset(g, "Record", g.pure(me + "QuestStats", result="Stats"))
    g.ret(Has=g.op("Greater_IntInt", A=found(g, g.get("Counters", sg, lget(g, "Record")), key(g, p["Step"])), B=0))

    # src/fishquest.js FishQuest.step
    g, p = pp.function(bp, "QuestStep", [("Step", pp.STRING)], [("New", pp.BOOL), ("Completed", pp.BOOL)])
    local(g, "Record", ref)
    local(g, "Missing", pp.BOOL, "false")
    local(g, "Index", pp.INT, "-1")
    local(g, "All", pp.BOOL, "true")
    lset(g, "Index", g.pure(A + "Array_Find", TargetArray=g.get("QuestSteps"), ItemToFind=p["Step"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=lget(g, "Index"), B=0)), 300).ret(New=False, Completed=False)
    st = stats_component(g)
    lset(g, "Record", pp.out(g.node_of(stats_c + ":LoadStats", st), "Stats"))

    def reached(c, step):
        return c.op("Greater_IntInt", A=found(c, c.get("Counters", sg, lget(c, "Record")), key(c, step)), B=0)

    g.fork(g.branch(g.op("Not_PreBool", A=reached(g, p["Step"]))), 500).ret(New=False, Completed=False)
    # the steps before it that are not optional must be there
    step, i, done = g.loop(g.get("QuestSteps"))
    after = g.fork(done, 900)
    g.branch(g.op("Less_IntInt", A=i, B=lget(g, "Index")))
    g.branch(g.op("Not_PreBool", A=g.item(g.get("QuestOptional"), i)))
    g.branch(g.op("Not_PreBool", A=reached(g, step)))
    lset(g, "Missing", True)
    g = after
    g.fork(g.branch(g.op("Not_PreBool", A=lget(g, "Missing"))), 300).ret(New=False, Completed=False)
    # complete when every required step is reached with this one, and not completed before (t)
    step, i, done = g.loop(g.get("QuestSteps"))
    after = g.fork(done, 900)
    g.branch(g.op("Not_PreBool", A=g.item(g.get("QuestOptional"), i)))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=reached(g, step), B=g.pure(S + "EqualEqual_StrStr", A=step, B=p["Step"]))))
    lset(g, "All", False)
    g = after
    complete = g.op("BooleanAND", A=lget(g, "All"), B=g.op("LessEqual_IntInt", A=found(g, g.get("Counters", sg, lget(g, "Record")), DONE_KEY), B=0))
    lset(g, "All", complete)  # (read before the Bump below changes the slot)
    st = stats_component(g)
    g.run(stats_c + ":Bump", st, Key=key(g, p["Step"]), Amount=1)
    open_ = g.fork(g.branch(lget(g, "All")), 600)
    parts = g.node_of(M + "BreakDateTime", InDateTime=g.pure(M + "Now"))
    day = g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=pp.out(parts, "Year"), B=10000),
                                    B=g.op("Multiply_IntInt", A=pp.out(parts, "Month"), B=100)), B=pp.out(parts, "Day"))
    st2 = stats_component(g)
    g.run(stats_c + ":Bump", st2, Key=DONE_KEY, Amount=day)
    g.ret(New=True, Completed=True)
    open_.ret(New=True, Completed=False)

    # src/tasks.js renderUI secretQuests: the card on top of the list, only once completed
    g, _ = pp.function(bp, "QuestCard", outputs=[("Text", pp.STRING)])
    local(g, "Record", ref)
    local(g, "Card", pp.STRING, "")
    lset(g, "Record", g.pure(me + "QuestStats", result="Stats"))
    g.fork(g.branch(g.op("Greater_IntInt", A=found(g, g.get("Counters", sg, lget(g, "Record")), DONE_KEY), B=0)), 300).ret(Text="")
    lset(g, "Card", cat(g, g.get("QuestCardTitle"), "      ", g.get("QuestDoneWord"), "\n"))
    step, i, done = g.loop(g.get("QuestSteps"))
    after = g.fork(done, 900)
    box = g.op("SelectString", A="   [x]  ", B="   [  ]  ", bPickA=reached(g, step))
    extra = g.op("SelectString", A=g.get("QuestOptionalWord"), B="", bPickA=g.item(g.get("QuestOptional"), i))
    lset(g, "Card", cat(g, lget(g, "Card"), box, g.item(g.get("QuestLabels"), i), extra, "\n"))
    after.ret(Text=cat(after, lget(after, "Card"), "\n"))
