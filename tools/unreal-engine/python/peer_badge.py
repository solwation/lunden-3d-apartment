"""#2826: the dark backing of src/ghostbadge.js, attached to the rotating TextRender name."""
import hashlib
from pathlib import Path

import unreal as u
import player_parts as pp

MATERIAL = "/Game/Lunden/Network/M_LundenPeerBadge"
PX = 16.0 / 22  # the 22 px name is 16 cm in BP_LundenPeer
# Screen derivatives give the two side lengths in pixels even after non-uniform scaling.
# Use the shorter side for the corner radius so letters never cross the rounded edge.
OPACITY = """
float2 dx = ddx(UV), dy = ddy(UV);
float2 sizePx = rsqrt(max(dx*dx + dy*dy, 1.e-10));
float r = min(sizePx.x, sizePx.y) * 0.18;
float2 d = abs(UV - .5) * sizePx - (.5 * sizePx - r);
return .72 * saturate(r + .5 - length(max(d, 0)));
"""


def stamp():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def material():
    assets, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    if assets.does_asset_exist(MATERIAL):
        mat = assets.load_asset(MATERIAL)
        mel.delete_all_material_expressions(mat)
    else:
        folder, name = MATERIAL.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    colour = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, -150)
    colour.set_editor_property("constant", u.LinearColor(.00605, .00802, .01298, 1))  # sRGB 18,22,30
    uv = mel.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -640, 100)
    alpha = mel.create_material_expression(mat, u.MaterialExpressionCustom, -320, 100)
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "UV")
    alpha.set_editor_property("inputs", [pin])
    alpha.set_editor_property("code", OPACITY)
    alpha.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    if not (mel.connect_material_expressions(uv, "", alpha, "UV")
            and mel.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)
            and mel.connect_material_property(colour, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not wire " + MATERIAL)
    mel.recompile_material(mat)
    return mat


def background(plate):
    plate.set_editor_property("static_mesh", u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane"))
    plate.set_editor_property("relative_rotation", u.Rotator(pitch=90, yaw=0, roll=0))
    plate.set_editor_property("cast_shadow", False)
    plate.set_editor_property("generate_overlap_events", False)
    plate.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    plate.set_material(0, u.EditorAssetLibrary.load_asset(MATERIAL))


def layout(bp, local_value, string_eq):
    """Only invoked after the label or the badge changes, never during camera rotation."""
    g, _ = pp.function(bp, "FitBadge")
    width = 96 * PX
    for name in ("NameTag", "ScoreTag", "LifeTag"):
        row = g.get(name)
        g.run("TextRenderComponent:SetXScale", row, Value=1)
        size = g.pure("TextRenderComponent:GetTextLocalSize", row)
        natural = local_value(g, name + "Width", pp.REAL,
                              pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=size), "Y"))
        fit = g.op("Divide_DoubleDouble", A=230 * PX, B=g.op("FMax", A=natural, B=1))
        g.run("TextRenderComponent:SetXScale", row, Value=g.op("FMin", A=1, B=fit))
        width = g.op("FMax", A=width, B=natural)
    width = g.op("FMin", A=248 * PX, B=g.op("Add_DoubleDouble", A=width, B=24 * PX))
    no_life = string_eq(g, g.get("ShownLife"), "")
    no_score = string_eq(g, g.get("ShownScore"), "")
    # Old launchers send just the name. Keep the plate centred on that line for them.
    height = g.op("SelectFloat", bPickA=no_life, B=90 * PX,
                  A=g.op("SelectFloat", bPickA=no_score, A=34 * PX, B=58 * PX))
    centre = g.op("SelectFloat", bPickA=no_life, B=4 * PX + 8,
                  A=g.op("SelectFloat", bPickA=no_score, A=8, B=8 - 12 * PX))
    plate = g.get("BadgeBacking")
    g.run("SceneComponent:K2_SetRelativeLocation", plate, NewLocation=g.op("MakeVector", X=-.5, Z=centre),
          bSweep=False, bTeleport=True)
    # Engine plane is 100 cm square. Pitch maps its local X to vertical, Y to horizontal.
    scale = g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=height, B=.01),
                 Y=g.op("Multiply_DoubleDouble", A=width, B=.01), Z=1)
    g.run("SceneComponent:SetRelativeScale3D", plate, NewScale3D=scale)
