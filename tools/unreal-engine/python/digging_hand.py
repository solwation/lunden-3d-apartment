"""#3581: the hand's side of BP_LundenDigging (build_digging.py): the sandboxes' toys and the worms as carry items, and E with the
spade on the ground. Present only when the station is built and its measurements are there."""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Generated/Digging/BP_LundenDigging"
LEVEL = "/Game/Lunden/Generated/Digging/Level_Digging"
VARIABLES = {"Digging": pp.BP.get_object_reference_type(u.Actor.static_class())}  # the station, once the spade has been used


def present(m):
    return pp.ASSETS.does_asset_exist(CONTROL) and bool(m["interaction"].get("digging"))


def items(m):
    spec = m["interaction"]["digging"]
    rows = [*spec["toys"], *({**spec["worm"], "id": i} for i in spec["worm"]["ids"])]
    return [{k: r[k] for k in ("id", "name", "pocketable", "icon", "held", "rest", "grab", "hand")} for r in rows]


def use(d, acted):
    """In TryUse, the held thing about to be put down at PlaceLocation: Dig; the chain goes on when it has no use for the spot."""
    found = d.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = d.branch(d.pure("KismetSystemLibrary:IsValid", Object=found))
    d.set("Digging", found)
    typed = d.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    lawn = d.op("BooleanAND", A=d.get("Outdoors"), B=d.op("Less_IntInt", A=d.get("SpotTop"), B=0))
    dug = d.run(pp.class_path(CONTROL) + ":Dig", target=typed, Held=d.get("HeldActor"), Location=d.get("PlaceLocation"), Normal=d.get("HitNormal"), Lawn=lawn)
    down = d.branch(pp.out(dug, "Used"))
    acted(d)
    d = d.fork(down, d.y + 250)
    onward = d.named("Utilities|FlowControl|Sequence")
    d.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return d


def tick(ev):
    """After TickBite, before PoseHand: the arm goes along with the stabs (the station's DigOffset, cm in the camera's frame)."""
    idle = ev.branch(ev.pure("KismetSystemLibrary:IsValid", Object=ev.get("Digging")))
    cls = pp.class_path(CONTROL)
    typed = ev.cast(ev.get("Digging"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, cls))
    ev.set("BiteOffset", ev.op("Add_VectorVector", A=ev.get("BiteOffset"), B=ev.get("DigOffset", cls, typed)))
    onward = ev.named("Utilities|FlowControl|Sequence")
    ev.step(onward, exec_out="then_0")
    pp.link(idle, pp.inp(onward, "execute"))
    return ev
