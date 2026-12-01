"""#2561: the material test checks the tap splash ring against its own contract, not as a powered unlit label.

    python3 tools/unreal-engine/tests/test_tap_splash_label.py

Builds a tiny synthetic export (GLB JSON chunks only) and runs test_materials.py's real functions with the real
material-map.json: the splash ring (named by measurements.json interaction.taps/tapVisuals, as build_interaction.py reads
it) passes without `unlit`/`powerCut` and fails with them, while a powered label without that metadata still fails.
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("materials", ROOT / "tools/unreal-engine/tests/test_materials.py")
materials = importlib.util.module_from_spec(spec)
spec.loader.exec_module(materials)

LABEL, SPLASH, STREAM = "bas_ffffff_label_tex", "lunden_tap_splash", "lunden_tap_stream"


def write_glb(path, zone, nodes):
    """A GLB with only a JSON chunk: a zone root and one mesh node per (id, material key)."""
    mats = sorted({key for _, key in nodes})
    j = {"materials": [{"name": k, "extensions": {"KHR_materials_unlit": {}},
                        "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}} for k in mats],
         "meshes": [{"name": f"mesh_{nid}", "primitives": [{"material": mats.index(key)}]} for nid, key in nodes],
         "nodes": [{"name": zone, "extras": {"id": zone, "kind": "zone"}, "children": list(range(1, len(nodes) + 1))}]
                  + [{"name": nid, "mesh": i, "extras": {"id": nid, "kind": "interactive"}} for i, (nid, _) in enumerate(nodes)]}
    data = json.dumps(j).encode()
    data += b" " * (-len(data) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(data)) + struct.pack("<II", len(data), 0x4E4F534A) + data)


class TapSplashContract(unittest.TestCase):
    def setUp(self):
        self.table = json.loads((ROOT / "tools/unreal-engine/material-map.json").read_text())
        self.rules = [(re.compile(r["match"]), re.compile(r["mesh"]) if r.get("mesh") else None, r) for r in self.table["rules"]]
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        write_glb(os.path.join(self.dir, "l1007.glb"), "l1007", [("sign_1", LABEL)])
        write_glb(os.path.join(self.dir, "l1007-tap-water.glb"), "l1007-tap-water",
                  [("tap_kitchen_stream", STREAM), ("tap_kitchen_splash", SPLASH), ("tap_shower_splash", SPLASH)])
        self.interaction = {
            "tapVisuals": {"stream": {"tint": [1, 1, 1]}, "splash": {"tint": [1, 1, 1]}},
            "taps": [{"id": "tap_kitchen", "shower": False, "stream": "tap_kitchen_stream", "splash": "tap_kitchen_splash"},
                     {"id": "tap_shower", "shower": True, "stream": "tap_shower_spray", "splash": "tap_shower_splash"}]}
        # the current exporter: a powered label with its flag, the splash ring (a Basic material) without it
        self.export = {LABEL: {"type": "bas", "texture": 0, "unlit": True, "powerCut": 0.2},
                       SPLASH: {"type": "bas", "sourceAmbient": {"unlit": True}},
                       STREAM: {"type": "std", "sourceAmbient": {"unlit": False}}}

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self):
        errors = []
        separate = materials.separately_built_keys(self.interaction, materials.zone_meshes(self.dir), errors)
        labels = materials.unlit_label_check(self.dir, self.export, self.table, self.rules, errors, separate)
        return separate, labels, errors

    def test_current_export_passes(self):
        separate, labels, errors = self.run_check()
        self.assertEqual(errors, [])
        self.assertEqual(separate, {SPLASH, STREAM})
        self.assertEqual(labels, {LABEL: 0.2})

    def test_splash_with_powered_flag_fails(self):
        self.export[SPLASH].update(unlit=True, powerCut=1)
        errors = self.run_check()[2]
        self.assertEqual(len(errors), 1)
        self.assertIn(SPLASH, errors[0])
        self.assertIn("#2561", errors[0])

    def test_label_without_metadata_still_fails(self):
        for drop in ("unlit", "powerCut"):
            with self.subTest(drop=drop):
                self.tearDown()
                self.setUp()
                del self.export[LABEL][drop]
                errors = self.run_check()[2]
                self.assertTrue(any(f"web unlit label {LABEL} is exported lit" in e for e in errors), errors)

    def test_without_tap_visuals_splash_is_a_label_again(self):
        # the exception comes from the export (tapVisuals), not from the key's name
        del self.interaction["tapVisuals"]
        errors = self.run_check()[2]
        self.assertTrue(any(f"web unlit label {SPLASH} is exported lit" in e for e in errors), errors)

    def test_named_mesh_missing_fails(self):
        self.interaction["taps"][0]["splash"] = "tap_gone_splash"
        errors = self.run_check()[2]
        self.assertTrue(any("tap_gone_splash" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
