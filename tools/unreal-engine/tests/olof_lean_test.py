"""#3097: Olof's body on the car's motion, without Unreal (graph_sim.py): BP_LundenCar's Feel and BP_LundenOlof's Drive beside
the web's own at(), driveFeel (src/car.js) and bodyMotion (src/olofdrive.js) on a route with a cusp and bends. Needs node.

    python3 tools/unreal-engine/tests/olof_lean_test.py
"""
import json
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

DT = 1 / 30
# backs 6 m out round a bend, then drives off: straight, a left bend, a wide right one, a stop (web x, z in m)
WEB = r"""
import fs from 'node:fs';
import { OLOF_DRIVE as OD } from './src/config.js';
import { bodyMotion, curvature, curveWindow } from './src/olofdrive.js';
const text = fs.readFileSync('src/car.js', 'utf8').replaceAll('\r\n', '\n'), method = (head) => { const a = text.indexOf('\n  ' + head); return text.slice(a, text.indexOf('\n  }\n', a) + 4); };
const Car = new Function('OD', `return class {${method('at(d) {')}${method('driveFeel(')}}`)(OD); // (car.js itself needs a browser)
const pts = [[0, 0]], go = (yaw, step) => { const [x, z] = pts.at(-1); pts.push([x + Math.cos(yaw) * step, z - Math.sin(yaw) * step]); };
let yaw = Math.PI; for (let i = 0; i < 12; i++) go(yaw += i > 5 ? 0.06 : 0, 0.5);
const cusp = pts.length - 1; yaw -= Math.PI;
for (let i = 0; i < 90; i++) go(yaw += i > 20 && i < 35 ? 0.04 : i > 50 && i < 75 ? -0.03 : 0, 0.5);
const len = [0]; for (let i = 1; i < pts.length; i++) len.push(len[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
const path = { pts, len, revEnd: len[cusp] }, at = (d) => Car.prototype.at.call({ path }, d);
const feel = { drive: { steer: 0, accel: 0, lat: 0 } }, rows = []; let v = 0, d = 0;
while (d < len.at(-1) - 0.01) {
  const rev = d < path.revEnd, left = (rev ? path.revEnd : len.at(-1)) - d, want = Math.min(rev ? 1.5 : 7, Math.max(0.3, Math.sqrt(4 * left))), v0 = v, was = d;
  v += Math.sign(want - v) * Math.min(Math.abs(want - v), 3 * DT); d = Math.min(len.at(-1), d + v * DT);
  if (was < path.revEnd && d > path.revEnd) { d = path.revEnd; v = 0; }
  const back = d < path.revEnd || was < path.revEnd, [a, b] = curveWindow(d, len.at(-1), path.revEnd), k = curvature(at(a).yaw, at(b).yaw, a, b);
  Car.prototype.driveFeel.call(feel, DT, 0, (v - v0) / DT, v * v * (back ? -k : k), back, v);
  rows.push([d, v0, v, feel.drive.accel, feel.drive.lat, ...Object.values(bodyMotion(feel.drive.accel, feel.drive.lat))]);
}
const deg = (r) => r * 180 / Math.PI;
console.log(JSON.stringify({ rows, route: { length: 100 * len.at(-1), revEnd: 100 * path.revEnd, door: -1,
  points: pts.map(([x, z], i) => [100 * x, 100 * z, 0, -deg(at(len[i]).yaw), 0, 0, 100 * len[i], 0]) } }));
""".replace("DT", repr(DT))


def web():
    run = subprocess.run(["node", "--input-type=module", "-e", WEB], cwd=ENGINE.parents[1], capture_output=True, text=True, check=True)
    return json.loads(run.stdout.splitlines()[-1])


class Any(dict):
    def __missing__(self, key): return 1.0


def near(a, b, off, what):
    assert abs(a - b) <= off, (what, a, b)


def main():
    theirs = web()
    car_module = sim.load("build_car")
    pp, olof_module = car_module.pp, car_module.build_olof
    spec = {"lamps": Any(), "steering": {"ease": 5.0}, "parts": []}
    car_bp, bp, abp = sim.Blueprint(car_module.PATH), sim.Blueprint(olof_module.PATH), sim.Blueprint(olof_module.ABP)
    pp.variables(car_bp, car_module.variables(spec))
    car_module.build_functions(car_bp, spec)
    pp.variables(abp, olof_module.ABP_VARS)
    data = olof_module.contract()
    pp.variables(bp, {**{n: pp.REAL for n in ("LookT", "LookTo", "Look", "Pitch", "RevT", "ShoulderK", "WaveK", "DriveTime", "T", "Lean", "Roll")},
                      "SeesVisitor": pp.BOOL, "Joking": pp.BOOL, "Car": ("object", "Car"), "Figure": ("object", "Figure")})
    olof_module.drive(bp, data, pp.class_path(car_module.PATH))

    route = {k: v for k, v in car_module.route_values(theirs["route"]).items() if k != "Loc"}
    route["Loc"] = [tuple(p[:3]) for p in theirs["route"]["points"]]
    clip, anim = data["clip"], sim.Obj(abp)
    car = sim.Obj(car_bp, State=car_module.ARRIVING, Cursor=1, **route)
    olof = sim.Obj(bp, Car=car, Figure=sim.Obj("figure"), LookT=1e9)
    there = sim.Place((0.0, 0.0, 0.0), sim.Turn.make())
    world = sim.World({"K2_SetActorLocationAndRotation": lambda **_: None, "GetTransform": lambda: there, "GetPlayerCameraManager": lambda PlayerIndex: sim.Obj("eye"),
                       "GetCameraLocation": lambda: (5000.0, 0.0, 150.0), "GetAnimInstance": lambda: anim})
    D, most = data["drive"], [0.0, 0.0, 0.0, 0.0]
    for d, v0, v, accel, lat, lean, roll in theirs["rows"]:
        car.values.update(D=100 * d, Speed=100 * v, PrevSpeed=100 * v0, Reversing=100 * d < car["RevEnd"])
        world.call(car, "Place")
        world.call(car, "Feel", DeltaSeconds=DT)
        world.call(olof, "Drive", DeltaSeconds=DT)
        near(car["Accel"], accel, 1e-6, "accel")
        near(car["Lateral"], lat, 0.3, "lateral")  # (of 4 in the bend; the curvature is read at the route's points, half a metre apart here)
        near(olof["Lean"] * D["maxLean"], lean, 1e-6, "lean")
        near(olof["Roll"] * D["maxRoll"], roll, 0.3 * D["roll"], "roll")
        most = [max(most[0], lean), min(most[1], lean), max(most[2], roll), min(most[3], roll)]
        # the four poses are the grid's nearest: blended by LeanK and RollK their lean and tilt are his own
        for over, name in enumerate(("Drive", "Shoulder")):
            cells = [divmod(round((anim[f"{name}{i}"] - olof["DriveTime"] - clip["leanAt"]) / clip["leanStep"]) - 9 * over, 3) for i in range(4)]
            assert all(0 <= row < 3 for row, _ in cells), cells
            lk, rk = anim["LeanK"], anim["RollK"]
            leans, rolls = [c[1] - 1 for c in cells], [c[0] - 1 for c in cells]
            mixed = lambda q: (q[0] * (1 - lk) + q[1] * lk) * (1 - rk) + (q[2] * (1 - lk) + q[3] * lk) * rk  # noqa: E731
            near(mixed(leans), olof["Lean"], 1e-6, "lean grid")
            near(mixed(rolls), olof["Roll"], 1e-6, "roll grid")
        assert 0 <= anim["Drive0"] and max(anim[f"Shoulder{i}"] for i in range(4)) <= clip["length"] + 1e-6
    assert most[0] > 0.05 and most[1] < -0.05 and most[2] > 0.03 and most[3] < -0.03, most  # (starts, brakes, both bends)
    car.values.update(State=car_module.PARKED, Speed=0.0)
    for _ in range(90):
        world.call(car, "Feel", DeltaSeconds=DT)
    near(car["Accel"], 0, 1e-3, "parked")
    near(car["Lateral"], 0, 1e-3, "parked")
    print(f"OLOF_LEAN_OK {len(theirs['rows'])} steps, lean {most[1]:.3f} ... {most[0]:.3f}, tilt {most[3]:.3f} ... {most[2]:.3f} rad")


if __name__ == "__main__":
    main()
