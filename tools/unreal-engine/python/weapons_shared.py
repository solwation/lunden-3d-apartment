"""#3079: the other weapons in shared fights, in BP_LundenNerf beside #2715's darts (nerf_shared.py; build_nerf.py), the web's
src/combat.js fire / aim / remote for the wand, the saber, the bow, the ball and the rifle (cloudflare/players.js COMBAT.weapons;
the launcher's unreal/Launcher/SharedRoom.cs NerfShot passes them all).

  ShareShot(W, From, Dir, Speed)   fire(key): with an armed foe in the room (Foes), ONE `shared a W o d s to` for the launcher
                             (Unreal cm, Speed m/s, 0 for the straight weapons). `to` is the foe it meets (combat.js aim):
                             AimStraight for the wand and the rifle (the view's ray within the room's range, cut at the first wall,
                             against each foe's COMBAT.body capsule), AimSaber for the saber (in front within its reach:
                             COMBAT.saberCone, the nearest point of the body's axis, no wall between), AimArc for the bow (stepArrow:
                             gravity, then the step, the tip BOW.len ahead, for BOW.flight s) and the ball (the same with g and no tip).
                             Called by bow_archery.BowLoose and by WeaponsFrame, which follows the other weapons' own counters
                             (so their builders, whose text stamps their baked sounds and materials, stay as they are): a wand's
                             wave (Waved), the saber's swing (BP_LundenSaber.Swings: a click or a fast look), the rifle's shot
                             (BP_LundenRifle.Shots, along its LastDir) and a throw of the basketball in the hand
                             (BP_LundenBasketball.LastShot; not a free throw).
  FireRemoteWeapon(Id, W, From, Dir, Speed)   remote(m, g): another armed player's shot, drawn as the web draws it: the bow an
                             arrow of the pool (ARemote: it scores nothing), the ball one of COMBAT.balls orange balls falling
                             until a wall or the floor stops it, the saber the figure's cut (BP_LundenPeer.SwingProp), the wand and
                             the rifle a streak (COMBAT.lines pool, colour and life of remote's) from the figure's hand (wand) or
                             0.5 m ahead and 0.15 m down (rifle) to the first wall within range, the wand with sparkles there;
                             the shot sound at its start (not the saber's).
  WeaponsFrame(Dt)           the streaks fade, the balls fly and go after COMBAT.shotLife s, the basketball's throws are shared.
Rows `a` and `hit` with the weapon as one more field come from ReadShared (nerf_shared.py).

#3233: the Spider-Man suit's web (`web` in COMBAT.weapons, main.js weaponIs: empty hands in the suit, sent as BPC_LundenNetwork
HeldState's "web"): a shot (BPC_LundenHand.SuitShots, which BP_LundenSpiderSuit feeds on every strand) is ShareShot('web') along the
view with AimStraight (combat.js straightContact), another player's is a white streak from the figure's hand (remote's colour and
life for 'web') without the wand's sparkles. The figure's arms: the generic held pose, not aimPose's one-handed 'web'.

Unreal differences (src/combat.js): the straight weapons' body is the capsule for every weapon (the web takes the rifle's hits on the
avatar's mesh below the neck and its head boxes; no `hc`, so the room counts every hit as a body hit, as #2715's darts); the ball's
prediction leaves out Basket.cast's radius, floor and hoop checks; the saber takes the first foe in its cone, not the nearest.
"""
import unreal as u

import player_parts as pp
import basket_flight as v
import build_network as net
from build_network_peers import local_value, string_eq
from build_stats import local, lget, lset

PEER = "/Game/Lunden/Network/BP_LundenPeer"
BASKET = "/Game/Lunden/Basketball/BP_LundenBasketball"
SABER = "/Game/Lunden/Saber/BP_LundenSaber"  # (#3064; versioned, so its class is there before build_saber.py runs)
RIFLE = "/Game/Lunden/Rifle/BP_LundenRifle"  # (#3069; likewise)
NET = pp.class_path(net.COMPONENT)
S, A, K = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:"
STEP_CM = 25.0  # the straight ray's pieces, each sampled by Meets (nerf_shared.SAMPLES) against the bodies
ARC_DT = 0.02  # s, combat.js's 20 ms prediction steps
ARC_STEPS = 150  # at most 3 s of an arc (BOW.flight is less; a ball is down long before)
WEAPONS = ("saber", "wand", "rifle", "ball", "bow", "web")  # (and "nerf", nerf_shared.py)
HAND = "/Game/Lunden/Player/BPC_LundenHand"  # #3233: SuitShots, the suit's strands (versioned; hand_motion.py)
AIM_CM = (40.0, 10.0, 136.0)  # peer_torch.AIM_CM: where the figure holds a weapon (the wand's streak starts there)


def variables(obj, colour):
    mid = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
    return {"WeaponKeys": pp.array(pp.STRING), "WeaponRanges": pp.array(pp.REAL), "SaberCone": pp.REAL,
            "Streaks": pp.array(obj), "StreakMids": pp.array(mid), "StreakLife": pp.array(pp.REAL), "StreakNext": pp.INT,
            "WandStreakColor": colour, "RifleStreakColor": colour, "WandStreakLife": pp.REAL, "RifleStreakLife": pp.REAL,
            "WebStreakColor": colour, "WebStreakLife": pp.REAL, "SeenWebShots": pp.INT,  # #3233
            "RifleAhead": pp.REAL, "RifleDown": pp.REAL, "StreakGlow": pp.REAL,
            "RemoteBalls": pp.array(obj), "RBPos": pp.array(pp.VEC), "RBVel": pp.array(pp.VEC), "RBLife": pp.array(pp.REAL),
            "RBFlying": pp.array(pp.BOOL), "RBNext": pp.INT, "BallRadius": pp.REAL, "BallSpeed": pp.REAL, "BallSeenShot": pp.REAL,
            "ArcGravity": pp.REAL, "SeenWaves": pp.INT, "SeenSwings": pp.INT, "SeenRifleShots": pp.INT,
            # test log
            "WeaponShots": pp.INT, "LastWeapon": pp.STRING, "LastWeaponTo": pp.STRING, "RemoteWeapons": pp.INT,
            "LastRemoteWeapon": pp.STRING, "LastStreakEnd": pp.VEC, "RemoteSwings": pp.INT}


def text(g, value):
    return g.pure(S + "Conv_DoubleToString", InDouble=value)


def _skip(g, name="Pass"):
    """What the aim's wall traces pass: the controller's Ignore and every figure."""
    skip = local_value(g, name, pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())), g.get("Ignore"))
    g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors",
                                                                    ActorClass=pp.class_path(PEER)))
    return skip


def _reach(g, start, end, skip):
    """The first wall from start to end (a Visibility trace): its point, else end."""
    node = g.node_of(K + "LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=skip, bIgnoreSelf=True)
    point = pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit")), "ImpactPoint")
    return pp.out(node, "ReturnValue"), g.op("SelectVector", A=point, B=end, bPickA=pp.out(node, "ReturnValue"))


def _peer_id(g, foe):
    typed = g.cast(foe, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(PEER)))
    return g.get("PeerId", pp.class_path(PEER), typed)


def aim_graphs(bp, base):
    """RangeOf, AimStraight, AimSaber, AimArc, ShareShot: after nerf_shared.graphs (Foes, Meets), before the wands and the bow."""
    # RangeOf(W) -> Cm: the room's range for W (the welcome's c.weapons), 20 m for anything unknown (combat.js remote)
    g, p = pp.function(bp, "RangeOf", [("W", pp.STRING)], [("Cm", pp.REAL)], pure=True)
    at = g.pure(A + "Array_Find", TargetArray=g.get("WeaponKeys"), ItemToFind=p["W"])
    g.ret(Cm=g.op("SelectFloat", A=g.item(g.get("WeaponRanges"), g.op("Max", A=at, B=0)), B=2000.0,
                  bPickA=g.op("GreaterEqual_IntInt", A=at, B=0)))

    # AimStraight(Eye, Dir, Range) -> Id: aim(key) for the wand and the rifle
    g, p = pp.function(bp, "AimStraight", [("Eye", pp.VEC), ("Dir", pp.VEC), ("Range", pp.REAL)], [("Id", pp.STRING)])
    skip = _skip(g)
    _, end = _reach(g, p["Eye"], v.add(g, p["Eye"], v.mul(g, p["Dir"], p["Range"])), skip)
    length = local_value(g, "Len", pp.REAL, g.op("VSize", A=v.sub(g, end, p["Eye"])))
    k, done = g.count(0, g.op("FCeil", A=v.f(g, "Divide", A=length, B=STEP_CM)))
    a = local_value(g, "PA", pp.VEC, v.add(g, p["Eye"], v.mul(g, p["Dir"], g.op("FMin", A=v.f(g, "Multiply", A=g.op("Conv_IntToDouble", InInt=k), B=STEP_CM), B=length))))
    b = local_value(g, "PB", pp.VEC, v.add(g, p["Eye"], v.mul(g, p["Dir"], g.op("FMin", A=v.f(g, "Multiply", A=g.op("Conv_IntToDouble", InInt=g.op("Add_IntInt", A=k, B=1)), B=STEP_CM), B=length))))
    foe, _, _ = g.loop(g.get("FoeList"))
    met = g.node_of(base + "Meets", A=a, B=b, Feet=g.pure("Actor:K2_GetActorLocation", target=foe))
    g.branch(pp.out(met, "Hit"))
    g.ret(Id=_peer_id(g, foe))
    g = g.fork(done, g.y + 500)
    g.ret(Id="")

    # AimSaber(Eye, Dir, Range) -> Id: aim('saber'): the body's axis point nearest the eye, within reach, in the cone, no wall
    g, p = pp.function(bp, "AimSaber", [("Eye", pp.VEC), ("Dir", pp.VEC), ("Range", pp.REAL)], [("Id", pp.STRING)])
    skip = _skip(g)
    ex, ey, ez = v.brk(g, p["Eye"])
    foe, _, done = g.loop(g.get("FoeList"))
    fx, fy, fz = v.brk(g, g.pure("Actor:K2_GetActorLocation", target=foe))
    q = local_value(g, "Q", pp.VEC, v.vec(g, fx, fy, g.op("FClamp", Value=ez, Min=v.f(g, "Add", A=fz, B=g.get("BodyLow")),
                                                          Max=v.f(g, "Add", A=fz, B=g.get("BodyHigh")))))
    to = v.sub(g, q, p["Eye"])
    near = g.op("LessEqual_DoubleDouble", A=g.op("VSize", A=to), B=p["Range"])
    ahead = g.op("GreaterEqual_DoubleDouble", A=v.dot(g, g.op("Normal", A=to, Tolerance=1e-8), p["Dir"]), B=g.get("SaberCone"))
    g.branch(g.op("BooleanAND", A=near, B=ahead))
    node = g.node_of(K + "LineTraceSingle", Start=p["Eye"], End=q, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=skip, bIgnoreSelf=True)
    g.branch(g.op("Not_PreBool", A=pp.out(node, "ReturnValue")))
    g.ret(Id=_peer_id(g, foe))
    g = g.fork(done, g.y + 500)
    g.ret(Id="")

    # AimArc(From, Vel, Gravity, Range, Tip, Time) -> Id: bowContact / ballCandidate: 20 ms steps (gravity, then the step),
    # each piece (moved Tip ahead along the velocity) cut at the first wall and met against the bodies
    g, p = pp.function(bp, "AimArc", [("From", pp.VEC), ("Vel", pp.VEC), ("Gravity", pp.REAL), ("Range", pp.REAL), ("Tip", pp.REAL),
                                      ("Time", pp.REAL)], [("Id", pp.STRING)])
    for name, kind in (("P", pp.VEC), ("V", pp.VEC), ("Gone", pp.REAL), ("Wall", pp.BOOL), ("Reach", pp.VEC), ("TA", pp.VEC)):
        local(g, name, kind)
    skip = _skip(g)
    lset(g, "P", p["From"])
    lset(g, "V", p["Vel"])
    lset(g, "Gone", p["Tip"])
    step, done = g.count(0, g.op("Min", A=ARC_STEPS, B=g.op("FCeil", A=v.f(g, "Divide", A=p["Time"], B=ARC_DT))))
    vx, vy, vz = v.brk(g, lget(g, "V"))
    lset(g, "V", v.vec(g, vx, vy, v.f(g, "Subtract", A=vz, B=v.f(g, "Multiply", A=p["Gravity"], B=ARC_DT))))
    direction = g.op("Normal", A=lget(g, "V"), Tolerance=1e-8)
    piece = g.op("FMin", A=v.f(g, "Multiply", A=g.op("VSize", A=lget(g, "V")), B=ARC_DT), B=g.op("FMax", A=0.0, B=v.f(g, "Subtract", A=p["Range"], B=lget(g, "Gone"))))
    lset(g, "TA", v.add(g, lget(g, "P"), v.mul(g, direction, p["Tip"])))
    wall, reach = _reach(g, lget(g, "TA"), v.add(g, lget(g, "TA"), v.mul(g, direction, piece)), skip)
    lset(g, "Wall", wall)
    lset(g, "Reach", reach)
    foe, _, foes_done = g.loop(g.get("FoeList"))
    met = g.node_of(base + "Meets", A=lget(g, "TA"), B=lget(g, "Reach"), Feet=g.pure("Actor:K2_GetActorLocation", target=foe))
    g.branch(pp.out(met, "Hit"))
    g.ret(Id=_peer_id(g, foe))
    g = g.fork(foes_done, g.y + 500)
    going = g.branch(g.op("BooleanAND", A=g.op("Not_PreBool", A=lget(g, "Wall")),
                          B=g.op("Less_DoubleDouble", A=v.f(g, "Add", A=lget(g, "Gone"), B=piece), B=v.f(g, "Subtract", A=p["Range"], B=0.5))))
    lset(g, "Gone", v.f(g, "Add", A=lget(g, "Gone"), B=piece))
    lset(g, "P", v.add(g, lget(g, "P"), v.mul(g, lget(g, "V"), ARC_DT)))
    g.fork(going, g.y + 300).ret(Id="")
    g = g.fork(done, g.y + 700)
    g.ret(Id="")

    # ShareShot(W, From, Dir, Speed): fire(key) for the other weapons
    g, p = pp.function(bp, "ShareShot", [("W", pp.STRING), ("From", pp.VEC), ("Dir", pp.VEC), ("Speed", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=pp.out(g.node_of(base + "Foes"), "Count"), B=0))
    rng = local_value(g, "Rng", pp.REAL, g.pure(base + "RangeOf", result="Cm", W=p["W"]))
    local(g, "To", pp.STRING)
    lset(g, "To", "")
    vel = v.mul(g, p["Dir"], v.f(g, "Multiply", A=p["Speed"], B=100.0))
    picks = [("saber", lambda h: pp.out(h.node_of(base + "AimSaber", Eye=p["From"], Dir=p["Dir"], Range=rng), "Id")),
             ("wand", lambda h: pp.out(h.node_of(base + "AimStraight", Eye=p["From"], Dir=p["Dir"], Range=rng), "Id")),
             ("rifle", lambda h: pp.out(h.node_of(base + "AimStraight", Eye=p["From"], Dir=p["Dir"], Range=rng), "Id")),
             ("web", lambda h: pp.out(h.node_of(base + "AimStraight", Eye=p["From"], Dir=p["Dir"], Range=rng), "Id")),  # #3233
             ("bow", lambda h: pp.out(h.node_of(base + "AimArc", From=p["From"], Vel=vel, Gravity=h.get("BowGravity"), Range=rng,
                                                Tip=h.get("ArrowLen"), Time=h.get("ArrowFlight")), "Id")),
             ("ball", lambda h: pp.out(h.node_of(base + "AimArc", From=p["From"], Vel=vel, Gravity=h.get("ArcGravity"), Range=rng,
                                                 Tip=0.0, Time=3.0), "Id"))]
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    h = g.fork(pp.out(seq, "then_0"), g.y + 300)
    for key, aim in picks:
        other = h.branch(string_eq(h, p["W"], key))
        lset(h, "To", aim(h))
        h = h.fork(other, h.y + 250)
    to = lget(g, "To")
    x, y, z = v.brk(g, p["From"])
    dx, dy, dz = v.brk(g, p["Dir"])
    packet = net.join(g, ["shared", "a", p["W"], text(g, x), text(g, y), text(g, z), text(g, dx), text(g, dy), text(g, dz),
                          text(g, p["Speed"]), to], "\t")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    g.branch(g.pure(K + "IsValid", Object=found))
    t = pp.cast_component(g, found, net.COMPONENT)
    g.branch(g.pure(NET + ":WritePacket", t, result="Written", Packet=packet))
    g.set("WeaponShots", g.op("Add_IntInt", A=g.get("WeaponShots"), B=1))
    g.set("LastWeapon", p["W"])
    g.set("LastWeaponTo", to)



def remote_graphs(bp, base):
    """Streak, FireRemoteWeapon, WeaponsFrame: after the wands (Burst) and the bow (FireArrow), before nerf_shared.read_graph."""
    peer = pp.class_path(PEER)
    obj = pp.BP.get_object_reference_type(u.Actor.static_class())

    # Streak(From, To, Color, Life): one of the others' streaks (combat.js streak), a thin glowing tube
    g, p = pp.function(bp, "Streak", [("From", pp.VEC), ("To", pp.VEC), ("Color", pp.BP.get_struct_type(u.LinearColor.static_struct())), ("Life", pp.REAL)])
    count = g.pure(A + "Array_Length", TargetArray=g.get("Streaks"))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("StreakMids")), B=count))
    g.branch(g.op("Greater_IntInt", A=count, B=0))
    i = local_value(g, "Slot", pp.INT, g.op("Percent_IntInt", A=g.get("StreakNext"), B=count))
    g.set("StreakNext", g.op("Add_IntInt", A=g.get("StreakNext"), B=1))
    actor = g.item(g.get("Streaks"), i)
    span = v.sub(g, p["To"], p["From"])
    length = g.op("VSize", A=span)
    g.run("Actor:K2_SetActorLocationAndRotation", target=actor, NewLocation=v.mul(g, v.add(g, p["From"], p["To"]), 0.5),
          NewRotation=g.op("MakeRotFromZ", Z=g.op("Normal", A=span, Tolerance=1e-8)), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", target=actor, NewScale3D=v.vec(g, 0.012, 0.012, v.f(g, "Divide", A=length, B=100.0)))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.item(g.get("StreakMids"), i), ParameterName="Color",
          Value=g.op("Multiply_LinearColorFloat", A=p["Color"], B=g.get("StreakGlow")))
    g.run(A + "Array_Set", TargetArray=g.get("StreakLife"), Index=i, Item=p["Life"], bSizeToFit=False)
    g.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=False)
    g.set("LastStreakEnd", p["To"])

    # FireRemoteWeapon(Id, W, From, Dir, Speed): remote(m, g) for the other weapons
    g, p = pp.function(bp, "FireRemoteWeapon", [("Id", pp.STRING), ("W", pp.STRING), ("From", pp.VEC), ("Dir", pp.VEC), ("Speed", pp.REAL)])
    d = local_value(g, "D", pp.VEC, g.op("Normal", A=p["Dir"], Tolerance=1e-8))
    g.set("RemoteWeapons", g.op("Add_IntInt", A=g.get("RemoteWeapons"), B=1))
    g.set("LastRemoteWeapon", p["W"])
    # the shooter's figure (the wand's streak starts in its hand, the saber cuts)
    local(g, "Figure", obj)
    figures = g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=peer)
    fig, _, found_all = g.loop(figures)
    g.branch(string_eq(g, _peer_id(g, fig), p["Id"]))
    lset(g, "Figure", fig)
    g = g.fork(found_all, g.y + 400)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    # the sound at its start, but for the saber's cut
    g.branch(g.op("Not_PreBool", A=string_eq(g, p["W"], "saber")))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ShotSound"), Location=p["From"], VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))
    h = g.fork(pp.out(seq, "then_0"), g.y + 300)
    # bow: the same arrows, its own
    not_bow = h.branch(string_eq(h, p["W"], "bow"))
    speed = h.op("SelectFloat", A=v.f(h, "Multiply", A=p["Speed"], B=100.0), B=3000.0, bPickA=h.op("Greater_DoubleDouble", A=p["Speed"], B=0))
    h.run(base + "FireArrow", From=p["From"], Vel=v.mul(h, d, speed))
    n = h.pure(A + "Array_Length", TargetArray=h.get("Arrows"))
    h.branch(h.op("Greater_IntInt", A=n, B=0))
    h.run(A + "Array_Set", TargetArray=h.get("ARemote"), Index=h.op("Percent_IntInt", A=h.op("Add_IntInt", A=h.get("ArrowNext"), B=h.op("Subtract_IntInt", A=n, B=1)), B=n),
          Item=True, bSizeToFit=False)
    # ball: one of the remote balls
    h = h.fork(not_bow, h.y + 300)
    not_ball = h.branch(string_eq(h, p["W"], "ball"))
    balls = h.pure(A + "Array_Length", TargetArray=h.get("RemoteBalls"))
    h.branch(h.op("Greater_IntInt", A=balls, B=0))
    slot = local_value(h, "Ball", pp.INT, h.op("Percent_IntInt", A=h.get("RBNext"), B=balls))
    h.set("RBNext", h.op("Add_IntInt", A=h.get("RBNext"), B=1))
    speed = h.op("SelectFloat", A=v.f(h, "Multiply", A=p["Speed"], B=100.0), B=h.get("BallSpeed"), bPickA=h.op("Greater_DoubleDouble", A=p["Speed"], B=0))
    for name, value in (("RBPos", p["From"]), ("RBVel", v.mul(h, d, speed)), ("RBLife", h.get("ShotLife")), ("RBFlying", True)):
        h.run(A + "Array_Set", TargetArray=h.get(name), Index=slot, Item=value, bSizeToFit=False)
    ball = h.item(h.get("RemoteBalls"), slot)
    h.run("Actor:K2_SetActorLocation", target=ball, NewLocation=p["From"], bSweep=False, bTeleport=True)
    h.run("Actor:SetActorHiddenInGame", target=ball, bNewHidden=False)
    # saber: the figure's cut
    h = h.fork(not_ball, h.y + 300)
    not_saber = h.branch(string_eq(h, p["W"], "saber"))
    h.branch(h.pure(K + "IsValid", Object=lget(h, "Figure")))
    typed = h.cast(lget(h, "Figure"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, peer))
    h.run(peer + ":SwingProp", target=typed)
    h.set("RemoteSwings", h.op("Add_IntInt", A=h.get("RemoteSwings"), B=1))
    # wand, web and rifle: a streak to the first wall within range
    h = h.fork(not_saber, h.y + 300)
    wand = local_value(h, "IsWand", pp.BOOL, string_eq(h, p["W"], "wand"))
    web = local_value(h, "IsWeb", pp.BOOL, string_eq(h, p["W"], "web"))  # #3233
    rng = h.pure(base + "RangeOf", result="Cm", W=p["W"])
    _, end = _reach(h, p["From"], v.add(h, p["From"], v.mul(h, d, rng)), _skip(h, "PassR"))
    end = local_value(h, "End", pp.VEC, end)
    # the start: the wand and the web from the figure's hand (where peer_torch holds it), the rifle 0.5 m ahead and 0.15 m down
    rifle_from = v.sub(h, v.add(h, p["From"], v.mul(h, d, h.get("RifleAhead"))), v.vec(h, 0, 0, h.get("RifleDown")))
    figure_ok = h.pure(K + "IsValid", Object=lget(h, "Figure"))
    local(h, "Hand", pp.VEC)
    lset(h, "Hand", rifle_from)
    hs = h.named("Utilities|FlowControl|Sequence")
    h.step(hs, exec_out="then_1")
    w2 = h.fork(pp.out(hs, "then_0"), h.y + 300)
    w2.branch(w2.op("BooleanAND", A=w2.op("BooleanOR", A=wand, B=web), B=figure_ok))
    typed = w2.cast(lget(w2, "Figure"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, peer))
    body = w2.get("Figure", peer, typed)
    lset(w2, "Hand", w2.op("TransformLocation", T=w2.pure("SceneComponent:K2_GetComponentToWorld", body),
                           Location=v.vec(w2, *AIM_CM)))
    colour = h.op("SelectColor", A=h.get("WandStreakColor"), B=h.get("RifleStreakColor"), bPickA=wand)
    life = h.op("SelectFloat", A=h.get("WandStreakLife"), B=h.get("RifleStreakLife"), bPickA=wand)
    h.run(base + "Streak", From=lget(h, "Hand"), To=end,
          Color=h.op("SelectColor", A=h.get("WebStreakColor"), B=colour, bPickA=web),
          Life=h.op("SelectFloat", A=h.get("WebStreakLife"), B=life, bPickA=web))
    h.branch(wand)
    h.run(base + "Burst", At=end, Color=h.get("WandStreakColor"), K=0.6)

    # WeaponsFrame(Dt): the streaks fade, the remote balls fly, our basketball throws are shared
    g, p = pp.function(bp, "WeaponsFrame", [("Dt", pp.REAL)])
    dt = p["Dt"]
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    m = g.fork(pp.out(seq, "then_0"), g.y + 300)  # (the streaks' materials once)
    m.branch(m.op("NotEqual_IntInt", A=m.pure(A + "Array_Length", TargetArray=m.get("StreakMids")), B=m.pure(A + "Array_Length", TargetArray=m.get("Streaks"))))
    m.run(A + "Array_Clear", TargetArray=m.get("StreakMids"))
    m.run(A + "Array_Clear", TargetArray=m.get("StreakLife"))
    streak, _, _ = m.loop(m.get("Streaks"))
    mesh = m.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", m.cast(streak, ["CastToStaticMeshActor"], u.Actor.static_class(), u.StaticMeshActor.static_class()))
    m.run(A + "Array_Add", TargetArray=m.get("StreakMids"), NewItem=pp.out(m.node_of("PrimitiveComponent:CreateDynamicMaterialInstance", target=mesh, ElementIndex=0), "ReturnValue"))
    m.run(A + "Array_Add", TargetArray=m.get("StreakLife"), NewItem=0.0)
    seq2 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq2, exec_out="then_1")
    s = g.fork(pp.out(seq2, "then_0"), g.y + 600)
    s.branch(s.op("EqualEqual_IntInt", A=s.pure(A + "Array_Length", TargetArray=s.get("StreakLife")), B=s.pure(A + "Array_Length", TargetArray=s.get("Streaks"))))
    streak, i, _ = s.loop(s.get("Streaks"))
    s.branch(s.op("Greater_DoubleDouble", A=s.item(s.get("StreakLife"), i), B=0))
    left = local_value(s, "Left", pp.REAL, v.f(s, "Subtract", A=s.item(s.get("StreakLife"), i), B=dt))
    s.run(A + "Array_Set", TargetArray=s.get("StreakLife"), Index=i, Item=left, bSizeToFit=False)
    s.run("Actor:SetActorHiddenInGame", target=streak, bNewHidden=s.op("LessEqual_DoubleDouble", A=left, B=0))
    seq3 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq3, exec_out="then_1")
    b = g.fork(pp.out(seq3, "then_0"), g.y + 900)  # the remote balls: fall, stop at a wall or the floor, go after their life
    ball, i, _ = b.loop(b.get("RemoteBalls"))
    b.branch(b.op("Greater_DoubleDouble", A=b.item(b.get("RBLife"), i), B=0))
    life = local_value(b, "BLeft", pp.REAL, v.f(b, "Subtract", A=b.item(b.get("RBLife"), i), B=dt))
    b.run(A + "Array_Set", TargetArray=b.get("RBLife"), Index=i, Item=life, bSizeToFit=False)
    alive = b.branch(b.op("Greater_DoubleDouble", A=life, B=0))
    b.branch(b.item(b.get("RBFlying"), i))
    bx, by, bz = v.brk(b, b.item(b.get("RBVel"), i))
    vel = local_value(b, "BVel", pp.VEC, v.vec(b, bx, by, v.f(b, "Subtract", A=bz, B=v.f(b, "Multiply", A=b.get("ArcGravity"), B=dt))))
    b.run(A + "Array_Set", TargetArray=b.get("RBVel"), Index=i, Item=vel, bSizeToFit=False)
    old = local_value(b, "BOld", pp.VEC, b.item(b.get("RBPos"), i))
    step = local_value(b, "BStep", pp.REAL, v.f(b, "Multiply", A=b.op("VSize", A=vel), B=dt))
    new = local_value(b, "BNew", pp.VEC, v.add(b, old, v.mul(b, vel, dt)))
    b.run(A + "Array_Set", TargetArray=b.get("RBPos"), Index=i, Item=new, bSizeToFit=False)
    b.run("Actor:K2_SetActorLocation", target=ball, NewLocation=new, bSweep=False, bTeleport=True)
    wall, _ = _reach(b, old, v.add(b, old, v.mul(b, b.op("Normal", A=vel, Tolerance=1e-8), v.f(b, "Add", A=step, B=b.get("BallRadius")))), _skip(b, "PassB"))
    b.branch(wall)
    b.run(A + "Array_Set", TargetArray=b.get("RBFlying"), Index=i, Item=False, bSizeToFit=False)
    gone = b.fork(alive, b.y + 400)
    gone.run(A + "Array_Set", TargetArray=gone.get("RBFlying"), Index=i, Item=False, bSizeToFit=False)
    gone.run("Actor:SetActorHiddenInGame", target=ball, bNewHidden=True)
    # our wands' waves, the saber's swings and the rifle's shots (main.js wraps their onUse / onShot: fire(key))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", camera)
    view = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", camera))
    seq4 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq4, exec_out="then_1")
    w = g.fork(pp.out(seq4, "then_0"), g.y + 1300)
    w.branch(w.op("Greater_IntInt", A=w.get("Waved"), B=w.get("SeenWaves")))
    w.set("SeenWaves", w.get("Waved"))
    w.run(base + "ShareShot", W="wand", From=eye, Dir=view, Speed=0.0)
    for path, counter, seen, key, y in ((SABER, "Swings", "SeenSwings", "saber", 1600), (RIFLE, "Shots", "SeenRifleShots", "rifle", 1900)):
        cls = u.load_class(None, pp.class_path(path))
        if not cls:
            continue
        sq = g.named("Utilities|FlowControl|Sequence")
        g.step(sq, exec_out="then_1")
        h = g.fork(pp.out(sq, "then_0"), g.y + y)
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(path))
        h.branch(h.pure(K + "IsValid", Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
        count = h.get(counter, pp.class_path(path), typed)
        h.branch(h.op("Greater_IntInt", A=count, B=h.get(seen)))
        h.set(seen, count)
        direction = view if key == "saber" else h.get("LastDir", pp.class_path(path), typed)
        h.run(base + "ShareShot", W=key, From=eye, Dir=direction, Speed=0.0)
    # #3233: our suit's strands (main.js wraps suit.onShot: fire('web')), counted by BPC_LundenHand.SuitShots
    sq = g.named("Utilities|FlowControl|Sequence")
    g.step(sq, exec_out="then_1")
    h = g.fork(pp.out(sq, "then_0"), g.y + 2200)
    pawn = h.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    h.branch(h.pure(K + "IsValid", Object=pawn))
    hand = h.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    h.branch(h.pure(K + "IsValid", Object=hand))
    shots = h.get("SuitShots", pp.class_path(HAND), pp.cast_component(h, hand, HAND))
    h.branch(h.op("NotEqual_IntInt", A=shots, B=h.get("SeenWebShots")))
    fresh = local_value(h, "WebFresh", pp.BOOL, h.op("Greater_IntInt", A=shots, B=h.get("SeenWebShots")))  # (before the set below)
    h.set("SeenWebShots", shots)
    h.branch(fresh)
    h.run(base + "ShareShot", W="web", From=eye, Dir=view, Speed=0.0)
    # our basketball throws (Basketball.onUse wrapped by main.js: fire('ball', flight(ball.shotFrom, ball.v)); not a free throw)
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(BASKET))
    g.branch(g.pure(K + "IsValid", Object=found))
    basket = local_value(g, "Basket", pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(BASKET))),
                         g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(BASKET))))
    shot_at = g.get("LastShot", pp.class_path(BASKET), basket)
    g.branch(g.op("Greater_DoubleDouble", A=shot_at, B=g.get("BallSeenShot")))
    g.set("BallSeenShot", shot_at)
    g.branch(g.op("Not_PreBool", A=g.get("ShotFree", pp.class_path(BASKET), basket)))
    ball_v = g.get("V", pp.class_path(BASKET), basket)
    g.run(base + "ShareShot", W="ball", From=g.get("C", pp.class_path(BASKET), basket), Dir=g.op("Normal", A=ball_v, Tolerance=1e-8),
          Speed=v.f(g, "Divide", A=g.op("VSize", A=ball_v), B=100.0))


def install(actors, mesh_actor, glow_mat, ball_colour, ball_r_cm, lines, balls, tag):
    """The others' streaks (`lines` thin tubes of the sparkles' glowing material, hidden until a shot) and their balls."""
    streaks = []
    for i in range(lines):
        a = mesh_actor(actors, "cylinder", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [1.2, 1.2, 100], 0xffffff, f"Remote streak {i}", [tag], mat=glow_mat)
        a.set_actor_hidden_in_game(True)
        a.static_mesh_component.set_editor_property("cast_shadow", False)
        streaks.append(a)
    pool = []
    for i in range(balls):
        a = mesh_actor(actors, "sphere", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [2 * ball_r_cm] * 3, ball_colour, f"Remote ball {i}", [tag])
        a.set_actor_hidden_in_game(True)
        pool.append(a)
    return streaks, pool
