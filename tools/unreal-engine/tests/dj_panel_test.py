"""#3027: the clubhouse DJ booth's panel (python/build_dj.py Draw) without Unreal (graph_sim.py): the words, the handles and the master
knob's marker beside the web's own (src/playroomdj.js update).

    python3 tools/unreal-engine/tests/dj_panel_test.py
"""
import json
import math
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402


def main():
    m, c = sim.load("build_dj"), json.loads((ENGINE / "dj-contract.json").read_text(encoding="utf-8"))
    bp = sim.Blueprint("/Game/Test/DJ")
    m.pp.variables(bp, m.variables())
    m.draw_graph(bp, c)
    words, at, turn, face = {}, {}, {}, {}
    actors = {n: sim.Obj(n) for n in ("cross", "gain0", "gain1", "play0", "play1", "shuffle", "dance", "pointer")}
    text = {n: sim.Obj(n + " text") for n in ("title0", "title1", "artist0", "artist1", "play0", "play1", "gain0", "gain1", "master", "shuffle")}
    ox, oy, oz = c["origin"]
    for n in actors:
        at[n] = (ox, oy, oz)
    me = sim.Obj(bp, Origin=tuple(c["origin"]), Ix=[0, 1], On=[True, False], Gain=[1.0, .4], Cross=.7, Shuffle=True, DanceLit=False, Volume=0,
                 Titles=[t["title"] for t in c["tracks"]], Artists=[t["artist"] for t in c["tracks"]], ButtonZ=oz + .7,
                 TitleText=[text["title0"], text["title1"]], ArtistText=[text["artist0"], text["artist1"]], PlayText=[text["play0"], text["play1"]],
                 GainText=[text["gain0"], text["gain1"]], MasterText=text["master"], ShuffleText=text["shuffle"], MasterPointer=actors["pointer"],
                 CrossHandle=actors["cross"], GainHandles=[actors["gain0"], actors["gain1"]], PlayButtons=[actors["play0"], actors["play1"]],
                 ShuffleButton=actors["shuffle"], DanceButton=actors["dance"], PlayFaces=[sim.Obj("f0"), sim.Obj("f1")], ShuffleFace=sim.Obj("f2"), DanceFace=sim.Obj("f3"),
                 OffMaterials=["off0", "off1", "off2", "off3"], LitMaterial="lit")
    me[m.ME_DANCE] = actors["dance"]
    world = sim.World({
        "K2_SetText": lambda target, /, Value: words.__setitem__(target.name, Value), "Conv_StringToText": lambda InString: InString,
        "K2_SetActorLocation": lambda target, /, NewLocation, **_: at.__setitem__(target.name, NewLocation),
        "K2_SetActorRotation": lambda target, /, NewRotation, **_: turn.__setitem__(target.name, NewRotation.yaw),
        "K2_GetActorLocation": lambda target, /: at[target.name], "SetMaterial": lambda target, /, ElementIndex, Material: face.__setitem__(target.name, Material)})
    for volume in range(c["steps"] + 1):
        me["Volume"] = volume
        world.call(me, "Draw")
        # the web turns the marker by a about y up; web x is Unreal's X and web z its Y, so the same turn is -a here
        web = -math.pi * .75 + volume / c["steps"] * math.pi * 1.5
        assert abs((turn["pointer"] + math.degrees(web) + 180) % 360 - 180) < 1e-6, (volume, turn["pointer"])
        assert words["master text"] == f"− MASTER {volume} +"
    assert words["play0 text"] == "PAUSE" and words["play1 text"] == "PLAY" and words["gain1 text"] == "40%" and words["shuffle text"] == "SLUMP PÅ"
    assert face == {"f0": "lit", "f1": "off1", "f2": "lit", "f3": "off3"}
    assert abs(at["cross"][0] - ox - (.5 - .7) * c["crossSpan"]) < 1e-9 and abs(at["play0"][2] - at["play1"][2] + c["pressDepth"]) < 1e-9
    print("dj_panel_test OK: the words, the handles, the lit buttons and the master knob's marker")


if __name__ == "__main__":
    main()
