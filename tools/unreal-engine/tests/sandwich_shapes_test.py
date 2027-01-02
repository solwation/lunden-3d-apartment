"""#3096: the sandwich's shapes without Unreal (graph_sim.py): python/build_sandwich.py Show and ShowSpare wear the meshes of
sandwich-shapes.json as src/lifemodels.js draws the same sandwich (tools/unreal-engine/export-sandwich.mjs).

    python3 tools/unreal-engine/tests/sandwich_shapes_test.py
"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402

kitchen = sim.load("build_sandwich")
DATA, SIX = kitchen.sandwich_shapes.DATA, kitchen.MAX_CUCUMBER


def part(name):
    mesh = sim.Obj(name + " mesh", shape=None, looks={}, seen=True)
    return sim.Obj(name, StaticMeshComponent=mesh, at=None, size=(1.0, 1.0, 1.0), on=True)


def table():
    bp = sim.Blueprint(kitchen.PATH)
    kitchen.pp.variables(bp, kitchen.VARIABLES)
    kitchen.build_functions(bp, kitchen.pp.class_path(kitchen.PATH) + ":")
    row = lambda i: {k: part(f"{k} {i}") for k in ("bread", "butter", "cheese", "white", "yolk", "pick")}  # noqa: E731
    own, spares, cucs, spare_cucs = row("own"), [row(i) for i in range(2)], [part(f"cucumber {k}") for k in range(SIX)], [part(f"spare cucumber {k}") for k in range(2 * SIX)]
    me = sim.Obj(bp, Bread=own["bread"], ButterLayer=own["butter"], CheeseLayer=own["cheese"], EggWhite=own["white"], EggYolk=own["yolk"], Pick=own["pick"], Cucumbers=cucs,
                 XBread=[s["bread"] for s in spares], XButterL=[s["butter"] for s in spares], XCheeseL=[s["cheese"] for s in spares], XEggW=[s["white"] for s in spares],
                 XEggY=[s["yolk"] for s in spares], XPick=[s["pick"] for s in spares], XCucs=spare_cucs, BreadTop=DATA["breadTop"], BitesFull=DATA["bites"],
                 BreadLooks=["crumb", "crust", "toastCrumb", "toastCrust"], **{f"{k}Shapes": [f"{k.lower()}{b}" for b in range(4)] for k in ("Bread", "Butter", "Cheese")},
                 CucLeft=[v for r in DATA["cucumber"]["shown"] for v in r], CucSpots=[(*s, 0.0) for s in DATA["cucumber"]["spots"]], EggSizes=DATA["eggScale"])
    world = sim.World({
        "SetStaticMesh": lambda target, /, NewMesh: target.__setitem__("shape", NewMesh), "SetMaterial": lambda target, /, ElementIndex, Material: target["looks"].__setitem__(ElementIndex, Material),
        "SetVisibility": lambda target, /, bNewVisibility, bPropagateToChildren: target.__setitem__("seen", bNewVisibility),
        "SetActorEnableCollision": lambda target, /, bNewActorEnableCollision: target.__setitem__("on", bNewActorEnableCollision), "Clamp": lambda Value, Min, Max: max(Min, min(Max, Value)),
        "K2_SetActorRelativeLocation": lambda target, /, NewRelativeLocation, **_: target.__setitem__("at", NewRelativeLocation),
        "SetActorRelativeScale3D": lambda target, /, NewRelativeScale: target.__setitem__("size", NewRelativeScale)})
    return me, world, own, cucs, spares, spare_cucs


def check(row, slices, bitten, butter, cheese, cucumbers, egg, toasted, there=True):
    """What src/lifemodels.js shows: the layers' order and lifts of sandwichLayers."""
    what = (bitten, butter, cheese, cucumbers, egg, toasted)
    mesh = lambda p: p["StaticMeshComponent"]  # noqa: E731
    near = lambda p, z: abs(p["at"][2] - z) < 1e-9  # noqa: E731
    assert mesh(row["bread"])["shape"] == f"bread{bitten}" and mesh(row["bread"])["seen"] == there, what
    assert mesh(row["bread"])["looks"] == ({0: "toastCrumb", 1: "toastCrust"} if toasted else {0: "crumb", 1: "crust"}), what
    z = DATA["breadTop"]
    for name, has in (("butter", butter), ("cheese", cheese > 0)):
        assert mesh(row[name])["seen"] == (there and has) and mesh(row[name])["shape"] == f"{name}{bitten}" and near(row[name], z), (what, name, row[name]["at"])
        z += DATA["lift"][name] * has
    for k, c in enumerate(slices):
        left = DATA["cucumber"]["spots"][k][0] + 2.1 <= 5.5 - 11 * .85 * bitten / DATA["bites"] + 1e-9
        assert mesh(c)["seen"] == (there and k < cucumbers and left) and near(c, z) and list(c["at"][:2]) == DATA["cucumber"]["spots"][k], (what, k)
    z += DATA["lift"]["cucumber"] * (cucumbers > 0)
    for name in ("white", "yolk"):
        assert mesh(row[name])["seen"] == (there and egg > 0) and near(row[name], z) and row[name]["size"] == (DATA["eggScale"][bitten],) * 3, (what, name)


STATES = list(itertools.product(range(4), (False, True), (0, 2), (0, 3, 6), (0, 1), (False, True)))


def test_the_slice_worked_on():
    me, world, own, cucs, *_ = table()
    for bitten, butter, cheese, cucumbers, egg, toasted in STATES:
        for name, v in (("Exists", True), ("InHand", False), ("Bites", 4 - bitten), ("HasButter", butter), ("CheeseN", cheese), ("CucN", cucumbers), ("EggN", egg), ("Toasted", toasted)):
            me[name] = v
        world.call(me, "Show")
        check(own, cucs, bitten, butter, cheese, cucumbers, egg, toasted)
    me["Exists"] = False
    world.call(me, "Show")
    check(own, cucs, *STATES[-1], there=False)


def test_a_spare_slice():
    me, world, _, _, spares, cucs = table()
    for bitten, butter, cheese, cucumbers, egg, toasted in STATES:
        for name, v in (("XWhere", 0), ("XBites", 4 - bitten), ("XButter", butter), ("XCheese", cheese), ("XCuc", cucumbers), ("XEgg", egg), ("XToasted", toasted)):
            me[name] = [None, v]
        world.call(me, "ShowSpare", I=1)
        check(spares[1], cucs[SIX:], bitten, butter, cheese, cucumbers, egg, toasted)
    assert spares[0]["bread"]["at"] is None and spares[0]["bread"]["StaticMeshComponent"]["shape"] is None, "only that row"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
