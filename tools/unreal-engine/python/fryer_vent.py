"""The air fryer's heat glow and burnt-food puffs, placed in the fixed housing's frame."""
from hashlib import sha256
from pathlib import Path

import unreal as u

import coffee_steam
import grill_effects
import player_parts as pp
import river_material
from build_pilot_doors import attach
from river_fish import expr, linear, primitive

FOLDER = "/Game/Lunden/Generated/Kitchen"
STAMP = "Lunden.FryerVentSpec"
COMPONENT = pp.BP.get_object_reference_type(u.StaticMeshComponent)


def variables():
    return {"FryerGlow": COMPONENT, "FryerGlowLevel": pp.REAL, "FryerSmoke": COMPONENT}


def build(bp, oven):
    g, p = pp.function(bp, "FryerVent", [("Delta", pp.REAL), ("Heating", pp.BOOL)])
    glow = g.get("FryerGlow")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=glow))
    heat = p["Heating"]
    g.set("FryerGlowLevel", g.op("FInterpTo_Constant", Current=g.get("FryerGlowLevel"),
                                 Target=g.op("SelectFloat", bPickA=heat, A=1.0, B=0.0),
                                 DeltaTime=p["Delta"], InterpSpeed=0.8))
    level = g.get("FryerGlowLevel")
    g.run("SceneComponent:SetVisibility", target=glow, bNewVisibility=g.op("Greater_DoubleDouble", A=level, B=0))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=glow, DataIndex=0,
          Value=g.op("Multiply_DoubleDouble", A=level, B=0.35))

    fish = oven.both(g, g.get("FishInFryer"), g.op("GreaterEqual_DoubleDouble", A=g.get("FishCook"), B=g.get("FishBurnAt")))
    fries = oven.both(g, g.op("Greater_IntInt", A=g.get("FriesCount"), B=0),
                     g.op("GreaterEqual_DoubleDouble", A=g.get("FriesCook"), B=g.get("FriesBurnAt")))
    g.set("FryerSmoky", oven.both(g, heat, oven.either(g, fish, fries)))  # #2341: what the smoke alarm hears (oven_hood.py)
    g.run("SceneComponent:SetVisibility", target=g.get("FryerSmoke"), bNewVisibility=g.get("FryerSmoky"))


def glow_material(key, gain):
    assets, edit = u.EditorAssetLibrary, u.MaterialEditingLibrary
    path = FOLDER + "/M_LundenFryerGlow"
    mat = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if mat and assets.get_metadata_tag(mat, STAMP) == key:
        return mat
    if mat:
        edit.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenFryerGlow", FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    c = linear(0xff7a2a)
    colour = expr(mat, u.MaterialExpressionConstant3Vector, -400, 0, constant=u.LinearColor(c.r * gain, c.g * gain, c.b * gain, 1))
    opacity = primitive(mat, "Opacity", 0, -400, 160)
    emit = expr(mat, u.MaterialExpressionMultiply, -120, 0)
    if not (edit.connect_material_expressions(colour, "", emit, "A")
            and edit.connect_material_expressions(opacity, "", emit, "B")
            and edit.connect_material_property(emit, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not wire the air fryer glow")
    edit.recompile_material(mat)
    assets.set_metadata_tag(mat, STAMP, key)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return mat


def smoke_mesh(key):
    # src/fishfingers.js fry and src/fries.js update share these four camera-facing puffs.
    pins = {name: ("const", value) for name, value in {
        "K": 1, "Count": 4, "Period": 2, "Size0": 4, "Size1": 12, "Opacity": 0.55, "Centre": 1,
    }.items()}
    core = grill_effects.SMOKE_CORE
    centre = core + "return float3(sin((p + ph) * 8) * 1.2, cos((p + ph) * 6) * 1.0, 1.0 + p * 30);"
    mat = grill_effects._material(FOLDER + "/M_LundenFryerSmoke", key, "Lunden air fryer vent smoke",
                                  centre, core, pins, True, 0x8e9093, grill_effects.SMOKE_GLOW,
                                  alpha_code=grill_effects.SMOKE_OPACITY)
    bounds = (42.0,) * 3
    return coffee_steam._mesh(FOLDER + "/SM_LundenFryerSmoke", key, grill_effects._quads(4), mat, (bounds, bounds))


def place(actors, oven, spec):
    panel = u.Vector(*spec["panel"]["centre"])
    v = [home - out for home, out in zip(spec["home"], spec["out"])]
    distance = (v[0] ** 2 + v[1] ** 2) ** 0.5
    rear = u.Vector(v[0] / distance, v[1] / distance, 0)
    up = u.Vector(0, 0, 1)
    across = u.Vector(-rear.y, rear.x, 0)
    # The exported panel is 7 cm in from the front. The 38 cm housing has its glow plane 0.3 cm beyond
    # the rear, 9.58 cm below the panel, and its smoke origin 3 cm inside the rear and 1.92 cm above the panel.
    # Dimensions and offsets are from AIRFRYER and the vent constructor in src/airfryer.js.
    gain = river_material.display_gain()
    key = sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + str(gain).encode()).hexdigest()
    glow = coffee_steam.place(actors, u.load_asset("/Engine/BasicShapes/Plane"), "Air fryer vent glow",
                              panel + rear * 31.3 - up * 9.58, oven, attach)
    glow.set_material(0, glow_material(key, gain))
    glow.get_owner().set_actor_rotation(u.MathLibrary.make_rotation_from_axes(across, up, rear), False)
    glow.get_owner().set_actor_scale3d(u.Vector(0.186, 0.09, 1))
    smoke = coffee_steam.place(actors, smoke_mesh(key), "Air fryer vent smoke",
                               panel + rear * 28.0 + up * 1.92, oven, attach)
    return {"FryerGlow": glow, "FryerSmoke": smoke}
