"""#2609: the snow cover of BP_LundenRealWeather against the web's SnowCover on the shared fixture, headless in the editor.

    run-python.ps1 tools/unreal-engine/tests/snow_cover_check.py

Needs build_lighting.py, build_audio.py, build_materials.py (the snow parameters on MPC_LundenVegetation) and
build_real_weather.py. In the generated lighting level (not saved) it spawns the real weather actor next to the sky and
1. reads unreal/Launcher.Tests/Fixtures/snow-2609/weather.csv (the launcher's table for January and February 2026, checked by
   SnowCoverTests) and, at every sample of expected.json (src/snowcover.js on the same Open-Meteo months,
   tools/unreal-engine/tests/snow-cover-fixture.mjs), sets the sky's date and hour, runs ApplyWeather and UpdateSnow and
   compares the actor's SnowCover and MPC_LundenVegetation's SnowCover with the web's cover (rain → snow → thaw);
2. the hour without data and a manual toggle fall back to the calendar's cover (1 in a snow month, 0 outside), ForceCover
   pins it, a new real value eases in over SNOW_COVER.ease seconds, and SnowLies follows the web's hysteresis.
Writes Saved/snow-cover-result.json and logs LUNDEN_SNOW_COVER_TEST_OK.
"""
import json
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
FIXTURE = REPO / "unreal/Launcher.Tests/Fixtures/snow-2609"
PARAMS = json.loads((REPO / "tools/unreal-engine/snow-params.json").read_text(encoding="utf-8"))
LEVEL = "/Game/Lunden/Generated/Lighting/Level_lighting"
CONTROL = "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C"
MPC = "/Game/Lunden/Seasons/MPC_LundenVegetation"
TOL = 1e-5

failures, rows = [], []


def check(ok, text):
    if not ok:
        failures.append(text)
        u.log_error("SNOW_COVER_FAIL " + text)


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


def put(name, value):
    """Without change notification: a notified edit re-runs the actor's construction and resets its loaded table."""
    weather.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


def at(y, m, d, hour, delta=0.0, snap=True):
    for name, value in (("Year", y), ("Month", m), ("Day", d), ("Hour", hour)):
        sky.set_editor_property(name, value)
    if snap:
        put("Shown", False)
    if weather.get_editor_property("WeatherFile"):
        weather.call_method("ApplyWeather")
    weather.call_method("UpdateSnow", (delta,))
    return weather.get_editor_property("SnowCover"), u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "SnowCover")


expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
check(expected["snowMonths"] == PARAMS["snowMonths"], "snow-params.json and the fixture disagree on the snow months")

# 2a. no table: the calendar (January 1, July 0)
cover, _ = at(2026, 1, 20, 12.5)
near(cover, 1.0, "calendar cover in January")
cover, _ = at(2026, 7, 20, 12.5)
near(cover, 0.0, "calendar cover in July")

# 1. every sample
weather.set_editor_property("WeatherFile", str(FIXTURE / "weather.csv").replace("\\", "/"))
weather.call_method("ReadTable")
check(weather.get_editor_property("HasTable"), "the fixture table was not read")
probe = bool(weather.call_method("Evaluate", (2026, 2, 7, 12.5)))
check(probe, "Evaluate finds no row for 7 February 12:30")
compared = partial = 0
for e in expected["covers"]:
    put("Manual", False)
    cover, published = at(e["y"], e["m"], e["d"], e["hour"] + 0.5)
    tag = f"{e['m']}/{e['d']} {e['hour']}:30"
    near(cover, e["cover"], tag + " SnowCover")
    near(published, e["cover"], tag + " MPC SnowCover")
    check(bool(weather.get_editor_property("Real")) == e["real"], f"{tag} real {weather.get_editor_property('Real')} != {e['real']}")
    rows.append({"m": e["m"], "d": e["d"], "hour": e["hour"], "real": e["real"], "web": e["cover"], "unreal": cover, "mpc": published})
    compared += 1
    partial += 0 < e["cover"] < 1
check(compared >= 150 and partial >= 10, f"only {compared} samples ({partial} partial)")

# 2b. easing: from a snapped 0 (7 Feb 23:30 after the thaw) to the real 1.0 of 31 Jan, one tick of 1 s moves 1/ease of the way
at(2026, 2, 9, 12.5)
cover, _ = at(2026, 1, 31, 12.5, delta=1.0, snap=False)
near(cover, 1.0 / PARAMS["ease"], "eased cover after 1 s")
check(not weather.get_editor_property("SnowLies"), "snow lies at a cover below SNOW_COVER.lies")
for _ in range(40):
    cover, _ = at(2026, 1, 31, 12.5, delta=0.5, snap=False)
near(cover, 1.0 - (1.0 - 1.0 / PARAMS["ease"]) * (1.0 - 0.5 / PARAMS["ease"]) ** 40, "eased cover after 20 s (web: shown += (target - shown) * dt / ease)")
check(weather.get_editor_property("SnowLies"), "snow does not lie at full cover")
check(u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "SnowLies") == 1.0, "MPC SnowLies is not 1")

# 2c. ForceCover pins the cover; a manual toggle hands it back to the calendar
put("ForceCover", 0.4)
cover, _ = at(2026, 2, 9, 12.5)
near(cover, 0.4, "ForceCover")
put("ForceCover", -1.0)
sky.call_method("ToggleRain")
cover, _ = at(2026, 2, 9, 12.5)
check(weather.get_editor_property("Manual"), "the manual toggle was not noticed")
near(cover, 1.0, "the manual weather's calendar cover in February")
actors.destroy_actor(weather)

out = PROJECT / "Saved/snow-cover-result.json"
out.write_text(json.dumps({"samples": rows, "failures": failures}, indent=1), encoding="utf-8")
u.log(f"LUNDEN_SNOW_COVER_TEST samples={compared} partial={partial} failures={len(failures)} result={out}")
if failures:
    raise RuntimeError(f"{len(failures)} snow cover checks failed: {failures[:5]}")
u.log("LUNDEN_SNOW_COVER_TEST_OK")
