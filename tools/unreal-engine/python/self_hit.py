"""#2348: our own figures flinch when we are hit, and the mirror image shows the lightsaber's cut (src/avatarhit.js
flinchSelf, src/combat.js hurt; src/ghosts.js swingSelf / Ghost.swing / animate).

BP_LundenMirror (build_avatar_looks.py) gets:

  SelfHitStep(Delta), every Update before UpdateHeld:
    * a new hurt (BP_LundenNerf.HurtsTaken, counted by OnHurt for the room's `hurt` row of any weapon) grimaces the mirror
      image's and the first-person body's faces (combat.js hurt: flinch(myGhost.avatar), #2031) and kicks both away from
      the shooter (flinchSelf): the room's `hurt` names the shooter (`by`) but the launcher's row does not carry it, so the
      shooter is the nearest armed other player (BP_LundenNerf.Foes, the figures that hold a weapon); with nobody armed
      shown it is a hit from the front, as flinchSelf without `by`;
    * a new saber swing (BP_LundenSaber.Swings: a click or a fast look, Saber.onUse wrapped by main.js: swingSelf) starts
      the mirror image's cut: SwingSw = sin((1 - SwingT / SWING) pi) over SWING s, which peer_held.py's pose and
      WeaponStep turn into the right hand sweeping across and the saber turning with it;
    * the kick's damped spring (avatarhit.js hitResponse, the head `lag` s after the torso) writes BP_LundenAvatar.HitTorso /
      HitHead on both figures (avatar_turn.py adds them to the spine's and the head's lean, as for other players).
  StartOwnFlinch(FromX, FromY, HasFrom): the kick (hitDir / hitKick's body hit) for a shot from that point.

Differences from the web: the head hit's kick (`m.head`) is not known (the row has no `head`), so every hit is the body's;
one kick plays at a time (the web sums up to `kicks`); the shooter is the nearest armed figure, not the room's `by`.
Numbers: avatar-contract.json `hit` (src/config.js AVATAR_HIT), peer_torch.SWING (src/ghosts.js SWING).
"""
import math
from pathlib import Path

import unreal as u

import player_parts as pp
import peer_knock
import peer_torch

FUNCTIONS = ("StartOwnFlinch", "SelfHitStep")
NERF = "/Game/Lunden/Nerf/BP_LundenNerf"
SABER = "/Game/Lunden/Saber/BP_LundenSaber"
DEG = 180.0 / math.pi
VARIABLES = {"SeenHurts": pp.INT, "SeenSwings": pp.INT, "SelfHitAge": pp.REAL, "SelfTorsoAmp": pp.VEC, "SelfHeadAmp": pp.VEC,
             "OwnSwingStamp": pp.REAL, "OwnFrom": pp.VEC, "OwnHasFrom": pp.BOOL, "OwnBest": pp.REAL,
             # test log
             "OwnFlinches": pp.INT, "OwnSwings": pp.INT}


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n")


def install(bp, mirror_class, rig_path, look_path):
    """After peer_held.install_mirror (SwingSw) and before the mirror's Update, which calls SelfHitStep."""
    pp.variables(bp, VARIABLES)
    H = peer_knock.spec()["hit"]
    me = mirror_class + ":"
    rig, look = pp.class_path(rig_path), pp.class_path(look_path)
    valid = "KismetSystemLibrary:IsValid"

    # StartOwnFlinch(FromX, FromY, HasFrom): flinchSelf for a shot from (FromX, FromY) (a front hit without one)
    g, p = pp.function(bp, "StartOwnFlinch", [("FromX", pp.REAL), ("FromY", pp.REAL), ("HasFrom", pp.BOOL)])
    m = peer_knock.Maths(g)
    g.branch(g.pure(valid, Object=g.get("Avatar")))
    at = g.pure("Actor:K2_GetActorLocation", g.get("Avatar"))
    turn = lambda: g.pure("Actor:K2_GetActorRotation", g.get("Avatar"))  # noqa: E731
    away = g.op("MakeVector", X=m.sub(m.part(at, "X"), p["FromX"]), Y=m.sub(m.part(at, "Y"), p["FromY"]), Z=0.0)
    forward = lambda: g.op("GetForwardVector", InRot=turn())  # noqa: E731
    right = lambda: g.op("GetRightVector", InRot=turn())  # noqa: E731
    # the way the shot travelled (hitDir; unknown: from the front)
    way = g.op("SelectVector", A=g.op("Normal", A=away, Tolerance=0.0001), B=g.op("NegateVector", A=forward()), bPickA=p["HasFrom"])
    f = m.mul(g.op("Dot_VectorVector", A=way, B=forward()), -1.0)  # f > 0: from the front
    s = m.mul(g.op("Dot_VectorVector", A=way, B=right()), -1.0)  # s > 0: pushes to its left
    B = H["body"]
    # hitKick's body hit in Unreal degrees, as peer_knock.py: the web's pitch is the roll, its roll the pitch, its yaw minus the yaw
    front = m.gt(f, 0.0)
    torso_pitch = m.pick(front, m.mul(f, B["fold"] * DEG), m.mul(f, -B["push"] * DEG))
    head_pitch = m.pick(m.gt(f, 0.0), m.mul(f, -B["head"] * DEG), m.mul(f, B["whip"] * DEG))
    g.set("SelfTorsoAmp", g.op("MakeVector", X=torso_pitch, Y=m.mul(s, -B["roll"] * DEG), Z=m.mul(s, B["yaw"] * DEG)))
    g.set("SelfHeadAmp", g.op("MakeVector", X=head_pitch, Y=m.mul(s, B["head"] * DEG), Z=0.0))
    g.set("SelfHitAge", 0.0)
    g.set("OwnFlinches", g.op("Add_IntInt", A=g.get("OwnFlinches"), B=1))
    # combat.js hurt: flinch(myGhost.avatar), the grimace (#2031), on the mirror image and the first-person body
    g.run(look + ":TriggerFlinch", g.get("Look", rig, g.get("Avatar")))
    g.branch(g.pure(valid, Object=g.get("FirstPersonRest")))
    g.run(look + ":TriggerFlinch", g.get("Look", rig, g.get("FirstPersonRest")))

    # SelfHitStep(Delta)
    g, p = pp.function(bp, "SelfHitStep", [("Delta", pp.REAL)])
    m = peer_knock.Maths(g)
    now = lambda: g.pure("GameplayStatics:GetTimeSeconds")  # noqa: E731
    # the saber's cut (peer_torch.py TorchStep's, from the stamp)
    left = g.op("FMax", A=0.0, B=m.sub(peer_torch.SWING, m.sub(now(), g.get("OwnSwingStamp"))))
    sw = g.op("Sin", A=m.mul(m.sub(1.0, m.div(left, peer_torch.SWING)), math.pi))
    g.set("SwingSw", m.pick(m.gt(left, 0.0), sw, 0.0))
    # the kick's spring
    g.set("SelfHitAge", g.op("FMin", A=m.add(g.get("SelfHitAge"), p["Delta"]), B=9.0))
    wd, decay, peak = peer_knock.response_constants(H)
    f0, f1, cap = H["fade"][0], H["fade"][1], H["max"] * DEG

    def response(age):
        on = m.both(m.gt(age(), 0.0), m.lt(age(), f1))
        fade = m.sub(1.0, m.smooth(m.div(m.sub(age(), f0), f1 - f0)))
        wave = m.mul(m.mul(g.op("Exp", A=m.mul(age(), -decay)), g.op("Sin", A=m.mul(age(), wd))), fade)
        return m.pick(on, m.div(wave, peak), 0.0)

    a = response(lambda: g.get("SelfHitAge"))
    b = response(lambda: m.sub(g.get("SelfHitAge"), H["lag"]))
    capped = lambda v: m.clamp(v, -cap, cap)  # noqa: E731

    def offsets(amp, k):
        v = g.get(amp)
        return g.op("MakeRotator", Roll=capped(m.mul(m.part(v, "X"), k)), Pitch=capped(m.mul(m.part(v, "Y"), k)),
                    Yaw=capped(m.mul(m.part(v, "Z"), k)))

    torso, head = offsets("SelfTorsoAmp", a), offsets("SelfHeadAmp", b)
    for i, body in enumerate(("Avatar", "FirstPersonRest")):
        seq = g.named("Utilities|FlowControl|Sequence")
        g.step(seq, exec_out="then_1")
        w = g.fork(pp.out(seq, "then_0"), g.y + 300 * (i + 1))
        w.branch(w.pure(valid, Object=w.get(body)))
        w.set("HitTorso", torso, rig, w.get(body))
        w.set("HitHead", head, rig, w.get(body))
    nerf_cls, saber_cls = u.load_class(None, pp.class_path(NERF)), u.load_class(None, pp.class_path(SABER))
    # a new hurt: the shooter is the nearest armed figure (FoeList), then StartOwnFlinch
    if nerf_cls:
        seq = g.named("Utilities|FlowControl|Sequence")
        g.step(seq, exec_out="then_1")
        h = g.fork(pp.out(seq, "then_0"), g.y + 600)
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(NERF))
        h.branch(h.pure(valid, Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), nerf_cls)
        hurts = h.get("HurtsTaken", pp.class_path(NERF), typed)
        h.branch(h.op("Greater_IntInt", A=hurts, B=h.get("SeenHurts")))
        h.set("SeenHurts", h.get("HurtsTaken", pp.class_path(NERF), typed))
        h.run(pp.class_path(NERF) + ":Foes", typed)
        h.set("OwnBest", 1e12)
        h.set("OwnHasFrom", False)
        foe, _, done = h.loop(h.get("FoeList", pp.class_path(NERF), typed))
        hm = peer_knock.Maths(h)
        foe_at = h.pure("Actor:K2_GetActorLocation", foe)
        d = h.op("VSizeXY", A=h.op("Subtract_VectorVector", A=foe_at, B=h.pure("Actor:K2_GetActorLocation", h.get("Avatar"))))
        h.branch(hm.lt(d, h.get("OwnBest")))
        h.set("OwnBest", h.op("VSizeXY", A=h.op("Subtract_VectorVector", A=h.pure("Actor:K2_GetActorLocation", foe),
                                                    B=h.pure("Actor:K2_GetActorLocation", h.get("Avatar")))))
        h.set("OwnFrom", h.pure("Actor:K2_GetActorLocation", foe))
        h.set("OwnHasFrom", True)
        k = h.fork(done, h.y + 300)
        km = peer_knock.Maths(k)
        k.run(me + "StartOwnFlinch", FromX=km.part(k.get("OwnFrom"), "X"), FromY=km.part(k.get("OwnFrom"), "Y"), HasFrom=k.get("OwnHasFrom"))
    # a new saber swing: the cut starts
    if saber_cls:
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(SABER))
        g.branch(g.pure(valid, Object=found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), saber_cls)
        g.branch(g.op("Greater_IntInt", A=g.get("Swings", pp.class_path(SABER), typed), B=g.get("SeenSwings")))
        g.set("SeenSwings", g.get("Swings", pp.class_path(SABER), typed))
        g.set("OwnSwingStamp", g.pure("GameplayStatics:GetTimeSeconds"))
        g.set("OwnSwings", g.op("Add_IntInt", A=g.get("OwnSwings"), B=1))


def defaults(cdo):
    cdo.set_editor_property("SelfHitAge", 9.0)
    cdo.set_editor_property("OwnSwingStamp", -100.0)
