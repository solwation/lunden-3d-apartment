"""#2684: the campus football in a room (cloudflare/football.js RoomFootball, src/football.js), installed into
BPC_LundenFootball by build_football.py.

The room owns the match. In a room the game still plays every ball on its own physics (football_roll.py), but only as a
prediction: E, the kick and the pass are also told to the room (`shared ft take|drop b`, `shared ft kick b dx dz w loft`,
the direction in the web's x/z), goals are never counted here (Crossing leaves the score to the room), and the room's state
replaces the prediction whenever it changes. The launcher (unreal/Launcher/SharedFootball.cs) keeps one row in its Shared
table:
  football key ageMs score0 score1 + 2 x (u v du dv h climb owner resetIn)
(cm in the pitch's frame; owner 0 free / 1 ours / 2 another player's, whose feet the row then follows). SyncShared reads
it every frame from BPC_LundenSharedRoom's last packet: a new key loads the room's state, takes the score, gives us the
balls the room says we hold, and plays the state's age forward on the fixed ticks; a ball another player holds follows
their feet. After a predicted goal, out or stop the game asks the room (`shared ft q b`, src/football.js confirmAt): the
room moves only when a message arrives. Out of a room the pitch plays locally again, from where it is.
"""

import unreal as u

import player_parts as pp
from football_roll import ME, block, f, flat, put, le

ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
STRINGS = pp.array(pp.STRING)
FUNCTIONS = ("Tell", "ReadFootball", "SyncShared")
ROW = 5 + 2 * 8


def variables():
    return {"Room": pp.BP.get_object_reference_type(u.load_class(None, RC)), "SharedKey": pp.STRING}


def cat(g, *parts):
    out = parts[0]
    for part in parts[1:]:
        out = g.pure(S + "Concat_StrStr", A=out, B=part)
    return out


def num(g, text):
    return g.pure(S + "Conv_StringToDouble", InString=text)


def eq(g, a, b):
    return g.pure(S + "EqualEqual_StrStr", A=a, B=b)


def install(bp):
    # Tell(Command): a command for the room, only in a room
    g, p = pp.function(bp, "Tell", [("Command", pp.STRING)])
    g.branch(g.get("Shared"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.run(RC + ":SendShared", g.get("Room"), Command=p["Command"])

    # ReadFootball(Row): one `football` row
    g, p = pp.function(bp, "ReadFootball", [("Row", STRINGS)])
    row = p["Row"]
    g.set("Shared", True)
    for i in range(2):
        at = 5 + 8 * i
        owner = g.item(row, at + 6)
        put(g, "Held", i, eq(g, owner, "2"))
        after = block(g, g.y + 300)  # a ball another player holds is at their feet, in every row
        g.branch(eq(g, owner, "2"))
        put(g, "Spots", i, flat(g, num(g, g.item(row, at)), num(g, g.item(row, at + 1))))
        put(g, "Velocities", i, "0,0,0")
        put(g, "Heights", i, 0)
        put(g, "Climbs", i, 0)
        g = after
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(row, 1), B=g.get("SharedKey")))
    g.set("SharedKey", g.item(row, 1))
    for i in range(2):
        at = 5 + 8 * i
        owner = g.item(row, at + 6)
        put(g, "Spots", i, flat(g, num(g, g.item(row, at)), num(g, g.item(row, at + 1))))
        put(g, "Velocities", i, flat(g, num(g, g.item(row, at + 2)), num(g, g.item(row, at + 3))))
        put(g, "Heights", i, num(g, g.item(row, at + 4)))
        put(g, "Climbs", i, num(g, g.item(row, at + 5)))
        reset = num(g, g.item(row, at + 7))
        put(g, "ResetAts", i, g.op("SelectFloat", A=g.op("Add_DoubleDouble", A=g.get("Clock"), B=reset), B=0,
                                     bPickA=g.op("Greater_DoubleDouble", A=reset, B=0)))
        put(g, "HeaderAts", i, 0)
        mine = eq(g, owner, "1")
        after = block(g, g.y + 300)
        theirs = g.branch(mine)
        g.set("Dribble", i)
        g.set("Current", i)
        lost = g.fork(theirs, g.y + 150)
        lost.branch(lost.op("EqualEqual_IntInt", A=lost.get("Dribble"), B=i))
        lost.set("Dribble", -1)
        g = after
    g.set("First", g.pure(S + "Conv_StringToInt", InString=g.item(row, 3)))
    g.set("Second", g.pure(S + "Conv_StringToInt", InString=g.item(row, 4)))
    g.set("AskAt", 0)
    # the state's age, played forward on the fixed ticks (src/football.js: auth.at + now - receivedAt)
    g.run(ME + "RunTicks", Count=g.op("FTrunc", A=g.op("Divide_DoubleDouble", A=num(g, g.item(row, 2)), B=10)))

    # SyncShared(): every frame, before the input
    g, _ = pp.function(bp, "SyncShared")
    owner = g.pure("ActorComponent:GetOwner")
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=RC), ROOM))
    joined = g.branch(g.get("Joined", RC, g.get("Room")))
    alone = g.fork(joined, g.y + 1600)  # out of the room: the pitch plays locally again
    alone.branch(alone.get("Shared"))
    alone.set("Shared", False)
    alone.set("SharedKey", "")
    for i in range(2):
        put(alone, "Held", i, False)
    rows = g.pure(S + "ParseIntoArray", SourceString=g.get("Previous", RC, g.get("Room")), Delimiter="\n", CullEmptyStrings=True)
    line, _, done = g.loop(rows)
    fields = g.pure(S + "ParseIntoArray", SourceString=line, Delimiter="\t", CullEmptyStrings=False)
    g.branch(g.op("BooleanAND", A=eq(g, g.item(fields, 0), "football"),
                  B=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=ROW)))
    g.run(ME + "ReadFootball", Row=fields)
    g = g.fork(done, g.y + 600)
    due = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("AskAt"), B=0),
               B=g.op("GreaterEqual_DoubleDouble", A=g.get("Clock"), B=g.get("AskAt")))
    g.branch(due)
    g.set("AskAt", 0)
    g.run(ME + "Tell", Command=cat(g, "shared\tft\tq\t", g.pure(S + "Conv_IntToString", InInt=g.get("Current"))))
