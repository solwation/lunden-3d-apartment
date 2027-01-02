"""#3096: the wand's butterfly in Unreal (wand_magic.py fly_corners and FLY_HINGE_CODE) against the web's own (src/butterflymodel.js
magicButterflies and foldButterfly), calculated without the editor.

    python3 tools/unreal-engine/tests/wand_butterfly_test.py

Needs Node and node_modules/three (or THREE_DIR), as export-nerf.mjs. The picture itself still has to be looked at in Windows (test_wands.py).
"""
import json
import math
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

wand = sim.load("wand_magic")
SPEC = json.loads((ENGINE / "nerf-params.json").read_text(encoding="utf-8"))["wands"]["butterfly"]
WEB = """
import { register } from 'node:module';
import { pathToFileURL } from 'node:url';
const [, three, root] = process.argv, base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {} };
const THREE = await import('three'), src = (f) => import(pathToFileURL(root + '/src/' + f).href);
const { magicButterflies, magicScale, foldButterfly, butterflyFold } = await src('butterflymodel.js'), { MARKS } = await src('config.js');
const mesh = magicButterflies(new THREE.MeshBasicMaterial(), 0), k = magicScale(MARKS.magic.flutter.size) * 100, p = new THREE.Vector3();
const grey = mesh.geometry.attributes.color, out = { times: [0, .03, .07, .0981748], grey: [], points: [] };
for (let i = 0; i < grey.count; i++) out.grey.push(grey.getX(i));
for (const t of out.times) {
  foldButterfly(mesh, butterflyFold(t));
  out.points.push(Array.from({ length: grey.count }, (_, i) => (mesh.getVertexPosition(i, p), [p.x * k, p.z * k, p.y * k])));
}
console.log(JSON.stringify(out));
"""


def web():
    root = ENGINE.parents[1]
    three = os.environ.get("THREE_DIR") or str(root / "node_modules" / "three")
    run = subprocess.run(["node", "--input-type=module", "-e", WEB, str(Path(three).resolve()), str(root)], capture_output=True, text=True,
                         encoding="utf-8", check=False)
    if run.returncode:
        raise RuntimeError(run.stderr)
    return json.loads(run.stdout)


def hinge(at, wing, t):
    """FLY_HINGE_CODE's own lines, run in Python, with the phase 0: where the corner `at` (cm) is at `t` s."""
    fold = SPEC["fold"]
    names = {"abs": abs, "sin": math.sin, "cos": math.cos, "Time": t, "Phase": 0.0, "Hz": fold["hz"], "FoldMin": fold["min"], "FoldMax": fold["max"],
             "Hinge": SPEC["hinge"] * 100, "Rise": SPEC["rise"] * 100,
             "float3": lambda *v: v, "P": sim_vector(*at), "Wing": sim_vector(wing, 0, 0)}
    for line in re.split(r";\s*", wand.FLY_HINGE_CODE):
        if line.startswith("return "):
            return [a + b for a, b in zip(at, eval(line[7:], names), strict=True)]
        for name, value in re.findall(r"(\w+) = ((?:[^,()]|\([^()]*(?:\([^()]*(?:\([^()]*\)[^()]*)*\)[^()]*)*\))+)", line):
            names[name] = eval(re.sub(r"(.+) \? (.+) : (.+)", r"(\2) if (\1) else (\3)", value), names)
    raise RuntimeError("FLY_HINGE_CODE returns nothing")


def sim_vector(x, y, z):
    return type("P", (), {"x": x, "y": y, "z": z})


class WandButterfly(unittest.TestCase):
    def setUp(self):
        self.corners = [c for triangle in wand.fly_corners(SPEC) for c in triangle]

    def test_folds_as_on_the_web(self):
        seen = web()
        self.assertEqual(len(self.corners), len(seen["grey"]))
        for (_, uv), grey in zip(self.corners, seen["grey"], strict=True):
            self.assertAlmostEqual(uv[1], grey, delta=6e-4)
        for t, points in zip(seen["times"], seen["points"], strict=True):
            worst = max(math.dist(hinge(at, uv[0], t), p) for (at, uv), p in zip(self.corners, points, strict=True))
            self.assertLess(worst, 0.005, f"cm off at {t} s")

    def test_is_the_size_and_way_round_of_the_flight(self):
        at = [c[0] for c in self.corners]
        self.assertAlmostEqual(max(p[0] for p in at) - min(p[0] for p in at), 9.0, delta=0.01)  # MARKS.magic.flutter.size
        dark = [p for p, uv in self.corners if not uv[0]]  # the body, longer ahead (the feelers) than behind
        self.assertGreater(max(p[1] for p in dark), -min(p[1] for p in dark))
        self.assertGreater(max(p[2] for p in at), 0)


if __name__ == "__main__":
    unittest.main()
