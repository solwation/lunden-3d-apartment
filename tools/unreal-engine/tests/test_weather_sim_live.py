"""#2772: the web's simulated fallback weather in a running game. Isolated PIE session of L_Lunden without the launcher (no
real weather); an unattended run starts in the player's own weather (Manual), so the test hands it back (Manual false):
1. on each of weather-sim-params.json's series days (a thunderstorm with hail, spring hail, two snow showers, two rain showers,
   a dry day; src/weather.js itself) the sky clock is set to every hour of the day; after a few ticks the sky's Rain / Snow /
   Hail / Storm / WeatherOvercast are the web's kind and strength and its WindSpeed / WindFromDeg the web's simWind with that
   weather (24 hours a day, at least ten consecutive hours of each kind);
2. the source switch crossfades: the launcher's fixture table (weather-2608) arriving at a real hour eases the sky's rain from
   the simulated value to the real one over WEATHER.climate.fade s of game time (a value in between first, the real one after);
3. a forced fog (ForceFog, the web's &weather=fog) pulls the sky's valley mist in (Mist ≥ 0.4, MPC-free: the height fog's
   density rises towards the 80 m density), and lifting it lets the mist ease back over VALLEY_MIST.ease s.
Copy this script to Content/Python (untracked), then run-tests.ps1 -Filter Editor.Python.Lunden.test_weather_sim_live.
Writes Saved/weather-sim-live-result.json and logs LUNDEN_WEATHER_SIM_LIVE_OK.
"""
import json
import math
from pathlib import Path
import sys
import time
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
TOOLS = REPO / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation  # noqa: E402
import weather_sim  # noqa: E402

FIXTURE = REPO / "unreal/Launcher.Tests/Fixtures/weather-2608"
sky_cls = u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")
weather_cls = u.load_class(None, "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose the interaction world before running the live weather test")
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()
P = weather_sim.params()
NAMES = {0: "clear", 1: "rain", 2: "snow", 3: "hail"}


def wait(game, seconds):
    start = u.GameplayStatics.get_time_seconds(game)
    end = time.monotonic() + 60
    while u.GameplayStatics.get_time_seconds(game) - start < seconds:
        if time.monotonic() > end:
            raise RuntimeError("the PIE clock does not advance")
        yield


def frames(n):
    for _ in range(n):
        yield


@u.AutomationScheduler.add_latent_command
def weather_sim_live_test():
    failures, rows = [], []
    try:
        end = time.monotonic() + 180
        while True:
            if time.monotonic() > end:
                raise RuntimeError("PIE did not load the player, the sky and the real weather actor")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                sky = u.GameplayStatics.get_actor_of_class(game, sky_cls)
                weather = u.GameplayStatics.get_actor_of_class(game, weather_cls)
                if sky and weather:
                    break
            yield
        g = sky.get_editor_property

        def put(name, value):  # (NEVER: a change notification re-runs the construction and resets the actor's state)
            weather.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        for name, value in (("UseClock", False), ("TimeScale", 0.0)):
            sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        put("Manual", False)
        put("WindManual", False)
        yield from wait(game, 0.3)

        # 1. the series days, every hour
        runs = {}
        for y, m, d, hour, rain, kind, storm, overcast, wx, wz in P["series"][::4]:
            for name, value in (("Year", y), ("Month", m), ("Day", d), ("Hour", float(hour))):
                sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
            yield from frames(3)
            got = {"rain": g("Rain"), "snow": g("Snow"), "hail": g("Hail"), "storm": g("Storm"), "overcast": g("WeatherOvercast"),
                   "windSpeed": g("WindSpeed"), "windFrom": g("WindFromDeg"), "temperature": g("Temperature"), "src": weather.get_editor_property("Src")}
            shown_kind = 3 if got["hail"] else 2 if got["snow"] > 1e-9 else 1 if got["rain"] > 1e-9 else 0
            strength = max(got["rain"], got["snow"])
            speed = math.hypot(wx, wz)
            frm = (math.degrees(math.atan2(-wx, wz)) + 360) % 360 if speed > 0 else 0.0
            tag = f"{y}-{m:02d}-{d:02d} {hour:05.2f}"
            web_kind = kind if rain > 1e-9 else 0
            ok = got["src"] == 1 and shown_kind == web_kind and abs(strength - rain) <= 1e-6 and got["storm"] == bool(storm) \
                and abs(got["overcast"] - overcast) <= 1e-6 and abs(got["windSpeed"] - speed) <= 1e-4 \
                and (speed < 0.05 or abs((got["windFrom"] - frm + 540) % 360 - 180) <= 0.01)
            if not ok:
                failures.append(f"{tag}: Unreal {got} kind {shown_kind} != web rain {rain} kind {kind} storm {storm} overcast {overcast} wind {speed:.4f}/{frm:.2f}")
            rows.append({"date": [y, m, d], "hour": hour, "unreal": {**got, "kind": NAMES[shown_kind]},
                         "web": {"rain": rain, "kind": NAMES[kind], "storm": bool(storm), "overcast": overcast, "windSpeed": speed, "windFrom": frm}, "ok": ok})
            runs.setdefault((y, m, d), []).append(ok)
        for day, oks in runs.items():
            longest = best = 0
            for ok in oks:
                best = best + 1 if ok else 0
                longest = max(longest, best)
            if longest < 10:
                failures.append(f"{day}: only {longest} consecutive hours match the web")
        u.log(f"LUNDEN_WEATHER_SIM_LIVE series {len(rows)} hours, {sum(r['ok'] for r in rows)} equal to the web")

        # 2. the crossfade when real weather arrives
        fade = float(P["weather"]["climate"]["fade"])
        expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
        real = next(e for e in expected["fresh"] if e["real"] and e["kind"] in (1, 3) and e["rain"] > 0.5)
        for name, value in (("Year", real["y"]), ("Month", real["m"]), ("Day", real["d"]), ("Hour", float(real["hour"]))):
            sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        yield from wait(game, 0.3)
        before = weather.get_editor_property("OutRain")
        put("WeatherFile", str(FIXTURE / "weather.csv").replace("\\", "/"))
        weather.call_method("ReadTable")
        t0 = u.GameplayStatics.get_time_seconds(game)
        trace = []
        while u.GameplayStatics.get_time_seconds(game) - t0 < fade + 1.0:
            yield
            trace.append({"t": u.GameplayStatics.get_time_seconds(game) - t0, "rain": g("Rain"), "fade": weather.get_editor_property("Fade"),
                          "src": weather.get_editor_property("Src")})
        mid = [s for s in trace if 0.2 * fade < s["t"] < 0.8 * fade]
        between = [s for s in mid if min(before, real["rain"]) + 0.02 < s["rain"] < max(before, real["rain"]) - 0.02]
        if abs(before - real["rain"]) > 0.1 and not between:
            failures.append(f"no crossfade: rain from {before} to {real['rain']}: {mid[:3]}")
        if abs(trace[-1]["rain"] - real["rain"]) > 1e-6 or trace[-1]["src"] != 2:
            failures.append(f"the real weather did not take over after the fade: {trace[-1]} vs {real['rain']}")
        u.log(f"LUNDEN_WEATHER_SIM_LIVE fade {before:.3f} -> {real['rain']:.3f} over {fade} s: {len(between)} frames in between")

        # 3. a forced fog pulls the mist in; lifting it eases the mist back
        put("WeatherFile", "")
        put("HasTable", False)
        for name, value in (("Year", 2026), ("Month", 10), ("Day", 12), ("Hour", 7.5)):
            sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        put("ForceFog", True)
        yield from frames(3)
        fog = {"mist": g("Mist"), "overcast": g("WeatherOvercast"), "rain": g("Rain")}
        if fog["mist"] < 0.4 or abs(fog["overcast"] - P["mist"]["fogOvercast"]) > 1e-6 or fog["rain"] != 0:
            failures.append(f"a forced fog did not bring the mist: {fog}")
        put("ForceFog", False)
        yield from wait(game, 1.0)
        lifted = g("Mist")
        goal = weather.get_editor_property("MistGoal")
        if not (min(goal, fog["mist"]) - 1e-6 <= lifted <= max(goal, fog["mist"]) + 1e-6) or (abs(fog["mist"] - goal) > 0.1 and abs(lifted - goal) < 1e-3):
            failures.append(f"the mist did not ease after the fog lifted: {fog['mist']} -> {lifted} (goal {goal})")
        out = PROJECT / "Saved/weather-sim-live-result.json"
        out.write_text(json.dumps({"rows": rows, "fade": trace, "fog": fog, "lifted": lifted, "goal": goal, "failures": failures}, indent=1) + "\n",
                       encoding="utf-8")
        if failures:
            raise RuntimeError(f"live weather: {len(failures)} failures, first: {failures[:3]}")
        u.log(f"LUNDEN_WEATHER_SIM_LIVE_OK the sky follows the web's simulated weather, crossfades and fogs; result {out}")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
