"""Build the launcher's read-only boards panel using stock UMG and StringTable nodes."""
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_drawings import ensure_asset, save
from build_network import empty, join, replace
from build_network_peers import local_value, split, string_eq

FOLDER = "/Game/Lunden/UI/Boards"
WIDGET = FOLDER + "/WBP_LundenBoards"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
SYS = "KismetSystemLibrary:"
TABLE = "KismetStringTableLibrary:"
METHODS = ("ShowBoards", "RequestBoards", "PollBoards", "CloseBoards")
TABLE_ASSET = FOLDER + "/ST_LundenBoards"
VARIABLES = {"TableAsset": pp.BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
             "PendingResponse": pp.STRING, "NextPoll": pp.REAL, "Deadline": pp.REAL}
INK = u.LinearColor(.05, .09, .12, 1)


def use_table(bp):
    table = pp.ASSETS.load_asset(TABLE_ASSET)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("TableAsset", table)
    defaults.set_editor_property("TableId", u.StringTableLibrary.get_table_id(table))


def tree(bp):
    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def pad(widget, left, top, right, bottom):
        widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))

    def text(key, parent, words, size, bold=False, live=False):
        if live:
            holder = add(u.InvalidationBox, key, parent)
            holder.set_editor_property("can_cache", False)
            parent, key = key, key + "Text"
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        if live:
            block.set_editor_property("auto_wrap_text", True)
        return holder if live else block

    add(u.CanvasPanel, "Root")
    dim = add(u.Image, "Dim", "Root")
    slot = dim.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    dim.set_color_and_opacity(u.LinearColor(.015, .027, .04, .72))
    frame = add(u.Border, "Card", "Root")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, .5))
    slot.set_position(u.Vector2D(0, 0))
    slot.set_auto_size(True)
    frame.set_brush_color(u.LinearColor(.96, .975, .983, 1))
    frame.set_padding(u.Margin(26, 22, 26, 22))
    add(u.VerticalBox, "Body", "Card")
    pad(text("Title", "Body", "Topplistor", 27, bold=True), 0, 0, 0, 10)
    pad(text("Status", "Body", "", 15, live=True), 0, 0, 0, 10)
    add(u.HorizontalBox, "Columns", "Body")
    for key, title in (("Tasks", "Flest klara vardagsuppdrag"), ("Medals", "Flest utmärkelser")):
        size = add(u.SizeBox, key + "Size", "Columns")
        size.set_width_override(280)
        size.set_height_override(276)
        if key == "Tasks":
            pad(size, 0, 0, 20, 0)
        column = key + "Column"
        add(u.VerticalBox, column, key + "Size")
        pad(text(key + "Title", column, title, 17, bold=True), 0, 0, 0, 8)
        text(key, column, "", 16, live=True)
    add(u.HorizontalBox, "Actions", "Body")
    for key, title in (("RefreshButton", "Uppdatera"), ("CloseButton", "Stäng")):
        button = add(u.Button, key, "Actions")
        pad(button, 0, 12, 10, 0)
        text(key + "Text", key, title, 16, bold=True)


def write_label(g, key, words):
    widget = g.pure(UMG + "ContentWidget:GetContent", g.get(key))
    block = g.cast(widget, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))


WORDS = {"failed": "Topplistor kunde inte hämtas.", "offline": "Topplistor är inte tillgängliga offline.",
         "waiting": "Hämtar topplistor …"}


def functions(bp):
    g, p = pp.function(bp, "ShowBoards", [(key, pp.STRING) for key in ("Status", "Tasks", "Medals")])
    for key in ("Status", "Tasks", "Medals"):
        write_label(g, key, p[key])
    bridge_functions(bp, ME, WORDS)

    g, _ = pp.function(bp, "CloseBoards")
    g.run(UMG + "Widget:RemoveFromParent")


def bridge_functions(bp, me, words):
    """RequestBoards and PollBoards over the launcher's bridge; the widget `me` has ShowBoards(Status, Tasks, Medals) and
    the VARIABLES. Also the start menu's top list (#3122, build_ui.py), with its own words."""
    def unavailable(g):
        g.set("PendingResponse", "")
        g.run(me + "ShowBoards", Status=words["failed"], Tasks="", Medals="")

    g, _ = pp.function(bp, "RequestBoards")
    g.branch(empty(g, g.get("PendingResponse")))
    parsed = g.node_of(SYS + "ParseParamValue", InString=g.pure(SYS + "GetCommandLine"), InParam="-LundenBoardsBridge=")
    offline = g.fork(g.branch(pp.out(parsed, "ReturnValue")), 500)
    offline.run(me + "ShowBoards", Status=words["offline"], Tasks="", Medals="")
    path = replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    guid = g.pure("KismetGuidLibrary:NewGuid")
    key = local_value(g, "RequestId", pp.STRING, g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=guid))
    request = join(g, [path, "/boards-", key, ".csv"])
    result = join(g, [path, "/result-", key, ".csv"])
    g.run(me + "ShowBoards", Status=words["waiting"], Tasks="", Medals="")
    table = g.get("TableId")
    csv = 'Key,SourceString\n"Packet","snapshot"\n'
    unavailable(g.fork(g.branch(g.pure(TABLE + "ImportTableFromCSVString", TableId=table, CSVString=csv)), 900))
    unavailable(g.fork(g.branch(g.pure(TABLE + "ExportTableToCSVFile", TableId=table, Filename=request)), 1200))
    g.set("PendingResponse", result)
    g.set("NextPoll", 0)
    g.set("Deadline", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=8))

    g, _ = pp.function(bp, "PollBoards")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("PendingResponse"))))
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextPoll")))
    g.set("NextPoll", g.op("Add_DoubleDouble", A=now, B=.15))
    exists = g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("PendingResponse"))
    waiting = g.fork(g.branch(exists), 500)
    waiting.branch(waiting.op("GreaterEqual_DoubleDouble", A=now, B=waiting.get("Deadline")))
    unavailable(waiting)
    table = g.get("TableId")
    loaded = g.pure(TABLE + "ImportTableFromCSVFile", TableId=table, Filename=g.get("PendingResponse"))
    unavailable(g.fork(g.branch(loaded), 850))
    g.set("PendingResponse", "")
    packet = g.pure(TABLE + "GetTableEntrySourceString", TableId=table, Key="Packet")
    parts = split(g, packet, "\t")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=parts)
    unavailable(g.fork(g.branch(g.op("EqualEqual_IntInt", A=count, B=3)), 1200))
    unavailable(g.fork(g.branch(string_eq(g, g.item(parts, 0), "ok")), 1500))
    g.run(me + "ShowBoards", Status="", Tasks=g.item(parts, 1), Medals=g.item(parts, 2))


def events(bp):
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    for key, method in (("RefreshButton", "RequestBoards"), ("CloseButton", "CloseBoards")):
        widget = g.get(key)
        choice = next(str(c) for c in g.g.list_available_nodes([widget]) if str(c).endswith("|AssignOnClicked"))
        before = {n.get_name() for n in g.g.list_all_nodes()}
        node = g.g.create_node_from_name(choice, u.Vector2D(g.x, 0), [widget])
        g.step(node)
        pp.link(widget, pp.inp(node, "self"))
        handler, = [n for n in g.g.list_all_nodes()
                    if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
        g.fork(pp.out(handler, "then"), 400).run(ME + method)
        pp.BP.compile_blueprint(bp)
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("CloseButton"))
    g.run(ME + "RequestBoards")
    pp.event(g, bp, "AddEvent|EventTick", "Tick", 700)
    g.run(ME + "PollBoards")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 450)
    g.run(ME + "CloseBoards")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))


def main():
    fresh = not pp.ASSETS.does_asset_exist(WIDGET)
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if fresh:
        tree(bp)
    else:
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for method in ("OnPreviewKeyDown", *reversed(METHODS)):
            if pp.BP.find_graph(bp, method):
                pp.BP.remove_function_graph(bp, method)
    pp.variables(bp, VARIABLES)
    functions(bp)
    events(bp)
    pp.compiled(bp)
    table = ensure_asset(TABLE_ASSET, u.StringTable, u.StringTableFactory())
    save(table)
    use_table(bp)
    save(bp)
    u.log("LUNDEN_BOARDS_WIDGET_OK")


if __name__ == "__main__":
    main()
