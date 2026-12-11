"""#2672: E aimed at another player greets them, in BPC_LundenHand.TryUse.

The web lists "hälsa på <name>" first among another player's choices (src/ghosts.js choices, main.js greetPlayer);
Unreal has no choice menu for players yet, so E on a player's figure greets directly. BP_LundenPeer's Pick box
(build_network_peers.py) blocks only the view ray, so the hand's Look() hit actor is the peer: the player's
BPC_LundenSharedRoom.SendGreet(the peer's id) sends the greeting (shared_greet.py). Any other hit goes on to the hand's
other uses; a greeting that cannot go out yet (too soon, not in a room) still uses the press, as on the web."""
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
    typed = g.cast(hit, ["CastToActor"], u.Actor.static_class(), peer)
    room = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                       ComponentClass=pp.class_path(SHARED)), SHARED)
    g.run(pp.class_path(SHARED) + ":SendGreet", room, Id=g.get("PeerId", pp.class_path(PEER), typed))
    acted(g)
    return g.fork(other, g.y + 300)
