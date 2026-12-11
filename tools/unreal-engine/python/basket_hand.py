"""#2685: a click / the pad's RT with Tilly's basketball in the hand shoots it (src/basket.js clickIsUse, onUse).

build_hand.py's TryFlashlightClick asks BP_LundenBasketball.ShootHeld(HeldActor) before the drinks and releases the
ball where it says (the shot's start); an unused click goes on
as before (a held glass drinks, anything else falls through to the ordinary E use). Present only when build_basketball.py
has built the controller.
"""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Basketball/BP_LundenBasketball"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a shot returns Used; otherwise `n` continues (returned)."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    shot = n.run(pp.class_path(CONTROL) + ":ShootHeld", target=typed, Held=n.get("HeldActor"))
    unused = n.branch(pp.out(shot, "Used"))
    held = n.get("HeldActor")
    n.run(me + ":Release", Location=pp.out(shot, "From"), Rotation=n.pure("Actor:K2_GetActorRotation", target=held), Returned=False)
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest
