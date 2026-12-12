"""#2698: our rod and float on the presence wire (src/fishing.js `wire` and heldcategory.js 'rod').

Every tick the station tells the pawn's network component (BPC_LundenNetwork.FishingWire, the presence frame's fourteenth
row; unreal/Launcher/PlayerRoom.cs PeerFloat) what the web shares about our fishing:
  ""              the rod is not in the hand (it lies about) or a catch is
  "r"             the rod in the hand, nothing on the water (also while the float flies: the web's `fb` starts at `wait`)
  "r,x,y,z,bite"  the float on the water (WaterPoint, cm; the bob stays local, as the web's `at` without the bob), bite 0 / 1
The launcher sends a changed row at once (PresenceFrame.ChangedFrom) within the 6 states a second.
- ShareFloat(), from TickFishing; EndPlay clears the row.
"""

import player_parts as pp
from river_fishing_drop import NET, concat, number, transport
from river_fishing_input import ME, pawn
from river_fishing_play import BITE, FLIGHT, ROD, WAIT, at

METHODS = ("FishingWireText", "ShareFloat")


def wire_text(bp):
    g, _ = pp.function(bp, "FishingWireText", [], [("Wire", pp.STRING)])
    rod = g.fork(g.branch(g.op("BooleanOR", A=at(g, WAIT), B=at(g, BITE))), 500)
    point = g.get("WaterPoint")
    axis = lambda name: number(g, g.pure("KismetMathLibrary:BreakVector", result=name, InVec=point))  # noqa: E731
    bite = g.op("SelectString", A="1", B="0", bPickA=at(g, BITE))
    g.ret(Wire=concat(g, "r,", axis("X"), ",", axis("Y"), ",", axis("Z"), ",", bite))
    g = rod
    holding = g.op("InRange_FloatFloat", Value=g.op("Conv_IntToDouble", InInt=g.get("Phase")),
                   Min=ROD, Max=FLIGHT, InclusiveMin=True, InclusiveMax=True)
    g.ret(Wire=g.op("SelectString", A="r", B="", bPickA=holding))


def share_float(bp):
    g, _ = pp.function(bp, "ShareFloat")
    t = transport(g)
    g.set("FishingWire", g.pure(ME + "FishingWireText", result="Wire"),
          owner=NET, target=t)


def build(bp):
    """After SetPhase and before TickFishing, which calls ShareFloat."""
    wire_text(bp)
    share_float(bp)


def side(g):
    """Split the chain (build_lounge_tv.py side): returns a graph for the Sequence's then_0; `g` goes on from then_1."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 400)


def clear(g):
    """EndPlay: nothing of ours on the water any more (while the pawn is still there)."""
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn(g)))
    t = transport(g)
    g.set("FishingWire", "", owner=NET, target=t)
