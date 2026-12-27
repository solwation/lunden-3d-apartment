# #2772 — Unreal: the web's simulated fallback weather, the source crossfade and the valley mist

Design and limits: [Unreal docs, Simulated weather and valley mist (#2772)](../../development/unreal.md#simulated-weather-and-valley-mist-2772).
The web side is `src/weather.js` (`showersOn`, `rainAt`, `simTemp`, `Weather.state`, `Weather.ease`, `updateMist`) and
`src/valleymist.js` (`mistDensity`, `mistFog`); Unreal's is `BP_LundenRealWeather` (`python/weather_sim.py`,
`python/build_real_weather.py`) and the sky's `Mist` (`python/build_lighting.py` `LIGHT`).

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/export-weather-sim.mjs --check` (the web's own answers: 372 dated states, 480 quarter hours of five whole days — 2026-07-20 thunderstorm with hail, 2026-03-02 spring hail, 2026-01-11 two snow showers, 2026-10-03 two rain showers, 2026-06-01 dry — 180 `simTemp` rows, 150 `mistDensity` rows) | current |
| `python3 -m unittest tools/unreal-engine/tests/test_weather_sim.py` (the transcription folded on Python numbers) | 5 tests OK, every row within 1e-9 |
| `run-python.ps1 tools/unreal-engine/tests/weather_sim_check.py` (UE 5.8.4, headless): the Blueprint `RainAt` at all 852 rows, `SimTemp`, `MistDensity`, `ApplyWeather`/`ApplyWind` onto the sky without a table every hour of the five days, the fade simulated → real in four steps and back, `ForceFog`, `ForceMist`, the mist ease | `LUNDEN_WEATHER_SIM_TEST_OK` (0.116 ms per `RainAt`), [result](unreal-weather-sim-result.json) |
| PIE `test_weather_sim_live` (L_Lunden, no launcher): the running sky on every hour of the five days | 120 of 120 hours equal to the web (kind, strength, storm, cloud, wind speed within 1e-4 m/s and direction within 0.01°) |
| same: the launcher's fixture table arriving at a real hour (14 Jan 2026) | rain eases 0.843 → 0.506 over 3.0 s of game time (`WEATHER.climate.fade`), 42 frames in between, then real |
| same: `ForceFog` | sky `Mist` 1.0, `WeatherOvercast` 0.6, dry; after lifting it the mist eases (0.95 after 1 s towards 0) — [result](unreal-weather-sim-live-result.json) |
| `real_weather_check.py`, `wind_sim_check.py`, `frost_cover_check.py`, `snow_cover_check.py`, `wet_ground_check.py` | all OK (the hour without data and a malformed table now give the simulated weather) |
| PIE `test_wind_sim_live`, `test_seasons` | passed |
| `python3 -m unittest tools/unreal-engine/tests/test_sky_weather_source.py`, `node --test tools/unreal-engine/tests/graph-literals.test.mjs` | OK (new: the mist pulls the fog in) |
| `build_lighting.py --check` | `LUNDEN_LIGHTING_OK` (only `BP_LundenSky` changed) |
| `sync-import.ps1 -ExportFrom` the CI export `unreal-export-12d47d9cd7ac3fa5` | `LUNDEN_SYNC_IMPORT_OK`, 47 of 47 checks (with `home_keep.py` from before #3360 locally, see #3368) |

## Fog: web and Unreal

[web-unreal-fog.jpg](web-unreal-fog.jpg): the street east of START (x 2.875, z −12, yaw 90°, pitch 2°) on 21 June 2026
14:00, snow and frost off. Top: web (`capture-web-views.cjs` with `&weather=clear` and `&weather=fog`); bottom: Unreal
(`capture-streamed.ps1` with [shots-2772.json](shots-2772.json): `ForceFog`'s sky, `Mist` 1 and `WeatherOvercast` 0.6). In
both the forced fog greys the sky and hides the far end of the street.

Visible differences (light collector #3095): Unreal's exponential height fog also lightens the near street and the
facade, where the web's linear fog starts at 6 m and the road stays dark; the far end is less fully white in Unreal.

Not ported: the mist veils over Höje å (`ValleyVeils`), the mist's `above` cut for a high camera and the seeded calendar
in the wet ground's catch-up history after a clock jump. `WEATHER.climate.fade` is 3 s on the web; the issue's 15 s was
an older value.
