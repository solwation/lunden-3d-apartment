"""Build #2324's facade sublevel from the exported desktop meshes. Run with run-python.ps1 after build_lighting.py."""
import hashlib
import json
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lighting as lighting
import facade_scene as facade
import facade_wash
import collection_ids
import neutral_tonemap

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
DIR = "/Game/Lunden/Generated/FacadeLighting"
LEVEL = DIR + "/Level_facade_lighting"
LOCAL_MPC = DIR + "/MPC_LundenFacade"
CONTROLLER = DIR + "/BP_LundenFacade"
DISPLAY_WASH = DIR + "/M_FacadeDisplayWash"
DISPLAY_WINDOW = DIR + "/M_FacadeDisplayWindow"
DISPLAY_POOL = DIR + "/M_FacadeDisplayPool"
DISPLAY_WASH_TAG = "lunden:facade-display-wash"
DISPLAY_WASH_PRIORITY = 22
PLANE = "/Engine/BasicShapes/Plane"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
FOLDER = PROJECT / "Content/Lunden/Generated/FacadeLighting"
STAMP = FOLDER / "facade-stamp.json"
SOURCES = {"PositionWS": u.MaterialExpressionWorldPosition, "ViewDir": u.MaterialExpressionCameraVectorWS,
           "Seconds": u.MaterialExpressionTime, "UV": u.MaterialExpressionTextureCoordinate,
           "CameraWS": u.MaterialExpressionCameraPositionWS, "ScreenPixel": u.MaterialExpressionScreenPosition}
WALL_PARAMETERS = {"WallOn", "WallLevel"}  # MPC_LundenFacade, a file of this folder: the stamp's file hashes cover it


def weather_reads():
    """#2408: the MPC_LundenWeather parameters the facade materials read (their inputs, and Night for the radiance gain)."""
    names = {n for kind in facade.INPUTS for n in facade.INPUTS[kind] if n not in SOURCES and n not in WALL_PARAMETERS}
    return {lighting.MPC: tuple(sorted(names | {"Night"}))}


def unresolved_reads():
    """#2408: facade materials whose collection expressions no longer name a parameter."""
    out = []
    for path in [DISPLAY_WASH, DISPLAY_WINDOW, DISPLAY_POOL, *(DIR + "/M_Facade_" + kind for kind in facade.FIELDS)]:
        if ASSETS.does_asset_exist(path):
            out += [f"{path}: {e}" for e in collection_ids.unresolved(ASSETS.load_asset(path))]
    return out


def asset(path, cls, factory):
    return ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else lighting.create(path, cls, factory)


def wall_collection():
    mpc = asset(LOCAL_MPC, u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew())
    if not list(mpc.get_editor_property("scalar_parameters")):
        entries = []
        for name in ("WallOn", "WallLevel"):
            entry = u.CollectionScalarParameter()
            entry.set_editor_property("parameter_name", name)
            entry.set_editor_property("default_value", 0)
            entries.append(entry)
        mpc.set_editor_property("scalar_parameters", entries)
        lighting.save(mpc)
    return mpc


def wall_controller(spec, weather, wall):
    bp = lighting.load_or_create_blueprint(CONTROLLER, u.Actor)
    g = lighting.Graph(bp)
    def read(chain, mpc, name):
        node = g.call("KismetMaterialLibrary:GetScalarParameterValue", ParameterName=name)
        lighting.constant(node, "Collection", mpc.get_path_name())
        # This getter has exec pins. Its output belongs to the event that executed it.
        chain.then(node)
        return node, "ReturnValue"

    def update(event, ticking):
        chain = lighting.Chain(event)
        expr = lighting.Expr(g, {"night": read(chain, weather, "Night"),
                                 "power": read(chain, weather, "PowerAvailable"),
                                 "latch": read(chain, wall, "WallOn"),
                                 "on": float(spec["on"]), "off": float(spec["off"])})
        desired = expr.run("desired = select(power > 0.5, select(latch > 0.5, select(night < off, 0, 1), select(night > on, 1, 0)), 0)")["desired"]
        level = desired
        if ticking:
            expr.env.update(level=read(chain, wall, "WallLevel"), dt=(event, "DeltaSeconds"), fade=float(spec["fade"]))
            level = expr.run("amount = clamp(level + select(desired > 0.5, 1, -1) * min(dt,1) / fade, 0, 1)")["amount"]
        for name, value in (("WallLevel", level), ("WallOn", desired)):
            node = g.call("KismetMaterialLibrary:SetScalarParameterValue", ParameterName=name)
            lighting.constant(node, "Collection", wall.get_path_name())
            expr.feed(node, "ParameterValue", value)
            chain.then(node)

    update(g.event("Tick", "ReceiveTick"), ticking=True)
    # Still captures run in an editor world without Tick. Read the same inputs on their own exec chain.
    update(g.custom("SettleFacade"), ticking=False)
    lighting.BP.compile_blueprint(bp)
    if g.g.list_nodes_with_errors():
        raise RuntimeError("Could not compile BP_LundenFacade")
    lighting.save(bp)
    return bp


def custom_input(name):
    pin = u.CustomInput()  # #2382: 5.8 structs take no keyword arguments; set fields as stair_lamp.py does
    pin.set_editor_property("input_name", name)
    return pin


def display_wash(surfaces, wall):
    mat = asset(DISPLAY_WASH, u.Material, u.MaterialFactoryNew())
    collection_ids.clear_graph(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location", u.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    mat.set_editor_property("blendable_priority", DISPLAY_WASH_PRIORITY)
    mat.set_editor_property("disable_pre_exposure_scale", True)
    mat.set_editor_property("is_blendable", True)
    code = MEL.create_material_expression(mat, u.MaterialExpressionCustom, 0, 0)
    sources = (
        ("Scene", u.MaterialExpressionSceneTexture, "Color"),
        ("WPos", u.MaterialExpressionWorldPosition, "XYZ"),
        ("Cam", u.MaterialExpressionCameraPositionWS, ""),
        ("WallLevel", u.MaterialExpressionCollectionParameter, ""),
    )
    code.set_editor_property("inputs", [custom_input(name) for name, _, _ in sources])
    code.set_editor_property("code", facade_wash.shader(surfaces))
    code.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    for i, (name, cls, pin) in enumerate(sources):
        source = MEL.create_material_expression(mat, cls, -500, i * 100)
        if name == "Scene":
            source.set_editor_property("scene_texture_id", u.SceneTextureId.PPI_POST_PROCESS_INPUT0)
        if name == "WallLevel":
            source.set_editor_property("collection", wall)
            source.set_editor_property("parameter_name", name)
        if not MEL.connect_material_expressions(source, pin, code, name):
            raise RuntimeError(f"Display wash could not bind {name}")
    if not MEL.connect_material_property(code, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Display wash could not bind the emissive output")
    if errors := list(MEL.recompile_material(mat)):
        raise RuntimeError(f"Display wash compile failed: {errors}")
    lighting.save(mat)
    return mat


def material(kind, spec, weather, wall, display=False):
    path = DIR + "/M_Facade_" + kind
    if display and kind != "spill":
        path = {"window": DISPLAY_WINDOW, "wash": DISPLAY_POOL}[kind]
    mat = asset(path, u.Material, u.MaterialFactoryNew())
    collection_ids.clear_graph(mat)  # #2408: no orphaned collection expression survives a rebuild
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    blend = {"room": u.BlendMode.BLEND_TRANSLUCENT, "lens": u.BlendMode.BLEND_OPAQUE, "band": u.BlendMode.BLEND_OPAQUE,
             "pergola": u.BlendMode.BLEND_MASKED}
    mat.set_editor_property("blend_mode", blend.get(kind, u.BlendMode.BLEND_ADDITIVE))
    mat.set_editor_property("two_sided", kind == "wash")  # room face normals are exported individually
    sources = SOURCES
    inputs = facade.INPUTS[kind]
    if display:
        sources = {**sources, "OpaqueScene": u.MaterialExpressionSceneColor, "Exposure": u.MaterialExpressionEyeAdaptation}
        inputs = [*inputs, "OpaqueScene", "Exposure"]
    names = facade.FIELDS[kind] + inputs
    code = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -300, 0)
    code.set_editor_property("inputs", [custom_input(n) for n in names])
    code.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    body = (facade.display_shader(kind, spec, neutral_tonemap.NEUTRAL_HLSL, neutral_tonemap.OETF_HLSL)
            if display else facade.shader(kind, spec))
    code.set_editor_property("code", body)
    for i, name in enumerate(names):
        if name in facade.FIELDS[kind]:
            e = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -800,i*65)
            e.set_editor_property("parameter_name", name)
            e.set_editor_property("use_custom_primitive_data", True)
            e.set_editor_property("primitive_data_index", i)
        elif name in sources:
            e = MEL.create_material_expression(mat, sources[name], -800,i*65)
        else:
            e = MEL.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -800,i*65)
            e.set_editor_property("collection", wall if name in WALL_PARAMETERS else weather)
            e.set_editor_property("parameter_name", name)
        if not MEL.connect_material_expressions(e, "PixelPosition" if name == "ScreenPixel" else "", code, name):
            raise RuntimeError(f"{kind}: failed to connect {name}")
    outputs = [("rgb",u.MaterialProperty.MP_EMISSIVE_COLOR)]
    if kind == "room":
        outputs.append(("a",u.MaterialProperty.MP_OPACITY))
    if kind == "pergola":
        outputs.append(("a", u.MaterialProperty.MP_OPACITY_MASK))
    for channels, prop in outputs:
        mask = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -100, 0 if channels=="rgb" else 120)
        for ch in "rgba":
            mask.set_editor_property(ch, ch in channels)
        if not MEL.connect_material_expressions(code, "", mask, ""):
            raise RuntimeError(f"{kind}: failed to connect {channels}")
        output = mask
        if prop == u.MaterialProperty.MP_EMISSIVE_COLOR and not display:
            # The desktop shader returns scene colour at its own exposure. Convert that colour to native
            # radiance using the measured game exposure in the two November reference views (#2324).
            output = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, 80, -75)
            if kind == "pergola":
                # The web bulbs use toneMapped:false; remove the camera's exposure without a fitted gain.
                inverse = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -100, -210)
                if not MEL.connect_material_expressions(inverse, "", output, "B"):
                    raise RuntimeError("Could not compensate pergola bulb exposure")
            elif kind == "wash":
                # Additive light overlays the already-lit wall or ground. Interpolate the two native
                # render trials against the web's measured radial profile (gain 1 too dim, gain 5.86 too bright).
                output.set_editor_property("const_b", 2.65)
            else:
                night = MEL.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -300, -210)
                night.set_editor_property("collection", weather)
                night.set_editor_property("parameter_name", "Night")
                gain = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -100, -210)
                gain.set_editor_property("const_a", 2 ** 1.965)
                gain.set_editor_property("const_b", 2 ** 2.55)
                if not (MEL.connect_material_expressions(night, "", gain, "Alpha")
                        and MEL.connect_material_expressions(gain, "", output, "B")):
                    raise RuntimeError(f"{kind}: failed to connect the exposure-dependent radiance gain")
            if not MEL.connect_material_expressions(mask, "", output, "A"):
                raise RuntimeError(f"{kind}: failed to connect the facade radiance conversion")
        if not MEL.connect_material_property(output, "", prop):
            raise RuntimeError(f"{kind}: failed to connect {channels} output")
    errors = list(MEL.recompile_material(mat))
    if display and errors:
        raise RuntimeError(f"{path}: material compile failed: {errors}")
    assumption = "guess: native facade radiance calibrated to the matched November game views (#2324)"
    if display:
        assumption = "source sRGB additive light over the exposed opaque surface (#2455, #3095)"
    elif kind == "pergola":
        assumption = "source sRGB colours, with native exposure removed before tone mapping (#2450)"
    ASSETS.set_metadata_tag(mat, "Lunden.Assumption", assumption)
    lighting.save(mat)
    return mat


def glow_mesh(surface, template):
    path = DIR + "/SM_" + surface["name"]
    mesh = (ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else
            lighting.TOOLS.duplicate_asset(path.rsplit("/",1)[1], DIR, template))
    mesh.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(mesh)
    group = desc.create_polygon_group()
    slot = mesh.get_editor_property("static_materials")[0].get_editor_property("material_slot_name")
    desc.set_polygon_group_material_slot_name(group, slot)
    vertex_ids = []
    for x,y,z,uvx,uvy in surface["vertices"]:
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, u.Vector(x,y,z))
        vertex_ids.append(vertex)
    indices = surface["indices"]
    for start in range(0,len(indices),3):
        corners = []
        for i in indices[start:start+3]:
            corner = desc.create_vertex_instance(vertex_ids[i])
            desc.set_vertex_instance_uv(corner, u.Vector2D(*surface["vertices"][i][3:]))
            corners.append(corner)
        desc.create_triangle(group, corners)
    # Commit source mesh descriptions as well as render buffers so the editor can save and cook the assets.
    mesh.build_from_static_mesh_descriptions([desc], False, False)
    lighting.save(mesh)
    return mesh


def level(rows, spec, materials, manager, display_material):
    levels = u.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    template = u.load_asset(PLANE)
    if not template:
        raise RuntimeError("Missing stock UE plane " + PLANE)
    controller = actors.spawn_actor_from_class(manager.generated_class(), u.Vector())
    controller.set_actor_label("Lunden facade lights")
    controller.tags = [u.Name("lunden:facade-controller")]

    volume = actors.spawn_actor_from_class(u.PostProcessVolume, u.Vector())
    volume.set_actor_label("Lunden facade display wash")
    volume.tags = [u.Name(DISPLAY_WASH_TAG)]
    volume.set_editor_property("unbound", True)
    volume.set_editor_property("priority", 85.0)
    notify = u.PropertyAccessChangeNotifyMode.NEVER
    settings = volume.get_editor_property("settings").copy()
    blend = u.WeightedBlendable(weight=1.0, object=display_material)
    settings.set_editor_property("weighted_blendables", u.WeightedBlendables(array=[blend]), notify)
    volume.set_editor_property("settings", settings, notify)

    def place(label, tags, mesh, kind, values, pos, rot, scale, display=False):
        actor = actors.spawn_actor_from_class(u.StaticMeshActor, pos, rot)
        actor.set_actor_label(label)
        actor.tags = [u.Name(t) for t in tags]
        comp = actor.get_component_by_class(u.StaticMeshComponent)
        comp.set_static_mesh(mesh)
        comp.set_material(0, materials["display_" + kind if display else kind])
        comp.set_editor_property("cast_shadow", False)
        # An explicit profile disables static mesh default collision when the saved sublevel registers again.
        comp.set_collision_profile_name("NoCollision")
        comp.set_default_custom_primitive_data_float_array(0, [float(v) for v in values])
        comp.set_editor_property("translucency_sort_priority", {"wash":1,"spill":1,"window":3,"room":2}.get(kind,0))
        actor.set_actor_scale3d(scale)

    for i, r in enumerate(rows):
        nx, ny = r["normal"]
        rot = u.MathLibrary.make_rot_from_xz(u.Vector(ny,-nx,0), u.Vector(nx,ny,0))
        w,h = r["size"]
        # External windows and small detailed panes have an opaque backdrop, without a translucent room.
        display = r["kind"] == "window" and (r.get("plainGlazing") or r["house"] == "external")
        place(f"Facade_{r['house']}_{r['kind']}_{i}", ["facade:"+r["kind"], "house:"+r["house"]],
              template, r["kind"], r["values"], u.Vector(*r["xyz"]), rot, u.Vector(w/100,h/100,1), display)
    for s in spec["surfaces"]:
        if s["name"] in facade_wash.WALL_WASHES:
            continue
        place(s["name"], ["facade:wash"], glow_mesh(s,template), "wash", facade.wash_values(s),
              u.Vector(), u.Rotator(), u.Vector(1,1,1), display=s["name"] == "courtyardBollardPools")
    spill = facade.spill_mesh(spec)
    place(spill["name"], ["facade:spill"], glow_mesh(spill, template), "spill", facade.wash_values(spill),
          u.Vector(), u.Rotator(), u.Vector(1,1,1))
    # #2430: the bollards' bands, one mesh 1 mm proud of the imported gard band, switched by the material alone
    bands = spec["bollardBands"]
    place(bands["name"], ["facade:band"], glow_mesh(bands,template), "band", facade.band_values(bands), u.Vector(), u.Rotator(), u.Vector(1,1,1))
    pergolas = spec["pergolaBulbs"]
    for index, variant in enumerate(pergolas["sets"], 1):
        for lod in ("near", "far"):
            name = f"courtyardPergola{index}_{lod}"
            mesh = glow_mesh({"name": name, **variant[lod]}, template)
            place(name, ["facade:pergola", "lod:" + lod], mesh, "pergola",
                  facade.pergola_values(pergolas, variant, lod == "far"), u.Vector(), u.Rotator(), u.Vector(1, 1, 1))
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in FOLDER.glob("*") if p.suffix in (".uasset",".umap")}


def main(argv):
    paths = [s for s in argv if not s.startswith("--")]
    spec = json.loads((Path(paths[0]) if paths else PROJECT / "Import/measurements.json").read_text())["site"]["facadeLighting"]
    rows = facade.validate(spec)
    weather = ASSETS.load_asset(lighting.MPC)
    # #2382: struct and asset properties through get_editor_property (5.8 has no Python attributes for them)
    names = {str(p.get_editor_property("parameter_name")) for p in weather.get_editor_property("scalar_parameters")} if weather else set()
    if not {"Night","Hour","PowerAvailable"} <= names:
        raise RuntimeError("Run build_lighting.py with the facade clock/power collection first (#2373)")
    digest = hashlib.sha256(json.dumps(spec,sort_keys=True).encode())
    for p in (Path(__file__), Path(facade.__file__), Path(facade_wash.__file__), *sorted(facade.SHADERS.glob("*.hlsl"))):
        digest.update(p.read_bytes())
    # #2408: the weather collection's parameter GUIDs; a collection rebuilt with new ones rebuilds the facade materials
    digest.update(json.dumps(collection_ids.ids(weather_reads()), sort_keys=True).encode())
    digest.update((neutral_tonemap.NEUTRAL_HLSL + neutral_tonemap.OETF_HLSL).encode())
    stamp = {"input": digest.hexdigest(), "files": hashes()}
    unresolved = unresolved_reads()
    if (STAMP.exists() and "M_FacadeDisplayWash.uasset" in stamp["files"]
            and stamp == json.loads(STAMP.read_text()) and not unresolved
            and "--force" not in argv):
        u.log("LUNDEN_FACADE_OK unchanged")
        return
    if "--check" in argv:
        raise RuntimeError("Native facade missing or stale" + "".join("; " + e for e in unresolved))
    wall = wall_collection()
    manager = wall_controller(spec["wallLight"],weather,wall)
    materials = {kind: material(kind, spec, weather, wall, display=kind == "spill") for kind in facade.FIELDS}
    for kind in ("window", "wash"):
        materials["display_" + kind] = material(kind, spec, weather, wall, display=True)
    level(rows, spec, materials, manager, display_wash(spec["surfaces"], wall))
    for name in sorted(facade_wash.WALL_WASHES):
        path = DIR + "/SM_" + name
        if ASSETS.does_asset_exist(path) and not ASSETS.delete_asset(path):
            raise RuntimeError("Could not remove the retired facade wash mesh " + path)
    stamp["files"] = hashes()
    STAMP.write_text(json.dumps(stamp,sort_keys=True,indent=2)+"\n")
    ground_count = len(spec["surfaces"]) - len(facade_wash.WALL_WASHES) + 1
    u.log(f"LUNDEN_FACADE_OK {len(rows)} faces, {ground_count} ground glow meshes, "
          f"display wash, bollard bands and {len(spec['pergolaBulbs']['sets'])} pergolas")


if __name__ == "__main__":
    main(sys.argv[1:])
