"""#2845: the places to sit move with a moved chair, stool or armchair (src/rearrange.js placePiece: rest.spots).

The player's BPC_LundenRest and BPC_LundenNetwork keep the spots as world coordinates in arrays by spot index
(measurements.json spawn.rest.spots). Each receiver knows its piece's indices and the spots in the piece's own frame;
FollowSeats writes them back from where the piece stands, so E finds the seat there and the others see you sit on it.
A clubhouse's later spots are appended after these, so the indices hold."""
import unreal as u

import player_parts as pp

REST = "/Game/Lunden/Player/BPC_LundenRest"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
ARRAY = "KismetArrayLibrary:"
VECTORS = {"SeatEye": "SpotEye", "SeatAim": "SpotAim"}
TURNS = {"SeatYaw": "SpotYaw", "SeatStartYaw": "SpotStartYaw"}
INSTANCE_FIELDS = ("SeatIndex", *VECTORS, *TURNS, "SeatRoot")
VARIABLES = {"SeatIndex": pp.array(pp.INT), **{n: pp.array(pp.VEC) for n in (*VECTORS, "SeatRoot")}, **{n: pp.array(pp.REAL) for n in TURNS}}
FUNCTIONS = ("FollowSeats",)


def build(bp):
    g, _ = pp.function(bp, "FollowSeats")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    part = lambda path: pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(path)), path)  # noqa: E731
    rest, network = part(REST), part(NETWORK)
    piece = g.get("FurnitureActor")
    frame = g.pure("Actor:GetTransform", target=piece)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=piece)), "Yaw")
    spot, n, _ = g.loop(g.get("SeatIndex"))

    def write(owner, path, name, item):
        g.run(ARRAY + "Array_Set", TargetArray=g.get(name, pp.class_path(path), owner), Index=spot, Item=item, bSizeToFit=False)

    for mine, theirs in VECTORS.items():
        write(rest, REST, theirs, g.op("TransformLocation", T=frame, Location=g.item(g.get(mine), n)))
    for mine, theirs in TURNS.items():
        write(rest, REST, theirs, g.op("Add_DoubleDouble", A=g.item(g.get(mine), n), B=yaw))
    write(network, NETWORK, "RootBases", g.op("TransformLocation", T=frame, Location=g.item(g.get("SeatRoot"), n)))


def props(row, model, measurements):
    """The piece's spots in its own frame at the exported place."""
    home, turn = model.get_actor_transform(), model.get_actor_rotation().yaw
    local = lambda cm: u.MathLibrary.inverse_transform_location(home, u.Vector(*cm))  # noqa: E731
    spots = [(i, s) for i, s in enumerate(measurements["spawn"]["rest"]["spots"]) if s["item"] == row["id"]]
    return {"SeatIndex": [i for i, _ in spots], "SeatEye": [local(s["eye"]["unreal"]) for _, s in spots],
            "SeatAim": [local(s["aim"]["unreal"]) for _, s in spots], "SeatRoot": [local(s["networkRoot"]["baseCm"]) for _, s in spots],
            "SeatYaw": [s["yaw"] - turn for _, s in spots], "SeatStartYaw": [s["startYaw"] - turn for _, s in spots]}
