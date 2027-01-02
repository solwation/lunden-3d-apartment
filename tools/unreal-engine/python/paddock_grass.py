"""#2951: the paddock's long grass that the ponies graze down (the web's #1315 / #1342, src/paddock.js grassGeometry,
grassMaterial, initGrass, eatAt).

The web draws ONE instanced mesh of tufts (two crossed quads, `w` m wide; three rows of fine blades cut out in the
fragment shader) on a jittered grid inside the fence, each as tall as a coarse grass-length mask says (0 grazed ..
1 long: `short` .. `long` m, smoothstep 0.1 .. 0.9). The mask starts with grazed patches and the trough and the shelter
grazed short; a grazing pony eats it down round its muzzle. `export-paddock-ponies.js` `grassRows` writes every tuft
(Unreal cm, yaw, scale) and the mask as the web's linear filter gives it at the tuft, at the start of the day.

Here BP_LundenPaddockGrass (generated, tag `paddock-grass`) holds the tufts as one hierarchical instanced mesh `Grass`
(SM_LundenPaddockTuft, one draw call, no collision, no shadow of its own as the web's), with the mask value and the
tuft's scale as custom data, and the mask per tuft in `Len`. M_LundenPaddockGrass is the web's look: the vertex colours
from the root to the tip, the blades as the opacity mask and the height from the mask as world position offset.
BP_LundenPaddockPony.Graze (every GRAZE_STEP s) eats the tufts within `bite` m of the muzzle point `reach` m ahead while
its pony grazes (not at the hay, not petted), `rate` a second with the web's falloff, and hides the grass while snow
lies (the web's `snowy`). *Deviations:* the mask is kept per tuft (the web's cells are 1.5 m, filtered); it is not
saved between visits nor regrown (the web's regrowth takes 72 h, so a visit's grazing stays); the day's ponies graze the
places of the baked day, not the web's longest-grass choice."""
import hashlib
from pathlib import Path

import unreal as u

import player_parts as pp

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
FOLDER = "/Game/Lunden/Generated/PaddockPonies"
MESH = FOLDER + "/SM_LundenPaddockTuft"
MATERIAL = FOLDER + "/M_LundenPaddockGrass"
FIELD = FOLDER + "/BP_LundenPaddockGrass"
FIELD_CLASS = pp.class_path(FIELD)
TAG = "paddock-grass"
STAMP = "Lunden.PaddockGrass"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
GRAZE_STEP = 0.25  # s between grazing bites (the web eats every frame; the mask changes at `rate` 0.6 a second)
VARS = {"GrassField": BP.get_object_reference_type(u.Actor.static_class()), "GrassReach": pp.REAL, "GrassBite": pp.REAL,
        "GrassRate": pp.REAL, "GrassEaten": pp.REAL}
FUNCTIONS = ("FindGrass", "Graze")


def linear(hex_colour):
    """THREE.Color(hex) in the working (linear) colour space."""
    def one(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(one((hex_colour >> s) & 255) for s in (16, 8, 0))


BLADES = """bool keep = false;
for (int r = 0; r < 3; r++) {
  float fr = r, s = U.x * %(blades).1f + fr * 0.37, id = floor(s);
  float n = id + fr * 31.0 + floor(U.x * 0.14) * 17.0;
  float tip = 0.5 + 0.5 * frac(sin(n * 91.3458) * 47453.5453);
  float hw = 0.5 * (1.0 - U.y / tip) * (1.0 + 0.3 * fr);
  if (U.y < tip && abs(frac(s) - 0.5) < hw) keep = true;
}
return keep ? 1 : 0;"""
HEIGHT = """float k = saturate((Mask - 0.1) / 0.8);
float len = lerp(%(short).5f, %(long).5f, k * k * (3 - 2 * k));
return float3(0, 0, (len - 1) * P.z * Scale);"""


def _key(spec):
    keep = {k: spec[k] for k in ("w", "long", "short", "blades", "colors", "drawDistanceCm")}
    return hashlib.sha256((SPEC + repr(sorted(keep.items()))).encode()).hexdigest()


def mesh(spec, key):
    """Two crossed quads (src/paddock.js grassGeometry), 1 m tall before the mask, the web's second quad's UVs shifted by
    7.31 so its blades differ; the normals up, as the web's."""
    if ASSETS.does_asset_exist(MESH) and ASSETS.get_metadata_tag(ASSETS.load_asset(MESH), STAMP) == key:
        return ASSETS.load_asset(MESH)
    import math
    sm = ASSETS.load_asset(MESH) if ASSETS.does_asset_exist(MESH) else ASSETS.duplicate_asset("/Engine/BasicShapes/Plane", MESH)
    if not sm:
        raise RuntimeError("Could not create " + MESH)
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, sm.get_editor_property("static_materials")[0].get_editor_property("material_slot_name"))
    half = spec["w"] * 50.0
    for k in range(2):
        a = k * math.pi / 2 + 0.3
        c, s = math.cos(a) * half, math.sin(a) * half
        made = []
        for (x, y, z, uu, vv) in ((-c, -s, 0, 0, 0), (c, s, 0, 1, 0), (c, s, 100, 1, 1), (-c, -s, 100, 0, 1)):
            vertex = desc.create_vertex()
            desc.set_vertex_position(vertex, u.Vector(x, y, z))
            inst = desc.create_vertex_instance(vertex)
            if hasattr(desc, "set_vertex_instance_normal"):
                desc.set_vertex_instance_normal(inst, u.Vector(0, 0, 1))
            desc.set_vertex_instance_uv(inst, u.Vector2D(uu + k * 7.31, vv))
            made.append(inst)
        desc.create_triangle(group, [made[0], made[1], made[2]])
        desc.create_triangle(group, [made[0], made[2], made[3]])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, material(spec, key))
    ASSETS.set_metadata_tag(sm, STAMP, key)
    if not ASSETS.save_loaded_asset(sm, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MESH)
    return sm


def material(spec, key):
    from river_fish import custom, expr
    import asset_reuse
    if ASSETS.does_asset_exist(MATERIAL) and ASSETS.get_metadata_tag(ASSETS.load_asset(MATERIAL), STAMP) == key:
        return ASSETS.load_asset(MATERIAL)
    mel, kinds = u.MaterialEditingLibrary, u.CustomMaterialOutputType
    m = asset_reuse.fresh_material(MATERIAL)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("opacity_mask_clip_value", 0.5)
    uv = expr(m, u.MaterialExpressionTextureCoordinate, -1200, 0, coordinate_index=0)
    local = expr(m, u.MaterialExpressionPreSkinnedPosition, -1200, 200)
    mask = expr(m, u.MaterialExpressionPerInstanceCustomData, -1200, 300, data_index=0, const_default_value=1.0)
    scale = expr(m, u.MaterialExpressionPerInstanceCustomData, -1200, 400, data_index=1, const_default_value=1.0)
    blades = custom(m, "Lunden paddock grass blades", BLADES % spec, {"U": (uv, "")}, -600, 0, kinds.CMOT_FLOAT1)
    height = custom(m, "Lunden paddock grass height", HEIGHT % spec, {"P": (local, ""), "Mask": (mask, ""), "Scale": (scale, "")},
                    -600, 250, kinds.CMOT_FLOAT3)
    root, tip = (expr(m, u.MaterialExpressionConstant3Vector, -900, 500 + 100 * i, constant=u.LinearColor(*linear(c), 1.0))
                 for i, c in enumerate(spec["colors"]))
    up = expr(m, u.MaterialExpressionComponentMask, -900, 700, r=False, g=True, b=False, a=False)
    blend = expr(m, u.MaterialExpressionLinearInterpolate, -600, 550)
    rough = expr(m, u.MaterialExpressionConstant, -600, 750, r=1.0)
    for a, b, pin in ((uv, up, ""), (root, blend, "A"), (tip, blend, "B"), (up, blend, "Alpha")):
        if not mel.connect_material_expressions(a, "", b, pin):
            raise RuntimeError("Cannot wire the grass colour")
    for node, prop in ((blades, u.MaterialProperty.MP_OPACITY_MASK), (height, u.MaterialProperty.MP_WORLD_POSITION_OFFSET),
                       (blend, u.MaterialProperty.MP_BASE_COLOR), (rough, u.MaterialProperty.MP_ROUGHNESS)):
        if not mel.connect_material_property(node, "", prop):
            raise RuntimeError(f"Cannot wire {prop} of {MATERIAL}")
    mel.recompile_material(m)
    ASSETS.set_metadata_tag(m, STAMP, key)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return m


def field_class(spec, key, tuft):
    """BP_LundenPaddockGrass: an actor with the tufts' instanced mesh `Grass` and the mask per tuft `Len`."""
    if ASSETS.does_asset_exist(FIELD) and ASSETS.get_metadata_tag(ASSETS.load_asset(FIELD), STAMP) == key:
        return ASSETS.load_asset(FIELD).generated_class()
    bp = ASSETS.load_asset(FIELD) if ASSETS.does_asset_exist(FIELD) else None
    if not bp:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(FIELD.rsplit("/", 1)[1], FOLDER, u.Blueprint, factory)
    sub, lib = u.get_engine_subsystem(u.SubobjectDataSubsystem), u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    names = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = names.get("Grass")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=names.get("DefaultSceneRoot", handles[0]), new_class=u.HierarchicalInstancedStaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Grass")):
            raise RuntimeError(f"Could not add the paddock grass: {reason}")
    grass = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))  # (on the template: set on a placed component,
    # num_custom_data_floats dropped every instance added after it)
    grass.set_editor_property("static_mesh", tuft)
    grass.set_editor_property("num_custom_data_floats", 2)
    grass.set_editor_property("cast_shadow", False)
    grass.set_collision_profile_name("NoCollision")
    grass.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    grass.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
    grass.set_editor_property("can_ever_affect_navigation", False)
    grass.set_editor_property("mobility", u.ComponentMobility.MOVABLE)  # (custom data changes in play)
    grass.set_editor_property("instance_end_cull_distance", int(spec["drawDistanceCm"]))
    pp.variables(bp, {"Len": pp.array(pp.REAL)})
    BP.set_blueprint_variable_instance_editable(bp, "Len", True)
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, STAMP, key)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + FIELD)
    return bp.generated_class()


def build(spec, spawner):
    """The field in the level (`spawner`: the site level's actor subsystem); returns the actor."""
    key = _key(spec)
    tuft = mesh(spec, key)
    cls = field_class(spec, key, tuft)
    rows = spec["tufts"]
    n = len(rows) // 6
    if n != spec["count"] or n == 0:
        raise RuntimeError(f"site.paddockPonies.grass lists {n} tufts, not {spec['count']}")
    xs, ys = rows[0::6], rows[1::6]
    origin = u.Vector(sum(xs) / n, sum(ys) / n, min(rows[2::6]))
    field = spawner.spawn_actor_from_class(cls, origin, u.Rotator())
    field.set_actor_label("Paddock grass")
    field.tags = [u.Name(TAG)]
    grass = field.get_component_by_class(u.HierarchicalInstancedStaticMeshComponent)
    transforms = [u.Transform(u.Vector(rows[i * 6], rows[i * 6 + 1], rows[i * 6 + 2]), u.Rotator(yaw=rows[i * 6 + 3]),
                              u.Vector(rows[i * 6 + 4], rows[i * 6 + 4], rows[i * 6 + 4])) for i in range(n)]
    grass.add_instances(transforms, False, True)
    if grass.get_instance_count() != n:
        raise RuntimeError(f"The paddock grass has {grass.get_instance_count()} tufts, not {n}")
    for i in range(n):
        grass.set_custom_data_value(i, 0, rows[i * 6 + 5], False)
        grass.set_custom_data_value(i, 1, rows[i * 6 + 4], i == n - 1)
    field.set_editor_property("Len", [float(v) for v in rows[5::6]])
    return field


def functions(bp, me, spec, mode_is, gaits):
    """FindGrass (BeginPlay) and Graze (a timer, GRAZE_STEP s) on BP_LundenPaddockPony."""
    field = u.load_class(None, FIELD_CLASS)
    g, _ = pp.function(bp, "FindGrass")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=TAG)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.set("GrassField", g.item(found, 0))

    g, _ = pp.function(bp, "Graze")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("GrassField")))
    f = g.cast(g.get("GrassField"), ("CastToActor",), u.Actor.static_class(), field)
    grass = g.get("Grass", FIELD_CLASS, f)
    winter = g.get("Winter")
    g.run("Actor:SetActorHiddenInGame", target=f, bNewHidden=winter)
    feeding = g.op("BooleanAND", A=mode_is(g, "patrol"), B=g.op("GreaterEqual_IntInt", A=g.item(g.get("Feeds"), g.op("FFloor", A=g.get("Cursor"))), B=0))
    grazing = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("ActiveGait"), B=gaits.index("graze")),
                   B=g.op("BooleanAND", A=g.op("Not_PreBool", A=feeding), B=g.op("LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0)))
    g.branch(g.op("BooleanAND", A=grazing, B=g.op("Not_PreBool", A=winter)))
    bird = g.get("Bird")
    centre = g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=bird),
                  B=g.op("Multiply_VectorFloat", A=g.pure("Actor:GetActorRightVector", target=bird), B=g.get("GrassReach")))
    hits = g.pure("InstancedStaticMeshComponent:GetInstancesOverlappingSphere", target=grass, Center=centre, Radius=g.get("GrassBite"),
                  bSphereInWorldSpace=True)
    index, _, _ = g.loop(hits)
    at = g.node_of("InstancedStaticMeshComponent:GetInstanceTransform", target=grass, InstanceIndex=index, bWorldSpace=True)
    spot = g.pure("KismetMathLibrary:BreakTransform", result="Location", InTransform=pp.out(at, "OutInstanceTransform"))
    d = g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=g.op("Vector_Distance2D", V1=spot, V2=centre), B=g.get("GrassBite")))
    lens = g.get("Len", FIELD_CLASS, f)
    left = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.item(lens, index), B=g.op(
        "Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("GrassRate"), B=GRAZE_STEP), B=g.op("Subtract_DoubleDouble", A=1.0, B=g.op(
            "Multiply_DoubleDouble", A=0.6, B=d)))))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("Len", FIELD_CLASS, f), Index=index, Item=left, bSizeToFit=False)
    g.run("InstancedStaticMeshComponent:SetCustomDataValue", target=grass, InstanceIndex=index, CustomDataIndex=0,
          CustomDataValue=g.item(g.get("Len", FIELD_CLASS, f), index), bMarkRenderStateDirty=True)
    g.set("GrassEaten", g.op("Add_DoubleDouble", A=g.get("GrassEaten"), B=1.0))


def defaults(spec):
    return {"GrassReach": spec["reach"] * 100.0, "GrassBite": spec["bite"] * 100.0, "GrassRate": spec["rate"], "GrassEaten": 0.0}
