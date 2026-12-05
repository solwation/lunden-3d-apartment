# #2489 surface AO: export contract and native trial (2026-12-05)

Orchestra `lunden-olw-b-w11-opus-5.5-20261205`, Windows Unreal 5.8.4 D3D12/SM6 editor captures
(`tests/capture_lighting.py`, game exposure, 640×360, 21 June, clear, all lamps) from `eac201fc` plus this change,
web captures with SwiftShader Chromium at the same poses (`?shot&quality=4`). Issue
[#2489](https://github.com/solwation/lunden-3d-apartment/issues/2489) stays open: **parity was not reached.**

## What is delivered

- `site.surfaceAO` (`tools/unreal-engine/export-surface-ao.js`, schema in `shared/schema/measurements.schema.json`):
  every built `wall-ao` mesh and `buildAO` floor/ceiling canvas of L1007, L1004 and L1201. Counts match the
  2026-11-29 inventory: L1007 508 + 582 wall triangles (514 − 6 owned by #2372/#2484), L1004 514 + 560, L1201
  378 + 446, 4 planes per flat (2 + 8 + 8 + 2 triangles, the stair opening cut out). 0.60 MB of measurements.
  `check-export.mjs --dir <export>` green (24 files, 10 053 nodes, 381 sources).
- `tests/test_surface_ao.py <measurements.json>`: contract, the shader's reconstruction of all four source
  distances at every exported vertex (max multiplier error < 1e-4), and the Neutral display-factor inversion.
- `python/build_surface_ao.py` (diagnostic, not in `sync-import.ps1`) + `python/surface_ao.py`.

## Native trial

Each storey's wall overlay and each plane became one mesh (18 actors) in `Level_l1007_interaction` /
`Level_hus-l_interaction`; a line-trace probe confirmed the real ceiling at 299.8 cm and the overlay at 299.3 cm,
floors 0.2 / 0.7 cm. Metric: pixels the web AO darkens by more than 5 % (web ÷ web-without-AO < 0.95) form the mask;
values are mean linear-Y ratios over that mask (`metrics-*.json`).

| View | web AO | Unreal AO, Before DOF | Unreal after ÷ web | Unreal AO, After Motion Blur |
|---|---|---|---|---|
| living 14:00 | 0.802 | 0.996 | 1.125 | 0.364 |
| living 22:00 | 0.823 | 0.976 | 1.073 | 0.331 |
| ceiling 14:00 | 0.803 | 0.989 | 1.158 | 0.212 |
| ceiling 22:00 | 0.822 | 0.961 | 1.053 | 0.165 |
| upper floor 22:00 | 0.837 | 0.946 | 0.853 | – |
| patio 14:00 (exterior) | 0.825 | 0.995 | 0.970 | – |

Outside the mask the Before-DOF variant left the image unchanged (mean ratio 0.9995–1.0000); the exterior patio
view has no bright edge (19 pixels brighter by > 0.02 linear Y, the same scattered temporal noise as indoors).
A first variant multiplying by `sRGB⁻¹(v)` alone gave 0.994 / 0.955 / 0.985 / 0.932 in the first four rows.

![Ceiling 22:00](ceiling-22.jpg)
![Ceiling 22:00 AO factor](ceiling-22-factor.png)
![Living room 22:00](living-22.jpg)
![Ceiling 14:00](ceiling-14.jpg)

## Diagnosis

- Forcing the plane texture to black (MID) still left the night ceiling at 0.46–0.61 of stock: about half of
  the displayed interior light is composited **after** the Before-DOF translucency pass, by the Before-DOF
  window-light post-process (`build_window_light.py`, priority −10) and the after-tonemap ShadePools (20) and
  indoor halos (30). In the web the AO overlay (renderOrder 1) multiplies the frame before the pools (2) and halos (3),
  but the web's window light is real lighting already in the frame. Hence the very weak Before-DOF bands.
- Moving the same material to the After-Motion-Blur pass made the multiply reach that light, but whole floors and
  ceilings went near black (also where the canvas is 255): the material's SceneColor/EyeAdaptation inputs, or
  Modulate composition, are not valid in that pass. Not pursued further in this bounded attempt.

## Next concrete step

Apply the source factor in the same post-process stage as #2372's `LivingWallAO` (after tonemapping, priority 10,
display-space multiply, before ShadePools), not as translucency: e.g. draw the overlays into CustomDepth/Stencil
(depth-only, not in the main pass) so the post-process knows which pixels are AO surfaces at the right depth, and
evaluate the factor there from world position — the floor/ceiling distances from height + storey, the corners and
the plane canvases from a float data texture, as `T_PatioAOData` already does for the patio. The exported contract
above carries everything that needs.

Reproduce: `export-world.mjs` (this change), copy `site.surfaceAO` into the Windows `Import/measurements.json`,
run `build_surface_ao.py`, capture with the shot list's `tweak.ao` hiding/showing the `lunden:surface-ao` actors,
then `build_surface_ao.py --retire` (done here; the Windows clone holds no surface-AO actors afterwards).
