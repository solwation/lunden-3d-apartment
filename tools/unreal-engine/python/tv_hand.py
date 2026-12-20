"""#2687: a click / the pad's RT with the TV remote in the hand belongs to the remote (src/remote.js onUse), not to the
ordinary use that would put it down.

build_hand.py's TryFlashlightClick answers Used for the held remote, found by its carry tag; the home TVs
(build_lounge_tv.py, BP_LundenLoungeTV) read the click themselves and act on the TV the remote points at.
#3220: the remote aimed at a TV shows no put-down ghost (src/main.js remoteAim: focused and the place target are cleared).
RemoteOnTv() asks every BP_LundenLoungeTV's Aimed(Reach, Remote=true) (remote.findTv: the remote's reach), and
hand_place.py's PoseGhost hides the ghost while it is true; a change to Aimed's signature needs build_hand.py again.
Present only when build_lounge_tv.py has built the controller.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Generated/LoungeTV/BP_LundenLoungeTV"
PREFIX = "furn_remote_"
FUNCTIONS = ("RemoteOnTv",)
CONTRACT = Path(__file__).resolve().parents[1] / "tv-contract.json"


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


def build(bp, items):
    """RemoteOnTv() -> Veto: the held thing is the TV remote and a home TV is under the crosshair within its reach."""
    reach = float(json.loads(CONTRACT.read_text(encoding="utf-8"))["remote"]["reachCm"])
    cls = u.load_class(None, pp.class_path(CONTROL))
    g, _ = pp.function(bp, "RemoteOnTv", [], [("Veto", pp.BOOL)])
    no = [g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HeldActor")))]
    no.append(g.branch(g.pure("Actor:ActorHasTag", target=g.get("HeldActor"), Tag=remote_tag(items))))
    found = g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=pp.class_path(CONTROL))
    tv, _, done = g.loop(found)
    typed = g.cast(tv, ["CastToActor"], u.Actor.static_class(), cls)
    aimed = g.run(pp.class_path(CONTROL) + ":Aimed", target=typed, Reach=reach, Remote=True)
    g.branch(pp.out(aimed, "Hit"))
    g.ret(Veto=True)
    for i, pin in enumerate(no + [done]):
        g.fork(pin, g.y + 300 * (i + 1)).ret(Veto=False)
