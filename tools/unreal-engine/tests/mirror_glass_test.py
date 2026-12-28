#!/usr/bin/env python3
"""#2904: BP_LundenMirror's other glasses, read from the export. Runs without Unreal:

    python3 tools/unreal-engine/tests/mirror_glass_test.py [<export folder with l1007.glb, hus-l.glb and measurements.json>]

Without a folder (or LUNDEN_EXPORT) only the synthetic GLB is tested.
"""
import ast
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/unreal-engine/python"))
sys.path.insert(0, str(ROOT / "tools/unreal-engine/tests"))
import mirror_glass  # noqa: E402
import png_crop  # noqa: E402

HALL = json.loads((ROOT / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))["mirror"]["centre"]
EXPORT = os.environ.get("LUNDEN_EXPORT")
PLAIN, TINT, VISIT = "std_ffffff_r5_m10_e4a4a4a_tex_tf584f0a56f", "std_ffffff_r15_m0_tex_t1655215ac2", "std_c6d0d4_r6_m90"
EAST, WEST = [0, math.sqrt(.5), 0, math.sqrt(.5)], [0, -math.sqrt(.5), 0, math.sqrt(.5)]


def glb(nodes, path):
    """nodes: (id, parent index or None, translation, rotation, material, half sizes, extra keys)."""
    doc = {"asset": {"version": "2.0"}, "nodes": [], "meshes": [], "materials": [], "accessors": []}
    for ident, parent, at, turn, key, half, keys in nodes:
        node = {"name": ident, "translation": at, "rotation": turn, "extras": {"id": ident, "materialKeys": keys}}
        if key:
            node["mesh"] = len(doc["meshes"])
            doc["meshes"].append({"primitives": [{"attributes": {"POSITION": len(doc["accessors"])}, "material": len(doc["materials"])}]})
            doc["materials"].append({"name": key})
            doc["accessors"].append({"min": [-h for h in half], "max": half})
        if parent is not None:
            doc["nodes"][parent].setdefault("children", []).append(len(doc["nodes"]))
        doc["nodes"].append(node)
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)
    Path(path).write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 20 + len(text), len(text), b"JSON") + text)


class Rows(unittest.TestCase):
    def rows(self, nodes, hall=HALL, taps=()):
        with tempfile.TemporaryDirectory() as folder:
            glb(nodes, Path(folder) / "x.glb")
            return mirror_glass.rows(Path(folder) / "x.glb", hall, taps)

    hall = ("hall", None, [2.029, 1.15, 1.115], WEST, PLAIN, [.3, .725, 0], [PLAIN])

    def test_placed_glass(self):
        got, tinted = self.rows([self.hall, ("cabinet", None, [1, 1, 1], EAST, None, None, []),
                                 ("glass", 0 + 1, [0, 0, .5], [0, 0, 0, 1], PLAIN, [.2, .3, .002], [PLAIN]),
                                 ("secretary", None, [5, 1, 9], WEST, PLAIN, [.2, .2, 0], [PLAIN, TINT]),
                                 ("secretary__1", 3, [0, 0, .003], [0, 0, 0, 1], TINT, [.2, .2, 0], [TINT])])
        self.assertEqual((got["id"], got["normal"], got["facing"], got["tint"]), ("glass", [0, 1, 0], [1, 0, 0], ""))
        self.assertEqual(got["front"], [0, .3, 0])  # the 2 mm front face plus 1 mm
        self.assertEqual(got["centre"], [150.3, 100, 100])
        # #3111: SKOGSGRÄNSEN's picture shows through its tint
        self.assertEqual((tinted["id"], tinted["tint"], tinted["facing"]), ("secretary", "secretary__1", [-1, 0, 0]))

    def test_visited_flat_faces_its_mixer(self):
        """#3110: a 7 mm box on a west wall faces +x, on an east wall -x: towards the basin mixer under it."""
        box = [.0035, .4, .25]
        west, east = self.rows([("w", None, [1, 1.55, 5], [0, 0, 0, 1], VISIT, box, [VISIT]),
                                ("x", None, [4, 1.55, 5], [0, 0, 0, 1], VISIT, box, [VISIT])], None,
                               [[1.06, 1.1, 5], [3.94, 1.1, 5.1], [3.2, 1.1, 5]])
        self.assertEqual((west["facing"], west["centre"]), ([1, 0, 0], [100.45, 500, 155]))
        self.assertEqual((east["facing"], east["centre"], east["normal"]), ([-1, 0, 0], [399.55, 500, 155], [-1, 0, 0]))
        with self.assertRaises(RuntimeError):  # no mixer under it
            self.rows([("w", None, [1, 1.55, 5], [0, 0, 0, 1], VISIT, box, [VISIT])], None, [[1.06, 1.8, 5]])

    def test_refuses_a_moved_hall_or_a_thick_glass(self):
        other = ("glass", None, [0, 0, 0], [0, 0, 0, 1], PLAIN, [.2, .3, 0], [PLAIN])
        with self.assertRaises(RuntimeError):
            self.rows([other])
        with self.assertRaises(RuntimeError):
            self.rows([self.hall, other[:5] + ([.2, .3, .2], [PLAIN])])


SHIM = """
#include <algorithm>
#include <cmath>
#include <cstdio>
using std::min; using std::max; using std::sqrt;
struct float3 { float r, g, b; float3(float x = 0) : r(x), g(x), b(x) {} float3(float x, float y, float z) : r(x), g(y), b(z) {} };
#define OP(o) float3 operator o(float3 a, float3 b) { return float3(a.r o b.r, a.g o b.g, a.b o b.b); }
OP(+) OP(-) OP(*) OP(/) OP(<=)
float3& operator-=(float3& a, float3 b) { return a = a - b; }
float3& operator*=(float3& a, float3 b) { return a = a * b; }
float3 pow(float3 a, float e) { return float3(std::pow(a.r, e), std::pow(a.g, e), std::pow(a.b, e)); }
float3 max(float3 a, float f) { return float3(max(a.r, f), max(a.g, f), max(a.b, f)); }
float3 min(float3 a, float f) { return float3(min(a.r, f), min(a.g, f), min(a.b, f)); }
float3 saturate(float3 a) { return min(max(a, 0.f), 1.f); }
float3 lerp(float3 a, float3 b, float3 t) { return a + (b - a) * t; }
"""


def literal(module, name):
    for node in ast.parse((ROOT / "tools/unreal-engine/python" / module).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == name:
            # HLSL's untyped literals are floats; C++'s are doubles
            return re.sub(r"(?<![\w.])(\d+\.\d*)(?![\w.])", r"\1f", ast.literal_eval(node.value))
    raise RuntimeError(f"{module} has no {name}")


@unittest.skipUnless(shutil.which("g++"), "needs g++")
class Picture(unittest.TestCase):
    def test_shown_once(self):
        """The player's tone mapping of the glass' light gives the capture's displayed colour again (the HLSL itself)."""
        source = SHIM + "".join(f"float3 {name}(float3 {arg}) {{ {code} }}\n" for name, arg, code in (
            ("neutral", "Exposed", literal("neutral_tonemap.py", "NEUTRAL_HLSL")), ("oetf", "Linear", literal("neutral_tonemap.py", "OETF_HLSL")),
            ("scene", "Shown", literal("mirror_glass.py", "SCENE_HLSL")))) + """
int main() {
  float worst = 0;
  const float steps[] = {0, .001, .01, .03, .05, .08, .12, .2, .4, .7, .76, .9, 1.3, 2, 4, 8};
  for (float r : steps) for (float g : steps) for (float b : steps) {
    float3 a = oetf(neutral(float3(r, g, b))), c = oetf(neutral(scene(a)));
    worst = max(worst, max(std::fabs(a.r - c.r), max(std::fabs(a.g - c.g), std::fabs(a.b - c.b))));
  }
  printf("%f", worst);
}"""
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "x.cpp").write_text(source)
            subprocess.run(["g++", "-O1", "-o", f"{folder}/x", f"{folder}/x.cpp"], check=True)
            self.assertLess(float(subprocess.run([f"{folder}/x"], check=True, capture_output=True, text=True).stdout), 1 / 255)


class Crop(unittest.TestCase):
    def test_every_filter(self):
        width, height, n = 5, 10, 3
        want = [bytes((x * 31 + y * 17 + c * 50) & 255 for x in range(width) for c in range(n)) for y in range(height)]
        raw, above = b"", bytes(width * n)
        for y, line in enumerate(want):
            mode, coded = y % 5, bytearray()
            for i, value in enumerate(line):
                a, b, c = line[i - n] if i >= n else 0, above[i], above[i - n] if i >= n else 0
                near = min((abs(a + b - c - v), k) for k, v in enumerate((a, b, c)))[1]
                coded.append((value - (0, a, b, (a + b) // 2, (a, b, c)[near])[mode]) & 255)
            raw, above = raw + bytes([mode]) + coded, line
        chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))  # noqa: E731
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.png"
            path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                             + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
            self.assertEqual([bytes(r) for r in png_crop.rows(path)[3]], want)
            whole = sum(.2126 * r[i] + .7152 * r[i + 1] + .0722 * r[i + 2] for r in want for i in range(0, len(r), 3)) / 255 / width / height
            self.assertAlmostEqual(png_crop.mean(path, width, height), whole, 6)


@unittest.skipUnless(EXPORT, "no export folder given")
class Export(unittest.TestCase):
    def test_every_web_reflector(self):
        rows = {r["id"]: r for r in mirror_glass.all_rows(EXPORT, HALL)}
        # src: addReflector's callers, less the hall NISSEDAL (its own plane). Centre and facing in cm.
        want = {"bathroom oval (interior.js)": ([21.9, 555.2, 150], [1, 0, 0]), "mirror cabinet (interior.js)": ([35.5, 655.3, 480], [1, 0, 0]),
                "LINDBYN (keycabinet.js)": ([117.7, 783.5, 150], [0, 1, 0]), "NISSEDAL upstairs (keycabinet.js)": ([157.1, 565.4, 440], [1, 0, 0]),
                "closet (closet.js)": ([440.1, 545, 471], [0, -1, 0]), "vanity (furniture.js)": ([259.2, 1145, 452.8], [-1, 0, 0]),
                "pineapple (pineapple.js)": ([21.5, 364.5, 470], [1, 0, 0]),
                "SKOGSGRÄNSEN (keycabinet.js, #3111)": ([548.3, 935, 165.3], [-1, 0, 0]),
                # #3110 src/standardinterior.js mirrorImage: L1004's two (west walls), L1201's two (east walls)
                "L1004 entrance floor": ([-2461.2, 555.2, 155], [1, 0, 0]), "L1004 upper floor": ([-2461.2, 655.3, 480], [1, 0, 0]),
                "L1201 entrance floor": ([-3881.3, 543, 795], [-1, 0, 0]), "L1201 upper floor": ([-3593.3, 720.5, 1095], [-1, 0, 0])}
        self.assertEqual(len(rows), len(want))
        for name, (centre, facing) in want.items():
            near = [r for r in rows.values() if math.dist(r["centre"], centre) < 1]
            self.assertEqual(len(near), 1, name)
            self.assertLess(math.dist(near[0]["facing"], facing), 1e-3, name)
        self.assertEqual([r["id"] for r in rows.values() if r["tint"]], ["mesh_l0_x548_z935_y165"])

    def test_same_places_as_the_measurements(self):
        textures = json.loads((Path(EXPORT) / "measurements.json").read_text(encoding="utf-8"))["furnishing"]["textures"]
        centres = {m["id"]: m["centre"]["unreal"] for t in textures for m in t["meshes"]}
        checked = [math.dist(r["centre"], centres[r["id"]]) for r in mirror_glass.rows(Path(EXPORT) / "l1007.glb", HALL) if r["id"] in centres]
        self.assertGreaterEqual(len(checked), 6)
        self.assertLess(max(checked), .5)


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        EXPORT = sys.argv.pop(1)
        Export.__unittest_skip__ = False
    unittest.main()
