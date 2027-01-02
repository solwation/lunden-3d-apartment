"""#2940: the faint V wake behind a swimming mallard on Höje å (src/duckmotion.js wakeVertices, src/ducks.js buildWake).

The web draws two ribbons at the Kelvin half-angle behind the breast, DUCK_MOTION.wake: `segments` quads per arm, alpha
strength x alpha x (1 - u)^1.3 x min(1, 6u + 0.2) x (0.65 + 0.35 sin(phase - u ripple)), u along the arm, `lift` over the
water. The strength eases toward 1 while the bird really swims forward (DuckActivity.update: swimming and moving, not
asleep, not airborne) and back to 0 (`ease` per s; below 0.002 it is 0 and the batch is not drawn). In Unreal the baked
day's swim and stroke clips (#2943) are exactly "swimming and moving" (river-duck-day.mjs clipOf), so the wake follows the clip the bird wants.

export: measurements.json site.riverDucks.wake (river-duck-day.mjs wakeRows) carries the ribbon of a bird at the origin
heading web +z (wakeVertices itself), each vertex's u and the web's triangles. Here it becomes SM_LundenDuckWake (local
+Y ahead, as the bird's own frame: Interchange points the nose along local +Y) under one translucent, lit material that
evaluates the web's alpha per pixel from u with the strength and the ripple phase as custom primitive data 0 and 1.
river_ducks.py attaches one wake to each bird `liftCm` over the water: `sinkCm` + `liftCm` over its feet (DuckBrain's y on
water is waterYAt - DUCKS.habitat.sink) and BP_LundenRiverDuck.AdvanceDay drives it. The ripple phase is the hour's clock x phasePerSecond (a bird
swimming at DUCKS.swimSpeed: DuckBrain grows b.phase by the distance x DUCKS.phaseSwim), so every player sees the same.
The bank: the web hides an arm where the drawn ground stands above the water; in Unreal the bank's own surface hides it
(the depth test of a translucent ribbon 1.2 cm over the water), so no mask is computed.
"""
import hashlib
import json
from pathlib import Path

import unreal as u

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
FOLDER = "/Game/Lunden/Generated/SiteWorld/DuckWake"
MATERIAL = FOLDER + "/M_LundenDuckWake"
MESH = FOLDER + "/SM_LundenDuckWake"
TEMPLATE = "/Engine/BasicShapes/Plane"
STAMP = "Lunden.DuckWake"
COMPONENT = u.BlueprintEditorLibrary.get_object_reference_type(u.StaticMeshComponent.static_class())
# wakeVertices' alpha along the arm (u) and its travelling ripple; strength K and phase from the Blueprint
OPACITY = """float t = saturate(Uv.x);
float ripple = 0.65 + 0.35 * sin(Phase - t * Ripple);
return saturate(K * Alpha * pow(1.0 - t, 1.3) * min(1.0, t * 6.0 + 0.2) * ripple);"""


def _key(wake):
    code = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(code + json.dumps(wake, sort_keys=True).encode()).hexdigest()


def _save(asset, key):
    ASSETS.set_metadata_tag(asset, STAMP, key)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def _material(wake, key):
    from river_fish import custom, expr, primitive, linear
    if ASSETS.does_asset_exist(MATERIAL):
        m = ASSETS.load_asset(MATERIAL)
        if ASSETS.get_metadata_tag(m, STAMP) == key:
            return m
        MEL.delete_all_material_expressions(m)
    else:
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material,
                                                                 u.MaterialFactoryNew())
        if not m:
            raise RuntimeError("Cannot create " + MATERIAL)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", True)  # (the web's DoubleSide)
    # #2952: lit by the scene's own light like the web's Lambert ribbon, per pixel (Surface ForwardShading)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    pins = {"Uv": (expr(m, u.MaterialExpressionTextureCoordinate, -1400, 0, coordinate_index=0), ""),
            "K": (primitive(m, "Strength", 0, -1400, 120), ""), "Phase": (primitive(m, "Phase", 1, -1400, 240), ""),
            "Alpha": (expr(m, u.MaterialExpressionConstant, -1400, 360, r=float(wake["alpha"])), ""),
            "Ripple": (expr(m, u.MaterialExpressionConstant, -1400, 480, r=float(wake["ripple"])), "")}
    alpha = custom(m, "Lunden duck wake (duckmotion.js wakeVertices alpha)", OPACITY, pins, -700, 200,
                   u.CustomMaterialOutputType.CMOT_FLOAT1)
    c = linear(wake["colour"])
    base = expr(m, u.MaterialExpressionConstant3Vector, -400, 500, constant=u.LinearColor(c.r, c.g, c.b, 1))
    for source, prop in ((alpha, u.MaterialProperty.MP_OPACITY), (base, u.MaterialProperty.MP_BASE_COLOR),
                         (expr(m, u.MaterialExpressionConstant, -400, 650, r=1.0), u.MaterialProperty.MP_ROUGHNESS),
                         (expr(m, u.MaterialExpressionConstant, -400, 750, r=0.0), u.MaterialProperty.MP_SPECULAR)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"{MATERIAL}: cannot wire {prop}")
    MEL.recompile_material(m)
    _save(m, key)
    return m


def build_assets(wake):
    """SM_LundenDuckWake with M_LundenDuckWake from site.riverDucks.wake; returns the mesh."""
    key = _key(wake)
    material = _material(wake, key)
    if ASSETS.does_asset_exist(MESH) and ASSETS.get_metadata_tag(ASSETS.load_asset(MESH), STAMP) == key:
        return ASSETS.load_asset(MESH)
    sm = ASSETS.load_asset(MESH) if ASSETS.does_asset_exist(MESH) else ASSETS.duplicate_asset(TEMPLATE, MESH)
    if not sm:
        raise RuntimeError("Could not create " + MESH)
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, sm.get_editor_property("static_materials")[0].get_editor_property("material_slot_name"))
    corners = []
    for v, ((across, ahead), t) in enumerate(zip(wake["cm"], wake["u"])):
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, u.Vector(across, ahead, 0))
        corner = desc.create_vertex_instance(vertex)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(corner, u.Vector(0, 0, 1))
        desc.set_vertex_instance_uv(corner, u.Vector2D(t, v % 2))
        corners.append(corner)
    tri = wake["triangles"]
    for i in range(0, len(tri), 3):
        desc.create_triangle(group, [corners[tri[i]], corners[tri[i + 1]], corners[tri[i + 2]]])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, material)
    _save(sm, key)
    return sm


def attach(spawner, bird, mesh, wake, draw_cm):
    """One wake per bird on the water (`sinkCm` over its feet) and `liftCm` over it, in its own frame; hidden until it swims. Returns its mesh component."""
    actor = spawner.spawn_actor_from_class(u.StaticMeshActor, bird.get_actor_location() + u.Vector(0, 0, wake["sinkCm"] + wake["liftCm"]),
                                           bird.get_actor_rotation())
    actor.set_actor_label(bird.get_actor_label() + " wake")
    comp = actor.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_collision_profile_name("NoCollision")
    actor.set_actor_enable_collision(False)
    comp.set_editor_property("cast_shadow", False)
    comp.set_editor_property("translucency_sort_priority", 1)  # (the web's renderOrder 1 over the water)
    comp.set_cull_distance(draw_cm)  # the web draws no wake for a hidden bird
    comp.set_visibility(False, False)
    keep = u.AttachmentRule.KEEP_WORLD
    actor.attach_to_actor(bird, "", keep, keep, keep, False)
    if actor.get_attach_parent_actor() != bird:
        raise RuntimeError("Could not attach the wake to " + bird.get_actor_label())
    return comp


def graph(g, join, delta):
    """AdvanceDay's wake step (after Want is set): DuckActivity.update's ease toward the swim clip, then the component."""
    swimming = g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=g.get("Want"), B=g.get("SwimClip")),
                    B=g.op("EqualEqual_IntInt", A=g.get("Want"), B=g.get("StrokeClip")))  # #2943: the stroke swims too
    target = g.op("SelectFloat", A=1.0, B=0.0, bPickA=swimming)
    dt = g.op("FClamp", Value=delta, Min=0.0, Max=0.1)  # (DuckActivity.update clamps dt to 0.1 s)
    eased = g.op("Add_DoubleDouble", A=g.get("WakeStrength"), B=g.op(
        "Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=target, B=g.get("WakeStrength")),
        B=g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=dt, B=g.get("WakeEase")))))
    g.set("WakeStrength", eased)
    gone = g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=target, B=0.0),
                B=g.op("Less_DoubleDouble", A=g.get("WakeStrength"), B=0.002))
    g.set("WakeStrength", g.op("SelectFloat", A=0.0, B=g.get("WakeStrength"), bPickA=gone))
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Wake")))
    g.run("SceneComponent:SetVisibility", target=g.get("Wake"),
          bNewVisibility=g.op("Greater_DoubleDouble", A=g.get("WakeStrength"), B=0.0), bPropagateToChildren=False)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("Wake"), DataIndex=0, Value=g.get("WakeStrength"))
    phase = g.op("Percent_FloatFloat", A=g.op("Multiply_DoubleDouble", A=g.get("Clock"), B=g.get("WakePhaseRate")),
                 B=6.283185307179586)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("Wake"), DataIndex=1, Value=phase)
    join(g, g.exec, missing)

