"""#2715: shared Nerf for BP_LundenNerf (build_nerf.py), the web's fight between two armed players (src/combat.js,
cloudflare/players.js COMBAT; the launcher's unreal/Launcher/SharedRoom.cs NerfShot).

  Foes() -> Count            the other players' figures (BP_LundenPeer) holding a blaster (`h` 'nerf', the "i" row), not away.
  PredictTarget(From, Dir) -> Id   combat.js nerfCandidate + combatWorldPathBlocked: the dart's own path in 20 ms steps (the
                             same closed-form stepNerf as Step) against each foe's body (COMBAT.body [low, high] m over the
                             feet, COMBAT.hitRadius: a vertical capsule, sampled every fifth of a step), stopped by the first
                             wall (a Visibility trace that skips the figures); the first foe met, or "".
  SendShot(From, Dir)        fire('nerf'): with a foe in the room, ONE `shared a nerf o d s to` for the launcher (Unreal cm),
                             which rounds it as combat.js does; nothing without a foe (fire returns at once on the web).
  ReadShared()               the launcher's Shared rows (BPC_LundenNetwork's table): `a` another armed player's dart, drawn
                             (FireRemote: the blasters' pool, remote, stops at a wall, gone after COMBAT.shotLife s, the shot
                             sound at its start); `hit` the room's word that our dart hit (the badge "Träff!" / "Huvudträff!"
                             for COMBAT.hitMarker.lifeMs, the room's award points, sfx.playerHit, a splat at the figure and,
                             #2348, its flinch away from us, a head hit's when the row says so: peer_shot_hit.py);
                             `hurt` we were hit (COMBAT.flash s of red, sfx.ouch; the lives are the room's, #2293).
  OnHurtBy(By, Head)         #2348: a hurt row's shooter (the room's `by`, "" from an older launcher's five-field row) and
                             head hit, kept in HurtBy / HurtHead for our own flinch (self_hit.py), then OnHurt.
#3079: Foes counts a figure holding any weapon (peer_torch.ARMED); an `a` row with the weapon as an eleventh field is another
player's shot with that weapon (weapons_shared.FireRemoteWeapon), a `hit` row with the weapon as an eighth field our hit with it
(the badge and the splat, but sfx.playerHit only for the blaster, as combat.js hit).
Rows from before this component saw the table (the launcher keeps a minute of them) are skipped, not replayed.
"""
import unreal as u

import player_parts as pp
import basket_flight as v
import build_network as net
from build_network_peers import local_value, split, string_eq, STRINGS
from build_stats import local, lget, lset
import peer_torch

PEER = "/Game/Lunden/Network/BP_LundenPeer"
NET = pp.class_path(net.COMPONENT)
S, A, K, TABLE = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:"
OUCH = "/Game/Lunden/Audio/Landing/SW_LundenOuch"
SAMPLES = 5


def variables(snd, obj):
    return {"LastSharedPacket": pp.STRING, "LastSharedSeq": pp.INT, "SharedSeen": pp.BOOL, "FoeList": pp.array(obj),
            "HitRadius": pp.REAL, "BodyLow": pp.REAL, "BodyHigh": pp.REAL, "ShotLife": pp.REAL, "FlashSeconds": pp.REAL,
            "MarkerSeconds": pp.REAL, "PlayerHitSound": snd, "OuchSound": snd,
            # #3242: shared room target state (SharedTarget.cs `tg` row)
            "SharedTargetLive": pp.BOOL, "LastTargetWelcome": pp.INT,
            # test log
            "ShotsSent": pp.INT, "LastSentTo": pp.STRING, "RemoteShots": pp.INT, "HitsConfirmed": pp.INT, "PvpPoints": pp.INT, "KillsConfirmed": pp.INT,
            "HurtsTaken": pp.INT, "HurtBy": pp.STRING, "HurtHead": pp.BOOL, "LastHitTo": pp.STRING, "PredictSteps": pp.INT,
            "TargetHitsSent": pp.INT, "LastTargetSent": pp.STRING, "QuietPlaces": pp.INT}


def num(g, text):
    return g.pure(S + "Conv_StringToDouble", InString=text)


def text(g, value):
    return g.pure(S + "Conv_DoubleToString", InDouble=value)


def transport(g):
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    return pp.cast_component(g, found, net.COMPONENT)


def graphs(bp, base):
    peer = pp.class_path(PEER)

    # Foes() -> Count: FoeList = the armed, present figures
    g, _ = pp.function(bp, "Foes", [], [("Count", pp.INT)])
    g.run(A + "Array_Clear", TargetArray=g.get("FoeList"))
    figures = g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=peer)
    actor, _, done = g.loop(figures)
    typed = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, peer))
    holding = g.get("Holding", peer, typed)
    armed = string_eq(g, holding, peer_torch.FIGHTS[0])
    for key in peer_torch.FIGHTS[1:]:  # #3079: any weapon (#3233: and the suit's web)
        armed = g.op("BooleanOR", A=armed, B=string_eq(g, holding, key))
    g.branch(g.op("BooleanAND", A=armed, B=g.op("Not_PreBool", A=g.get("Away", peer, typed))))
    g.run(A + "Array_Add", TargetArray=g.get("FoeList"), NewItem=actor)
    g = g.fork(done, g.y + 300)
    g.ret(Count=g.pure(A + "Array_Length", TargetArray=g.get("FoeList")))

    # Meets(A, B, Feet) -> Hit: the segment A-B against a body: SAMPLES points, each within HitRadius of the vertical axis
    # between BodyLow and BodyHigh over the feet, or of the two end centres (the capsule's caps)
    g, p = pp.function(bp, "Meets", [("A", pp.VEC), ("B", pp.VEC), ("Feet", pp.VEC)], [("Hit", pp.BOOL)])
    fx, fy, fz = v.brk(g, p["Feet"])
    low = local_value(g, "Low", pp.REAL, v.f(g, "Add", A=fz, B=g.get("BodyLow")))
    high = local_value(g, "High", pp.REAL, v.f(g, "Add", A=fz, B=g.get("BodyHigh")))
    k, done = g.count(0, SAMPLES)
    q = local_value(g, "Q", pp.VEC, g.op("VLerp", A=p["A"], B=p["B"], Alpha=v.f(g, "Divide", A=g.op("Conv_IntToDouble", InInt=k), B=SAMPLES)))
    qx, qy, qz = v.brk(g, q)
    flat = g.op("VSize", A=v.vec(g, v.f(g, "Subtract", A=qx, B=fx), v.f(g, "Subtract", A=qy, B=fy), 0))
    r = g.get("HitRadius")
    side = g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=flat, B=r),
                B=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=qz, B=low), B=g.op("LessEqual_DoubleDouble", A=qz, B=high)))
    caps = g.op("BooleanOR", A=g.op("LessEqual_DoubleDouble", A=g.op("VSize", A=v.sub(g, q, v.vec(g, fx, fy, low))), B=r),
                B=g.op("LessEqual_DoubleDouble", A=g.op("VSize", A=v.sub(g, q, v.vec(g, fx, fy, high))), B=r))
    g.branch(g.op("BooleanOR", A=side, B=caps))
    g.ret(Hit=True)
    g = g.fork(done, g.y + 400)
    g.ret(Hit=False)

    # PredictTarget(From, Dir) -> Id: the dart's path segment by segment (mutable locals: P, V, Gone)
    g, p = pp.function(bp, "PredictTarget", [("From", pp.VEC), ("Dir", pp.VEC)], [("Id", pp.STRING)])
    actor_ref = pp.BP.get_object_reference_type(u.Actor.static_class())
    for name, kind in (("P", pp.VEC), ("V", pp.VEC), ("Gone", pp.REAL), ("PFloor", pp.REAL), ("SegB", pp.VEC), ("Reach", pp.VEC),
                       ("Wall", pp.BOOL), ("PT2", pp.REAL), ("Len", pp.REAL), ("Ended", pp.BOOL)):
        local(g, name, kind)
    local(g, "Skip", pp.array(actor_ref))
    lset(g, "P", p["From"])
    lset(g, "V", v.mul(g, p["Dir"], g.get("Speed")))
    lset(g, "Gone", 0.0)
    lset(g, "PFloor", v.f(g, "Add", A=pp.out(g.node_of(base + "NerfFloor", From=p["From"]), "Floor"), B=0.8))  # (#3241)
    lset(g, "Skip", g.get("Ignore"))
    g.run(A + "Array_Append", TargetArray=lget(g, "Skip"), SourceArray=g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=peer))
    g.set("PredictSteps", 0)
    step, done = g.count(0, 199)
    g.set("PredictSteps", g.op("Add_IntInt", A=step, B=1))
    a, floor, grav, dt = lget(g, "P"), lget(g, "PFloor"), g.get("Gravity"), 0.02
    vx, vy, vz = v.brk(g, lget(g, "V"))
    ax, ay, pz = v.brk(g, a)

    def drop(h, t):  # vz t - g t^2 / 2 (t a pin, or the fixed step)
        half_tt = 0.5 * t * t if isinstance(t, float) else v.f(h, "Multiply", A=v.f(h, "Multiply", A=t, B=t), B=0.5)
        return v.f(h, "Subtract", A=v.f(h, "Multiply", A=vz, B=t), B=v.f(h, "Multiply", A=grav, B=half_tt))

    def length(h, t):
        return h.op("VSize", A=v.vec(h, v.f(h, "Multiply", A=vx, B=t), v.f(h, "Multiply", A=vy, B=t), drop(h, t)))

    landed = g.op("LessEqual_DoubleDouble", A=v.f(g, "Add", A=pz, B=drop(g, dt)), B=floor)
    root_ = g.op("Sqrt", A=v.f(g, "Add", A=v.f(g, "Multiply", A=vz, B=vz),
                                 B=v.f(g, "Multiply", A=v.f(g, "Multiply", A=grav, B=2), B=g.op("FMax", A=0, B=v.f(g, "Subtract", A=pz, B=floor)))))
    t = g.op("SelectFloat", A=g.op("FClamp", Value=v.f(g, "Divide", A=v.f(g, "Add", A=vz, B=root_), B=grav), Min=0, Max=dt), B=dt, bPickA=landed)
    remaining = v.f(g, "Subtract", A=g.get("Range"), B=lget(g, "Gone"))
    over = g.op("Greater_DoubleDouble", A=length(g, t), B=remaining)
    lset(g, "PT2", g.op("SelectFloat", A=v.f(g, "Multiply", A=t, B=v.f(g, "Divide", A=remaining, B=g.op("FMax", A=length(g, t), B=1e-6))),
                         B=t, bPickA=over))
    t2 = lget(g, "PT2")
    lset(g, "Len", length(g, t2))
    lset(g, "SegB", v.vec(g, v.f(g, "Add", A=ax, B=v.f(g, "Multiply", A=vx, B=t2)), v.f(g, "Add", A=ay, B=v.f(g, "Multiply", A=vy, B=t2)),
                          g.op("FMax", A=floor, B=v.f(g, "Add", A=pz, B=drop(g, t2)))))
    # the wall first: the part of the segment before it is what the dart can still reach (combatWorldPathBlocked)
    node = g.node_of(K + "LineTraceSingle", Start=a, End=lget(g, "SegB"), TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=lget(g, "Skip"), bIgnoreSelf=True)
    lset(g, "Wall", pp.out(node, "ReturnValue"))
    lset(g, "Reach", g.op("SelectVector", A=pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit")), "ImpactPoint"),
                          B=lget(g, "SegB"), bPickA=lget(g, "Wall")))
    lset(g, "Ended", g.op("BooleanOR", A=lget(g, "Wall"), B=g.op("BooleanOR", A=landed, B=g.op(
        "GreaterEqual_DoubleDouble", A=v.f(g, "Add", A=lget(g, "Gone"), B=lget(g, "Len")), B=v.f(g, "Subtract", A=g.get("Range"), B=0.01)))))
    foe, _, foes_done = g.loop(g.get("FoeList"))
    met = g.node_of(base + "Meets", A=a, B=lget(g, "Reach"), Feet=g.pure("Actor:K2_GetActorLocation", target=foe))
    g.branch(pp.out(met, "Hit"))
    typed = g.cast(foe, ["CastToActor"], u.Actor.static_class(), u.load_class(None, peer))
    g.ret(Id=g.get("PeerId", peer, typed))
    g = g.fork(foes_done, g.y + 500)
    going = g.branch(g.op("Not_PreBool", A=lget(g, "Ended")))
    lset(g, "Gone", v.f(g, "Add", A=lget(g, "Gone"), B=lget(g, "Len")))
    lset(g, "V", v.vec(g, vx, vy, v.f(g, "Subtract", A=vz, B=v.f(g, "Multiply", A=grav, B=lget(g, "PT2")))))
    lset(g, "P", lget(g, "SegB"))
    g.fork(going, g.y + 300).ret(Id="")
    g = g.fork(done, g.y + 700)
    g.ret(Id="")

    # SendShot(From, Dir): one message for a shot with a foe in the room
    g, p = pp.function(bp, "SendShot", [("From", pp.VEC), ("Dir", pp.VEC)])
    g.branch(g.op("Greater_IntInt", A=pp.out(g.node_of(base + "Foes"), "Count"), B=0))
    to = local_value(g, "To", pp.STRING, pp.out(g.node_of(base + "PredictTarget", From=p["From"], Dir=p["Dir"]), "Id"))
    x, y, z = v.brk(g, p["From"])
    dx, dy, dz = v.brk(g, p["Dir"])
    speed = text(g, v.f(g, "Divide", A=g.get("Speed"), B=100))
    packet = net.join(g, ["shared", "a", "nerf", text(g, x), text(g, y), text(g, z), text(g, dx), text(g, dy), text(g, dz), speed, to], "\t")
    t = transport(g)
    g.branch(g.pure(NET + ":WritePacket", t, result="Written", Packet=packet))
    g.set("ShotsSent", g.op("Add_IntInt", A=g.get("ShotsSent"), B=1))
    g.set("LastSentTo", to)

    # FireRemote(From, Dir, Speed): another player's dart from the blasters' pool
    g, p = pp.function(bp, "FireRemote", [("From", pp.VEC), ("Dir", pp.VEC), ("Speed", pp.REAL)])
    count = g.pure(A + "Array_Length", TargetArray=g.get("Darts"))
    i = local_value(g, "Slot", pp.INT, g.op("Percent_IntInt", A=g.get("Next"), B=count))
    g.set("Next", g.op("Add_IntInt", A=g.get("Next"), B=1))
    floor = local_value(g, "ShotFloor", pp.REAL, pp.out(g.node_of(base + "NerfFloor", From=p["From"]), "Floor"))  # (#3241)
    speed = g.op("SelectFloat", A=g.get("Speed"), B=v.f(g, "Multiply", A=p["Speed"], B=100), bPickA=g.op("LessEqual_DoubleDouble", A=p["Speed"], B=0))
    for name, value in (("DPos", p["From"]), ("DFrom", p["From"]), ("DVel", v.mul(g, g.op("Normal", A=p["Dir"], Tolerance=1e-8), speed)),
                        ("DFloor", floor), ("DTravel", 0.0), ("DFlying", True), ("DSpent", True), ("DRemote", True),
                        ("DBorn", g.pure("GameplayStatics:GetTimeSeconds"))):
        g.run(A + "Array_Set", TargetArray=g.get(name), Index=i, Item=value, bSizeToFit=False)
    # (another player's dart passes the figures, as on the web, where only the world stops it: `blocked` is this.reach)
    figure, _, figures_done = g.loop(g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=peer))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Ignore"), NewItem=figure)
    g = g.fork(figures_done, g.y + 300)
    g.run(base + "Show", Index=i, Visible=True)
    g.run(base + "PlaceDart", Index=i, Flat=False)
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ShotSound"), Location=p["From"], VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))
    g.set("RemoteShots", g.op("Add_IntInt", A=g.get("RemoteShots"), B=1))

    # OnHit(Fields): seq hit to l dead points head
    g, p = pp.function(bp, "OnHit", [("Fields", STRINGS)])
    f = p["Fields"]
    head = string_eq(g, g.item(f, 6), "1")
    g.set("HitsConfirmed", g.op("Add_IntInt", A=g.get("HitsConfirmed"), B=1))
    g.set("PvpPoints", g.op("Add_IntInt", A=g.get("PvpPoints"), B=g.pure(S + "Conv_StringToInt", InString=g.item(f, 5))))
    # #2876: a hit that was the target's last life (stats.js recordPlayerKill; each event row is read once)
    g.set("KillsConfirmed", g.op("Add_IntInt", A=g.get("KillsConfirmed"),
                                 B=g.op("SelectInt", A=1, B=0, bPickA=string_eq(g, g.item(f, 4), "1"))))
    g.set("LastHitTo", g.item(f, 2))
    g.set("BadgeText", g.op("SelectString", A="Huvudträff!", B="Träff!", bPickA=head))
    g.set("BadgeT", g.get("MarkerSeconds"))
    hs = g.named("Utilities|FlowControl|Sequence")
    g.step(hs, exec_out="then_1")
    nerf = g.fork(pp.out(hs, "then_0"), g.y + 300)  # (#3079: a hit row without a weapon field is the blaster's)
    nerf.branch(nerf.op("EqualEqual_IntInt", A=nerf.pure(A + "Array_Length", TargetArray=f), B=7))
    nerf.run("GameplayStatics:PlaySound2D", Sound=nerf.get("PlayerHitSound"), VolumeMultiplier=nerf.get("Volume"))
    g.run(base + "Foes")
    figure, _, _ = g.loop(g.get("FoeList"))
    typed = g.cast(figure, ["CastToActor"], u.Actor.static_class(), u.load_class(None, peer))
    g.branch(string_eq(g, g.get("PeerId", peer, typed), g.item(f, 2)))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("SplatSound"),
          Location=v.add(g, g.pure("Actor:K2_GetActorLocation", target=figure), v.vec(g, 0, 0, 120)),
          VolumeMultiplier=g.get("Volume"), AttenuationSettings=g.get("Attenuation"))
    # #2348: its body flinches away from us, a head hit's when the room says so (combat.js flinchGhost; peer_shot_hit.py)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=eye)
    g.run(peer + ":ShowShotHit", typed, Head=head, FromX=pp.out(at, "X"), FromY=pp.out(at, "Y"),
          Lives=g.pure(S + "Conv_StringToInt", InString=g.item(f, 3)), Last=string_eq(g, g.item(f, 4), "1"))

    # OnHurt(): the red flash and "aj" (the lives are the room's)
    g, _ = pp.function(bp, "OnHurt")
    g.set("HurtsTaken", g.op("Add_IntInt", A=g.get("HurtsTaken"), B=1))
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.run("PlayerCameraManager:StartCameraFade", cam, FromAlpha=0.55, ToAlpha=0.0, Duration=g.get("FlashSeconds"),
          Color=u.LinearColor(0.78, 0, 0, 1), bShouldFadeAudio=False, bHoldWhenFinished=False)
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("OuchSound"), VolumeMultiplier=g.get("Volume"))

    # OnHurtBy(By, Head): #2348 the row's shooter and head hit, then OnHurt
    g, p = pp.function(bp, "OnHurtBy", [("By", pp.STRING), ("Head", pp.BOOL)])
    g.set("HurtBy", p["By"])
    g.set("HurtHead", p["Head"])
    g.run(base + "OnHurt")


def send_target_graph(bp, base):
    """#3242: SendTargetHit(Pts): send `shared tg pts v` for the launcher (SharedTarget.cs supplies n)."""
    g, p = pp.function(bp, "SendTargetHit", [("Pts", pp.INT)])
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    g.branch(g.pure(K + "IsValid", Object=found))
    t = pp.cast_component(g, found, net.COMPONENT)
    packet = net.join(g, ["shared", "tg", g.pure(S + "Conv_IntToString", InInt=p["Pts"]),
                          g.pure(S + "Conv_IntToString", InInt=g.get("TVersion"))], "\t")
    g.branch(g.pure(NET + ":WritePacket", t, result="Written", Packet=packet))
    g.set("TargetHitsSent", g.op("Add_IntInt", A=g.get("TargetHitsSent"), B=1))
    g.set("LastTargetSent", packet)


def read_graph(bp, base):
    """SpotGroundAt, OnTarget (#3242) and ReadShared (#3079: after paint_graphs and weapons_shared.remote_graphs)."""
    # SpotGroundAt(X, Z) -> Found, GroundCm: look up the known ground height of home or a park spot (web metres)
    g, p = pp.function(bp, "SpotGroundAt", [("X", pp.REAL), ("Z", pp.REAL)], [("Found", pp.BOOL), ("GroundCm", pp.REAL)])
    at_home = g.op("BooleanAND",
                   A=g.op("Less_DoubleDouble", A=g.op("Abs", A=v.f(g, "Subtract", A=p["X"], B=g.get("HomeX"))), B=0.01),
                   B=g.op("Less_DoubleDouble", A=g.op("Abs", A=v.f(g, "Subtract", A=p["Z"], B=g.get("HomeZ"))), B=0.01))
    not_home = g.branch(at_home)
    g.ret(Found=True, GroundCm=g.get("HomeGround"))
    g = g.fork(not_home, g.y + 300)
    sx, i, done = g.loop(g.get("SpotX"))
    match = g.op("BooleanAND",
                 A=g.op("Less_DoubleDouble", A=g.op("Abs", A=v.f(g, "Subtract", A=sx, B=p["X"])), B=0.01),
                 B=g.op("Less_DoubleDouble", A=g.op("Abs", A=v.f(g, "Subtract", A=g.item(g.get("SpotZ"), i), B=p["Z"])), B=0.01))
    g.branch(match)
    g.ret(Found=True, GroundCm=g.item(g.get("SpotGround"), i))
    g = g.fork(done, g.y + 400)
    g.ret(Found=False, GroundCm=g.get("HomeGround"))

    # OnTarget(Fields): #3242: persistent `tg welcomes v x z rot points quiet` row (TargetSync.receive + Target.move)
    g, p = pp.function(bp, "OnTarget", [("Fields", STRINGS)])
    f = p["Fields"]
    welcomes = local_value(g, "Welcomes", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.item(f, 1)))
    ver = local_value(g, "Ver", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.item(f, 2)))
    tx = local_value(g, "TX", pp.REAL, num(g, g.item(f, 3)))
    tz = local_value(g, "TZ", pp.REAL, num(g, g.item(f, 4)))
    trot = local_value(g, "TRot", pp.REAL, num(g, g.item(f, 5)))
    tpts = local_value(g, "TPts", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.item(f, 6)))
    quiet = local_value(g, "Quiet", pp.BOOL, string_eq(g, g.item(f, 7), "1"))
    spot = g.node_of(base + "SpotGroundAt", X=tx, Z=tz)
    ground = local_value(g, "TGround", pp.REAL, pp.out(spot, "GroundCm"))
    valid = g.op("BooleanAND", A=pp.out(spot, "Found"),
                 B=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=ver, B=0),
                        B=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=tpts, B=0),
                               B=g.op("BooleanAND", A=g.op("Less_IntInt", A=tpts, B=g.get("MoveEvery")),
                                      B=g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=trot), B=3.141593)))))
    g.branch(valid)
    g.set("SharedTargetLive", True)
    new_welcome = local_value(g, "NewWelcome", pp.BOOL, g.op("NotEqual_IntInt", A=welcomes, B=g.get("LastTargetWelcome")))
    g.branch(g.op("BooleanOR", A=new_welcome, B=g.op("GreaterEqual_IntInt", A=ver, B=g.get("TVersion"))))
    should_move = local_value(g, "ShouldMove", pp.BOOL, g.op("BooleanOR", A=new_welcome, B=g.op("Greater_IntInt", A=ver, B=g.get("TVersion"))))
    g.set("LastTargetWelcome", welcomes)
    g.set("TVersion", ver)
    g.set("TPoints", tpts)
    g.branch(should_move)
    dx = g.op("Greater_DoubleDouble", A=g.op("Abs", A=v.f(g, "Subtract", A=tx, B=g.get("StateX"))), B=0.001)
    dz = g.op("Greater_DoubleDouble", A=g.op("Abs", A=v.f(g, "Subtract", A=tz, B=g.get("StateZ"))), B=0.001)
    dr = g.op("Greater_DoubleDouble", A=g.op("Abs", A=v.f(g, "Subtract", A=trot, B=g.get("StateRot"))), B=0.001)
    g.branch(g.op("BooleanOR", A=g.op("BooleanOR", A=dx, B=dz), B=g.op("BooleanOR", A=dr, B=g.get("Pending"))))
    animated = g.branch(quiet)
    g.run(base + "DropTargetMarks")
    g.run(base + "PlaceTarget", X=tx, Z=tz, Rot=trot, GroundCm=ground)
    g.set("Pending", False)
    g.set("QuietPlaces", g.op("Add_IntInt", A=g.get("QuietPlaces"), B=1))
    a = g.fork(animated, g.y + 300)
    a.set("PendX", tx)
    a.set("PendZ", tz)
    a.set("PendRot", trot)
    a.set("PendGround", ground)
    a.set("Pending", True)
    a.set("Moves", a.op("Add_IntInt", A=a.get("Moves"), B=1))

    # ReadShared(): the launcher's Shared rows when they change
    g, _ = pp.function(bp, "ReadShared")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    g.branch(g.pure(K + "IsValid", Object=found))
    t = pp.cast_component(g, found, net.COMPONENT)
    packet = local_value(g, "Packet", pp.STRING, g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("PeerTableId", NET, t), Key="Shared"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastSharedPacket")))
    g.set("LastSharedPacket", packet)
    g.set("SharedTargetLive", False)
    local(g, "Newest", pp.INT)
    lset(g, "Newest", g.get("LastSharedSeq"))
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    row, index, done = g.loop(rows)
    g.branch(g.op("Greater_IntInt", A=index, B=0))  # (row 0 is the room header)
    fields = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    # #3242: persistent room target row: tg welcomes v x z rot points quiet (processed even on the first packet)
    not_tg = g.branch(g.op("BooleanAND", A=string_eq(g, g.item(fields, 0), "tg"),
                           B=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=8)))
    g.run(base + "OnTarget", Fields=fields)
    ev = g.fork(not_tg, g.y + 300)
    seq = ev.pure(S + "Conv_StringToInt", InString=ev.item(fields, 0))
    ev.branch(ev.op("Greater_IntInt", A=seq, B=ev.get("LastSharedSeq")))
    lset(ev, "Newest", ev.op("Max", A=seq, B=lget(ev, "Newest")))
    ev.branch(ev.get("SharedSeen"))  # (the first packet only sets where we start)
    kind, n = ev.item(fields, 1), ev.pure(A + "Array_Length", TargetArray=fields)
    not_a = ev.branch(ev.op("BooleanAND", A=string_eq(ev, kind, "a"), B=ev.op("EqualEqual_IntInt", A=n, B=10)))
    vals = [num(ev, ev.item(fields, k)) for k in range(3, 10)]
    ev.run(base + "FireRemote", From=v.vec(ev, *vals[0:3]), Dir=v.vec(ev, *vals[3:6]), Speed=vals[6])
    w = ev.fork(not_a, ev.y + 400)  # #3079: another weapon's shot
    not_w = w.branch(w.op("BooleanAND", A=string_eq(w, kind, "a"), B=w.op("EqualEqual_IntInt", A=n, B=11)))
    vals = [num(w, w.item(fields, k)) for k in range(3, 10)]
    w.run(base + "FireRemoteWeapon", Id=w.item(fields, 2), W=w.item(fields, 10), From=v.vec(w, *vals[0:3]), Dir=v.vec(w, *vals[3:6]), Speed=vals[6])
    h = w.fork(not_w, w.y + 400)
    not_hit = h.branch(h.op("BooleanAND", A=string_eq(h, kind, "hit"), B=h.op("BooleanOR", A=h.op("EqualEqual_IntInt", A=n, B=7),
                                                                                       B=h.op("EqualEqual_IntInt", A=n, B=8))))
    h.run(base + "OnHit", Fields=fields)
    u2 = h.fork(not_hit, h.y + 300)
    # `hurt`: seq, kind, id, lives, dead, then (#2348) the shooter and the head hit; an older launcher's row stops at dead
    not_old = u2.branch(u2.op("BooleanAND", A=string_eq(u2, kind, "hurt"), B=u2.op("EqualEqual_IntInt", A=n, B=5)))
    u2.run(base + "OnHurtBy", By="", Head=False)
    u3 = u2.fork(not_old, u2.y + 300)
    u3.branch(u3.op("BooleanAND", A=string_eq(u3, kind, "hurt"), B=u3.op("EqualEqual_IntInt", A=n, B=7)))
    u3.run(base + "OnHurtBy", By=u3.item(fields, 5), Head=string_eq(u3, u3.item(fields, 6), "1"))
    g = g.fork(done, g.y + 1200)
    g.set("LastSharedSeq", lget(g, "Newest"))
    g.set("SharedSeen", True)

    # ExpireRemote(): another player's darts go after COMBAT.shotLife s
    g, _ = pp.function(bp, "ExpireRemote")
    now = g.pure("GameplayStatics:GetTimeSeconds")
    _, i, _ = g.loop(g.get("Darts"))
    old = g.op("Greater_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.item(g.get("DBorn"), i)), B=g.get("ShotLife"))
    g.branch(g.op("BooleanAND", A=g.item(g.get("DRemote"), i), B=old))
    for name, value in (("DRemote", False), ("DFlying", False)):
        g.run(A + "Array_Set", TargetArray=g.get(name), Index=i, Item=value, bSizeToFit=False)
    g.run(base + "Show", Index=i, Visible=False)
