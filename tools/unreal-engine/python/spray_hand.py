"""#3078: the spray cans in the hand (src/spraycan.js SprayCan; build_spray.py BP_LundenSpray).

items(): the six cans as carry items, from spray-contract.json's carry rows (the rows export-scene.js carryData gives an
exported Holdable): E takes one from the electrical cabinet's shelf while its door is open, E aimed at its home puts it back,
it goes into a pocket (the web's POCKET_FLAGS isSprayCan). build_hand.py's TryFlashlightClick asks
BP_LundenSpray.SprayHeld(HeldActor): a click / the pad's RT with a can in the hand starts spraying, held it goes on
(`clickIsUse`: the click never puts it down). Present only when build_spray.py has built the controller.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Spray/BP_LundenSpray"
CONTRACT = Path(__file__).resolve().parents[1] / "spray-contract.json"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL) and CONTRACT.is_file()


def items():
    rows = []
    for can in json.loads(CONTRACT.read_text(encoding="utf-8"))["cans"]:
        c = can["carry"]
        rows.append({"id": c["id"], "held": c["held"], "pocketable": c["pocketable"], "grab": {"centre": c["grab"]["centre"], "half": c["grab"]["half"]},
                     "icon": c["icon"], "hand": c["hand"], "rest": c["rest"], "name": c["name"]})
    return rows


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a spray returns Used; otherwise `n` continues (returned)."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    used = n.run(pp.class_path(CONTROL) + ":SprayHeld", target=typed, Held=n.get("HeldActor"))
    unused = n.branch(pp.out(used, "Used"))
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest
