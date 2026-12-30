"""#2341: the chicken's pieces in the hand (build_chicken_pieces.py BP_LundenChickenPieces; src/chicken.js breakOff).

build_hand.py's TryUse asks UseChickenPieces(HitActor, Eye, Ahead): E on a part of the cooked bird gives that piece's grab
box, which the hand then takes like any thing (TryTake: the web's breakOff into the hand, pocketable). Present only when
build_chicken_pieces.py has built the Blueprint and the export has the rows.
"""
import unreal as u

import player_parts as pp
import hand_inventory as inventory

PIECES = "/Game/Lunden/Kitchen/BP_LundenChickenPieces"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_chicken_pieces"
IDENTITY = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}


def present(m):
    return bool(m["interaction"].get("chickenPieces")) and pp.ASSETS.does_asset_exist(PIECES)


def items(m):
    """The pieces as carry items (they wait hidden under the floor until broken off)."""
    return [{"id": row["id"], "held": {k: v for k, v in row["held"].items() if k != "hand"}, "pocketable": True,
             "grab": {"half": row["halfCm"]}, "icon": inventory.WEB_ICONS["chickenPiece"], "hand": row["held"].get("hand"),
             "rest": {"lift": row["liftCm"], "axes": IDENTITY}} for row in m["interaction"]["chickenPieces"]["pieces"]]


def use(h):
    """Chain on `h` in TryUse (after Look): a part of the cooked bird under the view ray becomes the piece's grab box, which
    TryTake then takes. Returns the graph that goes on."""
    cls = u.load_class(None, pp.class_path(PIECES))
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(PIECES))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
    uses = h.run(pp.class_path(PIECES) + ":UseChickenPieces", target=typed, Hit=h.get("HitActor"), Eye=h.get("Eye"), Ahead=h.get("Ahead"))
    grab = pp.out(uses, "Grab")
    none = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
    h.set("HitActor", grab)
    converge = h.named("Utilities|FlowControl|Sequence")
    h.step(converge, exec_out="then_0")
    pp.link(none, pp.inp(converge, "execute"))
    pp.link(missing, pp.inp(converge, "execute"))
    return h
