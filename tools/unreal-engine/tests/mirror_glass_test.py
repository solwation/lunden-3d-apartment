#!/usr/bin/env python3
"""#2904: BP_LundenMirror's other glasses, read from the export. Runs without Unreal:

    python3 tools/unreal-engine/tests/mirror_glass_test.py [<export folder with l1007.glb and measurements.json>]

Without a folder (or LUNDEN_EXPORT) only the synthetic GLB is tested.
"""
import json
import math
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/unreal-engine/python"))
import mirror_glass  # noqa: E402

HALL = json.loads((ROOT / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))["mirror"]["centre"]
EXPORT = os.environ.get("LUNDEN_EXPORT")
PLAIN, TINT = "std_ffffff_r5_m10_e4a4a4a_tex_tf584f0a56f", "std_ffffff_r15_m0_tex_t1655215ac2"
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
    def rows(self, nodes):
        with tempfile.TemporaryDirectory() as folder:
            glb(nodes, Path(folder) / "x.glb")
            return mirror_glass.rows(Path(folder) / "x.glb", HALL)

    hall = ("hall", None, [2.029, 1.15, 1.115], WEST, PLAIN, [.3, .725, 0], [PLAIN])

    def test_placed_glass(self):
        got, = self.rows([self.hall, ("cabinet", None, [1, 1, 1], EAST, None, None, []),
                          ("glass", 0 + 1, [0, 0, .5], [0, 0, 0, 1], PLAIN, [.2, .3, .002], [PLAIN]),
                          ("secretary", None, [5, 1, 9], WEST, PLAIN, [.2, .2, 0], [PLAIN, TINT])])
        self.assertEqual((got["id"], got["normal"], got["facing"]), ("glass", [0, 1, 0], [1, 0, 0]))
        self.assertEqual(got["front"], [0, .3, 0])  # the 2 mm front face plus 1 mm
        self.assertEqual(got["centre"], [150.3, 100, 100])

    def test_refuses_a_moved_hall_or_a_thick_glass(self):
        other = ("glass", None, [0, 0, 0], [0, 0, 0, 1], PLAIN, [.2, .3, 0], [PLAIN])
        with self.assertRaises(RuntimeError):
            self.rows([other])
        with self.assertRaises(RuntimeError):
            self.rows([self.hall, other[:5] + ([.2, .3, .2], [PLAIN])])


@unittest.skipUnless(EXPORT, "no export folder given")
class Export(unittest.TestCase):
    def test_every_web_reflector(self):
        rows = {r["id"]: r for r in mirror_glass.rows(Path(EXPORT) / "l1007.glb", HALL)}
        # src: addReflector's callers, less the hall NISSEDAL (its own plane) and SKOGSGRÄNSEN (#2490). Centre and facing in cm.
        want = {"bathroom oval (interior.js)": ([21.9, 555.2, 150], [1, 0, 0]), "mirror cabinet (interior.js)": ([35.5, 655.3, 480], [1, 0, 0]),
                "LINDBYN (keycabinet.js)": ([117.7, 783.5, 150], [0, 1, 0]), "NISSEDAL upstairs (keycabinet.js)": ([157.1, 565.4, 440], [1, 0, 0]),
                "closet (closet.js)": ([440.1, 545, 471], [0, -1, 0]), "vanity (furniture.js)": ([259.2, 1145, 452.8], [-1, 0, 0]),
                "pineapple (pineapple.js)": ([21.5, 364.5, 470], [1, 0, 0])}
        self.assertEqual(len(rows), len(want))
        for name, (centre, facing) in want.items():
            near = [r for r in rows.values() if math.dist(r["centre"], centre) < 1]
            self.assertEqual(len(near), 1, name)
            self.assertLess(math.dist(near[0]["facing"], facing), 1e-3, name)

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
