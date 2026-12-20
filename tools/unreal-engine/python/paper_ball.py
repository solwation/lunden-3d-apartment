"""#3068: a drawing thrown away (src/paperball.js PaperBalls, #177) as BP_LundenPaperBall, built by build_drawings.py.

BPC_LundenDrawings.ThrowPoster (drawing_hand.py) spawns one actor per thrown drawing and calls `Throw(Picture)`:
  - crumple (PaperBalls.update, CRUMPLE = 0.6 s): the actor rides on the camera at the web's hand (0.02, -0.12, -0.45) m;
    the sheet (D.w x D.h x 0.6) shrinks and twists by the smoothstep e while the lumpy ball with the drawing's picture
    grows from 0.01 to 1, turning (e * 4, e * 3, 0) rad;
  - launch (PaperBalls.launch): off the camera at the ball's place, along the view at DRAWING.throwSpeed m/s plus 1.6 m/s
    up, spinning at a random +-4 rad/s about each axis;
  - fly (PaperBalls.fly): gravity 9.8 m/s2; the horizontal step stops at the first surface it crosses that stops the
    player (a trace with the Pawn profile: the web's collision segments are the player's walls and fixed furniture), which
    sends it back mirrored at 0.35 of the speed; on the floor under it (the web's player.groundAt; here a Pawn-profile
    trace down) it bounces at most three times while it falls
    faster than 0.6 m/s (vertical x -0.38, horizontal x 0.55, spin halved, sfx.ballBounce at min(1, vy / 4)), then lies;
  - after DRAWING.ballSeconds it shrinks away over the last second and is gone. Balls are not saved, as on the web.
Sounds: sfx.crumple when the throw starts and sfx.ballBounce, baked from src/audio.js (lift_audio.Mix), and sfx.paper for
the reading panel (drawing_hand.py OpenPoster).

Deviation: one lumpy mesh for every ball (the web seeds each ball's lumps afresh); each ball still lands turned its own way.
"""
import math
from pathlib import Path
import random

import unreal as u

import player_parts as pp
from lift_audio import Mix, write

ROOT = "/Game/Lunden/Drawings"
BALL = ROOT + "/BP_LundenPaperBall"
MESH = ROOT + "/SM_LundenPaperBall"
MATERIAL = ROOT + "/M_LundenPaperBall"
SOUNDS = {"Crumple": ROOT + "/SW_LundenPaperCrumple", "Bounce": ROOT + "/SW_LundenPaperBounce",
          "Paper": ROOT + "/SW_LundenPaperRustle"}
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenWindowWind"  # (window_audio.py: the web panner's inverse model, ref 1.2 m)
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
ASSETS = u.EditorAssetLibrary
S, K = "KismetStringLibrary:", "KismetSystemLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))

# src/paperball.js and src/config.js DRAWING (metres there, centimetres here)
CRUMPLE = 0.6  # s
GRAVITY = 980.0  # G = 9.8 m/s2
RADIUS = 4.5  # R = 0.045 m
THROW = 450.0  # DRAWING.throwSpeed 4.5 m/s
LIFT = 160.0  # + 1.6 m/s up
SPIN = 4.0  # rad/s, each axis random in +-4
SECONDS = 180.0  # DRAWING.ballSeconds
SHEET = (42.0 * 0.6, 29.7 * 0.6)  # PlaneGeometry(D.w * 0.6, D.h * 0.6)
HAND = (45.0, 2.0, -12.0)  # hand.position (0.02, -0.12, -0.45) m in the camera's X forward frame
STEP_UP = 45.0  # PLAYER.stepUp 0.45 m
WALL_KEEP, BOUNCE_UP, BOUNCE_ALONG, MIN_BOUNCE, MAX_BOUNCES = 0.35, 0.38, 0.55, 60.0, 3
FUNCTIONS = ("Throw", "Step", "Launch", "Fly")
VERSION = "3068-1"  # (the Blueprint is rebuilt on every run; this stamps the mesh, material and waves)  # bump to rebuild the baked mesh and waves


def num(g, value):
    """A constant through Conv_StringToDouble (a promotable operator drops a literal; docs: Blueprint pitfalls)."""
    return g.pure(S + "Conv_StringToDouble", InString=repr(float(value)))


def vec(g, x, y, z):
    return g.op("MakeVector", X=x, Y=y, Z=z)


def scaled(g, v, s):
    """v x s (Multiply_VectorFloat ignores a literal scale in 5.8: the vector-by-vector product)."""
    return g.op("Multiply_VectorVector", A=v, B=g.op("MakeVector", X=s, Y=s, Z=s))


def brk(g, v):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=v)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def merge(g, *execs):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


# --- the baked assets -------------------------------------------------------------------------------------------

def lumpy():
    """ballGeometry: IcosahedronGeometry(R, 2), every vertex pushed to R * (0.72 + 0.38 * hash(direction)); flat faces
    (three's computeVertexNormals on the non-indexed geometry) and PolyhedronGeometry's spherical UVs. Returns OBJ text in
    cm (three's y up) and the largest radius."""
    t = (1 + 5 ** 0.5) / 2
    vs = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1),
          (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    idx = [0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8, 3, 9, 4, 3, 4, 2,
           3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1]
    seed = 42.0  # Math.random() * 100 on the web; one fixed lump pattern here (our pick)

    def unit(p):
        n = math.sqrt(sum(c * c for c in p))
        return tuple(c / n for c in p)

    def push(p):
        v = unit(p)
        h = math.sin(v[0] * 12.9898 + v[1] * 78.233 + v[2] * 37.719 + seed) * 43758.5453
        r = RADIUS * (0.72 + 0.38 * (h - math.floor(h)))
        return tuple(c * r for c in v)

    def uv(p):
        v = unit(p)
        return (math.atan2(v[2], -v[0]) / (2 * math.pi) + 0.5, math.atan2(-v[1], math.hypot(v[0], v[2])) / math.pi + 0.5)

    detail, tris = 2, []
    for f in range(0, len(idx), 3):  # PolyhedronGeometry.subdivideFace: a grid of (detail + 1) rows over each face
        a, b, c = (vs[i] for i in idx[f:f + 3])
        cols = detail + 1
        rows = []
        for i in range(cols + 1):
            aj = [a[k] + (c[k] - a[k]) * i / cols for k in range(3)]
            bj = [b[k] + (c[k] - b[k]) * i / cols for k in range(3)]
            n = cols - i
            rows.append([tuple(aj[k] + (bj[k] - aj[k]) * (j / n if n else 0) for k in range(3)) for j in range(n + 1)])
        for i in range(cols):
            for j in range(2 * (cols - i) - 1):
                k = j // 2
                tris.append((rows[i][k + 1], rows[i + 1][k], rows[i][k]) if j % 2 == 0 else
                            (rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]))
    lines, largest = ["# #3068 paper ball (src/paperball.js ballGeometry)"], 0.0
    for n, tri in enumerate(tris):
        ps = [push(p) for p in tri]
        largest = max(largest, *(math.sqrt(sum(c * c for c in p)) for p in ps))
        e1 = [ps[1][k] - ps[0][k] for k in range(3)]
        e2 = [ps[2][k] - ps[0][k] for k in range(3)]
        nx = unit((e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]))
        for p, q in zip(ps, tri):
            lines.append("v %.5f %.5f %.5f" % p)
            lines.append("vt %.5f %.5f" % uv(q))
        lines.append("vn %.5f %.5f %.5f" % nx)
        b = 3 * n
        lines.append("f %d/%d/%d %d/%d/%d %d/%d/%d" % (b + 1, b + 1, n + 1, b + 2, b + 2, n + 1, b + 3, b + 3, n + 1))
    return "\n".join(lines) + "\n", largest


def import_file(path, name):
    task = u.AssetImportTask()
    for field, value in {"filename": str(path), "destination_path": ROOT, "destination_name": name,
                         "automated": True, "replace_existing": True, "save": False}.items():
        task.set_editor_property(field, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = ASSETS.load_asset(ROOT + "/" + name)
    if not asset:
        raise RuntimeError(f"Could not import {path}")
    return asset


def save(asset):
    ASSETS.set_metadata_tag(asset, "LundenPaperBall", VERSION)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")


def fresh(path):
    asset = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    return asset if asset and ASSETS.get_metadata_tag(asset, "LundenPaperBall") == VERSION else None


def mesh(staging):
    """SM_LundenPaperBall and the scale that makes its largest radius the web's (an OBJ import may change units)."""
    text, largest = lumpy()
    sm = fresh(MESH)
    if not sm:
        obj = staging / "SM_LundenPaperBall.obj"
        obj.write_text(text, encoding="ascii")
        sm = import_file(obj, "SM_LundenPaperBall")
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"{MESH} is no static mesh: {sm}")
        sm.set_material(0, material())
        save(sm)
    extent = sm.get_bounds().box_extent
    return sm, largest / max(extent.x, extent.y, extent.z)


def material():
    """M_LundenPaperBall: the drawing's picture (MeshStandardMaterial map, roughness 0.95), both sides (the sheet's
    DoubleSide; the ball is closed)."""
    asset = fresh(MATERIAL)
    if asset:
        return asset
    from build_drawings import ensure_asset
    asset = ensure_asset(MATERIAL, u.Material, u.MaterialFactoryNew())
    edit = u.MaterialEditingLibrary
    edit.delete_all_material_expressions(asset)
    asset.set_editor_property("two_sided", True)
    image = edit.create_material_expression(asset, u.MaterialExpressionTextureSampleParameter2D, -400, 0)
    image.set_editor_property("parameter_name", u.Name("Paper"))
    image.set_editor_property("texture", ASSETS.load_asset("/Engine/EngineResources/DefaultTexture"))
    rough = edit.create_material_expression(asset, u.MaterialExpressionConstant, -400, 260)
    rough.set_editor_property("r", 0.95)
    links = [edit.connect_material_property(image, "RGB", u.MaterialProperty.MP_BASE_COLOR),
             edit.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)]
    if not all(links):
        raise RuntimeError(f"Could not connect {MATERIAL}: {links}")
    edit.recompile_material(asset)
    save(asset)
    return asset


def crumple():
    """sfx.crumple: 14 band-passed crackles (0.05 s, 1800-5800 Hz, Q 0.9, gain 0.1-0.18) every 0.04 s plus up to 0.03 s;
    out(pos, 0.8). Math.random() is a seeded generator here."""
    rng = random.Random(3068)
    m = Mix(0.65, 30681)
    for i in range(14):
        m.noise(i * 0.04 + rng.random() * 0.03, 0.05, "bandpass", 1800 + rng.random() * 4000, 0.9, 0.1 + rng.random() * 0.08)
    return [x * 0.8 for x in m.out]


def bounce():
    """sfx.ballBounce(pos, k): one band-passed tap (0.04 s, 1500 Hz, Q 0.7, gain 0.08 k); out(pos, 0.6). k at play."""
    m = Mix(0.05, 30682)
    m.noise(0, 0.04, "bandpass", 1500, 0.7, 0.08)
    return [x * 0.6 for x in m.out]


def rustle():
    """sfx.paper: four band-passed rustles (0.07 s, 3000-5500 Hz, Q 0.8, gain 0.12) every 0.05 s plus up to 0.03 s; out(pos, 0.7)."""
    rng = random.Random(3069)
    m = Mix(0.3, 30683)
    for i in range(4):
        m.noise(i * 0.05 + rng.random() * 0.03, 0.07, "bandpass", 3000 + rng.random() * 2500, 0.8, 0.12)
    return [x * 0.7 for x in m.out]


def crayon(speed):
    """sfx.crayon: dry, 120 ms band-passed noise. Playback sets the stroke gain continuously."""
    mix = Mix(0.12, 2340)
    mix.noise(0, 0.12, "bandpass", 2800 + 1500 * speed, 0.9, 1.0, attack=0.01)
    return mix.out


def sounds(staging):
    effects = ASSETS.load_asset(EFFECTS)
    attenuation = ASSETS.load_asset(ATTENUATION)
    if not effects or not attenuation:
        raise RuntimeError(f"Missing {EFFECTS} or {ATTENUATION} (build_audio.py, window_audio.py)")
    made = {}
    recipes = [(key, SOUNDS[key], bake) for key, bake in (("Crumple", crumple), ("Bounce", bounce), ("Paper", rustle))]
    for i in range(5):
        name = f"Crayon{i}"
        recipes.append((name, ROOT + "/SW_Lunden" + name, lambda speed=i / 4: crayon(speed)))
    for key, path, samples in recipes:
        sound = fresh(path)
        if not sound:
            name = path.rsplit("/", 1)[1]
            wav = staging / (name + ".wav")
            write(wav, samples())
            sound = import_file(wav, name)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            save(sound)
        made[key] = sound
    return made


# --- the Blueprint ------------------------------------------------------------------------------------------------

def component(bp, name, cls):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get(name)
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=cls, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text(name)):
            raise RuntimeError(f"Could not add {name}: {reason}")
    return lib.get_object(sub.k2_find_subobject_data_from_handle(handle))


def build():
    """BP_LundenPaperBall (and its mesh, material and sounds); returns its class."""
    staging = PROJECT / "Saved" / "LundenPaperBall"
    staging.mkdir(parents=True, exist_ok=True)
    sm, unit_scale = mesh(staging)
    mat = material()
    waves = sounds(staging)
    if ASSETS.does_asset_exist(BALL):
        bp = pp.fresh_component(BALL, FUNCTIONS)
    else:
        from build_drawings import ensure_asset
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        bp = ensure_asset(BALL, u.Blueprint, factory)
    ball = component(bp, "Ball", u.StaticMeshComponent)
    ball.set_editor_property("static_mesh", sm)
    ball.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    ball.set_editor_property("cast_shadow", True)  # ball.castShadow
    ball.set_material(0, mat)
    sheet = component(bp, "Sheet", u.StaticMeshComponent)
    sheet.set_editor_property("static_mesh", ASSETS.load_asset("/Engine/BasicShapes/Plane"))
    sheet.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    sheet.set_editor_property("cast_shadow", False)
    sheet.set_material(0, mat)
    pp.compiled(bp)
    obj = pp.BP.get_object_reference_type(u.Actor.static_class())
    sound = pp.BP.get_object_reference_type(u.SoundBase.static_class())
    pp.variables(bp, {"Phase": pp.INT, "T": pp.REAL, "Age": pp.REAL, "P": pp.VEC, "V": pp.VEC, "Spin": pp.VEC,
                      "Bounces": pp.INT, "Ignore": pp.array(obj), "UnitScale": pp.REAL, "Twist": pp.VEC,
                      "CrumpleSound": sound, "BounceSound": sound,
                      "Attenuation": pp.BP.get_object_reference_type(u.SoundAttenuation.static_class())})
    for name in ("Phase", "Age", "Bounces"):  # the tests read and wind them
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(BALL) + ":"
    base = u.MathLibrary.make_rot_from_xz(u.Vector(0, 1, 0), u.Vector(-1, 0, 0))  # the sheet faces the eye, upright
    base_text = f"(Pitch={base.pitch:.6f},Yaw={base.yaw:.6f},Roll={base.roll:.6f})"

    def deg(g, radians):
        return g.op("Multiply_DoubleDouble", A=radians, B=num(g, 180 / math.pi))

    def ball_scale(g, s):
        k = g.op("Multiply_DoubleDouble", A=s, B=g.get("UnitScale"))
        g.run("SceneComponent:SetRelativeScale3D", target=g.get("Ball"), NewScale3D=vec(g, k, k, k))

    # Throw(Picture): PaperBalls.throwAway: the sheet and the ball show the drawing; on the camera at the hand.
    g, p = pp.function(bp, "Throw", [("Picture", pp.BP.get_object_reference_type(u.Texture.static_class()))])
    for part in ("Ball", "Sheet"):
        dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get(part), ElementIndex=0), "ReturnValue")
        g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=dynamic, ParameterName="Paper", Value=p["Picture"])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.run("Actor:K2_AttachToActor", target=None, ParentActor=camera, LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", NewRelativeLocation=vec(g, *HAND), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", NewRelativeRotation="(Pitch=0,Yaw=0,Roll=0)", bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetRelativeScale3D", target=g.get("Sheet"), NewScale3D=vec(g, SHEET[0] / 100, SHEET[1] / 100, 1.0))
    g.run("SceneComponent:K2_SetRelativeRotation", target=g.get("Sheet"), NewRotation=base_text, bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=g.get("Sheet"), bNewVisibility=True)
    g.set("UnitScale", unit_scale)
    ball_scale(g, num(g, 0.01))
    g.set("Phase", 0)
    g.set("T", 0.0)
    g.set("Age", 0.0)
    g.set("Bounces", 0)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Ignore"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Ignore"), NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("CrumpleSound"),
          Location=g.pure("PlayerCameraManager:GetCameraLocation", target=camera), AttenuationSettings=g.get("Attenuation"))

    # Launch(): off the hand along the view and a little up, spinning.
    g, _ = pp.function(bp, "Launch")
    g.run("SceneComponent:SetVisibility", target=g.get("Sheet"), bNewVisibility=False)
    g.set("P", g.pure("SceneComponent:K2_GetComponentLocation", target=g.get("Ball")))
    g.run("Actor:K2_DetachFromActor", LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    g.set("V", g.op("Add_VectorVector", A=scaled(g, ahead, num(g, THROW)), B=vec(g, 0.0, 0.0, num(g, LIFT))))
    spin = [deg(g, g.op("RandomFloatInRange", Min=-SPIN, Max=SPIN)) for _ in range(3)]
    g.set("Spin", vec(g, *spin))
    g.set("Phase", 1)

    # Fly(Dt): PaperBalls.fly.
    g, p = pp.function(bp, "Fly", [("Dt", pp.REAL)])
    dt = p["Dt"]
    vx, vy, vz = brk(g, g.get("V"))
    g.set("V", vec(g, vx, vy, g.op("Subtract_DoubleDouble", A=vz, B=g.op("Multiply_DoubleDouble", A=num(g, GRAVITY), B=dt))))
    vx, vy, vz = brk(g, g.get("V"))
    px, py, pz = brk(g, g.get("P"))
    here = g.get("P")
    nxt = vec(g, g.op("Add_DoubleDouble", A=px, B=g.op("Multiply_DoubleDouble", A=vx, B=dt)),
              g.op("Add_DoubleDouble", A=py, B=g.op("Multiply_DoubleDouble", A=vy, B=dt)), pz)
    trace = g.node_of(K + "LineTraceSingleByProfile", Start=here, End=nxt, ProfileName="Pawn", bTraceComplex=False,
                      ActorsToIgnore=g.get("Ignore"), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    free = g.branch(pp.out(trace, "ReturnValue"))
    # walls (and fixed furniture): back off the first one crossed, losing most of the speed
    n = g.op("Normal", A=g.op("Multiply_VectorVector", A=pp.out(hit, "ImpactNormal"), B=vec(g, 1.0, 1.0, 0.0)), Tolerance=0.0001)
    flat = g.op("Multiply_VectorVector", A=g.get("V"), B=vec(g, 1.0, 1.0, 0.0))
    d = g.op("Dot_VectorVector", A=flat, B=n)
    mirrored = g.op("Subtract_VectorVector", A=flat, B=scaled(g, n, g.op("Multiply_DoubleDouble", A=num(g, 2), B=d)))
    keep = scaled(g, mirrored, num(g, WALL_KEEP))
    mx, my, _ = brk(g, keep)
    g.set("V", vec(g, mx, my, brk(g, g.get("V"))[2]))
    h = g.fork(free, g.y + 600)
    h.set("P", nxt)
    merge(g, h.exec)
    vz = brk(g, g.get("V"))[2]
    px, py, pz = brk(g, g.get("P"))
    g.set("P", vec(g, px, py, g.op("Add_DoubleDouble", A=pz, B=g.op("Multiply_DoubleDouble", A=vz, B=dt))))
    turn = g.op("MakeRotator", Roll=g.op("Multiply_DoubleDouble", A=brk(g, g.get("Spin"))[0], B=dt),
                Pitch=g.op("Multiply_DoubleDouble", A=brk(g, g.get("Spin"))[1], B=dt),
                Yaw=g.op("Multiply_DoubleDouble", A=brk(g, g.get("Spin"))[2], B=dt))
    g.run("Actor:K2_AddActorWorldRotation", DeltaRotation=turn, bSweep=False, bTeleport=True)
    # the floor under it (player.groundAt: the highest floor at most PLAYER.stepUp above it): the first surface straight
    # down from that height (here any surface: a table top too)
    px, py, pz = brk(g, g.get("P"))
    down = g.node_of(K + "LineTraceSingleByProfile", Start=vec(g, px, py, g.op("Add_DoubleDouble", A=pz, B=num(g, STEP_UP))),
                     End=vec(g, px, py, g.op("Subtract_DoubleDouble", A=pz, B=num(g, 3000))), ProfileName="Pawn",
                     bTraceComplex=False, ActorsToIgnore=g.get("Ignore"), bIgnoreSelf=True)
    ground = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(down, "OutHit"))
    floor = g.op("Add_DoubleDouble", A=brk(g, pp.out(ground, "ImpactPoint"))[2], B=num(g, RADIUS * 0.8))
    vz = brk(g, g.get("V"))[2]
    landed = g.op("BooleanAND", A=pp.out(down, "ReturnValue"),
                  B=g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=pz, B=floor), B=g.op("Less_DoubleDouble", A=vz, B=num(g, 0))))
    air = g.branch(landed)
    g.set("P", vec(g, px, py, floor))
    fall = g.op("Multiply_DoubleDouble", A=brk(g, g.get("V"))[2], B=num(g, -1))
    lie = g.branch(g.op("BooleanAND", A=g.op("Less_IntInt", A=g.get("Bounces"), B=MAX_BOUNCES),
                        B=g.op("Greater_DoubleDouble", A=fall, B=num(g, MIN_BOUNCE))))
    g.set("Bounces", g.op("Add_IntInt", A=g.get("Bounces"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("BounceSound"), Location=g.get("P"),
          VolumeMultiplier=g.op("FMin", A=num(g, 1), B=g.op("Divide_DoubleDouble", A=fall, B=num(g, 400))),
          AttenuationSettings=g.get("Attenuation"))
    bx, by, bz = brk(g, g.get("V"))
    g.set("V", vec(g, g.op("Multiply_DoubleDouble", A=bx, B=num(g, BOUNCE_ALONG)),
                   g.op("Multiply_DoubleDouble", A=by, B=num(g, BOUNCE_ALONG)),
                   g.op("Multiply_DoubleDouble", A=bz, B=num(g, -BOUNCE_UP))))
    g.set("Spin", scaled(g, g.get("Spin"), num(g, 0.5)))
    r = g.fork(lie, g.y + 600)
    r.set("V", r.op("MakeVector", X=0, Y=0, Z=0))
    r.set("Phase", 2)  # lies there until it shrinks away
    merge(g, air, r.exec)
    g.run("Actor:K2_SetActorLocation", NewLocation=g.get("P"), bSweep=False, bTeleport=True)

    # Step(Dt): PaperBalls.update for this ball.
    g, p = pp.function(bp, "Step", [("Dt", pp.REAL)])
    dt = p["Dt"]
    g.set("T", g.op("Add_DoubleDouble", A=g.get("T"), B=dt))
    flying = g.branch(g.op("EqualEqual_IntInt", A=g.get("Phase"), B=0))
    k = g.op("FMin", A=num(g, 1), B=g.op("Divide_DoubleDouble", A=g.get("T"), B=num(g, CRUMPLE)))
    from build_network_peers import local_value
    k = local_value(g, "K", pp.REAL, k)
    e = local_value(g, "E", pp.REAL, g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=k),
                                          B=g.op("Subtract_DoubleDouble", A=num(g, 3), B=g.op("Multiply_DoubleDouble", A=num(g, 2), B=k))))
    left = g.op("FMax", A=num(g, 0.01), B=g.op("Subtract_DoubleDouble", A=num(g, 1), B=e))
    g.run("SceneComponent:SetRelativeScale3D", target=g.get("Sheet"),
          NewScale3D=vec(g, g.op("Multiply_DoubleDouble", A=left, B=num(g, SHEET[0] / 100)),
                         g.op("Multiply_DoubleDouble", A=left, B=num(g, SHEET[1] / 100)), num(g, 1)))
    twist = g.op("MakeRotator", Roll=deg(g, g.op("Multiply_DoubleDouble", A=e, B=num(g, 1.3))),
                 Pitch=deg(g, g.op("Multiply_DoubleDouble", A=e, B=num(g, 2.1))),
                 Yaw=deg(g, g.op("Multiply_DoubleDouble", A=e, B=num(g, 0.9))))
    g.run("SceneComponent:K2_SetRelativeRotation", target=g.get("Sheet"),
          NewRotation=g.op("ComposeRotators", A=base_text, B=twist), bSweep=False, bTeleport=True)
    ball_scale(g, g.op("FMax", A=num(g, 0.01), B=e))
    g.run("SceneComponent:K2_SetRelativeRotation", target=g.get("Ball"),
          NewRotation=g.op("MakeRotator", Roll=deg(g, g.op("Multiply_DoubleDouble", A=e, B=num(g, 4))),
                           Pitch=deg(g, g.op("Multiply_DoubleDouble", A=e, B=num(g, 3))), Yaw=num(g, 0)),
          bSweep=False, bTeleport=True)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=k, B=num(g, 1)))
    g.run(me + "Launch")
    g = g.fork(flying, 900)
    g.set("Age", g.op("Add_DoubleDouble", A=g.get("Age"), B=dt))
    resting = g.branch(g.op("EqualEqual_IntInt", A=g.get("Phase"), B=1))
    g.run(me + "Fly", Dt=dt)
    merge(g, resting)
    left = local_value(g, "Left", pp.REAL, g.op("Subtract_DoubleDouble", A=num(g, SECONDS), B=g.get("Age")))
    whole = g.branch(g.op("Less_DoubleDouble", A=left, B=num(g, 1)))
    ball_scale(g, g.op("FMax", A=num(g, 0.001), B=left))
    merge(g, whole)
    g.branch(g.op("LessEqual_DoubleDouble", A=left, B=num(g, 0)))
    g.run("Actor:K2_DestroyActor")

    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(me + "Step", Dt=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("CrumpleSound", waves["Crumple"])
    defaults.set_editor_property("BounceSound", waves["Bounce"])
    defaults.set_editor_property("Attenuation", ASSETS.load_asset(ATTENUATION))
    defaults.set_editor_property("UnitScale", unit_scale)
    from build_drawings import save as save_asset
    save_asset(bp)
    return bp.generated_class(), waves
