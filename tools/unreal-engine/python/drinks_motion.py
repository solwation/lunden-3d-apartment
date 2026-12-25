"""#2915: the pour and sip movements, their sounds and the hint line of BP_LundenDrinks (build_drinks.py).

The web (src/dishes.js pourIn / drink, src/milk.js tick, src/main.js's prompt row):
  pour   the carton tips by DRINKS.tilt (rad, about the view's axis, eased at 8/s: Milk.tick) for LIFE.drink.pour s while
         the glass's level rises from what it held to what it will hold; sfx.pour plays at the glass for that long; the
         carton loses the milk at the end (the commit). Unreal: StartPour / TickPour / TickTilt, the coffee's baked
         SW_LundenCoffeePour (the same sfx.pour) faded out at LIFE.drink.pour s. A pour into a coffee cup (#2913)
         tips the carton and plays the sound too; its amount still lands at once (BP_LundenCoffee.PourMilk).
  sip    the glass in the hand rises to the mouth and tips over LIFE.drink.seconds: offset (-0.12, 0.13, 0.16) m x
         sin(pi k) in the camera's frame and rotation.x + 1.1 sin(pi k); sfx.gulp at the commit (k = 0.5). Unreal:
         TickSip moves the held glass relative to the camera (web x right, y up, z back -> Unreal Y, Z, -X) and plays
         SW_LundenDrinksGulp (turbo_audio.py's bake of the same sfx.gulp) at k = 0.5. The amount is still taken at the
         click (the web's lands 0.3 s later).
  hint   one line, as the web's prompt row: a job shows "<Label> … N %"; with the carton aimed at a drinking glass
         "Tryck E för att hälla mjölk i dricksglaset" or the reason it is refused; with the glass in the hand
         "Klicka för att dricka" (the pad's X / RT while the pad was used last: BPC_LundenHand.HintPad). A refusal from
         E or a click shows for REFUSAL_SECONDS (#2874's general refusal line does not exist yet: this is the drinks'
         own line, WBP_LundenDrinksHint, owned by BP_LundenDrinks).
"""

import math
import re

import unreal as u

import player_parts as pp

WIDGET = "/Game/Lunden/Kitchen/WBP_LundenDrinksHint"
WME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
POUR_WAVE = "/Game/Lunden/Generated/Kitchen/CoffeeAudio/SW_LundenCoffeePour"  # coffee_audio.py: sfx.pour
GULP_FOLDER = "/Game/Lunden/Generated/Kitchen/DrinksAudio"
GULP_WAVE = GULP_FOLDER + "/SW_LundenDrinksGulp"  # turbo_audio.bake_gulp: sfx.gulp, baked here (turbo builds after drinks)
GULP_TAG = "Lunden.DrinksGulpSpec"
FILL_WAVE = GULP_FOLDER + "/SW_LundenDrinksFill"  # #2341: the glass filling at the tap
REFUSAL_SECONDS = 2.0  # how long a refused E / click stays on the line (our pick; the web shows it while aimed)
EASE = 8.0  # src/milk.js tick: tilt += (target - tilt) * min(1, dt * 8)
# src/dishes.js drink animate: up to the mouth (m, three.js camera frame) and tipped (rad)
SIP_OFFSET = (-0.12, 0.13, 0.16)
SIP_TIP = 1.1
POUR_WORDS = "hälla mjölk i dricksglaset"  # pourIn's label: `hälla ${drinkName} i ${nm(glass)}`
DRINK_WORDS = "dricka"  # drink's label
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())
AUDIO = pp.BP.get_object_reference_type(u.AudioComponent.static_class())
VARIABLES = {"PourIndex": pp.INT, "PourFrom": pp.REAL, "PourGot": pp.REAL, "PourStart": pp.REAL, "PourSeconds": pp.REAL,
             "TiltDegrees": pp.REAL, "Tilt": pp.REAL, "TiltUntil": pp.REAL, "PourSound": SOUND, "GulpSound": SOUND,
             "PourVoice": AUDIO, "SipIndex": pp.INT, "SipStart": pp.REAL, "Gulped": pp.BOOL, "Gulps": pp.INT,
             "SipLift": pp.REAL, "SipThing": pp.BP.get_object_reference_type(u.Actor.static_class()), "SipDuration": pp.REAL,
             "SipVector": pp.VEC, "SipPitch": pp.REAL, "SipRoll": pp.REAL, "HintWords": pp.STRING, "RefusedAt": pp.REAL, "PourSounds": pp.INT}
FUNCTIONS = ("StartTilt", "StopVoice", "TickPour", "TickTilt", "TickSip", "UpdateHint")
DEFAULTS = {"PourIndex": -1, "SipIndex": -1, "RefusedAt": -100.0}


def web_motion(repo):
    """LIFE.drink.pour (s) and DRINKS.tilt (rad) from src/config.js."""
    config = (repo / "src/config.js").read_text(encoding="utf-8")
    pour = re.search(r"drink: \{ fill: [0-9.]+, pour: ([0-9.]+),", config)
    tilt = re.search(r"sip: [0-9.]+, secs: [0-9.]+, tilt: ([0-9.]+),", config)
    if not pour or not tilt:
        raise RuntimeError("LIFE.drink.pour or DRINKS.tilt not found in src/config.js")
    return {"pourSeconds": float(pour.group(1)), "tiltDegrees": math.degrees(float(tilt.group(1)))}


def gulp_wave(project):
    """SW_LundenDrinksGulp: turbo_audio.py's transcription of src/audio.js sfx.gulp (out gain included), Effects class."""
    import hashlib
    from pathlib import Path
    import turbo_audio
    from lift_audio import write
    assets = u.EditorAssetLibrary
    spec = hashlib.sha256(Path(turbo_audio.__file__).read_bytes().replace(b"\r\n", b"\n") + b"|drinks-gulp").hexdigest()
    wave = assets.load_asset(GULP_WAVE) if assets.does_asset_exist(GULP_WAVE) else None
    if not wave or assets.get_metadata_tag(wave, GULP_TAG) != spec:
        staging = project / "Saved" / "LundenDrinksAudio"
        staging.mkdir(parents=True, exist_ok=True)
        wav = staging / "SW_LundenDrinksGulp.wav"
        write(wav, turbo_audio.bake_gulp())
        task = u.AssetImportTask()
        for k, v in {"filename": str(wav), "destination_path": GULP_FOLDER, "destination_name": GULP_WAVE.rsplit("/", 1)[1],
                     "automated": True, "replace_existing": True, "save": False}.items():
            task.set_editor_property(k, v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        wave = assets.load_asset(GULP_WAVE)
        if not isinstance(wave, u.SoundWave):
            raise RuntimeError(f"Could not import {wav}")
        assets.set_metadata_tag(wave, GULP_TAG, spec)
    effects = assets.load_asset(turbo_audio.EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {turbo_audio.EFFECTS_CLASS} (build_audio.py)")
    wave.set_editor_property("sound_class_object", effects)
    wave.set_editor_property("looping", False)
    if not assets.save_loaded_asset(wave, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + GULP_WAVE)
    return wave


def fill_wave(project, seconds):
    """#2341: SW_LundenDrinksFill, src/audio.js sfx.pour(pos, LIFE.drink.fill) (coffee_audio.py's "Pour" for the tap's
    time, its out gain included), with the storage attenuation and the Effects class."""
    import hashlib
    from pathlib import Path
    import storage_audio
    from tap_audio import EFFECTS
    from lift_audio import Mix, write
    assets = u.EditorAssetLibrary
    spec = hashlib.sha256(f"drinks-fill|{seconds}|1".encode()).hexdigest()
    wave = assets.load_asset(FILL_WAVE) if assets.does_asset_exist(FILL_WAVE) else None
    if wave and assets.get_metadata_tag(wave, GULP_TAG) == spec:
        return wave
    mix = Mix(seconds + 0.05, 2341)
    mix.noise(0, seconds, "bandpass", 1300, 1.5, 0.12, 0.08)
    mix.tone(0, seconds, 420, 900, 0.03)
    staging = project / "Saved" / "LundenDrinksAudio"
    staging.mkdir(parents=True, exist_ok=True)
    wav = staging / "SW_LundenDrinksFill.wav"
    write(wav, [v * 0.7 for v in mix.out])
    task = u.AssetImportTask()
    for k, v in {"filename": str(wav), "destination_path": GULP_FOLDER, "destination_name": FILL_WAVE.rsplit("/", 1)[1],
                 "automated": True, "replace_existing": True, "save": False}.items():
        task.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    wave = assets.load_asset(FILL_WAVE)
    if not isinstance(wave, u.SoundWave):
        raise RuntimeError(f"Could not import {wav}")
    storage_audio.build(project)
    wave.set_editor_property("attenuation_settings", assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage"))
    wave.set_editor_property("sound_class_object", assets.load_asset(EFFECTS))
    wave.set_editor_property("looping", False)
    assets.set_metadata_tag(wave, GULP_TAG, spec)
    if not assets.save_loaded_asset(wave, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + FILL_WAVE)
    return wave


def sounds(project):
    pour = u.load_asset(POUR_WAVE)
    if not pour:
        raise RuntimeError("Bake the coffee's sounds first (build_coffee.py): the pour plays SW_LundenCoffeePour")
    return {"PourSound": pour, "GulpSound": gulp_wave(project)}


def make_widget():
    """WBP_LundenDrinksHint: one line at the bottom centre (above the inventory row), white on a dark box, as the web's
    prompt row. SetHint(Words): the line, hidden when empty."""
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if pp.ASSETS.does_asset_exist(WIDGET):
        existing = pp.ASSETS.load_asset(WIDGET)
        if not existing or not lookup(existing, "HintBox"):
            pp.ASSETS.delete_asset(WIDGET)
    if pp.ASSETS.does_asset_exist(WIDGET):
        bp = pp.ASSETS.load_asset(WIDGET)
    else:
        folder, name = WIDGET.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if not lookup(bp, "HintBox"):
        add(bp, u.CanvasPanel, "Root", "")
        box = add(bp, u.InvalidationBox, "HintBox", "Root")
        box.set_editor_property("can_cache", False)
        slot = box.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0.5, 1.0), maximum=u.Vector2D(0.5, 1.0)))
        slot.set_alignment(u.Vector2D(0.5, 1.0))
        slot.set_position(u.Vector2D(0.0, -150.0))
        slot.set_auto_size(True)
        box.set_visibility(u.SlateVisibility.COLLAPSED)
        back = add(bp, u.Border, "HintBack", "HintBox")
        back.set_padding(u.Margin(14.0, 6.0, 14.0, 6.0))
        back.set_brush_color(u.LinearColor(0.0, 0.0, 0.0, 0.55))
        wrap = add(bp, u.InvalidationBox, "HintWrap", "HintBack")
        wrap.set_editor_property("can_cache", False)
        label = add(bp, u.TextBlock, "HintText", "HintWrap")
        font = label.get_editor_property("font")
        font.set_editor_property("size", 16)
        label.set_editor_property("font", font)
        label.set_editor_property("justification", u.TextJustify.CENTER)
        label.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1.0, 1.0, 1.0, 1.0)))
        label.set_shadow_offset(u.Vector2D(1.0, 1.0))
        label.set_shadow_color_and_opacity(u.LinearColor(0, 0, 0, 1.0))
    pp.compiled(bp)
    if pp.BP.find_graph(bp, "SetHint"):
        pp.BP.remove_function_graph(bp, "SetHint")
    g, p = pp.function(bp, "SetHint", [("Words", pp.STRING)])
    content = g.pure(UMG + "ContentWidget:GetContent", target=g.get("HintWrap"))
    block = g.cast(content, ["CastToTextBlock"], None)
    g.run(UMG + "TextBlock:SetText", target=block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Words"]))
    empty = g.branch(g.pure(S + "IsEmpty", InString=p["Words"]))
    g.run(UMG + "Widget:SetVisibility", target=g.get("HintBox"), InVisibility="Collapsed")
    g.fork(empty, 400).run(UMG + "Widget:SetVisibility", target=g.get("HintBox"), InVisibility="HitTestInvisible")
    pp.compiled(bp)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + WIDGET)
    return bp.generated_class()


def variables(widget_cls):
    return {**VARIABLES, "HintWidget": pp.BP.get_object_reference_type(widget_cls)}


def _merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def _valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def _all(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def _put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def _select(g, pick_a, a, b):
    return g.op("SelectString", A=a, B=b, bPickA=pick_a)


def _cat(g, *parts):
    out = parts[0]
    for part in parts[1:]:
        out = g.pure(S + "Concat_StrStr", A=out, B=part)
    return out


def _percent(g, k):
    return g.pure(S + "Conv_IntToString", InInt=g.op("Round", A=g.op("Multiply_DoubleDouble", A=g.op("FClamp", Value=k, Min=0, Max=1), B=100)))


def build_functions(bp, me, hand_path, before_hint=None):
    """The motion and hint functions; call before UseDrinks / DrinkHeld are built (they call StartTilt)."""
    HAND = hand_path

    # StopVoice(): the pour sound faded out (it ran for the pour's time; the baked wave is 1.2 s)
    g, _ = pp.function(bp, "StopVoice")
    g.branch(_valid(g, g.get("PourVoice")))
    g.run("AudioComponent:FadeOut", target=g.get("PourVoice"), FadeOutDuration=0.1, FadeVolumeLevel=0.0)

    # StartTilt(At): the carton tips for PourSeconds (Milk.pour) and sfx.pour plays at the glass or cup
    g, p = pp.function(bp, "StartTilt", [("At", pp.VEC)])
    g.run(me + "StopVoice")
    g.set("TiltUntil", g.op("Add_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("PourTime")))
    g.set("TiltThing", g.get("PourThing"))
    g.set("PourVoice", g.pure(G + "SpawnSoundAtLocation", Sound=g.get("PourSound"), Location=p["At"]))
    g.set("PourSounds", g.op("Add_IntInt", A=g.get("PourSounds"), B=1))

    # TickTilt(Delta): the carton held eases to DRINKS.tilt while TiltUntil, back to its held pose after (Milk.tick:
    # rotation.z = held + tilt * t; three.js +z is Unreal's -Roll, as build_watering.py's can)
    g, p = pp.function(bp, "TickTilt", [("Delta", pp.REAL)])
    target = g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.op("Less_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("TiltUntil")))
    g.set("Tilt", g.op("Add_DoubleDouble", A=g.get("Tilt"), B=g.op("Multiply_DoubleDouble", A=g.op(
        "Subtract_DoubleDouble", A=target, B=g.get("Tilt")), B=g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=p["Delta"], B=EASE)))))
    g.branch(_all(g, _valid(g, g.get("Hand")), _valid(g, g.get("TiltThing"))))
    hand = g.get("Hand")
    held = g.get("Held", HAND, hand)
    g.branch(_all(g, g.op("GreaterEqual_IntInt", A=held, B=0),
                  g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, hand), B=g.get("TiltThing"))))
    base = g.item(g.get("HeldRotation", HAND, hand), g.op("Max", A=held, B=0))
    roll = g.op("Multiply_DoubleDouble", A=g.get("TiltDegrees"), B=g.op("Multiply_DoubleDouble", A=g.get("Tilt"), B=-1.0))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("TiltThing"), bSweep=False, bTeleport=True,
          NewRelativeRotation=g.op("ComposeRotators", A=base, B=g.op("MakeRotator", Roll=roll)))

    # TickPour(): the level rises over PourSeconds (pourIn animate); at the end the milk leaves the carton and the glass
    # holds it (commit); the carton out of the hand first, the glass is as it was (cancel)
    g, _ = pp.function(bp, "TickPour")
    g.branch(_all(g, g.op("GreaterEqual_IntInt", A=g.get("PourIndex"), B=0), _valid(g, g.get("Hand"))))
    hand = g.get("Hand")
    kept = _all(g, g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, hand), B=0),
                g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, hand), B=g.get("PourThing")))
    cancel = g.branch(kept)
    t = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("PourStart")),
             B=g.op("FMax", A=g.get("PourTime"), B=0.01))
    finished = g.branch(g.op("Less_DoubleDouble", A=t, B=1.0))
    _put(g, "GlassMl", g.get("PourIndex"), g.op("Add_DoubleDouble", A=g.get("PourFrom"),
                                                 B=g.op("Multiply_DoubleDouble", A=g.get("PourGot"), B=t)))
    f = g.fork(finished, 300)
    _put(f, "GlassMl", f.get("PourIndex"), f.op("Add_DoubleDouble", A=f.get("PourFrom"), B=f.get("PourGot")))
    f.set("PourIndex", -1)
    # the source loses what went in: the carton, or a beer (#2341); the bottles never run dry
    other = f.branch(f.op("EqualEqual_ObjectObject", A=f.get("PourThing"), B=f.get("Carton")))
    f.set("MilkMl", f.op("FMax", A=0, B=f.op("Subtract_DoubleDouble", A=f.get("MilkMl"), B=f.get("PourGot"))))
    f.set("Pours", f.op("Add_IntInt", A=f.get("Pours"), B=1))
    b = f.fork(other, 450)
    b.branch(b.op("GreaterEqual_IntInt", A=b.get("PourBeer"), B=0))
    _put(b, "BeerMl", b.get("PourBeer"), b.op("FMax", A=0, B=b.op(
        "Subtract_DoubleDouble", A=b.item(b.get("BeerMl"), b.get("PourBeer")), B=b.get("PourGot"))))
    f = _merge(f, [f.exec, b.exec], 520)
    f.run(me + "StopVoice")
    f.run(me + "SaveDrinks")
    c = g.fork(cancel, 600)
    _put(c, "GlassMl", c.get("PourIndex"), c.get("PourFrom"))
    c.set("PourIndex", -1)
    c.set("TiltUntil", 0.0)
    c.run(me + "StopVoice")

    # TickSip(): the held glass up to the mouth and tipped, down again (drink animate); sfx.gulp at k = 0.5 (commitAt)
    g, _ = pp.function(bp, "TickSip")
    g.branch(_all(g, g.op("GreaterEqual_IntInt", A=g.get("SipIndex"), B=0), _valid(g, g.get("Hand"))))
    hand = g.get("Hand")
    held = g.get("Held", HAND, hand)
    glass = g.get("SipThing")  # the glass, or a beer (#2341, drinks_beer.py)
    gone = g.branch(_all(g, g.op("GreaterEqual_IntInt", A=held, B=0),
                         g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, hand), B=glass)))
    k = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure(G + "GetTimeSeconds"),
                                                                 B=g.get("SipStart")),
                                  B=g.op("FMax", A=g.get("SipDuration"), B=0.01)), Min=0, Max=1)
    g.set("SipLift", g.op("Sin", A=g.op("Multiply_DoubleDouble", A=k, B=math.pi)))
    a = g.get("SipLift")
    offset = g.op("Multiply_VectorFloat", A=g.get("SipVector"), B=a)
    index = g.op("Max", A=held, B=0)
    g.run("Actor:K2_SetActorRelativeLocation", target=glass, bSweep=False, bTeleport=True,
          NewRelativeLocation=g.op("Add_VectorVector", A=g.item(g.get("HeldLocation", HAND, hand), index), B=offset))
    # three.js rotation.x + 1.1 a: the top towards the viewer, Unreal's +Pitch about the camera's right axis
    g.run("Actor:K2_SetActorRelativeRotation", target=glass, bSweep=False, bTeleport=True,
          NewRelativeRotation=g.op("ComposeRotators", A=g.item(g.get("HeldRotation", HAND, hand), index),
                                   B=g.op("MakeRotator", Pitch=g.op("Multiply_DoubleDouble", A=a, B=g.get("SipPitch")),
                                          Roll=g.op("Multiply_DoubleDouble", A=a, B=g.get("SipRoll")))))
    quiet = g.branch(_all(g, g.op("GreaterEqual_DoubleDouble", A=k, B=0.5), g.op("Not_PreBool", A=g.get("Gulped"))))
    g.set("Gulped", True)
    g.set("Gulps", g.op("Add_IntInt", A=g.get("Gulps"), B=1))
    g.run(G + "PlaySound2D", Sound=g.get("GulpSound"))  # (at the mouth, as the turbo's coffee gulp)
    g = _merge(g, [g.exec, quiet], 400)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=k, B=1.0))
    g.set("SipIndex", -1)
    g.fork(gone, 700).set("SipIndex", -1)

    if before_hint:
        before_hint()  # #2341: drinks_wine's functions (HintWine, called below)

    # UpdateHint(): the web's prompt row for the drinks (src/main.js): a job's progress, a fresh refusal, the carton
    # aimed at a drinking glass (the pour or its reason), the glass in the hand (drink)
    g, _ = pp.function(bp, "UpdateHint")
    g.branch(_all(g, g.get("Loaded"), _valid(g, g.get("Hand"))))
    make = g.fork(g.branch(_valid(g, g.get("HintWidget"))), 600)
    pc = make.pure(G + "GetPlayerController", PlayerIndex=0)
    no_pc = make.fork(make.branch(_valid(make, pc)), 900)
    w = make.named("UserInterface|CreateWidget")
    pp.feed(w, "Class", pp.class_path(WIDGET))
    pp.feed(w, "OwningPlayer", pc)
    make.step(w)
    make.set("HintWidget", pp.out(w, "ReturnValue"))
    make.run(UMG + "UserWidget:AddToViewport", make.get("HintWidget"), ZOrder=2)
    g = _merge(g, [g.exec, make.exec, no_pc.exec], 1200)
    g.branch(_valid(g, g.get("HintWidget")))
    hand = g.get("Hand")
    now = g.pure(G + "GetTimeSeconds")
    pad = g.get("HintPad", HAND, hand)
    held = g.get("Held", HAND, hand)
    holding = g.op("GreaterEqual_IntInt", A=held, B=0)
    held_actor = g.get("HeldActor", HAND, hand)
    aimed = pp.out(g.run(me + "FindBox", Thing=g.get("HitActor", HAND, hand)), "Index")
    at = g.op("Max", A=aimed, B=0)
    in_glass = g.item(g.get("GlassMl"), at)
    reason = _select(g, g.op("LessEqual_DoubleDouble", A=g.get("MilkMl"), B=0.5), g.get("EmptyText"), _select(
        g, _all(g, g.item(g.get("GlassWater"), at), g.op("Greater_DoubleDouble", A=in_glass, B=0.5)), g.get("WaterText"), _select(
            g, g.op("GreaterEqual_DoubleDouble", A=in_glass, B=g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=0.5)),
            g.get("FullText"), _cat(g, _select(g, pad, "Tryck X för att ", "Tryck E för att "), "hälla mjölk i ",
                                    g.item(g.get("GlassNames"), at)))))
    pouring_at = _all(g, holding, g.op("EqualEqual_ObjectObject", A=held_actor, B=g.get("Carton")),
                      g.op("GreaterEqual_IntInt", A=aimed, B=0))
    g.run(me + "HintWine", Held=held_actor, Aimed=aimed, Pad=pad)  # #2341
    own = pp.out(g.run(me + "FindGlass", Thing=held_actor), "Index")
    glass_held = _all(g, holding, g.op("GreaterEqual_IntInt", A=own, B=0), g.op(
        "BooleanOR", A=g.op("Less_IntInt", A=own, B=g.get("LivingStart")),
        B=g.op("Greater_DoubleDouble", A=g.item(g.get("GlassMl"), g.op("Max", A=own, B=0)), B=0.5)))
    # #2341: a beer with something left in it (drinks_beer.py)
    beer = g.pure(A + "Array_Find", TargetArray=g.get("Beers"), ItemToFind=held_actor)
    beer_held = _all(g, holding, g.op("GreaterEqual_IntInt", A=beer, B=0), g.op(
        "Greater_DoubleDouble", A=g.item(g.get("BeerMl"), g.op("Max", A=beer, B=0)), B=0.5))
    glass_held = g.op("BooleanOR", A=glass_held, B=beer_held)
    drink = _select(g, pad, "Tryck RT för att " + DRINK_WORDS, "Klicka för att " + DRINK_WORDS)
    # #2341: a living room glass also toasts (the web's 🥂), with drink in it or not
    living = _all(g, holding, g.op("GreaterEqual_IntInt", A=own, B=g.get("LivingStart")))
    toast = _select(g, pad, "LT: skåla", "högerklick: skåla")
    drink = _select(g, living, _cat(g, drink, " · ", toast), drink)
    idle = _select(g, living, _select(g, pad, "LT: skåla", "Högerklick: skåla"), "")
    refused = _all(g, g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("RefusedAt")), B=REFUSAL_SECONDS),
                   g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("LastRefusal"))))
    pour_k = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("PourStart")), B=g.op("FMax", A=g.get("PourTime"), B=0.01))
    sip_k = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("SipStart")), B=g.op("FMax", A=g.get("SipDuration"), B=0.01))
    words = _select(g, g.op("GreaterEqual_IntInt", A=g.get("PourIndex"), B=0),
                    _cat(g, g.get("PourLabel"), " … ", _percent(g, pour_k), " %"), _select(
        g, g.op("GreaterEqual_IntInt", A=g.get("SipIndex"), B=0),
        _cat(g, DRINK_WORDS[0].upper() + DRINK_WORDS[1:] + " … ", _percent(g, sip_k), " %"), _select(
            g, refused, g.get("LastRefusal"), _select(g, pouring_at, reason, _select(
                g, g.pure(S + "NotEqual_StrStr", A=g.get("WineHint"), B=""), g.get("WineHint"),
                _select(g, glass_held, drink, idle))))))
    words = _select(g, g.pure(G + "IsGamePaused"), "", words)
    g.branch(g.pure(S + "NotEqual_StrStr", A=words, B=g.get("HintWords")))
    g.set("HintWords", words)
    g.run(WME + "SetHint", target=g.get("HintWidget"), Words=g.get("HintWords"))


def start_pour(g, me):
    """In UseDrinks, after the refusals (pourIn's checks passed): the job starts; the amount lands in TickPour."""
    room = g.op("Subtract_DoubleDouble", A=g.get("GlassCap"), B=g.item(g.get("GlassMl"), g.get("Found")))
    g.set("PourGot", g.op("FMin", A=g.get("PourMl"), B=g.op("FMin", A=room, B=g.get("MilkMl"))))
    g.set("PourFrom", g.item(g.get("GlassMl"), g.get("Found")))
    g.set("PourStart", g.pure(G + "GetTimeSeconds"))
    g.set("PourThing", g.get("Carton"))
    g.set("PourTime", g.get("PourSeconds"))
    g.set("PourBeer", -1)
    g.set("PourLabel", _cat(g, "Hälla mjölk i ", g.item(g.get("GlassNames"), g.get("Found"))))
    _put(g, "GlassDrink", g.get("Found"), 0)
    g.set("PourIndex", g.get("Found"))
    g.run(me + "ShowKind", Index=g.get("Found"))  # #2914: milk's own material (the glass may have held water before)
    g.run(me + "StartTilt", At=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Glasses"), g.get("Found"))))


def start_sip(g):
    """In DrinkHeld, after a sip is taken: the glass rises and tips (TickSip)."""
    g.set("SipIndex", g.get("Found"))
    g.set("SipThing", g.item(g.get("Glasses"), g.get("Found")))
    g.set("SipDuration", g.get("SipSeconds"))
    ox, oy, oz = SIP_OFFSET  # web (x right, y up, z back) in m -> Unreal camera (X forward, Y right, Z up) in cm
    g.set("SipVector", g.op("MakeVector", X=-oz * 100, Y=ox * 100, Z=oy * 100))
    g.set("SipPitch", math.degrees(SIP_TIP))
    g.set("SipRoll", 0.0)
    g.set("SipStart", g.pure(G + "GetTimeSeconds"))
    g.set("Gulped", False)
