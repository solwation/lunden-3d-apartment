# Holding the screwdriver outside (#3592)

The tool itself is a small single mesh. With an ordinary placeable item in hand,
each downward look can call `GroundPlacement.spot` from `updateFocus`. A changed
ray missed the positive placement cache. In the street, 15 bounding boxes admitted
surfaces accounting for 351,064 triangles, including the two disabled terrain
splits. The expensive calls were the terrain master (103,670 faces) and south
land (68,413). Snapping to the grid needs a second downward support check.

The fix keeps bounds for runs of 64 triangles in mesh space. A short ray tests
only overlapping runs, using a private draw range. The original model, order,
materials and renderer stay unchanged. The bounds are built on demand, so the
first lookup is still more expensive. A look indoors no longer builds the outdoor
picker. The debug triangle count includes custom no-op raycasts on the two
terrain splits, so it is an upper bound, not a count of triangle intersections.

## Method

Linux Chromium with SwiftShader, Three.js r170 and a 930 × 630 viewport.
Use a fresh profile per run and the same machine. Compare 6fd841d59 with the
fixed version. Serve locally and open
`/?shot&test=lazy&time=13&month=6&day=15&freeze&weather=clear&mp=0&quality=2`.
Skip the name dialog. In the test response only, append this to main.js so the
browser can time the actual function without waiting for the GPU.

```js
window.bench = { updateFocus, get picker() { return groundPlacement }, get focused() { return focused } };
```

1. On startup, use the hatch setup from tools/scooter2229browser.cjs with
   scooter index 0. Stand 1.15 m in front, set the camera 1.62 m above the
   player and aim at the hatch. In these runs the feet were at (20.413, −3, 70.556).
2. Time 12 synchronous calls to bench.updateFocus with performance.now.
   Advance yaw by 0.003 rad per call starting at the hatch yaw. For the pavement
   repeat starting at yaw + 1.5 with pitch −1.28. Update the camera world matrix
   before each call. Use empty hands first. Take the screwdriver, record one
   first call at the original aim separately and repeat both series.
3. For the control, temporarily have the picker return null from spot with the
   tool still held, and repeat the first series. Restore it. Use the arithmetic
   mean of the two middle observations for each median. These are focus times,
   not frame times or a benchmark of the user's GPU. Machine load varied.
4. For the images, enable full quality, advance eight 1/60 s steps and update
   world matrices so scene visibility and scooter targets match the new location.
   Check the place target and the hatch. Start the tuner, advance 0.1 s, release
   it, return to the pavement and put the screwdriver at the indicated spot.

## Results

| Focus work (milliseconds) | Before | After |
| --- | ---: | ---: |
| Empty hand toward scooter | 9.60 | 5.20 |
| Empty hand toward pavement | 4.20 | 2.75 |
| First look with tool, single call | 664.80 | 268.80 |
| Moving aim toward scooter with tool | 342.75 | 9.45 |
| Moving aim toward pavement with tool | 429.70 | 18.15 |
| Tool with support query bypassed, control only | 3.35 | 4.40 |

The picker built 3,871 batch boxes for this view. The unchanged scene,
independent comparison against native Three.js on indexed and non-indexed
geometry, and the control with the tool still held help isolate the cause.
The scene used the real player and scooter. No multiplayer or native Windows
runtime was exercised. Windows already uses collision traces. The new
browser batch size is not part of the exported placement settings. The public
project does not have the handheld tool system.

```sh
node --test tools/groundplacementtest.mjs tools/scooter2229test.mjs
node --test tools/mainfixturebindingstest.cjs cloudflare/deploypaths.test.mjs
node tools/changelogtest.cjs
```

![Screwdriver and tuning hatch](hatch.jpg)
![Placement preview on the pavement](ground.jpg)
