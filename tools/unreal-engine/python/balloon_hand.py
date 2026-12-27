"""#3343: the hot-air balloon's basket beers in the hand (src/balloonbeer.js BalloonBeer, #1770; build_balloon.py places them).

items(): the four bottles as carry items, from balloon-contract.json's beer rows (the rows export-scene.js carryData gives an
exported Holdable): E takes one from the basket while the balloon is up (BP_LundenBalloon turns their grab boxes on only then),
a click / the pad's RT drinks a gulp (BP_LundenDrinks, drinks_beer.py), they are put down anywhere. Not pocketable and the ✋
icon, as the web's (BalloonBeer is no BeerCan for POCKET / ICONS). Present when the contract has them.
"""
import json
from pathlib import Path

CONTRACT = Path(__file__).resolve().parents[1] / "balloon-contract.json"


def present():
    return CONTRACT.is_file() and bool(json.loads(CONTRACT.read_text(encoding="utf-8")).get("beer"))


def items():
    rows = []
    for row in json.loads(CONTRACT.read_text(encoding="utf-8"))["beer"]["rows"]:
        c = row["carry"]
        rows.append({"id": c["id"], "held": c["held"], "pocketable": c["pocketable"], "grab": {"centre": c["grab"]["centre"], "half": c["grab"]["half"]},
                     "icon": c["icon"], "hand": c["hand"], "rest": c["rest"], "name": c["name"]})
    return rows
