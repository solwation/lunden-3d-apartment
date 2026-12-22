"""#2837: the reading panel of the bike room's wall writing (src/main.js showCheatNote, index.html #cheat-note), stock UMG.

The web's panel: a pale sheet (#ededde) with dark ink (#202938), the lines in monospace at 17 px / 1.7, and "Stäng"; Escape
and E close it (the panel swallows every other key while it is open). build_wall_writing.py builds it and writes the lines."""

import unreal as u

import player_parts as pp
from build_drawings import ensure_asset, save

FOLDER = "/Game/Lunden/Generated/WallWriting"
WIDGET = FOLDER + "/WBP_LundenWallWriting"
ME = pp.class_path(WIDGET) + ":"
UI = "/Script/UMG."
INK = u.LinearColor(.0144, .0222, .0396, 1)  # #202938 (linear)
SHEET = u.LinearColor(.84, .84, .73, 1)  # #ededde (linear)
METHODS = ("BeginReading", "EndReading", "OnPreviewKeyDown")


def tree(bp, words):
    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create the wall writing's widget " + key)
        return widget

    def text(key, parent, value, size, bold=False, mono=False):
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(value))
        font = block.get_editor_property("font")
        mono_font = u.load_asset("/Engine/EngineFonts/DroidSansMono.DroidSansMono") if mono else None
        if mono_font:  # (the web's monospace; the engine's own Roboto when a build lacks it)
            font.set_editor_property("font_object", mono_font)
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        return block

    old = u.EditorUtilityLibrary.find_source_widget_by_name(bp, "LinesText")
    if old:
        old.set_text(u.Text(words))
        return
    add(u.CanvasPanel, "Root")
    shade = add(u.Border, "Shade", "Root")  # (the web's #0008 backdrop over the whole view)
    slot = shade.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    shade.set_brush_color(u.LinearColor(0, 0, 0, .53))
    sheet = add(u.Border, "Sheet", "Root")
    slot = sheet.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, .5))
    slot.set_position(u.Vector2D(0, 0))
    slot.set_auto_size(True)
    sheet.set_brush_color(SHEET)
    sheet.set_padding(u.Margin(20, 20, 20, 20))
    add(u.VerticalBox, "Body", "Sheet")
    width = add(u.SizeBox, "Width", "Body")
    width.set_width_override(600)  # (the web's min(640 px, ...) less its padding)
    holder = add(u.InvalidationBox, "Lines", "Width")  # (a panel, so a variable the test can read; the text inside it)
    holder.set_editor_property("can_cache", False)
    text("LinesText", "Lines", words, 13, mono=True).set_editor_property("auto_wrap_text", True)
    add(u.Spacer, "Gap", "Body").set_size(u.Vector2D(1, 14))
    add(u.Button, "Close", "Body")
    text("CloseText", "Close", "Stäng", 15, bold=True)


def owner(g):
    return g.pure(UI + "Widget:GetOwningPlayer")


def functions(bp):
    g, _ = pp.function(bp, "BeginReading")
    g.run(UI + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=owner(g), InWidgetToFocus=g.get("Close"),
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", owner(g))
    g.run(UI + "Widget:SetKeyboardFocus", g.get("Close"))

    g, _ = pp.function(bp, "EndReading")
    g.run(UI + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=owner(g), bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", owner(g))
    g.run(UI + "Widget:RemoveFromParent")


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
    # Escape and E close it; every other key stays with the panel (main.js: stopImmediatePropagation)
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    closing = g.op("BooleanOR", A=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape"),
                   B=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="E"))
    fresh = g.op("Not_PreBool", A=g.pure("KismetInputLibrary:InputEvent_IsRepeat", Input=pp.out(entry, "InKeyEvent")))
    closing = g.op("BooleanAND", A=closing, B=fresh)  # (the E held from opening it does not close it again)
    other = g.fork(g.branch(closing), 400)
    g.run(ME + "EndReading")
    g.ret(ReturnValue=g.pure(UI + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UI + "WidgetBlueprintLibrary:Unhandled"))


def build(words):
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp, words)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    previous = {str(name) for name in pp.BP.list_graph_names(bp)}
    for name in reversed(METHODS):
        if name in previous:
            pp.BP.remove_function_graph(bp, name)
    functions(bp)
    events(bp)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()
