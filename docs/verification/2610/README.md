# #2610 — Unreal: hoar frost on lawns and roofs

Design and limits: [Unreal docs, Hoar frost (#2610)](../../development/unreal.md#lighting-sky-and-weather-2283).
Delivered in `de9a69d8`.

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/frost-cover-fixture.mjs` (the web's `frostCover` on 177 states sweeping every term plus seeded random ones, and on the 178 hours of the #2609 months through `RealWeather.at`, the snow cover and `sunDirection`) | `FROST_COVER_FIXTURE_OK grid=177 series=178 frosty=8 partial=113` |
| `run-python.ps1 tools/unreal-engine/tests/frost_cover_check.py` (UE 5.8.4, headless) | `LUNDEN_FROST_COVER_TEST grid=177 series=178 frosty=8 bare=132 worst=0.00000 failures=0`: `FrostTarget` = web within 1e-5 at every grid state; `UpdateFrost` and `MPC_LundenVegetation.FrostCover` on the #2609 launcher table = web at every hour (largest difference 3e-16; the sky's sun height within 5e-7 of `daycycle.js`); frost comes (8 hours > 0.5) and goes (132 hours at 0, e.g. under lying snow); `ForceFrost`; easing 1/3 after 1 s and the web's approach after 6 s; no frost without real weather. [Per-hour result](unreal-frost-cover-result.json) |
| `build_materials.py --check`, `build_real_weather.py --check` | `LUNDEN_MATERIALS_CHECK_OK 70 materials`, `LUNDEN_REAL_WEATHER_OK actor=1` |
| `snow_cover_check.py` (#2609 regression) | `LUNDEN_SNOW_COVER_TEST samples=179 partial=17 failures=0` |

## Web and Unreal at the same frost cover (21 June 14:00, forced cover 0 / 0.5 / 1, web `&frost=`, Unreal the shot's collection value)

Left web, right Unreal (`capture-web-views.cjs` / `capture-streamed.ps1`, Nanite kept).

- [Patio lawn](web-unreal-patio-lawn.jpg): the lawn frosts in patches at 0.5 and nearly all over at 1 in both; the hedge
  and paving stay as they are in both. Patches lie elsewhere (GPU hash noise differs bit for bit; no shelter texture).
- [Hus L roof and courtyard](web-unreal-roof.jpg): the felt roof and the courtyard lawn frost in step.
- [Car park](web-unreal-cars.jpg): **the parked cars' paint and glass frost only on the web**; in Unreal they are
  Interchange's own instances: #2792 (with the benches).

The frost's conditions (cold, clear, calm, dry, no snow, the sun low or set) are compared by the fixture, not by the images.
Follow-ups: #2792 (cars and benches), #2785 (the web's simulated temperature without real data).
