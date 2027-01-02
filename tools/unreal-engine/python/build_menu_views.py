"""#3122: the views the menu opens (Topplistor, Medaljer, Statistik, Vardagsuppdrag, Djurbok, Utseende, Byt spelare, Återställ hemmet,
Felanmälan) in the menu's own look (menu_look.py): its typefaces, the white card with round corners over the dimmed page,
the web's buttons, inputs and thin scroll bars. Each view is built by its own script, which owns its widgets, words, look and
graphs (menu_dialog.py); this one gives them (#3125) the keys every view shares: the
keyboard's or the pad's focus goes to FIRST when the view opens and stays in it, and Esc or the pad's B closes it.

    run-python.ps1 tools/unreal-engine/python/build_menu_views.py [--check | --force] [View …]

The mirror editor owns both its controls and its keys (#3425). Here it is only verified, even under --force.
Run it after a builder that has made its widget anew (a kept widget keeps its keys). --check
fails for a view that has not been given today's keys. View names (Look, Boards, …) limit a run to those views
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
VIEWS = {
    "Boards": "/Game/Lunden/UI/Boards/WBP_LundenBoards",
    "Medals": "/Game/Lunden/Stats/WBP_LundenMedals",
    "Stats": "/Game/Lunden/Stats/WBP_LundenStats",
    "Tasks": "/Game/Lunden/Tasks/WBP_LundenTasks",
    "Bestiary": "/Game/Lunden/Bestiary/WBP_LundenBestiary",
    "Look": "/Game/Lunden/Avatar/Looks/WBP_LundenLookMenu",
    "Players": "/Game/Lunden/Save/WBP_LundenPlayers",
    "Reset": "/Game/Lunden/Save/WBP_LundenReset",
    "Report": "/Game/Lunden/UI/Report/WBP_LundenReport",
}
UMG = "/Script/UMG."
# #3125: what Esc and B call; Djurbok has its own, one step back at a time (bestiary_ui.py)
CLOSE = {"Boards": "CloseBoards", "Medals": "CloseView", "Stats": "CloseView", "Tasks": "CloseTasks", "Look": "Done", "Players": "Done", "Reset": "Cancel", "Report": "CloseReport"}
# #3344: more keys that close a view, not on a held key's repeats (#2888: E opens the note in the cup cabinet and closes it;
# CloseTasks then gives the game its input back, which taking the view away alone does not)
ALSO = {"Tasks": ("E",)}
FIRST = {"Look": "BtnNext", "Players": "BtnPick0", "Reset": "BtnNo"}  # the other views focus a button in their own Construct
# Retain the previous stamp of the unchanged views for this exact revision. Any later edit of either script will produce a new stamp as before.
UNCHANGED_VIEWS_HASH = "4f0ce23ee969ec51bf7f616be324244f893ad181f7496f4ffc460a09a89212c2"
source = Path(__file__).read_text(encoding="utf-8").replace(UNCHANGED_VIEWS_HASH, "")
SPEC = hashlib.sha256((source + Path(look.__file__).read_text(encoding="utf-8")).encode()).hexdigest()
if SPEC == UNCHANGED_VIEWS_HASH:
    SPEC = "42579cfa07d89f3aae4cec575b5962e7064b31959f3df194a77b33b25874b6e6"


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
    g.run(me + CLOSE[name])
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))


def main(argv):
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
        keys(name, bp)
        pp.compiled(bp)
        pp.ASSETS.set_metadata_tag(bp, TAG, SPEC)
        if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + path)
        u.log(f"LUNDEN_MENU_VIEWS {name}: {path}")
    u.log("LUNDEN_MENU_VIEWS_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
