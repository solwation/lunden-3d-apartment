"""#3496: Konfigurera (index.html #configure-view, src/configureview.js, #3484): the whole screen for one piece of furniture,
a picture of it that can be turned and a line per option beside it.

WBP_LundenConfigure is the view, WBP_LundenConfigureRow one option: its name, its value and a button either way, so that a
gamepad and the arrow keys reach everything. As in storage_view.py the widgets know nothing about furniture:
furniture_configure.py fills the lines, reads `Step`, `Asked` and `Turned` each frame and draws the picture.

The picture is two captures of the piece alone, its own colours and its normals (avatar_editor_preview.py LAYERS), lit in
the material by the web's studio light, so it looks the same at any hour and in any room."""

import unreal as u

import collection_ids
import player_parts as pp
from avatar_editor_preview import LAYERS
from cinema_widget import bind, rgb
from storage_view import FOLDER, UMG, Tree, finish, inside, pad, say, widget

VIEW, ROW, MATERIAL = FOLDER + "/WBP_LundenConfigure", FOLDER + "/WBP_LundenConfigureRow", FOLDER + "/M_LundenConfigurePicture"
VIEW_METHODS = ("Begin", "End", "Ask", "SetTitle", "SetStatus", "ClearRows", "AddRow", "FocusRow", "OnPreviewKeyDown",
                "OnAnalogValueChanged", "OnMouseButtonDown", "OnMouseMove", "OnMouseButtonUp")
ROW_METHODS = ("Dress", "Less", "More")
PICTURE = 1024  # px a side
KEYS = (("cancel", ("Escape", "Gamepad_FaceButton_Right")), ("left", ("Gamepad_LeftShoulder",)), ("right", ("Gamepad_RightShoulder",)))
TURN, DRAG = 22.5, 360.0  # degrees for a press, and for a drag across the picture
BUTTONS = (("LeftButton", "‹ Vrid", "left"), ("RightButton", "Vrid ›", "right"), ("ResetButton", "Återställ original", "reset"),
           ("CancelButton", "Avbryt", "cancel"), ("MoveButton", "Flytta och spara", "move"), ("DoneButton", "Klar", "done"))
# src/configureview.js: a hemisphere (white, #b8ada0) of 1.35 and a sun (#fff4e4) of 1.6 from (-2, 4, 5); the background
# #e7e2d8. Side is the view's right, Toward the way to the lens, both flat; the web's sun stands still while the camera
# turns, here it follows the lens, so the side one looks at is never the dark one.
STUDIO = """
if (dot(Albedo, Albedo) < 1e-8) return float3(.799, .761, .687);
float3 N = Facing * rsqrt(max(dot(Facing, Facing), 1e-6));
float3 hemi = lerp(float3(.479, .418, .352), 1.0, N.z * .5 + .5);
float3 sun = normalize(Side.xyz * -2.0 + float3(0, 0, 4) + Toward.xyz * 5.0);
float3 key = float3(1, .905, .776) * saturate(dot(N, sun));
return Albedo * (1.35 * hemi + 1.6 * key) / 3.14159265 * 1.7;
"""


def picture_material():
    mel = u.MaterialEditingLibrary
    if pp.ASSETS.does_asset_exist(MATERIAL):
        mat = pp.ASSETS.load_asset(MATERIAL)
        collection_ids.clear_graph(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
    light = mel.create_material_expression(mat, u.MaterialExpressionCustom, -300, 0)
    light.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    light.set_editor_property("code", STUDIO)
    names = [name for name, _, _ in LAYERS] + ["Side", "Toward"]
    pins = []
    for name in names:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    light.set_editor_property("inputs", pins)
    for i, name in enumerate(names):
        picture = i < len(LAYERS)
        node = mel.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D if picture else u.MaterialExpressionVectorParameter,
                                              -750, i * 280)
        node.set_editor_property("parameter_name", name)
        if picture:
            node.set_editor_property("texture", pp.ASSETS.load_asset("/Engine/EngineResources/DefaultTexture"))
        if not mel.connect_material_expressions(node, "RGB" if picture else "", light, name):
            raise RuntimeError("Could not bind " + name)
    if not mel.connect_material_property(light, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire " + MATERIAL)
    mel.recompile_material(mat)
    if not pp.ASSETS.save_asset(MATERIAL, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)


def fill(widget_):
    widget_.get_editor_property("slot").set_size(u.SlateChildSize(value=1.0, size_rule=u.SlateSizeRule.FILL))


def row_tree(bp):
    t = Tree(bp)
    t.add(u.VerticalBox, "Column")
    t.add(u.HorizontalBox, "Line", "Column")
    fill(t.text("Name", "Line", "", 14, bold=True, wrap=True))
    for key, sign in (("LessButton", "‹"), ("Value", None), ("MoreButton", "›")):
        if sign is None:
            size = t.add(u.SizeBox, "ValueSize", "Line")
            size.set_width_override(190)
            pad(size, left=10, right=10)
            t.text(key, "ValueSize", "", 14, wrap=True)
            continue
        button = t.add(u.Button, key, "Line")
        button.set_editor_property("background_color", rgb(0xfffdf8))
        t.text(key + "Label", key, f"  {sign}  ", 15, bold=True, colour=0x14212c)
    pad(t.text("Help", "Column", "", 11, colour=0x5a645f, wrap=True), bottom=10)


def view_tree(bp):
    t = Tree(bp)
    t.add(u.CanvasPanel, "Root")
    page = t.add(u.Border, "Page", "Root")
    slot = page.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    page.set_brush_color(rgb(0xf1ede5))
    page.set_padding(u.Margin(28, 20, 28, 20))
    t.add(u.VerticalBox, "Body", "Page")
    t.text("Title", "Body", "Konfigurera", 26, bold=True)
    fill(t.add(u.HorizontalBox, "Main", "Body"))
    stage = t.add(u.ScaleBox, "Stage", "Main")  # (its picture is square and fills what there is room for)
    fill(stage)
    pad(stage, top=12, right=20, bottom=12)
    square = t.add(u.SizeBox, "Square", "Stage")
    square.set_width_override(PICTURE)
    square.set_height_override(PICTURE)
    t.add(u.Image, "Picture", "Square")
    side = t.add(u.SizeBox, "Side", "Main")
    side.set_width_override(520)
    t.add(u.ScrollBox, "Scroll", "Side")
    t.panel(u.VerticalBox, "Rows", "Scroll")
    pad(t.text("Status", "Body", "", 14, colour=0x8a3a1c, wrap=True), bottom=8)
    t.add(u.HorizontalBox, "Foot", "Body")
    for key, words, _ in BUTTONS:
        button = t.add(u.Button, key, "Foot")
        button.set_editor_property("background_color", rgb(0xbfe0c4 if key == "DoneButton" else 0xdfe6ea))
        pad(button, right=10)
        t.text(key + "Label", key, words, 15, bold=True, colour=0x14212c)


def show(g, key, on):
    g.run(UMG + "Widget:SetVisibility", g.get(key), InVisibility="Visible" if on else "Collapsed")


def build():
    picture_material()
    bp = widget(ROW, row_tree, ROW_METHODS, {"Step": pp.INT})
    me = pp.class_path(ROW) + ":"
    g, p = pp.function(bp, "Dress", [("Words", pp.STRING), ("Choice", pp.STRING), ("Tip", pp.STRING)])
    for key, words in (("Name", p["Words"]), ("Value", p["Choice"]), ("Help", p["Tip"])):
        say(g, key, words)
    for name, step in (("Less", -1), ("More", 1)):
        g, _ = pp.function(bp, name)
        g.set("Step", g.op("Add_IntInt", A=g.get("Step"), B=step))
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    for i, name in enumerate(("Less", "More"), 1):
        bind(g, name + "Button", 400 * i, lambda h, name=name: h.run(me + name))
    finish(bp)

    row = pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(ROW)))
    target = pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class())
    bp = widget(VIEW, view_tree, VIEW_METHODS, {"Open": pp.BOOL, "Asked": pp.STRING, "Turned": pp.REAL, "Dragging": pp.BOOL,
                                                "DragX": pp.REAL, **{name + "Target": target for name, _, _ in LAYERS}})
    me = pp.class_path(VIEW) + ":"
    owner = lambda g: g.pure(UMG + "Widget:GetOwningPlayer")  # noqa: E731
    g, _ = pp.function(bp, "Begin")
    g.set("Open", True)
    g.run(UMG + "Image:SetBrushFromMaterial", g.get("Picture"), Material=MATERIAL + "." + MATERIAL.rsplit("/", 1)[1])
    paint = g.pure(UMG + "Image:GetDynamicMaterial", g.get("Picture"))
    for name, _, kind in LAYERS:
        g.set(name + "Target", g.pure("KismetRenderingLibrary:CreateRenderTarget2D", Width=PICTURE, Height=PICTURE, Format=kind))
        g.run("MaterialInstanceDynamic:SetTextureParameterValue", paint, ParameterName=name, Value=g.get(name + "Target"))
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=owner(g), InWidgetToFocus=g.get("CancelButton"),
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", owner(g))
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("CancelButton"))
    g, _ = pp.function(bp, "End")
    g.branch(g.get("Open"))
    g.set("Open", False)
    for name, _, _ in LAYERS:
        g.run("KismetRenderingLibrary:ReleaseRenderTarget2D", TextureRenderTarget=g.get(name + "Target"))
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=owner(g), bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", owner(g))
    g.run(UMG + "Widget:RemoveFromParent")
    g, p = pp.function(bp, "Ask", [("What", pp.STRING)])
    turn = {"left": -TURN, "right": TURN}
    for i, (what, degrees) in enumerate(turn.items(), 1):
        other = g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["What"], B=what))
        g.set("Turned", g.op("Add_DoubleDouble", A=g.get("Turned"), B=degrees))
        g = g.fork(other, i * 300)
    g.set("Asked", p["What"])
    g, p = pp.function(bp, "SetTitle", [("Words", pp.STRING)])
    say(g, "Title", p["Words"])
    # Ready: Klar can be pressed. Elsewhere: it can be had with the piece somewhere else, so Flytta och spara stands there.
    g, p = pp.function(bp, "SetStatus", [("Words", pp.STRING), ("Ready", pp.BOOL), ("Elsewhere", pp.BOOL)])
    say(g, "Status", p["Words"])
    g.run(UMG + "Widget:SetIsEnabled", g.get("DoneButton"), bInIsEnabled=p["Ready"])
    no = g.branch(p["Elsewhere"])
    show(g, "DoneButton", False)
    show(g, "MoveButton", True)
    g = g.fork(no, 400)
    show(g, "MoveButton", False)
    show(g, "DoneButton", True)
    g, _ = pp.function(bp, "ClearRows")
    g.run(UMG + "PanelWidget:ClearChildren", inside(g, "Rows", u.VerticalBox, "VerticalBox"))
    g, p = pp.function(bp, "AddRow", [("Row", row)])
    g.run(UMG + "VerticalBox:AddChildToVerticalBox", inside(g, "Rows", u.VerticalBox, "VerticalBox"), Content=p["Row"])
    g, p = pp.function(bp, "FocusRow", [("Row", row)])
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("MoreButton", pp.class_path(ROW), p["Row"]))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    for i, (key, _, what) in enumerate(BUTTONS, 1):
        bind(g, key, 400 * i, lambda h, what=what: h.run(me + "Ask", What=what))
    inputs(bp, me)
    finish(bp)


def inputs(bp, me):
    """The keys, the right stick and a drag on the picture (avatar_editor_preview.py turn_input: the view has UIOnly)."""
    reply, inp = UMG + "WidgetBlueprintLibrary:", "KismetInputLibrary:"

    def override(name):
        editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, name))
        entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
        return pp.Graph(editor, pp.out(entry, "then"), bp), entry

    def only(g, test):
        other = g.fork(g.branch(test), 500)
        other.ret(ReturnValue=other.pure(reply + "Unhandled"))

    g, entry = override("OnPreviewKeyDown")
    pressed = g.pure(inp + "GetKey", Input=pp.out(entry, "InKeyEvent"))
    for i, (what, keys) in enumerate(KEYS, 1):
        hit = None
        for key in keys:
            same = g.pure(inp + "EqualEqual_KeyKey", A=pressed, B=key)
            hit = g.op("BooleanOR", A=hit, B=same) if hit is not None else same
        other = g.branch(hit)
        g.run(me + "Ask", What=what)
        g.ret(ReturnValue=g.pure(reply + "Handled"))
        g = g.fork(other, i * 400)
    g.ret(ReturnValue=g.pure(reply + "Unhandled"))

    g, entry = override("OnAnalogValueChanged")
    event = pp.out(entry, "InAnalogInputEvent")
    only(g, g.pure(inp + "EqualEqual_KeyKey", A=g.pure(inp + "GetKey", Input=event), B="Gamepad_RightX"))
    # (an event a frame while the stick is out: 150 degrees a second at full tilt)
    stick, pace = g.pure(inp + "GetAnalogValue", Input=event), g.op(
        "Multiply_DoubleDouble", A=150, B=g.pure("GameplayStatics:GetWorldDeltaSeconds"))
    out = g.op("Greater_DoubleDouble", A=g.op("Abs", A=stick), B=.2)
    g.set("Turned", g.op("Add_DoubleDouble", A=g.get("Turned"), B=g.op("SelectFloat", A=g.op(
        "Multiply_DoubleDouble", A=stick, B=pace), B=0.0, bPickA=out)))
    g.ret(ReturnValue=g.pure(reply + "Handled"))

    slate = UMG + "SlateBlueprintLibrary:"
    for name in ("OnMouseButtonDown", "OnMouseMove", "OnMouseButtonUp"):
        g, entry = override(name)
        event, down = pp.out(entry, "MouseEvent"), name == "OnMouseButtonDown"
        if name == "OnMouseMove":
            active = g.pure(UMG + "Widget:HasMouseCapture")
        else:
            active = g.pure(inp + "EqualEqual_KeyKey", A=g.pure(inp + "PointerEvent_GetEffectingButton", Input=event), B="LeftMouseButton")
        only(g, g.op("BooleanAND", A=g.pure(UMG + "Widget:IsHovered", g.get("Picture")) if down else g.get("Dragging"), B=active))
        shape = g.pure(UMG + "Widget:GetCachedGeometry", g.get("Picture"))
        cursor = g.pure(slate + "AbsoluteToLocal", Geometry=shape, AbsoluteCoordinate=g.pure(inp + "PointerEvent_GetScreenSpacePosition", Input=event))
        width = g.op("BreakVector2D", result="X", InVec=g.pure(slate + "GetLocalSize", Geometry=shape))
        x = g.op("Divide_DoubleDouble", A=g.op("BreakVector2D", result="X", InVec=cursor), B=g.op("FMax", A=1.0, B=width))
        if not down:
            g.set("Turned", g.op("Add_DoubleDouble", A=g.get("Turned"), B=g.op(
                "Multiply_DoubleDouble", A=DRAG, B=g.op("Subtract_DoubleDouble", A=x, B=g.get("DragX")))))
        g.set("DragX", x)
        handled = g.pure(reply + "Handled")
        if name != "OnMouseMove":
            g.set("Dragging", down)
            handled = g.pure(reply + ("CaptureMouse" if down else "ReleaseMouseCapture"), Reply=handled)
        g.ret(ReturnValue=handled)
