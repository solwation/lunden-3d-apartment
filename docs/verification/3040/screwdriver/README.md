# #3040 screwdriver: taken from the hall's EL/C cabinet, tuning with it, and " · N trimmade" in Unreal

Unreal 5.8.4, `-WithRhi`, fixed 20 fps game time, 14:00 in June. A full export (`export-world.mjs`, with
`furn_screwdriver_l1007` from `export-scooters.js` `exportScrewdriver`) was imported with `sync-import.ps1` (47 of 47
checks passed), then `build_stats.py` and `build_hand.py` rebuilt `BPC_LundenStats` and `BPC_LundenHand` (with the new
`T_Inventory_1fa9b` icon). The pictures are the editor viewport with its HUD (`shot showui`), cropped; the tuning and
the statistics are taken on the test deck of `test_scooter_motion.py` high over the map (hence the grey decks and the
editor's directional-light note).

## Pictures

| Picture | What it shows |
|---|---|
| `unreal-screwdriver-taken.jpg` | In the hall after E opened the EL/C cabinet and E took the screwdriver from the fuse box: the yellow and black screwdriver in the hand, the 🪛 icon in the first inventory place, the flashlight still on the fuse box. |
| `unreal-scooter-tune-prompt.jpg` | The same screwdriver at the scooter's hatch with E held: the web's prompt at 30 %. |
| `unreal-statistik-elsparkcykel.jpg` | The statistics menu after the run: "Elsparkcykel 0.1 km · 3 hopp · högsta 450 cm · max 41 km/h · 1 trimmade". |

## Checks

- `test_scooter_motion` (PIE, [result.json](result.json)) passed (LUNDEN_SCOOTER_MOTION_PIE_OK, 16 of 16 statistics
  checks). Before the tuning the rider stood in front of the cabinet: the first E opened it (`tune.opening`), the
  hand's trace hit the screwdriver's grab box at its home (27, 90, 176.8 cm), and E took it into the hand as carry
  item 14 with the icon `T_Inventory_1fa9b` (`tune.taken`). Back on the deck the tuning ran with it as before: 2.95 s
  and 30 % after 3 s held, a pause when looking away, the end on letting go, tuned at 10 s with `scooterTunes` 1, the
  blocked line, and a tuned ride at 1 114 cm/s after 2 s (web 1 142). The restarted profile's statistics row ended
  with " · 1 trimmade".
- The first run stopped at "E must open the hall's electrical cabinet" (the one E press was lost); the test now
  presses up to three times, as `test_flashlight.py`, and records what the hand saw.
- `node tools/unreal-engine/check-export.mjs`: the export is current. `stats-contract.mjs --check`,
  `scooter-contract.mjs --check` and `hand-contract.mjs --check` passed; `node --test tests/graph-literals.test.mjs` 2/2.

## Not covered

- Other players see the screwdriver as a box: `held_kinds.py` has no screwdriver rule (the web's category is `tool`);
  adding it makes `BPC_LundenNetwork` stale, so it is left for a network rebuild.
- The test leaves the screwdriver's ToolTag unset to mount the tuned scooter instead of stowing the screwdriver.
