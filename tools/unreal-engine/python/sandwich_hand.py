"""#2916: the sandwich's clicks (src/cooking.js; build_sandwich.py BP_LundenSandwich).

build_hand.py's TryFlashlightClick asks BP_LundenSandwich.Click(HeldActor, HasHeld, HitActor) before the empty-hand check:
the bread bag, the butter knife, the cheese slicer or the kitchen knife in the hand aimed at the board or the food works on
the sandwich, and the empty hand takes the sandwich or bites it. An unused click goes on as before. Present only when
build_sandwich.py has built the actor.
"""
import unreal as u

import hand_bite
import player_parts as pp

CONTROL = "/Game/Lunden/Kitchen/BP_LundenSandwich"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a sandwich click returns Used; otherwise `n` continues."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    used = n.run(pp.class_path(CONTROL) + ":Click", target=typed, Held=n.get("HeldActor"),
                 HasHeld=n.op("GreaterEqual_IntInt", A=n.get("Held"), B=0), Hit=n.get("HitActor"))
    unused = n.branch(pp.out(used, "Used"))
    # #2341: a bite: the sandwich (its own actor, held by its own Blueprint) goes to the mouth
    hand_bite.after(n, me, pp.out(used, "Bit"), typed, hand_bite.MEAL)
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest
