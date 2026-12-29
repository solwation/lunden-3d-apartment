"""#2624: the player list in the menu, /Game/Lunden/Save/WBP_LundenPlayers (ui-extensions.json menuButtons row Players).

    run-python.ps1 tools/unreal-engine/python/build_players.py [--check | --force]

After the web's player list (src/leaderboard.js renderPlayers, src/playerprofiles.js): one row per player on this computer
(at most ROWS), the active one marked; a click on another one makes it active and restarts the map, so the save of that
player (name, look, place) is loaded; Ta bort removes a player after a second click (never the active one: the web reloads
to another player, here the list keeps the one playing); a name and Ny spelare make a new player and switch to it.
The list and the slots are BFL_LundenSave's (build_save.py). Build after build_save.py and before build_ui.py.
Logs LUNDEN_PLAYERS_OK.
"""
import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402

PATH = "/Game/Lunden/Save/WBP_LundenPlayers"
LIB = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
SPEC_TAG = "Lunden.SpecHash"
NOTE = "Bytet startar om spelet. Varje spelare väljer själv om möblerna ska synas. Ljudet delas."
ROWS = 8  # players shown (*guess*: the web lists every profile; a ninth is still kept and can be switched to after removal)
FUNCTIONS = ("Refresh", "Pick", "Remove", "AddPlayer", "Done", "Restart")
SPEC = hashlib.sha256((Path(__file__).read_bytes() + Path(pp.__file__).read_bytes()).replace(b"\r\n", b"\n")).hexdigest()
W = u.EditorUtilityLibrary


def tree(wbp):
    def add(cls, n, parent):
        widget = W.add_source_widget(wbp, cls, n, parent)
        return widget
    add(u.CanvasPanel, "Root", "")
    shade = add(u.Image, "Shade", "Root")
    slot = shade.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    shade.set_editor_property("color_and_opacity", u.LinearColor(0, 0, 0, 0.55))
    border = add(u.Border, "Card", "Root")
    border.set_editor_property("brush_color", u.LinearColor(1, 1, 1, 0.97))
    border.set_editor_property("padding", u.Margin(24, 20, 24, 20))
    slot = border.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0.5, 0.5), maximum=u.Vector2D(0.5, 0.5)))
    slot.set_alignment(u.Vector2D(0.5, 0.5))
    slot.set_auto_size(True)
    add(u.VerticalBox, "Panel", "Card")

    def text(name, parent, words, size=15, bold=False):
        t = add(u.TextBlock, name, parent)
        t.set_text(u.Text(words))
        font = t.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        t.set_editor_property("font", font)
        t.set_editor_property("color_and_opacity", u.SlateColor(u.LinearColor(0.08, 0.09, 0.11, 1)))
        return t

    text("Title", "Panel", "Spelare på den här datorn", 22, True).get_editor_property("slot").set_padding(u.Margin(0, 0, 0, 10))
    for i in range(ROWS):
        row = add(u.HorizontalBox, f"Row{i}", "Panel")
        row.get_editor_property("slot").set_padding(u.Margin(0, 2, 0, 2))
        pick = add(u.Button, f"BtnPick{i}", f"Row{i}")
        size = add(u.SizeBox, f"PickSize{i}", f"BtnPick{i}")
        size.set_width_override(300)
        text(f"PickLabel{i}", f"PickSize{i}", "")
        remove = add(u.Button, f"BtnRemove{i}", f"Row{i}")
        remove.get_editor_property("slot").set_padding(u.Margin(8, 0, 0, 0))
        text(f"RemoveLabel{i}", f"BtnRemove{i}", "Ta bort", 13)
    text("NewTitle", "Panel", "Ny spelare", 15, True).get_editor_property("slot").set_padding(u.Margin(0, 12, 0, 4))
    box = add(u.EditableTextBox, "NameBox", "Panel")
    box.set_editor_property("minimum_desired_width", 380.0)
    box.set_editor_property("hint_text", u.Text("Namn"))
    for name, words in (("BtnNew", "Skapa och byt till"), ("BtnClose", "Klar")):
        b = add(u.Button, name, "Panel")
        b.get_editor_property("slot").set_padding(u.Margin(0, 6, 0, 0))
        text(name + "Label", name, words)
    text("Note", "Panel", NOTE, 12).get_editor_property(
        "slot").set_padding(u.Margin(0, 10, 0, 0))


def build():
    fresh = not pp.ASSETS.does_asset_exist(PATH)
    folder, name = PATH.rsplit("/", 1)
    wbp = (u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory())
           if fresh else pp.ASSETS.load_asset(PATH))
    if fresh:
        tree(wbp)
    else:  # Python cannot clear a widget tree: an existing one is kept, its graphs rebuilt
        note = u.find_object(None, wbp.get_path_name() + ":WidgetTree.Note")
        if not note:
            raise RuntimeError("WBP_LundenPlayers: missing Note")
        note.set_text(u.Text(NOTE))
        events = pp.GRAPH.get_graph_editor_by_name(wbp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        for f in FUNCTIONS:
            if pp.BP.find_graph(wbp, f):
                pp.BP.remove_function_graph(wbp, f)
    pp.variables(wbp, {"Ids": pp.array(pp.STRING), "Active": pp.STRING, "Confirm": pp.INT})
    pp.BP.compile_blueprint(wbp)
    me = wbp.generated_class().get_path_name() + ":"

    def text_of(g, s):
        return g.pure("KismetTextLibrary:Conv_StringToText", InString=s)

    def inner(g, widget, cls):
        """The content of a content widget, cast (in the chain): text blocks are no variables, buttons are."""
        content = g.pure("/Script/UMG.ContentWidget:GetContent", target=widget)
        return g.cast(content, ["CastTo" + cls.__name__], cls.static_class())

    def label_of(g, button, sized=False):
        holder = g.get(button)
        if sized:
            holder = inner(g, holder, u.SizeBox)
        return inner(g, holder, u.TextBlock)

    # Refresh(): one row per player, the active one marked and without Ta bort
    g, _ = pp.function(wbp, "Refresh")
    lst = g.node_of(LIB + ":ListPlayers")
    g.set("Ids", pp.out(lst, "Ids"))
    g.set("Active", pp.out(lst, "Active"))
    names = pp.out(lst, "Names")
    for i in range(ROWS):
        count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Ids"))
        here = g.op("Less_IntInt", A=i, B=count)
        for part in (f"BtnPick{i}", f"BtnRemove{i}"):  # a row without a player: both buttons collapsed (panels are no variables)
            vis = g.call("/Script/UMG.Widget:SetVisibility")
            g.step(vis)
            pp.link(g.get(part), pp.inp(vis, "self"))
            sel = g.call("KismetMathLibrary:SelectInt")  # 0 Visible, 1 Collapsed (ESlateVisibility)
            pp.feed(sel, "A", 0)
            pp.feed(sel, "B", 1)
            pp.link(here, pp.inp(sel, "bPickA"))
            conv = g.call("KismetMathLibrary:Conv_IntToByte")
            pp.link(pp.out(sel, "ReturnValue"), pp.inp(conv, "InInt"))
            pp.link(pp.out(conv, "ReturnValue"), pp.inp(vis, "InVisibility"))
        skip = g.branch(here)
        ident = g.item(g.get("Ids"), i)
        nm = g.item(names, i)
        shown = g.op("SelectString", A="Anonym", B=nm, bPickA=g.pure("KismetStringLibrary:IsEmpty", InString=nm))
        me_now = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=ident, B=g.get("Active"))
        marked = g.op("SelectString", A=g.pure("KismetStringLibrary:Concat_StrStr", A=shown, B=" – spelar nu"), B=shown, bPickA=me_now)
        g.run("/Script/UMG.TextBlock:SetText", target=label_of(g, f"BtnPick{i}", sized=True), InText=text_of(g, marked))
        rem = g.call("/Script/UMG.Widget:SetVisibility")
        g.step(rem)
        pp.link(g.get(f"BtnRemove{i}"), pp.inp(rem, "self"))
        sel = g.call("KismetMathLibrary:SelectInt")  # the active player: Hidden (2) keeps the row's width
        pp.feed(sel, "A", 2)
        pp.feed(sel, "B", 0)
        pp.link(me_now, pp.inp(sel, "bPickA"))
        conv = g.call("KismetMathLibrary:Conv_IntToByte")
        pp.link(pp.out(sel, "ReturnValue"), pp.inp(conv, "InInt"))
        pp.link(pp.out(conv, "ReturnValue"), pp.inp(rem, "InVisibility"))
        asked = g.op("EqualEqual_IntInt", A=g.get("Confirm"), B=i)
        g.run("/Script/UMG.TextBlock:SetText", target=label_of(g, f"BtnRemove{i}"),
              InText=text_of(g, g.op("SelectString", A="Säker? Klicka igen", B="Ta bort", bPickA=asked)))
        merge = g.named("Utilities|FlowControl|Sequence")
        g.step(merge, exec_out="then_0")
        pp.link(skip, pp.inp(merge, "execute"))
    pp.BP.compile_blueprint(wbp)

    # Restart(): the map again, as the new active player (BPC_LundenSave restores that player's place)
    g, _ = pp.function(wbp, "Restart")
    g.run("GameplayStatics:SetGamePaused", bPaused=False)
    g.run("GameplayStatics:OpenLevel", LevelName=g.pure("KismetStringLibrary:Conv_StringToName",
                                                         InString=g.pure("GameplayStatics:GetCurrentLevelName", bRemovePrefixString=True)),
          bAbsolute=True, Options="")
    pp.BP.compile_blueprint(wbp)

    # Pick(Index): another player becomes the active one
    g, p = pp.function(wbp, "Pick", [("Index", pp.INT)])
    ident = g.item(g.get("Ids"), p["Index"])
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=ident, B=g.get("Active")))
    done = g.node_of(LIB + ":SelectPlayer", Id=g.item(g.get("Ids"), p["Index"]))
    g.branch(pp.out(done, "Done"))
    g.run(me + "Restart")

    # Remove(Index): a second click on the same row removes that player
    g, p = pp.function(wbp, "Remove", [("Index", pp.INT)])
    first = g.branch(g.op("EqualEqual_IntInt", A=g.get("Confirm"), B=p["Index"]))
    g.run(LIB + ":RemovePlayer", Id=g.item(g.get("Ids"), p["Index"]))
    g.set("Confirm", -1)
    g.run(me + "Refresh")
    h = g.fork(first, 600)
    h.set("Confirm", p["Index"])
    h.run(me + "Refresh")

    # AddPlayer(): a new player (an existing name, any case, is that player, as the web) and switch to it
    g, _ = pp.function(wbp, "AddPlayer")
    typed = g.pure("KismetStringLibrary:Trim", SourceString=g.pure("KismetStringLibrary:TrimTrailing", SourceString=g.pure(
        "KismetTextLibrary:Conv_TextToString", InText=g.pure("/Script/UMG.EditableTextBox:GetText", target=g.get("NameBox")))))
    named = g.op("SelectString", A="Anonym", B=typed, bPickA=g.pure("KismetStringLibrary:IsEmpty", InString=typed))
    made = g.node_of(LIB + ":CreatePlayer", Name=named)
    g.branch(g.pure(LIB + ":SelectPlayer", result="Done", Id=pp.out(made, "Id")))
    g.run(me + "Restart")

    g, _ = pp.function(wbp, "Done")
    g.run("/Script/UMG.Widget:RemoveFromParent")
    pp.BP.compile_blueprint(wbp)

    # Construct: the buttons, then the list
    ed = pp.GRAPH.get_graph_editor_by_name(wbp, "EventGraph")
    construct = pp.BP.add_event_override(wbp, "Construct", u.IntPoint(0, 0))
    if not construct:
        raise RuntimeError("WBP_LundenPlayers: no Construct event")
    cur, y = pp.BP.find_then_pin(construct), 400
    rows = [(f"BtnPick{i}", "Pick", i) for i in range(ROWS)] + [(f"BtnRemove{i}", "Remove", i) for i in range(ROWS)]
    rows += [("BtnNew", "AddPlayer", None), ("BtnClose", "Done", None)]
    for button, call, index in rows:
        widget = pp.out(ed.add_get_member_variable_node(button, ""), button)
        choices = [str(c) for c in ed.list_available_nodes([widget]) if str(c).endswith("|AssignOnClicked")]
        before = {nd.get_name() for nd in ed.list_all_nodes()}
        assign = ed.create_node_from_name(choices[0], u.Vector2D(0, 0), [widget]) if choices else None
        if not assign:
            raise RuntimeError("No AssignOnClicked for " + button)
        pp.link(cur, pp.BP.find_execute_pin(assign))
        cur = pp.BP.find_then_pin(assign)
        widget.try_create_connection(pp.inp(assign, "self"))
        handler = [nd for nd in ed.list_all_nodes() if nd.get_name() not in before and nd.get_class().get_name() == "K2Node_CustomEvent"]
        if len(handler) != 1:
            raise RuntimeError(f"AssignOnClicked for {button} made {len(handler)} events")
        pp.BP.set_node_pos(handler[0], u.IntPoint(0, y))
        c = ed.add_call_function_node(me + call)
        pp.BP.set_node_pos(c, u.IntPoint(300, y))
        pp.link(pp.BP.find_then_pin(handler[0]), pp.BP.find_execute_pin(c))
        if index is not None:
            pp.value(c, "Index", index)
        y += 200
        pp.BP.compile_blueprint(wbp)  # gives the new handler a unique name before the next one (as build_avatar_looks.py)
    pp.BP.compile_blueprint(wbp)
    setc = ed.add_set_member_variable_node("Confirm", "")
    pp.link(cur, pp.BP.find_execute_pin(setc))
    pp.value(setc, "Confirm", -1)
    # Rebuilding Construct clears the old focus node even when the menu style is unchanged.
    g = pp.Graph(ed, pp.BP.find_then_pin(setc), wbp)
    g.x, g.y = 4000, 0
    g.run(me + "Refresh")
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=g.get("BtnPick0"))
    pp.compiled(wbp)
    return wbp


def main(argv):
    exists = pp.ASSETS.does_asset_exist(PATH)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    if "--check" in argv:
        if stored != SPEC:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {SPEC[:16]})")
    elif stored == SPEC and "--force" not in argv:
        u.log(f"LUNDEN_PLAYERS {PATH}: unchanged, nothing saved")
    else:
        wbp = build()
        pp.ASSETS.set_metadata_tag(wbp, SPEC_TAG, SPEC)
        if not pp.ASSETS.save_loaded_asset(wbp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + PATH)
    u.log("LUNDEN_PLAYERS_OK")


main(sys.argv[1:])
