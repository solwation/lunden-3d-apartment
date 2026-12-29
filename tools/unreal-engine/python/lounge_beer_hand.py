"""#3413: the lounge sofa's big beer in the hand (src/beer.js Beer; build_lounge_beer.py places and serves it).

items(): its carry row from lounge-beer-contract.json (as export-scene.js carryData gives an exported Holdable). Not
pocketable and the ✋ icon, as on the web. Its home follows the seat (BP_LundenLoungeBeer sets the hand's HomeLocation).
"""
import json
from pathlib import Path

CONTRACT = Path(__file__).resolve().parents[1] / "lounge-beer-contract.json"


def present():
    return CONTRACT.is_file()


def items():
    c = json.loads(CONTRACT.read_text(encoding="utf-8"))["carry"]
    return [{key: c[key] for key in ("id", "held", "pocketable", "grab", "icon", "hand", "rest", "name")}]
