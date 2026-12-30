"""#2352: the popcorn cart in the hand (build_popcorn.py BP_LundenPopcorn; src/popcorn.js).

build_hand.py's TryUse asks UsePopcorn(HitActor) first: the cart's button, glass case, stack of tubs and bin. It either
takes the press (Used) or gives the grab box of a new tub (Grab), which the hand then takes like any thing. Present only
when build_popcorn.py has built the Blueprint and the export has the row.
"""
import unreal as u

import player_parts as pp
import hand_inventory as inventory

PATH = "/Game/Lunden/Popcorn/BP_LundenPopcorn"
LEVEL = "/Game/Lunden/Generated/Clubhouse/Level_klubbhus_popcorn"
IDENTITY = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}


def present(m):
    return bool(m["interaction"].get("popcorn")) and pp.ASSETS.does_asset_exist(PATH)


def items(m):
    """The loose tubs as carry items (they wait hidden under the stack until handed out)."""
    row = m["interaction"]["popcorn"]
    return [{"id": t["id"], "name": row["name"], "held": {k: v for k, v in t["held"].items() if k != "hand"},
             "pocketable": True, "grab": {"half": t["halfCm"]}, "icon": inventory.WEB_ICONS["popcorn"], "hand": t["held"].get("hand"),
             "rest": {"lift": t["liftCm"], "axes": IDENTITY}} for t in row["tubs"]]


def use(h, acted):
    """Chain on `h` in TryUse (after Look): returns the graph that goes on when the cart does not take the E."""
    cls = u.load_class(None, pp.class_path(PATH))
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(PATH))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
    uses = h.run(pp.class_path(PATH) + ":UsePopcorn", target=typed, Hit=h.get("HitActor"))
    unused = h.branch(pp.out(uses, "Used"))
    acted(h)
    h = h.fork(unused, h.y + 250)
    grab = pp.out(uses, "Grab")
    none = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
    h.set("HitActor", grab)  # a tub off the stack
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    pp.link(none, pp.inp(onward, "execute"))
    pp.link(missing, pp.inp(onward, "execute"))
    return h
