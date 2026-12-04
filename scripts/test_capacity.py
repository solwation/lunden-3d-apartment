"""Checks for the capacity measurement the conductor runs before each dispatch."""
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("capacity.py")
SPEC = importlib.util.spec_from_file_location("capacity", SCRIPT)
capacity = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capacity)


def values(win_cpu=None, win_free_mem=None, load_per_core=None, avail=None,
           free_mem=None):
    return {"win_cpu": win_cpu, "win_free_mem": win_free_mem,
            "load_per_core": load_per_core, "avail": avail, "free_mem": free_mem}


def decide(ceiling=4, fallback=2, **measured):
    return capacity.decide(values(**measured), ceiling, fallback)


class ThresholdTests(unittest.TestCase):
    def test_idle_machine_gets_the_ceiling(self):
        self.assertEqual(decide(win_cpu=10, win_free_mem=60, avail=12), (4, "ceiling"))

    def test_each_cpu_step(self):
        self.assertEqual(decide(win_cpu=49), (4, "ceiling"))
        self.assertEqual(decide(win_cpu=50), (3, "cpu"))
        self.assertEqual(decide(win_cpu=69), (3, "cpu"))
        self.assertEqual(decide(win_cpu=70), (2, "cpu"))
        self.assertEqual(decide(win_cpu=84), (2, "cpu"))
        self.assertEqual(decide(win_cpu=85), (1, "cpu"))

    def test_load_per_core_counts_as_cpu_share(self):
        self.assertEqual(decide(load_per_core=0.6), (3, "cpu"))
        self.assertEqual(decide(win_cpu=10, load_per_core=0.9), (1, "cpu"))

    def test_busiest_cpu_figure_decides(self):
        self.assertEqual(decide(win_cpu=75, load_per_core=0.1), (2, "cpu"))

    def test_each_free_memory_percent_step(self):
        self.assertEqual(decide(win_free_mem=30), (4, "ceiling"))
        self.assertEqual(decide(win_free_mem=29), (3, "memory"))
        self.assertEqual(decide(win_free_mem=19), (2, "memory"))
        self.assertEqual(decide(win_free_mem=11), (1, "memory"))

    def test_each_available_gb_step(self):
        self.assertEqual(decide(avail=6), (4, "ceiling"))
        self.assertEqual(decide(avail=5.9), (3, "memory"))
        self.assertEqual(decide(avail=3.9), (2, "memory"))
        self.assertEqual(decide(avail=2.4), (1, "memory"))

    def test_scarcest_memory_figure_decides(self):
        self.assertEqual(decide(win_free_mem=60, avail=3.0), (2, "memory"))
        self.assertEqual(decide(win_free_mem=22, avail=12), (3, "memory"))
        self.assertEqual(decide(free_mem=15), (2, "memory"))

    def test_never_below_one(self):
        self.assertEqual(decide(win_cpu=99, win_free_mem=2, avail=0.1)[0], 1)
        self.assertEqual(decide(ceiling=1, win_cpu=99)[0], 1)
        self.assertEqual(decide(ceiling=2, win_cpu=80), (1, "cpu"))

    def test_ceiling_caps_the_result(self):
        self.assertEqual(decide(ceiling=2, win_cpu=10, avail=12), (2, "ceiling"))
        self.assertEqual(decide(ceiling=6, win_cpu=60), (5, "cpu"))

    def test_override_steps(self):
        result = capacity.decide(values(win_cpu=45, avail=7), 4, 2,
                                 cpu_steps=(40, 60), mem_gb_steps=(8, 4))
        self.assertEqual(result, (3, "cpu"))


class MissingSourceTests(unittest.TestCase):
    def test_missing_source_is_skipped(self):
        self.assertEqual(decide(load_per_core=0.1), (4, "ceiling"))
        self.assertEqual(decide(avail=3.0), (2, "memory"))

    def test_total_failure_gives_fallback(self):
        self.assertEqual(decide(), (2, "fallback"))
        self.assertEqual(decide(fallback=1), (1, "fallback"))

    def test_fallback_never_exceeds_ceiling(self):
        self.assertEqual(decide(ceiling=1, fallback=2), (1, "fallback"))

    def test_windows_without_powershell(self):
        self.assertEqual(capacity.windows(which=lambda name: None),
                         {"win_cpu": None, "win_free_mem": None})

    def test_windows_output_and_failures(self):
        which = lambda name: "/mnt/c/powershell.exe"
        self.assertEqual(capacity.windows(lambda cmd: "37 52\r\n", which),
                         {"win_cpu": 37.0, "win_free_mem": 52.0})
        for broken in ("", "Get-CimInstance : error", "12"):
            self.assertEqual(capacity.windows(lambda cmd, out=broken: out, which)["win_cpu"],
                             None)

        def timeout(cmd):
            raise subprocess.TimeoutExpired(cmd, 60)
        self.assertEqual(capacity.windows(timeout, which)["win_free_mem"], None)

    def test_meminfo(self):
        with tempfile.NamedTemporaryFile("w", suffix="meminfo") as meminfo:
            meminfo.write("MemTotal: 16384000 kB\nMemAvailable: 8388608 kB\n")
            meminfo.flush()
            self.assertAlmostEqual(capacity.meminfo_available_gb(meminfo.name), 8.0)
        self.assertIsNone(capacity.meminfo_available_gb("/nonexistent/meminfo"))

    def test_load_and_mac_memory(self):
        self.assertEqual(capacity.load_per_core(lambda: (8.0, 0, 0), lambda: 16), 0.5)
        self.assertIsNone(capacity.load_per_core(None))

        def unreadable():
            raise OSError
        self.assertIsNone(capacity.load_per_core(unreadable))
        self.assertEqual(capacity.mac_free_percent(lambda cmd, timeout: "41\n"), 41.0)
        self.assertIsNone(capacity.mac_free_percent(lambda cmd, timeout: ""))

    def test_wsl_detection(self):
        self.assertTrue(capacity.is_wsl("6.6.87.2-microsoft-standard-WSL2"))
        self.assertFalse(capacity.is_wsl("6.8.0-45-generic"))


class OutputTests(unittest.TestCase):
    def run_main(self, argv, measured):
        lines = []
        self.assertEqual(capacity.main(argv, lambda: measured, lines.append), 0)
        return lines[0]

    def test_line_shows_values_and_unread_sources(self):
        measured = {"win_cpu": None, "win_free_mem": None, "load_per_core": 0.35,
                    "avail": 9.81}
        self.assertEqual(self.run_main(["--ceiling", "2"], measured),
                         "slots=2 limit=ceiling ceiling=2 win_cpu=? win_free_mem=? "
                         "load_per_core=0.35 avail=9.8GB")

    def test_arguments_override_thresholds_and_fallback(self):
        self.assertEqual(self.run_main(["--ceiling", "3", "--cpu", "30,60"],
                                       {"win_cpu": 40.0}),
                         "slots=2 limit=cpu ceiling=3 win_cpu=40%")
        self.assertEqual(self.run_main(["--ceiling", "3", "--fallback", "1"],
                                       {"load_per_core": None}),
                         "slots=1 limit=fallback ceiling=3 load_per_core=?")
        self.assertEqual(self.run_main(["--ceiling", "1"], {}),
                         "slots=1 limit=fallback ceiling=1")

    def test_invalid_steps_are_rejected(self):
        for argv in (["--cpu", "85,70"], ["--mem-gb", "2,4"], ["--ceiling", "0"],
                     ["--cpu", "a,b"]):
            with self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()):
                capacity.main(argv, lambda: {}, lambda text: None)


if __name__ == "__main__":
    unittest.main()
