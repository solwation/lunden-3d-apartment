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
                                 1.5) and says "Koppen krossad · N,N m" (the badge's emoji left out: the UI font has none).
  ShardStep(Dt)                  Shards.update: falling at g, spinning, one bounce (below -0.8 m/s: up at 0.25, sideways
                                 at 0.35, spin at 0.3), then lying flat; gone after BREAK.lie s, shrinking over BREAK.fade s.
Opening the cabinet brings a broken cup back to its shelf (build_coffee.py RefillBroken, cups.js refill of a
`spare`).
  ShotCup()                      the AK-47 (build_rifle.py CupShot) and a wand's magic (wand_magic.py Magic), rifle.js / toys.js
                                 marks.hit(…, weapon): a standing cup on ShotFrom → ShotTo breaks as above, scored with
                                 BREAK.weapons.rifle / wand (1, not the dart's 1.5); ShotBroke says so, and the shot or the magic
                                 goes no further (no bullet hole, no stars). Declared early (declare), so Magic can call it.
The living room's glasses (BREAK.kinds.glass, light: a dart breaks them; BP_LundenDrinks' Glasses from LivingStart, #2341):
  GlassOnPath(Old, New) -> Index the first standing glass (its box with collision, not in the hand) the segment passes
                                 within its grab box's half-width round the box's middle before the first Visibility hit, or -1.
  BreakGlass(Index, Point, Eye, Dart)
                                 as BreakCup with BREAK.kinds.glass: GLASS shards from the see-through glass pool, what it
                                 held splashes in its drink's colour, sfx.shatter(pos, true), "Glaset krossad · N,N m". The
                                 glass is put back home at once, hidden (the hand's save forgets where it stood).
  GlassStep()                    BREAK.back (GlassBack) s later the glass shows again at home (Breaker.update -> mend);
                                 BP_LundenDrinks.TickHome then empties and cleans it (Glass.goHome).
The AK-47, the lightsaber and the wands (#3240, `can`: any kind) break the glasses too, and the bottles and the jug:
  ThingOnPath(Old, New) -> Index as GlassOnPath for BREAK.kinds wine / champagne / whisky (BESTÅ's and the wine rack's bottles,
                                 BP_LundenDrinks' Bottles) and jug (BP_LundenCoffee's Jug), found by their carry tags
                                 (ThingTags, from measurements.json; ThingKinds: DRINK_COLORS' index, JUG for the jug).
  BreakWine / BreakChampagne / BreakWhisky / BreakJug(Index, Point, Eye, Dart, Saber)
                                 as BreakGlass with that kind's BREAK.kinds row: a bottle always spills its drink (they never
                                 run dry), the jug its coffee while BP_LundenCoffee.JugCoffee > 0.05 (Breaker.spill).
  ThingStep()                    BREAK.back s later it shows again at home (Holdable.mend); until then it is kept hidden (a
                                 brewing Moccamaster shows the jug's coffee level every frame).
  ShotCup() with ShotSaber       the lightsaber's blade (saber_burn.py BurnCheck) through the same path: slower shards and
                                 BREAK.saberBonus points.
A weapon's line meets the nearest: each OnPath stops at the first Visibility hit, which is another breakable's grab box.
The shared room: a broken thing is at its home at once (hidden here), so BPC_LundenSharedThings tells the room it is home,
as the web's shatter (`placed` false) makes ThingShare send 'home'; the web shares no shards or sound either.
  BreakBeer                      #3413: the lounge sofa's big beer (BREAK.kinds.beer), the same way: it spills its beer while
                                 there is any (Breaker.spill), and sitting down in the sofa again serves a new one at once
                                 (build_lounge_beer.py Serve).
Not ported: F's reset (no F in Unreal).
BREAK and DRINKS.coffee are copied from src/config.js (nerf-params.json does not carry them).
"""
import json
import math
from pathlib import Path

import unreal as u

import basket_flight as v
import player_parts as pp
import say_hud
from build_network_peers import local_value
from lift_audio import Mix

A, K = "KismetArrayLibrary:", "KismetSystemLibrary:"
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"
OBJ = pp.BP.get_object_reference_type(u.Actor.static_class())
CATS = "/Game/Lunden/Cats/BP_LundenIndoorCat"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
DRINKS = "/Game/Lunden/Kitchen/BP_LundenDrinks"
# BREAK.kinds.glass and BREAK.back; the glass shards wear the BESTÅ crystal glasses' own imported material (#3146)
GLASS = {"name": "glaset", "shards": 14, "color": 0xdfeef0, "size": 0.022, "splash": 0.16}
BACK = 45.0
GLASS_SHARDS = 28  # the glass pool: two glasses' worth
GLASS_MATERIAL = "/Game/Lunden/Generated/l1007/Materials/phys_f5fafb_r4_m0_a24_ds"
GRAB_MARGIN = 1.5  # cm: things.js pick size is the glass's box + 3 cm (half each side)
GLASS_MIN_RADIUS = 2.5  # cm (*guess*: a flute's thin bowl)
# the spill's colour per BP_LundenDrinks GlassDrink (0 milk, wine, champagne, whisky, beer) and tap water: src/config.js DRINKS
DRINK_COLORS = (0xf7f5ef, 0x5c0a1c, 0xeed98a, 0xb8651c, 0xd99a1e)
WATER_COLOR = 0xd8ecf6
# src/config.js BREAK (copied): back, lie, fade, catNear; kinds.cup; range; weapons.dart
LIE, FADE, CAT_NEAR = 8.0, 1.2, 4.0
CUP = {"name": "koppen", "shards": 10, "color": 0xf3f1ec, "size": 0.026, "splash": 0.16}
RANGE = {"from": 2.0, "k": 0.8, "pow": 1.5, "cap": 60}
DART = 1.5
SABER_BONUS = 1  # BREAK.saberBonus: the lightsaber's points for any break (#3246)
# BREAK.kinds of the bottles and the jug (copied), keyed by ThingKinds (DRINK_COLORS' index; JUG the jug)
JUG = 5
THINGS = {1: ("Wine", {"name": "vinflaskan", "shards": 18, "color": 0x1f4a2a, "size": 0.03, "splash": 0.3}),
          2: ("Champagne", {"name": "champagneflaskan", "shards": 18, "color": 0x2c4d22, "size": 0.03, "splash": 0.3}),
          3: ("Whisky", {"name": "whiskyflaskan", "shards": 18, "color": 0xd8e2e0, "size": 0.03, "splash": 0.28}),
          JUG: ("Jug", {"name": "kaffekannan", "shards": 16, "color": 0xdfe6e8, "size": 0.028, "splash": 0.26})}
BEER = 4  # #3413: DRINK_COLORS' beer
LOUNGE_BEER = Path(__file__).resolve().parents[1] / "lounge-beer-contract.json"
if LOUNGE_BEER.is_file():
    THINGS[BEER] = ("Beer", json.loads(LOUNGE_BEER.read_text(encoding="utf-8"))["break"])
BOTTLE_KINDS = {"wine": 1, "champagne": 2, "whisky": 3}
JUG_FULL = 0.05  # Breaker.spill: the jug spills coffee above this fill
COFFEE_COLOR = 0x1b0f08  # src/config.js COFFEE.color (DRINKS.coffee.color)
CUP_RADIUS = 5.0  # cm round a cup's middle a dart meets it (the web tests the cup's meshes; *guess* for its ~8 cm body)
CUP_MID = 4.5  # cm over the cup actor's origin (its base) to its middle (*guess*)
SHARDS = 30  # the pool: three cups' worth (the web's BREAK.max 120 serves every kind and weapon)


def shatter_glass():
    """sfx.shatter(pos, true), glass: high-passed noise (2500 Hz) 0.09 s at 0.7, low-passed (1200 Hz) 0.05 s at 0.35, then 14
    ticks spread over the first half second, each a sine falling from 2800 + rand 4500 Hz to 2600 + rand 4000 Hz for
    0.05 + rand 0.08 s at 0.05 + rand 0.06, and band-passed noise (4000 + rand 3000 Hz, Q 4) 0.03 s at 0.2; out(pos, 1)."""
    import random
    rnd = random.Random(32401)
    m = Mix(0.7, 32401)
    m.noise(0, 0.09, "highpass", 2500, 1.0, 0.7, attack=0.001)
    m.noise(0, 0.05, "lowpass", 1200, 1.0, 0.35, attack=0.001)
    for i in range(14):
        k = 0.02 + rnd.random() * 0.45 * (i / 14 + 0.3)
        m.tone(k, 0.05 + rnd.random() * 0.08, 2800 + rnd.random() * 4500, 2600 + rnd.random() * 4000, 0.05 + rnd.random() * 0.06)
        m.noise(k, 0.03, "bandpass", 4000 + rnd.random() * 3000, 4.0, 0.2)
    return m.out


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
            "ShotFrom": pp.VEC, "ShotTo": pp.VEC, "ShotBroke": pp.BOOL, "FlatBreak": pp.BOOL,
            # the glasses: the glass pool's first slot, the spills' colours, when each broken glass comes back (game s, -1 none)
            "CupSpill": colour, "DrinkSpills": pp.array(colour), "WaterSpill": colour, "GlassFrom": pp.INT, "GlassNext": pp.INT,
            "GlassBackAt": pp.array(pp.REAL), "GlassBack": pp.REAL, "ShatterGlassSound": snd, "GlassShattered": pp.INT,
            "GlassMended": pp.INT,
            # #3240: the bottles and the jug (heavy weapons only), and the lightsaber through ShotCup
            "ThingTags": pp.array(pp.NAME), "ThingKinds": pp.array(pp.INT), "ThingBackAt": pp.array(pp.REAL), "HeldNumber": pp.INT,
            "ThingShattered": pp.INT, "ThingMended": pp.INT, "ShotSaber": pp.BOOL}


def declare(bp):
    """ShotCup, empty: graphs() fills it, after the functions it calls exist."""
    pp.function(bp, "ShotCup")


def graphs(bp, base, decal_ref, aget, aset, play):
    coffee_cls = u.load_class(None, pp.class_path(COFFEE))
    if not coffee_cls:
        raise RuntimeError("Build the coffee (build_coffee.py) first: the darts break its cups")
    C = pp.class_path(COFFEE)
    drinks_cls = u.load_class(None, pp.class_path(DRINKS))
    if not drinks_cls:
        raise RuntimeError("Build the drinks (build_drinks.py) first: the darts break the living room's glasses")
    D = pp.class_path(DRINKS)
    cat_cls = u.load_class(None, pp.class_path(CATS))

    def burst(g, p, mid, low, height, radius, full, skip, spec, glass):
        """Breaker.smash after the thing has gone: `shattered`, the shards (china or glass pool) from between `low` and
        `low + height` (cm) at `mid`, away from the shooter, the spill in SpillColor on the surface under it (when `full`),
        sfx.shatter, a cat near meows, the range points and the line. `p`: the Index, Eye, Dart (and Saber) inputs."""
        saber = p.get("Saber", False)
        g.set("Shattered", g.op("Add_IntInt", A=g.get("Shattered"), B=1))
        # the ground under it (Breaker.groundAt): the first Visibility hit below, else 1 m down
        # (complex, as the web's ray on the meshes: the Moccamaster's plate under the jug has no simple Visibility shape)
        down = g.node_of(K + "LineTraceSingle", Start=mid, End=v.sub(g, mid, v.vec(g, 0, 0, 100)), TraceChannel="TraceTypeQuery1",
                         bTraceComplex=True, ActorsToIgnore=skip, bIgnoreSelf=True)
        under = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(down, "OutHit"))
        ground = local_value(g, "CupGround", pp.REAL, g.op("SelectFloat", A=v.brk(g, pp.out(under, "ImpactPoint"))[2],
                                                        B=low, bPickA=pp.out(down, "ReturnValue")))
        # the shards: away from the shooter, up and out (cm/s)
        away0 = v.sub(g, mid, p["Eye"])  # (mid: the hit point is on the thing)
        ax, ay, _ = v.brk(g, away0)
        speed = g.op("SelectFloat", A=40.0, B=110.0, bPickA=saber) if saber is not False else 110.0
        away = local_value(g, "Away", pp.VEC, v.mul(g, g.op("Normal", A=v.vec(g, ax, ay, 0), Tolerance=1e-6), speed))
        _, done = g.count(1, spec["shards"])
        # the pool: china slots [0, GlassFrom), glass slots [GlassFrom, end) (the web's two Shards pools)
        first, nxt = (g.get("GlassFrom"), "GlassNext") if glass else (0, "ShardNext")
        size_n = g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("ShardActors")), B=g.get("GlassFrom")) if glass \
            else g.get("GlassFrom")
        slot = local_value(g, "Slot", pp.INT, g.op("Add_IntInt", A=first, B=g.op("Percent_IntInt", A=g.get(nxt), B=size_n)))
        g.set(nxt, g.op("Add_IntInt", A=g.get(nxt), B=1))
        rnd = lambda: g.op("RandomFloat")  # noqa: E731
        a = local_value(g, "Ang", pp.REAL, v.f(g, "Multiply", A=rnd(), B=2 * math.pi))
        r = local_value(g, "Out", pp.REAL, v.f(g, "Add", A=40.0, B=v.f(g, "Multiply", A=rnd(), B=110.0)))
        vel = v.add(g, v.vec(g, v.f(g, "Multiply", A=g.op("Cos", A=a), B=r), v.f(g, "Multiply", A=g.op("Sin", A=a), B=r),
                             v.f(g, "Add", A=80.0, B=v.f(g, "Multiply", A=rnd(), B=180.0))), away)
        mx, my, _ = v.brk(g, mid)
        at = v.vec(g, v.f(g, "Add", A=mx, B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=4.0)),
                   v.f(g, "Add", A=my, B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=4.0)),
                   v.f(g, "Add", A=low, B=v.f(g, "Multiply", A=rnd(), B=height)))
        size = v.f(g, "Multiply", A=spec["size"] * 100, B=v.f(g, "Add", A=0.5, B=rnd()))
        for name, value in (("ShardPos", at), ("ShardVel", vel), ("ShardSize", size), ("ShardGround", ground), ("ShardBounced", False),
                            ("ShardDown", False), ("ShardAge", 0.0),
                            ("ShardSpin", v.vec(g, *[v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=30 * 180 / math.pi) for _ in range(3)]))):
            aset(g, name, slot, value)
        shard = aget(g, "ShardActors", slot)
        g.run("Actor:K2_SetActorRotation", target=shard, NewRotation=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=rnd(), B=360),
                                                                            Pitch=v.f(g, "Multiply", A=rnd(), B=360), Yaw=v.f(g, "Multiply", A=rnd(), B=360)),
              bTeleportPhysics=True)
        g = g.fork(done, g.y + 400)
        # what it held: a splash on the surface under it, in SpillColor (the dart's colour slot borrowed for it)
        poured = g.branch(full)
        bare = g.branch(pp.out(down, "ReturnValue"))  # (nothing under it within 1 m: no splash, the rest still follows)
        was = local_value(g, "DartColour", pp.BP.get_struct_type(u.LinearColor.static_struct()), aget(g, "DColor", p["Dart"]))
        aset(g, "DColor", p["Dart"], g.get("SpillColor"))
        g.run(base + "Splash", Point=pp.out(under, "ImpactPoint"), Normal=pp.out(under, "ImpactNormal"), Index=p["Dart"],
              Size=spec["splash"] * 100, On=None)
        aset(g, "DColor", p["Dart"], was)
        join = g.named("Utilities|FlowControl|Sequence")
        g.step(join, exec_out="then_0")
        pp.link(poured, pp.inp(join, "execute"))
        pp.link(bare, pp.inp(join, "execute"))
        play(g, "ShatterGlassSound" if glass else "ShatterSound", mid)
        # a cat near meows (cat.js meowNow)
        cats = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=pp.class_path(CATS), result="OutActors")
        cat, _, after = g.loop(cats)
        g.branch(g.op("Less_DoubleDouble", A=g.op("VSize", A=v.sub(g, g.pure("Actor:K2_GetActorLocation", target=cat), mid)), B=CAT_NEAR * 100))
        typed = g.cast(cat, ["CastToActor"], u.Actor.static_class(), cat_cls)
        g.set("NextMeow", 0.0, pp.class_path(CATS), typed)
        g = g.fork(after, g.y + 500)
        # main.js onBreak: `shattered`, the range points (Breaker.points), the line
        # (the web measures to where the ray meets the thing's mesh: here its round `radius` about the middle)
        metres = local_value(g, "Metres", pp.REAL, v.f(g, "Divide", A=v.f(g, "Subtract", A=g.op("VSize", A=v.sub(g, p["Eye"], mid)),
                                                                          B=radius), B=100.0))
        raw = g.op("Min", A=RANGE["cap"], B=g.op("FFloor", A=v.f(g, "Multiply",
            A=g.op("SelectFloat", A=RANGE["k"], B=RANGE["k"] * DART, bPickA=g.get("FlatBreak")), B=g.op(
            "MultiplyMultiply_FloatFloat", Base=g.op("FMax", A=0.0, B=v.f(g, "Subtract", A=metres, B=RANGE["from"])), Exp=RANGE["pow"]))))
        pts = local_value(g, "Pts", pp.INT, g.op("SelectInt", A=SABER_BONUS, B=raw, bPickA=saber) if saber is not False else raw)
        g.set("LastBreakPoints", pts)
        g.run(base + "CountStat", Key="shattered", Amount=1)
        nopts = g.branch(g.op("Greater_IntInt", A=pts, B=0))
        g.run(base + "CountStat", Key="shatterRange", Amount=pts)
        join = g.named("Utilities|FlowControl|Sequence")
        g.step(join, exec_out="then_0")
        pp.link(nopts, pp.inp(join, "execute"))
        text = g.pure("KismetStringLibrary:Concat_StrStr", A=spec["name"].capitalize() + " krossad · ", B=g.pure(
            "KismetStringLibrary:Replace", SourceString=g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure(
                "KismetTextLibrary:Conv_DoubleToText", Value=metres, RoundingMode="HalfToEven", MinimumIntegralDigits=1,
                MaximumIntegralDigits=324, MinimumFractionalDigits=1, MaximumFractionalDigits=1)), From=".", To=",", SearchCase="IgnoreCase"))
        say_hud.notice(g, g.pure("KismetStringLibrary:Concat_StrStr", A=text, B=" m"))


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
    g.set("HeldNumber", g.get("Held", pp.class_path(HAND), hand))  # (#3413: HeldActor keeps the last thing put down)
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
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("HeldNumber"), B=0),
                                             B=g.op("EqualEqual_ObjectObject", A=cup, B=held))))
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
    g.set("SpillColor", g.get("CupSpill"))
    _, _, mz = v.brk(g, mid)
    low = local_value(g, "Low", pp.REAL, v.f(g, "Subtract", A=mz, B=CUP_MID))
    burst(g, p, mid, low, 2 * CUP_MID, CUP_RADIUS, full, g.get("Ignore"), CUP, False)

    # GlassOnPath(Old, New) -> Index: CupOnPath for BP_LundenDrinks' living room glasses (BESTÅ's wine, champagne and
    # whisky glasses, BREAK.kinds.glass: light, so a dart breaks them); a glass meets the segment within its grab box's
    # horizontal half-size (less its 1.5 cm margin) round the box's middle. Standing: its box has collision (not held,
    # pocketed, broken or held by another player in the shared room) and it is not the hand's (the BESTÅ glasses hang on
    # their cabinet, so not the attach parent).
    g, p = pp.function(bp, "GlassOnPath", [("Old", pp.VEC), ("New", pp.VEC)], [("Index", pp.INT)])
    g.set("CupFound", -1)
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=D)
    none = g.branch(g.pure(K + "IsValid", Object=found))
    dr = g.cast(found, ["CastToActor"], u.Actor.static_class(), drinks_cls)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    skip = local_value(g, "Skip", pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())), g.get("Ignore"))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=pawn)
    for name in ("Glasses", "GlassBoxes"):
        g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.get(name, D, dr))
    g.set("HeldNumber", -1)
    hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    no_hand = g.branch(g.pure(K + "IsValid", Object=hand))
    typed = pp.cast_component(g, hand, HAND)
    g.set("HeldNumber", g.get("Held", pp.class_path(HAND), typed))
    held = local_value(g, "HeldNow", OBJ, g.get("HeldActor", pp.class_path(HAND), typed))
    none_held = g.branch(g.pure(K + "IsValid", Object=held))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=held)
    g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.pure("Actor:GetAttachedActors", target=held, result="OutActors"))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(none_held, pp.inp(join, "execute"))
    pp.link(no_hand, pp.inp(join, "execute"))
    node = g.node_of(K + "LineTraceSingle", Start=p["Old"], End=p["New"], TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=skip, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    seg = local_value(g, "Seg", pp.VEC, v.sub(g, p["New"], p["Old"]))
    span = local_value(g, "Span", pp.REAL, g.op("FMax", A=g.op("VSize", A=seg), B=1e-3))
    limit = local_value(g, "Limit", pp.REAL, g.op("SelectFloat", A=g.op("VSize", A=v.sub(g, pp.out(hit, "ImpactPoint"), p["Old"])),
                                                 B=span, bPickA=pp.out(node, "ReturnValue")))
    box, i, done = g.loop(g.get("GlassBoxes", D, dr))
    g.branch(g.op("Less_IntInt", A=g.get("CupFound"), B=0))
    g.branch(g.op("GreaterEqual_IntInt", A=i, B=g.get("LivingStart", D, dr)))
    g.branch(g.pure(K + "IsValid", Object=box))
    g.branch(g.pure("Actor:GetActorEnableCollision", target=box))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("HeldNumber"), B=0),
                                             B=g.op("EqualEqual_ObjectObject", A=g.item(g.get("Glasses", D, dr), i), B=held))))
    bounds = g.node_of("Actor:GetActorBounds", target=box, bOnlyCollidingComponents=True, bIncludeFromChildActors=False)
    mid = local_value(g, "Mid", pp.VEC, pp.out(bounds, "Origin"))
    ex, ey, _ = v.brk(g, pp.out(bounds, "BoxExtent"))
    radius = local_value(g, "GlassRadius", pp.REAL, g.op("FMax", A=GLASS_MIN_RADIUS, B=v.f(g, "Subtract", A=g.op("FMax", A=ex, B=ey), B=GRAB_MARGIN)))
    along = local_value(g, "Along", pp.REAL, g.op("FClamp", Value=v.f(g, "Divide", A=v.dot(g, v.sub(g, mid, p["Old"]), seg), B=span),
                                                  Min=0, Max=span))
    near = v.add(g, p["Old"], v.mul(g, seg, v.f(g, "Divide", A=along, B=span)))
    g.branch(g.op("Less_DoubleDouble", A=g.op("VSize", A=v.sub(g, near, mid)), B=radius))
    g.branch(g.op("LessEqual_DoubleDouble", A=along, B=v.f(g, "Add", A=limit, B=radius)))
    g.set("CupFound", i)
    g.fork(done, g.y + 300).ret(Index=g.get("CupFound"))
    g.fork(none, g.y + 600).ret(Index=-1)

    # BreakGlass(Index, Point, Eye, Dart, Saber): Breaker.smash for a living room glass (index in BP_LundenDrinks.Glasses). It goes
    # (Holdable.shatter: hidden, its box without collision) and is at once put back at its home in BESTÅ, still hidden, so the
    # hand's save forgets where it stood (the web's `placed` false); BREAK.back s later it shows again there (mend, GlassStep),
    # where BP_LundenDrinks.TickHome empties and cleans it (Glass.goHome). What it held splashes in its drink's colour.
    g, p = pp.function(bp, "BreakGlass", [("Index", pp.INT), ("Point", pp.VEC), ("Eye", pp.VEC), ("Dart", pp.INT), ("Saber", pp.BOOL)])
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=D)
    g.branch(g.pure(K + "IsValid", Object=found))
    dr = g.cast(found, ["CastToActor"], u.Actor.static_class(), drinks_cls)
    glass = local_value(g, "Glass", OBJ, g.item(g.get("Glasses", D, dr), p["Index"]))
    box = local_value(g, "Box", OBJ, g.item(g.get("GlassBoxes", D, dr), p["Index"]))
    bounds = g.node_of("Actor:GetActorBounds", target=box, bOnlyCollidingComponents=True, bIncludeFromChildActors=False)
    mid = local_value(g, "Mid", pp.VEC, pp.out(bounds, "Origin"))
    ex, ey, ez = v.brk(g, pp.out(bounds, "BoxExtent"))
    _, _, mz = v.brk(g, mid)
    low = local_value(g, "Low", pp.REAL, v.f(g, "Add", A=v.f(g, "Subtract", A=mz, B=ez), B=GRAB_MARGIN))
    height = local_value(g, "Height", pp.REAL, g.op("FMax", A=1.0, B=v.f(g, "Subtract", A=v.f(g, "Multiply", A=ez, B=2.0), B=2 * GRAB_MARGIN)))
    radius = local_value(g, "GlassRadius", pp.REAL, g.op("FMax", A=GLASS_MIN_RADIUS, B=v.f(g, "Subtract", A=g.op("FMax", A=ex, B=ey), B=GRAB_MARGIN)))
    ml = g.item(g.get("GlassMl", D, dr), p["Index"])
    full = local_value(g, "Full", pp.BOOL, g.op("Greater_DoubleDouble", A=ml, B=0.5))
    drink = g.op("Clamp", Value=g.item(g.get("GlassDrink", D, dr), p["Index"]), Min=0,
                 Max=g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("DrinkSpills")), B=1))
    g.set("SpillColor", g.op("SelectColor", A=g.get("WaterSpill"), B=g.item(g.get("DrinkSpills"), drink),
                             bPickA=g.item(g.get("GlassWater", D, dr), p["Index"])))
    # the hand: its index for the glass, the home cached (an untaken glass stands at its home), gone from view
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(g.pure(K + "IsValid", Object=hand))
    typed = pp.cast_component(g, hand, HAND)
    tag = g.pure("KismetStringLibrary:Conv_StringToName", InString=g.pure("KismetStringLibrary:Replace", SourceString=g.pure(
        "KismetStringLibrary:Conv_NameToString", InName=g.item(g.get("GlassTags", D, dr), p["Index"])), From="carry:", To="",
        SearchCase="CaseSensitive"))
    at = local_value(g, "HandIndex", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", pp.class_path(HAND), typed), ItemToFind=tag))
    g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    g.run(pp.class_path(HAND) + ":CacheHome", target=typed, Index=at, Thing=glass)
    g.run(pp.class_path(HAND) + ":SetCarryHidden", target=typed, Thing=glass, GrabBox=box, Hidden=True)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=False)
    g.set("GlassShattered", g.op("Add_IntInt", A=g.get("GlassShattered"), B=1))
    skip = local_value(g, "Skip", pp.array(OBJ), g.get("Ignore"))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=glass)
    g.run(A + "Array_Add", TargetArray=skip, NewItem=box)
    # home at once (hidden), the save told; back in view after BREAK.back s
    g.run("Actor:K2_SetActorLocationAndRotation", target=glass, NewLocation=g.item(g.get("HomeLocation", pp.class_path(HAND), typed), at),
          NewRotation=g.item(g.get("HomeRotation", pp.class_path(HAND), typed), at), bSweep=False, bTeleport=True)
    g.run(pp.class_path(HAND) + ":RememberHome", target=typed, Placed=True, Index=at, Thing=glass, Returned=True)
    g.run(A + "Array_Set", TargetArray=g.get("GlassBackAt"), Index=p["Index"], bSizeToFit=True,
          Item=v.f(g, "Add", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("GlassBack")))
    burst(g, p, mid, low, height, radius, full, skip, GLASS, True)  # (last: it ends its chain at the line)

    # GlassStep(): Breaker.update's pending list for the glasses: one whose BREAK.back s are over shows again at home (mend)
    g, _ = pp.function(bp, "GlassStep")
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=D)
    g.branch(g.pure(K + "IsValid", Object=found))
    dr = g.cast(found, ["CastToActor"], u.Actor.static_class(), drinks_cls)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(g.pure(K + "IsValid", Object=hand))
    typed = pp.cast_component(g, hand, HAND)
    due, k, _ = g.loop(g.get("GlassBackAt"))
    g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=due, B=0),
                  B=g.op("GreaterEqual_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=due)))
    g.run(A + "Array_Set", TargetArray=g.get("GlassBackAt"), Index=k, Item=-1.0, bSizeToFit=False)
    glass, box = g.item(g.get("Glasses", D, dr), k), g.item(g.get("GlassBoxes", D, dr), k)
    g.run(pp.class_path(HAND) + ":SetCarryHidden", target=typed, Thing=glass, GrabBox=box, Hidden=False)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=True)
    g.set("GlassMended", g.op("Add_IntInt", A=g.get("GlassMended"), B=1))

    # ThingOnPath(Old, New) -> Index: GlassOnPath for the bottles and the jug (ThingTags; BREAK.kinds that are not `light`, so
    # only the AK-47, the lightsaber and the wands get here, through ShotCup). Standing: its grab box has collision (not held,
    # pocketed, broken or another player's) and it is not the hand's thing.
    g, p = pp.function(bp, "ThingOnPath", [("Old", pp.VEC), ("New", pp.VEC)], [("Index", pp.INT)])
    g.set("CupFound", -1)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    skip = local_value(g, "Skip", pp.array(OBJ), g.get("Ignore"))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=pawn)
    tag, _, listed = g.loop(g.get("ThingTags"))  # (the trace looks through every one of them; each is tested below)
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=g.item(boxes, 0))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0)))
    g = g.fork(listed, g.y + 300)
    g.set("HeldNumber", -1)
    hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    no_hand = g.branch(g.pure(K + "IsValid", Object=hand))
    typed = pp.cast_component(g, hand, HAND)
    g.set("HeldNumber", g.get("Held", pp.class_path(HAND), typed))
    held = local_value(g, "HeldNow", OBJ, g.get("HeldActor", pp.class_path(HAND), typed))
    none_held = g.branch(g.pure(K + "IsValid", Object=held))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=held)
    g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.pure("Actor:GetAttachedActors", target=held, result="OutActors"))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(none_held, pp.inp(join, "execute"))
    pp.link(no_hand, pp.inp(join, "execute"))
    node = g.node_of(K + "LineTraceSingle", Start=p["Old"], End=p["New"], TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=skip, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    seg = local_value(g, "Seg", pp.VEC, v.sub(g, p["New"], p["Old"]))
    span = local_value(g, "Span", pp.REAL, g.op("FMax", A=g.op("VSize", A=seg), B=1e-3))
    limit = local_value(g, "Limit", pp.REAL, g.op("SelectFloat", A=g.op("VSize", A=v.sub(g, pp.out(hit, "ImpactPoint"), p["Old"])),
                                                 B=span, bPickA=pp.out(node, "ReturnValue")))
    tag, i, done = g.loop(g.get("ThingTags"))
    g.branch(g.op("Less_IntInt", A=g.get("CupFound"), B=0))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    box = local_value(g, "Box", OBJ, g.item(boxes, 0))
    g.branch(g.pure("Actor:GetActorEnableCollision", target=box))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("HeldNumber"), B=0),  # (#3413: HeldActor keeps the last thing put down)
                                             B=g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=box), B=held))))
    bounds = g.node_of("Actor:GetActorBounds", target=box, bOnlyCollidingComponents=True, bIncludeFromChildActors=False)
    mid = local_value(g, "Mid", pp.VEC, pp.out(bounds, "Origin"))
    ex, ey, _ = v.brk(g, pp.out(bounds, "BoxExtent"))
    radius = local_value(g, "ThingRadius", pp.REAL, g.op("FMax", A=GLASS_MIN_RADIUS, B=v.f(g, "Subtract", A=g.op("FMax", A=ex, B=ey), B=GRAB_MARGIN)))
    along = local_value(g, "Along", pp.REAL, g.op("FClamp", Value=v.f(g, "Divide", A=v.dot(g, v.sub(g, mid, p["Old"]), seg), B=span),
                                                  Min=0, Max=span))
    near = v.add(g, p["Old"], v.mul(g, seg, v.f(g, "Divide", A=along, B=span)))
    g.branch(g.op("Less_DoubleDouble", A=g.op("VSize", A=v.sub(g, near, mid)), B=radius))
    g.branch(g.op("LessEqual_DoubleDouble", A=along, B=v.f(g, "Add", A=limit, B=radius)))
    g.set("CupFound", i)
    g.fork(done, g.y + 300).ret(Index=g.get("CupFound"))

    # Break<Kind>(Index, Point, Eye, Dart, Saber): Breaker.smash for a bottle or the jug (ThingTags[Index]), as BreakGlass: it
    # goes (Holdable.shatter), is put back at its home at once, hidden (the hand's save forgets where it stood), and shows
    # there again BREAK.back s later (ThingStep). One function per kind: its BREAK.kinds row is built into the burst.
    for kind, (word, spec) in THINGS.items():
        g, p = pp.function(bp, "Break" + word, [("Index", pp.INT), ("Point", pp.VEC), ("Eye", pp.VEC), ("Dart", pp.INT), ("Saber", pp.BOOL)])
        tag = g.item(g.get("ThingTags"), p["Index"])
        boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
        g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
        box = local_value(g, "Box", OBJ, g.item(boxes, 0))
        thing = local_value(g, "Thing", OBJ, g.pure("Actor:GetAttachParentActor", target=box))
        bounds = g.node_of("Actor:GetActorBounds", target=box, bOnlyCollidingComponents=True, bIncludeFromChildActors=False)
        mid = local_value(g, "Mid", pp.VEC, pp.out(bounds, "Origin"))
        ex, ey, ez = v.brk(g, pp.out(bounds, "BoxExtent"))
        _, _, mz = v.brk(g, mid)
        low = local_value(g, "Low", pp.REAL, v.f(g, "Add", A=v.f(g, "Subtract", A=mz, B=ez), B=GRAB_MARGIN))
        height = local_value(g, "Height", pp.REAL, g.op("FMax", A=1.0, B=v.f(g, "Subtract", A=v.f(g, "Multiply", A=ez, B=2.0), B=2 * GRAB_MARGIN)))
        radius = local_value(g, "ThingRadius", pp.REAL, g.op("FMax", A=GLASS_MIN_RADIUS, B=v.f(g, "Subtract", A=g.op("FMax", A=ex, B=ey), B=GRAB_MARGIN)))
        if kind == JUG:  # (Breaker.spill: the jug's coffee while there is some; the Moccamaster's fill stays, as the web's)
            found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=C)
            no_coffee = g.branch(g.pure(K + "IsValid", Object=found))
            cof = g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee_cls)
            full = local_value(g, "Full", pp.BOOL, g.op("Greater_DoubleDouble", A=g.get("JugCoffee", C, cof), B=JUG_FULL))
            join = g.named("Utilities|FlowControl|Sequence")
            g.step(join, exec_out="then_0")
            pp.link(no_coffee, pp.inp(join, "execute"))
            g.set("SpillColor", g.get("CupSpill"))
        elif kind == BEER:  # (Breaker.spill: the tankard's beer while there is some)
            found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(DRINKS))
            no_drinks = g.branch(g.pure(K + "IsValid", Object=found))
            drinks = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(DRINKS)))
            row = g.pure(A + "Array_Find", TargetArray=g.get("BeerTags", pp.class_path(DRINKS), drinks), ItemToFind=tag)
            full = local_value(g, "Full", pp.BOOL, g.op("Greater_DoubleDouble", A=g.item(g.get("BeerMl", pp.class_path(DRINKS), drinks), row), B=5.0))
            join = g.named("Utilities|FlowControl|Sequence")
            g.step(join, exec_out="then_0")
            pp.link(no_drinks, pp.inp(join, "execute"))
            g.set("SpillColor", g.item(g.get("DrinkSpills"), kind))
        else:  # (a bottle never runs dry)
            full = True
            g.set("SpillColor", g.item(g.get("DrinkSpills"), kind))
        pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
        hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
        g.branch(g.pure(K + "IsValid", Object=hand))
        typed = pp.cast_component(g, hand, HAND)
        bare = g.pure("KismetStringLibrary:Conv_StringToName", InString=g.pure("KismetStringLibrary:Replace", SourceString=g.pure(
            "KismetStringLibrary:Conv_NameToString", InName=tag), From="carry:", To="", SearchCase="CaseSensitive"))
        at = local_value(g, "HandIndex", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", pp.class_path(HAND), typed), ItemToFind=bare))
        g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
        g.run(pp.class_path(HAND) + ":CacheHome", target=typed, Index=at, Thing=thing)
        g.run(pp.class_path(HAND) + ":SetCarryHidden", target=typed, Thing=thing, GrabBox=box, Hidden=True)
        g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=False)
        g.set("ThingShattered", g.op("Add_IntInt", A=g.get("ThingShattered"), B=1))
        skip = local_value(g, "Skip", pp.array(OBJ), g.get("Ignore"))
        g.run(A + "Array_Add", TargetArray=skip, NewItem=thing)
        g.run(A + "Array_Add", TargetArray=skip, NewItem=box)
        g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.pure("Actor:GetAttachedActors", target=thing, result="OutActors",
                                                                       bResetArray=True, bRecursivelyIncludeAttachedActors=True))
        g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=g.item(g.get("HomeLocation", pp.class_path(HAND), typed), at),
              NewRotation=g.item(g.get("HomeRotation", pp.class_path(HAND), typed), at), bSweep=False, bTeleport=True)
        g.run(pp.class_path(HAND) + ":RememberHome", target=typed, Placed=True, Index=at, Thing=thing, Returned=True)
        g.run(A + "Array_Set", TargetArray=g.get("ThingBackAt"), Index=p["Index"], bSizeToFit=True,
              Item=v.f(g, "Add", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("GlassBack")))
        burst(g, p, mid, low, height, radius, full, skip, spec, True)

    # ThingStep(): Breaker.update for the bottles and the jug: back in view at home after BREAK.back s (mend); hidden until then
    g, _ = pp.function(bp, "ThingStep")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(g.pure(K + "IsValid", Object=hand))
    typed = pp.cast_component(g, hand, HAND)
    due, k, _ = g.loop(g.get("ThingBackAt"))
    g.branch(g.op("Greater_DoubleDouble", A=due, B=0))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.item(g.get("ThingTags"), k))
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    box = g.item(boxes, 0)
    thing = g.pure("Actor:GetAttachParentActor", target=box)
    waiting = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=due))
    g.run(A + "Array_Set", TargetArray=g.get("ThingBackAt"), Index=k, Item=-1.0, bSizeToFit=False)
    g.run(pp.class_path(HAND) + ":SetCarryHidden", target=typed, Thing=thing, GrabBox=box, Hidden=False)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=True)
    g.set("ThingMended", g.op("Add_IntInt", A=g.get("ThingMended"), B=1))
    w = g.fork(waiting, g.y + 300)
    w.run(pp.class_path(HAND) + ":SetCarryHidden", target=typed, Thing=thing, GrabBox=box, Hidden=True)

    # ShotCup(): the AK-47's shot, a wand's magic (ShotFrom → ShotTo; BREAK.weapons 1; the colour slot is dart 0's) and, with
    # ShotSaber, the lightsaber's blade (eye → tip; BREAK.saberBonus): a cup, else a glass, else a bottle or the jug. Each
    # OnPath stops at the first Visibility hit, so a grab box in front (another breakable's) wins: the nearest breaks.
    pp.BP.compile_blueprint(bp)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "ShotCup")
    g = pp.Graph(editor, editor.find_graph_entry_pin(), bp)
    g.set("ShotBroke", False)
    g.set("FlatBreak", True)
    found = local_value(g, "Found", pp.INT, pp.out(g.node_of(base + "CupOnPath", Old=g.get("ShotFrom"), New=g.get("ShotTo")), "Index"))
    no_cup = g.branch(g.op("GreaterEqual_IntInt", A=found, B=0))
    g.set("ShotBroke", True)
    g.run(base + "BreakCup", Index=found, Point=g.get("ShotFrom"), Eye=g.get("ShotFrom"), Dart=0, Saber=g.get("ShotSaber"))
    g.set("FlatBreak", False)
    g = g.fork(no_cup, g.y + 300)
    glass = local_value(g, "GlassFound", pp.INT, pp.out(g.node_of(base + "GlassOnPath", Old=g.get("ShotFrom"), New=g.get("ShotTo")), "Index"))
    no_glass = g.branch(g.op("GreaterEqual_IntInt", A=glass, B=0))
    g.set("ShotBroke", True)
    g.run(base + "BreakGlass", Index=glass, Point=g.get("ShotFrom"), Eye=g.get("ShotFrom"), Dart=0, Saber=g.get("ShotSaber"))
    g.set("FlatBreak", False)
    g = g.fork(no_glass, g.y + 300)
    other = local_value(g, "ThingFound", pp.INT, pp.out(g.node_of(base + "ThingOnPath", Old=g.get("ShotFrom"), New=g.get("ShotTo")), "Index"))
    none = g.branch(g.op("GreaterEqual_IntInt", A=other, B=0))
    g.set("ShotBroke", True)
    kind = local_value(g, "ThingKind", pp.INT, g.item(g.get("ThingKinds"), other))
    for n, (k, (word, _)) in enumerate(THINGS.items()):
        last = n == len(THINGS) - 1
        nxt = None if last else g.branch(g.op("EqualEqual_IntInt", A=kind, B=k))
        g.run(base + "Break" + word, Index=other, Point=g.get("ShotFrom"), Eye=g.get("ShotFrom"), Dart=0, Saber=g.get("ShotSaber"))
        g.set("FlatBreak", False)
        if not last:
            g = g.fork(nxt, g.y + 300)
    g.fork(none, g.y + 300).set("FlatBreak", False)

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
    """The shards' pool: SHARDS small china-white boxes (the web's flattened tetrahedra), then GLASS_SHARDS see-through ones
    in the crystal glasses' material (from GlassFrom = SHARDS), hidden, no collision or shadow."""
    crystal = u.EditorAssetLibrary.load_asset(GLASS_MATERIAL)
    if not isinstance(crystal, u.MaterialInterface):
        raise RuntimeError(f"Missing the crystal glasses' material {GLASS_MATERIAL}: import the l1007 zone")
    shards = []
    for i in range(SHARDS + GLASS_SHARDS):
        china = i < SHARDS
        spec = CUP if china else GLASS
        a = mesh_actor(actors, "box", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [spec["size"] * 100] * 3, spec["color"],
                       f"Cup shard {i}" if china else f"Glass shard {i - SHARDS}", [tag], mat=None if china else crystal)
        a.set_actor_hidden_in_game(True)
        a.static_mesh_component.set_editor_property("cast_shadow", False)
        shards.append(a)
    return shards


def defaults(linear):
    """The glasses', bottles' and jug's values for install: `linear(0xrrggbb)` -> LinearColor (GlassBackAt grows as glasses
    break)."""
    tags, kinds = things()
    return {"CupSpill": linear(COFFEE_COLOR), "DrinkSpills": [linear(c) for c in DRINK_COLORS], "WaterSpill": linear(WATER_COLOR),
            "GlassFrom": SHARDS, "GlassNext": 0, "GlassBack": BACK, "GlassBackAt": [],
            "ThingTags": [u.Name(t) for t in tags], "ThingKinds": kinds, "ThingBackAt": [-1.0] * len(tags)}


def things():
    """The bottles' (measurements.json interaction.drinks.bottles, export-drinks.js) and the jug's (interaction.coffee.jug)
    carry tags and their ThingKinds."""
    measured = json.loads((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())) / "Import/measurements.json")
                          .read_text(encoding="utf-8"))["interaction"]
    rows = [("carry:" + b["id"], BOTTLE_KINDS[b["kind"]]) for b in measured["drinks"]["bottles"]]
    rows.append(("carry:" + measured["coffee"]["jug"]["id"], JUG))
    if BEER in THINGS:  # #3413
        rows.append(("carry:" + json.loads(LOUNGE_BEER.read_text(encoding="utf-8"))["carry"]["id"], BEER))
    return [t for t, _ in rows], [k for _, k in rows]
