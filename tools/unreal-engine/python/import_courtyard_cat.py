"""Interchange art adapter for the Kanel skeletal export zone (#2344) and the other outdoor cats' zones (#2654, coat CAT_COAT).

#2921: the generated coat master carries the web's coat shader (src/catfur.js): strand clumps along the lie of the coat and a
Kajiya-Kay sheen across the strands, both from the export's `fur` (CAT_LIFE.fur) as parameter values, per slot the strand and
sheen strength (a sphynx's `naked`, 0 on the bare nose, eyes and pupils) and the tail's own strand direction (its tube's
tangent). The sheen brightens the base colour, so Unreal's own lights and shadows scale it as the web scales it by the light the
surface already gets (no extra pass, no fur geometry)."""

import hashlib
import json
import math
import re

import unreal as u

ZONE = "gard-kanel"
ASSETS = u.EditorAssetLibrary
COAT = "M_KanelCoat"
CAT_COAT = "M_OutdoorCatCoat"  # (#2654: the other cats' zones)


FUR_SCALARS = ("FurFreq", "FurAlong", "FurStreak", "FurFade0", "FurFade1", "FurShine", "FurSheen", "FurWhite")
FUR_SLOT = ("FurStrands", "FurGloss", "FurTail")
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
FUR_STEP = "Cat fur (src/catfur.js, #2921)"
# P pre-skinned local position (cm), D the lie of the coat (local), C the coat colour, N the normal, V toward the eye, S/M toward
# the sun and the moon (MPC_LundenWeather), T the tail tube's tangent, W the lie in world space; catfur.js fragColor/fragLight.
FUR_HLSL = r"""
struct LundenCatFur {
  float h(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17.0; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float n(float3 x) {
    float3 i = floor(x), f = frac(x); f = f * f * (3.0 - 2.0 * f);
    return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z);
  }
};
LundenCatFur cf;
float3 d = normalize(D);
float3 ax = abs(d.x) < 0.9 ? float3(1, 0, 0) : float3(0, 1, 0);
float3 a = normalize(cross(d, ax)), b = cross(d, a);
float3 p = P * 0.01;
float3 q = float3(dot(p, a), dot(p, b), dot(p, d) * Along) * Freq;
#if PIXELSHADER
float w = fwidth(q.x) + fwidth(q.y);
#else
float w = 0.0;  // (no screen derivatives outside a pixel shader, e.g. ray-tracing hits)
#endif
float s = (cf.n(q) * 2.0 - 1.0) * Streak * Strands * (1.0 - smoothstep(Fade0, Fade1, w));
float3 c = C * (1.0 + s);
float3 t = Tail > 0.5 ? T : W;
float3 nn = normalize(N);
t = t - nn * dot(t, nn);
float tl = length(t);
if (tl > 1e-5 && Gloss > 0.0) {
  t /= tl;
  float3 l = normalize(S.z > 0.0 ? S : M);
  float th = dot(t, normalize(l + V));
  float k = pow(max(0.0, 1.0 - th * th), Shine * 0.5) * smoothstep(-0.1, 0.4, dot(nn, l));
  c += lerp(c, float3(1, 1, 1), White) * k * Sheen * Gloss;
}
return c;
"""


def fur_values(fur):
    return {"FurFreq": fur["freq"], "FurAlong": fur["along"], "FurStreak": fur["streak"], "FurFade0": fur["fade"][0],
            "FurFade1": fur["fade"][1], "FurShine": fur["shine"], "FurSheen": fur["sheen"], "FurWhite": fur["white"]}


def fur_step(master, fur):
    """Put the coat shader between the vertex-coloured base colour and BaseColor of a fresh copy of the glTF master."""
    edit, P = u.MaterialEditingLibrary, u.MaterialProperty
    colour = edit.get_material_property_input_node(master, P.MP_BASE_COLOR)
    out = edit.get_material_property_input_node_output_name(master, P.MP_BASE_COLOR)
    if colour is None:
        raise RuntimeError("The coat master has nothing on BaseColor")
    x, y = colour.get_editor_property("material_expression_editor_x") + 300, colour.get_editor_property("material_expression_editor_y")

    def node(cls, row, **props):
        e = edit.create_material_expression(master, cls, x - 300, y + 120 * row)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e
    weather = ASSETS.load_asset(WEATHER)
    if weather is None:
        raise RuntimeError(f"{WEATHER} is missing: run build_lighting.py")
    values = fur_values(fur)
    lie = node(u.MaterialExpressionVectorParameter, 1, parameter_name="FurDir", default_value=u.LinearColor(-1, 0, -0.55, 0))
    world = node(u.MaterialExpressionTransform, 2, transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    # the pre-skinned position exists only in the vertex shader: interpolated to the pixel shader
    bind = node(u.MaterialExpressionVertexInterpolator, 3)
    if not edit.connect_material_expressions(node(u.MaterialExpressionPreSkinnedPosition, 3), "", bind, "VS"):
        raise RuntimeError("Could not interpolate the pre-skinned position")
    pins = {"C": (colour, out), "P": (bind, "PS"), "D": (lie, ""),
            "N": (node(u.MaterialExpressionVertexNormalWS, 4), ""), "V": (node(u.MaterialExpressionCameraVectorWS, 5), ""),
            "S": (node(u.MaterialExpressionCollectionParameter, 6, collection=weather, parameter_name="SunDir"), ""),
            "M": (node(u.MaterialExpressionCollectionParameter, 7, collection=weather, parameter_name="MoonDir"), ""),
            "T": (node(u.MaterialExpressionVertexTangentWS, 8), ""), "W": (world, "")}
    for i, name in enumerate(FUR_SCALARS + FUR_SLOT):
        default = values.get(name, {"FurStrands": 1.0, "FurGloss": 1.0, "FurTail": 0.0}.get(name))
        pins[name[3:]] = (node(u.MaterialExpressionScalarParameter, 9 + i, parameter_name=name, default_value=float(default)), "")
    custom = edit.create_material_expression(master, u.MaterialExpressionCustom, x, y)
    inputs = []
    for name in pins:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
    custom.set_editor_property("inputs", inputs)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", FUR_STEP)
    custom.set_editor_property("code", FUR_HLSL)
    if not edit.connect_material_expressions(lie, "", world, ""):
        raise RuntimeError("Could not turn the lie of the coat into world space")
    for name, (source, pin) in pins.items():
        if not edit.connect_material_expressions(source, pin, custom, name):
            raise RuntimeError(f"Could not wire the coat shader's {name}")
    if not edit.connect_material_property(custom, "", P.MP_BASE_COLOR):
        raise RuntimeError("Could not connect the coat shader to BaseColor")


def fur_ok(master, fur):
    """The saved master: the coat shader on BaseColor with the export's CAT_LIFE.fur as its parameter defaults."""
    edit = u.MaterialEditingLibrary
    custom = edit.get_material_property_input_node(master, u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(custom, u.MaterialExpressionCustom) or custom.get_editor_property("description") != FUR_STEP \
            or custom.get_editor_property("code") != FUR_HLSL:
        return False
    return all(abs(edit.get_material_default_scalar_parameter_value(master, k) - v) < 1e-5 for k, v in fur_values(fur).items())


def rig_lie(rig, fur):
    """The web's lie of the coat (CAT_LIFE.fur.dir: x the cat's side, y up, z its front) in the rig's own axes, from its
    reference pose: the front is from the body bone to the nose bone, level, up is Unreal's +Z."""
    pose = u.AnimPoseExtensions.get_reference_pose(rig.get_editor_property("skeleton"))
    names = [str(n) for n in u.AnimPoseExtensions.get_bone_names(pose)]
    at = {}
    for key in ("nose", "body"):
        found = [n for n in names if re.search(rf"[-_]{key}$", n)]
        if len(found) != 1:
            raise RuntimeError(f"Expected one {key} bone in the cat rig, found {found}")
        at[key] = u.AnimPoseExtensions.get_bone_pose(pose, found[0], u.AnimPoseSpaces.WORLD).translation
    fx, fy = at["nose"].x - at["body"].x, at["nose"].y - at["body"].y
    size = math.hypot(fx, fy)
    if size < 1e-3:
        raise RuntimeError("The cat rig's nose sits above its body bone")
    front, up = (fx / size, fy / size, 0.0), (0.0, 0.0, 1.0)
    side = (front[1] * up[2] - front[2] * up[1], front[2] * up[0] - front[0] * up[2], front[0] * up[1] - front[1] * up[0])
    x, y, z = fur["dir"]  # web local frame → Unreal: x = front x up (left-handed axes, see coordinates.mjs)
    return [x * side[i] + y * up[i] + z * front[i] for i in range(3)]


def slot_index(material):
    found = re.findall(r"material[-_](\d+)", material.get_name())
    if not found:
        raise RuntimeError(f"{material.get_name()}: no exported material slot number")
    return int(found[-1]) - 1


def fur_slot_values(material, fur, lie):
    strands, gloss, tail = fur["slots"][slot_index(material)]
    return {"FurStrands": float(strands), "FurGloss": float(gloss), "FurTail": float(tail)}, lie


def apply_fur(material, fur, lie):
    edit = u.MaterialEditingLibrary
    values, _ = fur_slot_values(material, fur, lie)
    for k, v in values.items():
        edit.set_material_instance_scalar_parameter_value(material, k, v)
    edit.set_material_instance_vector_parameter_value(material, "FurDir", u.LinearColor(*lie, 0.0))


def fur_check(material, fur, lie):
    edit = u.MaterialEditingLibrary
    values, _ = fur_slot_values(material, fur, lie)
    got = {k: edit.get_material_instance_scalar_parameter_value(material, k) for k in values}
    d = edit.get_material_instance_vector_parameter_value(material, "FurDir")
    if any(abs(got[k] - v) > 1e-5 for k, v in values.items()) or any(abs(a - b) > 1e-4 for a, b in zip((d.r, d.g, d.b), lie)):
        raise RuntimeError(f"{material.get_name()}: coat fur parameters {got}, FurDir {d} differ from the export {values} {lie}")
    return [round(v, 5) for v in values.values()]


def one(asset_paths, cls, label, name=None):
    matches = [asset for asset in asset_paths if isinstance(asset, cls) and (name is None or asset.get_name().endswith(name))]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {label}, found {[asset.get_name() for asset in matches]}")
    return matches[0]


def coat_materials(rig, folder, overrides, coat=COAT, fur=None):
    # Interchange's untextured glTF master ignores COLOR_0; reuse the Lunden coat-colour
    # multiply, with skeletal usage on a generated copy for this rig only.
    path = folder + "/" + coat
    existing = ASSETS.does_asset_exist(path)
    master = ASSETS.load_asset(path) if existing else ASSETS.duplicate_asset(
        "/Game/Lunden/Materials/M_LundenGltfVertexColor", path)
    if not master:
        raise RuntimeError("Run build_materials.py before importing Kanel's coat")
    edit = u.MaterialEditingLibrary
    usage = u.MaterialUsage.MATUSAGE_SKELETAL_MESH
    if not existing:
        fur_step(master, fur)  # #2921
    elif not fur_ok(master, fur):
        raise RuntimeError(f"{path} has no current coat shader: re-import the zone with --force")
    if not existing or not edit.has_material_usage(master, usage):
        edit.set_base_material_usage(master, usage, True)
        edit.recompile_material(master)
        if not ASSETS.save_loaded_asset(master, only_if_is_dirty=False):
            raise RuntimeError("Could not save Kanel's generated coat master")
    lie = rig_lie(rig, fur)
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant) or not material.get_path_name().startswith(folder + "/"):
            raise RuntimeError("Kanel requires its own generated glTF material instances")
        if material.get_base_material() == master:
            continue
        inherited = overrides(material)
        edit.set_material_instance_parent(material, master)
        material.set_editor_property("base_property_overrides", inherited)
        edit.set_material_usage_override(material, usage, True, True)
        apply_fur(material, fur, lie)
        edit.update_material_instance(material)
        if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
            raise RuntimeError("Could not save a generated coat material for Kanel")


def model_assets(folder, spec):
    paths = ASSETS.list_assets(folder, recursive=True) if ASSETS.does_directory_exist(folder) else []
    assets = [asset for path in sorted(paths) if (asset := ASSETS.load_asset(path))]
    rig = one(assets, u.SkeletalMesh, "Kanel rig")
    clips = [one(assets, u.AnimSequence, f"Kanel clip {row['name']}", row["name"]) for row in spec["clips"]]
    for clip, row in zip(clips, spec["clips"], strict=True):
        if abs(clip.get_play_length() - row["seconds"]) > 0.1:
            raise RuntimeError(f"The native clip length differs from the source for {row['name']}")
    return rig, clips, assets


def import_assets(glb_path, folder, spec, overrides, coat=COAT):
    task = u.AssetImportTask()
    task.filename = glb_path
    task.destination_path = folder
    task.automated = True
    task.save = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    rig, _, _ = model_assets(folder, spec)
    coat_materials(rig, folder, overrides, coat, spec["fur"])


def fingerprint(folder, spec, coat=COAT):
    rig, clips, assets = model_assets(folder, spec)
    slots = [slot.get_editor_property("material_interface") for slot in rig.get_editor_property("materials")]
    material_paths, fur = [], []
    lie = rig_lie(rig, spec["fur"])
    for material in slots:
        if not isinstance(material, u.MaterialInstanceConstant):
            raise RuntimeError("Kanel requires generated glTF material instances")
        master = material.get_base_material()
        if not master or master.get_path_name() != f"{folder}/{coat}.{coat}":
            raise RuntimeError("Kanel's mesh has a slot without the generated coat master")
        if not fur_ok(master, spec["fur"]):
            raise RuntimeError(f"{coat} has no current coat shader (#2921)")
        material_paths.append(material.get_path_name())
        fur.append(fur_check(material, spec["fur"], lie))
    if not material_paths:
        raise RuntimeError("Kanel's skeletal mesh has no coat material slots")
    art = {"assets": [(asset.get_path_name(), asset.get_class().get_name()) for asset in assets],
           "clips": [(clip.get_name(), round(clip.get_play_length(), 4)) for clip in clips], "coat": material_paths,
           "fur": fur, "lie": [round(v, 4) for v in lie]}
    return hashlib.sha256(json.dumps(art, sort_keys=True).encode("utf-8")).hexdigest(), 0, len(assets)
