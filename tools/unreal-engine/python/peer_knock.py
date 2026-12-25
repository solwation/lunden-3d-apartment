"""#2348: another player's figure flinches when it is hit and collapses when it is knocked out (src/avatarhit.js,
src/avatarknock.js, src/ghosts.js noteLives).

The launcher's "lv" row (PlayerRoom.cs PeerLives): id, the room's lives (-1 when the state carries none) and the nearest
armed player to the figure within AVATAR_KNOCK.range (Unreal x, y cm; empty for none), as the web's onlookers derive it:
a drop of the lives is a hit, a rise together with a teleport is a knockout (the room resets a knocked-out player to the
maximum and sends them to the start). BPC_LundenNetworkPeers.ReadLives gives BP_LundenPeer.ShowLives the values.

A hit (with a shooter near) kicks the torso and the head away from the shooter: the web's damped spring (`hitResponse`),
the body hit's amplitudes (`hitKick`, the head after the torso by `lag`), and the face grimaces (BPC_LundenLook
TriggerFlinch). A knockout sinks the figure into a squat, bends it forwards with the head down, and topples it about its
feet along the shot's direction (backwards when no shooter is near), where it stood, for AVATAR_KNOCK.total s; its name
tag is hidden meanwhile, then it appears at the new place. KnockStep, every tick after RideStep, writes the offsets to
BP_LundenAvatar.HitTorso / HitHead (avatar_turn.py adds them to the spine's and the head's lean) and tilts the Figure.

Differences from the web: only the onlookers' path exists (the room's life drop), so the shooter's own client also sees
a body flinch (the web there knows a head hit from its `hit` event) and every hit grimaces; one kick plays at a time (the
web sums up to `kicks`); the whole figure (pick box included) stays where it fell until the collapse ends, instead of only
its drawing; the arms keep their pose rather than going slack. The mirror's own flinch (`flinchSelf`) is not ported.
Numbers: avatar-contract.json `hit` and `knock` (src/config.js AVATAR_HIT, AVATAR_KNOCK).
"""
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp

CONTRACT = Path(__file__).resolve().parents[1] / "avatar-contract.json"
FUNCTIONS = ("ShowLives", "KnockStep")
RECEIVER_FUNCTIONS = ("ReadLives",)
S, A, MAP = "KismetStringLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:"
DEG = 180.0 / math.pi
# src/ghostinterp.js teleported: GHOST_PLAYBACK.teleportSpeed 45 m/s over one 0.2 s interval (the start is further than
# teleportMin 6 m from where a player is knocked out, and the respawn comes at once)
TELEPORT_CM = 45 * 0.2 * 100
VARIABLES = {"Lives": pp.INT, "LivesWas": pp.INT, "KnockNow": pp.BOOL, "HitAt": pp.VEC, "HitTurn": pp.ROT,
             "HitDir": pp.VEC, "HitF": pp.REAL, "HitS": pp.REAL, "HitAge": pp.REAL, "HitTorsoAmp": pp.VEC,
             "HitHeadAmp": pp.VEC, "KnockOn": pp.BOOL, "KnockWas": pp.BOOL, "KnockAge": pp.REAL, "KnockAt": pp.VEC,
             "KnockTurn": pp.ROT, "KnockDirF": pp.REAL, "KnockDirR": pp.REAL, "KnockSink": pp.REAL, "KnockTilt": pp.REAL,
             "FarAt": pp.REAL, "FarFrom": pp.VEC, "FarTurn": pp.ROT}
FAR_FRESH = 0.6  # s: the lives that come with a teleport arrive in the same state (*guess*: three table polls of margin)


def note_move(g):
    """In MoveTo, on a figure that already stood somewhere, after StartFeet / TargetFeet took the new position: a
    teleport notes when and from where (src/ghostinterp.js teleported), for ShowLives' knockout."""
    far = g.op("Greater_DoubleDouble", B=TELEPORT_CM,
               A=g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=g.get("TargetFeet"), B=g.get("StartFeet"))))
    g.set("FarAt", g.op("SelectFloat", A=g.pure("KismetSystemLibrary:GetGameTimeInSeconds"), B=g.get("FarAt"), bPickA=far))
    g.set("FarFrom", g.op("SelectVector", A=g.get("StartFeet"), B=g.get("FarFrom"), bPickA=far))
    g.set("FarTurn", g.op("SelectRotator", A=g.get("StartTurn"), B=g.get("FarTurn"), bPickA=far))


def spec():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    return {"hit": data["hit"], "knock": data["knock"]}


def stamp_bytes():
    return Path(__file__).read_bytes() + json.dumps(spec(), sort_keys=True).encode()


def response_constants(H):
    """src/avatarhit.js: the spring's angular rates and the peak that normalises it."""
    w = H["hz"] * 2 * math.pi
    wd = w * math.sqrt(1 - H["zeta"] ** 2)
    decay = H["zeta"] * w
    t_peak = math.atan2(wd, decay) / wd
    return wd, decay, math.exp(-decay * t_peak) * math.sin(wd * t_peak)


def hit_response(H, s):
    """hitResponse in Python (the tests compare against it)."""
    wd, decay, peak = response_constants(H)
    if not (s > 0) or s >= H["fade"][1]:
        return 0.0
    x = min(1.0, max(0.0, (s - H["fade"][0]) / (H["fade"][1] - H["fade"][0])))
    return math.exp(-decay * s) * math.sin(wd * s) / peak * (1 - x * x * (3 - 2 * x))


class Maths:
    def __init__(self, g):
        self.g = g

    def __getattr__(self, name):
        return lambda **pins: self.g.op(name, **pins)

    def add(self, a, b): return self.g.op("Add_DoubleDouble", A=a, B=b)
    def sub(self, a, b): return self.g.op("Subtract_DoubleDouble", A=a, B=b)
    def mul(self, a, b): return self.g.op("Multiply_DoubleDouble", A=a, B=b)
    def div(self, a, b): return self.g.op("Divide_DoubleDouble", A=a, B=b)
    def gt(self, a, b): return self.g.op("Greater_DoubleDouble", A=a, B=b)
    def lt(self, a, b): return self.g.op("Less_DoubleDouble", A=a, B=b)
    def pick(self, c, a, b): return self.g.op("SelectFloat", A=a, B=b, bPickA=c)
    def both(self, a, b): return self.g.op("BooleanAND", A=a, B=b)
    def either(self, a, b): return self.g.op("BooleanOR", A=a, B=b)
    def no(self, a): return self.g.op("Not_PreBool", A=a)
    def clamp(self, v, lo, hi): return self.g.op("FClamp", Value=v, Min=lo, Max=hi)
    def smooth(self, x):
        x = self.clamp(x, 0.0, 1.0)
        return self.mul(self.mul(x, x), self.sub(3.0, self.mul(x, 2.0)))
    def part(self, v, axis): return pp.out(self.g.node_of("KismetMathLibrary:BreakVector", InVec=v), axis)
    def rpart(self, r, axis): return pp.out(self.g.node_of("KismetMathLibrary:BreakRotator", InRot=r), axis)


def install(bp, rig, rig_path, look_path, child_actor):
    pp.variables(bp, VARIABLES)
    data = spec()
    H, K = data["hit"], data["knock"]
    own = pp.class_path("/Game/Lunden/Network/BP_LundenPeer") + ":"
    avatar_of = lambda g: child_actor(g, rig)  # noqa: E731

    # ShowLives(Lives, ShooterX, ShooterY, HasShooter): src/ghosts.js noteLives
    g, p = pp.function(bp, "ShowLives", [("Lives", pp.INT), ("ShooterX", pp.REAL), ("ShooterY", pp.REAL), ("HasShooter", pp.BOOL)])
    m = Maths(g)
    g.set("LivesWas", g.get("Lives"))
    g.set("Lives", p["Lives"])
    was, now = g.get("LivesWas"), g.get("Lives")
    known = m.both(g.op("GreaterEqual_IntInt", A=g.get("LivesWas"), B=0), g.op("GreaterEqual_IntInt", A=g.get("Lives"), B=0))
    g.branch(m.both(known, g.op("NotEqual_IntInt", A=was, B=now)))
    hit = g.op("Less_IntInt", A=g.get("Lives"), B=g.get("LivesWas"))
    since = m.sub(g.pure("KismetSystemLibrary:GetGameTimeInSeconds"), g.get("FarAt"))
    g.set("KnockNow", m.both(m.no(hit), m.lt(since, FAR_FRESH)))  # (lifeEvent 'ko': up together with a teleport)
    g.branch(m.either(hit, g.get("KnockNow")))
    # where it stood: before the teleport for a knockout, else where it is drawn now
    g.set("HitAt", g.op("SelectVector", A=g.get("FarFrom"), B=g.pure("Actor:K2_GetActorLocation"), bPickA=g.get("KnockNow")))
    g.set("HitTurn", g.op("SelectRotator", A=g.get("FarTurn"), B=g.pure("Actor:K2_GetActorRotation"), bPickA=g.get("KnockNow")))
    at = g.get("HitAt")
    away = g.op("MakeVector", X=m.sub(m.part(at, "X"), p["ShooterX"]), Y=m.sub(m.part(at, "Y"), p["ShooterY"]), Z=0.0)
    forward = lambda: g.op("GetForwardVector", InRot=g.get("HitTurn"))  # noqa: E731
    right = lambda: g.op("GetRightVector", InRot=g.get("HitTurn"))  # noqa: E731
    # the way the shot travelled (hitDir; no shooter near: from the front, so it falls over backwards)
    g.set("HitDir", g.op("SelectVector", A=g.op("Normal", A=away, Tolerance=0.0001), B=g.op("NegateVector", A=forward()),
                         bPickA=p["HasShooter"]))
    g.set("HitF", m.mul(g.op("Dot_VectorVector", A=g.get("HitDir"), B=forward()), -1.0))  # f > 0: from the front
    g.set("HitS", m.mul(g.op("Dot_VectorVector", A=g.get("HitDir"), B=right()), -1.0))  # s > 0: pushes to its left
    knock = g.get("KnockNow")
    g.set("KnockOn", m.either(g.get("KnockOn"), knock))
    g.set("KnockAge", m.pick(g.get("KnockNow"), 0.0, g.get("KnockAge")))
    g.set("KnockAt", g.op("SelectVector", A=g.get("HitAt"), B=g.get("KnockAt"), bPickA=g.get("KnockNow")))
    g.set("KnockTurn", g.op("SelectRotator", A=g.get("HitTurn"), B=g.get("KnockTurn"), bPickA=g.get("KnockNow")))
    g.set("KnockDirF", m.pick(g.get("KnockNow"), m.mul(g.get("HitF"), -1.0), g.get("KnockDirF")))
    g.set("KnockDirR", m.pick(g.get("KnockNow"), m.mul(g.get("HitS"), -1.0), g.get("KnockDirR")))
    # the flinch only with a shooter near (noteLives: `if (from)`); hitKick's body hit, in Unreal degrees: the web's
    # pitch (+ forwards) is the component-space roll, its roll (+ to the figure's right) the pitch, its yaw minus the yaw
    g.branch(p["HasShooter"])
    B = H["body"]
    f, s = g.get("HitF"), g.get("HitS")
    front = m.gt(g.get("HitF"), 0.0)
    torso_pitch = m.pick(front, m.mul(f, B["fold"] * DEG), m.mul(g.get("HitF"), -B["push"] * DEG))
    head_pitch = m.pick(m.gt(g.get("HitF"), 0.0), m.mul(g.get("HitF"), -B["head"] * DEG), m.mul(g.get("HitF"), B["whip"] * DEG))
    g.set("HitTorsoAmp", g.op("MakeVector", X=torso_pitch, Y=m.mul(s, -B["roll"] * DEG), Z=m.mul(g.get("HitS"), B["yaw"] * DEG)))
    g.set("HitHeadAmp", g.op("MakeVector", X=head_pitch, Y=m.mul(g.get("HitS"), B["head"] * DEG), Z=0.0))
    g.set("HitAge", 0.0)
    if rig and look_path:
        g.run(pp.class_path(look_path) + ":TriggerFlinch", g.get("Look", pp.class_path(rig_path), avatar_of(g)))  # (#2031)

    # KnockStep(Seconds): every tick, after RideStep
    g, p = pp.function(bp, "KnockStep", [("Seconds", pp.REAL)])
    m = Maths(g)
    g.set("HitAge", g.op("FMin", A=m.add(g.get("HitAge"), p["Seconds"]), B=9.0))
    wd, decay, peak = response_constants(H)
    f0, f1, cap = H["fade"][0], H["fade"][1], H["max"] * DEG

    def response(age):
        s_ = age()
        on = m.both(m.gt(s_, 0.0), m.lt(age(), f1))
        fade = m.sub(1.0, m.smooth(m.div(m.sub(age(), f0), f1 - f0)))
        wave = m.mul(m.mul(g.op("Exp", A=m.mul(age(), -decay)), g.op("Sin", A=m.mul(age(), wd))), fade)
        return m.pick(on, m.div(wave, peak), 0.0)

    a = response(lambda: g.get("HitAge"))
    b = response(lambda: m.sub(g.get("HitAge"), H["lag"]))
    capped = lambda v: m.clamp(v, -cap, cap)  # noqa: E731
    g.set("KnockAge", m.pick(g.get("KnockOn"), m.add(g.get("KnockAge"), p["Seconds"]), g.get("KnockAge")))
    g.set("KnockOn", m.both(g.get("KnockOn"), m.lt(g.get("KnockAge"), K["total"])))
    # knockPose: the squat, the forward bend and the head down over `sink` s, then the topple over `fall` s
    sink = m.pick(g.get("KnockOn"), m.smooth(m.div(g.get("KnockAge"), K["sink"])), 0.0)
    g.set("KnockSink", sink)
    t = lambda: m.clamp(m.div(m.sub(g.get("KnockAge"), K["sink"]), K["fall"]), 0.0, 1.0)  # noqa: E731
    tilt = m.mul(m.mul(m.smooth(t()), K["topple"]), m.add(0.4, m.mul(t(), 0.6)))
    g.set("KnockTilt", m.pick(g.get("KnockOn"), tilt, 0.0))
    if rig:
        avatar = avatar_of(g)
        torso, head = g.get("HitTorsoAmp"), g.get("HitHeadAmp")
        g.set("HitTorso", g.op("MakeRotator", Roll=m.add(capped(m.mul(m.part(torso, "X"), a)), m.mul(g.get("KnockSink"), K["lean"] * DEG)),
                                Pitch=capped(m.mul(m.part(torso, "Y"), a)), Yaw=capped(m.mul(m.part(torso, "Z"), a))),
              pp.class_path(rig_path), avatar)
        g.set("HitHead", g.op("MakeRotator", Roll=m.add(capped(m.mul(m.part(head, "X"), b)), m.mul(g.get("KnockSink"), K["head"] * DEG)),
                               Pitch=capped(m.mul(m.part(head, "Y"), b)), Yaw=capped(m.mul(m.part(head, "Z"), b))),
              pp.class_path(rig_path), avatar)
    ended = g.branch(g.get("KnockOn"))
    # where it fell, toppled about its feet towards the shot's direction (the axis: up x that direction, the actor's frame)
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=g.get("KnockAt"), NewRotation=g.get("KnockTurn"), bSweep=False, bTeleport=True)
    axis = g.op("MakeVector", X=m.mul(g.get("KnockDirR"), -1.0), Y=g.get("KnockDirF"), Z=0.0)
    g.run("SceneComponent:K2_SetRelativeRotation", g.get("Figure"),
          NewRotation=g.op("RotatorFromAxisAndAngle", Axis=axis, Angle=m.mul(g.get("KnockTilt"), DEG)), bSweep=False, bTeleport=True)
    lift = m.mul(g.op("Sin", A=g.op("FMin", A=g.get("KnockTilt"), B=math.pi / 2)), K["lift"] * 100)
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("Figure"), NewLocation=g.op("MakeVector", Z=lift), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetHiddenInGame", g.get("NameTag"), NewHidden=True, bPropagateToChildren=True)
    g.set("KnockWas", True)
    g.run(own + "Motion")
    done = g.fork(ended, 700)
    done.branch(done.get("KnockWas"))
    done.set("KnockWas", False)
    done.run("Actor:K2_SetActorLocationAndRotation", NewLocation=done.get("TargetFeet"), NewRotation=done.get("TargetTurn"),
             bSweep=False, bTeleport=True)
    done.run("SceneComponent:K2_SetRelativeRotation", done.get("Figure"), NewRotation=done.op("MakeRotator"), bSweep=False, bTeleport=True)
    done.run("SceneComponent:K2_SetRelativeLocation", done.get("Figure"), NewLocation=done.op("MakeVector"), bSweep=False, bTeleport=True)
    done.run("SceneComponent:SetHiddenInGame", done.get("NameTag"), NewHidden=False, bPropagateToChildren=True)
    done.run(own + "Motion")


def receiver_graph(bp, peer_path):
    """ReadLives(Fields): "lv", id, lives (-1 none), shooter x, y (empty: none)."""
    g, p = pp.function(bp, "ReadLives", [("Fields", pp.array(pp.STRING))])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=5),
                  B=g.pure(S + "EqualEqual_StrStr", A=g.item(fields, 0), B="lv")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    number = lambda i: g.pure(S + "Conv_StringToDouble", InString=g.item(fields, i))  # noqa: E731
    g.run(pp.class_path(peer_path) + ":ShowLives", figure, Lives=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)),
          ShooterX=number(3), ShooterY=number(4),
          HasShooter=g.op("Not_PreBool", A=g.pure(S + "EqualEqual_StrStr", A=g.item(fields, 3), B="")))


def defaults(cdo):
    cdo.set_editor_property("Lives", -1)
    cdo.set_editor_property("HitAge", 9.0)
    cdo.set_editor_property("FarAt", -100.0)
