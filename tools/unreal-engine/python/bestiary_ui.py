"""The Djurbok overlay opened by the normal start and pause menu.

#2668: as src/catbinder.js, a card opens its detail page (the card's information, "Dina möten" with Första mötet and the
counted actions, and "Mötesfoton": the card's album, newest first), and a photo opens large with its date, stepping
between the card's photos. Back (Escape, the pad's B) goes photo -> card -> all animals -> closed, as BinderPanel.back.
"""
import unreal as u

import bestiary_store as store
import player_parts as pp
from build_drawings import ensure_asset, save

WIDGET = "/Game/Lunden/Bestiary/WBP_LundenBestiary"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
ARRAY = "KismetArrayLibrary:"
INK = u.LinearColor(.10, .145, .105, 1)
CARD_WIDTH = 300  # three cards a row in CARDS_WIDTH, as the web's dex grid shows several tiles a row (Unreal layout)
CARD_TEXT = CARD_WIDTH - 2 * 12 - 2  # inside the card's padding
CARDS_WIDTH, CARDS_HEIGHT = 960, 470
LABELS = (("size", "Storlek"), ("weight", "Vikt"), ("where", "Plats"), ("when", "När"), ("likes", "Tycker om"))
WIDGET_REF = pp.BP.get_object_reference_type(u.Widget.static_class())
TEXT_REF = pp.BP.get_object_reference_type(u.TextBlock.static_class())
CONTENT_REF = pp.BP.get_object_reference_type(u.ContentWidget.static_class())
# src/catbinder.js actionNames: the counted play actions on a found card, in the web's order (#2667)
ACTION_NAMES = (("pet", "Klappningar"), ("hug", "Kramar"), ("feed", "Matningar"), ("catch", "Fångster"),
                ("scare", "Skrämningar"), ("greet", "Hälsningar"))
KEY_SEPARATOR = "|"  # build_bestiary.py ActionKeys: "<card id>|<action>"
# #2668: src/catbinder.js date(): toLocaleDateString('sv-SE', {year: 'numeric', month: 'short', day: 'numeric'})
MONTHS = ("jan.", "feb.", "mars", "apr.", "maj", "juni", "juli", "aug.", "sep.", "okt.", "nov.", "dec.")
THUMB = (160, 120)  # the album strip (Unreal layout; the web's strip shows the photos small in a row)
LARGE = (560, 420)  # a photo opened large, 4:3 as CAT_PHOTO_FRAME (Unreal layout, fits a 720-pixel-high window)
IMAGE_REF = pp.BP.get_object_reference_type(u.Image.static_class())
TEXTURE_REF = pp.BP.get_object_reference_type(u.Texture2D.static_class())


def card_details(row):
    """src/catbinder.js's open card: the information list and the first two facts."""
    lines = [f"{label}: {row['info'][key]}" for key, label in LABELS if row["info"].get(key)]
    return "\n".join(lines + row["facts"][:2])


def detail_text(row):
    """The detail page's information: src/catbinder.js card(): family · variant, the information list, two facts."""
    lines = [f"{row['family']} · {row['variant']}" if row["variant"] else row["family"], ""]
    lines += [f"{label}: {row['info'][key]}" for key, label in LABELS if row["info"].get(key)]
    return "\n".join(lines + [""] + row["facts"][:2])


def tree(bp, entry, photo, cards, album):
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

    def card(n, row):
        box = add(u.SizeBox, f"CardSize{n}", "CardsWrap")
        box.set_width_override(CARD_WIDTH)
        # #2668: the card opens its page (src/catbinder.js dex-tile button)
        press = add(u.Button, f"CardButton{n}", f"CardSize{n}")
        press.set_background_color(u.LinearColor(.93, .895, .80, 1))
        style = press.get_editor_property("widget_style")  # #2971: no grey rim: the card fills its button
        for side in ("normal_padding", "pressed_padding"):
            style.set_editor_property(side, u.Margin(0, 0, 0, 0))
        press.set_editor_property("widget_style", style)
        frame = add(u.Border, f"Card{n}", f"CardButton{n}")
        slot = frame.get_editor_property("slot")
        slot.set_padding(u.Margin(0, 0, 0, 0))
        slot.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_FILL)
        slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_FILL)
        frame.set_brush_color(u.LinearColor(.93, .895, .80, 1))
        frame.set_padding(u.Margin(12, 9, 12, 10))
        add(u.VerticalBox, f"CardBody{n}", f"Card{n}")
        padding(text(f"CardHead{n}", f"CardBody{n}", "", 13), bottom=2)
        for key, words, size, bold in (("CardName", "", 17, True), ("CardUnknown", "???", 17, True),
                                       ("CardSeen", "Sedd", 13, False), ("CardUnseen", "Oupptäckt", 13, False),
                                       ("CardInfo", "", 13, False)):
            padding(holder(f"{key}Box{n}", f"CardBody{n}"), bottom=4 if key in ("CardSeen", "CardUnseen") else 0)
            block = text(f"{key}{n}", f"{key}Box{n}", words, size, bold)
            if key == "CardInfo":
                # #2971: a fixed width, so the card asks for the wrapped height (auto wrap asked for too little: cut cards)
                block.set_editor_property("wrap_text_at", CARD_TEXT)

    def button(key, parent, words):
        add(u.Button, key, parent)
        text(key + "Text", key, words, 15, bold=True)
        return item(key)

    if u.EditorUtilityLibrary.find_source_widget_by_name(bp, "DetailHolder"):
        for n, row in enumerate(cards):
            item(f"CardHead{n}").set_text(u.Text(f"#{row['number']:03d} · {row['family']} · {row['rarity']}"))
            item(f"CardName{n}").set_text(u.Text(f"{row['name']} · {row['variant']}" if row["variant"] else row["name"]))
            item(f"CardInfo{n}").set_text(u.Text(card_details(row)))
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
    # #2666: the count and a card per watched variant in a scroll area.
    padding(holder("CountBox", "Body"), bottom=8)
    text("Count", "CountBox", "", 16)
    padding(holder("CardsHolder", "Body"), bottom=12)
    size = add(u.SizeBox, "CardsSize", "CardsHolder")
    size.set_width_override(CARDS_WIDTH)
    size.set_height_override(CARDS_HEIGHT)
    add(u.ScrollBox, "CardsScroll", "CardsSize")
    add(u.VerticalBox, "CardsColumn", "CardsScroll")
    wrap = add(u.WrapBox, "CardsWrap", "CardsColumn")
    wrap.set_editor_property("inner_slot_padding", u.Vector2D(10, 10))
    for n, row in enumerate(cards):
        card(n, row)

    # #2668: one card's page (src/catbinder.js renderDetail/card), in the same place as the cards.
    detail = holder("DetailHolder", "Body")
    padding(detail, bottom=12)
    detail.set_visibility(u.SlateVisibility.COLLAPSED)
    size = add(u.SizeBox, "DetailSize", "DetailHolder")
    size.set_width_override(CARDS_WIDTH)
    size.set_height_override(CARDS_HEIGHT)
    add(u.ScrollBox, "DetailScroll", "DetailSize")
    add(u.VerticalBox, "DetailBody", "DetailScroll")
    padding(add(u.HorizontalBox, "DetailNav", "DetailBody"), bottom=10)
    for key, words in (("DetailBack", "← Alla djur"), ("DetailPrev", "← Förra")):
        button(key, "DetailNav", words).get_editor_property("slot").set_padding(u.Margin(0, 0, 10, 0))
    holder("DetailPosBox", "DetailNav").get_editor_property("slot").set_padding(u.Margin(4, 6, 14, 0))
    text("DetailPos", "DetailPosBox", "", 15)
    button("DetailNext", "DetailNav", "Nästa →")
    # Text blocks are not Blueprint variables: the changing ones sit in holders (as #2666's CountBox).
    padding(holder("DetailHeadBox", "DetailBody"), bottom=2)
    text("DetailHead", "DetailHeadBox", "", 14)
    padding(holder("DetailNameBox", "DetailBody"), bottom=6)
    text("DetailName", "DetailNameBox", "", 23, bold=True)
    padding(holder("DetailInfoBox", "DetailBody"), bottom=10)
    text("DetailInfo", "DetailInfoBox", "", 14).set_editor_property("auto_wrap_text", True)
    padding(holder("DetailUnknown", "DetailBody"), bottom=8)
    text("DetailUnknownText", "DetailUnknown", "Du har inte sett den här varelsen ännu.", 15)
    holder("DetailKnown", "DetailBody")
    add(u.VerticalBox, "DetailKnownBody", "DetailKnown")
    padding(text("MeetingsHead", "DetailKnownBody", "Dina möten", 17, bold=True), bottom=2)
    padding(holder("StatsBox", "DetailKnownBody"), bottom=10)
    text("Stats", "StatsBox", "", 15)
    padding(text("PhotosHead", "DetailKnownBody", "Mötesfoton", 17, bold=True), bottom=4)
    padding(holder("NoPhotos", "DetailKnownBody"), bottom=4)
    text("NoPhotosText", "NoPhotos", "Inga mötesfoton ännu.", 15)
    add(u.HorizontalBox, "Thumbs", "DetailKnownBody")
    for k in range(album["maxPhotos"]):
        thumb = add(u.Button, f"Thumb{k}", "Thumbs")
        thumb.get_editor_property("slot").set_padding(u.Margin(0, 0, 10, 0))
        box = add(u.SizeBox, f"ThumbSize{k}", f"Thumb{k}")
        box.set_width_override(THUMB[0])
        box.set_height_override(THUMB[1])
        add(u.Image, f"ThumbImage{k}", f"ThumbSize{k}")

    # A photo opened large (BinderPanel.showPhoto), with the album's other photos a step away.
    view = holder("PhotoView", "Body")
    padding(view, bottom=12)
    view.set_visibility(u.SlateVisibility.COLLAPSED)
    add(u.VerticalBox, "PhotoBody", "PhotoView")
    large = add(u.SizeBox, "LargeSize", "PhotoBody")
    large.set_width_override(LARGE[0])
    large.set_height_override(LARGE[1])
    add(u.Image, "LargePhoto", "LargeSize")
    holder("PhotoCaptionBox", "PhotoBody").get_editor_property("slot").set_padding(u.Margin(0, 6, 0, 8))
    text("PhotoCaption", "PhotoCaptionBox", "", 15)
    add(u.HorizontalBox, "PhotoNav", "PhotoBody")
    for key, words in (("PhotoBack", "← Tillbaka"), ("PhotoPrev", "← Förra fotot"), ("PhotoNext", "Nästa foto →")):
        button(key, "PhotoNav", words).get_editor_property("slot").set_padding(u.Margin(0, 0, 10, 0))
    add(u.HorizontalBox, "Actions", "Body")
    add(u.Button, "CloseButton", "Actions")
    text("CloseText", "CloseButton", "Stäng", 16, bold=True)
    tree(bp, entry, photo, cards, album)


def concat(g, *parts):
    words = parts[0]
    for part in parts[1:]:
        words = g.pure("KismetStringLibrary:Concat_StrStr", A=words, B=part)
    return words


def say(g, key, words):
    """The text block in the holder `key` shows `words`."""
    block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))


def shown(g, key, on):
    g.run(UMG + "Widget:SetVisibility", g.get(key), InVisibility="Visible" if on else "Collapsed")


def bind(events, key, y, act):
    """The button's OnClicked runs `act(graph)` (the CloseButton pattern of #2347)."""
    button = events.get(key)
    action = next(str(c) for c in events.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
    before = {n.get_name() for n in events.g.list_all_nodes()}
    node = events.g.create_node_from_name(action, u.Vector2D(events.x, 0), [button])
    events.step(node)
    pp.link(button, pp.inp(node, "self"))
    handler, = [n for n in events.g.list_all_nodes()
                if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
    act(events.fork(pp.out(handler, "then"), y))
    pp.BP.compile_blueprint(events.bp)  # gives the new handler a unique name before the next one (as build_players.py)


def build_widget(save_class, entry, photo, cards, album):
    if pp.ASSETS.does_asset_exist(WIDGET):
        # A source widget cannot be moved or removed without losing its variable, so a book laid out for another set of
        # cards (or #2347's single page, or #2666's book without #2668's card page) is made anew. The menu refers to the
        # class by its unchanged path.
        old = pp.ASSETS.load_asset(WIDGET)
        find = u.EditorUtilityLibrary.find_source_widget_by_name
        if (not find(old, "DetailHolder") or find(old, f"CardSize{len(cards)}") or not find(old, f"CardSize{len(cards) - 1}")
                or find(old, f"Thumb{album['maxPhotos']}") or not find(old, f"Thumb{album['maxPhotos'] - 1}")
                # #2971: a button made before its card filled it keeps the old padding
                or find(old, "Card0").get_editor_property("slot").get_editor_property("horizontal_alignment")
                != u.HorizontalAlignment.H_ALIGN_FILL) \
                and not pp.ASSETS.delete_asset(WIDGET):
            raise RuntimeError("Could not replace the bestiary widget")
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp, entry, photo, cards, album)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for method in ("OnPreviewKeyDown", "OpenBook", "LoadBook", "ShowCard", "ActionText", "CardState", "DateText",
                   "FirstText", "StatsText", "Toggle", "ShowView", "ShowThumb", "ShowDetail", "Step", "ShowPhoto", "Back"):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    owner = save_class.get_path_name()
    pp.variables(bp, {"SeenCount": pp.INT, "FoundCount": pp.INT, "Words": pp.STRING,
                      # #2668
                      "Loaded": pp.BP.get_object_reference_type(save_class), "SeenList": pp.array(pp.STRING),
                      "FoundList": pp.array(pp.STRING), "KeyList": pp.array(pp.STRING), "CountList": pp.array(pp.INT),
                      "CardIds": pp.array(pp.STRING), "CardHeads": pp.array(pp.STRING), "CardNames": pp.array(pp.STRING),
                      "CardTexts": pp.array(pp.STRING), "MonthNames": pp.array(pp.STRING), "View": pp.INT,
                      "Selected": pp.INT, "PhotoAt": pp.INT, "Hits": pp.INT, "FirstAt": pp.INT, "BestAt": pp.INT,
                      "ShownTextures": pp.array(TEXTURE_REF), "ShownTimes": pp.array(store.DATE)})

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

    # One card: the name, Sedd and its information when seen, ??? and Oupptäckt when not (src/catbinder.js dex tiles).
    shown_pins = [(f"Known{i}", WIDGET_REF) for i in range(3)] + [(f"Unknown{i}", WIDGET_REF) for i in range(2)]
    g, p = pp.function(bp, "ShowCard", [("Seen", pp.BOOL)] + shown_pins)
    unseen = g.fork(g.branch(p["Seen"]), 500)
    for side, on, off in ((g, "Visible", "Collapsed"), (unseen, "Collapsed", "Visible")):
        for i in range(3):
            side.run(UMG + "Widget:SetVisibility", p[f"Known{i}"], InVisibility=on)
        for i in range(2):
            side.run(UMG + "Widget:SetVisibility", p[f"Unknown{i}"], InVisibility=off)
    g.set("SeenCount", g.op("Add_IntInt", A=g.get("SeenCount"), B=1))

    # #2667: a found card says Hittad and counts its actions (src/catbinder.js: "✓ Hittad", the "Dina möten" list).
    g, p = pp.function(bp, "ActionText", [("Id", pp.STRING), ("Action", pp.STRING), ("Label", pp.STRING),
                                          ("Keys", pp.array(pp.STRING)), ("Counts", pp.array(pp.INT)),
                                          ("Before", pp.STRING), ("After", pp.STRING)], [("Words", pp.STRING), ("Times", pp.INT)])
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=p["Id"], B=KEY_SEPARATOR),
                 B=p["Action"])
    at = g.pure(ARRAY + "Array_Find", TargetArray=p["Keys"], ItemToFind=key)
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=at, B=0)), 500).ret(Words="", Times=0)
    label = g.pure("KismetStringLibrary:Concat_StrStr", A=p["Before"], B=g.pure("KismetStringLibrary:Concat_StrStr", A=p["Label"], B=p["After"]))
    at = g.pure(ARRAY + "Array_Find", TargetArray=p["Keys"], ItemToFind=key)
    g.ret(Words=g.pure("KismetStringLibrary:Concat_StrStr", A=label,
                       B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.item(p["Counts"], at))),
          Times=g.item(p["Counts"], g.pure(ARRAY + "Array_Find", TargetArray=p["Keys"], ItemToFind=key)))

    g, p = pp.function(bp, "CardState", [("Box", CONTENT_REF), ("Id", pp.STRING), ("FoundIds", pp.array(pp.STRING)),
                                         ("Keys", pp.array(pp.STRING)), ("Counts", pp.array(pp.INT))])
    block = g.cast(g.pure(UMG + "ContentWidget:GetContent", p["Box"]), ["CastToTextBlock"], u.TextBlock.static_class())
    g.set("Words", "Sedd")
    seen = g.fork(g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=p["FoundIds"], ItemToFind=p["Id"])), 500)
    g.set("FoundCount", g.op("Add_IntInt", A=g.get("FoundCount"), B=1))
    g.set("Words", "Hittad")
    for action, name in ACTION_NAMES:
        part = g.node_of(ME + "ActionText", Id=p["Id"], Action=action, Label=name, Keys=p["Keys"], Counts=p["Counts"],
                         Before=" · ", After=": ")
        g.set("Words", g.pure("KismetStringLibrary:Concat_StrStr", A=g.get("Words"), B=pp.out(part, "Words")))
    for side in (g, seen):
        side.run(UMG + "TextBlock:SetText", block, InText=side.pure("KismetTextLibrary:Conv_StringToText", InString=side.get("Words")))

    # #2668: src/catbinder.js date(): "8 dec. 2026".
    g, p = pp.function(bp, "DateText", [("Time", store.DATE)], [("Words", pp.STRING)])
    parts = g.node_of("KismetMathLibrary:BreakDateTime", InDateTime=p["Time"])
    month = g.item(g.get("MonthNames"), g.op("Subtract_IntInt", A=pp.out(parts, "Month"), B=1))
    g.ret(Words=concat(g, g.pure("KismetStringLibrary:Conv_IntToString", InInt=pp.out(parts, "Day")), " ", month, " ",
                       g.pure("KismetStringLibrary:Conv_IntToString", InInt=pp.out(parts, "Year"))))

    # "Dina möten": Första mötet, Hittad (every counted action, as row.foundCount) and each action (catbinder.js).
    g, p = pp.function(bp, "FirstText", [("Id", pp.STRING)], [("Words", pp.STRING)])
    g.set("FirstAt", g.pure(ARRAY + "Array_Find", TargetArray=g.get("FirstIds", owner, g.get("Loaded")), ItemToFind=p["Id"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("FirstAt"), B=0)), 500).ret(Words="Inte ännu")
    when = g.node_of(ME + "DateText", Time=g.item(g.get("FirstTimes", owner, g.get("Loaded")), g.get("FirstAt")))
    g.ret(Words=pp.out(when, "Words"))

    g, p = pp.function(bp, "StatsText", [("Id", pp.STRING)], [("Words", pp.STRING)])
    first = g.node_of(ME + "FirstText", Id=p["Id"])
    g.set("Hits", 0)
    lines = None
    for action, name in ACTION_NAMES:
        part = g.node_of(ME + "ActionText", Id=p["Id"], Action=action, Label=name, Keys=g.get("KeyList"),
                         Counts=g.get("CountList"), Before="\n", After=": ")
        g.set("Hits", g.op("Add_IntInt", A=g.get("Hits"), B=pp.out(part, "Times")))
        lines = pp.out(part, "Words") if lines is None else concat(g, lines, pp.out(part, "Words"))
    words = concat(g, "Första mötet: ", pp.out(first, "Words"), "\nHittad: ",
                   g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("Hits")), lines)
    # #2355: catbinder.js "Längsta fångst: N cm" when the card has a measured catch
    g.set("BestAt", g.pure(ARRAY + "Array_Find", TargetArray=g.get("BestIds", owner, g.get("Loaded")), ItemToFind=p["Id"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("BestAt"), B=0)), g.y + 500).ret(Words=words)
    g.ret(Words=concat(g, words, "\nLängsta fångst: ", g.pure("KismetStringLibrary:Conv_IntToString",
                       InInt=g.item(g.get("BestCm", owner, g.get("Loaded")), g.get("BestAt"))), " cm"))

    # Shows or collapses a widget (both ways, so a caller's chain goes on).
    g, p = pp.function(bp, "Toggle", [("Target", WIDGET_REF), ("On", pp.BOOL)])
    other = g.fork(g.branch(p["On"]), 500)
    g.run(UMG + "Widget:SetVisibility", p["Target"], InVisibility="Visible")
    other.run(UMG + "Widget:SetVisibility", p["Target"], InVisibility="Collapsed")

    # Which of the cards, the card's page and a photo is shown (0, 1, 2).
    g, p = pp.function(bp, "ShowView", [("Index", pp.INT)])
    g.set("View", p["Index"])
    for key, index in (("CardsHolder", 0), ("DetailHolder", 1), ("PhotoView", 2)):
        g.run(ME + "Toggle", Target=g.get(key), On=g.op("EqualEqual_IntInt", A=g.get("View"), B=index))

    g, p = pp.function(bp, "ShowThumb", [("K", pp.INT), ("Box", WIDGET_REF), ("Picture", IMAGE_REF)])
    other = g.fork(g.branch(g.op("Less_IntInt", A=p["K"], B=g.pure(ARRAY + "Array_Length", TargetArray=g.get("ShownTextures")))), 500)
    g.run(UMG + "Image:SetBrushFromTexture", p["Picture"], Texture=g.item(g.get("ShownTextures"), p["K"]), bMatchSize=False)
    g.run(UMG + "Widget:SetVisibility", p["Box"], InVisibility="Visible")
    other.run(UMG + "Widget:SetVisibility", p["Box"], InVisibility="Collapsed")

    # One card's page: its information, "Dina möten" and its album, newest first (BinderPanel.detail / card()).
    g, p = pp.function(bp, "ShowDetail", [("Index", pp.INT)])
    total = len(cards)
    g.set("Selected", g.op("Clamp", Value=p["Index"], Min=0, Max=total - 1))
    ident = g.item(g.get("CardIds"), g.get("Selected"))
    say(g, "DetailPosBox", concat(g, g.pure("KismetStringLibrary:Conv_IntToString",
                                                 InInt=g.op("Add_IntInt", A=g.get("Selected"), B=1)), f" / {total}"))
    g.run(UMG + "Widget:SetIsEnabled", g.get("DetailPrev"), bInIsEnabled=g.op("Greater_IntInt", A=g.get("Selected"), B=0))
    g.run(UMG + "Widget:SetIsEnabled", g.get("DetailNext"), bInIsEnabled=g.op("Less_IntInt", A=g.get("Selected"), B=total - 1))
    say(g, "DetailHeadBox", g.item(g.get("CardHeads"), g.get("Selected")))
    for array in ("ShownTextures", "ShownTimes"):
        g.run(ARRAY + "Array_Clear", TargetArray=g.get(array))
    g.run(ME + "ShowView", Index=1)
    unseen = g.fork(g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=g.get("SeenList"),
                                    ItemToFind=g.item(g.get("CardIds"), g.get("Selected")))), 900)
    say(unseen, "DetailNameBox", "Oupptäckt")
    say(unseen, "DetailInfoBox", "")
    shown(unseen, "DetailKnown", False)
    shown(unseen, "DetailUnknown", True)
    say(g, "DetailNameBox", g.item(g.get("CardNames"), g.get("Selected")))
    say(g, "DetailInfoBox", g.item(g.get("CardTexts"), g.get("Selected")))
    shown(g, "DetailKnown", True)
    shown(g, "DetailUnknown", False)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Loaded")))
    stats = g.node_of(ME + "StatsText", Id=g.item(g.get("CardIds"), g.get("Selected")))
    say(g, "StatsBox", pp.out(stats, "Words"))
    each, index, done = g.loop(g.get("PhotoIds", owner, g.get("Loaded")))
    after = g.fork(done, 1300)
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=each, B=g.item(g.get("CardIds"), g.get("Selected"))))
    slot = g.item(g.get("PhotoSlots", owner, g.get("Loaded")), index)
    photo_save = g.cast(g.pure(store.GAME + "LoadGameFromSlot", SlotName=slot, UserIndex=0), ["CastToSaveGame"],
                        u.SaveGame.static_class(), save_class)
    texture = g.pure(store.RENDER + "ImportBufferAsTexture2D", Buffer=g.get("PhotoBytes", owner, photo_save))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=texture))
    g.run(ARRAY + "Array_Insert", TargetArray=g.get("ShownTextures"), NewItem=texture, Index=0)
    g.run(ARRAY + "Array_Insert", TargetArray=g.get("ShownTimes"), NewItem=g.item(g.get("PhotoTimes", owner, g.get("Loaded")), index),
          Index=0)
    g = after
    g.run(ME + "Toggle", Target=g.get("NoPhotos"),
          On=g.op("EqualEqual_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("ShownTextures")), B=0))
    for k in range(album["maxPhotos"]):
        g.run(ME + "ShowThumb", K=k, Box=g.get(f"Thumb{k}"), Picture=g.get(f"ThumbImage{k}"))

    g, p = pp.function(bp, "ShowPhoto", [("K", pp.INT)])
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get("ShownTextures"))
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["K"], B=0), B=g.op("Less_IntInt", A=p["K"], B=count)))
    g.set("PhotoAt", p["K"])
    g.run(UMG + "Image:SetBrushFromTexture", g.get("LargePhoto"), Texture=g.item(g.get("ShownTextures"), g.get("PhotoAt")), bMatchSize=False)
    when = g.node_of(ME + "DateText", Time=g.item(g.get("ShownTimes"), g.get("PhotoAt")))
    number = g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("Add_IntInt", A=g.get("PhotoAt"), B=1))
    of = g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.pure(ARRAY + "Array_Length", TargetArray=g.get("ShownTextures")))
    say(g, "PhotoCaptionBox", concat(g, g.item(g.get("CardNames"), g.get("Selected")), " · Mötesfoto ", number, " av ", of,
                                        " · ", pp.out(when, "Words")))
    g.run(UMG + "Widget:SetIsEnabled", g.get("PhotoPrev"), bInIsEnabled=g.op("Greater_IntInt", A=g.get("PhotoAt"), B=0))
    g.run(UMG + "Widget:SetIsEnabled", g.get("PhotoNext"), bInIsEnabled=g.op(
        "Less_IntInt", A=g.op("Add_IntInt", A=g.get("PhotoAt"), B=1),
        B=g.pure(ARRAY + "Array_Length", TargetArray=g.get("ShownTextures"))))
    g.run(ME + "ShowView", Index=2)
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("PhotoBack"))

    # BinderPanel.back(): a photo goes back to its card, a card to all animals; Escape on all animals closes the book.
    g, _ = pp.function(bp, "Back", outputs=[("Closed", pp.BOOL)])
    grid = g.fork(g.branch(g.op("EqualEqual_IntInt", A=g.get("View"), B=2)), 500)
    g.run(ME + "ShowView", Index=1)
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("DetailBack"))
    g.ret(Closed=False)
    close = grid.fork(grid.branch(grid.op("EqualEqual_IntInt", A=grid.get("View"), B=1)), 800)
    grid.run(ME + "ShowView", Index=0)
    grid.run(UMG + "Widget:SetKeyboardFocus", grid.get("CloseButton"))
    grid.ret(Closed=False)
    close.run(UMG + "Widget:RemoveFromParent")
    close.ret(Closed=True)

    g, _ = pp.function(bp, "OpenBook")
    for key, visibility in (("Undiscovered", "Visible"),):
        g.run(UMG + "Widget:SetVisibility", g.get(key), InVisibility=visibility)
    g.set("SeenCount", 0)
    g.set("FoundCount", 0)
    book = g.node_of(ME + "LoadBook")
    g.set("Loaded", pp.out(book, "Saved"))
    for var, pin in (("SeenList", "Ids"), ("FoundList", "FoundIds"), ("KeyList", "ActionKeys"), ("CountList", "ActionCounts")):
        g.set(var, pp.out(book, pin))
    ids = g.get("SeenList")
    g.run(ME + "ShowView", Index=0)
    for n, row in enumerate(cards):
        seen = g.pure(ARRAY + "Array_Contains", TargetArray=ids, ItemToFind=row["id"])
        g.run(ME + "ShowCard", Seen=seen, Known0=g.get(f"CardNameBox{n}"), Known1=g.get(f"CardSeenBox{n}"),
              Known2=g.get(f"CardInfoBox{n}"), Unknown0=g.get(f"CardUnknownBox{n}"), Unknown1=g.get(f"CardUnseenBox{n}"))
        g.run(ME + "CardState", Box=g.get(f"CardSeenBox{n}"), Id=row["id"], FoundIds=g.get("FoundList"),
              Keys=g.get("KeyList"), Counts=g.get("CountList"))
    words = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A="Sedda djur: ",
                   B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("SeenCount"))), B=f" av {len(cards)}")
    # src/catbinder.js counts both: Hittade and Sedda of all cards.
    words = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=words,
                   B=g.pure("KismetStringLibrary:Concat_StrStr", A=" · Hittade: ",
                            B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("FoundCount")))), B=f" av {len(cards)}")
    count = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("CountBox")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", count, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))
    g.branch(g.op("Greater_IntInt", A=g.get("SeenCount"), B=0))
    g.run(UMG + "Widget:SetVisibility", g.get("Undiscovered"), InVisibility="Collapsed")

    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventConstruct", "Construct", 0)
    y = 400
    bind(events, "CloseButton", y, lambda h: h.run(UMG + "Widget:RemoveFromParent"))
    for n in range(len(cards)):
        y += 200
        bind(events, f"CardButton{n}", y, lambda h, n=n: h.run(ME + "ShowDetail", Index=n))
    for k in range(album["maxPhotos"]):
        y += 200
        bind(events, f"Thumb{k}", y, lambda h, k=k: h.run(ME + "ShowPhoto", K=k))
    steps = (("DetailBack", lambda h: h.run(ME + "Back")),
             ("DetailPrev", lambda h: h.run(ME + "ShowDetail", Index=h.op("Subtract_IntInt", A=h.get("Selected"), B=1))),
             ("DetailNext", lambda h: h.run(ME + "ShowDetail", Index=h.op("Add_IntInt", A=h.get("Selected"), B=1))),
             ("PhotoBack", lambda h: h.run(ME + "Back")),
             ("PhotoPrev", lambda h: h.run(ME + "ShowPhoto", K=h.op("Subtract_IntInt", A=h.get("PhotoAt"), B=1))),
             ("PhotoNext", lambda h: h.run(ME + "ShowPhoto", K=h.op("Add_IntInt", A=h.get("PhotoAt"), B=1))))
    for key, act in steps:
        y += 200
        bind(events, key, y, act)
    events.run(UMG + "Widget:SetKeyboardFocus", events.get("CloseButton"))
    events.run(ME + "OpenBook")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent"))
    back = g.op("BooleanOR", A=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape"),
                B=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent")),
                         B="Gamepad_FaceButton_Right"))
    other = g.fork(g.branch(back), 450)
    g.run(ME + "Back")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("CardIds", [row["id"] for row in cards])
    defaults.set_editor_property("CardHeads", [f"#{row['number']:03d} · {row['family']} · {row['rarity']}" for row in cards])
    defaults.set_editor_property("CardNames", [row["name"] for row in cards])
    defaults.set_editor_property("CardTexts", [detail_text(row) for row in cards])
    defaults.set_editor_property("MonthNames", list(MONTHS))
    save(bp)
