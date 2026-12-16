"""Give the dishwasher (#2892, build_dishwasher.py) the normal hand input: E on its panel, and a thing in the hand aimed at a
rack's slot (refused while the programme runs or is paused, and anything but cutlery at the tray), after the laundry and
before the watering, the dishes, the stores and the put-down."""
import unreal as u

import player_parts as pp

DISHWASHER = "/Game/Lunden/Dishwasher/BP_LundenDishwasher"


def present():
    return pp.ASSETS.does_asset_exist(DISHWASHER)


def use(h, me, acted):
    """BP_LundenDishwasher.UseDishwasher(Hit, Held, HasHeld, Slot): Slot is the free store slot the hand would put the held
    thing into (AimSlot, -1 with an empty hand or none)."""
    cls = u.load_class(None, pp.class_path(DISHWASHER))
    if not cls:
        raise RuntimeError("Build the dishwasher (build_dishwasher.py) before rebuilding the hand")
    path = pp.class_path(DISHWASHER)
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=path)
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
    h.set("AimedSlot", -1)
    empty = h.branch(h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0))
    h.node_of(me + ":AimSlot")
    joined = h.at(h.g.add_branch_node())
    pp.feed(joined, "Condition", True)
    pp.link(h.exec, pp.inp(joined, "execute"))
    pp.link(empty, pp.inp(joined, "execute"))
    h.exec = pp.out(joined, "then")
    uses = h.run(path + ":UseDishwasher", target=typed, Hit=h.get("HitActor"), Held=h.get("HeldActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Slot=h.get("AimedSlot"))
    unused = h.branch(pp.out(uses, "Used"))
    acted(h)
    converge = h.named("Utilities|FlowControl|Sequence")
    h = h.fork(unused, h.y + 250)
    h.step(converge, exec_out="then_0")
    pp.link(missing, pp.inp(converge, "execute"))
    return h
