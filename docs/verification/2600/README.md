# #2600: the light line along the lift car's floor in Hus A, B and C

`web-before-after.jpg`: the web (headless Chromium), standing in each car at the back wall and looking at the floor and the
door. Columns: the three lifts of `world.core.parts` (Hus A, B, C); top row before (`origin/main` at 52f14784), bottom row
after. Before, all three show a light line along both long sides of the floor; after, none.

Cause: A, B and C build their car towards −z (`dz: -1`), so `D = z1 − z0` in `src/core.js` Lift was negative and the
floor, ceiling and side walls became inside-out boxes 10 cm too long. Hus L (`dz: 1`) was not affected.
Unreal receives the geometry through the export; its import was not rerun here (the editor did not start, see #2624).
