"""#3383: soft put-down tops for BPC_LundenHand (src/main.js: `item.soft || !h.object.userData.soft`, #269).

The web's world.cupSurfaces hold the hard tops (tables, worktops) and the soft ones (the beds and sofas). Only a soft
thing (Pingping: `soft: true`, src/pingping.js) may be put down on a soft one. interaction.carry.surfaces has the hard
tops only; the soft ones are the export's interaction.indoorCats.carry.soft (export-indoor-cats.js, the same boxes the
carried cat goes down on). extend() appends them after the hard tops, marked `soft`, so every hard top keeps its index
(furniture_seats.py, build_mess.py and the cat read the hand's tops by index), and marks the soft carry items
(pingping-contract.json `soft`). FindSpot takes a soft top only while the held item is soft (TopSoft, ItemSoft).
*Deviation:* a soft top of a moved sofa stays where the export had it (FollowTops moves the hard tops only).
"""
import json
from pathlib import Path

PINGPING = Path(__file__).resolve().parents[1] / "pingping-contract.json"


def extend(carry, measurements):
    soft = measurements["interaction"].get("indoorCats", {}).get("carry", {}).get("soft", [])
    carry["surfaces"] = [s for s in carry["surfaces"] if not s.get("soft")] + [
        {"min": {"unreal": b["min"]}, "max": {"unreal": b["max"]}, "soft": True} for b in soft]
    ping = json.loads(PINGPING.read_text(encoding="utf-8")) if PINGPING.is_file() else {}
    for item in carry["items"]:
        if ping.get("soft") and item["id"] == ping.get("id"):
            item["soft"] = True
    return carry


def defaults(carry):
    return {"TopSoft": [bool(s.get("soft")) for s in carry["surfaces"]],
            "ItemSoft": [bool(i.get("soft")) for i in carry["items"]]}
