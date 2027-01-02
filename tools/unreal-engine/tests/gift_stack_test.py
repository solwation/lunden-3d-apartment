"""#3097: Santa's parcels on each other (python/gift_stack.py) and the arms round a hugged Pingping (hand_motion.py HugGrip) without
Unreal (graph_sim.py).

    python3 tools/unreal-engine/tests/gift_stack_test.py
"""
import math
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

ME, FIRST, STEP = "/Game/Test/Hand", 2, 12.3
near = lambda a, b, by=1e-6: all(abs(x - y) <= by for x, y in zip(a, b))  # noqa: E731


class Room:
    """A hand with two other things and six parcels; `at` puts a parcel down."""

    def __init__(self):
        m = sim.load("gift_stack")
        pp, slots = m.pp, m.santa_hand.SLOTS
        assert m.measures()["stack"]["step"] == STEP
        bp = self.bp = sim.Blueprint(ME)
        pp.variables(bp, {**m.VARIABLES, "Held": pp.INT, "HeldActor": m.inventory.ACTOR, "HitActor": m.inventory.ACTOR, "Eye": pp.VEC, "Ahead": pp.VEC, "Reach": pp.REAL,
                          "HitDistance": pp.REAL, "SlotItems": pp.array(pp.INT), "HomeKnown": pp.array(pp.BOOL), "HomeLocation": pp.array(pp.VEC),
                          "HomeRotation": pp.array(pp.ROT), "PlaceLocation": pp.VEC, "PlaceRotation": pp.ROT})
        m.build(bp, ME)
        assert set(bp.functions) == set(m.FUNCTIONS)
        n = FIRST + slots
        items = [{"id": "cup"}, {"id": "pan"}] + [{"id": f"santa-gift-{k}"} for k in range(slots)]
        self.things, self.boxes = [sim.Obj(f"thing {i}") for i in range(n)], [sim.Obj(f"box {i}") for i in range(n)]
        self.place = {id(t): sim.Place((0.0, 0.0, -5000.0 - 100 * i), sim.Turn.make()) for i, t in enumerate(self.things)}
        self.home_aim, self.saved, self.masked, parent = False, {}, set(), {id(b): t for b, t in zip(self.boxes, self.things)}
        self.me = sim.Obj(bp, **{**m.defaults(items), "Held": -1, "Reach": 250.0, "HitDistance": 250.0, "SlotItems": [-1] * 5, "HomeKnown": [False] * n,
                                 "HomeLocation": [(0.0, 0.0, 0.0)] * n, "HomeRotation": [sim.Turn.make()] * n, "Eye": (0.0, 0.0, 160.0)})
        assert self.me["GiftFirst"] == FIRST

        def move(target, /, NewLocation, **_):
            self.place[id(target)] = {**self.place[id(target)], "Location": NewLocation}
        self.world = sim.World({
            "TopThing": lambda Index: {"Thing": self.things[Index]}, "AimsHome": lambda: {"Aims": self.home_aim}, "IsFurnitureMasked": lambda Thing: {"Masked": id(Thing) in self.masked},
            "K2_GetActorLocation": lambda target, /: self.place[id(target)]["Location"], "K2_GetActorRotation": lambda target, /: self.place[id(target)]["Rotation"],
            "GetTransform": lambda target, /: self.place[id(target)], "GetAttachParentActor": lambda target, /: parent.get(id(target)), "K2_SetActorLocation": move,
            "RememberHome": lambda Placed, Index, Thing, Returned: self.saved.__setitem__(Index, self.place[id(Thing)]["Location"])})

    def run(self, name):
        return self.world.call(self.me, name)

    def at(self, k, where, yaw=0.0):
        i = FIRST + k
        self.place[id(self.things[i])] = sim.Place(where, sim.Turn.make(yaw=yaw))
        self.me["HomeLocation"][i], self.me["HomeRotation"][i], self.me["HomeKnown"][i] = where, sim.Turn.make(yaw=yaw), True
        if self.me["Held"] == i:
            self.me["Held"], self.me["HeldActor"], self.me["SlotItems"][0] = -1, None, -1

    def take(self, k):
        """TryUse's order: AimGift, the take, SettleGifts."""
        self.me["HitActor"] = self.boxes[FIRST + k]
        self.run("AimGift")
        self.hold(FIRST + k)
        self.run("SettleGifts")

    def hold(self, i):
        self.me["Held"], self.me["HeldActor"], self.me["SlotItems"][0] = i, self.things[i], i
        self.place[id(self.things[i])] = sim.Place((1.0, 2.0, 140.0), sim.Turn.make())

    def look(self, to):
        d = tuple(b - a for a, b in zip(self.me["Eye"], to))
        self.me["Ahead"] = tuple(v / math.hypot(*d) for v in d)
        return self.run("StackSpot")["Found"]

    def where(self, k):
        return self.place[id(self.things[FIRST + k])]["Location"]


def spot():
    r = Room()
    r.at(0, (100.0, 0.0, 0.1), 30.0)
    top = (100.0, 0.0, 12.3)
    assert not r.look(top), "an empty hand"
    r.hold(0 + 1)
    assert not r.look(top), "the pan is no parcel"
    r.hold(FIRST + 1)
    assert r.look(top) and near(r.me["PlaceLocation"], (100.0, 0.0, 0.1 + STEP)) and abs(r.me["PlaceRotation"].yaw - 30.0) < 1e-6
    along = lambda a, d: (100.0 + a * math.cos(math.radians(d)), a * math.sin(math.radians(d)), 12.2)  # noqa: E731
    # the top is 8.1 × 7.1 cm from its middle, turned with the parcel
    assert r.look(along(7.9, 30)) and not r.look(along(8.4, 30)) and r.look(along(6.9, 120)) and not r.look(along(7.5, 120))
    r.at(2, (100.0, 0.0, 0.1 + STEP), 30.0)
    assert r.look((100.0, 0.0, 24.5)) and near(r.me["PlaceLocation"], (100.0, 0.0, 0.1 + 2 * STEP)), "the highest under the view"
    r.me["GiftOpened"][2] = True
    assert r.look(top) and near(r.me["PlaceLocation"], (100.0, 0.0, 0.1 + STEP)), "an opened toy carries nothing"
    r.me["HitDistance"] = 60.0
    assert not r.look(top), "something in front"
    r.me["HitDistance"], r.home_aim = 250.0, True
    assert r.look(top), "a parcel straight from Santa has no place of its own"
    r.me["HomeKnown"][FIRST + 1] = True
    assert not r.look(top), "its own place first"
    r.home_aim = False
    r.me["Ahead"] = (1.0, 0.0, 0.0)
    assert not r.run("StackSpot")["Found"], "looking level"
    r.me["GiftOpened"][1] = True
    assert not r.look(top), "an opened toy in the hand is put down as before"
    r.me["GiftOpened"][1], r.me["SlotItems"][1] = False, FIRST
    assert not r.look(top), "a parcel in a pocket"
    r.me["SlotItems"][1] = -1
    r.masked.add(id(r.things[FIRST]))
    assert not r.look(top), "a parcel hidden with the furniture"


def settle():
    r = Room()
    for k in range(4):
        r.at(k, (100.0, 50.0, 0.1 + k * STEP), 15.0)
    r.at(4, (130.0, 50.0, 0.1))
    r.take(1)
    assert [round(r.where(k)[2], 3) for k in (0, 2, 3, 4)] == [0.1, 12.4, 24.7, 0.1] and set(r.saved) == {FIRST + 2, FIRST + 3}
    assert near(r.me["HomeLocation"][FIRST + 2], r.where(2)) and near(r.saved[FIRST + 3], r.where(3))
    # its own place is taken by the one that came down: home is now on top of the pile
    r.run("GiftHome")
    assert near(r.me["HomeLocation"][FIRST + 1], (100.0, 50.0, 0.1 + 3 * STEP)) and abs(r.me["HomeRotation"][FIRST + 1].yaw - 15.0) < 1e-6
    r.run("GiftHome")
    assert near(r.me["HomeLocation"][FIRST + 1], (100.0, 50.0, 0.1 + 3 * STEP)), "once"
    # into the pocket, and the lowest taken: the home of the carried one follows the pile
    r.me["SlotItems"][1] = FIRST + 1
    r.take(0)
    assert [round(r.where(k)[2], 3) for k in (2, 3)] == [0.1, 12.4] and near(r.me["HomeLocation"][FIRST + 1], (100.0, 50.0, 0.1 + 2 * STEP))
    assert near(r.where(1), (1.0, 2.0, 140.0)), "a carried parcel stays in the hand"
    # the top one: nothing moves. A refused take (full pockets): nothing either
    r.at(0, (300.0, 0.0, 0.1))
    r.saved.clear()
    r.take(3)
    assert not r.saved and round(r.where(2)[2], 3) == 0.1
    r.at(3, (100.0, 50.0, 0.1 + STEP))
    r.hold(FIRST + 4)
    r.me["HitActor"] = r.boxes[FIRST + 2]
    r.run("AimGift")
    r.run("SettleGifts")
    assert not r.saved
    r.me["HitActor"] = None
    r.run("AimGift")
    assert r.me["StackOn"] is None


def hug():
    m = sim.load("hand_motion")
    bp = sim.Blueprint(ME)
    m.pp.variables(bp, {"HugRest": m.VARIABLES["HugRest"], "HeldActor": m.ACTOR})
    m.hug_grip(bp)
    rest = sim.Place((55.0, 0.0, -45.0), sim.Turn.make(yaw=180.0))
    now, at = {"T": rest}, (50.215, 18.8, -39.307)
    world = sim.World({"K2_GetRootComponent": lambda: "root", "GetRelativeTransform": lambda target, /: now["T"]})
    me = sim.Obj(bp, HugRest=rest, HeldActor=sim.Obj("pingping"))
    grip = lambda: world.call(me, "HugGrip", At=at)["To"]  # noqa: E731
    assert near(grip(), at), "at rest the arms keep his grips"
    now["T"] = sim.Place((45.0, 0.0, -43.0), rest["Rotation"])
    assert near(grip(), (40.215, 18.8, -37.307)), "pulled in"
    now["T"] = sim.Place(rest["Location"], rest["Rotation"], (1.0, 0.8, 1.0))
    assert near(grip(), (at[0], 0.8 * 18.8, at[2])), "squashed"


if __name__ == "__main__":
    spot()
    settle()
    hug()
    print("gift_stack_test OK: places on a parcel, a pile that comes down, homes, and the arms round a hug")
