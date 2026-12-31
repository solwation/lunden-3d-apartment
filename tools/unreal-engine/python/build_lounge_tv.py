"""The L1007 home TVs (#2354, #2687): the imported living-room, Sovrum 1 and Sovrum 3 sets with the web's programmes,
channel snow, Ambilight and TV remote (src/screens.js, src/furniture.js tv(), src/remote.js).

One BP_LundenLoungeTV per set (tags tv:lounge, tv:bedroom1, tv:bedroom3) binds the set's imported screen slot, parts and
Ambilight lights. tv-contract.json (tv-contract.mjs) carries the web's programme order, glow, tune rule and per-set
canvas size and frame rate.
  E on a set with an empty hand        switches it on (a random programme, through snow) or off (the original standby
                                       material), as the web's E on a TV.
  The wheel / the pad's D-pad down     the next or the previous programme while the set is on and the inventory is empty
                                       (an Unreal addition from #2354; the web has no wheel on the TV).
  The held remote: click / RT          off: on; on: a random other programme through snow. #3016: on a set the room
                                       shares, the film chooser instead (tv_chooser.py, Remote.press(false) -> onVideo).
  The held remote: right click / LT    on or off (Remote.useAlt), on the set the remote points at within REMOTE.reach and
                                       not through a wall. The hand leaves the remote's click to the TVs (tv_hand.py).
  Ambilight                            real coloured spot lights behind the set (left, right, top) following the
                                       programme's glow(t) as the web's glow plane does (#2952: light instead of a plane).
  #3013: the power LED                 the set's own LED part (the web's unlit 0xff2a2a disc under the screen) is red in
                                       standby and white (0xf4f4f4) while the set or a shared film is on (furniture.js
                                       tv() toggle / video); a power cut darkens it through the unlit label's PowerCut.
  #3013: the remote's LED              every press of the held remote (click or power button, aimed at a set or not, at
                                       most every REMOTE.cooldown) lights its LED part (0xff2020 x 2.5 emissive) for
                                       0.18 s and plays sfx.click at the remote (Remote.press / idle); only the
                                       living-room controller (OwnsRemote) does this, so a press blinks and clicks once.
  #3013: the sounds                    sfx.tvClick (rising on, falling off) at the set on every switch, sfx.tvStatic on a
                                       programme change by the remote or the wheel (tv_audio.py), through the room's
                                       occlusion (room_audio.PLAY); TvClicks / TvStatics / LastClickOn / Presses count
                                       them for the -nosound PIE test.
"""

from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_stats
import pad_input
import patio_glass_runtime as patio
import player_parts as pp
import river_material
import room_audio
import sign_font
import tv_audio
import tv_chooser
import tv_hand
import tv_shared
from build_network_peers import local_value

FOLDER = "/Game/Lunden/Generated/LoungeTV"
CONTROLLER = FOLDER + "/BP_LundenLoungeTV"
PLAYBACK = FOLDER + "/M_LundenLoungeTV"
SHADER = Path(__file__).with_name("home_tv.hlsl")
CONTRACT_FILE = Path(__file__).resolve().parents[1] / "tv-contract.json"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR_TAG = "tv:lounge"  # (the living-room set's tag since #2354; the others are tv:<mediaId>)
LIGHT_TAG = "tv:ambilight"
CAPTION_TAG = "tv:caption"  # #2688: the line under the screen (a shared film's time position, a notice)
TABLE_ASSET = FOLDER + "/ST_LundenHomeTv"  # #2688: the launcher's film check table (build_cinema.py ST_LundenCinema)
CAPTION = {"size": 4.5, "above": 11.0, "out": 1.0}  # cm: text height, its top above the screen's lower edge, off the panel
                                                   # (an on-screen line like the set's own menus; *guess*)
STAMP = "Lunden.LoungeTV"
NANITE = u.MaterialUsage.MATUSAGE_NANITE
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
ME = pp.class_path(CONTROLLER) + ":"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
FUNCTIONS = ("HasInventory", "GlowAt", "Colour", "GlowNow", "RefreshScreen", "Tune", "Toggle", "Aimed", "UseScreen",
             "Frame", "ShowLed", "TvClick", "TvStatic", "RemotePress", "RemoteShow", "CountTvStart", "KeepHome") + tv_shared.FUNCTIONS
HOUSING_MATERIAL = "std_141518_r35_m20"  # the set's dark panel/back housing (src/furniture.js tv(): `dark`)
USE_REACH = 330.0                        # cm, as #2354's E on the screen
# Ambilight (*guess*: Philips' LED strips are not measured): three unshadowed spots per set behind the panel, aimed
# 45 degrees out from the wall's normal at the left, right and top edges ("3-sided Ambilight"), inset from the corners.
AMBILIGHT = {"candela": 60.0, "radius": 160.0, "inner": 25.0, "outer": 60.0, "source": 1.0, "inset": 8.0, "behind": 2.0}
SIDES = (("left", -1, 0), ("right", 1, 0), ("top", 0, 1))
# #3013: src/furniture.js tv()'s power LED (MeshBasicMaterial 0xff2a2a, white 0xf4f4f4 while on) and src/remote.js's LED
# (MeshStandardMaterial 0x400000, emissive 0xff2020 at emissiveIntensity 2.5 for blink = 0.18 s after each press)
TV_LED_MATERIAL = "bas_ff2a2a_r100_m0"
LED_STANDBY, LED_ON = "ff2a2a", "f4f4f4"
REMOTE_LED_MATERIAL = "std_400000_r30_m0"
REMOTE_GLOW = ("ff2020", 2.5)
REMOTE_BLINK = 0.18  # s


def OBJECT(cls):
    return BP.get_object_reference_type(cls)


def LINEAR():
    # (made when needed: a pin type kept in this script's globals crashes the editor's Python at exit)
    return BP.get_struct_type(u.LinearColor.static_struct())


MODE = {"power": 0, "next": 1, "previous": 2, "remote": 3, "remotePower": 4}


def source(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def linear(hex_, scale=1.0):
    """An sRGB hex colour as the linear colour a glTF factor holds (times `scale`)."""
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return [channel(int(hex_[i:i + 2], 16)) * scale for i in (0, 2, 4)]


def colour(g, rgb):
    return g.op("MakeColor", R=rgb[0], G=rgb[1], B=rgb[2], A=1.0)


def signature():
    files = (Path(__file__), SHADER, Path(pad_input.__file__), CONTRACT_FILE, Path(tv_shared.__file__),
             Path(tv_audio.__file__), Path(tv_chooser.__file__), Path(tv_chooser.widget.__file__))
    return sha256("".join(source(p) for p in files).encode() + json.dumps([AMBILIGHT, river_material.display_gain()], sort_keys=True).encode()).hexdigest()


def find(path):
    return ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None


def create(path, asset_type, factory):
    asset = u.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit("/", 1)[1], FOLDER, asset_type, factory)
    if not asset:
        raise RuntimeError("Could not create " + path)
    return asset


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


DEFAULTS = {"Width": 384.0, "Height": 216.0, "Fps": 12.0}  # the living-room canvas until a set's own values arrive
INPUTS = ("UV", "Seconds", "Channel", "Shift", "SnowEnd", "Width", "Height", "Fps")


def material_exact(material):
    if not isinstance(material, u.Material) or not MEL.has_material_usage(material, NANITE):
        return False
    # (#2688: the emissive is the film's lerp over the programme, #3014 times the display gain; the stamp says the shader
    # and the graph are current)
    node = MEL.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return isinstance(node, u.MaterialExpressionMultiply)


def playback_material(stamp, check):
    material = find(PLAYBACK)
    if material_exact(material) and ASSETS.get_metadata_tag(material, STAMP) == stamp:
        return material
    if check:
        raise RuntimeError("The procedural TV material has stale shader or Nanite usage")
    if material is None:
        material = create(PLAYBACK, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    custom = MEL.create_material_expression(material, u.MaterialExpressionCustom, -160, 0)
    custom.set_editor_property("code", source(SHADER))
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in INPUTS:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    for i, name in enumerate(INPUTS):
        if name == "UV":
            value = MEL.create_material_expression(material, u.MaterialExpressionTextureCoordinate, -480, -300)
        elif name == "Seconds":
            value = MEL.create_material_expression(material, u.MaterialExpressionTime, -480, -150)
        else:
            value = MEL.create_material_expression(material, u.MaterialExpressionScalarParameter, -480, i * 110 - 300)
            value.set_editor_property("parameter_name", name)
            value.set_editor_property("default_value", DEFAULTS.get(name, 0.0))
        if not MEL.connect_material_expressions(value, "", custom, name):
            raise RuntimeError("Could not wire TV shader input " + name)
    # #2688: a shared film covers the programme: its picture (the YouTube thumbnail's 16:9 middle band, the launcher's
    # CinemaBridge file) or a dark screen while it is checked or cannot be shown (cinemasurface.js loading)
    def node(kind, x, y, **props):
        made = MEL.create_material_expression(material, kind, x, y)
        for key, value in props.items():
            made.set_editor_property(key, value)
        return made

    def wire(source, output, target, name):
        if not MEL.connect_material_expressions(source, output, target, name):
            raise RuntimeError(f"Could not wire the TV's {name}")
    crop = node(u.MaterialExpressionCustom, -480, 500, code="return float2(UV.x, 0.125 + 0.75 * (1.0 - UV.y));",
                output_type=u.CustomMaterialOutputType.CMOT_FLOAT2)
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "UV")
    crop.set_editor_property("inputs", [pin])
    wire(MEL.create_material_expression(material, u.MaterialExpressionTextureCoordinate, -700, 500), "", crop, "UV")
    thumb = node(u.MaterialExpressionTextureSampleParameter2D, -250, 500, parameter_name="Thumb",
                 texture=u.load_asset("/Engine/EngineResources/Black"))
    wire(crop, "", thumb, "UVs")
    dark = node(u.MaterialExpressionConstant3Vector, -250, 750, constant=u.LinearColor(0.002, 0.0025, 0.003, 1))
    shown = node(u.MaterialExpressionLinearInterpolate, 50, 600)
    wire(dark, "", shown, "A")
    wire(thumb, "RGB", shown, "B")
    wire(node(u.MaterialExpressionScalarParameter, -250, 900, parameter_name="HasThumb"), "", shown, "Alpha")
    final = node(u.MaterialExpressionLinearInterpolate, 300, 0)
    wire(custom, "", final, "A")
    wire(shown, "", final, "B")
    wire(node(u.MaterialExpressionScalarParameter, 50, 900, parameter_name="Film"), "", final, "Alpha")
    # #3014: the web draws the screens untonemapped, so they shine as drawn at the game's locked exposure
    lit = node(u.MaterialExpressionMultiply, 500, 0, const_b=river_material.display_gain())
    wire(final, "", lit, "A")
    if not MEL.connect_material_property(lit, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the TV emissive screen")
    MEL.set_base_material_usage(material, NANITE, True)
    MEL.recompile_material(material)
    save(material, stamp)
    return material


def actor_component(g, actor, path):
    return pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=actor,
                                       ComponentClass=pp.class_path(path)), path)


def join(g):
    """A Sequence in the chain: returns its execute pin for other chains to join; the chain goes on from then_0."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_0")
    return pp.inp(node, "execute")


def side(g):
    """Split the chain: returns a graph for the Sequence's then_0; `g` goes on from then_1."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 400)


def inventory_graph(bp):
    g, p = pp.function(bp, "HasInventory", [("Hand", OBJECT(u.load_class(None, pp.class_path(HAND))))], [("HasItems", pp.BOOL)])
    item, _, done = g.loop(g.get("SlotItems", pp.class_path(HAND), p["Hand"]))
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    g.ret(HasItems=True)
    g.fork(done, 450).ret(HasItems=False)


def choose(g, channel, values):
    """values[channel] for the seven programmes (a chain of SelectFloat)."""
    result = values[-1]
    for i in range(len(values) - 2, -1, -1):
        result = g.op("SelectFloat", A=values[i], B=result, bPickA=g.op("EqualEqual_IntInt", A=channel, B=i))
    return result


def glow_graph(bp):
    """GlowAt(Channel, T) -> Hsl: src/screens.js PROGRAMS[Channel].glow(T) as (hue 0-1, saturation, lightness)."""
    g, p = pp.function(bp, "GlowAt", [("Channel", pp.INT), ("T", pp.REAL)], [("Hsl", pp.VEC)], pure=True)
    t = p["T"]

    def wave(base, amp, rate):
        return g.op("Add_DoubleDouble", A=base, B=g.op("Multiply_DoubleDouble", A=amp,
                                                         B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=t, B=rate))))
    turns = g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=t, B=8), B=360)  # ((t * 8) % 360) / 360
    swirl = g.op("Subtract_DoubleDouble", A=turns, B=g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=turns)))
    beat = g.op("Percent_IntInt", A=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=t, B=1.6)), B=3)
    hero = g.op("SelectFloat", A=0.64, B=g.op("SelectFloat", A=0.97, B=0.12, bPickA=g.op("EqualEqual_IntInt", A=beat, B=1)),
                bPickA=g.op("EqualEqual_IntInt", A=beat, B=0))
    # naturfilm: .25 - .12 * (.5 - .5 sin(.08 t)) = .19 + .06 sin(.08 t)
    hues = [swirl, wave(0.68, 0.04, 0.3), wave(0.53, 0.02, 0.5), hero, wave(0.9, 0.04, 0.4), wave(0.85, 0.08, 0.7),
            wave(0.19, 0.06, 0.08)]
    channel = p["Channel"]
    g.ret(Hsl=g.op("MakeVector", X=choose(g, channel, hues), Y=choose(g, channel, [0.7, 0.7, 0.8, 0.9, 0.75, 0.9, 0.6]),
                   Z=choose(g, channel, [0.32, 0.28, 0.3, 0.35, 0.38, 0.33, 0.3])))


def colour_graph(bp):
    """Colour(Hsl) -> the CSS hsl() colour as sRGB, through HSV (v = l + s min(l, 1 - l), s' = 2 (1 - l / v))."""
    g, p = pp.function(bp, "Colour", [("Hsl", pp.VEC)], [("Colour", LINEAR())], pure=True)
    parts = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Hsl"])
    h, s, l = (pp.out(parts, axis) for axis in "XYZ")
    v = g.op("Add_DoubleDouble", A=l, B=g.op("Multiply_DoubleDouble", A=s, B=g.op("FMin", A=l, B=g.op("Subtract_DoubleDouble", A=1, B=l))))
    sv = g.op("SelectFloat", A=g.op("Multiply_DoubleDouble", A=2, B=g.op("Subtract_DoubleDouble", A=1, B=g.op(
        "Divide_DoubleDouble", A=l, B=g.op("FMax", A=v, B=1e-6)))), B=0, bPickA=g.op("Greater_DoubleDouble", A=v, B=1e-6))
    g.ret(Colour=g.op("HSVToRGB", H=g.op("Multiply_DoubleDouble", A=h, B=360), S=sv, V=v, A=1))


def now_graph(bp, snow):
    """GlowNow() -> the Ambilight's target colour: the snow's grey while it lasts, else the programme's glow."""
    g, _ = pp.function(bp, "GlowNow", [], [("Colour", LINEAR())], pure=True)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    fps = g.get("Fps")
    frame = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Multiply_DoubleDouble", A=now, B=fps))), B=fps)
    t = g.op("Add_DoubleDouble", A=frame, B=g.get("Shift"))
    programme = g.pure(ME + "GlowAt", result="Hsl", Channel=g.get("Channel"), T=t)
    hsl = g.op("SelectVector", A=g.op("MakeVector", X=snow[0], Y=snow[1], Z=snow[2]), B=programme,
               bPickA=g.op("Less_DoubleDouble", A=now, B=g.get("SnowEnd")))
    g.ret(Colour=g.pure(ME + "Colour", result="Colour", Hsl=hsl))


def lights(g, call, **args):
    light, _, done = g.loop(g.get("Lights"))
    g.run(call, target=light, **args)
    return done


def screen_graph(bp):
    g, _ = pp.function(bp, "RefreshScreen")
    # #2688: a shared film (tv_shared.py) shows on the screen even with the ordinary picture off
    film = local_value(g, "Film", pp.BOOL, g.op("BooleanAND", A=g.get("Shared"), B=g.op("Not_PreBool", A=g.pure(
        "KismetStringLibrary:IsEmpty", InString=g.get("RoomVideo")))))
    thumbed = local_value(g, "Thumbed", pp.BOOL, g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("FilmState"), B=1),
                                                       B=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Thumb"))))
    g.run(ME + "ShowLed", Lit=g.op("BooleanOR", A=g.get("Powered"), B=film))  # #3013
    off = g.branch(g.op("BooleanOR", A=g.get("Powered"), B=film))
    face, slot = g.get("Screen"), g.get("ScreenSlot")
    dark = g.fork(off, 700)
    dark.run("PrimitiveComponent:SetMaterial", target=dark.get("Screen"), ElementIndex=dark.get("ScreenSlot"),
             Material=dark.get("OffMaterial"))
    lights(dark, "SceneComponent:SetVisibility", bNewVisibility=False, bPropagateToChildren=False)
    made = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Dynamic")))
    meet = join(g)
    make = g.fork(made, 450)
    make.set("Dynamic", make.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=make.get("Screen"),
                                  ElementIndex=make.get("ScreenSlot"), SourceMaterial=make.get("PlaybackMaterial")))
    pp.link(make.exec, meet)
    g.run("PrimitiveComponent:SetMaterial", target=face, ElementIndex=slot, Material=g.get("Dynamic"))
    for name, value in (("Channel", g.op("Conv_IntToDouble", InInt=g.get("Channel"))), ("Shift", g.get("Shift")),
                        ("SnowEnd", g.get("SnowEnd")), ("Width", g.get("Width")), ("Height", g.get("Height")),
                        ("Fps", g.get("Fps"))):
        g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=g.get("Dynamic"), ParameterName=name, Value=value)
    for name, value in (("Film", film), ("HasThumb", thumbed)):
        g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=g.get("Dynamic"), ParameterName=name,
              Value=g.op("SelectFloat", A=1, B=0, bPickA=value))
    picture = side(g)
    picture.branch(thumbed)
    picture.run("MaterialInstanceDynamic:SetTextureParameterValue", target=picture.get("Dynamic"), ParameterName="Thumb",
                Value=picture.get("Thumb"))
    lights(g, "SceneComponent:SetVisibility", bNewVisibility=g.op("BooleanAND", A=g.get("Powered"), B=g.op("Not_PreBool", A=film)),
           bPropagateToChildren=False)


def led_graph(bp):
    """#3013 ShowLed(Lit): the set's power LED white while on, red in standby (furniture.js tv(): led colour)."""
    g, p = pp.function(bp, "ShowLed", [("Lit", pp.BOOL)])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Led")))
    made = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("LedDynamic")))
    meet = join(g)
    make = g.fork(made, g.y + 450)
    make.set("LedDynamic", make.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=make.get("Led"),
                                     ElementIndex=make.get("LedSlot")))
    pp.link(make.exec, meet)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("LedDynamic"), ParameterName="BaseColorFactor",
          Value=g.op("SelectColor", A=colour(g, linear(LED_ON)), B=colour(g, linear(LED_STANDBY)), bPickA=p["Lit"]))
    g.set("LedLit", p["Lit"])


def sound_graphs(bp):
    """#3013 TvClick(On) / TvStatic(): sfx.tvClick / sfx.tvStatic at the set, counted for the test."""
    g, p = pp.function(bp, "TvClick", [("On", pp.BOOL)])
    g.set("TvClicks", g.op("Add_IntInt", A=g.get("TvClicks"), B=1))
    g.set("LastClickOn", p["On"])
    off = g.branch(p["On"])
    g.run(room_audio.PLAY, Sound=g.get("ClickOnSound"),
          Location=g.pure("SceneComponent:K2_GetComponentLocation", target=g.get("Screen")))
    o = g.fork(off, g.y + 300)
    o.run(room_audio.PLAY, Sound=o.get("ClickOffSound"),
          Location=o.pure("SceneComponent:K2_GetComponentLocation", target=o.get("Screen")))
    g, _ = pp.function(bp, "TvStatic")
    g.set("TvStatics", g.op("Add_IntInt", A=g.get("TvStatics"), B=1))
    g.run(room_audio.PLAY, Sound=g.get("StaticSound"),
          Location=g.pure("SceneComponent:K2_GetComponentLocation", target=g.get("Screen")))


def remote_graphs(bp, contract):
    """#3013 RemotePress(): Remote.press's blink and sfx.click for every press of the held remote (aimed or not, at most
    every REMOTE.cooldown), on the living-room controller only. RemoteShow(): the LED lit while the blink lasts."""
    g, _ = pp.function(bp, "RemoteShow")
    g.branch(g.get("OwnsRemote"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("RemoteLed")))
    lit = local_value(g, "Lit", pp.BOOL, g.op("Less_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("BlinkEnd")))
    g.branch(g.op("NotEqual_BoolBool", A=lit, B=g.get("RemoteLit")))
    g.set("RemoteLit", lit)
    made = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("RemoteDynamic")))
    meet = join(g)
    make = g.fork(made, g.y + 450)
    make.set("RemoteDynamic", make.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=make.get("RemoteLed"),
                                        ElementIndex=make.get("RemoteLedSlot")))
    pp.link(make.exec, meet)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("RemoteDynamic"), ParameterName="EmissiveFactor",
          Value=g.op("SelectColor", A=colour(g, linear(*REMOTE_GLOW)), B=colour(g, [0, 0, 0]), bPickA=lit))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=g.get("RemoteDynamic"), ParameterName="EmissiveStrength",
          Value=1.0)

    g, _ = pp.function(bp, "RemotePress")
    g.branch(g.get("OwnsRemote"))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)))
    g.branch(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    hand = actor_component(g, pawn, HAND)
    g.branch(g.get("HomeReady", pp.class_path(HAND), hand))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held", pp.class_path(HAND), hand), B=0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HeldActor", pp.class_path(HAND), hand)))
    g.branch(g.pure("Actor:ActorHasTag", target=g.get("HeldActor", pp.class_path(HAND), hand), Tag=g.get("RemoteTag")))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("LastPress")),
                  B=contract["remote"]["cooldown"]))
    g.set("LastPress", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("BlinkEnd", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=REMOTE_BLINK))
    g.set("Presses", g.op("Add_IntInt", A=g.get("Presses"), B=1))
    g.run(room_audio.PLAY, Sound=g.get("RemoteClickSound"),
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("HeldActor", pp.class_path(HAND), hand)))
    g.run(ME + "RemoteShow")


def tune_graph(bp, contract):
    """Tune(Pick, Next, R, Join): src/screens.js Screen.tune: Next, or (Channel + 1 + floor(R (n - 1))) % n; the
    programme's time becomes Join (the web's random * 60) and snow covers the screen for the contract's 0.35 s."""
    g, p = pp.function(bp, "Tune", [("Pick", pp.BOOL), ("Next", pp.INT), ("R", pp.REAL), ("Join", pp.REAL)])
    n = len(contract["programmes"])
    skip = g.op("FFloor", A=g.op("Multiply_DoubleDouble", A=p["R"], B=n - 1))
    other = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("Channel"), B=1), B=skip), B=n)
    g.set("Channel", g.op("SelectInt", A=p["Next"], B=other, bPickA=p["Pick"]))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    fps = g.get("Fps")
    frame = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Multiply_DoubleDouble", A=now, B=fps))), B=fps)
    g.set("Shift", g.op("Subtract_DoubleDouble", A=p["Join"], B=frame))
    g.set("SnowEnd", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=contract["tune"]["snowSeconds"]))
    g.run(ME + "RefreshScreen")


def random_join(g, contract):
    return g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=contract["tune"]["joinSeconds"])


def toggle_graph(bp, contract):
    """Toggle(): the web's tv toggle(): on tunes a random other programme and lights the Ambilight at once."""
    g, _ = pp.function(bp, "Toggle")
    g.set("Powered", g.op("Not_PreBool", A=g.get("Powered")))
    off = g.branch(g.get("Powered"))
    g.run(ME + "Tune", Pick=False, Next=0, R=g.op("RandomFloat"), Join=random_join(g, contract))
    g.set("Glow", g.pure(ME + "GlowNow", result="Colour"))
    g.set("Acc", 0)
    lights(g, "LightComponent:SetLightColor", NewLightColor=g.get("Glow"), bSRGB=True)
    g.fork(off, 600).run(ME + "RefreshScreen")


def aimed_graph(bp):
    """Aimed(Reach, Remote) -> Hit: the first thing under the crosshair within Reach is one of this set's parts, with an
    empty hand (Remote false) or the TV remote in the hand (Remote true), outside menus, measuring and furniture editing."""
    g, p = pp.function(bp, "Aimed", [("Reach", pp.REAL), ("Remote", pp.BOOL)], [("Hit", pp.BOOL)])
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)))
    g.branch(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    hand = actor_component(g, pawn, HAND)
    g.branch(g.get("HomeReady", pp.class_path(HAND), hand))
    empty = g.branch(p["Remote"])
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held", pp.class_path(HAND), hand), B=0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HeldActor", pp.class_path(HAND), hand)))
    g.branch(g.pure("Actor:ActorHasTag", target=g.get("HeldActor", pp.class_path(HAND), hand), Tag=g.get("RemoteTag")))
    meet = join(g)
    bare = g.fork(empty, g.y + 350)
    bare.branch(bare.op("Less_IntInt", A=bare.get("Held", pp.class_path(HAND), hand), B=0))
    pp.link(bare.exec, meet)
    ui_path = "/Game/Lunden/UI/BPC_LundenUI"
    ui = actor_component(g, pc, ui_path)
    hud = g.get("Hud", pp.class_path(ui_path), ui)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hud))
    g.branch(g.op("Not_PreBool", A=g.get("MeasureActive", pp.class_path("/Game/Lunden/UI/WBP_LundenHud"), hud)))
    layout = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
    layout_actor = g.pure("GameplayStatics:GetActorOfClass", ActorClass=layout)
    has_layout = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=layout_actor))
    layout_typed = g.cast(layout_actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, layout))
    g.branch(g.op("Not_PreBool", A=g.get("Editing", layout, layout_typed)))
    traced = join(g)
    pp.link(has_layout, traced)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Ignore"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Ignore"), NewItem=pawn)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Ignore"), NewItem=g.get("HeldActor", pp.class_path(HAND), hand))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    origin = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    forward = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    reach = p["Reach"]
    end = g.op("Add_VectorVector", A=origin, B=g.op("Multiply_VectorVector", A=forward, B=g.op("MakeVector", X=reach, Y=reach, Z=reach)))
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=origin, End=end, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=True, ActorsToIgnore=g.get("Ignore"), bIgnoreSelf=True)
    g.branch(pp.out(trace, "ReturnValue"))
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    g.branch(g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("Parts"), ItemToFind=pp.out(hit, "HitActor")))
    g.ret(Hit=True)


def use_graph(bp, contract):
    """UseScreen(Mode): 0 E, 1 / 2 the wheel's next / previous programme, 3 the remote's click, 4 its power button."""
    g, p = pp.function(bp, "UseScreen", [("Mode", pp.INT)])
    n = len(contract["programmes"])
    g.branch(g.op("Not_PreBool", A=g.get("SantaHeld")))  # #3057: Santa's programme (tvMedia.mediaLocked): no toggle, channel or chooser
    remote = g.op("GreaterEqual_IntInt", A=p["Mode"], B=MODE["remote"])
    reach = g.op("SelectFloat", A=contract["remote"]["reachCm"], B=USE_REACH, bPickA=remote)
    g.branch(g.pure(ME + "Aimed", result="Hit", Reach=reach, Remote=remote))
    # #3016: on a set the room shares, the remote's click opens the film chooser (Remote.press -> onVideo -> TVMedia.show),
    # as does its power button while the room shows a film (TVMedia.power)
    film = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=p["Mode"], B=MODE["remotePower"]),
                B=g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=g.get("RoomVideo"))))
    chooser = g.op("BooleanAND", A=g.get("Shared"),
                   B=g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=p["Mode"], B=MODE["remote"]), B=film))
    g.fork(g.branch(g.op("Not_PreBool", A=chooser)), g.y + 900).run(ME + "OpenChooser")
    wheel = g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=p["Mode"], B=MODE["next"]),
                 B=g.op("EqualEqual_IntInt", A=p["Mode"], B=MODE["previous"]))
    other = g.branch(wheel)
    g.branch(g.get("Powered"))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    hand = actor_component(g, pawn, HAND)
    g.branch(g.op("Not_PreBool", A=g.pure(ME + "HasInventory", result="HasItems", Hand=hand)))
    g.run(ME + "TvStatic")  # #3013 (Unreal's wheel changes the programme as the remote's channel button does)
    step = g.op("SelectInt", A=1, B=n - 1, bPickA=g.op("EqualEqual_IntInt", A=p["Mode"], B=MODE["next"]))
    following = local_value(g, "Following", pp.INT, g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("Channel"), B=step), B=n))
    # #2688: while the room has the TV, the change is asked of the room (tv_shared.py Share) instead of made here
    alone = g.branch(g.get("Shared"))
    g.run(ME + "Share", On=True, Ch=following)
    g.fork(alone, g.y + 250).run(ME + "Tune", Pick=True, Next=following, R=0, Join=random_join(g, contract))
    use = g.fork(other, g.y + 450)
    toggle = use.branch(use.op("BooleanAND", A=use.op("EqualEqual_IntInt", A=p["Mode"], B=MODE["remote"]), B=use.get("Powered")))
    # the remote's channel button: a random other programme (TVMedia.switchTv 'channel' / Screen.tune)
    use.run(ME + "TvStatic")  # #3013: Remote.press: sfx.tvStatic on a channel change
    r = local_value(use, "R", pp.REAL, use.op("RandomFloat"))
    other_channel = use.op("Percent_IntInt", A=use.op("Add_IntInt", A=use.op("Add_IntInt", A=use.get("Channel"), B=1),
                                                       B=use.op("FFloor", A=use.op("Multiply_DoubleDouble", A=r, B=n - 1))), B=n)
    alone = use.branch(use.get("Shared"))
    use.run(ME + "Share", On=True, Ch=other_channel)
    use.fork(alone, use.y + 250).run(ME + "Tune", Pick=False, Next=0, R=r, Join=random_join(use, contract))
    # on / off (TVMedia.switchTv 'toggle': the other state, the programme as it is)
    t = use.fork(toggle, use.y + 600)
    t.run(ME + "TvClick", On=t.op("Not_PreBool", A=t.get("Powered")))  # #3013: sfx.tvClick(at, on) for the new state
    alone = t.branch(t.get("Shared"))
    t.run(ME + "Share", On=t.op("Not_PreBool", A=t.get("Powered")), Ch=t.get("Channel"))
    local = t.fork(alone, t.y + 250)
    local.run(ME + "Toggle")
    # src/main.js use(): only the direct interaction that switched the set on. The remote,
    # room updates and Santa's film can also call Toggle without earning this statistic.
    local.branch(local.op("EqualEqual_IntInt", A=p["Mode"], B=MODE["power"]))
    local.branch(local.get("Powered"))
    local.run(ME + "CountTvStart")


def keep_graph(bp):
    """KeepHome(): #3381, src/keep.js `on`: whether the set is on, per player (KitchenValues `home.tv.<id>`; the programme
    is not kept). The first call restores it through Toggle (no click, no statistic); later calls write a change. The
    room's state, read after this, wins."""
    library, save = pp.class_path("/Game/Lunden/Save/BFL_LundenSave"), pp.class_path("/Game/Lunden/Save/SG_LundenSave")
    g, _ = pp.function(bp, "KeepHome")
    name = g.pure("KismetStringLibrary:Concat_StrStr", A="home.tv.",
                  B=g.pure("KismetStringLibrary:Conv_NameToString", InName=g.get("TvId")))
    first = g.branch(g.get("HomeLoaded"))
    g.branch(g.op("NotEqual_BoolBool", A=g.get("Powered"), B=g.get("HomeWas")))
    g.set("HomeWas", g.get("Powered"))
    saved = g.pure(library + ":LoadSave", result="Save")
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", save, saved), B=g.get("Profile")))
    g.run("BlueprintMapLibrary:Map_Add", TargetMap=g.get("KitchenValues", save, saved), Key=name,
          Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("Powered")))
    g.run(library + ":WriteSave", Save=saved)
    f = g.fork(first, g.y + 600)
    saved = f.pure(library + ":LoadSave", result="Save")
    f.set("Profile", f.get("PlayerId", save, saved))
    f.set("HomeLoaded", True)
    hit = f.node_of("BlueprintMapLibrary:Map_Find", TargetMap=f.get("KitchenValues", save, saved), Key=name)
    f.branch(f.op("BooleanAND", A=f.op("Greater_DoubleDouble", A=pp.out(hit, "Value"), B=0.5),
                  B=f.op("Not_PreBool", A=f.get("Powered"))))
    f.run(ME + "Toggle")


def frame_graph(bp, contract):
    """Frame(Dt): at the set's frame rate the Ambilight moves a quarter of the way to the glow (furniture.js update)."""
    g, p = pp.function(bp, "Frame", [("Dt", pp.REAL)])
    g.branch(g.get("Powered"))
    g.set("Acc", g.op("Add_DoubleDouble", A=g.get("Acc"), B=p["Dt"]))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Acc"), B=g.op("Divide_DoubleDouble", A=1, B=g.get("Fps"))))
    g.set("Acc", 0)
    g.set("Glow", g.op("LinearColorLerp", A=g.get("Glow"), B=g.pure(ME + "GlowNow", result="Colour"), Alpha=contract["glow"]["follow"]))
    lights(g, "LightComponent:SetLightColor", NewLightColor=g.get("Glow"), bSRGB=True)


def input_edge(graph, down, latch, mode, remote=False):
    released = graph.branch(down)
    graph.fork(released, graph.y + 280).set(latch, False)
    graph.branch(graph.op("Not_PreBool", A=graph.get(latch)))
    graph.set(latch, True)
    if remote:
        graph.run(ME + "RemotePress")  # #3013: the remote's own blink and click, before the set reacts
    graph.run(ME + "UseScreen", Mode=mode)


def control_class(stamp, check, contract):
    bp = find(CONTROLLER)
    if bp and ASSETS.get_metadata_tag(bp, STAMP) == stamp:
        return bp.generated_class()
    if check:
        raise RuntimeError("The generated TV controller needs to be rebuilt")
    if bp:
        pp.events(bp)
        for name in FUNCTIONS:
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = create(CONTROLLER, u.Blueprint, factory)
    actor = OBJECT(u.Actor.static_class())
    bindings = {"Screen": OBJECT(u.StaticMeshComponent.static_class()), "ScreenSlot": pp.INT,
                "OffMaterial": OBJECT(u.MaterialInterface.static_class()),
                "PlaybackMaterial": OBJECT(u.MaterialInterface.static_class()),
                "Parts": pp.array(actor), "Lights": pp.array(OBJECT(u.LightComponent.static_class())),
                "TvId": pp.NAME, "RemoteTag": pp.NAME, "Fps": pp.REAL, "Width": pp.REAL, "Height": pp.REAL,
                # #3013: the LEDs, which controller owns the remote's, and the baked sounds
                "Led": OBJECT(u.StaticMeshComponent.static_class()), "LedSlot": pp.INT,
                "RemoteLed": OBJECT(u.StaticMeshComponent.static_class()), "RemoteLedSlot": pp.INT, "OwnsRemote": pp.BOOL,
                "ClickOnSound": OBJECT(u.SoundBase.static_class()), "ClickOffSound": OBJECT(u.SoundBase.static_class()),
                "StaticSound": OBJECT(u.SoundBase.static_class()), "RemoteClickSound": OBJECT(u.SoundBase.static_class())}
    pp.variables(bp, {**bindings, "Powered": pp.BOOL, "Channel": pp.INT, "SantaHeld": pp.BOOL, "Shift": pp.REAL, "SnowEnd": pp.REAL,
                      "Acc": pp.REAL, "Glow": LINEAR(), "Dynamic": OBJECT(u.MaterialInstanceDynamic.static_class()),
                      "Ignore": pp.array(actor), "PowerHeld": pp.BOOL, "WheelPulse": pp.BOOL, "ClickHeld": pp.BOOL,
                      "AltHeld": pp.BOOL, "LedLit": pp.BOOL, "LedDynamic": OBJECT(u.MaterialInstanceDynamic.static_class()),
                      "RemoteDynamic": OBJECT(u.MaterialInstanceDynamic.static_class()), "RemoteLit": pp.BOOL,
                      "BlinkEnd": pp.REAL, "LastPress": pp.REAL, "Presses": pp.INT, "TvClicks": pp.INT,
                      "TvStatics": pp.INT, "LastClickOn": pp.BOOL,
                      "HomeLoaded": pp.BOOL, "HomeWas": pp.BOOL, "Profile": pp.STRING,
                      "TableAsset": OBJECT(u.Object.static_class()),
                      **tv_shared.variables(OBJECT(u.Texture2D.static_class()), OBJECT(u.TextRenderComponent.static_class()))})
    for name in (*bindings, "Powered", "Channel", "SantaHeld", "Shift", "SnowEnd", "TableAsset", *tv_shared.EDITABLE):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    snow = contract["tune"]["snowGlow"]
    led_graph(bp)  # #3013 (before RefreshScreen, which calls ShowLed)
    sound_graphs(bp)
    remote_graphs(bp, contract)
    inventory_graph(bp)
    glow_graph(bp)
    colour_graph(bp)
    now_graph(bp, snow)
    screen_graph(bp)
    tune_graph(bp, contract)
    toggle_graph(bp, contract)
    tv_shared.install(bp, len(contract["programmes"]))  # #2688 (before UseScreen, which shares through it)
    aimed_graph(bp)
    stats, _ = pp.function(bp, "CountTvStart")
    stats.run(build_stats.ME + "BumpThing", build_stats.local_stats(stats), Key="tv",
              Id=stats.pure("KismetStringLibrary:Conv_NameToString", InName=stats.get("TvId")))
    use_graph(bp, contract)
    keep_graph(bp)  # #3381
    frame_graph(bp, contract)
    g = pp.events(bp)
    # #2688: the launcher's film check (build_cinema.py Setup: -LundenCinemaBridge=, unless a test set Bridge)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", -900)
    parsed = g.node_of("KismetSystemLibrary:ParseParamValue", InString=g.pure("KismetSystemLibrary:GetCommandLine"),
                       InParam="-LundenCinemaBridge=")
    g.branch(pp.out(parsed, "ReturnValue"))
    g.set("Bridge", g.pure("KismetStringLibrary:Replace", SourceString=g.pure("KismetStringLibrary:Replace", SourceString=g.pure(
        "KismetStringLibrary:Replace", SourceString=g.pure("KismetStringLibrary:Replace", SourceString=pp.out(parsed, "OutValue"),
                                                            From="%29", To=")"), From="%2C", To=","), From="%20", To=" "), From="%25", To="%"))
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(ME + "KeepHome")  # #3381 (before ReadRoom: the room wins)
    g.run(ME + "ReadRoom")
    g.run(ME + "FilmPoll")
    g.run(ME + "SearchPoll")  # #3016: the film chooser's search and requests
    g.run(ME + "Relay")
    g.run(ME + "ChooserFilm")  # #3222
    g.run(ME + "CaptionTick")
    g.run(ME + "RemoteShow")  # #3013
    g.run(ME + "Frame", Dt=pp.out(tick, "DeltaSeconds"))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    e = side(g)
    input_edge(e, pad_input.key(e, pc, "E", "IsInputKeyDown"), "PowerHeld", MODE["power"])  # #2818: or the pad's X
    wheel = side(g)
    # The wheel sends a pulse rather than a held key. Process each pulse once.
    # #2818: the pad's D-pad down is a wheel notch (pad_input.PAD), the next programme
    up = wheel.op("BooleanOR", A=wheel.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="MouseScrollUp"),
                  B=wheel.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=pad_input.PAD["MouseScrollUp"]))
    down = wheel.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="MouseScrollDown")
    input_edge(wheel, wheel.op("BooleanOR", A=up, B=down), "WheelPulse",
               wheel.op("SelectInt", A=MODE["previous"], B=MODE["next"], bPickA=down))
    click = side(g)
    input_edge(click, pad_input.key(click, pc, "LeftMouseButton", "IsInputKeyDown"), "ClickHeld", MODE["remote"], True)  # RT
    input_edge(g, pad_input.key(g, pc, "RightMouseButton", "IsInputKeyDown"), "AltHeld", MODE["remotePower"], True)  # LT
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


def vec(v):
    return u.Vector(v.x, v.y, v.z)


def tv_sets(available, contract):
    """{id: (root, parts, screen part, housing part)} matched to the contract's TVs by the screen's plan position."""
    roots = [a for a in available if any(str(t).startswith("furn_tv_") and "__" not in str(t) for t in a.tags)]
    found = {}
    for root in roots:
        name = next(str(t) for t in root.tags if str(t).startswith("furn_tv_"))
        parts = [a for a in available if "parent:" + name in map(str, a.tags)]
        screens = [a for a in parts if isinstance(a, u.StaticMeshActor) and any(
            patio.binding_source(a.static_mesh_component, i).get_name() == patio.SCREEN_MATERIAL
            for i in range(a.static_mesh_component.get_num_materials()))]
        housings = [a for a in parts if isinstance(a, u.StaticMeshActor) and any(
            patio.binding_source(a.static_mesh_component, i).get_name() == HOUSING_MATERIAL
            for i in range(a.static_mesh_component.get_num_materials()))]
        if len(screens) != 1 or not housings:
            raise RuntimeError(f"{name}: expected one screen and a housing, found {len(screens)}, {len(housings)}")
        centre, _ = screens[0].get_actor_bounds(False)
        tv = min(contract["tvs"], key=lambda t: (t["unrealXY"][0] - centre.x) ** 2 + (t["unrealXY"][1] - centre.y) ** 2)
        if (tv["unrealXY"][0] - centre.x) ** 2 + (tv["unrealXY"][1] - centre.y) ** 2 > 30 ** 2 or tv["id"] in found:
            raise RuntimeError(f"{name}: no single web TV at {centre}")
        housing = max(housings, key=lambda a: a.get_actor_bounds(False)[1].z)
        found[tv["id"]] = (root, parts, screens[0], housing)
    missing = {t["id"] for t in contract["tvs"]} - set(found)
    if missing:
        raise RuntimeError(f"The imported L1007 lacks the TVs {sorted(missing)}")
    return found


def ambilight_spots(tv, screen, housing):
    """(name, location, rotation) of the set's Ambilight spots: behind the housing, aimed 45 degrees out from the wall."""
    centre, _ = screen.get_actor_bounds(False)
    back, extent = housing.get_actor_bounds(False)
    front = u.Vector(centre.x - back.x, centre.y - back.y, 0).normal()
    across = u.Vector(-front.y, front.x, 0)
    depth = abs(front.x) * extent.x + abs(front.y) * extent.y
    base = u.Vector(centre.x, centre.y, centre.z) - front * ((centre - back).dot(front) + depth + AMBILIGHT["behind"])
    half_w, half_h = tv["w"] * 50 - AMBILIGHT["inset"], tv["h"] * 50 - AMBILIGHT["inset"]
    spots = []
    for name, sx, sz in SIDES:
        out = across * sx + u.Vector(0, 0, sz)
        location = base + across * (sx * half_w) + u.Vector(0, 0, sz * half_h)
        aim = (out - front).normal()
        spots.append((name, location, u.MathLibrary.make_rot_from_x(aim)))
    return spots


def caption_place(screen, housing):
    """#2688: where the set's caption stands: low on the screen, just in front of it, facing the room like the screen."""
    centre, extent = screen.get_actor_bounds(False)
    back, _ = housing.get_actor_bounds(False)
    front = u.Vector(centre.x - back.x, centre.y - back.y, 0).normal()
    return centre + front * CAPTION["out"] - u.Vector(0, 0, extent.z - CAPTION["above"]), u.MathLibrary.make_rot_from_x(front)


def caption_actor(actors, tv, screen, housing, root, tag):
    """#2688: the white line on the screen (TextRender reads along its +X)."""
    location, rotation = caption_place(screen, housing)
    text = actors.spawn_actor_from_class(u.TextRenderActor, location, rotation)
    text.set_actor_label(f"L1007 TV caption {tv['id']}")
    text.tags = [u.Name(CAPTION_TAG), u.Name(tag)]
    comp = text.text_render
    comp.set_editor_properties({"horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_TOP,
                                "world_size": CAPTION["size"], "text_render_color": u.Color(240, 240, 240, 255)})
    sign_font.use(comp)
    comp.set_editor_property("text", "")
    text.attach_to_actor(root, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    return text


def material_slot(actors, key, what):
    """#3013: the one (StaticMeshComponent, slot) among `actors` whose imported source material is `key`."""
    found = []
    for actor in actors:
        for face in actor.get_components_by_class(u.StaticMeshComponent):
            if not face.static_mesh:
                continue
            for slot in range(face.get_num_materials()):
                source = patio.binding_source(face, slot)
                if source and source.get_name() == key:
                    found.append((face, slot))
    if len(found) != 1:
        raise RuntimeError(f"{what}: expected one {key} slot, found {len(found)}")
    return found[0]


def remote_led(available, tag):
    """#3013: the remote's LED slot: on the carried remote or a part attached to it."""
    roots = [a for a in available if a.actor_has_tag(tag)]
    parts = set()
    for root in roots:
        parts.add(root)
        parts.update(root.get_attached_actors(recursively_include_attached_actors=True)
                     if hasattr(root, "get_attached_actors") else [])
        parts.update(a for a in available if a.actor_has_tag("parent:" + tag))
    face, slot = material_slot(list(parts), REMOTE_LED_MATERIAL, "the TV remote")
    names = {str(n) for n in MEL.get_vector_parameter_names(face.get_material(slot))}
    if "EmissiveFactor" not in names:
        raise RuntimeError(f"The TV remote's LED material has no EmissiveFactor ({sorted(names)})")
    return face, slot


def install(check):
    stamp = signature()
    contract = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    measured = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    remote = tv_hand.remote_tag(measured["interaction"]["carry"]["items"])
    playback = playback_material(stamp, check)
    sounds = tv_audio.build(PROJECT, check)  # #3013
    cls = control_class(stamp, check, contract)
    loader = u.EditorLoadingAndSavingUtils
    world = loader.load_map(patio.LEVEL)
    if not world:
        raise RuntimeError("Build the actual L1007 interaction map first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    available = list(actors.get_all_level_actors())
    sets = tv_sets(available, contract)
    remote_face, remote_slot = remote_led(available, remote)
    table = find(TABLE_ASSET)
    if table is None:
        if check:
            raise RuntimeError("Missing " + TABLE_ASSET)
        table = create(TABLE_ASSET, u.StringTable, u.StringTableFactory())
        save(table, stamp)
    changed = False
    for tv in contract["tvs"]:
        root, parts, screen, housing = sets[tv["id"]]
        face = screen.static_mesh_component
        slot, = (i for i in range(face.get_num_materials())
                 if patio.binding_source(face, i).get_name() == patio.SCREEN_MATERIAL)
        off = face.get_material(slot)
        if tv["id"] == "lounge" and off.get_path_name().split(".")[0] != patio.SCREEN_COPY:
            raise RuntimeError("The living-room TV must keep the original patio-corrected standby material")
        if off == playback or isinstance(off, u.MaterialInstanceDynamic):
            raise RuntimeError(f"{tv['id']}: the saved screen must show its standby material")
        tag = ACTOR_TAG if tv["id"] == "lounge" else "tv:" + tv["id"]
        light_tag = f"{LIGHT_TAG}:{tv['id']}"
        spots = ambilight_spots(tv, screen, housing)
        bindings = {"Screen": face, "ScreenSlot": slot, "OffMaterial": off, "PlaybackMaterial": playback,
                    "Parts": parts, "TvId": u.Name(tv["id"]), "RemoteTag": u.Name(remote), "Fps": float(tv["fps"]),
                    "Width": float(tv["px"][0]), "Height": float(tv["px"][1]), "TableAsset": table,
                    "TableId": u.StringTableLibrary.get_table_id(table), "ScreenName": tv_chooser.NAMES[tv["id"]]}
        led_face, led_slot = material_slot(parts, TV_LED_MATERIAL, f"TV {tv['id']}")  # #3013
        owns = tv["id"] == "lounge"
        bindings.update({"Led": led_face, "LedSlot": led_slot, "OwnsRemote": owns,
                         "RemoteLed": remote_face if owns else None, "RemoteLedSlot": remote_slot if owns else 0,
                         "ClickOnSound": sounds["ClickOn"], "ClickOffSound": sounds["ClickOff"],
                         "StaticSound": sounds["Static"], "RemoteClickSound": sounds["RemoteClick"]})
        existing = [a for a in available if a.actor_has_tag(tag) and not a.actor_has_tag(LIGHT_TAG) and not a.actor_has_tag(CAPTION_TAG)]
        old_lights = [a for a in available if a.actor_has_tag(light_tag)]
        caption_tag = f"{CAPTION_TAG}:{tv['id']}"
        old_captions = [a for a in available if a.actor_has_tag(caption_tag)]

        def same(actor):
            for name, value in bindings.items():
                have = actor.get_editor_property(name)
                if name == "Parts":
                    if sorted(a.get_name() for a in have) != sorted(a.get_name() for a in value):
                        return False
                elif have != value:
                    return False
            held = actor.get_editor_property("Lights")
            caption = actor.get_editor_property("Caption")
            return (len(held) == len(SIDES) and len(old_lights) == len(SIDES)
                    and all(light.get_owner().get_attach_parent_actor() == root for light in held)
                    and len(old_captions) == 1 and caption is not None and caption.get_owner() == old_captions[0]
                    and (old_captions[0].get_actor_location() - caption_place(screen, housing)[0]).length() < 0.1
                    and caption.get_editor_property("world_size") == CAPTION["size"])
        if len(existing) == 1 and existing[0].get_class() == cls and same(existing[0]):
            continue
        if check:
            raise RuntimeError(f"The saved L1007 TV {tv['id']} must reference its exact screen, parts and Ambilight")
        for actor in existing + old_lights + old_captions:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the stale TV controller " + tv["id"])
        made = []
        for name, location, rotation in spots:
            light = actors.spawn_actor_from_class(u.SpotLight, location, rotation)
            light.set_actor_label(f"L1007 TV Ambilight {tv['id']} {name}")
            light.tags = [u.Name(LIGHT_TAG), u.Name(light_tag)]
            comp = light.spot_light_component
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            comp.set_editor_properties({
                "intensity_units": u.LightUnits.CANDELAS, "intensity": AMBILIGHT["candela"],
                "attenuation_radius": AMBILIGHT["radius"], "inner_cone_angle": AMBILIGHT["inner"],
                "outer_cone_angle": AMBILIGHT["outer"], "source_radius": AMBILIGHT["source"], "cast_shadows": False})
            comp.set_visibility(False)
            # (moved with the set: #2647 lets the TV bench and its TV be rearranged)
            light.attach_to_actor(root, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD,
                                  u.AttachmentRule.KEEP_WORLD, False)
            made.append(comp)
        caption = caption_actor(actors, tv, screen, housing, root, caption_tag)
        actor = actors.spawn_actor_from_class(cls, screen.get_actor_location())
        if not actor:
            raise RuntimeError("Could not spawn the L1007 TV controller " + tv["id"])
        actor.set_actor_label("L1007 television " + tv["id"])
        actor.tags = [u.Name(tag)]
        actor.set_editor_properties({**bindings, "Lights": made, "Caption": caption.text_render})
        changed = True
    if changed and not loader.save_map(world, patio.LEVEL):
        raise RuntimeError("Could not save the L1007 TV controller bindings")
    if check:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER, patio.LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        dependencies = {str(item) for item in registry.get_dependencies(patio.LEVEL, hard) or []}
        if not {CONTROLLER, PLAYBACK, patio.SCREEN_COPY, TABLE_ASSET} <= dependencies:
            raise RuntimeError("The L1007 interaction map must cook the controller, playback shader and standby material")
    u.log(f"LUNDEN_HOME_TV_OK sets={','.join(sorted(sets))} programmes={len(contract['programmes'])} "
          f"check={check} changed={changed}")


if __name__ == "__main__":
    install("--check" in sys.argv[1:])
