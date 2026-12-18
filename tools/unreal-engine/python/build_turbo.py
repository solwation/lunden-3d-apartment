"""#2835: build Lunden's "Kaffeturbo!" (src/turbo.js, TURBO in src/config.js, #217) under Content/Lunden/Generated/Turbo/.

    run-python.ps1 tools/unreal-engine/python/build_turbo.py [--force | --check | --class-only]

Inputs: tools/unreal-engine/turbo-contract.json (export-turbo.mjs: TURBO, CUPS.sip, PLAYER speeds/FOV, MUSIC.game[0]
and real src/turbo.js fixtures) and music/inertia.ogg. Everything it writes is generated (ignored by Git) and one
BP_LundenTurbo actor (tag lunden:turbo, turbo:2835) is placed in the always-loaded Level_l1007_interaction (after
build_interaction.py, as build_lounge_tv.py / build_changelog_note.py / build_todo_notes.py):

  SM_LundenTurbo       dedicated SoundSubmix for isolated silent recording in tests/test_turbo.py
  SW_LundenTurboMusic  music/inertia.ogg (SC_LundenMusic, SM_LundenTurbo, looping=True, PLAY_WHEN_SILENT)
  SW_LundenCoffeeGulp  baked src/audio.js sfx.gulp (SC_LundenEffects, played on each coffee sip)
  WBP_LundenTurbo      "Kaffeturbo!" HUD banner (pop -> small top-center with progress bar, blinking in the last 5 s)
                       and animated rainbow edge glow
  BP_LundenTurbo       watches BP_LundenCoffee.CoffeeDrunkTotal (fed by DrinkHeldCoffee via BP_LundenDrinks.DrinkHeld),
                       applies src/turbo.js's exact cup threshold (3 cups within 300 real s), 120 s duration (extendable
                       up to 240 s), ease-in/ease-out speed multiplier (1.8x walk, indoor/outdoor sprint and crouch),
                       wider vertical FOV (+6 deg via view_fov horizontal formula), looping music (1.25x pitch in the
                       last 5 s) and HUD; ticks after BP_LundenPlayer via AddTickPrerequisiteActor so UpdateSprint's
                       speed is always scaled cleanly. Leaves speed and FOV untouched when idle.
                       FovHeld (set by the hand's raised binoculars, binoculars_hand.py, #2897) keeps its FOV off the
                       camera, as src/main.js's binoculars.fov(PLAYER.fov + TURBO.fov * k): the zoom wins.
Ends with LUNDEN_TURBO_OK. --class-only (#3188, build_hand_classes.py) only rebuilds the stale widget and Blueprint, never
the level or the stamp, and ends with LUNDEN_TURBO_CLASS_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import turbo_audio  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_pilot_doors import blueprint  # noqa: E402
from build_stats import count_function  # noqa: E402  #2876

FOLDER = turbo_audio.FOLDER
PATH = FOLDER + "/BP_LundenTurbo"
WIDGET = FOLDER + "/WBP_LundenTurbo"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
STEP_SURFACE = "/Game/Lunden/Player/BPC_LundenStepSurface"
TAG = "lunden:turbo"
OWNER_TAG = "turbo:2835"
STAMP_TAG = "Lunden.TurboHash"
ME = pp.class_path(PATH) + ":"
WME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
CAMERA = "/Script/Engine.PlayerCameraManager"
CHARACTER = "/Script/Engine.Character"
MOVE = "/Script/Engine.CharacterMovementComponent"
A = "KismetArrayLibrary:"
G = "GameplayStatics:"
K = "KismetSystemLibrary:"

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/turbo-contract.json"
DISK = PROJECT / "Content" / FOLDER.removeprefix("/Game/")
STAMP = DISK / "turbo-stamp.json"

FUNCTIONS = (
    "CountStat", "Now", "StartMusic", "StopMusic", "UpdateMusic", "StartTurbo", "StopTurbo",
    "Drink", "PollCoffee", "StepTurbo", "ApplyPlayer", "UpdateHud", "TickTurbo",
)


def srgb(c):
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def valid(g, obj):
    return g.pure(K + "IsValid", Object=obj)


def merge(g, *execs):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for pin in execs:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return node


def make_widget(contract):
    """Build WBP_LundenTurbo: rainbow edge strips and top-center 'Kaffeturbo!' banner + progress bar."""
    t = contract["turbo"]
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    # Delete partial/stale widget tree when rebuilding so InvalidationBox wrappers are created cleanly.
    if pp.ASSETS.does_asset_exist(WIDGET):
        existing = pp.ASSETS.load_asset(WIDGET)
        if not existing or not lookup(existing, "EdgeTopBox"):
            pp.ASSETS.delete_asset(WIDGET)
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())

    if not lookup(bp, "EdgeTopBox"):
        # InvalidationBoxes are Blueprint variables (as build_sonos.py and river_dive.py); reach Borders via GetContent.
        add(bp, u.CanvasPanel, "Root", "")
        edges = (
            ("EdgeTop", (0.0, 0.0), (1.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 18.0)),
            ("EdgeBottom", (0.0, 1.0), (1.0, 1.0), (0.0, 1.0), (0.0, 0.0), (0.0, 18.0)),
            ("EdgeLeft", (0.0, 0.0), (0.0, 1.0), (0.0, 0.0), (0.0, 18.0), (18.0, -36.0)),
            ("EdgeRight", (1.0, 0.0), (1.0, 1.0), (1.0, 0.0), (0.0, 18.0), (18.0, -36.0)),
        )
        for name, amin, amax, align, pos, size in edges:
            box = add(bp, u.InvalidationBox, name + "Box", "Root")
            box.set_editor_property("can_cache", False)
            slot = box.get_editor_property("slot")
            slot.set_anchors(u.Anchors(minimum=u.Vector2D(*amin), maximum=u.Vector2D(*amax)))
            slot.set_alignment(u.Vector2D(*align))
            slot.set_position(u.Vector2D(*pos))
            slot.set_size(u.Vector2D(*size))
            box.set_visibility(u.SlateVisibility.COLLAPSED)
            strip = add(bp, u.Border, name, name + "Box")
            strip.set_brush_color(u.LinearColor(1.0, 0.3, 0.3, 0.0))

        banner_box = add(bp, u.InvalidationBox, "BannerBox", "Root")
        banner_box.set_editor_property("can_cache", False)
        slot = banner_box.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0.5, 0.0), maximum=u.Vector2D(0.5, 0.0)))
        slot.set_alignment(u.Vector2D(0.5, 0.0))
        slot.set_position(u.Vector2D(0.0, 70.0))
        slot.set_auto_size(True)
        banner_box.set_visibility(u.SlateVisibility.COLLAPSED)

        banner = add(bp, u.Border, "Banner", "BannerBox")
        banner.set_padding(u.Margin(18.0, 8.0, 18.0, 8.0))
        banner.set_brush_color(u.LinearColor(srgb(24), srgb(16), srgb(18), 0.72))

        add(bp, u.VerticalBox, "Body", "Banner")
        label_wrap = add(bp, u.InvalidationBox, "LabelWrap", "Body")
        label_wrap.set_editor_property("can_cache", False)
        label = add(bp, u.TextBlock, "LabelText", "LabelWrap")
        font = label.get_editor_property("font")
        font.set_editor_property("size", 24)
        label.set_editor_property("font", font)
        label.set_text(u.Text(t["label"]))
        label.set_editor_property("justification", u.TextJustify.CENTER)
        label.set_editor_property("min_desired_width", 180.0)
        label.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1.0, 1.0, 1.0, 1.0)))
        label.set_shadow_offset(u.Vector2D(0.0, 2.0))
        label.set_shadow_color_and_opacity(u.LinearColor(srgb(184), srgb(67), srgb(46), 0.95))

        bar_wrap = add(bp, u.InvalidationBox, "BarWrap", "Body")
        bar_wrap.set_editor_property("can_cache", False)
        bar = add(bp, u.ProgressBar, "TimeBar", "BarWrap")
        bar.set_percent(1.0)

    bar = lookup(bp, "TimeBar")
    bar.set_fill_color_and_opacity(u.LinearColor(srgb(242), srgb(194), srgb(48), 1.0))
    style = bar.get_editor_property("widget_style")
    track = style.get_editor_property("background_image")
    track.set_editor_property("tint_color", u.SlateColor(specified_color=u.LinearColor(0.12, 0.12, 0.14, 0.55)))
    style.set_editor_property("background_image", track)
    bar.set_editor_property("widget_style", style)
    pp.compiled(bp)

    fn_inputs = (
        ("Visible", pp.BOOL), ("Pop", pp.BOOL), ("Ending", pp.BOOL),
        ("Percent", pp.REAL), ("EdgeAlpha", pp.REAL), ("HueDeg", pp.REAL), ("BlinkOn", pp.BOOL),
    )
    if "UpdateTurboHud" in map(str, pp.BP.list_graph_names(bp)):
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "UpdateTurboHud")
        entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {name: pp.out(entry, name) for name, _ in fn_inputs}
    else:
        g, p = pp.function(bp, "UpdateTurboHud", fn_inputs)

    # Rainbow edge glow
    edge_on = g.op("Greater_DoubleDouble", A=p["EdgeAlpha"], B=0.001)
    edge_off = g.fork(g.branch(edge_on), 450)
    colour = g.op("HSVToRGB", H=p["HueDeg"], S=0.85, V=0.95, A=g.op("Multiply_DoubleDouble", A=p["EdgeAlpha"], B=0.65))
    for name in ("EdgeTopBox", "EdgeBottomBox", "EdgeLeftBox", "EdgeRightBox"):
        g.run(UMG + "Widget:SetVisibility", g.get(name), InVisibility="SelfHitTestInvisible")
        border = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(name)), ["CastToBorder"], u.Border.static_class())
        g.run(UMG + "Border:SetBrushColor", border, InBrushColor=colour)
        edge_off.run(UMG + "Widget:SetVisibility", edge_off.get(name), InVisibility="Collapsed")
    merge(g, edge_off.exec)

    # Banner visibility, pop transform, progress bar and ending blink
    hide = g.fork(g.branch(p["Visible"]), 950)
    hide.run(UMG + "Widget:SetVisibility", hide.get("BannerBox"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("BannerBox"), InVisibility="SelfHitTestInvisible")
    scale = g.op("SelectFloat", A=2.2, B=1.0, bPickA=p["Pop"])
    shift_y = g.op("SelectFloat", A=210.0, B=0.0, bPickA=p["Pop"])
    g.run(UMG + "Widget:SetRenderScale", target=g.get("BannerBox"), Scale=g.op("MakeVector2D", X=scale, Y=scale))
    g.run(UMG + "Widget:SetRenderTranslation", target=g.get("BannerBox"), Translation=g.op("MakeVector2D", X=0.0, Y=shift_y))
    dim = g.op("BooleanAND", A=p["Ending"], B=p["BlinkOn"])
    opacity = g.op("SelectFloat", A=0.35, B=1.0, bPickA=dim)
    g.run(UMG + "Widget:SetRenderOpacity", target=g.get("BannerBox"), InOpacity=opacity)

    # Show progress bar after the initial 1.8 s pop
    bar_hide = g.fork(g.branch(g.op("Not_PreBool", A=p["Pop"])), 1300)
    bar_hide.run(UMG + "Widget:SetVisibility", bar_hide.get("BarWrap"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("BarWrap"), InVisibility="SelfHitTestInvisible")
    bar_widget = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("BarWrap")),
                        ["CastToProgressBar"], u.ProgressBar.static_class())
    g.run(UMG + "ProgressBar:SetPercent", bar_widget, InPercent=p["Percent"])
    merge(g, bar_hide.exec, hide.exec)

    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def build_blueprint(contract, waves, widget_cls):
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)

    sound_type = pp.BP.get_object_reference_type(u.SoundBase.static_class())
    audio_comp_type = pp.BP.get_object_reference_type(u.AudioComponent.static_class())
    widget_type = pp.BP.get_object_reference_type(widget_cls)

    t = contract["turbo"]
    pl = contract["player"]
    coffee_cls = u.load_class(None, pp.class_path(COFFEE))
    player_cls = u.load_class(None, pp.class_path(PLAYER))
    if not coffee_cls:
        raise RuntimeError("Build BP_LundenCoffee first (build_coffee.py)")
    if not player_cls:
        raise RuntimeError("Build BP_LundenPlayer first (build_player.py)")

    kinds = {
        # Config from turbo-contract.json
        "CupsNeeded": pp.REAL, "WindowSeconds": pp.REAL, "TurboSeconds": pp.REAL, "MaxSeconds": pp.REAL,
        "ExtendFactor": pp.REAL, "TurboSpeed": pp.REAL, "TurboFov": pp.REAL, "BaseVerticalFov": pp.REAL,
        "AspectRatio": pp.REAL, "CrouchFactor": pp.REAL, "EndingSeconds": pp.REAL, "EndingRate": pp.REAL,
        "EaseInRate": pp.REAL, "EaseOutRate": pp.REAL, "KFloor": pp.REAL, "PopSeconds": pp.REAL,
        "EdgeOpacity": pp.REAL, "HueSeconds": pp.REAL, "BlinkSeconds": pp.REAL,
        "MusicVolume": pp.REAL, "GulpVolume": pp.REAL,
        "TurboMusic": sound_type, "GulpSound": sound_type,
        # Live state (editable so PIE tests can read/assert everything)
        "SipTimes": pp.array(pp.REAL), "SipAmounts": pp.array(pp.REAL),
        "KeepTimes": pp.array(pp.REAL), "KeepAmounts": pp.array(pp.REAL),
        "UntilTime": pp.REAL, "StartedAt": pp.REAL, "K": pp.REAL, "SpeedFactor": pp.REAL, "LeftSeconds": pp.REAL,
        "Active": pp.BOOL, "Ending": pp.BOOL, "WasActive": pp.BOOL, "WasBoosted": pp.BOOL,
        "Count": pp.INT, "MusicStarts": pp.INT, "MusicStops": pp.INT, "MusicRate": pp.REAL, "MusicPlaying": pp.BOOL,
        "CurrentHorizontalFov": pp.REAL, "AppliedWalkSpeed": pp.REAL, "AppliedCrouchSpeed": pp.REAL,
        "SeenCoffeeTotal": pp.REAL, "SipTotalInWindow": pp.REAL, "Ordered": pp.BOOL, "HudVisible": pp.BOOL,
        "ClockOverride": pp.REAL, "FovHeld": pp.BOOL,
        "RunningTotal": pp.REAL, "PruneCutoff": pp.REAL, "NowTime": pp.REAL, "DeltaCoffee": pp.REAL,
        "BaseSpeed": pp.REAL, "NextK": pp.REAL, "WantRate": pp.REAL,
        "MusicVoice": audio_comp_type, "HudWidget": widget_type,
    }
    pp.variables(bp, kinds)
    for name in kinds:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump (StartTurbo counts `turbo`)

    # 1. Now() -> Time (pure): ClockOverride when >= 0 (deterministic rule tests), else GameplayStatics.GetTimeSeconds()
    g, _ = pp.function(bp, "Now", [], [("Time", pp.REAL)], pure=True)
    ovr = g.get("ClockOverride")
    use_ovr = g.op("GreaterEqual_DoubleDouble", A=ovr, B=0.0)
    g.ret(Time=g.op("SelectFloat", A=ovr, B=g.pure(G + "GetTimeSeconds"), bPickA=use_ovr))

    # 2. StartMusic(): spawn looping 2D SW_LundenTurboMusic on SC_LundenMusic / SM_LundenTurbo
    g, _ = pp.function(bp, "StartMusic")
    g.branch(g.op("Not_PreBool", A=g.get("MusicPlaying")))
    g.set("MusicPlaying", True)
    g.set("MusicRate", 1.0)
    g.set("MusicStarts", g.op("Add_IntInt", A=g.get("MusicStarts"), B=1))
    voice = g.pure(G + "SpawnSound2D", Sound=g.get("TurboMusic"), VolumeMultiplier=g.get("MusicVolume"),
                   PitchMultiplier=1.0, StartTime=0.0, bPersistAcrossLevelTransition=False, bAutoDestroy=False)
    g.set("MusicVoice", voice)

    # 3. StopMusic(): stop and destroy the looping AudioComponent
    g, _ = pp.function(bp, "StopMusic")
    g.branch(g.get("MusicPlaying"))
    g.set("MusicPlaying", False)
    g.set("MusicRate", 1.0)
    g.set("MusicStops", g.op("Add_IntInt", A=g.get("MusicStops"), B=1))
    g.branch(valid(g, g.get("MusicVoice")))
    g.run("AudioComponent:Stop", target=g.get("MusicVoice"))
    g.run("ActorComponent:K2_DestroyComponent", target=g.get("MusicVoice"))
    g.step(g.g.add_set_member_variable_node("MusicVoice"))

    # 4. UpdateMusic(): start/stop with Active, adjust pitch to EndingRate (1.25) during the last EndingSeconds
    g, _ = pp.function(bp, "UpdateMusic")
    off = g.fork(g.branch(g.get("Active")), 500)
    off.run(ME + "StopMusic")
    g.run(ME + "StartMusic")
    g.set("WantRate", g.op("SelectFloat", A=g.get("EndingRate"), B=1.0, bPickA=g.get("Ending")))
    diff = g.op("Abs", A=g.op("Subtract_DoubleDouble", A=g.get("WantRate"), B=g.get("MusicRate")))
    g.branch(g.op("Greater_DoubleDouble", A=diff, B=0.001))
    g.set("MusicRate", g.get("WantRate"))
    g.branch(valid(g, g.get("MusicVoice")))
    g.run("AudioComponent:SetPitchMultiplier", target=g.get("MusicVoice"), NewPitchMultiplier=g.get("MusicRate"))

    # 5. StartTurbo(): src/turbo.js Turbo.start()
    g, _ = pp.function(bp, "StartTurbo")
    g.set("NowTime", g.pure(ME + "Now", result="Time"))
    g.set("StartedAt", g.get("NowTime"))
    g.set("UntilTime", g.op("Add_DoubleDouble", A=g.get("NowTime"), B=g.get("TurboSeconds")))
    g.run(A + "Array_Clear", TargetArray=g.get("SipTimes"))
    g.run(A + "Array_Clear", TargetArray=g.get("SipAmounts"))
    g.set("SipTotalInWindow", 0.0)
    g.set("Count", g.op("Add_IntInt", A=g.get("Count"), B=1))
    g.run(ME + "CountStat", Key="turbo", Amount=1)  # main.js turbo.onStart: bump('turbo') (#2876)
    g.set("Active", True)
    g.set("LeftSeconds", g.get("TurboSeconds"))

    # 6. StopTurbo(): src/turbo.js Turbo.stop()
    g, _ = pp.function(bp, "StopTurbo")
    g.set("UntilTime", -1.0)
    g.set("Active", False)
    g.set("Ending", False)
    g.set("LeftSeconds", 0.0)
    g.run(ME + "StopMusic")

    # 7. Drink(Coffee): src/turbo.js Turbo.drink(coffee)
    g, p = pp.function(bp, "Drink", [("Coffee", pp.REAL)])
    g.branch(g.op("Greater_DoubleDouble", A=p["Coffee"], B=0.0))
    g.set("NowTime", g.pure(ME + "Now", result="Time"))
    left = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("UntilTime"), B=g.get("NowTime")))
    inactive = g.fork(g.branch(g.op("Greater_DoubleDouble", A=left, B=0.0)), 650)
    # Active: extend until = min(now + MaxSeconds, until + ExtendFactor * coffee / CupsNeeded * TurboSeconds)
    add_sec = g.op("Multiply_DoubleDouble",
                   A=g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("ExtendFactor"), B=p["Coffee"]),
                          B=g.get("CupsNeeded")),
                   B=g.get("TurboSeconds"))
    cap = g.op("Add_DoubleDouble", A=g.get("NowTime"), B=g.get("MaxSeconds"))
    g.set("UntilTime", g.op("FMin", A=cap, B=g.op("Add_DoubleDouble", A=g.get("UntilTime"), B=add_sec)))
    g.set("LeftSeconds", g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("UntilTime"), B=g.get("NowTime"))))
    # Inactive: prune sips with (now - s.t) >= WindowSeconds, append this sip, trigger if total >= CupsNeeded - 1e-6
    h = inactive
    h.set("PruneCutoff", h.op("Subtract_DoubleDouble", A=h.get("NowTime"), B=h.get("WindowSeconds")))
    h.run(A + "Array_Clear", TargetArray=h.get("KeepTimes"))
    h.run(A + "Array_Clear", TargetArray=h.get("KeepAmounts"))
    h.set("RunningTotal", 0.0)
    sip_t, idx, done = h.loop(h.get("SipTimes"))
    h.branch(h.op("Greater_DoubleDouble", A=sip_t, B=h.get("PruneCutoff")))
    h.run(A + "Array_Add", TargetArray=h.get("KeepTimes"), NewItem=sip_t)
    amt = h.item(h.get("SipAmounts"), idx)
    h.run(A + "Array_Add", TargetArray=h.get("KeepAmounts"), NewItem=amt)
    h.set("RunningTotal", h.op("Add_DoubleDouble", A=h.get("RunningTotal"), B=h.item(h.get("SipAmounts"), idx)))
    tail = h.fork(done, 1150)
    tail.run(A + "Array_Add", TargetArray=tail.get("KeepTimes"), NewItem=tail.get("NowTime"))
    tail.run(A + "Array_Add", TargetArray=tail.get("KeepAmounts"), NewItem=p["Coffee"])
    tail.set("RunningTotal", tail.op("Add_DoubleDouble", A=tail.get("RunningTotal"), B=p["Coffee"]))
    tail.set("SipTimes", tail.get("KeepTimes"))
    tail.set("SipAmounts", tail.get("KeepAmounts"))
    tail.set("SipTotalInWindow", tail.get("RunningTotal"))
    threshold = tail.op("Subtract_DoubleDouble", A=tail.get("CupsNeeded"), B=1e-6)
    tail.branch(tail.op("GreaterEqual_DoubleDouble", A=tail.get("RunningTotal"), B=threshold))
    tail.run(ME + "StartTurbo")

    # 8. PollCoffee(): watch BP_LundenCoffee.CoffeeDrunkTotal and forward each new sip to Drink() + gulp sound
    g, _ = pp.function(bp, "PollCoffee")
    found = g.pure(G + "GetActorOfClass", ActorClass=pp.class_path(COFFEE))
    g.branch(valid(g, found))
    as_coffee = g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee_cls)
    total = g.get("CoffeeDrunkTotal", pp.class_path(COFFEE), as_coffee)
    g.set("DeltaCoffee", g.op("Subtract_DoubleDouble", A=total, B=g.get("SeenCoffeeTotal")))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("DeltaCoffee"), B=1e-6))
    g.set("SeenCoffeeTotal", total)
    g.run(G + "PlaySound2D", Sound=g.get("GulpSound"), VolumeMultiplier=g.get("GulpVolume"))
    g.run(ME + "Drink", Coffee=g.get("DeltaCoffee"))

    # 9. StepTurbo(DeltaSeconds): src/turbo.js Turbo.update(dt)
    g, p = pp.function(bp, "StepTurbo", [("DeltaSeconds", pp.REAL)])
    g.set("NowTime", g.pure(ME + "Now", result="Time"))
    g.set("LeftSeconds", g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("UntilTime"), B=g.get("NowTime"))))
    g.set("Active", g.op("Greater_DoubleDouble", A=g.get("LeftSeconds"), B=0.0))
    target_k = g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("Active"))
    rate = g.op("SelectFloat", A=g.get("EaseInRate"), B=g.get("EaseOutRate"), bPickA=g.get("Active"))
    alpha = g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=p["DeltaSeconds"], B=rate))
    next_k = g.op("Add_DoubleDouble", A=g.get("K"),
                  B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=target_k, B=g.get("K")), B=alpha))
    g.set("NextK", next_k)
    g.set("K", g.op("SelectFloat", A=0.0, B=g.get("NextK"), bPickA=g.op("Less_DoubleDouble", A=g.get("NextK"), B=g.get("KFloor"))))
    g.set("SpeedFactor", g.op("Add_DoubleDouble", A=1.0,
                              B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("TurboSpeed"), B=1.0), B=g.get("K"))))
    g.set("Ending", g.op("BooleanAND", A=g.get("Active"), B=g.op("Less_DoubleDouble", A=g.get("LeftSeconds"), B=g.get("EndingSeconds"))))
    g.set("WasActive", g.get("Active"))
    g.run(ME + "UpdateMusic")

    # 10. ApplyPlayer(): scale BP_LundenPlayer movement speed and camera FOV while K > 0, restore once when K returns to 0
    g, _ = pp.function(bp, "ApplyPlayer")
    need_apply = g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("K"), B=0.0), B=g.get("WasBoosted"))
    g.branch(need_apply)
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    g.branch(valid(g, pawn))
    g.branch(g.pure("Pawn:IsLocallyControlled", target=pawn))
    who = g.cast(pawn, ["CastToCharacter"], u.Character.static_class(), player_cls)
    # Determine base speed (WalkSpeed, or RunSpeed/RunOutdoorSpeed while Running)
    pcls = pp.class_path(PLAYER)
    walk_spd = g.get("WalkSpeed", pcls, who)
    g.set("BaseSpeed", walk_spd)
    not_running = g.fork(g.branch(g.get("Running", pcls, who)), 650)
    step_comp = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(STEP_SURFACE))
    no_step = g.fork(g.branch(valid(g, step_comp)), 450)
    no_step.set("BaseSpeed", no_step.get("RunSpeed", pcls, who))
    step_typed = pp.cast_component(g, step_comp, STEP_SURFACE)
    info = g.node_of(pp.class_path(STEP_SURFACE) + ":FeetInfo", target=step_typed)
    g.set("BaseSpeed", g.op("SelectFloat", A=g.get("RunOutdoorSpeed", pcls, who), B=g.get("RunSpeed", pcls, who),
                            bPickA=pp.out(info, "Outdoor")))
    merge(g, no_step.exec, not_running.exec)
    g.set("AppliedWalkSpeed", g.op("Multiply_DoubleDouble", A=g.get("BaseSpeed"), B=g.get("SpeedFactor")))
    crouch_base = g.op("Multiply_DoubleDouble", A=g.get("WalkSpeed", pcls, who), B=g.get("CrouchFactor"))
    g.set("AppliedCrouchSpeed", g.op("Multiply_DoubleDouble", A=crouch_base, B=g.get("SpeedFactor")))
    move = g.get("CharacterMovement", CHARACTER, who)
    g.set("MaxWalkSpeed", g.get("AppliedWalkSpeed"), MOVE, move)
    g.set("MaxWalkSpeedCrouched", g.get("AppliedCrouchSpeed"), MOVE, move)
    # Camera FOV: horizontal(BaseVerticalFov + TurboFov * K) at AspectRatio
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    # (#2897: not while the binoculars hold the view: their zoom is baseFov / zoom whatever the turbo, src/binoculars.js fov)
    no_cam = g.fork(g.branch(g.op("BooleanAND", A=valid(g, cam), B=g.op("Not_PreBool", A=g.get("FovHeld")))), 1050)
    vert = g.op("Add_DoubleDouble", A=g.get("BaseVerticalFov"), B=g.op("Multiply_DoubleDouble", A=g.get("TurboFov"), B=g.get("K")))
    half_tan = g.op("DegTan", A=g.op("Multiply_DoubleDouble", A=vert, B=0.5))
    horiz = g.op("Multiply_DoubleDouble", A=g.op("DegAtan", A=g.op("Multiply_DoubleDouble", A=half_tan, B=g.get("AspectRatio"))), B=2.0)
    g.set("CurrentHorizontalFov", horiz)
    g.set("DefaultFOV", g.get("CurrentHorizontalFov"), CAMERA, cam)
    merge(g, no_cam.exec)
    g.set("WasBoosted", g.op("Greater_DoubleDouble", A=g.get("K"), B=0.0))

    # 11. UpdateHud(): lazy-create WBP_LundenTurbo and update banner/bar/rainbow edge
    g, _ = pp.function(bp, "UpdateHud")
    want_hud = g.op("BooleanOR", A=g.get("Active"), B=g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("K"), B=0.0), B=g.get("HudVisible")))
    g.branch(want_hud)
    make = g.fork(g.branch(valid(g, g.get("HudWidget"))), 600)
    pc = make.pure(G + "GetPlayerController", PlayerIndex=0)
    no_pc = make.fork(make.branch(valid(make, pc)), 900)
    w = make.named("UserInterface|CreateWidget")
    pp.feed(w, "Class", pp.class_path(WIDGET))
    pp.feed(w, "OwningPlayer", pc)
    make.step(w)
    make.set("HudWidget", pp.out(w, "ReturnValue"))
    make.run(UMG + "UserWidget:AddToViewport", make.get("HudWidget"), ZOrder=5)
    merge(g, make.exec, no_pc.exec)
    g.branch(valid(g, g.get("HudWidget")))
    now_t = g.pure(ME + "Now", result="Time")
    pop = g.op("BooleanAND", A=g.get("Active"),
               B=g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now_t, B=g.get("StartedAt")), B=g.get("PopSeconds")))
    pct = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.get("LeftSeconds"), B=g.get("TurboSeconds")), Min=0.0, Max=1.0)
    edge_alpha = g.op("Multiply_DoubleDouble", A=g.get("EdgeOpacity"), B=g.get("K"))
    hue_raw = g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=now_t, B=g.get("HueSeconds")), B=360.0)
    hue = pp.out(g.node_of("KismetMathLibrary:FMod", Dividend=g.op("Abs", A=hue_raw), Divisor=360.0), "Remainder")
    blink_rem = pp.out(g.node_of("KismetMathLibrary:FMod", Dividend=g.op("Abs", A=now_t), Divisor=g.get("BlinkSeconds")), "Remainder")
    blink_on = g.op("GreaterEqual_DoubleDouble", A=blink_rem, B=g.op("Multiply_DoubleDouble", A=g.get("BlinkSeconds"), B=0.5))
    g.set("HudVisible", g.op("BooleanOR", A=g.get("Active"), B=g.op("Greater_DoubleDouble", A=g.get("K"), B=0.0)))
    g.run(WME + "UpdateTurboHud", g.get("HudWidget"), Visible=g.get("Active"), Pop=pop, Ending=g.get("Ending"),
          Percent=pct, EdgeAlpha=edge_alpha, HueDeg=hue, BlinkOn=blink_on)

    # 12. TickTurbo(DeltaSeconds)
    g, p = pp.function(bp, "TickTurbo", [("DeltaSeconds", pp.REAL)])
    g.run(ME + "PollCoffee")
    g.run(ME + "StepTurbo", DeltaSeconds=p["DeltaSeconds"])
    g.run(ME + "ApplyPlayer")
    g.run(ME + "UpdateHud")

    # EventGraph: tick after BP_LundenPlayer (AddTickPrerequisiteActor), clean up on EndPlay
    ev = pp.events(bp)
    tick_ev = pp.event(ev, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = ev.named("Utilities|FlowControl|Sequence")
    ev.step(seq, exec_out="then_0")
    run_tick = ev.fork(pp.out(seq, "then_1"), 600)
    ev.branch(ev.op("Not_PreBool", A=ev.get("Ordered")))
    pawn = ev.pure(G + "GetPlayerPawn", PlayerIndex=0)
    ev.branch(valid(ev, pawn))
    ev.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=pawn)
    ev.set("Ordered", True)
    run_tick.run(ME + "TickTurbo", DeltaSeconds=pp.out(tick_ev, "DeltaSeconds"))

    pp.event(ev, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1000)
    ev.run(ME + "StopMusic")
    no_w = ev.fork(ev.branch(valid(ev, ev.get("HudWidget"))), 1350)
    ev.run(UMG + "Widget:RemoveFromParent", ev.get("HudWidget"))
    merge(ev, no_w.exec)
    ev.branch(ev.get("WasBoosted"))
    cam = ev.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    ev.branch(valid(ev, cam))
    ev.set("DefaultFOV", pl["fovDeg"]["normalHorizontal"], CAMERA, cam)

    pp.compiled(bp)
    cdo = u.get_default_object(bp.generated_class())
    defaults = {
        "CupsNeeded": float(t["cups"]),
        "WindowSeconds": float(t["window"]),
        "TurboSeconds": float(t["seconds"]),
        "MaxSeconds": float(t["max"]),
        "ExtendFactor": float(t["extend"]),
        "TurboSpeed": float(t["speed"]),
        "TurboFov": float(t["fov"]),
        "BaseVerticalFov": float(pl["fov"]),
        "AspectRatio": float(pl["aspect"]),
        "CrouchFactor": float(pl["crouchSpeed"]),
        "EndingSeconds": float(t["ending"]),
        "EndingRate": float(t["endingRate"]),
        "EaseInRate": float(t["easeInRate"]),
        "EaseOutRate": float(t["easeOutRate"]),
        "KFloor": float(t["kFloor"]),
        "PopSeconds": float(t["popSeconds"]),
        "EdgeOpacity": float(t["edgeOpacity"]),
        "HueSeconds": float(t["hueSeconds"]),
        "BlinkSeconds": float(t["blinkSeconds"]),
        "MusicVolume": float(t["effectiveVolume"]),
        "GulpVolume": float(t["masterGain"]),
        "TurboMusic": waves["music"],
        "GulpSound": waves["gulp"],
        "UntilTime": -1.0,
        "StartedAt": -1.0,
        "SpeedFactor": 1.0,
        "MusicRate": 1.0,
        "CurrentHorizontalFov": float(pl["fovDeg"]["normalHorizontal"]),
        "ClockOverride": -1.0,
    }
    for name, value in defaults.items():
        cdo.set_editor_property(name, value)
    save(bp)
    return bp.generated_class()


def install_in_level(cls, signature):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = maps.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Could not load {LEVEL} (run build_interaction.py first)")
    for old in actors.get_all_level_actors():
        if old.actor_has_tag(OWNER_TAG) or old.actor_has_tag(TAG):
            if not actors.destroy_actor(old):
                raise RuntimeError("Could not remove previous BP_LundenTurbo actor")
    actor = actors.spawn_actor_from_class(cls, u.Vector(450.0, 200.0, 150.0))
    if not actor:
        raise RuntimeError("Could not spawn BP_LundenTurbo")
    actor.set_actor_label("Lunden Kaffeturbo")
    actor.tags = [u.Name(TAG), u.Name(OWNER_TAG)]
    if not maps.save_map(world, LEVEL):
        raise RuntimeError(f"Could not save {LEVEL}")
    return signature


def level_has_turbo():
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = maps.load_map(LEVEL)
    if not world:
        return False
    return any(a.actor_has_tag(TAG) and a.actor_has_tag(OWNER_TAG) for a in actors.get_all_level_actors())


def packages():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(DISK.iterdir()) if p.suffix in (".uasset", ".umap")} if DISK.is_dir() else {}


def compute_signature(contract):
    h = hashlib.sha256()
    for path in (CONTRACT, Path(__file__), Path(turbo_audio.__file__), Path(pp.__file__)):
        h.update(path.read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    ogg = REPO / contract["track"]["files"][0]
    h.update(hashlib.sha256(ogg.read_bytes()).hexdigest().encode())
    return h.hexdigest()


def main(argv):
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract.get("formatVersion") != 1 or contract.get("kind") != "lunden-turbo-contract":
        raise RuntimeError(f"{CONTRACT}: invalid contract (run node tools/unreal-engine/export-turbo.mjs)")
    signature = compute_signature(contract)
    state = json.loads(STAMP.read_text(encoding="utf-8")) if STAMP.is_file() else {}
    current = state.get("signature") == signature and state.get("files") == packages()
    if "--class-only" in argv:
        # #3188: the versioned hand reads BP_LundenTurbo (FovHeld), so sync-import.ps1 brings the class up to date
        # before the first step that compiles the hand (build_hand_classes.py). The level is left alone (it may not
        # exist yet), and so is the stamp: the ordinary step after build_interaction.py places the actor again.
        if not current:
            waves = turbo_audio.build(PROJECT, REPO, contract)
            build_blueprint(contract, waves, make_widget(contract))
            u.log("LUNDEN_TURBO rebuilt the class ahead of the hand")
        u.log(f"LUNDEN_TURBO_CLASS_OK {signature[:16]}")
        return
    exact = current and level_has_turbo()
    if "--check" in argv:
        if not exact:
            raise RuntimeError("Kaffeturbo assets are missing or stale: run build_turbo.py")
    elif "--force" in argv or not exact:
        waves = turbo_audio.build(PROJECT, REPO, contract)
        widget_cls = make_widget(contract)
        cls = build_blueprint(contract, waves, widget_cls)
        install_in_level(cls, signature)
        STAMP.parent.mkdir(parents=True, exist_ok=True)
        STAMP.write_text(json.dumps({"signature": signature, "files": packages()}, indent=1) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_TURBO_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
