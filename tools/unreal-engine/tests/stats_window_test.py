"""#3122: Statistik and Medaljer (build_stats.py Describe, stats_window.py) without Unreal: the web's own rows and medals for the same counters, and what
the windows' graphs put in the trees (graph_sim.py). widget_html.py draws the same trees for the eye.

    python3 tools/unreal-engine/tests/stats_window_test.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402
import widget_html  # noqa: E402

WEB = (ROOT / "index.html").read_text(encoding="utf-8")
# the save's counters: the name in Unreal (a list's kinds and things have a dot), its value
COUNTERS = {
    "cats": 6, "byVariant.röd": 3, "byVariant.svart": 1, "byVariant.vit": 2, "rare": 2, "byBreed.bondkatt": 4, "byBreed.siames": 2, "petted": 103,
    "duckFeeds": 54, "kittens": 2, "kittenPets": 1, "miele": 1, "secrets": 3, "things.secretKinds": 2, "doors": 500, "love": 4, "walkRain": 1, "walkSnow": 2,
    "cycleMetres": 812, "scooterMetres": 2310, "scooterJumps": 4, "scooterJumpCm": 62, "scooterTopKmh": 24, "jetpackMetres": 12, "washed": 3, "dishwasher": 1,
    "baskets": 5, "basketPoints": 11, "freeThrows": 1, "twoPointers": 2, "blinds": 2, "curtains": 3, "steps": 4821, "metres": 3402, "seconds": 5400, "falls": 30,
    "flushes": 7000}
MEDALS = {"doors": (2, "1 jan. 2027"), "falls": (1, "2 jan. 2027"), "ducks": (1, "31 dec. 2026")}
WEB_ROWS = """
import { pathToFileURL } from 'node:url';
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.addEventListener = () => {}; globalThis.setInterval = () => 0;
globalThis.document = { getElementById: () => null, createElement: () => ({}), querySelector: () => null, addEventListener() {} };
const at = (file) => import(pathToFileURL(process.argv[1] + '/src/' + file));
const { stats, statRows } = await at('stats.js'), { MEDALS } = await at('medalcatalog.js'), { medalView } = await at('medals.js');
const [counters, kept] = JSON.parse(process.argv[2]);
for (const [key, value] of Object.entries(counters)) {
  const [head, name] = key.split('.');
  if (head === 'things') stats[name] = Object.fromEntries(Array.from({ length: value }, (_, i) => ['k' + i, 1]));
  else if (name) stats[head][name] = value;
  else stats[key] = value;
}
stats.medals = Object.fromEntries(Object.entries(kept).map(([id, [l]]) => [id, { l, t: Array(l).fill(0) }]));
const medals = MEDALS.map((m) => ({ hunt: !!m.hunt, ...medalView(stats, m) }));
medals.sort((a, b) => (b.level > 0) - (a.level > 0) || (a.medal.secret ? 1 : 0) - (b.medal.secret ? 1 : 0));
console.log(JSON.stringify({ rows: statRows(), medals: medals.map((v) => [v.medal.name, v.medal.icon, v.shown, v.level, v.maxed, v.from, v.have, v.next, v.hunt]) }));
"""


class Defaults(dict):
    set_editor_property = dict.__setitem__


def component():
    """BPC_LundenStats with the contract's tables and the functions that Describe uses."""
    module, made = sim.load("build_stats"), Defaults()
    module.u.get_default_object = lambda cls: made
    module.pp.fresh_component = lambda path, methods: sim.Blueprint(path)
    module.u.StringTableLibrary.get_table_id = lambda table: "T"
    for part in (module.medal_pop, module.score_total, module.football_credits, module.gym_pump, module.place_visits, module.account_sync):
        for name, thing in list(vars(part).items()):
            if callable(thing) and getattr(thing, "__module__", None) == part.__name__:
                setattr(part, name, mock.MagicMock())
    for name in ("boards_functions", "movement_functions", "component_lifecycle", "ensure_asset", "save"):
        setattr(module, name, mock.MagicMock())
    module.pp.BP.get_map_type = lambda key, value: ("map", value)
    save = mock.MagicMock()
    bp = module.build_component(save, contract(), {}, {}, [], {}, mock.MagicMock(), {})
    return module, bp, made


def contract():
    return json.loads((ROOT / "tools/unreal-engine/stats-contract.json").read_text(encoding="utf-8"))


def described(counters=COUNTERS, medals=MEDALS):
    module, bp, made = component()
    save = sim.Obj("save", Counters=dict(counters), MedalLevels={k: v[0] for k, v in medals.items()}, MedalDates={k: v[1] for k, v in medals.items()},
                   **{key + "Remainder": 0.0 for key in ("Vacuum", "Cycle", "Swim", "Dive", "Scooter")})
    grouped = lambda Value, bUseGrouping: f"{Value:,}"  # noqa: E731
    world = sim.World({
        "LoadStats": lambda target=None, /: {"Stats": save}, "WithAccount": lambda target=None, /, **_: None,
        "Conv_IntToText": grouped, "Conv_TextToString": lambda InText: InText, "Replace": lambda SourceString, From, To, SearchCase: SourceString.replace(From, To),
        "BlueprintMapLibrary:Map_Find": lambda TargetMap, Key: {"Value": TargetMap.get(Key, "" if TargetMap is save["MedalDates"] else 0), "ReturnValue": Key in TargetMap},
        "Map_Keys": lambda TargetMap: {"Keys": list(TargetMap)}, "Len": lambda S: len(S)})
    bp.functions.pop("LoadStats")
    me = sim.Obj(bp, **{key: list(value) if isinstance(value, list) else value for key, value in made.items()})
    return world.call(me, "Describe"), me, contract(), world


def web(counters=COUNTERS, medals=MEDALS):
    run = subprocess.run(["node", "--input-type=module", "-e", WEB_ROWS, str(ROOT), json.dumps([counters, medals])], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout.strip().splitlines()[-1])


def grouped(n):
    return f"{n:,}".replace(",", " ")


def test_rows_are_the_webs():
    out, me, data, _ = described()
    shown = {f"{r['icon']} {r['label']}": (value, sub) for r, value, sub in zip(data["rows"], me["ViewValues"], me["ViewSubs"], strict=True) if value}
    rows = {row[0]: (row[1], row[2] if len(row) > 2 else "") for row in web()["rows"]}
    rows["🏠 Rum besökta"] = (f"0 av {data['visits']['roomTotal']}", "")  # (the web's page sets its total)
    assert list(shown) == list(rows), set(shown) ^ set(rows)
    for label, want in rows.items():
        assert shown[label] == tuple(want), (label, shown[label], want)
    plain = {line.split("   ")[0]: line.split("   ", 1)[1] for line in out["Rows"].splitlines()}
    assert plain["Korgar"] == "5 (11 p)  ·  1 straffkast · 2 tvåpoängare" and plain["Simmat"] == "0 m  ·  Egen rörelse genom vattnet", plain


def test_medals_are_the_webs():
    out, me, data, _ = described()
    got = web()["medals"]
    assert [data["medals"][i]["name"] for i in me["ViewMedals"]] == [m[0] for m in got]
    window = sys.modules["stats_window"]
    days = {data["medals"][i]["name"]: MEDALS[data["medals"][i]["id"]][1] for i in me["ViewMedals"] if data["medals"][i]["id"] in MEDALS}
    for i, kind, state, progress, share, (name, icon, shown, level, maxed, since, have, want, hunt) in zip(
            me["ViewMedals"], me["ViewKinds"], me["ViewStates"], me["ViewProgress"], me["ViewShares"], got, strict=True):
        medal = data["medals"][i]
        assert medal["icon"] == icon and kind == (window.SECRET if not shown else window.GOT if level else window.SHUT), name
        assert state == ("Hemlig medalj" if not shown else "Låst" if not level else f"Nivå {level}" + (f" · {days[name]}" if name in days else "")), (name, state)
        if hunt:  # (the web's bar is the round in progress, which Unreal's save does not have)
            continue
        assert progress == (f"{grouped(have)} / {grouped(want)} {medal['unit']}" if shown and not maxed else ""), (name, progress)
        if progress:
            assert abs(share - min(1, max(0, (have - since) / (want - since)))) < 1e-9, (name, share)
    assert out["Count"] == f"{sum(m[3] > 0 for m in got)} av {len(got)} medaljer" and out["Medals"].startswith("Ankmamma  ·  Nivå 1  ·  31 dec. 2026\n      54 / 125 ankor matade\n")


def page(tree):
    made = widget_html.Page("stats_window")
    made.module.pictures = lambda: {file: made.module.ART / file for file in made.module.wanted(made.module.contract())}
    getattr(made.module, tree)(made.blueprint)
    return made, {w.get("text") for w in made.widgets.values() if w.kind == "TextBlock"}


def rule(selector):
    return re.search(rf"^\s*{re.escape(selector)} \{{[^}}]*\}}", WEB, re.M).group()


def test_words_and_sizes():
    made, words = page("stats_tree")
    window, data = made.module, contract()
    assert words == {*(r["label"] for r in data["rows"]), "Statistik & resultat", ""} and "<h2>Statistik &amp; resultat</h2>" in WEB
    assert f"min({window.LEAST}px" in rule("#stats-body") and f"gap: 0 {window.GAP}px" in rule("#stats-body")
    assert f"rgba(20, 35, 45, {window.PAPER[1]})" in rule("#stats") and f"opacity: {str(window.SMALL)[1:]}" in rule("#stats small")
    made, words = page("medals_tree")
    web_part = WEB[WEB.index('<div id="medal-dialog"'):].split("\n  </div>\n", 1)[0]
    assert words == {*re.findall(r'<h1>([^<]+)<|class="kicker">([^<]+)<', web_part)[0], *re.findall(r"<h1>([^<]+)<", web_part), ""}, words
    for selector, (fill, edge) in zip((".medal-card.got", ".medal-card", ".medal-card.secret"), window.PAPERS):
        assert fill in rule(selector) and (edge in rule(selector) or edge in rule(".medal-card")), selector
    assert window.TRACK in rule(".medal-card .mc-bar") and window.FILL in rule(".medal-card .mc-bar i") and f"opacity({str(window.FADED)[1:]})" in rule(".medal-card .mc-icon")


def test_every_picture_is_there_and_listed():
    window, data = sim.load("stats_window"), contract()
    files = set(window.wanted(data))
    assert files == {f.name for f in window.ART.glob("*.png")}, files ^ {f.name for f in window.ART.glob("*.png")}
    groups = json.loads((ROOT / "tools/unreal-engine/generated-dependencies.json").read_text(encoding="utf-8"))
    assert groups["statsArt"] == sorted("Stats/Art/" + window.asset_name(f) for f in files)


class Live:
    """The window as its graphs see it: the recorded tree of widget_html as sim objects."""

    def __init__(self, tree, size=(1280.0, 720.0), dpi=1.0):
        self.page, _ = page(tree)
        self.window, self.seen, self.parent = self.page.module, {}, {}
        for widget in self.page.widgets.values():
            for child in widget.children:
                self.parent[child.name] = widget.name
        put = lambda key: lambda target, /, **k: self.seen.setdefault(target.name, {}).__setitem__(key, next(iter(k.values())))  # noqa: E731
        self.world = sim.World({
            "GetChildAt": lambda target, /, Index: sim.Obj(self.page.widgets[target.name].children[Index].name),
            "GetContent": lambda target, /: sim.Obj(self.page.widgets[target.name].children[0].name),
            "GetParent": lambda target, /: sim.Obj(self.parent[target.name]), "GetOwningPlayer": lambda target=None, /: sim.Obj("pc"),
            "GetComponentByClass": lambda target, /, ComponentClass: self.component, "Describe": lambda target, /: self.out,
            "Conv_StringToText": lambda InString: InString, "Conv_IntToByte": lambda InInt: InInt, "SetText": put("words"), "SetVisibility": put("shown"),
            "SetWidthOverride": put("width"), "SetBrush": put("paper"), "SetBrushFromTexture": put("picture"), "SetRenderOpacity": put("faded"),
            "GetViewportScale": lambda: dpi, "GetViewportSize": lambda: size, "BreakVector2D": lambda InVec: {"X": InVec[0], "Y": InVec[1]},
            "SetUserSpecifiedScale": put("scale"), "SetMaxDesiredHeight": put("high")})

    def run(self, functions, kinds, **values):
        bp = sim.Blueprint("/Game/" + functions)
        names = [w.name for w in self.page.widgets.values() if w.kind in ("InvalidationBox", "Image", "Button")]
        bp.kinds.update({**kinds, **dict.fromkeys(names, "string")})
        self.out, component_, _, _ = described()
        self.component = sim.Obj("stats", **component_.values)
        self.page.module.pp.function = sys.modules["player_parts"].function
        getattr(self.window, functions)(bp)
        me = sim.Obj(bp, **values, **{n: sim.Obj(n) for n in names})
        self.world.call(me, "FitStage")
        self.world.call(me, "ShowStats")
        return me

    def cells(self):
        return self.page.widgets["Grid"].children

    def of(self, widget):
        return self.seen.get(widget.name, {})


def test_stats_window():
    for size, dpi, width in (((1280.0, 720.0), 0.6667, 280.0), ((1920.0, 1080.0), 1.0, (1868 - 5 * 36) / 6), ((3840.0, 2160.0), 2.0, (1868 - 5 * 36) / 6), ((1000.0, 720.0), 1.0, 292.0)):
        live = Live("stats_tree", size, dpi)
        live.run("stats_functions", {"ColumnWidth": "real"})
        cells = {row["label"]: cell for row, cell in zip(contract()["rows"], live.cells(), strict=True)}
        assert abs(live.of(cells["Korgar"])["width"] - width) < 1e-6, (size, live.of(cells["Korgar"])["width"], width)
    top, small = cells["Korgar"].children[0].children[0].children
    assert live.of(top.children[2])["words"] == "5 (11 p)" and live.of(small) == {"words": "1 straffkast · 2 tvåpoängare", "shown": 3}
    assert live.of(cells["Korgar"])["shown"] == 3 and live.of(cells["Klappade hästar"])["shown"] == 1  # (the web leaves that one out at zero)
    small = cells["Dörrar öppnade"].children[0].children[0].children[1]
    assert live.of(small)["shown"] == 1 and "Korgar   5 (11 p)" in live.seen["RowsText"]["words"]


def test_medals_window():
    live, data = Live("medals_tree"), contract()
    files = live.window.medal_files(data)
    live.run("medals_functions", {"Papers": ("array", "brush"), "Pictures": ("array", "texture")}, Papers=["got", "shut", "secret"], Pictures=files)
    assert live.seen["MedalSize"]["high"] == 720 - live.window.AROUND and live.seen["CountText"]["words"] == live.out["Count"]

    def card(n):
        edge = live.cells()[n].children[0]
        icon, name, state, bar, progress = edge.children[0].children
        return (live.of(edge)["paper"], live.of(icon.children[0])["picture"], live.of(icon.children[0])["faded"], live.of(name)["words"], live.of(state)["words"],
                live.of(progress)["words"], live.of(bar)["shown"], live.of(progress)["shown"], live.of(bar.children[0].children[1])["width"])
    assert card(0) == ("got", "1f986.png", 1.0, "Ankmamma", "Nivå 1 · 31 dec. 2026", "54 / 125 ankor matade", 3, 3, 4 / 75 * live.window.METER), card(0)
    shut = live.component["ViewKinds"].index(live.window.SHUT)
    assert card(shut)[:3] == ("shut", live.window.emoji_file(data["medals"][live.component["ViewMedals"][shut]]["icon"], True), 0.45)
    assert card(len(data["medals"]) - 1)[:8] == ("secret", "2754-grey.png", 0.45, "???", "Hemlig medalj", "", 1, 1)
    top = next(n for n, i in enumerate(live.component["ViewMedals"]) if data["medals"][i]["counter"] == "flushes")
    assert card(top)[4:8] == ("Nivå 10", "", 1, 1), card(top)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
