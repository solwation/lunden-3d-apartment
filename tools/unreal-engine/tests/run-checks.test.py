"""#2981: run_checks.py runs sync-import's final checks in one editor; a fake `unreal` module, no editor.

    python3 tools/unreal-engine/tests/run-checks.test.py
"""
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

LOG = []
fake = types.ModuleType("unreal")
fake.log = lambda m: LOG.append(("log", m))
fake.log_warning = lambda m: LOG.append(("warning", m))
fake.log_error = lambda m: LOG.append(("error", m))
fake.Paths = types.SimpleNamespace(project_saved_dir=lambda: "Saved", convert_relative_path_to_full=lambda p: p)
sys.modules["unreal"] = fake
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import run_checks  # noqa: E402

SCRIPTS = {
    # each records the argv it saw, as the separate `run-python.ps1 <script> --check` step would pass it
    "a.py": "import sys, json\nfrom pathlib import Path\nPath(sys.argv[0] + '.argv').write_text(json.dumps(sys.argv[1:]))\n",
    "b.py": "import sys\nfrom pathlib import Path\nif __name__ == '__main__':\n    Path(sys.argv[0] + '.argv').write_text('main')\n",
    "boom.py": "raise RuntimeError('the level drifted')\n",
    "exit.py": "import sys\nsys.exit(3)\n",
    "quiet.py": "import unreal\nunreal.log_error('a swallowed problem')\n",
    "stderr.py": "import sys\nsys.stderr.write('Traceback (most recent call last): x\\n')\n",
    "zero.py": "import sys\nsys.exit(0)\n",
}


class RunChecks(unittest.TestCase):
    def setUp(self):
        LOG.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for name, body in SCRIPTS.items():
            (self.dir / name).write_text(body)
        self.saved = (run_checks.HERE, run_checks.REPORT, sys.argv, fake.log_error)
        run_checks.HERE = self.dir
        run_checks.REPORT = self.dir / "Saved" / "Lunden" / "check-batch.json"
        sys.argv = ["run_checks.py", "outer"]

    def tearDown(self):
        run_checks.HERE, run_checks.REPORT, _, _ = self.saved
        self.assertEqual(sys.argv, ["run_checks.py", "outer"], "argv restored")
        self.assertIs(fake.log_error, self.saved[3], "log_error restored")
        sys.argv = self.saved[2]
        self.tmp.cleanup()

    def report(self):
        return json.loads(run_checks.REPORT.read_text())

    def test_all_pass_in_order_with_check_argv(self):
        run_checks.main(["first=a.py", "second=b.py", "third=zero.py"])
        self.assertEqual(json.loads((self.dir / "a.py.argv").read_text()), ["--check"])
        self.assertEqual((self.dir / "b.py.argv").read_text(), "main")
        r = self.report()
        self.assertTrue(r["done"])
        self.assertEqual([(c["name"], c["ok"]) for c in r["checks"]], [("first", True), ("second", True), ("third", True)])
        self.assertTrue(any(m.startswith("LUNDEN_CHECKS_OK 3 checks") for k, m in LOG if k == "log"))

    def test_failure_mid_chain_names_the_check_and_stops(self):
        for script, why in (("boom.py", "the level drifted"), ("exit.py", "exited 3"),
                            ("quiet.py", "a swallowed problem"), ("stderr.py", "Traceback")):
            with self.subTest(script=script):
                LOG.clear()
                (self.dir / "b.py.argv").unlink(missing_ok=True)
                with self.assertRaisesRegex(RuntimeError, "check middle failed; 1 later checks not run"):
                    run_checks.main(["first=a.py", f"middle={script}", "last=b.py"])
                self.assertFalse((self.dir / "b.py.argv").exists(), "a check after the failure must not run")
                r = self.report()
                self.assertFalse(r["done"])
                self.assertEqual([(c["name"], c["ok"]) for c in r["checks"]], [("first", True), ("middle", False)])
                self.assertIn(why, r["checks"][1]["error"])
                self.assertTrue(any(k == "error" and m.startswith("LUNDEN_CHECK_FAILED middle") for k, m in LOG))
                self.assertIn(("warning", "LUNDEN_CHECKS_NOT_RUN last"), LOG)

    def test_survey_runs_every_check_and_names_the_stale_ones_quietly(self):
        run_checks.main(["--survey", "first=a.py", "level=boom.py", "text=quiet.py", "trace=stderr.py", "last=b.py"])
        self.assertTrue((self.dir / "b.py.argv").exists(), "a stale builder does not stop the survey")
        r = json.loads((self.dir / "Saved" / "Lunden" / "check-survey.json").read_text())
        self.assertTrue(r["done"])
        self.assertEqual([c["name"] for c in r["checks"] if not c["ok"]], ["level", "text", "trace"])
        self.assertFalse([m for k, m in LOG if k == "error"], "a stale builder is no error of the step")
        self.assertIn(("log", "LUNDEN_SURVEY_OK 3 of 5 stale"), LOG)

    def test_bad_entries_fail_before_running(self):
        for entry in ("nameonly", "x=missing.py", "=a.py", "x=a.txt"):
            with self.subTest(entry=entry), self.assertRaises((ValueError, RuntimeError)):
                run_checks.main([entry])


if __name__ == "__main__":
    unittest.main()
