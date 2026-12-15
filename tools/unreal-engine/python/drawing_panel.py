"""#2854: the drawing mode's panel (index.html #draw-panel) for BPC_LundenDrawings, built by build_drawings.py.

The web's panel at the bottom centre: a row of the nine crayons (DRAWING.colors, the chosen one larger) and a row of
"Sudda allt", "Ta teckningen (T)" and "Klar (E)". A click only records what was asked in `Action` (1-9 a crayon,
10 clear, 11 take, 12 done); the drawings component reads and resets it on its tick, so the widget needs no reference
to the component. `Select(Index, Blank)` shows the chosen crayon and greys out "Ta teckningen" on a blank sheet, as
main.js pickColor and takeBtn.disabled.

The drawing mode runs with UI-only input, as the game's other panels, so no other part of the game sees its keys (E
would otherwise also seat the player on the desk chair). The panel therefore takes them itself (`OnPreviewKeyDown`, the
web's capture-phase keydown in main.js): E, Escape and the pad's X are "Klar", T is "Ta teckningen" and 1-9 a crayon.
Its root covers the view, so the left mouse button over the sheet reaches it too (`MouseDown`, main.js pointerdown /
pointerup); the component reads the pointer's place itself.
"""
import unreal as u

import player_parts as pp

WIDGET = "/Game/Lunden/Drawings/WBP_LundenDrawPanel"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
UTIL = u.EditorUtilityLibrary
CLEAR, TAKE, DONE = 10, 11, 12
BUTTONS = (("Clear", "Sudda allt", CLEAR), ("Take", "Ta teckningen (T)", TAKE), ("Done", "Klar (E)", DONE))
METHODS = ("Select", "OnPreviewKeyDown", "OnMouseButtonDown", "OnMouseButtonUp")
NUMBER_KEYS = ("One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine")


def srgb_colour(hex_colour, alpha=1.0):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return u.LinearColor(*(channel(int(hex_colour[i:i + 2], 16)) for i in (1, 3, 5)), alpha)


def tree(bp, crayons):
    def add(cls, key, parent=""):
        widget = UTIL.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create draw panel widget " + key)
        return widget

    def label(key, parent, words, colour):
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", 14)  # index.html: 600 14px
        font.set_editor_property("typeface_font_name", "Bold")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=colour))
        return block

    if UTIL.find_source_widget_by_name(bp, "Done"):
        return settings(bp)
    add(u.CanvasPanel, "Root")
    frame = add(u.Border, "Panel", "Root")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
    slot.set_alignment(u.Vector2D(.5, 1))
    slot.set_position(u.Vector2D(0, -16))
    slot.set_auto_size(True)
    frame.set_padding(u.Margin(14, 10, 14, 10))
    frame.set_brush_color(srgb_colour("#14232d", .82))  # rgba(20, 35, 45, 0.82)
    add(u.VerticalBox, "Body", "Panel")
    add(u.HorizontalBox, "Colors", "Body")
    for k, colour in enumerate(crayons, 1):
        size = add(u.SizeBox, f"Swatch{k}", "Colors")
        size.set_width_override(30)
        size.set_height_override(30)
        size.get_editor_property("slot").set_padding(u.Margin(3, 0, 3, 8))
        button = add(u.Button, f"C{k}", f"Swatch{k}")
        button.set_background_color(srgb_colour(colour))
        button.set_editor_property("is_focusable", False)
        button.set_tool_tip_text(u.Text(str(k)))
    add(u.HorizontalBox, "Row", "Body")
    ink, accent = srgb_colour("#24373f"), srgb_colour("#126d91")
    for key, words, _ in BUTTONS:
        button = add(u.Button, key, "Row")
        button.set_editor_property("is_focusable", False)
        button.get_editor_property("slot").set_padding(u.Margin(4, 0, 4, 0))
        button.set_background_color(accent if key == "Done" else u.LinearColor(1, 1, 1, .92))
        label(key + "Text", key, words, u.LinearColor(1, 1, 1, 1) if key == "Done" else ink)
    settings(bp)


def settings(bp):
    """The root takes the mouse over the whole view; "Klar" holds the keyboard focus (BeginDraw focuses it)."""
    UTIL.find_source_widget_by_name(bp, "Root").set_visibility(u.SlateVisibility.VISIBLE)
    UTIL.find_source_widget_by_name(bp, "Done").set_editor_property("is_focusable", True)


def functions(bp, crayons):
    g, p = pp.function(bp, "Select", [("Index", pp.INT), ("Blank", pp.BOOL)])
    for k in range(1, len(crayons) + 1):
        scale = g.op("SelectFloat", A=g.pure("KismetStringLibrary:Conv_StringToDouble", InString="1.25"),
                     B=g.pure("KismetStringLibrary:Conv_StringToDouble", InString="1.0"),
                     bPickA=g.op("EqualEqual_IntInt", A=p["Index"], B=k - 1))
        g.run(UMG + "Widget:SetRenderScale", g.get(f"C{k}"), Scale=g.op("MakeVector2D", X=scale, Y=scale))
    g.run(UMG + "Widget:SetIsEnabled", g.get("Take"), bInIsEnabled=g.op("Not_PreBool", A=p["Blank"]))


def events(bp, crayons):
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    g.set("Action", 0)
    g.set("MouseDown", False)
    targets = [(f"C{k}", k) for k in range(1, len(crayons) + 1)] + [(key, action) for key, _, action in BUTTONS]
    for row, (key, action) in enumerate(targets):
        button = g.get(key)
        choice = next(str(c) for c in g.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
        before = {node.get_name() for node in g.g.list_all_nodes()}
        assign = g.g.create_node_from_name(choice, u.Vector2D(g.x, 0), [button])
        g.step(assign)
        pp.link(button, pp.inp(assign, "self"))
        handler, = [node for node in g.g.list_all_nodes() if node.get_name() not in before
                    and node.get_class().get_name() == "K2Node_CustomEvent"]
        g.fork(pp.out(handler, "then"), 400 + 200 * row).set("Action", action)
        pp.BP.compile_blueprint(bp)  # gives the new handler a unique name before the next one (bestiary_ui.bind)


def overrides(bp):
    handled, unhandled = UMG + "WidgetBlueprintLibrary:Handled", UMG + "WidgetBlueprintLibrary:Unhandled"

    def override(name):
        editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, name))
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        return pp.Graph(editor, pp.out(entry, "then"), bp), entry

    g, entry = override("OnPreviewKeyDown")
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))

    def one_of(h, names):
        found = None
        for name in names:
            same = h.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B=name)
            found = same if found is None else h.op("BooleanOR", A=found, B=same)
        return found
    for row, (names, action) in enumerate([(("E", "Escape", "Gamepad_FaceButton_Left"), DONE), (("T",), TAKE)] +
                                          [((name,), k + 1) for k, name in enumerate(NUMBER_KEYS)]):
        other = g.fork(g.branch(one_of(g, names)), 300 + 250 * row)
        g.set("Action", action)
        g.ret(ReturnValue=g.pure(handled))
        g = other
    g.ret(ReturnValue=g.pure(unhandled))

    for name, down in (("OnMouseButtonDown", True), ("OnMouseButtonUp", False)):
        g, entry = override(name)
        button = g.pure("KismetInputLibrary:PointerEvent_GetEffectingButton", Input=pp.out(entry, "MouseEvent"))
        other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=button, B="LeftMouseButton")), 300)
        g.set("MouseDown", down)
        g.ret(ReturnValue=g.pure(handled))
        other.ret(ReturnValue=other.pure(unhandled))


def build(crayons):
    from build_drawings import ensure_asset, save
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp, crayons)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    previous = {str(name) for name in pp.BP.list_graph_names(bp)}
    for name in METHODS:
        if name in previous:
            pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, {"Action": pp.INT, "MouseDown": pp.BOOL})
    for name in ("Action", "MouseDown"):  # tests press a button and the mouse through them
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    functions(bp, crayons)
    events(bp, crayons)
    overrides(bp)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()
