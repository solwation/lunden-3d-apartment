# Hus L portico door glass in the saved Windows map, with and without Nanite

The fixed camera from [#2431](../../2431/views.json) looks at the moving door pane on 16 November 2026 at 14:00 and 18:15, in clear weather. Web and Windows use the same vertical field of view of 72° at 1440 × 810. The original `door-glass` crop is 50 × 105 px at [691, 502]. The luminance figures use linear Rec.709 after decoding the capture's sRGB values.

Hiding only the moving pane gives Windows/web luminance ratios of 0.966 by day and 0.967 in the evening. Through the stock pane the ratios are 0.764 and 1.440. The adjacent fixed side pane and the stairwell behind the opening stay visible in this control.

The finite opacity probes used one real glTF instance. Effective opacity 0.20 approached the web by day (0.959) and 0.55 did so in the evening (0.944). Changing the lighting mode between the Interchange volume and Surface ForwardShading left the locked crop identical in both phases. Five emissive factors were sampled at effective opacity 0.65. The highest daytime sample still gave 0.551 of the web luminance. These measurements isolate the correction to the moving pane's transmission in these views. The general translucency-lighting study continues in [#2459](https://github.com/solwation/lunden-3d-apartment/issues/2459).

The generated master scales the imported opacity continuously with the current `MPC_LundenWeather.Daylight`. The source instance still reads 0.35 opacity, 0.30 metallic and 0.05 roughness. The effective limits are 0.175 in full daylight and 0.532 at night. At 15:51 the preview read Daylight 0.20368 and gave effective opacity about 0.459. This transition check uses the native camera.

## Saved Windows results

All values are ratios against the matching web frame and crop.

| Native rendering | 14:00 | 18:15 |
| --- | ---: | ---: |
| Conventional meshes, stock pane | 0.764 | 1.440 |
| Conventional meshes, opacity trial | 0.991 | 0.985 |
| Nanite active, stock pane | 1.041 | 2.061 |
| Nanite active, opacity trial | 1.334 | 1.438 |
| Nanite active, moving pane hidden on both sides | 1.265 | 1.346 |
| Same world with r.Nanite=0, moving pane hidden on both sides | 0.966 | 0.967 |

The Nanite capture shows coarse stair and façade triangles in the opening, including when the moving pane is hidden. Toggling `r.Nanite` in the same loaded world changes the luminance behind the pane. D3D12/SM6, the saved mesh packages and the virtual shadow map setup stayed constant. The same geometry issue affects the portico comparison that follows [#2547](https://github.com/solwation/lunden-3d-apartment/issues/2547). The opacity trial is retained as evidence. Calibrate the moving pane again once the Nanite draw is correct.

The fixed side pane's lower crop has the same RGB pixels before and during the trial. Its separate dark triangle in the conventional capture is tracked in [#2562](https://github.com/solwation/lunden-3d-apartment/issues/2562).

The full 14-zone sync exposed a duplicate Daylight read when regenerating START asphalt from the updated tiled master. The published START repair reuses the inherited read. Both asphalt copies passed the fresh import check. The largest measured 640 × 360 START change was 0.024 sRGB steps by day and 0.011 at night. All 5,552 saved input and export hashes matched before and after the Windows captures. The 259 authored package hashes and read-only flags passed.

The manual material test reported the same tap-splash false positive before and during the trial. The scoped instance override test and the canonical export, import and saved material checks passed. The manual test defect is tracked in [#2561](https://github.com/solwation/lunden-3d-apartment/issues/2561).
