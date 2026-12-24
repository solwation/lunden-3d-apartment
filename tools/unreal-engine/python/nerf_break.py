"""#3240: a Nerf dart, the AK-47's shot and a wand's magic shoot a coffee cup to pieces in BP_LundenNerf (src/breaking.js
Breaker; build_nerf.py).

On the web Marks.hit asks the Breaker for the standing breakables a weapon's segment passes before any other surface
(meshesNear, `can`: a dart breaks only the `light` kinds) and calls `smash`; the dart flies on through the pieces at 0.3 of
its speed (toys.js Darts.update: `h.broke`). Of the dart-breakable kinds only the coffee cups exist as things in Unreal
(BP_LundenCoffee's Cups; the wine glasses are still display only), so:
  CupOnPath(Old, New) -> Index   the first standing cup (with its collision, not in the hand) whose sphere of CUP_RADIUS cm round its
                                 middle the segment passes before the first Visibility hit, or -1.
  BreakCup(Index, Point, Eye)    Breaker.smash for a cup: it goes (hidden, no collision, its box and liquid too; a cup
                                 does not come back, cups.js shatter), BREAK.kinds.cup.shards china shards fly out from
                                 its middle away from the shooter, what it held splashes on the surface under it (a
                                 'splash' mark of BREAK.kinds.cup.splash m in the coffee's colour), sfx.shatter(pos, false)
                                 plays, an indoor cat within BREAK.catNear m meows (its own meow checks whether it is about) (cat.js meowNow: NextMeow 0), and
                                 main.js onBreak counts `shattered` and the range points (Breaker.points with the dart's
                                 1.5) and says "💥 Koppen krossad · N,N m".
  ShardStep(Dt)                  Shards.update: falling at g, spinning, one bounce (below -0.8 m/s: up at 0.25, sideways
                                 at 0.35, spin at 0.3), then lying flat; gone after BREAK.lie s, shrinking over BREAK.fade s.
Opening the cabinet brings a broken cup back to its shelf (build_coffee.py RefillBroken, cups.js refill of a
`spare`).
  ShotCup()                      the AK-47 (build_rifle.py CupShot) and a wand's magic (wand_magic.py Magic), rifle.js / toys.js
                                 marks.hit(…, weapon): a standing cup on ShotFrom → ShotTo breaks as above, scored with
                                 BREAK.weapons.rifle / wand (1, not the dart's 1.5); ShotBroke says so, and the shot or the magic
                                 goes no further (no bullet hole, no stars). Declared early (declare), so Magic can call it.
Not ported: the other kinds (wine glasses, #3146), F's reset.
BREAK and DRINKS.coffee are copied from src/config.js (nerf-params.json does not carry them).
"""
import math

import unreal as u

import basket_flight as v
import player_parts as pp
import say_hud
from build_network_peers import local_value
from lift_audio import Mix

A, K = "KismetArrayLibrary:", "KismetSystemLibrary:"
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"
CATS = "/Game/Lunden/Cats/BP_LundenIndoorCat"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
# src/config.js BREAK (copied): back, lie, fade, catNear; kinds.cup; range; weapons.dart
LIE, FADE, CAT_NEAR = 8.0, 1.2, 4.0
CUP = {"name": "koppen", "shards": 10, "color": 0xf3f1ec, "size": 0.026, "splash": 0.16}
RANGE = {"from": 2.0, "k": 0.8, "pow": 1.5, "cap": 60}
DART = 1.5
SABER_BONUS = 1  # BREAK.saberBonus: the lightsaber's points for any break (#3246)
COFFEE_COLOR = 0x1b0f08  # src/config.js COFFEE.color (DRINKS.coffee.color)
CUP_RADIUS = 5.0  # cm round a cup's middle a dart meets it (the web tests the cup's meshes; *guess* for its ~8 cm body)
CUP_MID = 4.5  # cm over the cup actor's origin (its base) to its middle (*guess*)
SHARDS = 30  # the pool: three cups' worth (the web's BREAK.max 120 serves every kind and weapon)


def shatter():
    """sfx.shatter(pos, false), china: high-passed noise (1200 Hz) 0.09 s at 0.7, low-passed (700 Hz) 0.05 s at 0.35, then 14
    band-passed ticks (2200 + rand 3000 Hz, Q 4) 0.03 s at 0.3 spread over the first half second; out(pos, 1)."""
    import random
    rnd = random.Random(3240)
    m = Mix(0.6, 3240)
    m.noise(0, 0.09, "highpass", 1200, 1.0, 0.7, attack=0.001)
    m.noise(0, 0.05, "lowpass", 700, 1.0, 0.35, attack=0.001)
    for i in range(14):
        k = 0.02 + rnd.random() * 0.45 * (i / 14 + 0.3)
        m.noise(k, 0.03, "bandpass", 2200 + rnd.random() * 3000, 4.0, 0.3)
    return m.out


def variables(obj, snd, colour):
    return {"ShardActors": pp.array(obj), "ShardPos": pp.array(pp.VEC), "ShardVel": pp.array(pp.VEC), "ShardSpin": pp.array(pp.VEC),
            "ShardSize": pp.array(pp.REAL), "ShardGround": pp.array(pp.REAL), "ShardBounced": pp.array(pp.BOOL),
            "ShardDown": pp.array(pp.BOOL), "ShardAge": pp.array(pp.REAL), "ShardNext": pp.INT, "ShatterSound": snd,
            "CupFound": pp.INT, "Shattered": pp.INT, "LastBreakPoints": pp.INT, "SpillColor": colour,
            "ShotFrom": pp.VEC, "ShotTo": pp.VEC, "ShotBroke": pp.BOOL, "FlatBreak": pp.BOOL}


def declare(bp):
    """ShotCup, empty: graphs() fills it, after the functions it calls exist."""
    pp.function(bp, "ShotCup")


def graphs(bp, base, decal_ref, aget, aset, play):
    coffee_cls = u.load_class(None, pp.class_path(COFFEE))
    if not coffee_cls:
        raise RuntimeError("Build the coffee (build_coffee.py) first: the darts break its cups")
    C = pp.class_path(COFFEE)

    # CupOnPath(Old, New) -> Index
    g, p = pp.function(bp, "CupOnPath", [("Old", pp.VEC), ("New", pp.VEC)], [("Index", pp.INT)])
    g.set("CupFound", -1)
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(COFFEE))
    none = g.branch(g.pure(K + "IsValid", Object=found))
    cof = g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee_cls)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND)), HAND)
    held = local_value(g, "HeldNow", pp.BP.get_object_reference_type(u.Actor.static_class()),
                       g.get("HeldActor", pp.class_path(HAND), hand))
    # (the trace passes the player, what the hand holds and what hangs on it: the lightsaber's hilt and blade, #3246)
    skip = local_value(g, "Skip", pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())), g.get("Ignore"))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=pawn)  # (and the player's own arm along the blade's line)
    for name in ("Cups", "CupBoxes"):  # (the cups themselves are tested below: their grab boxes are larger than CUP_RADIUS)
        g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.get(name, C, cof))
    none_held = g.branch(g.pure(K + "IsValid", Object=held))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=held)
    g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.pure("Actor:GetAttachedActors", target=held, result="OutActors"))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(none_held, pp.inp(join, "execute"))
    node = g.node_of(K + "LineTraceSingle", Start=p["Old"], End=p["New"], TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=skip, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    seg = local_value(g, "Seg", pp.VEC, v.sub(g, p["New"], p["Old"]))
    span = local_value(g, "Span", pp.REAL, g.op("FMax", A=g.op("VSize", A=seg), B=1e-3))
    limit = local_value(g, "Limit", pp.REAL, g.op("SelectFloat", A=g.op("VSize", A=v.sub(g, pp.out(hit, "ImpactPoint"), p["Old"])),
                                                 B=span, bPickA=pp.out(node, "ReturnValue")))
    cup, i, done = g.loop(g.get("Cups", C, cof))
    g.branch(g.op("Less_IntInt", A=g.get("CupFound"), B=0))
    g.branch(g.pure(K + "IsValid", Object=cup))
    g.branch(g.pure("Actor:GetActorEnableCollision", target=cup))  # (a broken cup has none)
    g.branch(g.op("Not_PreBool", A=g.op("EqualEqual_ObjectObject", A=cup, B=held)))
    mid = v.add(g, g.pure("Actor:K2_GetActorLocation", target=cup), v.vec(g, 0, 0, CUP_MID))
    along = local_value(g, "Along", pp.REAL, g.op("FClamp", Value=v.f(g, "Divide", A=v.dot(g, v.sub(g, mid, p["Old"]), seg), B=span),
                                                  Min=0, Max=span))
    near = v.add(g, p["Old"], v.mul(g, seg, v.f(g, "Divide", A=along, B=span)))
    g.branch(g.op("Less_DoubleDouble", A=g.op("VSize", A=v.sub(g, near, mid)), B=CUP_RADIUS))
    g.branch(g.op("LessEqual_DoubleDouble", A=along, B=v.f(g, "Add", A=limit, B=CUP_RADIUS)))
    g.set("CupFound", i)
    g.fork(done, g.y + 300).ret(Index=g.get("CupFound"))
    g.fork(none, g.y + 600).ret(Index=-1)

    # BreakCup(Index, Point, Eye, Dart, Saber): Dart lends its colour slot to the spill; Saber: the lightsaber's blade
    # (saber_burn.py BurnCheck, #3246): the shards fly out slower (Breaker.smash's 0.4) and the points are BREAK.saberBonus
    g, p = pp.function(bp, "BreakCup", [("Index", pp.INT), ("Point", pp.VEC), ("Eye", pp.VEC), ("Dart", pp.INT), ("Saber", pp.BOOL)])
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(COFFEE))
    g.branch(g.pure(K + "IsValid", Object=found))
    cof = g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee_cls)
    cup = local_value(g, "Cup", pp.BP.get_object_reference_type(u.Actor.static_class()), g.item(g.get("Cups", C, cof), p["Index"]))
    mid = local_value(g, "Mid", pp.VEC, v.add(g, g.pure("Actor:K2_GetActorLocation", target=cup), v.vec(g, 0, 0, CUP_MID)))
    full = local_value(g, "Full", pp.BOOL, g.op("Greater_DoubleDouble", A=g.item(g.get("CupAmounts", C, cof), p["Index"]), B=0.01))
    for name in ("Cups", "CupBoxes", "CupLiquids"):  # (gone: hidden, no collision; cups.js shatter; the box is hidden as built)
        thing = g.item(g.get(name, C, cof), p["Index"])
        skip = g.branch(g.pure(K + "IsValid", Object=thing))
        if name != "CupBoxes":
            g.run("Actor:SetActorHiddenInGame", target=thing, bNewHidden=True)
        # (and what is attached to it: the cup's own mesh hangs under its actor)
        g.run("SceneComponent:SetHiddenInGame", target=g.pure("Actor:K2_GetRootComponent", target=thing), NewHidden=True,
              bPropagateToChildren=True)
        g.run("Actor:SetActorEnableCollision", target=thing, bNewActorEnableCollision=False)
        join = g.named("Utilities|FlowControl|Sequence")
        g.step(join, exec_out="then_0")
        pp.link(skip, pp.inp(join, "execute"))
    g.set("Shattered", g.op("Add_IntInt", A=g.get("Shattered"), B=1))
    # the ground under it (Breaker.groundAt): the first Visibility hit below, else 1 m down
    down = g.node_of(K + "LineTraceSingle", Start=mid, End=v.sub(g, mid, v.vec(g, 0, 0, 100)), TraceChannel="TraceTypeQuery1",
                     bTraceComplex=False, ActorsToIgnore=g.get("Ignore"), bIgnoreSelf=True)
    under = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(down, "OutHit"))
    _, _, mz = v.brk(g, mid)
    ground = local_value(g, "CupGround", pp.REAL, g.op("SelectFloat", A=v.brk(g, pp.out(under, "ImpactPoint"))[2],
                                                    B=v.f(g, "Subtract", A=mz, B=CUP_MID), bPickA=pp.out(down, "ReturnValue")))
    # the shards: away from the shooter, up and out (cm/s)
    away0 = v.sub(g, mid, p["Eye"])  # (mid: the hit point is on the cup)
    ax, ay, _ = v.brk(g, away0)
    away = local_value(g, "Away", pp.VEC, v.mul(g, g.op("Normal", A=v.vec(g, ax, ay, 0), Tolerance=1e-6),
                                                     g.op("SelectFloat", A=40.0, B=110.0, bPickA=p["Saber"])))
    _, done = g.count(1, CUP["shards"])
    slot = local_value(g, "Slot", pp.INT, g.op("Percent_IntInt", A=g.get("ShardNext"), B=g.pure(A + "Array_Length", TargetArray=g.get("ShardActors"))))
    g.set("ShardNext", g.op("Add_IntInt", A=g.get("ShardNext"), B=1))
    rnd = lambda: g.op("RandomFloat")  # noqa: E731
    a = local_value(g, "Ang", pp.REAL, v.f(g, "Multiply", A=rnd(), B=2 * math.pi))
    r = local_value(g, "Out", pp.REAL, v.f(g, "Add", A=40.0, B=v.f(g, "Multiply", A=rnd(), B=110.0)))
    vel = v.add(g, v.vec(g, v.f(g, "Multiply", A=g.op("Cos", A=a), B=r), v.f(g, "Multiply", A=g.op("Sin", A=a), B=r),
                         v.f(g, "Add", A=80.0, B=v.f(g, "Multiply", A=rnd(), B=180.0))), away)
    mx, my, _ = v.brk(g, mid)
    at = v.vec(g, v.f(g, "Add", A=mx, B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=4.0)),
               v.f(g, "Add", A=my, B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=4.0)),
               v.f(g, "Add", A=v.f(g, "Subtract", A=mz, B=CUP_MID), B=v.f(g, "Multiply", A=rnd(), B=2 * CUP_MID)))
    size = v.f(g, "Multiply", A=CUP["size"] * 100, B=v.f(g, "Add", A=0.5, B=rnd()))
    for name, value in (("ShardPos", at), ("ShardVel", vel), ("ShardSize", size), ("ShardGround", ground), ("ShardBounced", False),
                        ("ShardDown", False), ("ShardAge", 0.0),
                        ("ShardSpin", v.vec(g, *[v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=30 * 180 / math.pi) for _ in range(3)]))):
        aset(g, name, slot, value)
    shard = aget(g, "ShardActors", slot)
    g.run("Actor:K2_SetActorRotation", target=shard, NewRotation=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=rnd(), B=360),
                                                                        Pitch=v.f(g, "Multiply", A=rnd(), B=360), Yaw=v.f(g, "Multiply", A=rnd(), B=360)),
          bTeleportPhysics=True)
    g = g.fork(done, g.y + 400)
    # what it held: a splash on the surface under it, in the coffee's colour (the dart's colour slot borrowed for it)
    poured = g.branch(full)
    g.branch(pp.out(down, "ReturnValue"))
    was = local_value(g, "DartColour", pp.BP.get_struct_type(u.LinearColor.static_struct()), aget(g, "DColor", p["Dart"]))
    aset(g, "DColor", p["Dart"], g.get("SpillColor"))
    g.run(base + "Splash", Point=pp.out(under, "ImpactPoint"), Normal=pp.out(under, "ImpactNormal"), Index=p["Dart"], Size=CUP["splash"] * 100,
          On=None)
    aset(g, "DColor", p["Dart"], was)
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(poured, pp.inp(join, "execute"))
    play(g, "ShatterSound", mid)
    # a cat near meows (cat.js meowNow)
    cats = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=pp.class_path(CATS), result="OutActors")
    cat, _, after = g.loop(cats)
    g.branch(g.op("Less_DoubleDouble", A=g.op("VSize", A=v.sub(g, g.pure("Actor:K2_GetActorLocation", target=cat), mid)), B=CAT_NEAR * 100))
    cat_cls = u.load_class(None, pp.class_path(CATS))
    typed = g.cast(cat, ["CastToActor"], u.Actor.static_class(), cat_cls)
    g.set("NextMeow", 0.0, pp.class_path(CATS), typed)
    g = g.fork(after, g.y + 500)
    # main.js onBreak: `shattered`, the range points (Breaker.points), the line
    # (the web measures to where the ray meets the cup's mesh: here its sphere round the middle)
    metres = local_value(g, "Metres", pp.REAL, v.f(g, "Divide", A=v.f(g, "Subtract", A=g.op("VSize", A=v.sub(g, p["Eye"], mid)),
                                                                      B=CUP_RADIUS), B=100.0))
    pts = local_value(g, "Pts", pp.INT, g.op("SelectInt", A=SABER_BONUS, B=g.op("Min", A=RANGE["cap"], B=g.op("FFloor", A=v.f(g, "Multiply",
        A=g.op("SelectFloat", A=RANGE["k"], B=RANGE["k"] * DART, bPickA=g.get("FlatBreak")), B=g.op(
        "MultiplyMultiply_FloatFloat", Base=g.op("FMax", A=0.0, B=v.f(g, "Subtract", A=metres, B=RANGE["from"])), Exp=RANGE["pow"])))), bPickA=p["Saber"]))
    g.set("LastBreakPoints", pts)
    g.run(base + "CountStat", Key="shattered", Amount=1)
    nopts = g.branch(g.op("Greater_IntInt", A=pts, B=0))
    g.run(base + "CountStat", Key="shatterRange", Amount=pts)
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(nopts, pp.inp(join, "execute"))
    text = g.pure("KismetStringLibrary:Concat_StrStr", A="💥 " + CUP["name"].capitalize() + " krossad · ", B=g.pure(
        "KismetStringLibrary:Replace", SourceString=g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure(
            "KismetTextLibrary:Conv_DoubleToText", Value=metres, RoundingMode="HalfToEven", MinimumIntegralDigits=1,
            MaximumIntegralDigits=324, MinimumFractionalDigits=1, MaximumFractionalDigits=1)), From=".", To=",", SearchCase="IgnoreCase"))
    say_hud.notice(g, g.pure("KismetStringLibrary:Concat_StrStr", A=text, B=" m"))

    # ShotCup(): the AK-47's shot and a wand's magic (ShotFrom → ShotTo; BREAK.weapons 1; the colour slot is dart 0's)
    pp.BP.compile_blueprint(bp)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "ShotCup")
    g = pp.Graph(editor, editor.find_graph_entry_pin(), bp)
    g.set("ShotBroke", False)
    found = local_value(g, "Found", pp.INT, pp.out(g.node_of(base + "CupOnPath", Old=g.get("ShotFrom"), New=g.get("ShotTo")), "Index"))
    g.branch(g.op("GreaterEqual_IntInt", A=found, B=0))
    g.set("ShotBroke", True)
    g.set("FlatBreak", True)
    g.run(base + "BreakCup", Index=found, Point=g.get("ShotFrom"), Eye=g.get("ShotFrom"), Dart=0, Saber=False)
    g.set("FlatBreak", False)

    # ShardStep(Dt): Shards.update (cm, z up)
    g, p = pp.function(bp, "ShardStep", [("Dt", pp.REAL)])
    shard, i, _ = g.loop(g.get("ShardActors"))
    age = local_value(g, "Age", pp.REAL, v.f(g, "Add", A=aget(g, "ShardAge", i), B=p["Dt"]))
    aset(g, "ShardAge", i, age)
    left = local_value(g, "Left", pp.REAL, v.f(g, "Subtract", A=LIE + FADE, B=age))
    gone = g.branch(g.op("Greater_DoubleDouble", A=left, B=0))
    lying = g.branch(g.op("Not_PreBool", A=aget(g, "ShardDown", i)))
    vel = local_value(g, "Vel", pp.VEC, v.sub(g, aget(g, "ShardVel", i), v.vec(g, 0, 0, v.f(g, "Multiply", A=980.0, B=p["Dt"]))))
    pos = local_value(g, "Pos", pp.VEC, v.add(g, aget(g, "ShardPos", i), v.mul(g, vel, p["Dt"])))
    aset(g, "ShardVel", i, vel)
    aset(g, "ShardPos", i, pos)
    g.run("Actor:K2_AddActorLocalRotation", target=shard, DeltaRotation=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=v.brk(g, aget(g, "ShardSpin", i))[0], B=p["Dt"]),
                                                                              Pitch=v.f(g, "Multiply", A=v.brk(g, aget(g, "ShardSpin", i))[1], B=p["Dt"]),
                                                                              Yaw=v.f(g, "Multiply", A=v.brk(g, aget(g, "ShardSpin", i))[2], B=p["Dt"])),
          bSweep=False, bTeleport=True)
    rest = local_value(g, "Rest", pp.REAL, v.f(g, "Add", A=aget(g, "ShardGround", i), B=v.f(g, "Multiply", A=aget(g, "ShardSize", i), B=0.22)))
    px, py, pz = v.brk(g, pos)
    above = g.branch(g.op("LessEqual_DoubleDouble", A=pz, B=rest))
    aset(g, "ShardPos", i, v.vec(g, px, py, rest))
    vx, vy, vz = v.brk(g, vel)
    settle = g.branch(g.op("BooleanAND", A=g.op("Not_PreBool", A=aget(g, "ShardBounced", i)), B=g.op("Less_DoubleDouble", A=vz, B=-80.0)))
    aset(g, "ShardBounced", i, True)
    aset(g, "ShardVel", i, v.vec(g, v.f(g, "Multiply", A=vx, B=0.35), v.f(g, "Multiply", A=vy, B=0.35), v.f(g, "Multiply", A=vz, B=-0.25)))
    aset(g, "ShardSpin", i, v.mul(g, aget(g, "ShardSpin", i), 0.3))
    j1 = g.named("Utilities|FlowControl|Sequence")
    g.step(j1, exec_out="then_0")
    s = g.fork(settle, g.y + 300)
    aset(s, "ShardDown", i, True)
    s.run("Actor:K2_SetActorRotation", target=shard, NewRotation=s.op("MakeRotator", Roll=0, Pitch=0, Yaw=v.f(s, "Multiply", A=s.op("RandomFloat"), B=360)),
          bTeleportPhysics=True)
    pp.link(s.exec, pp.inp(j1, "execute"))
    for pin in (above, lying):
        pp.link(pin, pp.inp(j1, "execute"))
    k = g.op("FMin", A=1.0, B=v.f(g, "Divide", A=left, B=FADE))
    sz = v.f(g, "Multiply", A=v.f(g, "Divide", A=aget(g, "ShardSize", i), B=100.0), B=k)  # (the cube is 100 cm)
    g.run("Actor:SetActorScale3D", target=shard, NewScale3D=v.vec(g, sz, v.f(g, "Multiply", A=sz, B=0.7), v.f(g, "Multiply", A=sz, B=0.22)))
    g.run("Actor:K2_SetActorLocation", target=shard, NewLocation=aget(g, "ShardPos", i), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", target=shard, bNewHidden=False)
    g.fork(gone, g.y + 300).run("Actor:SetActorHiddenInGame", target=shard, bNewHidden=True)


def install(actors, mesh_actor, tag):
    """The shards' pool: SHARDS small china-white boxes (the web's flattened tetrahedra), hidden, no collision or shadow."""
    shards = []
    for i in range(SHARDS):
        a = mesh_actor(actors, "box", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [CUP["size"] * 100] * 3, CUP["color"], f"Cup shard {i}", [tag])
        a.set_actor_hidden_in_game(True)
        a.static_mesh_component.set_editor_property("cast_shadow", False)
        shards.append(a)
    return shards
