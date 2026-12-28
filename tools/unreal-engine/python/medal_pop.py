"""#2877: the spinning medal when a level is reached while playing (src/medals.js show / hide / tick, index.html #medal-pop,
src/audio.js sfx.medal). build_stats.py calls it; not run on its own.

WBP_LundenMedalPop is the web's #medal-pop: a dark rounded box in the middle of the screen with a gold disc that turns about
its upright axis (medal-spin: 1440 degrees over SHOW s, cubic-bezier(.3, .6, .3, 1), drawn as the disc's width, cos of the
angle), "NIVÅ n" and the medal's name; the box comes in and goes (medal-in: scale .4 -> 1.06 -> 1 and opacity 0 -> 1 over
the first 20 %, fading out over the last 15 %), and #3160's bonus line "+n poäng" (.medal-bonus). Animate(T) poses it
SHOW s long.

BPC_LundenStats:
  QueuePop(Name, Level, Bonus)  Bump's live level and the points it paid (#3160): one medal into the queue (at most
                         MAX_QUEUE; the web puts a fuller queue's medal on the badge line instead, Unreal drops it: a
                         deviation for a burst of seven levels; its points are paid all the same).
  TickPop(Delta)         the web's tick: while nothing else holds the screen (no pause, no cursor: a menu or a window)
                         the next medal shows with sfx.medal; one that loses the screen goes back to the head of the queue,
                         and it is gone after SHOW s. Pops counts the medals shown (for the tests).
Deviations: the web's disc carries the medal's emoji, which the UI font cannot draw; Unreal's shows the level's number.
Levels restored from the server (TakeMedals) never spin and never pay, as on the web.
"""
import hashlib
import math
from pathlib import Path

import unreal as u

import player_parts as pp
from lift_audio import SAMPLE_RATE, Mix, write

ROOT = "/Game/Lunden/Stats"
POP = ROOT + "/WBP_LundenMedalPop"
COMPONENT = ROOT + "/BPC_LundenStats"
AUDIO = "/Game/Lunden/Generated/Stats/Audio"
SOUND = "SW_LundenMedal"
SPEC_TAG = "Lunden.MedalAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
SHOW = 2.6  # s: src/medals.js SHOW_MS
MAX_QUEUE = 6  # src/medals.js MAX_QUEUE
UMG = "/Script/UMG."
BOX = u.LinearColor(20 / 255, 35 / 255, 45 / 255, .78)  # #medal-pop .medal-box background
GOLD = u.LinearColor(.76, .45, .045, 1)  # #e2b33c (the disc's radial gradient's middle) in linear
BONUS = u.LinearColor(1, .680, .112, 1)  # #ffd75e (#medal-pop .medal-bonus) in linear
VARIABLES = {"PopNames": pp.array(pp.STRING), "PopLevels": pp.array(pp.INT), "PopT": pp.REAL, "Pops": pp.INT,
             "MedalSound": pp.BP.get_object_reference_type(u.SoundBase), "PopShown": pp.STRING, "PopShownLevel": pp.INT,
             "PopBonuses": pp.array(pp.INT), "PopShownBonus": pp.INT}  # #3160
METHODS = ("QueuePop", "TickPop")


def bake():
    """sfx.medal at out 0.6: four triangle notes (C5 E5 G5 C6) 0.13 s apart, each 0.5 s gliding 1 % up at 0.5 with a sine an
    octave over it (0.4 s, 0.12), then a soft high-passed shimmer (5000 Hz, 0.05) from 0.5 s for 0.9 s."""
    m = Mix(1.5, 2877)
    for i, hz in enumerate((523.25, 659.25, 783.99, 1046.5)):
        start, n, phase = round(i * 0.13 * SAMPLE_RATE), round(0.5 * SAMPLE_RATE), 0.0
        for k in range(n):
            t = k / SAMPLE_RATE
            m.out[start + k] += (2 / math.pi) * math.asin(math.sin(phase)) * 0.5 * (0.0001 / 0.5) ** (t / 0.5)
            phase += math.tau * hz * 1.01 ** (t / 0.5) / SAMPLE_RATE
        m.tone(i * 0.13, 0.4, hz * 2, gain=0.12)
    m.noise(0.5, 0.9, "highpass", 5000, gain=0.05, attack=0.1)
    return [v * 0.6 for v in m.out]


def build_sound(project):
    from tap_audio import EFFECTS as EFFECTS_CLASS
    assets = u.EditorAssetLibrary
    path = AUDIO + "/" + SOUND
    sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
        staging = project / "Saved" / "LundenMedalAudio"
        staging.mkdir(parents=True, exist_ok=True)
        wav = staging / (SOUND + ".wav")
        write(wav, bake())
        task = u.AssetImportTask()
        for k, v in {"filename": str(wav), "destination_path": AUDIO, "destination_name": SOUND, "automated": True,
                     "replace_existing": True}.items():
            task.set_editor_property(k, v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        sound = assets.load_asset(path)
        if not isinstance(sound, u.SoundWave):
            raise RuntimeError(f"Could not import {wav}")
        sound.set_editor_property("sound_class_object", assets.load_asset(EFFECTS_CLASS))
        assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
        if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save {path}")
    return sound


def rounded(border, radius):
    brush = border.get_editor_property("background")
    brush.set_editor_property("draw_as", u.SlateBrushDrawType.ROUNDED_BOX)
    outline = brush.get_editor_property("outline_settings")
    outline.set_editor_property("corner_radii", u.Vector4(radius, radius, radius, radius))
    outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.FIXED_RADIUS)
    brush.set_editor_property("outline_settings", outline)
    border.set_editor_property("background", brush)


def build_widget(ensure_asset):
    bp = ensure_asset(POP, u.WidgetBlueprint, u.WidgetBlueprintFactory())

    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def holder(key, parent):
        """An InvalidationBox the graphs can reach (as build_stats.py's live texts), never cached."""
        box = add(u.InvalidationBox, key, parent)
        box.set_editor_property("can_cache", False)
        return box

    def text(key, parent, size, bold=False, colour=u.LinearColor(1, 1, 1, 1)):
        holder(key, parent).get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        block = add(u.TextBlock, key + "Text", key)
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=colour))
        block.set_editor_property("justification", u.TextJustify.CENTER)
        return block

    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root"):
        add(u.CanvasPanel, "Root")
        outer = holder("Pop", "Root")
        slot = outer.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
        slot.set_alignment(u.Vector2D(.5, .5))
        slot.set_position(u.Vector2D(0, 0))
        slot.set_auto_size(True)
        outer.set_render_opacity(0)
        box = add(u.Border, "Box", "Pop")
        box.set_brush_color(BOX)
        box.set_padding(u.Margin(26, 18, 26, 18))
        rounded(box, 18)
        add(u.VerticalBox, "Body", "Box")
        turn = holder("Turn", "Body")
        turn.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        turn.get_editor_property("slot").set_padding(u.Margin(0, 0, 0, 6))
        size = add(u.SizeBox, "DiscSize", "Turn")
        size.set_width_override(104)
        size.set_height_override(104)
        disc = add(u.Border, "Disc", "DiscSize")
        disc.set_brush_color(GOLD)
        rounded(disc, 52)
        disc.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        disc.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        text("Icon", "Disc", 44, bold=True, colour=u.LinearColor(.25, .13, .01, 1))
        text("Level", "Body", 13)
        text("Name", "Body", 18, bold=True)
    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Bonus"):  # #3160 (also on a widget built before it)
        text("Bonus", "Body", 15, bold=True, colour=BONUS)

    for method in ("Show", "Animate"):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    # Show(Name, Level, Bonus): the web's show() texts (Bonus: "+n poäng", grouped by the component)
    g, p = pp.function(bp, "Show", [("Name", pp.STRING), ("Level", pp.INT), ("Bonus", pp.STRING)])
    for key, words in (("Icon", g.pure("KismetStringLibrary:Conv_IntToString", InInt=p["Level"])),
                       ("Level", g.pure("KismetStringLibrary:Concat_StrStr", A="NIVÅ ",
                                        B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=p["Level"]))),
                       ("Name", p["Name"]), ("Bonus", p["Bonus"])):
        block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))

    # Animate(T): medal-in on the box, medal-spin on the disc, T seconds in
    g, p = pp.function(bp, "Animate", [("T", pp.REAL)])
    k = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=p["T"], B=SHOW), Min=0, Max=1)

    def lerp(a, b, x):
        return g.op("Lerp", A=a, B=b, Alpha=g.op("FClamp", Value=x, Min=0, Max=1))

    grow = lerp(.4, 1.06, g.op("Divide_DoubleDouble", A=k, B=.12))
    settle = lerp(1.06, 1, g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=k, B=.12), B=.08))
    scale = g.op("SelectFloat", A=grow, B=g.op("SelectFloat", A=settle, B=1.0, bPickA=g.op("Less_DoubleDouble", A=k, B=.2)),
                 bPickA=g.op("Less_DoubleDouble", A=k, B=.12))
    fade_in = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=k, B=.12), Min=0, Max=1)
    fade_out = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=1, B=k), B=.15), Min=0, Max=1)
    g.run(UMG + "Widget:SetRenderOpacity", g.get("Pop"), InOpacity=g.op("FMin", A=fade_in, B=fade_out))
    g.run(UMG + "Widget:SetRenderScale", g.get("Pop"), Scale=g.op("MakeVector2D", X=scale, Y=scale))
    # cubic-bezier(.3, .6, .3, 1) as an ease-out cubic (*assumption*: close to it, not the exact curve)
    eased = g.op("Subtract_DoubleDouble", A=1, B=g.op("MultiplyMultiply_FloatFloat", Base=g.op("Subtract_DoubleDouble", A=1, B=k), Exp=3))
    turn = g.op("DegCos", A=g.op("Multiply_DoubleDouble", A=eased, B=1440))
    g.run(UMG + "Widget:SetRenderScale", g.get("Turn"), Scale=g.op("MakeVector2D", X=turn, Y=1))
    pp.compiled(bp)
    return bp


def variables(bp):
    """The component's pop variables, the widget's typed reference with them (build the widget first)."""
    pp.variables(bp, {**VARIABLES, "Pop": pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(POP)))})
    pp.BP.set_blueprint_variable_instance_editable(bp, "PopT", True)  # (the test holds a pose for its picture)


def queue_function(bp):
    """QueuePop on BPC_LundenStats (after variables(bp), before ApplyBump, which calls it)."""
    g, p = pp.function(bp, "QueuePop", [("Name", pp.STRING), ("Level", pp.INT), ("Bonus", pp.INT)])
    g.branch(g.op("Less_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("PopNames")), B=MAX_QUEUE))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("PopNames"), NewItem=p["Name"])
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("PopLevels"), NewItem=p["Level"])
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("PopBonuses"), NewItem=p["Bonus"])


def tick_function(bp):
    """TickPop on BPC_LundenStats (after the component's Grouped)."""
    pop = pp.class_path(POP)
    me = pp.class_path(COMPONENT) + ":"

    g, p = pp.function(bp, "TickPop", [("Delta", pp.REAL)])
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    g.branch(g.pure("Controller:IsLocalController", pc))
    free = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                B=g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)))
    showing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Pop")))
    # showing: on with the pose, gone after SHOW s; back to the head of the queue when something takes the screen
    g.set("PopT", g.op("Add_DoubleDouble", A=g.get("PopT"), B=p["Delta"]))
    lost = g.branch(free)
    over = g.branch(g.op("Less_DoubleDouble", A=g.get("PopT"), B=SHOW))
    g.run(pop + ":Animate", g.get("Pop"), T=g.get("PopT"))
    o = g.fork(over, 300)
    o.run(UMG + "Widget:RemoveFromParent", o.get("Pop"))
    o.set("Pop", None)
    l = g.fork(lost, 600)
    l.run(UMG + "Widget:RemoveFromParent", l.get("Pop"))
    l.set("Pop", None)
    l.run("KismetArrayLibrary:Array_Insert", TargetArray=l.get("PopNames"), NewItem=l.get("PopShown"), Index=0)
    l.run("KismetArrayLibrary:Array_Insert", TargetArray=l.get("PopLevels"), NewItem=l.get("PopShownLevel"), Index=0)
    l.run("KismetArrayLibrary:Array_Insert", TargetArray=l.get("PopBonuses"), NewItem=l.get("PopShownBonus"), Index=0)
    # nothing showing: the next one, while the screen is free
    n = g.fork(showing, 900)
    n.branch(n.op("BooleanAND", A=free, B=n.op("Greater_IntInt", A=n.pure("KismetArrayLibrary:Array_Length",
                                                                            TargetArray=n.get("PopNames")), B=0)))
    n.set("PopShown", n.item(n.get("PopNames"), 0))
    n.set("PopShownLevel", n.item(n.get("PopLevels"), 0))
    n.set("PopShownBonus", n.item(n.get("PopBonuses"), 0))
    n.run("KismetArrayLibrary:Array_Remove", TargetArray=n.get("PopNames"), IndexToRemove=0)
    n.run("KismetArrayLibrary:Array_Remove", TargetArray=n.get("PopLevels"), IndexToRemove=0)
    n.run("KismetArrayLibrary:Array_Remove", TargetArray=n.get("PopBonuses"), IndexToRemove=0)
    made = n.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", pop)
    pp.feed(made, "OwningPlayer", pc)
    n.step(made)
    n.set("Pop", pp.out(made, "ReturnValue"))
    bonus = n.pure("KismetStringLibrary:Concat_StrStr", B=" poäng", A=n.pure(
        "KismetStringLibrary:Concat_StrStr", A="+", B=n.pure(me + "Grouped", result="Text", Value=n.get("PopShownBonus"))))
    n.run(pop + ":Show", n.get("Pop"), Name=n.get("PopShown"), Level=n.get("PopShownLevel"), Bonus=bonus)
    n.set("PopT", 0)
    n.run(pop + ":Animate", n.get("Pop"), T=0)
    n.run(UMG + "UserWidget:AddToViewport", n.get("Pop"), ZOrder=44)
    n.set("Pops", n.op("Add_IntInt", A=n.get("Pops"), B=1))
    n.run("GameplayStatics:PlaySound2D", Sound=n.get("MedalSound"))
