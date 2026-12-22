"""#3238: shared-room New Year / glass toasts (src/main.js toastHandler / ghosts.onToast, unreal/Launcher/SharedRoom.cs).

BPC_LundenSharedRoom gets:
- SendToast(Index, Back) -> Sent: sends "shared\\ttoast\\t<Index>\\t<0|1>" at most once every TOAST.every s (2 s) while
  joined (returns False if online and rate-limited or write fails; returns True offline so local toasts still work).
- ReadToast(Fields): handles launcher row `seq\\ttoast\\t<sender>\\t<index>\\t<reply>`: logs to ChatLines, moves the
  sender's mouth (TalkPeer), and publishes ToastSeq/ToastSenderName/ToastLine/ToastWhere/ToastIsReply for BP_LundenNewYear
  to play the clink, show the badge, and auto-reply once when holding a flute (without circular Blueprint dependencies).
"""
import player_parts as pp
import build_network as net
from build_network_peers import local_value, S, A, STRINGS

SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
ANSWER_LINES = ("Skål!", "Skål på dig!")
TOAST_LINES = ("Skål!", "Skål! Gott nytt år!", "Gott nytt år!", "Skål!", "Skål på dig!")
TOAST_EVERY = 2.0
TOAST_OLOF_CM = 600.0
TOAST_BACK = "Skål, {n}!"
OLOF_DELAY = 0.9
OLOF_JOKE_AT = 0.6  # olof-drive.json greeting.jokeAt
FUNCTIONS = ("SendToast", "ReadToast")
VARIABLES = {
    "ToastLines": STRINGS,
    "ToastEvery": pp.REAL,
    "ToastLast": pp.REAL,
    "ToastsSent": pp.INT,
    "ToastsSeen": pp.INT,
    "LastToastOut": pp.STRING,
    "LastToastIn": pp.STRING,
    "ToastSeq": pp.INT,
    "ToastSenderName": pp.STRING,
    "ToastLine": pp.STRING,
    "ToastWhere": pp.VEC,
    "ToastIsReply": pp.BOOL,
}


def defaults():
    return {
        "ToastLines": list(TOAST_LINES),
        "ToastEvery": TOAST_EVERY,
        "ToastLast": -1.0e6,
    }


def _peers(g):
    return net.component(g, g.pure("ActorComponent:GetOwner"), net.PEERS)


def build(bp, me):
    # SendToast(Index, Back) -> Sent
    g, p = pp.function(bp, "SendToast", [("Index", pp.INT), ("Back", pp.BOOL)], [("Sent", pp.BOOL)])
    valid = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["Index"], B=0),
                 B=g.op("Less_IntInt", A=p["Index"], B=len(TOAST_LINES)))
    g.fork(g.branch(valid), g.y + 300).ret(Sent=False)
    # Offline (not joined): allow local toast without sending a room packet (src/main.js: if (ghosts.connected && !ghosts.toast(...)))
    g.fork(g.branch(g.get("Joined")), g.y + 500).ret(Sent=True)
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    soon = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("ToastLast")), B=g.get("ToastEvery")))
    g.fork(soon, g.y + 700).ret(Sent=False)
    idx = local_value(g, "Idx", pp.STRING, g.pure(S + "Conv_IntToString", InInt=p["Index"]))
    flag = local_value(g, "Flag", pp.STRING, g.op("SelectString", A="1", B="0", bPickA=p["Back"]))
    sent = g.node_of(me + "SendShared", Command=net.join(g, ["shared", "toast", idx, flag], "\t"))
    g.fork(g.branch(pp.out(sent, "Sent")), g.y + 900).ret(Sent=False)
    g.set("ToastLast", g.pure("GameplayStatics:GetRealTimeSeconds"))
    g.set("ToastsSent", g.op("Add_IntInt", A=g.get("ToastsSent"), B=1))
    g.set("LastToastOut", net.join(g, [idx, flag], ":"))
    g.ret(Sent=True)

    # ReadToast(Fields): seq, "toast", sender, index, reply (unreal/Launcher/SharedRoom.cs)
    g, p = pp.function(bp, "ReadToast", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=5))
    g.branch(g.pure(S + "IsNumeric", SourceString=g.item(f, 3)))
    k = local_value(g, "ToastK", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.item(f, 3)))
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=k, B=0),
                  B=g.op("Less_IntInt", A=k, B=g.pure(A + "Array_Length", TargetArray=g.get("ToastLines")))))
    reply_str = local_value(g, "ReplyStr", pp.STRING, g.item(f, 4))
    is_reply = local_value(g, "IsReply", pp.BOOL, g.pure(S + "EqualEqual_StrStr", A=reply_str, B="1"))
    g.branch(g.op("BooleanOR", A=is_reply, B=g.pure(S + "EqualEqual_StrStr", A=reply_str, B="0")))
    sender = local_value(g, "Sender", pp.STRING, g.item(f, 2))
    peers = _peers(g)
    named = g.node_of(pp.class_path(net.PEERS) + ":PeerName", peers, Id=sender)
    who = local_value(g, "Who", pp.STRING, g.op("SelectString", A=pp.out(named, "Name"), B="Anonym", bPickA=pp.out(named, "Found")))
    feet = g.node_of(pp.class_path(net.PEERS) + ":PeerFeet", peers, Id=sender)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    fallback = g.pure("Actor:K2_GetActorLocation", pawn)
    base_loc = g.op("SelectVector", A=pp.out(feet, "Feet"), B=fallback, bPickA=pp.out(feet, "Found"))
    where = local_value(g, "Where", pp.VEC, g.op("Add_VectorVector", A=base_loc, B=g.op("MakeVector", X=0.0, Y=0.0, Z=160.0)))
    line = local_value(g, "Line", pp.STRING, g.item(g.get("ToastLines"), k))
    g.set("ToastsSeen", g.op("Add_IntInt", A=g.get("ToastsSeen"), B=1))
    g.set("LastToastIn", net.join(g, [sender, g.item(f, 3), reply_str], ":"))
    g.set("ToastSenderName", who)
    g.set("ToastLine", line)
    g.set("ToastWhere", where)
    g.set("ToastIsReply", is_reply)
    g.set("ToastSeq", g.op("Add_IntInt", A=g.get("ToastSeq"), B=1))
    g.run(A + "Array_Add", TargetArray=g.get("ChatLines"), NewItem=net.join(g, [who, ": ", line]))
    g.run(pp.class_path(net.PEERS) + ":TalkPeer", peers, Id=sender, Text=line)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("ChatLines")), B=30))
    g.run(A + "Array_Remove", TargetArray=g.get("ChatLines"), IndexToRemove=0)
