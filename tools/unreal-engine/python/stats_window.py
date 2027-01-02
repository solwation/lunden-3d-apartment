"""Statistik (WBP_LundenStats, #2644) and Medaljer (WBP_LundenMedals): the web's full-screen #stats and its #medal-dialog, opened by
the menu (ui-extensions.json rows Stats and Medals).

Words, sizes and colours are index.html's (#3122): the rows of src/stats.js in columns at least 260 px wide, each with its emoji, its
value to the right and its small line under it; the medals of src/medals.js two and two, the unlocked ones first on yellow paper, the
locked ones grey with a bar to the next level. BPC_LundenStats.Describe (build_stats.py) leaves both lists in its View... variables.
`Rows` and `Medals` keep its plain text, hidden, for the tests.

The emoji are pictures (ui-art/emoji, emoji-art.cjs; Noto Emoji), since Unreal's fonts have none. Deviations: the lists are read when
the window opens (the web's follow the play behind them), and the card of medals ends 16 px from a low window's edges, not 12.

build_stats.py builds both after the component: `build_stats.py --fresh` and then `build_stats.py` after a new LAYOUT, since a widget tree
cannot be changed in place. build_menu_views.py adds the keys after it.
"""
import hashlib
import json
from pathlib import Path

import unreal as u

import menu_dialog
import menu_look as look
import player_parts as pp
from menu_look import css, picture_brush

ROOT = "/Game/Lunden/Stats"
COMPONENT = ROOT + "/BPC_LundenStats"
STATS, MEDALS = ROOT + "/WBP_LundenStats", ROOT + "/WBP_LundenMedals"
ME = pp.class_path(COMPONENT) + ":"
UMG = "/Script/UMG."
TEXT = "KismetStringLibrary:"
REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "tools/unreal-engine/stats-contract.json"
ART = REPO / "tools/unreal-engine/ui-art/emoji"
ART_TAG = "Lunden.StatsArtHash"
ART_FOLDER = "/Game/Lunden/Generated/Stats/Art"  # (generated, not versioned: generated-dependencies.json)
SPEC_TAG = "Lunden.SpecHash"
LAYOUT = "3122"  # a new value makes the widget trees anew
EMOJI = 136 / 109, 128 / 109  # Noto Color Emoji's glyph in em; emoji-art.cjs draws all of it
LOCKED = "❔"
GOT, SHUT, SECRET = range(3)  # Describe's ViewKinds
# #stats: background, .stats-header's line, .stat-row's line, its small text; #stats-body's columns
TITLE, PAPER, HEAD_LINE, ROW_LINE, SMALL = "Statistik & resultat", ("#14232d", 0.94), 0.2, 0.08, 0.7
LEAST, GAP = 260, 36
SIDE, BAR = 24, 12  # the page's padding, and how much of it the scroll bar takes
# #medal-dialog: .medal-card (got, locked, secret), .mc-bar and its fill
KICKER, NAME = "ACHIEVEMENTS", "Medaljer"
PAPERS = ("#fff6dc", "#e3c466"), ("#eaf1f5", "#c8d6df"), ("#dfe6ea", "#c8d6df")
TRACK, FILL, FADED = "#c8d6df", "#3b8f6a", 0.45
CARD, BETWEEN = 174, 8  # two .medal-card in the dialog's 356 px
METER = CARD - 2 * 9
AROUND = 186.4  # the dialog's height without its list, and its distance to the page's edges
FUNCTIONS = ("ShowStats", "FitStage", "CloseView")


def contract():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def emoji_file(icon, grey=False):
    return "-".join(f"{ord(c):x}" for c in icon if c != "\ufe0f") + ("-grey" if grey else "") + ".png"


def wanted(data):
    """Every picture of the two windows: a row's, a medal's in colour and in grey, and the secret medal's."""
    return [*(emoji_file(r["icon"]) for r in data["rows"]), *medal_files(data)]


def medal_files(data):
    """The medals' pictures as the graph finds them: in colour, in grey, then the secret one's."""
    return [*(emoji_file(m["icon"]) for m in data["medals"]), *(emoji_file(m["icon"], True) for m in data["medals"]), emoji_file(LOCKED, True)]


def asset_name(file):
    return "T_LundenEmoji_" + file.removesuffix(".png").replace("-", "_")


def pictures():
    """{file: its UI texture} under ART_FOLDER, imported again only when the file has changed."""
    assets, made, tasks = u.EditorAssetLibrary, {}, {}
    for file in dict.fromkeys(wanted(contract())):
        path, digest = f"{ART_FOLDER}/{asset_name(file)}", hashlib.sha256((ART / file).read_bytes()).hexdigest()
        old = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if old and assets.get_metadata_tag(old, ART_TAG) == digest:
            made[file] = old
            continue
        task = u.AssetImportTask()
        for key, value in {"filename": str(ART / file), "destination_path": ART_FOLDER, "destination_name": asset_name(file), "automated": True,
                           "replace_existing": True, "save": False}.items():
            task.set_editor_property(key, value)
        tasks[file] = task, path, digest
    if tasks:
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task for task, _, _ in tasks.values()])
    for file, (_, path, digest) in tasks.items():
        texture = assets.load_asset(path)
        if not isinstance(texture, u.Texture2D):
            raise RuntimeError(f"{file} did not import as a texture at {path}")
        look.texture_settings(texture)
        assets.set_metadata_tag(texture, ART_TAG, digest)
        if not assets.save_loaded_asset(texture, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + path)
        made[file] = texture
    return made


def emoji_brush(texture, px):
    return picture_brush(texture, *(round(px * em, 2) for em in EMOJI))


def grid(d, parent, gap):
    """A CSS grid's place: cells of one width, side by side as long as they fit; a collapsed one leaves no hole."""
    wrap = d.add(u.WrapBox, "Grid", parent)
    wrap.set_editor_property("inner_slot_padding", u.Vector2D(*gap))


def stats_tree(wbp):
    data, art = contract(), pictures()
    d = menu_dialog.Dialog(wbp)
    layer, white, full = d.layer(), look.WHITE, menu_dialog.FULL
    d.image(layer, look.box_brush(css(*PAPER)), "DialogDim", **full).set_visibility(look.VIS.VISIBLE)
    page = d.column(layer, pad=(SIDE, 16, SIDE - BAR, 20), **full)
    d.text(d.box(page, height=48), TITLE, 20, white, "bold", v=look.CENTER_V)
    line = lambda share: look.box_brush(css("#ffffff", share))  # noqa: E731
    d.image(d.box(page, height=1, pad=(0, 8, BAR, 12)), line(HEAD_LINE))
    scroll = d.add(u.ScrollBox, "RowScroll", page, fill=1)
    look.scroll_look(scroll, thumbs=("#5c6b75", "#7d8d97"))
    scroll.set_editor_property("allow_overscroll", False)
    grid(d, "RowScroll", (GAP, 6))
    for row in data["rows"]:
        cell = d.overlay(d.box("Grid", width=280))
        words = d.column(cell, pad=(0, 3, 0, 4))
        top = d.row(words)
        d.image(top, emoji_brush(art[emoji_file(row["icon"])], 14), pad=(0, 2, 3.3, 2))
        d.text(top, row["label"], 14, white, line=1.5, fill=1)
        d.text(top, "", 14, white, "bold", line=1.5, pad=(10, 0, 0, 0))
        d.text(words, "", 11, css("#ffffff", SMALL), line=1.2, wrap=True, pad=(20, -2, 0, 2))
        d.image(d.box(cell, height=1, h=look.H.H_ALIGN_FILL, v=look.V.V_ALIGN_BOTTOM), line(ROW_LINE))
    d.text("RowScroll", "", 14, white, box="Rows")
    d.tree.find("Rows").set_visibility(look.VIS.COLLAPSED)
    d.cross("CloseButton", layer)


def medals_tree(wbp):
    data, art = contract(), pictures()
    d = menu_dialog.Dialog(wbp)
    body = d.card(KICKER, NAME, top=28)
    middle = look.CENTER_H
    d.text(body, "", 12, css("#24373f", 0.75), line=1.45, box="Count", pad=(0, 2, 0, 20))
    scroll = d.add(u.ScrollBox, "MedalScroll", d.box(body, name="MedalSize", pad=(0, 0, -16, 0)))
    look.scroll_look(scroll)
    scroll.set_editor_property("allow_overscroll", False)
    grid(d, "MedalScroll", (BETWEEN, BETWEEN))

    def centred(parent, words, px, colour, **kw):
        d.text(parent, words, px, colour, line=1.3, wrap=True, **kw).set_editor_property("justification", u.TextJustify.CENTER)

    grey = css("#24373f", 0.8)
    for _ in data["medals"]:
        card = d.column(d.panel(d.box("Grid", width=CARD), paper(SHUT), (9, 11, 9, 11)))
        d.image(d.box(card, height=33), emoji_brush(art[emoji_file(LOCKED, True)], 30), h=middle, v=look.CENTER_V)
        centred(card, "", 13, look.INK, face="bold", pad=(0, 2, 0, 0))
        centred(card, "", 11.5, grey, pad=(0, 2, 0, 0))
        bar = d.overlay(d.box(card, height=6, pad=(0, 6, 0, 0)))
        d.image(bar, look.box_brush(css(TRACK), 3), **menu_dialog.FULL)
        d.image(d.box(bar, width=0, h=look.H.H_ALIGN_LEFT, v=look.V.V_ALIGN_FILL), look.box_brush(css(FILL), 3))
        centred(card, "", 11.5, grey, pad=(0, 2, 0, 0))
    d.text("MedalScroll", "", 14, look.INK, box="Medals")
    d.tree.find("Medals").set_visibility(look.VIS.COLLAPSED)


def paper(kind):
    fill, edge = PAPERS[kind]
    return look.box_brush(css(fill), 10, css(edge), 1)


class Panel:
    """Steps from a panel to what stands in it, by place: Python cannot name the texts and boxes of a tree for the graphs."""

    def __init__(self, g, pin):
        self.g, self.pin = g, pin

    def child(self, index):
        return self.g.pure(UMG + "PanelWidget:GetChildAt", target=self.pin, Index=index)

    def panel(self, *way):
        here = self
        for index in way:
            here = Panel(self.g, self.g.cast(here.child(index), ["CastToPanelWidget"], u.PanelWidget.static_class()))
        return here

    def at(self, index, cls, name):
        return self.g.cast(self.child(index), ["CastTo" + name], cls.static_class())

    def text(self, index, words):
        block = self.at(index, u.TextBlock, "TextBlock")
        self.g.run(UMG + "TextBlock:SetText", block, InText=self.g.pure("KismetTextLibrary:Conv_StringToText", InString=words))
        return block


def above(g, holder):
    """The panel that `holder` (an InvalidationBox, which the graphs can name) stands in."""
    return Panel(g, g.cast(g.pure(UMG + "Widget:GetParent", target=g.get(holder)), ["CastToPanelWidget"], u.PanelWidget.static_class()))


def begin(bp, texts):
    """ShowStats' start: Describe read, its plain texts shown. Returns the graph, the component and the reader of its variables."""
    g, _ = pp.function(bp, "ShowStats")
    pc = g.pure(UMG + "Widget:GetOwningPlayer")
    stats = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)
    view = g.node_of(ME + "Describe", stats)
    for key in texts:
        g.run(UMG + "TextBlock:SetText", menu_dialog.label(g, key), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=pp.out(view, key)))
    return g, lambda name: g.get(name, pp.class_path(COMPONENT), stats)


def close_function(bp):
    g, _ = pp.function(bp, "CloseView")
    g.run(UMG + "Widget:RemoveFromParent")


def stats_functions(bp):
    g, of = begin(bp, ("Rows",))
    rows = above(g, "Rows").panel(0)
    value, i, _ = g.loop(of("ViewValues"))
    cell = rows.at(i, u.SizeBox, "SizeBox")
    menu_dialog.show(g, cell, g.pure(TEXT + "IsEmpty", InString=value), 1, 3)  # (a row the web leaves out)
    g.run(UMG + "SizeBox:SetWidthOverride", target=cell, InWidthOverride=g.get("ColumnWidth"))
    words = Panel(g, cell).panel(0, 0)
    words.panel(0).text(2, value)
    small = words.text(1, g.item(of("ViewSubs"), i))
    menu_dialog.show(g, small, g.pure(TEXT + "IsEmpty", InString=g.item(of("ViewSubs"), i)), 1, 3)
    close_function(bp)

    def columns(g, high):
        """repeat(auto-fit, minmax(260px, 1fr)) over the page's width."""
        maths = "KismetMathLibrary:"
        dpi = g.pure(maths + "FMax", A=g.pure(UMG + "WidgetLayoutLibrary:GetViewportScale"), B=1.0)
        size = g.node_of(maths + "BreakVector2D", InVec=g.pure(UMG + "WidgetLayoutLibrary:GetViewportSize"))
        room = g.op("Subtract_DoubleDouble", A=g.op("Divide_DoubleDouble", A=pp.out(size, "X"), B=dpi), B=2 * SIDE + 4 - GAP)
        count = g.op("Conv_IntToDouble", InInt=g.op("Max", A=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=room, B=LEAST + GAP)), B=1))
        g.set("ColumnWidth", g.op("Subtract_DoubleDouble", A=g.op("Divide_DoubleDouble", A=room, B=count), B=GAP))
    menu_dialog.fit_stage(bp, columns)


def medals_functions(bp):
    names = contract()["medals"]
    g, of = begin(bp, ("Medals", "Count"))
    cards = above(g, "Medals").panel(0)
    medal, i, _ = g.loop(of("ViewMedals"))  # the grid's order
    kind = g.item(of("ViewKinds"), i)
    secret = g.op("EqualEqual_IntInt", A=kind, B=SECRET)
    edge = cards.panel(i).at(0, u.Border, "Border")
    g.run(UMG + "Border:SetBrush", target=edge, InBrush=g.item(g.get("Papers"), kind))
    card = Panel(g, edge).panel(0)
    icon = card.panel(0).at(0, u.Image, "Image")
    shut = g.op("SelectInt", A=len(names), B=0, bPickA=g.op("EqualEqual_IntInt", A=kind, B=SHUT))
    picture = g.op("SelectInt", A=2 * len(names), B=g.op("Add_IntInt", A=medal, B=shut), bPickA=secret)
    g.run(UMG + "Image:SetBrushFromTexture", target=icon, Texture=g.item(g.get("Pictures"), picture), bMatchSize=False)
    g.run(UMG + "Widget:SetRenderOpacity", target=icon, InOpacity=g.op("SelectFloat", A=1.0, B=FADED, bPickA=g.op("EqualEqual_IntInt", A=kind, B=GOT)))
    card.text(1, g.op("SelectString", A="???", B=g.item(of("MedalNames"), medal), bPickA=secret))
    card.text(2, g.item(of("ViewStates"), i))
    done = g.pure(TEXT + "IsEmpty", InString=g.item(of("ViewProgress"), i))  # (the top level, or a secret)
    meter = card.panel(3)
    menu_dialog.show(g, meter.pin, done, 1, 3)
    fill = meter.panel(0).at(1, u.SizeBox, "SizeBox")
    g.run(UMG + "SizeBox:SetWidthOverride", target=fill, InWidthOverride=g.op("Multiply_DoubleDouble", A=g.item(of("ViewShares"), i), B=METER))
    menu_dialog.show(g, card.text(4, g.item(of("ViewProgress"), i)), done, 1, 3)
    close_function(bp)

    def list_height(g, high):  # .card max-height: calc(100dvh - 24px)
        box = g.cast(g.pure(UMG + "Widget:GetParent", target=above(g, "Medals").pin), ["CastToSizeBox"], u.SizeBox.static_class())
        g.run(UMG + "SizeBox:SetMaxDesiredHeight", target=box, InMaxDesiredHeight=g.op("Subtract_DoubleDouble", A=high, B=AROUND))
    menu_dialog.fit_stage(bp, list_height)


def build(path, tree, functions, close, variables, defaults):
    bp = menu_dialog.opened(path, tree, FUNCTIONS, LAYOUT, "build_stats.py")
    pp.variables(bp, variables)
    pp.BP.compile_blueprint(bp)
    functions(bp)
    pp.BP.compile_blueprint(bp)
    me = pp.class_path(path) + ":"
    g = menu_dialog.construct(bp, [(close, "CloseView", {})])
    g.run(me + "FitStage")
    g.run(UMG + "Widget:SetKeyboardFocus", target=g.get(close))
    g.run(me + "ShowStats")
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    for name, value in defaults().items():
        default.set_editor_property(name, value)
    return bp


def stats_variables():
    return {"ColumnWidth": pp.REAL}


def medals_variables():
    return {"Papers": pp.array(pp.BP.get_struct_type(u.SlateBrush.static_struct())), "Pictures": pp.array(pp.BP.get_object_reference_type(u.Texture2D))}


def medals_defaults():
    art = pictures()
    return {"Papers": [paper(kind) for kind in (GOT, SHUT, SECRET)], "Pictures": [art[file] for file in medal_files(contract())]}


def spec():
    digest = hashlib.sha256((LAYOUT + menu_dialog.spec(__file__)).encode())
    digest.update(json.dumps({key: contract()[key] for key in ("rows", "medals")}, sort_keys=True).encode())
    for file in dict.fromkeys(wanted(contract())):
        digest.update((ART / file).read_bytes())
    return digest.hexdigest()


def ensure(argv):
    """Builds the two windows unless they are made from these inputs; --check only asks."""
    want = spec()
    for path, *parts in ((STATS, stats_tree, stats_functions, "CloseButton", stats_variables(), dict),
                         (MEDALS, medals_tree, medals_functions, "BtnCross", medals_variables(), medals_defaults)):
        stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(path), SPEC_TAG) if pp.ASSETS.does_asset_exist(path) else ""
        if stored == want and "--force" not in argv:
            continue
        if "--check" in argv:
            raise RuntimeError(f"Rebuild {path} (stored {stored[:16]}, want {want[:16]})")
        bp = build(path, *parts)
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, want)
        if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + path)


def fresh():
    for path in (STATS, MEDALS):
        menu_dialog.remove(path)
