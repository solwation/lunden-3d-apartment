"""#2348: another player's figure flinches when it is hit and collapses when it is knocked out (src/avatarhit.js,
src/avatarknock.js, src/ghosts.js noteLives).

The launcher's "lv" row (PlayerRoom.cs PeerLives): id, the room's lives (-1 when the state carries none) and the nearest
armed player to the figure within AVATAR_KNOCK.range (Unreal x, y cm; empty for none), as the web's onlookers derive it:
a drop of the lives is a hit, a rise together with a teleport is a knockout (the room resets a knocked-out player to the
maximum and sends them to the start). BPC_LundenNetworkPeers.ReadLives gives BP_LundenPeer.ShowLives the values.

The room publishes the knocked-out player's reset lives at once, still at the old place (cloudflare/players.js publishState
before `hurt`), and the teleport only comes once the target's own client has respawned and sent its state, a round trip
later. So the rise and the teleport usually arrive in different launcher snapshots, in either order: ShowLives notes a
rise (RiseAt, with the shooter of that moment) and MoveTo a teleport (FarAt, note_move), and whichever comes second within
KNOCK_PAIR s makes the knockout. (The web's lifeEvent wants both in one state, so its onlookers miss that order.)

A hit (with a shooter near) kicks the torso and the head away from the shooter: the web's damped spring (`hitResponse`),
the body hit's amplitudes (`hitKick`, the head after the torso by `lag`). The face does not grimace here: on the web only
the shooter (combat.js `hit`, peer_shot_hit.py) and the target (`hurt`, self_hit.py) see the grimace. A knockout sinks the figure into a squat, bends it forwards with the head down, and topples it about its
feet along the shot's direction (backwards when no shooter is near), where it stood, for AVATAR_KNOCK.total s, with its
arms slack (BPC_LundenLook.ArmsSlack: no held thing, wave, reach or idle gesture lifts them; ghosts.js armTarget.rest);
its name tag is hidden meanwhile, then it stands at the new place. Only the drawing (the Figure) stays where it fell: the
actor, and with it the pick box and the body the darts aim at (nerf_shared.py PredictTarget), is at the network place at
once, as on the web (Ghost.animate draws the collapse displaced). KnockStep, every tick after RideStep, writes the offsets
to BP_LundenAvatar.HitTorso / HitHead (avatar_turn.py adds them to the spine's and the head's lean) and puts the Figure
where it fell, toppled.

Several kicks add up, as the web's HitFx: up to `kicks` at once, each its own spring from when it came, summed and then
capped at `max` (kick_variables, push_kick, sum_kicks; self_hit.py uses them for our own figures too).

In the shooter's own client a lethal hit's flinch is ShowShotHit's (the room's `hit` row, peer_shot_hit.py, which notes
ShotLastAt): the knockout that follows within KNOCK_PAIR s then gives no second kick (the web drops the later of the two
within AVATAR_KNOCK.dedupe s, but here the teleport comes a round trip after the hit). Our own flinch (`flinchSelf`) is
self_hit.py.

Differences from the web: the knockout is caught with the rise and the teleport in separate states (above); things
attached to the actor rather than to a hand (a carried cat, a ride's vehicle) stay with the actor, not with the fallen
drawing.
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
             "HitDir": pp.VEC, "HitF": pp.REAL, "HitS": pp.REAL, "KnockOn": pp.BOOL, "KnockWas": pp.BOOL, "KnockAge": pp.REAL, "KnockAt": pp.VEC,
             "KnockTurn": pp.ROT, "KnockDirF": pp.REAL, "KnockDirR": pp.REAL, "KnockSink": pp.REAL, "KnockTilt": pp.REAL,
             "FarAt": pp.REAL, "FarFrom": pp.VEC, "FarTurn": pp.ROT, "RiseAt": pp.REAL, "RiseFrom": pp.VEC,
             "RiseHas": pp.BOOL, "ShotFrom": pp.VEC, "ShotHas": pp.BOOL,
             # our own lethal hit's time (peer_shot_hit.py ShowShotHit, Last) and whether this knockout follows it
             "ShotLastAt": pp.REAL, "KnockShot": pp.BOOL}
# s: a rise of the lives and a teleport this close together, in either order, are one knockout. *guess*: the target's
# respawn round trip (room -> target `hurt` -> its next state -> room -> launcher -> game poll), as SharedRoom.StruckMs
KNOCK_PAIR = 2.0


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
    def choose(self, c, a, b): return self.either(self.both(c, a), self.both(self.no(c), b))  # (a Boolean select)
    def clamp(self, v, lo, hi): return self.g.op("FClamp", Value=v, Min=lo, Max=hi)
    def smooth(self, x):
        x = self.clamp(x, 0.0, 1.0)
        return self.mul(self.mul(x, x), self.sub(3.0, self.mul(x, 2.0)))
    def part(self, v, axis): return pp.out(self.g.node_of("KismetMathLibrary:BreakVector", InVec=v), axis)
    def rpart(self, r, axis): return pp.out(self.g.node_of("KismetMathLibrary:BreakRotator", InRot=r), axis)


def kick_variables(prefix):
    """A figure's playing kicks (src/avatarhit.js HitFx.kicks): when each came (game seconds), its torso's and head's peak
    offsets (Unreal degrees: X roll, Y pitch, Z yaw) and whether it hit the head (the torso then follows `lag` s late
    instead of the head), plus the sums sum_kicks leaves."""
    return {prefix + "At": pp.array(pp.REAL), prefix + "Torso": pp.array(pp.VEC), prefix + "Head": pp.array(pp.VEC),
            prefix + "HeadHit": pp.array(pp.BOOL), prefix + "SumTorso": pp.VEC, prefix + "SumHead": pp.VEC}


def kick_amps(g, m, f, s, head, H):
    """hitKick in Unreal degrees for a shot with f > 0 from the front and s > 0 pushing to the figure's left; `head` a pin.
    The web's pitch (+ forwards) is the component-space roll (X), its roll (+ to the figure's right) the pitch (Y), its
    yaw minus the yaw (Z). Returns (torso, head) vectors."""
    B, K = H["body"], H["head"]
    front = lambda: m.gt(f(), 0.0)  # noqa: E731
    body_torso = g.op("MakeVector", X=m.pick(front(), m.mul(f(), B["fold"] * DEG), m.mul(f(), -B["push"] * DEG)),
                      Y=m.mul(s(), -B["roll"] * DEG), Z=m.mul(s(), B["yaw"] * DEG))
    body_head = g.op("MakeVector", X=m.pick(front(), m.mul(f(), -B["head"] * DEG), m.mul(f(), B["whip"] * DEG)),
                     Y=m.mul(s(), B["head"] * DEG), Z=0.0)
    head_torso = g.op("MakeVector", X=m.mul(f(), -K["torso"] * DEG), Y=m.mul(s(), -K["torso"] * DEG), Z=0.0)
    head_head = g.op("MakeVector", X=m.mul(f(), -K["pitch"] * DEG), Y=m.mul(s(), -K["roll"] * DEG), Z=m.mul(s(), -K["yaw"] * DEG))
    return (g.op("SelectVector", A=head_torso, B=body_torso, bPickA=head),
            g.op("SelectVector", A=head_head, B=body_head, bPickA=head))


def push_kick(g, prefix, torso, head, head_hit, H):
    """HitFx.kick: a new kick now; the oldest goes beyond `kicks`. Ends the chain (the cap is a branch)."""
    A = "KismetArrayLibrary:"
    g.run(A + "Array_Add", TargetArray=g.get(prefix + "At"), NewItem=g.pure("GameplayStatics:GetTimeSeconds"))
    g.run(A + "Array_Add", TargetArray=g.get(prefix + "Torso"), NewItem=torso)
    g.run(A + "Array_Add", TargetArray=g.get(prefix + "Head"), NewItem=head)
    g.run(A + "Array_Add", TargetArray=g.get(prefix + "HeadHit"), NewItem=head_hit)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get(prefix + "At")), B=H["kicks"]))
    for name in ("At", "Torso", "Head", "HeadHit"):
        g.run(A + "Array_Remove", TargetArray=g.get(prefix + name), IndexToRemove=0)


def response_graph(m, H):
    """hitResponse(age()) as a graph."""
    g = m.g
    wd, decay, peak = response_constants(H)
    f0, f1 = H["fade"][0], H["fade"][1]

    def response(age):
        on = m.both(m.gt(age(), 0.0), m.lt(age(), f1))
        fade = m.sub(1.0, m.smooth(m.div(m.sub(age(), f0), f1 - f0)))
        wave = m.mul(m.mul(g.op("Exp", A=m.mul(age(), -decay)), g.op("Sin", A=m.mul(age(), wd))), fade)
        return m.pick(on, m.div(wave, peak), 0.0)
    return response


def sum_kicks(g, prefix, H, y):
    """HitFx.offsets before the cap: every playing kick's spring at its age (a head hit's torso, a body hit's head `lag` s
    late) times its peaks, summed into <prefix>SumTorso / SumHead. Returns the chain after the loop, on row `y`."""
    m = Maths(g)
    response = response_graph(m, H)
    g.set(prefix + "SumTorso", g.op("MakeVector"))
    g.set(prefix + "SumHead", g.op("MakeVector"))
    _, i, done = g.loop(g.get(prefix + "At"))
    age = lambda: m.sub(g.pure("GameplayStatics:GetTimeSeconds"), g.item(g.get(prefix + "At"), i))  # noqa: E731
    a, b = response(age), response(lambda: m.sub(age(), H["lag"]))
    head_hit = g.item(g.get(prefix + "HeadHit"), i)
    torso_k, head_k = m.pick(head_hit, b, a), m.pick(head_hit, a, b)
    g.set(prefix + "SumTorso", g.op("Add_VectorVector", A=g.get(prefix + "SumTorso"),
                                    B=g.op("Multiply_VectorFloat", A=g.item(g.get(prefix + "Torso"), i), B=torso_k)))
    g.set(prefix + "SumHead", g.op("Add_VectorVector", A=g.get(prefix + "SumHead"),
                                   B=g.op("Multiply_VectorFloat", A=g.item(g.get(prefix + "Head"), i), B=head_k)))
    return g.fork(done, y)


def capped_rotator(g, m, v, H, roll_extra=None):
    """The summed offsets, each capped at `max` (HitFx.offsets), as a rotator; `roll_extra` added after the cap."""
    cap = H["max"] * DEG
    roll = m.clamp(m.part(v(), "X"), -cap, cap)
    return g.op("MakeRotator", Roll=m.add(roll, roll_extra) if roll_extra is not None else roll,
                Pitch=m.clamp(m.part(v(), "Y"), -cap, cap), Yaw=m.clamp(m.part(v(), "Z"), -cap, cap))


def install(bp, rig, rig_path, look_path, child_actor):
    pp.variables(bp, VARIABLES)
    pp.variables(bp, kick_variables("Kick"))
    data = spec()
    H, K = data["hit"], data["knock"]
    own = pp.class_path("/Game/Lunden/Network/BP_LundenPeer") + ":"
    avatar_of = lambda g: child_actor(g, rig)  # noqa: E731

    # ShowLives(Lives, ShooterX, ShooterY, HasShooter): src/ghosts.js noteLives
    g, p = pp.function(bp, "ShowLives", [("Lives", pp.INT), ("ShooterX", pp.REAL), ("ShooterY", pp.REAL), ("HasShooter", pp.BOOL)])
    m = Maths(g)
    g.set("LivesWas", g.get("Lives"))
    g.set("Lives", p["Lives"])
    clock = lambda: g.pure("KismetSystemLibrary:GetGameTimeInSeconds")  # noqa: E731
    known = lambda: m.both(g.op("GreaterEqual_IntInt", A=g.get("LivesWas"), B=0), g.op("GreaterEqual_IntInt", A=g.get("Lives"), B=0))  # noqa: E731
    # a rise notes when, and who was the shooter then (the row of a later teleport measures from the new place)
    rise = lambda: m.both(known(), g.op("Greater_IntInt", A=g.get("Lives"), B=g.get("LivesWas")))  # noqa: E731
    shooter = g.op("MakeVector", X=p["ShooterX"], Y=p["ShooterY"], Z=0.0)
    g.set("RiseFrom", g.op("SelectVector", A=shooter, B=g.get("RiseFrom"), bPickA=rise()))
    g.set("RiseHas", m.choose(rise(), p["HasShooter"], g.get("RiseHas")))
    g.set("RiseAt", m.pick(rise(), clock(), g.get("RiseAt")))
    # lifeEvent 'ko': a rise and a teleport within KNOCK_PAIR s of each other, either first; both are used up by it
    g.set("KnockNow", m.both(m.lt(m.sub(clock(), g.get("RiseAt")), KNOCK_PAIR), m.lt(m.sub(clock(), g.get("FarAt")), KNOCK_PAIR)))
    # our own lethal hit (ShowShotHit) already flinched it: this knockout kicks no more (the web's dedupe)
    g.set("KnockShot", m.both(g.get("KnockNow"), m.lt(m.sub(clock(), g.get("ShotLastAt")), KNOCK_PAIR)))
    g.set("ShotLastAt", m.pick(g.get("KnockNow"), -100.0, g.get("ShotLastAt")))
    g.set("RiseAt", m.pick(g.get("KnockNow"), -100.0, g.get("RiseAt")))
    g.set("FarAt", m.pick(g.get("KnockNow"), -100.0, g.get("FarAt")))
    g.set("ShotFrom", g.op("SelectVector", A=g.get("RiseFrom"), B=shooter, bPickA=g.get("KnockNow")))
    g.set("ShotHas", m.choose(g.get("KnockNow"), g.get("RiseHas"), p["HasShooter"]))
    hit = m.both(known(), g.op("Less_IntInt", A=g.get("Lives"), B=g.get("LivesWas")))
    g.branch(m.either(hit, g.get("KnockNow")))
    # where it stood: before the teleport for a knockout, else where it is drawn now
    g.set("HitAt", g.op("SelectVector", A=g.get("FarFrom"), B=g.pure("Actor:K2_GetActorLocation"), bPickA=g.get("KnockNow")))
    g.set("HitTurn", g.op("SelectRotator", A=g.get("FarTurn"), B=g.pure("Actor:K2_GetActorRotation"), bPickA=g.get("KnockNow")))
    at = g.get("HitAt")
    away = g.op("MakeVector", X=m.sub(m.part(at, "X"), m.part(g.get("ShotFrom"), "X")),
                Y=m.sub(m.part(at, "Y"), m.part(g.get("ShotFrom"), "Y")), Z=0.0)
    forward = lambda: g.op("GetForwardVector", InRot=g.get("HitTurn"))  # noqa: E731
    right = lambda: g.op("GetRightVector", InRot=g.get("HitTurn"))  # noqa: E731
    # the way the shot travelled (hitDir; no shooter near: from the front, so it falls over backwards)
    g.set("HitDir", g.op("SelectVector", A=g.op("Normal", A=away, Tolerance=0.0001), B=g.op("NegateVector", A=forward()),
                         bPickA=g.get("ShotHas")))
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
    # (noteLives' flinch is the body's only: no grimace, avatarface.js flinch is the shooter's and the target's)
    g.branch(m.both(g.get("ShotHas"), m.no(g.get("KnockShot"))))
    torso, head = kick_amps(g, m, lambda: g.get("HitF"), lambda: g.get("HitS"), False, H)
    push_kick(g, "Kick", torso, head, False, H)  # (a body hit: the onlookers know no head hit)

    # KnockStep(Seconds): every tick, after RideStep
    g, p = pp.function(bp, "KnockStep", [("Seconds", pp.REAL)])
    g = sum_kicks(g, "Kick", H, 600)
    m = Maths(g)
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
        g.set("HitTorso", capped_rotator(g, m, lambda: g.get("KickSumTorso"), H, m.mul(g.get("KnockSink"), K["lean"] * DEG)),
              pp.class_path(rig_path), avatar)
        g.set("HitHead", capped_rotator(g, m, lambda: g.get("KickSumHead"), H, m.mul(g.get("KnockSink"), K["head"] * DEG)),
              pp.class_path(rig_path), avatar)
    if rig and look_path:  # the arms go slack (ghosts.js: hands.R / hands.L = armTarget.rest)
        g.set("ArmsSlack", g.get("KnockOn"), pp.class_path(look_path), g.get("Look", pp.class_path(rig_path), avatar_of(g)))
    ended = g.branch(g.get("KnockOn"))
    # where it fell, toppled about its feet towards the shot's direction (the axis: up x that direction, the frame it fell
    # in): only the drawing; the actor (pick box, dart body) is at its network place already (Advance moves it on)
    axis = g.op("MakeVector", X=m.mul(g.get("KnockDirR"), -1.0), Y=g.get("KnockDirF"), Z=0.0)
    tilted = g.op("ComposeRotators", A=g.op("RotatorFromAxisAndAngle", Axis=axis, Angle=m.mul(g.get("KnockTilt"), DEG)),
                  B=g.get("KnockTurn"))
    lift = m.mul(g.op("Sin", A=g.op("FMin", A=g.get("KnockTilt"), B=math.pi / 2)), K["lift"] * 100)
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("Figure"),
          NewLocation=g.op("Add_VectorVector", A=g.get("KnockAt"), B=g.op("MakeVector", Z=lift)), NewRotation=tilted,
          bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetHiddenInGame", g.get("NameTag"), NewHidden=True, bPropagateToChildren=True)
    g.set("KnockWas", True)
    g.run(own + "Motion")
    done = g.fork(ended, 1300)
    done.branch(done.get("KnockWas"))
    done.set("KnockWas", False)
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
    cdo.set_editor_property("FarAt", -100.0)
    cdo.set_editor_property("RiseAt", -100.0)
    cdo.set_editor_property("ShotLastAt", -100.0)
