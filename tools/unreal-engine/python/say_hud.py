"""#2874: the web's life.say / stats.js badge line for the Blueprints' refusals and prompts.

The web shows a refused action ("Ställ stekpannan på hällen först", "Tänd grillen först.") as a badge at the top of the
screen (src/stats.js badge, #badges, 2.6 s). Unreal has the same line: BPC_LundenTasks.Notice (build_tasks.py, #2919) on
WBP_LundenBasketBadge. build(bp) gives a Blueprint the function Say(Text) that hands the text to it.
"""
import player_parts as pp

TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks"


def build(bp):
    """Say(Text) on `bp`: the player controller's BPC_LundenTasks.Notice(Words=Text) (as build_bedcare.py reaches its
    CompleteGoal); nothing without a controller or the component. Build it before the functions that call it."""
    g, p = pp.function(bp, "Say", [("Text", pp.STRING)])
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    tasks = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(TASKS))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=tasks))
    typed = pp.cast_component(g, tasks, TASKS)
    g.run(pp.class_path(TASKS) + ":Notice", target=typed, Words=p["Text"])
