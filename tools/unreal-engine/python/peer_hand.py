"""#2672: E aimed at another player runs the marked row of their choice menu, in BPC_LundenHand.TryUse.

The web shows another player's choices under the crosshair (src/ghosts.js choices, src/conversation.js rows, src/main.js
runChoice); BPC_LundenSharedRoom keeps that menu (shared_social.py). BP_LundenPeer's Pick box (build_network_peers.py)
blocks only the view ray, so the hand's Look() hit actor is the peer: the room's menu is refreshed for it and its marked
row runs (talk, hug, greet, a conversation line, back). Any other hit goes on to the hand's other uses; a row that cannot
run (its reason shows) still uses the press, as on the web.

menu_keys(ev): the hand's tick asks the room first (ReadMenuKeys); while the menu shows, the number keys, the wheel and
Backspace are the menu's and the inventory's own keys wait."""
import unreal as u

import player_parts as pp

PEER = "/Game/Lunden/Network/BP_LundenPeer"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"


def try_use(g, acted):
    peer, shared = u.load_class(None, pp.class_path(PEER)), u.load_class(None, pp.class_path(SHARED))
    if not peer or not shared:
        raise RuntimeError("Build the remote players and the shared room (build_network_peers.py, build_network_shared.py) before the hand")
    hit = g.get("HitActor")
    is_peer = g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=hit), ParentClass=peer.get_path_name())
    other = g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=hit), B=is_peer))
    typed = g.cast(hit, ["CastToActor"], u.Actor.static_class(), peer)  # (the menu is the room's: the peer only routes E)
    room = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                       ComponentClass=pp.class_path(SHARED)), SHARED)
    g.run(pp.class_path(SHARED) + ":RefreshPlayerMenu", room)
    g.run(pp.class_path(SHARED) + ":RunChoice", room, Index=g.get("MenuSel", pp.class_path(SHARED), room))
    acted(g)
    return g.fork(other, g.y + 300)


def menu_keys(ev):
    """In the hand's tick before the inventory keys; returns the chain that goes on when the menu did not take them."""
    found = ev.pure("Actor:GetComponentByClass", target=ev.pure("ActorComponent:GetOwner"), ComponentClass=pp.class_path(SHARED))
    no_room = ev.branch(ev.pure("KismetSystemLibrary:IsValid", Object=found))
    room = pp.cast_component(ev, found, SHARED)
    taken = ev.node_of(pp.class_path(SHARED) + ":ReadMenuKeys", room)
    ev.branch(ev.op("Not_PreBool", A=pp.out(taken, "Taken")))
    join = ev.named("Utilities|FlowControl|Sequence")
    ev.step(join, exec_out=None)
    pp.link(no_room, pp.inp(join, "execute"))
    return ev.fork(pp.out(join, "then_0"), ev.y)
