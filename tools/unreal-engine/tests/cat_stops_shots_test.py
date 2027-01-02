"""#3097: the indoor cat stops a shot, run without Unreal (graph_sim.py): python/build_indoor_cats.py HurtStep and python/cat_weapons.py
against src/rifle.js and src/toys.js Darts.impact: the rifle's hole behind the cat goes, a dart is spent, 3 cm off the cat, and falls.

    python3 tools/unreal-engine/tests/cat_stops_shots_test.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402

cats = sim.load("build_indoor_cats")
weapons = cats.cat_weapons
RADIUS, LIFT = 20.0, cats.AIM_LIFT


def level(**cat):
    """The cat 200 cm ahead of the eye, its middle on the line of fire; the rifle and two darts; the world."""
    bp = sim.Blueprint(cats.CONTROL)
    cats.pp.variables(bp, {**weapons.variables(cats.ACTOR), "NerfActors": cats.pp.array(cats.ACTOR), "NerfWas": cats.pp.array(cats.V), "NerfSpent": cats.pp.array(cats.B),
                           "DartIndex": cats.I, "DartOff": cats.V, "DartHit": cats.B, "Visible": cats.B, "Carried": cats.B, "Figure": cats.I, "FigureActors": cats.pp.array(cats.ACTOR),
                           "FigureSize": cats.pp.array(cats.R), "HurtRadiusCm": cats.R, "Leaving": cats.B, "HurtFlight": cats.B})
    cats.hurt_step(bp)
    weapons.functions(bp, cats.ME, {"op": cats.op, "both": cats.both, "figure_location": cats.figure_location, "lift": LIFT})
    darts = [sim.Obj(f"dart {i}", at=(0.0, 0.0, 0.0)) for i in range(2)]
    nerf = sim.Obj("nerf", Darts=darts, DSpent=[False, False], DRemote=[False, False], DPos=[(0.0, 0.0, 0.0)] * 2, DVel=[(0.0, 0.0, 0.0)] * 2, Waved=0, WandReach=500.0)
    rifle = sim.Obj("rifle", Shots=0, LastDir=(1.0, 0.0, 0.0), Range=5000.0, HolesMade=0, Holes=[])
    figure = sim.Obj("figure", at=(200.0, 0.0, -LIFT))
    me = sim.Obj(bp, NerfControl=nerf, RifleActor=rifle, SaberActor=None, NerfActors=[sim.Obj("target part", at=(0.0, 0.0, 0.0)), darts[1], darts[0]], NerfWas=[], NerfSpent=[],
                 WeaponIgnore=[], Visible=True, Carried=False, Figure=0, FigureActors=[figure], FigureSize=[1.0], HurtRadiusCm=RADIUS, Leaving=False, HurtFlight=False, **cat)
    hurts, gone, blocked = [], [], [False]
    world = sim.World({
        "K2_GetActorLocation": lambda target, /: target["at"], "GetPlayerPawn": lambda PlayerIndex: None, "GetPlayerCameraManager": lambda PlayerIndex: sim.Obj("camera"),
        "GetCameraLocation": lambda target, /: (0.0, 0.0, 0.0), "FindClosestPointOnSegment": closest, "LineTraceSingle": lambda **_: blocked[0],
        "Hurt": lambda Weapon: hurts.append(Weapon), "PlaceDart": lambda target, /, Index, Flat: target["Darts"][Index].__setitem__("at", target["DPos"][Index]),
        "GetAttachParent": lambda target, /: target["on"], "K2_DestroyComponent": lambda target, /: gone.append(target.name),
        "Array_Resize": lambda TargetArray, Size: TargetArray.extend([(0.0, 0.0, 0.0) if TargetArray is me["NerfWas"] else False] * (Size - len(TargetArray))),
        "Array_Remove": lambda TargetArray, IndexToRemove: TargetArray.pop(IndexToRemove)})
    return me, world, nerf, rifle, darts, hurts, gone, blocked


def closest(Point, SegmentStart, SegmentEnd):
    d = [b - a for a, b in zip(SegmentStart, SegmentEnd)]
    k = sum(v * v for v in d)
    t = max(0.0, min(1.0, sum((p - a) * v for p, a, v in zip(Point, SegmentStart, d)) / k)) if k else 0.0
    return tuple(a + v * t for a, v in zip(SegmentStart, d))


def shoot(rifle, name, on=None):
    rifle["Shots"] += 1
    rifle["HolesMade"] += 1
    rifle["Holes"].append(sim.Obj(name, on=on))


def test_rifle():
    me, world, _, rifle, _, hurts, gone, blocked = level()
    rifle["Holes"].append(sim.Obj("old", on=None))
    rifle["HolesMade"] = 1
    shoot(rifle, "behind")
    world.call(me, "RifleStep")
    assert hurts == ["rifle"] and gone == ["behind"] and [h.name for h in rifle["Holes"]] == ["old"], (hurts, gone)
    world.call(me, "RifleStep")
    assert gone == ["behind"], "one hole a shot"
    rifle["Shots"] += 1  # this one met nothing behind the cat: no hole of an earlier shot goes
    world.call(me, "RifleStep")
    assert gone == ["behind"], gone
    blocked[0] = True  # a wall before the cat keeps its hole
    shoot(rifle, "wall")
    world.call(me, "RifleStep")
    assert gone == ["behind"] and len(hurts) == 2, (hurts, gone)
    blocked[0], rifle["LastDir"] = False, (0.0, 1.0, 0.0)  # past the cat
    shoot(rifle, "beside")
    world.call(me, "RifleStep")
    rifle["LastDir"] = (1.0, 0.0, 0.0)
    shoot(rifle, "on the target", on="target")
    world.call(me, "RifleStep")
    assert gone == ["behind"], gone


def fly(me, world, dart, *places):
    for x in places:
        dart["at"] = (x, 0.0, 0.0)
        world.call(me, "HurtStep")


def test_dart():
    me, world, nerf, _, darts, hurts, _, _ = level()
    fly(me, world, darts[1], 0.0, 90.0, 170.0)
    assert not hurts, hurts
    fly(me, world, darts[1], 250.0)
    assert hurts == ["dart"] and nerf["DSpent"] == [False, True], (hurts, nerf["DSpent"])
    assert math.dist(nerf["DPos"][1], (200.0 - RADIUS - 3.0, 0.0, 0.0)) < 1e-6 and nerf["DVel"][1] == (-60.0, 0.0, 0.0), (nerf["DPos"], nerf["DVel"])
    assert darts[1]["at"] == nerf["DPos"][1]
    fly(me, world, darts[1], 177.0, 176.0, 170.0)
    assert hurts == ["dart"], "a spent dart hurts nobody"


def test_dart_that_met_the_wall_behind_in_the_same_step():
    me, world, nerf, _, darts, hurts, _, _ = level()
    fly(me, world, darts[0], 100.0, 170.0)
    nerf["DSpent"][0] = True  # BP_LundenNerf's own step came first
    fly(me, world, darts[0], 240.0)
    assert hurts == ["dart"] and nerf["DPos"][0][0] < 200.0, (hurts, nerf["DPos"])


def test_other_players_dart():
    me, world, nerf, _, darts, hurts, _, _ = level()
    nerf["DRemote"][0] = True
    fly(me, world, darts[0], 100.0, 170.0, 240.0)
    assert not hurts and nerf["DSpent"] == [False, False], hurts


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
