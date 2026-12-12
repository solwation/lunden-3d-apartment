"""#2717: the fridge's issue post-its, from stock UMG and the launcher's local string table (TodoBridge).

WBP_LundenTodoDoor   the 3 x 4 block on the fridge door, drawn by BP_LundenTodoNotes' WidgetComponent: one note per row of
                     the table (paper colour, tilt and offset from the web's seeded generator, "#n" top right, the text
                     shrunk to fit, "pågår" with a tick, a ladybug dot for a bug and a star for something new).
WBP_LundenTodoList   the note read up close (E on the notes): the same notes in the same order as buttons that open the
                     issue on GitHub, the source line and Stäng; Escape closes, control returns to the game.
Both read the table that BP_LundenTodoNotes imports (ST_LundenTodoNotes): Count, N<i>, Text<i>, Kind<i>, Progress<i>,
Color<i>, X<i>, Y<i>, Tilt<i>, Url<i>, Source.
"""

import unreal as u

import player_parts as pp
from build_drawings import ensure_asset, save

FOLDER = "/Game/Lunden/Generated/TodoNotes"
DOOR_WIDGET = FOLDER + "/WBP_LundenTodoDoor"
LIST_WIDGET = FOLDER + "/WBP_LundenTodoList"
TABLE_ASSET = FOLDER + "/ST_LundenTodoNotes"
UI = "/Script/UMG."
K = "KismetSystemLibrary:"
S = "KismetStringLibrary:"
TABLE = "KismetStringTableLibrary:"
NOTES = 12                 # TODO_NOTES.cols * rows
PPM = 2000                 # px per metre on the door widget (the web paints at TODO_NOTES.ppm 2600)
SIZE_PX = round(0.076 * PPM)
BLOCK_PX = (round(0.268 * PPM), round(0.356 * PPM))  # 3 cols / 4 rows: n * size + (n - 1) * gap + 2 * margin
INK = u.LinearColor(0.0122, 0.0194, 0.0331, 1)        # #1d2633
INK_SOFT = u.LinearColor(0.0723, 0.0976, 0.1329, 1)   # #4c5866
RED = u.LinearColor(0.686, 0.0273, 0.0262, 1)         # #d8312e
STAR = u.LinearColor(0.888, 0.462, 0.0116, 1)         # #f2b51c
METHODS_DOOR = ("Show",)
TEXT_SIZES = (("Text", .17), ("TextM", .135), ("TextS", .105))  # TodoBridge.TextSizes
METHODS_LIST = ("Refresh", "BeginReading", "EndReading", "OpenRow", "OnPreviewKeyDown")


def pt(px):
    """A font size for `px` pixels: UMG sizes fonts in points (96 / 72 px each), the web's canvas in pixels."""
    return round(px * 72 / 96)


def srgb(hexcode):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return u.LinearColor(*(lin(int(hexcode[i:i + 2], 16)) for i in (1, 3, 5)), 1)


def adder(bp):
    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create todo widget " + key)
        return widget
    return add


def text(add, key, parent, words, size, colour=INK, bold=True, box=True):
    """A TextBlock; with box=True inside an InvalidationBox `key` (reachable from the graph), the block is `key`Text."""
    if box:
        holder = add(u.InvalidationBox, key, parent)
        holder.set_editor_property("can_cache", False)
        parent, key = key, key + "Text"
    block = add(u.TextBlock, key, parent)
    block.set_text(u.Text(words))
    font = block.get_editor_property("font")
    font.set_editor_property("size", size)
    font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
    block.set_editor_property("font", font)
    block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=colour))
    return holder if box else block


def door_tree(bp):
    add = adder(bp)
    add(u.CanvasPanel, "Root")
    for i in range(NOTES):
        # (an InvalidationBox is a graph variable, a Border is not: the box carries place, tilt and visibility)
        note = add(u.InvalidationBox, f"Note{i}", "Root")
        note.set_editor_property("can_cache", False)
        slot = note.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(0, 0)))
        slot.set_alignment(u.Vector2D(.5, .5))
        slot.set_size(u.Vector2D(SIZE_PX, SIZE_PX))
        slot.set_position(u.Vector2D(BLOCK_PX[0] / 2, BLOCK_PX[1] / 2))
        note.set_render_transform_pivot(u.Vector2D(.5, .5))
        note.set_visibility(u.SlateVisibility.COLLAPSED)
        paper = add(u.Border, f"Paper{i}", f"Note{i}")
        paper.set_brush_color(srgb("#fff17a"))
        paper.set_padding(u.Margin(0, 0, 0, 0))
        body = add(u.Overlay, f"Body{i}", f"Paper{i}")
        number = text(add, f"Num{i}", f"Body{i}", "#0", pt(SIZE_PX * .1))
        number.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_RIGHT)
        number.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_TOP)
        number.get_editor_property("slot").set_padding(u.Margin(0, 6, 10, 0))
        area = add(u.SizeBox, f"Area{i}", f"Body{i}")
        area.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_LEFT)
        area.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_TOP)
        area.get_editor_property("slot").set_padding(u.Margin(round(SIZE_PX * .1), round(SIZE_PX * .2), 0, 0))
        area.set_width_override(SIZE_PX * .8)
        area.set_height_override(SIZE_PX * .52)
        area.set_editor_property("clipping", u.WidgetClipping.CLIP_TO_BOUNDS)  # (a text that does not fit stays on its note)
        add(u.Overlay, f"Words{i}", f"Area{i}")
        # three sizes; the launcher's table names the one that fits (TodoBridge.SizeClass, the web shrinks until it fits)
        for key, em in TEXT_SIZES:
            words = text(add, f"{key}{i}", f"Words{i}", "Lapp", pt(SIZE_PX * em))
            words.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_FILL)
            words.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_TOP)
            block = u.EditorUtilityLibrary.find_source_widget_by_name(bp, f"{key}{i}Text")
            block.set_editor_property("auto_wrap_text", True)
        progress = text(add, f"Progress{i}", f"Body{i}", "✓ pågår", pt(SIZE_PX * .1), INK_SOFT)
        progress.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_LEFT)
        progress.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_BOTTOM)
        progress.get_editor_property("slot").set_padding(u.Margin(round(SIZE_PX * .1), 0, 0, round(SIZE_PX * .06)))
        for key, glyph, colour in (("Bug", "●", RED), ("Star", "★", STAR)):  # the web's ladybug and star
            mark = text(add, f"{key}{i}", f"Body{i}", glyph, pt(SIZE_PX * .14), colour)
            mark.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_RIGHT)
            mark.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_BOTTOM)
            mark.get_editor_property("slot").set_padding(u.Margin(0, 0, round(SIZE_PX * .07), round(SIZE_PX * .04)))


def list_tree(bp):
    add = adder(bp)
    add(u.CanvasPanel, "Root")
    frame = add(u.Border, "Paper", "Root")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, .5))
    slot.set_auto_size(True)
    frame.set_brush_color(srgb("#fff17a"))
    frame.set_padding(u.Margin(26, 19, 26, 19))
    add(u.VerticalBox, "Body", "Paper")
    text(add, "Title", "Body", "Att göra på kylen", 29, box=False)
    text(add, "Source", "Body", "Publicerade ärenden", 14, bold=False)
    text(add, "Hint", "Body", "Välj en lapp för att öppna ärendet på GitHub.", 13, INK_SOFT, bold=False, box=False)
    size = add(u.SizeBox, "Page", "Body")
    size.set_width_override(660)
    rows = add(u.VerticalBox, "Rows", "Page")
    for i in range(NOTES):
        row = add(u.Button, f"Row{i}", "Rows")
        row.set_editor_property("background_color", u.LinearColor(1, 1, 1, .35))
        row.get_editor_property("slot").set_padding(u.Margin(0, 2, 0, 2))
        label = text(add, f"RowLabel{i}", f"Row{i}", "#0 Lapp", 16)
        label.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_LEFT)
        row.set_visibility(u.SlateVisibility.COLLAPSED)
    close = add(u.Button, "Close", "Body")
    close.get_editor_property("slot").set_padding(u.Margin(0, 10, 0, 0))
    text(add, "CloseText", "Close", "Stäng", 17, box=False)


def entry(g, key, index=None):
    """The table's source string for `key` (+ index)."""
    name = key if index is None else f"{key}{index}"
    return g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key=name)


def set_text(g, box, words):
    block = g.pure(UI + "ContentWidget:GetContent", g.get(box))
    label = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UI + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))


def visibility(g, widget, condition, visible="SelfHitTestInvisible"):
    """SetVisibility(widget, condition ? visible : Collapsed), branch-free through two chains that meet again."""
    hidden = g.branch(condition)
    g.run(UI + "Widget:SetVisibility", g.get(widget), InVisibility=visible)
    after = g.exec
    other = g.fork(hidden, g.y + 160)
    node = other.run(UI + "Widget:SetVisibility", other.get(widget), InVisibility="Collapsed")
    merge = g.g.add_branch_node()  # both ways go on from here
    pp.BP.find_input_pin(merge, "Condition").set_pin_value("true")
    pp.link(after, pp.inp(merge, "execute"))
    pp.link(pp.out(node, "then"), pp.inp(merge, "execute"))
    g.exec = pp.out(merge, "then")


def door_functions(bp):
    """Show(Count): note i is shown for i < Count, with the table's text, colour, place and tilt."""
    g, p = pp.function(bp, "Show", [("Count", pp.INT)])
    for i in range(NOTES):
        g.y = i * 900
        visibility(g, f"Note{i}", g.op("Less_IntInt", A=i, B=p["Count"]))
        paper = g.cast(g.pure(UI + "ContentWidget:GetContent", g.get(f"Note{i}")), ["CastToBorder"], u.Border.static_class())
        colour = g.item(g.get("Palette"), g.pure(S + "Conv_StringToInt", InString=entry(g, "Color", i)))
        g.run(UI + "Border:SetBrushColor", paper, InBrushColor=colour)
        canvas = g.pure("/Script/UMG.WidgetLayoutLibrary:SlotAsCanvasSlot", Widget=g.get(f"Note{i}"))
        place = g.op("MakeVector2D", X=g.op("Multiply_DoubleDouble", A=g.pure(S + "Conv_StringToDouble", InString=entry(g, "X", i)), B=PPM),
                     Y=g.op("Multiply_DoubleDouble", A=g.pure(S + "Conv_StringToDouble", InString=entry(g, "Y", i)), B=PPM))
        g.run(UI + "CanvasPanelSlot:SetPosition", canvas, InPosition=place)
        g.run(UI + "Widget:SetRenderTransformAngle", g.get(f"Note{i}"),
              Angle=g.pure(S + "Conv_StringToDouble", InString=entry(g, "Tilt", i)))
        n = entry(g, "N", i)
        real = g.pure(S + "NotEqual_StrStr", A=n, B="0")
        set_text(g, f"Num{i}", g.pure("KismetMathLibrary:SelectString", A=g.pure(S + "Concat_StrStr", A="#", B=n), B="", bPickA=real))
        words, size = entry(g, "Text", i), entry(g, "Size", i)
        for k, (key, _) in enumerate(TEXT_SIZES):
            set_text(g, f"{key}{i}", words)
            visibility(g, f"{key}{i}", g.pure(S + "EqualEqual_StrStr", A=size, B=str(k)))
        visibility(g, f"Progress{i}", g.pure(S + "EqualEqual_StrStr", A=entry(g, "Progress", i), B="1"))
        kind = entry(g, "Kind", i)
        visibility(g, f"Bug{i}", g.pure(S + "EqualEqual_StrStr", A=kind, B="bugg"))
        visibility(g, f"Star{i}", g.pure(S + "EqualEqual_StrStr", A=kind, B="nytt"))


def owner(g):
    return g.pure(UI + "Widget:GetOwningPlayer")


def list_functions(bp):
    g, _ = pp.function(bp, "Refresh")
    set_text(g, "Source", g.pure(S + "Concat_StrStr", A=entry(g, "Source"), B=g.pure(S + "Concat_StrStr", A=" · öppna ärenden: ",
                                                                                     B=entry(g, "Total"))))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Links"))
    for i in range(NOTES):
        g.y = 400 + i * 700
        visibility(g, f"Row{i}", g.op("Less_IntInt", A=i, B=g.get("Count")), visible="Visible")
        n = entry(g, "N", i)
        number = g.pure("KismetMathLibrary:SelectString", A=g.pure(S + "Concat_StrStr", A="#", B=g.pure(S + "Concat_StrStr", A=n, B="   ")),
                        B="", bPickA=g.pure(S + "NotEqual_StrStr", A=n, B="0"))
        progress = g.pure("KismetMathLibrary:SelectString", A="   ✓ pågår", B="", bPickA=g.pure(S + "EqualEqual_StrStr", A=entry(g, "Progress", i), B="1"))
        set_text(g, f"RowLabel{i}", g.pure(S + "Concat_StrStr", A=number, B=g.pure(S + "Concat_StrStr", A=entry(g, "Text", i), B=progress)))
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Links"), NewItem=entry(g, "Url", i))

    g, p = pp.function(bp, "OpenRow", [("Index", pp.INT)])
    url = g.item(g.get("Links"), p["Index"])
    g.set("LastLink", url)
    g.branch(g.op("Not_PreBool", A=g.get("NoBrowser")))
    g.run(K + "LaunchURL", URL=url)

    g, _ = pp.function(bp, "BeginReading")
    g.run(UI + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=owner(g), InWidgetToFocus=g.get("Close"),
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", owner(g))
    g.run(UI + "Widget:SetKeyboardFocus", g.get("Close"))
    g.run(bp_path(bp) + ":Refresh")

    g, _ = pp.function(bp, "EndReading")
    g.run(UI + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=owner(g), bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", owner(g))
    g.run(UI + "Widget:RemoveFromParent")


def bp_path(bp):
    return pp.class_path(bp.get_path_name().split(".")[0])


def bind_click(g, button, then):
    """OnClicked of `button` -> the chain `then(graph)` on its own row."""
    action = next(str(c) for c in g.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
    before = {node.get_name() for node in g.g.list_all_nodes()}
    assign = g.g.create_node_from_name(action, u.Vector2D(g.x, 0), [button])
    g.step(assign)
    pp.link(button, pp.inp(assign, "self"))
    handler, = [node for node in g.g.list_all_nodes() if node.get_name() not in before
                and node.get_class().get_name() == "K2Node_CustomEvent"]
    then(g.fork(pp.out(handler, "then"), 600 + g.y))
    pp.BP.compile_blueprint(g.bp)  # (as shared_chat_widget: each new handler gets its own name)


def list_events(bp):
    me = bp_path(bp) + ":"
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    bind_click(g, g.get("Close"), lambda h: h.run(me + "EndReading"))
    for i in range(NOTES):
        g.y = 300 * (i + 1)
        bind_click(g, g.get(f"Row{i}"), lambda h, i=i: h.run(me + "OpenRow", Index=i))
    g.run(me + "BeginReading")
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    first = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != first])
    g = pp.Graph(editor, pp.out(first, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(first, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 400)
    g.run(me + "EndReading")
    g.ret(ReturnValue=g.pure(UI + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UI + "WidgetBlueprintLibrary:Unhandled"))


def fresh(path, methods):
    bp = ensure_asset(path, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    previous = {str(name) for name in pp.BP.list_graph_names(bp)}
    for name in reversed(methods):
        if name in previous:
            pp.BP.remove_function_graph(bp, name)
    return bp


def build():
    """Both widgets and the string table; returns (door class, list class, table)."""
    table = ensure_asset(TABLE_ASSET, u.StringTable, u.StringTableFactory())
    save(table)
    table_id = u.StringTableLibrary.get_table_id(table)
    door = fresh(DOOR_WIDGET, METHODS_DOOR)
    if not u.EditorUtilityLibrary.find_source_widget_by_name(door, "Root"):
        door_tree(door)
    pp.variables(door, {"TableAsset": pp.BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                        "Palette": pp.BP.get_array_type(pp.BP.get_struct_type(u.LinearColor.static_struct()))})
    door_functions(door)
    pp.compiled(door)
    u.get_default_object(door.generated_class()).set_editor_properties(
        {"TableAsset": table, "TableId": table_id, "Palette": [srgb(c) for c in ("#fff17a", "#ffa8cf", "#b9f0a2", "#a6dcff")]})
    save(door)
    panel = fresh(LIST_WIDGET, METHODS_LIST)
    if not u.EditorUtilityLibrary.find_source_widget_by_name(panel, "Root"):
        list_tree(panel)
    pp.variables(panel, {"TableAsset": pp.BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                         "Count": pp.INT, "Links": pp.BP.get_array_type(pp.STRING), "LastLink": pp.STRING, "NoBrowser": pp.BOOL})
    pp.BP.set_blueprint_variable_instance_editable(panel, "NoBrowser", True)  # (the PIE test turns the browser off)
    list_functions(panel)
    list_events(panel)
    pp.compiled(panel)
    u.get_default_object(panel.generated_class()).set_editor_properties({"TableAsset": table, "TableId": table_id})
    save(panel)
    return door.generated_class(), panel.generated_class(), table
