"""#2677: the BIO's film dialog (index.html #cinema-player, src/cinemaplayer.js search/choose) as stock UMG.

The widget only asks: a search, a suggestion or a picked result puts a request packet in `Request`, which
BP_LundenCinema (build_cinema.py) sends to the launcher's CinemaBridge and answers through ShowResults / SetStatus.
Playback, pause, seek and control (Spela, Pausa, 10 s, Stäng av) are #2678's and not offered here.
#3222: "Titta i webbläsaren" opens the approved film on YouTube in the player's own browser at the room's time position
(`watch?v=<id>&t=<s>s`), since the screen keeps only the film's picture (#3020: no web view in the stock runtime). The
actor gives the film each tick (SetFilm; an empty id while no approved film is shown turns the button off).
"""

import unreal as u

import menu_look
import player_parts as pp
from build_drawings import ensure_asset, save
from build_network import join

FOLDER = "/Game/Lunden/Generated/Cinema"
WIDGET = FOLDER + "/WBP_LundenCinema"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
RESULTS = 8          # cloudflare/youtubesearch.js maxResults
TREE_VERSION = "5"  # #3005: use the menu input style for QueryBox, including when focused
TREE_TAG = "Lunden.CinemaTree"
WHITE = u.LinearColor(1, 1, 1, 1)
METHODS = ("Begin", "End", "Ask", "Submit", "Suggest", "Pick", "SetStatus", "SetTitle", "ShowSlot", "ShowResults", "SetControls",
           "SetFilm", "OpenBrowser", "OnPreviewKeyDown")
# #2678: the controller's buttons (index.html #cinema-player: Spela, Pausa, 10 s back, 10 s ahead, Stäng av) and their requests
CONTROLS = (("PlayButton", "Spela", "play"), ("PauseButton", "Pausa", "pause"), ("BackButton", "‹ 10 s", "back"),
            ("AheadButton", "10 s ›", "ahead"), ("OffButton", "Stäng av", "stop"))
BROWSER = "Titta i webbläsaren"                     # #3222
WATCH = "https://www.youtube.com/watch?v="          # unreal/Launcher/CinemaBridge.cs watch link


def rgb(hex_value, alpha=1.0):
    def linear(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return u.LinearColor(linear((hex_value >> 16) & 255), linear((hex_value >> 8) & 255), linear(hex_value & 255), alpha)


def tree(bp, suggestions):
    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create cinema widget " + key)
        return widget

    def pad(widget, left=0, top=0, right=0, bottom=0):
        widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))

    def text(key, parent, words, size, bold=False, live=False, wrap=False, ellipsis=False):
        if live:
            holder = add(u.InvalidationBox, key, parent)
            holder.set_editor_property("can_cache", False)
            parent, key = key, key + "Text"
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=WHITE))
        if wrap:
            block.set_editor_property("auto_wrap_text", True)
        if ellipsis:
            block.set_editor_property("text_overflow_policy", u.TextOverflowPolicy.ELLIPSIS)
            block.set_editor_property("clipping", u.WidgetClipping.CLIP_TO_BOUNDS)
        return holder if live else block

    def button(key, parent, words):
        b = add(u.Button, key, parent)
        b.set_editor_property("background_color", rgb(0xdfe6ea))
        label = text(key + "Text", key, words, 15, bold=True)
        label.set_editor_property("color_and_opacity", u.SlateColor(specified_color=rgb(0x14212c)))
        return b

    add(u.CanvasPanel, "Root")
    dim = add(u.Image, "Dim", "Root")
    slot = dim.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    dim.set_color_and_opacity(u.LinearColor(0, 0, 0, .78))            # .cinema-player::backdrop
    card = add(u.Border, "Card", "Root")
    slot = card.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, .5))
    slot.set_auto_size(True)
    card.set_brush_color(rgb(0x14212c))                                 # .cinema-player background
    card.set_padding(u.Margin(14, 12, 14, 12))
    size = add(u.SizeBox, "CardSize", "Card")
    size.set_width_override(880)
    add(u.VerticalBox, "Body", "CardSize")
    add(u.HorizontalBox, "Header", "Body")
    title = text("Title", "Header", "Bion", 20, bold=True, live=True)
    title.get_editor_property("slot").set_size(u.SlateChildSize(value=1.0, size_rule=u.SlateSizeRule.FILL))
    button("CloseButton", "Header", "Tillbaka till rummet")
    pad(text("Label", "Body", "Vad vill du se?", 15), top=10, bottom=4)
    add(u.HorizontalBox, "SearchRow", "Body")
    query = add(u.EditableTextBox, "QueryBox", "SearchRow")
    font = query.get_editor_property("widget_style").get_editor_property("text_style").get_editor_property("font")
    font.set_editor_property("size", 15)
    menu_look.typing_look(query, font, (10, 6, 10, 6))
    query.set_editor_property("hint_text", u.Text("Sök efter film eller kanal"))
    query.get_editor_property("slot").set_size(u.SlateChildSize(value=1.0, size_rule=u.SlateSizeRule.FILL))
    pad(button("SearchButton", "SearchRow", "Sök"), left=8)
    pad(add(u.HorizontalBox, "Suggestions", "Body"), top=10)
    for i, row in enumerate(suggestions):
        pad(button(f"Suggest{i}", "Suggestions", row["label"]), right=6)
    pad(text("ResultsTitle", "Body", "Förslag för filmkvällen", 17, bold=True, live=True), top=12, bottom=8)
    wrap = add(u.WrapBox, "Results", "Body")
    wrap.set_editor_property("inner_slot_padding", u.Vector2D(10, 10))
    for i in range(RESULTS):
        b = add(u.Button, f"Result{i}", "Results")
        b.set_editor_property("background_color", rgb(0x263b4b))       # .cinema-result
        b.set_visibility(u.SlateVisibility.COLLAPSED)
        box = add(u.SizeBox, f"Result{i}Size", f"Result{i}")
        box.set_width_override(196)
        box.set_height_override(168)
        add(u.VerticalBox, f"Result{i}Column", f"Result{i}Size")
        frame = add(u.SizeBox, f"Result{i}Frame", f"Result{i}Column")
        frame.set_height_override(110)                                  # 16:9 of the card's width
        add(u.Image, f"Result{i}Picture", f"Result{i}Frame")
        # #3005: use just the space below the thumbnail. A long result in
        # #2677 continued into the next row and over the dialog status.
        caption = text(f"Result{i}Caption", f"Result{i}Column", "", 12, live=True, wrap=True, ellipsis=True)
        pad(caption, top=4)
        caption.get_editor_property("slot").set_size(u.SlateChildSize(value=1.0, size_rule=u.SlateSizeRule.FILL))
        caption.set_editor_property("clipping", u.WidgetClipping.CLIP_TO_BOUNDS)
    pad(text("Status", "Body", "Välj en YouTube-film som får bäddas in.", 15, live=True, wrap=True), top=10)
    pad(add(u.HorizontalBox, "Controls", "Body"), top=8)
    for key, words, _ in CONTROLS:
        control = button(key, "Controls", words)
        pad(control, right=6)
        control.set_is_enabled(False)
    browser = button("BrowserButton", "Controls", BROWSER)
    pad(browser, left=12)
    browser.set_is_enabled(False)


def say(g, key, words):
    block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))


def owner(g):
    return g.pure(UMG + "Widget:GetOwningPlayer")


def functions(bp, suggestions):
    g, _ = pp.function(bp, "Begin")
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=owner(g), InWidgetToFocus=g.get("QueryBox"),
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", owner(g))
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("QueryBox"))

    g, _ = pp.function(bp, "End")
    g.set("Open", False)
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=owner(g), bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", owner(g))
    g.run(UMG + "Widget:RemoveFromParent")

    g, p = pp.function(bp, "SetStatus", [("Words", pp.STRING)])
    say(g, "Status", p["Words"])

    # #3016: the home TVs open this dialog with their own title (TVMedia: h2 = TV_MEDIA.screens[].name)
    g, p = pp.function(bp, "SetTitle", [("Words", pp.STRING)])
    say(g, "Title", p["Words"])

    g, p = pp.function(bp, "Ask", [("Packet", pp.STRING), ("Heading", pp.STRING), ("Words", pp.STRING)])
    g.set("Request", p["Packet"])
    say(g, "ResultsTitle", p["Heading"])
    g.run(ME + "SetStatus", Words=p["Words"])

    # src/cinemaplayer.js search(): a typed text is a search (the launcher answers a link or an id with the film itself)
    g, _ = pp.function(bp, "Submit")
    words = g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure(UMG + "EditableTextBox:GetText", g.get("QueryBox")))
    g.run(ME + "Ask", Packet=join(g, ["search\t", words]), Heading="Sökresultat", Words="Söker på YouTube…")

    g, p = pp.function(bp, "Suggest", [("Query", pp.STRING)])
    g.run(UMG + "EditableTextBox:SetText", g.get("QueryBox"), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Query"]))
    g.run(ME + "Ask", Packet=join(g, ["search\t", p["Query"]]), Heading="Sökresultat", Words="Söker på YouTube…")

    # choose(): the film is chosen and the dialog closes (the screen then shows it, or why it cannot)
    g, p = pp.function(bp, "Pick", [("Index", pp.INT)])
    ids = g.get("ResultIds")
    g.branch(g.op("Less_IntInt", A=p["Index"], B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=ids)))
    chosen = g.item(ids, p["Index"])
    g.branch(g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=chosen)))
    g.set("Request", join(g, ["film\t", chosen]))
    g.run(ME + "End")

    button_ref = pp.BP.get_object_reference_type(u.Button.static_class())
    image_ref = pp.BP.get_object_reference_type(u.Image.static_class())
    holder_ref = pp.BP.get_object_reference_type(u.InvalidationBox.static_class())
    g, p = pp.function(bp, "ShowSlot", [("Slot", button_ref), ("Picture", image_ref), ("Caption", holder_ref),
                                        ("Shown", pp.BOOL), ("Words", pp.STRING), ("Thumb", pp.STRING)])
    hidden = g.branch(p["Shown"])
    g.fork(hidden, 500).run(UMG + "Widget:SetVisibility", p["Slot"], InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", p["Slot"], InVisibility="Visible")
    block = g.cast(g.pure(UMG + "ContentWidget:GetContent", p["Caption"]), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Words"]))
    blank = g.branch(g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=p["Thumb"])))
    g.fork(blank, 800).run(UMG + "Widget:SetVisibility", p["Picture"], InVisibility="Hidden")
    texture = g.pure("KismetRenderingLibrary:ImportFileAsTexture2D", Filename=p["Thumb"])
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=texture))
    g.fork(missing, 1100).run(UMG + "Widget:SetVisibility", p["Picture"], InVisibility="Hidden")
    g.run(UMG + "Image:SetBrushFromTexture", p["Picture"], Texture=texture, bMatchSize=False)
    g.run(UMG + "Widget:SetVisibility", p["Picture"], InVisibility="Visible")

    # SetControls(On): the buttons work only for the controller of a film (CinemaPlayer.controls)
    g, p = pp.function(bp, "SetControls", [("On", pp.BOOL)])
    for key, _, _ in CONTROLS:
        g.run(UMG + "Widget:SetIsEnabled", g.get(key), bInIsEnabled=p["On"])

    # #3222: SetFilm(Id, Position): the approved film on the screen and the room's time position now (Id "" = none)
    g, p = pp.function(bp, "SetFilm", [("Id", pp.STRING), ("Position", pp.REAL)])
    g.set("FilmId", p["Id"])
    g.set("FilmPosition", p["Position"])
    g.run(UMG + "Widget:SetIsEnabled", g.get("BrowserButton"), bInIsEnabled=g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=p["Id"])))

    # OpenBrowser(): the film on YouTube at that position in the player's browser (LastLink is what a test reads)
    g, _ = pp.function(bp, "OpenBrowser")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=g.get("FilmId"))))
    at = g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("FTrunc", A=g.op("FMax", A=g.get("FilmPosition"), B=0)))
    g.set("LastLink", join(g, [WATCH, g.get("FilmId"), "&t=", at, "s"]))
    g.branch(g.op("Not_PreBool", A=g.get("NoBrowser")))
    g.run("KismetSystemLibrary:LaunchURL", URL=g.get("LastLink"))

    # the actor pads the arrays to RESULTS entries, so no index is ever read out of range
    string_array = pp.array(pp.STRING)
    g, p = pp.function(bp, "ShowResults", [("Words", pp.STRING), ("Count", pp.INT), ("Ids", string_array),
                                           ("Captions", string_array), ("Thumbs", string_array)])
    g.set("ResultIds", p["Ids"])
    g.run(ME + "SetStatus", Words=p["Words"])
    for i in range(RESULTS):
        g.run(ME + "ShowSlot", Slot=g.get(f"Result{i}"), Picture=g.get(f"Result{i}Picture"), Caption=g.get(f"Result{i}Caption"),
              Shown=g.op("Less_IntInt", A=i, B=p["Count"]), Words=g.item(p["Captions"], i), Thumb=g.item(p["Thumbs"], i))


def bind(events, key, y, act):
    button = events.get(key)
    action = next(str(c) for c in events.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
    before = {n.get_name() for n in events.g.list_all_nodes()}
    node = events.g.create_node_from_name(action, u.Vector2D(events.x, 0), [button])
    events.step(node)
    pp.link(button, pp.inp(node, "self"))
    handler, = [n for n in events.g.list_all_nodes()
                if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
    act(events.fork(pp.out(handler, "then"), y))
    pp.BP.compile_blueprint(events.bp)


def events(bp, suggestions):
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    y = 600
    bind(g, "CloseButton", y, lambda h: h.run(ME + "End"))
    bind(g, "SearchButton", y + 300, lambda h: h.run(ME + "Submit"))
    for i, row in enumerate(suggestions):
        bind(g, f"Suggest{i}", y + 600 + 300 * i, lambda h, q=row["query"]: h.run(ME + "Suggest", Query=q))
    for i in range(RESULTS):
        bind(g, f"Result{i}", y + 1800 + 300 * i, lambda h, n=i: h.run(ME + "Pick", Index=n))
    for i, (key, _, request) in enumerate(CONTROLS):
        bind(g, key, y + 4400 + 300 * i, lambda h, r=request: h.set("Request", r))
    bind(g, "BrowserButton", y + 6000, lambda h: h.run(ME + "OpenBrowser"))
    g.set("Open", True)
    g.run(ME + "Begin")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 450)
    g.run(ME + "End")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    rest = other.fork(other.branch(other.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Enter")), 900)
    other.run(ME + "Submit")
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    rest.ret(ReturnValue=rest.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))


def build(suggestions):
    fresh = not pp.ASSETS.does_asset_exist(WIDGET)
    signature = TREE_VERSION + "|" + "|".join(r["label"] + "=" + r["query"] for r in suggestions)
    if not fresh and pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(WIDGET), TREE_TAG) != signature:
        # a source widget cannot be removed without losing its variable: an older tree is made anew
        pp.ASSETS.delete_asset(WIDGET)
        fresh = True
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if fresh:
        tree(bp, suggestions)
    else:
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in reversed(METHODS):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, {"Request": pp.STRING, "ResultIds": pp.array(pp.STRING), "Open": pp.BOOL,
                      "FilmId": pp.STRING, "FilmPosition": pp.REAL, "LastLink": pp.STRING, "NoBrowser": pp.BOOL})
    pp.BP.set_blueprint_variable_instance_editable(bp, "NoBrowser", True)  # (the PIE test turns the browser off)
    functions(bp, suggestions)
    events(bp, suggestions)
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, TREE_TAG, signature)
    save(bp)
    return bp.generated_class()
