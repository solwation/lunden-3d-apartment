"""Build #3347's reading of the book on the tray table by the armchair (src/book.js #140, main.js showBook) for the
Windows game.

    run-python.ps1 tools/unreal-engine/python/build_book.py [--check | --force]

Data: tools/unreal-engine/book-contract.json (book-contract.mjs: the story's pages from src/book.js, the controls and the
look of index.html's #book-panel). The book itself is the export's carry item `furn_book_*` (#2595), which the hand
already takes, holds and puts down.

BPC_LundenBook (character row `Book` in player-extensions.json) watches the hand. With the book in it, the right mouse
button (the pad's LT: the web's right click, Holdable.use with useLabel 'Läs') opens the reading panel WBP_LundenBook:
the two-page spread (the title page first, then the pages in order, each with its number), "Uppslag N av M", the turning buttons ‹ › (hudicons.js's chevrons on the glass) and
the × in the card's corner, and "A D bläddrar · E stänger". Opening counts `read` (main.js `if (show) bump('read')`)
and rustles (sfx.paper); so does every turn that changes the spread, as Book.turn. While it is open the panel has the
input to itself (UI only, as the poster panel): A, ←, the D-pad or the left stick left and LB turn back; D, →, the
D-pad or the stick right, RB, RT and a left click turn on (main.js click: "reading the book: the next page"); E, Esc,
the pad's X, B or Start and × close it. The spread is kept between openings, as the web's Book keeps `spread`. Taking
the book also rustles (onTake). The pause menu or the book leaving the hand closes it (onPut).
The panel's pages are built once from the contract (a WidgetSwitcher per side), so turning only switches them. The
face is Gelasio (menu_look.py: Georgia's letter widths), which has no bold or italic: the chapter headings are regular
and the one italic line ("SAKNAS: ...") is sheared instead. Not built: the shadow under the spread and the pages'
shading towards the spine (index.html's linear-gradient), the touch layout's single page.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import build_stats  # noqa: E402
import pad_input  # noqa: E402
from drawing_panel import srgb_colour  # noqa: E402
from build_network_peers import local_value  # noqa: E402

ROOT = "/Game/Lunden/Book"
COMPONENT = ROOT + "/BPC_LundenBook"
WIDGET = ROOT + "/WBP_LundenBook"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
RUSTLE = "/Game/Lunden/Drawings/SW_LundenPaperRustle"  # sfx.paper (paper_ball.py)
FONT = "/Game/Lunden/UI/Menu/F_LundenMenuTitle"  # Gelasio (build_menu_fonts.py)
BUTTON_FONT = "/Game/Lunden/UI/Menu/F_LundenMenuSemibold"  # Selawik semibold: 600 system-ui
TEXT_FONT = "/Game/Lunden/UI/Menu/F_LundenMenuRegular"  # Selawik: 13px system-ui
REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "tools/unreal-engine/book-contract.json"
SPEC_TAG = "Lunden.BookSpec"
UMG = "/Script/UMG."
PC = "/Script/Engine.PlayerController"
K, A, S = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:"
UTIL = u.EditorUtilityLibrary
PREVIOUS, NEXT, CLOSE = 1, 2, 3
W_FUNCTIONS = ("SetSpread", "Show", "OnPreviewKeyDown", "OnMouseButtonDown")
C_FUNCTIONS = ("Holding", "Ensure", "Rustle", "Prompt", "Open", "Close", "Turn", "Step", "CountStat", pad_input.FUNCTION)
GELASIO_LINE = 1.27  # Gelasio's own line height in em (menu_look.LINE["title"])


def read_spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def save(asset):
    if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_name()}")


def font_info(path, px):
    info = u.SlateFontInfo()
    info.set_editor_property("font_object", pp.ASSETS.load_asset(path))
    info.set_editor_property("typeface_font_name", "Default")
    info.set_editor_property("size", px * 0.75)  # Slate's sizes are points at 96 dpi (menu_look.py)
    return info


# --- WBP_LundenBook -------------------------------------------------------------------------------------------------------

def tree(bp, c):
    look = c["look"]
    ink = srgb_colour("#" + look["ink"])

    def add(cls, key, parent=""):
        widget = UTIL.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create book widget " + key)
        return widget

    def text(key, parent, words, px, colour=ink, font=FONT, wrap=False, centre=False, line=None):
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        block.set_editor_property("font", font_info(font, px))
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=colour))
        if wrap:
            block.set_editor_property("auto_wrap_text", True)
        if centre:
            block.set_editor_property("justification", u.TextJustify.CENTER)
        if line:
            block.set_editor_property("line_height_percentage", line)
        return block

    def holder(key, parent):
        box = add(u.InvalidationBox, key, parent)  # (a variable: the graphs reach its content through it)
        box.set_editor_property("can_cache", False)
        return box

    px, line = look["text"], look["lineHeight"] / GELASIO_LINE
    paper = srgb_colour("#" + look["paper"])

    def page(side, index, number, body):
        """One page of a side's switcher: its text in a scroll box (overflow: auto) and its number at the bottom."""
        key = f"{side}{index}"
        column = add(u.VerticalBox, key, side + "Pages")
        scroll = add(u.ScrollBox, key + "Scroll", key)
        scroll.get_editor_property("slot").set_size(u.SlateChildSize(1.0, u.SlateSizeRule.FILL))
        flow = add(u.VerticalBox, key + "Flow", key + "Scroll")
        body(key, key + "Flow")
        if number:
            no = text(key + "No", key, str(number), look["number"], u.LinearColor(ink.r, ink.g, ink.b, look["numberOpacity"]), centre=True)
            no.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        return flow

    def title_page(key, flow):
        spacer = add(u.Spacer, key + "Above", flow)
        spacer.set_editor_property("size", u.Vector2D(0, (look["height"] - 2 * look["clothWidth"] - look["padding"][0] - look["padding"][2]) / 2 - 1.4 * look["title"]))
        t = text(key + "Title", flow, c["title"], look["title"], centre=True)
        t.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        t.get_editor_property("slot").set_padding(u.Margin(0, 0, 0, 0.4 * look["title"]))
        a = text(key + "Author", flow, c["author"], px, centre=True, line=line)
        a.get_editor_property("slot").set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)

    def story(p):
        def body(key, flow):
            if p["heading"]:
                h = text(key + "H", flow, p["heading"], look["heading"], wrap=True, line=line)
                h.get_editor_property("slot").set_padding(u.Margin(0, 0, 0, look["headingGap"] * look["heading"]))
            for j, para in enumerate(p["paragraphs"]):
                words = para["text"] if para.get("centre") else "\u00a0" * 4 + para["text"]  # text-indent: 1em
                b = text(f"{key}P{j}", flow, words, px, wrap=True, centre=para.get("centre", False), line=line)
                b.get_editor_property("slot").set_padding(u.Margin(0, 2 * px if para.get("centre") else 0, 0, look["paragraphGap"] * px))
                if para.get("italic"):
                    b.set_render_transform(u.WidgetTransform(u.Vector2D(0, 0), u.Vector2D(1, 1), u.Vector2D(-12, 0), 0.0))  # (no italic Gelasio: a slanted line)
        return body

    add(u.CanvasPanel, "Root")
    panel = holder("PanelBox", "Root")  # #book-panel: inset 0, rgba(20, 35, 45, 0.35), the card centred
    slot = panel.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    shade = add(u.Border, "Shade", "PanelBox")
    r, g, b, a = look["dim"]
    shade.set_brush_color(srgb_colour("#%02x%02x%02x" % (r, g, b), a))
    shade.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
    shade.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
    top = add(u.Overlay, "Card", "Shade")  # .dialog-card: padding-top 64px, the × at top 8 right 8
    column = add(u.VerticalBox, "Column", "Card")
    column.get_editor_property("slot").set_padding(u.Margin(0, 64, 0, 0))
    frame = add(u.Border, "Cloth", "Column")  # .spread: inset 0 0 0 6px #2f4f6b round the paper
    frame.set_brush_color(srgb_colour("#" + look["cloth"]))
    frame.set_padding(u.Margin(*[look["clothWidth"]] * 4))
    size = add(u.SizeBox, "SpreadSize", "Cloth")
    size.set_width_override(look["width"] - 2 * look["clothWidth"])
    size.set_height_override(look["height"] - 2 * look["clothWidth"])
    spread = add(u.HorizontalBox, "Spread", "SpreadSize")
    pad = look["padding"]  # 30px 30px 34px: the number sits 10px from the bottom
    for side in ("Left", "Right"):
        if side == "Right":
            rule = add(u.Border, "Rule", "Spread")  # .left: border-right 1px #d8ceb3
            rule.set_brush_color(srgb_colour("#" + look["rule"]))
            rule.set_padding(u.Margin(0.5, 0, 0.5, 0))
        sheet = add(u.Border, side + "Sheet", "Spread")
        sheet.get_editor_property("slot").set_size(u.SlateChildSize(1.0, u.SlateSizeRule.FILL))
        sheet.set_brush_color(paper)
        sheet.set_padding(u.Margin(pad[3] - look["clothWidth"] if side == "Left" else pad[3], pad[0] - look["clothWidth"],
                                   pad[1] if side == "Left" else pad[1] - look["clothWidth"], 10 - look["clothWidth"]))
        holder(side + "Box", side + "Sheet")
        add(u.WidgetSwitcher, side + "Pages", side + "Box")
        # child 0 the title page, child i the page i (1-based), the last a blank page
        for i in range(len(c["pages"]) + 2):
            if i == 0:
                page(side, i, None, title_page)
            elif i <= len(c["pages"]):
                page(side, i, i, story(c["pages"][i - 1]))
            else:
                page(side, i, None, lambda key, flow: None)
    close_size = add(u.SizeBox, "CloseSize", "Card")  # .dialog-close: 48 x 48, #26333a, a white 28px ×
    close_size.set_width_override(48)
    close_size.set_height_override(48)
    close = add(u.Button, "Close", "CloseSize")
    close.set_editor_property("is_focusable", True)
    close_slot = close_size.get_editor_property("slot")
    close_slot.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_RIGHT)
    close_slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_TOP)
    close_slot.set_padding(u.Margin(0, 8, 8, 0))
    close.set_background_color(srgb_colour("#26333a"))
    text("CloseText", "Close", c["texts"]["close"], 28, u.LinearColor(1, 1, 1, 1), BUTTON_FONT)
    row = add(u.HorizontalBox, "Row", "Column")  # .row: margin-top 10px, gap 8px, white 13px system-ui
    row.get_editor_property("slot").set_padding(u.Margin(0, 10, 0, 0))
    r, g, b, a = look["button"]["glass"]
    for key, words in (("Previous", c["texts"]["previous"]), ("Next", c["texts"]["next"])):
        holder_size = add(u.SizeBox, key + "Size", "Row")  # hudicons.css .hud-icon-button: 48 x 48, the glass, a chevron
        holder_size.set_width_override(look["button"]["size"])
        holder_size.set_height_override(look["button"]["size"])
        holder_size.get_editor_property("slot").set_padding(u.Margin(0, 0, 8, 0))
        button = add(u.Button, key, key + "Size")
        button.set_editor_property("is_focusable", False)
        button.set_background_color(srgb_colour("#%02x%02x%02x" % (r, g, b), a))
        text(key + "Text", key, words, 1.6 * look["button"]["icon"], u.LinearColor(1, 1, 1, 1), BUTTON_FONT)
    info = holder("Info", "Row")
    info.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
    text("InfoText", "Info", c["texts"]["info"].replace("{n}", "1").replace("{m}", str(c["spreads"])), 13, u.LinearColor(1, 1, 1, 1), TEXT_FONT)
    gap = add(u.Spacer, "Gap", "Row")
    gap.get_editor_property("slot").set_size(u.SlateChildSize(1.0, u.SlateSizeRule.FILL))
    keys = text("Keys", "Row", c["texts"]["keys"], 13, u.LinearColor(1, 1, 1, 1), TEXT_FONT)
    keys.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
    # the prompt while the book is in the hand, above the inventory (as the binoculars' "Högerklick: kika")
    prompt = holder("Prompt", "Root")
    pslot = prompt.get_editor_property("slot")
    pslot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
    pslot.set_alignment(u.Vector2D(.5, 1))
    pslot.set_position(u.Vector2D(0, -100))
    pslot.set_auto_size(True)
    block = text("PromptText", "Prompt", c["texts"]["prompt"], 15, u.LinearColor(1, 1, 1, 1), TEXT_FONT, centre=True)
    block.set_editor_property("shadow_offset", u.Vector2D(0, 1))
    block.set_editor_property("shadow_color_and_opacity", u.LinearColor(0, 0, 0, 0.9))


def text_of(g, box):
    return g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(box)), ["CastToTextBlock"], u.TextBlock.static_class())


def set_words(g, block, words):
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))


def widget_graphs(bp, c):
    blank = len(c["pages"]) + 1
    # SetSpread(Spread, Spreads): book.render: page 2s - 1 on the left (the title page for s = 0), 2s on the right
    # (blank past the last page), "Uppslag s + 1 av m"
    g, p = pp.function(bp, "SetSpread", [("Spread", pp.INT), ("Spreads", pp.INT)])
    twice = g.op("Multiply_IntInt", A=p["Spread"], B=2)
    for side, index in (("Left", twice), ("Right", g.op("Min", A=g.op("Add_IntInt", A=twice, B=1), B=blank))):
        switch = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(side + "Box")), ["CastToWidgetSwitcher"],
                        u.WidgetSwitcher.static_class())
        g.run(UMG + "WidgetSwitcher:SetActiveWidgetIndex", switch, Index=index)
    before, rest = c["texts"]["info"].split("{n}")
    middle, after = rest.split("{m}")
    words = g.pure(S + "Concat_StrStr", A=before, B=g.pure(S + "Conv_IntToString", InInt=g.op("Add_IntInt", A=p["Spread"], B=1)))
    words = g.pure(S + "Concat_StrStr", A=words, B=middle)
    words = g.pure(S + "Concat_StrStr", A=words, B=g.pure(S + "Conv_IntToString", InInt=p["Spreads"]))
    words = g.pure(S + "Concat_StrStr", A=words, B=after)
    set_words(g, text_of(g, "Info"), words)

    # Show(Reading, Prompt): the panel while reading (it then takes the mouse), else only the prompt (when there is one)
    g, p = pp.function(bp, "Show", [("Reading", pp.BOOL), ("Prompt", pp.STRING)])
    set_words(g, text_of(g, "Prompt"), p["Prompt"])
    g.run(UMG + "Widget:SetVisibility", g.get("PanelBox"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("Prompt"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", InVisibility="HitTestInvisible")
    reading = g.branch(p["Reading"])
    g.run(UMG + "Widget:SetVisibility", InVisibility="Visible")
    g.run(UMG + "Widget:SetVisibility", g.get("PanelBox"), InVisibility="Visible")
    h = g.fork(reading, 400)
    h.branch(h.op("Not_PreBool", A=h.pure(S + "IsEmpty", InString=p["Prompt"])))
    h.run(UMG + "Widget:SetVisibility", h.get("Prompt"), InVisibility="HitTestInvisible")

    # the buttons: ‹ 1, › 2, × 3 (read and reset by BPC_LundenBook's Step)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    g.set("Action", 0)
    for row, (key, action) in enumerate((("Previous", PREVIOUS), ("Next", NEXT), ("Close", CLOSE))):
        button = g.get(key)
        choice = next(str(x) for x in g.g.list_available_nodes([button]) if str(x).endswith("|AssignOnClicked"))
        before_nodes = {node.get_name() for node in g.g.list_all_nodes()}
        assign = g.g.create_node_from_name(choice, u.Vector2D(g.x, 0), [button])
        g.step(assign)
        pp.link(button, pp.inp(assign, "self"))
        handler, = [node for node in g.g.list_all_nodes() if node.get_name() not in before_nodes
                    and node.get_class().get_name() == "K2Node_CustomEvent"]
        g.fork(pp.out(handler, "then"), 400 + 200 * row).set("Action", action)
        pp.BP.compile_blueprint(bp)  # a unique name for the handler before the next one (bestiary_ui.bind)

    handled, unhandled = UMG + "WidgetBlueprintLibrary:Handled", UMG + "WidgetBlueprintLibrary:Unhandled"
    # the keys (book.key, main.js keydown: E / Escape close the reading mode)
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    for row, (names, action) in enumerate(((c["keys"]["previous"], PREVIOUS), (c["keys"]["next"], NEXT), (c["keys"]["close"], CLOSE))):
        found = None
        for name in names:
            same = g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B=name)
            found = same if found is None else g.op("BooleanOR", A=found, B=same)
        other = g.fork(g.branch(found), 300 + 250 * row)
        g.set("Action", action)
        g.ret(ReturnValue=g.pure(handled))
        g = other
    g.ret(ReturnValue=g.pure(unhandled))

    # a left click anywhere but on a button turns on (main.js click: "reading the book: the next page")
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnMouseButtonDown"))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    button = g.pure("KismetInputLibrary:PointerEvent_GetEffectingButton", Input=pp.out(entry, "MouseEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=button, B="LeftMouseButton")), 300)
    g.set("Action", NEXT)
    g.ret(ReturnValue=g.pure(handled))
    other.ret(ReturnValue=other.pure(handled))  # (the panel keeps every click: the game behind it has none)


def build_widget(c):
    for asset in (FONT, BUTTON_FONT, TEXT_FONT):
        if not pp.ASSETS.does_asset_exist(asset):
            raise RuntimeError(f"Missing {asset}: run build_menu_fonts.py")
    if pp.ASSETS.does_asset_exist(WIDGET):  # (the tree is built from the contract: anew every time)
        if pp.ASSETS.does_asset_exist(COMPONENT):  # first the component's references to it go (its graphs, Panel)
            comp = pp.fresh_component(COMPONENT, C_FUNCTIONS)
            if "Panel" in {str(n) for n in pp.BP.list_member_variable_names(comp)}:
                pp.BP.change_member_variable_type(comp, "Panel", pp.BP.get_object_reference_type(u.UserWidget.static_class()))
            pp.BP.compile_blueprint(comp)
        if not pp.ASSETS.delete_asset(WIDGET):
            raise RuntimeError("Could not delete the old " + WIDGET)
    folder, name = WIDGET.rsplit("/", 1)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if not bp:
        raise RuntimeError("Could not create " + WIDGET)
    tree(bp, c)
    pp.variables(bp, {"Action": pp.INT})
    pp.BP.set_blueprint_variable_instance_editable(bp, "Action", True)  # tests press the buttons through it
    widget_graphs(bp, c)
    pp.compiled(bp)
    save(bp)
    return bp


# --- BPC_LundenBook -------------------------------------------------------------------------------------------------------

def book_component(c, widget_bp, book_id):
    wclass = widget_bp.generated_class()
    wpath = wclass.get_path_name()
    bp = pp.fresh_component(COMPONENT, C_FUNCTIONS)
    if "Panel" in {str(n) for n in pp.BP.list_member_variable_names(bp)}:  # (build_widget made it a plain widget)
        pp.BP.change_member_variable_type(bp, "Panel", pp.BP.get_object_reference_type(wclass))
    pp.variables(bp, {"BookTag": pp.NAME, "Spreads": pp.INT, "Spread": pp.INT, "Reading": pp.BOOL, "HeldBefore": pp.BOOL,
                      "Panel": pp.BP.get_object_reference_type(wclass), "Opens": pp.INT, "Turns": pp.INT, "Rustles": pp.INT,
                      "PromptWords": pp.STRING, "PadPromptWords": pp.STRING, "Shown": pp.STRING, "Ready": pp.BOOL,
                      "ReadKey": pp.STRING, "RustleSound": pp.BP.get_object_reference_type(u.SoundBase.static_class())})
    for name in ("Spread", "Reading", "Opens", "Turns", "Rustles", "Ready", "Panel", "Shown"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(COMPONENT) + ":"
    hand = pp.class_path(HAND)
    build_stats.count_function(bp)
    pad_input.add_pad_active(bp)

    def controller(g):
        pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        g.branch(g.pure(K + "IsValid", Object=pc))
        return pc

    # Holding() -> Held: the book is the hand's held carry item
    g, _ = pp.function(bp, "Holding", [], [("Held", pp.BOOL)])
    found = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=hand)
    none = g.branch(g.pure(K + "IsValid", Object=found))
    typed = pp.cast_component(g, found, HAND)
    index = g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", hand, typed), ItemToFind=g.get("BookTag"))
    g.ret(Held=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=index, B=0),
                    B=g.op("EqualEqual_IntInt", A=g.get("Held", hand, typed), B=index)))
    g.fork(none, 300).ret(Held=False)

    # Ensure(): the panel, made once and kept in the view (it shows the prompt or the spread)
    g, _ = pp.function(bp, "Ensure")
    pc = controller(g)
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Panel"))))
    made = g.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", wpath)
    pp.feed(made, "OwningPlayer", pc)
    g.step(made)
    g.set("Panel", pp.out(made, "ReturnValue"))
    g.branch(g.pure(K + "IsValid", Object=g.get("Panel")))
    g.run(UMG + "UserWidget:AddToViewport", g.get("Panel"), ZOrder=6)
    g.run(wpath + ":Show", g.get("Panel"), Reading=False, Prompt="")
    g.set("Shown", "")

    # Rustle(): sfx.paper (the book is in the hand: at the eyes), counted for the tests (they run with -nosound)
    g, _ = pp.function(bp, "Rustle")
    g.set("Rustles", g.op("Add_IntInt", A=g.get("Rustles"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("RustleSound"))

    # Prompt(Words): the panel's state while not reading: the prompt, or nothing
    g, p = pp.function(bp, "Prompt", [("Words", pp.STRING)])
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Words"], B=g.get("Shown")))
    g.run(me + "Ensure")
    g.branch(g.pure(K + "IsValid", Object=g.get("Panel")))
    g.run(wpath + ":Show", g.get("Panel"), Reading=False, Prompt=p["Words"])
    g.set("Shown", p["Words"])

    # Open(): showBook(true): the spread where it was left, UI-only input, sfx.paper, bump('read')
    g, _ = pp.function(bp, "Open")
    pc = controller(g)
    g.run(me + "Ensure")
    g.branch(g.pure(K + "IsValid", Object=g.get("Panel")))
    g.set("Reading", True)
    g.set("Action", 0, wpath, g.get("Panel"))
    g.run(wpath + ":SetSpread", g.get("Panel"), Spread=g.get("Spread"), Spreads=g.get("Spreads"))
    g.run(wpath + ":Show", g.get("Panel"), Reading=True, Prompt="")
    g.set("Shown", "-")
    close = g.get("Close", wpath, g.get("Panel"))
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=pc, InWidgetToFocus=close,
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, PC, pc)
    g.run(UMG + "Widget:SetKeyboardFocus", target=close)
    g.set("Opens", g.op("Add_IntInt", A=g.get("Opens"), B=1))
    g.run(me + "Rustle")
    g.run(me + "CountStat", Key=g.get("ReadKey"), Amount=1)

    # Close(): showBook(false): the game's input back, the prompt again while the book is still held
    g, _ = pp.function(bp, "Close")
    g.branch(g.get("Reading"))
    g.set("Reading", False)
    g.set("Shown", "-")
    pc = controller(g)
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=pc, bFlushInput=True)
    g.set("bShowMouseCursor", False, PC, pc)
    g.branch(g.pure(K + "IsValid", Object=g.get("Panel")))
    g.run(wpath + ":Show", g.get("Panel"), Reading=False, Prompt="")
    g.set("Shown", "")

    # Turn(D): book.turn: within the spreads; a change rustles
    g, p = pp.function(bp, "Turn", [("D", pp.INT)])
    s = g.op("Clamp", Value=g.op("Add_IntInt", A=g.get("Spread"), B=p["D"]), Min=0,
             Max=g.op("Subtract_IntInt", A=g.get("Spreads"), B=1))
    g.branch(g.op("NotEqual_IntInt", A=s, B=g.get("Spread")))
    g.set("Spread", s)
    g.set("Turns", g.op("Add_IntInt", A=g.get("Turns"), B=1))
    g.branch(g.pure(K + "IsValid", Object=g.get("Panel")))
    g.run(wpath + ":SetSpread", g.get("Panel"), Spread=g.get("Spread"), Spreads=g.get("Spreads"))
    g.run(me + "Rustle")

    # Step(): every tick
    g, _ = pp.function(bp, "Step")
    g.set("Ready", True)
    held = local_value(g, "HeldNow", pp.BOOL, pp.out(g.node_of(me + "Holding"), "Held"))
    pc = controller(g)
    reading = g.branch(g.op("Not_PreBool", A=g.get("Reading")))
    # not reading: onTake's rustle, the prompt, the right mouse button / LT opens
    took = g.branch(g.op("BooleanAND", A=held, B=g.op("Not_PreBool", A=g.get("HeldBefore"))))
    g.run(me + "Rustle")
    merge(g, took)
    g.set("HeldBefore", held)
    free = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                B=g.op("Not_PreBool", A=g.get("bShowMouseCursor", PC, pc)))
    words = pad_input.words(g, me, g.get("PromptWords"), g.get("PadPromptWords"))
    g.run(me + "Prompt", Words=g.op("SelectString", A=words, B="", bPickA=g.op("BooleanAND", A=held, B=free)))
    g.branch(g.op("BooleanAND", A=held, B=free))
    g.branch(pad_input.key(g, pc, "RightMouseButton"))
    g.run(me + "Open")
    # reading: the pause menu taking the mouse or the book leaving the hand closes it (main.js showOverlay, onPut);
    # else the panel's action: 1 back, 2 on, 3 close
    r = g.fork(reading, 600)
    r.x = 300
    away = r.branch(r.op("BooleanAND", A=held, B=r.get("bShowMouseCursor", PC, pc)))
    r.branch(r.pure(K + "IsValid", Object=r.get("Panel")))
    asked = local_value(r, "Asked", pp.INT, r.get("Action", wpath, r.get("Panel")))
    r.set("Action", 0, wpath, r.get("Panel"))
    other = r.branch(r.op("EqualEqual_IntInt", A=asked, B=CLOSE))
    r.run(me + "Close")
    n = r.fork(other, 800)
    forward = n.branch(n.op("EqualEqual_IntInt", A=asked, B=PREVIOUS))
    n.run(me + "Turn", D=-1)
    f = n.fork(forward, 1000)
    f.branch(f.op("EqualEqual_IntInt", A=asked, B=NEXT))
    f.run(me + "Turn", D=1)
    r.fork(away, 1200).run(me + "Close")

    ev = pp.events(bp)
    tick = pp.event(ev, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    ev.run(me + "Step")
    pp.compiled(bp)
    dflt = u.get_default_object(bp.generated_class())
    for name, value in {"BookTag": u.Name(book_id), "Spreads": int(c["spreads"]), "Spread": 0,
                        "PromptWords": c["texts"]["prompt"], "PadPromptWords": c["texts"]["padPrompt"],
                        "ReadKey": c["stats"]["read"], "RustleSound": pp.ASSETS.load_asset(RUSTLE)}.items():
        dflt.set_editor_property(name, value)
    return bp


def merge(g, *execs):
    """A pass-through Branch that g's own chain and every one of `execs` continue into (drawing_hand.merge)."""
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


def book_id():
    """The export's book (#2595): the carry item whose id starts furn_book_."""
    m = json.loads((REPO / "unreal/Lunden/Import/measurements.json").read_text(encoding="utf-8"))
    ids = [i["id"] for i in m["interaction"]["carry"]["items"] if i["id"].startswith("furn_book_")]
    if len(ids) != 1:
        raise RuntimeError(f"{len(ids)} books among the export's carry items: {ids}")
    return ids[0]


def build(c, ident):
    for path in (pp.class_path(HAND), pp.class_path("/Game/Lunden/Stats/BPC_LundenStats")):
        if not u.load_class(None, path):
            raise RuntimeError(f"Build {path} first (build_hand.py, build_stats.py)")
    if not pp.ASSETS.does_asset_exist(RUSTLE):
        raise RuntimeError(f"Missing {RUSTLE} (build_drawings.py)")
    if not pp.ASSETS.does_directory_exist(ROOT):
        pp.ASSETS.make_directory(ROOT)
    widget = build_widget(c)
    comp = book_component(c, widget, ident)
    save(comp)
    return widget, comp


def main(argv):
    c, ident = read_spec(), book_id()
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(c, sort_keys=True).encode()
                           + ident.encode()).hexdigest()
    have = [pp.ASSETS.load_asset(p) if pp.ASSETS.does_asset_exist(p) else None for p in (WIDGET, COMPONENT)]
    if all(have) and all(pp.ASSETS.get_metadata_tag(a, SPEC_TAG) == stamp for a in have) and "--force" not in argv:
        for a in have:
            pp.compiled(a)
    elif "--check" in argv:
        raise RuntimeError("Rebuild the book from the current contract (build_book.py)")
    else:
        for a in build(c, ident):
            pp.ASSETS.set_metadata_tag(a, SPEC_TAG, stamp)
            save(a)
    u.log(f"LUNDEN_BOOK_OK book={ident} pages={len(c['pages'])} spreads={c['spreads']} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
