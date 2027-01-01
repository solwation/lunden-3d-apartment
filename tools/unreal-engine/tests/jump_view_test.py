"""#3537: python/jump_view.py run without Unreal (graph_sim.py): our own figure on the e-scooter in the jump's camera.

    python3 tools/unreal-engine/tests/jump_view_test.py
"""
import json
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

CONTRACT = json.loads((ENGINE / "scooter-contract.json").read_text(encoding="utf-8"))


class Game:
    """The level's mirror with our figure, and a scooter that calls it."""

    def __init__(self, module, body=True):
        pp = module.pp
        bp = sim.Blueprint(module.MIRROR)
        pp.variables(bp, {"FirstPersonRest": ("object", "Actor")})
        module.install(bp)
        self.look = sim.Obj("look")
        self.mirror = sim.Obj(bp, FirstPersonRest=sim.Obj("own body", Look=self.look) if body else None)
        ride = sim.Blueprint("/Game/Test/Scooter")
        for name, seen in (("Out", True), ("Back", False)):
            g, p = pp.function(ride, name, [("Yaw", pp.REAL)])
            module.call(g, seen, p["Yaw"])
        self.scooter, self.there = sim.Obj(ride), True
        self.world = sim.World({"GetActorOfClass": lambda ActorClass: self.mirror if self.there else None})

    def call(self, name, yaw=0.0):
        self.world.call(self.scooter, name, Yaw=yaw)


def test_out_and_back(module):
    game = Game(module)
    game.call("Out", 75.0)
    hands = CONTRACT["peerHands"]
    assert game.mirror["JumpSeen"] and game.mirror["JumpYaw"] == 75.0 and game.look["GymAlpha"] == 1.0
    assert [tuple(game.look[n]) for n in ("GymHandL", "GymHandR", "GymPoleL", "GymPoleR")] == [tuple(map(float, hands[k])) for k in ("left", "right", "poleL", "poleR")]
    game.call("Back")
    assert not game.mirror["JumpSeen"] and game.look["GymAlpha"] == 0.0


def test_before_the_figure_is_there(module):
    game = Game(module, body=False)
    game.call("Out", 10.0)
    assert game.mirror["JumpSeen"]  # Update makes the figure; the next frame gives it its hands
    game.there = False
    game.call("Back")


if __name__ == "__main__":
    module = sim.load("jump_view")
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test(module)
            print("ok", name[5:].replace("_", " "))
