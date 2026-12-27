"""Give the toilet (#3346, build_toilet.py) its turn in BPC_LundenHand.TryUse: E on a toilet's lid or flush button, a
toilet-paper roll or the strip hanging from it, and the torn-off paper thrown into a toilet."""
import unreal as u

import player_parts as pp

COMPONENT = "/Game/Lunden/Toilet/BPC_LundenToilet"


def present():
    return pp.ASSETS.does_asset_exist(COMPONENT)


def try_use(g, acted):
    """The toilet's use; anything else goes on to the hand's other uses."""
    built = u.load_class(None, pp.class_path(COMPONENT))
    if not built:
        raise RuntimeError("Build the toilet component (build_toilet.py) before rebuilding the hand")
    owner = g.pure("ActorComponent:GetOwner")
    target = g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=built.get_path_name())
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=target))
    typed = g.cast(target, ["CastToActorComponent"], u.ActorComponent.static_class(), built)
    used = pp.out(g.run(built.get_path_name() + ":TryUse", target=typed,
                        HasHeld=g.op("BooleanOR", A=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0), B=g.get("SheetHeld")),
                        HitActor=g.get("HitActor"), HitPoint=g.get("HitPoint")), "Used")
    other = g.branch(used)
    acted(g)
    fallback = g.at(g.g.add_branch_node())
    pp.feed(fallback, "Condition", True)
    for pin in (absent, other):
        pp.link(pin, pp.inp(fallback, "execute"))
    return g.fork(pp.out(fallback, "then"), 1050)
