"""#2348: our own figures flinch when we are hit, and the mirror image shows the lightsaber's cut (src/avatarhit.js
flinchSelf, src/combat.js hurt; src/ghosts.js swingSelf / Ghost.swing / animate).

BP_LundenMirror (build_avatar_looks.py) gets:

  SelfHitStep(Delta), every Update before UpdateHeld:
    * a new hurt (BP_LundenNerf.HurtsTaken, counted by OnHurt for the room's `hurt` row of any weapon) grimaces the mirror
      image's and the first-person body's faces (combat.js hurt: flinch(myGhost.avatar), #2031) and kicks both away from
      the shooter (flinchSelf): the row's shooter (BP_LundenNerf.HurtBy, the room's `by`) where its figure is shown
      (BPC_LundenNetworkPeers.PeerFeet; not shown: a hit from the front, as flinchSelf without a Ghost), a head hit's kick
      when the row says so (HurtHead, the room's `head`). A row without a shooter (an older launcher's) takes the nearest
      armed other player (BP_LundenNerf.Foes), with nobody armed a hit from the front;
    * a new saber swing (BP_LundenSaber.Swings: a click or a fast look, Saber.onUse wrapped by main.js: swingSelf) starts
      the mirror image's cut: SwingSw = sin((1 - SwingT / SWING) pi) over SWING s, which peer_held.py's pose and
      WeaponStep turn into the right hand sweeping across and the saber turning with it;
    * the playing kicks (up to `kicks`, each a damped spring from when it came, summed and capped as avatarhit.js HitFx;
      peer_knock.sum_kicks) write BP_LundenAvatar.HitTorso / HitHead on both figures (avatar_turn.py adds them to the
      spine's and the head's lean, as for other players).
  StartOwnFlinch(FromX, FromY, HasFrom, Head): the kick (hitDir / hitKick) for a shot from that point.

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
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers"
SABER = "/Game/Lunden/Saber/BP_LundenSaber"
DEG = 180.0 / math.pi
VARIABLES = {"SeenHurts": pp.INT, "SeenSwings": pp.INT, "OwnSwingStamp": pp.REAL, "OwnFrom": pp.VEC, "OwnHasFrom": pp.BOOL, "OwnWay": pp.VEC, "OwnHitAt": pp.REAL, "OwnBest": pp.REAL,
             # test log
             "OwnFlinches": pp.INT, "OwnSwings": pp.INT}


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + peer_knock.stamp_bytes().replace(b"\r\n", b"\n")


def install(bp, mirror_class, rig_path, look_path):
    """After peer_held.install_mirror (SwingSw) and before the mirror's Update, which calls SelfHitStep."""
    pp.variables(bp, VARIABLES)
    pp.variables(bp, peer_knock.kick_variables("Own"))
    H = peer_knock.spec()["hit"]
    me = mirror_class + ":"
    rig, look = pp.class_path(rig_path), pp.class_path(look_path)
    valid = "KismetSystemLibrary:IsValid"

    # StartOwnFlinch(FromX, FromY, HasFrom, Head): flinchSelf for a shot from (FromX, FromY) (a front hit without one)
    g, p = pp.function(bp, "StartOwnFlinch", [("FromX", pp.REAL), ("FromY", pp.REAL), ("HasFrom", pp.BOOL), ("Head", pp.BOOL)])
    m = peer_knock.Maths(g)
    g.branch(g.pure(valid, Object=g.get("Avatar")))
    at = g.pure("Actor:K2_GetActorLocation", g.get("Avatar"))
    turn = lambda: g.pure("Actor:K2_GetActorRotation", g.get("Avatar"))  # noqa: E731
    away = g.op("MakeVector", X=m.sub(m.part(at, "X"), p["FromX"]), Y=m.sub(m.part(at, "Y"), p["FromY"]), Z=0.0)
    forward = lambda: g.op("GetForwardVector", InRot=turn())  # noqa: E731
    right = lambda: g.op("GetRightVector", InRot=turn())  # noqa: E731
    # the way the shot travelled (hitDir; unknown: from the front)
    way = lambda: g.op("SelectVector", A=g.op("Normal", A=away, Tolerance=0.0001), B=g.op("NegateVector", A=forward()), bPickA=p["HasFrom"])  # noqa: E731
    g.set("OwnWay", way())  # #3476: a deadly one: the way the body falls (death_scene.py)
    g.set("OwnHitAt", g.pure("GameplayStatics:GetTimeSeconds"))
    f = lambda: m.mul(g.op("Dot_VectorVector", A=way(), B=forward()), -1.0)  # noqa: E731  f > 0: from the front
    s = lambda: m.mul(g.op("Dot_VectorVector", A=way(), B=right()), -1.0)  # noqa: E731  s > 0: pushes to its left
    torso, head = peer_knock.kick_amps(g, m, f, s, p["Head"], H)
    g.set("OwnFlinches", g.op("Add_IntInt", A=g.get("OwnFlinches"), B=1))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    peer_knock.push_kick(g.fork(pp.out(seq, "then_0"), g.y + 300), "Own", torso, head, p["Head"], H)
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
    # the kicks' springs, summed (HitFx.offsets)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    k = peer_knock.sum_kicks(g.fork(pp.out(seq, "then_0"), g.y + 300), "Own", H, g.y + 900)
    km = peer_knock.Maths(k)
    torso = lambda: k.get("OwnSumTorso")  # noqa: E731
    head = lambda: k.get("OwnSumHead")  # noqa: E731
    for i, body in enumerate(("Avatar", "FirstPersonRest")):
        bs = k.named("Utilities|FlowControl|Sequence")
        k.step(bs, exec_out="then_1")
        w = k.fork(pp.out(bs, "then_0"), k.y + 300 * (i + 1))
        w.branch(w.pure(valid, Object=w.get(body)))
        w.set("HitTorso", peer_knock.capped_rotator(w, km, torso, H), rig, w.get(body))
        w.set("HitHead", peer_knock.capped_rotator(w, km, head, H), rig, w.get(body))
    nerf_cls, saber_cls = u.load_class(None, pp.class_path(NERF)), u.load_class(None, pp.class_path(SABER))
    # a new hurt: the row's shooter where shown, a head hit if it says so; without a shooter the nearest armed figure
    peers_cls = u.load_class(None, pp.class_path(PEERS))
    if nerf_cls and peers_cls:
        seq = g.named("Utilities|FlowControl|Sequence")
        g.step(seq, exec_out="then_1")
        h = g.fork(pp.out(seq, "then_0"), g.y + 1800)
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(NERF))
        h.branch(h.pure(valid, Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), nerf_cls)
        hurts = h.get("HurtsTaken", pp.class_path(NERF), typed)
        h.branch(h.op("Greater_IntInt", A=hurts, B=h.get("SeenHurts")))
        h.set("SeenHurts", h.get("HurtsTaken", pp.class_path(NERF), typed))
        by = lambda c: c.get("HurtBy", pp.class_path(NERF), typed)  # noqa: E731
        head_hit = lambda c: c.get("HurtHead", pp.class_path(NERF), typed)  # noqa: E731
        named = h.branch(h.pure("KismetStringLibrary:EqualEqual_StrStr", A=by(h), B=""))
        # (no shooter in the row: the nearest armed figure)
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
        k.run(me + "StartOwnFlinch", FromX=km.part(k.get("OwnFrom"), "X"), FromY=km.part(k.get("OwnFrom"), "Y"),
              HasFrom=k.get("OwnHasFrom"), Head=head_hit(k))
        # the room's shooter: where its figure stands (not shown: from the front)
        n = h.fork(named, h.y + 600)
        pawn = n.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
        peers = pp.cast_component(n, n.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(PEERS)), PEERS)
        feet = n.node_of(pp.class_path(PEERS) + ":PeerFeet", peers, Id=by(n))
        nm = peer_knock.Maths(n)
        n.run(me + "StartOwnFlinch", FromX=nm.part(pp.out(feet, "Feet"), "X"), FromY=nm.part(pp.out(feet, "Feet"), "Y"),
              HasFrom=pp.out(feet, "Found"), Head=head_hit(n))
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
    cdo.set_editor_property("OwnHitAt", -1.0e6)
    cdo.set_editor_property("OwnSwingStamp", -100.0)
