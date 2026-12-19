"""Blueprint state transitions shared with the web's courtyard rules in src/boulerules.js."""

import player_parts as pp
from boule_physics import ZERO, array_set, sub

JACK, BALL, DONE, OVER = range(4)


def team(g, index):
    return g.op("Percent_IntInt", A=g.op("Subtract_IntInt", A=index, B=1), B=2)


def other_team(g, index):
    return g.op("Subtract_IntInt", A=1, B=index)


def jack_distance(g, index):
    pos = g.get("Positions")
    return g.op("VSize", A=sub(g, g.item(pos, index), g.item(pos, 0)))


def clear_graph(bp, settings):
    g, p = pp.function(bp, "BeginEnd", [("ClearScore", pp.BOOL)])
    # #3001: the message line's prefix (src/boulerules.js reset: "Nytt parti: Lag 1 kastar lillen"; startMene: none)
    g.set("MessagePrefix", g.op("SelectString", A="Nytt parti: ", B="", bPickA=p["ClearScore"]))
    play = g.branch(p["ClearScore"])
    g.set("EndNumber", 1)
    g.set("JackTeam", 0)
    for side in range(2):
        array_set(g, "Score", side, 0)
    # Both a new game and the next end clear the court; only the former clears the scores.
    continue_game = g.fork(play, 400)
    continue_game.set("EndNumber", continue_game.op("Add_IntInt", A=continue_game.get("EndNumber"), B=1))
    g = g.fork(g.exec, 800)
    pp.link(continue_game.exec, pp.inp((node := g.set("Phase", JACK)), "execute"))
    g.set("Turn", g.get("JackTeam"))
    g.set("RoundPoints", 0)
    g.set("InvalidJack", False)
    for side in range(2):
        array_set(g, "Left", side, settings["balls"])
    i, _ = g.count(0, settings["balls"] * 2)
    array_set(g, "Active", i, False)
    array_set(g, "Velocities", i, ZERO)


def nearest_graph(bp, settings):
    g, _ = pp.function(bp, "MeasureNearest")
    for side in range(2):
        array_set(g, "Closest", side, 1e9)
    i, settled = g.count(1, settings["balls"] * 2)
    g.branch(g.item(g.get("Active"), i))
    side = team(g, i)
    current = g.item(g.get("Closest"), side)
    array_set(g, "Closest", side, g.op("FMin", A=current, B=jack_distance(g, i)))
    end = g.fork(settled, 400)
    nearest = end.get("Closest")
    first, second = end.item(nearest, 0), end.item(nearest, 1)
    tie = end.op("Less_DoubleDouble", A=end.op("Abs", A=end.op("Subtract_DoubleDouble", A=first, B=second)),
                 B=settings["tieTolerance"])
    best = end.op("SelectInt", A=0, B=1, bPickA=end.op("Less_DoubleDouble", A=first, B=second))
    end.set("NearestTeam", end.op("SelectInt", A=-1, B=best, bPickA=tie))


def score_graph(bp, settings):
    g, _ = pp.function(bp, "ScoreEnd")
    g.set("Phase", DONE)
    winner = g.get("NearestTeam")
    g.branch(g.op("GreaterEqual_IntInt", A=winner, B=0))  # Tied ends have zero points and retain the jack team.
    g.set("JackTeam", winner)
    i, counted = g.count(1, settings["balls"] * 2)
    g.branch(g.op("BooleanAND", A=g.item(g.get("Active"), i), B=g.op("EqualEqual_IntInt", A=team(g, i), B=winner)))
    limit = g.op("Subtract_DoubleDouble", A=g.item(g.get("Closest"), other_team(g, winner)), B=settings["tieTolerance"])
    g.branch(g.op("Less_DoubleDouble", A=jack_distance(g, i), B=limit))
    g.set("RoundPoints", g.op("Add_IntInt", A=g.get("RoundPoints"), B=1))
    end = g.fork(counted, 600)
    array_set(end, "Score", winner, end.op("Add_IntInt", A=end.item(end.get("Score"), winner), B=end.get("RoundPoints")))
    end.branch(end.op("GreaterEqual_IntInt", A=end.item(end.get("Score"), winner), B=settings["target"]))
    end.set("Phase", OVER)


def ball_graph(bp, base):
    g, _ = pp.function(bp, "FinishBoule")
    side = g.get("Turn")
    left = g.get("Left")
    array_set(g, "Left", side, g.op("Subtract_IntInt", A=g.item(left, side), B=1))
    g.run(base + "MeasureNearest")
    total = g.op("Add_IntInt", A=g.item(left, 0), B=g.item(left, 1))
    next_throw = g.branch(g.op("EqualEqual_IntInt", A=total, B=0))
    g.run(base + "ScoreEnd")
    follow = g.fork(next_throw, 500)
    best = follow.get("NearestTeam")
    losing = follow.op("SelectInt", A=side, B=other_team(follow, best),
                       bPickA=follow.op("Less_IntInt", A=best, B=0))
    have = follow.op("Greater_IntInt", A=follow.item(left, losing), B=0)
    follow.set("Turn", follow.op("SelectInt", A=losing, B=other_team(follow, losing), bPickA=have))


def finish_graph(bp, base, settings):
    g, _ = pp.function(bp, "FinishThrow")
    g.set("Busy", False)
    roll = g.branch(g.op("EqualEqual_IntInt", A=g.get("Phase"), B=JACK))
    distance = g.op("VSize", A=sub(g, g.item(g.get("Positions"), 0), g.get("Circle")))
    valid = g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=distance, B=settings["jackMin"]),
                 B=g.op("LessEqual_DoubleDouble", A=distance, B=settings["jackMax"]))
    g.set("InvalidJack", g.op("Not_PreBool", A=valid))
    g.branch(valid)
    g.set("Phase", BALL)
    g.fork(roll, 500).run(base + "FinishBoule")


def install(bp, base, settings):
    clear_graph(bp, settings)
    nearest_graph(bp, settings)
    score_graph(bp, settings)
    ball_graph(bp, base)
    finish_graph(bp, base, settings)
