"""#2672: greeting another player through the room (src/ghosts.js greet / onGreet, cloudflare/players.js { t: 'g' }).

BPC_LundenSharedRoom gets:
- SendGreet(Id) -> Sent: E aimed at another player's figure (peer_hand.py). At most one every GHOSTS.greetEvery s and only
  to a player in the room (src/ghosts.js greet); a random phrase of GHOSTS.hello goes out as its index ("shared\\tg\\t<id>\\t<k>",
  unreal/Launcher/SharedRoom.cs) and our own line shows in the chat, as the web shows it in our speech bubble.
- GreetLine(Index, To) -> Line: the phrase with {n} the greeted player's name (ours when it is us, src/main.js onGreet).
- ReadGreet(Fields): the launcher's row "g", sender, to, phrase: the sender's figure waves and says the line (chat and
  mouth), as src/ghosts.js does for { t: 'g' } (wave, onGreet's bubble).
The phrases and the pause come from tools/unreal-engine/avatar-social.json.
"""
import unreal as u

import player_parts as pp
import build_network as net
from build_network_peers import local_value, split, S, A, STRINGS
from build_stats import count_function  # #2997: the first greeting's count

FUNCTIONS = ("OwnName", "GreetLine", "CountGreet", "SendGreet", "ReadGreet")
VARIABLES = {"GreetLines": STRINGS, "GreetEvery": pp.REAL, "LastGreet": pp.REAL, "GreetedNames": STRINGS}


def defaults(social):
    return {"GreetLines": list(social["greet"]["hello"]), "GreetEvery": float(social["greet"]["every"]), "LastGreet": -1.0e6}


def _decoded(g, data):
    return net.replace(g, data, [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")])


def _peers(g):
    return net.component(g, g.pure("ActorComponent:GetOwner"), net.PEERS)


def build(bp, me):
    # OwnName() -> Name: the name in our presence frame (BPC_LundenNetwork.LocalFrame row 1), else the web's "Anonym"
    g, _ = pp.function(bp, "OwnName", outputs=[("Name", pp.STRING)])
    transport = net.component(g, g.pure("ActorComponent:GetOwner"), net.COMPONENT)
    frame = pp.out(g.node_of(pp.class_path(net.COMPONENT) + ":LocalFrame", transport), "Packet")
    rows = split(g, frame, "\n")
    name = _decoded(g, g.item(rows, 1))
    has = g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=rows), B=1)
    usable = g.op("BooleanAND", A=has, B=g.op("Not_PreBool", A=net.empty(g, name)))
    g.ret(Name=g.op("SelectString", A=name, B="Anonym", bPickA=usable))

    # GreetLine(Index, To) -> Line: GHOSTS.hello[Index] with {n} = the greeted player's name, ours when it is not a peer
    g, p = pp.function(bp, "GreetLine", [("Index", pp.INT), ("To", pp.STRING)], [("Line", pp.STRING)])
    named = g.node_of(pp.class_path(net.PEERS) + ":PeerName", _peers(g), Id=p["To"])
    own = g.pure(me + "OwnName", result="Name")
    who = g.op("SelectString", A=pp.out(named, "Name"), B=own, bPickA=pp.out(named, "Found"))
    phrase = g.item(g.get("GreetLines"), p["Index"])
    g.ret(Line=g.pure(S + "Replace", SourceString=phrase, From="{n}", To=who, SearchCase="CaseSensitive"))

    count_function(bp, "CountGreet")

    # SendGreet(Id) -> Sent
    g, p = pp.function(bp, "SendGreet", [("Id", pp.STRING)], [("Sent", pp.BOOL)])
    now = g.pure("GameplayStatics:GetTimeSeconds")
    soon = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("LastGreet")), B=g.get("GreetEvery")))
    g.fork(soon, g.y + 300).ret(Sent=False)
    known = g.node_of(pp.class_path(net.PEERS) + ":PeerName", _peers(g), Id=p["Id"])
    absent = g.branch(pp.out(known, "Found"))
    g.fork(absent, g.y + 500).ret(Sent=False)
    last = g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("GreetLines")), B=1)
    # (a pure random node would draw again for each reader: one draw, kept in a local)
    k = local_value(g, "Phrase", pp.INT, g.op("RandomIntegerInRange", Min=0, Max=last))
    index = g.pure(S + "Conv_IntToString", InInt=k)
    sent = g.node_of(me + "SendShared", Command=net.join(g, ["shared", "g", p["Id"], index], "\t"))
    failed = g.branch(pp.out(sent, "Sent"))
    g.fork(failed, g.y + 700).ret(Sent=False)
    g.set("LastGreet", g.pure("GameplayStatics:GetTimeSeconds"))
    line = g.node_of(me + "GreetLine", Index=k, To=p["Id"])
    own = g.pure(me + "OwnName", result="Name")
    g.run(A + "Array_Add", TargetArray=g.get("ChatLines"), NewItem=net.join(g, [own, ": ", pp.out(line, "Line")]))
    # #2997: src/main.js greetPlayer: the first greeting of each player (by name) in a session counts `greets` once
    # (bump('greets', 1, 'player:<name>'), SCORE.first.greets; the Windows game keeps the count, it has no score yet)
    name = local_value(g, "Greeted", pp.STRING, pp.out(known, "Name"))
    again = g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("GreetedNames"), ItemToFind=name)))
    g.fork(again, g.y + 900).ret(Sent=True)
    g.run(A + "Array_Add", TargetArray=g.get("GreetedNames"), NewItem=name)
    g.run(me + "CountGreet", Key="greets", Amount=1)
    g.ret(Sent=True)

    # ReadGreet(Fields): seq, "g", sender, to, phrase (unreal/Launcher/SharedRoom.cs); only the plain greetings (the
    # embraces' reserved phrases lie beyond GHOSTS.hello and are not shown yet)
    g, p = pp.function(bp, "ReadGreet", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=5))
    k = g.pure(S + "Conv_StringToInt", InString=g.item(f, 4))
    inside = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=k, B=0),
                  B=g.op("Less_IntInt", A=k, B=g.pure(A + "Array_Length", TargetArray=g.get("GreetLines"))))
    g.branch(g.op("BooleanAND", A=inside, B=g.pure(S + "IsNumeric", SourceString=g.item(f, 4))))
    sender = g.item(f, 2)
    line = pp.out(g.node_of(me + "GreetLine", Index=k, To=g.item(f, 3)), "Line")
    named = g.node_of(pp.class_path(net.PEERS) + ":PeerName", _peers(g), Id=sender)
    who = g.op("SelectString", A=pp.out(named, "Name"), B="Anonym", bPickA=pp.out(named, "Found"))
    g.run(A + "Array_Add", TargetArray=g.get("ChatLines"), NewItem=net.join(g, [who, ": ", line]))
    peers = _peers(g)
    g.run(pp.class_path(net.PEERS) + ":WavePeer", peers, Id=sender)
    g.run(pp.class_path(net.PEERS) + ":TalkPeer", peers, Id=sender, Text=line)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("ChatLines")), B=30))
    g.run(A + "Array_Remove", TargetArray=g.get("ChatLines"), IndexToRemove=0)
