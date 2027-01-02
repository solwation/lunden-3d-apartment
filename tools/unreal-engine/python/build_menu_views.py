"""#3122: the views the menu opens (Topplistor, Statistik, Vardagsuppdrag, Djurbok, Utseende, Byt spelare, Återställ hemmet,
Felanmälan) in the menu's own look (menu_look.py): its typefaces, the white card with round corners over the dimmed page,
the web's buttons, inputs and thin scroll bars. Each view is built by its own script, which owns its widgets, words and
graphs; this one gives the existing widgets their colours, fonts and brushes, and (#3125) the keys every view shares: the
keyboard's or the pad's focus goes to FIRST when the view opens and stays in it, and Esc or the pad's B closes it.

    run-python.ps1 tools/unreal-engine/python/build_menu_views.py [--check | --force] [View …]

Players and Reset are the web's dialogs (menu_dialog.py): their builders give them their look, and only the keys come from here.
The mirror editor owns both its controls and its keys (#3425). Here it is only verified, even under --force.
Run it after build_menu_fonts.py and after a builder that has made its widget anew (a kept widget keeps its look). --check
fails for a view that has not been given today's look. View names (Look, Boards, …) limit a run to those views
(#2348). Logs LUNDEN_MENU_VIEWS_OK.
"""
import hashlib
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import menu_look as look  # noqa: E402
import player_parts as pp  # noqa: E402

TAG = "Lunden.MenuLook"
PAPER = {"Tasks": "#fffdf0", "Bestiary": "#fffcf0"}  # the web's own papers (src/tasks.js, src/catbinder.js); else white
VIEWS = {
    "Boards": "/Game/Lunden/UI/Boards/WBP_LundenBoards",
    "Stats": "/Game/Lunden/Stats/WBP_LundenStats",
    "Tasks": "/Game/Lunden/Tasks/WBP_LundenTasks",
    "Bestiary": "/Game/Lunden/Bestiary/WBP_LundenBestiary",
    "Look": "/Game/Lunden/Avatar/Looks/WBP_LundenLookMenu",
    "Players": "/Game/Lunden/Save/WBP_LundenPlayers",
    "Reset": "/Game/Lunden/Save/WBP_LundenReset",
    "Report": "/Game/Lunden/UI/Report/WBP_LundenReport",
}
UMG = "/Script/UMG."
# #3125: what Esc and B call (None: take the view away); Djurbok has its own, one step back at a time (bestiary_ui.py)
CLOSE = {"Boards": "CloseBoards", "Stats": None, "Tasks": "CloseTasks", "Look": "Done", "Players": "Done", "Reset": "Cancel", "Report": "CloseReport"}
# #3344: more keys that close a view, not on a held key's repeats (#2888: E opens the note in the cup cabinet and closes it;
# CloseTasks then gives the game its input back, which taking the view away alone does not)
ALSO = {"Tasks": ("E",)}
FIRST = {"Look": "BtnNext", "Players": "BtnPick0", "Reset": "BtnNo"}  # the other views focus a button in their own Construct
OWN = ("Players", "Reset")  # dressed by their own builders
MAIN = ("BtnApply", "LoginButton", "SendButton")  # .card .go: what the view is opened to do
# Look (#3425), Players and Reset (#3122) got builders of their own. Retain the previous stamp of the unchanged views for this exact
# revision. Any later edit of either script will produce a new stamp as before.
UNCHANGED_VIEWS_HASH = "b5bc18a95f7e193681b3deee8c317a22296b928eb7285f49771ea82f29f1408d"
source = Path(__file__).read_text(encoding="utf-8").replace(UNCHANGED_VIEWS_HASH, "")
SPEC = hashlib.sha256((source + Path(look.__file__).read_text(encoding="utf-8")).encode()).hexdigest()
if SPEC == UNCHANGED_VIEWS_HASH:
    SPEC = "42579cfa07d89f3aae4cec575b5962e7064b31959f3df194a77b33b25874b6e6"


def widgets(top):
    """`top` and everything in it."""
    yield top
    if isinstance(top, u.PanelWidget):
        for child in top.get_all_children():
            yield from widgets(child)


def colours(main):
    if main:
        return look.button_style(look.box_brush(look.ACCENT, 11), look.box_brush(look.css("#0e5f7f"), 11), look.box_brush(look.css("#0b4c66"), 11))
    edge = look.css("#b0c6d3")
    return look.button_style(look.box_brush(look.css("#f0f4f7"), 11, look.css("#c8d6df"), 1.5), look.box_brush(look.css("#e2ecf2"), 11, edge, 1.5),
                             look.box_brush(look.css("#d4e3eb"), 11, edge, 1.5))


def font(fonts, old, bold):
    """The same size in the menu's typeface."""
    info = u.SlateFontInfo()
    info.set_editor_property("font_object", fonts["bold" if bold else "regular"])
    info.set_editor_property("typeface_font_name", "Default")
    info.set_editor_property("size", old.get_editor_property("size"))
    return info


def dress(name, bp, fonts):
    find = lambda key: u.EditorUtilityLibrary.find_source_widget_by_name(bp, key)  # noqa: E731
    white_words = set()
    for widget in list(widgets(find("Root"))):
        key = widget.get_name()
        if isinstance(widget, u.Image) and key in ("Dim", "Shade"):
            widget.set_editor_property("brush", look.box_brush(look.css("#14232d", 0.7)))  # #settings-dialog's veil
            widget.set_editor_property("color_and_opacity", look.WHITE)
        elif isinstance(widget, u.Button):
            if key.startswith("CardButton"):
                continue  # the animal cards have their own paper
            picture = key.startswith("Thumb")
            main = key in MAIN
            widget.set_editor_property("widget_style", colours(main))
            widget.set_editor_property("background_color", look.WHITE)
            widget.set_cursor(u.MouseCursor.HAND)
            for child in widget.get_all_children():
                child.get_editor_property("slot").set_padding(u.Margin(*((4,) * 4 if picture else (18, 9, 18, 10))))
                if main:
                    white_words.add(child.get_name())
        elif isinstance(widget, u.Border) and key == "Card":
            widget.set_editor_property("background", look.box_brush(look.css(PAPER.get(name, "#ffffff")), 15))
            widget.set_editor_property("brush_color", look.WHITE)
            widget.set_editor_property("padding", u.Margin(36, 32, 36, 32))
        elif isinstance(widget, u.ScrollBox):
            look.scroll_look(widget)
        elif isinstance(widget, (u.EditableTextBox, u.MultiLineEditableTextBox)):
            style = widget.get_editor_property("widget_style").get_editor_property("text_style").get_editor_property("font")
            style.set_editor_property("size", 15)
            look.typing_look(widget, font(fonts, style, False))
            if isinstance(widget, u.EditableTextBox):
                widget.set_editor_property("clear_keyboard_focus_on_commit", False)  # #3125: Enter keeps the keys in the view
        elif isinstance(widget, u.TextBlock):
            old = widget.get_editor_property("font")
            bold = str(old.get_editor_property("typeface_font_name")) == "Bold" or old.get_editor_property("font_object") == fonts["bold"]
            if name == "Boards" and key.endswith("Title") and key != "Title":
                old.set_editor_property("size", 15)  # (two headings side by side in fixed columns)
            widget.set_editor_property("font", font(fonts, old, bold or key in white_words))
            widget.set_editor_property("color_and_opacity", look.slate(look.WHITE if key in white_words else look.INK))


def calls(graph, words):
    """The graph's call nodes titled `words` (Set Keyboard Focus)."""
    title = lambda n: "".join(str(pp.BP.get_node_title(n)).partition("\n")[0].lower().split())  # noqa: E731
    return [n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_CallFunction" and title(n) == words.lower()]


def keyed(name, bp):
    """Whether the view still has its keys (a builder run anew drops the focus from its Construct)."""
    if name not in CLOSE:
        return True
    return bool(pp.BP.find_graph(bp, "OnPreviewKeyDown")) and bool(calls(pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph"), "SetKeyboardFocus"))


def keys(name, bp):
    """#3125: the focus in the view from its first frame, kept there; Esc and B close it."""
    if name not in CLOSE:
        return
    me = bp.generated_class().get_path_name() + ":"
    root = u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root")
    for way in ("UP", "DOWN", "LEFT", "RIGHT", "NEXT", "PREVIOUS"):
        root.set_navigation_rule_base(getattr(u.UINavigation, way), u.UINavigationRule.STOP)
    events = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    if not calls(events, "SetKeyboardFocus"):
        starts = [n for n in events.list_all_nodes() if n.get_class().get_name() == "K2Node_Event" and "construct" in str(pp.BP.get_node_title(n)).lower()]
        start, = [n for n in starts if pp.BP.find_then_pin(n).list_connected_pins()]  # (a new widget's unused events stand there too)
        last = start
        while linked := pp.BP.find_then_pin(last).list_connected_pins():
            last = linked[0].get_owning_node()
        g = pp.Graph(events, pp.BP.find_then_pin(last), bp)
        g.x, g.y = 4000, 0
        g.run(UMG + "Widget:SetKeyboardFocus", target=g.get(FIRST[name]))
    graph = pp.BP.find_graph(bp, "OnPreviewKeyDown") or pp.BP.add_function_override(bp, "OnPreviewKeyDown")
    editor = pp.GRAPH.get_graph_editor(graph)
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    pressed = lambda key: g.pure("KismetInputLibrary:EqualEqual_KeyKey", B=key, A=g.pure(  # noqa: E731
        "KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent")))
    close = g.op("BooleanOR", A=pressed("Escape"), B=pressed("Gamepad_FaceButton_Right"))
    if name in ALSO:
        for key in ALSO[name]:
            close = g.op("BooleanOR", A=close, B=pressed(key))
        first = g.op("Not_PreBool", A=g.pure("KismetInputLibrary:InputEvent_IsRepeat", Input=pp.out(start, "InKeyEvent")))
        close = g.op("BooleanAND", A=close, B=first)
    other = g.fork(g.branch(close), 450)
    g.run(me + CLOSE[name] if CLOSE[name] else UMG + "Widget:RemoveFromParent")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))


def main(argv):
    fonts = None
    only = [a for a in argv if not a.startswith("--")]  # #2348: view names (VIEWS' keys) limit the run to those views
    for name, path in VIEWS.items():
        if only and name not in only:
            continue
        bp = pp.ASSETS.load_asset(path)
        if not bp:
            raise RuntimeError(path + " is missing: run its builder first")
        if name == "Look":
            if not keyed(name, bp) or not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "EditorPreview"):
                raise RuntimeError(f"{path} lacks the editor or its keys: run build_avatar_looks.py --choices-only")
            u.log("LUNDEN_MENU_VIEWS Look: full-screen editor, verified")
            continue
        stored = pp.ASSETS.get_metadata_tag(bp, TAG)
        if "--check" in argv:
            if stored != SPEC or not keyed(name, bp):
                raise RuntimeError(f"{path} has not been given this look: run build_menu_views.py (stored {stored[:16]}, want {SPEC[:16]})")
            continue
        if stored == SPEC and keyed(name, bp) and "--force" not in argv:
            u.log(f"LUNDEN_MENU_VIEWS {name}: unchanged, nothing saved")
            continue
        if name not in OWN:
            fonts = fonts or {face: look.font_asset(face, look.FACES[face]) for face in ("regular", "bold")}
            dress(name, bp, fonts)
        keys(name, bp)
        pp.compiled(bp)
        pp.ASSETS.set_metadata_tag(bp, TAG, SPEC)
        if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + path)
        u.log(f"LUNDEN_MENU_VIEWS {name}: {path}")
    u.log("LUNDEN_MENU_VIEWS_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
