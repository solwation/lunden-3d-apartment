"""#2612: BP_LundenRealWeather's SimWind against the web's src/windsim.js simWind, headless in the editor.

    run-python.ps1 tools/unreal-engine/tests/wind_sim_check.py

Needs build_lighting.py (BP_LundenSky) and build_real_weather.py. In the generated lighting level (not saved) it spawns the
real weather actor next to the sky and
1. calls SimWind at every row of tools/unreal-engine/wind-params.json (export-wind.mjs: simWind's own answers for two
   hours every 10 s and three days every 10 min of one game clock, and dated cases across 2024–2031 with rain and storms):
   x and z within 1e-9 m/s; the same rows folded on Python numbers (python/wind_sim.py `simulate`) too;
2. ApplyWind onto the sky over the series and some rain / storm cases: WindSpeed and WindFromDeg (windsim.js windFrom);
3. precedence: the fixture month's real wind (weather-2608) wins over the simulated one; an hour without real wind gets
   the simulated one; a wind set on the sky by someone else hands the wind over (WindManual).
Writes Saved/wind-sim-result.json (per-row Unreal and web vectors) and logs LUNDEN_WIND_SIM_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import wind_sim  # noqa: E402

LEVEL = "/Game/Lunden/Generated/Lighting/Level_lighting"
CONTROL = "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C"
FIXTURE = REPO / "unreal/Launcher.Tests/Fixtures/weather-2608"
TOL = 1e-9

failures = []


def check(ok, text):
    if not ok:
        failures.append(text)
        u.log_error("WIND_SIM_FAIL " + text)


def heading(x, z):
    s = math.hypot(x, z)
    return s, ((math.degrees(math.atan2(-x, z)) + 360) % 360 if s > 0 else 0.0)


P = wind_sim.params()
rows = [("series", r) for r in P["series"]] + [("case", r) for r in P["cases"]]
world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
sky = next(a for a in actors.get_all_level_actors() if a.actor_has_tag("lunden:sky"))
sky.set_editor_property("UseClock", False)
cls = u.load_class(None, CONTROL)
check(cls is not None, "BP_LundenRealWeather is not built")
weather = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())

# 1. SimWind at every row
out, worst, worst_py = [], 0.0, 0.0
start = time.perf_counter()
for kind, (y, m, d, hour, rain, storm, x, z) in rows:
    gx, gz = weather.call_method("SimWind", (float(y), float(m), float(d), float(hour), float(rain), bool(storm)))
    px, pz = wind_sim.simulate(y, m, d, hour, rain, storm)
    err, err_py = max(abs(gx - x), abs(gz - z)), max(abs(px - x), abs(pz - z))
    worst, worst_py = max(worst, err), max(worst_py, err_py)
    check(err <= TOL, f"{kind} {y}-{m}-{d} {hour} rain {rain} storm {storm}: Unreal ({gx}, {gz}) != web ({x}, {z})")
    out.append({"kind": kind, "date": [y, m, d], "hour": hour, "rain": rain, "storm": bool(storm), "web": [x, z], "unreal": [gx, gz]})
per_call_ms = (time.perf_counter() - start) * 1000 / max(1, len(rows))
check(worst_py <= TOL, f"the folded transcription is {worst_py} m/s off")

# 2. onto the sky
applied = 0
for _, (y, m, d, hour, rain, storm, x, z) in rows[::12]:
    for name, value in (("Year", y), ("Month", m), ("Day", d), ("Hour", float(hour)), ("Rain", float(rain)), ("Snow", 0.0), ("Storm", bool(storm))):
        sky.set_editor_property(name, value)
    weather.call_method("ApplyWind")
    speed, frm = heading(x, z)
    check(abs(sky.get_editor_property("WindSpeed") - speed) <= 1e-9, f"sky {y}-{m}-{d} {hour}: WindSpeed {sky.get_editor_property('WindSpeed')} != {speed}")
    diff = (sky.get_editor_property("WindFromDeg") - frm + 540) % 360 - 180
    check(abs(diff) <= 1e-7, f"sky {y}-{m}-{d} {hour}: WindFromDeg {sky.get_editor_property('WindFromDeg')} != {frm}")
    applied += 1
# within 10 s of game clock the last vector stays (WIND_RECOMPUTE), after it SimWind runs again
held = sky.get_editor_property("WindSpeed")
sky.set_editor_property("Hour", sky.get_editor_property("Hour") + 5 / 3600)
weather.call_method("ApplyWind")
check(sky.get_editor_property("WindSpeed") == held, "SimWind ran again within 10 s of game clock")
sky.set_editor_property("Hour", sky.get_editor_property("Hour") + 6 / 3600)
weather.call_method("ApplyWind")
hx, hz = wind_sim.simulate(sky.get_editor_property("Year"), sky.get_editor_property("Month"), sky.get_editor_property("Day"),
                           sky.get_editor_property("Hour"), max(sky.get_editor_property("Rain"), 0.0), sky.get_editor_property("Storm"))
check(abs(sky.get_editor_property("WindSpeed") - math.hypot(hx, hz)) <= 1e-9, "SimWind did not run again after 11 s of game clock")
# snow counts as what falls (the web's forced snow: rain 0.8)
sky.set_editor_property("Rain", 0.0)
sky.set_editor_property("Snow", 0.8)
sky.set_editor_property("Storm", False)
weather.call_method("ApplyWind")
snow_speed = sky.get_editor_property("WindSpeed")
sx, sz = wind_sim.simulate(sky.get_editor_property("Year"), sky.get_editor_property("Month"), sky.get_editor_property("Day"),
                           sky.get_editor_property("Hour"), 0.8, False)
check(abs(snow_speed - math.hypot(sx, sz)) <= 1e-9, f"snow: WindSpeed {snow_speed} != {math.hypot(sx, sz)}")
sky.set_editor_property("Snow", 0.0)

# 3. precedence: real wind first, the simulated one in an hour without wind, a foreign change hands it over
expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
weather.set_editor_property("WeatherFile", str(FIXTURE / "weather.csv").replace("\\", "/"))
weather.call_method("ReadTable")
check(weather.get_editor_property("HasTable"), "the weather-2608 table was not read")
real = next(e for e in expected["fresh"] if e["real"] and e["wind"])
for name, value in (("Year", real["y"]), ("Month", real["m"]), ("Day", real["d"]), ("Hour", float(real["hour"]))):
    sky.set_editor_property(name, value)
weather.call_method("ApplyWeather")
weather.call_method("ApplyWind")
speed, _ = heading(real["wind"]["x"], real["wind"]["z"])
check(abs(sky.get_editor_property("WindSpeed") - speed) <= 1e-6, f"real wind lost: {sky.get_editor_property('WindSpeed')} != {speed}")
calm = next((e for e in expected["fresh"] if e["real"] and not e["wind"]), None)
if calm:
    sky.set_editor_property("Day", calm["d"])
    sky.set_editor_property("Hour", float(calm["hour"]))
    weather.call_method("ApplyWeather")
    weather.call_method("ApplyWind")
    rain_now = max(sky.get_editor_property("Rain"), sky.get_editor_property("Snow"))
    cx, cz = wind_sim.simulate(calm["y"], calm["m"], calm["d"], calm["hour"], rain_now, sky.get_editor_property("Storm"))
    check(abs(sky.get_editor_property("WindSpeed") - math.hypot(cx, cz)) <= 1e-9, "an hour without real wind did not get the simulated wind")
else:
    check(False, "the weather-2608 fixture has no real hour without wind")
sky.set_editor_property("WindSpeed", 3.25)
weather.call_method("ApplyWind")
check(weather.get_editor_property("WindManual"), "a wind set on the sky was not handed over")
check(sky.get_editor_property("WindSpeed") == 3.25, "the simulated wind overwrote a wind set on the sky")

result = {"rows": len(rows), "worstUnreal": worst, "worstFolded": worst_py, "perCallMs": per_call_ms, "skyApplied": applied,
          "failures": failures, "samples": out}
(PROJECT / "Saved/wind-sim-result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
actors.destroy_actor(weather)
u.log(f"wind-sim: {len(rows)} rows, worst Unreal {worst:.3e} m/s, folded {worst_py:.3e}, {per_call_ms:.3f} ms per SimWind, {applied} sky applications")
if failures:
    raise RuntimeError(f"wind sim: {len(failures)} failures, first: {failures[0]}")
u.log("LUNDEN_WIND_SIM_TEST_OK")
