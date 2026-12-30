"""Headless UE check for #2324. Run run-python.ps1 with this file after build_facade.py and compose_world.py."""
import json
import math
from pathlib import Path
import sys
import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/python"))
import build_facade as builder
import facade_scene
import facade_wash

spec = json.loads((project / "Import/measurements.json").read_text())["site"]["facadeLighting"]
rows = facade_scene.validate(spec)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Could not load the composed world")
actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
faces = {a.get_actor_label():a for a in actors if any(str(t).startswith("facade:") for t in a.tags)}
pergolas = spec["pergolaBulbs"]
ground_glows = [s for s in spec["surfaces"] if s["name"] not in facade_wash.WALL_WASHES]
ground_glows.append(facade_scene.spill_mesh(spec))
if len(faces) != len(rows) + len(ground_glows) + 1 + 2 * len(pergolas["sets"]):
    raise RuntimeError("Facade actors missing or duplicated in the composed world")
for i,r in enumerate(rows):
    a = faces[f"Facade_{r['house']}_{r['kind']}_{i}"]
    xyz = a.get_actor_location()
    c = a.get_component_by_class(u.StaticMeshComponent)
    values = c.get_editor_property("custom_primitive_data").get_editor_property("data")
    position = [xyz.x, xyz.y, xyz.z]
    material = c.get_material(0)
    material_name = material.get_name() if material else None
    collision = c.get_collision_enabled()
    differences = {}
    if math.dist(position, r["xyz"]) > .1:
        differences["position (actual, expected)"] = [position, r["xyz"]]
    if len(values) < len(r["values"]) or any(not math.isclose(x,y,abs_tol=.005) for x,y in zip(values,r["values"])):
        differences["custom primitive data (actual, expected)"] = [list(values), r["values"]]
    display = r["kind"] == "window" and (r["house"] == "external" or r.get("plainGlazing"))
    expected_material = builder.DISPLAY_WINDOW.rsplit("/", 1)[-1] if display else "M_Facade_" + r["kind"]
    if material_name != expected_material:
        differences["material (actual, expected)"] = [material_name, expected_material]
    if collision != u.CollisionEnabled.NO_COLLISION:
        differences["collision"] = str(collision)
    if differences:
        raise RuntimeError(f"{a.get_actor_label()}: {differences}")
for s in ground_glows:
    component = faces[s["name"]].get_component_by_class(u.StaticMeshComponent)
    mesh = component.static_mesh
    expected = builder.DISPLAY_POOL if s["name"] == "courtyardBollardPools" else builder.DIR + "/M_Facade_wash"
    if s["name"] == "windowSpillPools":
        expected = builder.DIR + "/M_Facade_spill"
        if component.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION:
            raise RuntimeError("The window spill pools must have no collision")
    if component.get_material(0) != u.load_asset(expected):
        raise RuntimeError("Wrong saved material on " + s["name"])
    pos = faces[s["name"]].get_actor_location()
    actual = component.get_editor_property("custom_primitive_data").get_editor_property("data")
    target = facade_scene.wash_values(s)
    if math.hypot(pos.x, pos.y, pos.z) > .1 or len(actual) < len(target) or math.dist(list(actual)[:len(target)], target) > 1e-4:
        raise RuntimeError("Wrong saved position, opacity or light colour on " + s["name"])
    triangles = mesh.get_num_triangles(0)
    if triangles != len(s["indices"])//3 or mesh.get_name() != "SM_"+s["name"]:
        raise RuntimeError("The native ground glow is missing its measured geometry: " + s["name"])

volume, = (a for a in actors if builder.DISPLAY_WASH_TAG in map(str, a.tags))
if not isinstance(volume, u.PostProcessVolume) or not volume.get_editor_property("unbound"):
    raise RuntimeError("The loaded facade wash volume must be unbound")
blend, = volume.get_editor_property("settings").get_editor_property("weighted_blendables").array
wash = blend.object
mel = u.MaterialEditingLibrary
code = mel.get_material_property_input_node(wash, u.MaterialProperty.MP_EMISSIVE_COLOR)
if (blend.weight != 1 or wash.get_path_name().split(".")[0] != builder.DISPLAY_WASH
        or wash.get_editor_property("blendable_location") != u.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING
        or wash.get_editor_property("blendable_priority") != builder.DISPLAY_WASH_PRIORITY
        or not wash.get_editor_property("disable_pre_exposure_scale")
        or code.get_editor_property("code") != facade_wash.shader(spec["surfaces"])):
    raise RuntimeError("The loaded facade wash does not use the exact exported planes in display space")
inputs = list(mel.get_inputs_for_material_expression(wash, code))
collection, = (node for node in inputs if isinstance(node, u.MaterialExpressionCollectionParameter))
if (collection.get_editor_property("collection").get_path_name().split(".")[0] != builder.LOCAL_MPC
        or str(collection.get_editor_property("parameter_name")) != "WallLevel"):
    raise RuntimeError("The display wash is missing the live facade fade")
# #2430: the bollard bands: their own mesh and material, the threshold and colours as custom primitive data
bands = spec["bollardBands"]
band = faces[bands["name"]].get_component_by_class(u.StaticMeshComponent)
band_values = list(band.get_editor_property("custom_primitive_data").get_editor_property("data"))
band_material = band.get_material(0)
if (band.static_mesh.get_num_triangles(0) != len(bands["indices"])//3 or band.static_mesh.get_name() != "SM_"+bands["name"]
        or not band_material or band_material.get_name() != "M_Facade_band"
        or band.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
        or len(band_values) < 7 or any(not math.isclose(x,y,abs_tol=1e-4) for x,y in zip(band_values,facade_scene.band_values(bands)))):
    raise RuntimeError(f"The courtyard bollard bands lost their mesh, material or switch data: {band_values}")

for index, variant in enumerate(pergolas["sets"], 1):
    for lod in ("near", "far"):
        name = f"courtyardPergola{index}_{lod}"
        actor = faces[name]
        component = actor.get_component_by_class(u.StaticMeshComponent)
        tags = set(map(str, actor.tags))
        values = list(component.get_editor_property("custom_primitive_data").get_editor_property("data"))
        expected = facade_scene.pergola_values(pergolas, variant, lod == "far")
        material = component.get_material(0)
        if (f"lod:{lod}" not in tags or component.static_mesh.get_name() != "SM_" + name
                or component.static_mesh.get_num_triangles(0) != len(variant[lod]["indices"]) // 3
                or not material or material.get_name() != "M_Facade_pergola"
                or material.get_blend_mode() != u.BlendMode.BLEND_MASKED
                or component.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                or component.get_editor_property("cast_shadow")
                or len(values) < len(expected)
                or any(not math.isclose(x, y, abs_tol=.001) for x, y in zip(values, expected))):
            raise RuntimeError(f"Invalid native pergola bulb geometry, variant or material: {name}")
if any(str(tag).startswith("mesh_courtyard-pergola-bulbs_") for actor in actors for tag in actor.tags):
    raise RuntimeError("Static gard copy of a dynamic pergola bulb is still loaded")

ctrl, = (a for a in actors if "lunden:facade-controller" in map(str,a.tags))
weather,wall = u.load_asset(builder.lighting.MPC),u.load_asset(builder.LOCAL_MPC)
def set_value(mpc,name,v):
    u.MaterialLibrary.set_scalar_parameter_value(world,mpc,name,v)
def value(mpc,name):
    return u.MaterialLibrary.get_scalar_parameter_value(world,mpc,name)
saved = [(mpc,n,value(mpc,n)) for mpc,n in [(weather,"Night"),(weather,"PowerAvailable"),(wall,"WallOn"),(wall,"WallLevel")]]
try:
    set_value(wall,"WallOn",0)
    set_value(wall,"WallLevel",0)
    on,off,fade = (spec["wallLight"][k] for k in ("on","off","fade"))
    k = 0
    for n,p,dt,expected in [(off-.01,1,.2,0), (on+.01,1,.3,1), ((on+off)/2,1,.2,1),
                            ((on+off)/2,0,.2,0), ((on+off)/2,1,.2,0), (on+.01,1,2,1), (off-.01,1,.5,0)]:
        set_value(weather,"Night",n)
        set_value(weather,"PowerAvailable",p)
        ctrl.call_method("ReceiveTick", (dt,))
        k = min(1,max(0,k+(1 if expected else -1)*min(dt,1)/fade))
        if value(wall,"WallOn") != expected or not math.isclose(value(wall,"WallLevel"),k,abs_tol=1e-5):
            raise RuntimeError(f"Facade controller failed at night={n}, power={p}, delta={dt}")
    # Change both collections between calls, with no Tick: SettleFacade must read its own fresh inputs.
    for night, power, latch, expected in [(1,1,0,1), (1,0,1,0), ((on+off)/2,1,1,1), ((on+off)/2,1,0,0)]:
        set_value(weather,"PowerAvailable",power)
        set_value(weather,"Night",night)
        set_value(wall,"WallOn",latch)
        set_value(wall,"WallLevel",1-expected)
        ctrl.call_method("SettleFacade")
        if value(wall,"WallOn") != expected or value(wall,"WallLevel") != expected:
            raise RuntimeError(f"Still capture failed at night={night}, power={power}, latch={latch}")
finally:
    for mpc,name,v in saved:
        set_value(mpc,name,v)
u.log(f"LUNDEN_FACADE_LIGHTING_OK {len(rows)} saved faces, {len(ground_glows)} ground glows, display wash, "
      f"bollard bands, {len(pergolas['sets'])} near/far pergolas and seven controller steps")
