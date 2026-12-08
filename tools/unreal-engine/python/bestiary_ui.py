"""The Djurbok overlay opened by the normal start and pause menu."""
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
CARDS_WIDTH, CARDS_HEIGHT = 960, 470
LABELS = (("size", "Storlek"), ("weight", "Vikt"), ("where", "Plats"), ("when", "När"), ("likes", "Tycker om"))
WIDGET_REF = pp.BP.get_object_reference_type(u.Widget.static_class())
TEXT_REF = pp.BP.get_object_reference_type(u.TextBlock.static_class())
CONTENT_REF = pp.BP.get_object_reference_type(u.ContentWidget.static_class())
# src/catbinder.js actionNames: the counted play actions on a found card, in the web's order (#2667)
ACTION_NAMES = (("pet", "Klappningar"), ("hug", "Kramar"), ("feed", "Matningar"), ("catch", "Fångster"),
                ("scare", "Skrämningar"), ("greet", "Hälsningar"))
KEY_SEPARATOR = "|"  # build_bestiary.py ActionKeys: "<card id>|<action>"


def card_details(row):
    """src/catbinder.js's open card: the information list and the first two facts."""
    lines = [f"{label}: {row['info'][key]}" for key, label in LABELS if row["info"].get(key)]
    return "\n".join(lines + row["facts"][:2])


def tree(bp, entry, photo, cards):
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
    def card(n, row):
        box = add(u.SizeBox, f"CardSize{n}", "CardsWrap")
        box.set_width_override(CARD_WIDTH)
        frame = add(u.Border, f"Card{n}", f"CardSize{n}")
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
                block.set_editor_property("auto_wrap_text", True)

    if u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Pages"):
        for key, words in (("Catalogue", group), ("AnimalTitleText", title), ("AnimalName", entry["actorName"]),
                           ("Info", details), ("Facts", facts)):
            item(key).set_text(u.Text(words))
        item("PhotoFrame").set_width_override(photo["width"])
        item("PhotoFrame").set_height_override(photo["height"])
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
    # #2666: the count and a card per watched variant in a scroll area, with Kanel's photo page on top of it.
    padding(holder("CountBox", "Body"), bottom=8)
    text("Count", "CountBox", "", 16)
    size = add(u.SizeBox, "CardsSize", "Body")
    size.set_width_override(CARDS_WIDTH)
    size.set_height_override(CARDS_HEIGHT)
    padding(size, bottom=12)
    add(u.ScrollBox, "CardsScroll", "CardsSize")
    add(u.VerticalBox, "CardsColumn", "CardsScroll")
    padding(holder("Pages", "CardsColumn"), bottom=14)
    item("Pages").set_visibility(u.SlateVisibility.COLLAPSED)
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
    wrap = add(u.WrapBox, "CardsWrap", "CardsColumn")
    wrap.set_editor_property("inner_slot_padding", u.Vector2D(10, 10))
    for n, row in enumerate(cards):
        card(n, row)
    add(u.HorizontalBox, "Actions", "Body")
    button = add(u.Button, "CloseButton", "Actions")
    text("CloseText", "CloseButton", "Stäng", 16, bold=True)
    tree(bp, entry, photo, cards)


def build_widget(save_class, entry, photo, cards):
    if pp.ASSETS.does_asset_exist(WIDGET):
        # A source widget cannot be moved or removed without losing its variable, so a book laid out for another set of
        # cards (or #2347's single page) is made anew. The menu refers to the class by its unchanged path.
        old = pp.ASSETS.load_asset(WIDGET)
        find = u.EditorUtilityLibrary.find_source_widget_by_name
        if (not find(old, "CardsWrap") or find(old, f"CardSize{len(cards)}") or not find(old, f"CardSize{len(cards) - 1}")) \
                and not pp.ASSETS.delete_asset(WIDGET):
            raise RuntimeError("Could not replace the bestiary widget")
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp, entry, photo, cards)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for method in ("OnPreviewKeyDown", "OpenBook", "LoadBook", "ShowCard", "ActionText", "CardState"):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    pp.variables(bp, {"SeenCount": pp.INT, "FoundCount": pp.INT, "Words": pp.STRING})
    owner = save_class.get_path_name()

    # The active profile's collection: card ids (with #2347's Kanel-only SeenEntry) and Kanel's photo.
    g, _ = pp.function(bp, "LoadBook", outputs=[("Ids", pp.array(pp.STRING)), ("Photo", store.BYTES), ("Found", pp.BOOL),
                                                ("FoundIds", pp.array(pp.STRING)), ("ActionKeys", pp.array(pp.STRING)),
                                                ("ActionCounts", pp.array(pp.INT))])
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
    g.ret(Ids=ids, Photo=g.get("PhotoBytes", owner, saved), Found=True, **found)
    found = {key: done.get(key, owner, saved) for key in ("FoundIds", "ActionKeys", "ActionCounts")}
    done.ret(Ids=done.get("SeenIds", owner, saved), Photo=done.get("PhotoBytes", owner, saved), Found=True, **found)

    # One card: the name, Sedd and its information when seen, ??? and Oupptäckt when not (src/catbinder.js dex tiles).
    shown = [(f"Known{i}", WIDGET_REF) for i in range(3)] + [(f"Unknown{i}", WIDGET_REF) for i in range(2)]
    g, p = pp.function(bp, "ShowCard", [("Seen", pp.BOOL)] + shown)
    unseen = g.fork(g.branch(p["Seen"]), 500)
    for side, on, off in ((g, "Visible", "Collapsed"), (unseen, "Collapsed", "Visible")):
        for i in range(3):
            side.run(UMG + "Widget:SetVisibility", p[f"Known{i}"], InVisibility=on)
        for i in range(2):
            side.run(UMG + "Widget:SetVisibility", p[f"Unknown{i}"], InVisibility=off)
    g.set("SeenCount", g.op("Add_IntInt", A=g.get("SeenCount"), B=1))

    # #2667: a found card says Hittad and counts its actions (src/catbinder.js: "✓ Hittad", the "Dina möten" list).
    g, p = pp.function(bp, "ActionText", [("Id", pp.STRING), ("Action", pp.STRING), ("Label", pp.STRING),
                                          ("Keys", pp.array(pp.STRING)), ("Counts", pp.array(pp.INT))], [("Words", pp.STRING)])
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=p["Id"], B=KEY_SEPARATOR),
                 B=p["Action"])
    at = g.pure(ARRAY + "Array_Find", TargetArray=p["Keys"], ItemToFind=key)
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=at, B=0)), 500).ret(Words="")
    label = g.pure("KismetStringLibrary:Concat_StrStr", A=" · ", B=g.pure("KismetStringLibrary:Concat_StrStr", A=p["Label"], B=": "))
    at = g.pure(ARRAY + "Array_Find", TargetArray=p["Keys"], ItemToFind=key)
    g.ret(Words=g.pure("KismetStringLibrary:Concat_StrStr", A=label,
                       B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.item(p["Counts"], at))))

    g, p = pp.function(bp, "CardState", [("Box", CONTENT_REF), ("Id", pp.STRING), ("FoundIds", pp.array(pp.STRING)),
                                         ("Keys", pp.array(pp.STRING)), ("Counts", pp.array(pp.INT))])
    block = g.cast(g.pure(UMG + "ContentWidget:GetContent", p["Box"]), ["CastToTextBlock"], u.TextBlock.static_class())
    g.set("Words", "Sedd")
    seen = g.fork(g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=p["FoundIds"], ItemToFind=p["Id"])), 500)
    g.set("FoundCount", g.op("Add_IntInt", A=g.get("FoundCount"), B=1))
    g.set("Words", "Hittad")
    for action, name in ACTION_NAMES:
        part = g.node_of(ME + "ActionText", Id=p["Id"], Action=action, Label=name, Keys=p["Keys"], Counts=p["Counts"])
        g.set("Words", g.pure("KismetStringLibrary:Concat_StrStr", A=g.get("Words"), B=pp.out(part, "Words")))
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=g.get("Words")))
    seen.run(UMG + "TextBlock:SetText", block, InText=seen.pure("KismetTextLibrary:Conv_StringToText", InString=seen.get("Words")))

    g, _ = pp.function(bp, "OpenBook")
    for key, visibility in (("Undiscovered", "Visible"), ("Pages", "Collapsed"), ("PhotoSize", "Collapsed")):
        g.run(UMG + "Widget:SetVisibility", g.get(key), InVisibility=visibility)
    g.set("SeenCount", 0)
    g.set("FoundCount", 0)
    book = g.node_of(ME + "LoadBook")
    ids = pp.out(book, "Ids")
    for n, row in enumerate(cards):
        seen = g.pure(ARRAY + "Array_Contains", TargetArray=ids, ItemToFind=row["id"])
        g.run(ME + "ShowCard", Seen=seen, Known0=g.get(f"CardNameBox{n}"), Known1=g.get(f"CardSeenBox{n}"),
              Known2=g.get(f"CardInfoBox{n}"), Unknown0=g.get(f"CardUnknownBox{n}"), Unknown1=g.get(f"CardUnseenBox{n}"))
        g.run(ME + "CardState", Box=g.get(f"CardSeenBox{n}"), Id=row["id"], FoundIds=pp.out(book, "FoundIds"),
              Keys=pp.out(book, "ActionKeys"), Counts=pp.out(book, "ActionCounts"))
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
    g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=ids, ItemToFind=entry["id"]))
    g.run(UMG + "Widget:SetVisibility", g.get("Pages"), InVisibility="Visible")
    buffer = pp.out(book, "Photo")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=buffer), B=0))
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
