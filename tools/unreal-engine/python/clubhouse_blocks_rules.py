"""The gameplay graphs for the club's physical Klossar monitor (#2353)."""

import player_parts as pp

ARR = "KismetArrayLibrary:"
ARRAYS = ("Cells", "ShapeX", "ShapeY", "SpawnX", "KickX", "KickY", "LineScores", "BagTemplate", "Bag")
STATE = ("Piece", "Next", "Turn", "PieceX", "PieceY", "Score", "Lines", "Level", "Pieces",
         "DropY", "WriteRow", "Cleared", "DrawnPiece")


def variables():
    return {**{field: pp.array(pp.INT) for field in ARRAYS}, **{field: pp.INT for field in STATE},
            "Running": pp.BOOL, "GameOver": pp.BOOL, "FallMs": pp.REAL, "RoundMs": pp.REAL}


def defaults(rules):
    shapes = [cell for piece in rules["pieces"] for turn in piece["turns"] for cell in turn]
    return {
        "ShapeX": [x for x, _ in shapes], "ShapeY": [y for _, y in shapes],
        "SpawnX": [(rules["cols"] - piece["box"]) // 2 for piece in rules["pieces"]],
        "KickX": [x for x, _ in rules["kicks"]], "KickY": [y for _, y in rules["kicks"]],
        "LineScores": rules["lineScores"], "BagTemplate": list(range(len(rules["pieces"]))),
        "Cells": [0] * (rules["cols"] * rules["rows"]), "Piece": -1, "Next": -1, "Level": 1,
    }


def arithmetic(g, operator, a, b):
    return g.op(operator + "_IntInt", A=a, B=b)


def add(g, a, b):
    return arithmetic(g, "Add", a, b)


def column_row(g, piece, turn, cell, x, y):
    turn_offset = turn * 4 if isinstance(turn, int) else arithmetic(g, "Multiply", turn, 4)
    at = add(g, add(g, arithmetic(g, "Multiply", piece, 16), turn_offset), cell)
    return add(g, x, g.item(g.get("ShapeX"), at)), add(g, y, g.item(g.get("ShapeY"), at))


def index_at(g, cols, x, y):
    return add(g, arithmetic(g, "Multiply", y, cols), x)


def store(g, at, value):
    g.run(ARR + "Array_Set", TargetArray=g.get("Cells"), Index=at, Item=value, bSizeToFit=False)


def install(bp, rules, method):
    cols, rows = rules["cols"], rules["rows"]
    integer = pp.INT
    accepted = [("Accepted", pp.BOOL)]

    def fit(g, **kwargs):
        return g.pure(method + "Fits", result="Accepted", **kwargs)

    def geometry(g):
        return {"Shape": g.get("Piece"), "Orientation": g.get("Turn"), "X": g.get("PieceX"), "Y": g.get("PieceY")}

    g, p = pp.function(bp, "Fits", [(key, integer) for key in ("Shape", "Orientation", "X", "Y")], accepted)
    i, done = g.count(0, 3)
    x, y = column_row(g, p["Shape"], p["Orientation"], i, p["X"], p["Y"])
    valid_x = g.op("InRange_IntInt", Value=x, Min=0, Max=cols - 1, InclusiveMin=True, InclusiveMax=True)
    in_board = g.op("BooleanAND", A=valid_x, B=arithmetic(g, "Less", y, rows))
    invalid = g.branch(in_board)
    g.fork(invalid, 950).ret(Accepted=False)
    g.branch(arithmetic(g, "GreaterEqual", y, 0))
    cell = g.item(g.get("Cells"), index_at(g, cols, x, y))
    g.branch(arithmetic(g, "NotEqual", cell, 0))
    g.ret(Accepted=False)
    g.fork(done, 1500).ret(Accepted=True)

    g, _ = pp.function(bp, "DrawPiece", outputs=[("Drawn", integer)])
    size = g.pure(ARR + "Array_Length", TargetArray=g.get("Bag"))
    refill = g.branch(arithmetic(g, "EqualEqual", size, 0))
    g.set("Bag", g.get("BagTemplate"))
    g.run(ARR + "Array_Shuffle", TargetArray=g.get("Bag"))
    for branch in (g, g.fork(refill, 900)):
        branch.set("DrawnPiece", branch.item(branch.get("Bag"), 0))
        branch.run(ARR + "Array_Remove", TargetArray=branch.get("Bag"), IndexToRemove=0)
        branch.ret(Drawn=branch.get("DrawnPiece"))

    g, _ = pp.function(bp, "EndRound")
    g.set("Running", False)
    g.set("GameOver", True)
    g.set("Piece", -1)
    g.run(method + "UpdateBest")
    g.run(method + "SubmitRound", Board="klossar", Score=g.get("Score"))  # #2694: the profile's rounds (lime_catalogue)

    g, _ = pp.function(bp, "Spawn")
    g.set("Piece", g.get("Next"))
    g.set("Next", g.pure(method + "DrawPiece", result="Drawn"))
    g.set("Turn", 0)
    g.set("PieceX", g.item(g.get("SpawnX"), g.get("Piece")))
    g.set("PieceY", 0)
    g.branch(g.op("Not_PreBool", A=fit(g, **geometry(g))))
    g.run(method + "EndRound")

    g, _ = pp.function(bp, "StartRound")
    i, done = g.count(0, cols * rows - 1)
    store(g, i, 0)
    g = g.fork(done, 1100)
    g.run(ARR + "Array_Clear", TargetArray=g.get("Bag"))
    for field in ("Score", "Lines", "Pieces", "FallMs", "RoundMs"):
        g.set(field, 0)
    g.set("Level", 1)
    g.set("Running", True)
    g.set("GameOver", False)
    g.set("Next", g.pure(method + "DrawPiece", result="Drawn"))
    g.run(method + "Spawn")

    g, p = pp.function(bp, "MovePiece", [("Dx", integer), ("Dy", integer)], accepted)
    f = geometry(g)
    f["X"], f["Y"] = add(g, f["X"], p["Dx"]), add(g, f["Y"], p["Dy"])
    blocked = g.branch(fit(g, **f))
    g.set("PieceX", f["X"])
    g.set("PieceY", f["Y"])
    g.ret(Accepted=True)
    g.fork(blocked, 1000).ret(Accepted=False)

    g, _ = pp.function(bp, "RotatePiece")
    square = next(i for i, shape in enumerate(rules["pieces"]) if shape["id"] == "O")
    g.branch(arithmetic(g, "NotEqual", g.get("Piece"), square))
    f = geometry(g)
    f["Orientation"] = arithmetic(g, "Percent", add(g, f["Orientation"], 1), 4)
    kick, _ = g.count(0, len(rules["kicks"]) - 1)
    f["X"] = add(g, f["X"], g.item(g.get("KickX"), kick))
    f["Y"] = add(g, f["Y"], g.item(g.get("KickY"), kick))
    g.branch(fit(g, **f))
    g.set("PieceX", f["X"])
    g.set("PieceY", f["Y"])
    g.set("Turn", f["Orientation"])
    g.ret()

    g, p = pp.function(bp, "RowFull", [("Row", integer)], [("Full", pp.BOOL)])
    x, done = g.count(0, cols - 1)
    cell = g.item(g.get("Cells"), index_at(g, cols, x, p["Row"]))
    g.branch(arithmetic(g, "EqualEqual", cell, 0))
    g.ret(Full=False)
    g.fork(done, 900).ret(Full=True)

    g, _ = pp.function(bp, "ClearRows")
    g.set("WriteRow", rows - 1)
    g.set("Cleared", 0)
    i, done = g.count(0, rows - 1)
    read = arithmetic(g, "Subtract", rows - 1, i)
    keep = g.branch(g.pure(method + "RowFull", result="Full", Row=read))
    g.set("Cleared", add(g, g.get("Cleared"), 1))
    g = g.fork(keep, 1000)
    x, more = g.count(0, cols - 1)
    cell = g.item(g.get("Cells"), index_at(g, cols, x, read))
    store(g, index_at(g, cols, x, g.get("WriteRow")), cell)
    g.fork(more, 1800).set("WriteRow", arithmetic(g, "Subtract", g.get("WriteRow"), 1))
    g = g.fork(done, 2500)
    g.branch(arithmetic(g, "Greater", g.get("Cleared"), 0))
    last = arithmetic(g, "Subtract", arithmetic(g, "Multiply", add(g, g.get("WriteRow"), 1), cols), 1)
    i, done = g.count(0, last)
    store(g, i, 0)
    g = g.fork(done, 3300)
    points = g.item(g.get("LineScores"), g.get("Cleared"))
    g.set("Score", add(g, g.get("Score"), arithmetic(g, "Multiply", points, g.get("Level"))))
    g.set("Lines", add(g, g.get("Lines"), g.get("Cleared")))
    g.set("Level", add(g, 1, arithmetic(g, "Divide", g.get("Lines"), rules["linesPerLevel"])))

    g, _ = pp.function(bp, "LockPiece")
    g.set("Pieces", add(g, g.get("Pieces"), 1))
    f = geometry(g)
    i, done = g.count(0, 3)
    x, y = column_row(g, f["Shape"], f["Orientation"], i, f["X"], f["Y"])
    above = g.branch(arithmetic(g, "GreaterEqual", y, 0))
    store(g, index_at(g, cols, x, y), add(g, g.get("Piece"), 1))
    over = g.fork(above, 950)
    over.run(method + "EndRound")
    over.ret()
    g = g.fork(done, 1500)
    g.run(method + "ClearRows")
    g.set("FallMs", 0)
    g.run(method + "Spawn")

    g, _ = pp.function(bp, "FindDrop", outputs=[("LandingY", integer)])
    g.set("DropY", g.get("PieceY"))
    _, done = g.count(0, rows - 1)
    f = geometry(g)
    f["Y"] = add(g, g.get("DropY"), 1)
    stop = g.branch(fit(g, **f))
    g.set("DropY", f["Y"])
    early = g.fork(stop, 900)
    early.ret(LandingY=early.get("DropY"))
    finish = g.fork(done, 1500)
    finish.ret(LandingY=finish.get("DropY"))

    g, _ = pp.function(bp, "HardDrop")
    landing = g.pure(method + "FindDrop", result="LandingY")
    count = arithmetic(g, "Subtract", landing, g.get("PieceY"))
    g.set("Score", add(g, g.get("Score"), arithmetic(g, "Multiply", count, rules["hardDrop"])))
    g.set("PieceY", landing)
    g.run(method + "LockPiece")

    g, p = pp.function(bp, "Down", [("Player", pp.BOOL)])
    moved = g.pure(method + "MovePiece", result="Accepted", Dx=0, Dy=1)
    blocked = g.branch(moved)
    g.set("FallMs", 0)
    g.branch(p["Player"])
    g.set("Score", add(g, g.get("Score"), rules["softDrop"]))
    g.fork(blocked, 900).run(method + "LockPiece")

    g, p = pp.function(bp, "Gravity", [("DeltaSeconds", pp.REAL)], [("Advanced", pp.BOOL)])
    dt = g.op("Multiply_DoubleDouble", A=p["DeltaSeconds"], B=1000)
    dt = g.op("FMin", A=dt, B=250)
    for name in ("RoundMs", "FallMs"):
        g.set(name, g.op("Add_DoubleDouble", A=g.get(name), B=dt))
    factor = g.op("Multiply_DoubleDouble", A=rules["startMs"],
                  B=g.op("MultiplyMultiply_FloatFloat", Base=rules["levelFactor"], Exp=arithmetic(g, "Subtract", g.get("Level"), 1)))
    interval = g.op("FMax", A=factor, B=rules["minMs"])
    waiting = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("FallMs"), B=interval))
    g.run(method + "Down", Player=False)
    g.ret(Advanced=True)
    g.fork(waiting, 900).ret(Advanced=False)
