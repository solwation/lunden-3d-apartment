#!/usr/bin/env python3
"""#3302: lift_control.materials() saves M_LundenLiftDisplay with the Nanite usage and leaves the translucent disc
without it. Runs without Unreal:

    python3 tools/unreal-engine/tests/lift_display_nanite_test.py

A permissive fake `unreal` module records the MaterialEditingLibrary calls; asset_reuse hands out one fake material
per path. The editor-side proof (no MapCheck warning after sync-import) needs a computer with the editor.
"""
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PYTHON = ROOT / "tools/unreal-engine/python"
NANITE = "MATUSAGE_NANITE"


def install_fakes():
    u = mock.MagicMock(name="unreal")
    u.MaterialUsage.MATUSAGE_NANITE = NANITE
    u.EditorAssetLibrary.does_asset_exist.return_value = False
    calls = []
    for name in ("set_base_material_usage", "recompile_material"):
        getattr(u.MaterialEditingLibrary, name).side_effect = (lambda n: lambda *a: calls.append((n, *a)))(name)
    made = {}
    reuse = types.ModuleType("asset_reuse")
    reuse.fresh_material = lambda path: made.setdefault(path, mock.MagicMock(name=path))
    reuse.fresh_instance = lambda path, parent=None: made.setdefault(path, mock.MagicMock(name=path))
    river = types.ModuleType("river_material")
    river.display_gain = lambda: 1.0
    sys.modules.update({"unreal": u, "asset_reuse": reuse, "river_material": river})
    return calls, made


class LiftDisplayNanite(unittest.TestCase):
    def setUp(self):
        self.saved = dict(sys.modules)
        self.calls, self.made = install_fakes()
        sys.path.insert(0, str(PYTHON))
        sys.modules.pop("lift_control", None)
        import lift_control
        self.lift = lift_control

    def tearDown(self):
        sys.path.remove(str(PYTHON))
        sys.modules.clear()
        sys.modules.update(self.saved)

    def test_display_gets_nanite_before_recompile_disc_does_not(self):
        self.lift.materials()
        screen, disc = self.made[self.lift.SCREEN], self.made[self.lift.DISC]
        usage = [c for c in self.calls if c[0] == "set_base_material_usage"]
        self.assertIn(("set_base_material_usage", screen, NANITE, True), usage)
        self.assertFalse([c for c in usage if c[1] is disc], "the translucent disc must stay off Nanite (#2871)")
        order = [c[0] for c in self.calls if c[1] is screen]
        self.assertLess(order.index("set_base_material_usage"), order.index("recompile_material"))


if __name__ == "__main__":
    unittest.main()
