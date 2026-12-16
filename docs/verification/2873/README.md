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
