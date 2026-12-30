"""#3229: the music in our car (the web's #268: src/sonos.js CarRadio, src/car.js musicTarget and drawScreen).

Called by build_car.py; not run on its own. Makes under /Game/Lunden/Generated/Car/Radio:
  WBP_LundenCarScreen  the centre screen while the music plays (carmodel.js drawScreen): channel, recording, time, bar, buttons
  M_LundenCarScreen    the widget's picture unlit, kept at the web's brightness at any exposure
  ATT_LundenCarRadio   the web panner's inverse law
  BP_LundenCarRadio    on the car's screen: E on it from a front seat (parked) turns the music on and off, E on the arrows
                       changes channel; one voice of the speakers' own recordings (build_sonos.py), clear inside, muffled
                       through an open door and more through the shut ones; it stops as the car sets off; the speakers at
                       home duck while one sits in the car with music on; each play counts `carMusic`; kept in the save.
                       It also wakes the sheet (map and speed) while a door is open or someone sits inside, 20 s after.
*Assumption:* the arrows are drawn with letters the engine's font has, the cover is one colour instead of a gradient.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_reuse  # noqa: E402  #3161
import player_parts as pp
import river_fishing_input as inputs
from build_interaction import DOOR, KIND_BUTTON, interactable, visibility_pick
from build_stats import count_function

BP, ASSETS, GRAPH, TOOLS = pp.BP, pp.ASSETS, pp.GRAPH, u.AssetToolsHelpers.get_asset_tools()
FOLDER = "/Game/Lunden/Generated/Car/Radio"
WIDGET, MATERIAL, ATT, PATH = (FOLDER + "/" + n for n in ("WBP_LundenCarScreen", "M_LundenCarScreen", "ATT_LundenCarRadio", "BP_LundenCarRadio"))
AUDIO = pp.class_path("/Game/Lunden/Audio/BPC_LundenAudio")
SONOS, TURBO = "/Game/Lunden/Generated/Sonos/BP_LundenSonos", "/Game/Lunden/Generated/Turbo/BP_LundenTurbo"
CONTRACT, SPEAKERS = (Path(__file__).resolve().parents[1] / n for n in ("car-radio.json", "sonos-contract.json"))
ME = pp.class_path(PATH) + ":"
DOOR_CLASS = pp.class_path(DOOR)
LIBRARY, SAVE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave"), pp.class_path("/Game/Lunden/Save/SG_LundenSave")
M, S, A, G, UMG = "KismetMathLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:", "GameplayStatics:", "/Script/UMG."
MAP = "BlueprintMapLibrary:"
GARAGE, PARKED = 0, 2  # build_car.py's states
SHARP = 2  # widget pixels per canvas pixel
EASE = 0.1  # s, the web's time constants of the level and the low-pass (0.05 and 0.1)
STAMP = "Lunden.CarRadio"
TREE_TAG, TREE_VERSION = "Lunden.CarRadioTree", "1"
FUNCTIONS = ("Shelter", "Recall", "Wake", "Buttons", "Next", "Stop", "Play", "Remember", "Draw", "Hear", "StartTrack", "Level", "CountStat")


def contract():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def signature():
    h = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
    for f in (CONTRACT, SPEAKERS):
        h.update(f.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def linear(code):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return u.LinearColor(*(lin(int(code[i:i + 2], 16)) for i in (1, 3, 5)), 1)


def new(path, cls, factory):
    folder, name = path.rsplit("/", 1)
    asset = TOOLS.create_asset(name, folder, cls, factory)
    if not asset:
        raise RuntimeError("Could not create " + path)
    return asset


def saved(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def screen_material():
    m = asset_reuse.fresh_material(MATERIAL)  # #3161: emptied in place, not deleted
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    lib, glow = u.MaterialEditingLibrary, u.MaterialProperty.MP_EMISSIVE_COLOR
    picture = lib.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -500, 0)
    picture.set_editor_property("parameter_name", "SlateUI")  # (UWidgetComponent puts its picture there)
    picture.set_editor_property("texture", u.load_asset("/Engine/EngineResources/DefaultTexture"))
    steady = lib.create_material_expression(m, u.MaterialExpressionMultiply, -100, 0)
    lib.connect_material_expressions(picture, "RGB", steady, "A")
    lib.connect_material_expressions(lib.create_material_expression(m, u.MaterialExpressionEyeAdaptationInverse, -300, 200), "", steady, "B")
    lib.connect_material_property(steady, "", glow)
    lib.recompile_material(m)
    saved(m)


def widget(R):
    """The centre screen's picture at SHARP x the canvas; the function Show(Name, Sub, Time, Progress)."""
    fresh = not ASSETS.does_asset_exist(WIDGET)
    if not fresh:
        old = ASSETS.load_asset(WIDGET)
        if ASSETS.get_metadata_tag(old, STAMP) == signature():
            return
        # #3161: Python cannot clear a widget tree, so keep an existing widget of this tree version in place and
        # rebuild only its graphs (avoiding delete_asset on an asset referenced by BP_LundenCarRadio and the level).
        find = u.EditorUtilityLibrary.find_source_widget_by_name
        tagged = ASSETS.get_metadata_tag(old, TREE_TAG)
        same_tree = isinstance(old, u.WidgetBlueprint) and (
            tagged == TREE_VERSION or (not tagged and bool(find(old, "Fill")) and bool(find(old, "Key2")))
        )
        if not same_tree:
            ASSETS.delete_asset(WIDGET)
            fresh = True
    if fresh:
        bp = new(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
        add = lambda cls, key, parent="": u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        add(u.CanvasPanel, "Root")

        def put(w, x, y, wide, high):  # canvas pixels, x from the centre screen's left (256 on the sheet's canvas)
            slot = w.get_editor_property("slot")
            slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(0, 0)))
            slot.set_position(u.Vector2D((x - 256) * SHARP, y * SHARP))
            slot.set_size(u.Vector2D(wide * SHARP, high * SHARP))

        def rect(key, x, y, wide, high, colour, parent="Root"):
            b = add(u.Border, key, parent)
            b.set_brush_color(linear(colour))
            brush = u.SlateBrush()
            brush.set_editor_property("draw_as", u.SlateBrushDrawType.IMAGE)
            b.set_brush(brush)
            if parent == "Root":
                put(b, x, y, wide, high)

        def text(key, words, px, colour, bold, x, y, wide, just):
            """A line whose letters stand on canvas row `y`, as fillText."""
            box = add(u.InvalidationBox, key, "Root")
            box.set_editor_property("can_cache", False)
            put(box, x, y - px * 1.02, wide, px * 1.4)
            box.set_editor_property("clipping", u.WidgetClipping.CLIP_TO_BOUNDS)
            t = add(u.TextBlock, key + "Text", key)
            t.set_text(u.Text(words))
            font = t.get_editor_property("font")
            font.set_editor_property("size", round(px * SHARP * 72 / 96))
            font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
            t.set_editor_property("font", font)
            t.set_editor_property("color_and_opacity", u.SlateColor(specified_color=linear(colour)))
            t.set_editor_property("justification", just)
            t.set_editor_property("text_overflow_policy", u.TextOverflowPolicy.ELLIPSIS)
            t.set_editor_property("clipping", u.WidgetClipping.CLIP_TO_BOUNDS)

        left, mid, right = u.TextJustify.LEFT, u.TextJustify.CENTER, u.TextJustify.RIGHT
        rect("Ground", 256, 0, 256, 160, "#05080c")
        rect("Panel", 262, 6, 244, 148, "#121a24")
        rect("Cover", 272, 12, 40, 40, "#c55c9e")  # (the middle of the web's gradient #ff7a3d to #8a3dff)
        text("Note", "♪", 26, "#ffffff", True, 272, 42, 40, mid)
        text("Name", "Kanal", 16, "#f2f5f9", True, 322, 28, 110, left)
        text("Time", "0:00 / 3:00", 12, "#8fa3b8", False, 416, 28, 80, right)
        text("Sub", "Spelas nu", 12, "#8fa3b8", False, 322, 47, 174, left)
        rect("Track", 272, 60, 224, 4, "#2c3a48")
        fill = add(u.InvalidationBox, "Fill", "Root")  # (a graph variable, which a Border is not)
        fill.set_editor_property("can_cache", False)
        put(fill, 272, 60, 224, 4)
        rect("Bar", 272, 60, 224, 4, "#4aa3ff", "Fill")
        fill.set_render_transform_pivot(u.Vector2D(0, .5))
        for i, glyph in enumerate(("|◀", "||", "▶|")):
            text(f"Key{i}", glyph, 20, "#e9eef5", True, 262 + 244 * i / 3, 95, 244 / 3, mid)
    else:
        bp = old
        editor = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        if BP.find_graph(bp, "Show"):
            BP.remove_function_graph(bp, "Show")
    BP.compile_blueprint(bp)
    g, p = pp.function(bp, "Show", [("Name", pp.STRING), ("Sub", pp.STRING), ("Time", pp.STRING), ("Progress", pp.REAL)])
    for key in ("Name", "Sub", "Time"):
        label = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p[key]))
    g.run(UMG + "Widget:SetRenderScale", g.get("Fill"), Scale=g.op("MakeVector2D", X=p["Progress"], Y=1.0))
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, TREE_TAG, TREE_VERSION)
    ASSETS.set_metadata_tag(bp, STAMP, signature())
    saved(bp)


def screen_component(bp):
    """The Blueprint's WidgetComponent `Screen` (its template)."""
    sub, lib = u.get_engine_subsystem(u.SubobjectDataSubsystem), u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    for handle in handles:
        data = sub.k2_find_subobject_data_from_handle(handle)
        if str(lib.get_variable_name(data)) == "Screen":
            return lib.get_object(data)
    root = handles[0]
    made, why = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=u.WidgetComponent, blueprint_context=bp))
    if not lib.is_handle_valid(made) or not sub.rename_subobject(made, u.Text("Screen")):
        raise RuntimeError(f"Could not add the car's screen: {why}")
    return lib.get_object(sub.k2_find_subobject_data_from_handle(made))


def attenuation(R):
    if ASSETS.does_asset_exist(ATT):
        att = ASSETS.load_asset(ATT)
    else:
        att = new(ATT, u.SoundAttenuation, u.SoundAttenuationFactory())
    s, numerator = att.get_editor_property("attenuation"), 100.0 * R["ref"] / R["rolloff"]  # (build_sonos.py's law)
    for name, value in {"spatialize": True, "distance_algorithm": u.AttenuationDistanceModel.INVERSE,
                        "attenuation_shape_extents": u.Vector(100.0 * R["ref"] - numerator, 0, 0), "falloff_distance": numerator / 0.02,
                        "enable_occlusion": False}.items():
        s.set_editor_property(name, value)
    att.set_editor_property("attenuation", s)
    saved(att)


def join(g, *pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), g.y + 300)


def both(g, *c):
    out = c[0]
    for x in c[1:]:
        out = g.op("BooleanAND", A=out, B=x)
    return out


def cat(g, *parts):
    out = parts[0]
    for x in parts[1:]:
        out = g.pure(S + "Concat_StrStr", A=out, B=x)
    return out


def graphs(bp, R, C, car):
    n = len(C["channels"])
    valid = lambda g, x: inputs.valid(g, x)
    state = lambda g: g.get("State", car, g.get("Car"))

    # Level(): CarRadio.gain x how it is heard
    g, _ = pp.function(bp, "Level", [], [("Gain", pp.REAL)], pure=True)
    g.ret(Gain=g.op("SelectFloat", A=g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=R["gain"] * C["masterGain"], B=g.get("Duck")),
                                                                   B=g.get("Heard")), B=0.0, bPickA=g.get("Playing")))

    # StartTrack(): the channel's recording TrackNo from its start, at the screen
    g, _ = pp.function(bp, "StartTrack")
    old = g.branch(valid(g, g.get("Voice")))
    g.run("AudioComponent:Stop", target=g.get("Voice"))
    g.run("ActorComponent:K2_DestroyComponent", target=g.get("Voice"))
    g = join(g, g.exec, old)
    g.set("TrackNo", g.op("Percent_IntInt", A=g.get("TrackNo"), B=g.item(g.get("ChannelCount"), g.get("Channel"))))
    g.set("Wave", g.op("Add_IntInt", A=g.item(g.get("ChannelFirst"), g.get("Channel")), B=g.get("TrackNo")))
    g.set("Started", inputs.game_time(g))
    voice = g.node_of(G + "SpawnSoundAttached", Sound=g.item(g.get("Waves"), g.get("Wave")), AttachToComponent=g.pure("Actor:K2_GetRootComponent"),
                      VolumeMultiplier=g.pure(ME + "Level", result="Gain"), PitchMultiplier=1.0, StartTime=0.0,
                      AttenuationSettings=ATT + "." + ATT.rsplit("/", 1)[1], bStopWhenAttachedToDestroyed=True, bAutoDestroy=False)
    g.set("Voice", pp.out(voice, "ReturnValue"))
    g.branch(valid(g, g.get("Voice")))  # (none without an audio device)
    g.run("AudioComponent:SetLowPassFilterEnabled", target=g.get("Voice"), InLowPassFilterEnabled=True)
    g.run("AudioComponent:SetLowPassFilterFrequency", target=g.get("Voice"), InLowPassFilterFrequency=g.get("Cutoff"))

    # Hear(Now): inside, through an open door or the shut ones (CarRadio.update); the speakers at home duck meanwhile
    g, p = pp.function(bp, "Hear", [("Now", pp.BOOL)])
    aboard = g.get("Aboard", car, g.get("Car"))
    angles, yaws = g.get("DoorAngle", car, g.get("Car")), g.get("DoorOpenYaw", car, g.get("Car"))
    ajar = None
    for i in range(4):
        wide = g.op("Greater_DoubleDouble", A=g.op("Abs", A=g.op("Multiply_DoubleDouble", A=g.item(angles, i), B=g.item(yaws, i))), B=R["doorOpenDeg"])
        ajar = wide if ajar is None else g.op("BooleanOR", A=ajar, B=wide)
    pick = lambda key: g.op("SelectFloat", A=float(R["inside"][key]), B=g.op("SelectFloat", A=float(R["open"][key]), B=float(R["shut"][key]), bPickA=ajar), bPickA=aboard)
    g.set("WantHeard", pick("gain"))
    g.set("Cutoff", pick("cutoff"))
    found = g.pure(G + "GetActorOfClass", ActorClass=pp.class_path(TURBO))
    g.set("WantDuck", 1.0)
    calm = g.branch(valid(g, found))
    turbo = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(TURBO)))
    g.set("WantDuck", g.op("SelectFloat", A=R["duckTurbo"], B=1.0, bPickA=g.get("Active", pp.class_path(TURBO), turbo)))
    g = join(g, g.exec, calm)
    found = g.pure(G + "GetActorOfClass", ActorClass=pp.class_path(SONOS))
    away = g.branch(valid(g, found))
    home = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(SONOS)))
    g.set("CarDuck", g.op("SelectFloat", A=R["duckHouse"], B=1.0, bPickA=both(g, g.get("Playing"), g.get("Aboard", car, g.get("Car")))), pp.class_path(SONOS), home)
    g = join(g, g.exec, away)
    same = g.op("BooleanAND", A=g.op("NearlyEqual_FloatFloat", A=g.get("WantHeard"), B=g.get("Heard"), ErrorTolerance=1e-4),
                B=g.op("NearlyEqual_FloatFloat", A=g.get("WantDuck"), B=g.get("Duck"), ErrorTolerance=1e-4))
    g.branch(g.op("BooleanOR", A=p["Now"], B=g.op("Not_PreBool", A=same)))
    g.set("Heard", g.get("WantHeard"))
    g.set("Duck", g.get("WantDuck"))
    g.branch(both(g, g.op("Not_PreBool", A=p["Now"]), valid(g, g.get("Voice"))))
    g.run("AudioComponent:AdjustVolume", target=g.get("Voice"), AdjustVolumeDuration=3 * EASE, AdjustVolumeLevel=g.pure(ME + "Level", result="Gain"), FadeCurve="Linear")
    g.run("AudioComponent:SetLowPassFilterFrequency", target=g.get("Voice"), InLowPassFilterFrequency=g.get("Cutoff"))

    # Draw(): "now playing" over the map while the music is on
    g, _ = pp.function(bp, "Draw")
    g.run("SceneComponent:SetVisibility", target=g.get("Screen"), bNewVisibility=g.get("Playing"), bPropagateToChildren=False)
    g.branch(g.get("Playing"))
    length = g.item(g.get("Durations"), g.get("Wave"))
    at = g.op("FMin", A=g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("Started")), B=length)

    def clock(x):
        secs = g.op("FFloor", A=x)
        s = g.op("Percent_IntInt", A=secs, B=60)
        zero = g.op("SelectString", A=":0", B=":", bPickA=g.op("Less_IntInt", A=s, B=10))
        return cat(g, g.pure(S + "Conv_IntToString", InInt=g.op("Divide_IntInt", A=secs, B=60)), zero, g.pure(S + "Conv_IntToString", InInt=s))
    face = g.cast(g.pure(UMG + "WidgetComponent:GetUserWidgetObject", target=g.get("Screen")), ["CastToUserWidget"], u.UserWidget.static_class(),
                  u.load_class(None, pp.class_path(WIDGET)))
    title = cat(g, g.item(g.get("Titles"), g.get("Wave")), " – ", g.item(g.get("Artists"), g.get("Wave")))
    g.set("Line", cat(g, "Spelas nu: ", title))
    g.run(pp.class_path(WIDGET) + ":Show", face, Name=g.item(g.get("ChannelNames"), g.get("Channel")), Sub=g.get("Line"),
          Time=cat(g, clock(at), " / ", clock(length)), Progress=g.op("Divide_DoubleDouble", A=at, B=length))
    g.set("Draws", g.op("Add_IntInt", A=g.get("Draws"), B=1))

    # Shelter(): how far the doors stand open while one of us sits in the car, for the rain and the thunder (weather.js
    # cabinMix through BPC_LundenAudio, main.js car.occupied ? car.openness : null)
    g, _ = pp.function(bp, "Shelter")
    widest = None
    for i in range(4):
        angle = g.item(g.get("DoorAngle", car, g.get("Car")), i)
        widest = angle if widest is None else g.op("FMax", A=widest, B=angle)
    g.set("Openness", g.op("SelectFloat", A=g.op("FClamp", Value=widest, Min=0.0, Max=1.0), B=-1.0, bPickA=g.get("Aboard", car, g.get("Car"))))
    pawn = g.pure("Controller:K2_GetPawn", target=inputs.controller(g))
    g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=AUDIO)
    g.branch(valid(g, found))
    ears = pp.cast_component(g, found, AUDIO.split(".")[0])
    g.set("CabinOpen", g.get("Openness"), AUDIO, ears)
    # main.js / rainsurface.js metalNearness: standing (car.box()), 1 at its sides and 0 at `near`; a car on its way has no box
    local = g.pure("KismetMathLibrary:InverseTransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Car")),
                   Location=g.pure("Actor:K2_GetActorLocation", target=pawn))
    split = g.node_of("KismetMathLibrary:BreakVector", InVec=local)
    outside = [g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.op("Abs", A=pp.out(split, axis)), B=half))
               for axis, half in zip("XY", R["rain"]["half"])]
    away = g.pure("KismetMathLibrary:VSize", A=g.op("MakeVector", X=outside[0], Y=outside[1], Z=0.0))
    t = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=away, B=R["rain"]["near"]), Min=0.0, Max=1.0)
    near = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=t, B=t),
                B=g.op("Subtract_DoubleDouble", A=3.0, B=g.op("Multiply_DoubleDouble", A=2.0, B=t))))
    stands = g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=g.get("State", car, g.get("Car")), B=GARAGE),
                  B=g.op("EqualEqual_IntInt", A=g.get("State", car, g.get("Car")), B=PARKED))
    g.set("CarMetal", g.op("SelectFloat", A=near, B=0.0, bPickA=stands), AUDIO, ears)

    # Remember(): keep.js car `music` and `ch`; Recall(): once the car has read its save
    g, _ = pp.function(bp, "Remember")
    g.branch(g.get("Recalled"))
    save = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, save), B=g.get("Profile", car, g.get("Car"))))
    row = g.get("KitchenValues", SAVE, save)
    g.run(MAP + "Map_Add", TargetMap=row, Key="car.music", Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("Playing")))
    g.run(MAP + "Map_Add", TargetMap=row, Key="car.ch", Value=g.op("Conv_IntToDouble", InInt=g.get("Channel")))
    g.run(LIBRARY + ":WriteSave", Save=save)

    g, p = pp.function(bp, "Play", [("Quiet", pp.BOOL)])
    g.set("Playing", True)
    g.set("TrackNo", 0)
    g.run(ME + "Hear", Now=True)
    g.run(ME + "StartTrack")
    g.run(ME + "Draw")
    g.run(ME + "Remember")
    g.branch(g.op("Not_PreBool", A=p["Quiet"]))  # (a restored play counts nothing)
    g.set("Songs", g.op("Add_IntInt", A=g.get("Songs"), B=1))
    g.run(ME + "CountStat", Key=R["counter"], Amount=1)

    g, _ = pp.function(bp, "Stop")
    g.branch(g.get("Playing"))
    g.set("Playing", False)
    none = g.branch(valid(g, g.get("Voice")))
    g.run("AudioComponent:FadeOut", target=g.get("Voice"), FadeOutDuration=0.2, FadeVolumeLevel=0.0)
    g = join(g, g.exec, none)
    g.run(ME + "Draw")
    g.run(ME + "Remember")

    g, p = pp.function(bp, "Next", [("Step", pp.INT)])
    g.set("Channel", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("Channel"), B=p["Step"]), B=n), B=n))
    g.run(ME + "Play", Quiet=False)

    # Buttons(): they answer from a front seat of the parked car; each press is one change of the button
    g, _ = pp.function(bp, "Buttons")
    reach = both(g, g.get("Aboard", car, g.get("Car")), g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=state(g), B=GARAGE), B=g.op("EqualEqual_IntInt", A=state(g), B=PARKED)))
    for i in range(3):
        g.run("Actor:SetActorEnableCollision", target=g.item(g.get("Picks"), i), bNewActorEnableCollision=reach)
    for i, step in enumerate((-1, 0, 1)):
        count = lambda: g.get("ChangeCount", DOOR_CLASS, g.item(g.get("Keys"), i))
        still = g.branch(g.op("NotEqual_IntInt", A=count(), B=g.item(g.get("Seen"), i)))
        g.run(A + "Array_Set", TargetArray=g.get("Seen"), Index=i, Item=count(), bSizeToFit=False)
        if step:
            g.run(ME + "Next", Step=step)
            g = join(g, g.exec, still)
            continue
        silent = g.fork(g.branch(g.get("Playing")), g.y + 400)
        g.run(ME + "Stop")
        silent.run(ME + "Play", Quiet=False)
        g = join(g, g.exec, silent.exec, still)

    # Wake(DeltaSeconds): the sheet lights while a door is open, someone sits inside or music plays, and 20 s after
    g, p = pp.function(bp, "Wake", [("DeltaSeconds", pp.REAL)])
    g.set("Awake", g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("Awake"), B=p["DeltaSeconds"])))
    on = g.op("BooleanOR", A=g.get("Playing"), B=g.get("Aboard", car, g.get("Car")))
    for i in range(4):
        on = g.op("BooleanOR", A=on, B=g.op("Greater_DoubleDouble", A=g.item(g.get("DoorTarget", car, g.get("Car")), i), B=0.5))
    asleep = g.branch(on)
    g.set("Awake", float(R["awakeSeconds"]))
    g = join(g, g.exec, asleep)
    want = g.op("SelectFloat", A=R["screenEmissive"], B=0.0, bPickA=g.op("Greater_DoubleDouble", A=g.get("Awake"), B=0.0))
    g.set("Glow", g.op("Add_DoubleDouble", A=g.get("Glow"), B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=want, B=g.get("Glow")),
                                                                   B=g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=p["DeltaSeconds"], B=float(R["screenEase"]))))))
    g.run("MeshComponent:SetScalarParameterValueOnMaterials", target=g.get("Sheet"), ParameterName="EmissiveStrength", ParameterValue=g.get("Glow"))

    g, _ = pp.function(bp, "Recall")
    save = g.pure(LIBRARY + ":LoadSave", result="Save")
    row = g.get("KitchenValues", SAVE, save)
    value = lambda key: pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key="car." + key), "Value")
    g.set("Channel", g.op("Clamp", Value=g.op("Round", A=value("ch")), Min=0, Max=n - 1))
    g.set("Recalled", True)
    g.branch(both(g, g.op("Greater_DoubleDouble", A=value("music"), B=0.5), g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=state(g), B=GARAGE),
                                                                                 B=g.op("EqualEqual_IntInt", A=state(g), B=PARKED))))
    g.run(ME + "Play", Quiet=True)


def events(bp, R, car):
    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    dt = pp.out(tick, "DeltaSeconds")
    g.branch(inputs.valid(g, g.get("Car")))
    g.branch(g.get("Loaded", car, g.get("Car")))
    first = g.branch(g.op("Not_PreBool", A=g.get("Recalled")))
    g.run(ME + "Recall")
    g.run(ME + "Draw")
    g = join(g, g.exec, first)
    g.run(ME + "Buttons")
    g.run(ME + "Wake", DeltaSeconds=dt)
    state = lambda: g.get("State", car, g.get("Car"))
    # Car.leave(): the music stops as it sets off
    standing = g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=state(), B=GARAGE), B=g.op("EqualEqual_IntInt", A=state(), B=PARKED))))
    g.run(ME + "Stop")
    g = join(g, g.exec, standing)
    g.set("Next10", g.op("Subtract_DoubleDouble", A=g.get("Next10"), B=dt))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Next10"), B=0.0))
    g.set("Next10", 0.1)
    g.run(ME + "Hear", Now=False)
    g.run(ME + "Shelter")
    g.branch(g.get("Playing"))
    over = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("Started")), B=g.item(g.get("Durations"), g.get("Wave"))))
    g.set("TrackNo", g.op("Add_IntInt", A=g.get("TrackNo"), B=1))
    g.run(ME + "StartTrack")
    g = join(g, g.exec, over)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("Drawn")), B=R["redraw"]))
    g.set("Drawn", inputs.game_time(g))
    g.run(ME + "Draw")


def assets(car_class):
    """Build what changed; returns BP_LundenCarRadio's class."""
    R, C, sign = contract(), json.loads(SPEAKERS.read_text(encoding="utf-8")), signature()
    if all(ASSETS.does_asset_exist(a) for a in (WIDGET, MATERIAL, ATT, PATH)) and ASSETS.get_metadata_tag(ASSETS.load_asset(PATH), STAMP) == sign:
        return ASSETS.load_asset(PATH).generated_class()
    bp = ASSETS.load_asset(PATH) if ASSETS.does_asset_exist(PATH) else None
    if bp:  # (the world holds it: rebuilt in place, its screen let go so that the widget can be made anew)
        editor = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in FUNCTIONS:
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
        screen_component(bp).set_editor_property("widget_class", None)
        BP.compile_blueprint(bp)
    screen_material()
    widget(R)
    attenuation(R)
    if not bp:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        bp = new(PATH, u.Blueprint, factory)
    screen = screen_component(bp)
    px, cm = R["half"]["px"], R["half"]["size"]
    screen.set_editor_properties({"widget_class": u.load_class(None, pp.class_path(WIDGET)), "space": u.WidgetSpace.WORLD, "pivot": u.Vector2D(.5, .5),
                                  "draw_size": u.IntPoint(px[0] * SHARP, px[1] * SHARP), "blend_mode": u.WidgetBlendMode.OPAQUE,
                                  "relative_scale3d": u.Vector(1, cm[0] / px[0] / SHARP, cm[1] / px[1] / SHARP), "cast_shadow": False, "visible": False})
    screen.set_collision_profile_name("NoCollision")
    screen.set_material(0, ASSETS.load_asset(MATERIAL))
    actor = BP.get_object_reference_type(u.Actor.static_class())
    door = BP.get_object_reference_type(u.load_class(None, DOOR_CLASS))
    kinds = {"Car": BP.get_object_reference_type(car_class), "Sheet": BP.get_object_reference_type(u.StaticMeshComponent.static_class()),
             "Keys": pp.array(door), "Picks": pp.array(actor), "Seen": pp.array(pp.INT),
             "Waves": pp.array(BP.get_object_reference_type(u.SoundBase.static_class())), "Voice": BP.get_object_reference_type(u.AudioComponent.static_class()),
             **{n: pp.array(pp.STRING) for n in ("Titles", "Artists", "ChannelNames")}, "Durations": pp.array(pp.REAL),
             **{n: pp.array(pp.INT) for n in ("ChannelFirst", "ChannelCount")}, "Line": pp.STRING,
             **{n: pp.BOOL for n in ("Playing", "Recalled")}, **{n: pp.INT for n in ("Channel", "TrackNo", "Wave", "Songs", "Draws")},
             **{n: pp.REAL for n in ("Started", "Heard", "WantHeard", "Cutoff", "Duck", "WantDuck", "Awake", "Glow", "Next10", "Drawn", "Openness")}}
    pp.variables(bp, kinds)
    for name in kinds:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    count_function(bp)
    graphs(bp, R, C, car_class.get_path_name())
    events(bp, R, car_class.get_path_name())
    pp.compiled(bp)
    tracks = [t for ch in C["channels"] for t in ch["tracks"]]
    waves = [u.load_asset("/Game/Lunden/Generated/Sonos/SW_" + t["basename"].replace("-", "_")) for t in tracks]
    if None in waves:
        raise RuntimeError("Build the speakers' recordings first (build_sonos.py)")
    counts = [len(ch["tracks"]) for ch in C["channels"]]
    default = u.get_default_object(bp.generated_class())
    for name, value in {"Waves": waves, "Durations": [float(w.get_editor_property("duration")) for w in waves], "Titles": [t["title"] for t in tracks],
                        "Artists": [t["artist"] for t in tracks], "ChannelNames": [ch["name"] for ch in C["channels"]], "ChannelCount": counts,
                        "ChannelFirst": [sum(counts[:i]) for i in range(len(counts))], "Seen": [0, 0, 0], "Duck": 1.0, "Heard": 1.0, "Cutoff": 18000.0}.items():
        default.set_editor_property(name, value)
    ASSETS.set_metadata_tag(bp, STAMP, sign)
    saved(bp)
    return bp.generated_class()


def place(actors, cls, car, sheet, marked, attach, keep_still):
    """The radio on the screen's right half and its three E boxes, on the car (at the origin, facing +X)."""
    R = contract()
    pose = u.Rotator(roll=0, pitch=R["sheet"]["leanDeg"], yaw=180)
    out, up, right = u.MathLibrary.get_forward_vector(pose), u.MathLibrary.get_up_vector(pose), u.Vector(0, 1, 0)
    centre = u.Vector(*R["sheet"]["at"]) + right * R["half"]["right"]
    radio = marked(actors.spawn_actor_from_class(cls, centre + out * .3, pose), "Bilradion", "car:radio")
    (wide, high), (pw, ph) = R["half"]["size"], R["half"]["px"]
    third, top = R["half"]["buttons"][1] / 3, R["half"]["buttonsFrom"]
    x0 = R["half"]["buttons"][0]
    # (left, right, upper, lower) on the 256 x 160 canvas and how far in front; the whole screen is on / off behind the arrows
    areas = (("prev", (0, x0 + third, top, ph), 1.5), ("play", (0, pw, 0, ph), .5), ("next", (x0 + 2 * third, pw, top, ph), 1.5))
    keys, picks = [], []
    for name, (a, b, c, d), front in areas:
        at = centre + right * (((a + b) / 2 / pw - .5) * wide) + up * ((.5 - (c + d) / 2 / ph) * high) + out * front
        spot = (at.x, at.y, at.z)
        key = marked(interactable(actors, u.load_class(None, DOOR_CLASS), "car-radio-" + name, KIND_BUTTON, spot, pose, TargetOpen=False, Seconds=.1),
                     "Bilradion " + name, "car:radio-use-" + name)
        pick = marked(visibility_pick(actors, key, "Musiken i bilen | E", "car:radio-pick-" + name, spot, (.5, (b - a) / pw * wide / 2, (d - c) / ph * high / 2), pose),
                      "Musiken i bilen | E", "car:radio-pick-" + name)
        pick.set_actor_enable_collision(False)
        attach(key, car)
        keep_still(key)
        keys.append(key)
        picks.append(pick)
    for name, value in {"Car": car, "Sheet": sheet, "Keys": keys, "Picks": picks}.items():
        radio.set_editor_property(name, value)
    return radio
