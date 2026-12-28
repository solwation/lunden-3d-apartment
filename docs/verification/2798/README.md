# #2798 — Unreal: cars, wood, metal and the backdrops' roads get wet in the rain

Design and limits: [Unreal docs, Weather / wet imported surfaces (#2798)](../../development/unreal.md#lighting-sky-and-weather-2283).

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/wet-ground-fixture.mjs` (now also writes `wet-surface-params.json`; `wet-params.json` unchanged) | `WET_GROUND_FIXTURE_OK steps=224 pooled=178 damp=148 sun=2.61h night=5.4h ripple=190 jump=103 spun=9` |
| `python3 tools/unreal-engine/tests/test_materials.py unreal/Lunden/Import` (export `563d02b1f1de0d9e`) | `wet kinds (#2798): 41 zone/key/mesh slot(s), each on a copy with the wet step`, `MATERIAL_COVERAGE_OK` |
| `sync-import.ps1 -Zones omgivning,gard,hus-l,kvarteret,fond` and `import_world.py --check` on the same zones (UE 5.8.4) | `LUNDEN_IMPORT_WET_KINDS` omgivning 5, gard 4, hus-l 5 (with the START plaster copy), kvarteret 4, fond 1 instances, each with its wet kind; every `instanceOverrides` entry as listed; `LUNDEN_MATERIALS_CHECK_OK` |
| `run-python.ps1 tools/unreal-engine/tests/wet_ground_check.py` | `LUNDEN_WET_GROUND_TEST … worst=4.99e-07 … jumpWorst=4.73e-07 failures=0`, `LUNDEN_WET_GROUND_TEST_OK`; the seven glTF copies with the rain carry the current step and kind. (The run's exit code was 1 from the deferred Blueprint compile of `BPC_LundenSharedThings` against a stale `BP_LundenFruit` in this import-only checkout, unrelated.) |

## Web and Unreal, dry and wet (21 June 14:00, clear sky after rain: film 1, puddles 0.5)

Left web (`capture-web-views.cjs`, `&weather=clear&snow=0&frost=0&wet=0,0` / `wet=1,0.5`), right Unreal
(`capture-streamed.ps1` with [shots-2798.json](shots-2798.json), the ticked pictures).

- [Car park](web-unreal-cars.jpg): the paint darkens and takes the sky's sheen in both (the red door sRGB 133,37,46 →
  118,50,66 in Unreal, web 129,44,54 → 115,54,70; the black car's rear 30,32,37 → 40,45,51, web 23,31,35 → 36,46,52).
- [Courtyard benches](web-unreal-bench.jpg): the slats darken (Unreal 113,90,63 → 97,80,61, web 100,81,62 → 84,68,52)
  and so do the courtyard box's rails (top bar 162,170,168 → 146,155,153, web 140,147,145 → 122,130,128).
- [Courtyard and the Å-husen's loggias](web-unreal-courtyard.jpg): the loggia rails and the white render in the rain.

The first Unreal capture showed rails getting lighter when wet: the back of a two-sided rail slat mirrored the sky at full
Fresnel. `LundenWetSky` now turns the normal towards the eye, as the web's `faceDirection` does.

Differences that are not the rain (the same in the dry pictures): the broad shadow over the path left of the benches and
across the courtyard path in Unreal (polish line in #3095).
