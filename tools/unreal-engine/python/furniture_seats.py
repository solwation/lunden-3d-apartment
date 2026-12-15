"""#2845: the places to sit move with a moved chair, stool or armchair (src/rearrange.js placePiece: rest.spots).

The player's BPC_LundenRest and BPC_LundenNetwork keep the spots as world coordinates in arrays by spot index
(measurements.json spawn.rest.spots). Each receiver knows its piece's indices and the spots in the piece's own frame;
FollowSeats writes them back from where the piece stands, so E finds the seat there and the others see you sit on it.
A clubhouse's later spots are appended after these, so the indices hold.

The same step moves what else belongs to the piece: the floor points to stand up on (ExitCandidates, build_rest_exit.py), the
indoor cat's places on it and the soft tops where a carried cat may be put down (build_indoor_cats.py). A soft top is an
axis-aligned box: exact at quarter turns, else the largest box of its shape inside the turned one."""
import unreal as u

import player_parts as pp

REST = "/Game/Lunden/Player/BPC_LundenRest"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
CAT = "/Game/Lunden/Cats/BP_LundenIndoorCat"
CAT_TAG = "indoor-cat"
ON_PIECE = (1, 2)  # export-indoor-cats.js spots.on: a seat, a bed (3 = a warm top: a table, a chest)
ARRAY = "KismetArrayLibrary:"
VECTORS = {"SeatEye": "SpotEye", "SeatAim": "SpotAim"}
TURNS = {"SeatYaw": "SpotYaw", "SeatStartYaw": "SpotStartYaw"}
INSTANCE_FIELDS = ("SeatIndex", *VECTORS, *TURNS, "SeatRoot", "ExitIndex", "ExitAt", "CatIndex", "CatAt", "CatYaw", "SoftIndex", "SoftAt", "SoftHalf")
VARIABLES = {**{n: pp.array(pp.INT) for n in ("SeatIndex", "ExitIndex", "CatIndex", "SoftIndex")},
             **{n: pp.array(pp.VEC) for n in (*VECTORS, "SeatRoot", "ExitAt", "CatAt", "SoftAt", "SoftHalf")},
             **{n: pp.array(pp.REAL) for n in (*TURNS, "CatYaw")}}
FUNCTIONS = ("FollowSeats", "FollowCat")


def build(bp):
    g, _ = pp.function(bp, "FollowSeats")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    part = lambda path: pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(path)), path)  # noqa: E731
    rest, network = part(REST), part(NETWORK)
    piece = g.get("FurnitureActor")
    frame = g.pure("Actor:GetTransform", target=piece)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=piece)), "Yaw")
    spot, n, done = g.loop(g.get("SeatIndex"))

    def write(owner, path, name, item, g=g, spot=spot):
        g.run(ARRAY + "Array_Set", TargetArray=g.get(name, pp.class_path(path), owner), Index=spot, Item=item, bSizeToFit=False)

    for mine, theirs in VECTORS.items():
        write(rest, REST, theirs, g.op("TransformLocation", T=frame, Location=g.item(g.get(mine), n)))
    for mine, theirs in TURNS.items():
        write(rest, REST, theirs, g.op("Add_DoubleDouble", A=g.item(g.get(mine), n), B=yaw))
    write(network, NETWORK, "RootBases", g.op("TransformLocation", T=frame, Location=g.item(g.get("SeatRoot"), n)))
    g = g.fork(done, 900)
    spot, n, _ = g.loop(g.get("ExitIndex"))
    write(rest, REST, "ExitCandidates", g.op("TransformLocation", T=frame, Location=g.item(g.get("ExitAt"), n)), g, spot)

    g, _ = pp.function(bp, "FollowCat")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=CAT_TAG)
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=found), B=0))
    cat = g.cast(g.item(found, 0), ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CAT)))
    piece = g.get("FurnitureActor")
    frame = g.pure("Actor:GetTransform", target=piece)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=piece)), "Yaw")
    spot, n, done = g.loop(g.get("CatIndex"))
    write(cat, CAT, "SpotCm", g.op("TransformLocation", T=frame, Location=g.item(g.get("CatAt"), n)), g, spot)
    write(cat, CAT, "SpotYaw", g.op("Add_DoubleDouble", A=g.item(g.get("CatYaw"), n), B=yaw), g, spot)
    g = g.fork(done, 700)
    spot, n, _ = g.loop(g.get("SoftIndex"))
    home = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.get("HomeRotation")), "Yaw")
    turn = g.op("Subtract_DoubleDouble", A=yaw, B=home)
    size = g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("SoftHalf"), n))
    mul, div, add = ("%s_DoubleDouble" % op for op in ("Multiply", "Divide", "Add"))
    c, s = (g.pure("KismetMathLibrary:Abs", A=g.pure("KismetMathLibrary:" + f, A=turn)) for f in ("DegCos", "DegSin"))
    straight = g.op("GreaterEqual_DoubleDouble", A=c, B=s)
    a = g.op("SelectFloat", A=pp.out(size, "X"), B=pp.out(size, "Y"), bPickA=straight)
    b = g.op("SelectFloat", A=pp.out(size, "Y"), B=pp.out(size, "X"), bPickA=straight)
    more, less = g.op("FMax", A=c, B=s), g.op("FMin", A=c, B=s)
    fit = lambda x, y: g.op(div, A=x, B=g.op(add, A=g.op(mul, A=x, B=more), B=g.op(mul, A=y, B=less)))  # noqa: E731
    scale = g.op("FMin", A=fit(a, b), B=fit(b, a))
    half = g.op("MakeVector", X=g.op(mul, A=a, B=scale), Y=g.op(mul, A=b, B=scale), Z=0)
    centre = g.op("TransformLocation", T=frame, Location=g.item(g.get("SoftAt"), n))
    write(cat, CAT, "SoftMin", g.op("Subtract_VectorVector", A=centre, B=half), g, spot)
    write(cat, CAT, "SoftMax", g.op("Add_VectorVector", A=centre, B=half), g, spot)


def props(row, model, measurements, low, high):
    """The piece's spots in its own frame at the exported place."""
    home, turn = model.get_actor_transform(), model.get_actor_rotation().yaw
    local = lambda cm: u.MathLibrary.inverse_transform_location(home, u.Vector(*cm))  # noqa: E731
    spots = [(i, s) for i, s in enumerate(measurements["spawn"]["rest"]["spots"]) if s["item"] == row["id"]]
    mine = {i for i, _ in spots}
    flat = [(r["spot"], at) for r in measurements["spawn"]["restExit"]["rows"] for at in r["candidates"]]  # (build_rest_exit.py defaults)
    exits = [(j, at) for j, (spot, at) in enumerate(flat) if spot in mine]
    cats = measurements["interaction"]["indoorCats"]

    def on(at, margin=2.0):
        p = local(at)
        return low.x - margin < p.x < high.x + margin and low.y - margin < p.y < high.y + margin and low.z < p.z < high.z + margin

    places = cats["spots"]
    sits = [i for i, kind in enumerate(places["on"]) if spots and kind in ON_PIECE and on(places["cm"][i])]
    soft = [(i, [(a + b) / 2 for a, b in zip(box["min"], box["max"])], box) for i, box in enumerate(cats["carry"]["soft"])]
    soft = [(i, at, u.Vector((box["max"][0] - box["min"][0]) / 2, (box["max"][1] - box["min"][1]) / 2, 0))
            for i, at, box in soft if spots and on(at)]
    return {"ExitIndex": [j for j, _ in exits], "ExitAt": [local(at) for _, at in exits],
            "CatIndex": sits, "CatAt": [local(places["cm"][i]) for i in sits], "CatYaw": [places["yaw"][i] - turn for i in sits],
            "SoftIndex": [i for i, _, _ in soft], "SoftAt": [local(at) for _, at, _ in soft], "SoftHalf": [h for _, _, h in soft],
            "SeatIndex": [i for i, _ in spots], "SeatEye": [local(s["eye"]["unreal"]) for _, s in spots],
            "SeatAim": [local(s["aim"]["unreal"]) for _, s in spots], "SeatRoot": [local(s["networkRoot"]["baseCm"]) for _, s in spots],
            "SeatYaw": [s["yaw"] - turn for _, s in spots], "SeatStartYaw": [s["startYaw"] - turn for _, s in spots]}
