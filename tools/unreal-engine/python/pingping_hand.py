"""#3097: a left click with Pingping in the hand and nothing in focus hugs him (src/main.js click(): `held.use()`), in BPC_LundenHand.

The hand only counts such a click in IdleClicks; BPC_LundenPingping (build_pingping.py, built after the hand) sees the count change and
hugs. Where he could be put down, or something else takes the click, it does that instead, as on the web.
"""
import player_parts as pp
import hand_motion

VARIABLES = {"IdleClicks": pp.INT}


def click(n, acted):
    """Chain on `n`, TryUse's end where the held thing has no place: the click is counted and used; otherwise `n` continues."""
    tag = n.item(n.get("ItemTags"), n.op("Max", A=n.get("Held"), B=0))
    clicked = n.pure("PlayerController:WasInputKeyJustPressed", target=n.pure("GameplayStatics:GetPlayerController", PlayerIndex=0), Key="LeftMouseButton")
    other = n.branch(n.op("BooleanAND", A=clicked, B=n.op("EqualEqual_NameName", A=tag, B=hand_motion.PINGPING_ID)))
    n.set("IdleClicks", n.op("Add_IntInt", A=n.get("IdleClicks"), B=1))
    acted(n)
    return n.fork(other, n.y + 250)
