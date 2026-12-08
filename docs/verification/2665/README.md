# #2665 verification: flora, mussels and drift in Höje å in Unreal

Export from `fe8fe596` (`node tools/unreal-engine/export-world.mjs`, `check-export.mjs` current), imported into the Windows
checkout with `sync-import.ps1` (zone `river-habitat`, `build_site.py`: `LUNDEN_RIVER_HABITAT_OK {"flower": 28, "lily": 92,
"mussel": 343, "stone": 475, "weed": 432}, tones {"river-habitat-stone": 475, "river-habitat-weed": 432}, drift ribbon 898
stations over 817 m`). UE 5.8.4, 2026-12-08, sky fixed to 15 July 2026 13:00, clear, world time frozen for the pictures.

## Checks

- `tests/test_river_habitat.py` (PIE in L_Lunden, `unreal-result.json`), green: every one of the export's 1,370 instances
  (475 stones, 432 weed clumps, 92 lily pads, 28 flowers, 343 mussels) at its place, with the web's turn (< 0.5°) and scale
  (< 0.001) and its material; the drift clock reads the sky hour × 3600; from a park path, the bank top and the GC bridge
  the picture changes with the habitat shown (1,348 / 10,380 / 4,159 pixels); the lily pads and flowers alone change 5,406
  pixels in July and none in January; the flecks move with the shared clock (23,000 pixels three clock seconds later) and
  are the same at the same hour (66 pixels).
- `tests/test_river_fish.py` and `tests/test_river_ducks.py` after the shared `build_site.py` / `import_world.py` changes:
  see the issue comment.
- The web halves come from `tests/river-habitat-web.cjs`: the real app in July (and January) at 13:00, its RiverFlora
  filled round Unreal's eye and photographed from it (`web-pairs.json`: 14 pads and 6 flowers drawn at the bank).

## Pictures

| Unreal | Web |
| --- | --- |
| ![Unreal: lily patch from the bank top](unreal-bank.png) | ![Web: lily patch from the bank top](web-bank.png) |
| ![Unreal: lily patch from the park path](unreal-footpath.png) | ![Web: lily patch from the park path](web-footpath.png) |
| ![Unreal: drift from the GC bridge](unreal-bridge.png) | ![Web: drift from the GC bridge](web-bridge.png) |
| ![Unreal: the bank in January](unreal-bank-january.png) | ![Web: the bank in January](web-bank-january.png) |

The lily pads and flowers lie at the web's places with the web's shapes. The drift has the web's density per metre of
river (3.1), sizes, colours and the odd leaf; its flecks are at other places than the web's (the web's depend on the time
since the page loaded, Unreal's on the shared room clock).

## Differences

- Intended (#2952): the flecks drift along the whole river, not only in a window round the eye, and take the bridges'
  and trees' shadows (lifted by a sky fill so they stay paler than the water).
- Test setup: the Unreal January picture switches only the plants' calendar (`MPC_LundenVegetation.Month`), not the sky
  date, so it has no snow and keeps the July sun; the web's has both. It shows that the pads and flowers are gone.
- The water's glints and ripples: #2942. The paddock's fence above the far bank in the park-path view: #2970.
- Under the water (no diving in Unreal yet, #2706): the stones, weed and mussels are placed but only a camera under the
  surface sees them, as on the web; the specks under the surface and picking mussels: #2969.
