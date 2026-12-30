"""Build the three smart speakers (#2354, src/nest.js Nests): the smart display on the kitchen window board and the two
round speakers in their wall mounts.

    run-python.ps1 tools/unreal-engine/python/build_nest.py [--force] [--check]

Inputs: tools/unreal-engine/nest-contract.json (nest-contract.mjs: the web's lines, sounds, Swedish pieces, timing and
the three speakers' faces and boxes) and textures/miele.jpg. Everything written is generated (Content/Lunden/Generated/
Nest, ignored by Git):

  SW_LundenNest<kind>   sfx.nest's wake chime, fanfare, drum roll and boop, baked into mono waves
  WBP_LundenNestHub     the display: clock, date and weather word, Miele's photo now and then, the caption card with the
                        four pulsing dots while it talks
  WBP_LundenNestDots    a round speaker's four white dots
  WBP_LundenNestBubble  its words over it
  WBP_LundenNestLine    the aim line at the bottom of the screen
  M_LundenNestScreen    the display's unlit picture, independent of the eye adaptation
  M_LundenNestDots      the same, translucent, for the dots
  BP_LundenNest         one actor per speaker in Level_Nest (world-levels.json, sync-import.ps1). E on an aimed speaker
                        wakes it: chime, then a random answer never the same twice in a row (the game's time, date and
                        weather, the coffee, where it stands, the web's lines, or a sound), the dots pulsing, the words on
                        the display or over the speaker; the other speakers fall silent. A power cut hushes them and
                        blacks the display. Each speaker counts once in the statistics (`nest`), and the SYMFONISK music
                        ducks while one talks within 6 m of it (build_sonos.py).

                        Aimed, its line is the web's choice menu (nest_modes.py): Prata, Ljuslägen …, Myslägen … and
                        Avsluta ljusläget; E runs the marked row, 1-4 a row and the wheel moves the mark. The light modes
                        switch the room switches and small lamps and hold them against the dusk; the disco recolours the
                        small lamps on the beat and asks BP_LundenSonos for its music (src/lightmodes.js).

Not the web: no speech (the engine has no Swedish voice), so the words are only shown.
Ends with LUNDEN_NEST_OK.
"""

import hashlib
import json
import math
from pathlib import Path
import random
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pad_input  # noqa: E402
import player_parts as pp  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
import asset_reuse  # noqa: E402
import lift_audio  # noqa: E402
import nest_modes  # noqa: E402
import plain_words  # noqa: E402
from plain_words import plain  # noqa: E402
import storage_audio  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_interaction import visibility_pick  # noqa: E402
from build_pilot_doors import blueprint  # noqa: E402
from build_stats import cat, local, lget, lset  # noqa: E402
from tap_audio import EFFECTS as EFFECTS_CLASS  # noqa: E402

FOLDER = "/Game/Lunden/Generated/Nest"
PATH = FOLDER + "/BP_LundenNest"
LEVEL = FOLDER + "/Level_Nest"
HUB = FOLDER + "/WBP_LundenNestHub"
DOTS = FOLDER + "/WBP_LundenNestDots"
BUBBLE = FOLDER + "/WBP_LundenNestBubble"
LINE = FOLDER + "/WBP_LundenNestLine"
MATERIAL = FOLDER + "/M_LundenNestScreen"
DOTS_MATERIAL = FOLDER + "/M_LundenNestDots"
PHOTO = FOLDER + "/T_LundenNestPhoto"
ME = pp.class_path(PATH) + ":"
UMG = "/Script/UMG."
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/nest-contract.json"
DISK = PROJECT / "Content" / FOLDER.removeprefix("/Game/")
STAMP = DISK / "nest-stamp.json"
TAG = "lunden:nest"
BODY = "nest-speaker:"  # + the speaker's index: the box the view ray meets
STATS = "/Game/Lunden/Stats/BPC_LundenStats"  # (only its BumpThing)
SKY = "/Game/Lunden/Lighting/BP_LundenSky"
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
ARR = "KismetArrayLibrary:"
STR = "KismetStringLibrary:"
REACH = 220.0  # cm: HOLD.reach (main.js raycaster.far)
SHARP = 2  # widget pixels per web canvas pixel
SOUND_KINDS = ("wake", "fanfare", "drumroll", "boop")
DYNAMIC = ("time", "date", "weather", "coffee", "where")  # nest.js answers(): after LINES and SOUNDS
DYNAMIC_WEIGHTS = (4.0, 3.0, 4.0, 4.0, 1.0)
PHRASES = ("", "fem över ", "tio över ", "kvart över ", "tjugo över ", "fem i halv ", "halv ", "fem över halv ",
           "tjugo i ", "kvart i ", "tio i ", "fem i ")  # timePhrase's words by the nearest five minutes


def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def colour(rgb, a=1.0):
    return u.LinearColor(srgb(rgb >> 16 & 255), srgb(rgb >> 8 & 255), srgb(rgb & 255), a)


def web(p):
    """Web metres (x, up, z) as Unreal centimetres."""
    return u.Vector(100 * p[0], 100 * p[2], 100 * p[1])


# the sounds ------------------------------------------------------------------------------------------------------------

def wave_tone(mix, start, duration, first, gain, shape):
    """audio.js tone() with a sawtooth or square oscillator (not band-limited)."""
    offset, phase = round(start * lift_audio.SAMPLE_RATE), 0.0
    for i in range(min(round(duration * lift_audio.SAMPLE_RATE), len(mix.out) - offset)):
        turn = (phase / math.tau) % 1.0
        value = 2 * turn - 1 if shape == "sawtooth" else (1.0 if turn < .5 else -1.0)
        mix.out[offset + i] += value * gain * (0.0001 / gain) ** (i / lift_audio.SAMPLE_RATE / duration)
        phase += math.tau * first / lift_audio.SAMPLE_RATE


def bake(kind):
    """sfx.nest(pos, kind) through out(pos, 0.8)."""
    if kind == "wake":
        m = lift_audio.Mix(0.55, 2354)
        m.tone(0, 0.25, 659, gain=0.08)
        m.tone(0.13, 0.4, 988, gain=0.08)
    elif kind == "fanfare":
        m = lift_audio.Mix(1.7, 2355)
        for f, at, length in ((523, 0, .14), (523, .15, .14), (523, .3, .14), (659, .45, .3), (523, .78, .16), (784, .96, .7)):
            wave_tone(m, at, length, f, 0.05, "sawtooth")
            wave_tone(m, at, length, 2 * f, 0.015, "square")
    elif kind == "drumroll":
        m = lift_audio.Mix(2.15, 2356)
        for i in range(34):
            m.noise(i * 0.045, 0.06, "bandpass", 1700, 0.7, 0.12 + 0.25 * (i / 34))
        m.noise(1.6, 0.5, "highpass", 5000, gain=0.35)
        m.tone(1.6, 0.25, 150, 50, 0.6)
    else:
        m = lift_audio.Mix(0.25, 2357)
        m.tone(0, 0.22, 520, 260, 0.12)
    return [max(-1.0, min(1.0, v * 0.8)) for v in m.out]


def import_file(source, name):
    task = u.AssetImportTask()
    for k, v in {"filename": str(source), "destination_path": FOLDER, "destination_name": name, "automated": True,
                 "replace_existing": True}.items():
        task.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return u.load_asset(f"{FOLDER}/{name}")


def sounds():
    storage_audio.build(PROJECT)
    effects = u.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    attenuation = u.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = PROJECT / "Saved" / "LundenNestAudio"
    staging.mkdir(parents=True, exist_ok=True)
    waves = []
    for kind in SOUND_KINDS:
        name = "SW_LundenNest" + kind.capitalize()
        source = staging / (name + ".wav")
        lift_audio.write(source, bake(kind))
        sound = import_file(source, name)
        if not isinstance(sound, u.SoundWave):
            raise RuntimeError(f"Could not import {source}")
        sound.set_editor_property("sound_class_object", effects)
        sound.set_editor_property("attenuation_settings", attenuation)
        save(sound)
        waves.append(sound)
    return waves


def photo(contract):
    texture = import_file(REPO / contract["photo"], PHOTO.rsplit("/", 1)[1])
    if not isinstance(texture, u.Texture2D):
        raise RuntimeError(f"Could not import {contract['photo']}")
    save(texture)
    return texture


def screen_material(path=MATERIAL, translucent=False):
    """As the car's screen (build_car_radio.py): the widget's picture, unlit, the same at every eye adaptation.
    `translucent`: with the picture's alpha, for the round speakers' lit dots (white, not exposed like a surface)."""
    m = asset_reuse.fresh_material(path)
    if translucent:
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    lib = u.MaterialEditingLibrary
    picture = lib.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -500, 0)
    picture.set_editor_property("parameter_name", "SlateUI")
    picture.set_editor_property("texture", u.load_asset("/Engine/EngineResources/DefaultTexture"))
    steady = lib.create_material_expression(m, u.MaterialExpressionMultiply, -100, 0)
    lib.connect_material_expressions(picture, "RGB", steady, "A")
    lib.connect_material_expressions(lib.create_material_expression(m, u.MaterialExpressionEyeAdaptationInverse, -300, 200),
                                     "", steady, "B")
    lib.connect_material_property(steady, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    if translucent:  # (the widget's render opacity is in its picture's alpha)
        lib.connect_material_property(picture, "A", u.MaterialProperty.MP_OPACITY)
    lib.recompile_material(m)
    save(m)
    return m


# the widgets -----------------------------------------------------------------------------------------------------------

def widget_base(path):
    bp = ensure_asset(path, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    find = u.EditorUtilityLibrary.find_source_widget_by_name
    return bp, find, u.EditorUtilityLibrary.add_source_widget


def put(widget, x, y, wide, high, align=(0, 0), anchor=(0, 0)):
    slot = widget.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(*anchor), maximum=u.Vector2D(*anchor)))
    slot.set_alignment(u.Vector2D(*align))
    slot.set_position(u.Vector2D(x, y))
    slot.set_size(u.Vector2D(wide, high))


def flat(border, tint, radius=0):
    brush = u.SlateBrush()
    brush.set_editor_property("draw_as", u.SlateBrushDrawType.ROUNDED_BOX if radius else u.SlateBrushDrawType.IMAGE)
    if radius:
        outline = brush.get_editor_property("outline_settings")
        outline.set_editor_property("corner_radii", u.Vector4(radius, radius, radius, radius))
        outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.FIXED_RADIUS)
        brush.set_editor_property("outline_settings", outline)
    border.set_brush(brush)
    border.set_brush_color(tint)


def letters(block, size, tint, bold=False, justify=u.TextJustify.LEFT, wrap=0):
    font = block.get_editor_property("font")
    font.set_editor_property("size", round(size * 72 / 96))
    font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
    block.set_editor_property("font", font)
    block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=tint))
    block.set_editor_property("justification", justify)
    if wrap:
        block.set_editor_property("wrap_text_at", float(wrap))


def graph_for(bp, name, inputs_):
    """A function on a widget, rebuilt in place when the widget tree is kept."""
    if pp.BP.find_graph(bp, name):
        pp.BP.remove_function_graph(bp, name)
    pp.BP.compile_blueprint(bp)
    return pp.function(bp, name, inputs_)


def set_text(g, name, source):
    block = g.pure(UMG + "ContentWidget:GetContent", g.get(name))
    label = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=source))


def show(g, name, on):
    """Visibility of `name` by the Bool pin `on` (an enum pin: one call per case)."""
    off = g.fork(g.branch(on), g.y + 300)
    g.run(UMG + "Widget:SetVisibility", g.get(name), InVisibility="SelfHitTestInvisible")
    off.run(UMG + "Widget:SetVisibility", off.get(name), InVisibility="Collapsed")
    merge(g, off.exec)


def merge(g, *execs):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


def boxed(add, bp, name, parent):
    """A live text: an InvalidationBox (a graph variable) holding the TextBlock."""
    box = add(bp, u.InvalidationBox, name, parent)
    box.set_editor_property("can_cache", False)
    return box, add(bp, u.TextBlock, name + "Text", name)


def holder(add, bp, find, name, parent="Root"):
    """A Border in an InvalidationBox `name` (a graph variable, which a Border is not)."""
    box = add(bp, u.InvalidationBox, name, parent)
    box.set_editor_property("can_cache", False)
    return box, add(bp, u.Border, name + "Fill", name)


def hub_widget(texture):
    bp, find, add = widget_base(HUB)
    w, h = 480 * SHARP, 280 * SHARP
    if not find(bp, "Root"):
        add(bp, u.CanvasPanel, "Root", "")
        ground = add(bp, u.Border, "Ground", "Root")
        put(ground, 0, 0, w, h)
        flat(ground, colour(0x26303f))

        def line(name, x, y, wide, size, tint, bold=False, justify=u.TextJustify.LEFT):
            box, block = boxed(add, bp, name, "Root")
            put(box, x * SHARP, y * SHARP, wide * SHARP, size * 1.4 * SHARP)
            letters(block, size * SHARP, tint, bold, justify)

        line("Clock", 30, 36, 330, 96, colour(0xffffff))
        line("Date", 34, 156, 330, 24, colour(0xd9dde3))
        line("Weather", 300, 150, 160, 22, colour(0xe6e9ed), justify=u.TextJustify.CENTER)
        picture = add(bp, u.InvalidationBox, "Photo", "Root")
        picture.set_editor_property("can_cache", False)
        put(picture, 0, 0, w, h)
        image = add(bp, u.Image, "PhotoImage", "Photo")
        image.set_brush_from_texture(texture)
        box, strip = holder(add, bp, find, "Strip")
        put(box, 0, (280 - 52) * SHARP, w, 52 * SHARP)
        flat(strip, u.LinearColor(0, 0, 0, .35))
        line("PhotoClock", 18, 240, 200, 30, colour(0xffffff), True)
        line("PhotoName", 262, 244, 200, 18, colour(0xffffff), justify=u.TextJustify.RIGHT)
        box, paper = holder(add, bp, find, "Card")
        put(box, 22 * SHARP, 62 * SHARP, (480 - 44) * SHARP, (280 - 84) * SHARP)
        flat(paper, colour(0xf6f4ef), 18 * SHARP)
        box, caption = boxed(add, bp, "Caption", "Root")
        put(box, 44 * SHARP, 76 * SHARP, (480 - 88) * SHARP, (280 - 106) * SHARP)
        letters(caption, 26 * SHARP, colour(0x1f2630), True, wrap=(480 - 88) * SHARP)
        for i in range(4):
            box, dot = holder(add, bp, find, f"Dot{i}")
            put(box, (240 + (i - 1.5) * 26) * SHARP - 8 * SHARP, 26 * SHARP, 16 * SHARP, 16 * SHARP)
            flat(dot, colour(0xffffff), 8 * SHARP)
    inputs_ = (("Clock", pp.STRING), ("Date", pp.STRING), ("Weather", pp.STRING), ("Caption", pp.STRING), ("Talking", pp.BOOL),
               ("Picture", pp.BOOL))
    g, p = graph_for(bp, "ShowHub", inputs_)
    for name, key in (("Clock", "Clock"), ("PhotoClock", "Clock"), ("Date", "Date"), ("Weather", "Weather")):
        set_text(g, name, p[key])
    set_text(g, "PhotoName", "Miele")
    set_text(g, "Caption", p["Caption"])
    photo_on = g.op("BooleanAND", A=p["Picture"], B=g.op("Not_PreBool", A=p["Talking"]))
    for name in ("Clock", "Date", "Weather"):
        show(g, name, g.op("Not_PreBool", A=g.op("BooleanOR", A=p["Talking"], B=photo_on)))
    for name in ("Photo", "Strip", "PhotoClock", "PhotoName"):
        show(g, name, photo_on)
    for name in ("Card", "Caption", "Dot0", "Dot1", "Dot2", "Dot3"):
        show(g, name, p["Talking"])
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def dots_widget():
    """Four 3.4 mm dots 11 mm apart (nestmini), 30 canvas px per cm."""
    bp, find, add = widget_base(DOTS)
    if not find(bp, "Root"):
        add(bp, u.CanvasPanel, "Root", "")
        for i in range(4):
            box, dot = holder(add, bp, find, f"Dot{i}")
            put(box, (66 + (i - 1.5) * 33) * SHARP, 15 * SHARP, 20 * SHARP, 20 * SHARP, (.5, .5))
            flat(dot, colour(0xffffff), 10 * SHARP)
    g, p = graph_for(bp, "ShowDots", [("A", pp.REAL), ("B", pp.REAL), ("C", pp.REAL), ("D", pp.REAL)])
    for i, key in enumerate("ABCD"):
        g.run(UMG + "Widget:SetRenderOpacity", g.get(f"Dot{i}"), InOpacity=p[key])
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def text_widget(path, name, bottom=None, justify=u.TextJustify.CENTER):
    """One centred line: the aim line `bottom` px over the screen's bottom edge, or (no `bottom`) a round speaker's words
    (.say.nest), whose root is the panel itself so the screen-space component takes its size."""
    bp, find, add = widget_base(path)
    if not find(bp, "Panel"):
        if bottom is None:
            frame = add(bp, u.Border, "Panel", "")
        else:
            add(bp, u.CanvasPanel, "Root", "")
            frame = add(bp, u.Border, "Panel", "Root")
            slot = frame.get_editor_property("slot")
            slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
            slot.set_alignment(u.Vector2D(.5, 1))
            slot.set_position(u.Vector2D(0, -bottom))
            slot.set_auto_size(True)
        frame.set_padding(u.Margin(14, 8, 14, 8))
        flat(frame, u.LinearColor(srgb(20), srgb(35), srgb(45), .86), 10)
        boxed(add, bp, "Words", "Panel")
    # #2354: the aim line is the choice menu (left-aligned rows); set on a kept widget too
    letters(find(bp, "WordsText"), 17, u.LinearColor(1, 1, 1, 1), justify=justify, wrap=340)
    g, p = graph_for(bp, name, [("Words", pp.STRING)])
    set_text(g, "Words", p["Words"])
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


# the Blueprint ---------------------------------------------------------------------------------------------------------

METHODS = ("Edge", "Str2", "Picture", "TimeWords", "DateLine", "DateWords", "WeatherText", "WeatherWord", "CoffeeText",
           "Allowed", "InputAllowed", "PadActive", "AnswerText", "Choose", "Hush", "Press", "Setup", "Aim", "Draw",
           "TickNest") + nest_modes.FUNCTIONS


def component(bp, name):
    sub, lib = u.get_engine_subsystem(u.SubobjectDataSubsystem), u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    for handle in handles:
        data = sub.k2_find_subobject_data_from_handle(handle)
        if str(lib.get_variable_name(data)) == name:
            return lib.get_object(data)
    made, why = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handles[0], new_class=u.WidgetComponent,
                                                              blueprint_context=bp))
    if not lib.is_handle_valid(made) or not sub.rename_subobject(made, u.Text(name)):
        raise RuntimeError(f"Could not add the component {name}: {why}")
    return lib.get_object(sub.k2_find_subobject_data_from_handle(made))


def concat(g, *parts):
    return cat(g, *parts)


def two(g, number):
    """Zero-padded two digits (hhmm)."""
    zero = g.op("SelectString", A="0", B="", bPickA=g.op("Less_IntInt", A=number, B=10))
    return concat(g, zero, g.pure(STR + "Conv_IntToString", InInt=number))


def text_graphs(bp, c):
    t = c["texts"]
    # timePhrase(hour): the time in words to the nearest five minutes
    g, p = pp.function(bp, "TimeWords", [("Hour", pp.REAL)], [("Words", pp.STRING)])
    total = g.op("Percent_IntInt", A=g.op("Round", A=g.op("Multiply_DoubleDouble", A=p["Hour"], B=60.0)), B=1440)
    local(g, "Minutes", pp.INT)
    lset(g, "Minutes", total)
    near = g.op("Multiply_IntInt", A=g.op("Round", A=g.op("Divide_DoubleDouble",
                A=g.op("Conv_IntToDouble", InInt=lget(g, "Minutes")), B=5.0)), B=5)
    local(g, "Rounded", pp.INT)
    lset(g, "Rounded", near)
    h = g.op("Percent_IntInt", A=g.op("Divide_IntInt", A=lget(g, "Rounded"), B=60), B=24)
    slot = g.op("Divide_IntInt", A=g.op("Percent_IntInt", A=lget(g, "Rounded"), B=60), B=5)
    later = g.op("GreaterEqual_IntInt", A=slot, B=5)
    said = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=h, B=g.op("SelectInt", A=1, B=0, bPickA=later)), B=24)
    words = concat(g, g.item(g.get("Phrases"), slot), g.item(g.get("Hours"), g.op("Percent_IntInt", A=said, B=12)))
    part = "på kvällen"
    for limit, name in ((18, "på eftermiddagen"), (12, "på förmiddagen"), (10, "på morgonen"), (5, "på natten")):
        part = g.op("SelectString", A=name, B=part, bPickA=g.op("Less_IntInt", A=said, B=limit))
    about = g.op("SelectString", A="ungefär ", B="", bPickA=g.op("NotEqual_IntInt", A=lget(g, "Rounded"), B=lget(g, "Minutes")))
    g.ret(Words=concat(g, about, words, " ", part))

    g, p = pp.function(bp, "DateLine", [("Year", pp.INT), ("Month", pp.INT), ("Day", pp.INT)],
                       [("Line", pp.STRING), ("Short", pp.STRING)])
    stamp = g.op("MakeDateTime", Year=p["Year"], Month=p["Month"], Day=p["Day"])
    span = g.op("Subtract_DateTimeDateTime", A=stamp, B=g.op("FromUnixTimestamp", UnixTime=0))
    days = g.op("GetDays", A=span)
    weekday = g.item(g.get("Weekdays"), g.op("Percent_IntInt", A=g.op("Add_IntInt", A=days, B=4), B=7))  # (0 = söndag)
    month = g.item(g.get("Months"), g.op("Subtract_IntInt", A=p["Month"], B=1))
    day = g.pure(STR + "Conv_IntToString", InInt=p["Day"])
    december = g.op("EqualEqual_IntInt", A=p["Month"], B=12)
    eve = g.op("BooleanAND", A=december, B=g.op("EqualEqual_IntInt", A=p["Day"], B=24))
    before = g.op("BooleanAND", A=december, B=g.op("Less_IntInt", A=p["Day"], B=24))
    count = concat(g, " ", g.pure(STR + "Conv_IntToString", InInt=g.op("Subtract_IntInt", A=24, B=p["Day"])), t["countdown"])
    extra = g.op("SelectString", A=t["christmas"], B=g.op("SelectString", A=count, B="", bPickA=before), bPickA=eve)
    g.ret(Line=concat(g, t["date"][0], weekday, t["date"][1], day, " ", month, t["date"][2], extra),
          Short=concat(g, weekday, " ", day, " ", month))

    # weatherLine / weatherNow from BP_LundenSky: the web's weather.rain is the intensity of whatever falls
    sky = u.load_class(None, pp.class_path(SKY))
    g, p = pp.function(bp, "WeatherText", [], [("Line", pp.STRING), ("Word", pp.STRING)])
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=sky.get_path_name())
    g.branch(inputs.valid(g, found))
    typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), sky)
    get = lambda name: g.get(name, pp.class_path(SKY), typed)  # noqa: E731
    falls = g.op("FMax", A=get("Rain"), B=get("Snow"))
    wet = g.op("Greater_DoubleDouble", A=falls, B=0.15)
    hail = g.op("BooleanAND", A=get("Hail"), B=g.op("Greater_DoubleDouble", A=falls, B=0.0))
    storm = g.op("BooleanAND", A=get("Storm"), B=wet)
    snow = g.op("Greater_DoubleDouble", A=get("Snow"), B=0.15)
    night = g.op("Less_DoubleDouble", A=get("Daylight"), B=0.15)
    cloudy = g.op("Greater_DoubleDouble", A=get("WeatherOvercast"), B=0.4)
    line = g.op("SelectString", A=t["cloudy"], B=t["dry"], bPickA=cloudy)
    line = g.op("SelectString", A=t["night"], B=line, bPickA=night)
    line = g.op("SelectString", A=t["rain"], B=line, bPickA=wet)
    line = g.op("SelectString", A=t["hail"], B=line, bPickA=g.op("BooleanAND", A=wet, B=hail))
    line = g.op("SelectString", A=t["snow"], B=line, bPickA=snow)
    line = g.op("SelectString", A=t["storm"], B=line, bPickA=storm)
    word = g.op("SelectString", A="Klart", B="Sol", bPickA=night)
    word = g.op("SelectString", A="Molnigt", B=word, bPickA=cloudy)
    word = g.op("SelectString", A="Regn", B=word, bPickA=wet)
    word = g.op("SelectString", A="Hagel", B=word, bPickA=g.op("BooleanAND", A=wet, B=hail))
    word = g.op("SelectString", A="Snö", B=word, bPickA=snow)
    word = g.op("SelectString", A="Åska", B=word, bPickA=storm)
    g.ret(Line=line, Word=word)

    # the Moccamaster: brewing, or coffee in the jug on its plate
    coffee = u.load_class(None, pp.class_path(COFFEE))
    g, _ = pp.function(bp, "CoffeeText", [], [("Line", pp.STRING)])
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=coffee.get_path_name())
    none = g.branch(inputs.valid(g, found))
    typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee)
    get = lambda name: g.get(name, pp.class_path(COFFEE), typed)  # noqa: E731
    boiling = g.branch(get("Brewing"))
    g.ret(Line=t["brewing"])
    g = g.fork(boiling, 500)
    position = g.pure("Actor:K2_GetActorLocation", target=get("Jug"))
    home = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=position, V2=get("JugHome")), B=1.0)
    ready = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=get("JugCoffee"), B=0.2), B=home)
    g.ret(Line=g.op("SelectString", A=t["coffee"], B="", bPickA=ready))
    g.fork(none, 900).ret(Line="")


def choose_graphs(bp, c):
    t = c["texts"]
    statics = len(c["lines"]) + len(c["sounds"])
    g, p = pp.function(bp, "AnswerText", [("Index", pp.INT)], [("Words", pp.STRING)])
    offset = g.op("Subtract_IntInt", A=p["Index"], B=statics)
    local(g, "Said", pp.STRING)
    lset(g, "Said", g.item(g.get("Texts"), p["Index"]))
    dynamic = g.fork(g.branch(g.op("Less_IntInt", A=p["Index"], B=statics)), g.y + 500)
    g.ret(Words=lget(g, "Said"))
    d = dynamic
    sky = u.load_class(None, pp.class_path(SKY))
    found = d.pure("GameplayStatics:GetActorOfClass", ActorClass=sky.get_path_name())
    d.branch(inputs.valid(d, found))
    typed = d.cast(found, ["CastToActor"], u.Actor.static_class(), sky)
    get = lambda name: d.get(name, pp.class_path(SKY), typed)  # noqa: E731
    time = concat(d, t["time"][0], d.pure(ME + "TimeWords", Hour=get("Hour"), result="Words"), t["time"][1])
    date = d.pure(ME + "DateLine", Year=get("Year"), Month=get("Month"), Day=get("Day"), result="Line")
    weather = d.pure(ME + "WeatherText", result="Line")
    coffee = d.pure(ME + "CoffeeText", result="Line")
    where = concat(d, t["where"][0], d.get("Room"), t["where"][1])
    words = where
    for i, value in reversed(list(enumerate((time, date, weather, coffee)))):
        words = d.op("SelectString", A=value, B=words, bPickA=d.op("EqualEqual_IntInt", A=offset, B=i))
    d.ret(Words=words)

    # choose(): weighted over every answer possible now, never the one given last (Force: the tests' and `&nest=` key)
    g, _ = pp.function(bp, "Choose", [], [("Index", pp.INT)])
    brew = g.pure(ME + "CoffeeText", result="Line")
    weights = g.get("Weights")
    for i, value in ((3, g.op("SelectFloat", A=4.0, B=0.0, bPickA=g.pure(STR + "NotEqual_StrStr", A=brew, B=""))),
                     (4, g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.pure(STR + "NotEqual_StrStr", A=g.get("Room"), B="")))):
        g.run(ARR + "Array_Set", TargetArray=weights, Index=statics + i, Item=value, bSizeToFit=False)
    forced = g.branch(g.pure(STR + "NotEqual_StrStr", A=g.get("Force"), B=""))
    g.ret(Index=g.pure(ARR + "Array_Find", TargetArray=g.get("Keys"), ItemToFind=g.get("Force")))
    free = g.fork(forced, 700)
    free.set("Total", 0.0)
    key, i, done = free.loop(free.get("Keys"))
    free.branch(free.pure(STR + "NotEqual_StrStr", A=key, B=free.get("Last")))
    free.set("Total", free.op("Add_DoubleDouble", A=free.get("Total"), B=free.item(free.get("Weights"), i)))
    pick = free.fork(done, 1100)
    pick.set("Roll", pick.op("RandomFloatInRange", Min=0.0, Max=pick.get("Total")))
    pick.set("Picked", -1)
    key, i, done = pick.loop(pick.get("Keys"))
    weight = pick.item(pick.get("Weights"), i)
    pick.branch(pick.op("BooleanAND", A=pick.pure(STR + "NotEqual_StrStr", A=key, B=pick.get("Last")),
                        B=pick.op("Greater_DoubleDouble", A=weight, B=0.0)))
    pick.set("Roll", pick.op("Subtract_DoubleDouble", A=pick.get("Roll"), B=weight))
    pick.branch(pick.op("BooleanAND", A=pick.op("LessEqual_DoubleDouble", A=pick.get("Roll"), B=0.0),
                        B=pick.op("Less_IntInt", A=pick.get("Picked"), B=0)))
    pick.set("Picked", i)
    tail = pick.fork(done, 1500)
    tail.ret(Index=tail.op("Max", A=tail.get("Picked"), B=0))


def play(g, kind):
    """sfx.nest at the speaker, through the walls and doors (#2335)."""
    import room_audio
    g.run(room_audio.PLAY, Sound=g.item(g.get("Waves"), kind), Location=g.get("FaceAt"))


def press_graphs(bp, c):
    g, _ = pp.function(bp, "Hush")
    g.set("ChimeT", 0.0)
    g.set("TalkT", 0.0)
    g.set("Talking", False)

    g, _ = pp.function(bp, "Press")
    others = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=pp.class_path(PATH), result="OutActors")
    other, _, done = g.loop(others)
    typed = g.cast(other, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(PATH)))
    g.run(ME + "Hush", target=typed)
    g = g.fork(done, 700)
    index = g.pure(ME + "Choose", result="Index")
    g.set("Picked", index)
    picked = g.get("Picked")
    g.set("Last", g.item(g.get("Keys"), picked))
    g.set("Answer", g.pure(ME + "AnswerText", Index=picked, result="Words"))
    g.set("Kind", g.item(g.get("Kinds"), picked))
    g.set("Force", "")
    g.set("ChimeT", float(c["chime"]))
    g.set("TalkT", 0.0)
    g.set("Presses", g.op("Add_IntInt", A=g.get("Presses"), B=1))
    play(g, 0)
    if u.load_class(None, pp.class_path(STATS)):
        pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        g.branch(inputs.valid(g, pc))
        found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(STATS))
        g.branch(inputs.valid(g, found))
        stats = pp.cast_component(g, found, STATS)
        g.run(pp.class_path(STATS) + ":BumpThing", stats, Key="nest", Id=g.get("SpeakerId"))


def setup_graphs(bp, c):
    # Setup: onto the speaker's own actor (rearranging carries it along), the widgets, the screen's place
    g, _ = pp.function(bp, "Setup")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=g.pure(STR + "Conv_StringToName", InString=g.get("SpeakerId")),
                   result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARR + "Array_Length", TargetArray=found), B=0))
    home = g.item(found, 0)
    g.run("Actor:K2_AttachToActor", ParentActor=home, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld")
    body = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=g.get("BodyTag"), result="OutActors")
    proxy, _, done = g.loop(body)
    g.run("Actor:K2_AttachToActor", proxy, ParentActor=home, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld")
    g = g.fork(done, 700)
    # #2354: the smart display keeps the light modes for all three (nest_modes.py)
    nests = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=pp.class_path(PATH), result="OutActors")
    other, _, done = g.loop(nests)
    typed = g.cast(other, ["CastToActor"], u.Actor.static_class(), bp.generated_class())
    g.branch(pp.out(g.node_of(ME + "HubFlag", target=typed), "Hub"))
    g.set("Keeper", typed)
    g = g.fork(done, 1100)
    pc = inputs.controller(g)
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(LINE))
    pp.feed(widget, "OwningPlayer", pc)
    g.step(widget)
    g.set("AimLine", pp.out(widget, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("AimLine"), ZOrder=2)
    g.run(UMG + "Widget:SetVisibility", g.get("AimLine"), InVisibility="Collapsed")
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("Screen"), NewLocation=g.get("FaceAt"),
          NewRotation=g.get("FaceRot"), bSweep=False, bTeleport=True)
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("Bubble"), NewLocation=g.get("BubbleAt"),
          NewRotation=g.get("FaceRot"), bSweep=False, bTeleport=True)
    bubble = g.named("UserInterface|CreateWidget")
    pp.feed(bubble, "Class", pp.class_path(BUBBLE))
    pp.feed(bubble, "OwningPlayer", pc)
    g.step(bubble)
    g.set("Words", pp.out(bubble, "ReturnValue"))
    g.run(UMG + "WidgetComponent:SetWidget", g.get("Bubble"), Widget=g.get("Words"))
    g.run("SceneComponent:SetVisibility", g.get("Bubble"), bNewVisibility=False)
    hub = g.fork(g.branch(g.get("IsHub")), g.y + 700)
    for chain, path, name in ((g, HUB, "Display"), (hub, DOTS, "Dots")):
        widget = chain.named("UserInterface|CreateWidget")
        pp.feed(widget, "Class", pp.class_path(path))
        pp.feed(widget, "OwningPlayer", pc)
        chain.step(widget)
        chain.set(name, pp.out(widget, "ReturnValue"))
        chain.run(UMG + "WidgetComponent:SetWidget", chain.get("Screen"), Widget=chain.get(name))
        chain.set("Ready", True)

    g, _ = pp.function(bp, "Aim", [], [("Aimed", pp.BOOL)])
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run(ARR + "Array_Add", TargetArray=ignored, NewItem=inputs.pawn(g))
    eye = inputs.eye(g)
    end = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorVector", A=inputs.forward(g),
                                                        B=g.op("MakeVector", X=REACH, Y=REACH, Z=REACH)))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye, End=end, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    miss = g.branch(inputs.valid(g, pp.out(hit, "HitActor")))
    g.ret(Aimed=g.pure("Actor:ActorHasTag", target=pp.out(hit, "HitActor"), Tag=g.get("BodyTag")))
    g.fork(miss, 500).ret(Aimed=False)


def draw_graph(bp, c):
    """Nests.draw / placeBubble: the display's clock or caption, the dots' pulse, the words over a round speaker."""
    g, p = pp.function(bp, "Draw", [("Powered", pp.BOOL)])
    talking = g.op("Greater_DoubleDouble", A=g.get("TalkT"), B=0.0)
    words_over = g.op("BooleanAND", A=g.op("BooleanAND", A=p["Powered"], B=talking), B=g.op("Not_PreBool", A=g.get("IsHub")))
    g.run("SceneComponent:SetVisibility", g.get("Bubble"), bNewVisibility=words_over)
    off = g.fork(g.branch(words_over), g.y + 300)
    bubble = g.cast(g.get("Words"), ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, pp.class_path(BUBBLE)))
    g.run(pp.class_path(BUBBLE) + ":ShowBubble", bubble, Words=g.get("Answer"))
    merge(g, off.exec)
    mini = g.fork(g.branch(g.get("IsHub")), g.y + 900)
    # the round speaker's dots: Wake x (the pulse while it talks)
    face = mini
    wake = face.get("Wake")
    clock = face.get("Clock")
    levels = []
    for i in range(4):
        phase = face.op("Subtract_DoubleDouble", A=face.op("Multiply_DoubleDouble", A=clock, B=7.0), B=0.9 * i)
        pulse = face.op("Add_DoubleDouble", A=0.45, B=face.op("Multiply_DoubleDouble", A=0.55, B=face.op(
            "Add_DoubleDouble", A=0.5, B=face.op("Multiply_DoubleDouble", A=0.5, B=face.op("Sin", A=phase)))))
        pulse = face.op("SelectFloat", A=pulse, B=1.0, bPickA=face.op("Greater_DoubleDouble", A=face.get("TalkT"), B=0.0))
        levels.append(face.op("Multiply_DoubleDouble", A=wake, B=pulse))
    dots = face.cast(face.get("Dots"), ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, pp.class_path(DOTS)))
    face.run(pp.class_path(DOTS) + ":ShowDots", dots, A=levels[0], B=levels[1], C=levels[2], D=levels[3])
    # the display
    s = g
    sky = u.load_class(None, pp.class_path(SKY))
    found = s.pure("GameplayStatics:GetActorOfClass", ActorClass=sky.get_path_name())
    s.branch(inputs.valid(s, found))
    typed = s.cast(found, ["CastToActor"], u.Actor.static_class(), sky)
    get = lambda name: s.get(name, pp.class_path(SKY), typed)  # noqa: E731
    display = s.cast(s.get("Display"), ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, pp.class_path(HUB)))
    total = s.op("FTrunc", A=s.op("Multiply_DoubleDouble", A=get("Hour"), B=60.0))
    clock_words = concat(s, two(s, s.op("Percent_IntInt", A=s.op("Divide_IntInt", A=total, B=60), B=24)), ":",
                         two(s, s.op("Percent_IntInt", A=total, B=60)))
    cycle = s.op("Percent_FloatFloat", A=s.get("Idle"), B=float(c["photoEvery"] + c["photoFor"]))
    picture = s.op("Greater_DoubleDouble", A=cycle, B=float(c["photoEvery"]))
    s.run(pp.class_path(HUB) + ":ShowHub", display, Clock=clock_words,
          Date=s.pure(ME + "DateLine", Year=get("Year"), Month=get("Month"), Day=get("Day"), result="Short"),
          Weather=s.pure(ME + "WeatherText", result="Word"),
          Caption=s.get("Answer"), Talking=s.op("Greater_DoubleDouble", A=s.get("TalkT"), B=0.0), Picture=picture)
    # dim by night (not while it talks), black without power
    day = get("Daylight")
    night = s.op("Lerp", A=float(c["night"]), B=1.0, Alpha=s.op("FClamp", Value=day, Min=0.0, Max=1.0))
    k = s.op("SelectFloat", A=1.0, B=night, bPickA=s.op("Greater_DoubleDouble", A=s.get("Wake"), B=0.0))
    k = s.op("SelectFloat", A=k, B=0.0, bPickA=p["Powered"])
    s.set("Dim", k)
    tint = s.op("MakeColor", R=k, G=k, B=k, A=1.0)
    s.run(UMG + "UserWidget:SetColorAndOpacity", s.get("Display"), InColorAndOpacity=tint)


def build_tick(bp, c):
    """TickNest: setup once, timers, aim and E, the face."""
    g, p = pp.function(bp, "TickNest", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.pure("Pawn:IsLocallyControlled", target=who))
    later = g.fork(g.branch(g.get("Ready")), g.y + 300)
    later.run(ME + "Setup")
    g.set("Clock", g.op("Add_DoubleDouble", A=g.get("Clock"), B=dt))
    g.set("Idle", g.op("Add_DoubleDouble", A=g.get("Idle"), B=dt))
    power = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    g.set("Powered", g.op("Greater_DoubleDouble", A=power, B=0.5))
    keeper = g.fork(g.branch(g.op("Not_PreBool", A=g.get("IsHub"))), g.y + 200)  # #2354: the light modes' frame
    keeper.run(ME + "ModesTick", Dt=dt, Powered=keeper.get("Powered"))
    merge(g, keeper.exec)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    # then_0: a power cut hushes and blacks; the chime ends into the words or the sound; the talk runs out
    cut = g.fork(g.branch(g.get("Powered")), g.y + 300)
    cut.run(ME + "Hush")
    cut.set("Wake", 0.0)
    g.run(ME + "TickTimers", DeltaSeconds=dt)
    # then_1: aim, E, the aim line, the face
    a = g.fork(pp.out(seq, "then_1"), 1200)
    aimed = a.pure(ME + "Aim", result="Aimed")
    allowed = pp.out(a.node_of(ME + "Allowed"), "Allowed")
    a.set("Aimed", a.op("BooleanAND", A=aimed, B=a.op("BooleanAND", A=allowed, B=a.get("Powered"))))
    a.run(ME + "Picture")


def timer_graphs(bp, c):
    g, p = pp.function(bp, "TickTimers", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    g.branch(g.op("Greater_DoubleDouble", A=g.get("ChimeT"), B=0.0))
    g.set("ChimeT", g.op("Subtract_DoubleDouble", A=g.get("ChimeT"), B=dt))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("ChimeT"), B=0.0))
    g.set("ChimeT", 0.0)
    words = g.fork(g.branch(g.op("Greater_IntInt", A=g.get("Kind"), B=0)), g.y + 300)
    play(g, g.get("Kind"))
    g.set("TalkT", g.item(g.get("Lengths"), g.get("Kind")))
    words.set("TalkT", words.op("Add_DoubleDouble", A=float(c["talk"]["min"]), B=words.op("Multiply_DoubleDouble",
              A=words.op("Conv_IntToDouble", InInt=words.pure(STR + "Len", S=words.get("Answer"))),
              B=float(c["talk"]["perChar"]))))
    talk = g.fork(pp.out(seq, "then_1"), 900)
    after = talk.op("FMax", A=talk.op("Subtract_DoubleDouble", A=talk.get("TalkT"), B=dt), B=0.0)
    talk.set("TalkT", talk.op("SelectFloat", A=after, B=talk.get("TalkT"),
                              bPickA=talk.op("LessEqual_DoubleDouble", A=talk.get("ChimeT"), B=0.0)))
    busy = talk.op("BooleanOR", A=talk.op("Greater_DoubleDouble", A=talk.get("ChimeT"), B=0.0),
                   B=talk.op("Greater_DoubleDouble", A=talk.get("TalkT"), B=0.0))
    talk.set("Talking", busy)
    step = talk.op("SelectFloat", A=talk.op("Multiply_DoubleDouble", A=dt, B=5.0),
                   B=talk.op("Multiply_DoubleDouble", A=dt, B=-1.5), bPickA=talk.get("Talking"))
    talk.set("Wake", talk.op("FClamp", Value=talk.op("Add_DoubleDouble", A=talk.get("Wake"), B=step), Min=0.0, Max=1.0))


def picture_graph(bp, c):
    """The aim line, E and the face: once a frame after the timers."""
    t = c["texts"]
    g, _ = pp.function(bp, "Picture")
    g.branch(inputs.valid(g, g.get("AimLine")))
    pad = pad_input
    pc = inputs.controller(g)
    down = g.op("BooleanOR", A=g.pure("PlayerController:IsInputKeyDown", target=pc, Key="E"),
                B=g.pure("PlayerController:IsInputKeyDown", target=pc, Key=pad.PAD["E"]))
    pulse = pp.out(g.node_of(ME + "Edge", Down=down), "Pulse")
    local(g, "Pressed", pp.BOOL)
    lset(g, "Pressed", pulse)
    # #2354: aimed, the line is the choice menu (main.js showChoices); E runs the marked row, 1-4 and the wheel
    off = g.fork(g.branch(g.op("BooleanAND", A=g.get("Aimed"), B=inputs.valid(g, g.get("Keeper")))), g.y + 300)
    g.run(ME + "MenuInput", Pressed=lget(g, "Pressed"))
    g.run(UMG + "Widget:SetVisibility", g.get("AimLine"), InVisibility="HitTestInvisible")
    line = g.cast(g.get("AimLine"), ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, pp.class_path(LINE)))
    g.run(pp.class_path(LINE) + ":ShowLine", line, Words=pp.out(g.node_of(ME + "MenuLine", target=g.get("Keeper")), "Words"))
    off.run(UMG + "Widget:SetVisibility", off.get("AimLine"), InVisibility="Collapsed")
    # looking away: the menu starts at its first page again (main.js: focused?.kind !== 'nest')
    away = off.branch(off.op("BooleanAND", A=off.get("WasAimed"), B=inputs.valid(off, off.get("Keeper"))))
    off.set("WasAimed", False)
    off.run(ME + "MenuReset", target=off.get("Keeper"))
    merge(g, off.exec, away)
    g.run(ME + "Draw", Powered=g.get("Powered"))


def build_blueprint(c, waves, material, hub_cls, modes):
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in METHODS + ("TickTimers",):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    screen, bubble = component(bp, "Screen"), component(bp, "Bubble")
    screen.set_editor_properties({"space": u.WidgetSpace.WORLD, "pivot": u.Vector2D(.5, .5), "cast_shadow": False,
                                  "draw_size": u.IntPoint(480 * SHARP, 280 * SHARP), "blend_mode": u.WidgetBlendMode.OPAQUE,
                                  "redraw_time": 0.1})
    bubble.set_editor_properties({"space": u.WidgetSpace.SCREEN, "pivot": u.Vector2D(.5, 1), "cast_shadow": False,
                                  "draw_size": u.IntPoint(400, 160), "draw_at_desired_size": True})
    for comp in (screen, bubble):
        comp.set_collision_profile_name("NoCollision")
    statics = len(c["lines"]) + len(c["sounds"])
    keys = [row["key"] for row in c["lines"]] + [row["key"] for row in c["sounds"]] + list(DYNAMIC)
    texts = [row["text"] for row in c["lines"]] + [plain(row["text"]) for row in c["sounds"]] + [""] * len(DYNAMIC)
    kinds = [0] * len(c["lines"]) + [SOUND_KINDS.index(row["sound"]) for row in c["sounds"]] + [0] * len(DYNAMIC)
    weights = [1.0] * statics + list(DYNAMIC_WEIGHTS)
    lengths = [0.0, 1.9, 2.2, 0.9]  # nest.js update: fanfare, drum roll, boop talk this long
    types = {"Keys": pp.array(pp.STRING), "Texts": pp.array(pp.STRING), "Kinds": pp.array(pp.INT), "Weights": pp.array(pp.REAL),
             "Lengths": pp.array(pp.REAL), "Hours": pp.array(pp.STRING), "Weekdays": pp.array(pp.STRING),
             "Months": pp.array(pp.STRING), "Phrases": pp.array(pp.STRING),
             "Waves": pp.array(pp.BP.get_object_reference_type(u.SoundBase.static_class())),
             "SpeakerId": pp.STRING, "BodyTag": pp.NAME, "Room": pp.STRING, "IsHub": pp.BOOL, "FaceAt": pp.VEC,
             "BubbleAt": pp.VEC, "FaceRot": pp.BP.get_struct_type(u.Rotator.static_struct()),
             "Ready": pp.BOOL, "Held": pp.BOOL, "Aimed": pp.BOOL, "Powered": pp.BOOL, "Talking": pp.BOOL,
             "ChimeT": pp.REAL, "TalkT": pp.REAL, "Wake": pp.REAL, "Clock": pp.REAL, "Idle": pp.REAL, "Dim": pp.REAL,
             "Total": pp.REAL, "Roll": pp.REAL, "Picked": pp.INT, "Kind": pp.INT, "Presses": pp.INT,
             "Answer": pp.STRING, "Last": pp.STRING, "Force": pp.STRING,
             "AimLine": pp.BP.get_object_reference_type(u.UserWidget.static_class()),
             "Words": pp.BP.get_object_reference_type(u.UserWidget.static_class()),
             "Display": pp.BP.get_object_reference_type(u.UserWidget.static_class()),
             "Dots": pp.BP.get_object_reference_type(u.UserWidget.static_class()),
             "Ordered": pp.BOOL}
    pp.variables(bp, types)
    nest_modes.variables(bp, bp.generated_class())
    for name in ("SpeakerId", "BodyTag", "Room", "IsHub", "FaceAt", "BubbleAt", "FaceRot", "Ready", "Talking", "ChimeT",
                 "TalkT", "Wake", "Idle", "Answer", "Last", "Force", "Presses", "Aimed", "Dim", "Keys"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # (the level's rows and the PIE test)
    pad_input.add_pad_active(bp)
    g, p = pp.function(bp, "Edge", [("Down", pp.BOOL)], [("Pulse", pp.BOOL)])
    local(g, "Rising", pp.BOOL)
    lset(g, "Rising", g.op("BooleanAND", A=p["Down"], B=g.op("Not_PreBool", A=g.get("Held"))))
    g.set("Held", p["Down"])
    g.ret(Pulse=lget(g, "Rising"))
    inputs.input_allowed(bp)
    g, _ = pp.function(bp, "Allowed", [], [("Allowed", pp.BOOL)])
    g.ret(Allowed=pp.out(g.node_of(ME + "InputAllowed", CheckHandUse=False), "Allowed"))
    text_graphs(bp, c)
    choose_graphs(bp, c)
    press_graphs(bp, c)
    nest_modes.build(bp, ME, c)
    nest_modes.picture_menu(bp, ME)
    setup_graphs(bp, c)
    draw_graph(bp, c)
    picture_graph(bp, c)
    timer_graphs(bp, c)
    build_tick(bp, c)
    g = pp.events(bp)
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    later = g.fork(pp.out(seq, "then_1"), 800)
    g.branch(g.op("Not_PreBool", A=g.get("Ordered")))
    g.branch(inputs.valid(g, inputs.controller(g)))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=inputs.controller(g))
    g.set("Ordered", True)
    later.run(ME + "TickNest", DeltaSeconds=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1100)
    g.branch(inputs.valid(g, g.get("AimLine")))
    g.run(UMG + "Widget:RemoveFromParent", g.get("AimLine"))
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    for name, value in {"Keys": keys, "Texts": texts, "Kinds": kinds, "Weights": weights, "Lengths": lengths,
                        "Hours": c["hours"], "Weekdays": c["weekdays"], "Months": c["months"], "Phrases": list(PHRASES),
                        "Waves": waves}.items():
        default.set_editor_property(name, value)
    nest_modes.defaults(default, c, *modes, lambda rgb: u.Vector(*(srgb(rgb >> k & 255) for k in (16, 8, 0))))
    screen.set_material(0, material)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def build_level(cls, c, items):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if pp.ASSETS.does_asset_exist(LEVEL):
        world = maps.load_map(LEVEL)
        for old in actors.get_all_level_actors():
            if (old.actor_has_tag(TAG) or old.actor_has_tag(u.Name(BODY))) and not actors.destroy_actor(old):
                raise RuntimeError("Could not replace the previous Nest actor")
    else:
        world = maps.new_blank_map(False)
    for i, s in enumerate(c["speakers"]):
        hub = s["kind"] == "hub"
        face = web(s["face"])
        normal = u.Vector(s["normal"][0], s["normal"][2], s["normal"][1])
        rotation = u.MathLibrary.make_rot_from_x(normal)
        actor = actors.spawn_actor_from_class(cls, face)
        actor.set_actor_label(f"L1007 smart speaker {i}")
        actor.tags = [u.Name(TAG)]
        bubble = face + u.Vector(0, 0, 12)
        actor.set_editor_properties({"SpeakerId": items[s["webId"]]["id"], "BodyTag": u.Name(f"{BODY}{i}"), "IsHub": hub,
                                     "Room": s["room"], "FaceAt": face, "BubbleAt": bubble, "FaceRot": rotation})
        px, cm = c["hub"]["px"], c["hub"]["screen"]
        if hub:
            draw, scale = (px[0] * SHARP, px[1] * SHARP), (100 * cm[0] / (px[0] * SHARP), 100 * cm[1] / (px[1] * SHARP))
            values = {}
        else:  # the dots' own picture: the engine's transparent widget material, 30 canvas px per cm
            draw, scale = (132 * SHARP, 30 * SHARP), (1 / (30 * SHARP), 1 / (30 * SHARP))
            values = {"blend_mode": u.WidgetBlendMode.TRANSPARENT, "override_materials": [u.load_asset(DOTS_MATERIAL)]}
        values.update({"draw_size": u.IntPoint(*draw), "relative_scale3d": u.Vector(1, *scale)})
        for key, value in values.items():  # (each edit re-creates the instance's components: fetch it again)
            screen = next(k for k in actor.get_components_by_class(u.WidgetComponent) if k.get_name().startswith("Screen"))
            screen.set_editor_property(key, value)
        box = s["box"]
        body = visibility_pick(actors, None, f"Smart speaker {i}", f"{BODY}{i}", web(box["centre"]).to_tuple(),
                               [100 * box["half"][0], 100 * box["half"][2], 100 * box["half"][1]],
                               u.Rotator(yaw=-s["yaw"], pitch=0, roll=0))
        body.tags = [u.Name(f"{BODY}{i}"), u.Name(BODY)]
    if not world or not maps.save_map(world, LEVEL):
        raise RuntimeError(f"Could not save {LEVEL}")


def packages():
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(DISK.iterdir()) if path.suffix in (".uasset", ".umap")} if DISK.is_dir() else {}


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements_file = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    measurements = json.loads(measurements_file.read_text(encoding="utf-8"))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    items = {i["webId"]: i for i in measurements["furnishing"]["items"]}
    missing = [s["webId"] for s in contract["speakers"] if s["webId"] not in items]
    if missing:
        raise RuntimeError(f"The export has no smart speakers {missing}")
    for path in (SKY, COFFEE):
        if not u.load_class(None, pp.class_path(path)):
            raise RuntimeError(f"Missing {path}: build it before the smart speakers")
    modes = nest_modes.resolve_modes(contract, measurements)  # #2354: the light modes' lamps and switches
    digest = hashlib.sha256(CONTRACT.read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    digest.update(json.dumps(modes).encode())
    digest.update(json.dumps([items[s["webId"]] for s in contract["speakers"]], sort_keys=True).encode())
    for module in (__file__, inputs.__file__, pp.__file__, pad_input.__file__, lift_audio.__file__, nest_modes.__file__, plain_words.__file__):
        digest.update(Path(module).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    digest.update((REPO / contract["photo"]).read_bytes())
    digest.update(str(bool(u.load_class(None, pp.class_path(STATS)))).encode())
    signature = digest.hexdigest()
    state = json.loads(STAMP.read_text(encoding="utf-8")) if STAMP.is_file() else {}
    exact = state.get("signature") == signature and state.get("files") == packages()
    if "--check" in argv:
        if not exact:
            raise RuntimeError("The smart speakers are missing or stale: run build_nest.py")
    elif "--force" in argv or not exact:
        waves = sounds()
        texture = photo(contract)
        material = screen_material()
        screen_material(DOTS_MATERIAL, True)
        hub_cls = hub_widget(texture)
        dots_widget()
        text_widget(BUBBLE, "ShowBubble")
        text_widget(LINE, "ShowLine", 90, u.TextJustify.LEFT)
        cls = build_blueprint(contract, waves, material, hub_cls, modes)
        build_level(cls, contract, items)
        STAMP.write_text(json.dumps({"signature": signature, "files": packages()}, indent=1) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_NEST_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
