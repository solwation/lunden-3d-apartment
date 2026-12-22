"""#3246: the lightsaber's burn marks in BP_LundenSaber (src/saber.js Saber.burnCheck, src/marks.js Marks.burn; build_saber.py).

While the blade is out full (BladeScale 1) and swinging, or every SABER.touchEvery s while still, BurnCheck traces the
Visibility channel from the eye to the blade's tip (the line we see the blade along); at the first surface Marks.add's
rules apply (none within MARKS.every s of the last mark or MARKS.gap m of it; none on a thing that moves): a soot decal
(M_LundenSaberBurn: TEXTURES.burn, fourteen dark blots and a darker slash, painted in Python with a fixed seed) of
MARKS.kinds.burn.size x 0.75-1.25 turned at random, living MARKS.kinds.burn.life s and fading over the last MARKS.fade s,
and the hot edge round it (M_LundenSaberHot: TEXTURES.glow, orange, glowing, MARKS.kinds.glow.size, fading over its
life), the sizzle (sfx.sizzle, SW_LundenSaberSizzle) and the statistics counter `cuts` (main.js saber.onBurn).
Not ported here (#3246): the smoke puff, the cut target, the cat's hiss and the cups and glasses the blade breaks.
MARKS and SABER.touchEvery are copied from src/config.js.
"""
import math
import random
import struct
import zlib

import unreal as u

import basket_flight as v
import player_parts as pp
from build_network_peers import local_value

A, K = "KismetArrayLibrary:", "KismetSystemLibrary:"
BURN = {"size": 0.09, "life": 150.0}
GLOW = {"size": 0.12, "life": 1.2}
FADE, GAP, EVERY = 3.0, 0.06, 0.15  # MARKS.fade s, MARKS.gap m, MARKS.every s
TOUCH_EVERY = 0.25  # SABER.touchEvery s
DEPTH = 3.0  # cm: half the decals' box along the normal (as the Nerf splashes)
HOT = 6.0  # the hot edge's glow (the web's additive orange; *guess* for Unreal's exposure, like the wands' sparks)


def _png(path, n, rgba):
    rows = [bytes([0]) + b"".join(bytes(rgba[y * n + x]) for x in range(n)) for y in range(n)]
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def _over(dst, rgb, a):
    """Canvas source-over of (rgb, a) on the premultiplied-free pixel dst = [r, g, b, a] (0..1)."""
    out_a = a + dst[3] * (1 - a)
    if out_a <= 0:
        return [0.0, 0.0, 0.0, 0.0]
    return [(rgb[k] * a + dst[k] * dst[3] * (1 - a)) / out_a for k in range(3)] + [out_a]


def burn_png(path, n=128, seed=3246):
    """TEXTURES.burn: 14 radial blots (inner rgba(28,18,12,0.55) to rgba(40,26,16,0) at radius 0.14-0.30 n, within 0.18 n of
    the centre) and a quadratic stroke from (0.2, 0.55) over (0.5, 0.45) to (0.8, 0.5), width 0.07 n, rgba(8,6,5,0.85)."""
    rnd = random.Random(seed)
    px = [[0.0, 0.0, 0.0, 0.0] for _ in range(n * n)]
    for _ in range(14):
        a, d = rnd.random() * math.pi * 2, rnd.random() * n * 0.18
        cx, cy, r = n / 2 + math.cos(a) * d, n / 2 + math.sin(a) * d, n * (0.14 + rnd.random() * 0.16)
        for y in range(n):
            for x in range(n):
                t = math.hypot(x + .5 - cx, y + .5 - cy) / r
                if t < 1:
                    rgb = [(28 + (40 - 28) * t) / 255, (18 + (26 - 18) * t) / 255, (12 + (16 - 12) * t) / 255]
                    px[y * n + x] = _over(px[y * n + x], rgb, 0.55 * (1 - t))
    curve = [((1 - s) ** 2 * 0.2 + 2 * (1 - s) * s * 0.5 + s * s * 0.8, (1 - s) ** 2 * 0.55 + 2 * (1 - s) * s * 0.45 + s * s * 0.5)
             for s in [i / 64 for i in range(65)]]
    half = 0.035 * n
    for y in range(n):
        for x in range(n):
            if min(math.hypot(x + .5 - cx * n, y + .5 - cy * n) for cx, cy in curve) <= half:
                px[y * n + x] = _over(px[y * n + x], [8 / 255, 6 / 255, 5 / 255], 0.85)
    _png(path, n, [tuple(round(255 * c) for c in p) for p in px])


def glow_png(path, n=64):
    """TEXTURES.glow: a radial gradient, alpha 0 at the centre, 0.9 at 0.45, 0.4 at 0.7, 0 at the edge (orange)."""
    stops = [(0, (255, 120, 30, 0)), (0.45, (255, 140, 40, 0.9)), (0.7, (255, 80, 10, 0.4)), (1, (255, 60, 0, 0))]
    px = []
    for y in range(n):
        for x in range(n):
            t = min(1.0, math.hypot(x + .5 - n / 2, y + .5 - n / 2) / (n / 2))
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    k = (t - t0) / (t1 - t0)
                    c = [c0[i] + (c1[i] - c0[i]) * k for i in range(4)]
                    px.append((round(c[0]), round(c[1]), round(c[2]), round(255 * c[3])))
                    break
    _png(path, n, px)


def decal_material(path, texture_path, staging, import_file, save, flag, stamp, painter, hot):
    """A deferred translucent decal: the texture's colour as BaseColor (and Emissive x HOT for the hot edge), its alpha x the
    decal's lifetime opacity."""
    ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if mat and ASSETS.get_metadata_tag(mat, flag) == stamp:
        return mat
    folder, name = texture_path.rsplit("/", 1)
    png = staging / (name + ".png")
    painter(png)
    tex = import_file(png, folder, name)
    tex.set_editor_property("srgb", True)
    save(tex)
    if mat is None:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit("/", 1)[1], folder, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    sample = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -600, 0)
    sample.set_editor_property("texture", tex)
    MEL.connect_material_property(sample, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    if hot:
        glow = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -250, -150)
        MEL.connect_material_expressions(sample, "RGB", glow, "A")
        glow.set_editor_property("const_b", HOT)
        MEL.connect_material_property(glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    life = MEL.create_material_expression(mat, u.MaterialExpressionDecalLifetimeOpacity, -600, 300)
    opacity = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -250, 150)
    MEL.connect_material_expressions(sample, "A", opacity, "A")
    MEL.connect_material_expressions(life, "", opacity, "B")
    MEL.connect_material_property(opacity, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    ASSETS.set_metadata_tag(mat, flag, stamp)
    save(mat)
    return mat


def sizzle(seed=3246):
    """sfx.sizzle: high-passed noise (3200 Hz) 0.45 s at 0.22 (attack 10 ms), band-passed (900 Hz, Q 0.8) 0.2 s at 0.18, and six
    high-passed (2000 Hz) crackles of 20 ms at 0.3-0.5 within the first 0.35 s; out(pos, 0.9)."""
    from lift_audio import Mix
    rnd = random.Random(seed)
    m = Mix(0.55, seed)
    m.noise(0, 0.45, "highpass", 3200, 1.0, 0.22, attack=0.01)
    m.noise(0, 0.2, "bandpass", 900, 0.8, 0.18)
    for _ in range(6):
        m.noise(rnd.random() * 0.35, 0.02, "highpass", 2000, 1.0, 0.3 + rnd.random() * 0.2, attack=0.001)
    return [x * 0.9 for x in m.out]


def variables(obj):
    mat = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
    snd = pp.BP.get_object_reference_type(u.SoundBase.static_class())
    return {"BurnMaterial": mat, "HotMaterial": mat, "SizzleSound": snd, "TipLocal": pp.VEC, "TouchT": pp.REAL,
            "LastMarkT": pp.REAL, "LastMarkAt": pp.VEC, "Burns": pp.INT, "BurnIgnore": pp.array(obj), "LastBurn": pp.BP.get_object_reference_type(u.DecalComponent.static_class())}


def _decal(g, material, at, normal, size, life, fade, name):
    side = local_value(g, name, pp.REAL, v.f(g, "Multiply", A=size, B=v.f(g, "Add", A=0.75, B=v.f(g, "Multiply", A=g.op("RandomFloat"), B=0.5))))
    turn = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=g.op("RandomFloat"), B=360), Pitch=0, Yaw=0),
                B=g.op("MakeRotFromX", X=v.mul(g, normal, -1)))
    node = g.node_of("GameplayStatics:SpawnDecalAtLocation", DecalMaterial=g.get(material),
                     DecalSize=v.vec(g, DEPTH, v.f(g, "Multiply", A=side, B=0.5), v.f(g, "Multiply", A=side, B=0.5)),
                     Location=at, Rotation=turn, LifeSpan=0)
    decal = pp.out(node, "ReturnValue")
    g.run("DecalComponent:SetFadeOut", target=decal, StartDelay=life - fade, Duration=fade, DestroyOwnerAfterFade=True)
    g.run("DecalComponent:SetFadeScreenSize", target=decal, NewFadeScreenSize=0.0)
    return decal


def graphs(bp, base):
    # BurnCheck(): Saber.burnCheck
    g, _ = pp.function(bp, "BurnCheck")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", camera))
    tip = g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Saber")), Location=g.get("TipLocal"))
    node = g.node_of(K + "LineTraceSingle", Start=eye, End=tip, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=g.get("BurnIgnore"), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    g.branch(pp.out(node, "ReturnValue"))
    at = local_value(g, "At", pp.VEC, pp.out(hit, "ImpactPoint"))
    n = local_value(g, "N", pp.VEC, pp.out(hit, "ImpactNormal"))
    met = pp.out(hit, "HitActor")
    g.branch(g.pure(K + "IsValid", Object=met))
    g.branch(g.op("NotEqual_ByteByte", B=2,  # (EComponentMobility::Movable: marks.js `moving`, none on a thing that moves)
                  A=g.get("Mobility", "/Script/Engine.SceneComponent", g.pure("Actor:K2_GetRootComponent", target=met))))
    now = local_value(g, "Now", pp.REAL, g.pure("GameplayStatics:GetTimeSeconds"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.get("LastMarkT")), B=EVERY))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("VSize", A=v.sub(g, at, g.get("LastMarkAt"))), B=GAP * 100))
    g.set("LastBurn", _decal(g, "BurnMaterial", at, n, BURN["size"] * 100, BURN["life"], FADE, "BurnSide"))
    _decal(g, "HotMaterial", at, n, GLOW["size"] * 100, GLOW["life"], GLOW["life"], "HotSide")
    g.set("LastMarkT", now)
    g.set("LastMarkAt", at)
    g.set("Burns", g.op("Add_IntInt", A=g.get("Burns"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("SizzleSound"), Location=at, VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))
    g.run(base + "CountStat", Key="cuts", Amount=1)  # (main.js: saber.onBurn = () => bump('cuts'))

    # BurnFrame(Dt): Saber.tick's contact check
    g, p = pp.function(bp, "BurnFrame", [("Dt", pp.REAL)])
    g.set("TouchT", v.f(g, "Subtract", A=g.get("TouchT"), B=p["Dt"]))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("BladeScale"), B=0.999))
    g.branch(g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("SwingT"), B=0), B=g.op("LessEqual_DoubleDouble", A=g.get("TouchT"), B=0)))
    g.set("TouchT", TOUCH_EVERY)
    g.run(base + "BurnCheck")
