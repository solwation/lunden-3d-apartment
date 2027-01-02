"""#3122: one of the web's dialogs (index.html `.card.dialog-card`) as a view of its own that the menu opens: the card, its × and
its two equal `.go` buttons from menu_look.py over the dimmed page. build_players.py, build_reset.py and build_boards.py put
their content in the column `card` returns. Lengths are CSS pixels, scaled on opening as build_ui.py's FitStage does.

Python cannot clear a widget tree, so a view whose tree is older than this layout is made anew: `--fresh` removes the
package before an editor has loaded it, and the next run builds it (as build_board_portraits.py).
"""
import hashlib
from pathlib import Path

import unreal as u

import menu_look as look
import player_parts as pp

UMG = "/Script/UMG."
WIDTH = 420  # .card max-width
VEIL = "#14232d"
FULL = {"h": u.HorizontalAlignment.H_ALIGN_FILL, "v": u.VerticalAlignment.V_ALIGN_FILL}
GREY = "#efefef", "#767676"  # the browser's own button, which the web's player rows are
TREE_TAG = "Lunden.DialogTree"


class Source:
    """Source widgets of one Widget Blueprint (build_ui.py's Tree)."""

    def __init__(self, wbp):
        self.wbp = wbp

    def add(self, cls, name, parent):
        widget = u.EditorUtilityLibrary.add_source_widget(self.wbp, cls, name, parent or "")
        if not widget:
            raise RuntimeError(f"Could not add {name} to {self.wbp.get_name()}")
        return widget

    def find(self, name):
        return u.EditorUtilityLibrary.find_source_widget_by_name(self.wbp, name)


class Dialog(look.Look):
    def __init__(self, wbp, faces=look.FACES):
        super().__init__(Source(wbp), *look.assets(faces))

    def layer(self):
        """Root and the Stage that FitStage scales; returns the layer that fills them."""
        self.tree.add(u.CanvasPanel, "Root", None)
        stage = self.add(u.ScaleBox, "Stage", "Root")
        stage.set_editor_property("stretch", u.Stretch.USER_SPECIFIED)
        slot = stage.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
        slot.set_offsets(u.Margin(0, 0, 0, 0))
        return self.overlay("Stage", "Layer", **FULL)

    def card(self, kicker, title, veil=0.7, title_px=26, top=64):
        """The whole view but its content: names Root, Stage, BtnCross and DialogTitle. Returns the content's column."""
        # .card h1: 2 px under it, which the paragraph's 12 px take in; the line boxes the browser gives both sizes
        return self.dialog_card(self.layer(), "Dialog", kicker, title, "BtnCross", width=WIDTH, paper=look.css("#ffffff", 0.92), veil=look.css(VEIL, veil),
                                title_px=title_px, kicker_height=16, title_height={26: 31, 22: 26}[title_px], gap=12, top=top)

    def paragraph(self, parent, words, gap):
        """.card p"""
        self.text(parent, words, 16, line=1.45, wrap=True, pad=(0, 0, 0, gap))

    def go(self, name, parent, words, alt=False, px=15, radius=8, pad=(0, 0, 0, 0)):
        """.card .go and .go.alt: as wide as the other one in its row, 44 px high"""
        white = look.css("#ffffff")
        if alt:
            looks = [look.box_brush(look.css(fill), radius, look.ACCENT, 2) for fill in ("#ffffff", "#f0f7fa", "#e2eef3")]
        else:
            looks = [look.box_brush(fill, radius) for fill in (look.ACCENT, look.css("#0e5f7f"), look.css("#0b4c66"))]
        self.button(name, self.box(parent, height=44, fill=1, pad=pad), look.button_style(*looks, text=look.ACCENT if alt else white),
                    (18, 0, 18, 0), look.CENTER_H, look.CENTER_V)
        self.text(name, words, px, face="semibold", box=name + "Label", inherit=True)
        self.fit(name + "Label")

    def plain_button(self, name, parent, padding):
        """The browser's own button; the caller adds the content and calls fit()."""
        fill, edge = GREY
        looks = [look.box_brush(look.css(colour), 3, look.css(edge), 1) for colour in (fill, "#e5e5e5", "#f5f5f5")]
        return self.button(name, parent, look.button_style(*looks, text=look.css("#000000")), padding)


def fit_stage(bp, and_then=None):
    """FitStage(): one CSS pixel is one screen pixel in windows under 1080 px high and follows the UI scale above that.
    `and_then(g, high)` goes on with the page's height in CSS px."""
    maths = "KismetMathLibrary:"
    g, _ = pp.function(bp, "FitStage")
    dpi = g.pure(maths + "FMax", A=g.pure(UMG + "WidgetLayoutLibrary:GetViewportScale"), B=0.1)
    pixel = g.pure(maths + "FMax", A=dpi, B=1.0)
    layer = g.pure(UMG + "Widget:GetParent", target=g.get("DialogDim"))
    box = g.cast(g.pure(UMG + "Widget:GetParent", target=layer), ["CastToScaleBox"], u.ScaleBox.static_class())
    g.run(UMG + "ScaleBox:SetUserSpecifiedScale", target=box, InUserSpecifiedScale=g.pure(maths + "Divide_DoubleDouble", A=pixel, B=dpi))
    if and_then:
        size = g.node_of(maths + "BreakVector2D", InVec=g.pure(UMG + "WidgetLayoutLibrary:GetViewportSize"))
        and_then(g, g.pure(maths + "Divide_DoubleDouble", A=pp.out(size, "Y"), B=pixel))


def label(g, name):
    """The text block in the InvalidationBox `name`."""
    return g.cast(g.pure(UMG + "ContentWidget:GetContent", target=g.get(name)), ["CastToTextBlock"], u.TextBlock.static_class())


def show(g, widget, condition, yes, no):
    """SetVisibility(`yes` when `condition`, else `no`), ESlateVisibility: 0 Visible, 1 Collapsed, 2 Hidden."""
    number = g.op("SelectInt", A=yes, B=no, bPickA=condition)
    g.run(UMG + "Widget:SetVisibility", target=widget, InVisibility=g.op("Conv_IntToByte", InInt=number))


def assign(wbp, ed, chain, name, action, y):
    """Binds the widget's event (On Clicked, On Text Committed) after `chain`; returns the chain after it and the event's node."""
    widget = pp.out(ed.add_get_member_variable_node(name, ""), name)
    choices = [str(c) for c in ed.list_available_nodes([widget]) if str(c).endswith("|Assign" + action)]
    before = {nd.get_name() for nd in ed.list_all_nodes()}
    node = ed.create_node_from_name(choices[0], u.Vector2D(0, 0), [widget]) if choices else None
    if not node:
        raise RuntimeError(f"No Assign{action} for {name}")
    pp.link(chain, pp.BP.find_execute_pin(node))
    widget.try_create_connection(pp.inp(node, "self"))
    handler = [nd for nd in ed.list_all_nodes() if nd.get_name() not in before and nd.get_class().get_name() == "K2Node_CustomEvent"]
    if len(handler) != 1:
        raise RuntimeError(f"Assign{action} for {name} made {len(handler)} events")
    pp.BP.set_node_pos(handler[0], u.IntPoint(0, y))
    return pp.BP.find_then_pin(node), handler[0]


def construct(wbp, clicks, enter=None, changed=None):
    """Construct with an On Clicked per (button, function, inputs) of `clicks`, `enter`'s (text box, function) for the Enter key
    in it and `changed`'s (combo box, function) for a new choice; returns the Graph after them."""
    me = wbp.generated_class().get_path_name() + ":"
    ed = pp.GRAPH.get_graph_editor_by_name(wbp, "EventGraph")
    start = pp.BP.add_event_override(wbp, "Construct", u.IntPoint(0, 0))
    if not start:
        raise RuntimeError(wbp.get_name() + ": no Construct event")
    chain, y = pp.BP.find_then_pin(start), 400
    for button, call, inputs in clicks:
        chain, event = assign(wbp, ed, chain, button, "OnClicked", y)
        h = pp.Graph(ed, pp.BP.find_then_pin(event), wbp)
        h.x, h.y, y = 300, y, y + 200
        h.run(me + call, **inputs)
        pp.BP.compile_blueprint(wbp)  # gives the new handler a unique name before the next one
    if enter:
        chain, event = assign(wbp, ed, chain, enter[0], "OnTextCommitted", y)
        h = pp.Graph(ed, pp.BP.find_then_pin(event), wbp)
        h.x, h.y = 300, y
        h.branch(h.op("EqualEqual_ByteByte", A=pp.out(event, "CommitMethod"), B=1))  # ETextCommit::OnEnter
        h.run(me + enter[1])
        pp.BP.compile_blueprint(wbp)
    if changed:
        chain, event = assign(wbp, ed, chain, changed[0], "OnSelectionChanged", y)
        h = pp.Graph(ed, pp.BP.find_then_pin(event), wbp)
        h.x, h.y = 300, y
        h.run(me + changed[1])
        pp.BP.compile_blueprint(wbp)
    g = pp.Graph(ed, chain, wbp)
    g.x, g.y = 4000, 0
    return g


def spec(*files):
    """The inputs' hash: these files, this one and the look."""
    data = b"".join(Path(f).read_bytes() for f in (*files, __file__, look.__file__, pp.__file__))
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def remove(path):
    """--fresh: the package goes before an editor has loaded it."""
    package = Path(__file__).resolve().parents[3] / "unreal/Lunden/Content" / (path.removeprefix("/Game/") + ".uasset")
    package.unlink(missing_ok=True)


def opened(path, tree, functions, version, script):
    """The view's Widget Blueprint without its graphs: new with `tree(wbp)`, or kept when its tree is `version`."""
    if not pp.ASSETS.does_asset_exist(path):
        folder, name = path.rsplit("/", 1)
        wbp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory())
        tree(wbp)
        pp.ASSETS.set_metadata_tag(wbp, TREE_TAG, version)
        return wbp
    wbp = pp.ASSETS.load_asset(path)
    if pp.ASSETS.get_metadata_tag(wbp, TREE_TAG) != version:
        raise RuntimeError(f"{path} has an older layout: run {script} --fresh, then {script} again")
    events = pp.GRAPH.get_graph_editor_by_name(wbp, "EventGraph")
    events.remove_nodes(list(events.list_all_nodes()))
    for f in functions:
        if pp.BP.find_graph(wbp, f):
            pp.BP.remove_function_graph(wbp, f)
    return wbp
