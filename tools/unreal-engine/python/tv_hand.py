"""#2687: a click / the pad's RT with the TV remote in the hand belongs to the remote (src/remote.js onUse), not to the
ordinary use that would put it down.

build_hand.py's TryFlashlightClick answers Used for the held remote, found by its carry tag; the home TVs
(build_lounge_tv.py, BP_LundenLoungeTV) read the click themselves and act on the TV the remote points at. The hand never
calls the TV Blueprint, so neither needs the other rebuilt. Present only when build_lounge_tv.py has built the controller.
"""
import player_parts as pp

CONTROL = "/Game/Lunden/Generated/LoungeTV/BP_LundenLoungeTV"
PREFIX = "furn_remote_"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def remote_tag(items):
    found = [item["id"] for item in items if item["id"].startswith(PREFIX)]
    if len(found) != 1:
        raise RuntimeError(f"Expected one TV remote among the carry items, found {found}")
    return found[0]


def click(n, items):
    """Chain on `n` (a Graph in TryFlashlightClick): the held remote returns Used; otherwise `n` continues (returned)."""
    held = n.get("HeldActor")
    empty = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=held))
    other = n.branch(n.pure("Actor:ActorHasTag", target=n.get("HeldActor"), Tag=remote_tag(items)))
    n.ret(Used=True)
    rest = n.fork(other, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(empty, pp.inp(onward, "execute"))
    return rest
