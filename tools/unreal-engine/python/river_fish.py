"""The fish in Höje å and the rings they leave on the water, in the derived site level (#2345, #2664).

export-river-fish.js writes one static mesh per species of the web's RIVER_FISH (Foundry's light fish through src/riverfishmodel.js, the
species' own size and colours) and the rise ring in the zone `river-fish`, and bakes a loop of the web's own pure swim and
school functions (src/riverfishswim.js, src/riverfishschool.js presentAt: loose schools, still moments in the lee of a stone
or lily patch, quick takes at the surface) into `measurements.json` site.riverFish. Nothing of it depends on the hour, so
the loop (a divisor of a day, its seam eased over the last minute) is played at BP_LundenSky.Hour x 3600 mod its length:
every Windows player, and one who joins later, sees the same fish at the same place.

BP_LundenRiverFish (one per fish) puts its static mesh at the key the clock gives (fixed-step binary search, straight
interpolation), wags it about the web's RIVER_FISH.wag and hands the water line under it to the material. Far from the
fish's whole stretch it does nothing. BP_LundenRiverFishRings shows the loop's rings (shared rises and school takes) from a
small pool of ring meshes within the fish's draw distance.

M_LundenRiverFish draws each fish where it really swims, under the opaque water surface (#2952: not the web's flattened
shape painted on the water): a translucent lit material without the depth test that does its own test against the scene
depth. Seen from above the water it shows the fish wherever the first opaque thing along the view ray is the water surface
(or something further away), so the banks and the bridges still hide it; the light lost through the surface (Schlick's
Fresnel for water) and through the water on the way (`VISIBILITY_CM`, *guess* for a turbid lowland stream) fade it and
shift it toward the water's own colour. #2967: on top of that, as on the web (riverfish.js), a fish fades with its share of
the swim column (site.riverFish.depthFade) toward the darkened water tone, nearly gone at the bed. From under the water (a diver) it is an ordinary depth-tested fish. The tail's
flex is the web's (src/Foundry's bend, realism-foundry-3d/swim.js) as a World Position Offset. Logs LUNDEN_RIVER_FISH_OK.
"""

import hashlib
import json
import math
import re

import unreal as u

import asset_reuse
import player_parts as pp
from river_ducks import find_key
import river_material
import river_fish_catch
import river_fish_feed  # #2969: fed and scared by a swimmer (a local offset over the shared place)
import river_shark  # #2965: the weekly shark, imported and drawn with the fish

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
MEL = u.MaterialEditingLibrary
ZONE = "river-fish"
FISH_MATERIAL = "M_LundenRiverFish"
RING_MATERIAL = "M_LundenRiverFishRing"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
FISH_NAME = "BP_LundenRiverFish"
RINGS_NAME = "BP_LundenRiverFishRings"
ARRAY = "KismetArrayLibrary:"
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
BODY = BP.get_object_reference_type(u.StaticMeshComponent.static_class())
VISIBILITY_CM = 120.0  # *guess*: light through Höje å's water falls to 1/e over this path (a turbid lowland stream)
SURFACE_SLACK_CM = 10.0  # the scene point may lie this far above the water line and still count as the water surface
RING_POOL = 16  # rings drawn at once (the web's loop rarely has more than a handful near the eye)
RING_WINDOW = 48  # loop rings scanned per frame from the oldest one that may still be alive
SEASON_VARS = {"LeafStart": pp.INT, "LeafEnd": pp.INT, "WinterOffset": pp.INT, "Offset": pp.INT}
GATE_CM = 3000.0  # beyond the fish's whole stretch plus this, its controller does nothing (it is far past the draw distance)
FISH_VARS = {
    **SEASON_VARS,
    "Fish": ACTOR, "Body": BODY, "Sky": ACTOR, "Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC),
    "Yaws": pp.array(pp.ROT), "Speeds": pp.array(pp.REAL), "Waters": pp.array(pp.REAL), "LoopLength": pp.REAL,
    "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT, "Phase": pp.REAL,
    "WagDegrees": pp.REAL, "WagRate": pp.REAL, "Home": pp.VEC, "Reach": pp.REAL, "Updates": pp.INT,
}
RING_VARS = {
    **SEASON_VARS,
    "Sky": ACTOR, "Pool": pp.array(BODY), "Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC),
    "Lives": pp.array(pp.REAL), "Starts": pp.array(pp.REAL), "Ends": pp.array(pp.REAL), "Glows": pp.array(pp.REAL),
    "LoopLength": pp.REAL, "MaxLife": pp.REAL, "DrawDistance": pp.REAL, "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT,
    "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT, "Slot": pp.INT, "Shown": pp.INT,
}

# HLSL of M_LundenRiverFish: float4(colour, opacity). WaterZ (cm) comes from the component's custom primitive data 0.
FISH_SHADE = f"""float3 eye = EyeCm;
float3 d = WorldCm - eye;
float dist = max(length(d), 0.001);
float3 dir = d / dist;
float scale = PixelDepth / dist;
float under = WaterZ - WorldCm.z;
float vis = SceneDepth >= PixelDepth - 2.0 ? 1.0 : 0.0;
float path = 0.0;
if (eye.z > WaterZ && under > 0.0 && dir.z < -0.0001) {{
  float t = (WaterZ - eye.z) / dir.z;
  float sceneZ = eye.z + dir.z * SceneDepth / max(scale, 0.0001);
  vis = sceneZ <= WaterZ + {SURFACE_SLACK_CM} ? 1.0 : 0.0;
  float c = saturate(-dir.z);
  vis *= 1.0 - (0.02 + 0.98 * pow(1.0 - c, 5.0));
  path = dist - t;
}} else if (eye.z <= WaterZ) {{
  path = dist;
}}
float clear = exp(-path / {VISIBILITY_CM});
float3 colour = lerp(Skin.rgb, Water, (1.0 - clear) * Murk);
// #2967: the web's depth rule (riverfish.js): from above the water a fish fades with its share of the swim column toward
// the darkened water tone, nearly gone at the bed (less light reaches it down there and more scattered light veils it)
float fade = eye.z > WaterZ ? smoothstep(ClearDepth, 1.0, saturate(under / ColumnCm)) : 0.0;
colour = lerp(colour, Deep, DeepTint * fade);
return float4(colour, vis * clear * (1.0 - (1.0 - DeepOpacity) * fade));"""
# The web's flex (Foundry's bend): x += amplitude * tail^2 * sin(time * frequency + phase - tail * waves), in the fish's own frame.
FISH_FLEX = """float tail = Tail.x;
return float3(Tail.y * 100.0 * tail * tail * sin(Time * Frequency + Phase - tail * Waves), 0.0, 0.0);"""
RING_SHADE = "return Glow * (Night + (1.0 - Night) * saturate(Daylight)) * Gain;"


def linear(colour):
    """An sRGB colour as the web writes it (0xrrggbb or "#rrggbb") as a linear colour."""
    rgb = colour.to_bytes(3, "big") if isinstance(colour, int) else bytes.fromhex(colour.lstrip("#"))
    c = u.LinearColor()
    c.set_from_srgb(u.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    return c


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


def primitive(m, name, index, x, y):
    return expr(m, u.MaterialExpressionScalarParameter, x, y, parameter_name=name, use_custom_primitive_data=True,
                primitive_data_index=index)


def mask(m, source, channels, x, y):
    node = expr(m, u.MaterialExpressionComponentMask, x, y, r="r" in channels, g="g" in channels, b="b" in channels, a="a" in channels)
    if not MEL.connect_material_expressions(source, "", node, ""):
        raise RuntimeError("Cannot mask " + channels)
    return node


def new_material(folder, name):
    """#3161: the material emptied in place (asset_reuse.fresh_material), so the fish meshes keep their reference."""
    return asset_reuse.fresh_material(f"{folder}/{name}")


def fish_material(folder, spec):
    m = new_material(folder, FISH_MATERIAL)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("disable_depth_test", True)
    water = linear(spec["water"])
    fade = spec.get("depthFade")
    if not fade:
        raise RuntimeError("Export site.riverFish again with the depth fade (#2967)")
    # riverfish.js deepTone: THREE.Color(COLORS.water) (linear, three.js colour management) x look.deepTone
    k = float(fade["deepTone"])
    deep = u.LinearColor(water.r * k, water.g * k, water.b * k, 1.0)
    shade = custom(m, "Lunden river fish under the water surface (#2664)", FISH_SHADE, {
        "EyeCm": (expr(m, u.MaterialExpressionCameraPositionWS, -1100, 0), ""),
        "WorldCm": (expr(m, u.MaterialExpressionWorldPosition, -1100, 100), ""),
        "PixelDepth": (expr(m, u.MaterialExpressionPixelDepth, -1100, 200), ""),
        "SceneDepth": (expr(m, u.MaterialExpressionSceneDepth, -1100, 300), ""),
        "WaterZ": (primitive(m, "WaterZ", 0, -1100, 400), ""),
        "Skin": (expr(m, u.MaterialExpressionVertexColor, -1100, 500), ""),
        "Water": (expr(m, u.MaterialExpressionConstant3Vector, -1100, 600, constant=u.LinearColor(water.r, water.g, water.b, 1.0)), ""),
        "Murk": (expr(m, u.MaterialExpressionConstant, -1100, 700, r=float(spec["murk"]) + 0.3), ""),
        "ColumnCm": (expr(m, u.MaterialExpressionConstant, -1400, 0, r=float(fade["columnCm"])), ""),
        "ClearDepth": (expr(m, u.MaterialExpressionConstant, -1400, 100, r=float(fade["clearDepth"])), ""),
        "DeepTint": (expr(m, u.MaterialExpressionConstant, -1400, 200, r=float(fade["deepTint"])), ""),
        "DeepOpacity": (expr(m, u.MaterialExpressionConstant, -1400, 300, r=float(fade["deepOpacity"])), ""),
        "Deep": (expr(m, u.MaterialExpressionConstant3Vector, -1400, 400, constant=u.LinearColor(deep.r, deep.g, deep.b, 1.0)), ""),
    }, -600, 200, u.CustomMaterialOutputType.CMOT_FLOAT4)
    flex = custom(m, "Lunden river fish tail flex (Foundry's bend)", FISH_FLEX, {
        "Tail": (expr(m, u.MaterialExpressionTextureCoordinate, -1100, 900, coordinate_index=0), ""),
        "Time": (expr(m, u.MaterialExpressionTime, -1100, 1000), ""),
        "Phase": (primitive(m, "Phase", 1, -1100, 1100), ""),
        "Frequency": (expr(m, u.MaterialExpressionConstant, -1100, 1200, r=float(spec["flex"]["frequency"])), ""),
        "Waves": (expr(m, u.MaterialExpressionConstant, -1100, 1300, r=float(spec["flex"]["waves"])), ""),
    }, -600, 900, u.CustomMaterialOutputType.CMOT_FLOAT3)
    world = expr(m, u.MaterialExpressionTransform, -300, 900,
                 transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    if not MEL.connect_material_expressions(flex, "", world, ""):
        raise RuntimeError("Cannot turn the fish flex into world space")
    for source, prop in ((mask(m, shade, "rgb", -300, 100), u.MaterialProperty.MP_BASE_COLOR),
                         (mask(m, shade, "a", -300, 300), u.MaterialProperty.MP_OPACITY),
                         (expr(m, u.MaterialExpressionConstant, -300, 450, r=1.0), u.MaterialProperty.MP_ROUGHNESS),
                         (expr(m, u.MaterialExpressionConstant, -300, 550, r=0.2), u.MaterialProperty.MP_SPECULAR),
                         (world, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire the river fish material's {prop}")
    MEL.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + FISH_MATERIAL)
    return m


def ring_material(folder, spec):
    m = new_material(folder, RING_MATERIAL)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)
    weather = ASSETS.load_asset(river_material.WEATHER)
    if not weather:
        raise RuntimeError("The fish rings need MPC_LundenWeather (run build_lighting.py)")
    glow = custom(m, "Lunden river fish ring (riverfish.js ring glow)", RING_SHADE, {
        "Glow": (primitive(m, "Glow", 0, -900, 0), ""),
        "Night": (expr(m, u.MaterialExpressionConstant, -900, 100, r=float(spec["ring"]["night"])), ""),
        "Daylight": (expr(m, u.MaterialExpressionCollectionParameter, -900, 200, collection=weather, parameter_name="Daylight"), ""),
        "Gain": (expr(m, u.MaterialExpressionConstant, -900, 300, r=river_material.display_gain()), ""),
    }, -500, 0, u.CustomMaterialOutputType.CMOT_FLOAT1)
    if not MEL.connect_material_property(glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Cannot wire the fish ring's glow")
    MEL.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + RING_MATERIAL)
    return m


def flat(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def meshes_in(folder, nodes):
    found = {}
    for path in ASSETS.list_assets(folder, recursive=True):
        asset = ASSETS.load_asset(path)
        if isinstance(asset, u.StaticMesh):
            for node in nodes:
                if flat(asset.get_name()).endswith(flat(node)):
                    found.setdefault(node, []).append(asset)
    missing = [n for n in nodes if len(found.get(n, [])) != 1]
    if missing:
        raise RuntimeError(f"Expected one static mesh each in {folder} for {missing}, got {[(n, len(found.get(n, []))) for n in missing]}")
    return {n: found[n][0] for n in nodes}


def nodes_of(spec):
    shark = river_shark.nodes_of(spec["shark"]) if spec.get("shark") else []
    return [row["node"] for row in spec["species"]] + [spec["ringNode"]] + shark


def fingerprint(folder, spec):
    meshes = meshes_in(folder, nodes_of(spec))
    data = {"packages": sorted(ASSETS.list_assets(folder, recursive=True)), "meshes": {}}
    for node, mesh in meshes.items():
        material = mesh.get_material(0)
        want = RING_MATERIAL if node == spec["ringNode"] else FISH_MATERIAL
        if spec.get("shark") and node in river_shark.nodes_of(spec["shark"]):
            want = river_shark.material_name(spec["shark"], node, FISH_MATERIAL)
        if not material or material.get_name() != want:
            raise RuntimeError(f"{mesh.get_name()} lost {want}")
        if (spec.get("shark") and node == spec["shark"]["nodes"]["wake"]
                and not river_shark.wake_light_matches(material, spec["ring"]["night"])):
            raise RuntimeError(f"{mesh.get_name()}: the wake lost the water's daylight opacity")
        data["meshes"][node] = [mesh.get_path_name(), material.get_path_name()]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(data["packages"])


def import_model(glb, folder, model, overrides=None):
    """The species meshes and the ring as static meshes (no Nanite: the material is translucent), full-precision UV0 (the
    flex), the glTF vertex colours kept, then the two materials."""
    pipe = u.InterchangeGenericAssetsPipeline()
    meshes = pipe.get_editor_property("mesh_pipeline")
    for prop, value in (("combine_static_meshes", False), ("build_nanite", False)):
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
    found = meshes_in(folder, nodes_of(model))
    fish = fish_material(folder, model)
    ring = ring_material(folder, model)
    shark = model.get("shark")
    opaque, wake = river_shark.materials(folder, model["ring"]["night"]) if shark else (None, None)
    for node, mesh in found.items():
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.get_editor_property("enabled"):
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        if shark and node in river_shark.nodes_of(shark):
            mesh.set_material(0, river_shark.material_for(shark, node, fish, opaque, wake))
        else:
            mesh.set_material(0, ring if node == model["ringNode"] else fish)
        body = mesh.get_editor_property("body_setup")
        if body:
            body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        if not ASSETS.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError("Cannot save " + mesh.get_path_name())


def clock_into(g, sky_class):
    """Clock = the sky's hour in seconds, wrapped onto the loop."""
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    # Same key times in both seasons. The extra values follow the summer ones only on affected actors.
    month = g.get("Month", SKY, sky)
    leaves = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=month, B=g.get("LeafStart")),
                  B=g.op("LessEqual_IntInt", A=month, B=g.get("LeafEnd")))
    g.set("Offset", g.op("SelectInt", A=0, B=g.get("WinterOffset"), bPickA=leaves))
    hour = g.op("FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999)
    seconds = g.op("Multiply_DoubleDouble", A=hour, B=3600.0)
    loops = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=seconds, B=g.get("LoopLength"))))
    g.set("Clock", g.op("Subtract_DoubleDouble", A=seconds, B=g.op("Multiply_DoubleDouble", A=loops, B=g.get("LoopLength"))))


def camera_location(g):
    manager = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    return manager, g.pure("PlayerCameraManager:GetCameraLocation", target=manager)


def fish_graph(bp, me, sky_class):
    """Advance: the fish at the loop's key for the sky's hour, wagged, with the water line under it for the material."""
    river_fish_catch.install(bp, me)  # #2965: a caught fish is out of the river until it comes back
    river_fish_feed.install_fish(bp, me)  # #2969
    g, _ = pp.function(bp, "Advance")
    gone = g.node_of(me + "StepGone")
    g.branch(g.op("Not_PreBool", A=pp.out(gone, "Gone")))
    clock_into(g, sky_class)
    manager, eye = camera_location(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=manager))
    # (#2969: a swimmer anywhere in the river may lure it from beyond its stretch, and a fed or scared fish eases back first)
    g.branch(g.op("BooleanOR", A=g.op("Less_DoubleDouble", A=g.op("Vector_Distance2D", V1=eye, V2=g.get("Home")), B=g.get("Reach")),
                  B=g.pure(me + "FeedAwake", result="Yes")))
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1))
    g.run(me + "FindKey")
    last = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1)
    key = g.get("Key")
    after = g.op("Min", A=g.op("Add_IntInt", A=key, B=1), B=last)
    times = g.get("Times")
    t0 = g.item(times, key)
    span = g.op("FMax", A=g.op("Subtract_DoubleDouble", A=g.item(times, after), B=t0), B=0.001)
    alpha = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=t0), B=span),
                 Min=0.0, Max=1.0)
    key = g.op("Add_IntInt", A=key, B=g.get("Offset"))
    after = g.op("Add_IntInt", A=after, B=g.get("Offset"))
    where = g.op("VLerp", A=g.item(g.get("Positions"), key), B=g.item(g.get("Positions"), after), Alpha=alpha)
    turn = g.op("RLerp", A=g.item(g.get("Yaws"), key), B=g.item(g.get("Yaws"), after), Alpha=alpha, bShortestPath=True)
    speed = g.op("Lerp", A=g.item(g.get("Speeds"), key), B=g.item(g.get("Speeds"), after), Alpha=alpha)
    water = g.op("Lerp", A=g.item(g.get("Waters"), key), B=g.item(g.get("Waters"), after), Alpha=alpha)
    # riverfish.js: wag = RIVER_FISH.wag[0] * sin(t * wag[1] * (0.6 + 0.6 * min(1, speed)) + f.wag) about the vertical
    rate = g.op("Multiply_DoubleDouble", A=g.get("WagRate"),
                B=g.op("Add_DoubleDouble", A=0.6, B=g.op("Multiply_DoubleDouble", A=0.6, B=g.op("FMin", A=speed, B=1.0))))
    wag = g.op("Multiply_DoubleDouble", A=g.get("WagDegrees"),
               B=g.op("Sin", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("Clock"), B=rate), B=g.get("Phase"))))
    # #2969: the feeding layer's offset and heading over the shared place (riverfish.js draws `o + e`, turned to `e.yaw`)
    feed = g.node_of(me + "FeedStep", Shared=where, SharedYaw=g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=turn),
                     Delta=g.pure("GameplayStatics:GetWorldDeltaSeconds"))
    on = pp.out(feed, "On")
    drawn = g.op("SelectVector", A=pp.out(feed, "Draw"), B=where, bPickA=on)
    heading = g.op("SelectRotator", A=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=pp.out(feed, "Yaw")), B=turn, bPickA=on)
    wagged = g.op("ComposeRotators", A=heading, B=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=wag))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Fish"), NewLocation=drawn, NewRotation=wagged, bSweep=False, bTeleport=True)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Body"), DataIndex=0, Value=water)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Body"), DataIndex=1, Value=g.get("Phase"))
    g.set("Updates", g.op("Add_IntInt", A=g.get("Updates"), B=1))


def ring_graph(bp, me, sky_class):
    """Advance: the rings alive at the loop's clock within the draw distance, each on a pool mesh at its radius and glow
    (riverfish.js: radius r0 + (r1 - r0) * sqrt(age / life), glow * (1 - age / life)^2); the rest of the pool hidden."""
    g, _ = pp.function(bp, "Advance")
    clock_into(g, sky_class)
    manager, eye = camera_location(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=manager))
    now = g.get("Clock")
    g.set("Clock", g.op("Subtract_DoubleDouble", A=now, B=g.get("MaxLife")))
    g.run(me + "FindKey")
    g.set("Clock", g.op("Add_DoubleDouble", A=g.get("Clock"), B=g.get("MaxLife")))
    g.set("Slot", 0)
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times"))
    pool = g.pure(ARRAY + "Array_Length", TargetArray=g.get("Pool"))
    index, done = g.count(0, RING_WINDOW - 1)
    i = g.op("Add_IntInt", A=g.get("Key"), B=index)
    g.branch(g.op("BooleanAND", A=g.op("Less_IntInt", A=i, B=count), B=g.op("Less_IntInt", A=g.get("Slot"), B=pool)))
    age = g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=g.item(g.get("Times"), i))
    life = g.item(g.get("Lives"), i)
    alive = g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=age, B=0.0), B=g.op("Less_DoubleDouble", A=age, B=life))
    where = g.item(g.get("Positions"), g.op("Add_IntInt", A=i, B=g.get("Offset")))
    near = g.op("Less_DoubleDouble", A=g.op("Vector_Distance2D", V1=where, V2=eye), B=g.get("DrawDistance"))
    g.branch(g.op("BooleanAND", A=alive, B=near))
    share = g.op("Divide_DoubleDouble", A=age, B=life)
    r0 = g.item(g.get("Starts"), i)
    radius = g.op("Add_DoubleDouble", A=r0, B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.item(g.get("Ends"), i), B=r0),
                                                      B=g.op("Sqrt", A=share)))
    fade = g.op("Subtract_DoubleDouble", A=1.0, B=share)
    glow = g.op("Multiply_DoubleDouble", A=g.item(g.get("Glows"), i), B=g.op("Multiply_DoubleDouble", A=fade, B=fade))
    ring = g.item(g.get("Pool"), g.get("Slot"))
    g.run("SceneComponent:K2_SetWorldLocation", ring, NewLocation=g.op("Add_VectorVector", A=where, B=g.op("MakeVector", X=0.0, Y=0.0, Z=2.0)),
          bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetWorldScale3D", ring, NewScale=g.op("MakeVector", X=radius, Y=radius, Z=1.0))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", ring, DataIndex=0, Value=glow)
    g.run("SceneComponent:SetVisibility", ring, bNewVisibility=True, bPropagateToChildren=False)
    g.set("Slot", g.op("Add_IntInt", A=g.get("Slot"), B=1))
    hide = g.fork(done, 600)
    hide.set("Shown", hide.get("Slot"))
    rest, _ = hide.count(hide.get("Slot"), hide.op("Subtract_IntInt", A=hide.pure(ARRAY + "Array_Length", TargetArray=hide.get("Pool")), B=1))
    hide.run("SceneComponent:SetVisibility", hide.item(hide.get("Pool"), rest), bNewVisibility=False, bPropagateToChildren=False)


def controller(folder, name, variables, graph, sky_class):
    path = folder + "/" + name
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor.static_class())
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + path)
    me = pp.class_path(path) + ":"
    pp.variables(bp, variables)
    for prop in variables:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    find_key(bp, me)
    graph(bp, me, sky_class)
    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    events.set("Sky", events.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    pp.event(events, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    events.run(me + "Advance")
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return bp.generated_class()


def seasonal_keys(row):
    """Expand sparse winter values for direct indexing. Both halves share Times and the binary search."""
    keys = row["keys"]
    if not row["winter"]:
        return keys, 0
    count = len(keys["times"])
    both = {name: values if name == "times" else values * 2 for name, values in keys.items()}
    for index, cm, yaw, speed, water in row["winter"]:
        if not 0 <= index < count:
            raise ValueError(f"Bad winter key {index} for fish {row['id']}")
        i = count + index
        both["cm"][i], both["yaw"][i], both["speed"][i], both["waterCm"][i] = cm, yaw, speed, water
    return both, count


def feed_sounds():
    """#2969: main.js onFeed's sfx.chew(at, 0.6) and sfx.bubbles(3, 0.6): the swim's baked shark chew and Bubbles3."""
    import river_dive
    import river_shark_bite
    bite = river_shark_bite.sounds(river_dive.PROJECT, river_shark_bite.contract())
    dive = river_dive.sounds(river_dive.contract())
    return bite["SharkChew"], dive["BubbleSounds"][1]


def build(spec, folder, spawner):
    if not spec:
        return
    if spec.get("version") != 1 or "leafMonths" not in spec:
        raise RuntimeError("Export site.riverFish again with the seasonal loop (#2965)")
    start, end = spec["leafMonths"]
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the fish's clock")
    meshes = meshes_in("/Game/Lunden/Generated/" + ZONE, nodes_of(spec))
    hearts = river_fish_feed.place_hearts(spawner, river_fish_feed.hearts_class())  # #2969: the fed fish's hearts
    fish_class = controller(folder, FISH_NAME, {**FISH_VARS, **river_fish_catch.variables(), **river_fish_feed.fish_variables()},
                            fish_graph, sky_class)
    sounds = feed_sounds()
    ring_class = controller(folder, RINGS_NAME, RING_VARS, ring_graph, sky_class)
    by_species = {row["name"]: row["node"] for row in spec["species"]}
    draw = float(spec["drawDistanceCm"])
    keys = 0
    for row in spec["fish"]:
        k, offset = seasonal_keys(row)
        points = [u.Vector(*cm) for cm in k["cm"]]
        # Interchange points the web's source nose (+z) along local Unreal +Y (as the mallards).
        yaws = [u.Rotator(yaw=yaw - 90) for yaw in k["yaw"]]
        xs, ys = [p.x for p in points], [p.y for p in points]
        home = u.Vector((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, sum(p.z for p in points) / len(points))
        reach = max(math.hypot(p.x - home.x, p.y - home.y) for p in points) + draw + GATE_CM
        fish = spawner.spawn_actor_from_class(u.StaticMeshActor, points[0], yaws[0])
        fish.set_actor_label(f"River fish {row['id']} {row['species']}")
        fish.tags = [u.Name(f"river-fish:{row['id']}"), u.Name(f"river-fish-species:{by_species[row['species']]}"),
                     u.Name(river_fish_catch.TAG)]
        body = fish.static_mesh_component
        body.set_mobility(u.ComponentMobility.MOVABLE)
        body.set_static_mesh(meshes[by_species[row["species"]]])
        body.set_collision_profile_name("NoCollision")
        body.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        body.set_editor_property("cast_shadow", False)
        body.set_cull_distance(draw)
        day = spawner.spawn_actor_from_class(fish_class, points[0], u.Rotator())
        day.set_actor_label(f"River fish loop {row['id']}")
        day.tags = [u.Name(f"river-fish-loop:{row['id']}")]
        day.set_editor_properties({
            "LeafStart": start, "LeafEnd": end, "WinterOffset": offset,
            "Fish": fish, "Body": body, "Times": [float(t) for t in k["times"]], "Positions": points, "Yaws": yaws,
            "Speeds": [float(v) for v in k["speed"]], "Waters": [float(v) for v in k["waterCm"]],
            "LoopLength": float(spec["length"]), "Phase": float(row["wag"]), "WagDegrees": math.degrees(spec["wag"]["radians"]),
            "WagRate": float(spec["wag"]["rate"]), "Home": home, "Reach": reach, "Id": int(row["id"]), "GoneUntil": -1.0,
            "FeedHearts": hearts, **river_fish_feed.fish_defaults(spec, row, sounds)})
        keys += len(k["times"])
    rings = spec["rings"]
    life = max(r["life"] for r in rings)
    # the loop's last rings again before its start, so they live on past the wrap
    rows = [dict(r, born=r["born"] - spec["length"]) for r in rings if r["born"] > spec["length"] - life] + rings
    pool = []
    for i in range(RING_POOL):
        ring = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -100000), u.Rotator())
        ring.set_actor_label(f"River fish ring {i}")
        ring.tags = [u.Name("river-fish-ring")]
        comp = ring.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(meshes[spec["ringNode"]])
        comp.set_collision_profile_name("NoCollision")
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", False)
        comp.set_visibility(False)
        pool.append(comp)
    ring_day = spawner.spawn_actor_from_class(ring_class, u.Vector(0, 0, 0), u.Rotator())
    ring_day.set_actor_label("River fish rings")
    ring_day.tags = [u.Name("river-fish-rings")]
    positions = [u.Vector(*r["cm"]) for r in rows]
    if any("winterCm" in r for r in rows):
        positions.extend(u.Vector(*r.get("winterCm", r["cm"])) for r in rows)
    ring_day.set_editor_properties({
        "LeafStart": start, "LeafEnd": end, "WinterOffset": len(positions) - len(rows),
        "Pool": pool, "Times": [float(r["born"]) for r in rows], "Positions": positions,
        "Lives": [float(r["life"]) for r in rows], "Starts": [float(r["r"][0]) for r in rows], "Ends": [float(r["r"][1]) for r in rows],
        "Glows": [float(r["glow"]) for r in rows], "LoopLength": float(spec["length"]), "MaxLife": float(life), "DrawDistance": draw})
    river_shark.build(spec.get("shark"), folder, spawner, meshes, meshes[spec["ringNode"]])
    u.log(f"LUNDEN_RIVER_FISH_OK {len(spec['fish'])} fish, {keys} loop keys, loop {spec['length']} s, {len(rows)} rings, "
          f"{len(spec['species'])} species meshes")
