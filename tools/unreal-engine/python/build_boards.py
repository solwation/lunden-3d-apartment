"""Topplistor (WBP_LundenBoards, #2343): the web's #leaderboard-dialog, opened by the menu's "Topplistor" (ui-extensions.json).

The card, its words and sizes are index.html's (menu_dialog.py, #3122): a picker with every list of the web (Totalpoäng first), and up
to ten rows with the player's face (#2836, build_board_portraits.py), name, day and value; the own row stands out. The lists, their
titles and every word in them come ready from the launcher (BoardLists.cs) through its string table (boards_bridge.py), asked for when
the view opens, as the web does. The chosen list is kept while the map is open (on the one BP_LundenPortraits).

Deviations: the web keeps the chosen list between visits and groups the picker under Flest, Medaljer and Först, which the stock combo
box cannot; the lists come in that order. The titles have no emoji (the font lacks them).

    run-python.ps1 tools/unreal-engine/python/build_boards.py [--fresh | --check | --force]

Build after build_board_portraits.py, and build_menu_views.py (the keys) after it. The tree cannot be changed in place: a new LAYOUT
needs `--fresh` and then a run without it. Logs LUNDEN_BOARDS_WIDGET_OK.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boards_bridge as bridge  # noqa: E402
import build_board_portraits as portraits  # noqa: E402
import menu_dialog  # noqa: E402
import menu_look as look  # noqa: E402
import menu_portraits  # noqa: E402
import player_parts as pp  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_network_peers import local_value, split  # noqa: E402
from scooter_ride import slate_literal  # noqa: E402

WIDGET = "/Game/Lunden/UI/Boards/WBP_LundenBoards"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
COMBO = UMG + "ComboBoxString:"
TEXT = "KismetStringLibrary:"
SPEC_TAG = "Lunden.SpecHash"
LAYOUT = "3122"  # a new value makes the widget tree anew
KICKER, TITLE, NOTE = "TOPPLISTAN", "Bästa resultaten", "Resultat uppnådda av besökare i lägenheten."
FIRST_LIST = "Totalpoäng"  # shown before the launcher has answered
ROWS = 10  # src/config.js LEADERBOARD.show, cloudflare/boards.js TOP
FACE = 22  # .lb-face, CSS px
LIST_MOST, LIST_SHARE = 340, 0.6  # .lb-scroll max-height: min(340px, 60vh)
OWN = "#126d91"  # ol.lb li.me
WORDS = {"failed": "Topplistor kunde inte hämtas.", "offline": "Topplistor är inte tillgängliga offline.", "waiting": "Hämtar listan…"}
FUNCTIONS = ("ShowBoards", "FillPicker", "ChooseList", "ShowList", "ShowLines", "FillRow", "CloseBoards", "FitStage", "Rig", *bridge.FUNCTIONS)
PARTS = ("Row", "Face", "Name", "Day", "Value")
SPEC = menu_dialog.spec(__file__, bridge.__file__, portraits.__file__, menu_portraits.__file__)


def tree(wbp):
    d = menu_dialog.Dialog(wbp)
    body = d.card(KICKER, TITLE)
    d.paragraph(body, NOTE, 12)
    line = d.row(d.box(body, height=40))
    d.text(line, "Lista", 14, face="semibold", v=look.CENTER_V, pad=(0, 0, 10, 0))
    combo = d.add(u.ComboBoxString, "Picker", line, fill=1)
    closed = [look.box_brush(look.css(fill), 1, look.css("#767676"), 1) for fill in ("#ffffff", "#f7f9fa", "#eef3f5")]
    d.combo_look(combo, 14, look.button_style(*closed, text=look.css("#000000")))
    combo.set_editor_property("default_options", [FIRST_LIST])
    combo.set_editor_property("selected_option", FIRST_LIST)
    d.text(body, "", 12, look.css(look_through("#24373f", 0.75)), line=1.4, wrap=True, box="Hint", pad=(0, 12, 0, 3))
    d.holder("ListHolder", d.box(body, name="ListSize", pad=(0, 16, 0, 20)))
    box = d.add(u.ScrollBox, "List", "ListHolder")
    look.scroll_look(box)
    box.set_editor_property("allow_overscroll", False)
    rows = d.column("List")
    for i in range(ROWS):
        line = d.row(d.holder(f"Row{i}", rows, pad=(0, 2, 0, 3)))
        d.image(d.box(line, FACE, FACE, pad=(0, 0, 8, 0)), look.box_brush(look.CLEAR), f"Face{i}", h=look.H.H_ALIGN_FILL, v=look.V.V_ALIGN_FILL)
        d.text(line, "", 13, box=f"Name{i}", v=look.CENTER_V)
        d.text(line, "", 11, look.css(look_through("#24373f", 0.65)), box=f"Day{i}", fill=1, v=look.CENTER_V, pad=(8, 1, 0, 0))
        d.text(line, "", 13, face="bold", box=f"Value{i}", v=look.CENTER_V, pad=(10, 0, 0, 0))


def look_through(colour, alpha):
    """`colour` at `alpha` on the white card."""
    return "#" + "".join(f"{round(255 + (int(colour[i:i + 2], 16) - 255) * alpha):02x}" for i in (1, 3, 5))


def variables():
    font = pp.BP.get_struct_type(u.SlateFontInfo.static_struct())
    return {**bridge.VARIABLES, "Filling": pp.BOOL, "FontRow": font, "FontOwn": font}


def styles(wbp):
    """An own row is bold, as the web's li.me."""
    d = menu_dialog.Dialog(wbp)
    default = u.get_default_object(wbp.generated_class())
    default.set_editor_property("FontRow", d.font("regular", 13))
    default.set_editor_property("FontOwn", d.font("bold", 13))


def functions(wbp):
    entry = lambda g, key: g.pure(bridge.TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key=key)  # noqa: E731
    words = lambda g, s: g.pure("KismetTextLibrary:Conv_StringToText", InString=s)  # noqa: E731
    size = lambda g, array: g.pure("KismetArrayLibrary:Array_Length", TargetArray=array)  # noqa: E731
    some = lambda g, s: g.op("Not_PreBool", A=g.pure(TEXT + "IsEmpty", InString=s))  # noqa: E731
    portraits.rig_function(wbp)

    # FillRow(Row, Face, Name, Day, Value, Line): one line of a list, "1. name\tday\tvalue\tlook\tmine", or only words
    holder = pp.BP.get_object_reference_type(u.InvalidationBox.static_class())
    kinds = {**dict.fromkeys(PARTS, holder), "Face": pp.BP.get_object_reference_type(u.Image.static_class())}
    g, p = pp.function(wbp, "FillRow", [*kinds.items(), ("Line", pp.STRING)])
    parts = local_value(g, "Parts", pp.array(pp.STRING), split(g, p["Line"], "\t"))
    g.run("KismetArrayLibrary:Array_Resize", TargetArray=parts, Size=5)
    own = g.pure(TEXT + "EqualEqual_StrStr", A=g.item(parts, 4), B="1")
    block = {key: g.cast(g.pure(UMG + "ContentWidget:GetContent", target=p[key]), ["CastToTextBlock"], u.TextBlock.static_class())
             for key in ("Name", "Day", "Value")}
    for i, key in enumerate(("Name", "Day", "Value")):
        g.run(UMG + "TextBlock:SetText", target=block[key], InText=words(g, g.item(parts, i)))
    plain = g.fork(g.branch(own), 800)
    for way, colour, font in ((g, look.css(OWN), "FontOwn"), (plain, look.INK, "FontRow")):
        for key in ("Name", "Value"):
            way.run(UMG + "TextBlock:SetColorAndOpacity", target=block[key], InColorAndOpacity=slate_literal(colour))
        way.run(UMG + "TextBlock:SetFont", target=block["Name"], InFontInfo=way.get(font))
    both = g.named("Utilities|FlowControl|Sequence")
    g.step(both, exec_out="then_0")
    pp.link(plain.exec, pp.inp(both, "execute"))
    look_code = g.item(parts, 3)
    menu_dialog.show(g, p["Face"], some(g, look_code), 3, 1)
    g.branch(some(g, look_code))
    menu_portraits.material(g, p["Face"])
    portraits.draw(g, p["Face"], look_code, ME + "Rig")

    # ShowLines(Text): the rows of a list, or one row of words
    g, p = pp.function(wbp, "ShowLines", [("Text", pp.STRING)])
    lines = local_value(g, "Lines", pp.array(pp.STRING), split(g, p["Text"], "\n"))
    for i in range(ROWS):
        here = g.op("Less_IntInt", A=i, B=size(g, lines))
        menu_dialog.show(g, g.get(f"Row{i}"), here, 0, 1)
    for i in range(ROWS):  # (the chain ends at the first row past the list: nothing is read outside the array)
        g.branch(g.op("Less_IntInt", A=i, B=size(g, lines)))
        g.run(ME + "FillRow", Line=g.item(lines, i), **{part: g.get(f"{part}{i}") for part in PARTS})
    pp.BP.compile_blueprint(wbp)

    # ShowList(): the chosen list and its hint (src/boards.js render)
    def chosen(g):
        """The launcher's menu row of the picker's choice: [id, title, hint]."""
        menu = local_value(g, "Menu", pp.array(pp.STRING), split(g, entry(g, "Boards"), "\n"))
        at = g.pure(COMBO + "GetSelectedIndex", target=g.get("Picker"))
        g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=at, B=0), B=g.op("Less_IntInt", A=at, B=size(g, menu))))
        parts = local_value(g, "Parts", pp.array(pp.STRING), split(g, g.item(menu, at), "\t"))
        g.run("KismetArrayLibrary:Array_Resize", TargetArray=parts, Size=3)
        return parts
    g, _ = pp.function(wbp, "ShowList")
    parts = chosen(g)
    hint = g.item(parts, 2)
    g.run(UMG + "TextBlock:SetText", target=menu_dialog.label(g, "Hint"), InText=words(g, hint))
    menu_dialog.show(g, g.get("Hint"), some(g, hint), 3, 1)
    g.run(ME + "ShowLines", Text=entry(g, g.pure(TEXT + "Concat_StrStr", A="Board.", B=g.item(parts, 0))))

    # ChooseList(): the picker's On Selection Changed, also sent while FillPicker fills it
    g, _ = pp.function(wbp, "ChooseList")
    g.branch(g.op("Not_PreBool", A=g.get("Filling")))
    g.set("List", g.item(chosen(g), 0), portraits.RIG_CLASS, g.pure(ME + "Rig", result="Rig"))
    g.run(ME + "ShowList")

    # FillPicker(): the lists' titles, and the one that was chosen last
    g, _ = pp.function(wbp, "FillPicker")
    g.set("Filling", True)
    g.run(COMBO + "ClearOptions", target=g.get("Picker"))
    menu = local_value(g, "Menu", pp.array(pp.STRING), split(g, entry(g, "Boards"), "\n"))
    last = local_value(g, "Last", pp.STRING, g.get("List", portraits.RIG_CLASS, g.pure(ME + "Rig", result="Rig")))
    row, index, done = g.loop(menu)
    fields = split(g, row, "\t")
    g.run(COMBO + "AddOption", target=g.get("Picker"), Option=g.item(fields, 1))
    g.branch(g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=index, B=0), B=g.pure(TEXT + "EqualEqual_StrStr", A=g.item(fields, 0), B=last)))
    g.run(COMBO + "SetSelectedIndex", target=g.get("Picker"), Index=index)
    g = g.fork(done, 900)
    g.set("Filling", False)
    pp.BP.compile_blueprint(wbp)

    # ShowBoards(Status, Tasks, Medals): what the bridge calls with words while it waits or fails, and without them when the lists are
    # there. Tasks and Medals are the start menu's; a launcher older than the lists has nothing for this view.
    g, p = pp.function(wbp, "ShowBoards", [(key, pp.STRING) for key in ("Status", "Tasks", "Medals")])
    there = g.op("BooleanAND", A=g.pure(TEXT + "IsEmpty", InString=p["Status"]), B=some(g, entry(g, "Boards")))
    status = g.fork(g.branch(there), 700)
    status.run(ME + "ShowLines", Text=status.op("SelectString", A=WORDS["failed"], B=p["Status"], bPickA=status.pure(TEXT + "IsEmpty", InString=p["Status"])))
    g.run(ME + "FillPicker")
    g.run(ME + "ShowList")
    pp.BP.compile_blueprint(wbp)
    bridge.bridge_functions(wbp, ME, WORDS)

    g, _ = pp.function(wbp, "CloseBoards")
    g.run(UMG + "Widget:RemoveFromParent")

    def list_height(g, high):
        box = g.cast(g.pure(UMG + "Widget:GetParent", target=g.get("ListHolder")), ["CastToSizeBox"], u.SizeBox.static_class())
        g.run(UMG + "SizeBox:SetMaxDesiredHeight", target=box,
              InMaxDesiredHeight=g.op("FMin", A=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=LIST_MOST), B=g.op("Multiply_DoubleDouble", A=high, B=LIST_SHARE)))
    menu_dialog.fit_stage(wbp, list_height)


def build():
    bp = menu_dialog.opened(WIDGET, tree, FUNCTIONS, LAYOUT, "build_boards.py")
    pp.variables(bp, variables())
    pp.BP.compile_blueprint(bp)
    functions(bp)
    g = menu_dialog.construct(bp, [("BtnCross", "CloseBoards", {})], changed=("Picker", "ChooseList"))
    g.run(ME + "FitStage")
    g.run(UMG + "Widget:SetKeyboardFocus", target=g.get("BtnCross"))
    g.run(ME + "RequestBoards")
    pp.event(g, bp, "AddEvent|EventTick", "Tick", 1500)
    g.run(ME + "PollBoards")
    pp.compiled(bp)
    table = ensure_asset(bridge.TABLE_ASSET, u.StringTable, u.StringTableFactory())
    save(table)
    bridge.use_table(bp)
    styles(bp)
    return bp


def main(argv):
    if "--fresh" in argv:
        menu_dialog.remove(WIDGET)
        u.log("LUNDEN_BOARDS_WIDGET_OK fresh: run build_boards.py again")
        return
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(WIDGET), SPEC_TAG) if pp.ASSETS.does_asset_exist(WIDGET) else ""
    if "--check" in argv:
        if stored != SPEC:
            raise RuntimeError(f"{WIDGET} is not built from these inputs (stored {stored[:16]}, want {SPEC[:16]})")
    elif stored != SPEC or "--force" in argv:
        bp = build()
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, SPEC)
        save(bp)
    u.log("LUNDEN_BOARDS_WIDGET_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
