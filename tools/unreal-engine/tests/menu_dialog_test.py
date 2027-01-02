"""#3122: Byt spelare and Återställ hemmet (menu_dialog.py, build_players.py, build_reset.py) without Unreal: the web's words, and
the graphs of the player list (graph_sim.py). widget_html.py draws the same trees for the eye.

    python3 tools/unreal-engine/tests/menu_dialog_test.py
"""
import html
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


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
