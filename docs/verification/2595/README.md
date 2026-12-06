# The book on the tray table in Unreal (#2595)

Cause: `main.js` builds the book (`src/book.js`, #140) next to the world, so the Unreal export never had it, as the TV
remote before #2429. The export now builds the same `Book` at its home pose: node `furn_book_l0_x157_z817`
(`src/config.js#BOOK`, web 1.57, 0.483, 8.17, turned 28°) with pages, boards, cover texture and spine as parts. Only
`l1007.glb` and `measurements.json` change; the other 22 GLBs keep their bytes (the book has its own seeded random).

Source: UE 5.8.4, Windows, D3D12/SM6, real PIE at 1440 × 810 after a full `sync-import.ps1` (LUNDEN_SYNC_IMPORT_OK).
Web: `tools/unreal-engine/capture-web-views.cjs`, the same cameras, clear weather, 21 June. Cameras as #2460's
floor-lamp view (Unreal 240, 940, 162 cm, yaw −156.16°, pitch −9.2°; web `at=2.40,9.40,66.16,-9.2,0`) plus a close
view of the tray table (Unreal 215, 880, 162 cm, yaw −132.6°, pitch −50°; web `at=2.15,8.80,42.6,-50,0`).

- `before/`: #2460's pair (revision `5e525513`): the table is empty in Unreal, day and evening.
- `unreal-*`, `web-*`: after. The PIE probe found the book actor at Unreal 157, 817, 48.3 cm, the web's spot.

Checks: `check-export.mjs` current (24 files, 10 058 nodes, 382 sources); `sync-import.ps1` complete with
`import_world.py --check`; real PIE capture.
`test_furnishing` point 6 finds `furn_book_l0_x157_z817` with its cloth key `std_2f4f6b_r70_m0`; the test as a whole
fails on 24 wood canvas meshes (secretary, coffee table, Tilly's desk) that #2595 does not touch: #2768.

Remaining differences seen in these pairs (not this issue's scope):
- The cover is darker in Unreal: mean linear RGB of the blue cover pixels, Unreal ÷ web, 0.29 / 0.41 / 0.49 (both views),
  while the tray table top next to it is 0.95 / 0.96 / 0.94. The ratios fit Unreal ≈ web^1.35 on the textured
  material, which would also explain #2746's uncalibrated textures (lighter colours lose less). Followed in #2746.
- The cover lettering is softer, and the whole Unreal frame is softer than #2460's (Laplacian variance 109 against
  394 then, web 593).
- The round living-room mirror shows no room reflection in Unreal.
- The tray table casts no floor shadow in the Unreal close view at 14:00; the web shows one.
