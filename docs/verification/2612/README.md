# #2612 — Unreal: the web's simulated wind

Design and limits: [Unreal docs, Simulated wind (#2612)](../../development/unreal.md#lighting-sky-and-weather-2283).
Delivered in `a4fbfaf0`.

## Checks (UE 5.8.4, Windows)

| Check | Result |
|---|---|
| `node tools/unreal-engine/export-wind.mjs --check` | `wind-params.json is current` (1153 series rows, 295 dated cases from the web's own `simWind`) |
| `run-python.ps1 tools/unreal-engine/tests/wind_sim_check.py` (headless) | `wind-sim: 1448 rows, worst Unreal 4.441e-14 m/s, folded 4.441e-14, 121 sky applications`, `LUNDEN_WIND_SIM_TEST_OK`: `SimWind` = web at every row (tolerance 1e-9 m/s); `ApplyWind` puts it on the sky's `WindSpeed`/`WindFromDeg`; held within 10 s of game clock and recomputed after; snow counts as what falls; the #2608 fixture's real wind wins; an hour without real wind gets the simulated one; a wind set on the sky is handed over. [Summary](unreal-wind-sim-summary.json) |
| `run-tests.ps1 -Filter Editor.Python.Lunden.test_wind_sim_live` (PIE on `L_Lunden`, `-nullrhi -nosound`, no launcher) | `LUNDEN_WIND_SIM_LIVE_OK`: the running sky 5.3959 m/s from 286.48° against the web's 5.3959 / 286.49° for its own clock (6 Dec 10:57); `MPC_LundenWeather` `WindX`/`WindY` (foliage) and `BPC_LundenAudio.WindSpeed` (wind sound) follow it; an hour on 5.4614 / 288.38° = web; the hand-over. The automation run is marked failed only by #2724 (`BP_LundenLime` canvas without RHI). [Result](unreal-wind-sim-live-result.json) |
| `build_real_weather.py --check`, `real_weather_check.py`, `frost_cover_check.py` (regressions) | `LUNDEN_REAL_WEATHER_OK actor=1`, `LUNDEN_REAL_WEATHER_TEST samples=37 sky=37 failures=0`, `LUNDEN_FROST_COVER_TEST ... failures=0` |

## Web and Unreal over three days of game time

![Wind speed and direction, web against Unreal](wind-web-unreal-series.png)

Blue: the web's `simWind`; orange: `BP_LundenRealWeather.SimWind` (one point an hour); bottom: the largest x/z difference
per row, on a log scale, against the 1e-9 m/s tolerance. The wind is not visible in a still picture; the comparison is numeric.

Not covered here: the curtains' draught (#2752, not yet ported, will read the sky's wind) and the web's 15 s ease when
the source changes between real and simulated wind (documented as not ported).
