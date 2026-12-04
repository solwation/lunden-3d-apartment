"""A compact scoreboard shown only near the ordinary campus pitch."""

import unreal as u

import player_parts as pp
from build_drawings import ensure_asset, save

WIDGET = "/Game/Lunden/Football/WBP_LundenFootball"
UMG = "/Script/UMG."


def make_panel():
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Score"):
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.Border, "Panel", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 0), maximum=u.Vector2D(.5, 0)))
        slot.set_alignment(u.Vector2D(.5, 0))
        slot.set_position(u.Vector2D(0, 54))
        slot.set_auto_size(True)
        frame.set_padding(u.Margin(16, 8, 16, 8))
        frame.set_brush_color(u.LinearColor(.015, .034, .024, .91))
        add(bp, u.VerticalBox, "Body", "Panel")
        for name, size in (("Score", 23), ("Help", 14)):
            wrapper = add(bp, u.InvalidationBox, name, "Body")
            wrapper.set_editor_property("can_cache", False)
            line = add(bp, u.TextBlock, name + "Text", name)
            font = line.get_editor_property("font")
            font.set_editor_property("size", size)
            line.set_editor_property("font", font)
            line.set_editor_property("justification", u.TextJustify.CENTER)
            line.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(.96, .97, .91, 1)))
    inputs = (("Scoreline", pp.STRING), ("Hint", pp.STRING))
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "ShowScore")
    if editor:
        # Keep the entry and its pins valid for the already loaded football component.
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {name: pp.out(entry, name) for name, _ in inputs}
    else:
        g, p = pp.function(bp, "ShowScore", inputs)
    for key, label in (("Score", "Scoreline"), ("Help", "Hint")):
        block = g.pure(UMG + "ContentWidget:GetContent", g.get(key))
        label_widget = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
        words = g.pure("KismetTextLibrary:Conv_StringToText", InString=p[label])
        g.run(UMG + "TextBlock:SetText", label_widget, InText=words)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()
