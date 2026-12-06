# #2799 — Unreal: rain rings in the puddles and splashes on the ground

Design and limits: [Unreal docs, Weather / rain rings and splashes (#2799)](../../development/unreal.md#lighting-sky-and-weather-2283).
Delivered in `2025e26a` (code, rebuilt lighting assets and ground masters on top of `a1526914`).

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/wet-ground-fixture.mjs` (the web's `wetStep` steps and, new, 190 `rippleStep` steps: a shower eases in and out to exactly 0, hail and snow ring nothing, dry ground stops it at once, no time no change, 60 seeded random steps) | `WET_GROUND_FIXTURE_OK steps=224 pooled=178 damp=148 sun=2.61h night=5.4h ripple=190` |
| `run-python.ps1 tools/unreal-engine/tests/wet_ground_check.py` (UE 5.8.4, headless) | `LUNDEN_WET_GROUND_TEST steps=224 … ripple=190 rippleWorst=4.87e-07 failures=0`: `StepRipple` = the web's `rippleStep` at every step; `UpdateSky` publishes `Ripple`; both ground masters' normal is the current `LundenWetRipple` (Ripple from the weather collection, the clock wrapping at 600 s, the camera position) and `LundenWetSky` reflects the sky in it. [Result](unreal-wet-ground-result.json) |
| `sync-import.ps1` (full, export of `ec9f78b5`) twice | `LUNDEN_SYNC_IMPORT_OK`; the first run re-imported `l1007-entre` and `omgivning` (`changed: startNight`, the START asphalt copies follow their master), the second imported nothing |
| `python3 tools/unreal-engine/check-lighting.py` | `BP_LundenSky Lunden.SpecHash matches current lighting inputs` |
| Dry and after-rain pictures before/after the lit-normal change (pixel diff, every third pixel) | mean 0.000 (dry and after rain on the first base); the rings change nothing without rain |

## Web and Unreal in the same view

Street at START looking down at the asphalt and the puddles (`street-puddles`: x 2.875, z −12, yaw 180°, pitch −30°),
21 June 14:00, film and puddles 1. Web: `capture-web-views.cjs` with `&weather=rain&wet=1,1,1`, `&weather=clear&wet=1,1,0`
and `&weather=clear&wet=0,0`. Unreal: `capture-streamed.ps1` with [shots-2799.json](shots-2799.json) (the final
`capture_lighting.py` pictures, Nanite kept).

- [Rain, after the rain and dry](web-unreal-street.jpg) (web left, Unreal right): in rain both show splashes as small
  dark dots round the sun's highlight and rings in the puddles; after the rain and dry neither shows any.
- [Rings, zoomed](web-unreal-rings-zoom.jpg): the web's puddle covers the crop; in Unreal the puddle sits at the right edge
  and carries the same expanding rings.
- [Splashes, zoomed](web-unreal-splash-zoom.jpg): the same dark splash dots in and around the sun's highlight.
- [Unreal, rain and after the rain, zoomed](unreal-rain-vs-after-zoom.jpg): rings only while it rains.

## Visible differences and their issues

- The puddles cover less of the street in Unreal and reflect less of the sky after the rain: #2797.
- The road crack (street wear) on the web is missing in Unreal: #2571.
- Unreal draws more, longer and brighter rain streaks: #2842.
- The asphalt grain is blocky in Unreal: #2843.

Not carried: the splashes' lower roughness (the web lowers it under a splash; the dots already match). Not measured on
the Surface Pro; the cost is ALU in the two ground masters only while it rains and within 22 m (rings) / 9 m (splashes).
