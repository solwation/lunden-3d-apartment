"""#2608: BP_LundenRealWeather against the web's RealWeather.at on the shared fixture, headless in the editor.

    run-python.ps1 tools/unreal-engine/tests/real_weather_check.py

Needs build_lighting.py (BP_LundenSky with WeatherOvercast) and build_real_weather.py. In the generated lighting level
(not saved) it spawns the real weather actor next to the sky and
1. reads unreal/Launcher.Tests/Fixtures/weather-2608/weather.csv (the launcher's table for the fixture month, checked by
   WeatherBridgeTests) and calls Evaluate at every sample of expected.json (src/realweather.js on the same Open-Meteo body,
   tools/unreal-engine/tests/real-weather-fixture.mjs): temperature, strength, kind, thunderstorm, cloud cover and wind;
2. ApplyWeather + UpdateSky at sample hours: the sky's Rain/Snow/Hail/Storm/WindSpeed/WindFromDeg and the weather
   collection's Overcast against the web's weather.js state (day.overcast = overcast × 0.7 under snow);
3. fallback: no file, a malformed table and an hour without data use no row; the sky then shows the simulated weather
   (#2772: weather.js rainAt for the date and hour, python/weather_sim.py folded); a manual toggle after real weather hands
   the weather back.
Writes Saved/real-weather-result.json and logs LUNDEN_REAL_WEATHER_TEST_OK.
"""
import json
import math
from pathlib import Path

import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
FIXTURE = REPO / "unreal/Launcher.Tests/Fixtures/weather-2608"
LEVEL = "/Game/Lunden/Generated/Lighting/Level_lighting"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
CONTROL = "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
TOL = 1e-6
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import weather_sim  # noqa: E402  (#2772)

failures, rows = [], []


def check(ok, text):
    if not ok:
        failures.append(text)
        u.log_error("REAL_WEATHER_FAIL " + text)


def near(a, b, text, tol=TOL):
    check(abs(a - b) <= tol, f"{text}: {a} != {b}")


world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
sky = next(a for a in actors.get_all_level_actors() if a.actor_has_tag("lunden:sky"))
cls = u.load_class(None, CONTROL)
mpc = u.load_asset(MPC)
check(cls is not None, "BP_LundenRealWeather is not built")
weather = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
sky.set_editor_property("UseClock", False)


def evaluate(y, m, d, hour):
    found = weather.call_method("Evaluate", (y, m, d, hour))
    return bool(found)


def read(path):
    weather.set_editor_property("WeatherFile", str(path).replace("\\", "/"))
    weather.call_method("ReadTable")
    return weather.get_editor_property("HasTable")


expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))

# 3a. no file: nothing found
check(not read(FIXTURE / "missing.csv"), "a missing table was read")
check(not evaluate(2026, 1, 14, 12.0), "found weather without a table")

# 1. every sample
check(read(FIXTURE / "weather.csv"), "the fixture table was not read")
compared = 0
for e in expected["fresh"]:
    found = evaluate(e["y"], e["m"], e["d"], e["hour"])
    check(found == e["real"], f"{e['d']} {e['hour']}: found {found}, web {e['real']}")
    if not found or not e["real"]:
        continue
    g = {k: weather.get_editor_property(k) for k in ("Temperature", "Rain", "Kind", "Storm", "Overcast", "HasWind", "WindX", "WindZ")}
    tag = f"1/{e['d']} {e['hour']}"
    near(g["Temperature"], e["temp"], tag + " temperature")
    near(g["Rain"], e["rain"], tag + " strength")
    check(g["Kind"] == e["kind"], f"{tag} kind {g['Kind']} != {e['kind']}")
    check(g["Storm"] == e["storm"], f"{tag} storm {g['Storm']} != {e['storm']}")
    near(g["Overcast"], e["overcast"], tag + " overcast")
    check(g["HasWind"] == (e["wind"] is not None), f"{tag} wind presence")
    if e["wind"]:
        near(g["WindX"], e["wind"]["x"], tag + " wind x")
        near(g["WindZ"], e["wind"]["z"], tag + " wind z")
    rows.append({"d": e["d"], "hour": e["hour"], "unreal": g, "web": {k: e[k] for k in ("temp", "rain", "kind", "storm", "overcast", "wind")}})
    compared += 1
check(compared >= 30, f"only {compared} samples compared")

# 2. onto the sky
applied = []
for e in [x for x in expected["fresh"] if x["real"]]:
    weather.set_editor_property("Manual", False)
    for name, value in (("Year", e["y"]), ("Month", e["m"]), ("Day", e["d"]), ("Hour", e["hour"])):
        sky.set_editor_property(name, value)
    weather.call_method("ApplyWeather")
    weather.call_method("ApplyWind")  # (#2772: the wind, real or simulated, is ApplyWind's, eased with the weather)
    sky.call_method("UpdateSky")
    kind = e["kind"]
    want = {"Rain": e["rain"] if kind in (1, 3) else 0.0, "Snow": e["rain"] if kind == 2 else 0.0, "Hail": kind == 3, "Storm": e["storm"],
            "WeatherOvercast": e["overcast"]}
    got = {k: sky.get_editor_property(k) for k in want}
    tag = f"sky 1/{e['d']} {e['hour']}"
    for k in ("Rain", "Snow", "WeatherOvercast"):
        near(got[k], want[k], f"{tag} {k}")
    for k in ("Hail", "Storm"):
        check(got[k] == want[k], f"{tag} {k} {got[k]} != {want[k]}")
    day_overcast = min(1.0, e["overcast"] * (0.7 if kind == 2 else 1.0))  # weather.js update: day.overcast (UpdateSky clamps to 1)
    mpc_overcast = u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "Overcast")
    near(mpc_overcast, day_overcast, f"{tag} MPC Overcast", 1e-5)
    if e["wind"]:
        speed = math.hypot(e["wind"]["x"], e["wind"]["z"])
        heading = (math.degrees(math.atan2(-e["wind"]["x"], e["wind"]["z"])) + 360) % 360 if speed > 0 else 0
        near(sky.get_editor_property("WindSpeed"), speed, tag + " WindSpeed")
        diff = (sky.get_editor_property("WindFromDeg") - heading + 540) % 360 - 180
        near(diff, 0.0, tag + " WindFromDeg", 1e-5)
    applied.append({"d": e["d"], "hour": e["hour"], "sky": got, "mpcOvercast": mpc_overcast, "webDayOvercast": day_overcast,
                    "windSpeed": sky.get_editor_property("WindSpeed"), "windFromDeg": sky.get_editor_property("WindFromDeg")})



def simulated(tag):
    """#2772: the sky shows weather.js's simulated weather for its date and hour (Step 0: no ease)."""
    g = sky.get_editor_property
    s = weather_sim.state(g("Year"), g("Month"), g("Day"), g("Hour"))
    rain, kind = s["Rain"], s["Kind"]
    near(g("Rain"), rain if kind in (1, 3) else 0.0, tag + " simulated Rain")
    near(g("Snow"), rain if kind == 2 else 0.0, tag + " simulated Snow")
    near(g("WeatherOvercast"), s["Overcast"], tag + " simulated WeatherOvercast")
    check(g("Hail") == (kind == 3) and g("Storm") == bool(s["Storm"]), f"{tag} simulated Hail/Storm")


# 3b. an hour without data after real weather: the simulated fallback (#2772; before it, clear once)
sky.set_editor_property("Day", 16)
sky.set_editor_property("Hour", 10.5)
weather.call_method("ApplyWeather")
check(not weather.get_editor_property("Real"), "still real in an hour without data")
check(weather.get_editor_property("Src") == 1, "the hour without data is not simulated")
simulated("1/16 10.5")

# 3c. a manual toggle after real weather wins for the rest of the visit
sky.set_editor_property("Day", 14)
sky.set_editor_property("Hour", 7.0)
weather.call_method("ApplyWeather")
sky.call_method("ToggleSnow")
weather.call_method("ApplyWeather")
check(weather.get_editor_property("Manual"), "the manual toggle was not noticed")
check(sky.get_editor_property("Snow") == 1.0 and sky.get_editor_property("Rain") == 0.0, "real weather overwrote the manual snow")
check(sky.get_editor_property("WeatherOvercast") == -1.0, "the manual sky still uses the real cloud cover")

# 3d. a malformed table: no row is used, the manual weather stays
bad = PROJECT / "Saved/real-weather-bad.csv"
bad.parent.mkdir(parents=True, exist_ok=True)
bad.write_text('Key,SourceString\n"W2026011407","1,2,3"\n"W2026011408","x,y,z,1,2,3,4,5,6,7,8,9,10,11,12,13,14"\n', encoding="utf-8")
fresh = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
fresh.set_editor_property("WeatherFile", str(bad).replace("\\", "/"))
fresh.call_method("ReadTable")
for hour in (7.5, 8.5):
    sky.set_editor_property("Hour", hour)
    check(not bool(fresh.call_method("Evaluate", (2026, 1, 14, hour))), f"a malformed row was used at {hour}")
    fresh.call_method("ApplyWeather")
    check(not fresh.get_editor_property("Real"), f"a malformed table counted as real at {hour}")
    simulated(f"malformed table 1/14 {hour}")  # (#2772: no row → the simulated weather, as without a table)
actors.destroy_actor(fresh)
actors.destroy_actor(weather)

out = PROJECT / "Saved/real-weather-result.json"
out.write_text(json.dumps({"samples": rows, "sky": applied, "failures": failures}, indent=1), encoding="utf-8")
u.log(f"LUNDEN_REAL_WEATHER_TEST samples={compared} sky={len(applied)} failures={len(failures)} result={out}")
if failures:
    raise RuntimeError(f"{len(failures)} real weather checks failed: {failures[:5]}")
u.log("LUNDEN_REAL_WEATHER_TEST_OK")
