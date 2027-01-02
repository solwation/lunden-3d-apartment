"""#3581: python/build_digging.py's BP_LundenDigging without Unreal (graph_sim.py): where the spade digs and where it does not, the
stabs beside the web's own (digging-web.mjs), the hole and how its grass closes, the worms on grass, in the hand and after a hedgehog,
and the save. Needs node.

    python3 tools/unreal-engine/tests/digging_test.py
"""
import json
import math
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

DT = 1 / 30


class Yard:
    """The station with a hand, a lawn (x > 0; paving at x < 0, 20 cm up on a table at x > 5000) and a save."""

    def __init__(self, digging, rows, saved=None):
        self.m, self.rows = digging, rows
        pp = digging.pp
        bp = self.bp = sim.Blueprint(digging.CONTROL)
        pp.variables(bp, digging.VARS)
        self.counted, self.said, self.played = [], [], []

        def count(bp):
            g, p = pp.function(bp, "CountStat", [("Key", pp.STRING), ("Amount", pp.INT)])
            g.run("KismetSystemLibrary:TestCount", Key=p["Key"], Amount=p["Amount"])
        digging.u.Vector = lambda x, y, z: (x, y, z)
        digging.install(bp, rows, object(), count)
        assert set(bp.functions) == set(digging.FUNCTIONS), set(bp.functions) ^ set(digging.FUNCTIONS)
        part = lambda name: sim.Obj(name, StaticMeshComponent=sim.Obj(name + " part"))  # noqa: E731
        ids = rows["worm"]["ids"]
        toys, worms, holes = [part("spade"), part("bucket")], [part(i) for i in ids], [part(f"hole {n}") for n in range(rows["maxHoles"])]
        boxes = [sim.Obj(f"box {i}", Tags=["carry:" + i]) for i in ids]
        self.at = {id(a): (0.0, 0.0, -5000.0) for a in worms + holes}
        self.turn, self.hidden, self.mesh, self.scale, self.rel = {}, {}, {}, {}, {}
        self.sky = sim.Obj("sky", Rain=0.0)
        self.me = sim.Obj(bp, **digging.defaults(rows), Toys=toys, ToyBoxes=[sim.Obj("b0"), sim.Obj("b1")], ToyDown=["down0", "down1"], ToyUp=["up0", "up1"],
                          Worms=worms, WormBoxes=boxes, Holes=holes, WormMesh="lying", WormHeldMesh="hanging", DigSounds=["a", "b", "c"], Sky=self.sky)
        self.held_at, self.held_turn = (51.9, 18.6, -15.4), sim.Turn.make(pitch=20.0, yaw=170.0)
        self.hand = sim.Obj("hand", HomeReady=True, Held=-1, HeldActor=None, SlotActors=[None] * 5, SlotItems=[-1] * 5, ItemTags=ids + ["spade"],
                            HeldLocation=[(0.0, 0.0, 0.0)] * len(ids) + [self.held_at], HeldRotation=[sim.Turn.make()] * len(ids) + [self.held_turn])
        self.save = saved if saved is not None else sim.Obj("save", PlayerId="p", KitchenValues={})
        self.pawn, self.eye, self.crouch, self.roll, self.snow, self.utc, self.homes = (0.0, 0.0, 90.0), (0.0, 0.0, 160.0), False, 0.0, 0.0, 1.8e9, {}
        pawn, step, camera = sim.Obj("pawn"), sim.Obj("step"), sim.Obj("camera")
        where = {id(pawn): lambda: self.pawn}

        def component(target, /, ComponentClass):
            return self.hand if "LundenHand" in ComponentClass else step

        def info(Location):
            lawn = Location[0] > 0
            return {"Surface": "grass" if lawn else "hard", "Where": "ground", "Road": Location[0] < -9000, "Stairs": False, "Outdoor": True, "Code": 0}

        def transform(target, /, NewTransform, **_):
            self.at[id(target)], self.turn[id(target)], self.scale[id(target)] = NewTransform["Location"], NewTransform["Rotation"], NewTransform["Scale"]

        def pose(target, /, NewLocation, NewRotation, **_):
            self.at[id(target)], self.turn[id(target)] = NewLocation, NewRotation
        self.world = sim.World({
            "GetPlayerCharacter": lambda PlayerIndex: pawn, "GetPlayerController": lambda PlayerIndex: sim.Obj("pc"), "GetPlayerCameraManager": lambda PlayerIndex: camera,
            "GetCameraLocation": lambda: self.eye, "GetComponentByClass": component, "StepInfo": info, "FeetLocation": lambda: {"Location": (*self.pawn[:2], 0.0)},
            "K2_GetActorLocation": lambda target, /: where[id(target)]() if id(target) in where else self.at[id(target)],
            "K2_GetActorRotation": lambda target, /: self.turn.get(id(target), sim.Turn.make()), "K2_SetActorTransform": transform, "K2_SetActorLocationAndRotation": pose,
            "SetActorHiddenInGame": lambda target, /, bNewHidden: self.hidden.__setitem__(id(target), bNewHidden), "SetActorEnableCollision": lambda **_: None,
            "SetStaticMesh": lambda target, /, NewMesh: self.mesh.__setitem__(id(target), NewMesh), "ActorHasTag": lambda who, /, Tag: any(who is box and Tag in box["Tags"] for box in boxes),
            "K2_SetActorRelativeLocation": lambda NewRelativeLocation, **_: self.rel.__setitem__("at", NewRelativeLocation),
            "K2_SetActorRelativeRotation": lambda NewRelativeRotation, **_: self.rel.__setitem__("turn", NewRelativeRotation),
            "GetMovementComponent": lambda: sim.Obj("walk"), "IsCrouching": lambda: self.crouch, "GetScalarParameterValue": lambda **_: self.snow,
            "UtcNow": lambda: self.utc, "MakeDateTime": lambda **_: 0, "Subtract_DateTimeDateTime": lambda A, B: A - B, "GetTotalSeconds": lambda A: A,
            "Say": lambda Text: self.said.append(Text), "TestCount": lambda Key, Amount: self.counted.append(Key), "RandomFloat": lambda: self.roll,
            "PlaySoundAtLocation": lambda Sound, Location: self.played.append(Sound), "RememberHome": lambda Placed, Index, Thing, Returned: self.homes.__setitem__(Index, None if Returned else self.at[id(Thing)]),
            "LoadSave": lambda: {"Save": self.save}, "WriteSave": lambda Save: None})

    def step(self, seconds=DT, each=None):
        for _ in range(max(1, round(seconds / DT))):
            self.utc += DT
            self.world.call(self.me, "Step", Dt=DT)
            if each:
                each()

    def take(self, thing, index):
        self.hand["Held"], self.hand["HeldActor"] = index, thing
        self.hand["SlotActors"][0], self.hand["SlotItems"][0] = thing, index

    def drop(self, thing, at):
        self.hand["Held"], self.hand["SlotItems"] = -1, [-1] * 5
        self.at[id(thing)] = at

    def dig(self, at, normal=(0.0, 0.0, 1.0), lawn=True):
        return self.world.call(self.me, "Dig", Held=self.hand["HeldActor"], Location=at, Normal=normal, Lawn=lawn)["Used"]

    def spade(self):
        self.take(self.me["Toys"][0], len(self.rows["worm"]["ids"]))


def refusals(make):
    y = make()
    y.step()
    y.take(y.me["Toys"][1], 3)
    assert not y.dig((100.0, 0.0, 0.0)) and not y.said, "a bucket does not dig"
    y.spade()
    y.step()
    assert y.said == [y.m.HINT] and y.mesh[id(y.me["Toys"][0]["StaticMeshComponent"])] == "up0"
    y.step(0.5)
    assert len(y.said) == 1, "the hint comes once"
    x0, y0, x1, y1 = y.rows["sandboxes"][0]
    for at, why in (((-100.0, 0.0, 0.0), "hard"), ((-9100.0, 9000.0, 0.0), "road"), (((x0 + x1) / 2, (y0 + y1) / 2, 0.0), "sand"),
                    (((y.rows["beds"][0][0] + y.rows["beds"][0][2]) / 2, (y.rows["beds"][0][1] + y.rows["beds"][0][3]) / 2, 0.0), "bed")):
        assert not y.dig(at) and y.said[-1] == why, (at, why, y.said)
    y.snow = 1.0
    assert not y.dig((100.0, 0.0, 0.0)) and y.said[-1] == "frozen"
    y.snow, y.crouch, n = 0.0, True, len(y.said)
    assert not y.dig((100.0, 0.0, 0.0)) and not y.dig((100.0, 0.0, 0.0), lawn=False) and len(y.said) == n, "crouching or on a table it is put down"
    assert y.me["DigT"] < 0


def stabs(make, web):
    y = make()
    y.step()
    y.spade()
    y.step()
    assert y.dig((100.0, 0.0, 0.0)) and y.me["DigT"] == 0
    y.roll = 0.99  # no worm
    p0, r0 = web["held"]["pos"], web["held"]["rot"]
    for (k0, *_), (k, x, up, z, tip) in zip(web["steps"], web["steps"][1:-1]):
        y.world.call(y.me, "TickDig", Dt=(k - k0) * y.rows["seconds"])
        ours = [a - b for a, b in zip(y.rel["at"], y.held_at)]
        want = (-100 * (z - p0["z"]), 100 * (x - p0["x"]) / (100 * p0["x"]) * y.held_at[1], 100 * (up - p0["y"]))
        assert max(abs(a - b) for a, b in zip(ours, want)) < 0.01, (k, ours, want)
        assert abs(y.me["DigOffset"][0] - ours[0]) < 1e-6
        # web: a turn by `tip - r0.x` about the camera's right before the held pose's own; its forward goes up
        angle = math.degrees(math.acos(max(-1.0, min(1.0, (sum(a * b for p, q in zip((y.held_turn.inverse() * y.rel["turn"]).axes, sim.Turn.make().axes) for a, b in zip(p, q)) - 1) / 2))))
        assert abs(angle - math.degrees(tip - r0["x"])) < 0.01, (k, angle)
        assert (y.held_turn.inverse() * y.rel["turn"]).apply((1.0, 0.0, 0.0))[2] >= 0
    assert y.played == ["a", "b", "c"], y.played
    y.world.call(y.me, "TickDig", Dt=1.0)
    assert y.me["DigT"] < 0 and y.rel["at"] == y.held_at and y.me["DigOffset"] == (0.0, 0.0, 0.0) and y.said[-1] == "none"
    assert y.dig((120.0, 10.0, 0.0)) and y.said[-1] == "near" and y.me["DigT"] < 0
    # walking off, or letting go of it, stops the digging
    for stop in (lambda: setattr(y, "pawn", (70.0, 0.0, 90.0)), lambda: y.hand.__setitem__("Held", -1)):
        y.pawn = (0.0, 0.0, 90.0)
        y.spade()
        assert y.dig((300.0, 0.0, 0.0))
        y.step(0.4)
        stop()
        y.step(3.0)
        assert y.me["DigT"] < 0 and sum(t > 0 for t in y.me["HoleT"]) == 1


def holes(make):
    y = make()
    y.step()
    y.spade()
    y.roll, y.eye = 0.0, (100.0, 200.0, 160.0)
    up = (0.1, 0.0, math.sqrt(0.99))
    assert y.dig((100.0, 0.0, 0.0), up)
    y.step(2.6)
    turf = y.me["Holes"][0]
    assert y.hidden[id(turf)] is False and y.counted == ["wormsDug"] and y.said[-1] == "found"
    side = y.turn[id(turf)].apply((0.0, 1.0, 0.0))
    assert math.dist(y.turn[id(turf)].apply((0.0, 0.0, 1.0)), up) < 1e-6 and side[1] > 0.99, side  # its front (the web's +z) toward the one who dug
    worm = y.me["Worms"][0]
    at = y.at[id(worm)]
    assert y.hidden[id(worm)] is False and abs(math.dist(at[:2], (100.0, 0.0)) - y.rows["besideCm"]) < 0.01 and at[1] > 0 and y.homes[0] == at, at
    # the web's worm lies at the hole's yaw + 1.2 rad: here the hole's front (0, 1) is the web's yaw 0
    along = y.turn[id(worm)].apply((0.0, 1.0, 0.0))
    assert math.dist(along, (math.sin(1.2), math.cos(1.2), 0.0)) < 1e-6, along
    assert y.me["Lying"] == [worm]
    # the grass closes: whole until `fade` is left, half gone in its middle, then away
    y.utc += y.rows["regrow"] - y.rows["fade"] - 20
    y.step(1.0)
    assert y.scale[id(turf)] == (1.0, 1.0, 1.0)
    y.utc += 20 + y.rows["fade"] / 2
    y.step(1.0)
    assert 0.4 < y.scale[id(turf)][2] < 0.52 and y.hidden[id(turf)] is False
    y.utc += y.rows["fade"]
    y.step(1.0)
    assert y.hidden[id(turf)] is True and y.me["HoleT"][0] == 0
    # the seventeenth hole takes the oldest one's turf; fifteen worms are as many as there are; rain makes worms likelier
    y = make()
    y.step()
    y.spade()
    y.me["WormStay"] = [1e9] * len(y.me["Worms"])
    for n in range(y.rows["maxHoles"] + 1):
        y.utc += 1
        assert y.dig((100.0 + 50 * n, 0.0, 0.0))
        y.step(2.6)
        y.me["WormStay"] = [1e9] * len(y.me["Worms"])
    assert all(t > 0 for t in y.me["HoleT"]) and y.me["HoleAt"][0][0] == 100.0 + 50 * y.rows["maxHoles"]
    assert all(y.me["WormUsed"]) and y.said[-1] == "many" and len(y.counted) == len(y.me["Worms"])
    y = make()
    y.step()
    y.spade()
    y.roll, y.sky["Rain"] = (y.rows["chance"] + y.rows["wet"]) / 2, 0.0
    y.dig((100.0, 0.0, 0.0))
    y.step(2.6)
    assert y.said[-1] == "none"
    y.sky["Rain"] = 0.5
    y.step(1.0)
    y.sky["Rain"] = 0.0
    y.dig((200.0, 0.0, 0.0))
    y.step(2.6)
    assert y.said[-1] == "found"


def worms(make):
    y = make()
    y.step()
    lay = lambda at: y.world.call(y.me, "LayWorm", At=at, Yaw=0.0)  # noqa: E731
    lay((500.0, 0.0, 0.0))
    worm, stay, burrow = y.me["Worms"][0], y.rows["stay"], y.rows["burrow"]  # (the random stay is the middle of its range here)
    y.step(stay - 1)
    assert y.me["Lying"] == [worm] and y.me["WormDown"][0] == 0
    for _ in range(10):  # a hedgehog on its way keeps it up
        y.world.call(y.me, "ClaimWorm", Thing=worm)
        y.step(0.5)
    assert y.me["Lying"] == [worm]
    for _ in range(round(2.5 / DT)):
        if y.me["WormDown"][0] == 0:
            y.step()
    assert y.me["Lying"] == [] and y.me["WormDown"][0] > 0, "then it goes down, and no hedgehog runs for it"
    path = []
    y.step(burrow - 0.1, lambda: path.append((y.at[id(worm)], y.turn[id(worm)].apply((0.0, 1.0, 0.0)))))
    top = [max(at[2] + s * d[2] * 5 for s in (-1, 1)) for at, d in path]
    assert max(top) < 3.5 and top[-1] < 0.5 and path[-1][0][2] < -3 and path[-1][1][2] < -0.9, (max(top), path[-1])
    assert all(math.dist(a[0], b[0]) < 0.3 for a, b in zip(path, path[1:])), "no jumps"
    assert math.dist(path[0][0], (500.0, 0.0, 0.0)) < 0.1
    y.step(1.5)
    assert not y.me["WormUsed"][0] and y.hidden[id(worm)] is True and y.homes[0] is None
    # eaten; in the hand it hangs and lives on; on paving or a table it stays, on grass it starts again
    lay((500.0, 0.0, 0.0))
    y.step()
    y.world.call(y.me, "EatWorm", Thing=worm)
    assert y.me["Lying"] == [] and not y.me["WormUsed"][0] and y.hidden[id(worm)] is True
    lay((500.0, 0.0, 0.0))
    y.step(20)
    y.take(worm, 0)
    y.step(stay * 2)
    assert y.mesh[id(worm["StaticMeshComponent"])] == "hanging" and y.me["Lying"] == [] and y.me["WormUsed"][0]
    for at, grass in (((-500.0, 0.0, 0.0), False), ((500.0, 0.0, 75.0), False), ((*[sum(y.rows["sandboxes"][0][i::2]) / 2 for i in (0, 1)], 12.0), False), ((500.0, 0.0, 0.0), True)):
        y.take(worm, 0)
        y.step()
        y.drop(worm, at)
        y.step(stay - 2)
        assert y.mesh[id(worm["StaticMeshComponent"])] == "lying" and y.me["WormGrass"][0] is grass and y.me["WormUsed"][0] and y.me["WormDown"][0] == 0, at
    y.step(burrow + 3)
    assert not y.me["WormUsed"][0]


def saving(make):
    y = make()
    y.step()
    y.spade()
    y.dig((100.0, 0.0, 0.0), (0.1, 0.0, math.sqrt(0.99)))
    y.step(2.6)
    again = make(y.save)
    again.utc = y.utc + 30
    again.at[id(again.me["Worms"][0])] = y.at[id(y.me["Worms"][0])]  # (the hand puts it back there)
    again.step()
    assert abs(again.me["HoleT"][0] - y.me["HoleT"][0]) < 1e-6 and math.dist(again.me["HoleUp"][0], y.me["HoleUp"][0]) < 1e-9
    assert again.hidden[id(again.me["Holes"][0])] is False and again.me["WormUsed"][0] and again.me["WormGrass"][0] and again.hidden[id(again.me["Worms"][0])] is False
    assert sum(again.me["WormUsed"]) == 1 and sum(t > 0 for t in again.me["HoleT"]) == 1
    late = make(y.save)
    late.utc = y.utc + 3600
    late.step()
    assert late.me["HoleT"][0] == 0 and not late.me["WormUsed"][0], "long ago: the grass is whole, and a worm without a place is free"


def hedgehog(make):
    """hedgehogs.py Yard: it smells what lies on the grass, keeps the worm it is after up, and what it has bitten is gone."""
    y = make()
    y.step()
    hedgehogs = sys.modules["hedgehogs"]
    bp = sim.Blueprint("/Game/Lunden/Generated/SiteWorld/BP_LundenHedgehog")
    hedgehogs.pp.variables(bp, hedgehogs.VARS)
    hedgehogs.yard(bp, object())
    y.world.answers["GetActorOfClass"] = lambda ActorClass: y.me
    brain = sim.Obj(bp, Worms=[], Eaten=[])
    y.world.call(y.me, "LayWorm", At=(500.0, 0.0, 0.0), Yaw=0.0)
    y.step()
    worm = y.me["Worms"][0]
    y.world.call(brain, "Yard")
    assert list(brain["Worms"]) == [worm] and y.me["WormClaim"][0] == 0
    brain["Worm"] = worm
    y.world.call(brain, "Yard")
    assert y.me["WormClaim"][0] == 1.0
    brain["Eaten"] = [worm]
    y.world.call(brain, "Yard")
    assert brain["Eaten"] == [] and brain["Worms"] == [] and not y.me["WormUsed"][0]


def main():
    made = subprocess.run(["node", str(Path(__file__).with_name("digging-web.mjs"))], capture_output=True, text=True, check=True, cwd=ENGINE.parents[1])
    web = json.loads(made.stdout.splitlines()[-1])
    digging = sim.load("build_digging")
    make = lambda saved=None: Yard(digging, web["rows"], saved)  # noqa: E731
    refusals(make)
    stabs(make, web)
    holes(make)
    worms(make)
    saving(make)
    hedgehog(make)
    print("DIGGING_OK: refusals, stabs beside the web's, holes, worms, the save and a hedgehog's meal")


if __name__ == "__main__":
    main()
