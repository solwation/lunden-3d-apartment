"""#3491: the New Year flutes stand on the coffee table wherever it is, python/new_year_flutes.py run without Unreal (graph_sim.py).

    python3 tools/unreal-engine/tests/new_year_table_test.py
"""
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

sim.OPS.setdefault("TransformLocation", lambda T, Location: tuple(a + b for a, b in zip(T["Location"], T["Rotation"].apply(Location))))
flutes = sim.load("new_year_flutes")
bp = sim.Blueprint("/Game/Lunden/Props/BP_LundenNewYear")
flutes.pp.variables(bp, flutes.variables())
flutes.follow_function(bp)

SPOTS = [(-20.0, 10.0, 45.0), (30.0, -5.0, 45.0)]
HOME = sim.Place((364.0, 1056.0, 0.0), sim.Turn.make())


def places(place, shown=True):
    table = sim.Obj("table") if place else None
    me = sim.Obj(bp, Table=table, TableSpots=list(SPOTS), Places=[(0.0, 0.0, 0.0)] * 2)
    sim.World({"GetTransform": lambda: place, "IsLampVisible": lambda Lamp: {"Visible": shown}}).call(me, "FollowTable")
    return me["Places"], me["TableShown"]


def near(a, b):
    assert all(abs(x - y) < 1e-3 for x, y in zip(a, b)), (a, b)


at, shown = places(HOME)
assert shown
near(at[0], (344, 1066, 45)), near(at[1], (394, 1051, 45))
at, _ = places(sim.Place((200.0, 900.0, 0.0), sim.Turn.make(yaw=90.0)))  # moved and turned
near(at[0], (190, 880, 45)), near(at[1], (205, 930, 45))
at, _ = places(sim.Place((364.0, 1056.0, -100000.0), sim.Turn.make()))  # in Förrådet: far below, with the table
near(at[0], (344, 1066, -99955))
assert places(HOME, shown=False)[1] is False, "not shown while the table is being moved"
assert places(None) == ([(0.0, 0.0, 0.0)] * 2, True), "no table: the places the level was built with"
print("OK the New Year flutes: on the table at home, moved, turned and in F\u00f6rr\u00e5det")
