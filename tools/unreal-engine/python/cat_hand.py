"""#2656: give the indoor cat (build_indoor_cats.py BP_LundenIndoorCat) the first turn in BPC_LundenHand.TryUse.

While the cat is in the arms every press is the cat's (src/miele.js MieleHeld is the held thing: the hand is occupied):
the hand's FindSpot (a hard top, else the floor indoors) and OutdoorSpot answers go to PutDownAim, which puts it on a bed,
a sofa, the floor or the ground outdoors, or refuses a table. Otherwise UseCat pets the cat the view ray passes (a second
press, with a free hand, takes it up); a press that misses the cat goes on to the hand's other uses.

#2956: a click (the pad's RT, TryFlashlightClick) with the cat in the arms hugs it (src/miele.js MieleHeld's "Krama": Hug), and
every tick while it is carried the same answers go to AimRing, which shows the ring where E would put it down; at a table the
HUD says "Katten får inte vara på bordet" (cat_care.py, build_ui.py RestPrompt)."""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Cats/BP_LundenIndoorCat"
PLACE_SLACK = 5.0  # cm past the view's first hit (hand_place.py REACH_SLACK)


def _cat(g):
    """The level's BP_LundenIndoorCat on `g`: (typed actor, the exec pin taken when there is none)."""
    built = u.load_class(None, pp.class_path(CONTROL))
    if not built:
        raise RuntimeError("Build the indoor cat (build_indoor_cats.py) before rebuilding the hand for this export")
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=built.get_path_name())
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    return g.cast(found, ["CastToActor"], u.Actor.static_class(), built), absent


def _aim(g, me, cat, function):
    """The hand's FindSpot (noted as the indoor spot) and OutdoorSpot answers, then the cat's `function` with them."""
    path = pp.class_path(CONTROL)
    g.run(me + ":FindSpot")
    g.run(path + ":NoteIndoorSpot", target=cat, Top=g.get("SpotTop"), Distance=g.get("SpotDistance"), Spot=g.get("Spot"),
          Limit=g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=PLACE_SLACK))
    outdoor = g.node_of(me + ":OutdoorSpot")
    g.run(path + ":" + function, target=cat, Eye=g.get("Eye"), Ahead=g.get("Ahead"), Reach=g.get("Reach"),
          Outdoor=pp.out(outdoor, "Outdoor"), OutdoorFound=pp.out(outdoor, "Found"), OutdoorSpot=g.get("Spot"))


def click(n):
    """#2956, first in TryFlashlightClick's chain `n`: the cat in the arms takes the click as a hug (Used); otherwise (or with
    no cat) `n` goes on (returned)."""
    path = pp.class_path(CONTROL)
    cat, absent = _cat(n)
    hug = n.node_of(path + ":Hug", target=cat)
    other = n.branch(pp.out(hug, "Used"))
    n.ret(Used=True)
    onward = n.fork(other, n.y + 250)
    nodes = onward.at(onward.g.add_branch_node())
    pp.feed(nodes, "Condition", True)
    onward.step(nodes, exec_out="then")
    pp.link(absent, pp.inp(nodes, "execute"))
    return onward


def tick(ev, me):
    """#2956, in the hand's tick `ev` (a Sequence's own branch, so `ev` goes on): while the cat is carried, the view's answers go
    to AimRing (the ring, the words at a table)."""
    path = pp.class_path(CONTROL)
    seq = ev.named("Utilities|FlowControl|Sequence")
    ev.step(seq, exec_out="then_1")
    a = ev.fork(pp.out(seq, "then_0"), ev.y + 900)
    cat, _ = _cat(a)
    a.branch(a.get("Carried", path, cat))
    a.run(me + ":Look")
    _aim(a, me, cat, "AimRing")
    return ev


def try_use(g, acted, me):
    built = u.load_class(None, pp.class_path(CONTROL))
    if not built:
        raise RuntimeError("Build the indoor cat (build_indoor_cats.py) before rebuilding the hand for this export")
    path = built.get_path_name()
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=path)
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    cat = g.cast(found, ["CastToActor"], u.Actor.static_class(), built)
    loose = g.branch(g.get("Carried", pp.class_path(CONTROL), cat))
    _aim(g, me, cat, "PutDownAim")
    acted(g)
    n = g.fork(loose, g.y + 300)
    used = pp.out(n.run(path + ":UseCat", target=cat, HasHeld=n.op("BooleanOR", A=n.op("GreaterEqual_IntInt", A=n.get("Held"), B=0), B=n.get("SheetHeld")), Eye=n.get("Eye"),
                        Ahead=n.get("Ahead"), HitDistance=n.get("HitDistance"), Reach=n.get("Reach")), "Used")
    other = n.branch(used)
    acted(n)
    fallback = n.at(n.g.add_branch_node())
    pp.feed(fallback, "Condition", True)
    for pin in (absent, other):
        pp.link(pin, pp.inp(fallback, "execute"))
    return n.fork(pp.out(fallback, "then"), n.y + 300)
