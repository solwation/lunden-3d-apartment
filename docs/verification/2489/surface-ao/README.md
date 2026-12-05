# #2489 surface AO: export contract, post-process port and the earlier trial (2026-12-05)

## Step 2: after-tonemap post-process (shipped in sync-import)

`build_surface_ao.py` packs the 1,494 wall quads, a 0.5 m xz grid (at most 32 quads per cell) and the 12
floor/ceiling canvases into `T_SurfaceAOData` (256 × 1,322 RGBA32F) and binds `M_SurfaceAO` after tone mapping at
priority 11, after #2372's LivingWallAO (10) and before ShadePools (20) — where the web's DstColor overlays multiply
the displayed frame. Floors/ceilings use the web's own depth test (the camera ray crosses the front of the overlay
plane inside its rectangles before the visible surface); walls use the overlay plane −8…+4 mm and a facing GBuffer
normal; cloth nearer in CustomDepth is skipped. Same captures as below, now toggling both this volume and
LivingWallAO (so both sides show the whole source AO), 2 editors max, from `33883427` + this change.
PCD3D_SM6 compile failures in the capture log: 0. `build_surface_ao.py --check` green.

| View | web AO | Unreal AO | Δ | Unreal ÷ web (after) |
|---|---|---|---|---|
| living room 14:00 | 0.802 | 0.809 | +0.007 | 0.964 |
| living room 22:00 | 0.823 | 0.824 | +0.001 | 0.955 |
| ceiling 14:00 | 0.803 | 0.807 | +0.004 | 0.964 |
| ceiling 22:00 | 0.822 | 0.820 | −0.001 | 0.916 |
| upper floor 22:00 | 0.837 | 0.827 | −0.010 | 0.747 |
| patio 14:00 (exterior) | 0.825 | 0.849 | +0.024 | 0.843 |
| L1004 living room 22:00 | 0.800 | 0.798 | −0.003 | 1.107 |
| L1201 living room 14:00 | 0.792 | 0.786 | −0.006 | 0.950 |

All within ±0.05 of the web. Outside the web's AO the image is unchanged (0.997–1.000; no pixel brighter by > 2 %,
no new near-black pixel); the patio façade and the window fascia show no bright edge. The remaining whole-image
level differences (last column, e.g. the darker upper floor) are the room brightness tracked in #2731, not AO.
`metrics-post-process.json`.

![Ceiling 14:00](post-ceiling-14.jpg)
![Ceiling 22:00](post-ceiling-22.jpg)
![Living room 22:00](post-living-22.jpg)
![Upper floor 22:00](post-upper-22.jpg)
![Patio 14:00](post-patio-14.jpg)
![L1004 22:00](post-l1004-22.jpg)
![L1201 14:00](post-l1201-14.jpg)

Two DXC pitfalls cost a round each: `int a=int(x), b=int(y);` and `p.x--43.0` (a negative literal after `-`) both
fail as "expected ')'", and the editor's own recompile reports no error — only the SM6 game/capture compile does,
falling back to the default material (a grid-textured image). The test guards both.

## Step 1 (superseded): export contract and Modulate-translucency trial

Orchestra `lunden-olw-b-w11-opus-5.5-20261205`, Windows Unreal 5.8.4 D3D12/SM6 editor captures
(`tests/capture_lighting.py`, game exposure, 640×360, 21 June, clear, all lamps) from `eac201fc` plus this change,
web captures with SwiftShader Chromium at the same poses (`?shot&quality=4`). Step 1 did **not** reach parity; step 2 above replaced it.

## What is delivered

- `site.surfaceAO` (`tools/unreal-engine/export-surface-ao.js`, schema in `shared/schema/measurements.schema.json`):
  every built `wall-ao` mesh and `buildAO` floor/ceiling canvas of L1007, L1004 and L1201. Counts match the
  2026-11-29 inventory: L1007 508 + 582 wall triangles (514 − 6 owned by #2372/#2484), L1004 514 + 560, L1201
  378 + 446, 4 planes per flat (2 + 8 + 8 + 2 triangles, the stair opening cut out). 0.60 MB of measurements.
  `check-export.mjs --dir <export>` green (24 files, 10 053 nodes, 381 sources).
- `tests/test_surface_ao.py <measurements.json>`: contract, the shader's reconstruction of all four source
  distances at every exported vertex (max multiplier error < 1e-4), and the Neutral display-factor inversion.
- The trial builder (since replaced by the post-process of step 2).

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

Reproduce (step 2): export with `export-world.mjs`, sync (or run `build_surface_ao.py` after the interaction
levels), capture with `tests/capture_lighting.py` while toggling the volume tagged `lunden:surface-ao` and the
`lunden:living-wall-ceiling-ao` actor's PostProcessComponent per shot; compare against web captures of the same
pose with and without every `wall-ao` / `buildAO` overlay hidden (mask: web ÷ no-AO < 0.95).
