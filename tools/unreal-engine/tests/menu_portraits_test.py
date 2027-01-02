"""#3122, #2836: the start menu's figures (menu_portraits.py) and the portrait rig's two pictures (build_board_portraits.py), run
without Unreal (graph_sim.py): the player's row asks the rig for the whole figure only when the look code changes, the top list
fills a face per row, and the rig frames the head or, as src/avatarpreview.js, the same 2.35 m for everyone.

    python3 tools/unreal-engine/tests/menu_portraits_test.py
"""
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402

menu = sim.load("menu_portraits")
rig = menu.portraits
ME, SAVE = "/Game/Lunden/UI/WBP_LundenMenu", "/Game/Lunden/Save/BFL_LundenSave"


def built():
    bp = sim.Blueprint(ME)
    rig.pp.variables(bp, {**menu.variables(), "TableId": rig.pp.STRING, "PlayerFigure": rig.pp.STRING,
                          **{f"BoardFace{i}": rig.pp.STRING for i in range(10)}})
    menu.build(bp, sim.class_path(ME), sim.class_path(SAVE), 10)
    return bp


def screen(code, looks=""):
    """The menu with the player's `code`, and what its pictures were given."""
    asked, shown, one = [], {}, sim.Obj("rig")
    mids = {}

    def picture(kind):
        def get(target, /, Code):
            asked.append((kind, Code))
            return {"Target": f"{kind}:{Code}"}
        return get
    player = {"code": code}
    world = sim.World({
        "GetLookCode": lambda target=None, /: {"LookCode": player["code"]}, "GetActorOfClass": lambda ActorClass: one, "IsValid": lambda Object: Object is not None,
        "Figure": picture("figure"), "Portrait": picture("face"), "GetTableEntrySourceString": lambda TableId, Key: looks if Key == "ScoreLooks" else "",
        "GetDynamicMaterial": lambda target, /: {"ReturnValue": mids.setdefault(target.name, {})}, "SetBrushFromMaterial": lambda target, /, Material: None,
        "Array_Resize": lambda TargetArray, Size: TargetArray.extend([""] * (Size - len(TargetArray))),
        "SetVisibility": lambda target, /, InVisibility: shown.__setitem__(target.name, InVisibility),
        "SetScalarParameterValue": lambda target, /, ParameterName, Value: target.__setitem__(ParameterName, Value),
        "SetTextureParameterValue": lambda target, /, ParameterName, Value: target.__setitem__(ParameterName, Value)})
    me = sim.Obj(built(), PlayerFigure=sim.Obj("PlayerFigure"), TableId="table", **{f"BoardFace{i}": sim.Obj(f"BoardFace{i}") for i in range(10)})
    return world, me, player, asked, mids, shown


def test_own_figure():
    world, me, player, asked, mids, _ = screen("120310101175u1")
    world.call(me, "ShowFigure")
    world.call(me, "ShowFigure")
    assert asked == [("figure", "120310101175u1")], asked
    picture = mids["PlayerFigure"]
    assert picture["Portrait"] == "figure:120310101175u1" and picture["Silhouette"] == 0
    css = re.search(r"\.player-portrait \{ width: (\d+)px; height: (\d+)px; flex: none; border-radius: (\d+)px", (ROOT / "index.html").read_text(encoding="utf-8"))
    w, h, r = map(int, css.groups())
    assert math.isclose(picture["Width"], w / h) and math.isclose(picture["Radius"], r / h), picture
    player["code"] = "045361100175"
    world.call(me, "ShowFigure")
    assert asked[1:] == [("figure", "045361100175")]
    player["code"] = ""
    world.call(me, "ShowFigure")
    assert len(asked) == 2 and picture["Silhouette"] == 1


def test_faces():
    world, me, _, asked, mids, shown = screen("1", "120310101175u1\n-")
    world.call(me, "FillFaces", Looks="ScoreLooks")
    assert asked == [("face", "120310101175u1")], asked
    assert mids["BoardFace0"] == {"Silhouette": 0, "Portrait": "face:120310101175u1"} and mids["BoardFace1"] == {"Silhouette": 1}
    assert [shown[f"BoardFace{i}"] for i in range(3)] == ["SelfHitTestInvisible", "SelfHitTestInvisible", "Collapsed"]
    world, me, _, asked, _, shown = screen("1")
    world.call(me, "FillFaces", Looks="ScoreLooks")  # an older launcher sends no looks
    assert not asked and set(shown.values()) == {"Collapsed"}


def test_framing():
    """Shoot with the lens' place: the picture's height in cm and the height of its middle over the feet."""
    bp = sim.Blueprint(rig.RIG)
    rig.ensure_asset, rig.rig_components = lambda *_: bp, lambda *_: None
    rig.pp.variables(bp, {"Lens": ("object", None), "Back": ("object", None)})
    rig.rig()
    for grown in (1.0, .6):
        figure = sim.Obj("figure")
        look = sim.Obj("look", Figure=figure, FigureScale=(grown,) * 3, HeadScale=1.0)
        feet, seen = (0.0, 0.0, -60000.0), {}
        world = sim.World({
            "GetSocketLocation": lambda target, /, InSocketName: (0.0, 0.0, feet[2] + 165 * grown), "GetActorForwardVector": lambda target, /: (1.0, 0.0, 0.0),
            "K2_GetActorLocation": lambda target, /: feet, "K2_SetWorldLocationAndRotation": lambda target, /, NewLocation, NewRotation: seen.update(eye=NewLocation),
            "K2_SetRelativeLocation": lambda target, /, NewLocation: None, "SetRelativeScale3D": lambda target, /, NewScale3D: None,
            "ClearShowOnlyComponents": lambda target, /: None, "ShowOnlyActorComponents": lambda target, /, **_: None,
            "ShowOnlyComponent": lambda target, /, **_: None, "CaptureScene": lambda target, /: seen.update(target=target["TextureTarget"])})
        for key in ("1", rig.FULL + "1"):
            lens = sim.Obj("lens")
            me = sim.Obj(bp, Avatar=sim.Obj("avatar", Look=look), Lens=lens, Back=sim.Obj("back"), Queue=[key], Cache={"1": "small", rig.FULL + "1": "whole"})
            world.call(me, "Shoot")
            high = seen["eye"][0] * 2 * math.tan(math.radians(rig.PORTRAIT_FOV / 2))
            middle = seen["eye"][2] - feet[2]
            want = (235, 105) if key != "1" else (50 * grown, 165 * grown + 8 * grown)
            assert math.isclose(high, want[0], rel_tol=1e-6) and math.isclose(middle, want[1], rel_tol=1e-6), (key, high, middle, want)
            assert seen["target"] == ("small" if key == "1" else "whole")
    source = (ROOT / "src/avatarpreview.js").read_text(encoding="utf-8")
    assert "new THREE.Vector3(0, 1.05, 0)" in source and "closeup ? 0.68 : 2.35" in source


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok " + name)
