"""#2874: the web's life.say / stats.js badge line for the Blueprints' refusals and prompts.

The web shows a refused action ("Ställ stekpannan på hällen först", "Tänd grillen först.") as a badge at the top of the
screen (src/stats.js badge, #badges, 2.6 s). Unreal has the same line: BPC_LundenTasks.Notice (build_tasks.py, #2919) on
WBP_LundenBasketBadge. build(bp) gives a Blueprint the function Say(Text) that hands the text to it.
"""
import player_parts as pp

TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks"


def notice(g, text):
    """Chain on `g` (at the end of a function: it stops there without a controller or the component): the player
    controller's BPC_LundenTasks.Notice(Words=text), as build_bedcare.py reaches its CompleteGoal."""
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    tasks = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(TASKS))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=tasks))
    typed = pp.cast_component(g, tasks, TASKS)
    g.run(pp.class_path(TASKS) + ":Notice", target=typed, Words=text)


def build(bp):
    """Say(Text) on `bp`, for calls in the middle of a chain. Build it before the functions that call it."""
    g, p = pp.function(bp, "Say", [("Text", pp.STRING)])
    notice(g, p["Text"])
