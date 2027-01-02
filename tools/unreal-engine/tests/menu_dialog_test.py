"""#3122: Byt spelare, Återställ hemmet, Topplistor, Vardagsuppdrag, Felanmälan and Djurpärmen (menu_dialog.py, build_players.py, build_reset.py,
build_boards.py, tasks_window.py, build_report.py, bestiary_ui.py) without Unreal: the web's words, and the graphs of the lists and the cards (graph_sim.py). widget_html.py draws the same trees for the eye.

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


TASKS = [  # title, done, the hidden quest's, goals and whether they are reached, tip
    ("Hemligt uppdrag: Fiskelycka! · +150", True, True, [("Fånga en mört", True), ("Släpp den (frivilligt)", False)], ""),
    ("Diska efter dig · +10", False, False, [("Diska en använd sak", False)], "Tips: Använd en tallrik."),
]


def test_task_words_and_sizes():
    page = widget_html.Page("tasks_window")
    window = page.module
    window.mark_textures = lambda: {key: window.ART / file for key, file in window.MARKS.items()}
    window.tree(page.blueprint)
    words = {w.get("text") for w in page.widgets.values() if w.kind == "TextBlock"}
    web = part("task-note")
    want = {*(t.removeprefix("📋 ") for t in re.findall(r"<(?:h2|p|span|button id=\"task-hints)[^>]*>([^<]+)<", web)), "Utfört", ""}
    assert words == want, words ^ want
    paper = re.search(r"#task-note \.paper \{[^}]*\}", WEB).group()
    for rule in (f"min({window.WIDTH}px", f"background: {window.PAPER}", f"color: {window.INK}", f"rotate({window.TILT}deg)", "'Comic Neue'"):
        assert rule in paper, rule
    assert re.search(rf"#task-note \{{[^}}]*rgba\(20, 35, 45, {window.VEIL}\)", WEB)
    for rule, colours in (("task-card", (window.CARD_FILL, window.CARD_EDGE)), ("task-card.done", (window.DONE_FILL, window.DONE_EDGE)),
                          ("task-hint", (window.HINT_FILL, window.HINT_INK)), ("task-badge", (window.DONE_INK,))):
        css = re.search(rf"#task-note \.{re.escape(rule)} \{{[^}}]*\}}", WEB).group()
        assert all(colour in css for colour in colours), css


def tasks(cards=TASKS, hints=True, bonus="", from_note=False):
    module = sim.load("tasks_window")
    for kind in ("Border", "TextBlock"):  # (the casts are named after the class)
        setattr(module.u, kind, type(kind, (), {"static_class": staticmethod(lambda: None)}))
    module.colour_text = str
    bp = sim.Blueprint(module.WIDGET)
    _, _, slots, rows = module.contract()
    images = [f"CardFish{c}" for c in range(slots)] + [f"Goal{way}{c}_{j}" for way in ("On", "Off") for c in range(slots) for j in range(rows)]
    held = [f"{key}{c}" for key in ("Card", "CardTitle", "CardBadge", "CardHint", "CardHintText") for c in range(slots)] + \
        [f"{key}{c}_{j}" for key in ("Goal", "GoalText") for c in range(slots) for j in range(rows)] + ["Heading", "Bonus", "List", "HintsState", "PaperHolder"]
    names = [*images, *held, "HintsButton", "BtnCross", "DialogDim"]
    bp.kinds.update({**module.variables(), **dict.fromkeys(names, "string")})
    module.functions(bp)
    pad = lambda items, size, empty: [*items, *[empty] * (size - len(items))]  # noqa: E731
    fill = lambda of, empty: pad([of(card) for card in cards], slots, empty)  # noqa: E731
    flat = lambda k, empty: [cell for c in range(slots) for cell in pad([g[k] for g in (cards[c][3] if c < len(cards) else ())], rows, empty)]  # noqa: E731
    list_ = sim.Obj("tasks", CardTitles=fill(lambda c: c[0], ""), CardDone=fill(lambda c: c[1], False), CardQuest=fill(lambda c: c[2], False),
                    CardHints=fill(lambda c: c[4] if hints else "", ""), CardGoals=flat(0, ""), CardTicks=flat(1, False))
    state = sim.Obj("state", shown={}, words={}, colour={}, faded={}, struck={}, did=[], hints=hints, pc=sim.Obj("pc", bShowMouseCursor=True))
    did = lambda what: lambda target=None, /, **k: state["did"].append(what)  # noqa: E731
    put = lambda key: lambda target, /, **k: state[key].__setitem__(target.name, next(iter(k.values())))  # noqa: E731
    pick = lambda A, B, bPickA: A if bPickA else B  # noqa: E731
    world = sim.World({
        "GetOwningPlayer": lambda target=None, /: state["pc"], "GetComponentByClass": lambda target, /, ComponentClass: list_,
        "Read": did("read"), "Cards": did("cards"), "Describe": lambda target, /: {"Heading": "Dagens uppdrag · 2027-01-02", "Bonus": bonus, "Body": "plain"},
        "HintsOn": lambda target, /: {"On": state["hints"]}, "SetHints": lambda target, /, On: state.__setitem__("hints", On),
        "GetContent": lambda target, /: {f"Card{c}": sim.Obj(f"edge{c}") for c in range(slots)}.get(target.name) or
        (sim.Obj(target.name.replace("edge", "fill")) if target.name.startswith("edge") else target),
        "IsEmpty": lambda InString: InString == "", "Conv_StringToText": lambda InString: InString, "Concat_StrStr": lambda A, B: A + B,
        "SelectColor": pick, "SelectFloat": pick, "SelectString": pick, "SelectInt": pick, "Conv_IntToByte": lambda InInt: InInt,
        "SetText": put("words"), "SetVisibility": put("shown"), "SetBrushColor": put("colour"), "SetRenderOpacity": put("faded"),
        "SetStyle": put("colour"), "SetStrikeBrush": put("struck"), "MakeBrushFromTexture": lambda Texture, Width, Height: "line", "NoResourceBrush": lambda: "none",
        "SetInputMode_GameOnly": did("game"), "RemoveFromParent": did("close")})
    me = sim.Obj(bp, FromNote=from_note, Strike="white", TipsOn="on", TipsOff="off", **{n: sim.Obj(n) for n in names})
    return world, me, state, module


def test_task_cards():
    world, me, state, module = tasks()
    world.call(me, "ShowTasks")
    shown, words, seen = state["shown"], state["words"], "SelfHitTestInvisible"
    assert [shown[f"Card{c}"] for c in range(4)] == [seen, seen, "Collapsed", "Collapsed"]
    assert (words["CardTitle0"], words["CardTitle1"], words["Heading"]) == (TASKS[0][0], TASKS[1][0], "Dagens uppdrag · 2027-01-02")
    assert [shown[f"CardFish{c}"] for c in (0, 1)] == [shown[f"CardBadge{c}"] for c in (0, 1)] == [seen, "Collapsed"]
    assert state["colour"]["fill0"] == module.DONE_FILL and state["colour"]["edge1"] == module.CARD_EDGE
    assert [shown[f"Goal0_{j}"] for j in range(3)] == [seen, seen, "Collapsed"] and [state["struck"][f"GoalText0_{j}"] for j in (0, 1)] == ["line", "none"]
    assert (shown["GoalOn0_0"], shown["GoalOff0_0"], state["faded"]["Goal0_0"], state["faded"]["Goal0_1"]) == (seen, "Collapsed", 0.65, 1.0)
    assert [shown[f"CardHint{c}"] for c in (0, 1)] == ["Collapsed", seen] and words["CardHintText1"] == module.HINT_ROOM + TASKS[1][4]
    assert shown["Bonus"] == 1 and (words["HintsState"], state["colour"]["HintsButton"]) == ("På", "on") and state["did"] == ["read", "cards"]
    world.call(me, "ToggleHints")
    assert (words["HintsState"], state["colour"]["HintsButton"]) == ("Av", "off")


def test_task_bonus_and_close():
    world, me, state, _ = tasks(bonus="Alla uppdrag avklarade · +15")
    world.call(me, "ShowTasks")
    assert state["shown"]["Bonus"] == 3 and state["words"]["Bonus"] == "Alla uppdrag avklarade · +15"
    state["did"].clear()
    world.call(me, "CloseTasks")
    assert state["did"] == ["close"]
    world, me, state, _ = tasks(from_note=True)
    world.call(me, "CloseTasks")
    assert state["did"] == ["game", "close"] and not state["pc"]["bShowMouseCursor"]



REPORTS = (ROOT / "src/adminreports.js").read_text(encoding="utf-8")


def test_report_words_and_sizes():
    page, words = drawn("build_report")
    m, web = page.module, WEB[WEB.index('<dialog class="dialog-native" id="admin-report"'):].split("</dialog>", 1)[0]
    for said in (m.TITLE, m.LABEL, m.TAKE, m.UNPICKED, "Ta bort skärmbild", "Skicka rapport"):
        assert f">{said}<" in web and said in words, said
    login = WEB[WEB.index('<div id="admin-login"'):].split("</div>", 1)[0]
    assert all(f">{said}<" in login and said in words for said in ("Adminkod", "Logga in som admin"))
    assert f'placeholder="{m.HINT}"' in web and page.widgets["ReportText"].get("hint_text") == m.HINT
    assert m.HELP.split(". ")[0] + "." in web
    for said in (m.RETAKE, m.PICKED, m.WORDS["shot"], m.WORDS["noshot"]):
        assert f"'{said}'" in REPORTS, said
    # the wide window's layout, and the web's colours
    wide = WEB[WEB.index("/* Desktop with room: a large centred modal. */"):].split("/* Phone", 1)[0]
    assert f"min({m.WIDTH}px" in wide and "padding: 24px 32px 28px" in wide and "min-height: 220px" in wide and f"column-gap: {m.GAP}px" in WEB
    assert 2 * m.COLUMN + m.GAP + 66 == m.WIDTH
    rules = "\n".join(line for line in WEB.splitlines() if line.strip().startswith("#admin-report"))
    for colour in (m.PAPER, m.PAPER_INK, m.EDGE, m.FIELD, m.FIELD_INK, m.BUTTON_EDGE, m.NOTE_INK):
        assert colour in rules, colour
    assert f"#terminal form {{ width: min({m.SIGN_IN_WIDTH}px" in WEB and m.PICTURE[1] == 0.2 * 720 and m.PICTURE[0] * 9 == m.PICTURE[1] * 16
    # the names the graphs, the PIE tests and the menu's keys reach
    for name in ("Status", "LoginBox", "ReportBox", "OfflineBox", "Code", "LoginButton", "ReportText", "SendButton", "LogoutButton", "LoginClose", "ReportClose", "OfflineClose"):
        assert name in page.widgets, name


def report(files=(), draws=True):
    module = sim.load("build_report")
    bp = sim.Blueprint(module.WIDGET)
    texts = ("Status", "LoginStatus", "ShotButtonLabel", "ShotLabel")
    widgets = (*texts, "LoginBox", "ReportBox", "OfflineBox", "ShotBox", "ShotButton", "ShotPicture", "Code", "ReportText", "OfflineClose", "DialogDim")
    bp.kinds.update({**dict.fromkeys(("BridgePath", "PendingResponse", "Submission", "LastText", "LastReply", "Preview"), "string"),
                     **dict.fromkeys(("SignedIn", "NeedsState", "LastShot", "HasShot", "Sending"), "bool"), **dict.fromkeys(("NextPoll", "Deadline"), "real"),
                     **dict.fromkeys(("TableId", "Shot", "WriteOptions", *widgets), "string")})
    module.pp.Graph.list_available_nodes = lambda self, context: []
    with sim.mock.patch.object(sim.Graph, "named", lambda self, *names: sim.Node("spawn"), create=True):
        bp_graph = sim.Graph.__init__

        def with_nodes(self, blueprint, pin):  # (DrawShot looks Spawn Actor up by its name; the test has its own DrawShot)
            bp_graph(self, blueprint, pin)
            self.g = sim.types.SimpleNamespace(list_available_nodes=lambda context: ["Spawn Actor from Class"])
        with sim.mock.patch.object(sim.Graph, "__init__", with_nodes):
            module.functions(bp, None)
    del bp.functions["DrawShot"], bp.functions["SendRequest"]
    state = sim.Obj("state", shown={}, words={}, files=list(files), sent=[], focus=None, typed="Dörren kärvar.", guids=0, pictures=[])

    def guid():
        state["guids"] += 1
        return f"g{state['guids']}"

    def send(target, /, Packet, Code, Name, Text):
        state["sent"].append((Packet, Text))
        return {"Sent": True}
    world = sim.World({
        "DrawShot": lambda target, /: {"Done": draws}, "SendRequest": send, "NewGuid": guid, "Conv_GuidToString": lambda InGuid: InGuid,
        "FileExists": lambda InPath: InPath in state["files"], "ExportToDisk": lambda Texture, Filename, Options: state["files"].append(Filename),
        "ImportFileAsTexture2D": lambda Filename: "picture of " + Filename, "IsValid": lambda Object: Object is not None,
        "SetBrushFromTexture": lambda target, /, Texture, bMatchSize: state["pictures"].append(Texture), "GetContent": lambda target, /: target,
        "SetText": lambda target, /, InText: state["words"].__setitem__(target.name, InText), "GetText": lambda target, /: state["typed"],
        "SetVisibility": lambda target, /, InVisibility: state["shown"].__setitem__(target.name, InVisibility),
        "SetKeyboardFocus": lambda target, /: state.__setitem__("focus", target.name), "Conv_TextToString": lambda InText: InText,
        "Conv_StringToText": lambda InString: InString, "Trim": lambda SourceString: SourceString.lstrip(), "TrimTrailing": lambda SourceString: SourceString.rstrip(),
        "SelectString": lambda A, B, bPickA: A if bPickA else B, "GetPlayerPawn": lambda PlayerIndex: sim.Obj("pawn"), "KismetStringLibrary:Len": lambda S: len(S),
        "GetComponentByClass": lambda target, /, ComponentClass: None, "ParseIntoArray": lambda SourceString, Delimiter, CullEmptyStrings=False: SourceString.split(Delimiter)})
    me = sim.Obj(bp, **{n: sim.Obj(n) for n in widgets}, BridgePath="B", SignedIn=True, Shot="target", WriteOptions="options", TableId="table")
    return module, world, me, state


def test_report_boxes():
    m, world, me, state = report()
    world.call(me, "Show", Words="a")
    assert [state["shown"][k + "Box"] for k in ("Report", "Login", "Offline")] == ["Visible", "Collapsed", "Collapsed"]
    me["SignedIn"] = False
    world.call(me, "Show", Words="b")
    assert [state["shown"][k + "Box"] for k in ("Report", "Login", "Offline")] == ["Collapsed", "Visible", "Collapsed"]
    assert state["words"]["Status"] == state["words"]["LoginStatus"] == "b"


def test_report_screenshot():
    m, world, me, state = report()
    world.call(me, "TakeShot")
    assert me["HasShot"] and state["pictures"] == ["picture of B/report-image-g1.jpg"] and state["shown"]["ShotBox"] == "Visible"
    assert [state["words"][k] for k in ("ShotButtonLabel", "ShotLabel", "Status")] == [m.RETAKE, m.PICKED, m.WORDS["shot"]]
    # the report has its own file of the same drawing; the unchanged retry keeps the id and the file
    world.call(me, "Submit")
    world.call(me, "Submit")
    assert state["sent"] == [("send\tg2\t1", "Dörren kärvar.")] * 2, state["sent"]
    assert state["files"] == ["B/report-image-g1.jpg", "B/report-image-g2.jpg"]
    # another picture, other words or no picture: another report
    world.call(me, "TakeShot")
    world.call(me, "Submit")
    state["typed"] = "Dörren kärvar mer."
    world.call(me, "Submit")
    world.call(me, "RemoveShot")
    assert not me["HasShot"] and state["focus"] == "ShotButton" and state["shown"]["ShotBox"] == "Collapsed"
    assert [state["words"][k] for k in ("ShotButtonLabel", "ShotLabel", "Status")] == [m.TAKE, m.UNPICKED, m.WORDS["noshot"]]
    world.call(me, "Submit")
    packets = [packet for packet, _ in state["sent"]]
    assert [packet[-1] for packet in packets] == ["1"] * 4 + ["0"] and len(set(packets)) == 4, packets


def test_report_screenshot_fails():
    m, world, me, state = report(draws=False)
    world.call(me, "TakeShot")
    assert not me["HasShot"] and state["words"]["Status"] == m.WORDS["shotfail"] and not state["files"]
    me["PendingResponse"] = "B/reply-x.csv"
    world.call(me, "TakeShot")
    assert state["words"]["Status"] == m.WORDS["busy"]


def test_report_sent():
    m, world, me, state = report()
    world.call(me, "TakeShot")
    world.call(me, "Submit")
    world.call(me, "HandleReply", Packet="sent\t1")
    assert not me["HasShot"] and me["Submission"] == "" and state["words"]["Status"] == m.WORDS["sent1"] and state["words"]["ShotButtonLabel"] == m.TAKE


def creature(ident, number, name, family, rarity, variant=""):
    return {"id": ident, "number": number, "name": name, "variant": variant, "family": family, "rarity": rarity, "facts": [name + " ett", name + " två", "tre"],
            "info": {"size": "s" + name, "weight": "v", "where": "p", "when": "", "likes": "t"}}


CREATURES = [creature("cat:huskatt:svart:kitten", 7, "Huskatt · kattunge", "Katter", "Vanlig", "svart"), creature("cat:huskatt:svart:adult", 8, "Huskatt", "Katter", "Vanlig", "svart"),
             creature("fish:shark", 57, "Haj", "Fiskar", "Legendarisk"), creature("pony:Zoey", 58, "Zoey", "Ponnyer", "Vanlig")]
LONE = creature("cat:Miele:Miele:adult", 37, "Miele", "Katter", "Legendarisk")  # a cat without a kitten


def test_binder_words_and_rules():
    page = widget_html.Page("bestiary_ui")
    m = page.module
    files, colours = m.art_files(CREATURES)
    m.tree(page.blueprint, CREATURES, {"maxPhotos": 3}, files, colours)
    words = {w.get("text") for w in page.widgets.values() if w.kind == "TextBlock"}
    web, panel, book = part("binder-view"), (ROOT / "src/catbinder.js").read_text(encoding="utf-8"), (ROOT / "src/bestiary.js").read_text(encoding="utf-8")
    web = web + WEB[WEB.index('class="dex-heading"'):WEB.index('class="dex-hint"') + 200]
    for said in ("Djurpärmen", "Alla djur och varelser · upptäck, hitta och samla", "Till kortet"):
        assert said in words and said in web, said
    for said in ("Hittade", "Sedda", "Information", "Dina möten", "Mötesfoton", "Inga mötesfoton ännu.", "Former och utveckling", "Hittad", "Sedd", "? Oupptäckt", "???",
                 "Du har inte sett den här varelsen ännu. Silhuetten visar vad som återstår att upptäcka.", *(label for _, label in m.LABELS)):
        assert said in words and said in panel, said
    for key, label in m.ACTION_NAMES:
        assert f"{key}:'{label}'" in panel
    # the families' order and the rarities with their colours (ui-art/bestiary/art.json) are the web's
    families = re.findall(r"label:\s*'([^']+)',\s*order:\s*([\d.]+)", book)
    assert [label for label, _ in sorted(families, key=lambda f: float(f[1])) if label in m.FAMILIES] == list(m.FAMILIES), families
    assert re.findall(r"#\w{6}", re.search(r"level, color: \[([^\]]+)\]", book).group(1)) == colours
    tiers = (ROOT / "src/config.js").read_text(encoding="utf-8").split("label: 'Legendarisk'")[0].splitlines()[-len(m.RARITIES):]
    assert re.findall(r"label: '([^']+)'", "\n".join(tiers))[1 - len(m.RARITIES):] == list(m.RARITIES[:-1]), tiers
    rule = lambda name: re.search(r"#binder-view " + re.escape(name) + r" \{([^}]*)\}", WEB).group(1)  # noqa: E731
    assert f"min({m.WIDTH}px" in rule(".binder") and f"min({m.MOST}px" in rule(".binder") and f"{m.EDGE}px solid {m.COVER}" in rule(".binder") and m.PAPER in rule(".binder")
    assert f"gap:{m.GAP}px" in rule(".dex-grid") and m.UNKNOWN in WEB and abs(m.CONTENT - 1081) < 0.1


def test_binder_art_is_todays():
    """The card's papers are drawn from the web's styles (bestiary-art.cjs digests the same lines)."""
    import hashlib
    art = json.loads((ROOT / "tools/unreal-engine/ui-art/bestiary/art.json").read_text(encoding="utf-8"))
    rules = "\n".join(line for line in map(str.strip, WEB.split("\n")) if re.match(r"#binder-view \.(card|dex-card|dex-art)\b", line))
    assert hashlib.sha256(rules.encode()).hexdigest() == art["styles"], "run tools/unreal-engine/ui-art/bestiary-art.cjs"
    for row in art["pictures"].values():
        assert (ROOT / f"tools/unreal-engine/ui-art/bestiary/{row['number']}.png").is_file()
    m = sim.load("bestiary_ui")
    groups = json.loads((ROOT / "tools/unreal-engine/generated-dependencies.json").read_text(encoding="utf-8"))
    assert groups["bestiaryArt"] == sorted("Bestiary/Art/" + m.asset_name(f) for f in m.ART.glob("*.png"))


def binder(book=None):
    """The binder's graphs on a made-up collection: `book` holds the save's lists."""
    module = sim.load("bestiary_ui")
    bp, save = sim.Blueprint(module.WIDGET), sim.Blueprint("/Game/Lunden/Bestiary/SG_LundenBestiary")
    cards, album = CREATURES, {"maxPhotos": 3}
    bp.kinds.update(module.variables(save.generated_class()))
    page = widget_html.Page("bestiary_ui")
    art, colours = page.module.art_files(cards)
    page.module.tree(page.blueprint, cards, album, art, colours)
    names = [w.name for w in page.widgets.values() if w.kind in ("InvalidationBox", "Image", "Button")]
    module = sim.load("bestiary_ui")
    bp.kinds.update(dict.fromkeys(names, "string"))

    def with_returns(self, blueprint, pin, made=sim.Graph.__init__):
        made(self, blueprint, pin)
        self.g.add_return_node = lambda: sim.Node("return")
        self.g.create_node_from_name = lambda *_: sim.Node("cast")
        self.g.retarget_node_class = lambda *_: True
    with sim.mock.patch.object(sim.Graph, "__init__", with_returns), sim.mock.patch.object(sys.modules["bestiary_store"], "active_profile", lambda g: ("P", True)), \
            sim.mock.patch.object(module.pp, "cast_out", lambda node: sim.Pin(node, "As"), create=True):
        module.functions(bp, save.generated_class(), cards[0], cards, album)
        module.photo_buttons(bp, album)
    lists = {"SeenIds": [], "FoundIds": [], "ActionKeys": [], "ActionCounts": [], "PhotoIds": [], "PhotoSlots": [], "PhotoTimes": [], "FirstIds": [], "FirstTimes": [],
             "BestIds": [], "BestCm": [], **(book or {})}
    saved = sim.Obj("save", **lists)
    bp.functions.pop("LoadBook")
    state = sim.Obj("state", shown={}, words={}, art={}, tint={}, on={}, focus=None, closed=False, scrolled=0)
    day = lambda InDateTime: dict(zip(("Year", "Month", "Day"), InDateTime))  # noqa: E731
    world = sim.World({
        "LoadBook": lambda target, /: {"Ids": lists["SeenIds"], "FoundIds": lists["FoundIds"], "ActionKeys": lists["ActionKeys"], "ActionCounts": lists["ActionCounts"], "Saved": saved},
        "GetContent": lambda target, /: target, "Conv_StringToText": lambda InString: InString, "BreakDateTime": day, "Clamp": lambda Value, Min, Max: max(Min, min(Max, Value)),
        "SetText": lambda target, /, InText: state["words"].__setitem__(target.name, InText),
        "SetVisibility": lambda target, /, InVisibility: state["shown"].__setitem__(target.name, InVisibility == "Visible"),
        "SetBrushFromTexture": lambda target, /, Texture, bMatchSize: state["art"].__setitem__(target.name, Texture),
        "SetColorAndOpacity": lambda target, /, InColorAndOpacity: state["tint"].__setitem__(target.name, InColorAndOpacity),
        "SetIsEnabled": lambda target, /, bInIsEnabled: state["on"].__setitem__(target.name, bInIsEnabled),
        "SetKeyboardFocus": lambda target, /: state.__setitem__("focus", target.name), "RemoveFromParent": lambda target, /: state.__setitem__("closed", True),
        "ScrollToStart": lambda target, /: state.__setitem__("scrolled", state["scrolled"] + 1),
        "LoadGameFromSlot": lambda SlotName, UserIndex: sim.Obj("photo", PhotoBytes="photo " + SlotName), "ImportBufferAsTexture2D": lambda Buffer: Buffer,
        "Array_Insert": lambda TargetArray, NewItem, Index: TargetArray.insert(Index, NewItem)})
    me = sim.Obj(bp, **{n: sim.Obj(n) for n in names}, **module.defaults(cards, {key: key for key in art}))
    clicks = {button: (call, pins) for button, call, pins in module.clicks(cards, album)}
    press = lambda button: world.call(me, clicks[button][0], **clicks[button][1])  # noqa: E731
    world.call(me, "OpenBook")
    return module, world, me, state, press


BOOK = {"SeenIds": ["cat:huskatt:svart:adult", "pony:Zoey"], "FoundIds": ["pony:Zoey"], "ActionKeys": ["pony:Zoey|pet", "pony:Zoey|hug"], "ActionCounts": [3, 1],
        "FirstIds": ["pony:Zoey"], "FirstTimes": [(2026, 12, 8)], "PhotoIds": ["pony:Zoey", "cat:huskatt:svart:adult", "pony:Zoey"], "PhotoSlots": ["a", "b", "c"],
        "PhotoTimes": [(2026, 12, 8), (2026, 12, 8), (2026, 5, 9)]}


def test_binder_tiles():
    m, world, me, state, press = binder(BOOK)
    shown, words = state["shown"], state["words"]
    tile = lambda n: [k for k in ("Name", "Unknown", "Found", "Seen", "Unseen") if shown[f"Card{k}Box{n}"]] + [k for k in ("Cover", "Ring") if shown[f"Card{k}{n}"]]  # noqa: E731
    assert [tile(n) for n in range(4)] == [["Unknown", "Unseen", "Cover"], ["Name", "Seen"], ["Unknown", "Unseen", "Cover"], ["Name", "Found", "Ring"]], [tile(n) for n in range(4)]
    assert [state["tint"][f"CardArt{n}"] for n in range(4)] == [m.UNSEEN_TINT, m.SEEN_TINT, m.UNSEEN_TINT, m.SEEN_TINT]
    assert (words["FoundCountBox"], words["FoundShareBox"], words["SeenCountBox"], words["SeenShareBox"]) == ("1 / 4", "25 %", "2 / 4", "50 %")
    cats, ponies = m.FAMILIES.index("Katter"), m.FAMILIES.index("Ponnyer")
    assert words[f"FamilyBox{cats}"] == "1 / 2 sedda · 0 hittade" and shown[f"FamilyBox{cats}"] and not shown[f"FamilyDone{cats}"]
    assert words[f"FamilyDoneBox{ponies}"] == "1 / 1 sedda · 1 hittade · Alla sedda, komplett" and shown[f"FamilyDone{ponies}"] and not shown[f"FamilyBox{ponies}"]
    assert shown["CardsHolder"] and not shown["DetailHolder"] and not shown["PhotoView"]


def test_binder_cards():
    m, world, me, state, press = binder(BOOK)
    shown, words = state["shown"], state["words"]
    press("CardButton1")
    assert shown["DetailHolder"] and state["focus"] == "DetailBack" and state["scrolled"] == 1 and words["DetailPosBox"] == "2 / 4"
    assert [words[k] for k in ("DetailNumberBox", "DetailNameBox", "DetailFamilyBox", "InfoBox0", "FactBox1")] == ["#008", "Huskatt", "Katter · svart", "sHuskatt", "Huskatt två"]
    assert shown["InfoRow0"] and not shown["InfoRow3"], "a card without a When has no such row"
    assert (words["StatsBox"], words["StatsValueBox"]) == ("Första mötet\nHittad", "Inte ännu\n0")
    # the next card beside it has not been seen: a silhouette on the legendary paper
    assert shown["NextCard"] and words["NextDetailNameBox"] == "Oupptäckt" and words["NextDetailFamilyBox"] == "Fiskar" and state["art"]["NextPaper"] == "paper-4"
    assert shown["NextDetailUnknown"] and not shown["NextDetailKnown"] and state["tint"]["NextDetailArt"] == m.UNSEEN_TINT and not shown["NextDetailChain"]
    # the cat's two forms, and the way to the other
    assert shown["DetailChain"] and (words["LinkBox0"], words["LinkBox1"]) == ("#007 ???", "#008 Huskatt") and (shown["LinkRing0"], shown["LinkRing1"]) == (False, True)
    press("Link0")
    assert me["Selected"] == 0 and words["DetailNameBox"] == "Oupptäckt" and words["NextDetailNameBox"] == "Huskatt" and not state["on"]["DetailPrev"]
    press("NextLink1")
    press("DetailNext")
    press("DetailNext")
    assert me["Selected"] == 3 and not shown["NextCard"] and not state["on"]["DetailNext"] and state["on"]["DetailPrev"]
    assert (words["StatsBox"], words["StatsValueBox"]) == ("Första mötet\nHittad\nKlappningar\nKramar", "8 dec. 2026\n4\n3\n1")
    world.call(me, "OpenCard", Index=9999)
    assert me["Selected"] == 3
    press("DetailBack")
    assert shown["CardsHolder"] and state["focus"] == "CardButton3" and not state["closed"]
    world.call(me, "Back")
    assert state["closed"]


def test_binder_photos():
    m, world, me, state, press = binder(BOOK)
    shown, words = state["shown"], state["words"]
    press("CardButton3")
    assert [shown[f"Thumb{k}"] for k in range(3)] == [True, True, False] and state["art"]["ThumbImage0"] == "photo c", "newest first"
    press("Thumb0")
    assert shown["PhotoView"] and state["art"]["LargePhoto"] == "photo c" and words["PhotoCaptionBox"] == "Zoey · Mötesfoto 1 av 2 · 9 maj 2026"
    assert state["focus"] == "PhotoBack" and not state["on"]["PhotoPrev"] and state["on"]["PhotoNext"]
    press("PhotoNext")
    assert words["PhotoCaptionBox"] == "Zoey · Mötesfoto 2 av 2 · 8 dec. 2026" and not state["on"]["PhotoNext"]
    press("PhotoNext")
    assert me["PhotoAt"] == 1
    press("PhotoBack")
    assert shown["DetailHolder"] and state["focus"] == "Thumb0"
    # the card to the right has its own album
    press("DetailBack")
    press("CardButton0")
    assert shown["NextThumbStrip"] and not shown["NextNoPhotos"]
    press("NextThumb0")
    assert state["art"]["LargePhoto"] == "photo b" and words["PhotoCaptionBox"] == "Huskatt · Mötesfoto 1 av 1 · 8 dec. 2026"
    world.call(me, "Back")
    assert state["focus"] == "NextThumb0"


def test_binder_forms():
    """The forms are the web's chain (src/bestiarymetadata.js): kitten and adult, or the one there is."""
    m = sim.load("bestiary_ui")
    assert [m.chain([*CREATURES, LONE], row) for row in (*CREATURES, LONE)] == [(0, 1), (0, 1), (-1, -1), (-1, -1), (-1, 4)]
    CREATURES.append(LONE)
    try:
        m, world, me, state, press = binder(BOOK)
        press("CardButton4")
        assert state["shown"]["DetailChain"] and not state["shown"]["LinkForm0"] and state["shown"]["LinkForm1"] and state["shown"]["LinkRing1"]
        press("CardButton2")
        assert not state["shown"]["DetailChain"]
    finally:
        CREATURES.pop()


def test_binder_empty_and_catches():
    m, world, me, state, press = binder()
    assert state["words"]["SeenCountBox"] == "0 / 4" and state["words"]["SeenShareBox"] == "0 %"
    m, world, me, state, press = binder({"SeenIds": ["fish:shark"], "FoundIds": ["fish:shark"], "ActionKeys": ["fish:shark|catch"], "ActionCounts": [2], "BestIds": ["fish:shark"],
                                         "BestCm": [212]})
    press("CardButton2")
    assert state["words"]["StatsBox"] == "Första mötet\nHittad\nFångster\nLängsta fångst" and state["words"]["StatsValueBox"] == "Inte ännu\n2\n2\n212 cm"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
