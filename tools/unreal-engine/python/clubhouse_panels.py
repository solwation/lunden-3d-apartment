"""#2988: the clubhouse's posters, neon signs and disco light spots (build_clubhouse.py calls `install`).

- Posters: every poster is the web's own design (src/posterdesigns.js, baked by export-clubhouse-textures.mjs into
  tools/unreal-engine/clubhouse-textures/PosterNN.png) on a plane at the wall slab's face. The web draws them unlit at
  the zone's poster tint times the room's ambient; here they are lit paper (M_LundenClubPoster), so the rooms' own lamps
  and the disco spots fall on them (#2952).
- Neon signs: the hall's four (src/clubhouse.js clubhouseSigns rows: LET'S PLAY!, BIO, BILJARD, SPEL) and the three wall
  signs (neonSignCell: 8-BALL, GAME ON, SPEL PÅ) are their baked canvases with the web's glow, unlit as drawn
  (M_LundenClubNeon, `unexposed`); each casts a small unshadowed rect light of its
  tube colour into the room in front of it (#2952: the web has no light here).
- Disco spots: src/playroom.js disco() puts `spots` light spots where fixed rays from the ball meet the room and turns them
  round it `spotSpin` times a second. BP_LundenDiscoSpots turns the same rays each tick, traces each to the first surface
  (walls, floor, furniture, people) and puts a small real spot light of its hue just in front of that point, its cone the
  web's spot size; its short reach keeps it off the far side of a wall. BP_LundenClubhouseUse hides the actor with the
  disco light off (build_clubhouse_use.py).
- Baked SPEL pictures (#3205, #3209): the gap posters between the stations, the pattern rug, each PC's front and side glass
  and the wing monitors' pictures (export-spel-textures.mjs, from the web's own geometry). Lit (M_LundenClubBaked); the
  picture's alpha marks the web's glowing LED colours, which also glow here (`unexposed`, no base colour). A `flat` row (the rug)
  lies on the floor facing up.
- Board floor (#3209): src/clubhousematerials.js's planks (staggered rows, dark seams, a little per-plank shade and grain)
  as M_Clubhouse_FloorBoards on the clubhouse's floor, computed from the world position like the web's shader.
"""
import hashlib
import math
from pathlib import Path

import unreal as u

ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
FOLDER = "/Game/Lunden/Generated/Clubhouse/Panels"
TEXTURES = Path(__file__).resolve().parents[1] / "clubhouse-textures"
POSTER_MATERIAL = FOLDER + "/M_LundenClubPoster"
NEON_MATERIAL = FOLDER + "/M_LundenClubNeon"
BAKED_MATERIAL = FOLDER + "/M_LundenClubBaked"
FLOOR_MATERIAL = FOLDER + "/M_Clubhouse_FloorBoards"
SPOTS = FOLDER + "/BP_LundenDiscoSpots"
FLAG = "Lunden.ClubhousePanels"
VERSION = "1"
SPOTS_VERSION = "traced-7"  # BP_LundenDiscoSpots' graph: raise it when Step or BeginPlay changes
PANEL_TAG = "clubhouse:panel"
SPOTS_TAG = "clubhouse:discoSpots"
# Local position on an Engine Plane (100 x 100, normal +Z) turned by Rotator(pitch=-90, yaw): the picture's (u, v) from its top
# left corner is (0.5 - y / 100, 0.5 + x / 100) (as build_cinema.py UV_CODE).
UV_CODE = "return float2(0.5 - Local.y / 100.0, 0.5 + Local.x / 100.0);"
OUT_CM = 0.3  # the plane in front of its slab or board face (Unreal only: the web draws on the face itself)
POSTER_ROUGHNESS = 0.75  # matt printed paper (*guess*)
GLOW_VERSION = "unexposed"  # #3096: the glowing parts shine as the web draws them, whatever the exposure
NEON_LIGHT = {"candela": 6.0, "radius": 150.0, "out": 6.0}  # the tube colour's spill in front of a sign (*guess*, #2952); no
# shadow: it faces away from its own wall and reaches no other within its radius
# Disco spots (#2952): src/playroom.js disco() traces each turning ray from the ball to the first surface and draws a spot
# 0.1 + 0.035 x t m across there (t: the ray's length in m). Here the same trace places a small real spot light BACK_CM in
# front of that point, its cone as wide as the web's spot, its reach RADIUS_CM: the far face of a 12 cm wall (PLAYROOM
# .clubhouse.wall) lies beyond it, so no spot lights through a wall; the web's spot is solid to 0.55 of its radius.
BACK_CM = 10.0
RADIUS_CM = 20.0
INNER_SHARE = 0.55
SPOT_CANDELA = 6.0  # each spot's brightness at BACK_CM (*guess*, by eye: clear coloured spots in BILJARD dimmed for the disco)
REACH_CM = 3000.0  # the longest ray traced (the clubhouse is 18 m long)
BALL_CLEAR_CM = 2.0  # each ray starts this far outside the ball


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def texture(name, palette=False):
    path = f"{FOLDER}/T_Club_{name}"
    source = TEXTURES / (name + ".png")
    if not source.is_file():
        raise RuntimeError(f"{source} is missing: run export-clubhouse-textures.mjs")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    asset = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if isinstance(asset, u.Texture2D) and ASSETS.get_metadata_tag(asset, FLAG) == digest:
        return asset
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path = FOLDER
    task.destination_name = "T_Club_" + name
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = ASSETS.load_asset(path)
    if not isinstance(asset, u.Texture2D):
        raise RuntimeError("Expected an imported Texture2D at " + path)
    asset.set_editor_property("srgb", True)
    for axis in ("address_x", "address_y"):
        asset.set_editor_property(axis, u.TextureAddress.TA_CLAMP)
    if palette:  # #3096: a few flat colours picked by UV (clubhouse_station.py): no mips, filtering or block compression
        asset.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        asset.set_editor_property("filter", u.TextureFilter.TF_NEAREST)
        asset.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    ASSETS.set_metadata_tag(asset, FLAG, digest)
    save(asset)
    return asset


def wire(material, source, output, target, name):
    if not MEL.connect_material_expressions(source, output, target, name):
        raise RuntimeError(f"Could not wire {name} in {material.get_name()}")


def plane_uv(material):
    """The picture's (u, v) from the local position on an Engine Plane (UV_CODE)."""
    world = MEL.create_material_expression(material, u.MaterialExpressionWorldPosition, -1200, 0)
    local = MEL.create_material_expression(material, u.MaterialExpressionTransformPosition, -1000, 0)
    local.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    local.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    wire(material, world, "", local, "")
    uv = MEL.create_material_expression(material, u.MaterialExpressionCustom, -800, 0)
    uv.set_editor_property("code", UV_CODE)
    uv.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "Local")
    uv.set_editor_property("inputs", [pin])
    wire(material, local, "", uv, "Local")
    return uv


def unexposed(material, colour, x, y):
    """#3096: an emissive colour that reaches the tone mapper as it is: the web draws its LEDs, neon and panels with MeshBasicMaterial
    toneMapped:false (src/playroomposters.js, src/clubhouse.js), so they do not follow the exposure. At a fixed 2 x the colour they had
    0.51 of it in the #3209 picture (the web's exposure 1.49 there x 2^EXPOSURE_BIAS)."""
    inverse = MEL.create_material_expression(material, u.MaterialExpressionEyeAdaptationInverse, x - 180, y + 160)
    shine = MEL.create_material_expression(material, u.MaterialExpressionMultiply, x, y)
    wire(material, colour, "", shine, "A")
    wire(material, inverse, "", shine, "B")
    return shine


def master(path, lit, default, glow=False, mesh_uv=False):
    stamp = f"{VERSION}:{lit}:{POSTER_ROUGHNESS}" + (f":{GLOW_VERSION}" if glow or not lit else ":3.0") + (":uv" if mesh_uv else "")
    material = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if isinstance(material, u.Material) and ASSETS.get_metadata_tag(material, FLAG) == stamp:
        return material
    if material is None:
        folder, name = path.rsplit("/", 1)
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT if lit else u.MaterialShadingModel.MSM_UNLIT)
    picture = MEL.create_material_expression(material, u.MaterialExpressionTextureSampleParameter2D, -500, 0)
    picture.set_editor_property("parameter_name", "Picture")
    picture.set_editor_property("texture", default)
    if not mesh_uv:  # (an unwired sample reads the mesh's own first UV set)
        wire(material, plane_uv(material), "", picture, "UVs")
    if lit:
        rough = MEL.create_material_expression(material, u.MaterialExpressionScalarParameter, -500, 300)
        rough.set_editor_property("parameter_name", "Roughness")
        rough.set_editor_property("default_value", POSTER_ROUGHNESS)
        base = (picture, "RGB")
        if glow:  # #3205/#3209: what the alpha (the glow mask) marks shines and takes no light; the rest is lit
            masked = MEL.create_material_expression(material, u.MaterialExpressionMultiply, -250, 300)
            wire(material, picture, "RGB", masked, "A")
            wire(material, picture, "A", masked, "B")
            dull = MEL.create_material_expression(material, u.MaterialExpressionSubtract, -100, 0)
            wire(material, picture, "RGB", dull, "A")
            wire(material, masked, "", dull, "B")
            base = (dull, "")
        ok = (MEL.connect_material_property(*base, u.MaterialProperty.MP_BASE_COLOR)
              and MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS))
        if glow:
            ok = ok and MEL.connect_material_property(unexposed(material, masked, 100, 350), "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        ok = MEL.connect_material_property(unexposed(material, picture, -100, 100), "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not ok:
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(material)
    ASSETS.set_metadata_tag(material, FLAG, stamp)
    save(material)
    return material


def instance(parent, name, picture):
    path = f"{FOLDER}/MI_Club_{name}"
    stamp = f"{parent.get_path_name()}|{picture.get_path_name()}|{ASSETS.get_metadata_tag(picture, FLAG)}"
    mi = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if isinstance(mi, u.MaterialInstanceConstant) and ASSETS.get_metadata_tag(mi, FLAG) == stamp:
        return mi
    if not isinstance(mi, u.MaterialInstanceConstant):
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset("MI_Club_" + name, FOLDER, u.MaterialInstanceConstant,
                                                                u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    MEL.set_material_instance_texture_parameter_value(mi, "Picture", picture)
    MEL.update_material_instance(mi)
    ASSETS.set_metadata_tag(mi, FLAG, stamp)
    save(mi)
    return mi


def facing(yaw_deg):
    r = math.radians(yaw_deg)
    return u.Vector(math.cos(r), math.sin(r), 0)


def colour(rgb):
    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

    return u.LinearColor(linear((rgb >> 16) & 255), linear((rgb >> 8) & 255), linear(rgb & 255), 1)


def panels(actors, spec, mark):
    rows = spec.get("panels", [])
    if not rows:
        return 0
    first = texture(rows[0]["texture"])
    masters = {"poster": master(POSTER_MATERIAL, True, first), "neon": master(NEON_MATERIAL, False, first)}
    if any(r["kind"] == "baked" for r in rows):
        masters["baked"] = master(BAKED_MATERIAL, True, first, glow=True)
    plane = ASSETS.load_asset("/Engine/BasicShapes/Plane")
    made = {}
    for i, row in enumerate(rows):
        key = (row["kind"], row["texture"])
        if key not in made:
            made[key] = instance(masters[row["kind"]], row["texture"], texture(row["texture"]))
        flat = row.get("flat", False)  # #3209: on the floor, facing up (image top -X, image right -Y)
        at = u.Vector(*row["centre"]) + (u.Vector(0, 0, OUT_CM) if flat else facing(row["yaw"]) * OUT_CM)
        actor = mark(actors.spawn_actor_from_class(u.StaticMeshActor, at, u.Rotator(pitch=0 if flat else -90, yaw=row["yaw"], roll=0)),
                     f"Clubhouse {row['kind']} {row['texture']} {i:03d}", PANEL_TAG, "clubhouse:" + row["kind"])
        component = actor.static_mesh_component
        component.set_static_mesh(plane)
        component.set_material(0, made[key])
        component.set_collision_profile_name("NoCollision")
        component.set_editor_property("cast_shadow", False)
        w, h = row["sizeCm"]
        actor.set_actor_scale3d(u.Vector(h / 100, w / 100, 1))  # local X runs down the picture, local Y across it
        if "glow" in row:
            light = mark(actors.spawn_actor_from_class(u.RectLight, u.Vector(*row["centre"]) + facing(row["yaw"]) * NEON_LIGHT["out"],
                                                       u.Rotator(pitch=0, yaw=row["yaw"], roll=0)),
                         f"Clubhouse neon light {row['texture']}", "clubhouse:neonLight")
            c = light.get_component_by_class(u.RectLightComponent)
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_intensity_units(u.LightUnits.CANDELAS)
            c.set_intensity(NEON_LIGHT["candela"])
            c.set_light_color(colour(row["glow"]))
            c.set_attenuation_radius(NEON_LIGHT["radius"])
            c.set_editor_property("source_width", float(w))
            c.set_editor_property("source_height", float(h))
            c.set_editor_property("barn_door_angle", 88.0)
            c.set_cast_shadows(False)
    return len(rows)


def _spots_blueprint(disco):
    """BP_LundenDiscoSpots: one unshadowed spot light per web ray; each tick turns the rays and traces them (Step)."""
    import player_parts as pp
    stamp = hashlib.sha256(repr((SPOTS_VERSION, len(disco["rays"]), BACK_CM, RADIUS_CM, INNER_SHARE, SPOT_CANDELA,
                                 REACH_CM)).encode()).hexdigest()
    bp = ASSETS.load_asset(SPOTS) if ASSETS.does_asset_exist(SPOTS) else None
    if bp and ASSETS.get_metadata_tag(bp, FLAG) == stamp:
        return bp
    if not bp:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = SPOTS.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
        if not bp:
            raise RuntimeError("Could not create " + SPOTS)
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    root = handles[0]
    # (the existing lights are kept and updated: deleting subobjects of a saved Blueprint crashes the 5.8 editor)
    have = {}
    for h in handles[1:]:
        data = sub.k2_find_subobject_data_from_handle(h)
        obj = lib.get_object(data)
        if isinstance(obj, u.SpotLightComponent):
            have[str(lib.get_variable_name(data))] = obj
    for i in range(len(disco["rays"])):
        name = f"Spot{i:02d}"
        light = have.get(name)
        if light is None:
            handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=u.SpotLightComponent,
                                                                           blueprint_context=bp))
            if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text(name)):
                raise RuntimeError(f"Could not add {name} to {SPOTS}: {reason}")
            light = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
        light.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        light.set_editor_property("intensity", SPOT_CANDELA)
        light.set_editor_property("attenuation_radius", RADIUS_CM)
        light.set_editor_property("cast_shadows", False)
        light.set_editor_property("source_radius", 0.0)
    if "Step" in [str(n) for n in BP.list_graph_names(bp)]:
        events = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")  # (its Tick calls Step: empty it first)
        events.remove_nodes(list(events.list_all_nodes()))
        BP.remove_function_graph(bp, "Step")
    V, R = pp.VEC, pp.REAL
    spot_ref = pp.BP.get_object_reference_type(u.SpotLightComponent.static_class())
    pp.variables(bp, {"Dirs": pp.array(V), "Colours": pp.array(pp.BP.get_struct_type(u.LinearColor.static_struct())),
                      "Lights": pp.array(spot_ref), "Angle": R, "Rate": R, "Ball": R, "Base": R, "PerMetre": R})
    for name in ("Dirs", "Colours", "Rate", "Ball", "Base", "PerMetre"):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(SPOTS) + ":"
    g, p = pp.function(bp, "Step", [("Dt", R)])
    g.set("Angle", g.op("Add_DoubleDouble", A=g.get("Angle"), B=g.op("Multiply_DoubleDouble", A=g.get("Rate"), B=p["Dt"])))
    origin = g.pure("Actor:K2_GetActorLocation")
    light, index, _ = g.loop(g.get("Lights"))
    d = g.op("RotateAngleAxis", InVect=g.item(g.get("Dirs"), index), AngleDeg=g.get("Angle"), Axis="(X=0,Y=0,Z=1)")
    start = g.op("Add_VectorVector", A=origin, B=g.op("Multiply_VectorFloat", A=d, B=g.get("Ball")))
    # (a literal on Multiply_VectorFloat's B lands on a promoted vector pin as zero: feed the numbers as float pins)
    num = lambda value: g.op("FMax", A=float(value), B=float(value))
    end = g.op("Add_VectorVector", A=origin, B=g.op("Multiply_VectorFloat", A=d, B=num(REACH_CM)))
    # traced as BlockAll (a WorldStatic query): walls, floor, furniture and players stop it; the E pick boxes (the ball's own
    # included) only block visibility and are passed
    trace = g.run("KismetSystemLibrary:LineTraceSingleByProfile", Start=start, End=end, ProfileName="BlockAll",
                  bTraceComplex=False, bIgnoreSelf=True)
    missed = g.fork(g.branch(pp.out(trace, "ReturnValue")), 500)
    missed.run("SceneComponent:SetVisibility", light, bNewVisibility=False)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    at = pp.out(hit, "ImpactPoint")
    metres = g.op("Divide_DoubleDouble", A=g.op("Vector_Distance", V1=origin, V2=at), B=100.0)
    half_cm = g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=g.get("Base"), B=g.op("Multiply_DoubleDouble", A=g.get("PerMetre"), B=metres)), B=50.0)
    cone = g.op("DegAtan", A=g.op("Divide_DoubleDouble", A=half_cm, B=BACK_CM))
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", light,
          NewLocation=g.op("Subtract_VectorVector", A=at, B=g.op("Multiply_VectorFloat", A=d, B=num(BACK_CM))),
          NewRotation=g.op("MakeRotFromX", X=d), bSweep=False, bTeleport=True)
    g.run("SpotLightComponent:SetOuterConeAngle", light, NewOuterConeAngle=cone)
    g.run("SpotLightComponent:SetInnerConeAngle", light, NewInnerConeAngle=g.op("Multiply_DoubleDouble", A=cone, B=INNER_SHARE))
    g.run("SceneComponent:SetVisibility", light, bNewVisibility=True)

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    found = g.pure("Actor:K2_GetComponentsByClass", ComponentClass="/Script/Engine.SpotLightComponent")
    lights, index, _ = g.loop(found)
    spot = g.cast(lights, ["CastToSpotLightComponent"], u.SpotLightComponent.static_class())
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Lights"), NewItem=spot)
    g.run("LightComponent:SetLightColor", spot, NewLightColor=g.item(g.get("Colours"), index), bSRGB=True)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    g.run(me + "Step", Dt=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, FLAG, stamp)
    save(bp)
    return bp


def disco_spots(actors, spec, mark, ball_radius_cm):
    disco = spec.get("disco")
    if not disco:
        return None
    bp = _spots_blueprint(disco)
    actor = mark(actors.spawn_actor_from_class(bp.generated_class(), u.Vector(*disco["centre"])), "Clubhouse disco spots", SPOTS_TAG)
    actor.set_editor_properties({
        "Dirs": [u.Vector(*r["dir"]) for r in disco["rays"]], "Colours": [colour(r["colour"]) for r in disco["rays"]],
        "Rate": float(disco["yawDegreesPerSecond"]), "Ball": float(ball_radius_cm + BALL_CLEAR_CM),
        "Base": float(disco["spot"]["base"]), "PerMetre": float(disco["spot"]["perMetre"])})
    u.log(f"LUNDEN_CLUBHOUSE_DISCO_SPOTS rays={len(disco['rays'])} spin={disco['yawDegreesPerSecond']}")
    return actor


FLOOR_CODE = """
float2 q = (W.xy - float2({ox}, {oy})) / 100.0;
float2 pl = float2(q.x / {length}, q.y / {width});
float row = floor(pl.y);
pl.x += frac(sin(dot(float2(row, 0.0), float2(127.1, 311.7))) * 43758.5453);
float2 cell = frac(pl);
float2 dist = min(cell, 1.0 - cell) * float2({length}, {width});
float2 aa = max(fwidth(dist), float2(0.0001, 0.0001));
float2 s = smoothstep(float2(0.0, 0.0), float2({seam}, {seam}) + aa, dist);
float v = lerp(0.64, 1.0, min(s.x, s.y)) * (0.94 + 0.12 * frac(sin(dot(floor(pl), float2(127.1, 311.7))) * 43758.5453));
v *= 1.0 + {strength} * sin(q.y * {grain} + 1.8 * sin(q.x * 2.7) + 0.7 * sin(q.x * 7.1));
return Tint * v;
"""


def floor_material(boards, rgb):
    """#3209: src/clubhousematerials.js's plank floor (finish `floor`): the web's room-local x / z are Unreal X / Y here, so
    the rows run along X, staggered by the same hash; seams darken to 0.64, each plank's shade varies 0.94 to 1.06 and the
    grain adds +-strength."""
    code = FLOOR_CODE.format(ox=boards["originCm"][0], oy=boards["originCm"][1], length=boards["plankLength"],
                             width=boards["plankWidth"], seam=boards["seam"], strength=boards["strength"],
                             grain=boards["grainScale"])
    stamp = hashlib.sha256(repr((VERSION, code, rgb, boards["roughness"])).encode()).hexdigest()
    material = ASSETS.load_asset(FLOOR_MATERIAL) if ASSETS.does_asset_exist(FLOOR_MATERIAL) else None
    if isinstance(material, u.Material) and ASSETS.get_metadata_tag(material, FLAG) == stamp:
        return material
    if material is None:
        folder, name = FLOOR_MATERIAL.rsplit("/", 1)
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(material)
    world = MEL.create_material_expression(material, u.MaterialExpressionWorldPosition, -900, 0)
    tint = MEL.create_material_expression(material, u.MaterialExpressionVectorParameter, -900, 200)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", colour(rgb))
    custom = MEL.create_material_expression(material, u.MaterialExpressionCustom, -500, 0)
    custom.set_editor_property("code", code)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in ("W", "Tint"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    wire(material, world, "", custom, "W")
    wire(material, tint, "", custom, "Tint")
    rough = MEL.create_material_expression(material, u.MaterialExpressionConstant, -500, 250)
    rough.set_editor_property("r", boards["roughness"])
    if not (MEL.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
            and MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)):
        raise RuntimeError("Could not wire " + FLOOR_MATERIAL)
    MEL.recompile_material(material)
    ASSETS.set_metadata_tag(material, FLAG, stamp)
    save(material)
    return material


def floor_boards(spec, floors):
    """Put the board floor on the clubhouse's floor rows (`floors`: their actors)."""
    boards = spec.get("floorBoards")
    if not boards or not floors:
        return 0
    rgb = next(r["colour"] for r in spec["boxes"] if r["role"] == "floor")
    material = floor_material(boards, rgb)
    for actor in floors:
        actor.static_mesh_component.set_material(0, material)
    u.log(f"LUNDEN_CLUBHOUSE_FLOOR_BOARDS floors={len(floors)} plank={boards['plankWidth']}x{boards['plankLength']}")
    return len(floors)


def install(actors, spec, mark):
    count = panels(actors, spec, mark)
    ball = next((r for r in spec["boxes"] if r["role"] == "discoBall"), None)
    radius = (ball["max"][0] - ball["min"][0]) / 2 if ball else 17.0
    spots = disco_spots(actors, spec, mark, radius)
    return count, spots
