# #2608 — Unreal: real weather with fallback

Verification of the Unreal port of the web's Open-Meteo weather (`src/realweather.js`) through the launcher
(`unreal/Launcher/WeatherBridge.cs`) and `Generated/RealWeather/BP_LundenRealWeather` (`tools/unreal-engine/python/build_real_weather.py`).
Design and limits: [Unreal docs, Real weather (#2608)](../../development/unreal.md#lighting-sky-and-weather-2283).

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/real-weather-fixture.mjs` (committed fixture = what the web's `parseMonth`/`RealWeather.at` give) | `REAL_WEATHER_FIXTURE_OK 39 samples` |
| `dotnet test unreal/Launcher.Tests --filter WeatherBridge` with `LUNDEN_WEATHER_LIVE=1` (WSL, .NET 10.0.115) | 8/8 passed ([launcher-tests.txt](launcher-tests.txt)): web parity fresh and after the cache round trip, exact web URL, malformed bodies, HTTP 500 / bad body / no response → no table, restart from cache (online and `--offline`), committed game table, one live request |
| Live request (2026-12-06 02:54, real Open-Meteo forecast for December) | 288 hourly rows; now: 2.0 °C, nothing falls, cloud 0.55, wind 1.9 m/s |
| `run-python.ps1 tools/unreal-engine/tests/real_weather_check.py` (UE 5.8.4, Windows, headless commandlet) | `LUNDEN_REAL_WEATHER_TEST samples=37 sky=37 failures=0` ([unreal-run.txt](unreal-run.txt), [result JSON](unreal-real-weather-result.json)), tolerance 1e-6 (MPC 1e-5) |
| Fallbacks in the same Unreal run | missing table → nothing found; malformed rows (3 and 16 fields) → manual rain kept; hour without data after real hours → sky cleared once; manual `ToggleSnow` after real weather → real weather stops |
| `build_real_weather.py --check`, `build_lighting.py --check` | `LUNDEN_REAL_WEATHER_OK actor=1`, `LUNDEN_LIGHTING_OK check passed (52 lamp light functions)` |
| `test_sky_weather_source.py` (new cloud-cover case + flash envelope) | 2/2 OK ([sky-formula-test.txt](sky-formula-test.txt)); the two older cases fail on `main` already (#2767) |

The request sends exactly the web's query (`latitude=55.685&longitude=13.181&start_date…&end_date…&hourly=…&wind_speed_unit=ms&timezone=Europe%2FStockholm`);
the launcher test asserts no `Cookie`, `Referer` or `User-Agent` header.

No result images: the change is a data path (no visual difference at a fixed weather state; the sky's rain, snow and cloud
rendering is unchanged and already verified in #2283/#2307/#2439).

## Web and Unreal on the same saved series (fixture January 2026, 37 hours with data)

Web = `RealWeather.at` in `src/realweather.js`; Unreal = `BP_LundenRealWeather.Evaluate` reading the launcher's table, and
the sky's `MPC_LundenWeather.Overcast` after `ApplyWeather` + `UpdateSky` against the web's `day.overcast`.

| Datum, timme | Temp webb / Unreal (°C) | Slag | Styrka webb / Unreal | Moln webb / Unreal | Åska | Vind x, z (m/s) webb / Unreal | Himlens Overcast (MPC) / webbens day.overcast |
|---|---|---|---|---|---|---|---|
| 2026-01-14 5.5 | 2.250 / 2.250 | regn / regn | 0.2270 / 0.2270 | 0.5951 / 0.5951 | nej / nej | 1.451, -4.676 / 1.451, -4.676 | 0.5951 / 0.5951 |
| 2026-01-14 6 | 2.400 / 2.400 | regn / regn | 0.4540 / 0.4540 | 0.5902 / 0.5902 | nej / nej | 2.104, -4.314 / 2.104, -4.314 | 0.5902 / 0.5902 |
| 2026-01-14 6.25 | 2.425 / 2.425 | regn / regn | 0.5060 / 0.5060 | 0.6578 / 0.6578 | nej / nej | 2.328, -4.040 / 2.328, -4.040 | 0.6578 / 0.6578 |
| 2026-01-14 7.5 | 2.200 / 2.200 | regn / regn | 0.8310 / 0.8310 | 0.9303 / 0.9303 | nej / nej | 3.232, -2.609 / 3.232, -2.609 | 0.9303 / 0.9303 |
| 2026-01-14 8 | 1.900 / 1.900 | regn / regn | 1.0000 / 1.0000 | 1.0000 / 1.0000 | nej / nej | 3.464, -2.000 / 3.464, -2.000 | 1.0000 / 1.0000 |
| 2026-01-14 8.9 | 1.900 / 1.900 | regn / regn | 0.4267 / 0.4267 | 0.5247 / 0.5247 | nej / nej | 3.416, -0.909 / 3.416, -0.909 | 0.5247 / 0.5247 |
| 2026-01-14 9.5 | 1.900 / 1.900 | regn / regn | 0.1815 / 0.1815 | 0.5110 / 0.5110 | nej / nej | 3.201, -0.289 / 3.201, -0.289 | 0.5110 / 0.5110 |
| 2026-01-14 10 | 1.900 / 1.900 | – / – | 0.0000 / 0.0000 | 0.5500 / 0.5500 | nej / nej | 2.993, 0.209 / 2.993, 0.209 | 0.5500 / 0.5500 |
| 2026-01-14 11.5 | 1.600 / 1.600 | regn / regn | 0.4500 / 0.4500 | 0.7750 / 0.7750 | ja / ja | 1.955, 1.064 / 1.955, 1.064 | 0.7750 / 0.7750 |
| 2026-01-14 12 | 1.500 / 1.500 | regn / regn | 0.9000 / 0.9000 | 1.0000 / 1.0000 | ja / ja | 1.576, 1.231 / 1.576, 1.231 | 1.0000 / 1.0000 |
| 2026-01-14 12.4 | 1.140 / 1.140 | regn / regn | 0.9000 / 0.9000 | 1.0000 / 1.0000 | ja / ja | 1.313, 1.263 / 1.313, 1.263 | 1.0000 / 1.0000 |
| 2026-01-14 12.9 | 0.690 / 0.690 | hagel / hagel | 0.9000 / 0.9000 | 1.0000 / 1.0000 | ja / ja | 0.984, 1.303 / 0.984, 1.303 | 1.0000 / 1.0000 |
| 2026-01-14 13 | 0.600 / 0.600 | hagel / hagel | 0.9000 / 0.9000 | 1.0000 / 1.0000 | ja / ja | 0.918, 1.311 / 0.918, 1.311 | 1.0000 / 1.0000 |
| 2026-01-14 13.7 | 0.320 / 0.320 | hagel / hagel | 0.9000 / 0.9000 | 1.0000 / 1.0000 | ja / ja | 0.535, 1.192 / 0.535, 1.192 | 1.0000 / 1.0000 |
| 2026-01-14 14.5 | 0.050 / 0.050 | hagel / hagel | 0.4500 / 0.4500 | 0.6000 / 0.6000 | ja / ja | 0.193, 1.021 / 0.193, 1.021 | 0.6000 / 0.6000 |
| 2026-01-14 15.25 | -0.225 / -0.225 | – / – | 0.0000 / 0.0000 | 0.3000 / 0.3000 | nej / nej | -0.036, 0.843 / -0.036, 0.843 | 0.3000 / 0.3000 |
| 2026-01-14 23.5 | -4.800 / -4.800 | – / – | 0.0000 / 0.0000 | 0.3000 / 0.3000 | nej / nej | -1.117, -1.572 / -1.117, -1.572 | 0.3000 / 0.3000 |
| 2026-01-15 2.5 | -4.250 / -4.250 | snö / snö | 0.2725 / 0.2725 | 0.4543 / 0.4543 | nej / nej | 0.865, -3.198 / 0.865, -3.198 | 0.3180 / 0.3180 |
| 2026-01-15 3 | -3.200 / -3.200 | snö / snö | 0.5450 / 0.5450 | 0.7085 / 0.7085 | nej / nej | 1.407, -3.314 / 1.407, -3.314 | 0.4960 / 0.4960 |
| 2026-01-15 3.6 | -3.740 / -3.740 | snö / snö | 0.8180 / 0.8180 | 0.8834 / 0.8834 | nej / nej | 2.144, -3.210 / 2.144, -3.210 | 0.6184 / 0.6184 |
| 2026-01-15 4 | -4.100 / -4.100 | snö / snö | 1.0000 / 1.0000 | 1.0000 / 1.0000 | nej / nej | 2.635, -3.141 / 2.635, -3.141 | 0.7000 / 0.7000 |
| 2026-01-15 4.8 | -4.420 / -4.420 | snö / snö | 0.5008 / 0.5008 | 0.5910 / 0.5910 | nej / nej | 3.546, -2.589 / 3.546, -2.589 | 0.4137 / 0.4137 |
| 2026-01-15 5.5 | -3.250 / -3.250 | snö / snö | 0.3630 / 0.3630 | 0.4719 / 0.4719 | nej / nej | 4.242, -1.901 / 4.242, -1.901 | 0.3303 / 0.3303 |
| 2026-01-15 6.2 | -1.480 / -1.480 | snö / snö | 0.3500 / 0.3500 | 0.4550 / 0.4550 | nej / nej | 4.808, -1.062 / 4.808, -1.062 | 0.3185 / 0.3185 |
| 2026-01-15 7 | 0.600 / 0.600 | regn / regn | 0.3500 / 0.3500 | 0.4550 / 0.4550 | nej / nej | 5.199, 0.091 / 5.199, 0.091 | 0.4550 / 0.4550 |
| 2026-01-15 7.75 | 0.975 / 0.975 | regn / regn | 0.0875 / 0.0875 | 0.1138 / 0.1138 | nej / nej | 5.152, 1.274 / 5.152, 1.274 | 0.1138 / 0.1138 |
| 2026-01-15 8.5 | -2.100 / -2.100 | – / – | 0.0000 / 0.0000 | 0.2750 / 0.2750 | nej / nej | 4.821, 2.412 / 4.821, 2.412 | 0.2750 / 0.2750 |
| 2026-01-16 9.5 | 1.100 / 1.100 | – / – | 0.0000 / 0.0000 | 0.5500 / 0.5500 | nej / nej | 0.353, 2.878 / 0.353, 2.878 | 0.5500 / 0.5500 |
| 2026-01-16 11.5 | -0.500 / -0.500 | – / – | 0.0000 / 0.0000 | 0.3000 / 0.3000 | nej / nej | -1.771, 3.475 / -1.771, 3.475 | 0.3000 / 0.3000 |
| 2026-01-16 12 | -0.700 / -0.700 | – / – | 0.0000 / 0.0000 | 0.0000 / 0.0000 | nej / nej | – / – | 0.0000 / 0.0000 |
| 2026-01-16 12.5 | -0.900 / -0.900 | – / – | 0.0000 / 0.0000 | 0.0250 / 0.0250 | nej / nej | – / – | 0.0250 / 0.0250 |
| 2026-01-16 13.5 | -1.350 / -1.350 | – / – | 0.0000 / 0.0000 | 0.1250 / 0.1250 | nej / nej | – / – | 0.1250 / 0.1250 |
| 2026-01-31 22.5 | -4.350 / -4.350 | – / – | 0.0000 / 0.0000 | 0.6000 / 0.6000 | nej / nej | 0.918, -0.969 / 0.918, -0.969 | 0.6000 / 0.6000 |
| 2026-01-31 23 | -4.100 / -4.100 | – / – | 0.0000 / 0.0000 | 0.6000 / 0.6000 | nej / nej | 1.166, -0.944 / 1.166, -0.944 | 0.6000 / 0.6000 |
| 2026-01-31 23.9 | -4.100 / -4.100 | – / – | 0.0000 / 0.0000 | 0.6000 / 0.6000 | nej / nej | 1.166, -0.944 / 1.166, -0.944 | 0.6000 / 0.6000 |
| 2026-01-01 0 | -2.000 / -2.000 | – / – | 0.0000 / 0.0000 | 0.0000 / 0.0000 | nej / nej | 1.881, -5.168 / 1.881, -5.168 | 0.0000 / 0.0000 |
| 2026-01-01 0.5 | -1.650 / -1.650 | – / – | 0.0000 / 0.0000 | 0.0250 / 0.0250 | nej / nej | 2.596, -4.780 / 2.596, -4.780 | 0.0250 / 0.0250 |
