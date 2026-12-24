"""Give hand washing and drying (#2653, build_handwash.py) its turn in BPC_LundenHand.TryUse while the hand is free."""
import unreal as u

import player_parts as pp

COMPONENT = "/Game/Lunden/HandWash/BPC_LundenHandWash"


def try_use(g, acted):
    """A basin tap's marked row (wash) or a towel; anything else goes on to the hand's other uses."""
    built = u.load_class(None, pp.class_path(COMPONENT))
    if not built:
        raise RuntimeError("Build the hand washing component before rebuilding the hand for this export")
    owner = g.pure("ActorComponent:GetOwner")
    target = g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=built.get_path_name())
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=target))
    typed = g.cast(target, ["CastToActorComponent"], u.ActorComponent.static_class(), built)
    used = pp.out(g.run(built.get_path_name() + ":TryUse", target=typed, HasHeld=g.op("BooleanOR", A=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0), B=g.get("SheetHeld")),  # #2340
                        HitActor=g.get("HitActor"), Eye=g.get("Eye"), Ahead=g.get("Ahead"),
                        Distance=g.get("HitDistance")), "Used")
    other = g.branch(used)
    acted(g)
    fallback = g.at(g.g.add_branch_node())
    pp.feed(fallback, "Condition", True)
    for pin in (absent, other):
        pp.link(pin, pp.inp(fallback, "execute"))
    return g.fork(pp.out(fallback, "then"), 1050)
