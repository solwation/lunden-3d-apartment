"""#3526: the Unreal bicycle without Unreal, beside the web's. Needs node.

    python3 tools/unreal-engine/tests/bicycle_parts_test.py

  * bicycle_parts.py cuts the real model (src/bikemodel.js) piece by piece; every piece must turn with what the web's `cyclePart` says;
  * the pivots build_yard_bicycle.py makes carry a grip, a wheel's rim and a pedal to where the web's bikePartMatrices() has them;
  * another player (peer_ride.py RideStep, graph_sim.py) sits with the hips where bikeride.js bikeSeat() has them and the hands on
    the web's grips, at three body sizes and in a leaning curve.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

WEB = r"""
import * as THREE from 'three';
import { bikeSolid, bikeSpokes, bikePartMatrices } from './src/bikemodel.js';
import { bikeGrip, bikeSeat } from './src/bikeride.js';
import { REST } from './src/config.js';
const mesh = (g) => ({ at: [...g.attributes.position.array], part: [...g.attributes.cyclePart.array] });
const moved = (ride, part, steered, p) => new THREE.Vector3(...p).applyMatrix4(bikePartMatrices(ride)[2 * part + steered]).toArray();
const ride = { wheel: -0.7, crank: -1.1, steer: 0.4 };
console.log(JSON.stringify({ meshes: { solid: mesh(bikeSolid(0x336699)), spokes: mesh(bikeSpokes()), far: mesh(bikeSpokes(0)) }, ride, seat: bikeSeat(0), sitting: REST.avatarSeat,
  grips: [1, -1].map((s) => bikeGrip(s, 0)),
  moved: { steer: [[0.289, 0.917, 0.261], moved(ride, 0, 1, [0.289, 0.917, 0.261])], front: [[0.7, 0.5, 0.02], moved(ride, 2, 1, [0.7, 0.5, 0.02])],
    rear: [[-0.7, 0.5, 0.02], moved(ride, 1, 0, [-0.7, 0.5, 0.02])], 'pedal-up': [[-0.1, 0.47, 0.15], moved(ride, 5, 0, [-0.1, 0.47, 0.15])],
    'pedal-down': [[-0.1, 0.13, -0.15], moved(ride, 4, 0, [-0.1, 0.13, -0.15])], crank: [[-0.12, 0.4, 0.07], moved(ride, 3, 0, [-0.12, 0.4, 0.07])] } }));
"""
NAMES = {1: "rear", 2: "front", 3: "crank", 4: "pedal-down", 5: "pedal-up"}


def near(a, b, off=0.02):
    assert math.dist(a, b) <= off, (a, b)


def web():
    run = subprocess.run(["node", "--input-type=module", "-e", WEB], cwd=ENGINE.parents[1], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


class Id:
    def __init__(self, n): self.id_value = n


class Mesh:
    """A mesh description of unwelded triangles in the bike's own frame, as the importer leaves it (cm: forward, right, up)."""

    def __init__(self, at):
        self.points = [(at[i] * 100, at[i + 2] * 100, at[i + 1] * 100) for i in range(0, len(at), 3)]

    def get_triangle_count(self): return len(self.points) // 3
    def get_triangle_vertices(self, t): return [Id(0), Id(0), Id(0), *(Id(3 * t + k) for k in range(3))]


def cutting(cut, data):
    """Every triangle's class beside the web's."""
    cut.u.TriangleID = lambda n: n
    for name, mesh in data["meshes"].items():
        desc = Mesh(mesh["at"])
        groups, triangles, points = cut.pieces(desc, [(x, y, z) for x, z, y in desc.points])
        seen = {}
        for tris in groups.values():
            corners = [points[c] for c in {c for t in tris for c in triangles[t]}]
            kind = cut.classify_piece(corners)
            if kind == "fixed" and cut.steered(corners):
                kind = "steer"
            for t in tris:
                part, turns = mesh["part"][6 * t:6 * t + 2]
                want = NAMES.get(part) or ("steer" if turns else "fixed")
                assert kind == want, (name, kind, want, [[round(f(p[a] for p in corners), 1) for f in (min, max)] for a in range(3)])
            seen[kind] = seen.get(kind, 0) + len(tris)
        assert set(seen) == ({"rear", "front"} if "s" != name[1] and name != "solid" else set(cut.CLASSES)), (name, seen)
        print(f"{name}: {seen}")


def pivots(cut, data):
    """The actors' chain: pose > lean > steer > steered frame > front wheel; pose > rear; pose > crank > pedals."""
    place, turn = sim.Place, sim.Turn
    ride = {k: math.degrees(v) for k, v in data["ride"].items()}
    def about(at, rotation): return lambda p: tuple(a + b for a, b in zip(at, rotation.apply(tuple(x - y for x, y in zip(p, at)))))
    lean = turn.make(pitch=cut.STEER_TILT)
    inverse = turn.make(pitch=-cut.STEER_TILT)
    def steer(p):  # the pivot's own upright axis, leaned by its base: lean * yaw * lean^-1. The web's steer turns left, Unreal's yaw right
        q = tuple(a - b for a, b in zip(p, cut.STEER_PIVOT))
        return tuple(a + b for a, b in zip(cut.STEER_PIVOT, lean.apply(turn.make(yaw=-ride["steer"]).apply(inverse.apply(q)))))
    def spin(name, deg): return about(cut.PIVOTS[name], turn.make(pitch=deg))
    def pedal(name):
        return lambda p: spin("crank", ride["crank"])(spin(name, -ride["crank"])(p))
    chain = {"steer": steer, "front": lambda p: steer(spin("front", ride["wheel"])(p)), "rear": spin("rear", ride["wheel"]), "crank": spin("crank", ride["crank"]),
             "pedal-up": pedal("pedal-up"), "pedal-down": pedal("pedal-down")}
    for name, (rest, want) in data["moved"].items():
        cm = [(100 * x, 100 * z, 100 * y) for x, y, z in (rest, want)]
        near(chain[name](cm[0]), cm[1])


def rider(peer, data):
    bp = sim.Blueprint(peer.PEER)
    sim.sys.modules["player_parts"].variables(bp, {**peer.VARIABLES, "TagZ": "real", "SpeedCm": "real", "Pose": "int", "Child": "object", "Figure": "object", "NameTag": "object",
                                                       **{n: "object" for n in (*peer.COMPONENTS, *(x for row in peer.PARTS for x in row[1:3]))}})
    rig = sim.Blueprint("/Game/Lunden/Rig")
    sim.sys.modules["player_parts"].variables(rig, {"HeightScale": "real"})
    peer.install(bp, True, rig.path, lambda g, _: g.get("Child"))
    put = {}
    world = sim.World({"K2_GetActorLocation": lambda: (500.0, -200.0, 30.0), "K2_SetRelativeLocation": lambda **_: None,
                       "K2_SetRelativeRotation": lambda **_: None,
                       "K2_SetWorldLocation": lambda target, /, NewLocation, **_: put.__setitem__(target.name + " at", NewLocation),
                       "K2_SetWorldRotation": lambda target, /, NewRotation, **_: put.__setitem__(target.name, NewRotation),
                       "SetWorldScale3D": lambda target, /, NewScale: put.__setitem__(target.name + " size", NewScale)})
    contract = json.loads(peer.CONTRACT.read_text(encoding="utf-8"))
    (up, back), sit = data["seat"]["hip"], data["sitting"]
    for size, roll in ((1.0, 0.0), (1.1, 0.3), (0.7, -0.2)):
        me = sim.Obj(bp, Child=sim.Obj(rig, HeightScale=size), RideKind=1, RideYaw=40.0, RideRoll=roll, RideYawRate=0.0, RideLiftBike=54.0, RideLiftScooter=14.0,
                     **{n: sim.Obj(n) for n in ("Figure", "NameTag", *peer.COMPONENTS, *(p for _, p, _, _ in peer.PARTS))})
        world.call(me, "RideStep", Seconds=0.0)
        bike, figure, at = put["RideBike"], put["Figure"], put["Figure at"]
        assert put["RideBike size"] == (size,) * 3
        def web_at(forward, right, height): return tuple(a + b for a, b in zip((500.0, -200.0, 30.0), bike.apply(tuple(100 * size * n for n in (forward, right, height)))))
        def own(forward, right, height): return tuple(a + size * b for a, b in zip(at, figure.apply((forward, right, height))))
        near(own(0, 0, 100 * sit), web_at(back, 0, up), 0.2)
        for side, (left, height, forward) in zip(("left", "right"), data["grips"]):
            x, y, z = contract["peer"]["hands"][side]  # (the figure's component: x left, y forward, z up)
            near(own(y, -x, z), web_at(forward, -left, height), 0.3)


data = web()
cut = sim.load("bicycle_parts")
cutting(cut, data)
pivots(cut, data)
rider(sim.load("peer_ride"), data)
print("bicycle_parts_test ok")
