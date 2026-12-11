"""Blueprint port of src/billiardrules.js and src/billiardscore.js (#2679): free play and simplified 8-ball.

Mode 0 free, 1 eight. Groups per player: 0 none, 1 solid (1-7), 2 stripe (9-15); GroupOf(8) is 3. Winner -1 is none.
Remaining[id] holds the object balls not yet pocketed; Pocketed the ids sunk during the current stroke. Messages are
the web's Swedish texts, built from the same pieces.
"""

import player_parts as pp

A = "KismetArrayLibrary:"
S = "KismetStringLibrary:"
GROUP_TEXT = {1: "hela bollar", 2: "halva bollar"}


def join(g, *parts):
    value = parts[0]
    for part in parts[1:]:
        value = g.pure(S + "Concat_StrStr", A=value, B=part)
    return value


def num(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def player(g, index):
    return join(g, "Spelare ", num(g, g.op("Add_IntInt", A=index, B=1)))


def pick(g, a, b, condition):
    return g.op("SelectString", A=a, B=b, bPickA=condition)


def eq(g, a, b):
    return g.op("EqualEqual_IntInt", A=a, B=b)


def group_text(g, group):
    return pick(g, GROUP_TEXT[1], GROUP_TEXT[2], eq(g, group, 1))


def group_graph(bp):
    g, p = pp.function(bp, "GroupOf", [("Id", pp.INT)], [("Group", pp.INT)], pure=True)
    i = p["Id"]
    solid = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=i, B=1), B=g.op("LessEqual_IntInt", A=i, B=7))
    stripe = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=i, B=9), B=g.op("LessEqual_IntInt", A=i, B=15))
    g.ret(Group=g.op("SelectInt", A=1, B=g.op("SelectInt", A=2, B=g.op("SelectInt", A=3, B=0, bPickA=eq(g, i, 8)),
                                                   bPickA=stripe), bPickA=solid))


def left_graph(bp, base):
    g, p = pp.function(bp, "HasLeft", [("Group", pp.INT)], [("Left", pp.BOOL)])
    on, i, done = g.loop(g.get("Remaining"))
    g.branch(g.op("BooleanAND", A=on, B=eq(g, g.pure(base + "GroupOf", result="Group", Id=i), p["Group"])))
    g.ret(Left=True)
    g.fork(done, 400).ret(Left=False)


def reset_graph(bp):
    g, p = pp.function(bp, "RulesReset", [("NewMode", pp.INT)])
    g.set("Mode", g.op("SelectInt", A=1, B=0, bPickA=eq(g, p["NewMode"], 1)))
    g.set("Turn", 0)
    g.set("Groups", g.get("NoGroups"))
    g.set("Over", False)
    g.set("Winner", -1)
    g.set("Remaining", g.get("AllRemaining"))
    g.run(A + "Array_Clear", TargetArray=g.get("Pocketed"))
    g.set("Message", pick(g, "Spelare 1 inleder", "Skjut fritt", eq(g, g.get("Mode"), 1)))


def target_graph(bp, base):
    g, _ = pp.function(bp, "Target", outputs=[("Text", pp.STRING)])
    playing = g.op("BooleanAND", A=eq(g, g.get("Mode"), 1), B=g.op("Not_PreBool", A=g.get("Over")))
    g.fork(g.branch(playing), 300).ret(Text="")
    group = g.item(g.get("Groups"), g.get("Turn"))
    g.fork(g.branch(g.op("Greater_IntInt", A=group, B=0)), 500).ret(Text="valfri boll utom åttan")
    left = g.pure(base + "HasLeft", result="Left", Group=group)
    g.ret(Text=pick(g, group_text(g, group), "åttan", left))


def note_graph(bp):
    g, p = pp.function(bp, "NotePocket", [("Id", pp.INT)])
    g.set("Pocketed" + "Count", g.op("Add_IntInt", A=g.get("PocketedCount"), B=1))
    g.branch(g.get("InShot"))
    g.run(A + "Array_Add", TargetArray=g.get("Pocketed"), NewItem=p["Id"])


def end_graph(bp, base):
    """BilliardRules.endShot(firstHit): sets Message (and Turn, Groups, Over, Winner, Remaining)."""
    g, p = pp.function(bp, "EndShot", [("FirstHit", pp.INT)])
    hit = p["FirstHit"]
    eight = eq(g, g.get("Mode"), 1)
    other_mode = g.branch(g.op("BooleanAND", A=eight, B=g.op("Not_PreBool", A=g.get("Over"))))
    free = g.fork(other_mode, g.y + 300)
    free.set("Message", pick(free, "Skjut fritt", free.get("Message"), free.op("Not_PreBool", A=free.op("EqualEqual_IntInt", A=free.get("Mode"), B=1))))
    free.ret()
    g.set("Me", g.get("Turn"))
    g.set("Other", g.op("Subtract_IntInt", A=1, B=g.get("Turn")))
    g.set("Mine", g.item(g.get("Groups"), g.get("Me")))
    g.set("Had", g.op("Greater_IntInt", A=g.get("Mine"), B=0))
    had = g.get("Had")
    g.set("Cleared", g.op("BooleanAND", A=had, B=g.op("Not_PreBool", A=g.pure(base + "HasLeft", result="Left", Group=g.get("Mine")))))
    pocketed = g.get("Pocketed")
    cue = g.pure(A + "Array_Contains", TargetArray=pocketed, ItemToFind=0)
    no_hit = g.op("Less_IntInt", A=hit, B=0)
    hit_group = g.pure(base + "GroupOf", result="Group", Id=hit)
    want = g.op("SelectInt", A=3, B=g.get("Mine"), bPickA=g.get("Cleared"))
    wrong = g.op("BooleanOR",
                 A=g.op("BooleanAND", A=had, B=g.op("NotEqual_IntInt", A=hit_group, B=want)),
                 B=g.op("BooleanAND", A=g.op("Not_PreBool", A=had), B=eq(g, hit, 8)))
    foul = pick(g, "vita bollen i hål", pick(g, "ingen boll träffades", pick(g, "fel boll först", "", wrong), no_hit), cue)
    g.set("Foul", foul)
    # the first object ball (not the 8) pocketed in this stroke, -1 when none
    g.set("FirstObject", -1)
    g.set("KeepTurn", False)
    sunk, _, removed = g.loop(pocketed)
    g.run(A + "Array_Set", TargetArray=g.get("Remaining"), Index=sunk, Item=False, bSizeToFit=False)
    g.branch(g.op("BooleanAND", A=g.op("Greater_IntInt", A=sunk, B=0), B=g.op("NotEqual_IntInt", A=sunk, B=8)))
    g.branch(g.op("Less_IntInt", A=g.get("FirstObject"), B=0))
    g.set("FirstObject", sunk)

    h = g.fork(removed, g.y + 600)
    fouled = h.op("Not_PreBool", A=h.pure(S + "IsEmpty", InString=h.get("Foul")))
    # the 8: the round is over
    not_eight = h.branch(h.pure(A + "Array_Contains", TargetArray=h.get("Pocketed"), ItemToFind=8))
    h.set("Over", True)
    won = h.op("BooleanAND", A=h.get("Cleared"), B=h.op("Not_PreBool", A=fouled))
    h.set("Winner", h.op("SelectInt", A=h.get("Me"), B=h.get("Other"), bPickA=won))
    me, other = player(h, h.get("Me")), player(h, h.get("Other"))
    lost = join(h, me, " sänkte åttan ", pick(h, "med foul", "för tidigt", h.get("Cleared")), ", ", other, " vinner")
    h.set("Message", pick(h, join(h, me, " sänkte åttan och vinner"), lost, won))
    h.ret()

    k = h.fork(not_eight, h.y + 700)
    fouled = k.op("Not_PreBool", A=k.pure(S + "IsEmpty", InString=k.get("Foul")))
    # the first legal pocket picks the groups
    assign = k.op("BooleanAND", A=k.op("BooleanAND", A=k.op("Not_PreBool", A=fouled), B=k.op("Not_PreBool", A=k.get("Had"))),
                  B=k.op("GreaterEqual_IntInt", A=k.get("FirstObject"), B=0))
    k.set("Assigned", assign)
    chosen = k.pure(base + "GroupOf", result="Group", Id=k.get("FirstObject"))
    opposite = k.op("SelectInt", A=2, B=1, bPickA=eq(k, chosen, 1))
    groups = k.get("Groups")
    k.run(A + "Array_Set", TargetArray=groups, Index=k.get("Me"),
          Item=k.op("SelectInt", A=chosen, B=k.item(k.get("Groups"), k.get("Me")), bPickA=assign), bSizeToFit=False)
    k.run(A + "Array_Set", TargetArray=k.get("Groups"), Index=k.get("Other"),
          Item=k.op("SelectInt", A=opposite, B=k.item(k.get("Groups"), k.get("Other")), bPickA=assign), bSizeToFit=False)
    k.set("Mine", k.item(k.get("Groups"), k.get("Me")))
    sunk, _, checked = k.loop(k.get("Pocketed"))
    k.branch(k.op("BooleanAND", A=k.op("Greater_IntInt", A=k.get("Mine"), B=0),
                  B=eq(k, k.pure(base + "GroupOf", result="Group", Id=sunk), k.get("Mine"))))
    k.set("KeepTurn", True)
    m = k.fork(checked, k.y + 600)
    fouled = m.op("Not_PreBool", A=m.pure(S + "IsEmpty", InString=m.get("Foul")))
    keep = m.op("BooleanAND", A=m.op("Not_PreBool", A=fouled), B=m.get("KeepTurn"))
    m.set("Turn", m.op("SelectInt", A=m.get("Me"), B=m.get("Other"), bPickA=keep))
    turn = player(m, m.get("Turn"))
    text = pick(m, join(m, "Foul: ", m.get("Foul"), ", ", turn, " skjuter"),
                pick(m, join(m, player(m, m.get("Me")), " fortsätter"), join(m, turn, ": din tur"), keep), fouled)
    chose = m.op("BooleanAND", A=m.get("Assigned"), B=m.op("Greater_IntInt", A=m.get("Mine"), B=0))
    m.set("Message", pick(m, join(m, player(m, m.get("Me")), " har ", group_text(m, m.get("Mine")), ", fortsätter"), text, chose))


def score_graph(bp, base):
    """billiardScore: the sunk object balls in all and per chosen group (-1 = 'Grupp ej vald')."""
    g, _ = pp.function(bp, "Score")
    g.set("Total", 0)
    g.set("PlayerScores", g.get("NoScores"))
    on, i, done = g.loop(g.get("Active"))
    g.branch(g.op("BooleanAND", A=g.op("Not_PreBool", A=on), B=g.op("Greater_IntInt", A=i, B=0)))
    g.set("Total", g.op("Add_IntInt", A=g.get("Total"), B=1))
    group = g.pure(base + "GroupOf", result="Group", Id=i)
    for seat in (0, 1):
        mine = eq(g, g.item(g.get("Groups"), seat), group)
        g.run(A + "Array_Set", TargetArray=g.get("PlayerScores"), Index=seat,
              Item=g.op("Add_IntInt", A=g.item(g.get("PlayerScores"), seat), B=g.op("SelectInt", A=1, B=0, bPickA=mine)),
              bSizeToFit=False)
    del done


VARIABLES = {
    "Mode": pp.INT, "Turn": pp.INT, "Groups": pp.array(pp.INT), "NoGroups": pp.array(pp.INT), "Over": pp.BOOL, "Winner": pp.INT,
    "Remaining": pp.array(pp.BOOL), "AllRemaining": pp.array(pp.BOOL), "Pocketed": pp.array(pp.INT), "PocketedCount": pp.INT,
    "Message": pp.STRING, "Me": pp.INT, "Other": pp.INT, "Mine": pp.INT, "Cleared": pp.BOOL, "Had": pp.BOOL, "Foul": pp.STRING,
    "FirstObject": pp.INT, "KeepTurn": pp.BOOL, "Assigned": pp.BOOL, "Total": pp.INT, "PlayerScores": pp.array(pp.INT),
    "NoScores": pp.array(pp.INT),
}
DEFAULTS = {"NoGroups": [0, 0], "AllRemaining": [False] + [True] * 15, "NoScores": [0, 0], "Groups": [0, 0], "Winner": -1,
            "Remaining": [False] + [True] * 15, "PlayerScores": [0, 0], "Message": "Skjut fritt"}


def install(bp, base):
    group_graph(bp)
    left_graph(bp, base)
    reset_graph(bp)
    target_graph(bp, base)
    note_graph(bp)
    end_graph(bp, base)
    score_graph(bp, base)
