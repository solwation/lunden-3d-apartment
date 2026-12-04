"""Give a targeted watering action first use of the normal hand input (#2342)."""
import unreal as u

import player_parts as pp

COMPONENT = "/Game/Lunden/Watering/BPC_LundenWatering"


def try_use(g, acted):
    """The active can and current hand trace are all the care component needs."""
    built = u.load_class(None, pp.class_path(COMPONENT))
    if not built:
        raise RuntimeError("Build the watering component before rebuilding the hand for this export")
    empty = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0))
    owner = g.pure("ActorComponent:GetOwner")
    target = g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=built.get_path_name())
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=target))
    typed = g.cast(target, ["CastToActorComponent"], u.ActorComponent.static_class(), built)
    used = pp.out(g.run(built.get_path_name() + ":TryUse", target=typed, Can=g.get("HeldActor"), Eye=g.get("Eye"),
                        Ahead=g.get("Ahead"), HitActor=g.get("HitActor"), Distance=g.get("HitDistance")), "Used")
    other = g.branch(used)
    acted(g)
    fallback = g.at(g.g.add_branch_node())
    pp.feed(fallback, "Condition", True)
    for pin in (empty, absent, other):
        pp.link(pin, pp.inp(fallback, "execute"))
    return g.fork(pp.out(fallback, "then"), 1050)
