"""#2612: the simulated wind in a running game. Isolated PIE session of L_Lunden without the launcher (no real weather),
so BP_LundenRealWeather.ApplyWind drives the sky every tick:
1. after the game has run a moment, the sky's WindSpeed / WindFromDeg equal python/wind_sim.py `simulate` (the web's
   simWind, checked row by row in wind_sim_check.py) for the sky's own date, hour, rain / snow and storm (within the
   10 s of game clock ApplyWind may hold the last vector: 0.02 m/s, 0.5°);
2. the readers follow it: MPC_LundenWeather WindX / WindY (foliage sway, build_lighting.py's formula with PlanNorth) and
   the player's BPC_LundenAudio WindSpeed (wind sound);
3. after the sky's clock is moved an hour on, the next ticks give the new hour's simulated wind;
4. a wind set on the sky by someone else hands the wind over (WindManual) and stays.
Copy this script to Content/Python (untracked), then run-tests.ps1 -Filter Editor.Python.Lunden.test_wind_sim_live (-nosound).
Writes Saved/wind-sim-live-result.json and logs LUNDEN_WIND_SIM_LIVE_OK.
"""
import json
import math
from pathlib import Path
import sys
import time
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation  # noqa: E402
import wind_sim  # noqa: E402

audio_cls = u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C")
sky_cls = u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")
weather_cls = u.load_class(None, "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C")
MPC = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose the interaction world before running the live wind test")
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def expected(sky):
    g = sky.get_editor_property
    x, z = wind_sim.simulate(g("Year"), g("Month"), g("Day"), g("Hour"), max(g("Rain"), g("Snow")), g("Storm"))
    s = math.hypot(x, z)
    return s, ((math.degrees(math.atan2(-x, z)) + 360) % 360 if s > 0 else 0.0)


def wait(game, seconds):
    start = u.GameplayStatics.get_time_seconds(game)
    end = time.monotonic() + 60
    while u.GameplayStatics.get_time_seconds(game) - start < seconds:
        if time.monotonic() > end:
            raise RuntimeError("the PIE clock does not advance")
        yield


@u.AutomationScheduler.add_latent_command
def wind_sim_live_test():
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
        comp = pawn.get_component_by_class(audio_cls)

        def sample(label):
            speed, frm = sky.get_editor_property("WindSpeed"), sky.get_editor_property("WindFromDeg")
            want_speed, want_from = expected(sky)
            north = sky.get_editor_property("PlanNorth")
            mpc = [u.MaterialLibrary.get_scalar_parameter_value(game, MPC, k) for k in ("WindX", "WindY")]
            want_mpc = [-speed * math.sin(math.radians(frm - north)), speed * math.cos(math.radians(frm - north))]
            heard = comp.get_editor_property("WindSpeed") if comp else None
            row = {"label": label, "date": [sky.get_editor_property(k) for k in ("Year", "Month", "Day")],
                   "hour": sky.get_editor_property("Hour"), "rain": sky.get_editor_property("Rain"), "snow": sky.get_editor_property("Snow"),
                   "storm": sky.get_editor_property("Storm"), "sky": [speed, frm], "web": [want_speed, want_from],
                   "mpc": mpc, "mpcFromSky": want_mpc, "audioWindSpeed": heard, "windManual": weather.get_editor_property("WindManual")}
            rows.append(row)
            u.log(f"LUNDEN_WIND_SIM_LIVE {label}: {row}")
            if abs(speed - want_speed) > 0.02:
                failures.append(f"{label}: WindSpeed {speed} != web {want_speed}")
            if want_speed > 0.05 and abs((frm - want_from + 540) % 360 - 180) > 0.5:
                failures.append(f"{label}: WindFromDeg {frm} != web {want_from}")
            if math.dist(mpc, want_mpc) > 0.01:
                failures.append(f"{label}: MPC_LundenWeather wind {mpc} != {want_mpc} from the sky")
            if heard is None or abs(heard - speed) > 0.01:
                failures.append(f"{label}: BPC_LundenAudio WindSpeed {heard} != sky {speed}")
            return row

        yield from wait(game, 1.0)
        if weather.get_editor_property("WindManual"):
            failures.append("the wind was handed over without anyone setting it")
        first = sample("start")
        sky.set_editor_property("Hour", (sky.get_editor_property("Hour") + 1.0) % 24)
        yield from wait(game, 0.5)
        later = sample("one hour on")
        if abs(later["sky"][0] - first["sky"][0]) < 1e-6 and abs(later["sky"][1] - first["sky"][1]) < 1e-6:
            failures.append("the wind did not change when the clock moved an hour")
        sky.set_editor_property("WindSpeed", 3.25)
        yield from wait(game, 0.5)
        if not weather.get_editor_property("WindManual") or sky.get_editor_property("WindSpeed") != 3.25:
            failures.append(f"a wind set on the sky was not handed over: WindManual {weather.get_editor_property('WindManual')}, "
                            f"WindSpeed {sky.get_editor_property('WindSpeed')}")
        out = PROJECT / "Saved/wind-sim-live-result.json"
        out.write_text(json.dumps({"rows": rows, "failures": failures}, indent=1) + "\n", encoding="utf-8")
        if failures:
            raise RuntimeError(f"live wind: {len(failures)} failures, first: {failures[0]}")
        u.log(f"LUNDEN_WIND_SIM_LIVE_OK sky, foliage collection and wind sound follow simWind; hand-over; result {out}")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
