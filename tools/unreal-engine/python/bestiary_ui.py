"""The Djurbok overlay opened by the normal start and pause menu."""
import unreal as u

import bestiary_store as store
import player_parts as pp
from build_drawings import ensure_asset, save

WIDGET = "/Game/Lunden/Bestiary/WBP_LundenBestiary"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
INK = u.LinearColor(.10, .145, .105, 1)


def tree(bp, entry, photo):
    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def padding(widget, left=0, bottom=0):
        widget.get_editor_property("slot").set_padding(u.Margin(left, 0, 0, bottom))

    def holder(key, parent):
        wrapper = add(u.InvalidationBox, key, parent)
        wrapper.set_editor_property("can_cache", False)
        return wrapper

    def text(key, parent, words, size, bold=False):
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        return block

    def item(key):
        widget = u.EditorUtilityLibrary.find_source_widget_by_name(bp, key)
        if not widget:
            raise RuntimeError("Could not find " + key)
        return widget

    info = entry["info"]
    group = f"{entry['family']} · #{entry['number']} · Sedd"
    title = f"{entry['name']} · {entry['variant']}"
    facts = "\n".join(entry["facts"])
    details = "\n".join([info["size"], info["weight"], info["where"], info["when"], info["likes"]])
    if u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Pages"):
        for key, words in (("Catalogue", group), ("AnimalTitleText", title), ("AnimalName", entry["actorName"]),
                           ("Info", details), ("Facts", facts)):
            item(key).set_text(u.Text(words))
        item("PhotoFrame").set_width_override(photo["width"])
        item("PhotoFrame").set_height_override(photo["height"])
        return

    add(u.CanvasPanel, "Root")
    dim = add(u.Image, "Dim", "Root")
    slot = dim.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    dim.set_color_and_opacity(u.LinearColor(.025, .04, .025, .72))
    frame = add(u.Border, "Card", "Root")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, .5))
    slot.set_position(u.Vector2D(0, 0))
    slot.set_auto_size(True)
    frame.set_brush_color(u.LinearColor(.985, .962, .88, 1))
    frame.set_padding(u.Margin(25, 20, 25, 20))
    add(u.VerticalBox, "Body", "Card")
    padding(text("Title", "Body", "Djurbok", 28, bold=True), bottom=8)
    padding(holder("Undiscovered", "Body"), bottom=12)
    text("UndiscoveredText", "Undiscovered", "Inga djur sedda ännu. Håll utkik på gården.", 17)
    holder("Pages", "Body").set_visibility(u.SlateVisibility.COLLAPSED)
    add(u.HorizontalBox, "PageRow", "Pages")
    photo_holder = holder("PhotoSize", "PageRow")
    photo_holder.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_TOP)
    photo_holder.set_visibility(u.SlateVisibility.COLLAPSED)
    photo_frame = add(u.SizeBox, "PhotoFrame", "PhotoSize")
    photo_frame.set_width_override(photo["width"])
    photo_frame.set_height_override(photo["height"])
    add(u.Image, "Photo", "PhotoFrame")
    text_size = add(u.SizeBox, "TextWidth", "PageRow")
    text_size.set_width_override(330)
    padding(text_size, left=16, bottom=12)
    add(u.VerticalBox, "Details", "TextWidth")
    padding(text("Catalogue", "Details", group, 15), bottom=4)
    padding(holder("AnimalTitle", "Details"), bottom=4)
    text("AnimalTitleText", "AnimalTitle", title, 23, bold=True)
    padding(text("AnimalName", "Details", entry["actorName"], 17), bottom=8)
    info_text = text("Info", "Details", details, 15)
    info_text.set_editor_property("auto_wrap_text", True)
    padding(info_text, bottom=8)
    text("Facts", "Details", facts, 15).set_editor_property("auto_wrap_text", True)
    add(u.HorizontalBox, "Actions", "Body")
    button = add(u.Button, "CloseButton", "Actions")
    text("CloseText", "CloseButton", "Stäng", 16, bold=True)


def build_widget(save_class, entry, photo):
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp, entry, photo)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for method in ("OnPreviewKeyDown", "OpenBook"):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    g, _ = pp.function(bp, "OpenBook")
    for key, visibility in (("Undiscovered", "Visible"), ("Pages", "Collapsed"), ("PhotoSize", "Collapsed")):
        g.run(UMG + "Widget:SetVisibility", g.get(key), InVisibility=visibility)
    profile, valid = store.active_profile(g)
    g.branch(valid)
    g.branch(g.pure(store.GAME + "DoesSaveGameExist", SlotName=store.slot(g, profile), UserIndex=0))
    saved = store.load(g, profile, save_class)
    seen = g.get("SeenEntry", save_class.get_path_name(), saved)
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=seen, B=entry["id"]))
    g.run(UMG + "Widget:SetVisibility", g.get("Undiscovered"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("Pages"), InVisibility="Visible")
    buffer = g.get("PhotoBytes", save_class.get_path_name(), saved)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=buffer), B=0))
    texture = g.pure(store.RENDER + "ImportBufferAsTexture2D", Buffer=buffer)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=texture))
    g.run(UMG + "Image:SetBrushFromTexture", g.get("Photo"), Texture=texture, bMatchSize=False)
    g.run(UMG + "Widget:SetVisibility", g.get("PhotoSize"), InVisibility="Visible")

    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventConstruct", "Construct", 0)
    button = events.get("CloseButton")
    action = next(str(c) for c in events.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
    before = {n.get_name() for n in events.g.list_all_nodes()}
    node = events.g.create_node_from_name(action, u.Vector2D(events.x, 0), [button])
    events.step(node)
    pp.link(button, pp.inp(node, "self"))
    handler, = [n for n in events.g.list_all_nodes()
                if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
    events.fork(pp.out(handler, "then"), 400).run(UMG + "Widget:RemoveFromParent")
    events.run(UMG + "Widget:SetKeyboardFocus", button)
    events.run(ME + "OpenBook")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 450)
    g.run(UMG + "Widget:RemoveFromParent")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))
    pp.compiled(bp)
    save(bp)
