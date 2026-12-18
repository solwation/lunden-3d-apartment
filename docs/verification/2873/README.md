# #2873 kettle grills in Unreal: first slice (lighting and putting out)

Source: the export of `facdc405` (`/mnt/c/LundenBuilds/opus55-2873-export`, `check-export.mjs`: current, 74 files;
every zone but the new `gard-grill` byte-identical to the previous import). Builders on Windows
(`C:\LundenBuilds\opus-20261206-2648`): `import_world.py --zones gard-grill` (through `sync-import.ps1 -Zones`),
`build_grill.py` and `build_grill.py --check`, `build_hand.py` and `build_hand.py --check`, `compose_world.py`, all exit 0.

PIE test `test_grill.py` (offscreen D3D12, 1280 x 720, an autumn evening at 20:00): `Result={Success}`,
`LUNDEN_GRILL_PIE_OK`, 18 checks ([result.json](result.json)), with ordinary E presses:

- both grills found their kettle (the courtyard's own zone, the patio's furniture piece) and start out and dark; the E box
  and the lid's hinge sit where the export says, relative to the kettle's root;
- E lights the courtyard grill: after 2 s k = 1, 16 flames, the coals glow, the light burns (about 7.4 cd with its
  flicker) and the lid has swung 108.9° (1.9 rad); E puts it out and it fades at dt * 0.5, then the lid is shut;
- E lights the patio kettle for 300 s (GRILL.burnSeconds); with its burn time spent it goes out by itself;
- the courtyard grill lit again: its burn time (299 s) is written to the save, and after a restart it burns on with
  what was left; the patio kettle is not saved (as `src/keep.js` `grill`).

| Image | What it shows |
|---|---|
| [courtyard-grill-lit.png](courtyard-grill-lit.png) | The courtyard grill lit: flames, glowing coals, the lid open at the back, its warm light on the paving and the side table. |
| [patio-kettle-lit.png](patio-kettle-lit.png) | L1007's patio kettle lit, its lid open, the fire's light on the patio tiles and the fence. |

Not tested here: the fire's sounds and smoke/sparks (not ported), food on the grate (not ported).

## Smoke, sparks, sounds and the caught fish (worker C, 2026-12-18)

Full `sync-import.ps1` on the CI export `unreal-export-df1befeeb771868e` (2d088476), then `build_river_fishing.py`;
`--check` OK for river_fishing, grill, oven, sausages and hand. `test_grill.py` with `-WithRhi -WithSound`:
`Result={Success}`, `LUNDEN_GRILL_PIE_OK`, 58 checks ([result-smoke-fish.json](result-smoke-fish.json)): smoke and sparks
show while lit and go with the fire; ignite, roar (attached, faded) and crackles play, the lid clacks when put out; a caught
fish goes on the cold grate ("Tänd grillen så grillas fisken"), does not cook until lit, then cooks at the grill rate
(1.0/s); it blocks the chicken ("Ta av fisken först – …"), is taken off with E, is refused under the chicken ("Kycklingen
tar hela grillen") and stays on the patio kettle across a restart. Not run: `test_oven`, `test_river_catch`.

| Image | What it shows |
|---|---|
| [courtyard-grill-lit.png](courtyard-grill-lit.png) | The lit courtyard grill at night: flames and sparks rising. |
| [courtyard-grill-smoke-day.png](courtyard-grill-smoke-day.png) | The same in daylight, the smoke drifting up. |
| [fish-raw-on-courtyard-grate.png](fish-raw-on-courtyard-grate.png) | A caught fish raw on the cold grate. |
| [fish-grilled-on-courtyard-grate.png](fish-grilled-on-courtyard-grate.png) | The same fish grilled. |

## Food smoke and sizzle, regression of the fish slice (worker D, 2026-12-18)

Full `sync-import.ps1` on the CI export `unreal-export-acf63a3ef8ad8d45` (132c0a36) at main 23daf2671: it ran through
(`LUNDEN_SYNC_IMPORT_OK`, no stop at the interaction listener, #3185). Regression of bdff1d5a3 before this change:
`test_oven` and `test_river_catch` Success. Then `grill_food_effects.py` with `build_river_fishing.py`, `build_oven.py` and
`build_sausages.py`; `--check` OK for river_fishing, oven, sausages, grill and hand. PIE with `-WithRhi -WithSound`:

- `test_grill` Success, 64 checks ([result-food-smoke-sizzle.json](result-food-smoke-sizzle.json)). The caught fish sizzles
  once it has cooked a second, and the sizzle stops with the fire. The raw chicken neither smokes nor sizzles. Golden on
  the burning grate it smokes: the clock is at `CHICKEN.smokeSeconds` (60) and the smoke sits 12 cm over the bird. It
  sizzles 2 times in 1.6 s. With the kettle out the sizzle stops and the smoke lingers, its clock running down.
- `test_sausages` Success, 30 checks ([result-sausages-sizzle.json](result-sausages-sizzle.json)): a sausage on the
  burning grate sizzles 3 times in 2 s (every 0.9 s), and the sizzle stops when the kettle goes out.
- `test_oven` Success (first run failed at "a fish finger is taken from the freezer" with no refusal: a lost E press; the
  rerun passed, and it passed before the change) and `test_river_catch` Success (the fish in the pan, now also sizzling).

| Image | What it shows |
|---|---|
| [chicken-smoke-on-patio-kettle-day.png](chicken-smoke-on-patio-kettle-day.png) | The golden chicken on the burning patio kettle in daylight, its own smoke rising from the bird against the lid. |
