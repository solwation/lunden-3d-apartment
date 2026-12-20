"""#3069: the AK-47 in the hand (src/rifle.js Rifle, a Trinket; build_rifle.py BP_LundenRifle).

items(): the rifle as a carry item, from rifle-contract.json's carry row (the same row export-scene.js carryData gives an
exported Holdable), stored in its drawer: stores() gives the NORDLI chest's wide bottom drawer one slot that rides with the
drawer and takes only the rifle (hand_stores.py, as the pan's drawer under the hob), so E takes it from the open drawer, E aimed
into the drawer puts it back (a shut drawer is opened first, as on the web) and it goes into a pocket (the web's pocketable:
`item.isRifle`). build_hand.py's TryFlashlightClick asks BP_LundenRifle.ShootHeld(HeldActor): a click / the pad's RT with
the rifle in the hand pulls the trigger (`clickIsUse`: the click never puts it down); BP_LundenRifle keeps firing while the
button is held. Present only when build_rifle.py has built the controller.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Rifle/BP_LundenRifle"
CONTRACT = Path(__file__).resolve().parents[1] / "rifle-contract.json"
DRAWER = "furn_nordli_l1_x450_z524__79"  # the wide bottom drawer (row 3, part [0, 2/3]) of the NORDLI chest in Sovrum 1's Klk
STORE = "rifleDrawer"
SIZE = 9  # a size class above every kitchen store slot (src/items.js SIZES), so the rifle fits its own drawer only
TYPE = "rifle"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL) and CONTRACT.is_file()


def _contract():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def stores():
    home = _contract()["home"]
    return [{"id": STORE, "name": "lådan", "front": DRAWER, "slots": [
        {"location": {"unreal": home["location"]}, "axes": home["axes"], "size": SIZE, "accepts": TYPE, "rides": True}]}]


def items():
    c = _contract()["carry"]
    return [{"id": c["id"], "held": c["held"], "pocketable": c["pocketable"], "grab": {"centre": c["grab"]["centre"], "half": c["grab"]["half"]},
             "icon": c["icon"], "hand": c["hand"], "rest": c["rest"], "name": c["name"],
             "store": {"id": STORE, "front": DRAWER, "slot": 0, "size": SIZE, "type": TYPE}}]


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a pull of the trigger returns Used; otherwise `n` continues (returned)."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    shot = n.run(pp.class_path(CONTROL) + ":ShootHeld", target=typed, Held=n.get("HeldActor"))
    unused = n.branch(pp.out(shot, "Used"))
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest
