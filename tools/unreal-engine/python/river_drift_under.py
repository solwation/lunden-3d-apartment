"""#2969: the specks a diver sees drifting with the current under the surface of Höje å (the web's #1952: src/riverdriftview.js
RiverDriftUnder, src/riverdrift.js DriftField.particle, driftDepth, driftHash; RIVER_DRIFT.under), installed into
BP_LundenRiverSwim by river_swim.py. Numbers: drift-contract.json (drift-contract.mjs).

One InstancedStaticMeshComponent `Drift` on the swim actor (one draw call, as the web's one Points object): `count` instances of
the engine plane, each carrying its index as custom data (each scaled to cover the eye's whole window, so none is culled). M_LundenRiverDriftUnder lays every speck out in its World
Position Offset as the web's DriftField does it, a pure function of the clock (nothing is simulated): parcel i at
a = (i + hash) / count x span + speed t, its lap id = floor((a - sc + range) / span), so it drifts downstream from `range` m
upstream of the eye's station to `range` m downstream and comes back as a new parcel (a new lane, depth, kind and opacity drawn
from driftHash(i, id, seed)); its lane across the channel (laneMax of the half width less `margin`); its depth between `top` under
the surface and `bed` over the bed (driftDepth: the bed `edge` deep at the channel's edge and `pool` deeper at the centre line),
bobbing `bob` at `bobHz`; faded over `fade` at the window's ends. The quad faces the view at the web's point size, unlit, a soft
round dot (masked and dithered, so the dive's post-process fog takes the speck's own depth) (dotTexture) in the pale bubble or the dark silt colour, dimmed at night by the weather collection's Daylight
(`night`). DriftStep (every tick, after UpdateLook): shown only while the eye is under the surface (EyeUnder); the component
stands at the eye and hands the material the frame there (WaterFrame: the eye's station along the flow, the flow's direction,
the eye's offset from the centre line, the water line and the wet half width).
Deviations: the window is laid along the straight piece of the swim chain at the eye (the web's smoothed centre line bends with
the river), the lanes do not steer round the bridge piers and do not fade at the river's ends; the hash is the web's but the
stations differ, so the specks are not the web's same specks; the soft dot is dithered (masked, with its own depth for the
dive's fog) where the web blends it.
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "drift-contract.json"
MATERIAL = "/Game/Lunden/Generated/SiteWorld/M_LundenRiverDriftUnder"
PLANE = "/Engine/BasicShapes/Plane"
SPREAD = 20.0  # the instances' scale: the engine plane (1 m) as 20 m across, so every instance's bounds hold the eye's whole
# window and the frustum never culls one (its quad is laid out by the material: the vertex's own offset is taken off again)
ISM = "InstancedStaticMeshComponent:"
FUNCTIONS = ("DriftStep",)


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def _hash(name, i, j, k):
    """HLSL statements for driftHash(i, j, k) (Math.imul and >>> as 32-bit unsigned arithmetic) into float `name`."""
    return (f"uint {name}h = ((uint)({i}) + 1u) * 0x9e3779b1u ^ ((uint)({j}) + 0x632be5abu) * 0x85ebca6bu ^ ((uint)({k}) + 1u) * 0xc2b2ae35u;\n"
            f"{name}h ^= {name}h >> 15; {name}h *= 0x2c1b3c6du; {name}h ^= {name}h >> 12; {name}h *= 0x297a2d39u; {name}h ^= {name}h >> 15;\n"
            f"float {name} = (float){name}h / 4294967296.0;\n")


def _field(C):
    """The shared part of both custom nodes: the parcel's lap, lane, depth and fade (cm, relative to the eye)."""
    seed = int(C["seed"])
    return (f"int i = (int)round(I);\n" + _hash("h0", "i", seed, 9) +
            f"float span = {2 * C['rangeCm']:.4f};\n"
            f"float q = (i + h0) / {C['count']:.1f} * span + {C['speedCm']:.4f} * T - Sc + {C['rangeCm']:.4f};\n"
            f"float id = floor(q / span);\n"
            f"float ds = q - id * span - {C['rangeCm']:.4f};\n"  # s - sc, in [-range, range)
            f"int j = (int)id;\n" + _hash("hl", "i", "j", seed) + _hash("r1", "i", "j", seed + 1) + _hash("r2", "i", "j", seed + 2)
            + _hash("r3", "i", "j", seed + 3) +
            f"float hw = max(HW, 1.0);\n"
            f"float uu = (hl * 2.0 - 1.0) * {C['laneMax']:.4f} * max(0.0, hw - {C['marginCm']:.4f});\n"
            f"float kk = 1.0 - min(1.0, abs(uu) / hw); kk = kk * kk * (3.0 - 2.0 * kk);\n"
            f"float deep = max({C['topCm']:.4f}, {C['edgeCm']:.4f} + {C['poolCm']:.4f} * kk - {C['bedCm']:.4f});\n"
            f"float ff = saturate(min(ds + {C['rangeCm']:.4f}, {C['rangeCm']:.4f} - ds) / {C['fadeCm']:.4f}); ff = ff * ff * (3.0 - 2.0 * ff);\n")


def _place(C):
    return (_field(C) +
            f"float2 dn = float2(DX, DY), cr = float2(-DY, DX);\n"
            f"float2 xy = dn * ds + cr * (uu - Across);\n"
            f"float z = WZ - ({C['topCm']:.4f} + (deep - {C['topCm']:.4f}) * r3)"
            f" + {C['bobCm']:.4f} * sin(T * {6.283185307 * C['bobHz']:.6f} + r1 * 6.283) * min(1.0, r3 * 4.0);\n"
            f"return float3(xy, z) - (World - Obj) + ((UV.x - 0.5) * ResolvedView.ViewRight + (0.5 - UV.y) * ResolvedView.ViewUp) * {C['sizeCm']:.4f};")


def _look(C):
    def lin(c):
        out = []
        for v in c:
            v = v / 255.0
            out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
        return "float3(%.6f, %.6f, %.6f)" % tuple(out)
    a0, a1 = C["alpha"]
    return (_field(C) +
            f"float3 rgb = r2 < {C['silt']:.4f} ? {lin(C['siltColor'])} : {lin(C['pale'])};\n"
            f"float r = length(UV - 0.5) * 2.0; float d = saturate((1.0 - r) / 0.45); d = d * d * (3.0 - 2.0 * d);\n"
            f"float light = {C['night']:.4f} + (1.0 - {C['night']:.4f}) * saturate(Daylight);\n"
            f"float a = ff * ({a0:.4f} + ({a1 - a0:.4f}) * r1) * d;\n"
            # the soft opacity dithered (interleaved gradient noise, moved every frame): the mask keeps a pixel where a > the noise
            f"float2 px = Parameters.SvPosition.xy;\n"
            f"float n = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715))) + View.StateFrameIndexMod8 * 0.6180339);\n"
            f"return float4(rgb * light * Gain, a - n + 0.5);")


def material():
    """M_LundenRiverDriftUnder: unlit translucent specks laid out by their World Position Offset (jetpack_smoke.py's way)."""
    import asset_reuse
    import river_material
    from river_fish import custom, expr, primitive
    C = contract()
    mel, kinds = u.MaterialEditingLibrary, u.CustomMaterialOutputType
    m = asset_reuse.fresh_material(MATERIAL)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    # (masked with a dithered soft edge, not translucent: a speck then has its own depth, so the dive's view (M_LundenDiveLook, a
    # post-process on the scene depth) fogs it by its own distance as the web's fog does; a translucent speck took the depth behind it)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("max_world_position_offset_displacement", float(C["rangeCm"]) * 1.6 + SPREAD * 75.0)
    weather = u.EditorAssetLibrary.load_asset(river_material.WEATHER)
    if not weather:
        raise RuntimeError("The river drift needs MPC_LundenWeather (run build_lighting.py)")
    pins = {"I": (expr(m, u.MaterialExpressionPerInstanceCustomData, -1200, -200, data_index=0, const_default_value=0.0), ""),
            "T": (expr(m, u.MaterialExpressionTime, -1200, -100), ""),
            "UV": (expr(m, u.MaterialExpressionTextureCoordinate, -1200, 0, coordinate_index=0), "")}
    for k, name in enumerate(("Sc", "DX", "DY", "Across", "WZ", "HW")):
        pins[name] = (primitive(m, name, k, -1200, 100 + 90 * k), "")
    place = custom(m, "Lunden river specks' place (RiverDriftUnder)", _place(C), {
        **pins, "World": (expr(m, u.MaterialExpressionWorldPosition, -1200, 700), ""),
        "Obj": (expr(m, u.MaterialExpressionObjectPositionWS, -1200, 760), "")}, -600, 0, kinds.CMOT_FLOAT3)
    shade = custom(m, "Lunden river specks' colour (RiverDriftUnder)", _look(C), {
        **{k: pins[k] for k in ("I", "T", "UV", "Sc", "HW")},
        "Daylight": (expr(m, u.MaterialExpressionCollectionParameter, -1200, 800, collection=weather, parameter_name="Daylight"), ""),
        "Gain": (expr(m, u.MaterialExpressionConstant, -1200, 900, r=river_material.display_gain()), "")}, -600, 400, kinds.CMOT_FLOAT4)
    rgb = expr(m, u.MaterialExpressionComponentMask, -300, 400, r=True, g=True, b=True, a=False)
    alpha = expr(m, u.MaterialExpressionComponentMask, -300, 600, r=False, g=False, b=False, a=True)
    for part in (rgb, alpha):
        if not mel.connect_material_expressions(shade, "", part, ""):
            raise RuntimeError("Cannot split the river specks' colour")
    for node, prop in ((place, u.MaterialProperty.MP_WORLD_POSITION_OFFSET), (rgb, u.MaterialProperty.MP_EMISSIVE_COLOR),
                       (alpha, u.MaterialProperty.MP_OPACITY_MASK)):
        if not mel.connect_material_property(node, "", prop):
            raise RuntimeError(f"Cannot wire {prop} of {MATERIAL}")
    mel.recompile_material(m)
    if not u.EditorAssetLibrary.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + MATERIAL)
    return m


def component(bp, mat):
    """The specks' instances (`Drift`) on the swim actor, hidden until a diver's eye is under the surface."""
    sub, lib = u.get_engine_subsystem(u.SubobjectDataSubsystem), u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    names = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = names.get("Drift")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=names.get("DefaultSceneRoot", handles[0]), new_class=u.InstancedStaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Drift")):
            raise RuntimeError(f"Could not add the river specks: {reason}")
    ism = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    ism.set_editor_property("static_mesh", u.EditorAssetLibrary.load_asset(PLANE))
    ism.set_editor_property("num_custom_data_floats", 1)
    ism.set_editor_property("cast_shadow", False)
    ism.set_collision_profile_name("NoCollision")
    ism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    ism.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
    ism.set_editor_property("can_ever_affect_navigation", False)
    ism.set_editor_property("visible", False)
    ism.set_material(0, mat)


def install(bp, me):
    """After river_dive.install (EyeUnder) and river_frame.install (WaterFrame); the event graph calls DriftStep after UpdateLook."""
    C = contract()
    component(bp, material())
    names = ("DriftSc", "DriftDX", "DriftDY", "DriftAcross", "DriftWater", "DriftHalf")  # (the custom primitive data 0 … 5)
    pp.variables(bp, {"DriftOn": pp.BOOL, **{name: pp.REAL for name in names}})
    for name in ("DriftOn", *names):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    g, _ = pp.function(bp, "DriftStep")
    drift = g.get("Drift")
    under = g.branch(g.get("EyeUnder"))
    h = g.fork(under, 400)
    h.branch(h.get("DriftOn"))
    h.run("SceneComponent:SetVisibility", h.get("Drift"), bNewVisibility=False, bPropagateToChildren=False)
    h.set("DriftOn", False)
    # the instances, once: each carries its index (the parcel i)
    ready = g.branch(g.op("Less_IntInt", A=g.pure(ISM + "GetInstanceCount", drift), B=C["count"]))
    i, done = g.count(0, C["count"] - 1)
    g.run(ISM + "AddInstance", g.get("Drift"), InstanceTransform=g.op("MakeTransform", Location="0,0,0", Scale=f"{SPREAD},{SPREAD},{SPREAD}"),
          bWorldSpace=False)
    g.run(ISM + "SetCustomDataValue", g.get("Drift"), InstanceIndex=i, CustomDataIndex=0, CustomDataValue=g.op("Conv_IntToDouble", InInt=i),
          bMarkRenderStateDirty=True)
    g = g.fork(done, 900)
    from river_fish_feed import join
    join(g, ready)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    frame = g.node_of(me + "WaterFrame", Point=eye)
    g.branch(pp.out(frame, "Found"))
    down = pp.out(frame, "Down")
    dn = g.node_of("KismetMathLibrary:BreakVector", InVec=down)
    ex = g.node_of("KismetMathLibrary:BreakVector", InVec=eye)
    g.set("DriftSc", g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pp.out(ex, "X"), B=pp.out(dn, "X")),
                          B=g.op("Multiply_DoubleDouble", A=pp.out(ex, "Y"), B=pp.out(dn, "Y"))))
    hw = g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=pp.out(frame, "WetNeg"), B=pp.out(frame, "WetPos")), B=0.5)
    values = (pp.out(dn, "X"), pp.out(dn, "Y"), pp.out(frame, "Across"), g.op("Subtract_DoubleDouble", A=pp.out(frame, "Water"), B=pp.out(ex, "Z")), hw)
    for name, value in zip(names[1:], values):
        g.set(name, value)
    g.run("SceneComponent:K2_SetWorldLocation", g.get("Drift"), NewLocation=eye, bSweep=False, bTeleport=True)
    for k, name in enumerate(names):
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Drift"), DataIndex=k, Value=g.get(name))
    g.branch(g.op("Not_PreBool", A=g.get("DriftOn")))
    g.run("SceneComponent:SetVisibility", g.get("Drift"), bNewVisibility=True, bPropagateToChildren=False)
    g.set("DriftOn", True)
