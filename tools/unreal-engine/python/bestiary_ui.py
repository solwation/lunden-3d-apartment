"""Djurpärmen (WBP_LundenBestiary), opened by the start and pause menu: the web's binder (src/catbinder.js, index.html #binder-view).

Words, sizes and colours are index.html's (#3122): the blue binder with the counts, a tile per creature under its family's
heading (picture or silhouette, number, name, rarity, Hittad / Sedd / Oupptäckt), and a creature's card beside the next one
(information, two facts, "Dina möten", "Mötesfoton", kitten and adult). A photo opens large over everything. Arrows, A / D and
Page Up / Down step between the cards, and Back (E, Escape, the pad's B) goes photo -> card -> all animals -> closed, as BinderPanel.back.

The pictures are drawn by the web itself (ui-art/bestiary-art.cjs): each creature from its own model, and a card's paper, edge, foil and
stars from the web's styles; they become textures in ART_FOLDER. ← → ✓ ◉ ★ are pictures too, since the menu's typeface lacks them.
Deviations: only ported families; no "Sedd" count under Dina möten (Unreal does not count repeated sightings); the foil, glitter and stars stand
still; an opened photo also steps to the card's other photos; one layout for every window width.

build_bestiary.py builds it, anew when its LAYOUT, cards or pictures have changed; then build_menu_views.py stamps it.
"""
import hashlib
import json
from pathlib import Path

import unreal as u

import bestiary_store as store
import menu_dialog
import menu_look as look
import player_parts as pp
from build_drawings import save
from menu_look import css

WIDGET = "/Game/Lunden/Bestiary/WBP_LundenBestiary"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
ARRAY = "KismetArrayLibrary:"
S = "KismetStringLibrary:"
ART = Path(__file__).resolve().parents[1] / "ui-art/bestiary"
ART_TAG = "Lunden.BestiaryArtHash"
ART_FOLDER = "/Game/Lunden/Generated/Bestiary/Art"  # (generated, not versioned: generated-dependencies.json)
MARKS = ("left", "right", "tick", "eye", "star")
LABELS = (("size", "Storlek"), ("weight", "Vikt"), ("where", "Plats"), ("when", "När"), ("likes", "Tycker om"))
WIDGET_REF = pp.BP.get_object_reference_type(u.Widget.static_class())
IMAGE_REF = pp.BP.get_object_reference_type(u.Image.static_class())
CONTENT_REF = pp.BP.get_object_reference_type(u.ContentWidget.static_class())
TEXTURE_REF = pp.BP.get_object_reference_type(u.Texture2D.static_class())
# src/catbinder.js actionNames: the counted play actions, in the web's order (#2667)
ACTION_NAMES = (("pet", "Klappningar"), ("hug", "Kramar"), ("feed", "Matningar"), ("catch", "Fångster"),
                ("scare", "Skrämningar"), ("greet", "Hälsningar"))
KEY_SEPARATOR = "|"  # build_bestiary.py ActionKeys: "<card id>|<action>"
# #2668: src/catbinder.js date(): toLocaleDateString('sv-SE', {year: 'numeric', month: 'short', day: 'numeric'})
MONTHS = ("jan.", "feb.", "mars", "apr.", "maj", "juni", "juli", "aug.", "sep.", "okt.", "nov.", "dec.")
# src/bestiary.js: the families in the binder's order, and the rarities by level (their colours are in ui-art/bestiary/art.json)
FAMILIES = ("Katter", "Ekorrar", "Igelkottar", "Änder", "Fiskar", "Ponnyer", "Fjärilar", "Figurer & besökare")
RARITIES = ("Vanlig", "Ovanlig", "Sällsynt", "Episk", "Legendarisk")
KITTEN, ADULT = ":kitten", ":adult"  # src/bestiary.js catEntryId; a cat's chain is these two

# index.html #binder-view at 1280 x 720, in CSS pixels
WIDTH, MOST, EDGE, PAD = 1160, 900, 9, 18  # .binder
TOP, MARGIN = 64, 32  # .dialog-card: padding-top, and 100dvh less this for the height
INK, COVER, PAPER, UNKNOWN = "#23324a", "#294f77", "#f3eedf", "#e6e4da"
TILE, TILE_HEIGHT, GAP, COLUMNS = 126.375, 206.2, 10, 8  # .dex-grid in 1081 px
CONTENT = COLUMNS * TILE + (COLUMNS - 1) * GAP
CARD = (CONTENT - 18) / 2  # .dex-spread
CARD_PAPER = 532, 1052  # bestiary-art.cjs PAPER
LARGE = (560, 420)  # a photo opened large, 4:3 as CAT_PHOTO_FRAME (Unreal layout: the web shows its stored pixels)
SEEN_TINT, UNSEEN_TINT = "(R=1.0,G=1.0,B=1.0,A=1.0)", "(R=0.0,G=0.0,B=0.0,A=0.72)"  # .silhouette: brightness(0), opacity .72
SIDES = ("", "Next")  # the chosen card and the one after it: the widgets' and functions' names begin with these
METHODS = ("OnPreviewKeyDown", "FitStage", "OpenBook", "LoadBook", "Toggle", "Say", "Picture", "ShowTile", "ShowFamily", "ActionText", "DateText",
           "FirstText", "StatsText", "ShowView", "ShowThumb", "ShowLink", "ShowCard", "ShowNextCard", "ShowDetail", "OpenCard", "Step", "ViewPhoto",
           "ShowPhoto", "ShowNextPhoto", "StepPhoto", "Back", "Close")


def numbered(row):
    return f"#{row['number']:03d}"


def family_text(row):
    return f"{row['family']} · {row['variant']}" if row["variant"] else row["family"]


def chain(cards, row):
    """(kitten, adult): the indexes of a cat's forms, -1 for one it has not (Miele has no kitten); (-1, -1) for the other creatures."""
    ids = [card["id"] for card in cards]
    stem = row["id"].removesuffix(KITTEN).removesuffix(ADULT)
    return tuple(ids.index(stem + end) if stem != row["id"] and stem + end in ids else -1 for end in (KITTEN, ADULT))


def art_files(cards):
    """{key: picture}: each card's by its id, the papers, the glow and the marks. A card without a picture is an error."""
    manifest = json.loads((ART / "art.json").read_text(encoding="utf-8"))
    files = {**{f"paper-{level}": ART / f"paper-{level}.png" for level in range(len(RARITIES))}, "glow": ART / "glow.png",
             **{f"mark-{name}": ART / f"mark-{name}.png" for name in MARKS}}
    for row in cards:
        if row["id"] not in manifest["pictures"]:
            raise RuntimeError(f"{row['id']} has no picture: run tools/unreal-engine/ui-art/bestiary-art.cjs")
        files[row["id"]] = ART / f"{row['number']}.png"
    return files, manifest["colours"]


def asset_name(source):
    return "T_LundenBestiary" + source.stem.replace("-", "").capitalize()


def pictures():
    """Every picture of ui-art/bestiary as a texture (generated_dependencies.py)."""
    for source in sorted(ART.glob("*.png")):
        texture(source)


def texture(source):
    """The picture as a UI texture under ART_FOLDER, imported again only when its file has changed."""
    assets, name = u.EditorAssetLibrary, asset_name(source)
    path, digest = f"{ART_FOLDER}/{name}", hashlib.sha256(source.read_bytes()).hexdigest()
    old = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if old and assets.get_metadata_tag(old, ART_TAG) == digest:
        return old
    task = u.AssetImportTask()
    for key, value in {"filename": str(source), "destination_path": ART_FOLDER, "destination_name": name, "automated": True,
                       "replace_existing": True, "save": False}.items():
        task.set_editor_property(key, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    made = assets.load_asset(path)
    if not isinstance(made, u.Texture2D):
        raise RuntimeError(f"{source.name} did not import as a texture at {path}")
    made.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    made.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    if not source.stem.startswith("paper"):  # drawn at a third of its size in a tile: mips, which need sides that are powers of two
        made.set_editor_property("power_of_two_mode", u.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        made.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    else:
        made.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    for side in ("address_x", "address_y"):
        made.set_editor_property(side, u.TextureAddress.TA_CLAMP)
    assets.set_metadata_tag(made, ART_TAG, digest)
    if not assets.save_loaded_asset(made, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return made


def tree(bp, cards, album, art, colours):
    """The widgets; `art` has a texture per key of art_files()."""
    d = menu_dialog.Dialog(bp)
    full, left, centre, ink = menu_dialog.FULL, look.H.H_ALIGN_LEFT, look.CENTER_H, css(INK)
    layer = d.layer()
    sheet = d.sheet(layer, "Dialog", "CloseButton", WIDTH, look.box_brush(css(PAPER), 16, css(COVER), EDGE),
                    (EDGE + PAD, EDGE + TOP, EDGE + PAD, EDGE + PAD), css("#12232e", 0xdb / 255))
    d.tree.find("CloseButton").get_parent().get_editor_property("slot").set_padding(u.Margin(0, 8 + EDGE, 8 + EDGE, 0))  # (inside the cover)
    page = d.column(d.box(d.holder("PageHolder", sheet), height=588, name="PageSize"))

    def mark(name, parent, size, tint, key=None, **slot):
        return d.image(parent, look.picture_brush(art["mark-" + name], size, size, tint), key, v=look.CENTER_V, **slot)

    def text(parent, words, px, colour=ink, face="regular", line=1.4, centred=False, **more):
        block = d.text(parent, words, px, colour, face, line=line, **more)
        if centred:
            block.set_editor_property("justification", u.TextJustify.CENTER)
        return block

    def picture(parent, name, size, brush, **slot):
        """.dex-art: the glow, and the creature or its silhouette."""
        over = d.overlay(d.box(parent, size, size, h=centre, **slot))
        d.image(over, look.picture_brush(art["glow"], size, size), **full)
        d.image(over, brush, name, **full)

    def rarity(parent, level, px, **slot):
        """.dex-rarity"""
        line = d.row(d.panel(parent, look.box_brush(css("#ffffff", 0.6), 5, css(colours[level]), 1), (7, 3, 7, 3), **slot))
        for k in range(level):
            mark("star", line, px, ink, pad=(0, 0, 4 if k == level - 1 else 0, 0))
        text(line, RARITIES[level], px, face="bold")

    def tile(parent, n, row):
        level = RARITIES.index(row["rarity"])
        button = f"CardButton{n}"
        size = d.box(parent, TILE, TILE_HEIGHT, pad=(0, 0, GAP, 0))
        d.button(button, size, look.button_style(look.box_brush(css("#fffdf7"), 10)), **full)
        over = d.fit(d.overlay(button))
        d.image(over, look.box_brush(css(UNKNOWN), 10), f"CardCover{n}", **full)
        d.image(over, look.box_brush(look.CLEAR, 11, css("#3f7d54"), 1), f"CardRing{n}", pad=(-1, -1, -1, -1), **full)
        d.image(over, look.box_brush(look.CLEAR, 10, css(colours[level]), 2), **full)
        body = d.column(over, pad=(8, 8, 8, 8), **full)
        picture(body, f"CardArt{n}", 96, look.picture_brush(art[row["id"]], 96, 96))
        text(body, numbered(row), 12, css("#536271"), "bold", pad=(0, 3, 0, 3), h=centre)
        name = d.overlay(d.box(body, height=30))
        for key, words in (("CardNameBox", row["name"]), ("CardUnknownBox", "???")):
            text(name, words, 12, face="bold", line=1.25, centred=True, wrap=True, box=f"{key}{n}", **full)
        rarity(body, level, 10, pad=(0, 3, 0, 3), h=centre)
        for key, sign, words, colour, face in (("CardFoundBox", "tick", "Hittad", css("#216b3d"), "bold"), ("CardSeenBox", "eye", "Sedd", ink, "regular"),
                                               ("CardUnseenBox", None, "? Oupptäckt", ink, "regular")):
            line = d.row(d.holder(f"{key}{n}", body, h=centre))
            if sign:
                mark(sign, line, 11, colour, pad=(0, 0, 4, 0))
            text(line, words, 11, colour, face)

    heading = d.row(page)
    text(d.box(heading, height=39.2), "Djurpärmen", 28, face="bold")
    text(heading, "Alla djur och varelser · upptäck, hitta och samla", 13, css("#576976"), pad=(12, 15, 0, 0))
    counts = d.row(page, pad=(0, 12, 0, 12))
    for key, words, width in (("Found", "Hittade", 84), ("Seen", "Sedda", 77)):
        chip = d.row(d.panel(counts, look.box_brush(css("#e2e9e5"), 10), (14, 8, 14, 8), pad=(0, 0, 12, 0)))
        text(d.box(chip, width=width), words, 15, face="bold", pad=(0, 5, 0, 0))
        numbers = d.column(d.box(chip, width=76.2))
        text(numbers, "", 21, face="bold", box=key + "CountBox")
        text(numbers, "", 12.5, box=key + "ShareBox", h=look.H.H_ALIGN_RIGHT)

    # every creature, by family
    d.scroll("Cards", page)
    column = d.column(d.box("Cards", width=CONTENT, pad=(2, 2, 0, 12), h=left))
    for f, label in enumerate(FAMILIES):
        mine = [(n, row) for n, row in enumerate(cards) if row["family"] == label]
        if not mine:
            continue
        head = d.row(column, pad=(0, 6, 0, 10))
        text(head, label, 20, face="bold", fill=1)
        text(head, "", 13, box=f"FamilyBox{f}", v=look.CENTER_V)
        done = d.row(d.holder(f"FamilyDone{f}", head, v=look.CENTER_V))
        text(done, "", 13, css("#216b3d"), "bold", box=f"FamilyDoneBox{f}")
        mark("tick", done, 13, css("#216b3d"), pad=(4, 0, 0, 0))
        for start in range(0, len(mine), COLUMNS):
            last = start + COLUMNS >= len(mine)
            line = d.row(column, pad=(0, 0, -GAP, 24 if last else GAP))
            for n, row in mine[start:start + COLUMNS]:
                tile(line, n, row)

    def heading4(parent, words, top=10):
        text(parent, words, 15, face="bold", pad=(0, top, 0, 6))

    def card(side, parent, **slot):
        """.dex-card: one creature's card; `side` begins its widgets' names."""
        over = d.overlay(d.box(parent, width=CARD, **slot))
        brush = look.picture_brush(art["paper-0"], *CARD_PAPER, margin=0.5)
        brush.set_editor_property("margin", u.Margin(*(18 / CARD_PAPER[i % 2] for i in range(4))))
        # a height of its own would be the picture's: the box asks for nothing and lets the card decide
        small = d.box(over, **full)
        d.tree.find(small).set_max_desired_height(1)
        d.image(small, brush, side + "Paper")
        body = d.column(over, pad=(21, 21, 21, 21), **full)
        head = d.row(body)
        text(head, "", 12, css("#536271"), "bold", box=side + "DetailNumberBox", pad=(0, 12, 10, 0))
        text(head, "", 23, face="bold", wrap=True, box=side + "DetailNameBox", fill=1)
        for level in range(len(RARITIES)):
            rarity(d.holder(f"{side}DetailRarity{level}", body, h=left, pad=(0, 4, 0, 0)), level, 12)
        picture(body, side + "DetailArt", 320, look.picture_brush(art[cards[0]["id"]], 320, 320), pad=(0, 10, 0, 10))
        text(body, "", 15, face="semibold", line=1.45, centred=True, box=side + "DetailFamilyBox", h=centre)
        known = d.column(d.holder(side + "DetailKnown", body))
        heading4(known, "Information")
        for r, (_, label) in enumerate(LABELS):
            line = d.row(d.holder(f"{side}InfoRow{r}", known, pad=(0, 4 if r else 0, 0, 0)))
            text(d.box(line, width=82), label, 13, face="bold")
            text(line, "", 13, wrap=True, box=f"{side}InfoBox{r}", fill=1)
        for r in range(2):
            text(d.panel(known, look.box_brush(css("#e6eef1", 0xd9 / 255), 8), (10, 10, 10, 10), pad=(0, 10, 0, 0)), "", 13, line=1.45, wrap=True,
                 box=f"{side}FactBox{r}")
        heading4(known, "Dina möten")
        line = d.row(known)
        text(line, "", 13, face="bold", line=22.2 / 13, box=side + "StatsBox", pad=(0, 0, 12, 0))
        text(line, "", 13, line=22.2 / 13, box=side + "StatsValueBox")
        heading4(known, "Mötesfoton")
        text(known, "Inga mötesfoton ännu.", 15, line=1.45, box=side + "NoPhotos", pad=(0, 5.5, 0, 12))
        strip = d.row(d.holder(side + "ThumbStrip", known, pad=(3, 3, 3, 3)))
        for k in range(album["maxPhotos"]):
            thumb = f"{side}Thumb{k}"
            d.button(thumb, d.box(strip, 96, 76, pad=(0, 0, 7, 0)), look.button_style(look.box_brush(css("#ffffff"), 6, css("#a8b5bf"), 1)), (1, 2.5, 1, 2.5))
            blank = u.SlateBrush()
            blank.set_editor_property("image_size", look.vector(94, 71))
            d.fit(d.image(thumb, blank, f"{side}ThumbImage{k}").get_name())
        text(body, "Du har inte sett den här varelsen ännu. Silhuetten visar vad som återstår att upptäcka.", 15, css("#5b6870"), line=1.45, centred=True, wrap=True,
             box=side + "DetailUnknown", pad=(0, 10, 0, 66))
        both = d.column(d.holder(side + "DetailChain", body, pad=(0, 16, 0, 0)))
        d.image(d.box(both, height=1), look.box_brush(css("#bbbbbb", 0x88 / 255)))
        heading4(both, "Former och utveckling", 12)
        line = d.row(both, pad=(3, 3, 3, 8))
        for k in range(2):
            link = f"{side}Link{k}"
            form = d.row(d.holder(f"{side}LinkForm{k}", line))
            d.button(link, d.box(form, 104, 132), look.button_style(look.box_brush(css("#ffffff", 0x88 / 255), 8, css("#a8b5bf"), 1)), **full)
            inner = d.fit(d.overlay(link))
            d.image(inner, look.box_brush(look.CLEAR, 8, css(COVER), 3), f"{side}LinkRing{k}", **full)
            words = d.column(inner, pad=(4, 4, 4, 4), **full)
            picture(words, f"{side}LinkArt{k}", 96, look.picture_brush(art[cards[0]["id"]], 96, 96))
            text(words, "", 10, centred=True, wrap=True, box=f"{side}LinkBox{k}")
            if not k:
                mark("right", form, 13, ink, pad=(6, 0, 6, 0))

    def nav_button(name, parent, words, arrow=None, filled=False, pad=(0, 0, 0, 0)):
        """.dex-nav button, with its arrow before the words (left) or after them"""
        ink_, edge = (look.WHITE if filled else ink), (css(COVER), 1)
        fills = (COVER, "#35618f", "#1f3f61") if filled else ("#fffdf8", "#eef3f4", "#e0e9ec")
        d.button(name, d.box(parent, height=44, min_width=80, pad=pad), look.button_style(*(look.box_brush(css(fill), 8, *edge) for fill in fills), text=ink_),
                 (13, 0, 13, 0), look.CENTER_H, look.CENTER_V)
        line = d.fit(d.row(name))
        if arrow == "left":
            mark("left", line, 13, ink_, pad=(0, 0, 5, 0))
        text(line, words, 15, ink_)
        if arrow == "right":
            mark("right", line, 13, ink_, pad=(5, 0, 0, 0))

    # one creature's card beside the next one
    d.holder("DetailHolder", page, fill=1)
    d.tree.find("DetailHolder").set_visibility(look.VIS.COLLAPSED)
    detail = d.column("DetailHolder")
    d.scroll("DetailScroll", detail)
    spread = d.row(d.box("DetailScroll", width=CONTENT, pad=(2, 2, 0, 12), h=left))
    card(SIDES[0], spread, v=look.V.V_ALIGN_TOP)
    card(SIDES[1], d.holder("NextCard", spread, pad=(18, 0, 0, 0), v=look.V.V_ALIGN_TOP))
    nav = d.row(detail, pad=(0, 10, 0, 0))
    nav_button("DetailBack", nav, "Alla djur", "left", filled=True)
    d.add(u.Spacer, None, nav, fill=1)
    nav_button("DetailPrev", nav, "Förra", "left", pad=(0, 0, 8, 0))
    text(nav, "", 12, box="DetailPosBox", v=look.CENTER_V)
    nav_button("DetailNext", nav, "Nästa", "right", pad=(8, 0, 0, 0))

    hint, pale = d.row(page, pad=(0, 8, 0, 0)), css("#65757c")
    text(hint, "Välj en varelse · ", 12, pale)
    mark("left", hint, 10, pale, pad=(0, 0, 4, 0))
    mark("right", hint, 10, pale, pad=(0, 0, 4, 0))
    text(hint, "bläddrar · E / Esc tillbaka", 12, pale)

    # .dex-photo: a photo opened large over everything, with the card's other photos a step away
    d.holder("PhotoView", layer, **full)
    view = d.tree.find("PhotoView")
    view.set_visibility(look.VIS.COLLAPSED)
    view.set_all_navigation_rules(u.UINavigationRule.STOP, "")
    over = d.overlay("PhotoView")
    d.image(over, look.box_brush(css("#14232d", 0xf2 / 255)), **full).set_visibility(look.VIS.VISIBLE)
    shown = d.column(over, h=centre, v=look.CENTER_V)
    blank = u.SlateBrush()
    blank.set_editor_property("image_size", look.vector(*LARGE))
    d.image(d.box(shown, *LARGE, h=centre), blank, "LargePhoto")
    text(shown, "", 15, look.WHITE, box="PhotoCaptionBox", pad=(0, 10, 0, 10), h=centre)
    steps = d.row(shown, h=centre)
    nav_button("PhotoPrev", steps, "Förra fotot", "left", pad=(0, 0, 8, 0))
    nav_button("PhotoBack", steps, "Till kortet")
    nav_button("PhotoNext", steps, "Nästa foto", "right", pad=(8, 0, 0, 0))


def concat(g, *parts):
    words = parts[0]
    for part in parts[1:]:
        words = g.pure(S + "Concat_StrStr", A=words, B=part)
    return words


def number(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def length(g, array):
    return g.pure(ARRAY + "Array_Length", TargetArray=array)


def plus(g, value, by):
    return g.op("Add_IntInt", A=value, B=by)


def has(g, name, ident):
    return g.pure(ARRAY + "Array_Contains", TargetArray=g.get(name), ItemToFind=ident)


def show_side(bp, save_class, side, cards, album):
    """Show<side>Card(Index): one card's words, pictures, "Dina möten" and its album, newest first (BinderPanel.card)."""
    owner, total = save_class.get_path_name(), len(cards)
    g, p = pp.function(bp, f"Show{side}Card", [("Index", pp.INT)])
    at = p["Index"]
    if side:
        g.run(ME + "Toggle", Target=g.get("NextCard"), On=g.op("Less_IntInt", A=at, B=total))
        g.branch(g.op("Less_IntInt", A=at, B=total))
    get = lambda h, name: h.get(side + name)  # noqa: E731
    card = lambda h, name: h.item(h.get(name), at)  # noqa: E731
    seen = has(g, "SeenList", card(g, "CardIds"))
    say = lambda key, words: g.run(ME + "Say", Box=get(g, key), Words=words)  # noqa: E731
    say("DetailNumberBox", card(g, "CardNumbers"))
    say("DetailNameBox", g.op("SelectString", A=card(g, "CardNames"), B="Oupptäckt", bPickA=seen))
    say("DetailFamilyBox", g.op("SelectString", A=card(g, "CardKinds"), B=card(g, "CardFamilies"), bPickA=seen))
    g.run(UMG + "Image:SetBrushFromTexture", get(g, "Paper"), Texture=g.item(g.get("CardPapers"), card(g, "CardLevels")), bMatchSize=False)
    for level in range(len(RARITIES)):
        g.run(ME + "Toggle", Target=get(g, f"DetailRarity{level}"), On=g.op("EqualEqual_IntInt", A=card(g, "CardLevels"), B=level))
    g.run(ME + "Picture", Target=get(g, "DetailArt"), Index=at)
    g.run(ME + "Toggle", Target=get(g, "DetailKnown"), On=seen)
    g.run(ME + "Toggle", Target=get(g, "DetailUnknown"), On=g.op("Not_PreBool", A=seen))
    for r in range(len(LABELS)):
        words = g.item(g.get("CardInfos"), plus(g, g.op("Multiply_IntInt", A=at, B=len(LABELS)), r))
        say(f"InfoBox{r}", words)
        g.run(ME + "Toggle", Target=get(g, f"InfoRow{r}"), On=g.pure(S + "NotEqual_StrStr", A=words, B=""))
    for r in range(2):
        say(f"FactBox{r}", g.item(g.get("CardFacts"), plus(g, g.op("Multiply_IntInt", A=at, B=2), r)))
    g.run(ME + "Toggle", Target=get(g, "DetailChain"), On=g.op("GreaterEqual_IntInt", A=g.op("Max", A=card(g, "ChainKittens"), B=card(g, "ChainAdults")), B=0))
    for k, form in enumerate(("ChainKittens", "ChainAdults")):
        g.run(ME + "ShowLink", Index=card(g, form), On=g.op("EqualEqual_IntInt", A=card(g, form), B=at),
              Form=get(g, f"LinkForm{k}"), Box=get(g, f"LinkBox{k}"), Ring=get(g, f"LinkRing{k}"), Art=get(g, f"LinkArt{k}"))
    for array in ("ShownTextures", "ShownTimes"):
        g.run(ARRAY + "Array_Clear", TargetArray=get(g, array))
    g.branch(seen)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Loaded")))
    stats = g.node_of(ME + "StatsText", Id=card(g, "CardIds"))
    say("StatsBox", pp.out(stats, "Names"))
    say("StatsValueBox", pp.out(stats, "Values"))
    each, index, done = g.loop(g.get("PhotoIds", owner, g.get("Loaded")))
    after = g.fork(done, 1300)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=each, B=card(g, "CardIds")))
    slot = g.item(g.get("PhotoSlots", owner, g.get("Loaded")), index)
    photo = g.cast(g.pure(store.GAME + "LoadGameFromSlot", SlotName=slot, UserIndex=0), ["CastToSaveGame"], u.SaveGame.static_class(), save_class)
    made = g.pure(store.RENDER + "ImportBufferAsTexture2D", Buffer=g.get("PhotoBytes", owner, photo))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=made))
    g.run(ARRAY + "Array_Insert", TargetArray=get(g, "ShownTextures"), NewItem=made, Index=0)
    g.run(ARRAY + "Array_Insert", TargetArray=get(g, "ShownTimes"), NewItem=g.item(g.get("PhotoTimes", owner, g.get("Loaded")), index), Index=0)
    g = after
    for key, test in (("NoPhotos", "EqualEqual_IntInt"), ("ThumbStrip", "Greater_IntInt")):
        g.run(ME + "Toggle", Target=get(g, key), On=g.op(test, A=length(g, get(g, "ShownTextures")), B=0))
    for k in range(album["maxPhotos"]):
        g.run(ME + "ShowThumb", K=k, Box=get(g, f"Thumb{k}"), Picture=get(g, f"ThumbImage{k}"), Textures=get(g, "ShownTextures"))

    # Show<side>Photo(K): one of this card's photos, large
    g, p = pp.function(bp, f"Show{side}Photo", [("K", pp.INT), ("From", WIDGET_REF)])
    g.set("PhotoTextures", get(g, "ShownTextures"))
    g.set("PhotoTimes", get(g, "ShownTimes"))
    g.set("PhotoName", g.item(g.get("CardNames"), plus(g, g.get("Selected"), SIDES.index(side))))
    g.set("PhotoFrom", p["From"])
    g.run(ME + "ViewPhoto", K=p["K"])
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("PhotoBack"))


def functions(bp, save_class, entry, cards, album):
    owner, total = save_class.get_path_name(), len(cards)

    def page(g, high):
        """The binder's height: 900 px, or the window's less 32; PageSize is what is inside its cover and padding."""
        size = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("PageHolder")), ["CastToSizeBox"], u.SizeBox.static_class())
        inside = MARGIN + 2 * EDGE + TOP + PAD
        g.run(UMG + "SizeBox:SetHeightOverride", size, InHeightOverride=g.op("Subtract_DoubleDouble", A=g.op("FMin", A=high, B=MOST + MARGIN), B=inside))
    menu_dialog.fit_stage(bp, page)

    # The active profile's collection: card ids (with #2347's Kanel-only SeenEntry), found cards, actions and the save.
    g, _ = pp.function(bp, "LoadBook", outputs=[("Ids", pp.array(pp.STRING)), ("Found", pp.BOOL),
                                                ("FoundIds", pp.array(pp.STRING)), ("ActionKeys", pp.array(pp.STRING)),
                                                ("ActionCounts", pp.array(pp.INT)),
                                                ("Saved", pp.BP.get_object_reference_type(save_class))])
    empty = g.g.add_return_node()
    pp.BP.set_node_pos(empty, u.IntPoint(2400, 600))
    pp.feed(empty, "Found", False)
    profile, valid = store.active_profile(g)
    pp.link(g.branch(valid), pp.inp(empty, "execute"))
    present = g.pure(store.GAME + "DoesSaveGameExist", SlotName=store.slot(g, profile), UserIndex=0)
    pp.link(g.branch(present), pp.inp(empty, "execute"))
    loaded = g.pure(store.GAME + "LoadGameFromSlot", SlotName=store.slot(g, profile), UserIndex=0)
    cast = g.g.create_node_from_name("Utilities|Casting|CastToSaveGame", u.Vector2D(0, 0), [])
    if not cast or not g.g.retarget_node_class(cast, u.SaveGame.static_class(), save_class):
        raise RuntimeError("Could not cast to the bestiary save")
    g.step(cast)
    pp.link(loaded, pp.inp(cast, "Object"))
    pp.link(pp.out(cast, "CastFailed"), pp.inp(empty, "execute"))
    saved = pp.cast_out(cast)
    ids = g.get("SeenIds", owner, saved)
    legacy = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("SeenEntry", owner, saved), B=entry["id"])
    done = g.fork(g.branch(legacy), 700)
    g.run(ARRAY + "Array_AddUnique", TargetArray=ids, NewItem=entry["id"])
    found = {key: g.get(key, owner, saved) for key in ("FoundIds", "ActionKeys", "ActionCounts")}
    g.ret(Ids=ids, Found=True, Saved=saved, **found)
    found = {key: done.get(key, owner, saved) for key in ("FoundIds", "ActionKeys", "ActionCounts")}
    done.ret(Ids=done.get("SeenIds", owner, saved), Found=True, Saved=saved, **found)

    # Shows or collapses a widget (both ways, so a caller's chain goes on).
    g, p = pp.function(bp, "Toggle", [("Target", WIDGET_REF), ("On", pp.BOOL)])
    other = g.fork(g.branch(p["On"]), 500)
    g.run(UMG + "Widget:SetVisibility", p["Target"], InVisibility="Visible")
    other.run(UMG + "Widget:SetVisibility", p["Target"], InVisibility="Collapsed")

    # Text blocks are not Blueprint variables: the changing ones sit in boxes of their own.
    g, p = pp.function(bp, "Say", [("Box", CONTENT_REF), ("Words", pp.STRING)])
    block = g.cast(g.pure(UMG + "ContentWidget:GetContent", p["Box"]), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Words"]))

    # A creature's picture, black while it has not been seen (.silhouette).
    g, p = pp.function(bp, "Picture", [("Target", IMAGE_REF), ("Index", pp.INT)])
    g.run(UMG + "Image:SetBrushFromTexture", p["Target"], Texture=g.item(g.get("CardArts"), p["Index"]), bMatchSize=False)
    unseen = g.fork(g.branch(has(g, "SeenList", g.item(g.get("CardIds"), p["Index"]))), 500)
    g.run(UMG + "Image:SetColorAndOpacity", p["Target"], InColorAndOpacity=SEEN_TINT)
    unseen.run(UMG + "Image:SetColorAndOpacity", p["Target"], InColorAndOpacity=UNSEEN_TINT)

    # One tile: its name and Sedd or Hittad, or ??? and Oupptäckt (src/catbinder.js dex-tile).
    parts = ("Name", "Unknown", "Found", "Seen", "Unseen", "Cover", "Ring")
    g, p = pp.function(bp, "ShowTile", [("Index", pp.INT), ("Art", IMAGE_REF), *((name + "Part", WIDGET_REF) for name in parts)])
    ident = g.item(g.get("CardIds"), p["Index"])
    seen, found = has(g, "SeenList", ident), has(g, "FoundList", ident)
    missing = g.op("Not_PreBool", A=seen)
    for name, on in zip(parts, (seen, missing, found, g.op("BooleanAND", A=seen, B=g.op("Not_PreBool", A=found)), missing, missing, found)):
        g.run(ME + "Toggle", Target=p[name + "Part"], On=on)
    g.run(ME + "Picture", Target=p["Art"], Index=p["Index"])
    for name, on in (("Seen", seen), ("Found", found)):
        for count in (name + "Count", "Family" + name):
            g.set(count, plus(g, g.get(count), g.op("SelectInt", A=1, B=0, bPickA=on)))

    # A family's heading: "9 / 37 sedda · 3 hittade", green and with a tick when all have been seen.
    g, p = pp.function(bp, "ShowFamily", [("Box", CONTENT_REF), ("Done", WIDGET_REF), ("DoneBox", CONTENT_REF), ("Total", pp.INT)])
    words = concat(g, number(g, g.get("FamilySeen")), " / ", number(g, p["Total"]), " sedda · ", number(g, g.get("FamilyFound")), " hittade")
    g.run(ME + "Say", Box=p["Box"], Words=words)
    g.run(ME + "Say", Box=p["DoneBox"], Words=concat(g, words, " · Alla sedda, komplett"))
    complete = g.op("EqualEqual_IntInt", A=g.get("FamilySeen"), B=p["Total"])
    g.run(ME + "Toggle", Target=p["Done"], On=complete)
    g.run(ME + "Toggle", Target=p["Box"], On=g.op("Not_PreBool", A=complete))

    # #2667: an action counted for a card, as a line of its own under "Dina möten"; nothing when it has not happened.
    g, p = pp.function(bp, "ActionText", [("Id", pp.STRING), ("Action", pp.STRING), ("Label", pp.STRING)],
                       [("Name", pp.STRING), ("Value", pp.STRING), ("Times", pp.INT)])
    key = concat(g, p["Id"], KEY_SEPARATOR, p["Action"])
    at = g.pure(ARRAY + "Array_Find", TargetArray=g.get("KeyList"), ItemToFind=key)
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=at, B=0)), 500).ret(Name="", Value="", Times=0)
    times = g.item(g.get("CountList"), at)
    g.ret(Name=concat(g, "\n", p["Label"]), Value=concat(g, "\n", number(g, times)), Times=times)

    # #2668: src/catbinder.js date(): "8 dec. 2026".
    g, p = pp.function(bp, "DateText", [("Time", store.DATE)], [("Words", pp.STRING)])
    parts = g.node_of("KismetMathLibrary:BreakDateTime", InDateTime=p["Time"])
    month = g.item(g.get("MonthNames"), g.op("Subtract_IntInt", A=pp.out(parts, "Month"), B=1))
    g.ret(Words=concat(g, number(g, pp.out(parts, "Day")), " ", month, " ", number(g, pp.out(parts, "Year"))))

    g, p = pp.function(bp, "FirstText", [("Id", pp.STRING)], [("Words", pp.STRING)])
    g.set("FirstAt", g.pure(ARRAY + "Array_Find", TargetArray=g.get("FirstIds", owner, g.get("Loaded")), ItemToFind=p["Id"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("FirstAt"), B=0)), 500).ret(Words="Inte ännu")
    when = g.node_of(ME + "DateText", Time=g.item(g.get("FirstTimes", owner, g.get("Loaded")), g.get("FirstAt")))
    g.ret(Words=pp.out(when, "Words"))

    # "Dina möten", names and values line by line: Första mötet, Hittad (every counted action, as row.foundCount), each action
    # and, #2355, the longest catch.
    g, p = pp.function(bp, "StatsText", [("Id", pp.STRING)], [("Names", pp.STRING), ("Values", pp.STRING)])
    first = g.node_of(ME + "FirstText", Id=p["Id"])
    g.set("Hits", 0)
    names, values = [], []
    for action, label in ACTION_NAMES:
        part = g.node_of(ME + "ActionText", Id=p["Id"], Action=action, Label=label)
        g.set("Hits", plus(g, g.get("Hits"), pp.out(part, "Times")))
        names.append(pp.out(part, "Name"))
        values.append(pp.out(part, "Value"))
    names = concat(g, "Första mötet\nHittad", *names)
    values = concat(g, pp.out(first, "Words"), "\n", number(g, g.get("Hits")), *values)
    g.set("BestAt", g.pure(ARRAY + "Array_Find", TargetArray=g.get("BestIds", owner, g.get("Loaded")), ItemToFind=p["Id"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("BestAt"), B=0)), g.y + 500).ret(Names=names, Values=values)
    g.ret(Names=concat(g, names, "\nLängsta fångst"),
          Values=concat(g, values, "\n", number(g, g.item(g.get("BestCm", owner, g.get("Loaded")), g.get("BestAt"))), " cm"))

    # Which of the tiles, a card and a photo is shown (0, 1, 2).
    g, p = pp.function(bp, "ShowView", [("Index", pp.INT)])
    g.set("View", p["Index"])
    for key, index in (("CardsHolder", 0), ("DetailHolder", 1), ("PhotoView", 2)):
        g.run(ME + "Toggle", Target=g.get(key), On=g.op("EqualEqual_IntInt", A=g.get("View"), B=index))

    g, p = pp.function(bp, "ShowThumb", [("K", pp.INT), ("Box", WIDGET_REF), ("Picture", IMAGE_REF), ("Textures", pp.array(TEXTURE_REF))])
    inside = lambda h: h.op("Less_IntInt", A=p["K"], B=length(h, p["Textures"]))  # noqa: E731
    g.run(ME + "Toggle", Target=p["Box"], On=inside(g))
    g.branch(inside(g))
    g.run(UMG + "Image:SetBrushFromTexture", p["Picture"], Texture=g.item(p["Textures"], p["K"]), bMatchSize=False)

    # A cat's other form under "Former och utveckling" (.dex-chain-link), framed when it is this card (On).
    g, p = pp.function(bp, "ShowLink", [("Index", pp.INT), ("On", pp.BOOL), ("Form", WIDGET_REF), ("Box", CONTENT_REF), ("Ring", WIDGET_REF), ("Art", IMAGE_REF)])
    g.run(ME + "Toggle", Target=p["Form"], On=g.op("GreaterEqual_IntInt", A=p["Index"], B=0))
    g.branch(g.op("GreaterEqual_IntInt", A=p["Index"], B=0))
    g.run(ME + "Toggle", Target=p["Ring"], On=p["On"])
    g.run(ME + "Picture", Target=p["Art"], Index=p["Index"])
    name = g.op("SelectString", A=g.item(g.get("CardNames"), p["Index"]), B="???", bPickA=has(g, "SeenList", g.item(g.get("CardIds"), p["Index"])))
    g.run(ME + "Say", Box=p["Box"], Words=concat(g, g.item(g.get("CardNumbers"), p["Index"]), " ", name))

    # ViewPhoto(K): a photo of the opened album with its date; StepPhoto(By) goes to another.
    g, p = pp.function(bp, "ViewPhoto", [("K", pp.INT)])
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["K"], B=0), B=g.op("Less_IntInt", A=p["K"], B=length(g, g.get("PhotoTextures")))))
    g.set("PhotoAt", p["K"])
    g.run(UMG + "Image:SetBrushFromTexture", g.get("LargePhoto"), Texture=g.item(g.get("PhotoTextures"), g.get("PhotoAt")), bMatchSize=False)
    when = g.node_of(ME + "DateText", Time=g.item(g.get("PhotoTimes"), g.get("PhotoAt")))
    g.run(ME + "Say", Box=g.get("PhotoCaptionBox"), Words=concat(
        g, g.get("PhotoName"), " · Mötesfoto ", number(g, plus(g, g.get("PhotoAt"), 1)), " av ", number(g, length(g, g.get("PhotoTextures"))),
        " · ", pp.out(when, "Words")))
    g.run(UMG + "Widget:SetIsEnabled", g.get("PhotoPrev"), bInIsEnabled=g.op("Greater_IntInt", A=g.get("PhotoAt"), B=0))
    g.run(UMG + "Widget:SetIsEnabled", g.get("PhotoNext"), bInIsEnabled=g.op(
        "Less_IntInt", A=plus(g, g.get("PhotoAt"), 1), B=length(g, g.get("PhotoTextures"))))
    g.run(ME + "ShowView", Index=2)

    g, p = pp.function(bp, "StepPhoto", [("By", pp.INT)])
    g.run(ME + "ViewPhoto", K=plus(g, g.get("PhotoAt"), p["By"]))
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("PhotoBack"))  # (a button that is switched off at an end would lose it)

    for side in SIDES:
        show_side(bp, save_class, side, cards, album)

    # A card and the next one (BinderPanel.renderDetail); OpenCard also puts the focus on Alla djur, as detail().
    g, p = pp.function(bp, "ShowDetail", [("Index", pp.INT)])
    g.set("Selected", g.op("Clamp", Value=p["Index"], Min=0, Max=total - 1))
    g.run(ME + "Say", Box=g.get("DetailPosBox"), Words=concat(g, number(g, plus(g, g.get("Selected"), 1)), f" / {total}"))
    g.run(UMG + "Widget:SetIsEnabled", g.get("DetailPrev"), bInIsEnabled=g.op("Greater_IntInt", A=g.get("Selected"), B=0))
    g.run(UMG + "Widget:SetIsEnabled", g.get("DetailNext"), bInIsEnabled=g.op("Less_IntInt", A=g.get("Selected"), B=total - 1))
    g.run(ME + "ShowView", Index=1)
    g.run(ME + "ShowCard", Index=g.get("Selected"))
    g.run(ME + "ShowNextCard", Index=plus(g, g.get("Selected"), 1))
    scroll = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("DetailScrollHolder")), ["CastToScrollBox"], u.ScrollBox.static_class())
    g.run(UMG + "ScrollBox:ScrollToStart", scroll)

    g, p = pp.function(bp, "OpenCard", [("Index", pp.INT)])
    g.run(ME + "ShowDetail", Index=p["Index"])
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("DetailBack"))

    g, p = pp.function(bp, "Step", [("By", pp.INT)])
    g.run(ME + "OpenCard", Index=plus(g, g.get("Selected"), p["By"]))

    for side in SIDES:
        for form in ("ChainKittens", "ChainAdults"):
            g, _ = pp.function(bp, f"Open{side}{form}")
            g.run(ME + "OpenCard", Index=g.item(g.get(form), plus(g, g.get("Selected"), SIDES.index(side))))

    g, _ = pp.function(bp, "Close")
    g.run(UMG + "Widget:RemoveFromParent")

    # BinderPanel.back(): a photo goes back to its card, a card to all animals; on all animals the book closes. The focus
    # goes to what was opened.
    g, _ = pp.function(bp, "Back", outputs=[("Closed", pp.BOOL)])
    grid = g.fork(g.branch(g.op("EqualEqual_IntInt", A=g.get("View"), B=2)), 500)
    g.run(ME + "ShowView", Index=1)
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("PhotoFrom"))
    g.ret(Closed=False)
    close = grid.fork(grid.branch(grid.op("EqualEqual_IntInt", A=grid.get("View"), B=1)), 800)
    grid.run(ME + "ShowView", Index=0)
    grid.run(UMG + "Widget:SetKeyboardFocus", grid.item(grid.get("Tiles"), grid.get("Selected")))
    grid.ret(Closed=False)
    close.run(ME + "Close")
    close.ret(Closed=True)

    g, _ = pp.function(bp, "OpenBook")
    g.set("SeenCount", 0)
    g.set("FoundCount", 0)
    book = g.node_of(ME + "LoadBook")
    g.set("Loaded", pp.out(book, "Saved"))
    for var, pin in (("SeenList", "Ids"), ("FoundList", "FoundIds"), ("KeyList", "ActionKeys"), ("CountList", "ActionCounts")):
        g.set(var, pp.out(book, pin))
    for f, label in enumerate(FAMILIES):
        mine = [n for n, row in enumerate(cards) if row["family"] == label]
        if not mine:
            continue
        g.set("FamilySeen", 0)
        g.set("FamilyFound", 0)
        for n in mine:
            g.run(ME + "ShowTile", Index=n, Art=g.get(f"CardArt{n}"), NamePart=g.get(f"CardNameBox{n}"), UnknownPart=g.get(f"CardUnknownBox{n}"),
                  FoundPart=g.get(f"CardFoundBox{n}"), SeenPart=g.get(f"CardSeenBox{n}"), UnseenPart=g.get(f"CardUnseenBox{n}"),
                  CoverPart=g.get(f"CardCover{n}"), RingPart=g.get(f"CardRing{n}"))
        g.run(ME + "ShowFamily", Box=g.get(f"FamilyBox{f}"), Done=g.get(f"FamilyDone{f}"), DoneBox=g.get(f"FamilyDoneBox{f}"), Total=len(mine))
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("Tiles"))
    for n in range(total):
        g.run(ARRAY + "Array_Add", TargetArray=g.get("Tiles"), NewItem=g.get(f"CardButton{n}"))
    for key in ("Found", "Seen"):
        count = g.get(key + "Count")
        g.run(ME + "Say", Box=g.get(key + "CountBox"), Words=concat(g, number(g, count), f" / {total}"))
        share = g.op("Divide_IntInt", A=g.op("Multiply_IntInt", A=count, B=100), B=total)
        g.run(ME + "Say", Box=g.get(key + "ShareBox"), Words=concat(g, number(g, share), " %"))
    g.run(ME + "ShowView", Index=0)


def keys(bp):
    """OnPreviewKeyDown: E, Escape and the pad's B go back; on a card the web's keys step (BinderPanel.key)."""
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)

    def pressed(h, *names):
        found = None
        for name in names:
            one = h.pure("KismetInputLibrary:EqualEqual_KeyKey", B=name, A=h.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent")))
            found = one if found is None else h.op("BooleanOR", A=found, B=one)
        return found
    # E opens the menu's choice and closes the book, so not while it is held (#2888)
    fresh = g.op("Not_PreBool", A=g.pure("KismetInputLibrary:InputEvent_IsRepeat", Input=pp.out(start, "InKeyEvent")))
    back = g.op("BooleanAND", A=fresh, B=pressed(g, "Escape", "Gamepad_FaceButton_Right", "E"))
    other = g.fork(g.branch(back), 450)
    g.run(ME + "Back")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    grid = other.fork(other.branch(other.op("EqualEqual_IntInt", A=other.get("View"), B=1)), 900)
    for call, pins, names in (("Step", {"By": 1}, ("Right", "D", "PageDown")), ("Step", {"By": -1}, ("Left", "A", "PageUp")),
                              ("OpenCard", {"Index": 0}, ("Home",)), ("OpenCard", {"Index": 9999}, ("End",))):
        rest = other.fork(other.branch(pressed(other, *names)), other.y + 450)
        other.run(ME + call, **pins)
        other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Handled"))
        other = rest
    for way in (other, grid):
        way.ret(ReturnValue=way.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))


def variables(save_class):
    texts, ints = pp.array(pp.STRING), pp.array(pp.INT)
    return {**dict.fromkeys(("SeenCount", "FoundCount", "FamilySeen", "FamilyFound", "View", "Selected", "PhotoAt", "Hits", "FirstAt", "BestAt"), pp.INT),
            **dict.fromkeys(("SeenList", "FoundList", "KeyList", "CardIds", "CardNumbers", "CardNames", "CardKinds", "CardFamilies", "CardInfos", "CardFacts",
                             "MonthNames"), texts),
            **dict.fromkeys(("CountList", "CardLevels", "ChainKittens", "ChainAdults"), ints),
            **dict.fromkeys(("CardArts", "CardPapers", "PhotoTextures", *(side + "ShownTextures" for side in SIDES)), pp.array(TEXTURE_REF)),
            **dict.fromkeys(("PhotoTimes", *(side + "ShownTimes" for side in SIDES)), pp.array(store.DATE)),
            "Loaded": pp.BP.get_object_reference_type(save_class), "PhotoName": pp.STRING, "PhotoFrom": WIDGET_REF, "Tiles": pp.array(WIDGET_REF)}


def defaults(cards, art):
    """The cards' own words and pictures, one element a card (five a card in CardInfos, two in CardFacts)."""
    return {"CardIds": [row["id"] for row in cards], "CardNumbers": [numbered(row) for row in cards], "CardNames": [row["name"] for row in cards],
            "CardKinds": [family_text(row) for row in cards], "CardFamilies": [row["family"] for row in cards],
            "CardLevels": [RARITIES.index(row["rarity"]) for row in cards], "CardInfos": [row["info"].get(key, "") for row in cards for key, _ in LABELS],
            "CardFacts": [fact for row in cards for fact in (row["facts"] + ["", ""])[:2]], "CardArts": [art[row["id"]] for row in cards],
            "CardPapers": [art[f"paper-{level}"] for level in range(len(RARITIES))], "ChainKittens": [chain(cards, row)[0] for row in cards],
            "ChainAdults": [chain(cards, row)[1] for row in cards], "MonthNames": list(MONTHS)}


def clicks(cards, album):
    """(button, function, inputs) of every button but the photos', which also hand over themselves."""
    return [("CloseButton", "Close", {}), *((f"CardButton{n}", "OpenCard", {"Index": n}) for n in range(len(cards))),
            ("DetailBack", "Back", {}), ("DetailPrev", "Step", {"By": -1}), ("DetailNext", "Step", {"By": 1}),
            *((f"{side}Link{k}", f"Open{side}{form}", {}) for side in SIDES for k, form in enumerate(("ChainKittens", "ChainAdults"))),
            *((f"{side}Thumb{k}", f"Open{side}Photo{k}", {}) for side in SIDES for k in range(album["maxPhotos"])),
            ("PhotoBack", "Back", {}), ("PhotoPrev", "StepPhoto", {"By": -1}), ("PhotoNext", "StepPhoto", {"By": 1})]


def photo_buttons(bp, album):
    for side in SIDES:
        for k in range(album["maxPhotos"]):
            g, _ = pp.function(bp, f"Open{side}Photo{k}")
            g.run(ME + f"Show{side}Photo", K=k, From=g.get(f"{side}Thumb{k}"))


def build_widget(save_class, entry, cards, album):
    strangers = [row["id"] for row in cards if row["family"] not in FAMILIES or row["rarity"] not in RARITIES or len(row["facts"]) < 2]
    if strangers:
        raise RuntimeError("The binder has no place for " + ", ".join(strangers))
    files, colours = art_files(cards)
    layout = hashlib.sha256(json.dumps([cards, album, colours], sort_keys=True).encode() + Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                            + Path(menu_dialog.__file__).read_bytes() + Path(look.__file__).read_bytes()).hexdigest()
    if pp.ASSETS.does_asset_exist(WIDGET) and pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(WIDGET), menu_dialog.TREE_TAG) != layout:
        # A source widget cannot be moved or removed without losing its variable: another layout or set of cards is made
        # anew. The menu refers to the class by its unchanged path.
        if not pp.ASSETS.delete_asset(WIDGET):
            raise RuntimeError("Could not replace the bestiary widget")
    art = {key: texture(file) for key, file in files.items()}
    bp = menu_dialog.opened(WIDGET, lambda made: tree(made, cards, album, art, colours), METHODS, layout, "build_bestiary.py")
    for name in [str(n) for n in pp.BP.list_graph_names(bp) if str(n).startswith("Open")]:
        pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, variables(save_class))
    functions(bp, save_class, entry, cards, album)
    photo_buttons(bp, album)
    pp.BP.compile_blueprint(bp)
    events = menu_dialog.construct(bp, clicks(cards, album))
    events.run(ME + "FitStage")
    events.run(ME + "OpenBook")
    events.run(UMG + "Widget:SetKeyboardFocus", events.get("CardButton0"))  # the web's focus('[data-act=entry]')
    keys(bp)
    pp.compiled(bp)
    chosen = u.get_default_object(bp.generated_class())
    for key, value in defaults(cards, art).items():
        chosen.set_editor_property(key, value)
    save(bp)
