# #2891 Laundry cycle in Unreal

PIE `test_laundry` (`run-tests.ps1 -WithRhi`, off screen) on `C:\LundenBuilds\opus-20261206-2635` after a full
`sync-import.ps1` (`LUNDEN_SYNC_IMPORT_OK`), `build_laundry.py` + `--check` (`LUNDEN_LAUNDRY_CHECK_OK`),
`build_hand.py --check` and `compose_world.py --check` (exit 0): `LUNDEN_LAUNDRY_PIE_OK`, Result={Success}, 2026-12-16.

- `laundry-basket.png`: three dirty garments in the basket at the start.
- `laundry-washing.png`: the garment in the shut washer, the panel counting down ("Tvätt 34 s").
- `laundry-washed.png`: the washer done ("Klart · vått").
- `laundry-shelf.png`: the folded garment on the upstairs wardrobe shelf (the lilac stack).
- `result.json`: every checked step (refusals with an open door, in a power cut and into a running machine; the
  pause with an open door; the clock stopping in a power cut; only the garment inside from the start washed; the
  dryer running on after a restart; the fold at the shelf; the dirty garment refused at the shelf; Återställ hemmet).

Test notes: the garments lie stacked, so E takes the top one (the test follows whichever it got); a released garment
rests 3.5–4.1 cm above its slot point on the drum floor or the shelf (`REST_CM`); the take back at the basket after the
upstairs shelf is recorded, not required (#3141).
- Web half (`tools/unreal-engine/tests/laundry-web.cjs`, headless Chromium, main 488f6a4b6): `web-laundry-basket.png`,
  `web-laundry-running.png`, `web-laundry-washed.png`, `web-laundry-shelf.png`, `web-summary.json`.
