"""#3000: the billiard cue in BPC_LundenHand (src/playroomcues.js BilliardCue, a Holdable that is not pocketable).

The cue itself is BP_LundenBilliards' `Billiard held cue` (build_billiards.py), which sets the hand's CueHeld while a cue
is taken. The hand then
- holds it with the arm (hand_motion.py PoseHand): the pose is one more entry after the carry items' in HandPartMeshes /
  HandPartTransforms / ItemRingPose (CueHandIndex), from billiard-contract.json held.hand (export-hand.js handPose for the
  cue at its heldPose, as every carry item's);
- refuses everything else (hand_inventory.py can_stow): no take and no inventory place is selected, and E on a carry item
  says the web's "Lägg ifrån dig det du håller först" on the badge line (say_hud.py Say), as the web's blocked holdable.
Not run on its own: build_hand.py calls it.
"""
import json
from pathlib import Path

import player_parts as pp

CONTRACT = Path(__file__).resolve().parents[1] / "billiard-contract.json"
REFUSAL = "Lägg ifrån dig det du håller först"
VARIABLES = {"CueHeld": pp.BOOL, "CueHandIndex": pp.INT}
FUNCTIONS = ("Say",)


def pose_item():
    """The pseudo carry item whose `hand` is the cue's (None without the contract's hand pose)."""
    if not CONTRACT.is_file():
        return None
    hand = json.loads(CONTRACT.read_text(encoding="utf-8")).get("held", {}).get("hand")
    return {"id": "billiard-cue", "hand": hand} if hand else None


def with_cue(items):
    """The carry items plus the cue's pose entry (for the arm's per-item tables only)."""
    cue = pose_item()
    return [*items, cue] if cue else list(items)


def defaults(d, items):
    d.set_editor_property("CueHeld", False)
    d.set_editor_property("CueHandIndex", len(items) if pose_item() else -1)
