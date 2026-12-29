# #3404: less vertex data on phones

Windows Chrome 1:1 on Intel UHD (D3D11), iPhone profile (852×393, `&lowmem&warm`), base `c2d0faf`-line `main` against the packed build.

- `views-before-after.jpg`: kitchen, living room, street, yard, 20 June 12:00; left before, right after. In the street row the
  game had lowered its resolution in the right-hand run.
- `street-before-after.jpg`: the street again with a locked resolution; upper before, lower after. 1 % of the pixels differ, all
  single pixels at leaf edges.

| Buffers, MB | before | after |
|---|---:|---:|
| start in the kitchen | 75.9 | 67.3 |
| after the walk (both floors, street, yard, garage) | 130.7 | 113.9 |

Same 1,834 geometries and 235 textures in both. The furniture button: four presses upload 2.4 MB in all.
