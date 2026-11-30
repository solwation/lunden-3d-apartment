# Source floor and furniture AO in the Windows patio image

Offscreen Windows D3D12 SM6 images at original release source
`9be237228f1bef79ce4c199abeef73439fae9c5a`, Unreal 5.8.4. All rows use the same
locked daytime camera and browser reference. The 0.1-alpha captures use
the source glass, UE opaque depth and a temporary zero-dielectric-specular
override on the actual TV screen. In addition to the actual 514 lower wall
triangles, this pass includes the four 231×508 source floor/ceiling AO canvases
and the 21 source contact footprints in the ground-floor area under test.
The Windows textures were imported in memory for this proof. The shader uses
level-0 bilinear sampling and a 2 mm depth allowance. The upper wall triangles
are outside this particular shader experiment.

| Display composition | Patio door Y / S | Lower window Y / S | Upper window Y / S |
| --- | --- | --- | --- |
| Wall shadows after the blend, control | 1.09589 / 0.84904 | 0.98566 / 1.03949 | 1.04803 / 1.08178 |
| All included shadows on the glass term | 1.11674 / 0.85258 | 0.98902 / 1.03695 | 1.03645 / 1.09719 |
| All included shadows after the blend, the source ordering | 1.04258 / 0.85164 | 0.98566 / 1.03949 | 0.94166 / 1.08933 |
| Floor and contact/ceiling on glass, wall after the blend | 1.08755 / 0.85480 | 0.98566 / 1.03949 | 1.03645 / 1.09719 |

All three combinations with floor, ceiling and furniture terms meet both locked
numeric limits in all three crops. The coverage frame replaces pixels in the
diagnostic panes with the computed floor/ceiling and contact throughput. It is
a tracing aid. The captures use the fixed closed pose and daytime lighting
terms. The game still needs verified moving geometry, live lighting, foreground
occlusion and the furniture and wall-light regressions.

Generate the shader starting with the wall-after variant from
[the layer-order proof](../layer-orders/README.md). Run
`add-surface-ao-to-composition.py WALL_AFTER_HLSL ../layer-orders/web/surface-source.json`
and put its output in `glass-post.hlsl` by the capture entry point. The four
`web-glass-source-AO-*.png` inputs are in `../layer-orders/web`. The release
checkout also needs the exact source atlas from
[the light isolation](../../source-light-windows/README.md). The wrapper treats
DXC fallback warnings on the active neutral tonemapper as a failed run.
