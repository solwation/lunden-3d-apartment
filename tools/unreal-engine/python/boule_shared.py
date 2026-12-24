"""#2681: the courtyard boule shared with the room (cloudflare/roomboule.js, src/bouleclient.js), installed into
BP_LundenBoule by courtyard_boule.py.

The room is authoritative. While the game is in a room the court never plays a throw on its own: E in the circle sends
`shared bl t q x y` (the aim in Unreal cm; `c` collects a scored round), the lectern's buttons `shared bl m q` /
`shared bl r q`, and the board shows only what the room has accepted. The launcher (unreal/Launcher/SharedBoule.cs) keeps
two rows in its Shared table:
  boule  q phase turn jackTeam round left0 left1 score0 score1 invalidJack roundPoints + 7 x (active x y)  (Unreal cm)
  boulea q index fromX fromY fromZ toX toY vx vy flight arc elapsedMs ms   the throw that made revision q, from the
         room's own seed (src/boulesync.js playBoule)
and an event `seq blw why` for a refused command. SyncShared (every tick) reads them from BPC_LundenSharedRoom's last
packet: a new revision that directly follows the one on the court flies and rolls with the room's landing point and
speed on the court's own physics (as the web replays it), then snaps to the room's end state; any other revision (a
late join, a reconnect, a missed revision, a new round) is applied at once. Outside a room the court plays locally.
"""

import unreal as u

import boule_physics as physics
import player_parts as pp

ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
STRINGS = pp.array(pp.STRING)
FUNCTIONS = ("SyncShared", "ReadBoule", "ApplyEnd", "StartSharedThrow", "EndThrow", "SendBoule", "SendCourt", "SendDesk",
             "Refused")
# src/bouleclient.js reasons (a refusal from the room, shown as the chat line's notice for 3 s)
REASONS = {"away": "Ställ dig vid banan eller i kastringen", "turn": "Det andra laget ska kasta",
           "busy": "Vänta tills klotet ligger still", "stale": "Banan uppdaterades – försök igen",
           "fast": "Vänta ett ögonblick", "over": "Partiet är slut – välj Nytt parti på pulpeten"}
PENDING = 5.0  # BOULE.sync.pendingMs: a command without an answer frees the court again
WAITING = "Väntar på gemensamma banan…"  # src/bouleclient.js (boule-contract.json texts.waiting)


def variables():
    return {"Room": pp.BP.get_object_reference_type(u.load_class(None, RC)), "Shared": pp.BOOL, "SharedQ": pp.INT,
            "SharedEnd": STRINGS, "SharedThrow": pp.BOOL, "SeenPacket": pp.STRING, "PendingAt": pp.REAL,
            "LastRefusal": pp.INT}


def defaults():
    return {"SharedQ": -1, "PendingAt": -100.0}


def text(g, value):
    return g.pure(S + "Conv_StringToInt", InString=value)


def real(g, value):
    return g.pure(S + "Conv_StringToDouble", InString=value)


def num(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def eq(g, a, b):
    return g.pure(S + "EqualEqual_StrStr", A=a, B=b)


def install(bp, base, conf, circle_z):
    import build_network_peers as peers  # (needs the network module path, like build_tasks)

    # ApplyEnd: the room's end state (SharedEnd) on the court
    g, _ = pp.function(bp, "ApplyEnd")
    f = g.get("SharedEnd")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=12 + 3 * (2 * conf["balls"] + 1)))
    for name in ("Busy", "Flying", "Rolling", "SharedThrow"):
        g.set(name, False)
    g.set("Accumulator", 0)
    g.set("Elapsed", 0)
    g.set("Phase", text(g, g.item(f, 2)))
    g.set("Turn", text(g, g.item(f, 3)))
    g.set("JackTeam", text(g, g.item(f, 4)))
    g.set("EndNumber", text(g, g.item(f, 5)))
    for side in range(2):
        physics.array_set(g, "Left", side, text(g, g.item(f, 6 + side)))
        physics.array_set(g, "Score", side, text(g, g.item(f, 8 + side)))
    g.set("InvalidJack", eq(g, g.item(f, 10), "1"))
    g.set("RoundPoints", text(g, g.item(f, 11)))
    i, _ = g.count(0, 2 * conf["balls"])
    at = g.op("Add_IntInt", A=12, B=g.op("Multiply_IntInt", A=3, B=i))
    physics.array_set(g, "Active", i, eq(g, g.item(f, at), "1"))
    physics.array_set(g, "Positions", i, physics.point(g, real(g, g.item(f, g.op("Add_IntInt", A=at, B=1))),
                                                       real(g, g.item(f, g.op("Add_IntInt", A=at, B=2)))))
    physics.array_set(g, "Velocities", i, physics.ZERO)

    # StartSharedThrow(Action): the throw that made the new revision, flown and rolled on the court from where it is now
    g, p = pp.function(bp, "StartSharedThrow", [("Action", STRINGS)])
    a = p["Action"]
    index = text(g, g.item(a, 2))
    g.set("FlightIndex", index)
    physics.array_set(g, "Active", index, False)
    start = g.op("MakeVector", X=real(g, g.item(a, 3)), Y=real(g, g.item(a, 4)), Z=real(g, g.item(a, 5)))
    g.set("FlightFrom", start)
    g.set("FlightPosition", start)
    height = g.op("Add_DoubleDouble", A=circle_z, B=g.item(g.get("Radii"), index))
    g.set("FlightTo", g.op("MakeVector", X=real(g, g.item(a, 6)), Y=real(g, g.item(a, 7)), Z=height))
    g.set("FlightVelocity", physics.point(g, real(g, g.item(a, 8)), real(g, g.item(a, 9))))
    g.set("FlightDuration", real(g, g.item(a, 10)))
    g.set("FlightArc", real(g, g.item(a, 11)))
    g.set("Elapsed", g.op("Divide_DoubleDouble", A=real(g, g.item(a, 12)), B=1000))
    g.set("Accumulator", 0)
    g.set("SharedThrow", True)
    g.set("Busy", True)
    g.set("Flying", True)
    g.run(base + "UpdateBoard")
    g.run(base + "DrawBalls")

    # EndThrow: a thrown ball came to rest (courtyard_boule.simulate_graph); a room throw ends on the room's state
    g, _ = pp.function(bp, "EndThrow")
    local = g.branch(g.get("SharedThrow"))
    g.run(base + "ApplyEnd")
    g.fork(local, 400).run(base + "FinishThrow")

    # ReadBoule(State, Action): a `boule` row (and the `boulea` row of the same packet, or an empty array)
    g, p = pp.function(bp, "ReadBoule", [("State", STRINGS), ("Action", STRINGS)])
    state, action = p["State"], p["Action"]
    q = text(g, g.item(state, 1))
    g.branch(g.op("NotEqual_IntInt", A=q, B=g.get("SharedQ")))
    # (kept before SharedQ changes: a pure node is read only when the branch below runs)
    follows = peers.local_value(g, "Follows", pp.BOOL, g.op("EqualEqual_IntInt", A=g.get("SharedQ"), B=g.op("Subtract_IntInt", A=q, B=1)))
    g.set("Shared", True)
    g.set("SharedQ", q)
    g.set("PendingAt", -100.0)
    # a throw still on its way to the previous state lands there first
    unfinished = g.branch(g.get("SharedThrow"))
    g.run(base + "ApplyEnd")
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(unfinished, pp.inp(after, "execute"))
    g.set("SharedEnd", state)
    # (a Blueprint AND reads both sides: the action's length is tested on its own before its cells are read)
    none = g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=action), B=14))
    thrown = eq(g, g.item(action, 1), g.item(state, 1))
    running = g.op("Less_DoubleDouble", A=real(g, g.item(action, 12)), B=real(g, g.item(action, 13)))
    instant = g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=thrown, B=running), B=follows))
    g.run(base + "StartSharedThrow", Action=action)
    h = g.fork(instant, 500)
    pp.link(none, pp.inp(h.run(base + "ApplyEnd"), "execute"))
    h.run(base + "UpdateBoard")
    h.run(base + "DrawBalls")
    h.run(base + "Verdict")

    # Refused(Why): the room's answer to our own command
    g, p = pp.function(bp, "Refused", [("Why", pp.STRING)])
    g.set("PendingAt", -100.0)
    words = g.op("SelectString", A=REASONS["stale"], B="Kastet kunde inte godkännas", bPickA=eq(g, p["Why"], "stale"))
    for key, line in REASONS.items():
        if key != "stale":
            words = g.op("SelectString", A=line, B=words, bPickA=eq(g, p["Why"], key))
    g.set("ChatNotice", words, RC, g.get("Room"))
    g.set("NoticeAt", g.pure("GameplayStatics:GetRealTimeSeconds"), RC, g.get("Room"))

    # SyncShared: once a tick, the room's boule rows from the launcher's last Shared packet
    g, _ = pp.function(bp, "SyncShared")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=RC), ROOM))
    joined = g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")),
                  B=g.get("Joined", RC, g.get("Room")))
    offline = g.branch(joined)
    o = g.fork(offline, 1400)  # out of the room: the court plays locally again, from where it is
    o.branch(o.get("Shared"))
    o.set("Shared", False)
    o.set("SharedQ", -1)
    o.set("SeenPacket", "")
    packet = g.get("Previous", RC, g.get("Room"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("SeenPacket")))
    g.set("SeenPacket", packet)
    state = peers.local_value(g, "StateRow", STRINGS, peers.split(g, "", "\t"))
    action = peers.local_value(g, "ActionRow", STRINGS, peers.split(g, "", "\t"))
    rows = peers.local_value(g, "Rows", STRINGS, peers.split(g, g.get("SeenPacket"), "\n"))
    row, _, done = g.loop(rows)
    fields = peers.split(g, row, "\t")
    not_state = g.branch(eq(g, g.item(fields, 0), "boule"))
    set_state = g.g.add_set_local_variable_node("StateRow")
    g.step(set_state)
    pp.feed(set_state, "StateRow", fields)
    h = g.fork(not_state, 300)
    not_action = h.branch(eq(h, h.item(fields, 0), "boulea"))
    set_action = h.g.add_set_local_variable_node("ActionRow")
    h.step(set_action)
    pp.feed(set_action, "ActionRow", fields)
    k = h.fork(not_action, 600)  # `seq blw why`: a refusal of our own command, once
    k.branch(k.op("EqualEqual_IntInt", A=k.pure(A + "Array_Length", TargetArray=fields), B=3))
    k.branch(eq(k, k.item(fields, 1), "blw"))
    seq = text(k, k.item(fields, 0))
    k.branch(k.op("Greater_IntInt", A=seq, B=k.get("LastRefusal")))
    k.set("LastRefusal", seq)
    k.run(base + "Refused", Why=k.item(fields, 2))
    g = g.fork(done, 900)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=state), B=1))
    g.run(base + "ReadBoule", State=state, Action=action)

    # SendBoule(Command) -> Sent: one command at a time, until the room answers (or PENDING s pass)
    g, p = pp.function(bp, "SendBoule", [("Command", pp.STRING)], [("Sent", pp.BOOL)])
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    waiting = g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("PendingAt")), B=PENDING)
    free = g.branch(g.op("BooleanOR", A=waiting, B=g.get("Busy")))
    g.set("ChatNotice", "Vänta tills kastet är bekräftat och klotet ligger still", RC, g.get("Room"))
    g.set("NoticeAt", now, RC, g.get("Room"))
    g.ret(Sent=False)
    g = g.fork(free, 400)
    command = g.pure(RC + ":SendShared", g.get("Room"),
                     result="Sent", Command=p["Command"])
    sent = g.branch(command)
    g.set("PendingAt", g.pure("GameplayStatics:GetRealTimeSeconds"))
    g.ret(Sent=True)
    g.fork(sent, 600).ret(Sent=False)

    # SendCourt(Aim): E in the circle (src/bouleclient.js command: a scored round is collected, a finished game waits)
    g, p = pp.function(bp, "SendCourt", [("Aim", pp.VEC)])
    over = g.branch(g.op("NotEqual_IntInt", A=g.get("Phase"), B=3))
    x, y = physics.axis(g, p["Aim"])
    head = g.op("SelectString", A="shared\tbl\tc\t", B="shared\tbl\tt\t", bPickA=g.op("EqualEqual_IntInt", A=g.get("Phase"), B=2))
    aim = g.op("SelectString", A="", B=g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A="\t", B=g.pure(S + "Conv_DoubleToString", InDouble=x)),
                                               B=g.pure(S + "Concat_StrStr", A="\t", B=g.pure(S + "Conv_DoubleToString", InDouble=y))),
               bPickA=g.op("EqualEqual_IntInt", A=g.get("Phase"), B=2))
    sending = g.run(base + "SendBoule", Command=g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=head, B=num(g, g.get("SharedQ"))), B=aim))
    g.branch(pp.out(sending, "Sent"))
    g.set("Participated", True)
    g.run(base + "Notice", Text=WAITING)
    o = g.fork(over, 400)
    o.set("ChatNotice", REASONS["over"], RC, o.get("Room"))
    o.set("NoticeAt", o.pure("GameplayStatics:GetRealTimeSeconds"), RC, o.get("Room"))

    # SendDesk(Round): the lectern's "Ny omgång" (m) or "Nytt parti" (r)
    g, p = pp.function(bp, "SendDesk", [("Round", pp.BOOL)])
    head = g.op("SelectString", A="shared\tbl\tm\t", B="shared\tbl\tr\t", bPickA=p["Round"])
    sending = g.run(base + "SendBoule", Command=g.pure(S + "Concat_StrStr", A=head, B=num(g, g.get("SharedQ"))))
    g.branch(pp.out(sending, "Sent"))
    g.set("Participated", True)
