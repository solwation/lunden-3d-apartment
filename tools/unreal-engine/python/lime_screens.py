"""#2695, #3356: Klossar's shared top list via the launcher (SharedGames.cs)."""

import player_parts as pp
import bestiary_store
import build_network as net
from build_network_peers import local_value, string_eq, STRINGS
from lime_shared import _int, _write

S, A = "KismetStringLibrary:", "KismetArrayLibrary:"
FUNCTIONS = ("ShareRound", "AskTops", "ReadTop")


def variables():
    return {"LastTop": pp.STRING, "TopBoards": STRINGS, "TopNames": STRINGS, "TopScores": pp.array(pp.INT), "TopMe": pp.array(pp.BOOL),
            "RoundsPosted": pp.INT, "TopsAsked": pp.INT}


EDITABLE = ("TopBoards", "TopNames", "TopScores", "TopMe", "RoundsPosted", "TopsAsked")


def install_lists(bp):
    """ShareRound, AskTops and ReadTop: before lime_catalogue.install (its SubmitRound calls ShareRound)."""
    g, p = pp.function(bp, "ShareRound", [("Board", pp.STRING), ("Score", pp.INT)])
    g.branch(g.op("BooleanAND", A=g.get("Shared"), B=g.op("Greater_IntInt", A=p["Score"], B=0)))
    profile, valid = bestiary_store.active_profile(g)
    g.branch(valid)
    g.branch(string_eq(g, p["Board"], "klossar"))
    ms = g.op("FTrunc", A=g.get("RoundMs"))
    extra = g.get("Lines")
    written, _ = _write(g, net.join(g, ["shared", "game", "put", p["Board"], profile, g.pure(S + "Conv_IntToString", InInt=p["Score"]),
                                        g.pure(S + "Conv_IntToString", InInt=ms), g.pure(S + "Conv_IntToString", InInt=extra)], "\t"))
    g.branch(written)
    g.set("RoundsPosted", g.op("Add_IntInt", A=g.get("RoundsPosted"), B=1))

    # the lists when the computer is taken (GameBoards.refresh; the launcher asks at most every cacheMs)
    g, _ = pp.function(bp, "AskTops")
    g.branch(g.get("Shared"))
    profile, valid = bestiary_store.active_profile(g)
    g.branch(valid)
    written, _ = _write(g, net.join(g, ["shared", "game", "get", "klossar", profile], "\t"))
    g.branch(written)
    g.set("TopsAsked", g.op("Add_IntInt", A=g.get("TopsAsked"), B=1))

    # ReadTop(Fields): the current Klossar list after ReadRoom detects a change
    g, p = pp.function(bp, "ReadTop", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(string_eq(g, g.item(f, 1), "klossar"))
    count = local_value(g, "Count", pp.INT, g.op("Min", A=_int(g, g.item(f, 3)), B=10))
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=g.op("Add_IntInt", A=4, B=g.op("Multiply_IntInt", A=count, B=3))))
    k, _ = g.count(0, g.op("Subtract_IntInt", A=count, B=1))
    at = g.op("Add_IntInt", A=4, B=g.op("Multiply_IntInt", A=k, B=3))
    g.run(A + "Array_Add", TargetArray=g.get("TopBoards"), NewItem=g.item(f, 1))
    g.run(A + "Array_Add", TargetArray=g.get("TopNames"), NewItem=net.replace(g, g.item(f, at), [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")]))
    g.run(A + "Array_Add", TargetArray=g.get("TopScores"), NewItem=_int(g, g.item(f, g.op("Add_IntInt", A=at, B=1))))
    g.run(A + "Array_Add", TargetArray=g.get("TopMe"), NewItem=string_eq(g, g.item(f, g.op("Add_IntInt", A=at, B=2)), "1"))
