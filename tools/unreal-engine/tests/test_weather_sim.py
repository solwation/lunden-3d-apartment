"""#2772: python/weather_sim.py folded on Python numbers against the web's own answers (weather-sim-params.json), without UE.

    python3 -m unittest tools/unreal-engine/tests/test_weather_sim.py

The same transcription builds BP_LundenRealWeather's pure functions; tests/weather_sim_check.py runs those in the editor.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/unreal-engine/python"))
import weather_sim  # noqa: E402

P = weather_sim.params()


class WeatherSim(unittest.TestCase):
    def test_params_current(self):
        r = subprocess.run(["node", str(ROOT / "tools/unreal-engine/export-weather-sim.mjs"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def check_state(self, rows, plans):
        for y, m, d, hour, rain, kind, storm, overcast, *_ in rows:
            key = (y, m, d)
            if key not in plans:
                plans[key] = weather_sim.plan(y, m, d)
            s = weather_sim.state(y, m, d, hour, plans[key])
            tag = f"{y}-{m}-{d} {hour}"
            self.assertAlmostEqual(s["Rain"], rain, delta=1e-9, msg=tag)
            self.assertEqual(s["Kind"], kind, tag)
            self.assertEqual(bool(s["Storm"]), bool(storm), tag)
            self.assertAlmostEqual(s["Overcast"], overcast, delta=1e-9, msg=tag)

    def test_cases(self):
        self.check_state(P["cases"], {})

    def test_series_and_kinds(self):
        self.check_state(P["series"], {})
        kinds = {r[5] for r in P["series"]}
        self.assertEqual(kinds, {0, 1, 2, 3}, "the series days cover rain, snow and hail")
        self.assertTrue(any(r[6] for r in P["series"]), "a thunderstorm")

    def test_temps(self):
        for y, m, d, hour, kind, rain, overcast, daylight, temp in P["temps"]:
            got = weather_sim.sim_temp_folded(y, m, d, hour, kind, rain, overcast, daylight)
            self.assertAlmostEqual(got, temp, delta=1e-9, msg=f"{y}-{m}-{d} {hour}")

    def test_mist(self):
        hits = 0
        for fog, temp, wind, rain, overcast, sun_y, morning, y, m, d, density in P["mistCases"]:
            got = weather_sim.mist_density_folded(fog, temp, wind, rain, overcast, sun_y, morning, y, m, d)
            self.assertAlmostEqual(got, density, delta=1e-9, msg=f"{fog} {temp} {wind} {y}-{m}-{d}")
            hits += density > 0.05
        self.assertGreater(hits, 20, "the cases include real mist")


if __name__ == "__main__":
    unittest.main()
