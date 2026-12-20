"""#3064: the lightsaber in the hand (src/saber.js Saber; build_saber.py BP_LundenSaber).

items(): the saber as a carry item, from saber-contract.json's carry row (the same row export-scene.js carryData gives an
exported Holdable): E takes it off its hooks, E aimed at its home hangs it back, it goes into a pocket (as the web's POCKET).
build_hand.py's TryFlashlightClick asks BP_LundenSaber.SwingHeld(HeldActor): a click / the pad's RT with the saber in the hand
swings it (`clickIsUse`: the click never puts it down). Present only when build_saber.py has built the controller.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Saber/BP_LundenSaber"
CONTRACT = Path(__file__).resolve().parents[1] / "saber-contract.json"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL) and CONTRACT.is_file()


def items():
    c = json.loads(CONTRACT.read_text(encoding="utf-8"))["carry"]
    return [{"id": c["id"], "held": c["held"], "pocketable": c["pocketable"], "grab": {"centre": c["grab"]["centre"], "half": c["grab"]["half"]},
             "icon": c["icon"], "hand": c["hand"], "rest": c["rest"], "name": c["name"]}]


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a swing returns Used; otherwise `n` continues (returned)."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    swung = n.run(pp.class_path(CONTROL) + ":SwingHeld", target=typed, Held=n.get("HeldActor"))
    unused = n.branch(pp.out(swung, "Used"))
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest
