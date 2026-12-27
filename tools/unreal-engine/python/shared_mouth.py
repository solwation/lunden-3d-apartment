"""#3224: the mouth's sound events (#2160, src/audio.js mouth -> src/main.js sfx.onMouth -> src/ghosts.js sound / 'snd',
cloudflare/players.js { t: 'snd', k }) on BPC_LundenSharedRoom, built by build_network_shared.py:

- SendMouth(Kind) -> Sent: our own sip / bite ("sip" or "bite"): at most one every SOUNDS.every s (src/ghosts.js sound) it goes
  out as "shared\\tsnd\\t<kind>" (unreal/Launcher/SharedRoom.cs, which keeps the same pace); the room passes it on to the
  players within PLAYERS.soundRange. The game's drinks and food call it through `send(g, kind)` at the sip or the bite.
- ReadMouth(Fields): the launcher's row "snd", sender, kind: the sender's figure raises its right hand to the mouth and tips
  its head back (BPC_LundenNetworkPeers.MouthPeer -> BPC_LundenLook.StartMouth, src/ghosts.js startMouth). The web plays no
  sound for another player's sip or bite, so neither does Unreal.
- #3045: the bicycle bell (#1302) is the same sound event, kind "bell": the game sends it with `send(g, "bell")`
  (peer_bell.py, yard_bicycle_ride.py RingBell) and ReadMouth rings it at the sender's head
  (BPC_LundenNetworkPeers.BellPeer, src/main.js ghosts.onPlayerSound) instead of moving the arm.
Values: tools/unreal-engine/avatar-social.json `mouth`.
"""
import unreal as u

import player_parts as pp
import build_network as net
from build_network_peers import local_value, S, A, STRINGS

SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"  # build_network_shared.py SHARED
FUNCTIONS = ("SendMouth", "ReadMouth")
VARIABLES = {"MouthEvery": pp.REAL, "MouthLast": pp.REAL, "MouthsSent": pp.INT, "MouthsSeen": pp.INT, "LastMouth": pp.STRING}
KINDS = ("sip", "bite")  # BPC_LundenLook.StartMouth's 0 and 1
BELL = "bell"  # #3045


def defaults(social):
    return {"MouthEvery": float(social["mouth"]["every"]), "MouthLast": -1.0e6}


def send(g, kind):
    """In graph `g`'s chain: the player's own sip / bite to the room (the pawn's BPC_LundenSharedRoom.SendMouth); the chain
    goes on whether it was sent or not (a game without the room component skips it)."""
    if kind not in KINDS + (BELL,):
        raise ValueError(kind)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out=None)
    side = g.fork(pp.out(seq, "then_0"), g.y + 300)
    g.exec = pp.out(seq, "then_1")
    pawn = side.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    side.branch(side.pure("KismetSystemLibrary:IsValid", Object=pawn))
    found = side.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(SHARED))
    side.branch(side.pure("KismetSystemLibrary:IsValid", Object=found))
    room = pp.cast_component(side, found, SHARED)
    side.pure(pp.class_path(SHARED) + ":SendMouth", room, result="Sent", Kind=kind)
    return g


def build(bp, me, social):
    # SendMouth(Kind) -> Sent
    g, p = pp.function(bp, "SendMouth", [("Kind", pp.STRING)], [("Sent", pp.BOOL)])
    known = g.op("BooleanOR", A=g.op("BooleanOR", A=g.pure(S + "EqualEqual_StrStr", A=p["Kind"], B=KINDS[0]),
                                    B=g.pure(S + "EqualEqual_StrStr", A=p["Kind"], B=KINDS[1])),
                 B=g.pure(S + "EqualEqual_StrStr", A=p["Kind"], B=BELL))
    bad = g.branch(known)
    g.fork(bad, g.y + 300).ret(Sent=False)
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    soon = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("MouthLast")), B=g.get("MouthEvery")))
    g.fork(soon, g.y + 500).ret(Sent=False)
    g.set("MouthLast", g.pure("GameplayStatics:GetRealTimeSeconds"))
    g.set("LastMouth", p["Kind"])
    g.set("MouthsSent", g.op("Add_IntInt", A=g.get("MouthsSent"), B=1))
    g.ret(Sent=g.pure(me + "SendShared", result="Sent", Command=net.join(g, ["shared", "snd", p["Kind"]], "\t")))

    # ReadMouth(Fields): seq, "snd", sender, kind (unreal/Launcher/SharedRoom.cs)
    g, p = pp.function(bp, "ReadMouth", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=4))
    # #3045: another player's bicycle bell, at its head
    ring = g.fork(g.branch(g.op("Not_PreBool", A=g.pure(S + "EqualEqual_StrStr", A=g.item(f, 3), B=BELL))), g.y + 400)
    ring.run(pp.class_path(net.PEERS) + ":BellPeer", net.component(ring, ring.pure("ActorComponent:GetOwner"), net.PEERS), Id=ring.item(f, 2))
    bite = local_value(g, "Bite", pp.BOOL, g.pure(S + "EqualEqual_StrStr", A=g.item(f, 3), B=KINDS[1]))
    g.branch(g.op("BooleanOR", A=bite, B=g.pure(S + "EqualEqual_StrStr", A=g.item(f, 3), B=KINDS[0])))
    g.set("MouthsSeen", g.op("Add_IntInt", A=g.get("MouthsSeen"), B=1))
    peers = net.component(g, g.pure("ActorComponent:GetOwner"), net.PEERS)
    g.run(pp.class_path(net.PEERS) + ":MouthPeer", peers, Id=g.item(f, 2), Kind=g.op("SelectInt", A=1, B=0, bPickA=bite))
