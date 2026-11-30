# Direct sun specular at the measured web strength

The locked browser capture verified two directional lights, no scene environment, a Sun intensity of 3 and fill intensity of 0.35. In the actual Three.js Standard bridge material, a private shader trial removed only the Sun's direct specular increment. The fill, Sun diffuse, shadows and exposure passed through the original renderer. The original slot and light were restored. All four railing masks were pixel-identical before and after the restore. The statistics cover [the browser isolation](web-direct-specular.json) and its [linear RGB comparison](paired-linear.json) with the earlier normalized Windows responses.

The web's direct specular contribution was 0.437–0.737 of Unreal's across four fixed masks and three channels. The twelve ratios have median 0.531454, rounded to 0.53 for a single global trial setting. A stock Windows D3D12 run drew 18 views from the verified 14-zone map at 640×360. The selected native slots used the source diffuse material and directional fill with fill specular 0. The SkyLight, ambient cubemap and legacy window daylight post-process were temporarily inactive in the trial. A paired neutral railing at the same direct sun setting was recorded for each measurement.

| Target | Result at direct Sun specular 0.53 | Locked decision |
| --- | --- | --- |
| [Living-room rug](raw/rug-sunmid.png) | Linear luminance 0.8447× web | Within 0.80–1.25 |
| [Patio palm](raw/palm-sunmid.png) | RGB 1.0186 / 1.0296 / 1.0104× web | All within ±10% |
| [Patio hedge](raw/hedge-sunmid.png) | Red/blue 1.1085× web, saturation 1.0345× | Both within ±15% |
| [Bridge railing](raw/bridge-sunmid.png) | Largest normalized shaded channel +29.6%. Sunlit face +15.4%. | Outside ±10% |

The ordinary direct specular trial in the same Windows process measured +38.3% on the railing's shaded faces. In the earlier [paired railing trial](../rail-sun-specular/README.md), the same input at scale 1 measured +24.8%. Its stock, scale 1, neutral and restored camera and lighting readbacks match this run exactly. Full-frame mean differences between the runs were 0.993, 2.456, 2.079 and 1.297 RGB8 per channel respectively. The run-to-run difference is under investigation. In the whole frames, unbound room, brick, glazing and foliage remain markedly darker, so the four target trials do not establish whole-scene acceptance.

The 18 original Unreal output files are retained privately. The linked PNGs contain the original verified chunk bytes through IEND, with identical decoded RGBA. The [stream manifest](image-streams.json) records the public hashes. [Native settings](capture.json), [material readbacks](readbacks.json) and the [metrics and disk guard](score.json) cover the inputs, the restored state and 5,559 exact files, including 259 authored packages. The global source-ambient policy remains disabled. [#2391](https://github.com/solwation/lunden-3d-apartment/issues/2391) covers the open railing acceptance. [#2424](https://github.com/solwation/lunden-3d-apartment/issues/2424) tracks the scene-wide environment light.
