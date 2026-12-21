"""#3026: dancing in the clubhouse (src/playroommusic.js toggleDance / cycleDance / tick / danceActive, src/dancescore.js
DanceTime, src/main.js updateDanceButton) on BP_LundenDj, built by build_dj.py:

- DanceButtonUse(): E on the booth's DANSA: the floss, or stop. ReadDanceKey (in StepDance): G anywhere in the clubhouse
  steps on: the floss, Gangnam Style, stop; the HUD says what G does next when the music starts, on the way in and after
  each step (the web's button). Only while a deck plays, or to stop;
- SetDance(Kind): our dance: BPC_LundenNetwork.DanceCode (the room's `dn`: the others see it), the mirror image and our
  body (BP_LundenMirror.StartOwnDance). It ends with the music, outside the clubhouse, or DANCE.stepAway from its start;
- the seconds on the disco floor (the speakers' bounds) go to `danceSeconds` (the medal, and the points up to the day's
  ceiling), saved ten at a time and when the dance ends instead of the web's every second;
- DanceLit: DANSA is lit and pressed while anybody dances: we, or a player the room says is (BPC_LundenNetworkPeers.Dancers;
  the web looks for them inside the room, where alone one can dance)."""
import unreal as u

import player_parts as pp
import build_network as net
import build_stats as stats
import river_fishing_input as inputs
import say_hud
from build_network_peers import local_value

PEERS = pp.class_path(net.PEERS)
NET = pp.class_path(net.COMPONENT)
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror"
KEY = "G"
SAVE_EVERY = 10.0  # s of dancing per save (*guess*: the web writes its localStorage every second)


def variables(actor, mesh):
    return {"DanceButton": actor, "DanceFace": mesh, "DanceLit": pp.BOOL, "DanceKind": pp.INT, "DanceAt": pp.VEC,
            "DanceFraction": pp.REAL, "DanceOffered": pp.BOOL, "DanceKeyHeld": pp.BOOL}


def _side(g, y=500):
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out=None)
    g.exec = pp.out(seq, "then_1")
    return g.fork(pp.out(seq, "then_0"), g.y + y)


def _inside(g, at, x0, x1, y0, y1):
    x, y, _ = (pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=at), k) for k in ("X", "Y", "Z"))
    ok = lambda v, lo, hi: g.op("InRange_FloatFloat", Value=v, Min=lo, Max=hi, InclusiveMin=True, InclusiveMax=True)  # noqa: E731
    return g.op("BooleanAND", A=ok(x, x0, x1), B=ok(y, y0, y1))


def build(bp, c, me):
    dance, texts = c["dance"], c["texts"]["danceNext"]
    rx, ry = (v * 100.0 for v in c["speakers"]["room"])
    w, d = dance["size"]
    floor = c["speakers"]["bounds"]

    say_hud.build(bp)

    # DanceMusic() -> Playing: a deck plays (PlayroomMusic.state 'playing')
    g, _ = pp.function(bp, "DanceMusic", [], [("Playing", pp.BOOL)], pure=True)
    g.ret(Playing=g.op("BooleanOR", A=g.item(g.get("On"), 0), B=g.item(g.get("On"), 1)))

    # DanceHint(): what G does next (updateDanceButton)
    g, _ = pp.function(bp, "DanceHint")
    now = g.get("DanceKind")
    words = g.op("SelectString", A=texts[1], B=g.op("SelectString", A=texts[2], B=texts[0], bPickA=g.op("EqualEqual_IntInt", A=now, B=2)),
                 bPickA=g.op("EqualEqual_IntInt", A=now, B=1))
    g.run(me + "Say", Text=net.join(g, [KEY, ": ", words]))

    # FlushDance(): the whole seconds danced so far
    g, _ = pp.function(bp, "FlushDance")
    whole = g.op("FFloor", A=g.get("DanceFraction"))
    g.branch(g.op("Greater_IntInt", A=whole, B=0))
    g.run(stats.ME + "Bump", stats.local_stats(g), Key="danceSeconds", Amount=whole)
    g.set("DanceFraction", g.op("Fraction", A=g.get("DanceFraction")))

    # SetDance(Kind)
    g, p = pp.function(bp, "SetDance", [("Kind", pp.INT)])
    g.branch(g.op("NotEqual_IntInt", A=p["Kind"], B=g.get("DanceKind")))
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    begin = _side(g)
    begin.branch(begin.op("EqualEqual_IntInt", A=begin.get("DanceKind"), B=0))
    begin.set("DanceAt", inputs.location(begin, who))
    end = _side(g, 900)
    end.branch(end.op("EqualEqual_IntInt", A=p["Kind"], B=0))
    end.run(me + "FlushDance")
    end.set("DanceFraction", 0.0)
    g.set("DanceKind", p["Kind"])
    sent = _side(g, 1300)
    wire = net.component(sent, who, net.COMPONENT)
    sent.branch(sent.pure(net.K + "IsValid", Object=wire))
    sent.set("DanceCode", p["Kind"], NET, wire)
    own = _side(g, 1700)
    mirror = own.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(MIRROR))
    own.branch(own.pure(net.K + "IsValid", Object=mirror))
    typed = own.cast(mirror, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(MIRROR)))
    own.run(pp.class_path(MIRROR) + ":StartOwnDance", typed, Kind=p["Kind"])

    # DanceButtonUse(): toggleDance: canDance, then the floss or stop
    can = lambda g: g.op("BooleanOR", A=g.pure(me + "DanceMusic", result="Playing"),  # noqa: E731
                         B=g.op("Greater_IntInt", A=g.get("DanceKind"), B=0))
    g, _ = pp.function(bp, "DanceButtonUse")
    g.branch(can(g))
    g.run(me + "SetDance", Kind=g.op("SelectInt", A=1, B=0, bPickA=g.op("EqualEqual_IntInt", A=g.get("DanceKind"), B=0)))
    g.run(me + "DanceHint")

    # DanceKey(): cycleDance: none, the floss, Gangnam Style, none
    g, _ = pp.function(bp, "DanceKey")
    g.branch(can(g))
    g.run(me + "SetDance", Kind=g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("DanceKind"), B=1), B=3))
    g.run(me + "DanceHint")

    # StepDance(Delta): every tick
    g, p = pp.function(bp, "StepDance", [("Delta", pp.REAL)])
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    at = inputs.location(g, who)
    here = _inside(g, at, rx - w / 2, rx + w / 2, ry - d / 2, ry + d / 2)
    offered = local_value(g, "Offer", pp.BOOL, g.op("BooleanAND", A=here, B=can(g)))
    stop = _side(g)
    stop.branch(stop.op("Greater_IntInt", A=stop.get("DanceKind"), B=0))
    apart = stop.pure("KismetMathLibrary:VSizeXY", A=stop.op("Subtract_VectorVector", A=at, B=stop.get("DanceAt")))
    over = stop.op("BooleanOR", A=stop.op("Not_PreBool", A=here), B=stop.op("BooleanOR",
                   A=stop.op("Not_PreBool", A=stop.pure(me + "DanceMusic", result="Playing")),
                   B=stop.op("Greater_DoubleDouble", A=apart, B=dance["stepAway"])))
    on = stop.branch(over)
    stop.run(me + "SetDance", Kind=0)
    # the seconds on the floor; a step off it drops the fraction (DanceTime)
    t = stop.fork(on, stop.y + 400)
    off = t.branch(t.op("BooleanAND", A=_inside(t, at, rx + floor["x0"] * 100, rx + floor["x1"] * 100, ry + floor["z0"] * 100, ry + floor["z1"] * 100),
                        B=t.op("InRange_FloatFloat", Value=p["Delta"], Min=0.0, Max=1.0, InclusiveMin=False, InclusiveMax=True)))
    t.set("DanceFraction", t.op("Add_DoubleDouble", A=t.get("DanceFraction"), B=p["Delta"]))
    t.branch(t.op("GreaterEqual_DoubleDouble", A=t.get("DanceFraction"), B=SAVE_EVERY))
    t.run(me + "FlushDance")
    f = t.fork(off, t.y + 300)
    f.run(me + "FlushDance")
    f.set("DanceFraction", 0.0)
    # the hint once when it is offered, and G
    hint = _side(g, 1500)
    hint.branch(hint.op("BooleanAND", A=offered, B=hint.op("Not_PreBool", A=hint.get("DanceOffered"))))
    hint.run(me + "DanceHint")
    g.set("DanceOffered", offered)
    key = _side(g, 1900)
    pc = inputs.controller(key)
    key.branch(inputs.valid(key, pc))
    down = local_value(key, "GDown", pp.BOOL, key.pure("PlayerController:IsInputKeyDown", target=pc, Key=KEY))
    rising = local_value(key, "GRising", pp.BOOL, key.op("BooleanAND", A=down, B=key.op("Not_PreBool", A=key.get("DanceKeyHeld"))))
    key.set("DanceKeyHeld", down)  # (one step per press, however long it is held)
    key.branch(key.op("BooleanAND", A=rising, B=offered))
    key.run(me + "DanceKey")
    # DANSA's lamp
    peers = net.component(g, who, net.PEERS)
    others = g.op("BooleanAND", A=g.pure(me + "DanceMusic", result="Playing"), B=g.op("Greater_IntInt", A=g.get("Dancers", PEERS, peers), B=0))
    lit = local_value(g, "Lit", pp.BOOL, g.op("BooleanOR", A=g.op("Greater_IntInt", A=g.get("DanceKind"), B=0), B=others))
    g.branch(g.op("NotEqual_BoolBool", A=lit, B=g.get("DanceLit")))
    g.set("DanceLit", lit)
    g.run(me + "Draw")
