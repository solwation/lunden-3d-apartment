"""What grows, lies and drifts in Höje å, in the derived site level (#2345, #2665).

export-river-habitat.js writes the zone `river-habitat`: the web's own geometries for a field stone, a clump of ribbon weed, a
water-lily pad with its stem, a lily flower (src/riverfloraview.js) and a blue mussel (src/mussels.js), and the drift ribbon
lying on the water along src/riverdrift.js's smoothed centre line. measurements.json site.riverHabitat lists every instance
the web places (RiverFlora's stones, weed, pads and flowers on the drawn bed; musselSpots's bed) with its colour.

`import_model` imports the meshes (no Nanite, no collision, full-precision UVs: the ribbon's UV0 is the chainage in metres)
and gives them their materials:
- M_LundenRiverStone / M_LundenRiverWeed: the vertex shade times the instance's tone (per-instance custom data 0-2); the
  weed bends downstream by the web's lean and sways in the current (riverfloraview.js weedMat) by its height squared, out of
  step by where it stands (custom data 3) as World Position Offset.
- M_LundenRiverLily / M_LundenRiverLilyFlower: masked to the months of RIVER_FLORA.lilies (`months`, `bloom`), read from
  MPC_LundenVegetation.Month, as floraSeason does.
- M_LundenRiverMussel: the shell's vertex colours, MUSSELS.rough.
- M_LundenRiverDrift: the flecks of foam and the odd leaf drifting downstream (riverdriftview.js RiverDriftSurface). The web
  moves 300 quads round the camera every frame; here the ribbon's material draws them where the water carries them: the water's
  own coordinate (chainage - speed x the shared clock's seconds, MPC_LundenRiverHabitat.Seconds that BP_LundenRiverDriftClock
  writes from BP_LundenSky.Hour) is cut into cells `cellM` long and `lanes` wide, a cell holds a fleck with `chance`
  (the web's density per metre of river), the web's hash gives each its place in the cell, size, kind, colour and opacity, and
  the web's soft dot gives its shape. The lanes bend round the bridge piers in the ribbon's own geometry (DriftField.around).
  Translucent with the web's soft partial opacity (no depth write); lit like the water it lies on; nothing on the CPU per frame.

`build` puts the flora and mussels as foliage instances in the site level (one instanced draw per kind, culled at the web's
draw distances, no shadow, no collision) and the ribbon as one actor. Logs LUNDEN_RIVER_HABITAT_OK.
"""

import hashlib
import json
import math
import re

import unreal as u

import asset_reuse
import player_parts as pp
from prepare_nanite_materials import static_mesh_editor
import river_material

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
ZONE = "river-habitat"
KINDS = {"stones": "stone", "weeds": "weed", "lilies": "lily", "flowers": "flower"}
MATERIALS = {"stone": "M_LundenRiverStone", "weed": "M_LundenRiverWeed", "lily": "M_LundenRiverLily",
             "flower": "M_LundenRiverLilyFlower", "mussel": "M_LundenRiverMussel", "drift": "M_LundenRiverDrift",
             "musselOpen": "M_LundenRiverMussel"}  # #2969: the cracked shell, only on a picked mussel (river_mussels.py)
TINTED = ("stone", "weed")  # per-instance tone (custom data 0-2; the weed's sway phase in 3)
SKY_FILL = 0.35  # *guess*: the share of a fleck's colour the open sky lights it with, matched by eye to the web's pale flecks in shade
CLOCK = "MPC_LundenRiverHabitat"  # Seconds: the shared sky hour x 3600, which carries the drift
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
CLOCK_NAME = "BP_LundenRiverDriftClock"

SEASON = "return Month >= From - 0.5 && Month <= To + 0.5 ? 1.0 : 0.0;"
TONE = "return Shade.rgb * float3(R, G, B);"
# riverfloraview.js weedMat: x += k (lean + sway sin(t w + ph)) / 0.75, z += k 0.6 sway sin(0.73 t w + 1.9 ph) / 0.75, k = y^2,
# in the clump's own frame before its instance scale; Unreal local X = web x, Y = web z (cm).
WEED_SWAY = """float k = Height.x * Height.x;
float w = Hz * 6.2831853;
float a = (Lean + Sway * sin(Time * w + Phase)) / 0.75;
float c = Sway * 0.6 / 0.75 * sin(Time * w * 0.73 + Phase * 1.9);
return float3(a, c, 0.0) * k * 100.0;"""


def drift_code(d):
    """HLSL of M_LundenRiverDrift: float4(linear colour, opacity) of the fleck (if any) under this point of the ribbon."""
    leaves = d["leaf"]["colors"]
    pick = "".join(f"if (n == {i}) col = float3({c[0]}, {c[1]}, {c[2]});\n" for i, c in enumerate(leaves))
    return f"""struct DriftHash {{
  float H(int i, int j, int k) {{
    uint h = ((uint)(i + 1) * 0x9e3779b1u) ^ ((uint)(j + 0x632be5ab) * 0x85ebca6bu) ^ ((uint)(k + 1) * 0xc2b2ae35u);
    h ^= h >> 15; h *= 0x2c1b3c6du; h ^= h >> 12; h *= 0x297a2d39u; h ^= h >> 15;
    return (float)h / 4294967296.0;
  }}
}};
DriftHash f;
float cell = {d['cellM']};
float lanes = {d['lanes']}.0;
float q = Chain - {d['speed']} * Seconds;
float cj = floor(q / cell);
float ck = floor((Lane + 1.0) * 0.5 * lanes);
if (ck < 0.0 || ck >= lanes) return float4(0.0, 0.0, 0.0, 0.0);
int j = (int)cj, k = (int)ck;
if (f.H(j, k, 1) >= {d['chance']}) return float4(0.0, 0.0, 0.0, 0.0);
bool leaf = f.H(j, k, 2) < {d['leaf']['share']};
float r1 = f.H(j, k, 3), r3 = f.H(j, k, 4);
float rb = leaf ? lerp({d['leaf']['size'][0]}, {d['leaf']['size'][1]}, r1) : lerp({d['size'][0]}, {d['size'][1]}, r1);
float ra = rb * (leaf ? {d['leaf']['stretch']} : {d['stretch']});
float lw = max(Half, 0.05);
float wide = 2.0 / lanes;
float cq = (cj + 0.5) * cell + (f.H(j, k, 5) * 2.0 - 1.0) * max(0.0, cell * 0.5 - ra);
float cv = -1.0 + (ck + 0.5) * wide + (f.H(j, k, 6) * 2.0 - 1.0) * max(0.0, wide * 0.5 - ra / lw);
float da = q - cq;
float dc = (Lane - cv) * lw;
float w = leaf ? r1 * 2.0 - 1.0 : 0.0;
float l = sqrt(1.0 + w * w);
float ax = (da + dc * w) / l, ay = (dc - da * w) / l;
float r = sqrt((ax / ra) * (ax / ra) + (ay / rb) * (ay / rb));
float a = saturate((1.0 - r) / 0.45);
a = a * a * (3.0 - 2.0 * a);
float t = saturate(min(Chain, {d['lengthM']} - Chain) / {d['endFade']});
float ends = t * t * (3.0 - 2.0 * t);
float fade = 1.0 - smoothstep({d['drawDistanceCm'] * 0.75}, {d['drawDistanceCm']}, length(WorldCm - EyeCm));
float3 col = float3({d['color'][0]}, {d['color'][1]}, {d['color'][2]});
float alpha = lerp({d['alpha'][0]}, {d['alpha'][1]}, r3);
if (leaf) {{
  int n = (int)floor(r3 * {len(leaves)}.0);
  {pick}  alpha = {d['leaf']['alpha']};
}}
return float4(col, a * alpha * ends * fade);"""


def custom(m, label, code, inputs, x, y, output):
    node = MEL.create_material_expression(m, u.MaterialExpressionCustom, x, y)
    node.set_editor_property("description", label)
    node.set_editor_property("code", code)
    node.set_editor_property("output_type", output)
    pins = []
    for name in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    for name, (source, out) in inputs.items():
        if not MEL.connect_material_expressions(source, out, node, name):
            raise RuntimeError(f"{label}: cannot connect {name}")
    return node


def expr(m, kind, x, y, **props):
    node = MEL.create_material_expression(m, kind, x, y)
    for key, value in props.items():
        node.set_editor_property(key, value)
    return node


def const(m, value, x, y):
    return expr(m, u.MaterialExpressionConstant, x, y, r=float(value))


def mask(m, source, channels, x, y):
    node = expr(m, u.MaterialExpressionComponentMask, x, y, r="r" in channels, g="g" in channels, b="b" in channels, a="a" in channels)
    if not MEL.connect_material_expressions(source, "", node, ""):
        raise RuntimeError("Cannot mask " + channels)
    return node


def wire(m, pairs, name):
    for source, prop in pairs:
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire {name}'s {prop}")
    MEL.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + name)
    return m


def new_material(folder, name, two_sided=False, masked=False):
    m = asset_reuse.fresh_material(f"{folder}/{name}")  # #3161: emptied in place, not deleted
    m.set_editor_property("two_sided", two_sided)
    if masked:
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    return m


def per_instance(m, index, x, y):
    return expr(m, u.MaterialExpressionPerInstanceCustomData, x, y, data_index=index, const_default_value=1.0)


def tinted_material(folder, kind, spec):
    """The vertex shade times the instance tone; the weed also sways."""
    m = new_material(folder, MATERIALS[kind], two_sided=kind == "weed")
    colour = custom(m, f"Lunden river {kind} tone (riverfloraview.js)", TONE, {
        "Shade": (expr(m, u.MaterialExpressionVertexColor, -1000, 0), ""),
        "R": (per_instance(m, 0, -1000, 100), ""), "G": (per_instance(m, 1, -1000, 200), ""), "B": (per_instance(m, 2, -1000, 300), ""),
    }, -600, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    pairs = [(colour, u.MaterialProperty.MP_BASE_COLOR), (const(m, 1.0, -300, 200), u.MaterialProperty.MP_ROUGHNESS),
             (const(m, 0.2, -300, 300), u.MaterialProperty.MP_SPECULAR)]
    if kind == "weed":
        w = spec["weed"]
        sway = custom(m, "Lunden river weed in the current (riverfloraview.js weedMat)", WEED_SWAY, {
            "Height": (expr(m, u.MaterialExpressionTextureCoordinate, -1000, 500, coordinate_index=0), ""),
            "Time": (expr(m, u.MaterialExpressionTime, -1000, 600), ""),
            "Phase": (per_instance(m, 3, -1000, 700), ""),
            "Lean": (const(m, w["lean"], -1000, 800), ""), "Sway": (const(m, w["sway"], -1000, 900), ""),
            "Hz": (const(m, w["hz"], -1000, 1000), ""),
        }, -600, 600, u.CustomMaterialOutputType.CMOT_FLOAT3)
        world = expr(m, u.MaterialExpressionTransform, -300, 600,
                     transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                     transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        if not MEL.connect_material_expressions(sway, "", world, ""):
            raise RuntimeError("Cannot turn the weed's sway into world space")
        pairs.append((world, u.MaterialProperty.MP_WORLD_POSITION_OFFSET))
    return wire(m, pairs, MATERIALS[kind])


def season_material(folder, kind, months):
    """A lily pad or flower in its months only (floraSeason): masked by MPC_LundenVegetation.Month."""
    calendar = ASSETS.load_asset(river_material.CALENDAR)
    if not calendar:
        raise RuntimeError("The lilies need MPC_LundenVegetation (run build_seasons.py)")
    m = new_material(folder, MATERIALS[kind], two_sided=True, masked=True)
    season = custom(m, f"Lunden river {kind} season (riverflora.js floraSeason)", SEASON, {
        "Month": (expr(m, u.MaterialExpressionCollectionParameter, -900, 300, collection=calendar, parameter_name="Month"), ""),
        "From": (const(m, months[0], -900, 400), ""), "To": (const(m, months[1], -900, 500), ""),
    }, -500, 300, u.CustomMaterialOutputType.CMOT_FLOAT1)
    return wire(m, [(expr(m, u.MaterialExpressionVertexColor, -500, 0), u.MaterialProperty.MP_BASE_COLOR),
                    (season, u.MaterialProperty.MP_OPACITY_MASK), (const(m, 1.0, -300, 150), u.MaterialProperty.MP_ROUGHNESS),
                    (const(m, 0.2, -300, 220), u.MaterialProperty.MP_SPECULAR)], MATERIALS[kind])


def mussel_material(folder, spec):
    m = new_material(folder, MATERIALS["mussel"])
    return wire(m, [(expr(m, u.MaterialExpressionVertexColor, -500, 0), u.MaterialProperty.MP_BASE_COLOR),
                    (const(m, spec["mussel"]["roughness"], -300, 150), u.MaterialProperty.MP_ROUGHNESS),
                    (const(m, spec["mussel"]["metalness"], -300, 220), u.MaterialProperty.MP_METALLIC)], MATERIALS["mussel"])


def clock_collection(folder):
    """MPC_LundenRiverHabitat.Seconds: BP_LundenRiverDriftClock writes the sky's hour x 3600 into it every frame."""
    path = f"{folder}/{CLOCK}"
    # #3161: an existing collection is kept (and its Seconds with its id, which the drift material and the clock refer to)
    asset = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if asset is not None and not isinstance(asset, u.MaterialParameterCollection):
        ASSETS.delete_asset(path)
        asset = None
    if asset is None:
        asset = u.AssetToolsHelpers.get_asset_tools().create_asset(CLOCK, folder, u.MaterialParameterCollection,
                                                                   u.MaterialParameterCollectionFactoryNew())
    kept = [p for p in asset.get_editor_property("scalar_parameters") if str(p.get_editor_property("parameter_name")) == "Seconds"]
    seconds = kept[0] if kept else u.CollectionScalarParameter()
    seconds.set_editor_property("parameter_name", "Seconds")
    seconds.set_editor_property("default_value", 13 * 3600.0)
    asset.set_editor_property("scalar_parameters", [seconds])
    asset.set_editor_property("vector_parameters", [])
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + path)
    return asset


def drift_material(folder, spec):
    clock = clock_collection(folder)
    m = new_material(folder, MATERIALS["drift"])
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)  # (the web's soft partial opacity, as the fish's water)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    fleck = custom(m, "Lunden river drift (riverdriftview.js RiverDriftSurface)", drift_code(spec["drift"]), {
        "Chain": (mask(m, expr(m, u.MaterialExpressionTextureCoordinate, -1400, 0, coordinate_index=0), "r", -1200, 0), ""),
        "Lane": (mask(m, expr(m, u.MaterialExpressionTextureCoordinate, -1400, 100, coordinate_index=0), "g", -1200, 100), ""),
        "Half": (mask(m, expr(m, u.MaterialExpressionTextureCoordinate, -1400, 200, coordinate_index=1), "r", -1200, 200), ""),
        "Seconds": (expr(m, u.MaterialExpressionCollectionParameter, -1200, 300, collection=clock, parameter_name="Seconds"), ""),
        "WorldCm": (expr(m, u.MaterialExpressionWorldPosition, -1200, 400), ""),
        "EyeCm": (expr(m, u.MaterialExpressionCameraPositionWS, -1200, 500), ""),
    }, -800, 200, u.CustomMaterialOutputType.CMOT_FLOAT4)
    opacity = mask(m, fleck, "a", -400, 300)
    # the open sky's light on a fleck lying in a shadow (the web's flecks take no shadow; translucency here gets too little sky)
    weather = ASSETS.load_asset(river_material.WEATHER)
    if not weather:
        raise RuntimeError("The drift needs MPC_LundenWeather (run build_lighting.py)")
    sky = custom(m, "Lunden river drift sky fill", f"return Colour * {SKY_FILL} * saturate(Daylight) * {river_material.display_gain()};", {
        "Colour": (mask(m, fleck, "rgb", -900, 600), ""),
        "Daylight": (expr(m, u.MaterialExpressionCollectionParameter, -900, 700, collection=weather, parameter_name="Daylight"), ""),
    }, -500, 650, u.CustomMaterialOutputType.CMOT_FLOAT3)
    return wire(m, [(mask(m, fleck, "rgb", -400, 100), u.MaterialProperty.MP_BASE_COLOR),
                    (opacity, u.MaterialProperty.MP_OPACITY), (sky, u.MaterialProperty.MP_EMISSIVE_COLOR), (const(m, 1.0, -300, 450), u.MaterialProperty.MP_ROUGHNESS),
                    (const(m, 0.2, -300, 520), u.MaterialProperty.MP_SPECULAR)], MATERIALS["drift"])


def flat(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def meshes_in(folder, nodes):
    """{kind: static mesh} for spec["nodes"]; the longest node name that ends a mesh's name wins (lily vs lily-flower)."""
    found = {}
    by_flat = sorted(((flat(node), kind) for kind, node in nodes.items()), key=lambda p: -len(p[0]))
    for path in ASSETS.list_assets(folder, recursive=True):
        asset = ASSETS.load_asset(path)
        if isinstance(asset, u.StaticMesh):
            name = flat(asset.get_name())
            for node, kind in by_flat:
                if name.endswith(node):
                    found.setdefault(kind, []).append(asset)
                    break
    missing = [k for k in nodes if len(found.get(k, [])) != 1]
    if missing:
        raise RuntimeError(f"Expected one static mesh each in {folder} for {missing}, got {[(k, len(found.get(k, []))) for k in missing]}")
    return {k: found[k][0] for k in nodes}


def fingerprint(folder, spec):
    meshes = meshes_in(folder, spec["nodes"])
    data = {"packages": sorted(ASSETS.list_assets(folder, recursive=True)), "meshes": {}}
    for kind, mesh in meshes.items():
        material = mesh.get_material(0)
        if not material or material.get_name() != MATERIALS[kind]:
            raise RuntimeError(f"{mesh.get_name()} lost {MATERIALS[kind]}")
        data["meshes"][kind] = [mesh.get_path_name(), material.get_path_name()]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(data["packages"])


def import_model(glb, folder, model, overrides=None):
    """The six meshes as static meshes (no Nanite, no collision, full-precision UVs, the glTF vertex colours kept), then
    their materials."""
    pipe = u.InterchangeGenericAssetsPipeline()
    meshes = pipe.get_editor_property("mesh_pipeline")
    for prop, value in (("combine_static_meshes", False), ("build_nanite", False), ("import_collision", False)):
        try:
            meshes.set_editor_property(prop, value)
        except Exception:  # (not present in every engine build; checked on the result below)
            pass
    pipe.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("force_all_mesh_as_type", u.InterchangeForceMeshType.IFMT_STATIC_MESH)
    common.set_editor_property("recompute_normals", False)
    common.set_editor_property("use_full_precision_u_vs", True)
    stack = u.InterchangePipelineStackOverride()
    stack.add_pipeline(pipe)
    task = u.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = folder
    task.automated = True
    task.save = True
    task.replace_existing = True
    task.options = stack
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    found = meshes_in(folder, model["nodes"])
    materials = {kind: tinted_material(folder, kind, model) for kind in TINTED}
    materials["lily"] = season_material(folder, "lily", model["season"]["leaves"])
    materials["flower"] = season_material(folder, "flower", model["season"]["bloom"])
    materials["mussel"] = mussel_material(folder, model)
    if "musselOpen" in model["nodes"]:
        materials["musselOpen"] = materials["mussel"]
    materials["drift"] = drift_material(folder, model)
    editor = static_mesh_editor()
    for kind, mesh in found.items():
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.get_editor_property("enabled"):
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        mesh.set_material(0, materials[kind])
        editor.remove_collisions(mesh)
        body = mesh.get_editor_property("body_setup")
        if body:
            body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        if not ASSETS.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError("Cannot save " + mesh.get_path_name())


def location_key(v):
    return (round(v.x), round(v.y), round(v.z))


def transform(t):
    x, y, z, yaw, roll, sx, sy, sz = t
    return u.Transform(location=u.Vector(x, y, z), rotation=u.Rotator(roll=roll, pitch=0.0, yaw=yaw), scale=u.Vector(sx, sy, sz))


def instance_transform(comp, i):
    r = comp.get_instance_transform(i, True)
    if isinstance(r, tuple):
        r = r[-1] if isinstance(r[-1], u.Transform) else r[0]
    return r


def foliage_type(folder, kind, mesh, cull_cm, sway):
    ft = u.AssetToolsHelpers.get_asset_tools().create_asset(
        f"FT_LundenRiver_{kind}", folder, u.FoliageType_InstancedStaticMesh, u.FoliageType_InstancedStaticMeshFactory())
    ft.set_editor_property("mesh", mesh)
    ft.set_editor_property("cast_shadow", False)  # (the web's flora casts none)
    ft.set_editor_property("cull_distance", u.Int32Interval(min=int(cull_cm * 0.85), max=int(cull_cm)))
    ft.set_editor_property("evaluate_world_position_offset", sway)
    if not ASSETS.save_loaded_asset(ft, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + ft.get_path_name())
    return ft


def clock_class(folder, sky_class):
    """BP_LundenRiverDriftClock: every frame MPC_LundenRiverHabitat.Seconds = BP_LundenSky.Hour x 3600 (the shared room time),
    so every Windows player sees the same flecks at the same place, also one who joins later."""
    path = folder + "/" + CLOCK_NAME
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor.static_class())
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CLOCK_NAME, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + path)
    me = pp.class_path(path) + ":"
    pp.variables(bp, {"Sky": pp.BP.get_object_reference_type(u.Actor.static_class()), "Seconds": pp.REAL})
    g, _ = pp.function(bp, "Advance")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    hour = g.op("FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999)
    g.set("Seconds", g.op("Multiply_DoubleDouble", A=hour, B=3600.0))
    g.run("KismetMaterialLibrary:SetScalarParameterValue", Collection=f"/Game/Lunden/Generated/{ZONE}/{CLOCK}.{CLOCK}",
          ParameterName="Seconds", ParameterValue=g.get("Seconds"))
    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    events.set("Sky", events.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    pp.event(events, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    events.run(me + "Advance")
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return bp.generated_class()


def build(spec, folder, spawner):
    if not spec:
        return
    if spec.get("version") != 1:
        raise RuntimeError("measurements.json site.riverHabitat has an unknown version: export again")
    meshes = meshes_in("/Game/Lunden/Generated/" + ZONE, spec["nodes"])
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    world = editor.get_editor_world() if editor else u.EditorLevelLibrary.get_editor_world()
    if not world:
        raise RuntimeError("No editor world for the river habitat's foliage")
    sub = folder + "/RiverHabitat"
    tones = {}
    counts = {}
    rows_by_kind = {KINDS[k]: rows for k, rows in spec["flora"].items()}
    rows_by_kind["mussel"] = spec["mussels"]
    for kind, rows in rows_by_kind.items():
        if not rows:
            continue
        cull = spec["musselDrawDistanceCm"] if kind == "mussel" else spec["drawDistanceCm"]
        ft = foliage_type(sub, kind, meshes[kind], cull, kind == "weed")
        u.InstancedFoliageActor.add_instances(world, ft, [transform(r["t"]) for r in rows])
        counts[kind] = len(rows)
        if kind in TINTED:
            # the tone, and for the weed its sway phase (riverfloraview.js: x * 1.7 + z * 2.3 of its place, web metres)
            tones[meshes[kind].get_path_name()] = {
                location_key(u.Vector(*r["t"][:3])): [*r["c"], r["t"][0] / 100 * 1.7 + r["t"][1] / 100 * 2.3] for r in rows}
    bound = {}
    for ifa in u.GameplayStatics.get_all_actors_of_class(world, u.InstancedFoliageActor):
        for comp in ifa.get_components_by_class(u.InstancedStaticMeshComponent):
            want = tones.get(comp.static_mesh.get_path_name()) if comp.static_mesh else None
            if not want:
                continue
            comp.set_num_custom_data_floats(4)
            hit = 0
            n = comp.get_instance_count()
            for i in range(n):
                data = want.get(location_key(instance_transform(comp, i).translation))
                if data:
                    for channel, value in enumerate(data):
                        if not comp.set_custom_data_value(i, channel, value, i == n - 1 and channel == 3):
                            raise RuntimeError(f"{comp.static_mesh.get_name()}: cannot set the tone of {i}:{channel}")
                    hit += 1
            bound[comp.static_mesh.get_name()] = hit
    for path, want in tones.items():
        name = path.rsplit(".", 1)[-1]
        if bound.get(name) != len(want):
            raise RuntimeError(f"{name}: tones for {bound.get(name)} of {len(want)} instances")
    drift = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator())
    drift.set_actor_label("River drift")
    drift.tags = [u.Name("river-habitat:drift")]
    comp = drift.static_mesh_component
    comp.set_static_mesh(meshes["drift"])
    comp.set_collision_profile_name("NoCollision")
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", False)
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the drift's clock")
    clock = spawner.spawn_actor_from_class(clock_class(folder, sky_class), u.Vector(0, 0, 0), u.Rotator())
    clock.set_actor_label("River drift clock")
    clock.tags = [u.Name("river-habitat:clock")]
    u.log(f"LUNDEN_RIVER_HABITAT_OK {json.dumps(counts, sort_keys=True)}, tones {json.dumps(bound, sort_keys=True)}, "
          f"drift ribbon {spec['drift']['stations']} stations over {spec['drift']['lengthM']} m")
