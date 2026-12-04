"""#2361: scrollable freezer note made from stock UMG and local string-table input."""

import unreal as u

import player_parts as pp
from build_network import join, replace
from build_drawings import ensure_asset, save

FOLDER = "/Game/Lunden/Generated/ChangelogNote"
WIDGET = FOLDER + "/WBP_LundenChangelogNote"
TABLE_ASSET = FOLDER + "/ST_LundenChangelogNote"
ME = pp.class_path(WIDGET) + ":"
UI = "/Script/UMG."
K = "KismetSystemLibrary:"
TABLE = "KismetStringTableLibrary:"
INK = u.LinearColor(.075, .105, .17, 1)
METHODS = ("ReadNews", "BeginReading", "EndReading", "ScrollRows", "OnPreviewKeyDown")


def tree(bp, fallback):
    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create freezer note widget " + key)
        return widget

    def text(key, parent, words, size, bold=False):
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        return block

    def label(key, parent, words, size):
        wrapper = add(u.InvalidationBox, key, parent)
        wrapper.set_editor_property("can_cache", False)
        return text(key + "Text", key, words, size)

    if u.EditorUtilityLibrary.find_source_widget_by_name(bp, "EntriesText"):
        u.EditorUtilityLibrary.find_source_widget_by_name(bp, "EntriesText").set_text(u.Text(fallback))
        return
    add(u.CanvasPanel, "Root")
    frame = add(u.Border, "Paper", "Root")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, .5))
    slot.set_position(u.Vector2D(0, 0))
    slot.set_auto_size(True)
    frame.set_brush_color(u.LinearColor(.995, .970, .86, 1))
    frame.set_padding(u.Margin(26, 19, 26, 19))
    add(u.VerticalBox, "Body", "Paper")
    text("Title", "Body", "Ändringar", 29, bold=True)
    label("Source", "Body", "Installerad ändringshistorik", 14)
    dimensions = add(u.SizeBox, "Page", "Body")
    dimensions.set_width_override(580)
    dimensions.set_height_override(425)
    add(u.ScrollBox, "Rows", "Page")
    label("Entries", "Rows", fallback, 17).set_editor_property("auto_wrap_text", True)
    add(u.Button, "Close", "Body")
    text("CloseText", "Close", "Stäng", 17, bold=True)


def owner(g):
    return g.pure(UI + "Widget:GetOwningPlayer")


def scroll(g):
    parent = g.pure(UI + "Widget:GetParent", g.get("Entries"))
    return g.cast(parent, ["CastToScrollBox"], u.ScrollBox.static_class())


def set_label(g, widget, text):
    block = g.pure(UI + "ContentWidget:GetContent", g.get(widget))
    label = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UI + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=text))


def functions(bp):
    g, _ = pp.function(bp, "ReadNews")
    path = g.get("NewsFile")
    g.branch(g.op("Not_PreBool", A=g.get("ReadRemote")))
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    g.branch(g.pure(TABLE + "ImportTableFromCSVFile", TableId=g.get("TableId"), Filename=path))
    entries = g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Entries")
    source = g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Source")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=entries)))
    set_label(g, "Entries", entries)
    set_label(g, "Source", source)
    g.set("ReadRemote", True)
    g.run(K + "K2_ClearTimer", FunctionName="ReadNews")

    g, _ = pp.function(bp, "BeginReading")
    g.run(UI + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=owner(g), InWidgetToFocus=g.get("Close"),
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", owner(g))
    g.run(UI + "Widget:SetKeyboardFocus", g.get("Close"))
    parse = g.node_of(K + "ParseParamValue", InString=g.pure(K + "GetCommandLine"), InParam="-LundenNewsBridge=")
    g.branch(pp.out(parse, "ReturnValue"))
    path = replace(g, pp.out(parse, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.branch(g.pure("BlueprintPathsLibrary:DirectoryExists", InPath=path))
    g.set("NewsFile", join(g, [path, "/changelog.csv"]))
    g.run(K + "K2_SetTimer", FunctionName="ReadNews", Time=.25, bLooping=True, bMaxOncePerFrame=True)
    g.run(ME + "ReadNews")

    g, _ = pp.function(bp, "EndReading")
    g.run(K + "K2_ClearTimer", FunctionName="ReadNews")
    g.run(UI + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=owner(g), bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", owner(g))
    g.run(UI + "Widget:RemoveFromParent")

    g, p = pp.function(bp, "ScrollRows", [("Delta", pp.REAL)])
    rows = scroll(g)
    offset = g.pure(UI + "ScrollBox:GetScrollOffset", rows)
    change = g.op("FMax", A=0, B=g.op("Add_DoubleDouble", A=offset, B=p["Delta"]))
    g.run(UI + "ScrollBox:SetScrollOffset", rows, NewScrollOffset=change)


def events(bp):
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    button = g.get("Close")
    action = next(str(choice) for choice in g.g.list_available_nodes([button]) if str(choice).endswith("|AssignOnClicked"))
    before = {node.get_name() for node in g.g.list_all_nodes()}
    assign = g.g.create_node_from_name(action, u.Vector2D(g.x, 0), [button])
    g.step(assign)
    pp.link(button, pp.inp(assign, "self"))
    handler, = [node for node in g.g.list_all_nodes() if node.get_name() not in before
                and node.get_class().get_name() == "K2Node_CustomEvent"]
    g.fork(pp.out(handler, "then"), 650).run(ME + "EndReading")
    g.run(ME + "BeginReading")
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 400)
    g.run(ME + "EndReading")
    g.ret(ReturnValue=g.pure(UI + "WidgetBlueprintLibrary:Handled"))
    g = other
    for i, (keys, amount) in enumerate(((('Up', 'W'), -40), (('Down', 'S'), 40), (('PageUp',), -365), (('PageDown',), 365))):
        match = [g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B=name) for name in keys]
        matched = match[0] if len(match) == 1 else g.op("BooleanOR", A=match[0], B=match[1])
        following = g.fork(g.branch(matched), 800 + i * 400)
        g.run(ME + "ScrollRows", Delta=amount)
        g.ret(ReturnValue=g.pure(UI + "WidgetBlueprintLibrary:Handled"))
        g = following
    g.ret(ReturnValue=g.pure(UI + "WidgetBlueprintLibrary:Unhandled"))


def build(fallback):
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp, fallback)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    previous = {str(name) for name in pp.BP.list_graph_names(bp)}
    for name in reversed(METHODS):
        if name in previous:
            pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, {"TableAsset": pp.BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                      "NewsFile": pp.STRING, "ReadRemote": pp.BOOL})
    functions(bp)
    events(bp)
    pp.compiled(bp)
    table = ensure_asset(TABLE_ASSET, u.StringTable, u.StringTableFactory())
    save(table)
    u.get_default_object(bp.generated_class()).set_editor_properties(
        {"TableAsset": table, "TableId": u.StringTableLibrary.get_table_id(table)})
    save(bp)
    return bp.generated_class()
