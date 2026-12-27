"""#3239: Santa's gifts and his E in BPC_LundenHand (src/santagifts.js ChristmasGift, an ordinary Holdable; build_santa.py
BP_LundenSanta).

items(): the gift slots BP_LundenSanta hands out (SLOTS, `santa-gift-<n>`) as carry items, from santa-contract.json's carry row
(export-scene.js carryData for the web's ChristmasGift): held in front of the view with the hand round it, put down with the
left button or E on a surface, taken up again with E, and in one of the five places (not pocketable, as the web's).
TakeThing(Thing, Box, Index) -> Taken: christmasGifts.give's `item.take()`: the given parcel straight into the hand.

try_use(): the hand's shared E (src/main.js use(): the focused thing first). While BP_LundenSanta has a use for E (greet him,
open the parcel in the hand, the clip on the locked TV) it turns on the collision flag of a marker tagged
`lunden:use-claim-e` (as picnic_hand.py's `lunden:use-claim`, but for E only: a left click still puts the parcel down).
Such a marker ends the press here and is counted in ClaimUses / ClaimMarker, which the Blueprint reads to act; it never
reads E itself. Found by tag, not by class: the hand (versioned) holds no reference to the generated Santa Blueprint.
"""
import json
from pathlib import Path

import player_parts as pp
import hand_inventory as inventory

CONTRACT = Path(__file__).resolve().parents[1] / "santa-contract.json"
TAG = "lunden:use-claim-e"
SLOTS = 6            # gifts the game can hand out in one session (*guess*: the web has no limit; each greeting gives one)
ITEM = "santa-gift-"
VARIABLES = {"ClaimUses": pp.INT, "ClaimMarker": inventory.ACTOR}
FUNCTIONS = ("TakeThing",)


def present(m):
    return CONTRACT.is_file() and bool(m["interaction"].get("santa"))


def row():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["carry"]


def items():
    c = row()
    return [{"id": f"{ITEM}{n}", "held": c["held"], "pocketable": c["pocketable"], "grab": {"centre": c["grab"]["centre"], "half": c["grab"]["half"]},
             "icon": c["icon"], "hand": c["hand"], "rest": c["rest"], "name": c["name"]} for n in range(SLOTS)]


def try_use(g, acted):
    """Chain on `g` (TryUse after Look): an E claim marker with its flag on uses the press (not a left click) and is
    counted; otherwise `g` continues."""
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    click = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="LeftMouseButton")
    clicked = g.branch(g.op("Not_PreBool", A=click))
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=TAG)
    marker, _, done = g.loop(pp.out(found, "OutActors"))
    g.branch(g.pure("Actor:GetActorEnableCollision", marker))
    g.set("ClaimUses", g.op("Add_IntInt", A=g.get("ClaimUses"), B=1))
    g.set("ClaimMarker", marker)
    acted(g)
    onward = g.fork(done, g.y + 250)
    node = onward.g.add_branch_node()
    pp.feed(node, "Condition", True)
    onward.step(node)
    pp.link(clicked, pp.inp(node, "execute"))
    return onward


def build(bp, me):
    """TakeThing(Thing, Box, Index) -> Taken: TryTake's taking without the aim (the hand must be able to take it)."""
    g, p = pp.function(bp, "TakeThing", [("Thing", inventory.ACTOR), ("Box", inventory.ACTOR), ("Index", pp.INT)], [("Taken", pp.BOOL)])
    blocked = g.branch(inventory.can_stow(g, me))
    active = g.get("ActiveSlot")
    free = g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("SlotItems"), ItemToFind=-1)
    g.set("TakeSlot", g.op("SelectInt", A=active, B=free, bPickA=g.op("Less_IntInt", A=g.get("Held"), B=0)))
    full = g.branch(g.op("GreaterEqual_IntInt", A=g.get("TakeSlot"), B=0))
    g.run(me + ":HideHeld")
    g.set("ActiveSlot", g.get("TakeSlot"))
    inventory.slot_taken(g, p["Index"], p["Thing"], p["Box"], g.get("TakeSlot"))
    g.run(me + ":ShowActive")
    g.run(me + ":RememberHome", Placed=False, Index=-1, Returned=False)
    g.ret(Taken=True)
    for pin in blocked, full:
        g.fork(pin, g.y + 600).ret(Taken=False)
