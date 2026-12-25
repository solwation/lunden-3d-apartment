# #3320: desktop frees geometry copies after upload

Headless Chromium/SwiftShader, desktop profile 1280×800, full `tools/phonememtest.cjs --profile desktop` route.

| | before (`d26ac7be1`+#3314) | after |
|---|---|---|
| CPU geometry copies (garage, end of route) | 261 MB | 155 MB |
| normal / color / uv | 72.5 / 42.0 / 30.7 MB | 21.0 / 18.8 / 6.1 MB |
| JS heap, idle 8 s at the end | 582 MB | 452 MB |
| draw calls / triangles at the garage | 193 / 693 897 | 193 / 693 897 |

What remains of normal/colour/uv belongs to geometry not yet drawn (it frees on its first upload), skinned figures and
`keepCpu`/dynamic makers.

`desktop-freed.png` (default) and `desktop-keepgeo.png` (`&keepgeo`): the same `?shot` view (960×600, noon, July). The
only differing pixels are the moving rain streaks (2 015 of 576 000 pixels differ by more than 8/255). 504 geometries had
their normals freed.

Checks: `node --test` of `tools/desktopgeofree.test.mjs` (new; fails on the old code), `lowmemcanarytest`,
`normalpackingtest`, `riggedcatmigration`; a desktop stress run (5 spots × all 4 quality levels, avatar editor): no canary
report, no page error.
