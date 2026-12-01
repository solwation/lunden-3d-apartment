"""Generate the opaque site glazing with the source outdoor environment (#2455)."""
from pathlib import Path
from string import Template

import unreal as u

import river_material

GRAPH = "site-glass"
PATH = "/Game/Lunden/Generated/ImportMaterials/M_LundenSiteGlass"
SOURCE = Path(__file__).resolve().parents[1] / "facade/site_glass.hlsl"
INPUTS = ("Night", "Normal", "Eye", "BaseColour")
eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary


def set_source(materials, measurements):
    if PATH not in materials:
        return
    data = measurements["site"].get("facadeLighting", {}).get("siteGlass")
    if not data:
        raise RuntimeError("Re-export kvarteret with the source facade glass reflection")
    materials[PATH]["siteGlass"] = data


def shader(spec):
    data = spec["siteGlass"]
    colours = {}
    for key in ("sky", "horizon", "ground", "groundDark", "silhouette"):
        packed = int(data[key].removeprefix("#"), 16)
        colours[key] = river_material.vec([(packed >> shift & 255) / 255 for shift in (16, 8, 0)])
    return Template(SOURCE.read_text(encoding="utf-8")).substitute(
        **colours, roughness=river_material.number(data["roughness"]),
        coatRoughness=river_material.number(data["clearcoatRoughness"]),
        metalness=river_material.number(data["metalness"]), day=river_material.number(data["reflectionDay"]),
        night=river_material.number(data["reflectionNight"]), gain=river_material.number(river_material.display_gain())
    )


def build(material, spec, to_linear):
    data = spec["siteGlass"]
    weather = eal.load_asset(river_material.WEATHER)
    if not weather:
        raise RuntimeError("The site glass needs MPC_LundenWeather")

    def expression(cls, x, y, **settings):
        node = mel.create_material_expression(material, cls, x, y)
        for key, value in settings.items():
            node.set_editor_property(key, value)
        return node

    def wire(source, target, name, pin=""):
        if not mel.connect_material_expressions(source, pin, target, name):
            raise RuntimeError(f"Site glass could not connect {name}")

    def output(source, prop):
        if not mel.connect_material_property(source, "", prop):
            raise RuntimeError(f"Site glass could not connect {prop}")

    tint = to_linear(f"#{data['glassColor']:06x}")
    source_tint = expression(u.MaterialExpressionConstant3Vector, -800, -650, constant=tint)
    vertex = expression(u.MaterialExpressionVertexColor, -800, -450)
    base = expression(u.MaterialExpressionMultiply, -500, -480)
    wire(source_tint, base, "A")
    wire(vertex, base, "B")
    output(base, u.MaterialProperty.MP_BASE_COLOR)
    output(expression(u.MaterialExpressionConstant, -500, -320, r=data["roughness"]), u.MaterialProperty.MP_ROUGHNESS)
    output(expression(u.MaterialExpressionConstant, -500, -200, r=data["metalness"]), u.MaterialProperty.MP_METALLIC)

    custom = expression(u.MaterialExpressionCustom, -100, 160, code=shader(spec),
                        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
                        description="Site glass outdoor environment")
    pins = []
    for name in INPUTS:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    wire(expression(u.MaterialExpressionCollectionParameter, -650, 50, collection=weather, parameter_name="Night"),
         custom, "Night")
    wire(expression(u.MaterialExpressionPixelNormalWS, -650, 160), custom, "Normal")
    wire(expression(u.MaterialExpressionCameraVectorWS, -650, 270), custom, "Eye")
    wire(base, custom, "BaseColour")
    output(custom, u.MaterialProperty.MP_EMISSIVE_COLOR)


def check(material, spec, uses_vertex_color):
    if not isinstance(material, u.Material) or not eal.get_metadata_tag(material, "Lunden.Raster"):
        return False
    if not uses_vertex_color(material, u.MaterialProperty.MP_BASE_COLOR):
        return False
    custom = mel.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return (isinstance(custom, u.MaterialExpressionCustom) and custom.get_editor_property("code") == shader(spec)
            and tuple(map(str, mel.get_material_expression_input_names(custom))) == INPUTS
            and len(mel.get_inputs_for_material_expression(material, custom)) == len(INPUTS))


def check_meshes(meshes):
    glass = [mesh for mesh in meshes if mesh.get_name().startswith("mesh_siteneighborglass_")]
    if len(glass) != 1:
        raise RuntimeError(f"Expected one imported site glass mesh, found {len(glass)}")
    mesh = glass[0]
    slots = [slot.material_interface for slot in mesh.static_materials]
    if (len(slots) != 1 or not slots[0] or slots[0].get_path_name().split(".")[0] != PATH
            or mesh.get_editor_property("nanite_settings").enabled):
        raise RuntimeError(f"Site glass requires its original vertex tint, reflective material and raster path: {mesh.get_name()}")
    u.log(f"LUNDEN_SITE_GLASS_OK {mesh.get_name()}")
