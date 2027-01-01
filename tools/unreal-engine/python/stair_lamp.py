"""Light functions from the web lamp-wash visibility profiles exported with the lamps.

L1007's lamps (`stairVisibility`: since #2732 everywhere, as the web's wash lights only what a lamp sees in the plan;
before it applied only inside the stair's `stair.lightBounds`, so light went through the flat's other walls) and the
visit flats' lamps (#2634, `washVisibility`: the flat's own wash box, 0 outside it as the web's wash).
A spotlight bar (#3533, #3095) also has `beams`: its one light is bright in each spot's cone and weak everywhere else."""
import hashlib
import math

FOLDER = "/Game/Lunden/Generated/Lighting/StairLightFunctions"
VISIT_FOLDER = "/Game/Lunden/Generated/Lighting/VisitLightFunctions"
# A bar's light is exported at a pendant's strength. In a cone it is BEAM_PEAK times that, outside BEAM_REST of the cone's
# light (what the spots' own housings and lenses spread). Both are *guesses*: a light function only dims.
BEAM_PEAK, BEAM_REST = 5.0, 0.1


def number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Non-finite stair lamp coefficient")
    return format(value, ".10f").rstrip("0").rstrip(".") or "0"


def candela_scale(row):
    return BEAM_PEAK if row.get("beams") else 1.0


def beam_code(beams):
    """A factor 0-1 for the receiver P: 1 inside a spot's cone, BEAM_REST outside them all."""
    inner, outer, spots = float(beams["inner"]), float(beams["outer"]), beams["spots"]
    if not (0 < outer < inner <= 1) or not spots:
        raise ValueError("A spotlight bar needs spots and 0 < outer < inner <= 1")
    code = ["float beams = 0.0;"]
    for spot in spots:
        if abs(math.hypot(*spot["axis"]) - 1) > 0.01:
            raise ValueError("A spot's axis needs to have the length 1")
        origin, axis = (", ".join(number(n) for n in spot[key]) for key in ("origin", "axis"))
        code.append(f"beams += smoothstep({number(outer)}, {number(inner)}, dot(normalize(P - float3({origin})), float3({axis})));")
    return "\n".join([*code, f"float spot = lerp({number(BEAM_REST)}, 1.0, saturate(beams));"])


def mask_of(row, stair_bounds):
    """(bounds, profiles, value outside the bounds) of a lamp row's light function, or None."""
    if row.get("stairVisibility") and row.get("washVisibility"):
        raise ValueError(f"{row['id']}: a lamp has one visibility profile")
    if row.get("stairVisibility"):
        return [], row["stairVisibility"], 1.0  # (#2732: no box, the mask everywhere)
    if wash := row.get("washVisibility"):
        if wash.get("outside") != 0 or not wash.get("bounds"):
            raise ValueError(f"{row['id']}: a wash visibility profile needs its box and outside 0")
        return wash["bounds"], wash["profiles"], 0.0
    if row.get("beams"):
        return [], [{"weight": 1}], 1.0
    return None


def row_shader(row, stair_bounds):
    return shader(*mask_of(row, stair_bounds), row.get("beams"))


def shader(bounds, profiles, outside=1.0, beams=None):
    """LightFunctionCommon.ush reconstructs the receiver's world position. Unreal XY = plan x/z, Z = web height."""
    if outside not in (0.0, 1.0):
        raise ValueError("A light function is 0 or 1 outside its bounds")
    edge = "1.0" if outside else "0.0"  # (the stair masks' saved code says 1.0)
    code = ["float3 P = WorldCm * 0.01, C = EyeCm * 0.01;", "float shaft = 0.0;"]
    for box in bounds:
        lo, hi = (", ".join(number(n) for n in box[i:i+3]) for i in (0, 3))
        code.append(f"""{{
    float3 outside = max(float3({lo}) - P, P - float3({hi}));
    shaft = max(shaft, 1.0 - smoothstep(0.0, 0.05, max(outside.x, max(outside.y, outside.z))));
}}""")
    if bounds:
        code.append(f"if (shaft == 0.0) return {edge};")
    code.append("float visible = 0.0;")
    total = sum(p["weight"] for p in profiles)
    if total <= 0:
        raise ValueError("A lamp visibility profile needs a positive anchor weight")
    for profile in profiles:
        weight = number(profile["weight"] / total)
        if "rays" not in profile:
            code.append(f"visible += {weight};")
            continue
        rays = profile["rays"]
        count = len(rays)
        if count < 2:
            raise ValueError("An angular visibility profile needs at least two rays")
        origin = ", ".join(number(x) for x in profile["origin"])
        split = number(profile["split"])
        code.append(f"""{{
    static const float rays[{count}] = {{ {", ".join(number(r) for r in rays)} }};
    float2 origin = float2({origin});
    float2 offsets[2] = {{ P.xy - origin, C.xy - origin }};
    bool seen[2];
    [unroll] for (uint j = 0; j < 2; ++j) {{
        float2 o = offsets[j];
        float t = frac(atan2(o.y, o.x) / 6.28318530718 + 1.0) * {count};
        uint k = min((uint)floor(t), {count - 1}u);
        float reach = lerp(rays[k], rays[(k + 1u) % {count}u], frac(t));
        seen[j] = length(o) <= reach + 0.05;
    }}
    bool onFloor = (P.z > {split}) == {str(bool(profile["level"])).lower()};
    // An unshaded light visible from the visitor's own floor can be a direct web pool light.
    // Preserve its direct contribution. Shaded or obscured lights get the web wash cutoff.
    bool direct = {str(profile["canPool"]).lower()} && seen[1] && ((C.z > {number(profile["viewerSplit"])}) == {str(bool(profile["level"])).lower()});
    visible += (direct || (onFloor && seen[0])) ? {weight} : 0.0;
}}""")
    if beams:
        if bounds:
            raise ValueError("A spotlight bar has no bounds")
        code += [beam_code(beams), "return visible * spot;"]
        return "\n".join(code)
    code.append(f"return lerp({edge}, visible, shaft);" if bounds else "return visible;")
    return "\n".join(code)


def path_for(row):
    return (VISIT_FOLDER if row.get("washVisibility") else FOLDER) + "/M_" + row["id"]


def graph_matches(material, code):
    import unreal as u
    if not material or material.get_editor_property("material_domain") != u.MaterialDomain.MD_LIGHT_FUNCTION:
        return False
    mel = u.MaterialEditingLibrary
    node = mel.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionCustom) or node.get_editor_property("code") != code:
        return False
    inputs = mel.get_inputs_for_material_expression(material, node)
    return (any(isinstance(source, u.MaterialExpressionWorldPosition) for source in inputs)
            and any(isinstance(source, u.MaterialExpressionCameraPositionWS) for source in inputs))


def build(row, stair_bounds):
    import unreal as u
    code = row_shader(row, stair_bounds)
    digest = hashlib.sha256(code.encode()).hexdigest()
    path = path_for(row)
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = eal.load_asset(path) if eal.does_asset_exist(path) else None
    if mat and eal.get_metadata_tag(mat, "Lunden.StairVisibility") == digest and graph_matches(mat, code):
        return mat
    if mat:
        mel.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit("/", 1)[1], path.rsplit("/", 1)[0], u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_LIGHT_FUNCTION)
    node = mel.create_material_expression(mat, u.MaterialExpressionCustom, -300, 0)
    node.set_editor_property("description", "Lamp visibility from the web wash")
    node.set_editor_property("code", code)
    node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    inputs = [("WorldCm", u.MaterialExpressionWorldPosition), ("EyeCm", u.MaterialExpressionCameraPositionWS)]
    pins = []
    for name, _ in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    for i, (name, cls) in enumerate(inputs):
        source = mel.create_material_expression(mat, cls, -680, i*130)
        if not mel.connect_material_expressions(source, "", node, name):
            raise RuntimeError(f"{path}: cannot connect {name}")
    if not mel.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(f"{path}: cannot connect the light function")
    mel.recompile_material(mat)
    eal.set_metadata_tag(mat, "Lunden.StairVisibility", digest)
    if not eal.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return mat
