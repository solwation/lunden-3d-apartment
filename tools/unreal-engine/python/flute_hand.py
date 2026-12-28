"""#3237: the New Year flute in BPC_LundenHand (src/newyear.js Flute, a things.js Glass held at HELD.glass).

The flute itself is BP_LundenNewYear's (new_year_flutes.py), which sets the hand's FluteHeld to the flute in the hand
(none otherwise) every frame. The hand then holds it with the arm, as the web's Hand.update holds any held thing
(hand_motion.py PoseHand): the pose is one more entry after the carry items' and the cue's in HandPartMeshes /
HandPartTransforms / ItemRingPose (FluteHandIndex), from newyear-contract.json flutes.held.hand (export-hand.js handPose
for the flute at HELD.glass: the fingers round its stem). The flute leaves that rest pose for a sip or a toast; the
arm follows it as the web's does, by the flute's move from its rest pose in the camera's frame (FluteRest).
Not run on its own: build_hand.py calls it.
"""
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp

CONTRACT = Path(__file__).resolve().parents[1] / "newyear-contract.json"
VARIABLES = {"FluteHeld": pp.BP.get_object_reference_type(u.Actor.static_class()),
             "FluteRest": pp.BP.get_struct_type(u.Transform.static_struct()), "FluteHandIndex": pp.INT}


def held():
    if not CONTRACT.is_file():
        return None
    return json.loads(CONTRACT.read_text(encoding="utf-8")).get("flutes", {}).get("held")


def pose_item():
    """The pseudo carry item whose `hand` is the flute's (None without the contract's hand pose)."""
    h = held()
    return {"id": "new-year-flute", "hand": h["hand"]} if h and h.get("hand") else None


def with_flute(items):
    """The items (carry items and the cue's entry) plus the flute's pose entry (for the arm's per-item tables only)."""
    flute = pose_item()
    return [*items, flute] if flute else list(items)


def rest():
    """HELD.glass in Unreal's camera frame (cm: X ahead, Y right, Z up; the tilt as new_year_flutes.py FluteShow: +Pitch)."""
    h = held()
    (x, y, z), (rx, _, _) = h["pos"], h["rot"]
    return u.Transform(u.Vector(-z * 100, x * 100, y * 100), u.Rotator(roll=0, pitch=math.degrees(rx), yaw=0), u.Vector(1, 1, 1))


def defaults(d, items):
    """`items`: the arm's table entries before the flute's (the carry items and the cue's)."""
    d.set_editor_property("FluteHandIndex", len(items) if pose_item() else -1)
    if pose_item():
        d.set_editor_property("FluteRest", rest())
