"""#2706: diving in Höje å on the local swim reach (river_swim.py's BP_LundenRiverSwim), from the web's dive code.

tools/unreal-engine/dive-contract.json (dive-contract.mjs) carries the web's numbers (src/swim.js, SWIM.dive, SWIM.air,
src/diveair.js, src/divelook.js, index.html #air):
  * the dive: crouch held while swimming (the ordinary Crouch input: Left Ctrl, the pad's right face button) takes the eye down
    at SWIM.dive.rate to SWIM.dive.eyeOverBed over the bed (diveMax, the bed traced under the swimmer); released it rises again
    (diveStep); climbing out always surfaces. Under the surface = the eye SWIM.dive.under under its floating height (isDiving);
  * the air (airRate / airStep / airWarning / upstreamPart): 60 s still under, x1.6 stroking, up to x2.4 straight against the
    current; anywhere else it comes back at 15 s/s. The meter (WBP_LundenAirMeter, #air) shows under the surface and until the
    air is full again; it turns red in the warning (the last SWIM.air.warn seconds at the current rate). Out of air the swimmer
    is helped up the nearest bank with full air (the web's drowning is a death through Fall, which Unreal does not have yet);
  * the view under the surface (divelook.js): one post-process blendable (M_LundenDiveLook) on an unbound volume, weighted in
    when the camera is under the water line: the scene's own fog colour x SWIM.dive.look.tint pulled in to near … far m, the
    mask's teal wash with its darker rim, and the warning's black edges closing in. It runs in the HDR scene before
    tonemapping, in the fog's own light (#2952: the scene's exposure and tonemapper stay in charge, not a layer on top).
#3035 (src/diveair.js, swim.js kickStart / kickStep / kickDepth, audio.js; dive_audio.py bakes the sounds):
  * the stroke with the jump button (Space, the pad's A): one push the way the eye looks, SWIM.kick.speed fading over .time,
    the next after .pause; under the surface with the look's vertical part (kickDepth), at the surface level; its swish;
  * the sounds: bubbles going under and every SWIM.air.look.bubbles s under the water, heartbeats in the warning, a gasp
    surfacing with little air left, everything muffled under the water (SM_LundenUnderwater's low-pass on SC_LundenMaster);
  * the warning's camera shake (the roll and the eye's up-and-down; the 1.2 cm sideways offset is not carried);
  * out of air: sfx.drown and the player's own death (BP_LundenPlayer.Die: the blackout, then a wake point), the web's
    drowning through Fall, and on waking the web's notice.
"""

import json
import math
from pathlib import Path

import unreal as u

import dive_audio
import player_parts as pp
import say_hud
from build_drawings import save

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/dive-contract.json"
FOLDER = "/Game/Lunden/Generated/SiteWorld"
MATERIAL = FOLDER + "/M_LundenDiveLook"
GAUGE = FOLDER + "/WBP_LundenAirMeter"
LOOK_TAG = "river-dive:look"
UMG = "/Script/UMG."
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
FUNCTIONS = ("DiveStep", "UpdateAir", "UpdateLook", "ShowGauge", "Drown", "StartDive", "Say", "KickStep", "AirSounds", "Shake", "Wake")
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"  # #3035: Die() and Revives (player_parts.py)
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())
MIX = pp.BP.get_object_reference_type(u.SoundMix.static_class())
VOLUME = pp.BP.get_object_reference_type(u.PostProcessVolume.static_class())
WIDGET = pp.BP.get_object_reference_type(u.UserWidget.static_class())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def hex_linear(text):
    return [srgb(int(text[i:i + 2], 16)) for i in (1, 3, 5)]


def variables(gauge_class):
    meter = pp.BP.get_object_reference_type(gauge_class)
    return {"Depth": pp.REAL, "DiveWant": pp.BOOL, "Diving": pp.BOOL, "MaxDepth": pp.REAL, "BedDepth": pp.REAL, "Moving": pp.BOOL,
            "Up": pp.REAL, "LastAcross": pp.REAL, "Air": pp.REAL, "AirRate": pp.REAL, "Warn": pp.REAL, "Drowned": pp.INT,
            "EyeUnder": pp.BOOL, "LookWeight": pp.REAL, "Look": VOLUME, "LookMaterial": MID, "Gauge": meter, "GaugeShown": pp.BOOL,
            "AirUsed": pp.REAL, "UnderSeconds": pp.REAL,
            # #3035: the stroke, the sounds, the shake, the drowning's wake
            "KickDir": pp.VEC, "KickT": pp.REAL, "KickLeft": pp.REAL, "KickOn": pp.BOOL, "KickV": pp.VEC, "Kicks": pp.INT,
            "WasUnder": pp.BOOL, "Muffled": pp.BOOL, "Bub": pp.REAL, "Beat": pp.REAL, "Bubbles": pp.INT, "Beats": pp.INT, "Gasps": pp.INT,
            "ShakeT": pp.REAL, "ShakeZ": pp.REAL, "ShakeRoll": pp.REAL, "Rolled": pp.BOOL, "Waking": pp.BOOL, "WakeFrom": pp.INT, "Woke": pp.INT,
            "BubbleBurst": SOUND, "BubbleSounds": pp.array(SOUND), "HeartSounds": pp.array(SOUND), "GaspSound": SOUND, "DrownSound": SOUND,
            "StrokeSound": SOUND, "StrokeUnderSound": SOUND, "UnderMix": MIX}


EDITABLE = ("Depth", "Diving", "MaxDepth", "BedDepth", "Moving", "Up", "Air", "AirRate", "Warn", "Drowned", "EyeUnder", "LookWeight",
            "Look", "GaugeShown", "AirUsed", "UnderSeconds", "KickV", "KickOn", "KickLeft", "Kicks", "Muffled", "Bubbles", "Beats",
            "Gasps", "ShakeZ", "ShakeRoll", "Waking", "Woke", "BubbleBurst", "BubbleSounds", "HeartSounds", "GaspSound",
            "DrownSound", "StrokeSound", "StrokeUnderSound", "UnderMix")


def sounds(C):
    """#3035: the baked sounds and the muffling mix, as the station's defaults (dive_audio.py)."""
    baked = dive_audio.build(PROJECT, C["air"]["look"]["muffle"], C["kick"])
    return {"BubbleBurst": baked["Bubbles6"], "BubbleSounds": [baked[f"Bubbles{n}"] for n in (2, 3, 4, 5)],
            "HeartSounds": [baked[f"Heart{round(k * 100):03d}"] for k in dive_audio.HEART_K], "GaspSound": baked["Gasp"],
            "DrownSound": baked["Drown"], "StrokeSound": baked["Stroke"], "StrokeUnderSound": baked["StrokeUnder"], "UnderMix": baked["Mix"]}


def side(g):
    """A Sequence: the returned chain runs first (then_0), `g` goes on after it (then_1)."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


# assets ---------------------------------------------------------------------------------------------------------------------

LOOK_CODE = r"""
// divelook.js: linear fog from Near to Far (cm) towards the fog colour, then the mask's wash and rim (index.html: radial-gradient
// ellipse at center, rgba(20,92,108,.36) 40%, rgba(3,24,32,.74) 100%), then diveair.js's warning edge (clear / dark by Warn).
float f = saturate((Depth - Near) / (Far - Near));
float3 c = lerp(Scene.rgb, Fog.rgb, f);
float r = length((UV - 0.5) * 2.0) / 1.41421356;
float t = saturate((r - 0.4) / 0.6);
// the wash's colours are display values: brought into the scene's light by the fog colour's own brightness against the web's
float k = dot(Fog.rgb, float3(0.2126, 0.7152, 0.0722)) / max(WebFog, 1e-4);
float3 wash = lerp(WashIn, WashOut, t) * k;
c = lerp(c, wash, lerp(0.36, 0.74, t));
float clear = lerp(ClearA, ClearB, Warn) / 100.0;
float edge = clear + (34.0 - 14.0 * Warn) / 100.0;
float dark = lerp(DarkA, DarkB, Warn) * saturate((r - clear) / max(edge - clear, 1e-3)) * step(1e-4, Warn);
return c * (1.0 - dark);
"""


def look_material(C):
    L, A = C["look"], C["air"]["look"]
    if ASSETS.does_asset_exist(MATERIAL):
        mat = ASSETS.load_asset(MATERIAL)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    for key, value in {"material_domain": u.MaterialDomain.MD_POST_PROCESS,
                       "blendable_location": u.BlendableLocation.BL_SCENE_COLOR_AFTER_DOF, "is_blendable": True}.items():
        mat.set_editor_property(key, value)
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, 0, 0)
    web_fog = [x * y for x, y in zip((.72, .80, .88), L["tint"])]  # (a clear day's horizon x the tint: the web's usual fog)
    constants = {"Near": L["near"] * 100, "Far": L["far"] * 100, "WebFog": .2126 * web_fog[0] + .7152 * web_fog[1] + .0722 * web_fog[2],
                 "ClearA": A["clear"][0], "ClearB": A["clear"][1], "DarkA": A["dark"][0], "DarkB": A["dark"][1]}
    vectors = {"WashIn": [srgb(v) for v in (20, 92, 108)], "WashOut": [srgb(v) for v in (3, 24, 32)]}
    names = ["Scene", "Depth", "UV", "Fog", "Warn", *constants, *vectors]
    pins = []
    for name in names:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    custom.set_editor_property("code", LOOK_CODE)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "Under the river's surface (#2706)")
    for index, name in enumerate(names):
        y = index * 120
        if name in ("Scene", "Depth"):
            node = MEL.create_material_expression(mat, u.MaterialExpressionSceneTexture, -500, y)
            node.set_editor_property("scene_texture_id", u.SceneTextureId.PPI_POST_PROCESS_INPUT0 if name == "Scene" else u.SceneTextureId.PPI_SCENE_DEPTH)
            node.set_editor_property("filtered", False)
            pin = "Color"
        elif name == "UV":
            node = MEL.create_material_expression(mat, u.MaterialExpressionScreenPosition, -500, y)
            pin = "ViewportUV"
        elif name == "Fog":
            node = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -500, y)
            node.set_editor_property("parameter_name", "FogColor")
            node.set_editor_property("default_value", u.LinearColor(*[srgb(v * 255) for v in web_fog], 1))
            pin = ""
        elif name == "Warn":
            node = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -500, y)
            node.set_editor_property("parameter_name", "Warn")
            pin = ""
        elif name in constants:
            node = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -500, y)
            node.set_editor_property("r", float(constants[name]))
            pin = ""
        else:
            node = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -500, y)
            node.set_editor_property("constant", u.LinearColor(*vectors[name], 1))
            pin = ""
        if not MEL.connect_material_expressions(node, pin, custom, name):
            raise RuntimeError("Could not connect the dive look's " + name)
    if not MEL.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the dive look")
    errors = list(MEL.recompile_material(mat))
    if errors:
        raise RuntimeError("DIVE_LOOK_COMPILE_FAILED: " + "; ".join(str(e) for e in errors))
    if not ASSETS.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return mat


def gauge_widget(C):
    """index.html #air: top centre under the HUD badge, a 120 x 8 px bar on a dark rounded panel; red while warning."""
    meter = C["air"]["meter"]
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if ASSETS.does_asset_exist(GAUGE):
        bp = ASSETS.load_asset(GAUGE)
    else:
        bp = TOOLS.create_asset(GAUGE.rsplit("/", 1)[1], FOLDER, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if not lookup(bp, "Meter"):
        # (InvalidationBoxes are the graph's variables, as in the gym's and Sonos's panels; their content is reached with GetContent)
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.InvalidationBox, "Frame", "Root")
        frame.set_editor_property("can_cache", False)
        add(bp, u.Border, "Panel", "Frame")
        add(bp, u.HorizontalBox, "Row", "Panel")
        add(bp, u.TextBlock, "Label", "Row")
        meter_box = add(bp, u.InvalidationBox, "Meter", "Row")
        meter_box.set_editor_property("can_cache", False)
        add(bp, u.SizeBox, "BarSize", "Meter")
        add(bp, u.ProgressBar, "Bar", "BarSize")
    frame = lookup(bp, "Frame")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 0), maximum=u.Vector2D(.5, 0)))
    slot.set_alignment(u.Vector2D(.5, 0))
    slot.set_position(u.Vector2D(0, 96))  # (top: the HUD badge's bottom + 40 px)
    slot.set_auto_size(True)
    panel = lookup(bp, "Panel")
    panel.set_padding(u.Margin(10, 4, 10, 4))
    panel.set_brush_color(u.LinearColor(srgb(20), srgb(35), srgb(45), .6))
    label = lookup(bp, "Label")
    label.set_text("Luft")
    font = label.get_editor_property("font")
    font.set_editor_property("size", 11)
    label.set_editor_property("font", font)
    label.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    label_slot = label.get_editor_property("slot")
    label_slot.set_padding(u.Margin(0, 0, 6, 0))
    label_slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
    size = lookup(bp, "BarSize")
    size.set_width_override(float(meter["width"]))
    size.set_height_override(float(meter["height"]))
    lookup(bp, "Meter").get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
    bar = lookup(bp, "Bar")
    bar.set_fill_color_and_opacity(u.LinearColor(*hex_linear(meter["fill"][0]), 1))
    bar.set_editor_property("percent", 1.0)
    style = bar.get_editor_property("widget_style")
    back = style.get_editor_property("background_image")
    back.set_editor_property("tint_color", u.SlateColor(specified_color=u.LinearColor(1, 1, 1, .3)))
    style.set_editor_property("background_image", back)
    bar.set_editor_property("widget_style", style)
    pp.compiled(bp)
    # Show(Percent, Low): the bar and the warning's red (index.html #air.low: blinking panel at .35 s, #e5484d bar)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "Show") if "Show" in map(str, pp.BP.list_graph_names(bp)) else None
    inputs_ = (("Percent", pp.REAL), ("Low", pp.BOOL), ("Blink", pp.BOOL))
    if editor:
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {name: pp.out(entry, name) for name, _ in inputs_}
    else:
        g, p = pp.function(bp, "Show", inputs_)
    sized = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Meter")), ["CastToSizeBox"], u.SizeBox.static_class())
    bar_ref = g.cast(g.pure(UMG + "ContentWidget:GetContent", sized), ["CastToProgressBar"], u.ProgressBar.static_class())
    panel_ref = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Frame")), ["CastToBorder"], u.Border.static_class())
    g.run(UMG + "ProgressBar:SetPercent", bar_ref, InPercent=p["Percent"])
    low = hex_linear(meter["low"]["fill"])
    fill = hex_linear(meter["fill"][0])
    color = g.op("SelectColor", A=f"(R={low[0]},G={low[1]},B={low[2]},A=1)", B=f"(R={fill[0]},G={fill[1]},B={fill[2]},A=1)", bPickA=p["Low"])
    g.run(UMG + "ProgressBar:SetFillColorAndOpacity", bar_ref, InColor=color)
    calm = f"(R={srgb(20)},G={srgb(35)},B={srgb(45)},A=0.6)"
    red = f"(R={srgb(120)},G={srgb(10)},B={srgb(10)},A=0.8)"
    lit = g.op("BooleanAND", A=p["Low"], B=p["Blink"])
    g.run(UMG + "Border:SetBrushColor", panel_ref, InBrushColor=g.op("SelectColor", A=red, B=calm, bPickA=lit))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def place_look(spawner, mat):
    volume = spawner.spawn_actor_from_class(u.PostProcessVolume, u.Vector())
    volume.set_actor_label("Höje å under the surface")
    volume.tags = [u.Name(LOOK_TAG)]
    volume.set_editor_property("unbound", True)
    volume.set_editor_property("enabled", True)
    volume.set_editor_property("blend_weight", 0.0)
    volume.set_editor_property("priority", 20.0)
    return volume


# graphs (in BP_LundenRiverSwim) ---------------------------------------------------------------------------------------------

def install(bp, me, C, data, gauge_class):
    D, A = C["dive"], C["air"]
    eye, under = C["swim"]["eye"] * 100, D["under"] * 100

    # StartDive: the meter and the look's material, once at BeginPlay
    g, _ = pp.function(bp, "StartDive")
    g.set("Air", A["seconds"])
    g.set("AirRate", 1.0)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(GAUGE))
    pp.feed(widget, "OwningPlayer", pc)
    g.step(widget)
    g.set("Gauge", pp.out(widget, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("Gauge"), ZOrder=8)
    g.run(UMG + "Widget:SetVisibility", g.get("Gauge"), InVisibility="Collapsed")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Look")))
    mid = g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=MATERIAL + "." + MATERIAL.rsplit("/", 1)[1])
    g.set("LookMaterial", mid)
    g.run("PostProcessVolume:AddOrUpdateBlendable", g.get("Look"), InBlendableObject=g.get("LookMaterial"), InWeight=1.0)

    # DiveStep(Water, Bed, Delta): diveStep / diveMax / isDiving in cm (the bed traced under the swimmer)
    g, p = pp.function(bp, "DiveStep", [("Water", pp.REAL), ("Bed", pp.REAL), ("Delta", pp.REAL)])
    water_depth = g.op("Subtract_DoubleDouble", A=p["Water"], B=p["Bed"])
    g.set("BedDepth", water_depth)
    deepest = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=eye, B=water_depth), B=D["eyeOverBed"] * 100))
    g.set("MaxDepth", deepest)
    # kickDepth (#3035): under the surface the stroke's vertical push (cm/s, + up) moves the eye; against the crouch rule it
    # takes that rule's place, fully while at least SWIM.kick.hold x the dive's rate
    rate = D["rate"] * 100
    vy = g.op("SelectFloat", A=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=g.get("KickV")), B=0.0, bPickA=g.get("Diving"))
    against = g.op("BooleanOR",
                   A=g.op("BooleanAND", A=g.get("DiveWant"), B=g.op("Greater_DoubleDouble", A=vy, B=0.0)),
                   B=g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("DiveWant")), B=g.op("Less_DoubleDouble", A=vy, B=0.0)))
    w = g.op("SelectFloat", A=g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=g.op("Abs", A=vy), B=rate * C["kick"]["hold"])), B=0.0, bPickA=against)
    rule = g.op("SelectFloat", A=rate, B=-rate, bPickA=g.get("DiveWant"))
    speed = g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=rule, B=g.op("Subtract_DoubleDouble", A=1.0, B=w)), B=vy)
    wanted = g.op("Add_DoubleDouble", A=g.get("Depth"), B=g.op("Multiply_DoubleDouble", A=speed, B=p["Delta"]))
    g.set("Depth", g.op("FMax", A=0.0, B=g.op("FMin", A=deepest, B=wanted)))
    g.set("Diving", g.op("Greater_DoubleDouble", A=g.get("Depth"), B=eye + under))

    say_hud.build(bp)

    # Drown: full air again and the eye up (diveair.js reset); sfx.drown and the player's death (#3035: main.js onDrown, a
    # death through Fall: BP_LundenPlayer.Die's blackout and wake point). Without that pawn: helped up the nearest bank.
    g, _ = pp.function(bp, "Drown")
    g.set("Air", A["seconds"])
    g.set("Warn", 0.0)
    g.set("Depth", 0.0)
    g.set("Diving", False)
    g.set("KickOn", False)
    g.set("KickV", "0,0,0")
    g.set("Drowned", g.op("Add_IntInt", A=g.get("Drowned"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("DrownSound"))
    player = u.load_class(None, pp.class_path(PLAYER))
    cast = g.named("Utilities|Casting|CastToActor")
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), player):
        raise RuntimeError("Could not cast to BP_LundenPlayer")
    g.step(cast)
    pp.link(g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0), pp.inp(cast, "Object"))
    typed = pp.cast_out(cast)
    g.set("WakeFrom", g.get("Revives", pp.class_path(PLAYER), typed))
    g.set("Waking", True)
    g.run(pp.class_path(PLAYER) + ":Die", target=typed)
    g.set("DeathPlain", True, pp.class_path(PLAYER), typed)  # #3476: in the water the ordinary cover
    bank = g.fork(pp.out(cast, "CastFailed"), g.y + 400)
    # #3335: the swimmer's piece's exits (river_swim.py FRAME); the bank it is nearer, unless only the other has a dry exit
    towards = bank.op("BooleanAND", A=bank.op("Greater_DoubleDouble", A=bank.get("LastAcross"), B=0.0),
                      B=bank.op("Greater_DoubleDouble", A=bank.get("BankPos"), B=0.0))
    left = bank.op("BooleanOR", A=towards, B=bank.op("LessEqual_DoubleDouble", A=bank.get("BankNeg"), B=0.0))
    bank.set("ExitAcross", bank.op("SelectFloat", A=bank.get("BankPos"), B=bank.op("Multiply_DoubleDouble", A=bank.get("BankNeg"), B=-1.0),
                                   bPickA=left))
    bank.set("Phase", 2)

    # Wake: once the death's wake point is reached (Revives counts on), the web's notice (onWake's badge)
    g, _ = pp.function(bp, "Wake")
    g.branch(g.get("Waking"))
    cast = g.named("Utilities|Casting|CastToActor")
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), player):
        raise RuntimeError("Could not cast to BP_LundenPlayer")
    g.step(cast)
    pp.link(g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0), pp.inp(cast, "Object"))
    typed = pp.cast_out(cast)
    g.branch(g.op("Greater_IntInt", A=g.get("Revives", pp.class_path(PLAYER), typed), B=g.get("WakeFrom")))
    g.set("Waking", False)
    g.set("Woke", g.op("Add_IntInt", A=g.get("Woke"), B=1))
    g.run(me + "Say", Text="Luften tog slut – du lever igen")

    # KickStep(Delta): kickStart on Space or the pad's A while swimming (not while climbing out), then kickStep: the push's
    # average velocity over the frame in KickV (cm/s), the way the eye looks under the surface, level at it
    K = C["kick"]
    g, p = pp.function(bp, "KickStep", [("Delta", pp.REAL)])
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    pressed = g.op("BooleanOR", A=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="SpaceBar"),
                   B=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Bottom"))
    s = side(g)
    s.branch(s.op("BooleanAND", A=pressed, B=s.op("BooleanAND", A=s.op("LessEqual_DoubleDouble", A=s.get("KickLeft"), B=0.0),
                                                     B=s.op("EqualEqual_IntInt", A=s.get("Phase"), B=1))))
    view = s.pure("PlayerCameraManager:GetCameraRotation", s.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    yaw = s.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=view)
    level = s.op("GetForwardVector", InRot=s.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw))
    s.set("KickDir", s.op("SelectVector", A=s.op("GetForwardVector", InRot=view), B=level, bPickA=s.get("Diving")))
    s.set("KickT", 0.0)
    s.set("KickLeft", float(K["pause"]))
    s.set("KickOn", True)
    s.set("Kicks", s.op("Add_IntInt", A=s.get("Kicks"), B=1))
    surface = s.branch(s.get("Diving"))
    s.run("GameplayStatics:PlaySound2D", Sound=s.get("StrokeUnderSound"))
    surface = s.fork(surface, s.y + 250)
    surface.run("GameplayStatics:PlaySound2D", Sound=surface.get("StrokeSound"))
    t0 = g.get("KickT")
    t1 = g.op("FMin", A=float(K["time"]), B=g.op("Add_DoubleDouble", A=t0, B=p["Delta"]))
    mid = g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=t0, B=t1), B=0.5)
    speed = g.op("Multiply_DoubleDouble", A=K["speed"] * 100, B=g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Divide_DoubleDouble", A=mid, B=float(K["time"])))))
    avg = g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=speed, B=g.op("Subtract_DoubleDouble", A=t1, B=t0)),
               B=g.op("FMax", A=p["Delta"], B=1e-6))
    v = g.op("SelectFloat", A=avg, B=0.0, bPickA=g.op("BooleanAND", A=g.get("KickOn"), B=g.op("Greater_DoubleDouble", A=p["Delta"], B=0.0)))
    g.set("KickV", g.op("Multiply_VectorFloat", A=g.get("KickDir"), B=v))
    g.set("KickLeft", g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("KickLeft"), B=p["Delta"])))
    g.branch(g.get("KickOn"))
    g.set("KickT", g.op("Add_DoubleDouble", A=g.get("KickT"), B=p["Delta"]))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("KickT"), B=float(K["time"])))
    g.set("KickOn", False)

    # AirSounds(Delta, Under): diveair.js update's sounds and setMuffled
    L = A["look"]
    g, p = pp.function(bp, "AirSounds", [("Delta", pp.REAL), ("Under", pp.BOOL)])
    s = side(g)
    s.branch(s.op("NotEqual_BoolBool", A=p["Under"], B=s.get("WasUnder")))
    s.set("WasUnder", p["Under"])
    up = s.branch(p["Under"])
    s.run("GameplayStatics:PlaySound2D", Sound=s.get("BubbleBurst"))
    s.set("Bubbles", s.op("Add_IntInt", A=s.get("Bubbles"), B=1))
    s.set("Bub", float(L["bubbles"][0]))
    s.set("Beat", 0.0)
    up = s.fork(up, s.y + 300)
    up.branch(up.op("Less_DoubleDouble", A=up.get("Air"), B=A["seconds"] * L["gasp"]))
    up.run("GameplayStatics:PlaySound2D", Sound=up.get("GaspSound"))
    up.set("Gasps", up.op("Add_IntInt", A=up.get("Gasps"), B=1))
    s = side(g)
    s.branch(s.op("NotEqual_BoolBool", A=p["Under"], B=s.get("Muffled")))
    s.set("Muffled", p["Under"])
    pop = s.branch(p["Under"])
    s.run("GameplayStatics:PushSoundMixModifier", InSoundMixModifier=s.get("UnderMix"))
    s.fork(pop, s.y + 250).run("GameplayStatics:PopSoundMixModifier", InSoundMixModifier=s.get("UnderMix"))
    g.branch(p["Under"])
    s = side(g)
    s.set("Bub", s.op("Subtract_DoubleDouble", A=s.get("Bub"), B=p["Delta"]))
    s.branch(s.op("LessEqual_DoubleDouble", A=s.get("Bub"), B=0.0))
    pick = s.pure("KismetMathLibrary:RandomIntegerInRange", Min=0, Max=3)  # (2 + floor(random x 4) blips)
    s.run("GameplayStatics:PlaySound2D", Sound=s.item(s.get("BubbleSounds"), pick), VolumeMultiplier=0.7)
    s.set("Bubbles", s.op("Add_IntInt", A=s.get("Bubbles"), B=1))
    s.set("Bub", s.pure("KismetMathLibrary:RandomFloatInRange", Min=float(L["bubbles"][0]), Max=float(L["bubbles"][1])))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("Warn"), B=0.0))
    g.set("Beat", g.op("Subtract_DoubleDouble", A=g.get("Beat"), B=p["Delta"]))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Beat"), B=0.0))
    nearest = g.op("Round", A=g.op("Multiply_DoubleDouble", A=g.get("Warn"), B=float(len(dive_audio.HEART_K) - 1)))
    g.run("GameplayStatics:PlaySound2D", Sound=g.item(g.get("HeartSounds"), nearest))
    g.set("Beats", g.op("Add_IntInt", A=g.get("Beats"), B=1))
    g.set("Beat", g.op("Lerp", A=float(L["beat"][0]), B=float(L["beat"][1]), Alpha=g.get("Warn")))

    # Shake(Delta): the warning's roll and the eye's up-and-down, growing with it (diveair.js update; SurfaceView adds ShakeZ)
    g, p = pp.function(bp, "Shake", [("Delta", pp.REAL)])
    g.set("ShakeT", g.op("Add_DoubleDouble", A=g.get("ShakeT"), B=p["Delta"]))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    calm = g.branch(g.op("Greater_DoubleDouble", A=g.get("Warn"), B=0.0))
    a = g.op("Multiply_DoubleDouble", A=g.get("ShakeT"), B=math.tau * L["hz"])
    wave = g.op("Add_DoubleDouble", A=g.op("Sin", A=a), B=g.op("Multiply_DoubleDouble", A=0.5,
                B=g.op("Sin", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=a, B=2.3), B=1.0))))
    g.set("ShakeRoll", g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=math.degrees(L["roll"]), B=g.get("Warn")), B=wave))
    g.set("ShakeZ", g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=L["shift"] * 100, B=g.get("Warn")),
                         B=g.op("Sin", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=a, B=1.3), B=2.0))))
    turn = g.pure("Controller:GetControlRotation", target=pc)
    g.run("Controller:SetControlRotation", target=pc, NewRotation=g.op("MakeRotator", Roll=g.get("ShakeRoll"),
          Pitch=g.pure("KismetMathLibrary:BreakRotator", result="Pitch", InRot=turn), Yaw=g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=turn)))
    g.set("Rolled", True)
    c = g.fork(calm, g.y + 400)
    c.branch(c.get("Rolled"))
    c.set("Rolled", False)
    c.set("ShakeRoll", 0.0)
    c.set("ShakeZ", 0.0)
    turn = c.pure("Controller:GetControlRotation", target=pc)
    c.run("Controller:SetControlRotation", target=pc, NewRotation=c.op("MakeRotator", Roll=0.0,
          Pitch=c.pure("KismetMathLibrary:BreakRotator", result="Pitch", InRot=turn), Yaw=c.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=turn)))

    # ShowGauge: shown under the surface and until the air is full (diveair.js show)
    g, _ = pp.function(bp, "ShowGauge")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Gauge")))
    shown = g.op("BooleanOR", A=g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=g.get("Phase"), B=0), B=g.get("Diving")),
                 B=g.op("Less_DoubleDouble", A=g.get("Air"), B=float(A["seconds"])))
    hide = g.fork(g.branch(shown), g.y + 400)
    hide.branch(hide.get("GaugeShown"))
    hide.set("GaugeShown", False)
    hide.run(UMG + "Widget:SetVisibility", hide.get("Gauge"), InVisibility="Collapsed")
    on = g.fork(g.branch(g.op("Not_PreBool", A=g.get("GaugeShown"))), g.y + 300)
    g.set("GaugeShown", True)
    g.run(UMG + "Widget:SetVisibility", g.get("Gauge"), InVisibility="HitTestInvisible")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(on.exec, pp.inp(merge, "execute"))
    blink = g.op("EqualEqual_IntInt", A=g.op("Percent_IntInt", A=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"),
                                                                                       B=A["meter"]["low"]["blinkSeconds"] / 2)), B=2), B=0)
    g.run(pp.class_path(GAUGE) + ":Show", g.get("Gauge"), Percent=g.op("Divide_DoubleDouble", A=g.get("Air"), B=float(A["seconds"])),
          Low=g.op("Greater_DoubleDouble", A=g.get("Warn"), B=0.0), Blink=blink)

    # UpdateAir(Delta, Swimming): airRate / airStep / airWarning; the meter; out of air: up the nearest bank
    g, p = pp.function(bp, "UpdateAir", [("Delta", pp.REAL), ("Swimming", pp.BOOL)])
    under_now = g.op("BooleanAND", A=p["Swimming"], B=g.get("Diving"))
    stroke = g.op("Add_DoubleDouble", A=A["swim"], B=g.op("Multiply_DoubleDouble", A=A["upstream"] - A["swim"],
                                                            B=g.op("FClamp", Value=g.get("Up"), Min=0.0, Max=1.0)))
    rate = g.op("SelectFloat", A=g.op("SelectFloat", A=stroke, B=1.0, bPickA=g.get("Moving")), B=1.0, bPickA=under_now)
    g.set("AirRate", rate)
    used = g.op("Multiply_DoubleDouble", A=g.get("AirRate"), B=p["Delta"])
    nxt = g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.get("Air"), B=used),
               B=g.op("Add_DoubleDouble", A=g.get("Air"), B=g.op("Multiply_DoubleDouble", A=A["recover"], B=p["Delta"])), bPickA=under_now)
    g.set("Air", g.op("FClamp", Value=nxt, Min=0.0, Max=float(A["seconds"])))
    warn = g.op("FClamp", Value=g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Divide_DoubleDouble", A=g.get("Air"),
                                                                             B=g.op("Multiply_DoubleDouble", A=g.op("FMax", A=g.get("AirRate"), B=1e-6), B=float(A["warn"])))),
                Min=0.0, Max=1.0)
    g.set("Warn", g.op("SelectFloat", A=warn, B=0.0, bPickA=under_now))
    g.run(me + "AirSounds", Delta=p["Delta"], Under=under_now)  # #3035
    g.run(me + "Shake", Delta=p["Delta"])
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    s = g.fork(pp.out(seq, "then_0"), g.y + 500)
    s.branch(under_now)
    s.set("UnderSeconds", s.op("Add_DoubleDouble", A=s.get("UnderSeconds"), B=p["Delta"]))
    s.set("AirUsed", s.op("Add_DoubleDouble", A=s.get("AirUsed"), B=s.op("Multiply_DoubleDouble", A=s.get("AirRate"), B=p["Delta"])))
    s.branch(s.op("LessEqual_DoubleDouble", A=s.get("Air"), B=0.0))
    s.run(me + "Drown")
    g.run(me + "ShowGauge")
    g.run(me + "Wake")

    # UpdateLook(Delta): the camera under the water line weighs the look in (the wash's fade), the fog's colour x tint, the warning
    g, p = pp.function(bp, "UpdateLook", [("Delta", pp.REAL)])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Look")))
    camera = g.pure("PlayerCameraManager:GetCameraLocation", g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    frame = g.node_of(me + "WaterFrame", Point=camera)
    inside = g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=g.get("Phase"), B=0),
                  B=g.op("Less_DoubleDouble", A=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=camera), B=pp.out(frame, "Water")))
    g.set("EyeUnder", inside)
    fade = g.op("Divide_DoubleDouble", A=p["Delta"], B=C["look"]["fade"])
    g.set("LookWeight", g.op("FClamp", Value=g.op("SelectFloat", A=g.op("Add_DoubleDouble", A=g.get("LookWeight"), B=fade),
                                                   B=g.op("Subtract_DoubleDouble", A=g.get("LookWeight"), B=fade), bPickA=g.get("EyeUnder")),
                             Min=0.0, Max=1.0))
    g.set("BlendWeight", g.get("LookWeight"), "/Script/Engine.PostProcessVolume", g.get("Look"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("LookMaterial")))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", g.get("LookMaterial"), ParameterName="Warn", Value=g.get("Warn"))
    fogs = g.pure("GameplayStatics:GetActorOfClass", ActorClass="/Script/Engine.ExponentialHeightFog")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=fogs))
    component = g.get("Component", "/Script/Engine.ExponentialHeightFog", g.cast(fogs, ["CastToExponentialHeightFog"], u.Actor.static_class(), u.ExponentialHeightFog.static_class()))
    horizon = g.get("FogInscatteringLuminance", "/Script/Engine.ExponentialHeightFogComponent", component)
    t = C["look"]["tint"]
    tinted = g.op("Multiply_LinearColorLinearColor", A=horizon, B=f"(R={t[0]},G={t[1]},B={t[2]},A=1)")
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", g.get("LookMaterial"), ParameterName="FogColor", Value=tinted)
