# START loft gallery railing in Windows

The strong diagonal pattern in the old 640×360 CPU/SM5 images does not reproduce in the current 1440×810 Windows game at the Hög preset. Both current weather samples show continuous, individually legible balusters. The source railing geometry and product packages stayed untouched.

## Locked clear and rain game views

| Weather | Web at 1440×810 | Windows at 1440×810 |
| --- | --- | --- |
| Clear | ![Clear START in web](web-start-day.jpg) | ![Clear START in Windows](unreal-start-day.png) |
| Rain | ![Rainy START in web](web-start-overcast.jpg) | ![Rainy START in Windows](unreal-start-overcast.png) |

These are unmodified frames rendered from the stock START pose at 14:00 on June 21, 2026. Web eye is `(2.875, 1.62, -12)` m, yaw 180°, pitch 8°, vertical FOV 72°. Windows eye is `(287.5, -1200, 162)` cm, yaw 90°, pitch 8°, horizontal FOV 104.504864°. Chromium ran the production app in desktop Ultra. The camera, frozen date, weather and all original file hashes are recorded in [web capture](web-capture.json), [native capture](native-capture.json) and [checksums](SHA256SUMS).

The Windows test uses the stock `L_Lunden` game map in UE 5.8.4 with D3D12 and the in-game Hög preset. Readback was quality 3, shadow quality 5, virtual shadow maps and Nanite on, TSR (method 4) and 100% render scale. The fixture pauses the stock Sky actor's tick for the fixed cloud phase and calls the real `UpdateSky` in each pose. The material parameter collection read back cloud offset zero and clear/rain 0/1, wetness 0/1, zero snow. The shadow-casting Sun read back 20/2.2 lux respectively and specular scale 0.5 in both cases. The fixture restored tick before leaving PIE. Automation passed 1/1 and both engine and runner exited 0.

## Railing and contrast

The surface is `mesh_loftrails_l0_xm1667_zm25_y375` in the `hus-l` zone. Its GLB primitive has 10,276 triangles and the one untextured `std_8fa396_r58_m30` slot. PIE confirmed the generated material instance resolves to Interchange's glTF `M_Default` master with the actual base color `[0.27467731, 0.36625260, 0.30498731]`, roughness 0.58 and metallic 0.30. The master name is part of the actual glTF material chain, distinct from the engine's missing-material fallback. The web scene applies the rail-metal shader's filtered finish and the weather surface treatment. Neither changes vertex positions.

[measure-bars.cjs](measure-bars.cjs) projects 25 real baluster centerlines with 37 samples along each one and samples the spaces between neighboring balusters against blank stretches of façade. Decode is to linear luminance. The median absolute baluster-to-gap contrast shows whether the thin bars remain legible. The median within-bar variation and sign persistence describe whether a bar flickers between light and dark as the samples move along its height in a single frame. These are descriptive statistics over fixed sites. [Full measurements and site coordinates](measurements.json).

| Profile | Absolute contrast clear / rain | Along-bar variation clear / rain | Same contrast sign clear / rain |
| --- | ---: | ---: | ---: |
| Historical CPU/SM5, 640×360, FXAA and conventional shadows | .113 / .150 | .173 / .175 | .730 / .784 |
| Current desktop web Ultra | .592 / .595 | .081 / .082 | 1.000 / 1.000 |
| Current Windows Hög | .587 / .588 | .067 / .070 | 1.000 / 1.000 |

The 2 cm bar face is about 0.39 pixels wide at 640×360 and 0.88 pixels at 1440×810 in this pose. The historical comparison changes resolution, AA, render backend and shadows together. [Original CPU/SM5 evidence from #2371](https://github.com/solwation/lunden-3d-apartment/tree/ed428b3a8d2a9492b64bcdd25bc94c9753896cd7/docs/verification/2371/linux-profile).

## Same-scene anti-aliasing control

A second Windows D3D12 session held the camera, clear weather, geometry, material, VSM, Nanite and the Hög settings fixed. It changed only the AA method from TSR (4) to FXAA (1) and back. The temporary FXAA capture reproduces the conspicuous diagonal raster from the old CPU/SM5 result. The restored TSR capture removes it again. The ordinary Låg preset, selected in the game menu before the override, also uses TSR. Its 71% render scale softens and slightly mottles the thin bars, while the bar/gap contrast keeps its sign and the strong alternating pattern does not return. The second Låg readback matches the first.

| Clear 640×360 control | Absolute contrast | Along-bar variation | Same contrast sign |
| --- | ---: | ---: | ---: |
| [Hög, stock TSR](control/high-tsr.png) | .297 | .115 | 1.000 |
| [Låg, stock TSR](control/low-normal.png) | .292 | .127 | 1.000 |
| [Hög, temporary FXAA](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/b097ee6f338b24bdff61b7d541e3f763a3c882a7/docs/verification/2483/control/high-fxaa.png) | .179 | .187 | .730 |
| [Hög, restored TSR](control/high-tsr-restored.png) | .296 | .117 | 1.000 |
| [Låg, repeated](control/low-restored.png) | .296 | .122 | 1.000 |

The 640×360 originals are explicit HighResShot target renders. The active PIE game viewport stayed at 1142×640 before and after each request. The [runtime readback](control/native-capture.json) includes the viewport dimensions, AA and other profile values per shot. Shadow quality was 5 for Hög and 3 for Låg. VSM and Nanite stayed on. The FXAA override was confined to the scratch session. Automation passed 1/1 and both engine and runner exited 0.

## Provenance

The isolated checkout was `ca15df38f23f68a77fd272ad8db1229b8cf34987` and all 295 authored package hashes matched before and after the screenshots. The official `0d6a953a` source export passes the current check against 24 files, 10,053 node IDs and 378 sources. The only commit between the export and this checkout deletes a documentation image. The imported `hus-l` GLB SHA-256 `2b928ff625b764c598329b89330380752e8316a533c13dd51f21ab6feba5c13f` and all 1,366 zone-package hashes match the donor's zone stamp. The stamp predates the shared emissive-input fingerprint change for the Höje å water shader in [#2362](https://github.com/solwation/lunden-3d-apartment/issues/2362). The checked railing has no emissive input and the actual material was read back in PIE. This working stage was used solely for read-only rendering evidence.

The START rail is separate from the river bridge sun-specular calibration [#2424](https://github.com/solwation/lunden-3d-apartment/issues/2424), the framed wooden screens [#2443](https://github.com/solwation/lunden-3d-apartment/issues/2443) and façade triangles around openings [#2547](https://github.com/solwation/lunden-3d-apartment/issues/2547).

## Reproduction

The web captures use `tools/unreal-engine/tests/capture-web-lighting.cjs` with `start-day,start-overcast` and the standard browser runner. The [native fixture](capture-native.py) goes under `unreal/Lunden/Content/Python/test_2483_rail.py` in a scratch project with the stock test helpers. Put [scene.json](scene.json) under `RailFixture/` at the stage root and launch [run-native.ps1](run-native.ps1) from the same root. The [640×360 control fixture](control/capture-native.py) goes under `unreal/Lunden/Content/Python/test_2483_rail_control.py` and uses its [matching runner](control/run-native.ps1). The pixel measurement accepts the official `hus-l.glb` followed by the original image paths. Run with Node and `sharp` installed, or set `SHARP_MODULE` to the installed package path.
