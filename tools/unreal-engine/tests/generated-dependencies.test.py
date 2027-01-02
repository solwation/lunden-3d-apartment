"""#3405: simulate a warm sync with current Blueprint owners and lost generated packages, without Unreal."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import generated_dependencies as deps  # noqa: E402


class Dependencies(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.files = {name: self.project / "Content/Lunden/Generated" / (name + ".uasset")
                      for names in deps.GROUPS.values() for name in names}
        self.assertEqual(len(self.files), 205)
        self.calls = []
        # The asset registry can still return a loaded asset after its package has gone missing.
        self.assets = SimpleNamespace(load_asset=lambda path: object())
        self.unreal = SimpleNamespace(EditorAssetLibrary=self.assets, log=lambda message: None)
        self.fake = patch.dict(sys.modules, {"unreal": self.unreal})
        self.fake.start()
        self.addCleanup(self.fake.stop)

    def bake(self, project, missing):
        self.assertEqual(project, self.project)
        self.calls.append(missing)
        for group in missing.values():
            for name in group:
                file = self.files[name]
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(name.encode())

    def test_loss_check_repair_and_warm_sync(self):
        with patch.object(deps, "rebuild", self.bake):
            with self.assertRaises(RuntimeError) as error:
                deps.ensure(self.project, check=True)
            for name, file in self.files.items():
                self.assertIn(name, str(error.exception))
                self.assertFalse(file.exists())
            self.assertEqual(self.calls, [])
            deps.ensure(self.project)
            deps.ensure(self.project, check=True)
            deps.ensure(self.project)
            self.assertEqual(self.calls, [deps.GROUPS])
            # Lose each single package with all others still present.
            for group, packages in deps.GROUPS.items():
                for name in packages:
                    self.files[name].unlink()
                    with self.assertRaisesRegex(RuntimeError, name):
                        deps.ensure(self.project, check=True)
                    self.assertFalse(self.files[name].exists())
                    deps.ensure(self.project)
                    self.assertEqual(self.calls[-1], {group: [name]})
            self.assertEqual(len(self.calls), 206)
            self.assets.load_asset = lambda path: None
            with self.assertRaisesRegex(RuntimeError, "Cannot load"):
                deps.ensure(self.project, check=True)

    def test_unsuccessful_repair_does_not_pass(self):
        with patch.object(deps, "rebuild", lambda project, missing: None):
            with self.assertRaisesRegex(RuntimeError, "Missing generated"):
                deps.ensure(self.project)

    def test_hand_step_runs_repair_before_its_other_builders(self):
        order = []
        turbo = SimpleNamespace(PROJECT=self.project, main=lambda argv: order.append("turbo"))
        fishing = SimpleNamespace(main=lambda argv: order.append("fishing"))
        digging = SimpleNamespace(main=lambda argv: order.append("digging"))
        sound = SimpleNamespace(build=lambda project: order.append("sound"))
        with patch.dict(sys.modules, build_turbo=turbo, build_river_fishing=fishing, build_digging=digging, dishwasher_audio=sound):
            import build_hand_classes
            with patch.object(deps, "ensure", lambda project: order.append(project)):
                build_hand_classes.main()
        self.assertEqual(order, [self.project, "fishing", "digging", "turbo", "sound"])


if __name__ == "__main__":
    unittest.main()
