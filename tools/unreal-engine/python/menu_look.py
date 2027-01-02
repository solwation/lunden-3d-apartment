"""#3122: the look of the Unreal menu, taken from the web's own menu: index.html's styles for #overlay.welcome (start and pause),
.card dialogs (#settings-dialog, #privacy-dialog), .menu-btn, .seg and #instructions. build_ui.py's menu() builds the graphs
on top of the widgets made here. All sizes below are the web's CSS pixels; the stage is scaled so that one of them is one
screen pixel in windows under 1080 px high (build_ui.py FitStage), as in the browser.

Fonts (tools/unreal-engine/ui-art/fonts, SIL OFL 1.1): the web asks for system-ui (Segoe UI on Windows) and Georgia, which
may not be shipped with the game. Selawik and Gelasio are the open faces made with the same letter widths, so the lines
break where the web's do. Comic Neue (HAND) stands in for Segoe Print. Pictures: ui-art/ (menu-art.cjs draws them from the web's files; icons: Noto Emoji).
"""
import hashlib
import json
from pathlib import Path

import unreal as u

ART = Path(__file__).resolve().parents[1] / "ui-art"
FOLDER = "/Game/Lunden/UI/Menu"
ART_TAG = "Lunden.ArtHash"
FACES = {"regular": "Selawik-Regular", "semibold": "Selawik-Semibold", "bold": "Selawik-Bold", "title": "Gelasio-Regular"}
# Vardagsuppdrag's paper (#task-note .paper) asks for Segoe Print, which may not be shipped either; Comic Neue is next to it in the web's list
HAND = {"hand": "ComicNeue-Regular", "handbold": "ComicNeue-Bold"}
LINE = {"regular": 1.2, "semibold": 1.2, "bold": 1.2, "title": 1.27, "hand": 1.15, "handbold": 1.15}  # the faces' own line heights in em (hhea)
ICONS = ("look", "boards", "medals", "stats", "tasks", "bestiary", "reset", "report", "privacy", "keys")
PICTURES = {**{n: n + ".png" for n in ("veil", "dialog-shadow", "board-shadow", "qr", "arrow", "open", "closed", "cross", "portrait")},
            "backdrop": "backdrop.jpg", **{"icon-" + n: f"icons/{n}.png" for n in ICONS}}

PAGE_WIDTH, BOARD_WIDTH, COPY_WIDTH, LIST_WIDTH, DIALOG_WIDTH = 1080, 340, 540, 430, 520
TITLE_PX, TITLE_MIN, TITLE_VW = 76, 44, 0.056  # font-size: clamp(44px, 5.6vw, 76px)
BOARD_ROWS = 10  # the launcher sends at most 10 rows (BoardsBridge.cs Lines), as the web shows LEADERBOARD.show = 10
BOARD_HEIGHT, BOARD_INSET = 310, 12  # .welcome-board .lb: max-height 310px before it scrolls, padding-right 12px (#3186)
QUALITY_SHARE = (69.3, 79.7, 64, 78, 66, 69.3)  # the .seg buttons' measured widths (tests/menu-web.cjs, 520 px dialog)
V, H, VIS = u.VerticalAlignment, u.HorizontalAlignment, u.SlateVisibility
CENTER_V, CENTER_H = V.V_ALIGN_CENTER, H.H_ALIGN_CENTER


def files():
    """Every input of the look, for the build stamp."""
    return [Path(__file__), ART / "art.json", *(ART / p for p in PICTURES.values()), *(ART / "fonts" / (f + ".ttf") for f in FACES.values())]


def check_sources(repo):
    """The pictures drawn from the web (menu-art.cjs) must come from today's picture and styles."""
    art = json.loads((ART / "art.json").read_text(encoding="utf-8"))
    html = (repo / "index.html").read_text(encoding="utf-8")
    lines = {line.strip() for line in html.splitlines()}
    changed = [name for name, rule in art["rules"].items() if rule not in lines]
    for name, digest in art["sources"].items():
        data = (repo / name).read_bytes()
        if hashlib.sha256(data.replace(b"\r\n", b"\n") if name.endswith(".svg") else data).hexdigest() != digest:
            changed.append(name)
    if changed:
        raise RuntimeError(f"The web's menu has changed ({', '.join(changed)}): run node tools/unreal-engine/ui-art/menu-art.cjs")


def css(hex_colour, alpha=1.0):
    """A CSS colour as Unreal's linear one; Slate turns it back, so the screen shows the web's value."""
    def linear(i):
        c = int(hex_colour[i:i + 2], 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return u.LinearColor(linear(1), linear(3), linear(5), alpha)


def vector(x, y):
    out = u.DeprecateSlateVector2D()
    out.import_text(f"(X={x},Y={y})")
    return out


def slate(colour):
    out = u.SlateColor()
    out.set_editor_property("specified_color", colour)
    return out


def box_brush(fill, radius=0, border=None, width=0):
    """A CSS box: background, border-radius (one number or four: top left, top right, bottom right, bottom left), border."""
    brush = u.SlateBrush()
    brush.set_editor_property("draw_as", u.SlateBrushDrawType.ROUNDED_BOX)
    brush.set_editor_property("tint_color", slate(fill))
    outline = brush.get_editor_property("outline_settings")
    corners = radius if isinstance(radius, tuple) else (radius,) * 4
    outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.FIXED_RADIUS)
    outline.set_editor_property("corner_radii", u.Vector4(*corners))
    outline.set_editor_property("color", slate(border or u.LinearColor(0, 0, 0, 0)))
    outline.set_editor_property("width", width)
    outline.set_editor_property("use_brush_transparency", False)
    brush.set_editor_property("outline_settings", outline)
    return brush


def picture_brush(texture, width, height, tint=None, margin=None):
    brush = u.SlateBrush()
    brush.set_editor_property("resource_object", texture)
    brush.set_editor_property("image_size", vector(width, height))
    brush.set_editor_property("draw_as", u.SlateBrushDrawType.BOX if margin else u.SlateBrushDrawType.IMAGE)
    if margin:
        brush.set_editor_property("margin", u.Margin(margin, margin, margin, margin))
    if tint:
        brush.set_editor_property("tint_color", slate(tint))
    return brush


def button_style(normal, hovered=None, pressed=None, text=None, hover_text=None):
    style = u.ButtonStyle()
    for name, brush in (("normal", normal), ("hovered", hovered or normal), ("pressed", pressed or hovered or normal), ("disabled", normal)):
        style.set_editor_property(name, brush)
    for name in ("normal_padding", "pressed_padding"):
        style.set_editor_property(name, u.Margin(0, 0, 0, 0))
    for name in ("normal_foreground", "hovered_foreground", "pressed_foreground", "disabled_foreground"):
        style.set_editor_property(name, slate(hover_text if hover_text and name[0] in "hp" else text or css("#24373f")))
    return style


CLEAR = u.LinearColor(0, 0, 0, 0)
INK, ACCENT, GREY, NOTE = css("#24373f"), css("#126d91"), css("#6a7c84"), css("#556c75")
WHITE = css("#ffffff")


def segment_styles():
    """.seg button: chosen and not chosen."""
    on = box_brush(ACCENT, 8, ACCENT, 1)
    return (button_style(on, text=WHITE),
            button_style(box_brush(css("#f0f4f7"), 8, css("#c8d6df"), 1), box_brush(css("#e2ecf2"), 8, css("#b0c6d3"), 1),
                         box_brush(css("#d4e3eb"), 8, css("#b0c6d3"), 1), text=INK))


def scroll_look(box, margin=0, thumbs=("#b4bfc4", "#8b979c"), track=None):
    """The browser's thin bar (`thumbs`: at rest, hovered or dragged; `track`: its groove's colour, else clear), and no shadows
    where the content is cut."""
    shade = box.get_editor_property("widget_style")  # no shadows where the content is cut
    for key in ("top_shadow_brush", "bottom_shadow_brush", "left_shadow_brush", "right_shadow_brush"):
        none = u.SlateBrush()
        none.set_editor_property("draw_as", u.SlateBrushDrawType.NO_DRAW_TYPE)
        shade.set_editor_property(key, none)
    box.set_editor_property("widget_style", shade)
    box.set_editor_property("scrollbar_padding", u.Margin(max(margin - 8, 0), 0, 2 if margin else 0, 0))
    bar = box.get_editor_property("widget_bar_style")
    for key in ("normal_thumb_image", "hovered_thumb_image", "dragged_thumb_image"):
        thumb = box_brush(css(thumbs[key[0] != "n"]), 3)
        thumb.set_editor_property("image_size", vector(6, 6))  # (else the default 32 px make the bar that wide)
        bar.set_editor_property(key, thumb)
    for key in ("vertical_background_image", "vertical_top_slot_image", "vertical_bottom_slot_image"):
        groove = box_brush(css(track) if track else CLEAR)
        groove.set_editor_property("image_size", vector(6, 6))
        bar.set_editor_property(key, groove)
    bar.set_editor_property("thickness", 6.0)
    box.set_editor_property("widget_bar_style", bar)
    box.set_editor_property("scrollbar_thickness", u.Vector2D(6, 6))


def typing_look(box, font, words_px_padding=(14, 10, 14, 10)):
    """An <input> of the web's dialogs: white, a thin grey edge, 6 px corners; the accent colour while it is typed in."""
    style = box.get_editor_property("widget_style")
    for key, edge in (("normal", "#c8ced3"), ("hovered", "#b0c6d3"), ("focused", "#126d91"), ("read_only", "#c8ced3")):
        style.set_editor_property("background_image_" + key, box_brush(WHITE, 8, css(edge), 1.5))
    style.set_editor_property("padding", u.Margin(*words_px_padding))
    words = style.get_editor_property("text_style")
    words.set_editor_property("font", font)
    words.set_editor_property("color_and_opacity", slate(INK))
    style.set_editor_property("text_style", words)
    for key in ("foreground_color", "focused_foreground_color", "read_only_foreground_color"):
        style.set_editor_property(key, slate(INK))
    style.set_editor_property("background_color", slate(WHITE))
    box.set_editor_property("widget_style", style)


# Assets -----------------------------------------------------------------------------------------------------------------

def imported(source, name, kind, factory=None, prepare=None):
    """The asset made from `source`, imported again only when the file has changed."""
    assets, path = u.EditorAssetLibrary, f"{FOLDER}/{name}"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    old = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if old and assets.get_metadata_tag(old, ART_TAG) == digest:
        return old
    task = u.AssetImportTask()
    for key, value in {"filename": str(source), "destination_path": FOLDER, "destination_name": name, "automated": True,
                       "replace_existing": True, "save": False}.items():
        task.set_editor_property(key, value)
    if factory:
        task.set_editor_property("factory", factory)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = assets.load_asset(path)
    if not isinstance(asset, kind):
        raise RuntimeError(f"{source.name} did not import as {kind.__name__} at {path}: {asset}")
    if prepare:
        prepare(asset)
    assets.set_metadata_tag(asset, ART_TAG, digest)
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return asset


def texture_settings(texture):
    texture.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)  # uncompressed: no blocks in the veil
    # the icons, the arrow and the QR code are drawn smaller than they are: mips keep them clean
    texture.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS if texture.blueprint_get_size_x() != 72
                                else u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    texture.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    texture.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)


def font_asset(face, file):
    """The Font asset build_menu_fonts.py has made from the TTF (importing a font needs Slate, which this commandlet lacks)."""
    path, digest = font_path(face), hashlib.sha256((ART / "fonts" / (file + ".ttf")).read_bytes()).hexdigest()
    font = u.EditorAssetLibrary.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
    if not font or u.EditorAssetLibrary.get_metadata_tag(font, ART_TAG) != digest:
        raise RuntimeError(f"{path} is missing or made from another {file}.ttf: run build_menu_fonts.py")
    return font


def font_path(face):
    return f"{FOLDER}/F_LundenMenu{face.capitalize()}"


def assets(faces=FACES):
    return ({face: font_asset(face, file) for face, file in faces.items()},
            {name: imported(ART / file, "T_LundenMenu" + "".join(p.capitalize() for p in name.split("-")), u.Texture2D, prepare=texture_settings)
             for name, file in PICTURES.items()})


# Widgets ----------------------------------------------------------------------------------------------------------------

class Look:
    """Adds the web menu's parts to build_ui.py's Tree. Names that the graphs or the tests use are kept as before: BtnPlay,
    BtnSettings, Ext<row>, Pages (0 the start / pause page, 1 settings, 2 privacy, 3 controls), NameBox, the sliders."""

    def __init__(self, tree, fonts, pictures):
        self.tree, self.fonts, self.pictures = tree, fonts, pictures
        self.count = 0

    # layout
    def add(self, cls, name, parent, pad=None, fill=None, h=None, v=None):
        if name is None:
            self.count += 1
            name = f"{cls.__name__}{self.count}"
        widget = self.tree.add(cls, name, parent)
        slot = widget.get_editor_property("slot")
        if pad is not None:
            slot.set_padding(u.Margin(*pad))
        if fill is not None:
            slot.set_size(u.SlateChildSize(fill, u.SlateSizeRule.FILL))
        if h is not None:
            slot.set_horizontal_alignment(h)
        if v is not None:
            slot.set_vertical_alignment(v)
        return widget

    def box(self, parent, width=None, height=None, name=None, min_width=None, **slot):
        size = self.add(u.SizeBox, name, parent, **slot)
        if width is not None:
            size.set_width_override(width)
        if height is not None:
            size.set_height_override(height)
        if min_width is not None:
            size.set_min_desired_width(min_width)
        return size.get_name()

    def holder(self, name, parent, **slot):
        """A widget the graphs can reach (Tree): the InvalidationBox `name`."""
        box = self.add(u.InvalidationBox, name, parent, **slot)
        box.set_editor_property("can_cache", False)
        return name

    def column(self, parent, name=None, **slot):
        return self.add(u.VerticalBox, name, parent, **slot).get_name()

    def row(self, parent, name=None, **slot):
        return self.add(u.HorizontalBox, name, parent, **slot).get_name()

    def overlay(self, parent, name=None, **slot):
        return self.add(u.Overlay, name, parent, **slot).get_name()

    def image(self, parent, brush, name=None, **slot):
        picture = self.add(u.Image, name, parent, **slot)
        picture.set_editor_property("brush", brush)
        picture.set_visibility(VIS.HIT_TEST_INVISIBLE)
        return picture

    def panel(self, parent, brush, padding, name=None, **slot):
        border = self.add(u.Border, name, parent, **slot)
        border.set_editor_property("background", brush)
        border.set_editor_property("padding", u.Margin(*padding))
        return border.get_name()

    def text(self, parent, words, px, colour=INK, face="regular", line=None, spacing=0.0, wrap=0, box=None, name=None, inherit=False, **slot):
        """Text as CSS has it: px, letter-spacing in px, line-height as a factor; `box` names an InvalidationBox for the graphs."""
        if box:
            parent, name = self.holder(box, parent, **slot), box + "Text"
            slot = {}
        block = self.add(u.TextBlock, name, parent, **slot)
        block.set_text(u.Text(words))
        block.set_editor_property("font", self.font(face, px, spacing))
        if inherit:  # the button style's own text colour
            tint = u.SlateColor()
            tint.set_editor_property("color_use_rule", u.SlateColorStylingMode.USE_COLOR_FOREGROUND)
            block.set_editor_property("color_and_opacity", tint)
        else:
            block.set_editor_property("color_and_opacity", slate(colour))
        if line:
            block.set_editor_property("line_height_percentage", line / LINE[face])
        if wrap is True:
            block.set_editor_property("auto_wrap_text", True)
        elif wrap:
            block.set_editor_property("wrap_text_at", wrap)
        return block

    def font(self, face, px, spacing=0.0):
        info = u.SlateFontInfo()
        info.set_editor_property("font_object", self.fonts[face])
        info.set_editor_property("typeface_font_name", "Default")
        info.set_editor_property("size", px * 0.75)  # Slate's sizes are points at 96 dpi
        if face == "semibold":
            spacing -= 0.3  # Selawik's semibold is 3 % wider than Segoe UI's, its other weights are not
        info.set_editor_property("letter_spacing", round(1000 * spacing / (px * 0.75)))  # thousandths of the size in points
        return info

    # controls
    def button(self, name, parent, style, padding=(0, 0, 0, 0), h=H.H_ALIGN_FILL, v=V.V_ALIGN_FILL, slot=None):
        button = self.add(u.Button, name, parent, **(slot or {}))
        button.set_editor_property("widget_style", style)
        button.set_cursor(u.MouseCursor.HAND)
        self.inner = (padding, h, v)
        return name

    def fit(self, child):
        """Places a button's content (its slot exists only once the content does)."""
        padding, h, v = self.inner
        slot = self.tree.find(child).get_editor_property("slot")
        slot.set_padding(u.Margin(*padding))
        slot.set_horizontal_alignment(h)
        slot.set_vertical_alignment(v)
        return child

    def go(self, name, parent, words, alt=False, slot=None):
        """#overlay .welcome-copy .go and .go.alt"""
        fill, text = ("#f6f5e9", css("#36553f")) if alt else ("#36553f", WHITE)
        border = (css("#8d9c80"), 1) if alt else (None, 0)
        size = self.box(parent, height=48, **(slot or {}))
        self.button(name, size, button_style(box_brush(css(fill), 7, *border), text=text), (18, 0, 18, 0), CENTER_H, CENTER_V)
        self.text(name, words, 14, face="semibold", box=name + "Label", inherit=True)
        self.fit(name + "Label")

    def combo_look(self, combo, px, closed):
        """A select: `closed` is its button's style, and its list has the menu's colours."""
        combo.set_editor_property("max_list_height", 260.0)
        combo.set_editor_property("font", self.font("semibold", px))
        combo.set_editor_property("content_padding", u.Margin(12, 6, 12, 6))
        combo.set_editor_property("foreground_color", slate(INK))
        style = combo.get_editor_property("widget_style")
        button = style.get_editor_property("combo_button_style")
        button.set_editor_property("button_style", closed)
        button.set_editor_property("menu_border_brush", box_brush(WHITE, 7, css("#b0c6d3"), 1))
        button.set_editor_property("menu_border_padding", u.Margin(6, 6, 6, 6))
        style.set_editor_property("combo_button_style", button)
        style.set_editor_property("menu_row_padding", u.Margin(9, 6, 9, 6))
        combo.set_editor_property("widget_style", style)
        row = combo.get_editor_property("item_style")
        row.set_editor_property("text_color", slate(INK))
        row.set_editor_property("selected_text_color", slate(INK))
        for state in ("even_row_background", "odd_row_background"):
            row.set_editor_property(state + "_brush", box_brush(WHITE))
            row.set_editor_property(state + "_hovered_brush", box_brush(css("#e2ecf2"), 4))
        for state in ("active", "active_hovered", "inactive", "inactive_hovered"):
            row.set_editor_property(state + "_brush", box_brush(css("#c6e7f5"), 4, ACCENT, 1))
        combo.set_editor_property("item_style", row)

    def menu_button(self, name, parent, label, desc, icon=None, danger=False, pad=(0, 0, 0, 6)):
        """.menu-btn: a label, a line of description and a sign at the right"""
        red = danger and (box_brush(css("#faeded"), 8, css("#e8b0b0"), 1),)
        style = button_style(box_brush(css("#f0f4f7"), 8, css("#c8d6df"), 1), red[0] if red else box_brush(css("#e2ecf2"), 8, css("#b0c6d3"), 1),
                             box_brush(css("#d4e3eb"), 8, css("#b0c6d3"), 1))
        self.button(name, parent, style, (15, 11, 15, 11), slot={"pad": pad})
        line = self.fit(self.row(name))
        words = self.column(line, fill=1, v=CENTER_V)
        self.text(self.box(words, height=19), label, 14, css("#b82828") if danger else INK, "semibold", box=name + "Label")
        self.text(self.box(words, height=15.6, pad=(0, 2, 0, 0)), desc, 12, NOTE, box=name + "Desc")
        if icon:
            picture = self.image(line, self.picture(icon, 16 if icon.startswith("icon-") else 14, tint=None if icon.startswith("icon-") else INK),
                                 pad=(10, 0, 0, 0), v=CENTER_V)
            picture.set_render_opacity(0.8)

    def picture(self, name, width, height=None, tint=None, margin=None):
        return picture_brush(self.pictures[name], width, height or width, tint, margin)

    def section(self, parent, words, pad=(0, 12, 0, 8)):
        self.text(parent, words.upper(), 11, GREY, "bold", spacing=0.66, pad=pad)

    def segments(self, parent, rows):
        """.seg: one choice of several; `rows` are (name, words, share of the width). The graphs give the chosen one its style."""
        line = self.row(parent, pad=(0, 0, 0, 6))
        for i, (name, words, share) in enumerate(rows):
            size = self.box(line, height=40, fill=share, pad=(6 if i else 0, 0, 0, 0))
            self.button(name, size, segment_styles()[1], (4, 0, 4, 0), CENTER_H, CENTER_V)
            self.text(name, words, 14, face="semibold", box=name + "Label", inherit=True)
            self.fit(name + "Label")

    def slider(self, name, label, words, parent, low, high, step):
        """A slider in a .menu-btn's box (the web has no sliders in its menu): the accent colour for the handle."""
        inner = self.column(self.panel(parent, box_brush(css("#f0f4f7"), 8, css("#c8d6df"), 1), (15, 11, 15, 9), pad=(0, 0, 0, 6)))
        self.text(inner, words, 14, INK, "semibold", box=label)
        widget = self.add(u.Slider, name, inner, pad=(0, 6, 0, 0))
        for key, value in {"min_value": low, "max_value": high, "step_size": step, "value": high}.items():
            widget.set_editor_property(key, value)
        style = widget.get_editor_property("widget_style")
        bar, thumb = box_brush(css("#c8d6df"), 3), box_brush(ACCENT, 8)
        thumb.set_editor_property("image_size", vector(16, 16))
        hover = box_brush(css("#0e5571"), 8)
        hover.set_editor_property("image_size", vector(16, 16))
        for key, brush in (("normal_bar_image", bar), ("hovered_bar_image", bar), ("disabled_bar_image", bar),
                           ("normal_thumb_image", thumb), ("hovered_thumb_image", hover), ("disabled_thumb_image", thumb)):
            style.set_editor_property(key, brush)
        style.set_editor_property("bar_thickness", 6.0)
        widget.set_editor_property("widget_style", style)
        widget.set_cursor(u.MouseCursor.HAND)

    def scroll(self, name, parent, margin=0):
        """A scroll box with the browser's thin bar, `margin` px out in the padding beside it; the graphs reach `name`Holder."""
        self.holder(name + "Holder", parent, fill=1, pad=(0, 0, -margin, 0))
        box = self.add(u.ScrollBox, name, name + "Holder")
        scroll_look(box, margin)
        box.set_editor_property("scroll_when_focus_changes", u.ScrollWhenFocusChanges.ANIMATED_SCROLL)
        box.set_editor_property("navigation_scroll_padding", 12.0)
        box.set_editor_property("allow_overscroll", False)
        return name

    # pages
    def dialog(self, name, kicker, title, close):
        """A page of the dialog layer: .card.dialog-card over the dimmed page (rgba(20,35,45,.7)). Returns its column."""
        return self.dialog_card(self.overlay("Pages", name), name, kicker, title, close)

    def dialog_card(self, layer, name, kicker, title, close, width=DIALOG_WIDTH, paper=WHITE, veil=css("#14232d", 0.7), title_px=26,
                    kicker_height=17, title_height=35, gap=14, top=64):
        """The card in the middle of `layer`, `gap` px from its title to the content, whose column it returns."""
        body = self.column(self.sheet(layer, name, close, width, box_brush(paper, 10), (32, top, 32, 28), veil))
        if kicker:
            self.text(self.box(body, height=kicker_height), kicker, 13, ACCENT, "bold", spacing=0.65)
        self.text(self.box(body, height=title_height, pad=(0, 0, 0, gap)), title, title_px, INK, "bold", box=name.removesuffix("Page") + "Title", v=CENTER_V)
        return body

    def sheet(self, layer, name, close, width, paper, padding, veil, tilt=0):
        """`paper` (a brush) in the middle of `layer`, over its veil and with its shadow, `tilt` degrees askew, and the × `close` in
        its corner. Returns the panel for the content."""
        self.image(layer, box_brush(veil), name + "Dim", h=H.H_ALIGN_FILL, v=V.V_ALIGN_FILL).set_visibility(VIS.VISIBLE)
        size = self.box(layer, width=width, h=CENTER_H, v=CENTER_V, pad=(16, 16, 16, 16))
        # keys and pad stay in the dialog, as in the web's <dialog>, not on the page under it
        self.tree.find(size).set_all_navigation_rules(u.UINavigationRule.STOP, "")
        card = self.overlay(size)
        if tilt:
            self.tree.find(card).set_render_transform_angle(tilt)
        self.image(card, self.picture("dialog-shadow", 192, margin=74 / 192), pad=(-64, -64, -64, -64), h=H.H_ALIGN_FILL, v=V.V_ALIGN_FILL)
        panel = self.panel(card, paper, padding, h=H.H_ALIGN_FILL, v=V.V_ALIGN_FILL)
        self.cross(close, card)
        return panel

    def cross(self, name, parent):
        """src/dialogclose.css: the × in the corner of `parent` (an overlay)."""
        corner = self.box(parent, 48, 48, h=H.H_ALIGN_RIGHT, v=V.V_ALIGN_TOP, pad=(0, 8, 8, 0))
        edge = (css("#ffffff", 0.5), 1)
        self.button(name, corner, button_style(box_brush(css("#26333a"), 8, *edge), box_brush(css("#42525b"), 8, *edge)), (0, 0, 0, 0), CENTER_H, CENTER_V)
        self.fit(self.image(name, self.picture("cross", 18, tint=WHITE)).get_name())

    def stage(self, root):
        """The picture of the entrance, the veil that fades it to the left, and the layers over them."""
        stage = self.add(u.ScaleBox, "Stage", root)
        stage.set_editor_property("stretch", u.Stretch.USER_SPECIFIED)
        self.tree.stretch(stage)
        panel = self.overlay("Stage", "StagePanel", h=H.H_ALIGN_FILL, v=V.V_ALIGN_FILL)
        full = {"h": H.H_ALIGN_FILL, "v": V.V_ALIGN_FILL}
        self.image(panel, box_brush(css("#eeeee3")), **full).set_visibility(VIS.VISIBLE)
        picture = self.add(u.ScaleBox, "BackdropSize", panel, **full)  # right bottom / auto 100%
        picture.set_editor_property("stretch", u.Stretch.SCALE_TO_FIT_Y)
        self.image("BackdropSize", self.picture("backdrop", 1600, 900), "Backdrop", h=H.H_ALIGN_RIGHT, v=V.V_ALIGN_FILL)
        self.image(panel, self.picture("veil", 1024, 8), "Veil", **full)
        self.overlay(self.holder("Front", panel, **full), "FrontPanel")
        self.holder("MainHolder", "FrontPanel", **full)

    def dialogs(self):
        """The layer over the page (WidgetSwitcher index 0 = none of them), and the one the focus ring moves in over all."""
        full = {"h": H.H_ALIGN_FILL, "v": V.V_ALIGN_FILL}
        self.add(u.WidgetSwitcher, "Pages", "FrontPanel", **full).set_visibility(VIS.SELF_HIT_TEST_INVISIBLE)
        self.add(u.Spacer, "NoDialog", "Pages").set_visibility(VIS.HIT_TEST_INVISIBLE)
        self.add(u.CanvasPanel, "RingPanel", "StagePanel", **full).set_visibility(VIS.HIT_TEST_INVISIBLE)

    def main_page(self, intro, rows):
        """.welcome-layout: the copy to the left, the board to the right, the foot under both."""
        self.scroll("MainScroll", self.column("MainHolder"))
        page = self.overlay(self.box("MainScroll", name="PageSize"))
        self.holder("PageHolder", self.box(page, width=PAGE_WIDTH, name="PageWidth", h=CENTER_H, v=CENTER_V, pad=(0, 29, 0, 24)))
        main = self.column("PageHolder", "MainPage")
        columns = self.row(main)
        copy = self.column(self.box(columns, min_width=COPY_WIDTH, fill=1, h=H.H_ALIGN_LEFT, v=CENTER_V))
        self.copy(copy, intro, rows)
        self.board(self.box(columns, width=BOARD_WIDTH, pad=(36, 0, 0, 0), v=CENTER_V))
        foot = self.row(main, pad=(0, 34, 0, 0))
        for name, words, gap in (("BtnMusic", "Om musiken", 21), ("BtnWeather", "Väderdata: Open-Meteo.com (CC BY 4.0)", 0)):
            self.button(name, foot, button_style(box_brush(CLEAR), text=css("#7f8974"), hover_text=css("#4d5745")), slot={"pad": (0, 0, gap, 0)})
            link = self.fit(self.column(name))
            self.text(link, words, 11, inherit=True)
            self.image(link, box_brush(css("#7f8974")), name + "Line")
            self.thin(name + "Line")
        # #corner-qr: the web version on a phone
        qr = self.column(self.panel("FrontPanel", box_brush(css("#f6f5e9"), 10, css("#c8d0be"), 1), (11, 11, 11, 11), "CornerQr",
                                    h=H.H_ALIGN_RIGHT, v=V.V_ALIGN_BOTTOM, pad=(0, 0, 20, 20)))
        self.image(qr, self.picture("qr", 100))
        self.text(qr, "Skanna för mobil", 11, css("#526348"), h=CENTER_H, pad=(0, 6, 0, 0))

    def thin(self, name):
        """A one pixel line (an Image takes its height from its brush)."""
        picture = self.tree.find(name)
        brush = picture.get_editor_property("brush")
        brush.set_editor_property("image_size", vector(1, 1))
        picture.set_editor_property("brush", brush)

    def copy(self, parent, intro, rows):
        self.text(self.box(parent, height=14), intro["start"]["kicker"], 10, css("#667659"), "bold", spacing=2, box="Kicker")
        scale = self.add(u.ScaleBox, "TitleScale", parent, pad=(0, 17, 0, 30), h=H.H_ALIGN_LEFT)
        scale.set_editor_property("stretch", u.Stretch.USER_SPECIFIED)
        # (Slate does not kern: -2 and -0.6 px on the web, less here for the same width)
        self.text("TitleScale", intro["start"]["title"], TITLE_PX, css("#2e493b"), "title", line=1.04, spacing=-2.7, wrap=COPY_WIDTH + 30, box="Title")
        self.text(parent, intro["start"]["desc"], 16, css("#556450"), line=1.7, wrap=LIST_WIDTH, box="Desc")
        line = self.row(self.box(parent, height=16, pad=(0, 15.5, 0, 25.5)))
        for i, words in enumerate(intro["highlights"]):
            self.text(line, "·", 12, css("#a77746"), "bold", pad=(14 if i else 0, 0, 7, 0))
            self.text(line, words, 12, css("#68735c"), box=f"Highlight{i}")
        # #player-badge: the name is typed here (the web asks for it in "Byt spelare")
        badge = self.row(self.panel(self.box(parent, height=74), box_brush(css("#f6f5e9", 0.753), 8, css("#c4cdbb"), 1), (13, 9, 13, 9)))
        self.image(badge, self.picture("portrait", 36, 56), "PlayerFigure", v=CENTER_V)  # (menu_portraits.py puts the player's own figure there)
        info = self.column(badge, fill=1, pad=(10, 0, 10, 0), v=CENTER_V)
        self.text(self.box(info, height=15), "SPELARE", 11, GREY, "bold", spacing=0.55)
        self.name_box(info)
        player = next((r for r in rows if r.get("place") == "player"), None)
        if player:
            name, edge = "Ext" + player["name"], (ACCENT, 1.5)
            self.button(name, self.box(badge, height=38, v=CENTER_V), button_style(box_brush(WHITE, 6, *edge), box_brush(css("#f0f7fa"), 6, *edge), text=ACCENT),
                        (12, 0, 12, 0), CENTER_H, CENTER_V)
            self.text(name, player["label"], 13, face="semibold", box=name + "Label", inherit=True)
            self.fit(name + "Label")
        start = self.row(self.box(parent, width=LIST_WIDTH, pad=(0, 20, 0, 6), h=H.H_ALIGN_LEFT))
        self.go("BtnPlay", start, "Spela", slot={"fill": 1})
        for row in rows:
            if row.get("place") == "start":
                self.go("Ext" + row["name"], start, row["label"], alt=True, slot={"fill": 1, "pad": (10, 0, 0, 0)})
        # .welcome-settings: an underlined link
        self.button("BtnSettings", self.box(parent, height=44, h=H.H_ALIGN_LEFT), button_style(box_brush(CLEAR), text=css("#374e3c"), hover_text=css("#192f21")),
                    (0, 10, 0, 0))
        link = self.fit(self.column("BtnSettings"))
        line = self.row(link, fill=1)
        self.text(line, intro["controlsButton"], 13, face="semibold", inherit=True, v=CENTER_V, pad=(0, 0, 0, 2))
        self.image(line, self.picture("arrow", 10, tint=css("#374e3c")), pad=(18, 0, 0, 1), v=CENTER_V)
        self.image(link, box_brush(css("#829178")), "SettingsLine")
        self.thin("SettingsLine")
        # .welcome-more: "Fler val", open in the pause menu and closed on the start screen
        self.button("BtnMore", self.box(parent, height=44, pad=(0, 14, 0, 0), h=H.H_ALIGN_LEFT), button_style(box_brush(CLEAR), text=css("#293e34")), (0, 12, 12, 0), v=V.V_ALIGN_TOP)
        more = self.fit(self.row("BtnMore"))
        for name, sign in (("MoreRight", "closed"), ("MoreDown", "open")):
            self.image(more, self.picture(sign, 8, tint=css("#293e34")), name, v=CENTER_V)
        self.text(more, "Fler val", 13, inherit=True, pad=(6, 0, 0, 0), v=CENTER_V)
        options = self.column(self.box(self.holder("MoreList", parent, h=H.H_ALIGN_LEFT), width=LIST_WIDTH))
        self.section(options, "Navigering")
        for row in rows:
            if row.get("place", "more") == "more":
                self.menu_button("Ext" + row["name"], options, row["label"], row["desc"], "icon-" + row["icon"])
        self.section(options, "App & fönster")
        self.menu_button("BtnQuit", options, "Avsluta", "Stäng spelet", "cross", danger=True, pad=(0, 0, 0, 0))

    def name_box(self, parent):
        line = self.overlay(parent, pad=(0, 2, 0, 0))
        # (the box's own hint is always pale; the web shows Anonym like any name)
        self.text(line, "Anonym", 15, INK, "bold", box="NameHint", pad=(0, 1, 4, 1)).get_parent().set_visibility(VIS.HIT_TEST_INVISIBLE)
        name = self.add(u.EditableTextBox, "NameBox", line, h=H.H_ALIGN_FILL)
        style = name.get_editor_property("widget_style")
        for key, brush in (("background_image_normal", box_brush(CLEAR, 4)), ("background_image_read_only", box_brush(CLEAR, 4)),
                           ("background_image_hovered", box_brush(css("#ffffff", 0.6), 4)), ("background_image_focused", box_brush(css("#ffffff", 0.85), 4))):
            style.set_editor_property(key, brush)
        style.set_editor_property("padding", u.Margin(0, 1, 4, 1))
        words = style.get_editor_property("text_style")
        words.set_editor_property("font", self.font("bold", 15))
        words.set_editor_property("color_and_opacity", slate(INK))
        style.set_editor_property("text_style", words)
        for key in ("foreground_color", "focused_foreground_color", "read_only_foreground_color"):
            style.set_editor_property(key, slate(INK))
        style.set_editor_property("background_color", slate(WHITE))
        name.set_editor_property("widget_style", style)

    def board(self, parent):
        """.welcome-board: the top list"""
        card = self.overlay(parent)
        self.image(card, self.picture("board-shadow", 256, margin=112 / 256), pad=(-96, -96, -96, -96), h=H.H_ALIGN_FILL, v=V.V_ALIGN_FILL)
        body = self.column(self.panel(card, box_brush(css("#faf9f0", 0.929), (16, 3, 16, 3), css("#ffffff", 0.69), 1), (25, 25, 25, 25),
                                      h=H.H_ALIGN_FILL, v=V.V_ALIGN_FILL))
        self.text(self.box(body, height=27, pad=(0, 0, 0, 12)), "UPPTÄCK. LEK. SAMLA POÄNG.", 9, css("#788068"), "bold", spacing=1.5, v=CENTER_V)
        self.text(self.box(body, height=32), "Lundens topplista", 28, css("#2e493b"), "title", spacing=-1.1, v=CENTER_V)
        soft = css("#6c7662")
        self.text(self.box(body, height=19, pad=(0, 8, 0, 16)), "Några av kvarterets flitigaste upptäckare.", 12, soft, v=CENTER_V)
        self.text(body, "Hämtar topplistan …", 12, soft, line=1.6, wrap=290, box="BoardStatus", pad=(0, 0, 0, 0))
        # .lb: a list that scrolls past 310 px, with the browser's thin bar 12 px right of the values (#3186)
        size = self.add(u.SizeBox, "BoardSize", body)
        size.set_max_desired_height(BOARD_HEIGHT)
        box = self.add(u.ScrollBox, "BoardScroll", self.holder("BoardScrollHolder", size.get_name()))
        scroll_look(box, thumbs=("#8b8b8b", "#636363"), track="#fcfcfc")  # (Chrome's own colours for scrollbar-width: thin; its arrows are left out)
        box.set_editor_property("allow_overscroll", False)
        rows = self.column(self.holder("BoardRows", "BoardScroll", pad=(0, 0, BOARD_INSET, 0)))
        for i in range(BOARD_ROWS):
            row = self.column(self.holder(f"BoardRow{i}", rows, pad=(0, 0 if i else 8, 0, 0)))
            line = self.row(self.box(row, height=44))  # (li: 24px and 10px above and below; the line under it is the 45th, #3186)
            self.image(line, self.picture("portrait", 22), f"BoardFace{i}", pad=(0, 0, 8, 0), v=CENTER_V)  # .lb-face, .lb-who's gap (menu_portraits.py)
            self.text(line, "", 13, css("#47533e"), box=f"BoardName{i}", fill=1, v=CENTER_V)
            self.text(line, "", 14, css("#3d6043"), "bold", box=f"BoardValue{i}", pad=(12, 0, 0, 0), v=CENTER_V)
            self.image(row, box_brush(css("#dfe2d4")), f"BoardLine{i}")
            self.thin(f"BoardLine{i}")
        self.text(body, "Varje upptäckt räknas. Vad hittar du i dag?", 11, css("#87907b"), line=1.5, pad=(0, 18, 0, 0))

    def settings_page(self, rows, volumes, sensitivity, qualities, targets):
        body = self.dialog("SettingsPage", "SPELETS INSTÄLLNINGAR", "Inställningar", "BtnBack")
        options = self.scroll("SettingsScroll", body, 16)

        def settings_rows(section):
            for row in rows:
                if row.get("place") == "settings" and row.get("section") == section:
                    self.menu_button("Ext" + row["name"], options, row["label"], row["desc"], "icon-" + row["icon"])

        self.section(options, "Spel", (0, 0, 0, 2))
        settings_rows("play")
        self.section(options, "Grafik", (0, 12, 0, 2))
        self.segments(options, [(f"BtnQuality{i}", words, share) for i, (words, share) in enumerate(zip(["Auto", *qualities], QUALITY_SHARE, strict=True))])
        self.section(options, "Bildmål", (0, 6, 0, 2))
        self.segments(options, [(f"BtnTarget{fps}", f"{fps} FPS", 1) for fps in sorted(targets)])
        self.text(options, "", 12, NOTE, line=1.3, wrap=DIALOG_WIDTH - 70, box="QualityNote", pad=(0, 0, 0, 8))
        self.section(options, "Skärm", (0, 0, 0, 2))  # #3136
        self.segments(options, [("BtnWindow0", "Helskärm", 1), ("BtnWindow1", "Fönster", 1)])
        self.section(options, "Upplösning", (0, 6, 0, 4))
        combo = self.add(u.ComboBoxString, "ResolutionCombo", self.box(options, height=42, pad=(0, 0, 0, 6)))
        combo.set_editor_property("enable_gamepad_navigation_mode", True)
        self.combo_look(combo, 14, segment_styles()[1])
        self.menu_button("BtnFps", options, "Visa bildfrekvens", "Antal bilder per sekund uppe till vänster")
        self.section(options, "Mus", (0, 12, 0, 2))
        self.slider("SensSlider", "SensLabel", "Musens känslighet", options, *sensitivity)
        self.menu_button("BtnInvert", options, "Invertera musens höjdled", "Dra musen framåt för att titta nedåt")
        self.section(options, "Ljud", (0, 12, 0, 2))
        self.menu_button("BtnMute", options, "Ljud", "Slå av eller på allt ljud utan att ändra volymerna")
        for i, row in enumerate(volumes):
            self.slider(f"VolumeSlider{i}", f"VolumeLabel{i}", row["label"], options, 0.0, 1.0, 0.05)
        self.section(options, "Kontroller", (0, 12, 0, 2))
        self.menu_button("BtnControls", options, "Visa instruktioner", "Kontroller för tangentbord, mus och handkontroll", "icon-keys")
        self.section(options, "Återställning & data", (0, 12, 0, 2))
        settings_rows(None)

    def privacy_page(self, blocks):
        body = self.dialog("PrivacyPage", "INTEGRITET", "Integritet och cookies", "BtnPrivacyBack")
        holder = self.scroll("PrivacyScroll", body, 16)
        for i, (tag, words) in enumerate(blocks):
            heading = tag == "h2"
            self.text(holder, ("• " if tag == "li" else "") + words, 15 if heading else 13.5, INK, "bold" if heading else "regular", line=1.45, wrap=True,
                      name=f"PrivacyLine{i}", pad=(0 if tag != "li" else 8, 10 if heading else 2, 12, 2))

    def controls_page(self, page, rows):
        """#instructions: the keys as <kbd> signs to the left, what they do to the right"""
        body = self.dialog("ControlsPage", "SPELETS KONTROLLER", page["title"], "BtnControlsBack")
        self.text(body, page["intro"], 13.5, NOTE, line=1.4, wrap=DIALOG_WIDTH - 66, box="ControlsIntro", pad=(0, 0, 0, 10))
        options = self.scroll("ControlsScroll", body, 16)
        section = None
        for i, row in enumerate(rows):
            if row["section"] != section:
                first, section = section is None, row["section"]
                self.section(options, page["sections"][section], (0, 0 if first else 12, 0, 4))
                inner = self.column(self.panel(options, box_brush(css("#eef3f6"), 8, css("#cddae1"), 1), (15, 10, 15, 10), pad=(0, 0, 8, 0)))
            line = self.row(inner, f"Control{i}", pad=(0, 3, 0, 3))
            keys = self.row(self.box(line, width=166, v=V.V_ALIGN_TOP))
            for part, words in key_parts(row["keys"]):
                if part == "key":
                    self.text(self.panel(keys, box_brush(css("#eef2f4"), 4, css("#c5d4dc"), 1), (7, 1, 7, 2), pad=(0, 0, 4, 0), v=V.V_ALIGN_TOP), words, 13, INK)
                else:
                    self.text(keys, words, 14, INK, pad=(0, 1, 4, 0))
            self.text(line, row["action"][0].upper() + row["action"][1:], 14, INK, wrap=True, name=f"Control{i}Action", fill=1, pad=(0, 1, 0, 0))


def key_parts(keys):
    """"W A S D" -> four keys; "E eller vänsterklick" -> a key and words, as the web's help marks them up."""
    if " med " in keys:
        key, rest = keys.split(" ", 1)
        return [("key", key), ("words", rest)]
    parts = []
    for i, piece in enumerate(keys.split(" eller ")):
        if i:
            parts.append(("words", "eller"))
        single = piece.split(" ")
        if len(single) > 1 and all(len(s) == 1 for s in single):
            parts += [("key", s) for s in single]
        else:
            parts.append(("words" if piece[0].islower() else "key", piece))
    return parts
