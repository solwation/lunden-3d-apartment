"""Generate the three START surface bindings from their existing opaque materials."""
import unreal as u

import collection_ids

MEL = u.MaterialEditingLibrary
ASSETS = u.EditorAssetLibrary
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
SUFFIX = "_StartNight"
PLASTER, ASPHALT = "plaster", "asphalt"
SURFACES = {
    "hus-l": ("mesh_l1_xm1509_z618_y940", "std_f2efe7_r110_m0_vc_tex", PLASTER),
    "l1007-entre": ("mesh_site-asphalt_l0_x288_zm875_y1", "MI_LundenAsphalt", ASPHALT),
    "omgivning": ("mesh_site-asphalt_l0_xm11329_zm5273_y160", "MI_LundenAsphalt", ASPHALT),
}

# The line bounds use src/config.js BASKET.hoop and BASKET.court, converted to native centimetres.
# The 50 cm blend and colour gain are guesses calibrated in the locked #2421 capture.
COURT_COLOR = """
float2 fromStart = Position.xy - float2(350.0, -1590.0);
float2 fromEnd = float2(1250.0, -390.0) - Position.xy;
float width = min(min(fromStart.x, fromStart.y), min(fromEnd.x, fromEnd.y));
float blend = (1.0 - saturate(Day)) * smoothstep(0.0, 50.0, width);
return Base * lerp(float3(1.0, 1.0, 1.0), float3(0.60, 1.05, 1.70), blend);
""".strip()
PLASTER_NIGHT_AO = 0.5  # Guess, measured against the original native and web plaster.


def wire(source, output, target, pin):
    if not MEL.connect_material_expressions(source, output, target, pin):
        raise RuntimeError(f"START night material could not connect {source.get_name()} to {pin}")


def weather_daylight(material, weather):
    return [expr for expr in MEL.get_material_expressions(material)
            if isinstance(expr, u.MaterialExpressionCollectionParameter)
            and expr.get_editor_property("collection") == weather
            and str(expr.get_editor_property("parameter_name")) == "Daylight"]


def configure(material, kind):
    weather = ASSETS.load_asset(WEATHER)
    daylight = next(iter(weather_daylight(material, weather)), None)
    if daylight is None:
        daylight = MEL.create_material_expression(material, u.MaterialExpressionCollectionParameter, -900, 600)
        daylight.set_editor_property("collection", weather)
        daylight.set_editor_property("parameter_name", "Daylight")
    if kind == PLASTER:
        prop = u.MaterialProperty.MP_AMBIENT_OCCLUSION
        original = MEL.get_material_property_input_node(material, prop)
        factor = MEL.create_material_expression(material, u.MaterialExpressionLinearInterpolate, -650, 600)
        factor.set_editor_property("const_a", PLASTER_NIGHT_AO)
        factor.set_editor_property("const_b", 1.0)
        wire(daylight, "", factor, "Alpha")
        output = factor
        if original:
            output = MEL.create_material_expression(material, u.MaterialExpressionMultiply, -350, 600)
            original_pin = str(MEL.get_material_property_input_node_output_name(material, prop))
            wire(original, original_pin, output, "A")
            wire(factor, "", output, "B")
    else:
        prop = u.MaterialProperty.MP_BASE_COLOR
        original = MEL.get_material_property_input_node(material, prop)
        if original is None:
            raise RuntimeError(f"{material.get_path_name()} has no original asphalt colour")
        original_pin = str(MEL.get_material_property_input_node_output_name(material, prop))
        point = MEL.create_material_expression(material, u.MaterialExpressionWorldPosition, -900, 400)
        output = MEL.create_material_expression(material, u.MaterialExpressionCustom, -350, 450)
        pins = []
        for name in ("Base", "Position", "Day"):
            pin = u.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        output.set_editor_property("inputs", pins)
        output.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        output.set_editor_property("code", COURT_COLOR)
        wire(original, original_pin, output, "Base")
        wire(point, "", output, "Position")
        wire(daylight, "", output, "Day")
    if not MEL.connect_material_property(output, "", prop):
        raise RuntimeError(f"{material.get_path_name()} could not connect its START night output")
    errors = list(MEL.recompile_material(material))
    if errors:
        raise RuntimeError(f"{material.get_path_name()} START night shader errors: {errors}")


def copy_chain(original, folder, kind):
    if isinstance(original, u.MaterialInstanceConstant):
        parent = copy_chain(original.get_editor_property("parent"), folder, kind)
    elif not isinstance(original, u.Material):
        raise RuntimeError(f"Unsupported material in START night material chain: {original}")
    copy = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(original.get_name() + SUFFIX, folder, original)
    if not copy:
        raise RuntimeError(f"Could not copy {original.get_path_name()} for the START night surface")
    if isinstance(original, u.MaterialInstanceConstant):
        MEL.set_material_instance_parent(copy, parent)
        MEL.update_material_instance(copy)
    else:
        configure(copy, kind)
    if copy.get_blend_mode() != original.get_blend_mode():
        raise RuntimeError(f"START night material changed blend mode for {original.get_path_name()}")
    return copy


def inputs(material, node):
    return list(MEL.get_inputs_for_material_expression(material, node))


def check_graph(master, source, kind):
    daylight = weather_daylight(master, ASSETS.load_asset(WEATHER))
    if not daylight or collection_ids.unresolved(master):
        raise RuntimeError(f"{master.get_path_name()} has no valid weather Daylight parameter")

    base = u.MaterialProperty.MP_BASE_COLOR
    if kind == ASPHALT:
        output = MEL.get_material_property_input_node(master, base)
        if isinstance(output, u.MaterialExpressionCustom) and output.get_editor_property("code") == COURT_COLOR:
            source_color, position, day = inputs(master, output)
            if source_color and isinstance(position, u.MaterialExpressionWorldPosition) and day in daylight:
                return
    else:
        source_color = MEL.get_material_property_input_node(source, base)
        color = MEL.get_material_property_input_node(master, base)
        ao = u.MaterialProperty.MP_AMBIENT_OCCLUSION
        factor = MEL.get_material_property_input_node(master, ao)
        if isinstance(factor, u.MaterialExpressionMultiply):
            factor = next((node for node in inputs(master, factor)
                           if isinstance(node, u.MaterialExpressionLinearInterpolate) and
                           any(pin in daylight for pin in inputs(master, node))), None)
        if (source_color and type(color) is type(source_color) and color.get_name() == source_color.get_name()
                and isinstance(factor, u.MaterialExpressionLinearInterpolate)
                and factor.get_editor_property("const_a") == PLASTER_NIGHT_AO
                and factor.get_editor_property("const_b") == 1.0
                and any(pin in daylight for pin in inputs(master, factor))):
            return
    raise RuntimeError(f"{master.get_path_name()} has an invalid START night material graph")


def signature(zone):
    """#2799: the build_materials spec hash of the versioned master an asphalt START copy duplicates, for the zone's import
    stamp: a changed master (the wet step, the rain rings) re-imports the zone, so its copy is made again and never keeps
    an older graph (or a weather parameter the collection no longer has). #2798: for the plaster copy, the spec hashes of
    the generated glTF master copies material-map.json `instanceOverrides` puts its key on (the #2783 snow cap and the
    #2798 rain); None without such an entry and for other zones."""
    if zone in SURFACES and SURFACES[zone][2] == PLASTER:
        return _plaster_signature(zone, SURFACES[zone][1])
    if zone not in SURFACES or SURFACES[zone][2] != ASPHALT:
        return None
    original = ASSETS.load_asset(f"/Game/Lunden/Materials/{SURFACES[zone][1]}")
    if not isinstance(original, u.MaterialInstanceConstant):
        raise RuntimeError(f"{zone}: missing the versioned START night source {SURFACES[zone][1]}: run build_materials.py")
    master = original.get_base_material()
    return ASSETS.get_metadata_tag(master, "Lunden.SpecHash") or master.get_path_name()


def _plaster_signature(zone, key):
    import json
    import re
    from pathlib import Path
    table = json.loads((Path(__file__).resolve().parents[1] / "material-map.json").read_text(encoding="utf-8"))
    entry = next((e for e in (table.get("instanceOverrides") or {}).get("entries", [])
                  if (not e.get("zones") or zone in e["zones"]) and not e.get("mesh") and re.search(e["match"], key)), None)
    masters = sorted((entry or {}).get("masters", {}).values())
    if not masters:
        return None
    tags = []
    for path in masters:
        master = ASSETS.load_asset(path)
        tags.append(ASSETS.get_metadata_tag(master, "Lunden.SpecHash") if master else path)
    return "|".join(t or p for t, p in zip(tags, masters))


def apply(zone, by_id, generated_root, *, check_only=False):
    if zone not in SURFACES:
        return {}
    node, key, kind = SURFACES[zone]
    actor = by_id.get(node)
    component = actor.get_component_by_class(u.StaticMeshComponent) if actor else None
    mesh = component.static_mesh if component else None
    if not mesh or mesh.get_name() != node or len(mesh.static_materials) != 1:
        raise RuntimeError(f"{zone}: cannot find the single material slot on START night surface {node}")
    slot, = mesh.static_materials
    material = slot.material_interface
    folder = f"{generated_root}/{zone}/Materials/StartNight"
    if not check_only:
        if not isinstance(material, u.MaterialInstanceConstant) or material.get_name() != key:
            raise RuntimeError(f"{zone}/{node}: expected original START night material {key}")
        collection_ids.ids({WEATHER: {"Daylight"}})
        material = copy_chain(material, folder, kind)
        slot.material_interface = material
        mesh.set_editor_property("static_materials", [slot])
    name = key + SUFFIX
    if not material or material.get_path_name() != f"{folder}/{name}.{name}" or component.get_material(0) != material:
        raise RuntimeError(f"{zone}/{node}: invalid effective START night material binding")
    source = None
    if kind == PLASTER:
        source = ASSETS.load_asset(f"{generated_root}/{zone}/Materials/{key}")
        if not isinstance(source, u.MaterialInstanceConstant):
            raise RuntimeError(f"{zone}/{node}: missing original START night plaster instance")
    check_graph(material.get_base_material(), source.get_base_material() if source else None, kind)
    u.log(f"LUNDEN_START_NIGHT {zone}/{node}: {material.get_path_name()}")
    return {material.get_path_name(): source} if source else {}
