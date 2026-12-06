# #2800 — Unreal: wetness caught up after a clock jump

Design and limits: [Unreal docs, Weather / catch-up after a clock jump (#2800)](../../development/unreal.md#lighting-sky-and-weather-2283).
The web side is `src/wetground.js` `GroundWetness.update` / `spinUp`; Unreal's is `BP_LundenSky.WetClock`,
`SpinUpWet`, `WetFallAt` (`python/wet_ground.py`) and `BP_LundenRealWeather.WriteHistory` (`python/build_real_weather.py`).

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/wet-ground-fixture.mjs` (new: 103 `jump` rows through the web's own `GroundWetness.update` on the launcher's fixture month `weather-2608`, in UTC: the first update, three hours of real rain on 14 January step by step, jumps of 2, 3, 6, 12 and 20 h, back 5 h, on in quarter hours after a jump, from before the rain to after it, the player's clear or rainy weather) | `WET_GROUND_FIXTURE_OK steps=224 pooled=178 damp=148 sun=2.61h night=5.4h ripple=190 jump=103 spun=9` |
| `run-python.ps1 tools/unreal-engine/tests/wet_ground_check.py` (UE 5.8.4, headless) | `LUNDEN_WET_GROUND_TEST … jump=103 jumpWorst=4.73e-07 failures=0`: each row as two frames (real weather `ApplyWeather`, `WetClock`, `WriteHistory`, `WetClock`) gives the web's film and puddles within 5e-7, with the real rain and temperature on the sky; without any real weather actor a jump waits two ticks and then soaks from the sky's own rain; Tick calls `WetClock`. Earlier sections unchanged (steps, drying course, collection, kinds, ripple). [Result](unreal-wet-ground-result.json) |
| `real_weather_check.py`, `build_real_weather.py --check`, `build_lighting.py --check`, `check-lighting.py` | `LUNDEN_REAL_WEATHER_TEST samples=37 sky=37 failures=0`, `LUNDEN_REAL_WEATHER_OK actor=1`, `LUNDEN_LIGHTING_OK check passed (52 lamp light functions)`, `BP_LundenSky Lunden.SpecHash matches current lighting inputs` |
| `sync-import.ps1` (full, export of `ec9f78b5`, before the change) | `LUNDEN_SYNC_IMPORT_OK` |

Selected rows (film / puddles, web = Unreal to six decimals):

| From | To | Kind | Result |
|---|---|---|---|
| 14 Jan 05:00 (dry) | 11:00 (+6 h) | catch-up | 0.403692 / 0.724833 |
| 09:00, after 3 h of rain (1 / 1) | 11:00 (+2 h) | one step, dry weather now | 0.32888 / 0.511085 |
| 09:00 | 15:15 (+6.25 h) | catch-up (storm and hail 12–15) | 0.873747 / 0.947394 |
| 09:00 | 21:00 (+12 h) | catch-up | 0 / 0 |
| 09:00 | 04:00 (back 5 h) | catch-up | 0 / 0 |
| 09:00, player's clear / rain | 15:00 | catch-up, forced | 0 / 0 and 1 / 1 |

## Web and Unreal after the same jump

[web-unreal-after-jump.jpg](web-unreal-after-jump.jpg): the street at START (`street-puddles`, x 2.875, z −12, yaw 180°,
pitch −30°) on 14 January 2026 11:00, snow and frost off, after a jump from 05:00 past three hours of real rain.
Top: web (`capture-web-views.cjs` with `&weather=clear&snow=0&frost=0&wet=0.4037,0.7248`, the view's own 11:00
lighting) and Unreal (`capture-streamed.ps1` with [shots-2800.json](shots-2800.json)), both with the film and puddles
their own catch-up computed. Bottom: web dry, and Unreal as before #2800 (the jump was not counted: dry). The asphalt
darkens and the puddles appear in both after the jump.

Visible differences and their open issues: the puddles cover less of the street in Unreal (#2797), the road crack
(#2571), the blocky asphalt grain (#2843), the lighter, greyer asphalt (#2853) and the darker, bluer window panes across
the street (#2852).

Not ported: the web's seeded weather calendar for hours without real data (they count as dry in Unreal). The web's
history shifts its rough sun shape by the browser's time-zone offset (#2851); Unreal uses the local hour, and the
fixture runs in UTC where both agree. No PIE run: the Tick wiring is checked in the Blueprint graph, the behaviour by
calling `WetClock` as two frames.
