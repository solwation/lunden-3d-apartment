"""#3065: the bow and its arrows in BP_LundenNerf (src/bow.js Bow / Arrows, src/bowflight.js stepArrow; build_nerf.py).

The bow is a carry thing of the l1007 zone (export-bow.js: furn_bow, its cushion box furn_bow_box with the lid a storage
row, the quiver in it and a spare arrow furn_bow_arrow), so E on the box's lid opens it and E on the bow takes it, as on the
web while the lid is open; E on the box puts it back. BP_LundenNerf:
  - FireHeld with the bow in the hand (a click / the pad's RT, Bow.trigger(true)) starts the draw: the string comes back
    with an arrow on it (one more actor of the arrows' mesh, hidden otherwise) over BOW.drawTime s to BOW.pull m.
  - Letting go of the button (the left mouse button or the pad's RT no longer down, Bow.trigger(false)) looses the arrow at
    the draw (Bow.loose): under BOW.minDraw nothing flies, else from BOW loose.ahead m in front of the eye and loose.down m
    lower, at BOW.speed[0] + (speed[1] - speed[0]) x draw m/s along the view, with the thwip (sfx.thwip).
  - The arrows (a pool of BOW.arrows, the spare arrow's mesh) fly on stepArrow (gravity, then the step), their point
    BOW.len ahead of the nock; the first Visibility surface the point's step meets (past the pawn, the darts, the blasters,
    the wands, the bow and the arrows) holds it BOW.depth deep for BOW.stick s, with the splat; a hit on the Nerf target
    scores (Target.hit from where it was loosed) and the arrow rides with the target. In flight an arrow lives BOW.flight s.
  - Held, the bow is drawn at BOW.heldScale (Bow.onTake) and the Nerf target rises (the bow `hitsTarget`).
The web's string is a Line; here two thin cylinders from the bow's tips to the nock, placed every frame from the bow's
actor (the export's (x, z, y) frame: the web's model point (x, y, z) m is the actor's local (x, z, y) x 100 cm).
  - #2356: drawn, the bow comes BOW toEye m towards the eye at full draw (Bow.setString: the model's z in the view; here its
    place on the camera, which the hand gave it when taken, and back there when the draw ends).
  - #2356: a right click (the pad's LT) with the bow in the hand and not drawing looses one arrow at BOW.tap of a full draw
    (Bow.use, through main.js click(2) -> held.use()), not within BOW tapGuard s of the last loose.
Not ported: the box as a seat (its rest spots are skipped by export-player.js: the world's box is not an exported piece). #3079: shared fights (weapons_shared.py): BowLoose shares the arrow
(ShareShot 'bow' from its origin at its speed), another player's arrow flies from this pool (ARemote).
"""
import unreal as u

import basket_flight as v
import player_parts as pp
from build_network_peers import local_value
from wand_magic import _hand_held, _play
import pad_input
from lift_audio import Mix

A, K = "KismetArrayLibrary:", "KismetSystemLibrary:"
TIPS = (59.0, 10.0)  # cm in the bow's actor: the string's ends at web (0, +-0.59, 0.1) m (src/bow.js STRING_TOP / STRING_BOT)
NOCK_X = -1.2  # cm: the nocked arrow beside the string (Bow.setString: x -0.012 m)
STRING_CM = 0.3  # cm: the string's thickness (the web draws a 1 px line; *guess*)
TRANSCRIBED = {  # the web bodies this file transcribes (nerf-params.json bodies; build_nerf.params checks them)
    "Bow.loose": "233208394df74585e55cfb28ab885ea58901e2aca22635a2ad7f31db4013ed5a",
    "Bow.tick": "86230ad92002e02ef13c299e84f3ab0de2e67fb85cd9a6debb902e126cb6386d",
    "Bow.trigger": "7190839b4dc9267cac8925ed0eee24075b704d28fe5378bf858ae20a08eb0b33",
    "Bow.use": "41965d19b8fe40dc886b5f87cad6fc49d9bd3caa225042d4eaaf7650552a12ae",
    "Bow.setString": "f87e4549c77a21233177b9b81d87c544278410216abc9b0867a01e083de27691",
    "Arrows.fire": "e59bbc352549d31fca8feeceb53035a8185d65a1ecb9b5b8fc8a5d6ecde39885",
    "Arrows.update": "975cbff587d4c9bed0b2998f5635f9422e6f59a7023d8aaef6460ca399e45786",
    "stepArrow": "10f51d8317c21e8b73292778dfd66c6976b69967e6d81a0810e6d0c421a2d817",
}


SOUNDS = {"thwip": "2746b70fcc689a19bb44706bf190f77fd1020658f0668be2c396b62974a457b2"}  # (nerf-params.json sounds)


def thwip():
    """sfx.thwip (the bow's loose; #597's web shot): band-passed noise (2600 Hz, Q 2.5) over 0.12 s at 0.3 (attack 4 ms) and a
    sine 900 -> 2200 Hz over 0.1 s at 0.05; out(pos, 0.7). Baked as nerf_audio's sounds (its own file, so their stamp stays)."""
    m = Mix(0.16, 3065)
    m.noise(0, 0.12, "bandpass", 2600, 2.5, 0.3, attack=0.004)
    m.tone(0, 0.1, 900, 2200, 0.05)
    return [x * 0.7 for x in m.out]


def variables(snd, obj):
    return {
        "BowTag": pp.NAME, "SpareTag": pp.NAME, "BowActor": obj, "SpareActor": obj, "NockActor": obj, "StringActors": pp.array(obj),
        "BowDrawTime": pp.REAL, "BowMinDraw": pp.REAL, "BowSpeed0": pp.REAL, "BowSpeed1": pp.REAL, "BowGravity": pp.REAL,
        "ArrowLen": pp.REAL, "ArrowStick": pp.REAL, "ArrowFlight": pp.REAL, "BowPull": pp.REAL, "BowHeldScale": pp.REAL,
        "LooseAhead": pp.REAL, "LooseDown": pp.REAL, "ArrowDepth": pp.REAL, "ThwipSound": snd,
        "Drawing": pp.BOOL, "Draw": pp.REAL, "HoldOverride": pp.BOOL,
        "BowToEye": pp.REAL, "BowTap": pp.REAL, "BowTapGuard": pp.REAL, "BowReleasedAt": pp.REAL,  # #2356 (Bow.setString, Bow.use)
        "DrawBase": pp.VEC, "DrawPushed": pp.BOOL,  # #2356: the bow's place on the camera before the draw moved it
        "Arrows": pp.array(obj), "APos": pp.array(pp.VEC), "AVel": pp.array(pp.VEC), "ALife": pp.array(pp.REAL),
        "AFlying": pp.array(pp.BOOL), "AOrigin": pp.array(pp.VEC), "ArrowNext": pp.INT,
        "ARemote": pp.array(pp.BOOL),  # #3079: another player's arrow (weapons_shared.FireRemoteWeapon): it scores nothing
        # test log
        "BowDraws": pp.INT, "BowShots": pp.INT, "BowDud": pp.INT, "BowTaps": pp.INT, "ArrowsStuck": pp.INT, "ArrowTargetHits": pp.INT,
        "LastLoose": pp.REAL, "LastArrowSpeed": pp.REAL, "LastArrowHit": pp.VEC, "LastArrowOrigin": pp.VEC,
    }


def _ignore(g):
    """Who an arrow passes: the controller's Ignore (the darts, the pawn, the blasters, the wands), the bow, its arrows."""
    skip = local_value(g, "Pass", pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())), g.get("Ignore"))
    g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.get("Arrows"))
    return skip


def graphs(bp, base):
    obj = pp.BP.get_object_reference_type(u.Actor.static_class())

    # FindBow: the exported bow and its spare arrow by their ids (their level streams in after BeginPlay); the spare arrow
    # hides (an imported, static actor: the nocked arrow is one of this level's own, NockActor)
    g, _ = pp.function(bp, "FindBow")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=g.get("BowTag"), result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=found), B=0))
    g.set("BowActor", g.item(found, 0))
    g.run(A + "Array_Add", TargetArray=g.get("Ignore"), NewItem=g.get("BowActor"))
    g.run(A + "Array_Add", TargetArray=g.get("Ignore"), NewItem=g.get("NockActor"))
    spare = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=g.get("SpareTag"), result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=spare), B=0))
    g.set("SpareActor", g.item(spare, 0))
    g.run("Actor:SetActorHiddenInGame", target=g.get("SpareActor"), bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=g.get("SpareActor"), bNewActorEnableCollision=False)
    g.run(A + "Array_Add", TargetArray=g.get("Ignore"), NewItem=g.get("SpareActor"))

    # ArrowBegin: one state per arrow actor
    g, _ = pp.function(bp, "ArrowBegin")
    _, _, done = g.loop(g.get("Arrows"))
    for name, value in (("APos", g.op("MakeVector")), ("AVel", g.op("MakeVector")), ("AOrigin", g.op("MakeVector")),
                        ("ALife", 0.0), ("AFlying", False), ("ARemote", False)):
        g.run(A + "Array_Add", TargetArray=g.get(name), NewItem=value)

    # PlaceArrow(Index): its nock at APos, its point along AVel (the web's lookAt: the arrow's +z, the actor's local +Y)
    g, p = pp.function(bp, "PlaceArrow", [("Index", pp.INT)])
    vel = g.item(g.get("AVel"), p["Index"])
    axis = g.op("Normal", A=vel, Tolerance=1e-8)
    up = g.op("SelectVector", A=v.vec(g, 1, 0, 0), B=v.vec(g, 0, 0, 1), bPickA=g.op("Greater_DoubleDouble", A=g.op("Abs", A=v.brk(g, axis)[2]), B=0.99))
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.item(g.get("Arrows"), p["Index"]), NewLocation=g.item(g.get("APos"), p["Index"]),
          NewRotation=g.op("MakeRotFromYZ", Y=axis, Z=up), bSweep=False, bTeleport=True)

    # FireArrow(From, Vel): Arrows.fire
    g, p = pp.function(bp, "FireArrow", [("From", pp.VEC), ("Vel", pp.VEC)])
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Arrows")), B=0))
    i = local_value(g, "Slot", pp.INT, g.op("Percent_IntInt", A=g.get("ArrowNext"), B=g.pure(A + "Array_Length", TargetArray=g.get("Arrows"))))
    g.set("ArrowNext", g.op("Add_IntInt", A=g.get("ArrowNext"), B=1))
    arrow = g.item(g.get("Arrows"), i)
    g.run("Actor:K2_DetachFromActor", target=arrow, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    for name, value in (("APos", p["From"]), ("AVel", p["Vel"]), ("AOrigin", p["From"]), ("ALife", g.get("ArrowFlight")), ("AFlying", True),
                        ("ARemote", False)):
        g.run(A + "Array_Set", TargetArray=g.get(name), Index=i, Item=value, bSizeToFit=False)
    g.run(base + "PlaceArrow", Index=i)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Arrows"), i), bNewHidden=False)

    # ArrowStep(Index, Dt): Arrows.update for one arrow
    g, p = pp.function(bp, "ArrowStep", [("Index", pp.INT), ("Dt", pp.REAL)])
    i, dt = p["Index"], p["Dt"]
    g.branch(g.op("Greater_DoubleDouble", A=g.item(g.get("ALife"), i), B=0))
    life = local_value(g, "Life", pp.REAL, v.f(g, "Subtract", A=g.item(g.get("ALife"), i), B=dt))
    g.run(A + "Array_Set", TargetArray=g.get("ALife"), Index=i, Item=life, bSizeToFit=False)
    alive = g.branch(g.op("Greater_DoubleDouble", A=life, B=0))
    g.branch(g.item(g.get("AFlying"), i))
    old = local_value(g, "Old", pp.VEC, g.item(g.get("APos"), i))
    # stepArrow: gravity first, then the step
    vel = local_value(g, "Vel", pp.VEC, v.sub(g, g.item(g.get("AVel"), i), v.vec(g, 0, 0, v.f(g, "Multiply", A=g.get("BowGravity"), B=dt))))
    g.run(A + "Array_Set", TargetArray=g.get("AVel"), Index=i, Item=vel, bSizeToFit=False)
    new = local_value(g, "New", pp.VEC, v.add(g, old, v.mul(g, vel, dt)))
    ahead = local_value(g, "Ahead", pp.VEC, v.mul(g, g.op("Normal", A=vel, Tolerance=1e-8), g.get("ArrowLen")))
    node = g.node_of(K + "LineTraceSingle", Start=v.add(g, old, ahead), End=v.add(g, new, ahead), TraceChannel="TraceTypeQuery1",
                     bTraceComplex=False, ActorsToIgnore=_ignore(g), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    free = g.branch(pp.out(node, "ReturnValue"))
    # in it: the point BOW.depth deep, the arrow stays BOW.stick s
    at = local_value(g, "At", pp.VEC, pp.out(hit, "ImpactPoint"))
    met = local_value(g, "Met", obj, pp.out(hit, "HitActor"))
    g.run(A + "Array_Set", TargetArray=g.get("APos"), Index=i,
          Item=v.add(g, at, v.mul(g, g.op("Normal", A=vel, Tolerance=1e-8), v.f(g, "Subtract", A=g.get("ArrowDepth"), B=g.get("ArrowLen")))), bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("AFlying"), Index=i, Item=False, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("ALife"), Index=i, Item=g.get("ArrowStick"), bSizeToFit=False)
    g.run(base + "PlaceArrow", Index=i)
    g.set("ArrowsStuck", g.op("Add_IntInt", A=g.get("ArrowsStuck"), B=1))
    g.set("LastArrowHit", at)
    _play(g, "SplatSound", at, 1.0)
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("TargetParts"), ItemToFind=met))
    g.branch(g.op("Not_PreBool", A=g.item(g.get("ARemote"), i)))  # (#3079: another player's arrow does not score here)
    g.run("Actor:K2_AttachToActor", target=g.item(g.get("Arrows"), i), ParentActor=g.get("TargetRoot"), SocketName="None",
          LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.set("ArrowTargetHits", g.op("Add_IntInt", A=g.get("ArrowTargetHits"), B=1))
    g.run(base + "HitTarget", P=at, From=g.item(g.get("AOrigin"), i))
    f = g.fork(free, g.y + 500)  # (nothing met: on along the arc)
    f.run(A + "Array_Set", TargetArray=f.get("APos"), Index=i, Item=new, bSizeToFit=False)
    f.run(base + "PlaceArrow", Index=i)
    dead = g.fork(alive, g.y + 900)  # (its time is up: gone)
    dead.run(A + "Array_Set", TargetArray=dead.get("AFlying"), Index=i, Item=False, bSizeToFit=False)
    dead.run("Actor:K2_DetachFromActor", target=dead.item(dead.get("Arrows"), i), LocationRule="KeepWorld", RotationRule="KeepWorld",
             ScaleRule="KeepWorld")
    dead.run("Actor:SetActorHiddenInGame", target=dead.item(dead.get("Arrows"), i), bNewHidden=True)

    # BowLoose(K): Bow.loose
    g, p = pp.function(bp, "BowLoose", [("K", pp.REAL)])
    g.set("BowReleasedAt", g.pure("GameplayStatics:GetTimeSeconds"))  # (#2356: Bow.use's guard)
    g.set("Drawing", False)
    g.set("LastLoose", p["K"])
    enough = g.branch(g.op("GreaterEqual_DoubleDouble", A=p["K"], B=g.get("BowMinDraw")))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    d = local_value(g, "BowDir", pp.VEC, g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", camera)))
    o = local_value(g, "BowFrom", pp.VEC, v.sub(g, v.add(g, g.pure("PlayerCameraManager:GetCameraLocation", camera), v.mul(g, d, g.get("LooseAhead"))),
                                              v.vec(g, 0, 0, g.get("LooseDown"))))
    speed = local_value(g, "ArrowV", pp.REAL, v.f(g, "Add", A=g.get("BowSpeed0"), B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=g.get("BowSpeed1"), B=g.get("BowSpeed0")),
                                                                                     B=g.op("FMin", A=1.0, B=p["K"]))))
    g.run(base + "FireArrow", From=o, Vel=v.mul(g, d, speed))
    g.set("BowShots", g.op("Add_IntInt", A=g.get("BowShots"), B=1))
    g.set("LastArrowSpeed", speed)
    g.set("LastArrowOrigin", o)
    _play(g, "ThwipSound", o, 1.0)
    g.run(base + "ShareShot", W="bow", From=o, Dir=d, Speed=v.f(g, "Divide", A=speed, B=100.0))  # #3079: main.js bow.onShot
    dud = g.fork(enough, g.y + 300)
    dud.set("BowDud", dud.op("Add_IntInt", A=dud.get("BowDud"), B=1))

    # BowTrigger(Held) -> Used: Bow.trigger(true) (a click / the pad's RT with the bow in the hand)
    g, p = pp.function(bp, "BowTrigger", [("Held", obj)], [("Used", pp.BOOL)])
    mine = g.branch(g.op("BooleanAND", A=g.pure(K + "IsValid", Object=p["Held"]), B=g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("BowActor"))))
    started = g.branch(g.op("Not_PreBool", A=g.get("Drawing")))
    g.set("Drawing", True)
    g.set("Draw", 0.0)
    g.set("BowDraws", g.op("Add_IntInt", A=g.get("BowDraws"), B=1))
    g.ret(Used=True)
    g.fork(started, g.y + 300).ret(Used=True)
    g.fork(mine, g.y + 500).ret(Used=False)

    # BowUse(): Bow.use (#2356: a right click / the pad's LT with the bow in the hand): one arrow at BOW.tap, not while drawing
    # and not within BOW tapGuard s of the last loose
    g, _ = pp.function(bp, "BowUse")
    g.branch(g.op("Not_PreBool", A=g.get("Drawing")))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=v.f(g, "Subtract", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("BowReleasedAt")),
                  B=g.get("BowTapGuard")))
    g.set("BowTaps", g.op("Add_IntInt", A=g.get("BowTaps"), B=1))
    g.run(base + "BowLoose", K=g.get("BowTap"))

    # BowString(K, Away): Bow.setString: the string's two halves from the tips to the nock, the nocked arrow on it while drawing
    g, p = pp.function(bp, "BowString", [("K", pp.REAL), ("Away", pp.BOOL)])
    g.branch(g.pure(K + "IsValid", Object=g.get("BowActor")))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("StringActors")), B=2))
    t = local_value(g, "BowXf", pp.BP.get_struct_type(u.Transform.static_struct()), g.pure("Actor:GetTransform", target=g.get("BowActor")))
    back = v.f(g, "Add", A=TIPS[1], B=v.f(g, "Multiply", A=p["K"], B=g.get("BowPull")))
    nock = local_value(g, "Nock", pp.VEC, g.op("TransformLocation", T=t, Location=v.vec(g, 0, back, 0)))
    hidden = p["Away"]  # (in a pocket: the hand hides the bow; an Actor Blueprint cannot read another actor's bHidden)
    for j, sign in enumerate((1, -1)):
        tip = g.op("TransformLocation", T=t, Location=v.vec(g, 0, TIPS[1], sign * TIPS[0]))
        span = v.sub(g, nock, tip)
        half = g.item(g.get("StringActors"), j)
        g.run("Actor:K2_SetActorLocationAndRotation", target=half, NewLocation=v.mul(g, v.add(g, tip, nock), 0.5),
              NewRotation=g.op("MakeRotFromZ", Z=g.op("Normal", A=span, Tolerance=1e-8)), bSweep=False, bTeleport=True)
        g.run("Actor:SetActorScale3D", target=half, NewScale3D=v.vec(g, STRING_CM / 100, STRING_CM / 100, v.f(g, "Divide", A=g.op("VSize", A=span), B=100.0)))
        g.run("Actor:SetActorHiddenInGame", target=half, bNewHidden=hidden)
    g.branch(g.pure(K + "IsValid", Object=g.get("NockActor")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("NockActor"), bNewHidden=g.op("Not_PreBool", A=g.get("Drawing")))
    # the nocked arrow points forward from the string (rotation.y = pi: the web's -z, the actor's local -Y), beside it
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("NockActor"), NewLocation=g.op("TransformLocation", T=t, Location=v.vec(g, NOCK_X, back, 0)),
          NewRotation=g.op("MakeRotFromYZ", Y=v.mul(g, g.op("TransformDirection", T=t, Direction=v.vec(g, 0, 1, 0)), -1),
                           Z=g.op("TransformDirection", T=t, Direction=v.vec(g, 0, 0, 1))), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", target=g.get("NockActor"), NewScale3D=g.pure("Actor:GetActorScale3D", target=g.get("BowActor")))

    # BowFrame(Dt): find the bow, its scale in the hand, the draw (Bow.tick) and the loose on letting go, the string, the arrows
    g, p = pp.function(bp, "BowFrame", [("Dt", pp.REAL)])
    have = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("BowActor"))))
    g.run(base + "FindBow")
    rejoin = g.named("Utilities|FlowControl|Sequence")
    g.step(rejoin, exec_out="then_0")
    pp.link(have, pp.inp(rejoin, "execute"))
    held = _hand_held(g)
    is_bow = local_value(g, "IsBow", pp.BOOL, g.op("BooleanAND", A=g.pure(K + "IsValid", Object=held), B=g.op("EqualEqual_ObjectObject", A=held, B=g.get("BowActor"))))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    s = g.fork(pp.out(seq, "then_0"), g.y + 300)  # (Bow.onTake / onPut: BOW.heldScale in the hand, its own size elsewhere)
    s.branch(s.pure(K + "IsValid", Object=s.get("BowActor")))
    k = s.op("SelectFloat", A=s.get("BowHeldScale"), B=1.0, bPickA=is_bow)
    s.run("Actor:SetActorScale3D", target=s.get("BowActor"), NewScale3D=v.vec(s, k, k, k))
    # the draw: put away or put down, it relaxes; held, it comes back over BOW.drawTime; let go, it looses
    seq2 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq2, exec_out="then_1")
    d = g.fork(pp.out(seq2, "then_0"), g.y + 600)
    d.branch(d.get("Drawing"))
    gone = d.branch(is_bow)
    d.set("Draw", d.op("FMin", A=1.0, B=v.f(d, "Add", A=d.get("Draw"), B=v.f(d, "Divide", A=p["Dt"], B=d.get("BowDrawTime")))))
    pc = d.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    d.branch(d.pure(K + "IsValid", Object=pc))
    down = d.op("BooleanOR", A=pad_input.key(d, pc, "LeftMouseButton", "IsInputKeyDown"), B=d.get("HoldOverride"))
    d.branch(d.op("Not_PreBool", A=down))
    d.run(base + "BowLoose", K=d.get("Draw"))
    r = d.fork(gone, d.y + 300)
    r.set("Drawing", False)
    r.set("Draw", 0.0)
    # #2356: a right click (the pad's LT) with the bow in the hand, not paused or in a menu: Bow.use (main.js click(2))
    seq3 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq3, exec_out="then_1")
    t = g.fork(pp.out(seq3, "then_0"), g.y + 1200)
    t.branch(is_bow)
    pc = t.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    t.branch(t.pure(K + "IsValid", Object=pc))
    t.branch(t.op("BooleanAND", A=t.op("Not_PreBool", A=t.pure("GameplayStatics:IsGamePaused")),
                  B=t.op("Not_PreBool", A=t.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
    t.branch(pad_input.key(t, pc, "RightMouseButton"))
    t.run(base + "BowUse")
    # #2356: Bow.setString's model.position.z: drawn, the bow on the camera comes BowToEye cm towards the eye x the draw, from
    # where the hand put it (DrawBase, kept while the draw lasts), and back there when the draw ends
    seq4 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq4, exec_out="then_1")
    e = g.fork(pp.out(seq4, "then_0"), g.y + 1600)
    other = e.branch(is_bow)
    e.branch(e.pure(K + "IsValid", Object=e.pure("Actor:GetAttachParentActor", target=e.get("BowActor"))))
    root = e.pure("Actor:K2_GetRootComponent", target=e.get("BowActor"))
    fresh = e.branch(e.op("Not_PreBool", A=e.get("DrawPushed")))
    e.branch(e.get("Drawing"))
    e.set("DrawBase", e.get("RelativeLocation", "/Script/Engine.SceneComponent", root))
    e.set("DrawPushed", True)
    join = e.named("Utilities|FlowControl|Sequence")
    e.step(join, exec_out="then_0")
    pp.link(fresh, pp.inp(join, "execute"))
    k = e.op("SelectFloat", A=e.get("Draw"), B=0.0, bPickA=e.get("Drawing"))
    e.run("SceneComponent:K2_SetRelativeLocation", root, NewLocation=v.sub(e, e.get("DrawBase"), v.vec(e, v.f(e, "Multiply", A=k, B=e.get("BowToEye")), 0, 0)),
          bSweep=False, bTeleport=True)
    e.branch(e.op("Not_PreBool", A=e.get("Drawing")))
    e.set("DrawPushed", False)
    o = e.fork(other, e.y + 300)  # (put down or away: the hand places it anew when it is taken again)
    o.set("DrawPushed", False)
    # in a pocket: one of the hand's carried things but not the one in the hand (hand_inventory.py HideHeld hides it)
    hand_path = "/Game/Lunden/Player/BPC_LundenHand"
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0),
                                       ComponentClass=pp.class_path(hand_path)), hand_path)
    carried = g.pure(A + "Array_Contains", TargetArray=g.get("SlotActors", pp.class_path(hand_path), hand), ItemToFind=g.get("BowActor"))
    g.run(base + "BowString", K=g.op("SelectFloat", A=g.get("Draw"), B=0.0, bPickA=g.get("Drawing")),
          Away=g.op("BooleanAND", A=carried, B=g.op("Not_PreBool", A=is_bow)))
    _, i, _ = g.loop(g.get("Arrows"))
    g.run(base + "ArrowStep", Index=i, Dt=p["Dt"])


def install(actors, mesh_actor, arrow_mesh, count, tag):
    """The arrows' pool (`count` actors of the spare arrow's mesh, hidden until loosed), the nocked arrow (the last) and the
    string's two halves."""
    arrows = []
    for i in range(count + 1):
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -5000))
        a.set_actor_label(f"Bow arrow {i}" if i < count else "Bow nocked arrow")
        a.tags = [u.Name(tag)]
        c = a.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(arrow_mesh)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("cast_shadow", True)
        a.set_actor_hidden_in_game(True)
        arrows.append(a)
    strings = []
    for j in range(2):
        s = mesh_actor(actors, "cylinder", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [STRING_CM, STRING_CM, 100], 0xe8e2d0, f"Bow string {j}", [tag])
        s.static_mesh_component.set_editor_property("cast_shadow", False)
        s.set_actor_hidden_in_game(True)
        strings.append(s)
    return arrows[:count], strings, arrows[count]
