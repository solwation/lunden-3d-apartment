"""#3246: the lightsaber's burn marks, cup breaking and target cutting in BP_LundenSaber (src/saber.js Saber.burnCheck, src/marks.js Marks.burn; build_saber.py).

While the blade is out full (BladeScale 1) and swinging, or every SABER.touchEvery s while still, BurnCheck checks for a
standing coffee cup, glass, bottle or the jug along the eye-to-tip segment first (BP_LundenNerf.ShotCup with ShotSaber, #3240,
matching Marks.hit { weapon: 'saber' }), then traces the Visibility channel from the eye to the blade's tip (the line we see the
blade along); at the first surface Marks.add's rules apply (none within MARKS.every s of the last mark or MARKS.gap m of
it; none on a thing that moves, except the Nerf target): a soot decal (M_LundenSaberBurn: TEXTURES.burn, fourteen dark
blots and a darker slash, painted in Python with a fixed seed) of MARKS.kinds.burn.size x 0.75-1.25 turned at random,
living MARKS.kinds.burn.life s and fading over the last MARKS.fade s, and the hot edge round it (M_LundenSaberHot:
TEXTURES.glow, orange, glowing, MARKS.kinds.glow.size, fading over its life), the sizzle (sfx.sizzle,
SW_LundenSaberSizzle), the statistics counter `cuts` (main.js saber.onBurn), and on the Nerf target (#179) the burn
decals ride with TargetRoot (added to TargetMarks so they drop when it sinks) and score via BP_LundenNerf.HitTarget.
The smoke puff (Marks.burn -> Smoke.puff, MARKS.smoke): eight soft grey puffs out of the mark, as jetpack_smoke.py's way:
instances of the controller's `Puff` (MARKS.smoke.n, one draw call), each with its first velocity (along the normal
0.06-0.11 m/s, sideways +-0.04, up rise x 0.6-1.2), its birth and life (life x 0.6-1); M_LundenSaberSmoke moves them in
closed form (v *= 1 - 0.8 dt), turns them to the view at the Points' size and fades them as the web (alpha = left / life x
0.5 x the blob's 0.8 ... 0). The cat's hiss is cat_weapons.py's (#2344); the glasses and bottles are #3240's.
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
SMOKE = {"n": 40, "life": 1.6, "rise": 0.25}  # MARKS.smoke
PER_PUFF = 8  # Smoke.puff's puffs
SMOKE_SIZE = 14 * math.tan(math.radians(72 / 2))  # cm: PointsMaterial size 0.14 as drawn at PLAYER.fov 72 (jetpack_smoke.py)
SMOKE_GREY = (0.45, 0.43, 0.42)  # Smoke.update's vertex colour
SMOKE_GLOW = 0.6  # *guess*, as jetpack_smoke.SMOKE_GLOW (lit translucency alone reads darker than the web's unlit grey)
SMOKE_MOVE = """float t = Now - Birth;
if (t < 0 || t >= Life) return float3(0, 0, 0);
float gone = (1 - exp(-0.8 * t)) / 0.8;
return float3(VX, VY, VZ) * gone + ((UV.x - 0.5) * ResolvedView.ViewRight + (0.5 - UV.y) * ResolvedView.ViewUp) * %.4f;""" % SMOKE_SIZE
SMOKE_ALPHA = """float t = Now - Birth;
if (t < 0 || t >= Life) return 0;
float r = saturate(length(UV - 0.5) * 2);
return 0.8 * (1 - r) * 0.5 * saturate((Life - t) / %.4f);""" % SMOKE["life"]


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


def smoke_material(path, fresh_material, save, stamp, current):
    """M_LundenSaberSmoke: the puffs' way, opacity and grey (jetpack_smoke.materials' smoke with Smoke.update's motion)."""
    from river_fish import custom, expr, primitive
    mel, kinds = u.MaterialEditingLibrary, u.CustomMaterialOutputType
    if not current(path, stamp):
        m = fresh_material(path)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("used_with_instanced_static_meshes", True)
        m.set_editor_property("max_world_position_offset_displacement", 100.0)
        pins = {"UV": (expr(m, u.MaterialExpressionTextureCoordinate, -1200, -100, coordinate_index=0), ""),
                "Now": (primitive(m, "Now", 0, -1200, 0), "")}
        for i, name in enumerate(("VX", "VY", "VZ", "Birth", "Life")):
            pins[name] = (expr(m, u.MaterialExpressionPerInstanceCustomData, -1200, 100 + 90 * i, data_index=i, const_default_value=0.0), "")
        clock = {k: pins[k] for k in ("UV", "Now", "Birth", "Life")}
        import river_material
        grey = u.LinearColor(*SMOKE_GREY, 1)
        nodes = ((custom(m, "Lunden saber puff's way", SMOKE_MOVE, pins, -600, 0, kinds.CMOT_FLOAT3), u.MaterialProperty.MP_WORLD_POSITION_OFFSET),
                 (custom(m, "Lunden saber puff's opacity", SMOKE_ALPHA, clock, -600, 300, kinds.CMOT_FLOAT1), u.MaterialProperty.MP_OPACITY),
                 (expr(m, u.MaterialExpressionConstant3Vector, -600, 500, constant=grey), u.MaterialProperty.MP_BASE_COLOR),
                 (expr(m, u.MaterialExpressionConstant3Vector, -600, 600, constant=u.LinearColor(
                     *[c * SMOKE_GLOW * river_material.display_gain() for c in SMOKE_GREY], 1)), u.MaterialProperty.MP_EMISSIVE_COLOR),
                 (expr(m, u.MaterialExpressionConstant, -600, 700, r=1.0), u.MaterialProperty.MP_ROUGHNESS))
        for node, prop in nodes:
            if not mel.connect_material_property(node, "", prop):
                raise RuntimeError(f"Cannot wire {prop} of {path}")
        mel.recompile_material(m)
        save(m, stamp)
    return u.EditorAssetLibrary.load_asset(path)


def smoke_component(bp, material):
    """The controller's `Puff` instances (the controller stays put at the saber's home; the instances are in world space)."""
    import jetpack_smoke
    jetpack_smoke.component(bp, material)


def variables(obj):
    mat = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
    snd = pp.BP.get_object_reference_type(u.SoundBase.static_class())
    return {"BurnMaterial": mat, "HotMaterial": mat, "SizzleSound": snd, "TipLocal": pp.VEC, "TouchT": pp.REAL,
            "LastMarkT": pp.REAL, "LastMarkAt": pp.VEC, "Burns": pp.INT, "BurnIgnore": pp.array(obj), "LastBurn": pp.BP.get_object_reference_type(u.DecalComponent.static_class()),
            "SmokeT": pp.REAL, "SmokeUntil": pp.REAL, "PuffI": pp.INT, "Puffs": pp.INT}


def graphs(bp, base, nerf_cp):
    obj_t = pp.BP.get_object_reference_type(u.Actor.static_class())
    mat_t = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
    decal_t = pp.BP.get_object_reference_type(u.DecalComponent.static_class())

    # OnTarget(Actor) -> Yes: one of the Nerf target's parts (#179, #3246)
    g, p = pp.function(bp, "OnTarget", [("Actor", obj_t)], [("Yes", pp.BOOL)])
    g.fork(g.branch(g.pure(K + "IsValid", Object=g.get("Nerf"))), g.y + 300).ret(Yes=False)
    g.ret(Yes=g.pure(A + "Array_Contains", TargetArray=g.get("TargetParts", nerf_cp, g.get("Nerf")), ItemToFind=p["Actor"]))

    # BurnDecal(Material, At, Normal, Size, Life, Fade, On) -> Mark: loose world decal or attached to TargetRoot
    g, p = pp.function(bp, "BurnDecal",
                       [("Material", mat_t), ("At", pp.VEC), ("Normal", pp.VEC), ("Size", pp.REAL),
                        ("Life", pp.REAL), ("Fade", pp.REAL), ("On", obj_t)],
                       [("Mark", decal_t)])
    side = local_value(g, "Side", pp.REAL, v.f(g, "Multiply", A=p["Size"], B=v.f(g, "Add", A=0.75, B=v.f(g, "Multiply", A=g.op("RandomFloat"), B=0.5))))
    turn = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=g.op("RandomFloat"), B=360), Pitch=0, Yaw=0),
                B=g.op("MakeRotFromX", X=v.mul(g, p["Normal"], -1)))
    extent = v.vec(g, DEPTH, v.f(g, "Multiply", A=side, B=0.5), v.f(g, "Multiply", A=side, B=0.5))
    if not g.g.add_local_variable("Made", decal_t, ""):
        raise RuntimeError("Could not add the local Made")

    def keep(h, pin):
        setter = h.at(h.g.add_set_local_variable_node("Made"))
        h.step(setter)
        pp.feed(setter, "Made", pin)

    free = g.branch(g.pure(K + "IsValid", Object=p["On"]))
    riding = g.node_of("GameplayStatics:SpawnDecalAttached", DecalMaterial=p["Material"], DecalSize=extent,
                       AttachToComponent=g.pure("Actor:K2_GetRootComponent", target=p["On"]), Location=p["At"], Rotation=turn,
                       LocationType="KeepWorldPosition", LifeSpan=0)
    keep(g, pp.out(riding, "ReturnValue"))
    tail = g.named("Utilities|FlowControl|Sequence")
    g.step(tail, exec_out="then_0")
    f = g.fork(free, g.y + 300)
    loose = f.node_of("GameplayStatics:SpawnDecalAtLocation", DecalMaterial=p["Material"], DecalSize=extent,
                      Location=p["At"], Rotation=turn, LifeSpan=0)
    keep(f, pp.out(loose, "ReturnValue"))
    pp.link(f.exec, pp.inp(tail, "execute"))
    out = pp.out(g.at(g.g.add_get_local_variable_node("Made")), "Made")
    g.branch(g.pure(K + "IsValid", Object=out))
    g.run("DecalComponent:SetFadeOut", target=out, StartDelay=v.f(g, "Subtract", A=p["Life"], B=p["Fade"]),
          Duration=p["Fade"], DestroyOwnerAfterFade=g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=p["On"])))
    g.run("DecalComponent:SetFadeScreenSize", target=out, NewFadeScreenSize=0.0)
    g.ret(Mark=out)

    # SmokePuff(At, N): Smoke.puff, eight puffs 2 cm out of the mark
    g, p = pp.function(bp, "SmokePuff", [("At", pp.VEC), ("N", pp.VEC)])
    ism = "InstancedStaticMeshComponent:"
    tiny = v.vec(g, 0.001, 0.001, 0.001)  # (the material lays the quad out)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    first = g.fork(pp.out(seq, "then_0"), g.y + 700)  # all of them once, unborn
    first.branch(first.op("Less_IntInt", A=first.pure(ism + "GetInstanceCount", target=first.get("Puff")), B=SMOKE["n"]))
    first.count(1, SMOKE["n"])
    first.run(ism + "AddInstance", target=first.get("Puff"), InstanceTransform=first.op(
        "MakeTransform", Location=p["At"], Scale=v.vec(first, 0.001, 0.001, 0.001)), bWorldSpace=True)
    g.set("SmokeUntil", v.f(g, "Add", A=g.get("SmokeT"), B=SMOKE["life"] + 0.1))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("Puff"), DataIndex=0, Value=g.get("SmokeT"))
    g.count(1, PER_PUFF)
    g.set("PuffI", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("PuffI"), B=1), B=SMOKE["n"]))
    g.set("Puffs", g.op("Add_IntInt", A=g.get("Puffs"), B=1))
    rnd = lambda lo, hi: g.op("RandomFloatInRange", Min=lo, Max=hi)  # noqa: E731
    rise = SMOKE["rise"] * 100
    vel = local_value(g, "V", pp.VEC, v.add(g, v.mul(g, p["N"], rnd(6.0, 11.0)), v.vec(g, rnd(-4.0, 4.0), rnd(-4.0, 4.0), rnd(rise * .6, rise * 1.2))))
    g.run(ism + "UpdateInstanceTransform", target=g.get("Puff"), InstanceIndex=g.get("PuffI"), NewInstanceTransform=g.op(
        "MakeTransform", Location=v.add(g, p["At"], v.mul(g, p["N"], 2.0)), Scale=tiny), bWorldSpace=True,
        bMarkRenderStateDirty=False, bTeleport=True)
    parts = g.node_of("KismetMathLibrary:BreakVector", InVec=vel)
    data = (pp.out(parts, "X"), pp.out(parts, "Y"), pp.out(parts, "Z"), g.get("SmokeT"),
            rnd(SMOKE["life"] * .6, SMOKE["life"]))
    for k, value in enumerate(data):
        g.run(ism + "SetCustomDataValue", target=g.get("Puff"), InstanceIndex=g.get("PuffI"), CustomDataIndex=k, CustomDataValue=value,
              bMarkRenderStateDirty=k == len(data) - 1)

    # SmokeFrame(Dt): Smoke.update's clock, while puffs live (also once the saber is out of the hand)
    g, p = pp.function(bp, "SmokeFrame", [("Dt", pp.REAL)])
    g.set("SmokeT", v.f(g, "Add", A=g.get("SmokeT"), B=p["Dt"]))
    g.branch(g.op("Less_DoubleDouble", A=g.get("SmokeT"), B=g.get("SmokeUntil")))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("Puff"), DataIndex=0, Value=g.get("SmokeT"))

    # BurnCheck(): Saber.burnCheck
    g, _ = pp.function(bp, "BurnCheck")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", camera))
    tip = local_value(g, "Tip", pp.VEC, g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Saber")), Location=g.get("TipLocal")))
    # #3246: a standing coffee cup on the blade's line breaks first (Marks.hit { weapon: 'saber' } -> Breaker.smash); #3240: a
    # glass, a bottle or the jug too (BP_LundenNerf.ShotCup with ShotSaber: slower shards, BREAK.saberBonus points)
    no_nerf = g.branch(g.pure(K + "IsValid", Object=g.get("Nerf")))
    g.set("ShotFrom", eye, nerf_cp, g.get("Nerf"))
    g.set("ShotTo", tip, nerf_cp, g.get("Nerf"))
    g.set("ShotSaber", True, nerf_cp, g.get("Nerf"))
    g.run(nerf_cp + ":ShotCup", target=g.get("Nerf"))
    g.set("ShotSaber", False, nerf_cp, g.get("Nerf"))
    hit_cup = g.branch(g.op("Not_PreBool", A=g.get("ShotBroke", nerf_cp, g.get("Nerf"))))
    g.fork(hit_cup, g.y + 300).ret()
    after_cup = g.named("Utilities|FlowControl|Sequence")
    g.step(after_cup, exec_out="then_0")
    pp.link(no_nerf, pp.inp(after_cup, "execute"))

    node = g.node_of(K + "LineTraceSingle", Start=eye, End=tip, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=g.get("BurnIgnore"), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    g.branch(pp.out(node, "ReturnValue"))
    at = local_value(g, "At", pp.VEC, pp.out(hit, "ImpactPoint"))
    n = local_value(g, "N", pp.VEC, pp.out(hit, "ImpactNormal"))
    met = local_value(g, "Met", obj_t, pp.out(hit, "HitActor"))
    g.branch(g.pure(K + "IsValid", Object=met))
    on_target = local_value(g, "IsTarget", pp.BOOL, g.pure(base + "OnTarget", result="Yes", Actor=met))
    g.branch(g.op("BooleanOR", A=on_target,
                  B=g.op("NotEqual_ByteByte", B=2,  # (EComponentMobility::Movable: marks.js `moving`, target exempted)
                         A=g.get("Mobility", "/Script/Engine.SceneComponent", g.pure("Actor:K2_GetRootComponent", target=met)))))
    now = local_value(g, "Now", pp.REAL, g.pure("GameplayStatics:GetTimeSeconds"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.get("LastMarkT")), B=EVERY))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("VSize", A=v.sub(g, at, g.get("LastMarkAt"))), B=GAP * 100))
    if not g.g.add_local_variable("Ride", obj_t, ""):
        raise RuntimeError("Could not add the local Ride")
    not_tgt = g.branch(on_target)
    setter = g.at(g.g.add_set_local_variable_node("Ride"))
    g.step(setter)
    pp.feed(setter, "Ride", g.get("TargetRoot", nerf_cp, g.get("Nerf")))
    after_ride = g.named("Utilities|FlowControl|Sequence")
    g.step(after_ride, exec_out="then_0")
    pp.link(not_tgt, pp.inp(after_ride, "execute"))
    ride_pin = pp.out(g.at(g.g.add_get_local_variable_node("Ride")), "Ride")
    burn_mark = local_value(g, "BurnMark", decal_t, pp.out(g.node_of(
        base + "BurnDecal", Material=g.get("BurnMaterial"), At=at, Normal=n, Size=BURN["size"] * 100,
        Life=BURN["life"], Fade=FADE, On=ride_pin), "Mark"))
    hot_mark = local_value(g, "HotMark", decal_t, pp.out(g.node_of(
        base + "BurnDecal", Material=g.get("HotMaterial"), At=at, Normal=n, Size=GLOW["size"] * 100,
        Life=GLOW["life"], Fade=GLOW["life"], On=ride_pin), "Mark"))
    g.set("LastBurn", burn_mark)
    g.set("LastMarkT", now)
    g.set("LastMarkAt", at)
    g.set("Burns", g.op("Add_IntInt", A=g.get("Burns"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("SizzleSound"), Location=at, VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))
    g.run(base + "SmokePuff", At=at, N=n)  # (Marks.burn: this.smoke.puff(hit.point, hit.normal))
    g.run(base + "CountStat", Key="cuts", Amount=1)  # (main.js: saber.onBurn = () => bump('cuts'))
    # #179, #3246: a cut on the target scores (Target.hit) and its decals ride with TargetRoot (Marks.dropUnder)
    g.branch(on_target)
    marks = local_value(g, "TargetBurns", pp.array(decal_t), g.get("TargetMarks", nerf_cp, g.get("Nerf")))
    g.run(A + "Array_Add", TargetArray=marks, NewItem=burn_mark)
    g.run(A + "Array_Add", TargetArray=marks, NewItem=hot_mark)
    g.set("TargetMarks", marks, nerf_cp, g.get("Nerf"))
    g.run(nerf_cp + ":HitTarget", target=g.get("Nerf"), P=at, From=eye)

    # BurnFrame(Dt): Saber.tick's contact check
    g, p = pp.function(bp, "BurnFrame", [("Dt", pp.REAL)])
    g.set("TouchT", v.f(g, "Subtract", A=g.get("TouchT"), B=p["Dt"]))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("BladeScale"), B=0.999))
    g.branch(g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("SwingT"), B=0), B=g.op("LessEqual_DoubleDouble", A=g.get("TouchT"), B=0)))
    g.set("TouchT", TOUCH_EVERY)
    g.run(base + "BurnCheck")
