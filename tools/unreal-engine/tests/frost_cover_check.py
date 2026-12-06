"""#2610: the hoar frost of BP_LundenRealWeather against the web's src/frost.js on the shared fixture, headless in the editor.

    run-python.ps1 tools/unreal-engine/tests/frost_cover_check.py

Needs build_lighting.py, build_audio.py, build_materials.py (FrostCover on MPC_LundenVegetation) and build_real_weather.py.
In the generated lighting level (not saved) it spawns the real weather actor next to the sky and
1. grid: calls FrostTarget at every state of tools/unreal-engine/tests/fixtures/frost-2610.json (each term of frostCover swept
   from a frosty night, plus seeded random states) and compares it with the web's cover;
2. series: reads the #2609 launcher table (unreal/Launcher.Tests/Fixtures/snow-2609/weather.csv) and, at every series hour,
   sets the sky's date and hour, runs UpdateSky, ApplyWeather, UpdateSnow and UpdateFrost (snapped) and compares the actor's
   FrostCover and MPC_LundenVegetation's FrostCover with the web's chain (realweather.js at, the snow cover, daycycle.js
   sunDirection); frost has to come and go (frosty and frost-free hours);
3. ForceFrost pins the cover, a new value eases in over FROST.ease seconds, and without real weather there is none.
Writes Saved/frost-cover-result.json and logs LUNDEN_FROST_COVER_TEST_OK.
"""
import json
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
FIXTURE = json.loads((REPO / "tools/unreal-engine/tests/fixtures/frost-2610.json").read_text(encoding="utf-8"))
PARAMS = json.loads((REPO / "tools/unreal-engine/frost-params.json").read_text(encoding="utf-8"))
TABLE = REPO / "unreal/Launcher.Tests/Fixtures/snow-2609/weather.csv"
LEVEL = "/Game/Lunden/Generated/Lighting/Level_lighting"
CONTROL = "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C"
MPC = "/Game/Lunden/Seasons/MPC_LundenVegetation"
TOL = 1e-5
SERIES_TOL = 0.02  # the sky's sun (build_lighting.py's transcription, in UE's double maths) against daycycle.js near the sun term's ramp

failures, rows = [], []


def check(ok, text):
    if not ok:
        failures.append(text)
        u.log_error("FROST_COVER_FAIL " + text)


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


def mpc_frost():
    return u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "FrostCover")


def at(y, m, d, hour, delta=0.0):
    for name, value in (("Year", y), ("Month", m), ("Day", d), ("Hour", hour)):
        sky.set_editor_property(name, value)
    sky.call_method("UpdateSky")
    put("Shown", False)
    if weather.get_editor_property("WeatherFile"):
        weather.call_method("ApplyWeather")
    weather.call_method("UpdateSnow", (0.0,))
    weather.call_method("UpdateFrost", (delta,))
    return weather.get_editor_property("FrostCover"), mpc_frost()


# 1. the grid
grid_partial = 0
for i, s in enumerate(FIXTURE["grid"]):
    got = weather.call_method("FrostTarget", (s["temp"], s["overcast"], s["wind"], s["rain"], s["snow"], s["sunY"], s["evening"]))
    got = float(got[0] if isinstance(got, tuple) else got)
    near(got, s["cover"], f"grid {i} {s}")
    grid_partial += 0 < s["cover"] < 1
check(len(FIXTURE["grid"]) >= 150 and grid_partial >= 50, f"grid too small: {len(FIXTURE['grid'])} ({grid_partial} partial)")

# 3a. no real weather: no frost (10 °C), on a clear January night
cover, published = at(2026, 1, 27, 0.5)
near(cover, 0.0, "no real weather: frost")
near(published, 0.0, "no real weather: MPC frost")

# 2. the series on the launcher table
weather.set_editor_property("WeatherFile", str(TABLE).replace("\\", "/"))
weather.call_method("ReadTable")
check(weather.get_editor_property("HasTable"), "the #2609 table was not read")
frosty = bare = 0
worst = 0.0
for e in FIXTURE["series"]:
    put("Manual", False)
    cover, published = at(e["y"], e["m"], e["d"], e["hour"] + 0.5)
    tag = f"{e['m']}/{e['d']} {e['hour']}:30"
    sun_z = sky.get_editor_property("SunDirection").z
    near(cover, e["cover"], tag + f" FrostCover (sunY web {e['sunY']} unreal {sun_z:.6f})", SERIES_TOL)
    near(published, 0.0 if cover < 0.003 else cover, tag + " MPC FrostCover")
    worst = max(worst, abs(cover - e["cover"]))
    rows.append({"m": e["m"], "d": e["d"], "hour": e["hour"], "web": e["cover"], "unreal": cover, "mpc": published,
                 "sunYWeb": e["sunY"], "sunYUnreal": sun_z, "snow": weather.get_editor_property("SnowCover")})
    frosty += e["cover"] > 0.5 and cover > 0.5
    bare += e["cover"] == 0 and published == 0
check(frosty >= 5 and bare >= 50, f"frost does not come and go on the series: {frosty} frosty, {bare} bare hours")

# 3b. ForceFrost pins it; a new value eases in over FROST.ease seconds (FrostCover.update)
put("ForceFrost", 0.6)
cover, published = at(2026, 2, 3, 12.5)
near(cover, 0.6, "ForceFrost")
near(published, 0.6, "MPC FrostCover at ForceFrost")
put("ForceFrost", -1.0)
at(2026, 2, 3, 12.5)  # (noon, snow lies: 0)
cover, _ = at(2026, 2, 17, 0.5, delta=1.0)  # (a frosty night after the snow: 1)
near(cover, 1.0 / PARAMS["ease"], "eased frost after 1 s")
for _ in range(10):
    weather.call_method("UpdateFrost", (0.5,))
near(weather.get_editor_property("FrostCover"), 1.0 - (1.0 - 1.0 / PARAMS["ease"]) * (1.0 - 0.5 / PARAMS["ease"]) ** 10,
     "eased frost after 6 s (web: shown += (target - shown) * dt / ease)")
actors.destroy_actor(weather)

out = PROJECT / "Saved/frost-cover-result.json"
out.write_text(json.dumps({"series": rows, "failures": failures}, indent=1), encoding="utf-8")
u.log(f"LUNDEN_FROST_COVER_TEST grid={len(FIXTURE['grid'])} series={len(rows)} frosty={frosty} bare={bare} "
      f"worst={worst:.5f} failures={len(failures)} result={out}")
if failures:
    raise RuntimeError(f"{len(failures)} frost cover checks failed: {failures[:5]}")
u.log("LUNDEN_FROST_COVER_TEST_OK")
