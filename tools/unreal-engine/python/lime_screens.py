"""#2695: the clubhouse computers' Meteoriter for onlookers and the games' shared top lists, in BP_LundenLime.

#2691 shares the computer and the controller's Klossar picture (lime_shared.py). This adds what #2241 and #1577 also share
on the web (src/screenshare.js, src/gameboards.js), through the launcher (unreal/Launcher/SharedMeteors.cs, SharedGames.cs):
  * while we play Meteoriter on a shared computer, our rendered state goes out at most SCREEN_SHARE.hz a second:
      shared scr screen meteors score wave lives mode alive safe thrust phase x y a bullets rocks
    and another controller's comes back as a `pcmet` row, drawn by our own Meteoriter drawing (lime_meteors.MDraw), as
    decodeMeteors gives it to drawMeteors (ScreenFeed.current);
  * a finished Klossar or Meteoriter round (lime_catalogue.SubmitRound) is posted to the Worker's top list for the
    profile (GameBoards.submit), and the lists are asked for when the computer is taken (GameBoards.refresh):
      shared game put board profile score ms lines|wave       shared game get board profile
    The answer is a `gtop board version count name score me …` row; while one has come, the card's "Topplista" is the
    shared list (our own row highlighted, as drawTopList's `me`), else the profile's own rounds (GameBoards.useLocal).
"""

import player_parts as pp
import bestiary_store
import build_network as net
from build_network_peers import local_value, split, string_eq, STRINGS
from lime_shared import _int, _owner, _side, _write, FRAME_SECONDS

S, A = "KismetStringLibrary:", "KismetArrayLibrary:"
METEORS_ROW = 16                    # pcmet screen n + the 13 picture fields
FUNCTIONS = ("ShareMeteors", "FeedMeteors", "ShareRound", "AskTops", "ReadTop")


def variables():
    return {"FeedApp": pp.STRING, "MetFrameAt": pp.REAL, "MetFramesSent": pp.INT,
            "TopBoards": STRINGS, "TopNames": STRINGS, "TopScores": pp.array(pp.INT), "TopMe": pp.array(pp.BOOL),
            "RoundsPosted": pp.INT, "TopsAsked": pp.INT}


EDITABLE = ("FeedApp", "MetFramesSent", "TopBoards", "TopNames", "TopScores", "TopMe", "RoundsPosted", "TopsAsked")


def _num(g, value):
    return g.pure(S + "Conv_DoubleToString", InDouble=value)


def _real(g, value):
    return g.pure(S + "Conv_StringToDouble", InString=value)


def install(bp, c, me):
    """ShareMeteors and FeedMeteors: after the monitor's drawing (DrawMonitor) and before lime_shared's read graph."""
    from build_stats import local, lget, lset
    sizes = c["meteors"]["sizes"]

    # our Meteoriter for the onlookers (ComputerHub.shareFrame with SCREEN_CODECS.meteors)
    g, _ = pp.function(bp, "ShareMeteors")
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Shared"), B=_owner(g, 1)),
                  B=g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("RoomPower"), B=g.get("Session")),
                         B=string_eq(g, g.get("RoomApp"), "meteors"))))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("MetFrameAt")), B=FRAME_SECONDS))
    local(g, "Shots", pp.STRING, "")
    x, i, done = g.loop(g.get("MBX"))
    item = net.join(g, [_num(g, x), ",", _num(g, g.item(g.get("MBY"), i))])
    lset(g, "Shots", g.op("SelectString", A=item, B=net.join(g, [lget(g, "Shots"), ";", item]), bPickA=net.empty(g, lget(g, "Shots"))))
    g = g.fork(done, g.y + 400)
    local(g, "Field", pp.STRING, "")
    x, i, done = g.loop(g.get("MRX"))
    item = net.join(g, [_num(g, x), ",", _num(g, g.item(g.get("MRY"), i)), ",", _num(g, g.item(g.get("MRSpin"), i)), ",",
                        g.pure(S + "Conv_IntToString", InInt=g.item(g.get("MRSize"), i))])
    lset(g, "Field", g.op("SelectString", A=item, B=net.join(g, [lget(g, "Field"), ";", item]), bPickA=net.empty(g, lget(g, "Field"))))
    g = g.fork(done, g.y + 400)
    ms = g.get("MMs")
    mode = g.op("SelectString", A="r", B=g.op("SelectString", A="o", B="i", bPickA=g.get("MOver")), bPickA=g.get("MRunning"))
    flag = lambda v: g.op("SelectString", A="1", B="0", bPickA=v)  # noqa: E731
    phase = g.op("Percent_IntInt", A=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=ms, B=60.0)), B=4)
    fields = ["shared", "scr", g.get("Station"), "meteors", g.pure(S + "Conv_IntToString", InInt=g.get("MScore")),
              g.pure(S + "Conv_IntToString", InInt=g.get("MWave")), g.pure(S + "Conv_IntToString", InInt=g.op("Max", A=0, B=g.get("MLives"))),
              mode, flag(g.get("MAlive")), flag(g.op("Less_DoubleDouble", A=ms, B=g.get("MSafeUntil"))),
              flag(g.op("BooleanAND", A=g.get("MThrust"), B=g.get("MRunning"))), g.pure(S + "Conv_IntToString", InInt=phase),
              _num(g, g.get("MSX")), _num(g, g.get("MSY")), _num(g, g.get("MSA")), lget(g, "Shots"), lget(g, "Field")]
    written, _ = _write(g, net.join(g, fields, "\t"))
    g.branch(written)
    g.set("MetFrameAt", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("MetFramesSent", g.op("Add_IntInt", A=g.get("MetFramesSent"), B=1))

    # another controller's Meteoriter (a `pcmet` row): our own drawing of their picture, nothing simulated
    g, p = pp.function(bp, "FeedMeteors", [("Fields", STRINGS)])
    f = p["Fields"]
    g.set("FeedN", _int(g, g.item(f, 2)))
    g.set("MScore", _int(g, g.item(f, 3)))
    g.set("MWave", _int(g, g.item(f, 4)))
    g.set("MLives", _int(g, g.item(f, 5)))
    g.set("MRunning", string_eq(g, g.item(f, 6), "r"))
    g.set("MOver", string_eq(g, g.item(f, 6), "o"))
    g.set("MAlive", string_eq(g, g.item(f, 7), "1"))
    # decodeMeteors: ms = phase * 60, safeUntil 240 while it blinks
    g.set("MMs", g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=_int(g, g.item(f, 10))), B=60.0))
    g.set("MSafeUntil", g.op("SelectFloat", A=240.0, B=0.0, bPickA=string_eq(g, g.item(f, 8), "1")))
    g.set("MThrust", string_eq(g, g.item(f, 9), "1"))
    for index, name in ((11, "MSX"), (12, "MSY"), (13, "MSA")):
        g.set(name, _real(g, g.item(f, index)))
    for name in ("MRX", "MRY", "MRR", "MRSpin", "MRSize", "MBX", "MBY"):
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    shots = local_value(g, "Shots", STRINGS, split(g, g.item(f, 14), ";"))
    shot, _, done = g.loop(shots)
    xy = local_value(g, "XY", STRINGS, split(g, shot, ","))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=xy), B=2))
    g.run(A + "Array_Add", TargetArray=g.get("MBX"), NewItem=_real(g, g.item(xy, 0)))
    g.run(A + "Array_Add", TargetArray=g.get("MBY"), NewItem=_real(g, g.item(xy, 1)))
    g = g.fork(done, g.y + 500)
    rocks = local_value(g, "Rocks", STRINGS, split(g, g.item(f, 15), ";"))
    rock, _, done = g.loop(rocks)
    v = local_value(g, "V", STRINGS, split(g, rock, ","))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=v), B=4))
    size = _int(g, g.item(v, 3))
    for name, value in (("MRX", _real(g, g.item(v, 0))), ("MRY", _real(g, g.item(v, 1))), ("MRSpin", _real(g, g.item(v, 2))),
                        ("MRSize", size), ("MRR", g.op("SelectFloat", A=sizes[0], B=g.op("SelectFloat", A=sizes[1], B=sizes[2],
                                                                                         bPickA=g.op("EqualEqual_IntInt", A=size, B=1)),
                                                       bPickA=g.op("EqualEqual_IntInt", A=size, B=0)))):
        g.run(A + "Array_Add", TargetArray=g.get(name), NewItem=value)
    g = g.fork(done, g.y + 500)
    g.set("FeedApp", "meteors")
    g.set("Watching", True)
    g.run(me + "DrawMonitor")



def install_lists(bp, c, me):
    """ShareRound, AskTops and ReadTop: before lime_catalogue.install (its SubmitRound calls ShareRound)."""
    # a finished round to the shared list (GameBoards.submit): Klossar with its lines, Meteoriter with its wave
    g, p = pp.function(bp, "ShareRound", [("Board", pp.STRING), ("Score", pp.INT)])
    g.branch(g.op("BooleanAND", A=g.get("Shared"), B=g.op("Greater_IntInt", A=p["Score"], B=0)))
    profile, valid = bestiary_store.active_profile(g)
    g.branch(valid)
    blocks = string_eq(g, p["Board"], "klossar")
    ms = g.op("SelectInt", A=g.op("FTrunc", A=g.get("RoundMs")), B=g.op("FTrunc", A=g.get("MMs")), bPickA=blocks)
    extra = g.op("SelectInt", A=g.get("Lines"), B=g.get("MWave"), bPickA=blocks)
    written, _ = _write(g, net.join(g, ["shared", "game", "put", p["Board"], profile, g.pure(S + "Conv_IntToString", InInt=p["Score"]),
                                        g.pure(S + "Conv_IntToString", InInt=ms), g.pure(S + "Conv_IntToString", InInt=extra)], "\t"))
    g.branch(written)
    g.set("RoundsPosted", g.op("Add_IntInt", A=g.get("RoundsPosted"), B=1))

    # the lists when the computer is taken (GameBoards.refresh; the launcher asks at most every cacheMs)
    g, _ = pp.function(bp, "AskTops")
    g.branch(g.get("Shared"))
    profile, valid = bestiary_store.active_profile(g)
    g.branch(valid)
    for board in ("klossar", "meteoriter"):
        written, _ = _write(g, net.join(g, ["shared", "game", "get", board, profile], "\t"))
        g.branch(written)
        g.set("TopsAsked", g.op("Add_IntInt", A=g.get("TopsAsked"), B=1))

    # ReadTop(Fields): one `gtop` row into the shared lists (ReadRoom clears them for every new table)
    g, p = pp.function(bp, "ReadTop", [("Fields", STRINGS)])
    f = p["Fields"]
    count = local_value(g, "Count", pp.INT, g.op("Min", A=_int(g, g.item(f, 3)), B=10))
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=g.op("Add_IntInt", A=4, B=g.op("Multiply_IntInt", A=count, B=3))))
    k, _ = g.count(0, g.op("Subtract_IntInt", A=count, B=1))
    at = g.op("Add_IntInt", A=4, B=g.op("Multiply_IntInt", A=k, B=3))
    g.run(A + "Array_Add", TargetArray=g.get("TopBoards"), NewItem=g.item(f, 1))
    g.run(A + "Array_Add", TargetArray=g.get("TopNames"), NewItem=net.replace(g, g.item(f, at), [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")]))
    g.run(A + "Array_Add", TargetArray=g.get("TopScores"), NewItem=_int(g, g.item(f, g.op("Add_IntInt", A=at, B=1))))
    g.run(A + "Array_Add", TargetArray=g.get("TopMe"), NewItem=string_eq(g, g.item(f, g.op("Add_IntInt", A=at, B=2)), "1"))
