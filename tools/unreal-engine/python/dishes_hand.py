"""Give washing up at the kitchen tap first use of the normal hand input (#2651, build_dishes.py)."""
import unreal as u

import player_parts as pp

COMPONENT = "/Game/Lunden/Dishes/BPC_LundenDishes"


def try_use(g, acted):
    """A washable thing in the hand aimed at a wash tap goes to BPC_LundenDishes.TryUse before the stores and the
    put-down (which would otherwise lay the plate in the sink)."""
    built = u.load_class(None, pp.class_path(COMPONENT))
    if not built:
        raise RuntimeError("Build the dishes component (build_dishes.py) before rebuilding the hand")
    empty = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0))
    target = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=built.get_path_name())
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=target))
    typed = g.cast(target, ["CastToActorComponent"], u.ActorComponent.static_class(), built)
    used = pp.out(g.run(built.get_path_name() + ":TryUse", target=typed, Held=g.get("HeldActor"), HitActor=g.get("HitActor")), "Used")
    other = g.branch(used)
    acted(g)
    fallback = g.at(g.g.add_branch_node())
    pp.feed(fallback, "Condition", True)
    for pin in (empty, absent, other):
        pp.link(pin, pp.inp(fallback, "execute"))
    return g.fork(pp.out(fallback, "then"), 1050)
