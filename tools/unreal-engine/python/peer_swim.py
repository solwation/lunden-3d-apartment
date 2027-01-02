"""#2707: another player swimming and diving in Höje å (src/ghosts.js swimProbe / sink, src/avatar.js swimAmt / strokeAmt / diveAmt).

The web sends nothing new for a swimmer: a figure whose feet are WALK.waterDepth or more under the river's surface where one
can swim is swimming (main.js `swim`), and its `c` (crouched) flag in the water is the dive (main.js: `c: player.crouched ||
!!player.swim?.dive`). BP_LundenPeer does the same on the rows it already gets (feet, `Crouch`):

  * SwimStep(Seconds), every tick after Advance: the river's swim chain (measurements site.riverSwim.chain, the water a
    player swims in Unreal: river_swim.py; #3335 the whole river, RiverFrame from river_frame.py) gives the water line at
    the feet and whether they are in it; the speed through the water is the figure's own motion less the river's current
    down the figure's piece. The web's eases: SwimAmt at SWIM.avatar.ease, StrokeAmt (through
    the water faster than strokeSpeed) at 4/s, DiveAmt (Crouch in the water) at SWIM.dive.avatar.ease. They drive
    BP_LundenAvatar's SwimAmt / StrokeAmt / DiveAmt (ABP_LundenAvatar's swimming clips, swim-pose.mjs).
  * The sink (ghosts.js `sink`): the figure is lowered so the clips' water line (swim-pose.json, mixed as the clips are)
    meets the surface, a diver's head to SWIM.dive.eyeOverBed over its feet; the name tag goes with it.
  * Motion: in the water the legs do not walk and do not crouch (the web passes crouch 0 to a swimming figure).
#3036 (src/ghosts.js, src/avatar.js swimStroke / swimPhase / setMask; swim-pose.json `kick`, `kicks`, `rate`, `mask`):
  * the swim stroke with the jump button: a jump in the speed through the water of more than kick.jump m/s to over
    kick.over m/s (the ordinary stroke never passes SWIM.speed) starts one (KickT 0; not again within kick.again s); the
    avatar evaluates the stroke clips at KickT and mixes them in by kickMix (KickAmt);
  * the crawl's tempo follows the speed through the water: StrokeTime runs at clamp(speed / SWIM.speed, rate) (the web's
    eased speed, SwimSpeed);
  * the diving mask (SM_LundenDiveMask, built here from SWIM.dive.mask) on the look's head bone while diving (in the water
    and crouched, setMask(swim && dive > 0.05)).
"""

import hashlib
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
import river_frame  # #3335

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
POSE_FILE = REPO / "tools/unreal-engine/swim-pose.json"
MEASUREMENTS = PROJECT / "Import/measurements.json"
FRAME = "RiverFrame"  # #3335: river_frame.py's function in BP_LundenPeer
VARIABLES = {"Wet": pp.BOOL, "SwimAmt": pp.REAL, "StrokeAmt": pp.REAL, "DiveAmt": pp.REAL, "SwimDy": pp.REAL, "SwimWater": pp.REAL,
             "TagZ": pp.REAL, "ThroughCm": pp.REAL,
             # #3036: the eased speed through the water, the stroke, the crawl's clock and the mask
             "SwimSpeed": pp.REAL, "Kicked": pp.BOOL, "KickT": pp.REAL, "KickAmt": pp.REAL, "StrokeTime": pp.REAL, "Masked": pp.BOOL}
FUNCTIONS = ("SwimStep", FRAME)
LOOK_CLASS = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
MASK = "/Game/Lunden/Network/SM_LundenDiveMask"
MASK_MATERIALS = {"rubber": "/Game/Lunden/Network/M_LundenDiveMaskRubber", "glass": "/Game/Lunden/Network/M_LundenDiveMaskGlass"}
MASK_TAG = "Lunden.DiveMask"
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary


# #3036: the diving mask --------------------------------------------------------------------------------------------------

def linear(hex_value):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return u.LinearColor(channel(hex_value >> 16), channel((hex_value >> 8) & 255), channel(hex_value & 255), 1.0)


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def mask_material(path, colour, stamp):
    """The web's one MeshStandardMaterial (roughness 0.45) in the vertex colour of each part: one material per colour."""
    m = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if isinstance(m, u.Material) and ASSETS.get_metadata_tag(m, MASK_TAG) == stamp:
        return m
    if m is None:
        folder, name = path.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(m)
    c = linear(colour)
    base = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
    base.set_editor_property("constant", c)
    rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -400, 200)
    rough.set_editor_property("r", 0.45)
    for source, prop in ((base, u.MaterialProperty.MP_BASE_COLOR), (rough, u.MaterialProperty.MP_ROUGHNESS)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire {prop} of {path}")
    MEL.recompile_material(m)
    ASSETS.set_metadata_tag(m, MASK_TAG, stamp)
    save(m)
    return m


def mask_parts(M):
    """avatar.js diveMask in the web head bone's frame (m): [(slot, [quads or triangles of (point, normal)])].
    The skirt's top / bottom and sides, the glass pane and the strap (a torus round the skull, rotated level)."""
    d, zc, parts = M["front"] - M["back"], (M["front"] + M["back"]) / 2, []

    def box(slot, size, centre):
        faces = []
        for axis in range(3):
            for sign in (-1, 1):
                n = [0.0, 0.0, 0.0]
                n[axis] = float(sign)
                a, b = [i for i in range(3) if i != axis]
                quad = []
                for ca, cb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = list(centre)
                    p[axis] += sign * size[axis] / 2
                    p[a] += ca * size[a] / 2
                    p[b] += cb * size[b] / 2
                    quad.append((p, n))
                faces.append(quad)
        parts.append((slot, faces))

    for s in (-1, 1):
        box("rubber", (M["w"], M["wall"], d), (0, M["y"] + s * (M["h"] - M["wall"]) / 2, zc))
        box("rubber", (M["wall"], M["h"], d), (s * (M["w"] - M["wall"]) / 2, M["y"], zc))
    box("glass", (M["w"] - M["wall"], M["h"] - M["wall"], 0.003), (0, M["y"], M["front"] - 0.006))
    # THREE.TorusGeometry(strap, band / 2, 4, 20).rotateX(PI / 2).scale(0.96, 1, 1).translate(0, y, strapZ)
    R, r, faces = M["strap"], M["band"] / 2, []

    def ring(i, j):
        a, v = 2 * math.pi * i / 20, 2 * math.pi * j / 4
        x, y, z = (R + r * math.cos(v)) * math.cos(a), (R + r * math.cos(v)) * math.sin(a), r * math.sin(v)
        nx, ny, nz = math.cos(v) * math.cos(a), math.cos(v) * math.sin(a), math.sin(v)
        return [0.96 * x, -z + M["y"], y + M["strapZ"]], [nx, -nz, ny]
    for i in range(20):
        for j in range(4):
            faces.append([ring(i, j), ring(i + 1, j), ring(i + 1, j + 1), ring(i, j + 1)])
    parts.append(("rubber", faces))
    return parts


def mask_mesh(M):
    """SM_LundenDiveMask in the look's head bone frame (cm): the web rig's bones carry no rotation and face -Y, so web
    (x, y, z) m is Unreal (100 x, -100 z, 100 y). Two slots: the rubber and the glass. Rebuilt when SWIM.dive.mask changes."""
    stamp = hashlib.sha256(json.dumps([M, 1], sort_keys=True).encode()).hexdigest()
    mats = {k: mask_material(path, M[k], stamp) for k, path in MASK_MATERIALS.items()}
    if ASSETS.does_asset_exist(MASK):
        old = ASSETS.load_asset(MASK)
        if ASSETS.get_metadata_tag(old, MASK_TAG) == stamp:
            return old
        ASSETS.delete_asset(MASK)
    sm = ASSETS.duplicate_asset("/Engine/BasicShapes/Plane", MASK)
    if not sm:
        raise RuntimeError("Could not create " + MASK)
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=mats[k], material_slot_name=u.Name(k)) for k in MASK_MATERIALS])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    groups = {}
    for k in MASK_MATERIALS:
        groups[k] = desc.create_polygon_group()
        desc.set_polygon_group_material_slot_name(groups[k], u.Name(k))
    ue = lambda p: u.Vector(p[0] * 100, -p[2] * 100, p[1] * 100)  # noqa: E731

    def corner(p, n):
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, ue(p))
        made = desc.create_vertex_instance(vertex)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(made, u.Vector(n[0], -n[2], n[1]))
        desc.set_vertex_instance_uv(made, u.Vector2D(0, 0))
        return made, ue(p)

    def triangle(group, a, b, c, outward):
        (ia, pa), (ib, pb), (ic, pc) = a, b, c
        if (pc - pa).cross(pb - pa).dot(outward) < 0:  # Unreal's front face (billiard_look.py cue_mesh)
            ib, ic = ic, ib
        desc.create_triangle(group, [ia, ib, ic])

    for slot, faces in mask_parts(M):
        for quad in faces:
            made = [corner(p, n) for p, n in quad]
            n = [sum(q[1][i] for q in quad) for i in range(3)]
            outward = u.Vector(n[0], -n[2], n[1])
            triangle(groups[slot], made[0], made[1], made[2], outward)
            triangle(groups[slot], made[0], made[2], made[3], outward)
    sm.build_from_static_mesh_descriptions([desc], False, False)
    for i, k in enumerate(MASK_MATERIALS):
        sm.set_material(i, mats[k])
    ASSETS.set_metadata_tag(sm, MASK_TAG, stamp)
    save(sm)
    return sm


def components(component):
    """#3036: BP_LundenPeer's DiveMask (hidden, no collision or shadow); SwimStep hangs it on the look's head bone."""
    mask = component("DiveMask", u.StaticMeshComponent)
    mask.set_editor_property("static_mesh", mask_mesh(json.loads(POSE_FILE.read_text(encoding="utf-8"))["mask"]))
    mask.set_editor_property("visible", False)
    mask.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    mask.set_editor_property("cast_shadow", False)


def reach():
    """The river's swim export (export-river-swim.js, with its chain), or None in a checkout without the imported world."""
    try:
        return json.loads(MEASUREMENTS.read_text(encoding="utf-8"))["site"]["riverSwim"]
    except (OSError, KeyError, ValueError):
        return None


def vec(g, values):
    return g.op("MakeVector", X=float(values[0]), Y=float(values[1]), Z=float(values[2]))


def ease(g, name, target, rate, seconds):
    """name += (target - name) * min(1, seconds * rate) (THREE.MathUtils.lerp with the web's frame factor)."""
    k = g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=seconds, B=float(rate)))
    g.set(name, g.op("Lerp", A=g.get(name), B=target, Alpha=k))


def defaults(target):
    """#3335: the river's chain in BP_LundenPeer's class defaults (none without the imported world)."""
    data = reach()
    if data:
        river_frame.defaults(target, data)


def install(bp, rig, rig_path, child_actor):
    """Adds SwimStep to BP_LundenPeer. `rig` is BP_LundenAvatar's class (None without the avatar), `child_actor` the peers
    builder's helper that casts the Figure's actor to it."""
    pp.variables(bp, {**VARIABLES, "SwimDown": pp.VEC})
    data, pose = reach(), json.loads(POSE_FILE.read_text(encoding="utf-8"))
    if data:
        river_frame.install(bp, FRAME)  # #3335
    clips = {c["name"]: c["line"] * 100 for c in pose["clips"]}
    g, p = pp.function(bp, "SwimStep", [("Seconds", pp.REAL)])
    dt = p["Seconds"]
    feet = g.pure("Actor:K2_GetActorLocation")
    if data:
        frame = g.node_of(pp.class_path(bp.get_path_name().split(".")[0]) + ":" + FRAME, Point=feet)
        g.set("SwimWater", pp.out(frame, "Water"))
        g.set("SwimDown", pp.out(frame, "Down"))
        z = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=feet)
        inside = g.op("BooleanAND", A=pp.out(frame, "Found"), B=pp.out(frame, "Wet"))
        under = g.op("Less_DoubleDouble", A=z, B=g.op("Subtract_DoubleDouble", A=g.get("SwimWater"), B=pose["probe"]["waterDepth"] * 100))
        g.set("Wet", g.op("BooleanAND", A=g.op("BooleanAND", A=inside, B=under), B=g.op("EqualEqual_IntInt", A=g.get("Pose"), B=0)))
        # the speed through the water: the figure's own motion over this step less the current (ghosts.js: vx -= wet.cx)
        step = g.op("Subtract_VectorVector", A=g.get("TargetFeet"), B=g.get("StartFeet"))
        cur = data["currentCmPerSec"]

        def through_axis(axis):  # this axis of the last row's step (the web sends five a second) less the current
            v = g.op("Multiply_DoubleDouble", A=g.pure("KismetMathLibrary:BreakVector", result=axis, InVec=step), B=5.0)
            d = g.pure("KismetMathLibrary:BreakVector", result=axis, InVec=g.get("SwimDown"))
            return g.op("Subtract_DoubleDouble", A=v, B=g.op("Multiply_DoubleDouble", A=d, B=float(cur)))
        tx, ty = through_axis("X"), through_axis("Y")
        g.set("ThroughCm", g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=tx, B=tx),
                                                    B=g.op("Multiply_DoubleDouble", A=ty, B=ty))))
        through = g.get("ThroughCm")
        stroke = g.op("Greater_DoubleDouble", A=through, B=pose["strokeSpeed"] * 100)
    else:
        g.set("Wet", False)
        stroke = False
    wet = g.get("Wet")
    one = lambda flag: g.op("SelectFloat", A=1.0, B=0.0, bPickA=flag)
    ease(g, "SwimAmt", one(wet), pose["ease"]["swim"], dt)
    ease(g, "StrokeAmt", one(g.op("BooleanAND", A=wet, B=stroke)), pose["ease"]["stroke"], dt)
    ease(g, "DiveAmt", one(g.op("BooleanAND", A=wet, B=g.get("Crouch"))), pose["ease"]["dive"], dt)
    # #3036: a swim stroke shows as a jump in the speed through the water (ghosts.js; avatar.js swimStroke), then the eased
    # speed, the stroke's time and share (kickMix) and the crawl's clock at clamp(speed / SWIM.speed, rate) (swimPhase)
    K = pose["kick"]
    sp = g.get("ThroughCm") if data else 0.0
    if data:
        seq = g.named("Utilities|FlowControl|Sequence")
        g.step(seq, exec_out="then_1")
        s = g.fork(pp.out(seq, "then_0"), g.y + 450)
        rise = s.op("Greater_DoubleDouble", A=s.op("Subtract_DoubleDouble", A=sp, B=s.get("SwimSpeed")), B=K["jump"] * 100)
        s.branch(s.op("BooleanAND", A=g.get("Wet"), B=s.op("BooleanAND", A=s.op("LessEqual_DoubleDouble", A=sp, B=K["far"] * 100),
                      B=s.op("BooleanAND", A=s.op("Greater_DoubleDouble", A=sp, B=K["over"] * 100), B=rise))))
        s.branch(s.op("BooleanOR", A=s.op("Not_PreBool", A=s.get("Kicked")), B=s.op("Greater_DoubleDouble", A=s.get("KickT"), B=float(K["again"]))))
        s.set("KickT", 0.0)
        s.set("Kicked", True)
        target = g.op("SelectFloat", A=0.0, B=sp, bPickA=g.op("Greater_DoubleDouble", A=sp, B=K["far"] * 100))
        ease(g, "SwimSpeed", target, K["ease"], dt)
    g.set("Kicked", g.op("BooleanAND", A=g.get("Kicked"), B=g.get("Wet")))
    g.set("KickT", g.op("Add_DoubleDouble", A=g.get("KickT"), B=dt))
    k = g.op("Divide_DoubleDouble", A=g.get("KickT"), B=float(K["time"]))
    mix = g.op("FMax", A=0.0, B=g.op("FMin", A=1.0, B=g.op("FMin", A=g.op("Multiply_DoubleDouble", A=k, B=8.0),
                                                           B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=1.0, B=k), B=5.0))))
    g.set("KickAmt", g.op("SelectFloat", A=mix, B=0.0, bPickA=g.get("Kicked")))
    rate = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.get("SwimSpeed"), B=pose["speed"] * 100), Min=float(pose["rate"][0]), Max=float(pose["rate"][1]))
    length = {c["name"]: c["seconds"] for c in pose["clips"]}["stroke"]
    clock = g.op("Add_DoubleDouble", A=g.get("StrokeTime"), B=g.op("Multiply_DoubleDouble", A=dt, B=rate))
    g.set("StrokeTime", g.op("Percent_FloatFloat", A=clock, B=float(length)))
    g.set("Masked", g.op("BooleanAND", A=g.get("Wet"), B=g.get("Crouch")))
    # the sink: the clips' water line as the clips are mixed, scaled with the figure (ghosts.js `sink`)
    st, dv, sa = g.get("StrokeAmt"), g.get("DiveAmt"), g.get("SwimAmt")
    top_line = g.op("Lerp", A=clips["tread"], B=clips["stroke"], Alpha=st)
    deep_line = g.op("Lerp", A=clips["diveTread"], B=clips["diveStroke"], Alpha=st)
    line = g.op("Lerp", A=top_line, B=deep_line, Alpha=dv)
    if rig:
        height = g.get("HeightScale", pp.class_path(rig_path), child_actor(g, rig))
        line = g.op("Multiply_DoubleDouble", A=line, B=height)
    z = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=g.pure("Actor:K2_GetActorLocation"))
    top = g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("SwimWater"), B=z), B=line)
    deep = g.op("FMin", A=top, B=g.op("Subtract_DoubleDouble", A=pose["probe"]["eyeOverBed"] * 100, B=line))
    dy = g.op("Multiply_DoubleDouble", A=sa, B=g.op("Lerp", A=top, B=deep, Alpha=dv))
    g.set("SwimDy", g.op("SelectFloat", A=dy, B=0.0, bPickA=g.op("Greater_DoubleDouble", A=sa, B=1e-3)))
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("Figure"), NewLocation=g.op("MakeVector", Z=g.get("SwimDy")),
          bSweep=False, bTeleport=True)
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("NameTag"),
          NewLocation=g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=g.get("TagZ"), B=g.get("SwimDy"))), bSweep=False, bTeleport=True)
    if rig:
        avatar = child_actor(g, rig)
        for name in ("SwimAmt", "StrokeAmt", "DiveAmt", "StrokeTime", "KickAmt"):
            g.set(name, g.get(name), pp.class_path(rig_path), avatar)
        g.set("KickT", g.op("FMin", A=g.get("KickT"), B=float(pose["kick"]["time"])), pp.class_path(rig_path), avatar)  # (#3036)
        # #3036: the diving mask on the look's head bone (attached once per figure), shown while diving
        g.run("SceneComponent:SetVisibility", g.get("DiveMask"), bNewVisibility=g.get("Masked"), bPropagateToChildren=False)
        g.branch(g.get("Masked"))
        look = g.get("Look", pp.class_path(rig_path), avatar)
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=look))
        figure = g.get("Figure", LOOK_CLASS, look)
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
        g.branch(g.op("NotEqual_ObjectObject", A=g.pure("SceneComponent:GetAttachParent", g.get("DiveMask")), B=figure))
        g.run("SceneComponent:K2_AttachToComponent", g.get("DiveMask"), Parent=figure, SocketName="head", LocationRule="SnapToTarget",
              RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
