"""#3525: RenderPile of python/furniture_fabric_graph.py run without Unreal (graph_sim.py): which of a rug's meshes each choice
shows, and how far the rug's top moves, as in src/furniture.js bindRugMaterials.

    python3 tools/unreal-engine/tests/furniture_rug_test.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402

FLOWERS, PLUSH = "rug-flowers", "rug-longpile-bluegrey"
PILE = 4.5


def run():
    fabric = sim.load("furniture_fabric_graph")
    pp = fabric.pp
    bp = sim.Blueprint(fabric.ME.split(".")[0].rstrip(":"))
    pp.variables(bp, fabric.VARIABLES)
    moved = []
    for name in ("RaiseOne", "RaisePiece", "LiftRugThings", "LiftRugTop"):
        pp.function(bp, name)
    pp.function(bp, "ReliftRug", [("Rug", pp.INT), ("Delta", pp.REAL)])
    fabric.render_pile(bp)
    # the living-room rug with its plush, Livia's with the rug with flowers, and one without a mesh of its own
    flat, shag = [[sim.Obj(f"{kind} {i}", shown=kind == "flat") for i in range(3)] for kind in ("flat", "shag")]
    tall = [sim.Obj("plush", shown=False), sim.Obj("flowers", shown=False), None]
    hub = sim.Obj(bp, PileTextile=[0, 1, 2], PileRow=[3, 4, 5], PileFlat=flat, PileShag=shag, PileTall=tall, PileTallChoice=[PLUSH, FLOWERS, ""],
                  PileTallLift=[PILE, -0.4, 0.0], PileShagKeys=["a|shag", "b|shag", "c|shag"], PileLift=[0.0] * 3, PileHeight=PILE,
                  FabricShown=["original"] * 6, FabricMaterials={f"{key}|shag/{choice}": choice for key in "abc" for choice in ("original", "rug-check")})
    world = sim.World({
        "SceneComponent:SetVisibility": lambda target, /, bNewVisibility, bPropagateToChildren: target.__setitem__("shown", bNewVisibility),
        "PrimitiveComponent:SetMaterial": lambda target, /, ElementIndex, Material: target.__setitem__("worn", Material),
        "KismetSystemLibrary:IsValid": lambda Object: Object is not None,
    })

    def choose(row, choice):
        hub["FabricShown"][row] = choice
        world.call(hub, "RenderPile", Row=row)
        k = row % 3
        return [name for name, mesh in (("flat", flat[k]), ("shag", shag[k]), ("own", tall[k])) if mesh and mesh["shown"]], hub["PileLift"][k]

    assert choose(1, FLOWERS) == (["own"], -0.4)
    assert choose(4, "pile-long") == (["own"], -0.4)  # (the other rug has no long pile to choose)
    assert choose(1, "rug-check") == (["shag"], PILE) and shag[1]["worn"] == "rug-check"
    assert choose(1, FLOWERS) == (["own"], -0.4)
    assert choose(4, "original") == (["own"], -0.4)
    assert choose(1, "original") == (["flat"], 0.0)
    assert choose(0, PLUSH) == (["own"], PILE) and choose(0, "original") == (["flat"], 0.0)
    assert choose(0, FLOWERS) == (["flat"], 0.0)  # (never offered there)
    assert choose(2, "") == (["flat"], 0.0) and choose(5, "pile-long") == (["shag"], PILE)
    print("OK: each rug shows one mesh, at its own height")


if __name__ == "__main__":
    run()
