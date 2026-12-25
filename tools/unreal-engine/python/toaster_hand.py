"""#2341: the toaster in the hand (build_toaster.py BP_LundenToaster; src/toaster.js).

The toaster is a carry item whose home is a store of its own in the drawer by the corner (it rides the drawer, as the
frying pan's). build_hand.py's TryUse asks Use(HitActor, HasHeld) first for an empty hand: the slice of bread into the slot,
the plug, the lever. Present only when build_toaster.py has built the Blueprint and the export has the row.
"""
import unreal as u

import player_parts as pp
import hand_inventory as inventory

TOASTER = "/Game/Lunden/Kitchen/BP_LundenToaster"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_toaster"
SIZE = 10  # a size class above every kitchen store slot and the pan's 9: the toaster fits its drawer only
IDENTITY = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
FRONT_TO_VIEWER = {"x": (-1, 0, 0), "y": (0, -1, 0), "z": (0, 0, 1)}  # its front (local -y) towards who puts it down


def present(m):
    return bool(m["interaction"].get("toaster")) and pp.ASSETS.does_asset_exist(TOASTER)


def stores(m):
    row = m["interaction"]["toaster"]
    return [{"id": "toasterDrawer", "name": "lådan vid hörnet", "front": row["drawer"], "slots": [
        {"location": {"unreal": row["location"]}, "axes": row["axes"], "size": SIZE, "accepts": "toaster", "rides": True}]}]


def items(m):
    row = m["interaction"]["toaster"]
    return [{"id": row["id"], "name": "brödrosten", "held": {k: v for k, v in row["held"].items() if k != "hand"},
             "pocketable": False, "grab": {"half": row["pick"]["halfCm"]}, "icon": inventory.FALLBACK_ICON,
             "hand": row["held"].get("hand"), "rest": {"lift": 0.05, "axes": FRONT_TO_VIEWER},
             "store": {"id": "toasterDrawer", "front": row["drawer"], "slot": 0, "size": SIZE, "type": "toaster"}}]


def use(h, me, acted):
    """Chain on `h` in TryUse (after Look): returns the graph that goes on when the toaster does not take the E."""
    cls = u.load_class(None, pp.class_path(TOASTER))
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(TOASTER))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
    uses = h.run(pp.class_path(TOASTER) + ":Use", target=typed, Hit=h.get("HitActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0))
    unused = h.branch(pp.out(uses, "Used"))
    acted(h)
    h = h.fork(unused, h.y + 250)
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return h
