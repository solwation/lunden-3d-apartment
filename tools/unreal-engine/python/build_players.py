"""#2624: the player list in the menu, /Game/Lunden/Save/WBP_LundenPlayers (ui-extensions.json menuButtons row Players).

    run-python.ps1 tools/unreal-engine/python/build_players.py [--check | --force | --fresh]

After the web's #player-dialog (index.html, src/leaderboard.js openDialog('new') and renderPlayers, src/playerprofiles.js):
one row per player on this computer (at most ROWS) with the whole figure and the name, "(du)" after the active one; a click
on another one makes it active and restarts the map, so the save of that player (name, look, place) is loaded, a click on
the active one closes; Ta bort removes a player after a second click (never the active one: the web reloads to another
player, here the list keeps the one playing); a name and OK (or Enter) make a new player and switch to it, without a name OK waits for
one. The list and the slots are BFL_LundenSave's (build_save.py), the figures BP_LundenPortraits' (build_board_portraits.py).
Build after both and before build_ui.py; logs LUNDEN_PLAYERS_OK. The card is the web's (#3122, menu_dialog.py); --fresh
removes the package when the layout has changed, then run again without it.
"""
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import build_board_portraits as portraits  # noqa: E402
import menu_dialog  # noqa: E402
import menu_look as look  # noqa: E402
import menu_portraits  # noqa: E402
import player_parts as pp  # noqa: E402
from build_network_peers import local_value  # noqa: E402

PATH = "/Game/Lunden/Save/WBP_LundenPlayers"
LIB = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
SAVE = "/Game/Lunden/Save/SG_LundenSave.SG_LundenSave_C"
LIST = "/Game/Lunden/Save/SG_LundenPlayers.SG_LundenPlayers_C"
UMG = "/Script/UMG."
SPEC_TAG = "Lunden.SpecHash"
KICKER, TITLE = "SPELARE PÅ DEN HÄR ENHETEN", "Byt spelare"
NOTE = "Välj en sparad spelare eller skriv ett nytt namn. Varje spelare har sitt eget utseende, hem, poäng och statistik."
ROWS = 8  # players shown (*guess*: the web lists every profile; a ninth is still kept and can be switched to after removal)
FIGURE = 45, 70  # index.html #saved-players canvas, CSS px
LIST_SHARE = 0.32  # its max-height: 32vh
LAYOUT = "3122"  # a new value makes the widget tree anew
FUNCTIONS = ("Refresh", "Pick", "Remove", "AddPlayer", "Done", "Restart", "FitStage", "ShowPlayer", "LookOf", "PortraitRig")
SPEC = menu_dialog.spec(__file__, portraits.__file__, menu_portraits.__file__)


def tree(wbp):
    d = menu_dialog.Dialog(wbp)
    body = d.card(KICKER, TITLE)
    d.paragraph(body, NOTE, 16)
    # #saved-players: a scrolling list, its height set by FitStage
    d.holder("ListHolder", d.box(body, name="ListSize"))
    box = d.add(u.ScrollBox, "List", "ListHolder")
    look.scroll_look(box)
    box.set_editor_property("allow_overscroll", False)
    box.set_editor_property("scroll_when_focus_changes", u.ScrollWhenFocusChanges.ANIMATED_SCROLL)
    rows = d.column("List")
    for i in range(ROWS):
        line = d.row(d.holder(f"PlayerRow{i}", rows, pad=(0, 8, 0, 0)))
        pick = d.plain_button(f"BtnPick{i}", d.box(line, height=76, fill=1), (8, 3, 8, 3))
        inside = d.fit(d.row(pick))
        d.image(d.box(inside, *FIGURE), look.box_brush(look.CLEAR), f"PickFigure{i}", h=look.H.H_ALIGN_FILL, v=look.V.V_ALIGN_FILL)
        d.text(inside, "", 13.33, look.css("#000000"), box=f"PickLabel{i}", fill=1, v=look.CENTER_V, pad=(12, 0, 0, 0))
        remove = d.plain_button(f"BtnRemove{i}", d.box(line, height=21, pad=(12, 0, 0, 0), v=look.CENTER_V), (7, 0, 7, 1))
        d.text(remove, "Ta bort", 13.33, look.css("#000000"), box=f"RemoveLabel{i}")
        d.fit(f"RemoveLabel{i}")
    d.box(rows, height=8)
    d.text(d.box(body, height=16, pad=(0, 16, 0, 0)), "Ditt namn på topplistan", 13, face="semibold")
    name = d.tree.add(u.EditableTextBox, "NameBox", d.box(body, height=41, pad=(0, 0, 0, 10)))
    name.set_editor_property("hint_text", u.Text("valfritt namn"))
    look.typing_look(name, d.font("regular", 15))
    name.set_editor_property("clear_keyboard_focus_on_commit", False)  # #3125: Enter keeps the keys in the view
    line = d.row(body, pad=(0, 0, 0, 4))
    d.go("BtnNew", line, "OK", px=14, radius=6, pad=(0, 0, 4, 0))
    d.go("BtnClose", line, "Avbryt", alt=True, px=14, radius=6, pad=(4, 0, 0, 0))


VARIABLES = {"Ids": pp.array(pp.STRING), "Names": pp.array(pp.STRING), "Active": pp.STRING, "Confirm": pp.INT}


def build():
    wbp = menu_dialog.opened(PATH, tree, FUNCTIONS, LAYOUT, "build_players.py")
    pp.variables(wbp, VARIABLES)
    pp.BP.compile_blueprint(wbp)
    functions(wbp)
    rows = [(f"Btn{call}{i}", call, {"Index": i}) for call in ("Pick", "Remove") for i in range(ROWS)]
    g = menu_dialog.construct(wbp, [*rows, ("BtnNew", "AddPlayer", {}), ("BtnClose", "Done", {}), ("BtnCross", "Done", {})],
                              enter=("NameBox", "AddPlayer"))
    me = wbp.generated_class().get_path_name() + ":"
    g.set("Confirm", -1)
    g.run(me + "FitStage")
    g.run(me + "Refresh")
    # Rebuilding Construct clears the old focus node even when the menu style is unchanged.
    g.run(UMG + "Widget:SetKeyboardFocus", target=g.get("BtnPick0"))
    pp.compiled(wbp)
    return wbp


def functions(wbp):
    me = wbp.generated_class().get_path_name() + ":"

    def text_of(g, s):
        return g.pure("KismetTextLibrary:Conv_StringToText", InString=s)

    # LookOf(Id) -> Code: the look a player has in the game (build_save.py GetLookCode), "-" before the first one is chosen
    g, p = pp.function(wbp, "LookOf", [("Id", pp.STRING)], [("Code", pp.STRING)])
    them = pp.out(g.node_of(LIB + ":LoadPlayers"), "Players")
    other = g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Id"], B=g.get("Active", LIST, them)))
    code = local_value(g, "Own", pp.STRING, g.pure(LIB + ":GetLookCode", result="LookCode"))
    g.ret(Code=g.op("SelectString", A="-", B=code, bPickA=g.pure("KismetStringLibrary:IsEmpty", InString=code)))
    h = g.fork(other, 600)
    slot = h.pure(LIB + ":SlotFor", result="Slot", Id=p["Id"], Legacy=h.get("Legacy", LIST, them))
    none = h.branch(h.pure("GameplayStatics:DoesSaveGameExist", SlotName=slot, UserIndex=0))
    h.fork(none, 900).ret(Code="-")
    save = h.cast(h.pure("GameplayStatics:LoadGameFromSlot", SlotName=slot, UserIndex=0), ["CastToSaveGame"], u.SaveGame.static_class(), u.load_class(None, SAVE))
    name, saved = h.get("PlayerName", SAVE, save), h.get("LookCode", SAVE, save)
    special = local_value(h, "Special", pp.STRING, h.pure(LIB + ":OlofDefault", result="Code", Name=name))  # #3421, as GetLookCode
    chosen = h.op("BooleanAND", A=h.pure("KismetStringLibrary:EqualEqual_StrStr", A=name, B=h.get("FaceChoiceName", SAVE, save)),
                  B=h.pure("KismetStringLibrary:EqualEqual_StrStr", A=saved, B=h.get("FaceChoiceCode", SAVE, save)))
    empty = h.pure("KismetStringLibrary:IsEmpty", InString=saved)
    use = h.op("BooleanAND", A=h.op("Not_PreBool", A=h.pure("KismetStringLibrary:IsEmpty", InString=special)),
               B=h.op("BooleanOR", A=empty, B=h.op("Not_PreBool", A=chosen)))
    plain = h.op("SelectString", A="-", B=h.pure("KismetStringLibrary:Replace", SourceString=saved, From="s9", To=""), bPickA=empty)
    h.ret(Code=h.op("SelectString", A=special, B=plain, bPickA=use))

    # ShowPlayer(Figure, Id): the whole figure in the row, as the start menu's (menu_portraits.py)
    portraits.rig_function(wbp, "PortraitRig")
    g, p = pp.function(wbp, "ShowPlayer", [("Figure", pp.BP.get_object_reference_type(u.Image.static_class())), ("Id", pp.STRING)])
    code = local_value(g, "Code", pp.STRING, g.pure(me + "LookOf", result="Code", Id=p["Id"]))
    menu_portraits.material(g, p["Figure"])
    portraits.draw(g, p["Figure"], code, me + "PortraitRig", "Figure", Width=FIGURE[0] / FIGURE[1], Radius=0.0)

    def show(g, widget, condition, yes, no):
        """SetVisibility(`yes` when `condition`, else `no`), ESlateVisibility: 0 Visible, 1 Collapsed, 2 Hidden."""
        number = g.op("SelectInt", A=yes, B=no, bPickA=condition)
        g.run(UMG + "Widget:SetVisibility", target=widget, InVisibility=g.op("Conv_IntToByte", InInt=number))

    # Refresh(): one row per player, the active one marked and without Ta bort (hidden: it keeps its width)
    g, _ = pp.function(wbp, "Refresh")
    lst = g.node_of(LIB + ":ListPlayers")
    g.set("Ids", pp.out(lst, "Ids"))
    g.set("Names", pp.out(lst, "Names"))
    g.set("Active", pp.out(lst, "Active"))
    for i in range(ROWS):
        here = g.op("Less_IntInt", A=i, B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Ids")))
        show(g, g.get(f"PlayerRow{i}"), here, 0, 1)
        skip = g.branch(here)
        ident, nm = g.item(g.get("Ids"), i), g.item(g.get("Names"), i)
        shown = g.op("SelectString", A="Anonym", B=nm, bPickA=g.pure("KismetStringLibrary:IsEmpty", InString=nm))
        me_now = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=ident, B=g.get("Active"))
        marked = g.op("SelectString", A=g.pure("KismetStringLibrary:Concat_StrStr", A=shown, B=" (du)"), B=shown, bPickA=me_now)
        g.run(UMG + "TextBlock:SetText", target=menu_dialog.label(g, f"PickLabel{i}"), InText=text_of(g, marked))
        show(g, g.get(f"BtnRemove{i}"), me_now, 2, 0)
        asked = g.op("EqualEqual_IntInt", A=g.get("Confirm"), B=i)
        g.run(UMG + "TextBlock:SetText", target=menu_dialog.label(g, f"RemoveLabel{i}"),
              InText=text_of(g, g.op("SelectString", A="Säker? Klicka igen", B="Ta bort", bPickA=asked)))
        g.run(me + "ShowPlayer", Figure=g.get(f"PickFigure{i}"), Id=ident)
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

    # Done(): also × and the active player's row, as the web's handleSkip
    g, _ = pp.function(wbp, "Done")
    g.run("/Script/UMG.Widget:RemoveFromParent")
    pp.BP.compile_blueprint(wbp)

    # Pick(Index): another player becomes the active one
    g, p = pp.function(wbp, "Pick", [("Index", pp.INT)])
    ident = g.item(g.get("Ids"), p["Index"])
    same = g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=ident, B=g.get("Active")))
    g.fork(same, 600).run(me + "Done")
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
    nameless = g.branch(g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=typed)))
    g.fork(nameless, 600).run(UMG + "Widget:SetKeyboardFocus", target=g.get("NameBox"))
    made = g.node_of(LIB + ":CreatePlayer", Name=typed)
    g.branch(g.pure(LIB + ":SelectPlayer", result="Done", Id=pp.out(made, "Id")))
    g.run(me + "Restart")

    def list_height(g, high):
        size = g.cast(g.pure(UMG + "Widget:GetParent", target=g.get("ListHolder")), ["CastToSizeBox"], u.SizeBox.static_class())
        g.run(UMG + "SizeBox:SetMaxDesiredHeight", target=size, InMaxDesiredHeight=g.op("Multiply_DoubleDouble", A=high, B=LIST_SHARE))
    menu_dialog.fit_stage(wbp, list_height)


def main(argv):
    if "--fresh" in argv:
        menu_dialog.remove(PATH)
        u.log("LUNDEN_PLAYERS_OK fresh: run build_players.py again")
        return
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


if __name__ == "__main__":
    main(sys.argv[1:])
