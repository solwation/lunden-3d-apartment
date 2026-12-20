"""#3063: the three star wands' magic in BP_LundenNerf (src/toys.js Wand / Sparkles, src/marks.js Marks.magic; build_nerf.py).

The wands are carry things of the l1007 zone (export-home-things.js: furn_wand_0..2, their hooks furn_wand_hook_0..2), so
the hand takes, carries and hangs them back like the blasters. BP_LundenNerf.FireHeld answers a click / the pad's RT with
a wand in the hand (Wave, Wand.onUse after Holdable.use): within TOYS.wands.cooldown nothing new, else
  - Burst: 18 sparkles (27 when the wave came from looking round fast) from the star in the wand's colour mixed with up to
    60 % white, each flying off at (+-0.6, 0..0.9, +-0.6) m/s, falling 0.6 m/s^2, living 0.6-1.2 s and fading over its
    last 0.5 s (Sparkles.burst / update). The web draws one additive Points cloud of 5 cm soft dots; here 80 small
    unlit additive spheres (a soft edge from the view angle), one dynamic material each.
  - the pling (sfx.pling) at a pitch 1-1.6: SW_LundenNerfPlingWand is sfx.pling(pos, 1) baked once, played with that
    pitch multiplier (so a higher pling is also a little shorter, where the web keeps its 0.35 s tones).
  - the wave: the wand's pose turns by (-0.7, 0, +0.4) x sin(pi k) rad (Wand.tick, k falling 3 per s) from its held pose.
  - the magic where the view points (TOYS.wands.reach m, a Visibility trace past the darts, the pawn, the blasters and
    the wands): MARKS.magic.stars star decals in the magic colours, the first at the hit, the others within
    MARKS.magic.spread m on the same surface (each found by a ray from the eye, a normal within 0.95); a star on the target
    rides with it and goes when it sinks; none on a thing that moves. Every hit counts `magic` (stats.js, the web's
    onMagic) and a hit on the target scores (Target.hit from the eye).
Looking round faster than TOYS.wands.swing rad/s with a wand in the hand waves it too (Holdable.update). Taking a wand
plings at 1.4, putting it away at 0.9 (Wand.onTake / onPut). The target rises while a wand is held (`hitsTarget`).
Not ported (#3245): the magic butterflies (marks.js Flutter), the cat's hiss (#288) and the glass a wand's magic breaks
(breaking.js, #3240).
"""
import math
import struct
import zlib

import unreal as u

import basket_flight as v
import player_parts as pp
from build_network_peers import local_value

A, K, S = "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetStringLibrary:"
BP = u.BlueprintEditorLibrary
SPARKS = 80  # (Sparkles: n)
SPARK_SIZE = 5.0  # cm (Sparkles: PointsMaterial size 0.05 m)
SPARK_GLOW = 4.0  # emissive scale of a spark (the web's additive, un-tonemapped dots burn out to white; *guess* for Unreal's exposure)
STAR_LOCAL = (0.0, 0.0, 33.0)  # cm in the wand's node: the star at model y 0.33 m (wandModel)
WAVE = (-0.7, 0.4)  # rad: Wand.tick's turn about the view's right and forward axes at the top of a wave
SWING_SECONDS = 1 / 3  # Wand.tick: wave falls dt * 3
STAR_DEPTH = 3.0  # cm: half the star decal's box along the normal (as the splashes)
TRANSCRIBED = {  # the web bodies this file transcribes (nerf-params.json bodies; build_nerf.params checks them)
    "Wand.onUse": "0dd161e7acc119acba84dbd8509ffb92b96f2646fbda9fcf312c63fde0a36cae",
    "Wand.tick": "be8901587aca67e54611d382c539d66704ffd2f511bc797ee9d5e8b3d172edab",
    "Wand.onTake": "7f7ad4a69c3a8263ec9fccd5a8b3f92563b5c8586bd11fde1a68e67b49dd1e27",
    "Sparkles.constructor": "631da27d66380f56278985992aa29edfe2cc6be764fe329fd9d870c210d43c64",
    "Sparkles.burst": "5d56988eaa589bc2eaf496b90bd46215b394dcd738289afe8ee16b7b5c8c70e5",
    "Sparkles.update": "540c073efaff6d619bee433f768dd95a20600343ee3860b9e2ce8a92e79e1241",
    "Marks.magic": "5f92244e2b879d352ed737f48ad1f668cd74a7551d83cebd89c43034baac808b",
}


def variables(snd, obj, colour, decal):
    return {
        "WandTags": pp.array(pp.NAME), "Wands": pp.array(obj), "WandColors": pp.array(colour), "WandSwing": pp.REAL,
        "WandCooldown": pp.REAL, "WandReach": pp.REAL, "LastWave": pp.REAL, "WaveK": pp.REAL, "WaveActor": obj,
        "WaveBase": pp.ROT, "HeldWand": obj, "LastYaw": pp.REAL, "LastPitch": pp.REAL, "StarLocal": pp.VEC,
        "SparkActors": pp.array(obj), "SparkPos": pp.array(pp.VEC), "SparkVel": pp.array(pp.VEC), "SparkLife": pp.array(pp.REAL),
        "SparkCol": pp.array(colour), "SparkMids": pp.array(BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())),
        "SparkNext": pp.INT, "SparkGlow": pp.REAL, "StarMaterial": BP.get_object_reference_type(u.MaterialInterface.static_class()),
        "StarSize": pp.REAL, "StarLife": pp.REAL, "MagicStars": pp.INT, "MagicSpread": pp.REAL, "MagicColors": pp.array(colour),
        "PlingWandSound": snd, "StarMark": decal,
        # test log
        "Waved": pp.INT, "Sparkled": pp.INT, "Magics": pp.INT, "StarsMade": pp.INT, "WandPlings": pp.INT, "LastPlingPitch": pp.REAL,
    }


# ---------- assets ----------

def star_png(path, n=64):
    """src/marks.js TEXTURES.star: a soft white disc (alpha 0.5 at the centre to 0 at the edge) under a white five-pointed
    star (points 0.42 n out, notches 0.17 n, the first point up); 4x4 supersampled."""
    pts = []
    for i in range(10):
        r, a = (0.17 if i % 2 else 0.42) * n, (i / 10) * math.pi * 2 - math.pi / 2
        pts.append((n / 2 + math.cos(a) * r, n / 2 + math.sin(a) * r))

    def inside(x, y):
        c = False
        for i in range(10):
            (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 10]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c
    rows = []
    for y in range(n):
        row = bytearray([0])
        for x in range(n):
            cover = sum(inside(x + (i + .5) / 4, y + (j + .5) / 4) for i in range(4) for j in range(4)) / 16
            d = math.hypot(x + .5 - n / 2, y + .5 - n / 2) / (n / 2)
            blob = max(0.0, 0.5 * (1 - d))
            row += bytes((255, 255, 255, round(255 * (cover + (1 - cover) * blob))))
        rows.append(bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def star_material(path, texture_path, staging, import_file, save, flag, stamp):
    """A deferred decal: the star's alpha in the parameter Color, lit by its own colour as the web's unlit MeshBasicMaterial
    (BaseColor and Emissive), faded by the decal's lifetime."""
    ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if mat and ASSETS.get_metadata_tag(mat, flag) == stamp:
        return mat
    folder, name = texture_path.rsplit("/", 1)
    png = staging / (name + ".png")
    star_png(png)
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
    colour = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -600, -250)
    colour.set_editor_property("parameter_name", "Color")
    colour.set_editor_property("default_value", u.LinearColor(1, 0.2, 0.6, 1))
    MEL.connect_material_property(colour, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    glow = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -250, -150)
    MEL.connect_material_expressions(colour, "RGB", glow, "A")
    glow.set_editor_property("const_b", 0.6)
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


def spark_material(path, save, flag, stamp):
    """Unlit, additive: Color (brightness in it) x a soft edge from the view angle (1 - Fresnel), as the web's soft dot."""
    ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if mat and ASSETS.get_metadata_tag(mat, flag) == stamp:
        return mat
    folder = path.rsplit("/", 1)[0]
    if mat is None:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit("/", 1)[1], folder, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    colour = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -700, -200)
    colour.set_editor_property("parameter_name", "Color")
    colour.set_editor_property("default_value", u.LinearColor(0, 0, 0, 1))
    fresnel = MEL.create_material_expression(mat, u.MaterialExpressionFresnel, -700, 100)
    fresnel.set_editor_property("exponent", 1.5)
    soft = MEL.create_material_expression(mat, u.MaterialExpressionOneMinus, -450, 100)
    MEL.connect_material_expressions(fresnel, "", soft, "")
    lit = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -250, 0)
    MEL.connect_material_expressions(colour, "RGB", lit, "A")
    MEL.connect_material_expressions(soft, "", lit, "B")
    MEL.connect_material_property(lit, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    ASSETS.set_metadata_tag(mat, flag, stamp)
    save(mat)
    return mat


# ---------- graphs ----------

def _play(g, sound, at, pitch):
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get(sound), Location=at, VolumeMultiplier=g.get("Volume"),
          PitchMultiplier=pitch, AttenuationSettings=g.get("Attenuation"))


def _hand_held(g):
    """The local player's held actor (None when the hand is empty) in the local Now, set in this chain."""
    hand_path = "/Game/Lunden/Player/BPC_LundenHand"
    actor = pp.BP.get_object_reference_type(u.Actor.static_class())
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(hand_path))
    typed = pp.cast_component(g, hand, hand_path)
    now = local_value(g, "Now", actor, g.get("HeldActor", pp.class_path(hand_path), typed))
    empty = g.named("Utilities|FlowControl|Sequence")
    g.step(empty, exec_out="then_1")
    e = g.fork(pp.out(empty, "then_0"), g.y + 300)
    e.branch(e.op("Less_IntInt", A=e.get("Held", pp.class_path(hand_path), typed), B=0))
    setter = e.at(e.g.add_set_local_variable_node("Now"))
    e.step(setter)
    return pp.out(g.at(g.g.add_get_local_variable_node("Now")), "Now")


def graphs(bp, base, decal_ref):
    # FindWands: the exported wands by their carry ids (their level streams in after BeginPlay)
    g, _ = pp.function(bp, "FindWands")
    g.run(A + "Array_Clear", TargetArray=g.get("Wands"))
    tag, _, done = g.loop(g.get("WandTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=tag, result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=found), B=0))
    g.run(A + "Array_Add", TargetArray=g.get("Wands"), NewItem=g.item(found, 0))

    # SparkBegin: one dynamic material per spark
    g, _ = pp.function(bp, "SparkBegin")
    g.run(A + "Array_Clear", TargetArray=g.get("SparkMids"))
    spark, _, done = g.loop(g.get("SparkActors"))
    mesh = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", g.cast(spark, ["CastToStaticMeshActor"], u.Actor.static_class(), u.StaticMeshActor.static_class()))
    mid = g.node_of("PrimitiveComponent:CreateDynamicMaterialInstance", target=mesh, ElementIndex=0)
    g.run(A + "Array_Add", TargetArray=g.get("SparkMids"), NewItem=pp.out(mid, "ReturnValue"))
    t = g.fork(done, g.y + 300)
    _, i, fin = t.loop(t.get("SparkActors"))
    t.run(A + "Array_Add", TargetArray=t.get("SparkPos"), NewItem=t.op("MakeVector"))
    t.run(A + "Array_Add", TargetArray=t.get("SparkVel"), NewItem=t.op("MakeVector"))
    t.run(A + "Array_Add", TargetArray=t.get("SparkLife"), NewItem=0.0)
    t.run(A + "Array_Add", TargetArray=t.get("SparkCol"), NewItem=t.op("MakeColor", R=0, G=0, B=0, A=1))

    # Burst(At, Color, K): Sparkles.burst
    g, p = pp.function(bp, "Burst", [("At", pp.VEC), ("Color", pp.BP.get_struct_type(u.LinearColor.static_struct())), ("K", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("SparkMids")), B=0))
    last = g.op("Subtract_IntInt", A=g.op("FCeil", A=v.f(g, "Multiply", A=18, B=p["K"])), B=1)
    _, done = g.count(0, last)
    slot = local_value(g, "Slot", pp.INT, g.op("Percent_IntInt", A=g.get("SparkNext"), B=g.pure(A + "Array_Length", TargetArray=g.get("SparkActors"))))
    g.set("SparkNext", g.op("Add_IntInt", A=g.get("SparkNext"), B=1))
    rnd = lambda: g.op("RandomFloat")  # noqa: E731
    g.run(A + "Array_Set", TargetArray=g.get("SparkPos"), Index=slot, Item=p["At"], bSizeToFit=False)
    vel = v.vec(g, v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=120.0), v.f(g, "Multiply", A=v.f(g, "Subtract", A=rnd(), B=0.5), B=120.0),
                v.f(g, "Multiply", A=rnd(), B=90.0))
    g.run(A + "Array_Set", TargetArray=g.get("SparkVel"), Index=slot, Item=vel, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("SparkLife"), Index=slot, Item=v.f(g, "Add", A=0.6, B=v.f(g, "Multiply", A=rnd(), B=0.6)), bSizeToFit=False)
    mix = g.op("LinearColorLerp", A=p["Color"], B=g.op("MakeColor", R=1, G=1, B=1, A=1), Alpha=v.f(g, "Multiply", A=rnd(), B=0.6))
    g.run(A + "Array_Set", TargetArray=g.get("SparkCol"), Index=slot, Item=mix, bSizeToFit=False)
    g.set("Sparkled", g.op("Add_IntInt", A=g.get("Sparkled"), B=1))

    # SparkStep(Dt): Sparkles.update
    g, p = pp.function(bp, "SparkStep", [("Dt", pp.REAL)])
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("SparkMids")),
                  B=g.pure(A + "Array_Length", TargetArray=g.get("SparkActors"))))
    spark, i, done = g.loop(g.get("SparkActors"))
    life = g.item(g.get("SparkLife"), i)
    alive = g.branch(g.op("Greater_DoubleDouble", A=life, B=0))
    left = local_value(g, "Left", pp.REAL, v.f(g, "Subtract", A=life, B=p["Dt"]))
    g.run(A + "Array_Set", TargetArray=g.get("SparkLife"), Index=i, Item=left, bSizeToFit=False)
    vel = local_value(g, "Vel", pp.VEC, v.sub(g, g.item(g.get("SparkVel"), i), v.vec(g, 0, 0, v.f(g, "Multiply", A=60.0, B=p["Dt"]))))
    g.run(A + "Array_Set", TargetArray=g.get("SparkVel"), Index=i, Item=vel, bSizeToFit=False)
    pos = local_value(g, "Pos", pp.VEC, v.add(g, g.item(g.get("SparkPos"), i), v.mul(g, vel, p["Dt"])))
    g.run(A + "Array_Set", TargetArray=g.get("SparkPos"), Index=i, Item=pos, bSizeToFit=False)
    b = g.op("FClamp", Value=v.f(g, "Multiply", A=left, B=2.0), Min=0, Max=1)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.item(g.get("SparkMids"), i), ParameterName="Color",
          Value=g.op("Multiply_LinearColorFloat", A=g.item(g.get("SparkCol"), i), B=v.f(g, "Multiply", A=b, B=g.get("SparkGlow"))))
    g.run("Actor:K2_SetActorLocation", target=spark, NewLocation=pos, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", target=spark, bNewHidden=g.op("LessEqual_DoubleDouble", A=left, B=0))
    dead = g.fork(alive, g.y + 300)
    dead.run("Actor:SetActorHiddenInGame", target=spark, bNewHidden=True)

    # Star(Point, Normal, Color, On) -> Mark: Marks.add('star', …): a decal of StarSize x 0.75-1.25, turned at random,
    # for StarLife s, faded over the last SplashFade s; in the same pool of MaxMarks as the splashes; On: a target part
    g, p = pp.function(bp, "Star", [("Point", pp.VEC), ("Normal", pp.VEC), ("Color", pp.BP.get_struct_type(u.LinearColor.static_struct())),
                                    ("On", pp.BP.get_object_reference_type(u.Actor.static_class()))], [("Mark", decal_ref)])
    room = g.branch(g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Marks")), B=g.get("MaxMarks")))
    oldest = g.item(g.get("Marks"), 0)
    gone = g.branch(g.pure(K + "IsValid", Object=oldest))
    g.run("ActorComponent:K2_DestroyComponent", target=oldest)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    pp.link(gone, pp.inp(seq, "execute"))
    g.run(A + "Array_Remove", TargetArray=g.get("Marks"), IndexToRemove=0)
    seq2 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq2, exec_out="then_0")
    pp.link(room, pp.inp(seq2, "execute"))
    size = local_value(g, "Side", pp.REAL, v.f(g, "Multiply", A=g.get("StarSize"), B=v.f(g, "Add", A=0.75, B=v.f(g, "Multiply", A=g.op("RandomFloat"), B=0.5))))
    turn = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=g.op("RandomFloat"), B=360), Pitch=0, Yaw=0),
                B=g.op("MakeRotFromX", X=v.mul(g, p["Normal"], -1)))
    mid = local_value(g, "Tint", BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class()),
                      g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=g.get("StarMaterial")))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=mid, ParameterName="Color", Value=p["Color"])
    extent = v.vec(g, STAR_DEPTH, v.f(g, "Multiply", A=size, B=0.5), v.f(g, "Multiply", A=size, B=0.5))
    free = g.branch(g.pure(K + "IsValid", Object=p["On"]))
    riding = g.node_of("GameplayStatics:SpawnDecalAttached", DecalMaterial=mid, DecalSize=extent,
                       AttachToComponent=g.pure("Actor:K2_GetRootComponent", target=p["On"]), Location=p["Point"],
                       Rotation=turn, LocationType="KeepWorldPosition", LifeSpan=0)
    g.set("StarMark", pp.out(riding, "ReturnValue"))
    tail = g.named("Utilities|FlowControl|Sequence")
    g.step(tail, exec_out="then_0")
    f = g.fork(free, g.y + 300)
    loose = f.node_of("GameplayStatics:SpawnDecalAtLocation", DecalMaterial=mid, DecalSize=extent, Location=p["Point"], Rotation=turn, LifeSpan=0)
    f.set("StarMark", pp.out(loose, "ReturnValue"))
    pp.link(f.exec, pp.inp(tail, "execute"))
    out = g.get("StarMark")
    g.branch(g.pure(K + "IsValid", Object=out))
    g.run("DecalComponent:SetFadeOut", target=out, StartDelay=v.f(g, "Subtract", A=g.get("StarLife"), B=g.get("SplashFade")),
          Duration=g.get("SplashFade"), DestroyOwnerAfterFade=False)
    g.run("DecalComponent:SetFadeScreenSize", target=out, NewFadeScreenSize=0.0)
    g.run(A + "Array_Add", TargetArray=g.get("Marks"), NewItem=out)
    g.set("StarsMade", g.op("Add_IntInt", A=g.get("StarsMade"), B=1))
    g.ret(Mark=out)

    # StarOn(Point, Normal, Actor): a star where a ray met Actor: riding with the target, none on a thing that moves
    g, p = pp.function(bp, "StarOn", [("Point", pp.VEC), ("Normal", pp.VEC), ("Actor", pp.BP.get_object_reference_type(u.Actor.static_class()))])
    g.branch(g.pure(K + "IsValid", Object=p["Actor"]))
    colours = g.get("MagicColors")
    colour = local_value(g, "Hue", pp.BP.get_struct_type(u.LinearColor.static_struct()),
                         g.item(colours, g.op("RandomIntegerInRange", Min=0, Max=g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=colours), B=1))))
    target = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("TargetParts"), ItemToFind=p["Actor"]))
    node = g.node_of(base + "Star", Point=p["Point"], Normal=p["Normal"], Color=colour, On=g.get("TargetRoot"))
    g.run(A + "Array_Add", TargetArray=g.get("TargetMarks"), NewItem=pp.out(node, "Mark"))
    o = g.fork(target, g.y + 300)
    o.branch(o.op("NotEqual_ByteByte", B=2,  # (EComponentMobility::Movable: marks.js `moving`)
                  A=o.get("Mobility", "/Script/Engine.SceneComponent", o.pure("Actor:K2_GetRootComponent", target=p["Actor"]))))
    o.run(base + "Star", Point=p["Point"], Normal=p["Normal"], Color=colour, On=None)

    # Magic(Eye, Dir): Wand.onUse's ray and Marks.magic's stars; `magic` counted, the target scored
    g, p = pp.function(bp, "Magic", [("Eye", pp.VEC), ("Dir", pp.VEC)])
    skip = local_value(g, "Skip", pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())), g.get("Ignore"))
    g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.get("Wands"))
    node = g.node_of(K + "LineTraceSingle", Start=p["Eye"], End=v.add(g, p["Eye"], v.mul(g, p["Dir"], g.get("WandReach"))),
                     TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=skip, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    g.branch(pp.out(node, "ReturnValue"))
    at = local_value(g, "At", pp.VEC, pp.out(hit, "ImpactPoint"))
    n = local_value(g, "N", pp.VEC, pp.out(hit, "ImpactNormal"))
    actor = local_value(g, "Met", pp.BP.get_object_reference_type(u.Actor.static_class()), pp.out(hit, "HitActor"))
    up = g.op("Greater_DoubleDouble", A=g.op("Abs", A=v.brk(g, n)[2]), B=0.9)
    t1 = local_value(g, "T1", pp.VEC, g.op("Normal", A=g.op("Cross_VectorVector", A=n, B=g.op("SelectVector", A=v.vec(g, 1, 0, 0), B=v.vec(g, 0, 0, 1), bPickA=up)), Tolerance=1e-8))
    t2 = local_value(g, "T2", pp.VEC, g.op("Cross_VectorVector", A=n, B=t1))
    g.run(base + "StarOn", Point=at, Normal=n, Actor=actor)
    _, done = g.count(1, g.op("Subtract_IntInt", A=g.get("MagicStars"), B=1))
    a = local_value(g, "Ang", pp.REAL, v.f(g, "Multiply", A=g.op("RandomFloat"), B=2 * math.pi))
    r = local_value(g, "Rad", pp.REAL, v.f(g, "Multiply", A=g.get("MagicSpread"), B=g.op("Sqrt", A=g.op("RandomFloat"))))
    aim = local_value(g, "Aim", pp.VEC, v.add(g, at, v.add(g, v.mul(g, t1, v.f(g, "Multiply", A=g.op("Cos", A=a), B=r)),
                                                            v.mul(g, t2, v.f(g, "Multiply", A=g.op("Sin", A=a), B=r)))))
    end = v.add(g, aim, v.mul(g, g.op("Normal", A=v.sub(g, aim, p["Eye"]), Tolerance=1e-8), 5.0))
    node2 = g.node_of(K + "LineTraceSingle", Start=p["Eye"], End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                      ActorsToIgnore=skip, bIgnoreSelf=True)
    hit2 = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node2, "OutHit"))
    g.branch(pp.out(node2, "ReturnValue"))
    g.branch(g.op("Greater_DoubleDouble", A=v.dot(g, pp.out(hit2, "ImpactNormal"), n), B=0.95))
    g.run(base + "StarOn", Point=pp.out(hit2, "ImpactPoint"), Normal=pp.out(hit2, "ImpactNormal"), Actor=pp.out(hit2, "HitActor"))
    t = g.fork(done, g.y + 400)
    t.set("Magics", t.op("Add_IntInt", A=t.get("Magics"), B=1))
    t.run(base + "CountStat", Key="magic", Amount=1)  # (main.js: wd.onMagic = () => bump('magic'))
    t.branch(t.pure(A + "Array_Contains", TargetArray=t.get("TargetParts"), ItemToFind=actor))
    t.run(base + "HitTarget", P=at, From=p["Eye"])  # (magic on the target scores too, #179)

    # Wave(Held, Speed) -> Used: Holdable.use (the cooldown) and Wand.onUse
    g, p = pp.function(bp, "Wave", [("Held", pp.BP.get_object_reference_type(u.Actor.static_class())), ("Speed", pp.REAL)], [("Used", pp.BOOL)])
    now = g.pure("GameplayStatics:GetTimeSeconds")
    ready = g.branch(g.op("GreaterEqual_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.get("LastWave")), B=g.get("WandCooldown")))
    g.fork(ready, g.y + 300).ret(Used=True)
    g.set("LastWave", now)
    g.set("Waved", g.op("Add_IntInt", A=g.get("Waved"), B=1))
    star = local_value(g, "Tip", pp.VEC, g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=p["Held"]), Location=g.get("StarLocal")))
    which = g.op("Max", A=0, B=g.pure(A + "Array_Find", TargetArray=g.get("Wands"), ItemToFind=p["Held"]))
    colour = g.item(g.get("WandColors"), g.op("Min", A=which, B=g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("WandColors")), B=1)))
    g.run(base + "Burst", At=star, Color=colour, K=g.op("SelectFloat", A=1.5, B=1.0, bPickA=g.op("Greater_DoubleDouble", A=p["Speed"], B=0)))
    pitch = local_value(g, "Tone", pp.REAL, v.f(g, "Add", A=1.0, B=v.f(g, "Multiply", A=g.op("RandomFloat"), B=0.6)))
    _play(g, "PlingWandSound", star, pitch)
    g.set("LastPlingPitch", pitch)
    # the wave (Wand.tick), from the pose the hand gave it
    same = g.branch(g.op("Not_PreBool", A=g.op("EqualEqual_ObjectObject", A=g.get("WaveActor"), B=p["Held"])))
    g.set("WaveActor", p["Held"])
    g.set("WaveBase", g.get("RelativeRotation", "/Script/Engine.SceneComponent", g.pure("Actor:K2_GetRootComponent", target=p["Held"])))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(same, pp.inp(join, "execute"))
    g.set("WaveK", 1.0)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.run(base + "Magic", Eye=g.pure("PlayerCameraManager:GetCameraLocation", camera),
          Dir=g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", camera)))
    g.ret(Used=True)

    # WandFrame(Dt): the sparkles, the wave, a fast look, the take / put plings
    g, p = pp.function(bp, "WandFrame", [("Dt", pp.REAL)])
    few = g.op("Less_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Wands")), B=g.pure(A + "Array_Length", TargetArray=g.get("WandTags")))
    found = g.branch(few)
    look = g.fork(found, g.y + 250)  # (all found: on)
    g.run(base + "FindWands")
    g.run(A + "Array_Append", TargetArray=g.get("Ignore"), SourceArray=g.get("Wands"))
    rejoin = g.named("Utilities|FlowControl|Sequence")
    g.step(rejoin, exec_out="then_0")
    pp.link(look.exec, pp.inp(rejoin, "execute"))
    g.run(base + "SparkStep", Dt=p["Dt"])
    g.set("WaveK", g.op("FMax", A=0, B=v.f(g, "Subtract", A=g.get("WaveK"), B=v.f(g, "Divide", A=p["Dt"], B=SWING_SECONDS))))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    w = g.fork(pp.out(seq, "then_0"), g.y + 300)
    w.branch(w.pure(K + "IsValid", Object=w.get("WaveActor")))
    w.branch(w.pure(K + "IsValid", Object=w.pure("Actor:GetAttachParentActor", target=w.get("WaveActor"))))
    k = w.op("Sin", A=v.f(w, "Multiply", A=w.get("WaveK"), B=math.pi))
    delta = w.op("MakeRotator", Roll=v.f(w, "Multiply", A=k, B=math.degrees(WAVE[1])), Pitch=v.f(w, "Multiply", A=k, B=math.degrees(WAVE[0])), Yaw=0)
    w.run("SceneComponent:K2_SetRelativeRotation", w.pure("Actor:K2_GetRootComponent", target=w.get("WaveActor")),
          NewRotation=w.op("ComposeRotators", A=w.get("WaveBase"), B=delta), bSweep=False, bTeleport=True)  # (the turn in the view's axes, after the held pose)
    # what the hand holds now
    held = _hand_held(g)
    wand = local_value(g, "IsWand", pp.BOOL, g.pure(A + "Array_Contains", TargetArray=g.get("Wands"), ItemToFind=held))
    changed = g.named("Utilities|FlowControl|Sequence")
    g.step(changed, exec_out="then_1")
    c = g.fork(pp.out(changed, "then_0"), g.y + 600)
    c.branch(c.op("Not_PreBool", A=c.op("EqualEqual_ObjectObject", A=c.get("HeldWand"), B=held)))
    put = c.named("Utilities|FlowControl|Sequence")
    c.step(put, exec_out="then_1")
    pb = c.fork(pp.out(put, "then_0"), c.y + 300)
    pb.branch(pb.pure(K + "IsValid", Object=pb.get("HeldWand")))
    _play(pb, "PlingWandSound", pb.pure("Actor:K2_GetActorLocation", target=pb.get("HeldWand")), 0.9)  # (Wand.onPut)
    pb.set("WandPlings", pb.op("Add_IntInt", A=pb.get("WandPlings"), B=1))
    take = c.branch(wand)
    _play(c, "PlingWandSound", c.pure("Actor:K2_GetActorLocation", target=held), 1.4)  # (Wand.onTake)
    c.set("WandPlings", c.op("Add_IntInt", A=c.get("WandPlings"), B=1))
    c.set("HeldWand", held)
    c.fork(take, c.y + 300).set("HeldWand", None)
    # a fast look waves it (Holdable.update: hypot(d yaw, d pitch) / dt over TOYS.wands.swing rad/s)
    rot = g.pure("PlayerCameraManager:GetCameraRotation", g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    br = g.node_of("KismetMathLibrary:BreakRotator", InRot=rot)
    yaw, pitch = local_value(g, "Yaw", pp.REAL, pp.out(br, "Yaw")), local_value(g, "Pitch", pp.REAL, pp.out(br, "Pitch"))
    turn = g.op("NormalizeAxis", Angle=v.f(g, "Subtract", A=yaw, B=g.get("LastYaw")))
    speed = local_value(g, "Spin", pp.REAL, v.f(g, "Divide", A=v.f(g, "Multiply", A=g.op("Sqrt", A=v.f(g, "Add", A=g.op("Square", A=turn),
                                                                     B=g.op("Square", A=v.f(g, "Subtract", A=pitch, B=g.get("LastPitch"))))), B=math.pi / 180),
                                                    B=g.op("FMax", A=p["Dt"], B=1e-4)))
    g.set("LastYaw", yaw)
    g.set("LastPitch", pitch)
    g.branch(wand)
    g.branch(g.op("Greater_DoubleDouble", A=p["Dt"], B=0))
    g.branch(g.op("Greater_DoubleDouble", A=speed, B=g.get("WandSwing")))
    g.run(base + "Wave", Held=held, Speed=speed)


def install(actors, mesh_actor, spark_mat, tag):
    """The sparkles' pool: SPARKS small unlit spheres, hidden until a burst."""
    sparks = []
    for i in range(SPARKS):
        a = mesh_actor(actors, "sphere", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [SPARK_SIZE] * 3, 0xffffff, f"Wand spark {i}", [tag], mat=spark_mat)
        a.set_actor_hidden_in_game(True)
        a.static_mesh_component.set_editor_property("cast_shadow", False)
        sparks.append(a)
    return sparks
