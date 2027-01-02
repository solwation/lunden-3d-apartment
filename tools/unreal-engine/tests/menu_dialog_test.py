"""#3122: Byt spelare, Återställ hemmet and Topplistor (menu_dialog.py, build_players.py, build_reset.py, build_boards.py) without
Unreal: the web's words, and the graphs of the player list and the top lists (graph_sim.py). widget_html.py draws the same trees for the eye.

    python3 tools/unreal-engine/tests/menu_dialog_test.py
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402
import widget_html  # noqa: E402

WEB = (ROOT / "index.html").read_text(encoding="utf-8")
BOARD = (ROOT / "src/leaderboard.js").read_text(encoding="utf-8")


def part(ident):
    """A dialog's markup in index.html."""
    return WEB[WEB.index(f'<div id="{ident}"'):].split("\n  </div>\n", 1)[0]


def drawn(name):
    page = widget_html.Page(name)
    page.module.tree(page.blueprint)
    words = {w.get("text") for w in page.widgets.values() if w.kind == "TextBlock"}
    return page, words


def test_reset_words():
    page, words = drawn("build_reset")
    web = part("reset-confirm")
    want = {html.unescape(t) for t in re.findall(r"<(?:h1|p|button id)[^>]*>([^<]+)<", web)}
    assert words == want, words ^ want
    assert "WBP_LundenReset" in page.module.PATH


def test_player_words_and_sizes():
    page, words = drawn("build_players")
    web = part("player-dialog")
    opened = BOARD[BOARD.index("if (mode === 'new') {"):].split("} else {", 1)[0]  # openDialog('new')
    want = {*re.findall(r"textContent = '([^']+)'", opened), *re.findall(r'class="kicker">([^<]+)<', web), *re.findall(r"<label[^>]*>([^<]+)<", web), "OK", "Ta bort", ""}
    assert words == want, words ^ want
    assert page.widgets["NameBox"].get("hint_text") in web
    canvas = re.search(r"#saved-players canvas \{ width: (\d+)px; height: (\d+)px", WEB)
    assert page.module.FIGURE == tuple(map(int, canvas.groups()))
    assert page.module.LIST_SHARE == int(re.search(r"#saved-players \{[^}]*max-height: (\d+)vh", WEB).group(1)) / 100
    width = re.search(r"\.card \{[^}]*max-width: (\d+)px", WEB)
    assert sys.modules["menu_dialog"].WIDTH == int(width.group(1))


def test_board_words_and_sizes():
    page, words = drawn("build_boards")
    web = part("leaderboard-dialog")
    want = {*re.findall(r"<(?:h1|p)[^>]*>([^<]+)<", web), *re.findall(r'class="kicker">([^<]+)<', web), *(w.strip() for w in re.findall(r"<label[^>]*>([^<]+)<", web)), ""}
    assert words == want, words ^ want
    boards, lists = page.module, json.loads((ROOT / "tools/unreal-engine/boards-contract.json").read_text(encoding="utf-8"))
    assert boards.FIRST_LIST == lists["lists"][0]["title"] and boards.FIRST_LIST in web and boards.ROWS == lists["rows"]
    assert f"min({boards.LIST_MOST}px, calc({round(100 * boards.LIST_SHARE)}vh))" in WEB
    assert re.search(r"\.lb-face \{ width: (\d+)px", WEB).group(1) == str(boards.FACE)
    assert re.search(r"ol\.lb li\.me \{[^}]*color: (#\w+)", WEB).group(1) == boards.OWN


PEOPLE = {  # id: name, look, the face choice's name and look
    "A": ("", "111u1", "", ""), "B": ("Bo", "222", "", ""), "C": ("Cia", "", "", ""),
    "D": ("Olof", "333", "", ""), "E": ("Olof", "444s9", "Olof", "444s9")}


def players(active="A", typed="", people=PEOPLE):
    module = sim.load("build_players")
    bp = sim.Blueprint(module.PATH)
    widgets = [f"{key}{i}" for key in ("PlayerRow", "BtnPick", "BtnRemove", "PickLabel", "RemoveLabel", "PickFigure") for i in range(module.ROWS)]
    bp.kinds.update({**module.VARIABLES, **dict.fromkeys([*widgets, "NameBox", "DialogDim", "ListHolder"], "string")})
    module.functions(bp)
    state = sim.Obj("state", shown={}, words={}, mids={}, asked=[], did=[], active=active, people=dict(people))
    players_ = sim.Obj("list", Active=active, Legacy="A")
    saves = {"Slot" + k: sim.Obj("save", PlayerName=n, LookCode=c, FaceChoiceName=fn, FaceChoiceCode=fc) for k, (n, c, fn, fc) in people.items()}

    def figure(target, /, Code):
        state["asked"].append(Code)
        return {"Target": Code}

    def gone(target, /, Id):
        state["did"].append("remove " + Id)
        state["people"].pop(Id)
    did = lambda what: lambda target=None, /, **k: state["did"].append(" ".join([what, *map(str, k.values())]))  # noqa: E731
    world = sim.World({
        "ListPlayers": lambda target, /: {"Ids": list(state["people"]), "Names": [p[0] for p in state["people"].values()], "Active": active},
        "LoadPlayers": lambda target, /: {"Players": players_}, "GetLookCode": lambda target=None, /: {"LookCode": people[active][1]},
        "SlotFor": lambda target, /, Id, Legacy: {"Slot": "Slot" + Id}, "DoesSaveGameExist": lambda SlotName, UserIndex: SlotName in saves,
        "LoadGameFromSlot": lambda SlotName, UserIndex: saves[SlotName], "OlofDefault": lambda target, /, Name: {"Code": "999s9" if Name == "Olof" else ""},
        "RemovePlayer": gone, "SelectPlayer": lambda target, /, Id: (state["did"].append("select " + Id), {"Done": True})[1],
        "CreatePlayer": lambda target, /, Name: (state["did"].append("create " + Name), {"Id": "new"})[1],
        "OpenLevel": did("open"), "SetGamePaused": did("paused"), "GetCurrentLevelName": lambda bRemovePrefixString: "L_Lunden",
        "RemoveFromParent": did("close"), "SetKeyboardFocus": lambda target, /: state["did"].append("focus " + target.name),
        "GetText": lambda target, /: typed, "Conv_TextToString": lambda InText: InText, "Conv_StringToText": lambda InString: InString,
        "Trim": lambda SourceString: SourceString.lstrip(), "TrimTrailing": lambda SourceString: SourceString.rstrip(),
        "Replace": lambda SourceString, From, To: SourceString.replace(From, To), "GetContent": lambda target, /: target,
        "SelectInt": lambda A, B, bPickA: A if bPickA else B, "Conv_IntToByte": lambda InInt: InInt, "SelectFloat": lambda A, B, bPickA: A if bPickA else B,
        "SetText": lambda target, /, InText: state["words"].__setitem__(target.name, InText),
        "SetVisibility": lambda target, /, InVisibility: state["shown"].__setitem__(target.name, InVisibility),
        "Figure": figure, "GetActorOfClass": lambda ActorClass: sim.Obj("rig"), "SetBrushFromMaterial": lambda target, /, Material: None,
        "GetDynamicMaterial": lambda target, /: {"ReturnValue": state["mids"].setdefault(target.name, {})},
        "SetScalarParameterValue": lambda target, /, ParameterName, Value: target.__setitem__(ParameterName, Value),
        "SetTextureParameterValue": lambda target, /, ParameterName, Value: target.__setitem__(ParameterName, Value),
        "GetParent": lambda target, /: sim.Obj({"DialogDim": "layer", "layer": "stage", "ListHolder": "size"}[target.name]),
        "GetViewportScale": lambda: state["dpi"], "GetViewportSize": lambda: (1280.0, state["high"]), "BreakVector2D": lambda InVec: {"X": InVec[0], "Y": InVec[1]},
        "SetUserSpecifiedScale": lambda target, /, InUserSpecifiedScale: state["shown"].__setitem__(target.name, InUserSpecifiedScale),
        "SetMaxDesiredHeight": lambda target, /, InMaxDesiredHeight: state["shown"].__setitem__(target.name, InMaxDesiredHeight)})
    me = sim.Obj(bp, Confirm=-1, **{n: sim.Obj(n) for n in [*widgets, "NameBox", "DialogDim", "ListHolder"]})
    world.call(me, "Refresh")
    return world, me, state


def test_rows():
    world, me, state = players("B")
    words = [state["words"].get(f"PickLabel{i}") for i in range(6)]
    assert words == ["Anonym", "Bo (du)", "Cia", "Olof", "Olof", None], words
    assert [state["shown"][f"PlayerRow{i}"] for i in range(8)] == [0] * 5 + [1] * 3
    assert [state["shown"][f"BtnRemove{i}"] for i in range(5)] == [0, 2, 0, 0, 0]
    # the whole figure as the player looks in the game: Cia has no look yet, one Olof has chosen his own face
    assert state["asked"] == ["111u1", "222", "999s9", "444"], state["asked"]
    assert state["mids"]["PickFigure2"]["Silhouette"] == 1 and state["mids"]["PickFigure1"]["Portrait"] == "222"


def test_clicks():
    world, me, state = players("B")
    world.call(me, "Pick", Index=1)
    assert state["did"] == ["close "] or state["did"] == ["close"], state["did"]  # (du): the web's handleSkip
    state["did"].clear()
    world.call(me, "Pick", Index=0)
    assert state["did"][0] == "select A" and state["did"][-1].startswith("open"), state["did"]
    state["did"].clear()
    world.call(me, "Remove", Index=2)
    assert state["did"] == [] and state["words"]["RemoveLabel2"] == "Säker? Klicka igen"
    world.call(me, "Remove", Index=2)
    assert state["did"] == ["remove C"] and state["words"]["RemoveLabel2"] == "Ta bort" and state["shown"]["PlayerRow4"] == 1


def test_new_name():
    for typed, want in (("  ", ["focus NameBox"]), (" Elsa ", ["create Elsa", "select new"])):
        world, me, state = players(typed=typed)
        world.call(me, "AddPlayer")
        assert state["did"][:2] == want, state["did"]


def test_scale():
    world, me, state = players()
    for dpi, high, scale, most in ((0.6667, 720.0, 1 / 0.6667, 230.4), (2.0, 2160.0, 1.0, 345.6)):
        state["dpi"], state["high"] = dpi, high
        world.call(me, "FitStage")
        assert abs(state["shown"]["stage"] - scale) < 1e-6 and abs(state["shown"]["size"] - most) < 1e-6, state["shown"]


BOARDS = {"Boards": "score\tTotalpoäng\t\nsteps\tFlest steg\t\nfirst\tFörst i mål\tDen som först nådde det här.",
          "Board.score": "1. Åva\t2027-01-02\t2600\t120310101175u1\t1\n2. Bo\t2027-01-01\t12\t-\t",
          "Board.steps": "1. Bo\t\t1\u00a0234 steg\t-\t", "Board.first": "Ingen har hamnat på den här listan ännu"}


def boards(table, last=""):
    module = sim.load("build_boards")
    bp = sim.Blueprint(module.WIDGET)
    widgets = [f"{key}{i}" for key in module.PARTS for i in range(module.ROWS)] + ["Hint", "Picker", "ListHolder", "DialogDim", "BtnCross"]
    bp.kinds.update({**module.variables(), **dict.fromkeys(widgets, "string")})
    module.functions(bp)
    rig = sim.Obj("rig", List=last)
    state = sim.Obj("state", shown={}, words={}, look={}, asked=[], options=[], at=-1, rig=rig, table=table)
    put = lambda key: lambda target, /, **k: state[key].__setitem__(target.name, next(iter(k.values())))  # noqa: E731

    def select(target, /, Index):
        state["at"] = Index
        world.call(me, "ChooseList")  # (the combo box tells of its own changes too)

    def clear(target, /):
        state["options"].clear()
        select(target, Index=-1)
    world = sim.World({
        "Array_Resize": lambda TargetArray, Size: TargetArray.extend([""] * (Size - len(TargetArray))) if Size > len(TargetArray) else TargetArray.__delitem__(slice(Size, None)),
        "GetTableEntrySourceString": lambda TableId, Key: state["table"].get(Key, ""), "GetActorOfClass": lambda ActorClass: rig,
        "ClearOptions": clear, "AddOption": lambda target, /, Option: state["options"].append(Option), "SetSelectedIndex": select,
        "GetSelectedIndex": lambda target, /: state["at"], "SetText": put("words"), "SetVisibility": put("shown"), "SetFont": put("look"),
        "SetColorAndOpacity": lambda target, /, InColorAndOpacity: None, "GetContent": lambda target, /: target,
        "Conv_StringToText": lambda InString: InString, "SelectInt": lambda A, B, bPickA: A if bPickA else B, "Conv_IntToByte": lambda InInt: InInt,
        "SelectFloat": lambda A, B, bPickA: A if bPickA else B, "SetBrushFromMaterial": lambda target, /, Material: None,
        "GetDynamicMaterial": lambda target, /: target, "SetScalarParameterValue": lambda target, /, ParameterName, Value: None,
        "SetTextureParameterValue": lambda target, /, ParameterName, Value: None,
        "Portrait": lambda target, /, Code: (state["asked"].append(Code), {"Target": Code})[1]})
    me = sim.Obj(bp, TableId="T", FontRow="row", FontOwn="own", **{n: sim.Obj(n) for n in widgets})
    return world, me, state


def rows(state):
    return [tuple(state["words"].get(f"{key}{i}", "") for key in ("Name", "Day", "Value")) for i in range(10) if state["shown"].get(f"Row{i}") == 0]


def test_lists():
    world, me, state = boards({})
    world.call(me, "ShowBoards", Status="Hämtar listan…", Tasks="", Medals="")
    assert rows(state) == [("Hämtar listan…", "", "")] and state["shown"]["Face0"] == 1
    world.call(me, "ShowBoards", Status="", Tasks="1. Bo  ·  2", Medals="")  # a launcher without the lists
    assert rows(state) == [("Topplistor kunde inte hämtas.", "", "")]
    state["table"] = BOARDS
    world.call(me, "ShowBoards", Status="", Tasks="", Medals="")
    assert state["options"] == ["Totalpoäng", "Flest steg", "Först i mål"] and state["at"] == 0 and state["rig"]["List"] == ""
    assert rows(state) == [("1. Åva", "2027-01-02", "2600"), ("2. Bo", "2027-01-01", "12")], rows(state)
    assert state["asked"] == ["120310101175u1"] and (state["look"]["Name0"], state["look"]["Name1"]) == ("own", "row")
    assert [state["shown"][k] for k in ("Face0", "Face1", "Row2", "Hint")] == [3, 3, 1, 1]
    state["at"] = 2
    world.call(me, "ChooseList")
    assert rows(state) == [("Ingen har hamnat på den här listan ännu", "", "")] and state["rig"]["List"] == "first"
    assert state["words"]["Hint"] == "Den som först nådde det här." and state["shown"]["Hint"] == 3


def test_last_list():
    world, me, state = boards(BOARDS, "steps")
    world.call(me, "ShowBoards", Status="", Tasks="", Medals="")
    assert state["at"] == 1 and rows(state) == [("1. Bo", "", "1\u00a0234 steg")] and state["rig"]["List"] == "steps"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
