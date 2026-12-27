"""#2772: BP_LundenRealWeather's simulated fallback weather and valley mist against the web's own answers, headless in the editor.

    run-python.ps1 tools/unreal-engine/tests/weather_sim_check.py

Needs build_lighting.py (BP_LundenSky with Mist) and build_real_weather.py. In the generated lighting level (not saved) it
spawns the real weather actor next to the sky and compares with tools/unreal-engine/weather-sim-params.json
(export-weather-sim.mjs: src/weather.js and src/valleymist.js themselves):
1. PlanShowers + RainAt (now and with 0.5 h early cloud) at every case and series row: strength, kind, storm, overcast;
2. SimTemp at every temps row and MistDensity at every mist case;
3. ApplyWeather without a table onto the sky (Rain / Snow / Hail / Storm / WeatherOvercast, Src 1) on the series days, and
   ApplyWind's wind against the web's simWind with that weather;
4. the source fade: a real table arriving eases rain, cloud, temperature and wind from the simulated values over
   WEATHER.climate.fade s (Step), keeping the old kind while it fades out; ForceFog and the mist (UpdateMist, the sky's Mist).
Writes Saved/weather-sim-result.json and logs LUNDEN_WEATHER_SIM_TEST_OK.
"""
import json
import math
import sys
import time
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import weather_sim  # noqa: E402

LEVEL = "/Game/Lunden/Generated/Lighting/Level_lighting"
CONTROL = "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C"
FIXTURE = REPO / "unreal/Launcher.Tests/Fixtures/weather-2608"
TOL = 1e-9
P = weather_sim.params()
failures = []


def check(ok, text):
    if not ok:
        failures.append(text)
        u.log_error("WEATHER_SIM_FAIL " + text)


def near(a, b, text, tol=TOL):
    check(abs(a - b) <= tol, f"{text}: {a} != {b}")


def outs(value):
    return value if isinstance(value, tuple) else (value,)


world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
sky = next(a for a in actors.get_all_level_actors() if a.actor_has_tag("lunden:sky"))
sky.set_editor_property("UseClock", False)
cls = u.load_class(None, CONTROL)
check(cls is not None, "BP_LundenRealWeather is not built")
weather = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
get = weather.get_editor_property


def put(name, value):  # (NEVER: an editor change notification re-runs the construction and resets the actor's state)
    weather.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


def at(y, m, d, hour):
    for name, value in (("Year", y), ("Month", m), ("Day", d), ("Hour", float(hour))):
        sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


# 1. the showers and rainAt
start, calls, planned = time.perf_counter(), 0, None
rows = [("case", r) for r in P["cases"]] + [("series", r) for r in P["series"]]
for tag, (y, m, d, hour, rain, kind, storm, overcast, *_) in rows:
    at(y, m, d, hour)
    if planned != (y, m, d):
        weather.call_method("PlanShowers")
        planned = (y, m, d)
    r0 = outs(weather.call_method("RainAt", (float(hour), 0.0)))
    r1 = outs(weather.call_method("RainAt", (float(hour), 0.5)))
    calls += 2
    name = f"{tag} {y}-{m}-{d} {hour}"
    near(r0[0], rain, name + " rain")
    check(int(r0[1]) == kind, f"{name} kind {r0[1]} != {kind}")
    check(bool(r0[2]) == bool(storm), f"{name} storm {r0[2]} != {storm}")
    near(min(1.0, r1[0] * 1.3), overcast, name + " overcast")
rain_ms = (time.perf_counter() - start) * 1000 / max(1, calls)

# 2. simTemp and mistDensity
for y, m, d, hour, kind, rain, overcast, daylight, temp in P["temps"]:
    got = outs(weather.call_method("SimTemp", (float(y), float(m), float(d), float(hour), int(kind), float(rain), float(overcast), float(daylight))))[0]
    near(got, temp, f"simTemp {y}-{m}-{d} {hour} kind {kind}")
for fog, temp, wind, rain, overcast, sun_y, morning, y, m, d, density in P["mistCases"]:
    got = outs(weather.call_method("MistDensity", (float(fog), float(temp), float(wind), float(rain), float(overcast), float(sun_y), bool(morning),
                                                    float(y), float(m), float(d))))[0]
    near(got, density, f"mist {fog} {temp} {wind} {rain} {overcast} {sun_y} {morning} {y}-{m}-{d}")

# 3. onto the sky without a table (the series days every hour), with ApplyWind's wind
applied = []
for y, m, d, hour, rain, kind, storm, overcast, wx, wz in P["series"][::4]:
    at(y, m, d, hour)
    weather.call_method("ApplyWeather")
    weather.call_method("ApplyWind")
    g = sky.get_editor_property
    name = f"sky {y}-{m}-{d} {hour}"
    check(get("Src") == 1 and not get("Real"), f"{name}: not simulated (Src {get('Src')})")
    near(g("Rain"), rain if kind in (1, 3) else 0.0, name + " Rain")
    near(g("Snow"), rain if kind == 2 else 0.0, name + " Snow")
    check(g("Hail") == (kind == 3) and g("Storm") == bool(storm), f"{name} Hail/Storm {g('Hail')}/{g('Storm')}")
    near(g("WeatherOvercast"), overcast, name + " WeatherOvercast")
    near(g("WindSpeed"), math.hypot(wx, wz), name + " WindSpeed", 1e-6)
    applied.append({"date": [y, m, d], "hour": hour, "rain": g("Rain"), "snow": g("Snow"), "hail": g("Hail"), "storm": g("Storm"),
                    "overcast": g("WeatherOvercast"), "windSpeed": g("WindSpeed"), "temperature": g("Temperature"),
                    "web": {"rain": rain, "kind": kind, "storm": storm, "overcast": overcast, "wind": math.hypot(wx, wz)}})
kinds_seen = {a["web"]["kind"] for a in applied}
check(kinds_seen >= {0, 1, 2, 3}, f"the sky saw only kinds {kinds_seen}")

# 4a. the source fade: simulated → real over WEATHER.climate.fade s
fade = float(P["weather"]["climate"]["fade"])
expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
real = next(e for e in expected["fresh"] if e["real"] and e["kind"] in (1, 3) and e["rain"] > 0.5)
at(real["y"], real["m"], real["d"], real["hour"])
put("Step", 0.0)
weather.call_method("ApplyWeather")  # (no table: simulated)
weather.call_method("ApplyWind")
sim = {"Rain": get("OutRain"), "WeatherOvercast": get("OutOvercast"), "Temperature": get("OutTemp")}  # (the shown strength, whatever its kind)
check(get("Src") == 1, "the fade test does not start simulated")
put("WeatherFile", str(FIXTURE / "weather.csv").replace("\\", "/"))
weather.call_method("ReadTable")
fade_rows = []
for i in range(1, 5):
    put("Step", fade / 4)
    weather.call_method("ApplyWeather")
    weather.call_method("ApplyWind")
    k = i / 4
    got = sky.get_editor_property("Rain")
    want = sim["Rain"] + (real["rain"] - sim["Rain"]) * k if k < 1 else real["rain"]
    near(got, want, f"fade step {i}: Rain", 1e-6)
    near(sky.get_editor_property("WeatherOvercast"), sim["WeatherOvercast"] + (real["overcast"] - sim["WeatherOvercast"]) * min(k, 1), f"fade step {i}: overcast", 1e-6)
    near(sky.get_editor_property("Temperature"), sim["Temperature"] + (real["temp"] - sim["Temperature"]) * min(k, 1), f"fade step {i}: temperature", 1e-6)
    fade_rows.append({"k": k, "rain": got, "overcast": sky.get_editor_property("WeatherOvercast"), "temperature": sky.get_editor_property("Temperature"),
                      "windSpeed": sky.get_editor_property("WindSpeed")})
check(get("Real") and get("Src") == 2, "the table did not take over")
# 4b. real → simulated: the old kind stays while its rain fades out
put("WeatherFile", "")
put("HasTable", False)
put("Step", fade / 4)
weather.call_method("ApplyWeather")
check(get("Src") == 1 and get("Fade") < 1, "leaving the table did not start a fade")
if get("Kind") == 0:
    check(get("OutKind") != 0 and sky.get_editor_property("Rain") + sky.get_editor_property("Snow") > 0.01, "the old kind did not stay while fading out")
put("Step", 0.0)

# 4c. the forced fog and the valley mist
at(2026, 10, 12, 7.5)
sky.call_method("UpdateSky")
put("ForceFog", True)
weather.call_method("ApplyWeather")
weather.call_method("UpdateMist", (0.0,))
sky.call_method("UpdateSky")
mist_fog = sky.get_editor_property("Mist")
check(mist_fog > 0.4, f"a forced fog gave the sky only Mist {mist_fog}")
near(sky.get_editor_property("WeatherOvercast"), P["mist"]["fogOvercast"], "fog overcast")
check(sky.get_editor_property("Rain") == 0 and sky.get_editor_property("Snow") == 0, "a forced fog is not dry")
put("ForceFog", False)
put("Manual", False)
put("ForceMist", 0.75)
weather.call_method("UpdateMist", (0.0,))
near(sky.get_editor_property("Mist"), 0.75, "ForceMist")
put("ForceMist", -1.0)
# a mist target eases over VALLEY_MIST.ease s
put("MistShown", True)
put("Mist", 0.0)
weather.call_method("ApplyWeather")
weather.call_method("UpdateMist", (1.0,))
goal = get("MistGoal")
near(get("Mist"), goal / float(P["mist"]["ease"]), "the mist eases", 1e-9)

result = {"rows": len(rows), "rainAtMs": rain_ms, "temps": len(P["temps"]), "mist": len(P["mistCases"]), "sky": applied,
          "fade": fade_rows, "fogMist": mist_fog, "failures": failures}
(PROJECT / "Saved/weather-sim-result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
actors.destroy_actor(weather)
u.log(f"weather-sim: {len(rows)} rows ({rain_ms:.3f} ms per RainAt), {len(P['temps'])} temps, {len(P['mistCases'])} mist, "
      f"{len(applied)} sky, fade {len(fade_rows)} steps, fog mist {mist_fog:.3f}")
if failures:
    raise RuntimeError(f"weather sim: {len(failures)} failures, first: {failures[:5]}")
u.log("LUNDEN_WEATHER_SIM_TEST_OK")
