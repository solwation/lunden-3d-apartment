"""#3456: copy provenance, checked through the production survey without Unreal."""
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import interaction_sources as source  # noqa: E402


class InteractionSources(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.generated = root / "Content/Lunden/Generated"
        self.stamp = self.generated / "interaction-sources.json"
        self.pending = self.generated / "interaction-sources.pending"
        self.sync = self.generated / "sync-stamp.json"

        def pair(zone):
            return (f"/Game/Lunden/Generated/{zone}/Level_{zone}",
                    f"/Game/Lunden/Generated/Interaction/Level_{zone}_interaction")

        def build(args):
            if "--check" not in args:
                for original, copy in self.levels.values():
                    copy.write_bytes(original.read_bytes())

        self.builder = SimpleNamespace(PROJECT=root, SOURCE=pair('l1007')[0], TARGET=pair('l1007')[1],
                                       ENTRANCE_LEVELS={z: pair(z) for z in ("hus-l", "kvarteret")}, main=build)
        self.levels = source.inputs(self.builder)
        for original, copy in self.levels.values():
            original.parent.mkdir(parents=True)
            copy.parent.mkdir(parents=True, exist_ok=True)
            original.write_bytes(b"old")
            copy.write_bytes(b"old+actors")
        self.sync.write_text("complete")
        engine = SimpleNamespace(Paths=SimpleNamespace(project_saved_dir=lambda: root, convert_relative_path_to_full=str),
                                 log=lambda _: None, log_error=lambda _: None)
        modules = patch.dict(sys.modules, {"unreal": engine, "build_interaction": self.builder})
        modules.start()
        self.addCleanup(modules.stop)
        self.runner = importlib.import_module("run_checks")

    def survey(self):
        self.runner.main(["--survey", "build_interaction=build_interaction.py"])
        report = json.loads(self.runner.REPORT.read_text())
        self.assertTrue(report["done"])
        return report["checks"][0]

    def complete(self):
        source.run(self.builder, [])
        self.pending.replace(self.stamp)  # production handoff exercised by survey-test.ps1

    def test_change_in_each_source_even_with_same_size_and_time(self):
        self.assertFalse(self.survey()["ok"])
        self.complete()
        for zone, (original, copy) in self.levels.items():
            copy.write_bytes(b"other builders added actors")
            self.assertTrue(self.survey()["ok"])
            time = original.stat().st_mtime_ns
            original.write_bytes(b"new")
            os.utime(original, ns=(time, time))
            row = self.survey()
            self.assertFalse(row["ok"])
            self.assertIn(zone, row["error"])
            with self.assertRaisesRegex(RuntimeError, zone):
                self.runner.run_one("interaction-check", "build_interaction.py")
            self.complete()
            self.assertEqual(copy.read_bytes(), b"new")
            self.assertTrue(self.survey()["ok"])

    def test_interruption_and_missing_output(self):
        self.complete()
        self.sync.write_text("complete")
        self.assertTrue(self.survey()["ok"])
        self.assertEqual(self.sync.read_text(), "complete")
        source.run(self.builder, [])
        self.assertFalse(self.sync.exists())
        self.assertTrue(self.pending.exists())
        self.assertFalse(self.survey()["ok"])
        self.complete()
        self.levels["hus-l"][1].unlink()
        self.assertFalse(self.survey()["ok"])
        self.complete()
        self.stamp.write_text("{")
        self.assertFalse(self.survey()["ok"])

    def test_failure_during_copy_or_source_changed_midway(self):
        self.complete()
        for action in (lambda _: self.levels["hus-l"][0].write_bytes(b"changed"),
                       lambda _: self.levels["l1007"][1].write_bytes(b"")):
            self.builder.main = action
            with self.assertRaises(RuntimeError):
                source.run(self.builder, [])
            self.assertFalse(self.stamp.exists())
            self.assertFalse(self.pending.exists())


if __name__ == "__main__":
    unittest.main()
