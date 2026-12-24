"""The clubhouse billiard table shared through the room (#2682): src/billiards.js onNet / netSend in Blueprint.

The room owns the game (cloudflare/players.js poolMsg, src/billiardsync.js). The launcher (unreal/Launcher/SharedRoom.cs)
writes its last table message into the peers table's `Shared` rows:
  pool stamp k by dx dz w q mode turn g0 g1 over winner remaining active spots message seat0 seat1
  poolno stamp why
and takes `shared\\tpool\\tk\\tq[\\tdx\\tdz\\tw]` requests from the game's packets (BPC_LundenNetwork.WritePacket).
BP_LundenBilliards reads them every frame (ReadRoom; only a new stamp counts). A `T` is adopted; an `S` whose end table is
the next one (q = Seq + 1) is played with the same fixed-step physics and its end snapshot adopted when the balls rest
(PlayStroke, FinishNow: Drift says by how many mm the local run missed it); anything else is adopted at once. While a
table has come (Shared), E strikes, the mode and the rack buttons ask the room instead of playing locally (SendPool).
Without the launcher or the room the table stays local, as on the web.
"""

import player_parts as pp
import build_network as net
from build_network_peers import local_value, split, string_eq, STRINGS
import billiard_physics as physics
import billiard_rules as rules

S, A = "KismetStringLibrary:", "KismetArrayLibrary:"
NET = pp.class_path(net.COMPONENT)
FIELDS = 20
VARIABLES = {"Shared": pp.BOOL, "Seq": pp.INT, "OwnId": pp.STRING, "Seats": STRINGS, "PoolStamp": pp.STRING, "NoStamp": pp.STRING,
             "LastPacket": pp.STRING, "SawTable": pp.BOOL, "HasPending": pp.BOOL, "PendingRow": STRINGS, "WaitT": pp.REAL,
             "Drift": pp.REAL, "Played": pp.INT, "Adopted": pp.INT, "SentPool": STRINGS, "LastBy": pp.STRING}
DEFAULTS = {"Seats": ["", ""], "Drift": -1.0}


def _int(g, value):
    return g.pure(S + "Conv_StringToInt", InString=value)


def _real(g, value):
    return g.pure(S + "Conv_StringToDouble", InString=value)


def _bit(g, bits, index):
    return string_eq(g, g.pure(S + "GetSubstring", SourceString=bits, StartIndex=index, Length=1), "1")


def _transport(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    return pp.cast_component(g, found, net.COMPONENT)


def _online(g, transport):
    return g.op("BooleanAND", A=g.op("Not_PreBool", A=net.empty(g, g.get("SessionPath", NET, transport))),
                B=g.op("Not_PreBool", A=g.get("Away", NET, transport)))


def adopt_graph(bp):
    """billiardsync.js restoreTable + billiards.js adopt: the room's snapshot becomes the table, balls at rest."""
    g, p = pp.function(bp, "Adopt", [("Row", STRINGS)])
    r = p["Row"]
    g.set("Seq", _int(g, g.item(r, 7)))
    g.set("Mode", _int(g, g.item(r, 8)))
    g.set("Turn", _int(g, g.item(r, 9)))
    physics.array_set(g, "Groups", 0, _int(g, g.item(r, 10)))
    physics.array_set(g, "Groups", 1, _int(g, g.item(r, 11)))
    g.set("Over", string_eq(g, g.item(r, 12), "1"))
    g.set("Winner", _int(g, g.item(r, 13)))
    spots = local_value(g, "Spots", STRINGS, split(g, g.item(r, 16), ","))
    i, done = g.count(0, physics.BALLS - 1)
    physics.array_set(g, "Active", i, _bit(g, g.item(r, 15), i))
    physics.array_set(g, "Remaining", i, _bit(g, g.item(r, 14), i))
    x = g.op("Divide_DoubleDouble", A=_real(g, g.item(spots, g.op("Multiply_IntInt", A=i, B=2))), B=1000)
    z = g.op("Divide_DoubleDouble", A=_real(g, g.item(spots, g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=i, B=2), B=1))), B=1000)
    physics.array_set(g, "Positions", i, physics.vec(g, x, z))
    physics.array_set(g, "Velocities", i, physics.ZERO)
    h = g.fork(done, 400)
    h.set("Message", net.replace(h, h.item(r, 17), [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")]))
    h.set("InShot", False)
    h.set("StrokeT", 0)
    h.set("HasPending", False)
    h.set("FirstHit", -1)
    h.run(A + "Array_Clear", TargetArray=h.get("Pocketed"))
    h.set("Adopted", h.op("Add_IntInt", A=h.get("Adopted"), B=1))
    h.set("Dirty", True)


def finish_graph(bp, base):
    """billiards.js finishNow: a stroke still being played gives way to its end snapshot (Drift: mm missed, -1 rolling)."""
    g, _ = pp.function(bp, "FinishNow")
    g.branch(g.get("HasPending"))
    g.set("Drift", 0)
    spots = local_value(g, "Spots", STRINGS, split(g, g.item(g.get("PendingRow"), 16), ","))
    i, done = g.count(0, physics.BALLS - 1)
    g.branch(g.item(g.get("Active"), i))
    x = _real(g, g.item(spots, g.op("Multiply_IntInt", A=i, B=2)))
    z = _real(g, g.item(spots, g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=i, B=2), B=1)))
    miss = g.op("VSize", A=physics.sub(g, physics.mul(g, g.item(g.get("Positions"), i), 1000), physics.vec(g, x, z)))
    g.set("Drift", g.op("FMax", A=g.get("Drift"), B=miss))
    h = g.fork(done, 400)
    h.set("Drift", h.op("SelectFloat", A=-1, B=h.get("Drift"), bPickA=h.pure(base + "IsMoving", result="Moving")))
    h.run(base + "Adopt", Row=h.get("PendingRow"))
    h.run(base + "Notice", Text=h.get("Message"))  # billiards.js finishNow -> onEvent


def play_graph(bp, base, c):
    """billiards.js playStroke: the room's stroke animated locally with the same fixed step."""
    g, p = pp.function(bp, "PlayStroke", [("Row", STRINGS)])
    r = p["Row"]
    g.set("Charging", False)  # (CancelCharge)
    g.set("ChargeOff", 0)
    direction = local_value(g, "Direction", pp.VEC, physics.vec(g, _real(g, g.item(r, 4)), _real(g, g.item(r, 5))))
    power = local_value(g, "Power", pp.REAL, _real(g, g.item(r, 6)))
    g.run(A + "Array_Clear", TargetArray=g.get("Pocketed"))  # rules.beginShot
    g.set("StrokeOrigin", g.item(g.get("Positions"), 0))
    shot = g.pure(base + "PhysicsShoot", result="Shot", Direction=direction, Power=power)
    refused = g.branch(shot)
    g.set("InShot", True)
    g.set("Acc", 0)
    g.set("StrokePull", physics.f(g, "Multiply", A=power, B=c["chargePull"]))
    g.set("StrokeDir", direction)
    g.set("StrokeT", c["strokeSeconds"])
    g.set("LastPower", power)
    g.set("PendingRow", r)
    g.set("HasPending", True)
    g.set("Seq", _int(g, g.item(r, 7)))
    g.set("LastBy", g.item(r, 3))
    g.set("Played", g.op("Add_IntInt", A=g.get("Played"), B=1))
    g.set("Dirty", True)
    g.fork(refused, g.y + 400).run(base + "Adopt", Row=r)


def receive_graph(bp, base):
    """billiards.js onNet for a table ('T') or a stroke ('S')."""
    g, p = pp.function(bp, "Receive", [("Row", STRINGS)])
    r = p["Row"]
    g.set("WaitT", 0)
    g.set("BlockReason", "")  # (a refusal is about the table before this one)
    g.run(A + "Array_Clear", TargetArray=g.get("Seats"))
    g.run(A + "Array_Add", TargetArray=g.get("Seats"), NewItem=g.item(r, 18))
    g.run(A + "Array_Add", TargetArray=g.get("Seats"), NewItem=g.item(r, 19))
    g.set("Dirty", True)
    g.run(base + "FinishNow")
    next_one = g.op("EqualEqual_IntInt", A=_int(g, g.item(r, 7)), B=g.op("Add_IntInt", A=g.get("Seq"), B=1))
    still = g.op("Not_PreBool", A=g.op("BooleanOR", A=g.pure(base + "IsMoving", result="Moving"), B=g.get("InShot")))
    play = g.op("BooleanAND", A=g.op("BooleanAND", A=string_eq(g, g.item(r, 2), "S"), B=g.get("Shared")),
                B=g.op("BooleanAND", A=next_one, B=still))
    adopt = g.branch(play)
    g.run(base + "PlayStroke", Row=r)
    a = g.fork(adopt, g.y + 400)
    first = local_value(a, "First", pp.BOOL, a.op("EqualEqual_IntInt", A=a.get("Seq"), B=0))
    a.run(base + "Adopt", Row=r)
    a.set("Shared", True)
    # #3002: a table that comes later (a new rack, a mode, a reconnect) shows its message on the badge, as billiards.js onNet's
    # onEvent for a 'T' that is not the first
    a.branch(a.op("BooleanAND", A=string_eq(a, a.item(r, 2), "T"), B=a.op("Not_PreBool", A=first)))
    a.run(base + "Notice", Text=a.get("Message"))


def send_graph(bp):
    """billiards.js netSend: shared\\tpool\\tk\\tq[\\tdx\\tdz\\tw] for the launcher (direction to 4 decimals, power to 2)."""
    g, p = pp.function(bp, "SendPool", [("Kind", pp.STRING), ("Direction", pp.VEC), ("Power", pp.REAL)], [("Sent", pp.BOOL)])
    transport = _transport(g)
    g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=transport)), g.y + 300).ret(Sent=False)
    g.fork(g.branch(g.op("BooleanAND", A=_online(g, transport), B=g.get("Shared"))), g.y + 500).ret(Sent=False)
    x, z = physics.xy(g, p["Direction"])

    def rounded(value, scale):
        return g.pure(S + "Conv_DoubleToString", InDouble=g.op("Divide_DoubleDouble", A=g.op(
            "Conv_Int64ToDouble", InInt=g.op("Round64", A=g.op("Multiply_DoubleDouble", A=value, B=scale))), B=scale))
    head = net.join(g, ["shared", "pool", p["Kind"], g.pure(S + "Conv_IntToString", InInt=g.get("Seq"))], "\t")
    stroke = net.join(g, [head, rounded(x, 1e4), rounded(z, 1e4), rounded(p["Power"], 100)], "\t")
    command = local_value(g, "Command", pp.STRING, g.op("SelectString", A=stroke, B=head, bPickA=string_eq(g, p["Kind"], "s")))
    written = g.pure(NET + ":WritePacket", transport, result="Written", Packet=command)
    g.fork(g.branch(written), g.y + 700).ret(Sent=False)
    g.set("WaitT", 2)
    g.run(A + "Array_Add", TargetArray=g.get("SentPool"), NewItem=command)
    g.ret(Sent=True)


def read_graph(bp, base, refusals):
    """Every frame: the launcher's `Shared` rows. Offline or without a table row the table is local again."""
    g, _ = pp.function(bp, "ReadRoom")
    transport = _transport(g)
    off = g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=transport)), g.y + 300)
    off.set("Shared", False)
    off = g.fork(g.branch(_online(g, transport)), g.y + 500)
    off.set("Shared", False)
    off.set("LastPacket", "")
    packet = local_value(g, "Packet", pp.STRING, g.pure("KismetStringTableLibrary:GetTableEntrySourceString",
                                                         TableId=g.get("PeerTableId", NET, transport), Key="Shared"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    g.set("LastPacket", packet)
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    header = split(g, g.item(rows, 0), "\t")
    g.set("OwnId", g.op("SelectString", A=g.item(header, 1), B="", bPickA=g.op(
        "Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=header), B=1)))
    g.set("SawTable", False)
    row, _, done = g.loop(rows)
    fields = split(g, row, "\t")
    stamp = g.item(fields, 1)
    other = g.branch(g.pure(S + "StartsWith", SourceString=row, InPrefix="poolno\t"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=stamp, B=g.get("NoStamp")))
    g.set("NoStamp", stamp)
    g.set("WaitT", 0)
    why = g.item(fields, 2)
    text = ""
    for key, value in refusals.items():
        text = g.op("SelectString", A=value, B=text, bPickA=string_eq(g, why, key))
    g.set("BlockReason", text)
    g.set("Dirty", True)
    g.run(base + "Notice", Text=text)  # #3000: the room's refusal as the web's badge (billiards.js onNet -> onEvent)
    t = g.fork(other, g.y + 500)
    t.branch(t.pure(S + "StartsWith", SourceString=row, InPrefix="pool\t"))
    t.set("SawTable", True)
    fresh = t.op("BooleanAND", A=t.op("EqualEqual_IntInt", A=t.pure(A + "Array_Length", TargetArray=fields), B=FIELDS),
                 B=t.pure(S + "NotEqual_StrStr", A=stamp, B=t.get("PoolStamp")))
    t.branch(fresh)
    t.set("PoolStamp", stamp)
    t.run(base + "Receive", Row=local_value(t, "Fields", STRINGS, fields))
    d = g.fork(done, g.y + 800)
    d.branch(d.op("Not_PreBool", A=d.get("SawTable")))
    d.set("Shared", False)


def install(bp, base, contract):
    c = contract["constants"]
    adopt_graph(bp)
    finish_graph(bp, base)
    play_graph(bp, base, c)
    receive_graph(bp, base)
    send_graph(bp)
    read_graph(bp, base, contract["texts"]["no"])


def seat_hint(g):
    """billiards.js drawBoard's last line in a shared game: 'Du är Spelare N' for a seated player (index, or -1)."""
    found = g.pure(A + "Array_Find", TargetArray=g.get("Seats"), ItemToFind=g.get("OwnId"))
    ok = g.op("BooleanAND", A=g.get("Shared"), B=g.op("Not_PreBool", A=net.empty(g, g.get("OwnId"))))
    return g.op("SelectInt", A=found, B=-1, bPickA=ok)


