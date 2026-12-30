"""#2933: the frozen meals in the hand (build_frozen_meals.py BP_LundenFrozenMeals; src/cooking.js dispense / eat, src/life.js open).

build_hand.py's TryUse asks UseFrozenMeals(HitActor, HeldActor, HasHeld): an empty hand on a Billys / Gorby's box put down
outside the freezer takes a wrapped piece (GrabOverride), a piece in the hand on a plate lies down on its middle (Place). With
no place in view, EatFrozenMeals(HeldActor) is the held piece's own action: unwrap, the frozen refusal or a bite (the last
sends it home, hidden). Present only when build_frozen_meals.py has built the Blueprint and the export has the rows.
"""
import unreal as u

import hand_bite
import player_parts as pp
import hand_inventory as inventory

MEALS = "/Game/Lunden/Kitchen/BP_LundenFrozenMeals"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_frozen_meals"
IDENTITY = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}


def present(m):
    return bool(m["interaction"].get("frozenMeals")) and pp.ASSETS.does_asset_exist(MEALS)


def items(m):
    """The pieces as carry items (they wait hidden in their box; BP_LundenFrozenMeals shows them by state, so none goes into a
    pocket)."""
    return [{"id": row["id"], "held": {k: v for k, v in row["held"].items() if k != "hand"}, "pocketable": False,
             "grab": {"half": row["pick"]["halfCm"]}, "icon": inventory.WEB_ICONS[row["kind"]], "hand": row["held"].get("hand"),
             "rest": {"lift": 0, "axes": IDENTITY}} for row in m["interaction"]["frozenMeals"]["pieces"]]


def _actor(h):
    cls = u.load_class(None, pp.class_path(MEALS))
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(MEALS))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    return h.cast(found, ["CastToActor"], u.Actor.static_class(), cls), missing


def use(h, me, acted, acted_reach):
    """Chain on `h` in TryUse (after Look): returns the graph that goes on when the meals do not take the E."""
    typed, missing = _actor(h)
    uses = h.run(pp.class_path(MEALS) + ":UseFrozenMeals", target=typed, Hit=h.get("HitActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
    unused = h.branch(pp.out(uses, "Used"))
    acted_reach(h)
    h = h.fork(unused, h.y + 250)
    placing = h.branch(pp.out(uses, "Place"))
    h.run(me + ":Release", Location=pp.out(uses, "PlaceLocation"), Rotation=pp.out(uses, "PlaceRotation"), Returned=False)
    acted(h)
    h = h.fork(placing, h.y + 200)
    grab = pp.out(uses, "GrabOverride")
    same = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
    h.set("HitActor", grab)  # a wrapped piece out of its box
    converge = h.named("Utilities|FlowControl|Sequence")
    h.step(converge, exec_out="then_0")
    pp.link(same, pp.inp(converge, "execute"))
    pp.link(missing, pp.inp(converge, "execute"))
    return h


def eat(n, me, acted, return_home):
    """Chain on `n` (no place for the held thing): the held piece's own action; returns the graph that goes on."""
    typed, missing = _actor(n)
    bite = n.run(pp.class_path(MEALS) + ":EatFrozenMeals", target=typed, Held=n.get("HeldActor"))
    none = n.branch(pp.out(bite, "Used"))
    whole = n.branch(pp.out(bite, "Gone"))
    return_home(n)
    acted(hand_bite.after(n.fork(whole, n.y + 100), me, pp.out(bite, "Bit"), n.get("HeldActor"), hand_bite.MEAL))
    n = n.fork(none, n.y + 200)
    converge = n.named("Utilities|FlowControl|Sequence")
    n.step(converge, exec_out="then_0")
    pp.link(missing, pp.inp(converge, "execute"))
    return n
