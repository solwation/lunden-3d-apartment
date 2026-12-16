"""#2898: the rubbish (build_waste.py BP_LundenWaste) in the hand's TryUse, after the drinks and before the stores and the
put-down: waste into a bin under the sink, a bin's bag tied up or a new one put in, a bag into a drop-off container. Gone
sends the held thing home (the thrown waste; an emptied bag, which the waste actor then hides). Present only when
build_waste.py has built the actor."""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Kitchen/BP_LundenWaste"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_waste"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def use(h, acted_reach, return_home):
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    uses = h.run(pp.class_path(CONTROL) + ":UseWaste", target=typed, Hit=h.get("HitActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
    unused = h.branch(pp.out(uses, "Used"))
    kept = h.branch(pp.out(uses, "Gone"))
    return_home(h)
    acted_reach(h.fork(kept, h.y + 200))
    h = h.fork(unused, h.y + 400)
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return h
