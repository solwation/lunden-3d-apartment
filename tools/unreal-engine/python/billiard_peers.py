"""#3002: the other players at the clubhouse table in BP_LundenBilliards (src/billiards.js, src/main.js).

- Our cue on the wire: while the table's cue shows and no stroke plays, BPC_LundenNetwork.CueWire is "dx,dz,w" (the
  table-local aim and the charge, 0 while only aiming), else empty: billiards.js cueState as main.js sends it in `cq`; the
  launcher sends it (unreal/Launcher/PlayerRoom.cs PresenceFrame's sixteenth row).
- Their cues: the launcher's "cq" rows reach BPC_LundenNetworkPeers.Cues (player id -> dx, dz, w). While the balls rest,
  one remote cue per aiming player lies behind our cue ball along their aim, drawn back by their charge and eased between
  the 5 Hz states (billiards.js updateRemoteCues); at most REMOTE of them.
- The board names a seat's player: "name (Spelare n)" (billiards.js seatLabel, src/main.js net.name: our own name or the
  figure's).
Deviation: the figures' arms do not hold the cue while aiming (src/ghosts.js cueRig); the figures keep their own pose.
"""
import unreal as u

import player_parts as pp
import build_network as net
from build_network_peers import local_value, string_eq
import billiard_physics as physics
import billiard_rules as rules

K, A, MAP, S = "KismetSystemLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:", "KismetStringLibrary:"
NET = pp.class_path(net.COMPONENT)
PEERS = pp.class_path(net.PEERS)
REMOTE = 3  # *guess*: remote cues shown at once (the web draws one per aiming player; a table has two seats)
VARIABLES = {"RemoteCues": pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())), "RemotePulls": pp.array(pp.REAL),
             "RemoteShown": pp.INT, "CueWireSent": pp.STRING, "SeatNames": pp.STRING}


def _component(g, path):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(path))
    return pp.cast_component(g, found, path)


def place_graph(bp, base, c, table):
    """PlaceCue(Target, Origin, Dir, Back): billiards.js placeCue: the tip 2 ball radii plus Back behind Origin (table
    metres) against Dir, the axis tip-to-butt (-dx, 0.12, -dz) in the world, the mesh's +Z towards the tip."""
    g, p = pp.function(bp, "PlaceCue", [("Target", pp.BP.get_object_reference_type(u.Actor.static_class())), ("Origin", pp.VEC),
                                        ("Dir", pp.VEC), ("Back", pp.REAL)])
    d = p["Dir"]
    tip = physics.sub(g, p["Origin"], physics.mul(g, d, physics.f(g, "Add", A=2 * c["ballR"], B=p["Back"])))
    dx, dz = physics.xy(g, d)
    flat = physics.add(g, physics.mul(g, physics.div(g, g.get("AxisX"), 100), g.op("Multiply_DoubleDouble", A=dx, B=-1)),
                       physics.mul(g, physics.div(g, g.get("AxisZ"), 100), g.op("Multiply_DoubleDouble", A=dz, B=-1)))
    axis = g.op("Normal", A=physics.add(g, flat, "0,0,0.12"), Tolerance=1e-8)
    start = g.pure(base + "TableToWorld", result="World", Spot=tip, Height=table["heightCm"] + c["ballR"] * 100)
    centre = physics.add(g, start, physics.mul(g, axis, c["cueLength"] * 50))
    g.run("Actor:K2_SetActorLocationAndRotation", p["Target"], NewLocation=centre,
          NewRotation=g.op("MakeRotFromZ", Z=physics.mul(g, axis, -1)), bSweep=False, bTeleport=True)


def wire_graph(bp, base):
    """SendCue(Show): our cue for the launcher (billiards.js cueState: shown and not striking)."""
    g, p = pp.function(bp, "SendCue", [("Show", pp.BOOL)])
    transport = _component(g, net.COMPONENT)
    g.branch(g.pure(K + "IsValid", Object=transport))
    dx, dz = physics.xy(g, g.get("AimDir"))

    def text(value):
        return g.pure(S + "Conv_DoubleToString", InDouble=g.op("Divide_DoubleDouble", A=g.op(
            "Conv_Int64ToDouble", InInt=g.op("Round64", A=g.op("Multiply_DoubleDouble", A=value, B=1e4))), B=1e4))
    aiming = g.op("BooleanAND", A=p["Show"], B=g.op("LessEqual_DoubleDouble", A=g.get("StrokeT"), B=0))
    wire = rules.join(g, text(dx), ",", text(dz), ",", text(g.pure(base + "ChargePower", result="Power")))
    g.set("CueWireSent", g.op("SelectString", A=wire, B="", bPickA=aiming))
    g.set("CueWire", g.get("CueWireSent"), owner=NET, target=transport)


def remote_graph(bp, base, c):
    """DrawRemoteCues(Delta): billiards.js updateRemoteCues, while the balls rest."""
    g, p = pp.function(bp, "DrawRemoteCues", [("Delta", pp.REAL)])
    still = g.op("Not_PreBool", A=g.op("BooleanOR", A=g.pure(base + "IsMoving", result="Moving"),
                                       B=g.op("BooleanOR", A=g.get("InShot"), B=g.op("Greater_DoubleDouble", A=g.get("StrokeT"), B=0))))
    receiver = _component(g, net.PEERS)
    values = g.node_of(MAP + "Map_Values", TargetMap=g.get("Cues", PEERS, receiver))
    cues = local_value(g, "Their", pp.array(pp.VEC), pp.out(values, "Values"))
    ok = g.op("BooleanAND", A=still, B=g.pure(K + "IsValid", Object=receiver))
    count = local_value(g, "Count", pp.INT, g.op("SelectInt", A=g.op("Min", A=g.pure(A + "Array_Length", TargetArray=cues), B=REMOTE),
                                                     B=0, bPickA=ok))
    g.set("RemoteShown", count)
    i, done = g.count(0, REMOTE - 1)
    actor = g.item(g.get("RemoteCues"), i)
    g.branch(g.pure(K + "IsValid", Object=actor))
    hide = g.branch(g.op("Less_IntInt", A=i, B=count))
    q = g.item(cues, i)
    qx, qz = physics.xy(g, q)
    goal = physics.f(g, "Multiply", A=g.op("FMax", A=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=q), "Z"), B=0),
                     B=c["chargePull"])
    pull = g.item(g.get("RemotePulls"), i)
    eased = physics.f(g, "Add", A=pull, B=physics.f(g, "Multiply", A=physics.f(g, "Subtract", A=goal, B=pull),
                                                 B=g.op("FMin", A=1, B=physics.f(g, "Multiply", A=p["Delta"], B=8))))
    physics.array_set(g, "RemotePulls", i, eased)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=False)
    g.run(base + "PlaceCue", Target=actor, Origin=g.item(g.get("Positions"), 0),
          Dir=g.op("Normal", A=physics.vec(g, qx, qz), Tolerance=1e-8), Back=g.item(g.get("RemotePulls"), i))
    h = g.fork(hide, g.y + 400)
    h.run("Actor:SetActorHiddenInGame", actor, bNewHidden=True)
    physics.array_set(h, "RemotePulls", i, 0)


def label_graph(bp):
    """SeatLabel(Index): billiards.js seatLabel: 'name (Spelare n)' when the seat's player has a name, else 'Spelare n'
    (main.js net.name: our own name for our seat, else the figure's)."""
    g, p = pp.function(bp, "SeatLabel", [("Index", pp.INT)], [("Label", pp.STRING)])
    plain = []
    id_ = local_value(g, "Id", pp.STRING, g.op("SelectString", A=g.item(g.get("Seats"), g.op("Max", A=p["Index"], B=0)), B="", bPickA=g.op(
        "BooleanAND", A=g.op("Less_IntInt", A=p["Index"], B=g.pure(A + "Array_Length", TargetArray=g.get("Seats"))),
        B=g.op("GreaterEqual_IntInt", A=p["Index"], B=0))))
    plain.append(g.branch(g.op("BooleanAND", A=g.get("Shared"), B=g.op("Not_PreBool", A=string_eq(g, id_, "")))))
    theirs = g.branch(string_eq(g, id_, g.get("OwnId")))
    transport = _component(g, net.COMPONENT)
    plain.append(g.branch(g.pure(K + "IsValid", Object=transport)))
    name = g.get("DisplayName", NET, transport)
    plain.append(g.branch(g.op("Not_PreBool", A=string_eq(g, name, ""))))
    g.ret(Label=rules.join(g, name, " (", rules.player(g, p["Index"]), ")"))
    t = g.fork(theirs, g.y + 400)
    receiver = _component(t, net.PEERS)
    plain.append(t.branch(t.pure(K + "IsValid", Object=receiver)))
    named = t.node_of(PEERS + ":PeerName", receiver, Id=id_)
    plain.append(t.branch(t.op("BooleanAND", A=pp.out(named, "Found"), B=t.op("Not_PreBool", A=string_eq(t, pp.out(named, "Name"), "")))))
    t.ret(Label=rules.join(t, pp.out(named, "Name"), " (", rules.player(t, p["Index"]), ")"))
    for k, pin in enumerate(plain):
        r = g.fork(pin, g.y + 800 + 150 * k)
        r.ret(Label=rules.player(r, p["Index"]))


def watch_graph(bp, base):
    """WatchSeats(): the board is drawn again when a seat's name changes (a figure's name comes after the table)."""
    g, _ = pp.function(bp, "WatchSeats")
    g.branch(g.get("Shared"))
    names = rules.join(g, g.pure(base + "SeatLabel", result="Label", Index=0), "|", g.pure(base + "SeatLabel", result="Label", Index=1))
    now = local_value(g, "Names", pp.STRING, names)
    g.branch(g.pure(S + "NotEqual_StrStr", A=now, B=g.get("SeatNames")))
    g.set("SeatNames", now)
    g.set("Dirty", True)


def install(bp, base, c, table):
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:  # (the level sets RemoteCues; the PIE test reads RemoteShown)
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    place_graph(bp, base, c, table)
    wire_graph(bp, base)
    remote_graph(bp, base, c)
    label_graph(bp)
    watch_graph(bp, base)
