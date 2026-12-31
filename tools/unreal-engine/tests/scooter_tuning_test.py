"""#3473: scooter_ride.py's shared tuning run without Unreal (graph_sim.py): tuned for everybody, half an hour after the last ride.

    python3 tools/unreal-engine/tests/scooter_tuning_test.py
"""
import json
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

CONTRACT = json.loads((ENGINE / "scooter-contract.json").read_text(encoding="utf-8"))
MIN = 60.0


class Game:
    def __init__(self, module, online=True):
        bp = sim.Blueprint(module.ride.ME.rstrip(":"))
        module.pp.variables(bp, {**module.VARIABLES, "UseId": module.pp.STRING})
        module.shared_tuning(bp, CONTRACT)
        self.me, self.now, self.rows, self.sent = sim.Obj(bp, UseId="scooter-1"), 50.0, "1\tme", []
        network = sim.Obj("network", PeerTableId="peers")
        self.world = sim.World({
            "GetRealTimeSeconds": lambda: self.now, "GetPlayerCharacter": lambda PlayerIndex: sim.Obj("player"),
            "GetComponentByClass": lambda ComponentClass: network if online else None,
            "GetTableEntrySourceString": lambda TableId, Key: self.rows, "WritePacket": lambda target, /, Packet: self.sent.append(Packet)})

    def tune(self):
        self.me["Tuned"], self.me["TuneProgress"] = True, 10.0
        self.world.call(self.me, "UseTuned")

    def read(self, minutes=0.0):
        self.now += minutes * MIN
        self.world.call(self.me, "ReadTuned")
        return self.me["Tuned"]


def test_alone(module):
    game = Game(module, online=False)
    assert game.read() is False
    game.world.call(game.me, "UseTuned")  # an ordinary scooter's ride
    assert game.me["TunedUntil"] == 0.0
    game.tune()
    assert game.read(29) is True
    game.world.call(game.me, "UseTuned")  # ridden: the time starts again
    assert game.read(29) is True and game.me["TuneProgress"] == 10.0
    assert game.read(2) is False and game.me["TuneProgress"] == 0.0


def test_the_room(module):
    game = Game(module)
    game.rows = "1\tme\nsk\tscooter-11\tscooter-13\t."
    assert game.read() is False
    game.rows = "1\tme\nsk\tscooter-1\tscooter-11\t."
    assert game.read() is True and game.sent == []
    game.world.call(game.me, "UseTuned")
    assert game.sent == ["shared\tsk\tscooter-1"]
    game.rows = "1\tme"
    assert game.read(31) is False
    game.me["TuneProgress"] = 4.0  # half a tuning of one's own is kept
    assert game.read() is False and game.me["TuneProgress"] == 4.0


if __name__ == "__main__":
    module = sim.load("scooter_ride")
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test(module)
            print("ok", name[5:].replace("_", " "))
