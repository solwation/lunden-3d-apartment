# #2611 — Unreal: wet, sheltered and drying surfaces

Design and limits: [Unreal docs, Weather / wet ground (#2611)](../../development/unreal.md#lighting-sky-and-weather-2283).
Delivered in `13cadc0a`.

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/wet-ground-fixture.mjs` (the web's `wetStep` over a downpour, light rain, drying at night, in sun and warmth, a short shower, a cold afternoon, tiny steps and 160 seeded random steps) | `WET_GROUND_FIXTURE_OK steps=224 pooled=178 damp=148 sun=2.61h night=5.4h` |
| `run-python.ps1 tools/unreal-engine/tests/wet_ground_check.py` (UE 5.8.4, headless) | `LUNDEN_WET_GROUND_TEST steps=224 pooled=178 damp=148 worst=4.99e-07 sun=2.61h night=5.40h failures=0`: `StepWet` = web at every step (each from Unreal's own previous state); soaked ground dries in 2.61 h in the sun and 5.40 h at night as on the web; `UpdateSky` publishes `Wet`/`WetPool`; every tiled instance carries its web class's `WetKind`, the sheltered portik paving (`MI_LundenPatioPaving`) and the indoor tiles none. [Result](unreal-wet-ground-result.json) |
| `build_lighting.py --check`, `build_materials.py --check` | `LUNDEN_LIGHTING_OK check passed (52 lamp light functions)`, `LUNDEN_MATERIALS_CHECK_OK 70 materials` |

## Web and Unreal at the same wet state (21 June 14:00, clear sky after rain)

Left web (`capture-web-views.cjs`, `&wet=film,puddles`), right Unreal (`capture-streamed.ps1`, the shot's `wet`, Nanite kept).
Rows: dry (0, 0), soaked (film 1, puddles 1), drying (film 0.5, puddles 0.4).

- [Street at START](web-unreal-start.jpg): the asphalt darkens and the puddles reflect the sky; the brick facade
  darkens with run streaks in both. **The puddles cover less of the street in Unreal** than on the web (follow-up).
- [Car park](web-unreal-cars.jpg): darker asphalt and the sun's gloss in both; the puddles again smaller in Unreal;
  the parked cars' paint is not wet in Unreal (Interchange instances, follow-up like #2792).
- [Hus A from the patio](web-unreal-patio-lawn.jpg): Hus A's brick darkens and streaks in both; lawns and hedges stay dry.

The street asphalt uses the START night copies of `M_LundenTiled` made at zone import (`start_night.py`): the
`material-map.json` change re-imports the zones in the normal sync chain (done here for `l1007-entre` and `omgivning`).

Not ported (follow-up): rain rings and splashes (#2119), wet car paint, wood and metal, the backdrops, the 12-hour
spin-up from the weather history, and the real temperature into the sky's `Temperature` (BP_LundenRealWeather).
