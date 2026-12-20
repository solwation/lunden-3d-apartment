"""#3192: the indoor cat fades out over the last CAT_LEAVE.fade s of its walk off (src/cat.js setOpacity).

The coat masters (import_courtyard_cat.py, one generated copy per cat zone) are opaque. Rather than re-import every cat zone
with a masked master, the fade swaps each of the figure's slots, for the fade only, to a dynamic instance of M_LundenCatFade:
a masked copy of the glTF vertex-colour master (M_LundenGltfVertexColor, the coat masters' own source) whose opacity mask
is a per-pixel dither of the parameter CatFade (1 opaque, 0 gone). The instance copies the slot's own parameters (colour,
Miele's tabby maps), so the coat keeps its colours; the coat shader's strands and sheen (#2921) are left out while it fades
(*trade-off*: about a second, on a cat walking away). HideCat puts the slots' own materials back (FadeKept), so the next cat draws its own coat.
"""
import unreal as u

ASSETS = u.EditorAssetLibrary
SOURCE = "/Game/Lunden/Materials/M_LundenGltfVertexColor"
FADE = "/Game/Lunden/Cats/M_LundenCatFade"
PARAM = "CatFade"
# interleaved gradient noise per pixel: a pixel shows while CatFade is above its threshold (clip value 0.5)
DITHER_HLSL = r"""
#if PIXELSHADER
float2 p = Parameters.SvPosition.xy;
float n = frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
return Fade - n + 0.5;
#else
return Fade;
#endif
"""
TAG, VERSION = "Lunden.CatFade", "2"


def build():
    """M_LundenCatFade (versioned): rebuilt when missing or of another VERSION; returns the material."""
    existing = ASSETS.load_asset(FADE) if ASSETS.does_asset_exist(FADE) else None
    if existing and ASSETS.get_metadata_tag(existing, TAG) == VERSION:
        return existing
    if existing and not ASSETS.delete_asset(FADE):
        raise RuntimeError(f"Could not replace {FADE} (git lfs lock it and make it writable)")
    source = ASSETS.load_asset(SOURCE)
    if not isinstance(source, u.Material):
        raise RuntimeError(f"{SOURCE} is missing: run build_materials.py")
    folder, name = FADE.rsplit("/", 1)
    m = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if not m:
        raise RuntimeError("Could not create " + FADE)
    edit = u.MaterialEditingLibrary
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    fade = edit.create_material_expression(m, u.MaterialExpressionScalarParameter, -700, 700)
    fade.set_editor_property("parameter_name", PARAM)
    fade.set_editor_property("default_value", 1.0)
    dither = edit.create_material_expression(m, u.MaterialExpressionCustom, -400, 700)
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "Fade")
    dither.set_editor_property("inputs", [pin])
    dither.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    dither.set_editor_property("description", "Cat fade dither (#3192)")
    dither.set_editor_property("code", DITHER_HLSL)
    if not edit.connect_material_expressions(fade, "", dither, "Fade"):
        raise RuntimeError("Could not wire CatFade into the dither")
    m.set_editor_property("opacity_mask_clip_value", 0.5)
    if not edit.connect_material_property(dither, "", u.MaterialProperty.MP_OPACITY_MASK):
        raise RuntimeError("Could not connect the dither to the opacity mask")
    edit.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
    edit.recompile_material(m)
    ASSETS.set_metadata_tag(m, TAG, VERSION)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + FADE)
    return m


def functions(bp, me, figure_actor, op):
    """FadeTo(Value) on the indoor cat's controller: the first value below 1 gives the shown figure's slots their fading
    instances (FadeOn), each value sets CatFade on them; ClearFade drops them (HideCat)."""
    import player_parts as pp
    g, p = pp.function(bp, "FadeTo", [("Value", pp.REAL)])
    g.set("FadeNow", p["Value"])
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    comp = g.item(g.get("Figures"), g.get("Figure"))
    on = g.branch(op(g, "Not_PreBool", A=g.get("FadeOn")))
    g.branch(op(g, "Less_DoubleDouble", A=p["Value"], B=1.0))
    g.set("FadeOn", True)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("FadeKept"))
    g.set("Fades", op(g, "Add_IntInt", A=g.get("Fades"), B=1))
    count = g.pure("PrimitiveComponent:GetNumMaterials", target=g.item(g.get("Figures"), g.get("Figure")))
    slot, done = g.count(0, op(g, "Subtract_IntInt", A=count, B=1))
    comp2 = g.item(g.get("Figures"), g.get("Figure"))
    original = g.pure("PrimitiveComponent:GetMaterial", target=comp2, ElementIndex=slot)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FadeKept"), NewItem=original)  # (ClearFade puts them back)
    made = g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=comp2, ElementIndex=slot, SourceMaterial=g.get("FadeMaterial"))
    g.run("MaterialInstanceDynamic:K2_CopyMaterialInstanceParameters", target=pp.out(made, "ReturnValue"), Source=original,
          bQuickParametersOnly=False)
    d = g.fork(done, 700)
    d.run("MeshComponent:SetScalarParameterValueOnMaterials", target=d.item(d.get("Figures"), d.get("Figure")),
          ParameterName=PARAM, ParameterValue=d.get("FadeNow"))
    s = g.fork(on, 1000)
    s.run("MeshComponent:SetScalarParameterValueOnMaterials", target=comp, ParameterName=PARAM, ParameterValue=p["Value"])

    g, _ = pp.function(bp, "ClearFade")
    g.set("FadeNow", 1.0)
    g.branch(g.get("FadeOn"))
    g.set("FadeOn", False)
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    kept, slot, done = g.loop(g.get("FadeKept"))
    g.run("PrimitiveComponent:SetMaterial", target=g.item(g.get("Figures"), g.get("Figure")), ElementIndex=slot, Material=kept)
    d = g.fork(done, 500)
    d.run("KismetArrayLibrary:Array_Clear", TargetArray=d.get("FadeKept"))
