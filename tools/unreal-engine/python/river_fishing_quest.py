"""#2699: the station's moments that reach the hidden fishing quest (src/main.js fishQuest hooks, fishquest-contract.json hooks).

- FishStep(Step): BPC_LundenTasks.QuestStep (fish_quest.py) on the local controller; when it completes the quest
  BPC_LundenTasks.QuestDone puts "Hemligt uppdrag klart: Fiskelycka! +150" (main.js onDone, without the emoji) once on the
  badge line with the pling at 1.4 (#3055: the web's badge and sfx.pling(null, 1.4), no longer the station's notice line),
  and the quest counts once (bump('fishQuest'): the +150 of the score total, #2355).
Called from UseFishing (the rod taken: rod), LandCatch (rod, catch), TickKeep (a catch taken out of the pan cooked, not burnt:
cook) and EatCatch (the last bite of a cooked, not burnt catch: eat). Nothing is shown before the quest is completed.
"""
import json
from pathlib import Path

import player_parts as pp
from river_fishing_input import ME, controller

TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks"
CONTRACT = Path(__file__).resolve().parents[1] / "fishquest-contract.json"
METHODS = ("FishStep",)


def badge():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["texts"]["badge"]


def build(bp):
    """After Say (river_fishing_species.py); before UseFishing, LandCatch and the kept catches, which call FishStep."""
    g, p = pp.function(bp, "FishStep", [("Step", pp.STRING)])
    found = g.pure("Actor:GetComponentByClass", target=controller(g), ComponentClass=pp.class_path(TASKS))
    tasks = pp.cast_component(g, found, TASKS)
    step = g.node_of(pp.class_path(TASKS) + ":QuestStep", tasks, Step=p["Step"])
    g.branch(pp.out(step, "Completed"))
    g.run(pp.class_path(TASKS) + ":QuestDone", tasks)  # #3055
    g.run(ME + "CountStat", Key="fishQuest", Amount=1)  # #2355: main.js pay: bump('fishQuest'), SCORE.first.fishQuest


def step(g, name):
    g.run(ME + "FishStep", Step=name)


def cooked_not_burnt(g, cook):
    """src/fishing.js: cooked (cook >= done) and not burnt (cook >= burn)."""
    return g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=cook, B=g.get("CookDone")),
                B=g.op("Less_DoubleDouble", A=cook, B=g.get("CookBurn")))
