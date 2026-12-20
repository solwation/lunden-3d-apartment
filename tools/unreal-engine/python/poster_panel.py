"""#3068: the taped drawing's reading panel (index.html #poster-panel, main.js showPoster) for BPC_LundenDrawings.

E on a taped drawing with the hand free opens it (drawing_hand.py OpenPoster): the drawing large on its white card, "Ritad
<day> <month> <hh:mm>" under it, and the row "Släng", "Ta ner" and "S slänger · T tar ner · E stänger", with × in the
card's corner. A click or key only records `Action` (1 throw, 2 take down, 3 close); the drawings component reads and
resets it on its tick (PosterTick). The panel runs with UI-only input, as the drawing mode's panel, so it takes its keys
itself: S throws (main.js keydown KeyS), T takes down, E, Escape and the pad's X or B close. `Show(Picture, When)` puts
the drawing and its date in.
"""
import unreal as u

import player_parts as pp
from drawing_panel import srgb_colour

WIDGET = "/Game/Lunden/Drawings/WBP_LundenPosterPanel"
UMG = "/Script/UMG."
UTIL = u.EditorUtilityLibrary
THROW, DOWN, CLOSE = 1, 2, 3
BUTTONS = (("Throw", "Släng", THROW), ("Down", "Ta ner", DOWN), ("Close", "×", CLOSE))
KEYS = ((("S",), THROW), (("T",), DOWN), (("E", "Escape", "Gamepad_FaceButton_Left", "Gamepad_FaceButton_Right"), CLOSE))
METHODS = ("Show", "OnPreviewKeyDown")
PICTURE = (760, 537)  # index.html: img width min(760px, ...), the sheet's 840 x 594 shape


def tree(bp):
    def add(cls, key, parent=""):
        widget = UTIL.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create poster panel widget " + key)
        return widget

    def text(key, parent, words, size, colour, face="Bold"):
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", face)
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=colour))
        return block

    if UTIL.find_source_widget_by_name(bp, "Close"):
        return settings(bp)
    add(u.CanvasPanel, "Root")
    shade = add(u.Border, "Shade", "Root")  # #poster-panel: inset 0, rgba(20, 35, 45, 0.35)
    slot = shade.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    shade.set_brush_color(srgb_colour("#14232d", .35))
    shade.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
    shade.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
    add(u.VerticalBox, "Card", "Shade")
    over = add(u.Overlay, "Top", "Card")
    figure = add(u.Border, "Figure", "Top")  # figure: #fbfaf5, padding 10px 10px 6px, rotated -0.6 degrees
    figure.set_brush_color(srgb_colour("#fbfaf5"))
    figure.set_padding(u.Margin(10, 10, 10, 6))
    figure.set_render_transform_angle(-0.6)
    add(u.VerticalBox, "FigureBody", "Figure")
    size = add(u.SizeBox, "PictureSize", "FigureBody")
    size.set_width_override(PICTURE[0])
    size.set_height_override(PICTURE[1])
    add(u.InvalidationBox, "PictureBox", "PictureSize").set_editor_property("can_cache", False)  # (a variable: Show
    add(u.Image, "Picture", "PictureBox")
    holder = add(u.InvalidationBox, "WhenBox", "FigureBody")  # reaches the image and the text through these boxes)
    holder.set_editor_property("can_cache", False)
    holder.get_editor_property("slot").set_padding(u.Margin(0, 4, 0, 0))
    holder.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_RIGHT)
    text("When", "WhenBox", "Ritad", 15, srgb_colour("#555555"), "Italic")  # italic 15px Georgia, #555, right
    close = add(u.Button, "Close", "Top")  # .dialog-close: the card's top right corner
    close.set_editor_property("is_focusable", True)
    close_slot = close.get_editor_property("slot")
    close_slot.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_RIGHT)
    close_slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_TOP)
    close.set_background_color(u.LinearColor(1, 1, 1, .92))
    text("CloseText", "Close", "×", 18, srgb_colour("#24373f"))
    row = add(u.HorizontalBox, "Row", "Card")  # .row: margin-top 10px, gap 8px, white 13px system-ui
    row.get_editor_property("slot").set_padding(u.Margin(0, 10, 0, 0))
    ink = srgb_colour("#24373f")
    for key, words, _ in BUTTONS[:2]:
        button = add(u.Button, key, "Row")
        button.set_editor_property("is_focusable", False)
        button.get_editor_property("slot").set_padding(u.Margin(0, 0, 8, 0))
        button.set_background_color(u.LinearColor(1, 1, 1, .92))
        text(key + "Text", key, words, 15, ink)
    spacer = add(u.Spacer, "Gap", "Row")
    gap_slot = spacer.get_editor_property("slot")
    gap_slot.set_size(u.SlateChildSize(1.0, u.SlateSizeRule.FILL))
    keys = text("Keys", "Row", "S slänger · T tar ner · E stänger", 13, u.LinearColor(1, 1, 1, 1), "Regular")
    keys.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
    settings(bp)


def settings(bp):
    """The root takes the mouse over the whole view; × holds the keyboard focus (OpenPoster focuses it)."""
    UTIL.find_source_widget_by_name(bp, "Root").set_visibility(u.SlateVisibility.VISIBLE)
    close = UTIL.find_source_widget_by_name(bp, "Close")
    close.set_editor_property("is_focusable", True)
    close.set_background_color(srgb_colour("#24373f"))  # .dialog-close: a dark round button with a white ×
    mark = UTIL.find_source_widget_by_name(bp, "CloseText")
    font = mark.get_editor_property("font")
    font.set_editor_property("size", 20)
    mark.set_editor_property("font", font)
    mark.set_editor_property("color_and_opacity", u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))


def functions(bp):
    g, p = pp.function(bp, "Show", [("Picture", pp.BP.get_object_reference_type(u.Texture2D.static_class())),
                                    ("When", pp.STRING)])
    image = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("PictureBox")), ["CastToImage"], u.Image.static_class())
    g.run(UMG + "Image:SetBrushFromTexture", image, Texture=p["Picture"], bMatchSize=False)
    when = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("WhenBox")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", when, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["When"]))


def events(bp):
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    g.set("Action", 0)
    for row, (key, _, action) in enumerate(BUTTONS):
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
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    for row, (names, action) in enumerate(KEYS):
        found = None
        for name in names:
            same = g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B=name)
            found = same if found is None else g.op("BooleanOR", A=found, B=same)
        other = g.fork(g.branch(found), 300 + 250 * row)
        g.set("Action", action)
        g.ret(ReturnValue=g.pure(handled))
        g = other
    g.ret(ReturnValue=g.pure(unhandled))


def build():
    from build_drawings import ensure_asset, save
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    previous = {str(name) for name in pp.BP.list_graph_names(bp)}
    for name in METHODS:
        if name in previous:
            pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, {"Action": pp.INT})
    pp.BP.set_blueprint_variable_instance_editable(bp, "Action", True)  # tests press the buttons through it
    functions(bp)
    events(bp)
    overrides(bp)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()
