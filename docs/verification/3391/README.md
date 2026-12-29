# iPhone shader preparation (#3391)

Chromium with SwiftShader, standalone iPhone user agent, touch and DPR 3. Compare the
warm-up from 1af94a092 with the new filter. Use the same positions and pixel ratios as the
two f34edf7 reports. The reports omit camera direction and the path taken. The test fixes
both directions and teleports between positions, so its geometry totals differ from the reports.

Start with `?cloud=&warm&quality=1&time=12&month=7&freeze&at=22.7,-8.4,90` at 852×334.
Wait for the loading cover to disappear and skip the name prompt. For the recovery run,
set `lunden.glReloadAt` in session storage to the current timestamp before loading. Start
touch play, resize to 852×393 and call `__app.player.spawn(5.1,-9.8,Math.PI)`. Sample after
seven animation frames at each stop. Count programs via Three's renderer info and distinct
non-null WebGL2 program handles passed to `useProgram` since navigation.

| View | Pixel ratio | Programs before → after | Bound before → after | Geometries | Textures |
| --- | ---: | ---: | ---: | ---: | ---: |
| Menu | 0.9375 | 346 → 135 | 110 → 110 | 317 → 317 | 74 → 74 |
| Recovery menu | 0.75 | 346 → 135 | 110 → 110 | 317 → 317 | 74 → 74 |
| Recovery courtyard | 0.75 | 346 → 145 | 126 → 126 | 445 → 444 | 95 → 94 |

Menu JPEGs matched byte for byte. Geometry and texture uploads remain demand-driven.
The small courtyard variation in a live scene does not establish a geometry saving.
The new path compiled ten more programs on entering the courtyard. The first-frame test
at the default start linked all 157 programs and compiled zero on each of five turns.

At 393×793 the portrait cover kept the 639×294 buffer and landscape camera. Returning to
852×334 updated the buffer to 639×250 and the camera aspect to 852/334. The separate
covered viewport test passed all 21 checks. The context-loss test used the real renderer
with a curtain texture probe. It verified the saved view, identical texture pixels after
one reload and a manual reload notice on the second loss inside the guard interval.

These checks cannot establish whether the device's GPU reset recurs. Check fresh device
reports after deployment.
