"""#2897: the binoculars' scope in BPC_LundenHand (src/binoculars.js setZoom/stepZoom/fov/lookScale, src/main.js wheel).

With the binoculars (`interaction.binoculars.id`, a carry item) in the hand, the right mouse button (the pad's LT) raises
and lowers them. Raised, the view's vertical angle is BINOCULARS.baseFov / zoom (zooms 2/4/8, each raising starts at
zoomStart), turned into the camera manager's horizontal DefaultFOV as build_turbo.py does (view_fov.ASPECT), looking turns
slower (the player's LookDegrees × sensitivity / zoom, put back on lowering) and the binoculars themselves are hidden
(their barrels would fill the view). The wheel steps the magnification while they are raised and then is the scope's only:
the hand's tick skips its inventory keys. They always go down when they leave the hand, and (src/main.js) in the menu and on
death (BinocularsBlocked: the game paused or the mouse shown, or the player's BlackoutT >= 0; LowerBinoculars clicks as
setZoom(false)); blocked, right mouse does not raise them. Resting keeps them up, as on the web. Riding the yard bicycle
stows the held thing, so they go down as out of the hand. The hand also ticks while the game is
paused (begin(): SetTickableWhenPaused), but paused() runs only LowerBinoculars then and skips the rest of the tick.
WBP_LundenBinoculars (build_assets) is the web's scope overlay: while they are raised the black double-circle mask
(M_LundenBinocularsMask: two round windows of BINOCULARS.mask radius, their centres offset either side of the middle, in
fractions of the shorter screen side, anti-aliased over a pixel) and the "4×" read-out at the bottom; while they are in the
hand the prompt ("Högerklick: kika" / "Högerklick: sänk kikaren", src/main.js) above it. Taking them clicks and shows
BINOCULARS.hint on the badge line (onTake); raising, lowering and each wheel step click (sfx.click, 2D: they are at the
eyes). While they are raised the arm and hand are hidden (HideScopedArm after PoseHand: the web's barrels go and the mask
covers the lower corner where its arm would be) and BP_LundenTurbo.FovHeld keeps the Kaffeturbo's wider view off the camera
(HoldTurboFov: src/main.js binoculars.fov(PLAYER.fov + TURBO.fov * k) is baseFov / zoom while zoomed, the turbo's view
otherwise; lowered, the turbo's next tick puts its view back). The mask follows the window's size when it is raised, not
while it is resized.
"""
from pathlib import Path

import unreal as u

import pad_input
import player_parts as pp
import say_hud
import view_fov

PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
HUD = "/Game/Lunden/Player/WBP_LundenBinoculars"
MASK = "/Game/Lunden/Player/M_LundenBinocularsMask"
UMG = "/Script/UMG."
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CAMERA = "/Script/Engine.PlayerCameraManager"
TURBO = "/Game/Lunden/Generated/Turbo/BP_LundenTurbo"  # build_turbo.PATH (built before the hand)
VARIABLES = {"BinocularsIndex": pp.INT, "BinocularsZoomed": pp.BOOL, "BinocularsApplied": pp.BOOL, "BinocularsStep": pp.INT,
             "BinocularsStart": pp.INT, "BinocularsZooms": pp.array(pp.REAL), "BinocularsBaseFov": pp.REAL,
             "BinocularsSensitivity": pp.REAL, "BinocularsAspect": pp.REAL, "BinocularsLook": pp.REAL,
             "BinocularsActor": pp.BP.get_object_reference_type(u.Actor.static_class()),
             "BinocularsBox": pp.BP.get_object_reference_type(u.Actor.static_class()),
             "BinocularsHeldBefore": pp.BOOL, "BinocularsClicks": pp.INT, "BinocularsHint": pp.STRING,
             "BinocularsRaise": pp.STRING, "BinocularsLower": pp.STRING,
             "BinocularsClick": pp.BP.get_object_reference_type(u.SoundBase.static_class())}
FUNCTIONS = ("EnsureBinocularsHud", "ShowBinocularsHud", "BinocularsClickNow", "BinocularsTake", "BinocularsDrop", "HoldTurboFov", "ApplyBinoculars", "HideScopedArm",
             "BinocularsBlocked", "LowerBinoculars", "UpdateBinoculars")


def mask_code(radius, offset):
    """HLSL for the mask's opacity: 1 outside both windows, 0 inside, a pixel of anti-aliasing at the rim."""
    return (f"float2 p = (UV - 0.5) * float2(SX, SY);\n"
            f"float d = min(length(p - float2(-{offset}, 0)), length(p - float2({offset}, 0)));\n"
            f"float aa = max(fwidth(d), 1e-4);\n"
            f"return saturate((d - {radius}) / aa + 0.5);")


def build_assets(row):
    """M_LundenBinocularsMask and WBP_LundenBinoculars (the overlay); returns the widget blueprint (saved)."""
    from build_drawings import ensure_asset, save
    mel = u.MaterialEditingLibrary
    mask = row.get("mask", {"radius": 0.34, "offset": 0.16})
    m = pp.ASSETS.load_asset(MASK) if pp.ASSETS.does_asset_exist(MASK) else None
    if m:
        mel.delete_all_material_expressions(m)
    else:
        folder, name = MASK.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    custom = mel.create_material_expression(m, u.MaterialExpressionCustom, -400, 0)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("code", mask_code(float(mask["radius"]), float(mask["offset"])))
    pins = []
    for name in ("UV", "SX", "SY"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    uv = mel.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -800, 0)
    mel.connect_material_expressions(uv, "", custom, "UV")
    for i, name in enumerate(("SX", "SY")):
        k = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -800, 150 + 120 * i)
        k.set_editor_property("parameter_name", name)
        k.set_editor_property("default_value", 1.0)
        mel.connect_material_expressions(k, "", custom, name)
    black = mel.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, -200)
    black.set_editor_property("constant", u.LinearColor(0, 0, 0, 1))
    mel.connect_material_property(black, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(custom, "", u.MaterialProperty.MP_OPACITY)
    mel.recompile_material(m)
    save(m)

    bp = ensure_asset(HUD, u.WidgetBlueprint, u.WidgetBlueprintFactory())

    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def holder(key, anchors, alignment, position):
        box = add(u.InvalidationBox, key, "Root")
        box.set_editor_property("can_cache", False)
        slot = box.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(*anchors[:2]), maximum=u.Vector2D(*anchors[2:])))
        slot.set_alignment(u.Vector2D(*alignment))
        if position is None:
            slot.set_offsets(u.Margin(0, 0, 0, 0))
        else:
            slot.set_position(u.Vector2D(*position))
            slot.set_auto_size(True)
        return box

    def text(key, size, bold):
        block = add(u.TextBlock, key + "Text", key)
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
        block.set_editor_property("shadow_offset", u.Vector2D(0, 1))
        block.set_editor_property("shadow_color_and_opacity", u.LinearColor(0, 0, 0, 0.9))
        block.set_editor_property("justification", u.TextJustify.CENTER)

    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root"):
        add(u.CanvasPanel, "Root")
        holder("Mask", (0, 0, 1, 1), (0, 0), None)
        image = add(u.Image, "MaskImage", "Mask")
        brush = image.get_editor_property("brush")
        brush.set_editor_property("resource_object", m)
        image.set_editor_property("brush", brush)
        # #binoculars-zoom: 700 18px, white, shadow; the web's sits 14px from the bottom, here just above the inventory bar
        holder("Read", (.5, 1, .5, 1), (.5, 1), (0, -62))
        text("Read", 18, True)
        holder("Prompt", (.5, 1, .5, 1), (.5, 1), (0, -100))  # (above the inventory, as its flashlight hint)
        text("Prompt", 15, False)
    if pp.BP.find_graph(bp, "Show"):
        pp.BP.remove_function_graph(bp, "Show")
    # Show(Zoomed, Zoom, Prompt): the mask and the read-out only while raised; the mask's windows for the screen's shape
    g, p = pp.function(bp, "Show", [("Zoomed", pp.BOOL), ("Zoom", pp.REAL), ("Prompt", pp.STRING)])
    prompt = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Prompt")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", prompt, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Prompt"]))
    for key in ("Mask", "Read"):
        g.run(UMG + "Widget:SetVisibility", target=g.get(key), InVisibility="Collapsed")
    g.branch(p["Zoomed"])
    for key in ("Mask", "Read"):
        g.run(UMG + "Widget:SetVisibility", target=g.get(key), InVisibility="HitTestInvisible")
    size = g.pure(UMG + "WidgetLayoutLibrary:GetViewportSize")
    w, h = g.op("BreakVector2D", InVec=size, result="X"), g.op("BreakVector2D", InVec=size, result="Y")
    short = g.op("FMax", A=g.op("FMin", A=w, B=h), B=1.0)
    image = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Mask")), ["CastToImage"], u.Image.static_class())
    look = g.pure(UMG + "Image:GetDynamicMaterial", target=image)
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=look, ParameterName="SX", Value=g.op("Divide_DoubleDouble", A=w, B=short))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=look, ParameterName="SY", Value=g.op("Divide_DoubleDouble", A=h, B=short))
    read = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Read")), ["CastToTextBlock"], u.TextBlock.static_class())
    words = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("Round", A=p["Zoom"])), B="×")
    g.run(UMG + "TextBlock:SetText", read, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))
    pp.compiled(bp)
    save(bp)
    return bp


def defaults(d, items, row):
    index = next((i for i, item in enumerate(items) if row and item["id"] == row["id"]), -1)
    for name, v in {"BinocularsIndex": index, "BinocularsZooms": [float(z) for z in (row or {}).get("zooms", [1.0])],
                    "BinocularsStart": int((row or {}).get("zoomStart", 0)), "BinocularsBaseFov": float((row or {}).get("baseFov", 72)),
                    "BinocularsSensitivity": float((row or {}).get("sensitivity", 1)), "BinocularsAspect": float(view_fov.ASPECT),
                    "BinocularsStep": int((row or {}).get("zoomStart", 0)),
                    "BinocularsHint": (row or {}).get("hint", ""),
                    "BinocularsRaise": (row or {}).get("prompt", {}).get("raise", ""),
                    "BinocularsLower": (row or {}).get("prompt", {}).get("lower", "")}.items():
        d.set_editor_property(name, v)
    if row:  # sfx.click, as the hob's (hob_audio.py: the web's one click sound)
        import hob_audio
        d.set_editor_property("BinocularsClick", hob_audio.build(PROJECT)["Click"])


def build(bp, me):
    pp.variables(bp, VARIABLES)
    hud_class = u.load_class(None, pp.class_path(HUD))
    pp.variables(bp, {"BinocularsHud": pp.BP.get_object_reference_type(hud_class)})
    player = u.load_class(None, pp.class_path(PLAYER))
    hud = pp.class_path(HUD)

    # EnsureBinocularsHud(): the overlay, made once and kept behind the HUD
    g, _ = pp.function(bp, "EnsureBinocularsHud")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("BinocularsHud"))))
    made = g.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", hud)
    pp.feed(made, "OwningPlayer", pc)
    g.step(made)
    g.set("BinocularsHud", pp.out(made, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("BinocularsHud"), ZOrder=-5)

    # ShowBinocularsHud(Held): the overlay for the state
    g, p = pp.function(bp, "ShowBinocularsHud", [("Held", pp.BOOL)])
    g.run(me + ":EnsureBinocularsHud")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("BinocularsHud")))
    g.run(UMG + "Widget:SetVisibility", g.get("BinocularsHud"), InVisibility="Collapsed")
    g.branch(p["Held"])
    g.run(UMG + "Widget:SetVisibility", g.get("BinocularsHud"), InVisibility="HitTestInvisible")
    zoom = g.item(g.get("BinocularsZooms"), g.get("BinocularsStep"))
    words = g.op("SelectString", A=g.get("BinocularsLower"), B=g.get("BinocularsRaise"), bPickA=g.get("BinocularsZoomed"))
    g.run(hud + ":Show", g.get("BinocularsHud"), Zoomed=g.get("BinocularsZoomed"), Zoom=zoom, Prompt=words)

    # BinocularsClickNow(): sfx.click at the eyes (2D), counted for the tests (they run with -nosound)
    g, _ = pp.function(bp, "BinocularsClickNow")
    g.set("BinocularsClicks", g.op("Add_IntInt", A=g.get("BinocularsClicks"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("BinocularsClick"))

    # BinocularsTake(): onTake: the first tick they are in the hand, a click, the overlay and the hint on the badge line
    g, _ = pp.function(bp, "BinocularsTake")
    g.branch(g.op("Not_PreBool", A=g.get("BinocularsHeldBefore")))
    g.set("BinocularsHeldBefore", True)
    g.run(me + ":BinocularsClickNow")
    g.run(me + ":ShowBinocularsHud", Held=True)
    say_hud.notice(g, g.get("BinocularsHint"))  # (last: it stops without a controller)

    # BinocularsDrop(): out of the hand: the overlay goes
    g, _ = pp.function(bp, "BinocularsDrop")
    g.branch(g.get("BinocularsHeldBefore"))
    g.set("BinocularsHeldBefore", False)
    g.run(me + ":ShowBinocularsHud", Held=False)

    # HoldTurboFov(): the Kaffeturbo keeps its view off the camera while they are raised (BP_LundenTurbo.FovHeld)
    g, _ = pp.function(bp, "HoldTurboFov")
    if pp.ASSETS.does_asset_exist(TURBO):
        turbo_cls = u.load_class(None, pp.class_path(TURBO))
        turbo = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(TURBO))
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=turbo))
        typed = g.cast(turbo, ["CastToActor"], u.Actor.static_class(), turbo_cls)
        g.set("FovHeld", g.get("BinocularsZoomed"), pp.class_path(TURBO), typed)

    # HideScopedArm(): after PoseHand: no arm or hand (either side) while they are raised
    g, _ = pp.function(bp, "HideScopedArm")
    g.branch(g.get("BinocularsZoomed"))
    g.run(me + ":HideSide", Mirrored=False)
    g.run(me + ":HideSide", Mirrored=True)

    # ApplyBinoculars(): the view for the current state (zoomed or not)
    g, _ = pp.function(bp, "ApplyBinoculars")
    zoom = g.op("SelectFloat", A=g.item(g.get("BinocularsZooms"), g.get("BinocularsStep")), B=1.0, bPickA=g.get("BinocularsZoomed"))
    vert = g.op("Divide_DoubleDouble", A=g.get("BinocularsBaseFov"), B=zoom)
    half_tan = g.op("DegTan", A=g.op("Multiply_DoubleDouble", A=vert, B=0.5))
    horiz = g.op("Multiply_DoubleDouble", A=g.op("DegAtan", A=g.op("Multiply_DoubleDouble", A=half_tan, B=g.get("BinocularsAspect"))), B=2.0)
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.set("DefaultFOV", horiz, CAMERA, cam)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    who = g.cast(pawn, ["CastToCharacter"], u.Character.static_class(), player)
    pcls = pp.class_path(PLAYER)
    first = g.branch(g.op("BooleanAND", A=g.get("BinocularsZoomed"), B=g.op("Not_PreBool", A=g.get("BinocularsApplied"))))
    g.set("BinocularsLook", g.get("LookDegrees", pcls, who))  # raised now: keep the ordinary look speed
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(first, pp.inp(join, "execute"))
    look = g.op("SelectFloat", A=g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("BinocularsLook"),
                                                                     B=g.get("BinocularsSensitivity")), B=zoom),
                B=g.get("BinocularsLook"), bPickA=g.get("BinocularsZoomed"))
    g.set("LookDegrees", look, pcls, who)
    g.set("BinocularsApplied", g.get("BinocularsZoomed"))
    g.run(me + ":HoldTurboFov")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("BinocularsActor")))
    g.run(me + ":SetCarryHidden", Thing=g.get("BinocularsActor"), GrabBox=g.get("BinocularsBox"), Hidden=g.get("BinocularsZoomed"))

    # BinocularsBlocked() -> Blocked: src/main.js lowers them in the menu (!overlay.hidden) and on death (fall.active, onDie,
    # fall.onWake) (#2897): the game is paused or shows the mouse (a menu), or the death's blackout runs (BlackoutT >= 0).
    # Not while resting: the web keeps them up on a bench or a bed.
    g, _ = pp.function(bp, "BinocularsBlocked", [], [("Blocked", pp.BOOL)])
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    owner = g.pure("ActorComponent:GetOwner")
    who = g.cast(owner, ["CastToCharacter"], u.Character.static_class(), player)
    menu = g.op("BooleanOR", A=g.pure("GameplayStatics:IsGamePaused"), B=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))
    dying = g.op("GreaterEqual_DoubleDouble", A=g.get("BlackoutT", pp.class_path(PLAYER), who), B=0)
    g.ret(Blocked=g.op("BooleanOR", A=menu, B=dying))

    # LowerBinoculars(): setZoom(false) while they are raised: the view back, a click, the raising prompt
    g, _ = pp.function(bp, "LowerBinoculars")
    g.branch(g.get("BinocularsZoomed"))
    g.set("BinocularsZoomed", False)
    g.run(me + ":ApplyBinoculars")
    g.run(me + ":BinocularsClickNow")
    g.run(me + ":ShowBinocularsHud", Held=True)

    # UpdateBinoculars(): every tick, before the inventory keys
    g, _ = pp.function(bp, "UpdateBinoculars")
    holding = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("BinocularsIndex"), B=0),
                   B=g.op("EqualEqual_IntInt", A=g.get("Held"), B=g.get("BinocularsIndex")))
    away = g.branch(holding)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    g.set("BinocularsActor", g.get("HeldActor"))
    g.set("BinocularsBox", g.get("HeldBox"))
    g.run(me + ":BinocularsTake")
    blocked = pp.out(g.run(me + ":BinocularsBlocked"), "Blocked")
    free = g.branch(g.op("Not_PreBool", A=blocked))  # (menu, death: lowered and not raised again)
    g.fork(free, g.y + 1200).run(me + ":LowerBinoculars")
    unpressed = g.branch(pad_input.key(g, pc, "RightMouseButton"))
    g.set("BinocularsZoomed", g.op("Not_PreBool", A=g.get("BinocularsZoomed")))
    g.set("BinocularsStep", g.get("BinocularsStart"))  # each raising starts at the middle step
    g.run(me + ":ApplyBinoculars")
    g.run(me + ":BinocularsClickNow")
    g.run(me + ":ShowBinocularsHud", Held=True)
    # the wheel while raised: one notch, one step within the zooms
    w = g.fork(unpressed, g.y + 400)
    w.branch(w.get("BinocularsZoomed"))
    last = w.op("Subtract_IntInt", A=w.pure("KismetArrayLibrary:Array_Length", TargetArray=w.get("BinocularsZooms")), B=1)
    up = w.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="MouseScrollUp")
    down = w.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="MouseScrollDown")
    delta = w.op("Subtract_IntInt", A=w.op("Conv_BoolToInt", InBool=up), B=w.op("Conv_BoolToInt", InBool=down))
    w.branch(w.op("NotEqual_IntInt", A=delta, B=0))
    stepped = w.op("Clamp", Value=w.op("Add_IntInt", A=w.get("BinocularsStep"), B=delta), Min=0, Max=last)
    w.branch(w.op("NotEqual_IntInt", A=stepped, B=w.get("BinocularsStep")))  # (stepZoom: a click only when it changed)
    w.set("BinocularsStep", stepped)
    w.run(me + ":ApplyBinoculars")
    w.run(me + ":BinocularsClickNow")
    w.run(me + ":ShowBinocularsHud", Held=True)
    # out of the hand: always lowered
    a = g.fork(away, g.y + 800)
    a.run(me + ":BinocularsDrop")
    a.branch(a.get("BinocularsApplied"))
    a.set("BinocularsZoomed", False)
    a.run(me + ":ApplyBinoculars")


def begin(ev):
    """In the hand's BeginPlay: the hand also ticks while the game is paused, only for paused() (#2897)."""
    ev.run("ActorComponent:SetTickableWhenPaused", bTickableWhenPaused=True)


def paused(ev, me):
    """First in the hand's tick: while the game is paused (the menu) only the scope goes down (src/main.js
    !overlay.hidden); the rest of the tick waits, as before the hand ticked when paused. Returns the unpaused chain."""
    stop = ev.branch(ev.op("Not_PreBool", A=ev.pure("GameplayStatics:IsGamePaused")))
    ev.fork(stop, ev.y + 2400).run(me + ":LowerBinoculars")
    return ev


def tick(ev, me):
    """In the hand's tick before the inventory keys; returns the chain that goes on while the scope is not raised."""
    ev.run(me + ":UpdateBinoculars")
    ev.run(me + ":HideScopedArm")  # (after PoseHand in the same tick: hidden before the frame is drawn)
    ev.branch(ev.op("Not_PreBool", A=ev.get("BinocularsZoomed")))
    return ev
